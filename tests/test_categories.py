import json
from dataclasses import replace

from judo_replay_italia.categories import views
from judo_replay_italia.tournament import (
    Athlete,
    Bye,
    Category,
    Contest,
    Placing,
    Tournament,
)

A, B, C, D = (Athlete(n, "CLUB") for n in ("Anna ROSSI", "Bea BIANCHI", "Carla VERDI", "Dora NERI"))


def contest(white, blue, round_, winner, time, category="-52 kg"):
    return Contest(day=1, mat=1, video_id="VID", time_utc=time, offset=100, age="Seniors - Female",
                   category=category, round=round_, white=white, blue=blue, winner=winner)


def tournament(contests, placings=()):
    cats = [Category("Seniors - Female", "-52 kg"), Category("Seniors - Female", "-57 kg")]
    return Tournament("t", "T", "", "", "", "test", [], contests, cats, list(placings))


CONTESTS = [
    contest(A, B, "final", "white", "2026-11-08T12:00:00+00:00"),
    contest(C, D, "bronze", "white", "2026-11-08T11:00:00+00:00"),
    contest(A, C, "semi-final", "white", "2026-11-08T10:00:00+00:00"),
    contest(B, D, "1/16", "white", "2026-11-08T09:00:00+00:00"),
]


def test_view_lists_the_draw_and_derives_podium():
    (v,) = views(tournament(CONTESTS))  # the -57 kg category has no contests and is skipped
    assert (v.name, v.athletes) == ("-52 kg", 4)
    assert [(r.place, r.name) for r in v.ranking] == [(1, "Anna ROSSI"), (2, "Bea BIANCHI"), (3, "Carla VERDI")]


def test_official_ranking_wins_over_derived_one():
    placings = [Placing("Seniors - Female", "-52 kg", 5, D), Placing("Seniors - Female", "-52 kg", 1, B)]
    (v,) = views(tournament(CONTESTS, placings))
    assert [(r.place, r.name) for r in v.ranking] == [(1, "Bea BIANCHI"), (5, "Dora NERI")]


def test_the_draw_has_the_byes_among_the_contests():
    t = tournament([replace(CONTESTS[3], fight=2, pool=1)])
    t.byes = [Bye("Seniors - Female", "-52 kg", "1/16", fight=1, pool=1, athlete=A)]
    (v,) = views(t)
    assert [(e.fight, e.blue is None) for e in v.draw] == [(1, True), (2, False)]


def test_load_files_saved_before_categories_existed(tmp_path):
    t = tournament(CONTESTS)
    path = tmp_path / "t.json"
    t.save(path)
    data = json.loads(path.read_text())
    del data["categories"], data["placings"]
    path.write_text(json.dumps(data))
    loaded = Tournament.load(path)
    assert loaded.contests == t.contests and loaded.categories == [] and loaded.placings == []
