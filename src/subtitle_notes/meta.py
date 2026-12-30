"""Look up a video's title and channel through YouTube's public oEmbed endpoint."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

from . import __version__

OEMBED_URL = "https://www.youtube.com/oembed"
USER_AGENT = f"subtitle-notes/{__version__}"


@dataclass
class VideoMeta:
    title: str = ""
    channel: str = ""


def fetch_meta(video_url: str, timeout: float = 10.0) -> VideoMeta:
    """Return the title and channel name, or an empty VideoMeta on any failure."""
    query = urllib.parse.urlencode({"url": video_url, "format": "json"})
    request = urllib.request.Request(
        f"{OEMBED_URL}?{query}", headers={"User-Agent": USER_AGENT}
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return VideoMeta()
    return VideoMeta(
        title=str(data.get("title") or ""),
        channel=str(data.get("author_name") or ""),
    )
