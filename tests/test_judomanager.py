import pytest

from judo_replay_italia.judomanager.client import Competition, JudoManagerError, competition_page, slug_from_url
from judo_replay_italia.judomanager.mapper import (
    athlete,
    categories_of,
    club_name,
    parse_utc,
    placings_of,
    tournament,
    videos_of,
)

PAGE = "https://portal.judomanager.com/competition/a2_2026"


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


def imported(*contests):
    return tournament(competition(list(contests)), PAGE)


def test_slug_from_url():
    url = "https://portal.judomanager.com/competition/campionato_italiano_assoluto_a2_2026/watch"
    assert slug_from_url(url) == "campionato_italiano_assoluto_a2_2026"
    assert slug_from_url("some_slug_2026") == "some_slug_2026"
    with pytest.raises(JudoManagerError):
        slug_from_url("https://example.com/not/judomanager")


def test_the_public_page_from_any_link_to_it():
    assert competition_page("https://portal.judomanager.com/competition/a2_2026/watch") == PAGE
    assert competition_page("a2_2026") == PAGE


def test_parse_utc_with_and_without_z():
    assert parse_utc("2026-11-08T08:00:15") == parse_utc("2026-11-08T08:00:15Z")
    assert parse_utc(None) is None


def test_athlete_and_club_names():
    assert athlete(person(1, "ANNA vittoria", "Rossi")).name == "Anna Vittoria ROSSI"
    assert athlete(person(145957, "Anna", "Rossi")).person_id == 145957
    assert club_name({"name": "03MI1448-ISAO OKANO", "intName": None}) == "ISAO OKANO"
    assert club_name({"name": "03MI1448-ISAO OKANO", "intName": "ISAO OKANO CLUB"}) == "ISAO OKANO CLUB"


def test_athlete_carries_province_and_region():
    a = athlete({
        "givenName": "ADA", "familyName": "Esempio",
        "club": {"name": "03CO2853-CIRCOLO GDF", "intName": "CIRCOLO GDF CO"},
        "region": {"name": "LOM", "nameOfficial": "Lombardia"},
    })
    assert (a.name, a.club, a.province, a.region) == ("Ada ESEMPIO", "CIRCOLO GDF CO", "Como", "Lombardia")


def test_videos_of_skips_mats_without_video():
    videos = videos_of(competition([]))
    assert [(v.video_id, v.day, v.mat) for v in videos] == [("VID1", 1, 3), ("VID3", 2, 3)]


def test_contests_have_their_linked_video_and_no_point_in_it_yet():
    t = imported(
        contest(),
        contest(timeStart=None, duration=0, idWinner=2),  # walkover
        contest(bye=True),  # bye: not a contest
        contest(ytId=None, mat=4),  # mat without a video
    )
    assert t.source == PAGE and len(t.contests) == 3
    fought, walkover, no_video = sorted(t.contests, key=lambda c: (c.mat, c.walkover))
    assert (fought.day, fought.mat, fought.video_id, fought.offset, fought.winner) == (2, 3, "VID3", None, "white")
    assert fought.time_utc == "2026-11-08T08:00:15+00:00"
    assert fought.white.name == "Maria ROSSI" and fought.category == "-63 kg"
    assert walkover.walkover and walkover.winner == "blue"
    assert no_video.video_id == ""


def test_drops_stale_copies_of_a_contest():
    code = {"contestCodeLong": "a1_2026_0001_m_0090_0010"}
    t = imported(
        contest(**code, timeStart=None, duration=None, idWinner=None),  # stale copy from the draw
        contest(**code),  # the contest actually fought
        contest(contestCodeLong="other", timeStart=None, duration=None, idWinner=None),  # not decided yet
    )

    assert [(c.time_utc is not None, c.walkover) for c in t.contests] == [(True, False), (False, True)]


def test_keeps_fight_numbers_pools_and_byes():
    t = imported(
        contest(fightNo=2, pool=1),
        contest(bye=True, fightNo=1, pool=1, personBlue=None),  # Maria goes through without an opponent
    )

    assert [(c.fight, c.pool) for c in t.contests] == [(2, 1)]
    assert [(b.fight, b.pool, b.round, b.athlete.name) for b in t.byes] == [(1, 1, "1/32", "Maria ROSSI")]


def test_categories_and_placings_from_judomanager():
    wc = lambda name, order, age, age_order: {  # noqa: E731
        "officialName": name, "orderNumber": order, "ageCategory": {"name": age, "orderNumber": age_order}}
    comp = Competition(1, "t", "T", "", "", "", [], contests=[
        {"weightCategory": wc("-52 kg", 2, "Seniors - Female", 2)},
        {"weightCategory": wc("-60 kg", 1, "Seniors - Male", 1)},
        {"weightCategory": wc("-48 kg", 1, "Seniors - Female", 2)},
    ], results=[
        {"place": 1, "person": {"givenName": "ANNA", "familyName": "Rossi", "club": None},
         "club": {"name": "03MI1448-JUDO CLUB", "intName": None},
         "weightCategory": wc("-52 kg", 2, "Seniors - Female", 2)},
        {"place": None, "person": None, "weightCategory": wc("-52 kg", 2, "Seniors - Female", 2)},
    ])
    assert [(c.age, c.name) for c in categories_of(comp)] == [
        ("Seniors - Male", "-60 kg"), ("Seniors - Female", "-48 kg"), ("Seniors - Female", "-52 kg")]
    (p,) = placings_of(comp)
    assert (p.place, p.athlete.name, p.athlete.club) == (1, "Anna ROSSI", "JUDO CLUB")
