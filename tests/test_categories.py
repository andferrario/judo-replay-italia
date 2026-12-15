import json

from judo_replay_italia.categories import views
from judo_replay_italia.judomanager import Competition
from judo_replay_italia.tournament import (
    Athlete,
    Category,
    Contest,
    Placing,
    Tournament,
    categories_of,
    placings_of,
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


def test_view_orders_rounds_and_derives_podium():
    (v,) = views(tournament(CONTESTS))  # the -57 kg category has no contests and is skipped
    assert (v.name, v.athletes) == ("-52 kg", 4)
    assert [(g.round, g.open) for g in v.rounds] == [
        ("Final", True), ("Bronze", True), ("Semi-final", True), ("1/16", False),
    ]
    assert [(r.place, r.name) for r in v.ranking] == [(1, "Anna ROSSI"), (2, "Bea BIANCHI"), (3, "Carla VERDI")]
    assert v.final_link == "https://youtu.be/VID?t=100"


def test_official_ranking_wins_over_derived_one():
    placings = [Placing("Seniors - Female", "-52 kg", 5, D), Placing("Seniors - Female", "-52 kg", 1, B)]
    (v,) = views(tournament(CONTESTS, placings))
    assert [(r.place, r.name) for r in v.ranking] == [(1, "Bea BIANCHI"), (5, "Dora NERI")]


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


def test_load_files_saved_before_categories_existed(tmp_path):
    t = tournament(CONTESTS)
    path = tmp_path / "t.json"
    t.save(path)
    data = json.loads(path.read_text())
    del data["categories"], data["placings"]
    path.write_text(json.dumps(data))
    loaded = Tournament.load(path)
    assert loaded.contests == t.contests and loaded.categories == [] and loaded.placings == []
