"""From JudoManager's raw JSON to the tournament of this program. No network: the client gets the JSON."""

from __future__ import annotations

import re
from datetime import datetime, timezone

from ..provinces import province_from_club_code, region_of_province
from ..tournament import Athlete, Bye, Category, Contest, Placing, Tournament, Video
from .client import Competition


def tournament(comp: Competition, page: str) -> Tournament:
    """The competition whose public page is ``page``. Each contest has the video JudoManager links, and no
    point in it yet: the videos' stream times are not JudoManager's to know."""
    contests, byes = _contests_and_byes(comp)
    return Tournament(
        slug=comp.slug,
        title=comp.title,
        place=comp.place,
        date_from=comp.date_from,
        date_to=comp.date_to,
        source=page,
        videos=videos_of(comp),
        contests=contests,
        categories=categories_of(comp),
        placings=placings_of(comp),
        byes=byes,
    )


def videos_of(comp: Competition) -> list[Video]:
    """One video per day and mat, as listed by the competition fragments."""
    out = {}
    for frag in comp.fragments:
        for m in frag.get("mats") or []:
            vid = m.get("externalVideoId")
            if vid:
                out[vid] = Video(video_id=vid, day=int(frag.get("day") or 0), mat=int(m.get("mat") or 0))
    return sorted(out.values(), key=lambda v: (v.day, v.mat))


def _contests_and_byes(comp: Competition) -> tuple[list[Contest], list[Bye]]:
    days = {f["idFragment"]: int(f.get("day") or 0) for f in comp.fragments}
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
        time_utc = parse_utc(c.get("timeStart"))
        contests.append(Contest(
            day=days.get(c.get("idFragment"), 0),
            mat=int(c.get("mat") or 0),
            video_id=c.get("ytId") or "",
            time_utc=time_utc.isoformat() if time_utc else None,
            offset=None,
            age=age,
            category=category,
            round=c.get("roundName") or "",
            white=athlete(c["personWhite"]),
            blue=athlete(c["personBlue"]),
            winner=_winner(c),
            walkover=time_utc is None and not c.get("duration"),
            fight=int(c.get("fightNo") or 0),
            pool=int(c.get("pool") or 0),
        ))
    contests.sort(key=lambda x: (x.day, x.mat, x.time_utc or "9999"))
    return contests, sorted(byes, key=lambda b: (b.age, b.category, b.fight))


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
