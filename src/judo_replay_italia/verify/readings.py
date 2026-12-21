"""What was read on screen in one video, kept in a file one line per picture.

Lines are appended as pictures are read, so a run stopped halfway resumes where it stopped: a
second already read is not read again, nor a lost one (the text reader crashes on the same picture
every time: trying again would only download it again). When the
same second is written twice, the last line wins. A last line cut short by a crash is ignored.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .ports import TextLine


@dataclass(frozen=True)
class Reading:
    """The text read from the picture at ``second`` into the video."""

    second: float
    lines: tuple[TextLine, ...] = ()
    lost: bool = False  # the reader failed on the picture: nothing is known, unlike a picture without text


class ReadingsFile:
    def __init__(self, path: Path):
        self._path = path
        self._by_second: dict[float, Reading] = {}
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                try:
                    r = _reading(json.loads(line))
                except (ValueError, KeyError, TypeError):
                    continue  # a line cut short when the run stopped
                self._by_second[r.second] = r
        path.parent.mkdir(parents=True, exist_ok=True)
        # Written again whole, so that what comes next is not appended to a line cut short.
        path.write_text("".join(_line(r) for r in self._by_second.values()), encoding="utf-8")

    def has(self, second: float) -> bool:
        """Whether the picture at ``second`` was read, or lost."""
        return second in self._by_second

    def add(self, reading: Reading) -> None:
        with self._path.open("a", encoding="utf-8") as f:
            f.write(_line(reading))
        self._by_second[reading.second] = reading

    def get(self, second: float) -> Reading | None:
        return self._by_second.get(second)

    def all(self) -> list[Reading]:
        return sorted(self._by_second.values(), key=lambda r: r.second)


def _line(r: Reading) -> str:
    if r.lost:
        record = {"s": r.second, "lost": True}
    else:
        record = {"s": r.second, "t": [[x.text, round(x.left, 4), round(x.top, 4), round(x.width, 4),
                                        round(x.height, 4)] for x in r.lines]}
    return json.dumps(record, ensure_ascii=False) + "\n"


def _reading(d: dict) -> Reading:
    if d.get("lost"):
        return Reading(float(d["s"]), lost=True)
    return Reading(float(d["s"]), tuple(TextLine(t, left, top, w, h) for t, left, top, w, h in d["t"]))
