"""Importing a tournament: its source gives the results, YouTube when each video was broadcast, and each
contest gets its point of the video from the two (``tournament.place``)."""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path

from .saved import SavedTournament
from .source import TournamentSource
from .tournament import Tournament, Video, place
from .youtube import StreamInfo


@dataclass(frozen=True)
class Imported:
    tournament: Tournament
    saved: SavedTournament
    new: bool  # imported for the first time


def import_tournament(source: TournamentSource, link: str, tournaments: Path,
                      stream_info: Callable[[str], StreamInfo], refresh_videos: bool = False,
                      say: Callable[[str], None] = print, warn: Callable[[str], None] = print) -> Imported:
    """Fetch the tournament at ``link`` and save it in the folder ``tournaments``. What was already read and
    corrected stays; a new tournament is hidden from the site until the user shows it."""
    t = source.fetch(link)
    saved = SavedTournament(tournaments / t.slug)
    say(f"{t.title} ({t.date_from}) – {len(t.contests)} contests")
    listed = {v.video_id for v in t.videos}
    t.videos += [v for v in saved.extra_videos() if v.video_id not in listed]
    new = not saved.exists()
    known = {} if new or refresh_videos else {v.video_id: v for v in saved.imported().videos if v.stream_start}
    _resolve_streams(t.videos, known, stream_info, say, warn)
    place(t)
    saved.save(t)
    if new:
        saved.save_review(replace(saved.review(), hidden=True))
    return Imported(t, saved, new)


def _resolve_streams(videos: list[Video], known: dict[str, Video], stream_info: Callable[[str], StreamInfo],
                     say: Callable[[str], None], warn: Callable[[str], None]) -> None:
    """Fill each video's stream start and end, reusing what is ``known`` from a previous import."""
    todo = []
    for v in videos:
        if v.video_id in known:
            k = known[v.video_id]
            v.title, v.stream_start, v.stream_end, v.duration = k.title, k.stream_start, k.stream_end, k.duration
        else:
            todo.append(v)

    def resolve(v: Video) -> None:
        try:
            info = stream_info(v.video_id)
        except Exception as e:  # a private or deleted video must not stop the others
            warn(f"  day {v.day} mat {v.mat}: cannot read video {v.video_id} ({e})")
            return
        v.title, v.stream_start, v.stream_end, v.duration = info.title, info.start, info.end, info.duration
        state = "ok" if info.start else "no stream start time"
        say(f"  day {v.day} mat {v.mat}: {v.video_id} {state}")

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(resolve, todo))
