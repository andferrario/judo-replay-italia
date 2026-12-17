"""Timestamped YouTube links for every contest of a JudoManager tournament."""

from __future__ import annotations

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import __version__, corrections, export, report, site
from .judomanager import JudoManagerError, fetch
from .tournament import Tournament, Video, build, videos_of
from .youtube import stream_info


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="judoreplay", description=__doc__)
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_fetch = sub.add_parser("fetch", help="fetch a tournament and build its page")
    p_fetch.add_argument("url", help="JudoManager competition link (or its slug)")
    p_fetch.add_argument("-o", "--out", type=Path, default=Path("tournaments"), help="output folder")
    p_fetch.add_argument("--refresh-videos", action="store_true",
                         help="ask YouTube again for stream start times already saved")

    p_report = sub.add_parser("report", help="rebuild the page of saved tournaments")
    p_report.add_argument("folders", type=Path, nargs="*", help="tournament folders, e.g. tournaments/<slug>")
    p_report.add_argument("--all", type=Path, nargs="?", const=Path("tournaments"), metavar="DIR",
                          help="every tournament saved in DIR (default: tournaments)")
    p_export = sub.add_parser("export", help="write the website's data (see CONTRACT.md)")
    p_export.add_argument("--tournaments", type=Path, default=Path("tournaments"),
                          help="folder of saved tournaments (default: tournaments)")
    p_export.add_argument("-o", "--out", type=Path, default=Path("data"), help="output folder (default: data)")
    p_export.add_argument("--corrections", type=Path, default=Path("corrections"),
                          help="folder of hand corrections, <slug>.json (default: corrections)")

    for p in (p_fetch, p_report):
        p.add_argument("--site", type=Path, default=Path("docs"),
                       help="also copy the page into this static site (default: docs)")
        p.add_argument("--corrections", type=Path, default=Path("corrections"),
                       help="folder of hand-corrected start times, <slug>.json (default: corrections)")

    args = parser.parse_args(argv)
    if args.command == "export":
        folders = sorted(p.parent for p in args.tournaments.glob("*/tournament.json"))
        try:
            data = export.export(folders, args.corrections, args.out)
        except corrections.CorrectionError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        print(f"{len(data)} tournaments written to {args.out.resolve()}")
        return 0
    if args.command == "report":
        folders = list(args.folders)
        if args.all:
            folders += sorted(p.parent for p in args.all.glob("*/tournament.json"))
        if not folders:
            parser.error("report needs tournament folders or --all")
        for folder in folders:
            if _write_page(Tournament.load(folder / "tournament.json"), args.site, args.corrections):
                return 1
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
    return _write_page(t, args.site, args.corrections)


def _write_page(t: Tournament, site_dir: Path, corrections_dir: Path) -> int:
    # Applied to the page only: tournament.json keeps JudoManager's own times.
    try:
        fixed = corrections.apply(t, corrections_dir / f"{t.slug}.json")
    except corrections.CorrectionError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    if fixed:
        print(f"  {fixed} hand corrections applied")
    print(f"Page: {site.publish(report.build(t), t.slug, site_dir).resolve()}")
    return 0


def _resolve_streams(videos: list[Video], saved: Path, refresh: bool) -> None:
    """Fill each video's stream start, reusing values saved by a previous run."""
    known = {}
    if saved.exists() and not refresh:
        known = {v.video_id: v for v in Tournament.load(saved).videos if v.stream_start}
    todo = []
    for v in videos:
        if v.video_id in known:
            k = known[v.video_id]
            v.title, v.stream_start, v.duration = k.title, k.stream_start, k.duration
        else:
            todo.append(v)

    def resolve(v: Video) -> None:
        try:
            info = stream_info(v.video_id)
        except Exception as e:  # a private or deleted video must not stop the others
            print(f"  day {v.day} mat {v.mat}: cannot read video {v.video_id} ({e})", file=sys.stderr)
            return
        v.title, v.stream_start, v.duration = info.title, info.start, info.duration
        state = "ok" if info.start else "no stream start time"
        print(f"  day {v.day} mat {v.mat}: {v.video_id} {state}")

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(resolve, todo))


if __name__ == "__main__":
    sys.exit(main())
