"""Reading a contest clock in a line of text: "4:00", "3:56", "1:05"."""
from __future__ import annotations

import re

_CLOCK = re.compile(r"(?<![\d:])(\d{1,2}):([0-5]\d)(?![\d:])")


def clock(text: str) -> int | None:
    """The seconds a line shows as a clock, if the line is a clock and little else."""
    m = _CLOCK.search(text)
    if not m or len(text.strip()) > len(m.group(0)) + 3:  # a clock, maybe with a stray mark read next to it
        return None
    return int(m.group(1)) * 60 + int(m.group(2))
