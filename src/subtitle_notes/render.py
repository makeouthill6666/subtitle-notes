"""Write notes as Markdown, plain text or JSON."""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime, timezone

from .cleaner import Paragraph, format_timestamp
from .fetcher import Transcript
from .inputs import VideoItem
from .meta import VideoMeta

FORMATS = ("md", "txt", "json")


def slugify(text: str, max_len: int = 60) -> str:
    """Make a file-name-safe slug that keeps Korean, Japanese and other letters."""
    text = unicodedata.normalize("NFKC", text or "")
    text = re.sub(r"[\\/:*?\"<>|#%&{}$!'@`=+\[\]~^]", " ", text)
    text = re.sub(r"[^\w\s.-]", " ", text)
    text = re.sub(r"\s+", "-", text.strip())
    text = re.sub(r"-{2,}", "-", text).strip("-._")
    return text[:max_len].rstrip("-._")


def output_name(item: VideoItem, title: str, fmt: str) -> str:
    slug = slugify(title)
    if slug == item.video_id:
        slug = ""
    middle = f"_{slug}" if slug else ""
    return f"{item.index:03d}{middle}_{item.video_id}.{fmt}"


def _yaml_str(value: str) -> str:
    return json.dumps(value or "", ensure_ascii=False)


def display_title(item: VideoItem, meta: VideoMeta) -> str:
    return meta.title or item.title_hint or item.video_id


def render(
    fmt: str,
    item: VideoItem,
    meta: VideoMeta,
    transcript: Transcript,
    paragraphs: list[Paragraph],
    timestamps: bool = False,
    fetched_at: datetime | None = None,
) -> str:
    fetched_at = fetched_at or datetime.now(timezone.utc)
    if fmt == "md":
        return render_markdown(item, meta, transcript, paragraphs, timestamps, fetched_at)
    if fmt == "txt":
        return render_text(item, meta, transcript, paragraphs, timestamps)
    if fmt == "json":
        return render_json(item, meta, transcript, paragraphs, fetched_at)
    raise ValueError(f"unknown format: {fmt}")


def _language_label(transcript: Transcript) -> str:
    label = transcript.language or transcript.language_code
    if transcript.translated_from:
        label += f" (machine-translated from {transcript.translated_from})"
    elif transcript.is_generated:
        label += " (auto-generated)"
    return label


def render_markdown(item, meta, transcript, paragraphs, timestamps, fetched_at) -> str:
    title = display_title(item, meta)
    lines = [
        "---",
        f"title: {_yaml_str(title)}",
        f"video_id: {_yaml_str(item.video_id)}",
        f"url: {_yaml_str(item.url)}",
        f"channel: {_yaml_str(meta.channel)}",
        f"language: {_yaml_str(transcript.language_code)}",
        f"auto_generated: {'true' if transcript.is_generated else 'false'}",
        f"translated_from: {_yaml_str(transcript.translated_from)}",
        f"note: {_yaml_str(item.title_hint)}",
        f"fetched_at: {_yaml_str(fetched_at.isoformat(timespec='seconds'))}",
        "---",
        "",
        f"# {title}",
        "",
    ]
    info = [f"[Watch on YouTube]({item.url})"]
    if meta.channel:
        info.append(meta.channel)
    info.append(_language_label(transcript))
    lines.append(" · ".join(info))
    lines.append("")
    for para in paragraphs:
        if timestamps:
            seconds = int(para.start)
            lines.append(
                f"[{format_timestamp(para.start)}]({item.url}&t={seconds}s) {para.text}"
            )
        else:
            lines.append(para.text)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def render_text(item, meta, transcript, paragraphs, timestamps) -> str:
    title = display_title(item, meta)
    lines = [title, item.url, _language_label(transcript), ""]
    for para in paragraphs:
        prefix = f"[{format_timestamp(para.start)}] " if timestamps else ""
        lines.append(prefix + para.text)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def render_json(item, meta, transcript, paragraphs, fetched_at) -> str:
    data = {
        "title": display_title(item, meta),
        "video_id": item.video_id,
        "url": item.url,
        "channel": meta.channel,
        "note": item.title_hint,
        "language": transcript.language_code,
        "language_name": transcript.language,
        "auto_generated": transcript.is_generated,
        "translated_from": transcript.translated_from,
        "fetched_at": fetched_at.isoformat(timespec="seconds"),
        "paragraphs": [{"start": round(p.start, 2), "text": p.text} for p in paragraphs],
    }
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"
