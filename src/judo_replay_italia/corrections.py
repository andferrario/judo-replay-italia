"""Hand corrections for contests whose JudoManager start time is wrong.

Each tournament may have ``corrections/<slug>.json``: a list of contests, named by their two
athletes, with the moment of the video where they really start::

    [{"white": "Francesco LAPI", "blue": "Matteo GUALANDI", "start": "4:29",
      "why": "JudoManager logged the start 7 minutes late"}]

Add ``"round": "1/32"`` when the same two athletes meet twice, and ``"video": "<YouTube id>"``
when the contest is in another video than the one JudoManager links (or in none at all).
``"winner": "<athlete>"`` names who won a contest JudoManager left without a result, with or
without a ``"start"``. The corrections are applied each time the page is built, so they survive a new fetch from JudoManager.

An entry ``{"title": "..."}`` replaces the tournament's title, when JudoManager's is untidy.

An entry with a ``"day"`` and ``"mat"`` instead of two athletes is about a whole mat:

* ``"video": "<YouTube id>"`` is one more stream of that mat, for when the broadcast stopped and
  restarted in a new video. It is read on ``fetch``, and each contest goes to the video that covers it.
* ``"from": "3:48:00", "shift": -22`` moves the links of that mat from that moment of its video on
  by that many seconds: the broadcast was cut for a while, so the video lacks those seconds and
  every later contest is earlier in it than its time says. Add ``"video"`` when the mat has two.
* ``"times": "wrong"`` says JudoManager's times for that mat are wrong (contests overlapping each
  other), so its contests get no link rather than a wrong one.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .tournament import Tournament, Video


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


def moment(seconds_in: int) -> str:
    """The inverse of :func:`seconds`: 4469 as '1:14:29'."""
    h, rest = divmod(max(0, int(seconds_in)), 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}"


def _entries(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def _check_id(path: Path, who: str, video: str) -> None:
    if not re.fullmatch(r"[\w-]{11}", video):
        raise CorrectionError(f"{path}: {who}: not a YouTube video id: {video!r}")


def extra_videos(path: Path) -> list[Video]:
    """More streams of a mat, beyond the one JudoManager links."""
    out = []
    for e in _entries(path):
        if "mat" in e and "video" in e and "shift" not in e:
            _check_id(path, f"day {e['day']} mat {e['mat']}", e["video"])
            out.append(Video(video_id=e["video"], day=int(e["day"]), mat=int(e["mat"])))
    return out


def apply(t: Tournament, path: Path) -> int:
    """Move the corrected contests of ``t`` to their real start; returns how many were corrected."""
    entries = _entries(path)
    for e in entries:
        if "title" in e:
            t.title = e["title"]
            continue
        if "mat" in e:
            if e.get("times") == "wrong":
                for c in t.contests:
                    if c.day == int(e["day"]) and c.mat == int(e["mat"]):
                        c.offset = None
            elif "shift" in e:
                start, shift = seconds(e["from"]), int(e["shift"])
                for c in t.contests:
                    if (c.day == int(e["day"]) and c.mat == int(e["mat"]) and c.offset is not None
                            and c.offset >= start and e.get("video", c.video_id) == c.video_id):
                        c.offset = max(c.offset + shift, 0)
            elif "video" not in e:
                raise CorrectionError(f"{path}: day {e['day']} mat {e['mat']}: say \"video\", \"shift\" or \"times\"")
            continue
        pair = {e["white"].casefold(), e["blue"].casefold()}
        found = [c for c in t.contests
                 if {c.white.name.casefold(), c.blue.name.casefold()} == pair
                 and ("round" not in e or c.round == e["round"])]
        who = f"{e['white']} vs {e['blue']}"
        if not found:
            raise CorrectionError(f"{path}: no contest {who}")
        if len(found) > 1:
            raise CorrectionError(f"{path}: {who} met more than once, add its \"round\"")
        c = found[0]
        if "winner" in e:
            side = {c.white.name.casefold(): "white", c.blue.name.casefold(): "blue"}.get(e["winner"].casefold())
            if not side:
                raise CorrectionError(f"{path}: {who}: the winner must be one of the two")
            c.winner = side
        elif "start" not in e:
            raise CorrectionError(f"{path}: {who}: say \"start\" or \"winner\"")
        if "video" in e:
            _check_id(path, who, e["video"])
            c.video_id = e["video"]
        if "start" in e:
            c.offset = seconds(e["start"])
    return len(entries)
