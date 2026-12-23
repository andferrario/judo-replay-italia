"""The starts read on the video: written by ``match``, read by ``export`` and by the review page.

Every contest is told by its age group, category and fight number; its athletes and round are there to
be read. For every contest looked for: where its link opens (or no link), how that was found, and the
evidence. For every mat: its videos, the method label it was read with, the runs left out and the
videos without a scoreboard. And when ``match`` wrote the file (``matched``).
"""
from __future__ import annotations

import json
from pathlib import Path

from ..tournament import Contest, ContestId, Tournament
from .match import MatResult, Timed

VERSION = 2


class StartsError(ValueError):
    """The starts read are not of the tournament's contests as they are now."""


def write(path: Path, results: list[MatResult], videos: dict[tuple[int, int], list[str]],
          methods: dict[tuple[int, int], str | None], matched: str) -> None:
    data = {"version": VERSION, "matched": matched, "mats": [{
        "day": r.day,
        "mat": r.mat,
        "videos": videos.get((r.day, r.mat), []),
        "method": methods.get((r.day, r.mat)),
        "no_scoreboard": r.no_scoreboard,
        "contests": [_timed(t) for t in r.timed],
        "strays": [{**_who(s.contest), "video": s.video, "first": s.first, "last": s.last, "winner": s.winner}
                   for s in r.strays],
    } for r in results]}
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def by_contest(data: dict) -> dict[ContestId, dict]:
    """What was read of each contest looked for."""
    return {ContestId(e["age"], e["category"], e["fight"]): e for m in data["mats"] for e in m["contests"]}


def apply(t: Tournament, data: dict) -> None:
    """Give every contest looked for in the video the link read there, or none."""
    contests = {c.id: c for c in t.contests}
    for contest_id, e in by_contest(data).items():
        c = contests.get(contest_id)
        if c is None or (c.white.name, c.blue.name) != (e["white"], e["blue"]):
            raise StartsError(f"{e['white']} vs {e['blue']} is no longer contest {e['fight']} of {e['category']} "
                              f"{e['age']}: the results changed since; run judoreplay match again")
        if e["start"] is None:
            c.offset = None
        else:
            c.video_id, c.offset = e["video"], int(e["start"])


def _who(c: Contest) -> dict:
    return {**c.id._asdict(), "white": c.white.name, "blue": c.blue.name, "round": c.round}


def _timed(t: Timed) -> dict:
    return {**_who(t.contest), "how": t.how, "video": t.video or None,
            "start": None if t.second is None else int(t.second),
            "hajime": t.hajime, "seen": list(t.seen) if t.seen else None, "winner": t.winner,
            "clocks": [[s, f"{v // 60}:{v % 60:02d}"] for s, v in t.clocks]}
