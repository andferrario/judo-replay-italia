"""Hand corrections for contests whose JudoManager start time is wrong.

Each tournament may have ``corrections/<slug>.json``: a list of contests, named by their two
athletes, with the moment of the video where they really start::

    [{"white": "Francesco LAPI", "blue": "Matteo GUALANDI", "start": "4:29",
      "why": "JudoManager logged the start 7 minutes late"}]

Add ``"round": "1/32"`` when the same two athletes meet twice, and ``"video": "<YouTube id>"``
when the contest is in another video than the one JudoManager links (or in none at all). The
corrections are applied each time the page is built, so they survive a new fetch from JudoManager.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .tournament import Tournament


class CorrectionError(ValueError):
    pass


def seconds(moment: str) -> int:
    """'4:29' or '1:02:03' as seconds into the video."""
    try:
        parts = [int(p) for p in moment.split(":")]
    except ValueError:
        raise CorrectionError(f"not a video time: {moment!r} (use m:ss or h:mm:ss)") from None
    if not 2 <= len(parts) <= 3 or any(p < 0 for p in parts) or any(p > 59 for p in parts[1:]):
        raise CorrectionError(f"not a video time: {moment!r} (use m:ss or h:mm:ss)")
    total = 0
    for p in parts:
        total = total * 60 + p
    return total


def apply(t: Tournament, path: Path) -> int:
    """Move the corrected contests of ``t`` to their real start; returns how many were corrected."""
    if not path.exists():
        return 0
    entries = json.loads(path.read_text(encoding="utf-8"))
    for e in entries:
        pair = {e["white"].casefold(), e["blue"].casefold()}
        found = [c for c in t.contests
                 if {c.white.name.casefold(), c.blue.name.casefold()} == pair
                 and ("round" not in e or c.round == e["round"])]
        who = f"{e['white']} vs {e['blue']}"
        if not found:
            raise CorrectionError(f"{path}: no contest {who}")
        if len(found) > 1:
            raise CorrectionError(f"{path}: {who} met more than once, add its \"round\"")
        if "video" in e:
            if not re.fullmatch(r"[\w-]{11}", e["video"]):
                raise CorrectionError(f"{path}: {who}: not a YouTube video id: {e['video']!r}")
            found[0].video_id = e["video"]
        found[0].offset = seconds(e["start"])
    return len(entries)
