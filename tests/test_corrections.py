import json

import pytest

from judo_replay_italia.corrections import CorrectionError, apply, seconds
from judo_replay_italia.tournament import build

from test_tournament import competition, contest, person, videos_of


def tournament(*contests):
    comp = competition(list(contests))
    return build(comp, videos_of(comp), source="test")


def write(tmp_path, entries):
    path = tmp_path / "fix.json"
    path.write_text(json.dumps(entries))
    return path


def test_seconds_reads_minutes_and_hours():
    assert seconds("4:29") == 269
    assert seconds("1:02:03") == 3723
    for bad in ("429", "4:75", "a:10", "1:2:3:4"):
        with pytest.raises(CorrectionError):
            seconds(bad)


def test_apply_moves_the_named_contest_whatever_the_side(tmp_path):
    t = tournament(contest())
    path = write(tmp_path, [{"white": "lucia bianchi", "blue": "Maria ROSSI", "start": "4:29"}])
    assert apply(t, path) == 1
    assert t.contests[0].offset == 269
    assert t.link(t.contests[0]).endswith("t=269s")


def test_apply_without_a_file_changes_nothing(tmp_path):
    t = tournament(contest())
    before = t.contests[0].offset
    assert apply(t, tmp_path / "missing.json") == 0
    assert t.contests[0].offset == before


def test_apply_rejects_unknown_and_ambiguous_contests(tmp_path):
    t = tournament(contest(), contest(roundName="Final", personWhite=person(2, "Lucia", "BIANCHI"),
                                      personBlue=person(1, "MARIA", "Rossi")))
    with pytest.raises(CorrectionError, match="no contest"):
        apply(t, write(tmp_path, [{"white": "Anna VERDI", "blue": "Maria ROSSI", "start": "1:00"}]))
    with pytest.raises(CorrectionError, match="round"):
        apply(t, write(tmp_path, [{"white": "Maria ROSSI", "blue": "Lucia BIANCHI", "start": "1:00"}]))
    apply(t, write(tmp_path, [{"white": "Maria ROSSI", "blue": "Lucia BIANCHI", "start": "1:00", "round": "Final"}]))
    assert [c.offset for c in t.contests if c.round == "Final"] == [60]


def test_apply_can_move_a_contest_to_another_video(tmp_path):
    t = tournament(contest())
    t.contests[0].video_id, t.contests[0].offset = "", None  # no video linked in JudoManager
    apply(t, write(tmp_path, [{"white": "Maria ROSSI", "blue": "Lucia BIANCHI", "start": "5:00",
                               "video": "zjeeEX0Il74"}]))
    assert t.short_link(t.contests[0]) == "https://youtu.be/zjeeEX0Il74?t=300"
    with pytest.raises(CorrectionError, match="video id"):
        apply(t, write(tmp_path, [{"white": "Maria ROSSI", "blue": "Lucia BIANCHI", "start": "5:00",
                                   "video": "https://youtu.be/zjeeEX0Il74"}]))


def test_a_mat_can_have_another_stream_or_wrong_times(tmp_path):
    from judo_replay_italia.corrections import extra_videos
    path = write(tmp_path, [{"day": 2, "mat": 3, "video": "733f3stBarY", "why": "restarted"},
                            {"day": 2, "mat": 3, "times": "wrong"}])
    assert [(v.video_id, v.day, v.mat) for v in extra_videos(path)] == [("733f3stBarY", 2, 3)]
    t = tournament(contest())
    t.contests[0].offset = 131
    apply(t, path)
    assert t.contests[0].offset is None
    with pytest.raises(CorrectionError, match="video"):
        apply(t, write(tmp_path, [{"day": 2, "mat": 3}]))


def test_a_cut_in_the_broadcast_shifts_the_later_contests(tmp_path):
    t = tournament(contest(), contest(personWhite=person(3, "Anna", "VERDI")))
    t.contests[0].offset, t.contests[1].offset = 600, 4000
    apply(t, write(tmp_path, [{"day": 2, "mat": 3, "from": "1:00:00", "shift": -22}]))
    assert sorted(c.offset for c in t.contests) == [600, 3978]


def test_a_correction_can_name_the_winner(tmp_path):
    t = tournament(contest())
    t.contests[0].winner, before = None, t.contests[0].offset
    apply(t, write(tmp_path, [{"white": "Lucia BIANCHI", "blue": "Maria ROSSI", "winner": "maria rossi"}]))
    assert (t.contests[0].winner, t.contests[0].offset) == ("white", before)
    with pytest.raises(CorrectionError, match="winner"):
        apply(t, write(tmp_path, [{"white": "Lucia BIANCHI", "blue": "Maria ROSSI", "winner": "Anna VERDI"}]))


def test_a_correction_can_tidy_the_title(tmp_path):
    t = tournament(contest())
    apply(t, write(tmp_path, [{"title": "Trofeo Italia Judo Master - Piemonte"}]))
    assert t.title == "Trofeo Italia Judo Master - Piemonte"


def test_a_review_marks_a_link_right_or_wrong(tmp_path):
    from judo_replay_italia.corrections import apply
    from judo_replay_italia.tournament import Athlete, Contest, Tournament

    def c(white, blue):
        return Contest(day=1, mat=1, video_id="v", time_utc=None, offset=100, age="", category="", round="",
                       white=Athlete(white), blue=Athlete(blue), winner=None)

    right, wrong = c("Ada ROSSI", "Eva BIANCHI"), c("Ida VERDI", "Uma NERI")
    path = tmp_path / "fix.json"
    path.write_text(json.dumps([{"white": "Ada ROSSI", "blue": "Eva BIANCHI", "ok": True},
                                {"white": "Ida VERDI", "blue": "Uma NERI", "wrong": True},
                                {"day": 1, "video": "finals12345"}]))
    apply(Tournament("t", "T", "", "", "", "", contests=[right, wrong]), path)
    assert (right.offset, wrong.offset) == (100, None)


def test_measured_starts_come_between_mats_and_single_contests(tmp_path):
    from judo_replay_italia.corrections import apply
    from judo_replay_italia.tournament import Athlete, Contest, Tournament

    one = Contest(day=1, mat=1, video_id="v", time_utc=None, offset=100, age="", category="", round="",
                  white=Athlete("Ada ROSSI"), blue=Athlete("Eva BIANCHI"), winner=None)
    path = tmp_path / "fix.json"
    path.write_text(json.dumps([{"white": "Ada ROSSI", "blue": "Eva BIANCHI", "start": "1:00"},
                                {"day": 1, "mat": 1, "from": "0:00", "shift": -10}]))
    order = []

    def measured(t):
        order.append(one.offset)  # shifted already, not yet the contest's own start
        one.offset = 500

    apply(Tournament("t", "T", "", "", "", "", contests=[one]), path, measured)
    assert order == [90] and one.offset == 60
