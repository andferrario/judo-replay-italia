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

Next to the hand file, ``<slug>.auto.json`` holds the corrections ``judoreplay verify`` found in
the videos, in the same format. A hand correction wins: an automatic start is dropped for a
contest the hand file gives a start, and automatic shifts for a mat the hand file shifts. Shifts
apply before starts, so a start, which is a moment of the video, is never shifted again.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .tournament import Contest, Tournament, Video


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


def auto_path(path: Path) -> Path:
    """Where ``judoreplay verify`` writes its corrections, next to the hand file ``path``."""
    return path.with_name(f"{path.stem}.auto.json")


def replace_automatic(path: Path, video_ids: set[str], entries: list[dict]) -> Path:
    """Write ``entries`` as the automatic corrections of the videos ``video_ids``, keeping the
    other videos' ones; ``path`` is the hand file. Returns the file written."""
    auto = auto_path(path)
    kept = [e for e in _entries(auto) if e.get("video") not in video_ids]
    auto.write_text(json.dumps(kept + entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return auto


def apply(t: Tournament, path: Path) -> int:
    """Apply the hand corrections in ``path`` and the automatic ones next to it to ``t``; returns
    how many entries were applied."""
    hand, auto = _entries(path), _entries(auto_path(path))
    hand_shifted = {_mat(e) for e in hand if "shift" in e}
    entries = [(path, e) for e in hand] + [(auto_path(path), e) for e in auto
                                           if not ("shift" in e and _mat(e) in hand_shifted)]
    entries.sort(key=lambda pe: _order(pe[1]))  # stable: hand entries stay before automatic ones
    started: set[int] = set()  # contests given a start by hand
    applied = 0
    for source, e in entries:
        if "title" in e:
            t.title = e["title"]
        elif "mat" in e:
            _apply_to_mat(t, source, e)
        else:
            c = _contest(t, source, e)
            if source != path and "start" in e and id(c) in started:
                continue
            _apply_to_contest(source, e, c)
            if source == path and "start" in e:
                started.add(id(c))
        applied += 1
    return applied


def _order(e: dict) -> int:
    if "shift" in e:
        return 1
    return 2 if "white" in e else 0


def _mat(e: dict) -> tuple[int, int]:
    return int(e["day"]), int(e["mat"])


def _apply_to_mat(t: Tournament, path: Path, e: dict) -> None:
    on_mat = [c for c in t.contests if (c.day, c.mat) == _mat(e)]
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


def _contest(t: Tournament, path: Path, e: dict) -> Contest:
    pair = {e["white"].casefold(), e["blue"].casefold()}
    found = [c for c in t.contests
             if {c.white.name.casefold(), c.blue.name.casefold()} == pair
             and ("round" not in e or c.round == e["round"])]
    who = f"{e['white']} vs {e['blue']}"
    if not found:
        raise CorrectionError(f"{path}: no contest {who}")
    if len(found) > 1:
        raise CorrectionError(f"{path}: {who} met more than once, add its \"round\"")
    return found[0]


def _apply_to_contest(path: Path, e: dict, c: Contest) -> None:
    who = f"{e['white']} vs {e['blue']}"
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
