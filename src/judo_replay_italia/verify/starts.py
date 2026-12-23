"""The starts read on the video, in ``tournaments/<slug>/starts.json``: written by ``match``, read by
``export`` and by the review page.

For every contest looked for: where its link opens (or no link), how that was found, and the
evidence. For every mat: its videos, the method label it was read with, the runs left out and the
videos without a scoreboard. And when ``match`` wrote the file (``matched``).
"""
from __future__ import annotations

import json
from pathlib import Path

from ..tournament import Contest, Tournament
from .match import MatResult, Timed

VERSION = 1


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


def apply(t: Tournament, path: Path) -> None:
    """Give every contest looked for in the video the link read there, or none."""
    if not path.exists():
        return
    by_key = {key(c): c for c in t.contests}
    for mat in load(path)["mats"]:
        for e in mat["contests"]:
            c = by_key.get((e["white"], e["blue"], e["round"], e["time"]))
            if c is None:
                raise ValueError(f"{path}: no contest {e['white']} vs {e['blue']} at {e['time']}: "
                                 "JudoManager changed since; run judoreplay match again")
            if e["start"] is None:
                c.offset = None
            else:
                c.video_id, c.offset = e["video"], int(e["start"])


def key(c: Contest) -> tuple[str, str, str, str | None]:
    return c.white.name, c.blue.name, c.round, c.time_utc


def _who(c: Contest) -> dict:
    return {"white": c.white.name, "blue": c.blue.name, "round": c.round, "time": c.time_utc,
            "category": f"{c.category} {c.age}".strip()}


def _timed(t: Timed) -> dict:
    return {**_who(t.contest), "how": t.how, "video": t.video or None,
            "start": None if t.second is None else int(t.second),
            "hajime": t.hajime, "seen": list(t.seen) if t.seen else None, "winner": t.winner,
            "clocks": [[s, f"{v // 60}:{v % 60:02d}"] for s, v in t.clocks]}
