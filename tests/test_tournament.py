from datetime import datetime, timezone

from judo_replay_italia.tournament import (
    LEAD_SECONDS,
    Athlete,
    Category,
    Contest,
    ContestId,
    Tournament,
    Video,
    offset_in_video,
    place,
)

START = datetime(2026, 11, 8, 7, 57, 54, tzinfo=timezone.utc).timestamp()


def at(time):
    return datetime.fromisoformat(f"2026-11-08T{time}+00:00")


def contest(time="08:00:15", video="VID3", mat=3, white="Maria ROSSI", blue="Lucia BIANCHI", **kw):
    """A contest as a source gives it: no point in the video."""
    fields = {"winner": "white", "walkover": time is None, "fight": 1, **kw}
    return Contest(day=2, mat=mat, video_id=video, time_utc=at(time).isoformat() if time else None, offset=None,
                   age="Seniors - Female", category="-63 kg", round="1/32", white=Athlete(white), blue=Athlete(blue),
                   **fields)


def tournament(*contests):
    return Tournament("a2_2026", "A2", "Rome", "2026-11-07", "2026-11-08", "https://results.example/a2_2026",
                      videos=[Video("VID3", 2, 3, stream_start=START, duration=19789)], contests=list(contests),
                      categories=[Category("Seniors - Female", "-63 kg")])


def placed(*contests):
    t = tournament(*contests)
    place(t)
    return t


def test_offset_in_video():
    video = Video("VID3", 2, 3, stream_start=START, duration=19789)
    assert offset_in_video(at("08:00:15"), video) == 141 - LEAD_SECONDS
    assert offset_in_video(at("07:57:58"), video) == 0  # just after the stream start
    assert offset_in_video(at("07:00:00"), video) is None  # before the recording
    assert offset_in_video(at("23:00:00"), video) is None  # after it
    assert offset_in_video(at("08:00:15"), Video("VID3", 2, 3)) is None  # stream start unknown


def test_place_gives_each_contest_its_point_of_the_video():
    t = placed(contest(), contest(time=None), contest(video="", mat=4))
    fought, walkover, no_video = t.contests
    assert fought.offset == 131
    assert t.link(fought) == "https://www.youtube.com/watch?v=VID3&t=131s"
    assert walkover.offset is None
    assert no_video.video_id == "" and t.link(no_video) is None


def test_place_uses_the_restarted_stream_of_the_same_mat():
    # The source links VID3, which stopped at 08:57; the broadcast went on in VID3B from 09:11.
    t = tournament(contest(), contest(time="09:30:00"))
    t.videos[0].duration = 3600
    t.videos.append(Video("VID3B", day=2, mat=3, stream_start=START + 4400, duration=3600))
    place(t)
    early, late = t.contests
    assert (early.video_id, early.offset) == ("VID3", 131)
    assert (late.video_id, late.offset) == ("VID3B", int(at("09:30:00").timestamp() - (START + 4400)) - LEAD_SECONDS)


def test_a_contest_is_the_same_whatever_its_time_and_names():
    moved = contest(time="09:00:00", white="Marta ROSSI")
    assert contest().id == moved.id == ContestId("Seniors - Female", "-63 kg", 1)
    assert contest().id != contest(fight=2).id


def test_save_and_load(tmp_path):
    t = placed(contest(white="X </script><b>"))
    t.save(tmp_path / "tournament.json")
    assert Tournament.load(tmp_path / "tournament.json") == t
