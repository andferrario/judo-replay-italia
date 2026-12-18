"""A viewer that writes down every reading, so that a run stopped halfway resumes where it stopped.

Readings go to the video's working folder as they are made: thumbnails in one file, frames one
line each, appended. A new run reads them back and asks the real viewer only for what is missing.
A picture the reader failed on is not written down: the next run tries it again.
"""
from __future__ import annotations

import json
from pathlib import Path

from .ports import Reading, Viewer


class RememberingViewer:
    def __init__(self, viewer: Viewer, folder: Path):
        self._viewer = viewer
        self.duration = viewer.duration
        folder.mkdir(parents=True, exist_ok=True)
        self._thumbnails = folder / "thumbnails.json"
        self._frames_file = folder / "frames.jsonl"
        self._frames = {r.second: r for r in _load_lines(self._frames_file)}
        # Written again whole, so that what comes next is not appended to a line cut short.
        self._frames_file.write_text("".join(_line(r) for r in self._frames.values()), encoding="utf-8")

    def thumbnails(self) -> list[Reading]:
        if self._thumbnails.exists():
            return [_reading(d) for d in json.loads(self._thumbnails.read_text(encoding="utf-8"))]
        readings = self._viewer.thumbnails()
        if any(r.lost for r in readings):
            return readings
        part = self._thumbnails.with_suffix(".part")
        part.write_text(json.dumps([_record(r) for r in readings], ensure_ascii=False), encoding="utf-8")
        part.rename(self._thumbnails)
        return readings

    def frame(self, second: int) -> Reading:
        if second not in self._frames:
            reading = self._viewer.frame(second)
            if reading.lost:
                return reading
            with self._frames_file.open("a", encoding="utf-8") as f:
                f.write(_line(reading))
            self._frames[second] = reading
        return self._frames[second]


def _load_lines(path: Path) -> list[Reading]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            out.append(_reading(json.loads(line)))
        except (json.JSONDecodeError, KeyError):  # a line cut short when the run stopped
            pass
    return out


def _line(r: Reading) -> str:
    return json.dumps(_record(r), ensure_ascii=False) + "\n"


def _record(r: Reading) -> dict:
    return {"second": r.second, "lines": list(r.lines)}


def _reading(d: dict) -> Reading:
    return Reading(d["second"], tuple(d["lines"]))
