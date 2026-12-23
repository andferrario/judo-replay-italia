"""Which pictures of a mat's videos to read: less than all of them (design/timing-methods.md).

A plan reads through ``look``: given a video and the seconds of some of its pictures, it reads
them (or finds them already read) and returns them. It sees what was read and decides what next.
Two plans, both per day and mat:

* ``guided``: around each contest's start expected from JudoManager, widening where it is not;
* ``wide_fine``: one picture every ``WIDE`` seconds, then densely around each contest found.

Neither decides any start: ``match`` does, on whatever was read, as with a whole reading.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from ..tournament import Contest
from .clock import clock
from .match import match_mat, order
from .names import shows, surname, words
from .readings import Reading

Look = Callable[[str, Sequence[float]], list[Reading]]

WIDE = 30.0  # seconds between two pictures where nothing is expected
BEFORE, AFTER = 15.0, 30.0  # read densely this long around a contest's expected start
WIDER = (600.0, 1800.0)  # then widen to these, before the whole video
BOARD_GAP = 40.0  # back from where the names were found: a board hidden longer than this was another passage
CLOCK_WAIT = 180.0  # past where the board appeared, read on until its clock runs, at most this long
RUNNING = 3  # pictures with the clock running read past its start: one misread clock is outvoted
PASSAGES = 3  # passages of a contest's board looked at, when the first ones never see its clock run


@dataclass(frozen=True)
class MatVideo:
    video_id: str
    seconds: list[float]  # the second of each of its pictures, in order: one per segment


def label(plan: Callable) -> str | None:
    """The method label of a plan, with the parameter that changes what it finds (design/timing-methods.md,
    "Method labels"); None for a plan that has none."""
    return {guided: "SCAN_GUIDED_JM", wide_fine: f"SCAN_WIDE_{WIDE:g}"}.get(plan)


def guided(contests: Sequence[Contest], videos: Sequence[MatVideo], look: Look) -> None:
    """For each contest in JudoManager's order: read around where JudoManager and the shift
    measured on the contest before put it; widen until both names are on screen; read back to
    where the board appeared and on until its clock runs. A passage whose clock never runs (the
    board shown before the contest) is passed: the search goes on after it."""
    by_id = {v.video_id: v for v in videos}
    shift = 0.0
    for c in order(contests):
        pair = (surname(c.white.name), surname(c.blue.name))
        video = by_id.get(c.video_id)
        expected = None if video is None or c.offset is None else c.offset + shift
        found = _search(pair, video, expected, videos, look)
        for _ in range(PASSAGES):
            if found is None:
                break
            v, appeared = found
            ran = _until_clock_runs(v, appeared, pair, look)
            if v is video and c.offset is not None:
                shift = appeared - c.offset
            if ran:
                break
            later = _every(v, appeared + CLOCK_WAIT, appeared + CLOCK_WAIT + WIDER[0])
            hit = next((r.second for r in look(v.video_id, later) if _shows(r, pair)), None)
            found = None if hit is None else (v, _appeared(v, hit, pair, look))


def _search(pair: tuple[str, str], video: MatVideo | None, expected: float | None,
            videos: Sequence[MatVideo], look: Look) -> tuple[MatVideo, float] | None:
    """Where the board of ``pair`` first appears: around ``expected`` in ``video`` first."""
    tries: list[tuple[MatVideo, list[float]]] = []
    if video is not None and expected is not None:
        tries.append((video, _between(video, expected - BEFORE, expected + AFTER)))
        tries += [(video, _every(video, expected - r, expected + r)) for r in WIDER]
    tries += [(v, _every(v, float("-inf"), float("inf"))) for v in videos]
    for v, seconds in tries:
        hit = next((r.second for r in look(v.video_id, seconds) if _shows(r, pair)), None)
        if hit is not None:
            return v, _appeared(v, hit, pair, look)
    return None


def _appeared(video: MatVideo, hit: float, pair: tuple[str, str], look: Look) -> float:
    """Back from ``hit``, picture by picture, to the first that shows ``pair``: past pictures
    without it too (a board is hidden now and then), until ``BOARD_GAP`` seconds show none."""
    first = i = video.seconds.index(hit)
    while i > 0 and video.seconds[first] - video.seconds[i - 1] <= BOARD_GAP:
        i -= 1
        if any(_shows(r, pair) for r in look(video.video_id, [video.seconds[i]])):
            first = i
    return video.seconds[first]


def _until_clock_runs(video: MatVideo, appeared: float, pair: tuple[str, str], look: Look,
                      last: float | None = None) -> bool:
    """On from where the board appeared, picture by picture, until a picture showing ``pair``
    has its largest clock below the first one read, ``RUNNING`` times: the contest has started.
    At most until ``last``, by default ``CLOCK_WAIT`` on. Whether the clock was seen running."""
    full, running = None, 0
    for second in _between(video, appeared, appeared + CLOCK_WAIT if last is None else last):
        for r in look(video.video_id, [second]):
            clocks = [c for c in (clock(x.text) for x in r.lines) if c is not None]
            if not clocks or not _shows(r, pair):
                continue
            if full is None:
                full = max(clocks)
            elif max(clocks) < full:
                running += 1
                if running == RUNNING:
                    return True
    return running > 0


def wide_fine(contests: Sequence[Contest], videos: Sequence[MatVideo], look: Look) -> None:
    """One picture every ``WIDE`` seconds of every video; then, for each contest the matcher finds
    there, back to where its board appeared and on until its clock runs, as ``guided`` does, as
    far as the board was seen."""
    seen = [(v.video_id, look(v.video_id, _every(v, float("-inf"), float("inf")))) for v in videos]
    by_id = {v.video_id: v for v in videos}
    for t in match_mat(0, 0, contests, seen).timed:
        if t.seen:
            v, pair = by_id[t.video], (surname(t.contest.white.name), surname(t.contest.blue.name))
            appeared = _appeared(v, t.seen[0], pair, look)
            _until_clock_runs(v, appeared, pair, look, max(t.seen[1], appeared + CLOCK_WAIT))


def _between(v: MatVideo, first: float, last: float) -> list[float]:
    return [s for s in v.seconds if first <= s <= last]


def _every(v: MatVideo, first: float, last: float) -> list[float]:
    """One picture every ``WIDE`` seconds between ``first`` and ``last``."""
    out: list[float] = []
    for s in _between(v, first, last):
        if not out or s - out[-1] >= WIDE:
            out.append(s)
    return out


def _shows(r: Reading, pair: tuple[str, str]) -> bool:
    """Whether a picture shows both names, anywhere on it."""
    lines = [words(x.text) for x in r.lines]
    return all(any(shows(w, name) for w in lines) for name in pair if name)
