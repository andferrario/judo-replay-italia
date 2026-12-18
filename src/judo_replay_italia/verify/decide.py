"""From where contests were found to corrections, in the same format as the hand ones.

A contest found a little *later* than expected is fine: its link opens a bit early. One found
*earlier* has a link that misses its start. Runs of contests off by the same amount are a
broadcast cut and become one shift, by what most of them are off; a contest off on its own, or
further off than the rest of its run, gets its own start. A contest whose start the broadcast
lost, cut into while under way, gets a start where it appears.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..corrections import moment
from ..tournament import LEAD_SECONDS, Video
from .names import surname_of
from .search import Sighting

EARLY_OK = 15  # seconds a contest may be found after its expected second without a correction
LATE_OK = 2  # seconds it may be found before
MIN_RUN = 2  # contests in a row, off by the same amount, that make a shift
CUT_NOISE_SECONDS = 20  # shifts and the static check may disagree by this much
EXAMPLES = 3  # contests quoted as evidence of a shift


@dataclass
class Decision:
    video: Video
    sightings: list[Sighting] = field(default_factory=list)  # every contest, in JudoManager's order
    corrections: list[dict] = field(default_factory=list)  # shifts first, then starts
    confirmed: int = 0  # contests found where expected
    missing: list[Sighting] = field(default_factory=list)  # contests not found
    anomalies: list[str] = field(default_factory=list)


def decide(video: Video, sightings: list[Sighting], missing_seconds: int | None) -> Decision:
    d = Decision(video, sightings, missing=[s for s in sightings if s.start is None and not s.cut_in])
    found = [s for s in sightings if s.start is not None]
    shifts, starts, level, i = [], [], 0, 0
    while i < len(found):
        if _fine(found[i].delta - level):
            d.confirmed += 1
            i += 1
            continue
        run = _run(found, i, level)
        if len(run) >= MIN_RUN:
            new_level = _most_of(run)
            along = [s for s in run if _fine(s.delta - new_level)]
            shifts.append(_shift(video, along, level, new_level))
            starts += [_start(video, s) for s in run if s not in along]
            level = new_level
            i += len(run)
        else:
            starts.append(_start(video, found[i]))
            i += 1
    starts += [_cut_in(video, s) for s in sightings if s.cut_in]
    d.corrections = shifts + starts
    if missing_seconds is not None and abs(-level - missing_seconds) > CUT_NOISE_SECONDS:
        d.anomalies.append(f"the shifts found add up to {-level} s, but the video lacks {missing_seconds} s")
    return d


def _most_of(run: list[Sighting]) -> int:
    """How much most contests of a run are off: the median, the earlier of the two middle ones
    when they are even, so that half the run at least is not late."""
    deltas = sorted(s.delta for s in run)
    return deltas[(len(deltas) - 1) // 2]


def _fine(residual: int) -> bool:
    return -LATE_OK <= residual <= EARLY_OK


def _run(found: list[Sighting], i: int, level: int) -> list[Sighting]:
    """Consecutive contests from ``i`` that are off, all by about the same amount."""
    run: list[Sighting] = []
    for s in found[i:]:
        deltas = [r.delta for r in run] + [s.delta]
        if _fine(s.delta - level) or max(deltas) - min(deltas) > EARLY_OK + LATE_OK:
            break
        run.append(s)
    return run


def _shift(video: Video, run: list[Sighting], level: int, new_level: int) -> dict:
    """``level``: how much earlier contests already are when the run begins, by the shifts before
    it. Those apply first, so this shift starts from where they moved its first contest."""
    first, shift = run[0].target, new_level - level
    return {
        "day": video.day, "mat": video.mat, "video": video.video_id,
        "from": moment(max(0, first.expected + level - LEAD_SECONDS)), "shift": shift,
        "why": f"verify: {len(run)} contests in a row start {abs(shift)} s "
               f"{'before' if shift < 0 else 'after'} their time",
        "seen": [_seen(s) for s in run[:EXAMPLES]],
    }


def _start(video: Video, s: Sighting) -> dict:
    c = s.target.contest
    return {
        "white": c.white.name, "blue": c.blue.name, "round": c.round, "video": video.video_id,
        "start": moment(max(0, s.start - LEAD_SECONDS)),
        "why": f"verify: found {s.delta:+d} s from its time",
        "seen": [_seen(s)],
    }


def _cut_in(video: Video, s: Sighting) -> dict:
    """A contest whose start the broadcast lost: its link opens where it appears."""
    assert s.board is not None
    c = s.target.contest
    return {
        "white": c.white.name, "blue": c.blue.name, "round": c.round, "video": video.video_id,
        "start": moment(s.board),
        "why": "verify: its start is not in the video, which was cut; it appears under way here",
        "seen": [_seen(s)],
    }


def _seen(s: Sighting) -> dict:
    c = s.target.contest
    read = " · ".join(s.evidence.lines) if s.evidence else ""
    return {"contest": f"{surname_of(c.white.name)} vs {surname_of(c.blue.name)}",
            "at": moment(s.start if s.start is not None else s.board), "read": read}
