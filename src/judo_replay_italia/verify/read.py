"""Reading a whole video: one picture per segment, every line of text with where it is.

Nothing here knows about contests: what was read is matched to them later (``match``).
"""
from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from ..tournament import Tournament, Video
from .ports import Pictures, TextReader, Unreadable
from .readings import Reading, ReadingsFile


@dataclass
class Read:
    """How reading one video went."""

    pictures: int = 0  # in the video
    read: int = 0  # this run
    lost: int = 0  # the text reader failed on them: the next run tries them again


def read_video(pictures: Pictures, reader: TextReader, readings: ReadingsFile,
               progress: Callable[[int, int], None] = lambda done, total: None) -> Read:
    """Read every picture of ``pictures`` not read yet into ``readings``."""
    starts = pictures.starts
    out = Read(pictures=len(starts))
    for done, second in enumerate(starts, 1):
        if not readings.has(second):
            readings.add(_read(pictures, reader, second))
            out.read += 1
        progress(done, len(starts))
    out.lost = sum(1 for s in starts if not readings.has(s))
    return out


def _read(pictures: Pictures, reader: TextReader, second: float) -> Reading:
    image = pictures.picture(second)
    if image is None:  # past the last picture of the video
        return Reading(second)
    try:
        return Reading(second, tuple(reader.read(image)))
    except Unreadable:
        return Reading(second, lost=True)


def mats_without_video(t: Tournament) -> list[tuple[int, int]]:
    """Days and mats with contests fought but no video to read them in."""
    fought = {(c.day, c.mat) for c in t.contests if not c.walkover}
    filmed = {(v.day, v.mat) for v in t.videos}
    return sorted(fought - filmed)


@dataclass
class VideoRead:
    """One video of a tournament, read or failed."""

    day: int
    mat: int
    video_id: str
    read: Read | None = None
    failed: str = ""  # what went wrong, when it stopped


def read_tournament(t: Tournament, video_ids: list[str], open_pictures: Callable[[str], Pictures],
                    make_reader: Callable[[], TextReader], folder: Path, at_once: int,
                    say: Callable[[str], None] = print) -> list[VideoRead]:
    """Read the videos ``video_ids`` of ``t`` (all when empty) into ``folder``/<video>.jsonl.

    Every video is opened first: one that does not open stops everything before anything is read.
    Then up to ``at_once`` videos are read at a time; one that fails is reported, the others go on.
    """
    videos = [v for v in t.videos if not video_ids or v.video_id in video_ids]
    opened, refused = {}, []
    for v in videos:
        try:
            opened[v.video_id] = open_pictures(v.video_id)
        except Exception as e:  # noqa: BLE001 - any refusal is reported with the others
            refused.append(f"day {v.day} mat {v.mat}: video {v.video_id} does not open: {e}")
    if refused:
        raise CannotRead(refused)

    def one(v: Video) -> VideoRead:
        out = VideoRead(v.day, v.mat, v.video_id)
        name = f"day {v.day} mat {v.mat} ({v.video_id})"
        reader = make_reader()
        try:
            out.read = read_video(opened[v.video_id], reader, ReadingsFile(folder / f"{v.video_id}.jsonl"),
                                  lambda done, total: _progress(say, name, done, total))
            (folder / f"{v.video_id}.done").write_text(f"{out.read.pictures} pictures, {out.read.lost} lost\n")
            say(f"{name}: done, {out.read.read} pictures read, {out.read.lost} lost")
        except Exception as e:  # noqa: BLE001 - one video's trouble must not stop the others
            out.failed = repr(e)
            say(f"{name}: stopped: {e!r}; what was read is kept, run again to resume")
        finally:
            close = getattr(reader, "close", None)
            if close:
                close()
        return out

    with ThreadPoolExecutor(max(1, at_once)) as pool:
        return list(pool.map(one, videos))


class CannotRead(Exception):
    """Some videos do not open: nothing was read."""

    def __init__(self, problems: list[str]):
        super().__init__("\n".join(problems))
        self.problems = problems


def _progress(say: Callable[[str], None], name: str, done: int, total: int) -> None:
    """A line every tenth of the video, so a run of hours shows where it is."""
    step = max(1, total // 10)
    if done % step == 0 and done < total:
        say(f"{name}: {100 * done // total}%")
