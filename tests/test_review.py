import json

from judo_replay_italia import corrections
from judo_replay_italia.backoffice.review import (
    HAND,
    JM,
    SHIFTED,
    VIDEO,
    close,
    decide,
    links,
    mark_checked,
    page_data,
    summary,
)
from judo_replay_italia.checks import Finding, Kind
from judo_replay_italia.timing.starts import key
from judo_replay_italia.tournament import Athlete, Contest, Tournament, Video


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
    assert m["findings"] == [("Il video perde 36 s di diretta: i link presi dagli orari di JudoManager dopo quel punto "
                              "possono essere in ritardo di circa 36 s. Quelli letti dal video non ne risentono.")]
    assert data["video"] == "v"
    assert (m["open"], data["open"]) == (2, 2)  # the two doubtful contests: a finding is information, not a case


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


def page(t, s, entries, tmp_path, findings=()):
    return page_data(t, s, entries, links(t, write(tmp_path / "c.json", entries), write(tmp_path / "s.json", s)),
                     list(findings))


def test_a_case_closes_with_a_decision_and_a_passage_when_dealt_with(tmp_path):
    t = tournament()
    s = read(t, ("hajime", 95), ("not_seen", None))
    s["mats"][0]["strays"] = [{"white": "Zoe MARE", "blue": "Ivy LAGO", "round": "1/32", "video": "v", "first": 450,
                               "last": 480, "winner": None}]  # a contest of another mat: no row here
    assert page(t, s, [], tmp_path)["open"] == 2
    entries = decide([], {"white": "Ida VERDI", "blue": "Uma NERI", "round": "1/32", "verdict": "wrong"})
    entries = close(entries, {"day": 1, "mat": 2, "video": "v", "first": 450}, True)
    data = page(t, s, entries, tmp_path)
    assert data["open"] == 0 and data["mats"][0]["strays"][0]["closed"]
    assert data["mats"][0]["contests"][1]["decision"] == "wrong"  # not found: no link
    assert close(entries, {"day": 1, "mat": 2, "video": "v", "first": 450}, False) == entries[:1]


def test_the_labels_say_how_the_links_were_found(tmp_path):
    t = tournament()
    s = read(t, ("hajime", 95))
    s["mats"][0]["method"] = "SCAN_GUIDED_JM"
    assert page(t, s, [{"method": "AI_CHECK"}], tmp_path)["labels"] == ["JUDOMANAGER", "SCAN_GUIDED_JM", "AI_CHECK"]
    s = read(t, ("hajime", 95), ("hajime", 700), ("hajime", 1300), ("hajime", 1900))
    assert page(t, s, [], tmp_path)["labels"] == []  # every link read, by a reading that did not say how


def test_a_tournament_checked_is_to_check_again_once_matched_again(tmp_path):
    t = tournament()
    s = {**read(t, ("hajime", 95)), "matched": "2026-12-20T10:00"}
    entries = mark_checked([{"title": "Tidy"}], "2026-12-21T09:30")
    data = page(t, s, entries, tmp_path)
    assert (data["checked"], data["read_again"]) == ("2026-12-21T09:30", None)
    s["matched"] = "2026-12-22T08:00"
    data = page(t, s, entries, tmp_path)
    assert (data["checked"], data["read_again"]) == (None, "2026-12-22T08:00")
    assert mark_checked(entries, None) == [{"title": "Tidy"}]
    assert summary(t, data) == {"slug": "t", "title": "Tidy", "date": "2026-12-12", "labels": ["JUDOMANAGER"],
                                "checked": None, "read_again": "2026-12-22T08:00", "hidden": False, "open": 0,
                                "notes": 0}


def test_the_page_writes_one_correction_a_line():
    entries = [{"method": "AI_CHECK"}, {"white": "Àda ROSSI", "blue": "Eva BIANCHI", "ok": True, "why": "review"}]
    text = corrections.text(entries)
    assert text.splitlines()[1:3] == ['  {"method": "AI_CHECK"},',
                                      '  {"white": "Àda ROSSI", "blue": "Eva BIANCHI", "ok": true, "why": "review"}']
    assert json.loads(text) == entries


def test_the_page_links_the_tournaments_judomanager_page(tmp_path):
    t = tournament()
    t.source = "https://portal.judomanager.com/competition/some_trophy_2026/watch"
    assert page(t, read(t), [], tmp_path)["judomanager"] == "https://portal.judomanager.com/competition/some_trophy_2026"


def test_a_mat_says_in_grey_what_its_corrections_tell_and_its_links_stay(tmp_path):
    t = tournament()
    s = read(t, ("hajime", 95))
    info = {"day": 1, "mat": 2, "info": "The video is frozen for its first 59 minutes."}
    data = page(t, s, [info], tmp_path)
    assert data["mats"][0]["findings"] == ["The video is frozen for its first 59 minutes."]
    assert data["mats"][0]["contests"][0]["start"] == 95


def test_a_tournament_hidden_from_the_site_says_so_and_can_be_shown(tmp_path):
    t = tournament()
    s = read(t, ("hajime", 95))
    entries = corrections.with_hidden([{"method": "AI_CHECK"}], True)
    assert page(t, s, entries, tmp_path)["hidden"] is True
    assert corrections.with_hidden(entries, False) == [{"method": "AI_CHECK"}]
