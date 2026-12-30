import json
from datetime import datetime, timezone

from subtitle_notes.cleaner import Paragraph
from subtitle_notes.inputs import VideoItem
from subtitle_notes.meta import VideoMeta
from subtitle_notes.render import output_name, render, slugify

from fakes import make_transcript

ITEM = VideoItem(index=3, video_id="abcdefghijk", url="https://www.youtube.com/watch?v=abcdefghijk",
                 title_hint="2019 keynote")
WHEN = datetime(2026, 1, 1, tzinfo=timezone.utc)


def test_slugify_keeps_korean_and_strips_symbols():
    assert slugify('손정의: "AI" 강연 / 2019?') == "손정의-AI-강연-2019"
    assert slugify("") == ""
    assert len(slugify("a" * 200)) == 60


def test_output_name():
    assert output_name(ITEM, "My Talk", "md") == "003_My-Talk_abcdefghijk.md"
    assert output_name(ITEM, "", "txt") == "003_abcdefghijk.txt"


def test_render_markdown_with_timestamps():
    t = make_transcript("abcdefghijk", ["x"], generated=True)
    out = render("md", ITEM, VideoMeta(title="Real Title", channel="Chan"), t,
                 [Paragraph(65, "Hello there.")], timestamps=True, fetched_at=WHEN)
    assert out.startswith("---\ntitle: \"Real Title\"")
    assert "# Real Title" in out
    assert "auto_generated: true" in out
    assert "[01:05](https://www.youtube.com/watch?v=abcdefghijk&t=65s) Hello there." in out
    assert "English (auto-generated)" in out


def test_render_falls_back_to_hint_title():
    t = make_transcript("abcdefghijk", ["x"])
    out = render("txt", ITEM, VideoMeta(), t, [Paragraph(0, "Body.")])
    assert out.splitlines()[0] == "2019 keynote"
    assert "Body." in out


def test_render_json():
    t = make_transcript("abcdefghijk", ["x"], language_code="ko")
    data = json.loads(render("json", ITEM, VideoMeta(), t, [Paragraph(1.234, "본문")], fetched_at=WHEN))
    assert data["video_id"] == "abcdefghijk"
    assert data["language"] == "ko"
    assert data["paragraphs"] == [{"start": 1.23, "text": "본문"}]
