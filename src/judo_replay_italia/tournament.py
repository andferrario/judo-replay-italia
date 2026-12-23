"""The tournament as this program knows it, whatever source it comes from, and the step that turns the
time a contest started into a point of its video."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

LEAD_SECONDS = 10  # start the link a little before the recorded contest start


@dataclass
class Athlete:
    name: str
    club: str = ""
    province: str = ""  # of the club, e.g. "Como"
    region: str = ""  # e.g. "Lombardia"
    person_id: int = 0  # the source's id of the person, the same in every tournament; 0 if unknown


@dataclass
class Video:
    video_id: str
    day: int
    mat: int
    title: str = ""
    stream_start: float | None = None  # UTC timestamp, None when unknown
    stream_end: float | None = None  # UTC timestamp of the end of the broadcast, None when unknown
    duration: int = 0  # length of the recording: shorter than end − start when the broadcast was cut


class ContestId(NamedTuple):
    """What tells a contest from every other of its tournament: it stays the same when the source
    corrects a start time or a name."""
    age: str
    category: str
    fight: int


@dataclass
class Contest:
    day: int
    mat: int
    video_id: str
    time_utc: str | None  # contest start, ISO 8601 UTC
    offset: int | None  # seconds into the video, None when it cannot be placed
    age: str
    category: str
    round: str
    white: Athlete
    blue: Athlete
    winner: str | None  # "white", "blue" or None
    walkover: bool = False
    fight: int = 0  # its place in the draw, unique in its category
    pool: int = 0  # 1–4 for pools A–D, 0 for the final block

    @property
    def id(self) -> ContestId:
        return ContestId(self.age, self.category, self.fight)

    @property
    def time(self) -> datetime | None:
        return datetime.fromisoformat(self.time_utc) if self.time_utc else None


@dataclass
class Bye:
    """An athlete who goes through a round of the draw without an opponent."""
    age: str
    category: str
    round: str
    fight: int
    pool: int
    athlete: Athlete


@dataclass
class Category:
    age: str  # e.g. "Seniors - Male"
    name: str  # e.g. "-73 kg"


@dataclass
class Placing:
    age: str
    category: str
    place: int
    athlete: Athlete


@dataclass
class Tournament:
    slug: str
    title: str
    place: str
    date_from: str
    date_to: str
    source: str  # the tournament's public page, where its results come from
    videos: list[Video] = field(default_factory=list)
    contests: list[Contest] = field(default_factory=list)
    categories: list[Category] = field(default_factory=list)  # in the order the organiser lists them
    placings: list[Placing] = field(default_factory=list)  # official final ranking
    byes: list[Bye] = field(default_factory=list)

    def link(self, c: Contest) -> str | None:
        if not c.video_id:
            return None
        url = f"https://www.youtube.com/watch?v={c.video_id}"
        return f"{url}&t={c.offset}s" if c.offset is not None else url

    @staticmethod
    def short_link(c: Contest) -> str | None:
        """Compact link for sharing; None when the contest cannot be placed in a video."""
        if not c.video_id or c.offset is None or c.walkover:
            return None
        return f"https://youtu.be/{c.video_id}?t={c.offset}"

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> Tournament:
        data = json.loads(path.read_text(encoding="utf-8"))
        videos = [Video(**v) for v in data.pop("videos", [])]
        contests = [
            Contest(**{**c, "white": Athlete(**c["white"]), "blue": Athlete(**c["blue"])})
            for c in data.pop("contests", [])
        ]
        categories = [Category(**c) for c in data.pop("categories", [])]
        placings = [{**p, "athlete": Athlete(**p["athlete"])} for p in data.pop("placings", [])]
        byes = [Bye(**{**b, "athlete": Athlete(**b["athlete"])}) for b in data.pop("byes", [])]
        return cls(**data, videos=videos, contests=contests, categories=categories,
                   placings=[Placing(**p) for p in placings], byes=byes)


def place(t: Tournament) -> None:
    """Give every contest its video and the second it starts there, from its time and the videos' stream
    times. Each contest comes with the video its source links, if any."""
    by_id = {v.video_id: v for v in t.videos}
    by_slot: dict[tuple[int, int], list[Video]] = {}
    for v in t.videos:
        by_slot.setdefault((v.day, v.mat), []).append(v)
    for c in t.contests:
        video = _video_for(by_id.get(c.video_id), by_slot.get((c.day, c.mat), []), c.time)
        c.video_id = video.video_id if video else ""
        c.offset = offset_in_video(c.time, video)


def _video_for(linked: Video | None, of_mat: list[Video], time_utc: datetime | None) -> Video | None:
    """The video the source links, unless another stream of the same mat is the one covering the contest
    (the broadcast stopped and restarted in a new video)."""
    candidates = ([linked] if linked else []) + [v for v in of_mat if v is not linked]
    for v in candidates:
        if offset_in_video(time_utc, v) is not None:
            return v
    return candidates[0] if candidates else None


def offset_in_video(time_utc: datetime | None, video: Video | None) -> int | None:
    if time_utc is None or video is None or video.stream_start is None:
        return None
    offset = int(time_utc.timestamp() - video.stream_start) - LEAD_SECONDS
    if offset < -LEAD_SECONDS or (video.duration and offset > video.duration):
        return None  # the contest is not in this recording
    return max(0, offset)
