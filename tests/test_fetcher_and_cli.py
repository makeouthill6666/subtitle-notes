from types import SimpleNamespace

from subtitle_notes import cli
from subtitle_notes.fetcher import FetchError, YouTubeFetcher, classify_exception
from subtitle_notes.merge import merge_notes

from fakes import FakeFetcher, make_transcript


class NoTranscriptFound(Exception):
    pass


class TranscriptsDisabled(Exception):
    pass


class IpBlocked(Exception):
    pass


class FakeTranscript:
    def __init__(self, code, generated=False, translatable=True, lines=("hi",)):
        self.language_code = code
        self.language = code.upper()
        self.is_generated = generated
        self.is_translatable = translatable
        self._lines = lines

    def fetch(self):
        return [SimpleNamespace(text=t, start=i, duration=1) for i, t in enumerate(self._lines)]

    def translate(self, code):
        return FakeTranscript(code, generated=True, lines=("번역",))


class FakeList:
    def __init__(self, transcripts):
        self.transcripts = transcripts

    def find_transcript(self, codes):
        for code in codes:
            for t in self.transcripts:
                if t.language_code == code:
                    return t
        raise NoTranscriptFound("none")

    def __iter__(self):
        return iter(self.transcripts)


class FakeApi:
    def __init__(self, transcripts=None, error=None):
        self.transcripts = transcripts or []
        self.error = error

    def list(self, video_id):
        if self.error:
            raise self.error
        return FakeList(self.transcripts)


def test_classify_exception():
    assert classify_exception(TranscriptsDisabled("x")).kind == "transcripts_disabled"
    err = classify_exception(IpBlocked("x"))
    assert err.kind == "ip_blocked" and err.retryable
    assert classify_exception(RuntimeError("boom")).kind == "unknown"


def test_youtube_fetcher_prefers_language_order():
    api = FakeApi([FakeTranscript("en"), FakeTranscript("ko", lines=("안녕",))])
    t = YouTubeFetcher(api).fetch("abcdefghijk", ["ko", "en"])
    assert t.language_code == "ko" and t.snippets[0].text == "안녕"


def test_youtube_fetcher_translate_and_any_language():
    api = FakeApi([FakeTranscript("ja")])
    t = YouTubeFetcher(api).fetch("abcdefghijk", ["ko"], translate_to="ko")
    assert t.language_code == "ko" and t.translated_from == "ja"
    t2 = YouTubeFetcher(api).fetch("abcdefghijk", ["ko"], any_language=True)
    assert t2.language_code == "ja"


def test_youtube_fetcher_maps_errors():
    api = FakeApi([FakeTranscript("ja")])
    try:
        YouTubeFetcher(api).fetch("abcdefghijk", ["ko"])
    except FetchError as err:
        assert err.kind == "no_transcript"
    else:
        raise AssertionError("expected FetchError")
    try:
        YouTubeFetcher(FakeApi(error=TranscriptsDisabled("off"))).fetch("abcdefghijk", ["ko"])
    except FetchError as err:
        assert err.kind == "transcripts_disabled" and not err.retryable


def test_cli_batch_and_merge(tmp_path, monkeypatch, capsys):
    lists = tmp_path / "lists"
    lists.mkdir()
    (lists / "01_alpha.txt").write_text("https://youtu.be/aaaaaaaaaaa # A talk\n", encoding="utf-8")
    (lists / "02_beta.txt").write_text("bbbbbbbbbbb\n", encoding="utf-8")
    fetcher = FakeFetcher({
        "aaaaaaaaaaa": make_transcript("aaaaaaaaaaa", ["Alpha body."]),
        "bbbbbbbbbbb": make_transcript("bbbbbbbbbbb", ["Beta body."]),
    })
    out = tmp_path / "notes"
    args = cli.build_parser().parse_args(
        ["batch", str(lists), "-o", str(out), "--sleep", "0", "--no-titles"]
    )
    assert cli.cmd_batch(args, fetcher=fetcher) == 0
    assert (out / "01_alpha" / "001_A-talk_aaaaaaaaaaa.md").exists()
    assert (out / "02_beta" / "001_bbbbbbbbbbb.md").exists()

    assert cli.main(["merge", str(out / "01_alpha"), "--title", "Alpha"]) == 0
    merged = (out / "01_alpha_all.md").read_text(encoding="utf-8")
    assert merged.startswith("# Alpha") and "## A talk" in merged and "Alpha body." in merged
    assert "video_id:" not in merged


def test_merge_split(tmp_path):
    notes = tmp_path / "n"
    notes.mkdir()
    for i in range(4):
        (notes / f"00{i}_x.md").write_text(f"---\na: b\n---\n# T{i}\n\n" + "x" * 100, encoding="utf-8")
    written = merge_notes(notes, tmp_path / "all.md", split_chars=250)
    assert len(written) == 2
    assert written[0].name == "all_01.md"


def test_cli_fetch_no_links(capsys):
    assert cli.main(["fetch", "not-a-link"]) == 2
