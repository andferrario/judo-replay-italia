"""Matching what was read on screen to JudoManager's contests, and timing each contest.

For one day and mat: its contests in JudoManager's order, and what was read in its videos, in
order. Every rule is in docs/video-timing.md, "Matching":

* a frame shows a contest when both surnames and a clock are inside a scoreboard place;
* scoreboard places are learnt per video: where both surnames of many different contests of the
  mat keep appearing with a clock;
* each contest is placed at one run of consecutive sightings, runs following JudoManager's order;
* hajime is when the clock first leaves the full length of the contest's category.

Pure: no network, no OCR.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from statistics import median

from ..tournament import Contest
from .clock import clock
from .names import shows, surname, words
from .ports import TextLine
from .readings import Reading

LEAD_SECONDS = 10  # the link opens this long before hajime
RUN_GAP = 600.0  # seconds without a sighting that still keep a run going: a board hidden by replays, a long golden score
MARGIN = 0.03  # around a learnt place, as a fraction of the picture
MIN_CONTESTS = 5  # different contests that make a place, fewer on a video with few contests
READ_LATE = 5  # seconds gone at the first clock read: past it the board was missing, too late to trust
CLOCK_REACH = 0.3  # how far from the names a scoreboard's clock may be, as a fraction of the picture
WINNER_WAIT = 15.0  # seconds after a run's last sighting its "WINNER" screen may still come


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

    def touches(self, line: TextLine) -> bool:
        """Whether ``line`` crosses the box at all: OCR often joins a name with the club beside it,
        a line that runs out of the board."""
        other = Box.of(line)
        return other.left < self.right and self.left < other.right \
            and other.top < self.bottom and self.top < other.bottom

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
    frames: int = 0  # frames showing a contest there: the broadcast's board shows one in nearly every frame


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
    winner: str | None = None  # "white" or "blue", as the broadcast's "WINNER" screen shows at its end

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
    winner: str | None = None  # "white" or "blue", as shown on the video at the end of the sightings
    clocks: list[tuple[float, int]] = field(default_factory=list)  # the first clocks read, as evidence


@dataclass
class Stray:
    """A run of sightings left out: its contest seen out of JudoManager's order, or twice."""

    contest: Contest
    video: str
    first: float
    last: float
    winner: str | None = None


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
        found_runs = _runs(sightings)
        for run in found_runs:
            run.winner = _winner(frames, run.last, names[run.contest], recognise)
        runs += found_runs
    return runs, places, empty


def _winner(frames: Sequence[Reading], last: float, names: tuple[str, str], recognise: _Recogniser) -> str | None:
    """Who the broadcast names winner just after a run: a frame with "WINNER" and only one of the two."""
    for r in frames:
        if not last - 5 <= r.second <= last + WINNER_WAIT or not any("WINNER" in words(x.text) for x in r.lines):
            continue
        white, blue = (any(recognise(x, n) for x in r.lines) for n in names)
        if white != blue:
            return "white" if white else "blue"
    return None


def learn_places(frames: Sequence[Reading], names: Sequence[tuple[str, str]], recognise: _Recogniser) -> list[Place]:
    """Where this video draws its scoreboards.

    First where both surnames of the same contest appear together, for many different contests;
    then, around each such place, the spot where a clock is most often read: the scoreboard's own,
    not the screens of other mats in the background.
    """
    candidates: list[tuple[Box, int, Reading]] = []
    for r in frames:
        for i, (white, blue) in enumerate(names):
            ws = [x for x in r.lines if recognise(x, white)]
            bs = [x for x in r.lines if recognise(x, blue)]
            pairs = [(w, b) for w in ws for b in bs if w is not b]
            if pairs:  # the two names nearest each other: one board, not a name on the board and one on a screen
                w, b = min(pairs, key=lambda p: _distance2(Box.of(p[0]).center(), Box.of(p[1]).center()))
                candidates.append((Box.of(w).union(Box.of(b)), i, r))
    clusters: list[list[tuple[Box, int, Reading]]] = []
    for cand in candidates:
        home = next((c for c in clusters if c[0][0].overlap(cand[0]) >= 0.3), None)
        if home is None:
            clusters.append([cand])
        else:
            home.append(cand)
    seen = len({i for _, i, _ in candidates})
    enough = min(MIN_CONTESTS, max(2, seen // 3))
    places = []
    for cluster in clusters:
        if len({i for _, i, _ in cluster}) < enough:
            continue
        names_box = Box(median(b.left for b, _, _ in cluster), median(b.top for b, _, _ in cluster),
                        median(b.right for b, _, _ in cluster), median(b.bottom for b, _, _ in cluster))
        spot = _clock_spot(names_box, [r for _, _, r in cluster])
        if spot is None:
            continue
        box = names_box.union(spot).grown(MARGIN)
        places.append(Place(box, spot.center(), len({id(r) for _, _, r in cluster})))
    # The broadcast's own board first: the arena's screens of the same mat show the same contest,
    # but less often and with clocks harder to read.
    return sorted(places, key=lambda p: -p.frames)


def _clock_spot(names: Box, frames: Sequence[Reading]) -> Box | None:
    """Where a clock is most often read near ``names``, in the frames that show a contest there."""
    near = names.grown(CLOCK_REACH)
    spots: list[list[Box]] = []
    for r in frames:
        for x in r.lines:
            if clock(x.text) is None or not near.holds(x):
                continue
            box = Box.of(x)
            home = next((s for s in spots if _close(s[0].center(), box.center())), None)
            if home is None:
                spots.append([box])
            else:
                home.append(box)
    if not spots:
        return None
    best = max(spots, key=len)
    return Box(median(b.left for b in best), median(b.top for b in best),
               median(b.right for b in best), median(b.bottom for b in best))


def _distance2(a: tuple[float, float], b: tuple[float, float]) -> float:
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def _close(a: tuple[float, float], b: tuple[float, float], by: float = 0.02) -> bool:
    return abs(a[0] - b[0]) <= by and abs(a[1] - b[1]) <= by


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


def full_lengths(runs: Sequence[tuple[Contest, Run]]) -> dict[str, int]:
    """The clock each age group's contests start from: the value scoreboards wait at, still, before
    their contest starts (the first clock of a run, read again unchanged on the next sighting)."""
    waiting: dict[str, Counter] = {}
    every: Counter = Counter()
    for c, run in runs:
        clocks = [s.clock for s in run.sightings if s.clock is not None]
        if len(clocks) >= 2 and clocks[0] == clocks[1]:
            waiting.setdefault(c.age, Counter())[clocks[0]] += 1
            every[clocks[0]] += 1
    lengths = {age: n.most_common(1)[0][0] for age, n in waiting.items()}
    if every:
        lengths[""] = every.most_common(1)[0][0]  # for an age group no board was seen waiting
    return lengths


def time_contest(c: Contest, run: Run | None, length: int | None) -> Timed:
    """Where ``c``'s link opens, from its run of sightings and its category's full length.

    The clock ticks with the time, so the first clock read below full length says when it started:
    ``length − value`` seconds before. A clock read at full length bounds it from below.
    """
    if run is None:
        return Timed(c, NOT_SEEN)
    clocks = [(s.second, s.clock) for s in run.sightings if s.clock is not None]
    timed = Timed(c, NO_CLOCK, run.video, run.first, seen=(run.first, run.last), winner=run.winner,
                  clocks=clocks[:6])
    if not clocks or length is None:
        return timed
    if any(value > length for _, value in clocks[:3]):
        timed.how = UNUSUAL
        return timed
    running = next((k for k, (_, value) in enumerate(clocks) if value < length), None)
    if running is None:
        timed.how = STOPPED
        return timed
    at, value = clocks[running]
    hajime = at - (length - value)
    full = [t for t, v in clocks[:running] if v == length]
    if full:
        hajime = max(hajime, full[-1])
    timed.clocks = clocks[max(0, running - 2):running + 3]
    # The overlay often appears only once the clock runs: the arithmetic still says when it started,
    # as long as the video was already on then and not too much of the contest is gone.
    if not full and (hajime < 0 or length - value > READ_LATE):
        timed.how = STARTED  # began before the video, or seen too late: the link opens where it appears
        return timed
    timed.how, timed.hajime = HAJIME, hajime
    timed.second = max(0.0, hajime - LEAD_SECONDS)
    return timed


def match_mat(day: int, mat: int, contests: Sequence[Contest],
              videos: Sequence[tuple[str, Sequence[Reading]]]) -> MatResult:
    """Everything for one day and mat: ``contests`` of the mat, ``videos`` its readings in order."""
    ordered = order(contests)
    runs, places, empty = find_runs(ordered, videos)
    chosen, left = place_runs(ordered, runs)
    lengths = full_lengths([(c, r) for c, r in zip(ordered, chosen) if r is not None])
    timed = [time_contest(c, r, lengths.get(c.age, lengths.get(""))) for c, r in zip(ordered, chosen)]
    strays = [Stray(ordered[r.contest], r.video, r.first, r.last, r.winner) for r in left if len(r.sightings) >= 2]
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
    """The contests this frame shows inside a scoreboard place, each with the clock read at the
    place's clock spot (None when no clock is read there)."""
    out: dict[int, int | None] = {}
    for place in places:  # the broadcast's board first
        inside = [x for x in lines if place.box.touches(x)]
        if not inside:
            continue
        at_spot = [x for x in inside if clock(x.text) is not None
                   and _close((x.left + x.width / 2, x.top + x.height / 2), place.clock)]
        read = clock(at_spot[0].text) if at_spot else None
        for i, (white, blue) in enumerate(names):
            if out.get(i) is None and any(recognise(x, white) for x in inside) \
                    and any(recognise(x, blue) for x in inside):
                out[i] = read  # a clock read on a later place only fills one not read on the board
    return list(out.items())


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


def match_tournament(contests: Sequence[Contest], mat_videos: dict[tuple[int, int], list[str]],
                     day_videos: dict[int, list[str]], readings: Callable[[str], Sequence[Reading]]
                     ) -> list[MatResult]:
    """Every day and mat of a tournament, then each day's extra videos (finals uploaded apart).

    A contest not seen in its mat's videos is looked for in its day's extra videos, in
    JudoManager's order with the others not seen; found there, it takes that link.
    """
    results = []
    for (day, mat), ids in sorted(mat_videos.items()):
        on_mat = [c for c in contests if (c.day, c.mat) == (day, mat)]
        results.append(match_mat(day, mat, on_mat, [(v, readings(v)) for v in ids]))
    for day, ids in sorted(day_videos.items()):
        unseen = [t for r in results if r.day == day for t in r.timed if t.how == NOT_SEEN]
        if not unseen:
            continue
        extra = match_mat(day, 0, [t.contest for t in unseen], [(v, readings(v)) for v in ids])
        found = {id(t.contest): t for t in extra.timed if t.how != NOT_SEEN}
        for r in results:
            if r.day == day:
                r.timed = [found.get(id(t.contest), t) for t in r.timed]
        results.append(MatResult(day, 0, [], extra.strays, extra.places, extra.no_scoreboard))
    return results
