from datetime import datetime, timedelta, timezone

from judo_replay_italia.checks import Finding, Kind, check, missing_seconds, suggested_plan
from judo_replay_italia.tournament import Athlete, Contest, Tournament, Video

START = datetime(2026, 11, 8, 8, 0, tzinfo=timezone.utc)


def video(vid="VID1", mat=1, length=3600, lacks=0, start=START):
    """A one-hour broadcast whose recording lacks ``lacks`` seconds."""
    s = start.timestamp() if start else None
    return Video(vid, 1, mat, stream_start=s, stream_end=s + length if s else None, duration=length - lacks)


def contest(minute, mat=1, vid="VID1", offset=0, walkover=False, white="Anna ROSSI"):
    time = (START + timedelta(minutes=minute)).isoformat()
    return Contest(1, mat, vid, time, offset, "Seniors", "-63 kg", "1/32",
                   Athlete(white), Athlete("Lucia BIANCHI"), "white", walkover)


def tournament(videos, contests):
    return Tournament("t", "T", "", "", "", "", videos=videos, contests=contests)


def test_a_clean_tournament_has_no_findings_and_is_read_guided():
    t = tournament([video()], [contest(m) for m in range(0, 60, 5)])
    assert check(t) == []
    assert suggested_plan(check(t), 1, 1) == "guided"


def test_a_video_shorter_than_its_broadcast_has_a_gap():
    t = tournament([video(lacks=36)], [contest(0)])
    assert check(t) == [Finding(Kind.GAP, 1, 1, "VID1", 36)]
    assert suggested_plan(check(t), 1, 1) == "guided"


def test_a_few_seconds_either_way_are_noise():
    assert check(tournament([video(lacks=15), video("VID2", mat=2, lacks=-17)], [])) == []


def test_missing_seconds_unknown_without_end_time():
    v = video()
    v.stream_end = None
    assert missing_seconds(v) is None


def test_a_video_without_start_time():
    t = tournament([video(start=None)], [contest(0, offset=None)])
    assert check(t) == [Finding(Kind.NO_START, 1, 1, "VID1")]


def test_one_contest_too_soon_after_the_previous_is_not_a_finding():
    minutes = [0, 5, 5.25, 10, 15, 20, 25, 30, 35, 40, 45, 50]
    assert check(tournament([video()], [contest(m) for m in minutes])) == []


def test_many_contests_too_close_make_a_mat_unreliable_and_read_wide():
    t = tournament([video(), video("VID2", mat=2)],
                   [contest(m / 4) for m in range(40)] + [contest(m, mat=2, vid="VID2") for m in range(0, 60, 5)])
    assert check(t) == [Finding(Kind.UNRELIABLE, 1, 1, seconds=39)]
    assert (suggested_plan(check(t), 1, 1), suggested_plan(check(t), 1, 2)) == ("wide", "guided")


def test_a_contest_outside_its_video():
    t = tournament([video()], [contest(0), contest(90, offset=None), contest(95, offset=None)])
    assert check(t) == [Finding(Kind.OUTSIDE, 1, 1, "VID1", 2)]


def test_a_mat_without_video():
    t = tournament([video()], [contest(0), contest(0, mat=2, vid="", offset=None),
                               contest(0, mat=3, vid="", offset=None, walkover=True)])
    assert check(t) == [Finding(Kind.NO_VIDEO, 1, 2)]


def test_findings_read_as_sentences():
    assert str(Finding(Kind.GAP, 2, 4, "VID1", 36)) == "day 2 mat 4 (VID1): the video lacks 36 s of its broadcast"
