"""Per-athlete view of a tournament: each athlete's bouts in order, result and medal."""

from __future__ import annotations

from dataclasses import dataclass, field

from .tournament import Athlete, Tournament

# Order of the rounds along one athlete's path through an elimination draw.
ROUND_ORDER = [
    "1/256", "1/128", "1/64", "1/32", "1/16", "1/8", "quarter-final",
    "rep-round 1", "rep-round 2", "rep-round 3", "semi-final", "rep-final", "bronze", "final",
]


@dataclass
class Bout:
    round: str  # JudoManager's name: "1/16", "quarter-final", "rep-round 1", "round 2" in a pool
    opponent: Athlete
    won: bool | None
    walkover: bool
    link: str | None  # short youtu.be link, None when the contest is not in a video


@dataclass
class AthleteRecord:
    name: str
    club: str
    category: str
    medal: str | None  # "gold", "silver", "bronze"
    province: str = ""
    region: str = ""
    age: str = ""  # JudoManager age group, e.g. "Seniors - Male", "Veterans M2"
    bouts: list[Bout] = field(default_factory=list)


MEDALS = {1: "gold", 2: "silver", 3: "bronze"}


def records(t: Tournament) -> list[AthleteRecord]:
    by_athlete: dict[tuple[str, str], AthleteRecord] = {}
    order: dict[tuple[str, str], list[tuple]] = {}
    for c in t.contests:
        link = t.short_link(c)
        for side, me, other in (("white", c.white, c.blue), ("blue", c.blue, c.white)):
            key = (me.name, me.club)
            rec = by_athlete.setdefault(
                key, AthleteRecord(me.name, me.club, c.category, None, me.province, me.region, c.age))
            won = None if c.winner is None else c.winner == side
            bout = Bout(c.round, other, won, c.walkover, link)
            rank = ROUND_ORDER.index(c.round) if c.round in ROUND_ORDER else len(ROUND_ORDER)
            order.setdefault(key, []).append(((c.day, rank, c.time_utc or ""), bout))
            if won and c.round == "final":
                rec.medal = "gold"
            elif won is False and c.round == "final":
                rec.medal = "silver"
            elif won and c.round == "bronze":
                rec.medal = "bronze"

    # The official ranking also covers categories without a final, such as round-robin pools.
    for p in t.placings:
        rec = by_athlete.get((p.athlete.name, p.athlete.club))
        if rec and p.place in MEDALS:
            rec.medal = MEDALS[p.place]
    for key, rec in by_athlete.items():
        rec.bouts = [b for _, b in sorted(order[key], key=lambda x: x[0])]
    return sorted(by_athlete.values(), key=lambda r: (family_name(r.name), r.name))


def family_name(name: str) -> str:
    """Family names are upper case: 'Anna Vittoria DE LUCA' → 'DE LUCA'."""
    words = [w for w in name.split() if w.isupper()]
    return " ".join(words) if words else name
