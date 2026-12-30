from subtitle_notes.cleaner import Snippet
from subtitle_notes.fetcher import FetchError, Transcript
from subtitle_notes.meta import VideoMeta


class FakeFetcher:
    """Returns canned transcripts; a value of FetchError is raised instead."""

    def __init__(self, data):
        self.data = data
        self.calls = []

    def fetch(self, video_id, languages, translate_to=None, any_language=False):
        self.calls.append(video_id)
        value = self.data[video_id]
        if callable(value):
            value = value()
        if isinstance(value, FetchError):
            raise value
        return value


def make_transcript(video_id, lines, language_code="en", generated=False):
    snippets = [Snippet(text=t, start=i * 3.0, duration=2.5) for i, t in enumerate(lines)]
    return Transcript(
        video_id=video_id,
        language="English" if language_code == "en" else language_code,
        language_code=language_code,
        is_generated=generated,
        snippets=snippets,
    )


def no_meta(url):
    return VideoMeta()


def no_sleep(seconds):
    return None
