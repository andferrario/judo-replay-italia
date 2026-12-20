import json

from judo_replay_italia.checks import Finding, Kind
from judo_replay_italia.tournament import Athlete, Contest, Tournament, Video
from judo_replay_italia.verify.review import HAND, JM, SHIFTED, VIDEO, decide, links, page_data, summary
from judo_replay_italia.verify.starts import key


def contest(white, blue, minute, offset, walkover=False):
    return Contest(1, 2, "v", f"2026-12-12T08:{minute:02d}:00+00:00", offset, "Seniors", "-73 kg", "1/32",
                   Athlete(white), Athlete(blue), None, walkover)


def tournament():
    return Tournament("t", "T", "", "2026-12-12", "", "", videos=[Video("v", 1, 2)], contests=[
        contest("Ada ROSSI", "Eva BIANCHI", 0, 100), contest("Ida VERDI", "Uma NERI", 10, 700),
        contest("Ola GIALLI", "Pia BLU", 20, 1300), contest("Ana LUCI", "Bea SOLE", 30, 1900)])


def read(t, *how_start):
    """A starts.json of the first contests of ``t``: (how, start) each."""
    rows = [{"white": c.white.name, "blue": c.blue.name, "round": c.round, "time": c.time_utc,
             "category": "-73 kg Seniors", "how": how, "video": "v" if start is not None else None, "start": start}
            for c, (how, start) in zip(t.contests, how_start)]
    return {"version": 1, "mats": [{"day": 1, "mat": 2, "videos": ["v"], "strays": [], "no_scoreboard": [],
                                    "contests": rows}]}


def write(path, data):
    path.write_text(json.dumps(data))
    return path


def test_each_link_is_the_sites_with_where_it_comes_from(tmp_path):
    t = tournament()
    fixes = write(tmp_path / "c.json", [{"day": 1, "mat": 2, "from": "15:00", "shift": -40},
                                        {"white": "Ana LUCI", "blue": "Bea SOLE", "start": "30:00"}])
    got = links(t, fixes, write(tmp_path / "s.json", read(t, ("hajime", 95))))
    assert [got[key(c)] for c in t.contests] == [("v", 95, VIDEO), ("v", 700, JM), ("v", 1260, SHIFTED),
                                                 ("v", 1800, HAND)]
    assert t.contests[0].offset == 100  # the tournament itself is left as it was


def test_without_a_reading_every_link_is_judomanagers(tmp_path):
    t = tournament()
    got = links(t, tmp_path / "none.json", tmp_path / "none-starts.json")
    assert {source for _, _, source in got.values()} == {JM}


def test_the_page_flags_what_a_reading_doubts_and_shows_the_findings_of_each_mat(tmp_path):
    t = tournament()
    s = read(t, ("hajime", 95), ("not_seen", None), ("started", 1290))
    data = page_data(t, s, [], links(t, tmp_path / "c.json", write(tmp_path / "s.json", s)),
                     [Finding(Kind.GAP, 1, 2, "v", 36), Finding(Kind.GAP, 1, 3, "w", 40)])
    m = data["mats"][0]
    rows = m["contests"]
    assert [(r["source"], r["doubt"]) for r in rows] == [(VIDEO, False), (VIDEO, True), (VIDEO, True), (JM, False)]
    assert rows[1]["previous"]["start"] == 95 and rows[1]["next"]["start"] == 1290
    assert m["findings"] == ["day 1 mat 2 (v): the video lacks 36 s of its broadcast"]
    assert data["video"] == "v"


def test_a_decision_replaces_the_earlier_review_of_the_same_contest(tmp_path):
    entries = [{"title": "Tidy"}, {"white": "Ada ROSSI", "blue": "Eva BIANCHI", "winner": "Ada ROSSI"}]
    one = decide(entries, {"white": "Ada ROSSI", "blue": "Eva BIANCHI", "round": "1/32", "verdict": "ok"})
    two = decide(one, {"white": "Ada ROSSI", "blue": "Eva BIANCHI", "round": "1/32", "verdict": "start",
                       "video": "OTHERVIDEO1", "second": 3725.6})
    assert two == entries + [{"white": "Ada ROSSI", "blue": "Eva BIANCHI", "round": "1/32", "video": "OTHERVIDEO1",
                              "start": "1:02:05", "why": "review"}]
    assert decide(two, {"white": "Ada ROSSI", "blue": "Eva BIANCHI", "round": "1/32", "verdict": ""}) == entries
    t = tournament()
    rows = page_data(t, None, two, links(t, write(tmp_path / "c.json", two), tmp_path / "s.json"), [])
    first = rows["mats"][0]["contests"][0]
    assert (first["decision"], first["start"], first["source"]) == ("start", 3725, HAND)


def test_a_passage_left_out_says_where_the_contest_was_seen_and_who_won_each_time(tmp_path):
    t = tournament()
    s = read(t, ("hajime", 95), ("not_seen", None), ("hajime", 1290))
    rows = s["mats"][0]["contests"]
    rows[0].update(seen=[90, 400], winner="blue")
    rows[2].update(seen=[1285, 1500])
    s["mats"][0]["strays"] = [
        {"white": "Ada ROSSI", "blue": "Eva BIANCHI", "round": "1/32", "video": "v", "first": 500, "last": 600,
         "winner": "white"},
        {"white": "Ida VERDI", "blue": "Uma NERI", "round": "1/32", "video": "v", "first": 450, "last": 480,
         "winner": None}]
    m = page_data(t, s, [], links(t, tmp_path / "c.json", write(tmp_path / "s.json", s)), [])["mats"][0]
    kept, between = m["strays"]
    assert kept["i"] == 0 and kept["winner"] == "Ada ROSSI" and "between" not in kept
    assert m["contests"][0]["doubt"] and m["contests"][0]["seen_winner"] == "Eva BIANCHI"
    assert m["contests"][0]["others"] == [{"video": "v", "first": 500, "last": 600, "winner": "Ada ROSSI"}]
    assert [n["white"] for n in between["between"]] == ["Ada ROSSI", "Ola GIALLI"]


def test_the_list_tells_how_far_each_tournament_is_reviewed():
    t = tournament()
    t.contests.append(contest("Zoe MARE", "Ivy LAGO", 40, None, walkover=True))
    entries = [{"white": "Ada ROSSI", "blue": "Eva BIANCHI", "ok": True, "why": "review"},
               {"white": "Ida VERDI", "blue": "Uma NERI", "winner": "Ida VERDI"}]
    assert summary(t, entries, [Finding(Kind.GAP, 1, 2, "v", 36)]) == {
        "slug": "t", "title": "T", "date": "2026-12-12", "contests": 4, "marked": 1, "findings": 1}
