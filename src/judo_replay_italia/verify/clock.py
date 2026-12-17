"""Reading the contest clock in text read from the video: '4:00', OCR noise around it allowed ('Lm4:00')."""
from __future__ import annotations

import re

LONGEST_CONTEST = 300  # seconds on the clock at the start of the longest regular contest (5:00)

_CLOCK = re.compile(r"(?<!\d)(\d{1,2}):([0-5]\d)(?!\d)")


def clocks(lines: tuple[str, ...]) -> list[int]:
    """Every clock-like value on screen, in seconds."""
    return [int(m) * 60 + int(s) for line in lines for m, s in _CLOCK.findall(line)
            if int(m) * 60 + int(s) <= LONGEST_CONTEST]


def full_time(lines: tuple[str, ...]) -> int | None:
    """The contest's length, read from its clock before it starts: the longest whole-minute clock
    on screen. None when there is none, as when the contest is already under way."""
    return max((c for c in clocks(lines) if c % 60 == 0), default=None)


def running(lines: tuple[str, ...], full: int, since: int) -> bool:
    """The clock has started: it shows less than ``full``, but no less than ``since`` seconds of
    contest could have taken (other clocks on screen, of other mats, are not taken for it)."""
    return any(full - since <= c < full for c in clocks(lines))
