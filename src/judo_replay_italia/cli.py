"""Timestamped YouTube links for every contest of a JudoManager tournament."""

from __future__ import annotations

import argparse
import shlex
import sys
from functools import partial
from pathlib import Path

from . import __version__, checks
from .export import export
from .importer import import_tournament
from .judomanager import JudoManager
from .saved import SavedError, SavedTournament, all_in
from .source import SourceError
from .youtube import stream_info


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="judoreplay", description=__doc__)
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_fetch = sub.add_parser("fetch", help="fetch a tournament and save it in tournaments/<slug>")
    p_fetch.add_argument("url", help="JudoManager competition link (or its slug)")
    p_fetch.add_argument("-o", "--out", type=Path, default=Path("tournaments"), help="output folder")
    p_fetch.add_argument("--refresh-videos", action="store_true",
                         help="ask YouTube again for stream times already saved")

    p_export = sub.add_parser("export", help="write the website's data (see docs/contract.md)")
    p_export.add_argument("--tournaments", type=Path, default=Path("tournaments"),
                          help="folder of saved tournaments (default: tournaments)")
    p_export.add_argument("-o", "--out", type=Path, default=Path("data"), help="output folder (default: data)")

    p_check = sub.add_parser("check", help="what the saved data alone say about the links, and the plan for each mat")
    p_check.add_argument("slugs", nargs="*", help="tournaments to check (default: all)")
    p_check.add_argument("--tournaments", type=Path, default=Path("tournaments"),
                         help="folder of saved tournaments (default: tournaments)")

    p_read = sub.add_parser("read", help="read a tournament's videos as a plan asks (on a Mac, needs --extra video)")
    p_read.add_argument("slug", help="tournament to read")
    p_read.add_argument("--plan", choices=["guided", "wide"], required=True,
                        help="guided: around JudoManager's times; wide: every 30 s, then fine where contests start")
    p_read.add_argument("--mat", action="append", default=[], metavar="DAY:MAT",
                        help="only this day and mat (repeatable); the days' extra videos are read only without it")
    p_read.add_argument("--per-hour", type=float, default=3.0,
                        help="hours of video downloaded per hour at most, all mats together (default: 3)")
    p_read.add_argument("--tournaments", type=Path, default=Path("tournaments"),
                        help="folder of saved tournaments (default: tournaments)")
    p_read.add_argument("--work", type=Path, default=Path(".verify"),
                        help="where what is read goes, <work>/<slug>/<video>.jsonl (default: .verify)")
    p_read.add_argument("--at-once", type=int, default=6, help="mats read at the same time (default: 6)")
    p_read.add_argument("--open-through", metavar="INTERFACE",
                        help="open the videos through this network interface, as the phone's en7; "
                             "segments are still downloaded by the default route")

    p_match = sub.add_parser("match", help="match what was read to the contests and time them")
    p_match.add_argument("slug", help="tournament to match")
    p_match.add_argument("--tournaments", type=Path, default=Path("tournaments"),
                         help="folder of saved tournaments; starts.json goes next to tournament.json")
    p_match.add_argument("--work", type=Path, default=Path(".verify"), help="where `read` put what it read")

    p_review = sub.add_parser("review", help="open the review page of every tournament")
    p_review.add_argument("--tournaments", type=Path, default=Path("tournaments"),
                          help="folder of saved tournaments (default: tournaments)")
    p_review.add_argument("--port", type=int, default=8765, help="local port (default: 8765)")
    p_review.add_argument("--notes", type=Path, default=NOTES, help=f"where the notes go (default: {NOTES})")

    p_notes = sub.add_parser("notes", help="print the notes written in the review page")
    p_notes.add_argument("slugs", nargs="*", help="tournaments (default: every one with notes)")
    p_notes.add_argument("--notes", type=Path, default=NOTES, help=f"where the notes are (default: {NOTES})")

    args = parser.parse_args(argv)
    try:
        return _run(args, sys.argv[1:] if argv is None else argv)
    except (SourceError, SavedError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


def _run(args: argparse.Namespace, argv: list[str]) -> int:
    if args.command == "fetch":
        return _fetch(args.url, args.out, args.refresh_videos)
    if args.command == "export":
        return _export(args.tournaments, args.out)
    if args.command == "check":
        return _check(args.tournaments, args.slugs)
    if args.command == "review":
        return _review(args.tournaments, args.port, args.notes)
    if args.command == "notes":
        return _notes(args.notes, args.slugs)
    if args.command == "match":
        return _match(SavedTournament(args.tournaments / args.slug), args.work / args.slug)
    try:
        mats = [(int(d), int(m)) for d, m in (x.split(":") for x in args.mat)]
    except ValueError:
        print("Error: --mat is DAY:MAT, as 1:3", file=sys.stderr)
        return 1
    return _read(SavedTournament(args.tournaments / args.slug), args.plan, mats, args.per_hour, args.work,
                 args.at_once, "judoreplay " + shlex.join(argv), args.open_through)


def _fetch(link: str, tournaments: Path, refresh_videos: bool) -> int:
    done = import_tournament(JudoManager(), link, tournaments, stream_info, refresh_videos,
                             warn=lambda line: print(line, file=sys.stderr))
    contests = done.tournament.contests
    placed = sum(c.offset is not None for c in contests)
    walkovers = sum(c.walkover for c in contests)
    print(f"  {len(contests)} contests, {placed} placed in a video, {walkovers} walkovers")
    print(f"Saved: {done.saved.path.resolve()}"
          + ("\nHidden from the site: show it from the review page (`judoreplay review`)." if done.new else ""))
    return 0


def _export(tournaments: Path, out: Path) -> int:
    data = export(all_in(tournaments), out)
    print(f"{len(data)} tournaments written to {out.resolve()}")
    return 0


def _check(folder: Path, slugs: list[str]) -> int:
    for saved in [SavedTournament(folder / s) for s in slugs] or all_in(folder):
        if not saved.exists():
            return _not_saved(saved)
        t = saved.imported()
        findings = checks.check(t)
        print(f"{t.slug}: {len(findings) or 'no'} finding{'s' * (len(findings) != 1)}")
        for f in findings:
            print(f"  {f}")
        mats = sorted({(c.day, c.mat) for c in t.contests if not c.walkover})
        wide = [f"{d}:{m}" for d, m in mats if checks.suggested_plan(findings, d, m) == "wide"]
        print("  plan: guided" + (f"; wide for {', '.join(wide)}" if wide else ""))
    return 0


def _not_saved(saved: SavedTournament) -> int:
    print(f"Error: no saved tournament at {saved.path}", file=sys.stderr)
    return 1


NOTES = Path(".verify/notes")  # the review page's notes: on this computer only
PAUSED = 2  # exit code of `read` when YouTube refused: nothing to fix, resume later with the same command


def _read(saved: SavedTournament, plan: str, mats: list[tuple[int, int]], per_hour: float, work: Path, at_once: int,
          again: str, open_through: str | None = None) -> int:
    from .timing import plans
    from .timing.isolated import IsolatedReader
    from .timing.read import (
        CannotRead,
        Pace,
        Paused,
        mats_without_video,
        read_tournament,
    )
    from .timing.vision import VisionReader, shrink
    from .timing.youtube import YouTubePictures, address_of

    open_pictures = YouTubePictures
    if open_through:
        address = address_of(open_through)
        if address is None:
            print(f"Error: {open_through} has no address: is the phone connected, with its hotspot on?",
                  file=sys.stderr)
            return 1
        open_pictures = partial(YouTubePictures, open_from=address)
        print(f"Opening the videos through {open_through} ({address})", flush=True)
    if not saved.exists():
        return _not_saved(saved)
    t = saved.imported()
    t.videos += saved.day_videos()
    missing = mats_without_video(t)
    if missing:
        for day, mat in missing:
            print(f"Error: day {day} mat {mat} has contests but no video", file=sys.stderr)
        return 1
    try:
        done = read_tournament(t, plans.guided if plan == "guided" else plans.wide_fine, mats, open_pictures,
                               lambda: IsolatedReader(VisionReader, retouch=shrink), work / t.slug, at_once,
                               Pace(per_hour * 3600), extra_plan=plans.wide_fine,
                               say=lambda line: print(line, flush=True))
    except CannotRead as e:
        for problem in e.problems:
            print(f"Error: {problem}", file=sys.stderr)
        return 1
    except Paused as e:
        print(f"Paused: YouTube refused while opening the videos ({e}); nothing more was asked of it.\n"
              f"Resume later with: {again}")
        return PAUSED
    failed = [d for d in done if d.failed]
    print(f"{len(done) - len(failed)} of {len(done)} mats read into {(work / t.slug).resolve()}")
    if any(d.paused for d in done):
        print(f"Paused: YouTube refused; what was read is kept. Resume later with: {again}")
        return PAUSED
    return 1 if failed else 0


def _match(saved: SavedTournament, work: Path) -> int:
    from collections import Counter
    from datetime import datetime

    from .timing.match import match_tournament
    from .timing.read import done_marker, done_method
    from .timing.readings import ReadingsFile

    if not saved.exists():
        return _not_saved(saved)
    t = saved.imported()
    mat_videos, day_videos = saved.videos_to_match()
    every = [v for ids in [*mat_videos.values(), *day_videos.values()] for v in ids]
    unread = [v for v in every if not (work / f"{v}.jsonl").exists()]
    if unread:
        print(f"Error: not read yet: {', '.join(unread)}; run judoreplay read {t.slug}", file=sys.stderr)
        return 1
    for day, mat in [*mat_videos, *((d, 0) for d in day_videos)]:
        if not done_marker(work, day, mat).exists():
            print(f"Warning: day {day} " + (f"mat {mat}" if mat else "extra videos")
                  + f" was not read to the end; run judoreplay read {t.slug}", file=sys.stderr)
    results = match_tournament(t.contests, mat_videos, day_videos, lambda v: ReadingsFile(work / f"{v}.jsonl").all())
    no_board = [v for r in results for v in r.no_scoreboard]
    if no_board:
        print(f"Error: no broadcast scoreboard found in {', '.join(no_board)}: nothing written", file=sys.stderr)
        return 1
    slots = {**mat_videos, **{(d, 0): ids for d, ids in day_videos.items()}}
    path = saved.save_starts(results, slots, {s: done_method(work, *s) for s in slots},
                             datetime.now().isoformat(timespec="minutes"))
    for r in results:
        if r.timed:
            how = Counter(x.how for x in r.timed)
            print(f"day {r.day} mat {r.mat}: {len(r.timed)} contests: "
                  + ", ".join(f"{n} {k}" for k, n in how.most_common()) + f"; {len(r.strays)} left out")
    print(f"Saved: {path.resolve()}")
    return 0


def _notes(folder: Path, slugs: list[str]) -> int:
    from .backoffice import notes

    paths = [folder / f"{s}.json" for s in slugs] if slugs else sorted(folder.glob("*.json"))
    written = [(p.stem, notes.load(p)) for p in paths]
    for slug, ns in written:
        if ns:
            print(notes.told(slug, ns))
    if not any(ns for _, ns in written):
        print("No notes.")
    return 0


def _review(tournaments: Path, port: int, notes_dir: Path) -> int:
    from .backoffice.review import serve

    server = serve(tournaments, port, notes_dir)
    # "localhost", not 127.0.0.1: YouTube refuses to embed some videos in a page served from a bare IP.
    print(f"Review page: http://localhost:{port}/  (decisions go to {tournaments}/<slug>/; Ctrl-C to stop)",
          flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
