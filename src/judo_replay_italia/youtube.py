"""When a YouTube live stream started, to turn wall-clock contest times into video offsets."""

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


def stream_info(video_id: str) -> StreamInfo:
    try:
        return _from_yt_dlp(video_id)
    except yt_dlp.utils.DownloadError:
        # yt-dlp cannot read some streams (seen with "made for kids" ones: "This video is not
        # available") that play fine; their watch page still says when the stream started.
        return _from_watch_page(video_id)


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


def _from_watch_page(video_id: str) -> StreamInfo:
    html = requests.get(f"https://www.youtube.com/watch?v={video_id}", timeout=60,
                        headers={"Accept-Language": "en"}).text
    marker = "ytInitialPlayerResponse = "
    at = html.find(marker)
    if at < 0:
        raise RuntimeError(f"cannot read video {video_id}: no player data in its page")
    player, _ = json.JSONDecoder().raw_decode(html, at + len(marker))
    if (player.get("playabilityStatus") or {}).get("status") != "OK":
        raise RuntimeError(f"cannot read video {video_id}: {player.get('playabilityStatus')}")
    details = player.get("videoDetails") or {}
    live = (player.get("microformat") or {}).get("playerMicroformatRenderer", {}).get("liveBroadcastDetails") or {}
    start = live.get("startTimestamp")
    return StreamInfo(
        video_id=video_id,
        title=details.get("title") or video_id,
        start=datetime.fromisoformat(start).timestamp() if start else None,
        duration=int(details.get("lengthSeconds") or 0),
    )
