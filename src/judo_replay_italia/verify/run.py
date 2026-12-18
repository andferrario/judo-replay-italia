"""Checking one video of a tournament: its contests, where they are, what to correct."""
from __future__ import annotations

from ..checks import missing_seconds
from ..tournament import Tournament, Video, parse_utc
from .decide import Decision, decide
from .ports import Viewer
from .search import Progress, Target, find_starts


def targets_of(t: Tournament, video: Video) -> list[Target]:
    """The contests JudoManager places in this video, in its order, with their expected second."""
    if video.stream_start is None:
        return []
    timed = sorted((c for c in t.contests if c.video_id == video.video_id and c.time_utc and not c.walkover),
                   key=lambda c: c.time_utc)
    # Truncated as the links are (``offset_in_video``), so a shift "from" a contest includes it.
    return [Target(c, int(parse_utc(c.time_utc).timestamp() - video.stream_start)) for c in timed]


def verify_video(t: Tournament, video: Video, viewer: Viewer,
                 progress: Progress = lambda step, number, total: None) -> Decision:
    return decide(video, find_starts(targets_of(t, video), viewer, progress), missing_seconds(video))
