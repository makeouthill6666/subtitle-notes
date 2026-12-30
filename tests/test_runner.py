import json

from subtitle_notes.fetcher import FetchError
from subtitle_notes.inputs import parse_lines
from subtitle_notes.runner import Options, run

from fakes import FakeFetcher, make_transcript, no_meta, no_sleep

A, B, C = "aaaaaaaaaaa", "bbbbbbbbbbb", "ccccccccccc"


def items():
    return parse_lines([f"https://youtu.be/{A}  # First", B, C]).items


def test_run_writes_notes_index_and_errors(tmp_path):
    fetcher = FakeFetcher({
        A: make_transcript(A, ["Hello world."]),
        B: make_transcript(B, ["안녕하세요."], language_code="ko"),
        C: FetchError("transcripts_disabled", "Subtitles are disabled"),
    })
    report = run(items(), tmp_path, fetcher, Options(sleep=0), meta_fn=no_meta, sleep_fn=no_sleep)
    assert (report.count("ok"), report.count("error")) == (2, 1)
    names = sorted(p.name for p in tmp_path.glob("*.md"))
    assert names == ["001_First_aaaaaaaaaaa.md", "002_bbbbbbbbbbb.md", "INDEX.md"]
    index = (tmp_path / "INDEX.md").read_text(encoding="utf-8")
    assert "2 notes, 1 failed." in index and "transcripts_disabled" in index
    assert "ccccccccccc" in (tmp_path / "errors.tsv").read_text(encoding="utf-8")
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert [r["status"] for r in manifest["results"]] == ["ok", "ok", "error"]


def test_run_skips_existing_and_force_refetches(tmp_path):
    data = {A: make_transcript(A, ["One."]), B: make_transcript(B, ["Two."]),
            C: make_transcript(C, ["Three."])}
    fetcher = FakeFetcher(data)
    run(items(), tmp_path, fetcher, Options(sleep=0), meta_fn=no_meta, sleep_fn=no_sleep)
    assert len(fetcher.calls) == 3
    report = run(items(), tmp_path, fetcher, Options(sleep=0), meta_fn=no_meta, sleep_fn=no_sleep)
    assert report.count("skipped") == 3 and len(fetcher.calls) == 3
    assert not (tmp_path / "errors.tsv").exists()
    run(items(), tmp_path, fetcher, Options(sleep=0, force=True), meta_fn=no_meta, sleep_fn=no_sleep)
    assert len(fetcher.calls) == 6
    assert len(list(tmp_path.glob("*_aaaaaaaaaaa.md"))) == 1


def test_retry_then_success(tmp_path):
    attempts = {"n": 0}

    def flaky():
        attempts["n"] += 1
        if attempts["n"] < 3:
            return FetchError("request_blocked", "blocked", retryable=True)
        return make_transcript(A, ["Finally."])

    fetcher = FakeFetcher({A: flaky})
    one = parse_lines([A]).items
    report = run(one, tmp_path, fetcher, Options(sleep=0, retries=2), meta_fn=no_meta, sleep_fn=no_sleep)
    assert report.count("ok") == 1 and attempts["n"] == 3


def test_retry_gives_up(tmp_path):
    fetcher = FakeFetcher({A: FetchError("ip_blocked", "blocked", retryable=True)})
    one = parse_lines([A]).items
    report = run(one, tmp_path, fetcher, Options(sleep=0, retries=1), meta_fn=no_meta, sleep_fn=no_sleep)
    assert report.count("error") == 1 and len(fetcher.calls) == 2


def test_empty_transcript_is_error(tmp_path):
    fetcher = FakeFetcher({A: make_transcript(A, ["[Music]", "♪"])})
    report = run(parse_lines([A]).items, tmp_path, fetcher, Options(sleep=0),
                 meta_fn=no_meta, sleep_fn=no_sleep)
    assert report.results[0].error_kind == "empty_transcript"
