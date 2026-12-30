"""Fetch public YouTube transcripts.

This module wraps the open-source `youtube-transcript-api` package. It only
reads captions that YouTube shows publicly for a video. It never signs in,
and it has no support for paid or login-only course platforms.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol, Sequence

from .cleaner import Snippet


@dataclass
class Transcript:
    video_id: str
    language: str
    language_code: str
    is_generated: bool
    snippets: list[Snippet] = field(default_factory=list)
    translated_from: str = ""


class FetchError(Exception):
    """A transcript could not be fetched.

    `kind` is a short machine-readable reason, and `retryable` says whether
    trying again later might work.
    """

    def __init__(self, kind: str, message: str, retryable: bool = False):
        super().__init__(message)
        self.kind = kind
        self.retryable = retryable


class TranscriptFetcher(Protocol):
    def fetch(
        self,
        video_id: str,
        languages: Sequence[str],
        translate_to: str | None = None,
        any_language: bool = False,
    ) -> Transcript: ...


_NON_RETRYABLE = {
    "TranscriptsDisabled": "transcripts_disabled",
    "NoTranscriptFound": "no_transcript",
    "VideoUnavailable": "video_unavailable",
    "InvalidVideoId": "invalid_video_id",
    "AgeRestricted": "age_restricted",
    "VideoUnplayable": "video_unplayable",
    "NotTranslatable": "not_translatable",
    "TranslationLanguageNotAvailable": "translation_unavailable",
    "PoTokenRequired": "po_token_required",
}
_RETRYABLE = {
    "RequestBlocked": "request_blocked",
    "IpBlocked": "ip_blocked",
    "YouTubeRequestFailed": "request_failed",
    "YouTubeDataUnparsable": "data_unparsable",
}


def classify_exception(exc: BaseException) -> FetchError:
    """Turn a library or network exception into a FetchError."""
    if isinstance(exc, FetchError):
        return exc
    for klass in type(exc).__mro__:
        name = klass.__name__
        if name in _NON_RETRYABLE:
            return FetchError(_NON_RETRYABLE[name], _short(exc), retryable=False)
        if name in _RETRYABLE:
            return FetchError(_RETRYABLE[name], _short(exc), retryable=True)
        if name in ("ConnectionError", "Timeout", "ReadTimeout", "ConnectTimeout", "TimeoutError"):
            return FetchError("network", _short(exc), retryable=True)
    return FetchError("unknown", _short(exc), retryable=False)


def _short(exc: BaseException, limit: int = 300) -> str:
    text = " ".join(str(exc).split())
    if not text:
        text = type(exc).__name__
    return text if len(text) <= limit else text[: limit - 3] + "..."


class YouTubeFetcher:
    """Fetcher backed by `youtube-transcript-api` (version 1.x)."""

    def __init__(self, api=None):
        if api is None:
            try:
                from youtube_transcript_api import YouTubeTranscriptApi
            except ImportError as exc:  # pragma: no cover - depends on install
                raise RuntimeError(
                    "youtube-transcript-api is not installed. "
                    "Run: pip install youtube-transcript-api"
                ) from exc
            api = YouTubeTranscriptApi()
        self._api = api

    def fetch(
        self,
        video_id: str,
        languages: Sequence[str],
        translate_to: str | None = None,
        any_language: bool = False,
    ) -> Transcript:
        try:
            transcript_list = self._api.list(video_id)
            chosen, translated_from = self._choose(
                transcript_list, list(languages), translate_to, any_language
            )
            fetched = chosen.fetch()
        except Exception as exc:  # noqa: BLE001 - mapped to FetchError
            raise classify_exception(exc) from exc

        snippets = [
            Snippet(text=s.text, start=float(s.start), duration=float(s.duration))
            for s in fetched
        ]
        return Transcript(
            video_id=video_id,
            language=getattr(chosen, "language", ""),
            language_code=getattr(chosen, "language_code", ""),
            is_generated=bool(getattr(chosen, "is_generated", False)),
            snippets=snippets,
            translated_from=translated_from,
        )

    @staticmethod
    def _choose(transcript_list, languages, translate_to, any_language):
        try:
            return transcript_list.find_transcript(languages), ""
        except Exception as exc:  # noqa: BLE001
            if type(exc).__name__ != "NoTranscriptFound":
                raise
            available = list(transcript_list)
            if translate_to:
                for candidate in available:
                    if getattr(candidate, "is_translatable", False):
                        return candidate.translate(translate_to), candidate.language_code
            if any_language and available:
                manual = [t for t in available if not getattr(t, "is_generated", False)]
                return (manual or available)[0], ""
            raise
