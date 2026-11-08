"""Clubs grouped by region and province, with athletes and medals."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from .athletes import AthleteRecord

UNKNOWN = "Other"


@dataclass
class Medals:
    gold: int = 0
    silver: int = 0
    bronze: int = 0

    def add(self, medal: str | None) -> None:
        if medal:
            setattr(self, medal, getattr(self, medal) + 1)

    def key(self) -> tuple[int, int, int]:
        return (self.gold, self.silver, self.bronze)


@dataclass
class Club:
    name: str
    athletes: int = 0
    medals: Medals = field(default_factory=Medals)


@dataclass
class Province:
    name: str
    athletes: int = 0
    medals: Medals = field(default_factory=Medals)
    clubs: list[Club] = field(default_factory=list)


@dataclass
class Region:
    name: str
    athletes: int = 0
    medals: Medals = field(default_factory=Medals)
    provinces: list[Province] = field(default_factory=list)


def regions(records: list[AthleteRecord]) -> list[Region]:
    """Regions and provinces in alphabetical order; clubs by medals, then by number of athletes."""
    # A club belongs to the province and region most of its athletes are registered with.
    where: dict[str, Counter] = {}
    for r in records:
        where.setdefault(r.club, Counter())[(r.region or UNKNOWN, r.province or UNKNOWN)] += 1

    tree: dict[str, Region] = {}
    provinces: dict[tuple[str, str], Province] = {}
    clubs: dict[str, Club] = {}
    for r in records:
        region_name, province_name = where[r.club].most_common(1)[0][0]
        region = tree.setdefault(region_name, Region(region_name))
        province = provinces.get((region_name, province_name))
        if province is None:
            province = provinces[(region_name, province_name)] = Province(province_name)
            region.provinces.append(province)
        club = clubs.get(r.club)
        if club is None:
            club = clubs[r.club] = Club(r.club)
            province.clubs.append(club)
        for level in (region, province, club):
            level.athletes += 1
            level.medals.add(r.medal)

    def by_name(x):
        return (x.name == UNKNOWN, x.name.lower())

    out = sorted(tree.values(), key=by_name)
    for region in out:
        region.provinces.sort(key=by_name)
        for province in region.provinces:
            province.clubs.sort(key=lambda c: (tuple(-n for n in c.medals.key()), -c.athletes, c.name))
    return out
