"""Read lists of YouTube links and pull out video IDs."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable
from urllib.parse import parse_qs, urlparse

_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_YT_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtube-nocookie.com",
    "www.youtube-nocookie.com",
}
_PATH_PREFIXES = ("shorts", "embed", "live", "v", "e")


@dataclass
class VideoItem:
    """One video to fetch."""

    index: int
    video_id: str
    url: str
    title_hint: str = ""
    source_line: int = 0


@dataclass
class ParseResult:
    items: list[VideoItem] = field(default_factory=list)
    invalid: list[tuple[int, str]] = field(default_factory=list)
    duplicates: list[tuple[int, str]] = field(default_factory=list)


def parse_video_id(text: str) -> str | None:
    """Return the 11-character video ID from a URL or a bare ID, or None."""
    text = (text or "").strip()
    if not text:
        return None
    if _ID_RE.match(text):
        return text
    if "://" not in text:
        text = "https://" + text
    try:
        parsed = urlparse(text)
    except ValueError:
        return None
    host = (parsed.hostname or "").lower()
    parts = [p for p in parsed.path.split("/") if p]

    if host in ("youtu.be", "www.youtu.be"):
        candidate = parts[0] if parts else ""
        return candidate if _ID_RE.match(candidate) else None

    if host in _YT_HOSTS:
        if parts and parts[0] == "watch":
            values = parse_qs(parsed.query).get("v", [])
            candidate = values[0] if values else ""
            return candidate if _ID_RE.match(candidate) else None
        if len(parts) >= 2 and parts[0] in _PATH_PREFIXES:
            candidate = parts[1]
            return candidate if _ID_RE.match(candidate) else None
    return None


def canonical_url(video_id: str) -> str:
    return f"https://www.youtube.com/watch?v={video_id}"


def _split_comment(line: str) -> tuple[str, str]:
    """Split `URL  # comment` into (URL, comment).

    A `#` only starts a comment at the start of the line or after whitespace,
    so URL fragments such as `...#t=30` stay part of the link.
    """
    match = re.search(r"(^|\s)#", line)
    if not match:
        return line.strip(), ""
    return line[: match.start()].strip(), line[match.end():].strip()


def parse_lines(lines: Iterable[str]) -> ParseResult:
    result = ParseResult()
    seen: set[str] = set()
    for line_no, raw in enumerate(lines, start=1):
        line = raw.strip().lstrip("\ufeff")
        if not line or line.startswith("#"):
            continue
        link, comment = _split_comment(line)
        if not link:
            continue
        video_id = parse_video_id(link)
        if video_id is None:
            result.invalid.append((line_no, line))
            continue
        if video_id in seen:
            result.duplicates.append((line_no, video_id))
            continue
        seen.add(video_id)
        result.items.append(
            VideoItem(
                index=len(result.items) + 1,
                video_id=video_id,
                url=canonical_url(video_id),
                title_hint=comment,
                source_line=line_no,
            )
        )
    return result


def parse_csv(path: Path) -> ParseResult:
    """Read a CSV with a `url` (or `video_id`) column and an optional `title` column."""
    result = ParseResult()
    seen: set[str] = set()
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        fields = {name.lower().strip(): name for name in (reader.fieldnames or [])}
        url_col = fields.get("url") or fields.get("video_id") or fields.get("link")
        title_col = fields.get("title")
        if url_col is None:
            raise ValueError(f"{path}: CSV needs a 'url' or 'video_id' column")
        for row_no, row in enumerate(reader, start=2):
            value = (row.get(url_col) or "").strip()
            if not value:
                continue
            video_id = parse_video_id(value)
            if video_id is None:
                result.invalid.append((row_no, value))
                continue
            if video_id in seen:
                result.duplicates.append((row_no, video_id))
                continue
            seen.add(video_id)
            title = (row.get(title_col) or "").strip() if title_col else ""
            result.items.append(
                VideoItem(
                    index=len(result.items) + 1,
                    video_id=video_id,
                    url=canonical_url(video_id),
                    title_hint=title,
                    source_line=row_no,
                )
            )
    return result


def read_list(path: Path) -> ParseResult:
    """Read a .txt list (one link per line) or a .csv list."""
    path = Path(path)
    if path.suffix.lower() == ".csv":
        return parse_csv(path)
    with path.open(encoding="utf-8-sig") as handle:
        return parse_lines(handle)
