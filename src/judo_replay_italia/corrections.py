"""Hand corrections: what the site shows differently from what the source says.

A list of entries, one for each correction. Most name a contest by its two athletes, with the moment of
the video where it really starts::

    [{"white": "Ada ROSSI", "blue": "Eva BIANCHI", "start": "4:29",
      "why": "JudoManager logged the start 7 minutes late"}]

Add ``"round": "1/32"`` when the same two athletes meet twice, and ``"video": "<YouTube id>"``
when the contest is in another video than the one the source links (or in none at all).
``"winner": "<athlete>"`` names who won a contest left without a result, with or without a ``"start"``.
``"wrong": true`` says the link is wrong and there is no better start: no link. The corrections are
applied each time the site's data are made, so they survive a new fetch.

The review page (``judoreplay review``) writes ``"start"`` and ``"wrong"`` entries, marked
``"why": "review"``; what it records without changing the site's data is in ``review_state``.

An entry ``{"title": "..."}`` replaces the tournament's title, when the source's is untidy.

An entry with only a ``"day"`` and a ``"video"`` is a video of the whole day beyond its mats', such
as the finals uploaded apart: ``judoreplay read`` reads it too, and ``match`` looks there for the
contests of that day not seen in their mat's videos.

An entry with a ``"day"`` and ``"mat"`` instead of two athletes is about a whole mat:

* ``"video": "<YouTube id>"`` is one more stream of that mat, for when the broadcast stopped and
  restarted in a new video. It is read on ``fetch``, and each contest goes to the video that covers it.
* ``"from": "3:48:00", "shift": -22`` moves the links of that mat from that moment of its video on
  by that many seconds: the broadcast was cut for a while, so the video lacks those seconds and
  every later contest is earlier in it than its time says. Add ``"video"`` when the mat has two.
* ``"times": "wrong"`` says the source's times for that mat are wrong (contests overlapping each
  other), so its contests get no link rather than a wrong one.
"""
from __future__ import annotations

import json
import re

from .tournament import Tournament, Video


class CorrectionError(ValueError):
    pass


def text(entries: list[dict]) -> str:
    """A corrections file as the repository keeps it: one entry a line, so a decision is a one-line diff."""
    return "[\n" + ",\n".join("  " + json.dumps(e, ensure_ascii=False) for e in entries) + "\n]\n"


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


def _check_id(who: str, video: str) -> None:
    if not re.fullmatch(r"[\w-]{11}", video):
        raise CorrectionError(f"{who}: not a YouTube video id: {video!r}")


def extra_videos(entries: list[dict]) -> list[Video]:
    """More streams of a mat, beyond the one the source links."""
    out = []
    for e in entries:
        if "mat" in e and "video" in e and "shift" not in e:
            _check_id(f"day {e['day']} mat {e['mat']}", e["video"])
            out.append(Video(video_id=e["video"], day=int(e["day"]), mat=int(e["mat"])))
    return out


def day_videos(entries: list[dict]) -> list[Video]:
    """Videos of a whole day, beyond its mats' (finals uploaded apart): mat 0."""
    out = []
    for e in entries:
        if "day" in e and "video" in e and "mat" not in e:
            _check_id(f"day {e['day']}", e["video"])
            out.append(Video(video_id=e["video"], day=int(e["day"]), mat=0))
    return out


def apply_to_tournament(t: Tournament, entries: list[dict]) -> None:
    """The corrections of the title and of whole mats."""
    for e in entries:
        if "title" in e:
            t.title = e["title"]
        elif "mat" in e:
            _apply_to_mat(t, e)
        elif "white" not in e and not ("day" in e and "video" in e):
            raise CorrectionError(f"not a correction: {e}")


def apply_to_contests(t: Tournament, entries: list[dict]) -> None:
    """The corrections of single contests."""
    for e in entries:
        if "white" in e:
            _apply_to_contest(t, e)


def _apply_to_mat(t: Tournament, e: dict) -> None:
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
        raise CorrectionError(f"day {e['day']} mat {e['mat']}: say \"video\", \"shift\" or \"times\"")


def _apply_to_contest(t: Tournament, e: dict) -> None:
    pair = {e["white"].casefold(), e["blue"].casefold()}
    found = [c for c in t.contests
             if {c.white.name.casefold(), c.blue.name.casefold()} == pair
             and ("round" not in e or c.round == e["round"])]
    who = f"{e['white']} vs {e['blue']}"
    if not found:
        raise CorrectionError(f"no contest {who}")
    if len(found) > 1:
        raise CorrectionError(f"{who} met more than once, add its \"round\"")
    c = found[0]
    if "winner" in e:
        side = {c.white.name.casefold(): "white", c.blue.name.casefold(): "blue"}.get(e["winner"].casefold())
        if not side:
            raise CorrectionError(f"{who}: the winner must be one of the two")
        c.winner = side
    elif not ({"start", "wrong"} & e.keys()):
        raise CorrectionError(f"{who}: say \"start\", \"winner\" or \"wrong\"")
    if "video" in e:
        _check_id(who, e["video"])
        c.video_id = e["video"]
    if "start" in e:
        c.offset = seconds(e["start"])
    elif e.get("wrong"):
        c.offset = None  # checked by hand and wrong, with no better start: no link rather than a wrong one
