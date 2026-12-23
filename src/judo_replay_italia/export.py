"""The data the website is built from: the contract between this package and the frontend.

``judoreplay export`` writes, for every saved tournament not hidden, with its hand corrections applied::

    <out>/index.json            the list of tournaments and the site's totals
    <out>/tournaments/<slug>.json   everything one tournament page shows

The fields are described in docs/contract.md. The JSON holds data only, in English and ISO dates;
wording, Italian names and layout are the frontend's business.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from . import corrections
from .athletes import records
from .categories import views
from .clubs import regions
from .timing import starts as video_starts
from .tournament import Tournament

VERSION = 2


def venue(place: str) -> str:
    """'Pala Pellicone - Via della Stazione di Castel Fusa' → 'Pala Pellicone'.

    JudoManager cuts the address short, so only the venue name before it is kept.
    """
    return place.split(" - ")[0].strip()


# Kept in the saved tournaments for later use (stats across tournaments), not part of the contract yet.
_PRIVATE = {"person_id"}


def _public(obj) -> dict:
    return asdict(obj, dict_factory=lambda items: {k: v for k, v in items if k not in _PRIVATE})


def tournament_data(t: Tournament) -> dict:
    """One tournament, as its page needs it. Apply the corrections to ``t`` first."""
    recs = records(t)
    return {
        "version": VERSION,
        "slug": t.slug,
        "title": t.title,
        "date_from": t.date_from,
        "date_to": t.date_to,
        "venue": venue(t.place),
        "contests": len(t.contests),
        "athletes": [_public(r) for r in recs],
        "regions": [_public(r) for r in regions(recs)],
        "categories": [_public(v) for v in views(t)],
    }


def index_data(tournaments: list[dict]) -> dict:
    """The list of tournaments, newest first, and the totals shown on the home page."""
    items = sorted(tournaments, key=lambda d: (d["date_from"], d["slug"]), reverse=True)
    return {
        "version": VERSION,
        "tournaments": [{k: d[k] for k in ("slug", "title", "date_from", "date_to", "venue", "contests")}
                        | {"categories": len(d["categories"])} for d in items],
        "totals": {
            "tournaments": len(items),
            "contests": sum(d["contests"] for d in items),
            # People, not entries: someone in two tournaments counts once.
            "athletes": len({a["name"] for d in items for a in d["athletes"]}),
        },
    }


def export(folders: list[Path], corrections_dir: Path, out: Path) -> list[dict]:
    """Write the data of the tournaments saved in ``folders`` into ``out``; returns them."""
    data = []
    for folder in folders:
        t = Tournament.load(folder / "tournament.json")
        if corrections.hidden(corrections_dir / f"{t.slug}.json"):
            continue
        corrections.apply(t, corrections_dir / f"{t.slug}.json",
                          measured=lambda t, starts=folder / "starts.json": video_starts.apply(t, starts))
        data.append(tournament_data(t))
    (out / "tournaments").mkdir(parents=True, exist_ok=True)
    for d in data:
        _write(out / "tournaments" / f"{d['slug']}.json", d)
    _write(out / "index.json", index_data(data))
    return data


def _write(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
