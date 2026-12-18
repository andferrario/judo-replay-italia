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
    from .verify.report import Checked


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
                          help="working folder: readings kept, downloads deleted after each video; "
                               "the report goes here too (default: .verify)")
    p_verify.add_argument("--corrections", type=Path, default=Path("corrections"),
                          help="folder where <slug>.auto.json is written (default: corrections)")

    args = parser.parse_args(argv)
    if args.command == "verify":
        return _verify(args.tournaments / args.slug / "tournament.json", args.video, args.work, args.corrections)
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


def _verify(path: Path, only: list[str], work: Path, corrections_dir: Path) -> int:
    from datetime import datetime

    from .verify.isolated import IsolatedReader
    from .verify.report import report
    from .verify.vision import VisionReader, shrink

    if not path.exists():
        print(f"Error: no saved tournament at {path}", file=sys.stderr)
        return 1
    t = Tournament.load(path)
    reader = IsolatedReader(VisionReader, retouch=shrink)
    checked = []
    try:
        for video in [v for v in t.videos if not only or v.video_id in only]:
            print(f"day {video.day} mat {video.mat} ({video.video_id})", flush=True)
            checked.append(_verify_video(t, video, reader, work))
    finally:
        reader.close()
    done = [c for c in checked if c.decision is not None]
    auto = corrections.replace_automatic(corrections_dir / f"{t.slug}.json", {c.video_id for c in done},
                                         [e for c in done for e in c.decision.corrections])
    written = work / f"{t.slug}.md"
    written.write_text(report(t.title, checked, datetime.now().strftime("%Y-%m-%d %H:%M")), encoding="utf-8")
    print(f"corrections: {auto}\nreport: {written}")
    return 1 if len(done) < len(checked) else 0


def _verify_video(t: Tournament, video: Video, reader: IsolatedReader, work: Path) -> Checked:
    from .verify.remembered import RememberingViewer
    from .verify.report import Checked
    from .verify.run import verify_video
    from .verify.youtube import YouTubeViewer

    checked = Checked(video.day, video.mat, video.video_id)
    unread = reader.unread
    try:
        youtube = YouTubeViewer(video.video_id, reader, work)
        checked.decision = verify_video(t, video, RememberingViewer(youtube, work / video.video_id), _progress)
        youtube.clean_up()  # the readings stay: a changed rule is tried again in seconds
    except Exception as e:  # one video's trouble (network, YouTube) must not stop the others
        checked.failed = repr(e)
        print(f"  failed: {e!r}; what was read is kept, run again to resume", flush=True)
        return checked
    checked.unread = reader.unread - unread
    d = checked.decision
    print(f"  {d.confirmed} confirmed, {len(d.corrections)} corrections, {len(d.missing)} to check", flush=True)
    return checked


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
