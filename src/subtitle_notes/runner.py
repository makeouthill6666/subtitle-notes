"""Fetch many videos, with polite pacing, retries and resume."""

from __future__ import annotations

import json
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable, Sequence

from .cleaner import to_paragraphs
from .fetcher import FetchError, TranscriptFetcher
from .inputs import VideoItem
from .meta import VideoMeta, fetch_meta
from .render import display_title, output_name, render


@dataclass
class Options:
    languages: Sequence[str] = ("ko", "en")
    translate_to: str | None = None
    any_language: bool = False
    fmt: str = "md"
    timestamps: bool = False
    max_chars: int = 700
    workers: int = 2
    sleep: float = 2.0
    retries: int = 2
    force: bool = False
    fetch_titles: bool = True


@dataclass
class Result:
    index: int
    video_id: str
    url: str
    title: str
    status: str  # "ok", "skipped" or "error"
    file: str = ""
    language: str = ""
    auto_generated: bool = False
    error_kind: str = ""
    error: str = ""


@dataclass
class Report:
    out_dir: str
    results: list[Result] = field(default_factory=list)

    def count(self, status: str) -> int:
        return sum(1 for r in self.results if r.status == status)


MetaFn = Callable[[str], VideoMeta]
SleepFn = Callable[[float], None]


def find_existing(out_dir: Path, video_id: str, fmt: str) -> Path | None:
    matches = sorted(out_dir.glob(f"*_{video_id}.{fmt}"))
    return matches[0] if matches else None


def process_one(
    item: VideoItem,
    out_dir: Path,
    fetcher: TranscriptFetcher,
    options: Options,
    meta_fn: MetaFn,
    sleep_fn: SleepFn,
) -> Result:
    existing = find_existing(out_dir, item.video_id, options.fmt)
    if existing is not None and not options.force:
        return Result(
            index=item.index,
            video_id=item.video_id,
            url=item.url,
            title=item.title_hint or item.video_id,
            status="skipped",
            file=existing.name,
        )

    meta = meta_fn(item.url) if options.fetch_titles else VideoMeta()
    title = display_title(item, meta)

    attempt = 0
    while True:
        try:
            transcript = fetcher.fetch(
                item.video_id,
                options.languages,
                translate_to=options.translate_to,
                any_language=options.any_language,
            )
            break
        except FetchError as err:
            if err.retryable and attempt < options.retries:
                attempt += 1
                backoff = max(options.sleep, 1.0) * (2 ** attempt)
                sleep_fn(backoff + random.uniform(0, 1))
                continue
            return Result(
                index=item.index,
                video_id=item.video_id,
                url=item.url,
                title=title,
                status="error",
                error_kind=err.kind,
                error=str(err),
            )

    paragraphs = to_paragraphs(transcript.snippets, max_chars=options.max_chars)
    if not paragraphs:
        return Result(
            index=item.index,
            video_id=item.video_id,
            url=item.url,
            title=title,
            status="error",
            error_kind="empty_transcript",
            error="The transcript had no text after cleaning.",
        )

    if existing is not None and options.force:
        existing.unlink()
    name = output_name(item, title, options.fmt)
    content = render(
        options.fmt, item, meta, transcript, paragraphs, timestamps=options.timestamps
    )
    (out_dir / name).write_text(content, encoding="utf-8")
    return Result(
        index=item.index,
        video_id=item.video_id,
        url=item.url,
        title=title,
        status="ok",
        file=name,
        language=transcript.language_code,
        auto_generated=transcript.is_generated,
    )


def run(
    items: Sequence[VideoItem],
    out_dir: Path,
    fetcher: TranscriptFetcher,
    options: Options,
    meta_fn: MetaFn | None = None,
    sleep_fn: SleepFn = time.sleep,
    progress: Callable[[Result, int, int], None] | None = None,
) -> Report:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    meta_fn = meta_fn or fetch_meta
    report = Report(out_dir=str(out_dir))
    lock = threading.Lock()
    total = len(items)
    done = 0

    def job(item: VideoItem) -> Result:
        result = process_one(item, out_dir, fetcher, options, meta_fn, sleep_fn)
        if result.status != "skipped" and options.sleep > 0:
            # Be polite: pause between requests so YouTube is not hammered.
            sleep_fn(options.sleep + random.uniform(0, options.sleep / 2))
        return result

    workers = max(1, int(options.workers))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(job, item) for item in items]
        for future in as_completed(futures):
            result = future.result()
            with lock:
                report.results.append(result)
                done += 1
                if progress:
                    progress(result, done, total)

    report.results.sort(key=lambda r: r.index)
    write_index(report, out_dir)
    return report


def write_index(report: Report, out_dir: Path) -> None:
    ok = [r for r in report.results if r.status in ("ok", "skipped")]
    errors = [r for r in report.results if r.status == "error"]
    lines = [
        "# Index",
        "",
        f"{len(ok)} notes, {len(errors)} failed.",
        "",
    ]
    for r in ok:
        lines.append(f"{r.index}. [{r.title}]({r.file}) · [YouTube]({r.url})")
    if errors:
        lines += ["", "## Failed", ""]
        for r in errors:
            lines.append(f"- {r.index}. [{r.title}]({r.url}) — {r.error_kind}: {r.error}")
    (out_dir / "INDEX.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    manifest = {
        "out_dir": report.out_dir,
        "results": [asdict(r) for r in report.results],
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    error_file = out_dir / "errors.tsv"
    if errors:
        rows = ["index\tvideo_id\turl\terror_kind\terror"]
        for r in errors:
            rows.append(f"{r.index}\t{r.video_id}\t{r.url}\t{r.error_kind}\t{r.error}")
        error_file.write_text("\n".join(rows) + "\n", encoding="utf-8")
    elif error_file.exists():
        error_file.unlink()
