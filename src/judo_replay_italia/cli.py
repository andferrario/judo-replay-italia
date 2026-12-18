"""Timestamped YouTube links for every contest of a JudoManager tournament."""

from __future__ import annotations

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import __version__, corrections, export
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

    p_export = sub.add_parser("export", help="write the website's data (see CONTRACT.md)")
    p_export.add_argument("--tournaments", type=Path, default=Path("tournaments"),
                          help="folder of saved tournaments (default: tournaments)")
    p_export.add_argument("-o", "--out", type=Path, default=Path("data"), help="output folder (default: data)")
    p_export.add_argument("--corrections", type=Path, default=Path("corrections"),
                          help="folder of hand corrections, <slug>.json (default: corrections)")

    p_read = sub.add_parser("read", help="read every video of a tournament (on a Mac, needs --extra video)")
    p_read.add_argument("slug", help="tournament to read")
    p_read.add_argument("--video", action="append", default=[], help="only this video (repeatable)")
    p_read.add_argument("--tournaments", type=Path, default=Path("tournaments"),
                        help="folder of saved tournaments (default: tournaments)")
    p_read.add_argument("--work", type=Path, default=Path(".verify"),
                        help="where what is read goes, <work>/<slug>/<video>.jsonl (default: .verify)")
    p_read.add_argument("--at-once", type=int, default=4, help="videos read at the same time (default: 4)")

    args = parser.parse_args(argv)
    if args.command == "read":
        return _read(args.tournaments / args.slug / "tournament.json", args.video, args.work, args.at_once)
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
    t.save(folder / "tournament.json")
    placed = sum(c.offset is not None for c in t.contests)
    walkovers = sum(c.walkover for c in t.contests)
    print(f"  {len(t.contests)} contests, {placed} placed in a video, {walkovers} walkovers")
    print(f"Saved: {(folder / 'tournament.json').resolve()}\nRun `judoreplay export` and build the site to see it.")
    return 0


def _read(path: Path, video_ids: list[str], work: Path, at_once: int) -> int:
    from .verify.isolated import IsolatedReader
    from .verify.read import CannotRead, mats_without_video, read_tournament
    from .verify.vision import VisionReader, shrink
    from .verify.youtube import YouTubePictures

    if not path.exists():
        print(f"Error: no saved tournament at {path}", file=sys.stderr)
        return 1
    t = Tournament.load(path)
    missing = mats_without_video(t)
    if missing:
        for day, mat in missing:
            print(f"Error: day {day} mat {mat} has contests but no video", file=sys.stderr)
        return 1
    try:
        done = read_tournament(t, video_ids, YouTubePictures, lambda: IsolatedReader(VisionReader, retouch=shrink),
                               work / t.slug, at_once, say=lambda line: print(line, flush=True))
    except CannotRead as e:
        for problem in e.problems:
            print(f"Error: {problem}", file=sys.stderr)
        return 1
    failed = [d for d in done if d.failed]
    print(f"{len(done) - len(failed)} of {len(done)} videos read into {(work / t.slug).resolve()}")
    return 1 if failed else 0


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
