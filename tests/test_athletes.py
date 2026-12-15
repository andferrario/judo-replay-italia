from judomanager_links.athletes import family_name, records, round_label
from judomanager_links.report import build as build_page
from judomanager_links.tournament import Athlete, Contest, Tournament

ROSSI = Athlete("Maria ROSSI", "GDF")
BIANCHI = Athlete("Lucia BIANCHI", "JUDO CLUB")
VERDI = Athlete("Anna DE VERDI", "GDF")
NERI = Athlete("Carla NERI", "DOJO")


def bout(white, blue, round_, winner, time, offset=100, walkover=False):
    return Contest(day=2, mat=1, video_id="VID", time_utc=time, offset=None if walkover else offset,
                   age="Seniors - Female", category="-52 kg", round=round_,
                   white=white, blue=blue, winner=winner, walkover=walkover)


def tournament(contests):
    return Tournament("a2", "A2", "Rome", "2026-11-07", "2026-11-08", "test", [], contests)


def test_records_order_results_and_medals():
    t = tournament([
        bout(ROSSI, BIANCHI, "final", "blue", "2026-11-08T12:00:00+00:00", offset=7089),
        bout(ROSSI, VERDI, "1/16", "white", "2026-11-08T09:00:00+00:00"),
        bout(VERDI, NERI, "bronze", "white", "2026-11-08T11:30:00+00:00"),
        bout(BIANCHI, VERDI, "1/32", "white", None, walkover=True),
    ])
    recs = {r.name: r for r in records(t)}

    rossi = recs["Maria ROSSI"]
    assert rossi.medal == "silver"
    assert [(b.round, b.opponent.name, b.won) for b in rossi.bouts] == [
        ("1/16", "Anna DE VERDI", True),
        ("Final", "Lucia BIANCHI", False),
    ]
    assert rossi.bouts[1].link == "https://youtu.be/VID?t=7089"

    assert recs["Lucia BIANCHI"].medal == "gold"
    assert [b.round for b in recs["Lucia BIANCHI"].bouts] == ["1/32", "Final"]
    assert recs["Lucia BIANCHI"].bouts[0].walkover and recs["Lucia BIANCHI"].bouts[0].link is None

    verdi = recs["Anna DE VERDI"]
    assert verdi.medal == "bronze"
    assert [b.round for b in verdi.bouts] == ["1/32", "1/16", "Bronze"]


def test_records_sorted_by_family_name():
    t = tournament([bout(ROSSI, BIANCHI, "1/32", "white", "2026-11-08T09:00:00+00:00"),
                    bout(VERDI, ROSSI, "1/16", "blue", "2026-11-08T10:00:00+00:00")])
    assert [r.name for r in records(t)] == ["Lucia BIANCHI", "Anna DE VERDI", "Maria ROSSI"]


def test_round_label_and_family_name():
    assert round_label("rep-round 2") == "Repechage 2"
    assert round_label("rep-final") == "Repechage final"
    assert round_label("1/32") == "1/32"
    assert family_name("Anna Vittoria DE LUCA") == "DE LUCA"
    assert family_name("Angelica DEMATTÈ") == "DEMATTÈ"


def test_page_contains_athletes():
    page = build_page(tournament([bout(ROSSI, BIANCHI, "final", "blue", "2026-11-08T12:00:00+00:00")]))
    assert "Maria ROSSI" in page and "Copia per WhatsApp" in page


def test_share_dates_avoid_iso_format():
    from judomanager_links.report import share_dates
    assert share_dates("2026-11-07", "2026-11-08") == "7–8 nov 2026"
    assert share_dates("2026-11-07", "2026-11-07") == "7 nov 2026"
    assert share_dates("2026-10-31", "2026-11-01") == "31 ott – 1 nov 2026"
    assert share_dates("2026-12-31", "2027-01-01") == "31 dic 2026 – 1 gen 2027"
    assert share_dates("2026-11-07", "2026-11-08", long=True) == "7–8 novembre 2026"
    assert share_dates("", "") == ""
