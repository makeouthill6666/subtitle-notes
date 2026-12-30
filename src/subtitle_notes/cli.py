"""Command-line interface: `subnotes fetch`, `subnotes batch`, `subnotes merge`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from . import __version__
from .fetcher import YouTubeFetcher
from .inputs import read_list
from .merge import merge_notes
from .render import FORMATS
from .runner import Options, Report, Result, run


def _languages(value: str) -> list[str]:
    langs = [v.strip() for v in value.split(",") if v.strip()]
    if not langs:
        raise argparse.ArgumentTypeError("give at least one language code, e.g. ko,en")
    return langs


def _add_fetch_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("-o", "--out", type=Path, default=Path("notes"),
                        help="output folder (default: ./notes)")
    parser.add_argument("-l", "--lang", type=_languages, default=["ko", "en"],
                        help="preferred caption languages in order, comma separated (default: ko,en)")
    parser.add_argument("--translate", metavar="LANG", default=None,
                        help="if no preferred language exists, use YouTube's machine translation into LANG")
    parser.add_argument("--any-language", action="store_true",
                        help="if no preferred language exists, take whatever caption is available")
    parser.add_argument("-f", "--format", choices=FORMATS, default="md",
                        help="output format (default: md)")
    parser.add_argument("-t", "--timestamps", action="store_true",
                        help="start each paragraph with a clickable timestamp")
    parser.add_argument("--max-chars", type=int, default=700,
                        help="target paragraph length in characters (default: 700)")
    parser.add_argument("-w", "--workers", type=int, default=2,
                        help="parallel downloads (default: 2; keep it low)")
    parser.add_argument("-s", "--sleep", type=float, default=2.0,
                        help="seconds to wait between requests per worker (default: 2)")
    parser.add_argument("--retries", type=int, default=2,
                        help="retries for temporary errors (default: 2)")
    parser.add_argument("--force", action="store_true",
                        help="fetch again even if a note already exists")
    parser.add_argument("--no-titles", action="store_true",
                        help="do not look up video titles")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="subnotes",
        description="Turn public YouTube subtitles into readable study notes.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_fetch = sub.add_parser("fetch", help="fetch one list (.txt or .csv) or links given directly")
    p_fetch.add_argument("sources", nargs="*", help="video links or IDs")
    p_fetch.add_argument("-i", "--input", type=Path, action="append", default=[],
                         help="a .txt or .csv list of links (can repeat)")
    _add_fetch_options(p_fetch)

    p_batch = sub.add_parser("batch", help="fetch every list in a folder, one output folder per list")
    p_batch.add_argument("lists_dir", type=Path, help="folder with .txt or .csv lists")
    _add_fetch_options(p_batch)

    p_merge = sub.add_parser("merge", help="combine notes in a folder into one Markdown file")
    p_merge.add_argument("notes_dir", type=Path)
    p_merge.add_argument("-o", "--out", type=Path, default=None,
                         help="output file (default: <notes_dir>/../<name>_all.md)")
    p_merge.add_argument("--title", default=None, help="heading for the merged file")
    p_merge.add_argument("--split", type=int, default=0, metavar="CHARS",
                         help="split into parts of about CHARS characters (e.g. 150000)")
    return parser


def _options(args: argparse.Namespace) -> Options:
    return Options(
        languages=args.lang,
        translate_to=args.translate,
        any_language=args.any_language,
        fmt=args.format,
        timestamps=args.timestamps,
        max_chars=args.max_chars,
        workers=args.workers,
        sleep=args.sleep,
        retries=args.retries,
        force=args.force,
        fetch_titles=not args.no_titles,
    )


def _progress(result: Result, done: int, total: int) -> None:
    mark = {"ok": "OK  ", "skipped": "SKIP", "error": "FAIL"}[result.status]
    detail = result.file if result.status != "error" else f"{result.error_kind}: {result.error}"
    print(f"[{done}/{total}] {mark} {result.video_id} {detail}", flush=True)


def _summary(report: Report) -> None:
    print(
        f"Done: {report.count('ok')} new, {report.count('skipped')} already there, "
        f"{report.count('error')} failed -> {report.out_dir}",
        flush=True,
    )


def _warn_parse(path_label: str, parsed) -> None:
    for line_no, text in parsed.invalid:
        print(f"warning: {path_label}:{line_no}: not a YouTube link: {text}", file=sys.stderr)
    for line_no, video_id in parsed.duplicates:
        print(f"note: {path_label}:{line_no}: duplicate {video_id} skipped", file=sys.stderr)


def cmd_fetch(args: argparse.Namespace, fetcher=None) -> int:
    from .inputs import parse_lines

    items = []
    for path in args.input:
        parsed = read_list(path)
        _warn_parse(str(path), parsed)
        items.extend(parsed.items)
    if args.sources:
        parsed = parse_lines(args.sources)
        _warn_parse("args", parsed)
        items.extend(parsed.items)

    # Renumber and drop duplicates across all inputs.
    seen: set[str] = set()
    unique = []
    for item in items:
        if item.video_id in seen:
            continue
        seen.add(item.video_id)
        item.index = len(unique) + 1
        unique.append(item)
    if not unique:
        print("error: no YouTube links found. Pass links or use -i list.txt", file=sys.stderr)
        return 2

    report = run(unique, args.out, fetcher or YouTubeFetcher(), _options(args), progress=_progress)
    _summary(report)
    return 1 if report.count("error") and not (report.count("ok") or report.count("skipped")) else 0


def cmd_batch(args: argparse.Namespace, fetcher=None) -> int:
    lists = sorted(
        p for p in args.lists_dir.iterdir()
        if p.is_file() and p.suffix.lower() in (".txt", ".csv")
    ) if args.lists_dir.is_dir() else []
    if not lists:
        print(f"error: no .txt or .csv lists in {args.lists_dir}", file=sys.stderr)
        return 2
    fetcher = fetcher or YouTubeFetcher()
    options = _options(args)
    any_ok = False
    for path in lists:
        print(f"=== {path.stem} ===", flush=True)
        parsed = read_list(path)
        _warn_parse(str(path), parsed)
        if not parsed.items:
            continue
        report = run(parsed.items, args.out / path.stem, fetcher, options, progress=_progress)
        _summary(report)
        any_ok = any_ok or bool(report.count("ok") or report.count("skipped"))
    return 0 if any_ok else 1


def cmd_merge(args: argparse.Namespace) -> int:
    if not args.notes_dir.is_dir():
        print(f"error: {args.notes_dir} is not a folder", file=sys.stderr)
        return 2
    out = args.out or args.notes_dir.parent / f"{args.notes_dir.name}_all.md"
    written = merge_notes(args.notes_dir, out, title=args.title, split_chars=args.split)
    for path in written:
        print(f"wrote {path}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    args = build_parser().parse_args(argv)
    if args.command == "fetch":
        return cmd_fetch(args)
    if args.command == "batch":
        return cmd_batch(args)
    if args.command == "merge":
        return cmd_merge(args)
    return 2  # pragma: no cover
