"""Hand corrections for contests whose JudoManager start time is wrong.

Each tournament may have ``corrections.json`` beside its ``tournament.json``: a list of contests, named by their two
athletes, with the moment of the video where they really start::

    [{"white": "Ada ROSSI", "blue": "Eva BIANCHI", "start": "4:29",
      "why": "JudoManager logged the start 7 minutes late"}]

Add ``"round": "1/32"`` when the same two athletes meet twice, and ``"video": "<YouTube id>"``
when the contest is in another video than the one JudoManager links (or in none at all).
``"winner": "<athlete>"`` names who won a contest JudoManager left without a result, with or
without a ``"start"``. The corrections are applied each time the page is built, so they survive a new fetch from JudoManager.

From the review page (``judoreplay review``) come ``"ok": true`` (the link was checked and is
right: nothing changes) and ``"wrong": true`` (checked and wrong, with no better start: no link).

An entry ``{"title": "..."}`` replaces the tournament's title, when JudoManager's is untidy.

Entries that change no link, for the review page (docs/video-timing.md, "The review page"):
``{"method": "AI_CHECK"}`` a method label no reading recorded; ``{"day": 1, "mat": 2, "info": "..."}``
something about a mat the review page shows in grey; ``{"checked": "2026-12-23T01:50"}``
the tournament checked; ``{"hidden": true}`` the tournament left out of the site (a new import,
until the user shows it); ``{"closed": {"day": 1, "mat": 2, "video": "<id>", "first": 1234}}`` a passage
left out, dealt with.

An entry with only a ``"day"`` and a ``"video"`` is a video of the whole day beyond its mats', such
as the finals uploaded apart: ``judoreplay read`` reads it too, and ``match`` looks there for the
contests of that day not seen in their mat's videos.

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
from collections.abc import Callable
from pathlib import Path

from .tournament import Tournament, Video

FILE = "corrections.json"  # in the tournament's folder
REVIEW_ONLY = {"method", "checked", "closed", "info", "hidden"}  # keys of entries that change no link


def hidden(path: Path) -> bool:
    """Whether the tournament of the corrections file ``path`` is left out of the site."""
    return any(e.get("hidden") for e in _entries(path))


def with_hidden(entries: list[dict], hide: bool) -> list[dict]:
    """The corrections with the tournament hidden from the site, or shown."""
    return [e for e in entries if "hidden" not in e] + ([{"hidden": True}] if hide else [])


def hide(path: Path) -> None:
    """Leave the tournament of the corrections file ``path`` out of the site."""
    path.write_text(text(with_hidden(_entries(path), True)), encoding="utf-8")


def text(entries: list[dict]) -> str:
    """A corrections file as the repository keeps it: one entry a line, so a decision is a one-line diff."""
    return "[\n" + ",\n".join("  " + json.dumps(e, ensure_ascii=False) for e in entries) + "\n]\n"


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


def day_videos(path: Path) -> list[Video]:
    """Videos of a whole day, beyond its mats' (finals uploaded apart): mat 0."""
    out = []
    for e in _entries(path):
        if "day" in e and "video" in e and "mat" not in e:
            _check_id(path, f"day {e['day']}", e["video"])
            out.append(Video(video_id=e["video"], day=int(e["day"]), mat=0))
    return out


def apply(t: Tournament, path: Path, measured: Callable[[Tournament], None] | None = None) -> int:
    """Apply the corrections in ``path`` to ``t``; returns how many entries there are.

    Whole mats first (shifts, wrong times), then ``measured`` (the starts read on the video, which
    replace JudoManager's), then single contests, which win over both.
    """
    entries = _entries(path)
    for e in entries:
        if "title" in e:
            t.title = e["title"]
        elif REVIEW_ONLY & e.keys():
            continue
        elif "mat" in e:
            _apply_to_mat(t, path, e)
        elif "white" not in e and not ("day" in e and "video" in e):
            raise CorrectionError(f"{path}: not a correction: {e}")
    if measured is not None:
        measured(t)
    for e in entries:
        if "white" in e:
            _apply_to_contest(t, path, e)
    return len(entries)


def _apply_to_mat(t: Tournament, path: Path, e: dict) -> None:
    on_mat = [c for c in t.contests if c.day == int(e["day"]) and c.mat == int(e["mat"])]
    if e.get("times") == "wrong":
        for c in on_mat:
            c.offset = None
    elif "shift" in e:
        start, shift = seconds(e["from"]), int(e["shift"])
        for c in on_mat:
            if c.offset is not None and c.offset >= start and e.get("video", c.video_id) == c.video_id:
                c.offset = max(c.offset + shift, 0)
    elif "video" not in e:
        raise CorrectionError(f"{path}: day {e['day']} mat {e['mat']}: say \"video\", \"shift\" or \"times\"")


def _apply_to_contest(t: Tournament, path: Path, e: dict) -> None:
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
    elif not ({"start", "ok", "wrong"} & e.keys()):
        raise CorrectionError(f"{path}: {who}: say \"start\", \"winner\", \"ok\" or \"wrong\"")
    if "video" in e:
        _check_id(path, who, e["video"])
        c.video_id = e["video"]
    if "start" in e:
        c.offset = seconds(e["start"])
    elif e.get("wrong"):
        c.offset = None  # checked by hand and wrong, with no better start: no link rather than a wrong one
