"""Finding where each contest of one video starts: the first second its clock runs.

That is the moment JudoManager records (hajime), so where its time is right the two agree.

1. Thumbnails of the whole video suggest where each contest's scoreboard appears.
2. Contests they do not place are searched around their expected second, between the neighbours.
3. Every suggestion is confirmed and refined on sharp frames: thumbnails never decide alone.
   Small scoreboards often blur one name, so one surname is enough when no other contest near
   in time has that athlete; otherwise both are needed.
4. From the second the scoreboard appears, frames go forward to the second its clock starts.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, replace

from ..tournament import Contest
from .clock import clocks, full_time, running
from .names import shows, surname_of
from .ports import Reading, Viewer

Progress = Callable[[str, int, int], None]  # step, contest number (from 1), contests

STEP_SECONDS = 10  # between frames when probing a stretch of video
REACH_SECONDS = 600  # how far from its expected second a contest is searched without thumbnails
MIN_GAP_SECONDS = 30  # a contest starts at least this long after the previous one
AMBIGUITY_SECONDS = 1800  # an athlete fighting again within this time needs both names to be told apart
CONFIRM_DELAYS = (0, 3, 6)  # frames tried after a thumbnail's second to confirm it
MISSES_ALLOWED = 3  # probes in a row without the names before deciding the scoreboard was not there yet
STILL_ON_SCREEN_DELAYS = (0, 5, 10, 15)  # frames after hajime where the names must be seen again
CLOCK_STEP_SECONDS = 10  # between frames while waiting for the clock to start
CLOCK_WAIT_SECONDS = 180  # how long after the scoreboard appears the clock may start
CLOCK_SLACK_SECONDS = 2  # a clock may read this much lower than the time elapsed allows


@dataclass(frozen=True)
class Target:
    contest: Contest
    expected: int  # second of the video where JudoManager's time puts the start
    alone: frozenset[str] = frozenset()  # surnames that identify the contest on their own

    def on_screen(self, lines: tuple[str, ...]) -> bool:
        return self.both_on_screen(lines) or any(shows(lines, name) for name in self.alone)

    def both_on_screen(self, lines: tuple[str, ...]) -> bool:
        return all(shows(lines, surname_of(a.name)) for a in (self.contest.white, self.contest.blue))


@dataclass(frozen=True)
class Sighting:
    target: Target
    start: int | None  # first second the contest's clock runs; None when not found
    evidence: Reading | None = None  # the frame read at that second
    board: int | None = None  # a second its scoreboard is first seen, within STEP_SECONDS (exact when no clock is read)
    length: int | None = None  # the contest's length, read on its clock before it started
    cut_in: bool = False  # its start is not in the video: it appears under way, right after another contest

    @property
    def delta(self) -> int:
        """Seconds between where the contest is and where it was expected (negative: earlier)."""
        assert self.start is not None
        return self.start - self.target.expected


def find_starts(targets: list[Target], viewer: Viewer, progress: Progress = lambda step, number, total: None
                ) -> list[Sighting]:
    """``targets`` in JudoManager's order; the sightings come back in the same order. ``progress``
    hears which contest is being searched for, then which is being timed."""
    targets = _with_distinctive_names(targets)
    frames = _Frames(viewer)
    suggested = _from_thumbnails(targets, viewer.thumbnails())
    hits = [_confirm(t, s, frames) if s is not None else None for t, s in zip(targets, suggested)]
    for i, t in enumerate(targets):
        progress("searching", i + 1, len(targets))
        if hits[i] is None:
            hits[i] = _probe(t, frames, *_bounds(hits, i, viewer.duration))
    sightings, floor = [], 0
    for i, (t, hit) in enumerate(zip(targets, hits)):
        progress("timing", i + 1, len(targets))
        if hit is None:
            sightings.append(Sighting(t, None))
            continue
        before, seen = _first_seen(t, frames, hit, floor)
        start, length = _clock_start(frames, seen, before)
        if length is None:  # no whole minute read: the clock may have started before ``seen``
            seen = _first_second(t, frames, before, seen)
            start, length = _clock_start(frames, seen, before)
        if start is not None and not _still_on_screen(t, frames, start):
            start = None  # the clock that started belongs to the next contest
        if start is None and length is None and _cut_in(frames, seen):
            sightings.append(Sighting(t, None, frames.at(seen), seen, cut_in=True))
        else:
            sightings.append(Sighting(t, start, frames.at(start) if start is not None else None, seen, length))
        floor = seen + 1
    return _usual_length_only(sightings)


def _still_on_screen(t: Target, frames: _Frames, start: int) -> bool:
    return any(frames.shows(t, start + d) for d in STILL_ON_SCREEN_DELAYS)


def _usual_length_only(sightings: list[Sighting]) -> list[Sighting]:
    """Drop the starts read on a clock of an unusual length: a scoreboard first seen with the
    contest under way can show a whole minute left (3:00) and pass for one that has not begun."""
    usual = Counter(s.length for s in sightings if s.start is not None).most_common(1)
    if not usual:
        return sightings
    return [s if s.start is None or s.length == usual[0][0] else replace(s, start=None, evidence=None)
            for s in sightings]


def _with_distinctive_names(targets: list[Target]) -> list[Target]:
    out = []
    for t in targets:
        nearby = {surname_of(a.name) for o in targets if o is not t
                  and abs(o.expected - t.expected) <= AMBIGUITY_SECONDS for a in (o.contest.white, o.contest.blue)}
        own = {surname_of(t.contest.white.name), surname_of(t.contest.blue.name)}
        out.append(replace(t, alone=frozenset(own - nearby)))
    return out


def _from_thumbnails(targets: list[Target], thumbs: list[Reading]) -> list[int | None]:
    """For each contest, the first thumbnail of a run showing it, nearest its expected second
    and after the previous contest's; runs showing both names before those showing one."""
    out: list[int | None] = []
    after = -1.0
    for t in targets:
        both = [th.second for th in thumbs if t.both_on_screen(th.lines)]
        one = [th.second for th in thumbs
               if abs(th.second - t.expected) <= AMBIGUITY_SECONDS and t.on_screen(th.lines)]
        best = None
        for showing in (both, one):
            later = [s for s in _run_starts(showing, thumbs) if s > after]
            best = min(later, key=lambda s: abs(s - t.expected), default=None)
            if best is not None:
                break
        out.append(None if best is None else int(best))
        if best is not None:
            after = best
    return out


def _run_starts(seconds: list[float], thumbs: list[Reading]) -> list[float]:
    """Seconds whose previous thumbnail does not show the same contest."""
    shown = set(seconds)
    previous = {b.second: a.second for a, b in zip(thumbs, thumbs[1:])}
    return [s for s in seconds if previous.get(s) not in shown]


def _confirm(t: Target, second: int, frames: _Frames) -> int | None:
    for d in CONFIRM_DELAYS:
        if frames.shows(t, second + d):
            return second + d
    return None


def _bounds(hits: list[int | None], i: int, duration: int) -> tuple[int, int]:
    before = next((h for h in reversed(hits[:i]) if h is not None), None)
    after = next((h for h in hits[i + 1:] if h is not None), None)
    low = before + MIN_GAP_SECONDS if before is not None else 0
    high = after - MIN_GAP_SECONDS if after is not None else duration - 1
    return low, high


def _probe(t: Target, frames: _Frames, low: int, high: int) -> int | None:
    """Frames every STEP_SECONDS, outwards from the expected second, within the bounds."""
    for k in range(REACH_SECONDS // STEP_SECONDS + 1):
        around = (t.expected + k * STEP_SECONDS, t.expected - k * STEP_SECONDS)
        for second in around[:1] if k == 0 else around:
            if low <= second <= high and frames.shows(t, second):
                return second
    return None


def _first_seen(t: Target, frames: _Frames, hit: int, floor: int) -> tuple[int, int]:
    """Go back from a second showing the contest to the first probe that does: that second, and
    the one before, which does not. The scoreboard appeared between the two.

    A name hidden for a moment (a result banner, a replay) does not end the contest: going back
    stops only after MISSES_ALLOWED probes in a row without it."""
    probe, misses = hit - STEP_SECONDS, 0
    while probe >= floor and misses < MISSES_ALLOWED:
        if frames.shows(t, probe):
            hit, misses = probe, 0
        else:
            misses += 1
        probe -= STEP_SECONDS
    return max(hit - STEP_SECONDS, floor - 1), hit


def _first_second(t: Target, frames: _Frames, before: int, hit: int) -> int:
    """The first second showing the contest, between one that does not and one that does."""
    while hit - before > 1:
        mid = (hit + before) // 2
        if frames.shows(t, mid):
            hit = mid
        else:
            before = mid
    return hit


def _clock_start(frames: _Frames, seen: int, appeared: int) -> tuple[int | None, int | None]:
    """The first second the clock runs, going forward from a second showing the scoreboard, and
    the contest's length read on it; the scoreboard ``appeared`` after that second. Small clocks
    are not read in every frame: those are skipped. Once the clock is seen running, the time it
    shows says how far back it started at most, so the search jumps there."""
    end = min(seen + CLOCK_WAIT_SECONDS + 1, frames.duration)
    seconds = list(range(seen, end, CLOCK_STEP_SECONDS))
    read = next((frames.at(s).lines for s in seconds if clocks(frames.at(s).lines)), None)
    full = full_time(read) if read else None
    if full is None:
        return None, None  # no clock, or the contest was already under way

    def since(second: int) -> int:
        return second - appeared + CLOCK_SLACK_SECONDS

    def started(second: int) -> bool | None:
        lines = frames.at(second).lines
        if running(lines, full, since(second)):
            return True
        return False if full in clocks(lines) else None

    before = seen
    for second in seconds[1:]:
        state = started(second)
        if state:
            # The clock stops in breaks, so it shows no more time gone than has gone: it started
            # by ``second - gone`` at the latest.
            gone = min(full - c for c in clocks(frames.at(second).lines) if full - since(second) <= c < full)
            latest = second - gone + 1
            if before < latest < second and started(latest):
                second = latest
            return _first_started(before, second, started) - 1, full  # a second less a second after
        if state is False:
            before = second
    return None, full


def _cut_in(frames: _Frames, board: int) -> bool:
    """The broadcast was cut into this contest: when its scoreboard appears its clock has already
    run, and a second before the screen showed another clock, of the contest before."""
    now = clocks(frames.at(board).lines)
    before = clocks(frames.at(board - 1).lines) if board > 0 else []
    under_way = bool(now) and full_time(frames.at(board).lines) is None
    same_clock = any(c <= b <= c + CLOCK_SLACK_SECONDS for c in now for b in before)
    return under_way and bool(before) and not same_clock


def _first_started(before: int, after: int, started) -> int:
    """Bisect between a second before the clock starts and one after, skipping unread clocks."""
    while after - before > 1:
        mid = (before + after) // 2
        read = next(((x, state) for x in range(mid, after) if (state := started(x)) is not None), None)
        if read is None:
            break  # nothing readable left between them: ``after`` is as close as it gets
        x, state = read
        before, after = (before, x) if state else (x, after)
    return after


class _Frames:
    """Frames read once each, however often the search asks."""

    def __init__(self, viewer: Viewer):
        self._viewer = viewer
        self._read: dict[int, Reading] = {}
        self.duration = viewer.duration

    def at(self, second: int) -> Reading:
        if second not in self._read:
            self._read[second] = self._viewer.frame(second)
        return self._read[second]

    def shows(self, t: Target, second: int) -> bool:
        return 0 <= second < self._viewer.duration and t.on_screen(self.at(second).lines)
