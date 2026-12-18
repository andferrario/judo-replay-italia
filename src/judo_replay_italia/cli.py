"""Timestamped YouTube links for every contest of a JudoManager tournament."""

from __future__ import annotations

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import TYPE_CHECKING

from . import __version__, checks, corrections, export
from .judomanager import JudoManagerError, fetch
from .tournament import Tournament, Video, build, videos_of
from .youtube import stream_info

if TYPE_CHECKING:
    from .verify.isolated import IsolatedReader
    from .verify.search import Sighting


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

    p_check = sub.add_parser("check", help="list what the saved data alone says is wrong with the links")
    p_check.add_argument("slugs", nargs="*", help="tournaments to check (default: all)")
    p_check.add_argument("--tournaments", type=Path, default=Path("tournaments"),
                         help="folder of saved tournaments (default: tournaments)")

    p_verify = sub.add_parser("verify", help="check contest start times against the video (needs --extra video)")
    p_verify.add_argument("slug", help="tournament to verify")
    p_verify.add_argument("--video", action="append", default=[], help="only this video (repeatable)")
    p_verify.add_argument("--tournaments", type=Path, default=Path("tournaments"),
                          help="folder of saved tournaments (default: tournaments)")
    p_verify.add_argument("--work", type=Path, default=Path(".verify"),
                          help="working folder: readings kept, downloads deleted after each video (default: .verify)")

    args = parser.parse_args(argv)
    if args.command == "verify":
        return _verify(args.tournaments / args.slug / "tournament.json", args.video, args.work)
    if args.command == "check":
        return _check(args.tournaments, args.slugs)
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


def _check(folder: Path, slugs: list[str]) -> int:
    paths = [folder / s / "tournament.json" for s in slugs] or sorted(folder.glob("*/tournament.json"))
    for path in paths:
        if not path.exists():
            print(f"Error: no saved tournament at {path}", file=sys.stderr)
            return 1
        t = Tournament.load(path)
        findings = checks.check(t)
        print(f"{t.slug}: {len(findings) or 'no'} finding{'s' * (len(findings) != 1)}")
        for line in _summary(findings):
            print(f"  {line}")
    return 0


def _verify(path: Path, only: list[str], work: Path) -> int:
    from .verify.isolated import IsolatedReader
    from .verify.vision import VisionReader, shrink

    if not path.exists():
        print(f"Error: no saved tournament at {path}", file=sys.stderr)
        return 1
    t = Tournament.load(path)
    reader = IsolatedReader(VisionReader, retouch=shrink)
    failed = 0
    try:
        for video in [v for v in t.videos if not only or v.video_id in only]:
            print(f"day {video.day} mat {video.mat} ({video.video_id})", flush=True)
            try:
                _verify_video(t, video, reader, work)
            except Exception as e:  # one video's trouble (network, YouTube) must not stop the others
                failed += 1
                print(f"  failed: {e!r}; what was read is kept, run again to resume", flush=True)
    finally:
        reader.close()
    return 1 if failed else 0


def _verify_video(t: Tournament, video: Video, reader: IsolatedReader, work: Path) -> None:
    import json

    from .verify.remembered import RememberingViewer
    from .verify.run import verify_video
    from .verify.youtube import YouTubeViewer

    retouched, unread = reader.retouched, reader.unread
    youtube = YouTubeViewer(video.video_id, reader, work)
    d = verify_video(t, video, RememberingViewer(youtube, work / video.video_id), _progress)
    youtube.clean_up()  # the readings stay: a changed rule is tried again in seconds
    print(f"  {d.confirmed} confirmed, {len(d.corrections)} corrections, {len(d.missing)} not found")
    if reader.retouched > retouched or reader.unread > unread:
        print(f"  the text reader crashed: {reader.retouched - retouched} pictures read on a second try, "
              f"{reader.unread - unread} unread")
    for s in d.sightings:
        print(f"  {_contest_line(s)}")
    for c in d.corrections:
        print("  " + json.dumps(c, ensure_ascii=False))
    for s in d.missing:
        print(f"  not found: {s.target.contest.white.name} vs {s.target.contest.blue.name}")
    for a in d.anomalies:
        print(f"  anomaly: {a}")


def _contest_line(s: Sighting) -> str:
    """Where JudoManager puts a contest, where its clock starts and by how much it is off."""
    from .corrections import moment

    if s.start is not None:
        where = f"{moment(s.start):>8} {s.delta:+5d}"
    else:
        where = "no clock" if s.board is not None else "not found"
    board = f"board {moment(s.board)}" if s.board is not None else ""
    return f"{moment(max(0, s.target.expected)):>8} -> {where:>14}  {board:16} {s.target.contest.white.name} vs {s.target.contest.blue.name}"


def _progress(step: str, number: int, total: int, every: int = 10) -> None:
    """A line every few contests, so a run of hours shows where it is."""
    if number == 1 or number % every == 0 or number == total:
        print(f"  {step} {number}/{total}", flush=True)


def _summary(findings: list[checks.Finding], shown: int = 3) -> list[str]:
    """One line per finding, but only the first few contests outside each video."""
    lines, outside = [], {}
    for f in findings:
        if f.kind is checks.Kind.OUTSIDE:
            outside.setdefault(f.video_id, []).append(f)
        else:
            lines.append(str(f))
    for group in outside.values():
        lines += [str(f) for f in group[:shown]]
        if len(group) > shown:
            f = group[0]
            lines.append(f"day {f.day} mat {f.mat} ({f.video_id}): and {len(group) - shown} more contests outside the video")
    return lines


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
