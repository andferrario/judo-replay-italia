"""When a YouTube live stream started and ended, to turn wall-clock contest times into video offsets."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime

import requests
import yt_dlp


@dataclass
class StreamInfo:
    video_id: str
    title: str
    start: float | None  # UTC timestamp of the first frame of the recording
    duration: int
    end: float | None = None  # UTC timestamp of the end of the broadcast


def stream_info(video_id: str) -> StreamInfo:
    """Start, length and end of a recorded live stream.

    yt-dlp gives the start and the length; only the watch page gives the end, so it is read too.
    End minus start minus length is what the recording lacks: the broadcast was cut for a while.
    """
    try:
        page = _watch_page(video_id)
    except (requests.RequestException, RuntimeError):
        page = None  # yt-dlp may still read it; only the end time is lost
    try:
        info = _from_yt_dlp(video_id)
    except yt_dlp.utils.DownloadError:
        # yt-dlp cannot read some streams (seen with "made for kids" ones: "This video is not
        # available") that play fine; their watch page still says when the stream started.
        if page is None:
            raise
        info = _from_watch_page(video_id, page)
    info.end = _live_time(page, "endTimestamp") if page else None
    return info


def _from_yt_dlp(video_id: str) -> StreamInfo:
    opts = {"quiet": True, "no_warnings": True, "skip_download": True}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False)
    # For a past live stream, release_timestamp is the actual stream start.
    start = info.get("release_timestamp") if info.get("was_live") or info.get("is_live") else None
    return StreamInfo(
        video_id=video_id,
        title=info.get("title") or video_id,
        start=float(start) if start else None,
        duration=int(info.get("duration") or 0),
    )


def _watch_page(video_id: str) -> dict:
    """The player data embedded in the video's watch page."""
    html = requests.get(f"https://www.youtube.com/watch?v={video_id}", timeout=60,
                        headers={"Accept-Language": "en"}).text
    marker = "ytInitialPlayerResponse = "
    at = html.find(marker)
    if at < 0:
        raise RuntimeError(f"cannot read video {video_id}: no player data in its page")
    player, _ = json.JSONDecoder().raw_decode(html, at + len(marker))
    return player


def _from_watch_page(video_id: str, player: dict) -> StreamInfo:
    if (player.get("playabilityStatus") or {}).get("status") != "OK":
        raise RuntimeError(f"cannot read video {video_id}: {player.get('playabilityStatus')}")
    details = player.get("videoDetails") or {}
    return StreamInfo(
        video_id=video_id,
        title=details.get("title") or video_id,
        start=_live_time(player, "startTimestamp"),
        duration=int(details.get("lengthSeconds") or 0),
    )


def _live_time(player: dict, key: str) -> float | None:
    micro = (player.get("microformat") or {}).get("playerMicroformatRenderer") or {}
    value = (micro.get("liveBroadcastDetails") or {}).get(key)
    return datetime.fromisoformat(value).timestamp() if value else None
