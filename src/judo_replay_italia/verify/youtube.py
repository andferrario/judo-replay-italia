"""Pictures of a YouTube video: its thumbnails (storyboard sheets) and frames from its 720p HLS segments.

Everything downloaded is kept in a ``downloads`` folder of the video's working folder, so a run
stopped halfway does not download it again, until ``clean_up``.
"""
from __future__ import annotations

import math
import shutil
import subprocess
import time
from bisect import bisect_right
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import imageio_ffmpeg
import requests
import yt_dlp

from .ports import Reading, TextReader, Unreadable

HEIGHT = 720  # reads every frame of small scoreboards, where 360p misses one in five
PARALLEL = 4  # downloads at a time: more is not faster
RETRIES = 3


class YouTubeViewer:
    def __init__(self, video_id: str, reader: TextReader, work: Path):
        self.video_id = video_id
        self._reader = reader
        self._work = work / video_id / "downloads"
        self._work.mkdir(parents=True, exist_ok=True)
        info = yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True}).extract_info(
            f"https://www.youtube.com/watch?v={video_id}", download=False)
        self.duration = int(info["duration"])
        self._storyboard = _storyboard(info)
        self._segments = _segments(_hls_url(info))
        self._starts = [s for s, _ in self._segments]

    def thumbnails(self) -> list[Reading]:
        fragments = self._storyboard["fragments"]
        with ThreadPoolExecutor(PARALLEL) as pool:
            sheets = list(pool.map(lambda i: self._download(f"sheet_{i}.jpg", fragments[i]["url"]),
                                   range(len(fragments))))
        return [r for i, sheet in enumerate(sheets) for r in self._tiles(i, sheet)]

    def frame(self, second: int) -> Reading:
        i = max(0, bisect_right(self._starts, second) - 1)
        start, url = self._segments[i]
        segment = self._work / f"segment_{i}.ts"
        self._download(segment.name, url)
        png = subprocess.run(
            # Seek after opening: a segment's timestamps continue the broadcast's, they do not start at 0.
            [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", str(segment), "-ss", f"{second - start:.2f}",
             "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"],
            capture_output=True, check=True).stdout
        if not png:  # past the last picture of the segment: nothing to read
            return Reading(second, ())
        try:
            return Reading(second, tuple(line.text for line in self._reader.read(png)))
        except Unreadable:
            return Reading(second, (), lost=True)

    def clean_up(self) -> None:
        """Delete what was downloaded: hundreds of MB for a long video."""
        shutil.rmtree(self._work, ignore_errors=True)

    def _tiles(self, i: int, sheet: bytes) -> list[Reading]:
        """Read a whole sheet at once and give each tile its lines, by where they are."""
        sb = self._storyboard
        rows, cols = sb["rows"], sb["columns"]
        every = 1 / sb["fps"]
        first = round(sum(f["duration"] for f in sb["fragments"][:i]) / every)
        count = min(rows * cols, math.ceil(sb["fragments"][i]["duration"] / every))
        lines: list[list[str]] = [[] for _ in range(rows * cols)]
        try:
            read = self._reader.read(sheet)
        except Unreadable:
            return [Reading((first + k) * every, (), lost=True) for k in range(count)]
        for line in read:
            col = min(cols - 1, int((line.left + line.width / 2) * cols))
            row = min(rows - 1, int((line.top + line.height / 2) * rows))
            lines[row * cols + col].append(line.text)
        return [Reading((first + k) * every, tuple(lines[k])) for k in range(count)]

    def _download(self, name: str, url: str) -> bytes:
        path = self._work / name
        if not path.exists():
            data = _get(url)
            path.with_suffix(".part").write_bytes(data)
            path.with_suffix(".part").rename(path)
        return path.read_bytes()


def _storyboard(info: dict) -> dict:
    boards = [f for f in info["formats"] if f.get("format_note") == "storyboard" or f["format_id"].startswith("sb")]
    return max(boards, key=lambda f: f.get("width") or 0)


def _hls_url(info: dict) -> str:
    hls = [f for f in info["formats"]
           if f.get("protocol") == "m3u8_native" and f.get("vcodec", "none") != "none" and f.get("height")]
    best = min(hls, key=lambda f: (abs(f["height"] - HEIGHT), not f["vcodec"].startswith("avc1")))
    return best["url"]


def _segments(playlist_url: str) -> list[tuple[float, str]]:
    """Each segment's start second and address."""
    out, at, length = [], 0.0, 0.0
    for line in _get(playlist_url).decode().splitlines():
        if line.startswith("#EXTINF:"):
            length = float(line[8:].split(",")[0])
        elif line and not line.startswith("#"):
            out.append((at, line))
            at += length
    return out


def _get(url: str) -> bytes:
    for attempt in range(RETRIES):
        try:
            r = requests.get(url, timeout=30)
            r.raise_for_status()
            return r.content
        except requests.RequestException:
            if attempt == RETRIES - 1:
                raise
            time.sleep(2 ** attempt)
    raise AssertionError("unreachable")
