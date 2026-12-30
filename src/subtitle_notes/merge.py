"""Combine many Markdown notes into one file (or a few parts) for reading or summarizing."""

from __future__ import annotations

import re
from pathlib import Path

_FRONT_MATTER_RE = re.compile(r"\A---\n.*?\n---\n", re.DOTALL)
_SKIP = {"INDEX.md"}


def strip_front_matter(text: str) -> str:
    return _FRONT_MATTER_RE.sub("", text, count=1).lstrip("\n")


def demote_headings(text: str) -> str:
    """Turn `# Title` into `## Title` so each note becomes a section."""
    return re.sub(r"^(#{1,5}) ", r"#\1 ", text, flags=re.MULTILINE)


def collect_notes(notes_dir: Path) -> list[Path]:
    return sorted(
        p for p in Path(notes_dir).glob("*.md") if p.name not in _SKIP and p.is_file()
    )


def merge_notes(
    notes_dir: Path,
    output: Path,
    title: str | None = None,
    split_chars: int = 0,
) -> list[Path]:
    """Merge notes into `output`. With `split_chars`, write numbered parts instead.

    Returns the list of files written.
    """
    notes = collect_notes(notes_dir)
    output = Path(output)
    if output.resolve().parent == Path(notes_dir).resolve():
        notes = [n for n in notes if n.resolve() != output.resolve()]
    heading = f"# {title or Path(notes_dir).name}\n\n"
    sections = [
        demote_headings(strip_front_matter(n.read_text(encoding="utf-8"))).rstrip() + "\n"
        for n in notes
    ]

    parts: list[list[str]] = [[]]
    size = 0
    for section in sections:
        if split_chars and parts[-1] and size + len(section) > split_chars:
            parts.append([])
            size = 0
        parts[-1].append(section)
        size += len(section)

    output.parent.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    if len(parts) == 1:
        output.write_text(heading + "\n".join(parts[0]), encoding="utf-8")
        written.append(output)
    else:
        for number, part in enumerate(parts, start=1):
            path = output.with_name(f"{output.stem}_{number:02d}{output.suffix}")
            part_heading = f"# {title or Path(notes_dir).name} ({number}/{len(parts)})\n\n"
            path.write_text(part_heading + "\n".join(part), encoding="utf-8")
            written.append(path)
    return written
