"""What a tournament's saved data alone say about its links, without opening any video.

Run before reading or checking a tournament (design/timing-methods.md): the findings tell which
mats need care and which method suits each, and the review page shows them first.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from .tournament import Contest, Tournament, Video, parse_utc

# YouTube's end time of a broadcast is off by up to ~17 s, so fewer missing seconds are noise.
GAP_NOISE = 20
# A contest never starts this soon after the previous one of its mat: bowing in and out alone take longer.
MIN_GAP = 30
# A mat with this share of starts that soon (and at least two) has unreliable times altogether.
UNRELIABLE_SHARE = 0.1


class Kind(Enum):
    GAP = "gap"  # the video lacks seconds of its broadcast
    UNRELIABLE = "unreliable times"  # JudoManager's start times of a mat cannot be trusted
    OUTSIDE = "outside the video"  # contests whose times fall before or after their video
    NO_VIDEO = "no video"  # a mat has contests and no video
    NO_START = "no stream start"  # a video without its start time: none of its contests can be placed


@dataclass(frozen=True)
class Finding:
    kind: Kind
    day: int
    mat: int
    video_id: str = ""
    seconds: int = 0  # GAP: seconds missing; UNRELIABLE, OUTSIDE: how many contests

    def __str__(self) -> str:
        what = {
            Kind.GAP: f"the video lacks {self.seconds} s of its broadcast",
            Kind.UNRELIABLE: f"{self.seconds} contests start less than {MIN_GAP} s after the one before: "
                             "JudoManager's times cannot guide the reading",
            Kind.OUTSIDE: (f"{self.seconds} contests have a time" if self.seconds > 1 else "a contest has a time")
                          + " outside the video",
            Kind.NO_VIDEO: "contests but no video",
            Kind.NO_START: "no stream start time: its contests cannot be placed",
        }[self.kind]
        return f"day {self.day} mat {self.mat}" + (f" ({self.video_id})" if self.video_id else "") + f": {what}"


def check(t: Tournament) -> list[Finding]:
    findings = [*_gaps(t.videos), *_unreliable(t.contests), *_outside(t), *_without_video(t)]
    return sorted(findings, key=lambda f: (f.day, f.mat))


def suggested_plan(findings: list[Finding], day: int, mat: int) -> str:
    """The reading plan that suits a mat: ``wide`` where JudoManager's times are unreliable,
    ``guided`` otherwise (it finds gaps by itself)."""
    return "wide" if any(f.kind is Kind.UNRELIABLE and (f.day, f.mat) == (day, mat) for f in findings) else "guided"


def missing_seconds(v: Video) -> int | None:
    """How much shorter the video is than its broadcast; None when YouTube did not say."""
    if v.stream_start is None or v.stream_end is None or not v.duration:
        return None
    return round(v.stream_end - v.stream_start) - v.duration


def _gaps(videos: list[Video]) -> list[Finding]:
    out = []
    for v in videos:
        if v.stream_start is None:
            out.append(Finding(Kind.NO_START, v.day, v.mat, v.video_id))
        elif (missing := missing_seconds(v)) is not None and missing > GAP_NOISE:
            out.append(Finding(Kind.GAP, v.day, v.mat, v.video_id, missing))
    return out


def _unreliable(contests: list[Contest]) -> list[Finding]:
    by_mat: dict[tuple[int, int], list[Contest]] = {}
    for c in sorted((c for c in contests if c.time_utc and not c.walkover), key=lambda c: c.time_utc):
        by_mat.setdefault((c.day, c.mat), []).append(c)
    out = []
    for (day, mat), timed in by_mat.items():
        close = sum((parse_utc(c.time_utc) - parse_utc(p.time_utc)).total_seconds() < MIN_GAP
                    for p, c in zip(timed, timed[1:]))
        if close >= max(2, UNRELIABLE_SHARE * (len(timed) - 1)):
            out.append(Finding(Kind.UNRELIABLE, day, mat, seconds=close))
    return out


def _outside(t: Tournament) -> list[Finding]:
    started = {v.video_id for v in t.videos if v.stream_start is not None}
    count: dict[tuple[int, int, str], int] = {}
    for c in t.contests:
        if c.time_utc and not c.walkover and c.video_id in started and c.offset is None:
            count[(c.day, c.mat, c.video_id)] = count.get((c.day, c.mat, c.video_id), 0) + 1
    return [Finding(Kind.OUTSIDE, day, mat, video, n) for (day, mat, video), n in count.items()]


def _without_video(t: Tournament) -> list[Finding]:
    filmed = {(v.day, v.mat) for v in t.videos}
    fought = {(c.day, c.mat) for c in t.contests if not c.walkover}
    return [Finding(Kind.NO_VIDEO, day, mat) for day, mat in sorted(fought - filmed)]
