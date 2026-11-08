"""When a YouTube live stream started, to turn wall-clock contest times into video offsets."""

from __future__ import annotations

from dataclasses import dataclass

import yt_dlp


@dataclass
class StreamInfo:
    video_id: str
    title: str
    start: float | None  # UTC timestamp of the first frame of the recording
    duration: int


def stream_info(video_id: str) -> StreamInfo:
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
