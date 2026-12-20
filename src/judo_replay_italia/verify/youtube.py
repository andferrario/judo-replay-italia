"""Pictures of a YouTube video, from its HLS segments (about 6 s each) at 720p at most.

A segment is downloaded when a picture in it is wanted and decoded with ffmpeg; nothing is kept on
disk. YouTube is asked politely: a refused or failed download is retried after a growing pause, and
an address that expired (they last a few hours) is renewed by opening the video again.
"""
from __future__ import annotations

import subprocess
import time
from bisect import bisect_right
from collections.abc import Callable

import requests
import yt_dlp

from judo_replay_italia.youtube import ytdl_options

from .ports import Refused

HEIGHT = 720  # reads every frame of small scoreboards, where 360p misses one in five
SPACING = 5.0  # seconds at least between two pictures of a whole reading: segments may be 3 s or 7 s
PAUSES = (2, 4, 8, 16, 32, 64, 128, 256)  # seconds between tries: about 8 minutes in all


class Expired(Exception):
    """YouTube refused a segment's address: it is no longer valid."""


class YouTubePictures:
    def __init__(self, video_id: str, sleep: Callable[[float], None] = time.sleep):
        self.video_id = video_id
        self._sleep = sleep
        self.height = 0
        self.starts: list[float] = []  # one picture every SPACING seconds or so, each at a segment's start
        self._starts: list[float] = []  # every segment's
        self._urls: list[str] = []
        self._open()

    def picture(self, second: float) -> bytes | None:
        if not self._starts or second >= self._end:
            return None
        i = max(0, bisect_right(self._starts, second) - 1)
        segment = self._segment(i)
        import imageio_ffmpeg  # only where videos are read: it is in the optional "video" extra

        # Seek after opening: a segment's timestamps continue the broadcast's, they do not start at 0.
        done = subprocess.run(
            [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", "pipe:0", "-ss", f"{second - self._starts[i]:.2f}",
             "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"],
            input=segment, capture_output=True)
        # A stream's last segment may last a fraction of a second and hold no picture: the video is over.
        if done.returncode and i < len(self._starts) - 1:
            done.check_returncode()
        return done.stdout or None

    def _segment(self, i: int) -> bytes:
        try:
            return polite_get(self._urls[i], self._sleep)
        except Expired:
            self._open()
            return polite_get(self._urls[i], self._sleep)

    def _open(self) -> None:
        try:
            info = yt_dlp.YoutubeDL(ytdl_options()).extract_info(f"https://www.youtube.com/watch?v={self.video_id}",
                                                                 download=False)
        except yt_dlp.utils.DownloadError as e:
            if "not a bot" in str(e) or "Too Many Requests" in str(e):
                raise Refused(str(e)) from e
            raise
        chosen = choose_format(info["formats"])
        self.height = chosen["height"]
        segments = parse_playlist(polite_get(chosen["url"], self._sleep).decode())
        self._starts = [start for start, _, _ in segments]
        self.starts = spaced(self._starts, SPACING)
        self._urls = [url for _, _, url in segments]
        self._end = segments[-1][0] + segments[-1][1] if segments else 0.0


def spaced(starts: list[float], spacing: float) -> list[float]:
    """The segment starts to read, at least ``spacing`` seconds apart."""
    out: list[float] = []
    for s in starts:
        if not out or s - out[-1] >= spacing:
            out.append(s)
    return out


def choose_format(formats: list[dict]) -> dict:
    """The HLS video format to read: the tallest up to 720p, H.264 first."""
    hls = [f for f in formats if f.get("protocol") == "m3u8_native" and f.get("vcodec", "none") != "none"
           and f.get("height") and f["height"] <= HEIGHT]
    if not hls:
        raise RuntimeError("no HLS video format up to 720p")
    return max(hls, key=lambda f: (f["height"], (f.get("vcodec") or "").startswith("avc1")))


def parse_playlist(text: str) -> list[tuple[float, float, str]]:
    """Each segment of an HLS playlist: its start second, length and address."""
    out, at, length = [], 0.0, 0.0
    for line in text.splitlines():
        if line.startswith("#EXTINF:"):
            length = float(line[8:].split(",")[0])
        elif line and not line.startswith("#"):
            out.append((round(at, 3), length, line))
            at += length
    return out


def polite_get(url: str, sleep: Callable[[float], None] = time.sleep,
               get: Callable[..., requests.Response] = requests.get) -> bytes:
    """Download ``url``, waiting longer and longer while the network or YouTube's servers fail;
    YouTube saying "too many requests" is not insisted on: ``Refused``."""
    for pause in (*PAUSES, None):
        try:
            r = get(url, timeout=30)
        except requests.RequestException:
            r = None
        if r is not None:
            if r.status_code == 403:
                raise Expired(url)
            if r.status_code == 429:
                raise Refused(f"too many requests: {url}")
            if r.ok:
                return r.content
            if r.status_code < 500:
                r.raise_for_status()
        if pause is None:
            raise RuntimeError(f"YouTube kept refusing or failing for {sum(PAUSES) // 60} minutes")
        sleep(pause)
    raise AssertionError("unreachable")
