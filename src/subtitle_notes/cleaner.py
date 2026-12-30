"""Clean caption text and group it into readable paragraphs."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from typing import Iterable, Sequence


@dataclass
class Snippet:
    text: str
    start: float
    duration: float = 0.0

    @property
    def end(self) -> float:
        return self.start + self.duration


@dataclass
class Paragraph:
    start: float
    text: str


_TAG_RE = re.compile(r"<[^>]+>")
_NOISE_RE = re.compile(
    r"[\[\(](?:music|applause|laughter|laughs|cheering|silence|inaudible|"
    r"음악|박수|웃음|웃음소리|음악 소리|박수 소리|音楽|拍手|笑)[\]\)]",
    re.IGNORECASE,
)
_SPEAKER_ARROW_RE = re.compile(r"^\s*(?:>>+|-\s+)")
_WS_RE = re.compile(r"\s+")
_SENTENCE_END = (".", "?", "!", "。", "？", "！", "…", "다.", "요.")


def clean_text(text: str) -> str:
    """Remove markup, sound tags and extra spaces from one caption line."""
    text = html.unescape(text or "")
    text = _TAG_RE.sub(" ", text)
    text = text.replace("\u266a", " ").replace("\u266b", " ")
    text = _NOISE_RE.sub(" ", text)
    text = _SPEAKER_ARROW_RE.sub("", text)
    return _WS_RE.sub(" ", text).strip()


def _is_cjk_no_space(char: str) -> bool:
    """True for Chinese characters and Japanese kana, which are written without spaces."""
    code = ord(char)
    return (
        0x3040 <= code <= 0x30FF  # Hiragana, Katakana
        or 0x3400 <= code <= 0x4DBF
        or 0x4E00 <= code <= 0x9FFF
        or 0xF900 <= code <= 0xFAFF
        or 0x3000 <= code <= 0x303F  # CJK punctuation
        or 0xFF00 <= code <= 0xFFEF
    )


def join_text(left: str, right: str) -> str:
    if not left:
        return right
    if not right:
        return left
    if _is_cjk_no_space(left[-1]) and _is_cjk_no_space(right[0]):
        return left + right
    return left + " " + right


def dedupe_snippets(snippets: Iterable[Snippet]) -> list[Snippet]:
    """Clean every snippet and drop the repeats that auto-captions often contain.

    - Empty lines after cleaning are dropped.
    - A line identical to the previous one is dropped.
    - When a line starts with the whole previous line (rolling captions),
      only the new part is kept.
    """
    out: list[Snippet] = []
    previous = ""
    for snip in snippets:
        text = clean_text(snip.text)
        if not text:
            continue
        if text == previous:
            continue
        if previous and text.startswith(previous):
            remainder = text[len(previous):].strip()
            previous = text
            if not remainder:
                continue
            text = remainder
        else:
            previous = text
        out.append(Snippet(text=text, start=snip.start, duration=snip.duration))
    return out


def _ends_sentence(text: str) -> bool:
    return text.rstrip().endswith(_SENTENCE_END)


def to_paragraphs(
    snippets: Sequence[Snippet],
    max_chars: int = 700,
    pause_seconds: float = 2.5,
    min_chars: int = 200,
) -> list[Paragraph]:
    """Group caption snippets into paragraphs.

    A paragraph ends at a long pause (once it has at least `min_chars`),
    at a sentence end once it reaches `max_chars`, or is cut when it grows
    past 1.5 x `max_chars` with no sentence end in sight.
    """
    if max_chars <= 0:
        raise ValueError("max_chars must be positive")
    cleaned = dedupe_snippets(snippets)
    paragraphs: list[Paragraph] = []
    buffer = ""
    buffer_start = 0.0
    last_end = None

    def flush() -> None:
        nonlocal buffer
        if buffer.strip():
            paragraphs.append(Paragraph(start=buffer_start, text=buffer.strip()))
        buffer = ""

    for snip in cleaned:
        if buffer and last_end is not None:
            gap = snip.start - last_end
            if gap >= pause_seconds and len(buffer) >= min_chars:
                flush()
        if not buffer:
            buffer_start = snip.start
        buffer = join_text(buffer, snip.text)
        last_end = snip.end if snip.duration else snip.start
        if len(buffer) >= max_chars and _ends_sentence(buffer):
            flush()
        elif len(buffer) >= int(max_chars * 1.5):
            flush()
    flush()
    return paragraphs


def format_timestamp(seconds: float) -> str:
    seconds = max(0, int(seconds))
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"
