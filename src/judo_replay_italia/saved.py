"""A tournament's folder, ``tournaments/<slug>/``: its files, and how they combine into what the site shows.

    tournament.json     as imported from its source (``fetch``)
    starts.json         the starts read on the video (``match``)
    corrections.json    the corrections made by hand
    review.json         the state of its review

This is the only place that knows the files' names and the order they win over each other.
"""
from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from . import corrections
from .corrections import CorrectionError
from .review_state import ReviewState
from .timing import starts
from .timing.match import MatResult
from .timing.starts import StartsError
from .tournament import ContestId, Tournament, Video

JM, SHIFTED, VIDEO, HAND = "jm", "shifted", "video", "hand"  # where a link comes from

Slot = tuple[int, int]  # a day and a mat


class SavedError(ValueError):
    """A file of a tournament's folder says something that cannot be: the message names the file."""


@dataclass(frozen=True)
class Link:
    video: str
    second: int | None  # None: no link
    source: str  # JM, SHIFTED, VIDEO or HAND


class SavedTournament:
    def __init__(self, folder: Path):
        self.slug = folder.name
        self._tournament = folder / "tournament.json"
        self._starts = folder / "starts.json"
        self._corrections = folder / "corrections.json"
        self._review = folder / "review.json"

    @property
    def path(self) -> Path:
        return self._tournament

    def exists(self) -> bool:
        return self._tournament.exists()

    def imported(self) -> Tournament:
        """The tournament as its source gave it."""
        return Tournament.load(self._tournament)

    def save(self, t: Tournament) -> None:
        t.save(self._tournament)

    def starts(self) -> dict | None:
        """What was read on the videos; None when nothing was."""
        return starts.load(self._starts) if self._starts.exists() else None

    def save_starts(self, results: list[MatResult], videos: dict[Slot, list[str]],
                    methods: dict[Slot, str | None], matched: str) -> Path:
        starts.write(self._starts, results, videos, methods, matched)
        return self._starts

    def corrections(self) -> list[dict]:
        return _read(self._corrections, [])

    def save_corrections(self, entries: list[dict]) -> None:
        """An empty list leaves no file."""
        if entries:
            self._corrections.write_text(corrections.text(entries), encoding="utf-8")
        else:
            self._corrections.unlink(missing_ok=True)

    def review(self) -> ReviewState:
        return ReviewState(**_read(self._review, {}))

    def save_review(self, state: ReviewState) -> None:
        self._review.write_text(state.text(), encoding="utf-8")

    def extra_videos(self) -> list[Video]:
        """More streams of a mat, beyond the one the source links."""
        with _naming(self._corrections):
            return corrections.extra_videos(self.corrections())

    def day_videos(self) -> list[Video]:
        """Videos of a whole day, beyond its mats' (finals uploaded apart): mat 0."""
        with _naming(self._corrections):
            return corrections.day_videos(self.corrections())

    def videos_to_match(self) -> tuple[dict[Slot, list[str]], dict[int, list[str]]]:
        """The videos of each day and mat, in the order they were broadcast, and each day's extra ones."""
        by_mat: dict[Slot, list[str]] = {}
        for v in sorted(self.imported().videos, key=lambda v: (v.day, v.mat, v.stream_start or float("inf"))):
            by_mat.setdefault((v.day, v.mat), []).append(v.video_id)
        by_day: dict[int, list[str]] = {}
        for v in self.day_videos():
            by_day.setdefault(v.day, []).append(v.video_id)
        return by_mat, by_day

    def final(self) -> tuple[Tournament, dict[ContestId, Link]]:
        """The tournament as the site shows it, and where each contest's link comes from.

        Whole mats are corrected first (shifts, wrong times). The starts read on the video replace the
        source's times, shifted or not. The corrections of single contests win over both.
        """
        t, entries, read = self.imported(), self.corrections(), self.starts()
        imported = _links(t)
        with _naming(self._corrections):
            corrections.apply_to_tournament(t, entries)
        shifted = _links(t)
        if read is not None:
            with _naming(self._starts):
                starts.apply(t, read)
        measured = _links(t)
        with _naming(self._corrections):
            corrections.apply_to_contests(t, entries)
        looked_for = starts.by_contest(read) if read is not None else {}

        def source(c: ContestId, link: tuple[str, int | None]) -> str:
            if link != measured[c]:
                return HAND
            if c in looked_for:
                return VIDEO
            return SHIFTED if shifted[c] != imported[c] else JM

        return t, {c: Link(*link, source(c, link)) for c, link in _links(t).items()}


def all_in(tournaments: Path) -> list[SavedTournament]:
    """Every tournament saved in the folder ``tournaments``."""
    return [SavedTournament(p.parent) for p in sorted(tournaments.glob("*/tournament.json"))]


def _links(t: Tournament) -> dict[ContestId, tuple[str, int | None]]:
    return {c.id: (c.video_id, c.offset) for c in t.contests}


def _read(path: Path, missing):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else missing


@contextmanager
def _naming(path: Path) -> Iterator[None]:
    """Say which file is wrong."""
    try:
        yield
    except (CorrectionError, StartsError) as e:
        raise SavedError(f"{path}: {e}") from e
