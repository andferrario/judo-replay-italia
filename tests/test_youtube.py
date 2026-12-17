from judo_replay_italia.youtube import _from_watch_page, _live_time

PLAYER = {
    "playabilityStatus": {"status": "OK"},
    "videoDetails": {"title": "Day2 Mat3", "lengthSeconds": "19789"},
    "microformat": {"playerMicroformatRenderer": {"liveBroadcastDetails": {
        "startTimestamp": "2026-11-08T07:57:54+00:00", "endTimestamp": "2026-11-08T13:27:57+00:00"}}},
}


def test_watch_page_gives_start_length_and_end():
    info = _from_watch_page("VID3", PLAYER)
    end = _live_time(PLAYER, "endTimestamp")
    assert (info.title, info.duration) == ("Day2 Mat3", 19789)
    assert end - info.start - info.duration == 14  # seconds the recording lacks


def test_no_live_details_means_unknown_times():
    assert _live_time({"microformat": {}}, "endTimestamp") is None
