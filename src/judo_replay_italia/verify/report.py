"""The report of a run of ``judoreplay verify``, in Markdown: what it corrected, with the evidence,
what is left to check by hand, with links to the moment of the video, and every contest."""
from __future__ import annotations

from dataclasses import dataclass

from ..corrections import moment, seconds
from ..tournament import LEAD_SECONDS
from .decide import Decision
from .names import surname_of
from .search import Sighting


@dataclass
class Checked:
    """One video of the run: its decision, or why there is none."""

    day: int
    mat: int
    video_id: str
    decision: Decision | None = None
    unread: int = 0  # pictures the text reader crashed on, even on a second try
    failed: str = ""


def report(title: str, checked: list[Checked], when: str) -> str:
    out = [f"# Verify: {title}", "", f"Run {when}.", ""]
    out += _summary(checked)
    out += _corrections(checked)
    out += _to_check(checked)
    out += _every_contest(checked)
    return "\n".join(out).rstrip() + "\n"


def _summary(checked: list[Checked]) -> list[str]:
    out = ["| Day | Mat | Contests | Timed | Confirmed | Shifts | Starts | To check |",
           "|---|---|---|---|---|---|---|---|"]
    for c in checked:
        d = c.decision
        if d is None:
            out.append(f"| {c.day} | {c.mat} | failed: {c.failed} | | | | | |")
            continue
        timed = sum(s.start is not None for s in d.sightings)
        shifts = sum("shift" in e for e in d.corrections)
        out.append(f"| {c.day} | {c.mat} | {len(d.sightings)} | {timed} | {d.confirmed} | {shifts} | "
                   f"{len(d.corrections) - shifts} | {len(d.missing) + len(d.anomalies) + bool(c.unread)} |")
    return out + [""]


def _corrections(checked: list[Checked]) -> list[str]:
    out = ["## Corrections", ""]
    for c in checked:
        if c.decision is None or not c.decision.corrections:
            continue
        out.append(f"### Day {c.day}, mat {c.mat}")
        for e in c.decision.corrections:
            seen = e["seen"][0]
            evidence = f"seen at [{seen['at']}]({_link(c.video_id, seen['at'])}): \"{seen['read']}\""
            if "shift" in e:
                out.append(f"* **Shift {e['shift']:+d} s from {e['from']}**: {e['why'].removeprefix('verify: ')}; "
                           f"first {seen['contest']}, {evidence}")
            else:
                out.append(f"* **{seen['contest']}** ({e['round']}) from {e['start']}: "
                           f"{e['why'].removeprefix('verify: ')}; {evidence}")
        out.append("")
    return out if len(out) > 2 else out + ["None.", ""]


def _to_check(checked: list[Checked]) -> list[str]:
    out = ["## To check by hand", ""]
    for c in checked:
        lines = [f"* video failed: {c.failed}"] if c.failed else []
        d = c.decision
        if d is not None:
            for s in d.missing:
                where = (f"scoreboard seen at {_at(c.video_id, s.board)}, clock not read" if s.board is not None
                         else f"not found; JudoManager puts it at {_at(c.video_id, s.target.expected)}")
                lines.append(f"* {_contest(s)}: {where}")
            lines += [f"* {a}" for a in d.anomalies]
        if c.unread:
            lines.append(f"* {c.unread} pictures could not be read (the text reader crashed on them)")
        if lines:
            out += [f"### Day {c.day}, mat {c.mat}", *lines, ""]
    return out if len(out) > 2 else out + ["Nothing.", ""]


def _every_contest(checked: list[Checked]) -> list[str]:
    out = ["## Every contest", "",
           "Where JudoManager puts each contest, where its clock starts, by how much it is off.", ""]
    for c in checked:
        if c.decision is None:
            continue
        out += [f"### Day {c.day}, mat {c.mat}", "",
                "| JudoManager | Clock starts | Off | Scoreboard | Contest |", "|---|---|---|---|---|"]
        for s in c.decision.sightings:
            start = _at(c.video_id, s.start) if s.start is not None else ""
            off = (f"{s.delta:+d}" if s.start is not None else "start cut" if s.cut_in
                   else "no clock" if s.board is not None else "not found")
            board = moment(s.board) if s.board is not None else ""
            out.append(f"| {moment(max(0, s.target.expected))} | {start} | {off} | {board} | {_contest(s)} |")
        out.append("")
    return out


def _contest(s: Sighting) -> str:
    c = s.target.contest
    return f"{surname_of(c.white.name)} vs {surname_of(c.blue.name)} ({c.round})"


def _at(video_id: str, second: int) -> str:
    return f"[{moment(second)}]({_link(video_id, moment(second))})"


def _link(video_id: str, at: str) -> str:
    """A link opening the video a little before ``at``, as the site's links do."""
    return f"https://youtu.be/{video_id}?t={max(0, seconds(at) - LEAD_SECONDS)}"
