"""Reading a tournament's videos as a plan asks (``plans``): each picture asked for is downloaded,
its text read with where it is, and kept; one already read is not read again.

Nothing here knows about contests' starts: what was read is matched to them later (``match``).
Reading goes at a steady pace (``Pace``). YouTube's first refusal (``Refused``) pauses it: no
further request is made, what was read is kept, and the same reading run again resumes where it
stopped, without opening the mats already finished or downloading again what was read.
"""
from __future__ import annotations

import json
import threading
import time
from bisect import bisect_right
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from ..tournament import Contest, Tournament
from .plans import Look, MatVideo, label
from .ports import Pictures, Refused, TextReader, Unreadable
from .readings import Reading, ReadingsFile

Plan = Callable[[Sequence[Contest], Sequence[MatVideo], Look], None]

LONGEST_SEGMENT = 10.0  # seconds of video a picture costs at most, when the next one is far


class Pace:
    """At most ``per_hour`` seconds of video downloaded per hour of clock, shared by every reading
    at once; up to a minute's worth may go in one burst."""

    def __init__(self, per_hour: float, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep):
        self._rate = per_hour / 3600
        self._burst = per_hour / 60
        self._clock, self._sleep = clock, sleep
        self._lock = threading.Lock()
        self._level, self._at = self._burst, clock()

    def take(self, seconds: float) -> None:
        with self._lock:
            now = self._clock()
            self._level = min(self._burst, self._level + (now - self._at) * self._rate) - seconds
            self._at = now
            wait = -self._level / self._rate if self._level < 0 else 0.0
        if wait:
            self._sleep(wait)


class Stopped(Exception):
    """Reading stopped because YouTube refused another video."""


class _Looker:
    """A plan's ``look`` over one mat's opened videos."""

    def __init__(self, opened: dict[str, Pictures], reader: TextReader, folder: Path, pace: Pace,
                 refused: threading.Event):
        self._opened, self._reader, self._pace, self._refused = opened, reader, pace, refused
        self._files = {v: ReadingsFile(folder / f"{v}.jsonl") for v in opened}
        self.read = 0

    def __call__(self, video_id: str, seconds: Sequence[float]) -> list[Reading]:
        pictures, file = self._opened[video_id], self._files[video_id]
        for second in seconds:
            if file.has(second):
                continue
            if self._refused.is_set():
                raise Stopped()
            self._pace.take(_costs(pictures.starts, second))
            try:
                file.add(_read(pictures, self._reader, second))
            except Refused:
                self._refused.set()
                raise
            self.read += 1
        return [r for r in (file.get(s) for s in seconds) if r is not None]


def _costs(starts: list[float], second: float) -> float:
    """Seconds of video downloaded for the picture at ``second``: its segment, up to the next picture."""
    i = bisect_right(starts, second)
    return min(starts[i] - second, LONGEST_SEGMENT) if i < len(starts) else LONGEST_SEGMENT


def _read(pictures: Pictures, reader: TextReader, second: float) -> Reading:
    """The text at ``second``; if the reader crashes on that picture, the one beside it, kept at
    ``second`` (half a second is nothing to a link); if on that one too, the picture is lost."""
    image = pictures.picture(second)
    if image is None:  # past the last picture of the video
        return Reading(second)
    try:
        return Reading(second, tuple(reader.read(image)))
    except Unreadable:
        pass
    other = pictures.beside(second)
    if other is None:
        return Reading(second, lost=True)
    try:
        return Reading(second, tuple(reader.read(other)))
    except Unreadable:
        return Reading(second, lost=True)


def mats_without_video(t: Tournament) -> list[tuple[int, int]]:
    """Days and mats with contests fought but no video to read them in."""
    fought = {(c.day, c.mat) for c in t.contests if not c.walkover}
    filmed = {(v.day, v.mat) for v in t.videos}
    return sorted(fought - filmed)


@dataclass
class MatRead:
    """How reading one day and mat went (mat 0: the day's extra videos)."""

    day: int
    mat: int
    videos: list[str] = field(default_factory=list)
    read: int = 0  # pictures read this run
    failed: str = ""  # what went wrong, when it stopped
    paused: bool = False  # stopped by YouTube refusing: nothing to fix, run again later to resume
    already: bool = False  # finished by an earlier run: not opened


def done_marker(folder: Path, day: int, mat: int) -> Path:
    """Written when a plan has finished a mat: what ``match`` checks, with the plan's method label."""
    return folder / (f"day-{day}-extra.done" if mat == 0 else f"mat-{day}-{mat}.done")


def done_method(folder: Path, day: int, mat: int) -> str | None:
    """The method label a finished mat was read with; None when not finished, or finished before
    markers said it."""
    try:
        return json.loads(done_marker(folder, day, mat).read_text()).get("method")
    except (OSError, ValueError, AttributeError):
        return None


def read_tournament(t: Tournament, plan: Plan, mats: list[tuple[int, int]], open_pictures: Callable[[str], Pictures],
                    make_reader: Callable[[], TextReader], folder: Path, at_once: int, pace: Pace,
                    extra_plan: Plan | None = None, say: Callable[[str], None] = print) -> list[MatRead]:
    """Read ``mats`` of ``t`` (every mat when empty) with ``plan``, up to ``at_once`` mats at a time,
    into ``folder``/<video>.jsonl. Then, when every mat is read, each day's extra videos (videos with
    mat 0) with ``extra_plan``, for the day's contests.

    Mats finished by an earlier run (``done_marker``) are not opened again. Every other video is
    opened first: one that does not open stops everything before anything is read (``CannotRead``),
    and YouTube refusing while opening stops at once (``Paused``). A mat that fails is reported, the
    others go on; YouTube refusing while reading pauses them all.
    """
    slots = sorted({(v.day, v.mat) for v in t.videos if v.mat and (not mats or (v.day, v.mat) in mats)})
    if not mats and extra_plan is not None:
        slots += sorted({(v.day, 0) for v in t.videos if not v.mat})
    videos = {s: [v.video_id for v in sorted(t.videos, key=lambda v: v.stream_start or float("inf"))
                  if (v.day, v.mat) == s] for s in slots}
    finished = [s for s in slots if done_marker(folder, *s).exists()]
    for day, mat in finished:
        say(f"day {day} " + (f"mat {mat}" if mat else "extra videos") + ": already read")
    opened, problems = {}, []
    for (day, mat), ids in videos.items():
        if (day, mat) in finished:
            continue
        for v in ids:
            try:
                opened[v] = open_pictures(v)
            except Refused as e:
                raise Paused(str(e)) from e
            except Exception as e:  # noqa: BLE001 - every video that does not open is reported together
                problems.append(f"day {day} mat {mat}: video {v} does not open: {e}")
    if problems:
        raise CannotRead(problems)
    folder.mkdir(parents=True, exist_ok=True)
    refused = threading.Event()

    def one(slot: tuple[int, int]) -> MatRead:
        day, mat = slot
        out = MatRead(day, mat, videos[slot])
        name = f"day {day} " + (f"mat {mat}" if mat else "extra videos")
        contests = [c for c in t.contests if c.day == day and (c.mat == mat or not mat)]
        reader = make_reader()
        look = _Looker({v: opened[v] for v in videos[slot]}, reader, folder, pace, refused)
        used = plan if mat else extra_plan
        try:
            used(contests, [MatVideo(v, opened[v].starts) for v in videos[slot]], look)
            done_marker(folder, day, mat).write_text(json.dumps({"pictures": look.read, "method": label(used)}) + "\n")
            say(f"{name}: done, {look.read} pictures read")
        except Stopped:
            out.failed, out.paused = "paused: YouTube refused another video", True
            say(f"{name}: {out.failed}; what was read is kept")
        except Refused as e:
            out.failed, out.paused = f"paused: YouTube refused: {e}", True
            say(f"{name}: {out.failed}; what was read is kept")
        except Exception as e:  # noqa: BLE001 - one mat's trouble must not stop the others
            out.failed = repr(e)
            say(f"{name}: stopped: {out.failed}; what was read is kept, run again to resume")
        finally:
            out.read = look.read
            close = getattr(reader, "close", None)
            if close:
                close()
        return out

    def run(slot: tuple[int, int]) -> MatRead:
        return MatRead(*slot, videos[slot], already=True) if slot in finished else one(slot)

    on_mats = [s for s in slots if s[1]]
    with ThreadPoolExecutor(max(1, at_once)) as pool:
        done = list(pool.map(run, on_mats))
    if not any(d.failed for d in done):
        done += [run(s) for s in slots if not s[1]]
    return done


class Paused(Exception):
    """YouTube refused while the videos were being opened: nothing more was asked of it."""


class CannotRead(Exception):
    """Some videos do not open: nothing was read."""

    def __init__(self, problems: list[str]):
        super().__init__("\n".join(problems))
        self.problems = problems
