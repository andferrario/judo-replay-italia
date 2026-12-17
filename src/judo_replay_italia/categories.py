"""Per-category view of a tournament: final ranking and the draw."""

from __future__ import annotations

from dataclasses import dataclass, field

from .tournament import Athlete, Tournament


@dataclass
class Ranked:
    place: int
    name: str
    club: str


@dataclass
class DrawEntry:
    """One box of the draw: a contest, or a bye when only white is set."""
    fight: int
    pool: int
    round: str  # JudoManager round name, e.g. "1/32", "quarter-final", "rep-round 1"
    white: Athlete
    blue: Athlete | None
    winner: str | None
    walkover: bool
    link: str | None


@dataclass
class CategoryView:
    age: str
    name: str
    athletes: int
    ranking: list[Ranked]
    draw: list[DrawEntry] = field(default_factory=list)  # contests and byes by fight number


def views(t: Tournament) -> list[CategoryView]:
    out = []
    for cat in t.categories:
        contests = [c for c in t.contests if c.age == cat.age and c.category == cat.name]
        if not contests:
            continue
        names = {a.name for c in contests for a in (c.white, c.blue)}
        out.append(CategoryView(
            age=cat.age,
            name=cat.name,
            athletes=len(names),
            ranking=ranking(t, cat.age, cat.name, contests),
            draw=draw(t, cat.age, cat.name, contests),
        ))
    return out


def draw(t: Tournament, age: str, name: str, contests: list) -> list[DrawEntry]:
    """Contests and byes of a category in fight-number order, the order of JudoManager's draw."""
    entries = [DrawEntry(c.fight, c.pool, c.round, c.white, c.blue, c.winner, c.walkover, t.short_link(c))
               for c in contests if c.fight]
    entries += [DrawEntry(b.fight, b.pool, b.round, b.athlete, None, "white", False, None)
                for b in t.byes if b.age == age and b.category == name]
    return sorted(entries, key=lambda e: e.fight)


def ranking(t: Tournament, age: str, name: str, contests: list) -> list[Ranked]:
    """Official ranking when JudoManager publishes it, otherwise the podium worked out from the contests."""
    official = [Ranked(p.place, p.athlete.name, p.athlete.club)
                for p in t.placings if p.age == age and p.category == name]
    if official:
        return sorted(official, key=lambda r: (r.place, r.name))
    podium = []
    for c in contests:
        if c.winner not in ("white", "blue"):
            continue
        won, lost = (c.white, c.blue) if c.winner == "white" else (c.blue, c.white)
        if c.round == "final":
            podium += [Ranked(1, won.name, won.club), Ranked(2, lost.name, lost.club)]
        elif c.round == "bronze":
            podium.append(Ranked(3, won.name, won.club))
    return sorted(podium, key=lambda r: (r.place, r.name))
