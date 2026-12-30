from subtitle_notes.cleaner import (
    Snippet,
    clean_text,
    dedupe_snippets,
    format_timestamp,
    join_text,
    to_paragraphs,
)


def test_clean_text_removes_noise_and_markup():
    assert clean_text("[Music] hello &amp; <i>world</i>  ") == "hello & world"
    assert clean_text(">> So, welcome") == "So, welcome"
    assert clean_text("[음악] 안녕하세요 [박수]") == "안녕하세요"
    assert clean_text("♪ ♪") == ""


def test_join_text_spacing():
    assert join_text("hello", "world") == "hello world"
    assert join_text("안녕하세요", "반갑습니다") == "안녕하세요 반갑습니다"
    assert join_text("今日は", "晴れです") == "今日は晴れです"


def test_dedupe_rolling_and_repeated_lines():
    snippets = [
        Snippet("so today we", 0, 1),
        Snippet("so today we", 1, 1),
        Snippet("so today we talk about logistics", 2, 1),
        Snippet("[Music]", 3, 1),
        Snippet("next topic", 4, 1),
    ]
    texts = [s.text for s in dedupe_snippets(snippets)]
    assert texts == ["so today we", "talk about logistics", "next topic"]


def test_paragraphs_break_on_pause_and_length():
    long_sentence = "word " * 50 + "end."
    snippets = [
        Snippet(long_sentence, 0, 5),
        Snippet("after a long pause.", 20, 2),
    ]
    paras = to_paragraphs(snippets, max_chars=1000, pause_seconds=2.5, min_chars=100)
    assert len(paras) == 2
    assert paras[1].start == 20
    assert paras[1].text == "after a long pause."


def test_paragraphs_split_long_text():
    snippets = [Snippet(f"Sentence number {i}.", i * 2.0, 1.5) for i in range(100)]
    paras = to_paragraphs(snippets, max_chars=200, pause_seconds=99)
    assert len(paras) > 5
    assert all(len(p.text) <= 300 + 30 for p in paras)
    joined = " ".join(p.text for p in paras)
    assert "Sentence number 0." in joined and "Sentence number 99." in joined


def test_format_timestamp():
    assert format_timestamp(5) == "00:05"
    assert format_timestamp(125.9) == "02:05"
    assert format_timestamp(3725) == "1:02:05"
