import json

import pytest

from judo_replay_italia.corrections import (
    CorrectionError,
    apply_to_contests,
    apply_to_tournament,
    day_videos,
    extra_videos,
    seconds,
    text,
)

from test_tournament import contest, placed, tournament

PAIR = {"white": "Maria ROSSI", "blue": "Lucia BIANCHI"}


def test_seconds_reads_minutes_and_hours():
    assert seconds("4:29") == 269
    assert seconds("1:02:03") == 3723
    for bad in ("429", "4:75", "a:10", "1:2:3:4"):
        with pytest.raises(CorrectionError):
            seconds(bad)


def test_moves_the_named_contest_whatever_the_side():
    t = placed(contest())
    apply_to_contests(t, [{"white": "lucia bianchi", "blue": "Maria ROSSI", "start": "4:29"}])
    assert t.contests[0].offset == 269
    assert t.link(t.contests[0]).endswith("t=269s")


def test_rejects_unknown_and_ambiguous_contests():
    final = contest(white="Lucia BIANCHI", blue="Maria ROSSI", fight=2)
    final.round = "Final"
    t = placed(contest(), final)
    with pytest.raises(CorrectionError, match="no contest"):
        apply_to_contests(t, [{"white": "Anna VERDI", "blue": "Maria ROSSI", "start": "1:00"}])
    with pytest.raises(CorrectionError, match="round"):
        apply_to_contests(t, [{**PAIR, "start": "1:00"}])
    apply_to_contests(t, [{**PAIR, "start": "1:00", "round": "Final"}])
    assert [c.offset for c in t.contests] == [131, 60]


def test_can_move_a_contest_to_another_video():
    t = tournament(contest(video=""))
    apply_to_contests(t, [{**PAIR, "start": "5:00", "video": "zjeeEX0Il74"}])
    assert t.short_link(t.contests[0]) == "https://youtu.be/zjeeEX0Il74?t=300"
    with pytest.raises(CorrectionError, match="video id"):
        apply_to_contests(t, [{**PAIR, "start": "5:00", "video": "https://youtu.be/zjeeEX0Il74"}])


def test_a_wrong_link_with_no_better_start_is_no_link():
    t = placed(contest())
    apply_to_contests(t, [{**PAIR, "wrong": True}])
    assert t.contests[0].offset is None


def test_a_mat_can_have_another_stream_or_wrong_times():
    entries = [{"day": 2, "mat": 3, "video": "733f3stBarY", "why": "restarted"}, {"day": 2, "mat": 3, "times": "wrong"}]
    assert [(v.video_id, v.day, v.mat) for v in extra_videos(entries)] == [("733f3stBarY", 2, 3)]
    t = placed(contest())
    apply_to_tournament(t, entries)
    assert t.contests[0].offset is None
    with pytest.raises(CorrectionError, match="video"):
        apply_to_tournament(t, [{"day": 2, "mat": 3}])


def test_a_day_can_have_a_video_beyond_its_mats():
    entries = [{"day": 1, "video": "finals12345"}]
    assert [(v.video_id, v.day, v.mat) for v in day_videos(entries)] == [("finals12345", 1, 0)]
    assert extra_videos(entries) == []
    t = placed(contest())
    apply_to_tournament(t, entries)
    assert t.contests[0].offset == 131


def test_a_cut_in_the_broadcast_shifts_the_later_contests():
    t = placed(contest(), contest(white="Anna VERDI", fight=2))
    t.contests[0].offset, t.contests[1].offset = 600, 4000
    apply_to_tournament(t, [{"day": 2, "mat": 3, "from": "1:00:00", "shift": -22}])
    assert [c.offset for c in t.contests] == [600, 3978]


def test_a_correction_can_name_the_winner():
    t = placed(contest(winner=None))
    apply_to_contests(t, [{"white": "Lucia BIANCHI", "blue": "Maria ROSSI", "winner": "maria rossi"}])
    assert (t.contests[0].winner, t.contests[0].offset) == ("white", 131)
    with pytest.raises(CorrectionError, match="winner"):
        apply_to_contests(t, [{**PAIR, "winner": "Anna VERDI"}])


def test_a_correction_can_tidy_the_title():
    t = tournament()
    apply_to_tournament(t, [{"title": "Trofeo Italia Judo Master - Piemonte"}])
    assert t.title == "Trofeo Italia Judo Master - Piemonte"


def test_the_file_has_one_correction_a_line():
    entries = [{"title": "Tidy"}, {"white": "Àda ROSSI", "blue": "Eva BIANCHI", "wrong": True, "why": "review"}]
    assert text(entries).splitlines()[1:3] == [
        '  {"title": "Tidy"},', '  {"white": "Àda ROSSI", "blue": "Eva BIANCHI", "wrong": true, "why": "review"}']
    assert json.loads(text(entries)) == entries
