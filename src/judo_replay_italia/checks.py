"""Static checks: what the tournament data alone says about its links, without looking at any video.

The findings say *how much* is wrong, not *where*: they size the video search and check its result.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from .tournament import Contest, Tournament, Video, parse_utc

# YouTube's end time is not exact: whole broadcasts come out up to ~17 s *longer* than the video,
# so fewer missing seconds than this are noise.
CUT_NOISE_SECONDS = 20
# Two contests of one mat cannot start closer than this: bowing in and out alone takes longer.
MIN_GAP_SECONDS = 30
# A mat with this share of too-close starts (and at least two) has unreliable times altogether.
CROWDED_SHARE = 0.1


class Kind(Enum):
    CUT = "cut"  # the video lacks seconds of its broadcast
    CROWDED = "crowded"  # a mat's start times are unreliable
    TOO_CLOSE = "too close"  # a contest starts too soon after the previous one
    OUTSIDE = "outside"  # a contest's time falls outside its video
    NO_VIDEO = "no video"  # a mat has contests and no video
    NO_START = "no start"  # a video without its stream start time, so no contest can be placed


@dataclass(frozen=True)
class Finding:
    kind: Kind
    day: int
    mat: int
    video_id: str = ""
    seconds: int = 0  # CUT: seconds missing; TOO_CLOSE: seconds after the previous start
    about: str = ""  # the contest concerned, "white vs blue"

    def __str__(self) -> str:
        where = f"day {self.day} mat {self.mat}" + (f" ({self.video_id})" if self.video_id else "")
        what = {
            Kind.CUT: f"the video lacks {self.seconds} s of the broadcast",
            Kind.CROWDED: "start times unreliable: too many contests start within "
                          f"{MIN_GAP_SECONDS} s of the previous one",
            Kind.TOO_CLOSE: f"{self.about} starts {self.seconds} s after the previous contest",
            Kind.OUTSIDE: f"{self.about} has a time outside the video",
            Kind.NO_VIDEO: "contests but no video",
            Kind.NO_START: "no stream start time, its contests cannot be placed",
        }[self.kind]
        return f"{where}: {what}"


def check(t: Tournament) -> list[Finding]:
    return [*broadcast_cuts(t), *start_gaps(t), *contests_outside(t), *mats_without_video(t)]


def missing_seconds(v: Video) -> int | None:
    """How much shorter the video is than its broadcast; None when YouTube did not say."""
    if v.stream_start is None or v.stream_end is None or not v.duration:
        return None
    return round(v.stream_end - v.stream_start) - v.duration


def broadcast_cuts(t: Tournament) -> list[Finding]:
    out = []
    for v in t.videos:
        if v.stream_start is None:
            out.append(Finding(Kind.NO_START, v.day, v.mat, v.video_id))
        elif (missing := missing_seconds(v)) is not None and missing > CUT_NOISE_SECONDS:
            out.append(Finding(Kind.CUT, v.day, v.mat, v.video_id, missing))
    return out


def start_gaps(t: Tournament) -> list[Finding]:
    """Contests starting too soon after the previous one on their mat; a mat with many is CROWDED."""
    out = []
    for (day, mat), contests in _timed_by_mat(t).items():
        close = []
        for prev, c in zip(contests, contests[1:]):
            gap = round((parse_utc(c.time_utc) - parse_utc(prev.time_utc)).total_seconds())
            if gap < MIN_GAP_SECONDS:
                close.append(Finding(Kind.TOO_CLOSE, day, mat, c.video_id, gap, _names(c)))
        if len(close) >= max(2, CROWDED_SHARE * (len(contests) - 1)):
            out.append(Finding(Kind.CROWDED, day, mat))
        else:
            out.extend(close)
    return out


def contests_outside(t: Tournament) -> list[Finding]:
    started = {v.video_id for v in t.videos if v.stream_start is not None}
    return [Finding(Kind.OUTSIDE, c.day, c.mat, c.video_id, about=_names(c))
            for c in t.contests
            if c.time_utc and c.video_id in started and c.offset is None]


def mats_without_video(t: Tournament) -> list[Finding]:
    filmed = {(v.day, v.mat) for v in t.videos}
    fought = {(c.day, c.mat) for c in t.contests if not c.walkover}
    return [Finding(Kind.NO_VIDEO, day, mat) for day, mat in sorted(fought - filmed)]


def _timed_by_mat(t: Tournament) -> dict[tuple[int, int], list[Contest]]:
    out: dict[tuple[int, int], list[Contest]] = {}
    for c in sorted((c for c in t.contests if c.time_utc and not c.walkover), key=lambda c: c.time_utc):
        out.setdefault((c.day, c.mat), []).append(c)
    return out


def _names(c: Contest) -> str:
    return f"{c.white.name} vs {c.blue.name}"
