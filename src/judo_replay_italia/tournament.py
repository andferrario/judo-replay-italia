"""Tournament model and the step that turns JudoManager contests into video links."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .judomanager import Competition
from .provinces import province_from_club_code, region_of_province

LEAD_SECONDS = 10  # start the link a little before the recorded contest start


@dataclass
class Athlete:
    name: str
    club: str = ""
    province: str = ""  # of the club, e.g. "Como"
    region: str = ""  # e.g. "Lombardia"
    person_id: int = 0  # JudoManager's id of the person, the same in every tournament; 0 if unknown


@dataclass
class Video:
    video_id: str
    day: int
    mat: int
    title: str = ""
    stream_start: float | None = None  # UTC timestamp, None when unknown
    stream_end: float | None = None  # UTC timestamp of the end of the broadcast, None when unknown
    duration: int = 0  # length of the recording: shorter than end − start when the broadcast was cut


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
    fight: int = 0  # JudoManager fight number: its place in the draw
    pool: int = 0  # 1–4 for pools A–D, 0 for the final block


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
    source: str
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


def videos_of(comp: Competition) -> list[Video]:
    """One video per day and mat, as listed by the competition fragments."""
    out = {}
    for frag in comp.fragments:
        for m in frag.get("mats") or []:
            vid = m.get("externalVideoId")
            if vid:
                out[vid] = Video(video_id=vid, day=int(frag.get("day") or 0), mat=int(m.get("mat") or 0))
    return sorted(out.values(), key=lambda v: (v.day, v.mat))


def build(comp: Competition, videos: list[Video], source: str) -> Tournament:
    days = {f["idFragment"]: int(f.get("day") or 0) for f in comp.fragments}
    by_slot: dict[tuple[int, int], list[Video]] = {}
    for v in videos:
        by_slot.setdefault((v.day, v.mat), []).append(v)
    by_id = {v.video_id: v for v in videos}

    contests, byes = [], []
    for c in _without_ghosts(comp.contests):
        age, category = _category_of(c)
        if c.get("bye"):
            person = c.get("personWhite") or c.get("personBlue")
            if person:
                byes.append(Bye(age, category, c.get("roundName") or "", int(c.get("fightNo") or 0),
                                int(c.get("pool") or 0), athlete(person)))
            continue
        if not c.get("personWhite") or not c.get("personBlue"):
            continue
        day = days.get(c.get("idFragment"), 0)
        mat = int(c.get("mat") or 0)
        time_utc = parse_utc(c.get("timeStart"))
        video = _video_for(by_id.get(c.get("ytId") or ""), by_slot.get((day, mat), []), time_utc)
        walkover = time_utc is None and not c.get("duration")
        contests.append(Contest(
            day=day,
            mat=mat,
            video_id=video.video_id if video else "",
            time_utc=time_utc.isoformat() if time_utc else None,
            offset=offset_in_video(time_utc, video),
            age=age,
            category=category,
            round=c.get("roundName") or "",
            white=athlete(c["personWhite"]),
            blue=athlete(c["personBlue"]),
            winner=_winner(c),
            walkover=walkover,
            fight=int(c.get("fightNo") or 0),
            pool=int(c.get("pool") or 0),
        ))
    contests.sort(key=lambda x: (x.day, x.mat, x.time_utc or "9999"))
    return Tournament(
        slug=comp.slug,
        title=comp.title,
        place=comp.place,
        date_from=comp.date_from,
        date_to=comp.date_to,
        source=source,
        videos=videos,
        contests=contests,
        categories=categories_of(comp),
        placings=placings_of(comp),
        byes=sorted(byes, key=lambda b: (b.age, b.category, b.fight)),
    )


def _category_of(c: dict) -> tuple[str, str]:
    weight = c.get("weightCategory") or {}
    return (weight.get("ageCategory") or {}).get("name", ""), weight.get("officialName", "")


def _without_ghosts(raw: list[dict]) -> list[dict]:
    """Drop stale copies of a contest that JudoManager keeps next to the real one.

    Some contests appear twice with the same code: the copy made when the draw was
    created (never finished, no winner) and the one actually fought. Keep only copies
    with a winner when the code has one, so the stale copy is not shown as a walkover.
    """
    decided = {c.get("contestCodeLong") for c in raw if c.get("idWinner")}
    return [c for c in raw
            if c.get("idWinner") or not c.get("contestCodeLong") or c["contestCodeLong"] not in decided]


def categories_of(comp: Competition) -> list[Category]:
    seen = {}
    for c in comp.contests:
        wc = c.get("weightCategory") or {}
        ac = wc.get("ageCategory") or {}
        key = (ac.get("name", ""), wc.get("officialName", ""))
        if key[1] and key not in seen:
            seen[key] = (ac.get("orderNumber") or 0, wc.get("orderNumber") or 0)
    return [Category(age, name) for (age, name), _ in sorted(seen.items(), key=lambda kv: kv[1])]


def placings_of(comp: Competition) -> list[Placing]:
    out = []
    for r in comp.results:
        wc = r.get("weightCategory") or {}
        if not r.get("person") or not r.get("place"):
            continue
        person = {**r["person"], "club": r.get("club") or r["person"].get("club") or {},
                  "region": r.get("region") or r["person"].get("region")}
        out.append(Placing(
            age=(wc.get("ageCategory") or {}).get("name", ""),
            category=wc.get("officialName", ""),
            place=int(r["place"]),
            athlete=athlete(person),
        ))
    return sorted(out, key=lambda p: (p.age, p.category, p.place, p.athlete.name))


def parse_utc(value: str | None) -> datetime | None:
    """JudoManager times are UTC, sometimes without the trailing 'Z'."""
    if not value:
        return None
    dt = datetime.fromisoformat(value.rstrip("Z"))
    return dt.replace(tzinfo=timezone.utc)


def _video_for(linked: Video | None, of_mat: list[Video], time_utc: datetime | None) -> Video | None:
    """The video JudoManager links, unless another stream of the same mat is the one covering the contest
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


def athlete(p: dict) -> Athlete:
    given = " ".join(w.capitalize() for w in (p.get("givenName") or "").split())
    family = (p.get("familyName") or "").upper()
    club = p.get("club") or {}
    province = province_from_club_code(club.get("name") or "")
    return Athlete(
        name=f"{given} {family}".strip(),
        club=club_name(club),
        province=province,
        # JudoManager does not always send the region, so fall back on the club's province.
        region=(p.get("region") or {}).get("nameOfficial") or region_of_province(province),
        person_id=int(p.get("idPerson") or 0),
    )


def club_name(club: dict) -> str:
    """Prefer the short international name; otherwise drop the federation code ('03MI1448-ISAO OKANO')."""
    name = club.get("intName") or club.get("name") or ""
    return re.sub(r"^[0-9A-Z]{6,10}-", "", name).strip()


def _winner(c: dict) -> str | None:
    w = c.get("idWinner")
    if not w:
        return None
    if w == (c.get("personWhite") or {}).get("idPerson"):
        return "white"
    if w == (c.get("personBlue") or {}).get("idPerson"):
        return "blue"
    return None
