import json
import threading
import time

import pytest
import requests

from judo_replay_italia.tournament import Athlete, Contest, Tournament, Video
from judo_replay_italia.verify.ports import Refused, TextLine, Unreadable
from judo_replay_italia.verify import plans
from judo_replay_italia.verify.read import (CannotRead, Pace, Paused, _costs, done_marker, done_method,
                                            mats_without_video, read_tournament)
from judo_replay_italia.verify.readings import Reading, ReadingsFile
from judo_replay_italia.verify.youtube import (Expired, YouTubePictures, choose_format, parse_playlist, polite_get,
                                               spaced)


class FakePictures:
    """A video whose pictures are their text: ``{second: b"TEXT"}``."""

    def __init__(self, pictures: dict[float, bytes | None]):
        self.starts = sorted(s for s in pictures if not isinstance(s, tuple))
        self._pictures = pictures
        self.asked: list[float] = []

    def picture(self, second):
        self.asked.append(second)
        return self._pictures[second]

    def beside(self, second):
        self.asked.append(("beside", second))
        return self._pictures.get(("beside", second))


class FakeReader:
    """Reads a picture's bytes as one line at the bottom; fails on b"bad"."""

    def read(self, image):
        if image == b"bad":
            raise Unreadable("bad")
        return [TextLine(image.decode(), 0.1, 0.9, 0.5, 0.05)]


def texts(readings: ReadingsFile):
    return {r.second: [x.text for x in r.lines] for r in readings.all() if not r.lost}


def tournament(videos, contests=()):
    return Tournament(slug="t", title="T", place="", date_from="", date_to="", source="",
                      videos=list(videos), contests=list(contests))


def contest(day, mat, walkover=False):
    return Contest(day=day, mat=mat, video_id="", time_utc=None, offset=None, age="", category="", round="",
                   white=Athlete("A"), blue=Athlete("B"), winner=None, walkover=walkover)


def reads(seconds):
    """A plan that asks for these seconds of each video, and records what it was given."""
    def plan(contests, videos, look):
        plan.given = {v.video_id: [r.second for r in look(v.video_id, seconds)] for v in videos}
        plan.contests = list(contests)
    return plan


def run(t, plan, pictures, folder, mats=(), extra_plan=None, pace=None):
    return read_tournament(t, plan, list(mats), pictures.__getitem__, FakeReader, folder, 2,
                           pace or Pace(1e9), extra_plan=extra_plan, say=lambda line: None)


def test_the_pictures_a_plan_asks_for_are_read_with_where_their_text_is(tmp_path):
    pictures = FakePictures({0.0: b"ROSSI", 6.0: b"BIANCHI", 12.0: None, 18.0: b"VERDI"})
    plan = reads([0.0, 6.0, 12.0])
    done = run(tournament([Video("v", 1, 1)]), plan, {"v": pictures}, tmp_path)
    assert (done[0].read, done[0].failed) == (3, "")
    assert plan.given == {"v": [0.0, 6.0, 12.0]}
    assert texts(ReadingsFile(tmp_path / "v.jsonl")) == {0.0: ["ROSSI"], 6.0: ["BIANCHI"], 12.0: []}
    assert ReadingsFile(tmp_path / "v.jsonl").all()[0].lines[0] == TextLine("ROSSI", 0.1, 0.9, 0.5, 0.05)
    assert done_marker(tmp_path, 1, 1).exists()


def test_a_picture_the_reader_crashes_on_is_read_beside_and_kept_at_its_second(tmp_path):
    pictures = FakePictures({0.0: b"bad", ("beside", 0.0): b"ROSSI", 6.0: b"bad", ("beside", 6.0): b"bad"})
    run(tournament([Video("v", 1, 1)]), reads([0.0, 6.0]), {"v": pictures}, tmp_path)
    readings = ReadingsFile(tmp_path / "v.jsonl")
    assert texts(readings) == {0.0: ["ROSSI"]}
    assert readings.get(6.0).lost


def test_a_run_resumes_without_reading_again_what_was_read_or_lost(tmp_path):
    t = tournament([Video("v", 1, 1)])
    run(t, reads([0.0, 6.0]), {"v": FakePictures({0.0: b"ROSSI", 6.0: b"bad"})}, tmp_path, mats=[(1, 1)])
    done_marker(tmp_path, 1, 1).unlink()  # as if stopped before the plan's end
    again = FakePictures({0.0: b"ROSSI", 6.0: b"BIANCHI", 12.0: b"VERDI"})
    done = run(t, reads([0.0, 6.0, 12.0]), {"v": again}, tmp_path)
    assert again.asked == [12.0]
    assert done[0].read == 1
    assert texts(ReadingsFile(tmp_path / "v.jsonl")) == {0.0: ["ROSSI"], 12.0: ["VERDI"]}


def test_a_line_cut_short_by_a_crash_is_ignored(tmp_path):
    path = tmp_path / "v.jsonl"
    ReadingsFile(path).add(Reading(0.0, (TextLine("ROSSI", 0, 0, 1, 1),)))
    with path.open("a") as f:
        f.write('{"s": 6.0, "t": [["BIAN')
    readings = ReadingsFile(path)
    assert readings.has(0.0) and not readings.has(6.0)
    readings.add(Reading(6.0))
    assert [json.loads(line)["s"] for line in path.read_text().splitlines()] == [0.0, 6.0]


def test_a_mat_with_contests_but_no_video_is_found():
    t = tournament([Video("v1", 1, 1)], [contest(1, 1), contest(1, 2), contest(1, 3, walkover=True)])
    assert mats_without_video(t) == [(1, 2)]


def test_a_video_that_does_not_open_stops_everything_before_reading(tmp_path):
    def open_pictures(video_id):
        if video_id == "v2":
            raise RuntimeError("This video is not available")
        return FakePictures({0.0: b"X"})

    with pytest.raises(CannotRead) as e:
        read_tournament(tournament([Video("v1", 1, 1), Video("v2", 1, 2)]), reads([0.0]), [], open_pictures,
                        FakeReader, tmp_path, 2, Pace(1e9), say=lambda line: None)
    assert e.value.problems == ["day 1 mat 2: video v2 does not open: This video is not available"]
    assert not list(tmp_path.iterdir())


def test_youtube_refusing_while_opening_pauses_before_asking_anything_more(tmp_path):
    asked = []

    def open_pictures(video_id):
        asked.append(video_id)
        if video_id == "v1":
            raise Refused("Sign in to confirm you're not a bot")
        return FakePictures({0.0: b"X"})

    t = tournament([Video("v1", 1, 1), Video("v2", 1, 2)])
    with pytest.raises(Paused):
        read_tournament(t, reads([0.0]), [], open_pictures, FakeReader, tmp_path, 2, Pace(1e9), say=lambda line: None)
    assert asked == ["v1"]


def test_a_mat_finished_by_an_earlier_run_is_not_opened_again(tmp_path):
    t = tournament([Video("v1", 1, 1), Video("v2", 1, 2)])
    run(t, reads([0.0]), {"v1": FakePictures({0.0: b"A"})}, tmp_path, mats=[(1, 1)])
    assert done_marker(tmp_path, 1, 1).exists() and not done_marker(tmp_path, 1, 2).exists()
    opened = []

    def open_pictures(video_id):
        opened.append(video_id)
        return FakePictures({0.0: b"B"})

    done = read_tournament(t, reads([0.0]), [], open_pictures, FakeReader, tmp_path, 2, Pace(1e9),
                           say=lambda line: None)
    assert opened == ["v2"]
    assert [(d.mat, d.already, d.failed) for d in done] == [(1, True, ""), (2, False, "")]
    assert texts(ReadingsFile(tmp_path / "v2.jsonl")) == {0.0: ["B"]}


class Broken(FakePictures):
    def __init__(self, error):
        super().__init__({0.0: b"X"})
        self.error = error

    def picture(self, second):
        raise self.error


def test_one_mat_failing_does_not_stop_the_others(tmp_path):
    pictures = {"v1": Broken(RuntimeError("network down")), "v2": FakePictures({0.0: b"ROSSI"})}
    done = run(tournament([Video("v1", 1, 1), Video("v2", 1, 2)]), reads([0.0]), pictures, tmp_path)
    assert ["network down" in d.failed for d in done] == [True, False]
    assert texts(ReadingsFile(tmp_path / "v2.jsonl")) == {0.0: ["ROSSI"]}
    assert not done_marker(tmp_path, 1, 1).exists() and done_marker(tmp_path, 1, 2).exists()


def test_youtube_refusing_stops_every_mat_and_keeps_what_was_read(tmp_path):
    started, refused = threading.Event(), threading.Event()

    class Slow(FakePictures):
        def picture(self, second):
            started.set()
            refused.wait(5)
            time.sleep(0.1)  # the refusal is recorded meanwhile
            return super().picture(second)

    class Refusing(Broken):
        def picture(self, second):
            started.wait(5)  # while the other mat reads its first picture
            refused.set()
            raise Refused("Sign in to confirm you're not a bot")

    pictures = {"v1": Refusing(None), "v2": Slow({0.0: b"ROSSI", 6.0: b"BIANCHI", 12.0: b"VERDI"})}
    done = run(tournament([Video("v1", 1, 1), Video("v2", 1, 2)]), reads([0.0, 6.0, 12.0]), pictures, tmp_path)
    assert "not a bot" in done[0].failed
    assert done[1].failed == "paused: YouTube refused another video"
    assert [d.paused for d in done] == [True, True]
    assert texts(ReadingsFile(tmp_path / "v2.jsonl")) == {0.0: ["ROSSI"]}
    assert pictures["v2"].asked == [0.0]


def test_the_days_extra_videos_are_read_after_the_mats_for_the_days_contests(tmp_path):
    t = tournament([Video("v1", 1, 1), Video("f", 1, 0)], [contest(1, 1), contest(1, 2), contest(2, 1)])
    extra = reads([0.0])
    run(t, reads([0.0]), {"v1": FakePictures({0.0: b"A"}), "f": FakePictures({0.0: b"FINAL"})}, tmp_path,
        extra_plan=extra)
    assert extra.given == {"f": [0.0]}
    assert [(c.day, c.mat) for c in extra.contests] == [(1, 1), (1, 2)]
    assert done_marker(tmp_path, 1, 0).exists()


def test_reading_waits_to_keep_to_the_hours_of_video_allowed_per_hour():
    now, slept = [0.0], []

    def sleep(s):
        slept.append(s)
        now[0] += s

    pace = Pace(3600.0, clock=lambda: now[0], sleep=sleep)  # an hour of video per hour: 1 s per s
    for _ in range(12):
        pace.take(5.0)  # the first minute's worth goes at once
    assert slept == []
    pace.take(5.0)
    assert slept == [5.0]


def test_the_video_a_picture_costs_is_its_segment():
    assert _costs([0.0, 6.0, 12.0], 0.0) == 6.0
    assert _costs([0.0, 6.0, 60.0], 6.0) == 10.0
    assert _costs([0.0, 6.0], 6.0) == 10.0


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


def test_youtube_failing_is_waited_out_with_longer_and_longer_pauses():
    answers = iter([Answer(503), Answer(502), requests.ConnectionError(), Answer(200, b"data")])

    def get(url, timeout):
        a = next(answers)
        if isinstance(a, Exception):
            raise a
        return a

    paused = []
    assert polite_get("u", paused.append, get) == b"data"
    assert paused == [2, 4, 8]


def test_youtube_failing_for_too_long_stops_the_video():
    paused = []
    with pytest.raises(RuntimeError, match="kept refusing"):
        polite_get("u", paused.append, lambda url, timeout: Answer(503))
    assert len(paused) == 8


def test_too_many_requests_is_not_insisted_on():
    paused = []
    with pytest.raises(Refused):
        polite_get("u", paused.append, lambda url, timeout: Answer(429))
    assert paused == []


def test_an_expired_address_is_told_apart():
    with pytest.raises(Expired):
        polite_get("u", lambda s: None, lambda url, timeout: Answer(403))


def test_short_segments_are_read_one_every_few_seconds():
    assert spaced([0.0, 3.2, 6.4, 9.6, 12.8, 16.0], 5.0) == [0.0, 6.4, 12.8]
    assert spaced([0.0, 7.0, 14.0], 5.0) == [0.0, 7.0, 14.0]


class HeldSegments(YouTubePictures):
    """YouTubePictures over three made-up segments, 0–6, 6–12 and 12–15 s; a frame is '<segment>@<second>'."""

    def __init__(self, downloads):
        self._starts, self._end, self._urls, self._held = [0.0, 6.0, 12.0], 15.0, ["a", "b", "c"], None
        self._sleep, self._downloads = None, downloads

    def _frame(self, i, second):
        return f"{self._segment(i).decode()}@{second}".encode()


def test_the_picture_beside_comes_from_the_segment_held_with_no_download(monkeypatch):
    downloads = []
    monkeypatch.setattr("judo_replay_italia.verify.youtube.polite_get",
                        lambda url, sleep: downloads.append(url) or url.encode())
    pictures = HeldSegments(downloads)
    assert pictures.picture(3.0) == b"a@3.0"
    assert pictures.beside(3.0) == b"a@3.5"
    assert pictures.picture(11.8) == b"b@11.8"
    assert pictures.beside(11.8) == b"b@11.3"  # its segment ends first: half a second before
    assert downloads == ["a", "b"]


class OpeningYtDlp:
    """yt-dlp opening a video with one 720p HLS format; keeps the options it was given in ``given``."""

    def __init__(self, opts, given):
        given.append(opts)

    def extract_info(self, url, download):
        return {"formats": [{"protocol": "m3u8_native", "vcodec": "avc1", "height": 720, "url": "playlist"}]}


@pytest.mark.parametrize("open_from, source_address", [("192.0.2.7", "192.0.2.7"), (None, None)])
def test_a_video_is_opened_from_the_address_asked_and_its_segments_by_the_default_route(
        monkeypatch, open_from, source_address):
    given, asked = [], []
    monkeypatch.setattr("judo_replay_italia.verify.youtube.yt_dlp.YoutubeDL", lambda opts: OpeningYtDlp(opts, given))
    monkeypatch.setattr("judo_replay_italia.verify.youtube.polite_get",
                        lambda url, sleep: asked.append(url) or b"#EXTM3U\n#EXTINF:6.0,\nsegment\n")
    YouTubePictures("vid", open_from=open_from)
    assert given[0].get("source_address") == source_address
    assert asked == ["playlist"]  # the playlist is not fetched through yt-dlp, so not from that address


def test_a_finished_mat_says_the_method_label_of_the_plan_it_was_read_with(tmp_path, monkeypatch):
    plan = reads([0.0])
    monkeypatch.setattr("judo_replay_italia.verify.read.label", lambda p: "SCAN_TEST_1" if p is plan else None)
    run(tournament([Video("v", 1, 1)]), plan, {"v": FakePictures({0.0: b"A"})}, tmp_path)
    assert done_method(tmp_path, 1, 1) == "SCAN_TEST_1"
    done_marker(tmp_path, 1, 2).write_text("40 pictures read\n")  # a marker from before labels
    assert done_method(tmp_path, 1, 2) is None
    assert done_method(tmp_path, 1, 3) is None  # not finished


def test_the_method_labels_carry_the_parameter_that_changes_what_is_found():
    assert (plans.label(plans.guided), plans.label(plans.wide_fine)) == ("SCAN_GUIDED_JM", "SCAN_WIDE_30")
