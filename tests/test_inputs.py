import pytest

from subtitle_notes.inputs import parse_csv, parse_lines, parse_video_id

VID = "dQw4w9WgXcQ"


@pytest.mark.parametrize(
    "text",
    [
        VID,
        f"https://www.youtube.com/watch?v={VID}",
        f"https://youtube.com/watch?v={VID}&t=42s",
        f"https://m.youtube.com/watch?feature=share&v={VID}",
        f"https://youtu.be/{VID}?si=abc",
        f"https://www.youtube.com/shorts/{VID}",
        f"https://www.youtube.com/embed/{VID}",
        f"https://www.youtube.com/live/{VID}?feature=share",
        f"https://music.youtube.com/watch?v={VID}",
        f"www.youtube.com/watch?v={VID}",
    ],
)
def test_parse_video_id_accepts_common_forms(text):
    assert parse_video_id(text) == VID


@pytest.mark.parametrize(
    "text",
    ["", "hello", "https://example.com/watch?v=" + VID, "https://www.youtube.com/@channel",
     "https://www.youtube.com/watch?v=short"],
)
def test_parse_video_id_rejects_others(text):
    assert parse_video_id(text) is None


def test_parse_lines_comments_duplicates_and_invalid():
    lines = [
        "# a header comment",
        "",
        f"https://www.youtube.com/watch?v={VID}   # 2009 First talk",
        f"https://youtu.be/{VID}",  # duplicate
        "not a link",
        "https://www.youtube.com/watch?v=abcdefghijk#t=30",
    ]
    result = parse_lines(lines)
    assert [i.video_id for i in result.items] == [VID, "abcdefghijk"]
    assert result.items[0].title_hint == "2009 First talk"
    assert result.items[0].index == 1 and result.items[1].index == 2
    assert result.items[1].title_hint == ""
    assert result.duplicates == [(4, VID)]
    assert result.invalid == [(5, "not a link")]


def test_parse_csv(tmp_path):
    path = tmp_path / "list.csv"
    path.write_text(
        "title,url\nTalk one,https://youtu.be/%s\n,\nBad,nope\n" % VID, encoding="utf-8"
    )
    result = parse_csv(path)
    assert [(i.video_id, i.title_hint) for i in result.items] == [(VID, "Talk one")]
    assert result.invalid == [(4, "nope")]


def test_parse_csv_requires_url_column(tmp_path):
    path = tmp_path / "list.csv"
    path.write_text("name\nx\n", encoding="utf-8")
    with pytest.raises(ValueError):
        parse_csv(path)
