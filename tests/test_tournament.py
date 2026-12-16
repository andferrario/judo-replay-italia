from datetime import datetime, timezone

import pytest

from judo_replay_italia.judomanager import Competition, JudoManagerError, slug_from_url
from judo_replay_italia.report import build as build_page
from judo_replay_italia.site import ASSETS
from judo_replay_italia.tournament import (
    LEAD_SECONDS,
    Tournament,
    Video,
    athlete,
    build,
    club_name,
    offset_in_video,
    parse_utc,
    videos_of,
)

START = datetime(2026, 11, 8, 7, 57, 54, tzinfo=timezone.utc).timestamp()


def person(pid, given, family, club="03MI1448-JUDO CLUB", int_name=None):
    return {"idPerson": pid, "givenName": given, "familyName": family,
            "club": {"name": club, "intName": int_name}}


def contest(**kw):
    base = {
        "bye": False, "idFragment": 2, "mat": 3, "ytId": "VID3", "timeStart": "2026-11-08T08:00:15",
        "duration": 120, "roundName": "1/32", "idWinner": 1,
        "weightCategory": {"officialName": "-63 kg", "ageCategory": {"name": "Seniors - Female"}},
        "personWhite": person(1, "MARIA", "Rossi"), "personBlue": person(2, "Lucia", "BIANCHI"),
    }
    return {**base, **kw}


def competition(contests):
    fragments = [
        {"idFragment": 1, "day": 1, "mats": [{"mat": 3, "externalVideoId": "VID1"}]},
        {"idFragment": 2, "day": 2, "mats": [{"mat": 3, "externalVideoId": "VID3"},
                                             {"mat": 4, "externalVideoId": None}]},
    ]
    return Competition(7356, "a2_2026", "A2", "Rome", "2026-11-07", "2026-11-08", fragments, contests)


def test_slug_from_url():
    url = "https://portal.judomanager.com/competition/campionato_italiano_assoluto_a2_2026/watch"
    assert slug_from_url(url) == "campionato_italiano_assoluto_a2_2026"
    assert slug_from_url("some_slug_2026") == "some_slug_2026"
    with pytest.raises(JudoManagerError):
        slug_from_url("https://example.com/not/judomanager")


def test_parse_utc_with_and_without_z():
    assert parse_utc("2026-11-08T08:00:15") == parse_utc("2026-11-08T08:00:15Z")
    assert parse_utc(None) is None


def test_offset_in_video():
    video = Video("VID3", 2, 3, stream_start=START, duration=19789)
    t = parse_utc("2026-11-08T08:00:15")
    assert offset_in_video(t, video) == 141 - LEAD_SECONDS
    assert offset_in_video(parse_utc("2026-11-08T07:57:58"), video) == 0  # just after the stream start
    assert offset_in_video(parse_utc("2026-11-08T07:00:00"), video) is None  # before the recording
    assert offset_in_video(parse_utc("2026-11-09T07:00:00"), video) is None  # after it
    assert offset_in_video(t, Video("VID3", 2, 3)) is None  # stream start unknown


def test_athlete_and_club_names():
    assert athlete(person(1, "ANNA vittoria", "Rossi")).name == "Anna Vittoria ROSSI"
    assert club_name({"name": "03MI1448-ISAO OKANO", "intName": None}) == "ISAO OKANO"
    assert club_name({"name": "03MI1448-ISAO OKANO", "intName": "ISAO OKANO CLUB"}) == "ISAO OKANO CLUB"


def test_videos_of_skips_mats_without_video():
    videos = videos_of(competition([]))
    assert [(v.video_id, v.day, v.mat) for v in videos] == [("VID1", 1, 3), ("VID3", 2, 3)]


def test_build_places_contests_and_flags_walkovers():
    comp = competition([
        contest(),
        contest(timeStart=None, duration=0, idWinner=2),  # walkover
        contest(bye=True),  # bye: not a contest
        contest(ytId=None, mat=4),  # mat without a video
    ])
    videos = videos_of(comp)
    videos[1].stream_start, videos[1].duration = START, 19789
    t = build(comp, videos, source="test")

    assert len(t.contests) == 3
    fought, walkover, no_video = sorted(t.contests, key=lambda c: (c.mat, c.walkover))
    assert (fought.day, fought.mat, fought.offset, fought.winner) == (2, 3, 131, "white")
    assert fought.white.name == "Maria ROSSI" and fought.category == "-63 kg"
    assert t.link(fought) == "https://www.youtube.com/watch?v=VID3&t=131s"
    assert walkover.walkover and walkover.offset is None and walkover.winner == "blue"
    assert no_video.video_id == "" and t.link(no_video) is None


def test_build_drops_stale_copies_of_a_contest():
    code = {"contestCodeLong": "a1_2026_0001_m_0090_0010"}
    comp = competition([
        contest(**code, timeStart=None, duration=None, idWinner=None),  # stale copy from the draw
        contest(**code),  # the contest actually fought
        contest(contestCodeLong="other", timeStart=None, duration=None, idWinner=None),  # not decided yet
    ])
    t = build(comp, videos_of(comp), source="test")

    assert [(c.time_utc is not None, c.walkover) for c in t.contests] == [(True, False), (False, True)]


def test_save_load_and_page(tmp_path):
    comp = competition([contest(personWhite=person(1, "X", "</script><b>"))])
    videos = videos_of(comp)
    t = build(comp, videos, source="test")
    t.save(tmp_path / "tournament.json")
    assert Tournament.load(tmp_path / "tournament.json") == t
    page = build_page(t)
    assert "</script><b>" not in page
    assert "Lucia BIANCHI" in page


def test_page_holds_the_data_and_uses_the_shared_assets():
    comp = competition([contest()])
    page = build_page(build(comp, videos_of(comp), source="test"))
    assert '<link rel="stylesheet" href="../assets/site.css">' in page
    assert '<script src="../assets/app.js"></script>' in page
    assert 'data-domains="andferrario.github.io"' in page and '<script src="../assets/stats.js"></script>' in page
    assert "Lucia BIANCHI" in page
    assert "function boutRow" not in page and "#player {" not in page  # code and styles stay shared


def test_shared_code_plays_videos_in_its_own_player():
    app = (ASSETS / "app.js").read_text(encoding="utf-8")
    assert '<div id="player" class="idle" hidden>' in app
    assert r"/youtu\.be\/([\w-]+)\?t=(\d+)/" in app
    assert "https://www.youtube.com/iframe_api" in app


def test_build_keeps_fight_numbers_pools_and_byes():
    comp = competition([
        contest(fightNo=2, pool=1),
        contest(bye=True, fightNo=1, pool=1, personBlue=None),  # Maria goes through without an opponent
    ])
    t = build(comp, videos_of(comp), source="test")

    assert [(c.fight, c.pool) for c in t.contests] == [(2, 1)]
    assert [(b.fight, b.pool, b.round, b.athlete.name) for b in t.byes] == [(1, 1, "1/32", "Maria ROSSI")]

    from judo_replay_italia.categories import views
    from judo_replay_italia.tournament import Category
    t.categories = [Category("Seniors - Female", "-63 kg")]
    draw = views(t)[0].draw
    assert [(e.fight, e.blue is None) for e in draw] == [(1, True), (2, False)]


def test_build_uses_the_restarted_stream_of_the_same_mat():
    # JudoManager links VID3, which stopped at 09:00; the broadcast went on in VID3B from 09:10.
    comp = competition([contest(), contest(timeStart="2026-11-08T09:30:00")])
    videos = videos_of(comp) + [Video("VID3B", day=2, mat=3)]
    videos[1].stream_start, videos[1].duration = START, 3600
    videos[2].stream_start, videos[2].duration = START + 4400, 3600
    t = build(comp, videos, source="test")
    early, late = sorted(t.contests, key=lambda c: c.time_utc)
    assert (early.video_id, early.offset) == ("VID3", 131)
    expected = int(parse_utc("2026-11-08T09:30:00").timestamp() - (START + 4400)) - LEAD_SECONDS
    assert (late.video_id, late.offset) == ("VID3B", expected)
