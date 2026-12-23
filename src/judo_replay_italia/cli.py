"""Timestamped YouTube links for every contest of a JudoManager tournament."""

from __future__ import annotations

import argparse
import shlex
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

from . import __version__, checks, corrections, export
from .judomanager import JudoManagerError, fetch
from .tournament import Tournament, Video, build, videos_of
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
    p_fetch.add_argument("--corrections", type=Path, default=Path("corrections"),
                         help="folder of hand corrections, read for a mat's extra streams (default: corrections)")

    p_export = sub.add_parser("export", help="write the website's data (see docs/contract.md)")
    p_export.add_argument("--tournaments", type=Path, default=Path("tournaments"),
                          help="folder of saved tournaments (default: tournaments)")
    p_export.add_argument("-o", "--out", type=Path, default=Path("data"), help="output folder (default: data)")
    p_export.add_argument("--corrections", type=Path, default=Path("corrections"),
                          help="folder of hand corrections, <slug>.json (default: corrections)")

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
    p_read.add_argument("--corrections", type=Path, default=Path("corrections"),
                        help="folder of hand corrections, read for the days' extra videos")
    p_read.add_argument("--open-through", metavar="INTERFACE",
                        help="open the videos through this network interface, as the phone's en7; "
                             "segments are still downloaded by the default route")

    p_match = sub.add_parser("match", help="match what was read to the contests and time them")
    p_match.add_argument("slug", help="tournament to match")
    p_match.add_argument("--tournaments", type=Path, default=Path("tournaments"),
                         help="folder of saved tournaments; starts.json goes next to tournament.json")
    p_match.add_argument("--work", type=Path, default=Path(".verify"), help="where `read` put what it read")
    p_match.add_argument("--corrections", type=Path, default=Path("corrections"),
                         help="folder of hand corrections, read for the days' extra videos")

    p_review = sub.add_parser("review", help="open the review page of every tournament")
    p_review.add_argument("--tournaments", type=Path, default=Path("tournaments"),
                          help="folder of saved tournaments (default: tournaments)")
    p_review.add_argument("--corrections", type=Path, default=Path("corrections"),
                          help="folder of hand corrections, where the decisions go (default: corrections)")
    p_review.add_argument("--port", type=int, default=8765, help="local port (default: 8765)")
    p_review.add_argument("--notes", type=Path, default=NOTES, help=f"where the notes go (default: {NOTES})")

    p_notes = sub.add_parser("notes", help="print the notes written in the review page")
    p_notes.add_argument("slugs", nargs="*", help="tournaments (default: every one with notes)")
    p_notes.add_argument("--notes", type=Path, default=NOTES, help=f"where the notes are (default: {NOTES})")

    args = parser.parse_args(argv)
    if args.command == "check":
        return _check(args.tournaments, args.slugs)
    if args.command == "review":
        return _review(args.tournaments, args.corrections, args.port, args.notes)
    if args.command == "notes":
        return _notes(args.notes, args.slugs)
    if args.command == "match":
        return _match(args.tournaments / args.slug, args.work / args.slug, args.corrections / f"{args.slug}.json")
    if args.command == "read":
        try:
            mats = [(int(d), int(m)) for d, m in (x.split(":") for x in args.mat)]
        except ValueError:
            print("Error: --mat is DAY:MAT, as 1:3", file=sys.stderr)
            return 1
        again = "judoreplay " + shlex.join(sys.argv[1:] if argv is None else argv)
        return _read(args.tournaments / args.slug / "tournament.json", args.plan, mats, args.per_hour, args.work,
                     args.at_once, args.corrections, again, args.open_through)
    if args.command == "export":
        folders = sorted(p.parent for p in args.tournaments.glob("*/tournament.json"))
        try:
            data = export.export(folders, args.corrections, args.out)
        except corrections.CorrectionError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        print(f"{len(data)} tournaments written to {args.out.resolve()}")
        return 0

    try:
        comp = fetch(args.url)
    except JudoManagerError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    folder = args.out / comp.slug
    print(f"{comp.title} ({comp.date_from}) – {len(comp.contests)} contests")

    videos = videos_of(comp)
    try:
        extra = corrections.extra_videos(args.corrections / f"{comp.slug}.json")
    except corrections.CorrectionError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    videos += [v for v in extra if v.video_id not in {w.video_id for w in videos}]
    _resolve_streams(videos, folder / "tournament.json", refresh=args.refresh_videos)

    t = build(comp, videos, source=args.url)
    new = not (folder / "tournament.json").exists()
    t.save(folder / "tournament.json")
    if new:  # a new import stays off the site until the user shows it from the review page
        corrections.hide(args.corrections / f"{comp.slug}.json")
    placed = sum(c.offset is not None for c in t.contests)
    walkovers = sum(c.walkover for c in t.contests)
    print(f"  {len(t.contests)} contests, {placed} placed in a video, {walkovers} walkovers")
    print(f"Saved: {(folder / 'tournament.json').resolve()}"
          + ("\nHidden from the site: show it from the review page (`judoreplay review`)." if new else ""))
    return 0


def _check(folder: Path, slugs: list[str]) -> int:
    paths = [folder / s / "tournament.json" for s in slugs] or sorted(folder.glob("*/tournament.json"))
    for path in paths:
        if not path.exists():
            print(f"Error: no saved tournament at {path}", file=sys.stderr)
            return 1
        t = Tournament.load(path)
        findings = checks.check(t)
        print(f"{t.slug}: {len(findings) or 'no'} finding{'s' * (len(findings) != 1)}")
        for f in findings:
            print(f"  {f}")
        mats = sorted({(c.day, c.mat) for c in t.contests if not c.walkover})
        wide = [f"{d}:{m}" for d, m in mats if checks.suggested_plan(findings, d, m) == "wide"]
        print("  plan: guided" + (f"; wide for {', '.join(wide)}" if wide else ""))
    return 0


NOTES = Path(".verify/notes")  # the review page's notes: on this computer only
PAUSED = 2  # exit code of `read` when YouTube refused: nothing to fix, resume later with the same command


def _read(path: Path, plan: str, mats: list[tuple[int, int]], per_hour: float, work: Path, at_once: int,
          corrections_dir: Path, again: str, open_through: str | None = None) -> int:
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
    if not path.exists():
        print(f"Error: no saved tournament at {path}", file=sys.stderr)
        return 1
    t = Tournament.load(path)
    t.videos += corrections.day_videos(corrections_dir / f"{t.slug}.json")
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


def _match(folder: Path, work: Path, corrections_path: Path) -> int:
    from collections import Counter
    from datetime import datetime

    from .timing import starts
    from .timing.match import match_tournament
    from .timing.read import done_marker, done_method
    from .timing.readings import ReadingsFile

    if not (folder / "tournament.json").exists():
        print(f"Error: no saved tournament at {folder}", file=sys.stderr)
        return 1
    t = Tournament.load(folder / "tournament.json")
    mat_videos: dict[tuple[int, int], list[str]] = {}
    for v in sorted(t.videos, key=lambda v: (v.day, v.mat, v.stream_start or float("inf"))):
        mat_videos.setdefault((v.day, v.mat), []).append(v.video_id)
    day_videos: dict[int, list[str]] = {}
    for v in corrections.day_videos(corrections_path):
        day_videos.setdefault(v.day, []).append(v.video_id)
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
    starts.write(folder / "starts.json", results, slots, {s: done_method(work, *s) for s in slots},
                 datetime.now().isoformat(timespec="minutes"))
    for r in results:
        if r.timed:
            how = Counter(x.how for x in r.timed)
            print(f"day {r.day} mat {r.mat}: {len(r.timed)} contests: "
                  + ", ".join(f"{n} {k}" for k, n in how.most_common()) + f"; {len(r.strays)} left out")
    print(f"Saved: {(folder / 'starts.json').resolve()}")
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


def _review(tournaments: Path, corrections_dir: Path, port: int, notes_dir: Path) -> int:
    from .backoffice.review import serve

    server = serve(tournaments, corrections_dir, port, notes_dir)
    # "localhost", not 127.0.0.1: YouTube refuses to embed some videos in a page served from a bare IP.
    print(f"Review page: http://localhost:{port}/  (decisions go to {corrections_dir}/<slug>.json; Ctrl-C to stop)",
          flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


def _resolve_streams(videos: list[Video], saved: Path, refresh: bool) -> None:
    """Fill each video's stream start and end, reusing values saved by a previous run."""
    known = {}
    if saved.exists() and not refresh:
        known = {v.video_id: v for v in Tournament.load(saved).videos if v.stream_start}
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
            print(f"  day {v.day} mat {v.mat}: cannot read video {v.video_id} ({e})", file=sys.stderr)
            return
        v.title, v.stream_start, v.stream_end, v.duration = info.title, info.start, info.end, info.duration
        state = "ok" if info.start else "no stream start time"
        print(f"  day {v.day} mat {v.mat}: {v.video_id} {state}")

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(resolve, todo))


if __name__ == "__main__":
    sys.exit(main())
