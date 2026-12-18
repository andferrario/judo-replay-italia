"""Matching what was read on screen to JudoManager's contests, and timing each contest.

For one day and mat: its contests in JudoManager's order, and what was read in its videos, in
order. Every rule is in design/video-check.md, section 5:

* a frame shows a contest when both surnames and a clock are inside a scoreboard place;
* scoreboard places are learnt per video: where both surnames of many different contests of the
  mat keep appearing with a clock;
* each contest is placed at one run of consecutive sightings, runs following JudoManager's order;
* hajime is when the clock first leaves the full length of the contest's category.

Pure: no network, no OCR.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from statistics import median

from ..tournament import Contest
from .clock import clock
from .names import shows, surname, words
from .ports import TextLine
from .readings import Reading

LEAD_SECONDS = 10  # the link opens this long before hajime
RUN_GAP = 30.0  # seconds without a sighting that still keep a run going (a banner, a replay)
MARGIN = 0.03  # around a learnt place, as a fraction of the picture
MIN_CONTESTS = 5  # different contests that make a place, fewer on a video with few contests


@dataclass(frozen=True)
class Box:
    left: float
    top: float
    right: float
    bottom: float

    @staticmethod
    def of(line: TextLine) -> Box:
        return Box(line.left, line.top, line.left + line.width, line.top + line.height)

    def union(self, other: Box) -> Box:
        return Box(min(self.left, other.left), min(self.top, other.top),
                   max(self.right, other.right), max(self.bottom, other.bottom))

    def grown(self, by: float) -> Box:
        return Box(self.left - by, self.top - by, self.right + by, self.bottom + by)

    def holds(self, line: TextLine) -> bool:
        x, y = line.left + line.width / 2, line.top + line.height / 2
        return self.left <= x <= self.right and self.top <= y <= self.bottom

    def center(self) -> tuple[float, float]:
        return (self.left + self.right) / 2, (self.top + self.bottom) / 2

    def overlap(self, other: Box) -> float:
        """Intersection over union."""
        w = min(self.right, other.right) - max(self.left, other.left)
        h = min(self.bottom, other.bottom) - max(self.top, other.top)
        if w <= 0 or h <= 0:
            return 0.0
        inter = w * h
        return inter / (self._area() + other._area() - inter)

    def _area(self) -> float:
        return (self.right - self.left) * (self.bottom - self.top)


@dataclass(frozen=True)
class Place:
    """Where a scoreboard is drawn on the picture, and where its clock is in it."""

    box: Box
    clock: tuple[float, float]


@dataclass(frozen=True)
class Sighting:
    video: str
    part: int  # which of the mat's videos, in order
    second: float
    clock: int | None  # seconds the scoreboard's clock shows, None when not read


@dataclass
class Run:
    """Consecutive sightings of one contest."""

    contest: int  # its place in JudoManager's order
    sightings: list[Sighting]

    @property
    def video(self) -> str:
        return self.sightings[0].video

    @property
    def part(self) -> int:
        return self.sightings[0].part

    @property
    def first(self) -> float:
        return self.sightings[0].second

    @property
    def last(self) -> float:
        return self.sightings[-1].second


# How a contest's link was found; every one but HAJIME goes in the review page.
HAJIME = "hajime"  # the clock starts in the video: the link opens before it
STARTED = "started"  # first seen with its clock already running: the link opens where it appears
NO_CLOCK = "no_clock"  # seen, but its clock was never read
STOPPED = "clock_still"  # seen, but its clock never left the full length
UNUSUAL = "unusual_length"  # its clock shows more than its category's length
NOT_SEEN = "not_seen"  # never seen: no link


@dataclass
class Timed:
    contest: Contest
    how: str
    video: str = ""
    second: float | None = None  # where the link opens, into ``video``
    hajime: float | None = None
    seen: tuple[float, float] | None = None  # first and last sighting
    clocks: list[tuple[float, int]] = field(default_factory=list)  # the first clocks read, as evidence


@dataclass
class Stray:
    """A run of sightings left out: its contest seen out of JudoManager's order, or twice."""

    contest: Contest
    video: str
    first: float
    last: float


@dataclass
class MatResult:
    day: int
    mat: int
    timed: list[Timed]
    strays: list[Stray]
    places: dict[str, list[Place]]  # per video
    no_scoreboard: list[str]  # videos where no scoreboard place was found


def order(contests: Sequence[Contest]) -> list[Contest]:
    """A mat's contests in JudoManager's order: by start time. Walkovers were not fought."""
    return sorted((c for c in contests if not c.walkover and c.time_utc), key=lambda c: c.time_utc)


def find_runs(contests: Sequence[Contest], videos: Sequence[tuple[str, Sequence[Reading]]]
              ) -> tuple[list[Run], dict[str, list[Place]], list[str]]:
    """Every run of sightings of ``contests`` (in JudoManager's order) in ``videos`` (in order)."""
    names = [(surname(c.white.name), surname(c.blue.name)) for c in contests]
    recognise = _Recogniser({n for pair in names for n in pair})
    runs, places, empty = [], {}, []
    for part, (video_id, readings) in enumerate(videos):
        frames = [r for r in readings if not r.lost]
        found = learn_places(frames, names, recognise)
        places[video_id] = found
        if not found:
            empty.append(video_id)
            continue
        sightings = [(i, Sighting(video_id, part, r.second, clk))
                     for r in frames for i, clk in _shown(r.lines, names, recognise, found)]
        runs += _runs(sightings)
    return runs, places, empty


def learn_places(frames: Sequence[Reading], names: Sequence[tuple[str, str]], recognise: _Recogniser) -> list[Place]:
    """Where this video draws its scoreboards: regions where both surnames of many different
    contests appear with a clock."""
    candidates: list[tuple[Box, tuple[float, float], int]] = []
    for r in frames:
        for i, (white, blue) in enumerate(names):
            w = [x for x in r.lines if recognise(x, white)]
            b = [x for x in r.lines if recognise(x, blue)]
            if not w or not b:
                continue
            region = Box.of(w[0]).union(Box.of(b[0]))
            clocks = [x for x in r.lines if clock(x.text) is not None]
            if not clocks:
                continue
            cx, cy = region.center()
            nearest = min(clocks, key=lambda x: (x.left + x.width / 2 - cx) ** 2 + (x.top + x.height / 2 - cy) ** 2)
            candidates.append((region.union(Box.of(nearest)), Box.of(nearest).center(), i))
    clusters: list[list[tuple[Box, tuple[float, float], int]]] = []
    for cand in candidates:
        home = next((c for c in clusters if c[0][0].overlap(cand[0]) >= 0.5), None)
        if home is None:
            clusters.append([cand])
        else:
            home.append(cand)
    seen = len({i for _, _, i in candidates})
    enough = min(MIN_CONTESTS, max(2, seen // 3))
    places = []
    for cluster in clusters:
        if len({i for _, _, i in cluster}) < enough:
            continue
        box = Box(median(b.left for b, _, _ in cluster), median(b.top for b, _, _ in cluster),
                  median(b.right for b, _, _ in cluster), median(b.bottom for b, _, _ in cluster))
        places.append(Place(box.grown(MARGIN), (median(c[0] for _, c, _ in cluster),
                                                median(c[1] for _, c, _ in cluster))))
    return places


def place_runs(contests: Sequence[Contest], runs: Sequence[Run]) -> tuple[list[Run | None], list[Run]]:
    """One run per contest, or None: runs follow JudoManager's order, one after the other, and
    keep as many sightings as possible. Returns the runs chosen and those left out."""
    ordered = sorted(runs, key=lambda r: (r.part, r.first, r.contest))
    best: list[tuple[int, int]] = []  # per run: most sightings of a chain ending with it, previous run
    for j, run in enumerate(ordered):
        score, previous = len(run.sightings), -1
        for i in range(j):
            before = ordered[i]
            if before.contest < run.contest and _before(before, run) and best[i][0] + len(run.sightings) > score:
                score, previous = best[i][0] + len(run.sightings), i
        best.append((score, previous))
    chosen: list[Run | None] = [None] * len(contests)
    j = max(range(len(ordered)), key=lambda k: best[k][0], default=-1)
    kept = set()
    while j >= 0:
        chosen[ordered[j].contest] = ordered[j]
        kept.add(j)
        j = best[j][1]
    return chosen, [r for k, r in enumerate(ordered) if k not in kept]


def full_lengths(runs: Sequence[tuple[Contest, Run]]) -> dict[tuple[str, str], int]:
    """The clock each category starts from: what most of its contests show when first seen."""
    firsts: dict[tuple[str, str], Counter] = {}
    for c, run in runs:
        first = next((s.clock for s in run.sightings if s.clock is not None), None)
        if first is not None:
            firsts.setdefault((c.age, c.category), Counter())[first] += 1
    return {k: v.most_common(1)[0][0] for k, v in firsts.items()}


def time_contest(c: Contest, run: Run | None, length: int | None) -> Timed:
    """Where ``c``'s link opens, from its run of sightings and its category's full length."""
    if run is None:
        return Timed(c, NOT_SEEN)
    clocks = [(s.second, s.clock) for s in run.sightings if s.clock is not None]
    timed = Timed(c, NO_CLOCK, run.video, run.first, seen=(run.first, run.last), clocks=clocks[:6])
    if not clocks or length is None:
        return timed
    if any(value > length for _, value in clocks[:3]):
        timed.how = UNUSUAL
        return timed
    at_full = next((k for k, (_, value) in enumerate(clocks) if value == length), None)
    if at_full is None:
        timed.how = STARTED
        return timed
    running = next((k for k in range(at_full + 1, len(clocks)) if clocks[k][1] < length), None)
    if running is None:
        timed.how = STOPPED
        return timed
    last_full, (first_running, value) = clocks[running - 1][0], clocks[running]
    # The clock ticks with the time: it shows ``length − k`` k seconds after hajime.
    timed.hajime = max(last_full, first_running - (length - value))
    timed.how = HAJIME
    timed.second = max(0.0, timed.hajime - LEAD_SECONDS)
    timed.clocks = clocks[max(0, running - 2):running + 3]
    return timed


def match_mat(day: int, mat: int, contests: Sequence[Contest],
              videos: Sequence[tuple[str, Sequence[Reading]]]) -> MatResult:
    """Everything for one day and mat: ``contests`` of the mat, ``videos`` its readings in order."""
    ordered = order(contests)
    runs, places, empty = find_runs(ordered, videos)
    chosen, left = place_runs(ordered, runs)
    lengths = full_lengths([(c, r) for c, r in zip(ordered, chosen) if r is not None])
    timed = [time_contest(c, r, lengths.get((c.age, c.category))) for c, r in zip(ordered, chosen)]
    strays = [Stray(ordered[r.contest], r.video, r.first, r.last) for r in left if len(r.sightings) >= 2]
    return MatResult(day, mat, timed, strays, places, empty)


class _Recogniser:
    """Whether a line shows a surname, remembering the answer for lines read again and again."""

    def __init__(self, surnames: set[str]):
        self._surnames = surnames
        self._known: dict[tuple[str, str], bool] = {}

    def __call__(self, line: TextLine, name: str) -> bool:
        key = (line.text, name)
        if key not in self._known:
            self._known[key] = bool(name) and shows(words(line.text), name)
        return self._known[key]


def _shown(lines: Sequence[TextLine], names: Sequence[tuple[str, str]], recognise: _Recogniser,
           places: Sequence[Place]) -> list[tuple[int, int | None]]:
    """The contests this frame shows inside a scoreboard place, each with the clock read there."""
    out = []
    for place in places:
        inside = [x for x in lines if place.box.holds(x)]
        if not inside:
            continue
        clocks = [x for x in inside if clock(x.text) is not None]
        nearest = min(clocks, default=None, key=lambda x: (x.left + x.width / 2 - place.clock[0]) ** 2
                      + (x.top + x.height / 2 - place.clock[1]) ** 2)
        for i, (white, blue) in enumerate(names):
            if any(recognise(x, white) for x in inside) and any(recognise(x, blue) for x in inside):
                out.append((i, clock(nearest.text) if nearest else None))
    return out


def _runs(sightings: Sequence[tuple[int, Sighting]]) -> list[Run]:
    """Sightings of one video, in time order, cut into runs: a run ends when another contest is
    seen, or after ``RUN_GAP`` seconds without its own."""
    runs: list[Run] = []
    open_runs: dict[int, Run] = {}
    for i, s in sightings:
        run = open_runs.get(i)
        others_since = run is not None and any(o is not run and o.last > run.last for o in open_runs.values())
        if run is None or s.second - run.last > RUN_GAP or others_since:
            run = Run(i, [])
            runs.append(run)
            open_runs[i] = run
        run.sightings.append(s)
    return runs


def _before(a: Run, b: Run) -> bool:
    """Whether run ``a`` ends before run ``b`` starts: in an earlier video, or earlier in the same."""
    return a.part < b.part or (a.part == b.part and a.last < b.first)
