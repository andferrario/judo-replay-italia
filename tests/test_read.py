import json

import pytest
import requests

from judo_replay_italia.tournament import Athlete, Contest, Tournament, Video
from judo_replay_italia.verify.ports import TextLine, Unreadable
from judo_replay_italia.verify.read import CannotRead, mats_without_video, read_tournament, read_video
from judo_replay_italia.verify.readings import Reading, ReadingsFile
from judo_replay_italia.verify.youtube import Expired, choose_format, parse_playlist, polite_get, spaced


class FakePictures:
    """A video whose pictures are their text: ``{second: b"TEXT"}``."""

    def __init__(self, pictures: dict[float, bytes | None]):
        self.starts = sorted(pictures)
        self._pictures = pictures
        self.asked: list[float] = []

    def picture(self, second):
        self.asked.append(second)
        return self._pictures[second]


class FakeReader:
    """Reads a picture's bytes as one line at the bottom; fails on b"bad"."""

    def read(self, image):
        if image == b"bad":
            raise Unreadable("bad")
        return [TextLine(image.decode(), 0.1, 0.9, 0.5, 0.05)]


def texts(readings: ReadingsFile):
    return {r.second: [x.text for x in r.lines] for r in readings.all() if not r.lost}


def test_every_picture_is_read_with_where_its_text_is(tmp_path):
    readings = ReadingsFile(tmp_path / "v.jsonl")
    done = read_video(FakePictures({0.0: b"ROSSI", 6.0: b"BIANCHI", 12.0: None}), FakeReader(), readings)
    assert (done.pictures, done.read, done.lost) == (3, 3, 0)
    assert texts(ReadingsFile(tmp_path / "v.jsonl")) == {0.0: ["ROSSI"], 6.0: ["BIANCHI"], 12.0: []}
    assert ReadingsFile(tmp_path / "v.jsonl").all()[0].lines[0] == TextLine("ROSSI", 0.1, 0.9, 0.5, 0.05)


def test_a_run_resumes_and_tries_lost_pictures_again(tmp_path):
    path = tmp_path / "v.jsonl"
    first = read_video(FakePictures({0.0: b"ROSSI", 6.0: b"bad"}), FakeReader(), ReadingsFile(path))
    assert first.lost == 1
    again = FakePictures({0.0: b"ROSSI", 6.0: b"BIANCHI"})
    second = read_video(again, FakeReader(), ReadingsFile(path))
    assert again.asked == [6.0]
    assert (second.read, second.lost) == (1, 0)
    assert texts(ReadingsFile(path)) == {0.0: ["ROSSI"], 6.0: ["BIANCHI"]}


def test_a_line_cut_short_by_a_crash_is_ignored(tmp_path):
    path = tmp_path / "v.jsonl"
    ReadingsFile(path).add(Reading(0.0, (TextLine("ROSSI", 0, 0, 1, 1),)))
    with path.open("a") as f:
        f.write('{"s": 6.0, "t": [["BIAN')
    readings = ReadingsFile(path)
    assert readings.has(0.0) and not readings.has(6.0)
    readings.add(Reading(6.0))
    assert [json.loads(line)["s"] for line in path.read_text().splitlines()] == [0.0, 6.0]


def tournament(videos, contests=()):
    return Tournament(slug="t", title="T", place="", date_from="", date_to="", source="",
                      videos=list(videos), contests=list(contests))


def contest(day, mat, walkover=False):
    return Contest(day=day, mat=mat, video_id="", time_utc=None, offset=None, age="", category="", round="",
                   white=Athlete("A"), blue=Athlete("B"), winner=None, walkover=walkover)


def test_a_mat_with_contests_but_no_video_is_found():
    t = tournament([Video("v1", 1, 1)], [contest(1, 1), contest(1, 2), contest(1, 3, walkover=True)])
    assert mats_without_video(t) == [(1, 2)]


def test_a_video_that_does_not_open_stops_everything_before_reading(tmp_path):
    def open_pictures(video_id):
        if video_id == "v2":
            raise RuntimeError("This video is not available")
        return FakePictures({0.0: b"X"})

    with pytest.raises(CannotRead) as e:
        read_tournament(tournament([Video("v1", 1, 1), Video("v2", 1, 2)]), [], open_pictures, FakeReader,
                        tmp_path, 2, say=lambda line: None)
    assert e.value.problems == ["day 1 mat 2: video v2 does not open: This video is not available"]
    assert not list(tmp_path.iterdir())


def test_one_video_failing_does_not_stop_the_others(tmp_path):
    class Broken(FakePictures):
        def picture(self, second):
            raise RuntimeError("network down")

    pictures = {"v1": Broken({0.0: b"X"}), "v2": FakePictures({0.0: b"ROSSI"})}
    done = read_tournament(tournament([Video("v1", 1, 1), Video("v2", 1, 2)]), [], pictures.__getitem__,
                           FakeReader, tmp_path, 2, say=lambda line: None)
    assert ["network down" in d.failed for d in done] == [True, False]
    assert texts(ReadingsFile(tmp_path / "v2.jsonl")) == {0.0: ["ROSSI"]}


def test_the_playlist_gives_each_segment_its_start():
    text = "#EXTM3U\n#EXTINF:5.005,\nhttps://a/1.ts\n#EXTINF:5.005,\nhttps://a/2.ts\n#EXTINF:3.0,\nhttps://a/3.ts\n"
    assert parse_playlist(text) == [(0.0, 5.005, "https://a/1.ts"), (5.005, 5.005, "https://a/2.ts"),
                                    (10.01, 3.0, "https://a/3.ts")]


def test_the_tallest_hls_format_up_to_720p_is_read():
    formats = [
        {"protocol": "m3u8_native", "vcodec": "avc1.4d401f", "height": 480, "url": "480"},
        {"protocol": "m3u8_native", "vcodec": "vp09", "height": 720, "url": "720vp9"},
        {"protocol": "m3u8_native", "vcodec": "avc1.4d401f", "height": 720, "url": "720"},
        {"protocol": "m3u8_native", "vcodec": "avc1.64002a", "height": 1080, "url": "1080"},
        {"protocol": "https", "vcodec": "avc1", "height": 720, "url": "dash"},
        {"protocol": "m3u8_native", "vcodec": "none", "height": None, "url": "audio"},
    ]
    assert choose_format(formats)["url"] == "720"
    assert choose_format(formats[:1])["url"] == "480"


class Answer:
    def __init__(self, status, content=b""):
        self.status_code, self.content, self.ok = status, content, status < 400

    def raise_for_status(self):
        raise requests.HTTPError(str(self.status_code))


def test_youtube_refusing_is_waited_out_with_longer_and_longer_pauses():
    answers = iter([Answer(429), Answer(503), requests.ConnectionError(), Answer(200, b"data")])

    def get(url, timeout):
        a = next(answers)
        if isinstance(a, Exception):
            raise a
        return a

    paused = []
    assert polite_get("u", paused.append, get) == b"data"
    assert paused == [2, 4, 8]


def test_youtube_refusing_for_too_long_stops_the_video():
    paused = []
    with pytest.raises(RuntimeError, match="kept refusing"):
        polite_get("u", paused.append, lambda url, timeout: Answer(429))
    assert len(paused) == 8


def test_an_expired_address_is_told_apart():
    with pytest.raises(Expired):
        polite_get("u", lambda s: None, lambda url, timeout: Answer(403))


def test_short_segments_are_read_one_every_few_seconds():
    assert spaced([0.0, 3.2, 6.4, 9.6, 12.8, 16.0], 5.0) == [0.0, 6.4, 12.8]
    assert spaced([0.0, 7.0, 14.0], 5.0) == [0.0, 7.0, 14.0]
