import json
import threading
from urllib.error import HTTPError
from urllib.request import urlopen

import pytest

from judo_replay_italia.backoffice.review import close, decide, page_data, serve, summary
from judo_replay_italia.checks import Finding, Kind
from judo_replay_italia.review_state import ReviewState
from judo_replay_italia.saved import HAND, JM, VIDEO, SavedTournament
from judo_replay_italia.tournament import Athlete, Contest, Tournament, Video


def contest(white, blue, minute, offset):
    return Contest(1, 2, "v", f"2026-12-12T08:{minute:02d}:00+00:00", offset, "Seniors", "-73 kg", "1/32",
                   Athlete(white), Athlete(blue), None, fight=minute)


def tournament():
    return Tournament("t", "T", "", "2026-12-12", "", "", videos=[Video("v", 1, 2)], contests=[
        contest("Ada ROSSI", "Eva BIANCHI", 0, 100), contest("Ida VERDI", "Uma NERI", 10, 700),
        contest("Ola GIALLI", "Pia BLU", 20, 1300), contest("Ana LUCI", "Bea SOLE", 30, 1900)])


def read(t, *how_start):
    """A starts.json of the first contests of ``t``: (how, start) each."""
    rows = [{"white": c.white.name, "blue": c.blue.name, "round": c.round, **c.id._asdict(),
             "how": how, "video": "v" if start is not None else None, "start": start}
            for c, (how, start) in zip(t.contests, how_start)]
    return {"version": 2, "mats": [{"day": 1, "mat": 2, "videos": ["v"], "strays": [], "no_scoreboard": [],
                                    "contests": rows}]}


def page(t, s, tmp_path, entries=(), review=ReviewState(), findings=()):
    """The page's data of ``t``, saved with the starts ``s`` read and its corrections."""
    saved = SavedTournament(tmp_path / t.slug)
    saved.save(t)
    saved.save_corrections(list(entries))
    if s:
        (tmp_path / t.slug / "starts.json").write_text(json.dumps(s))
    return page_data(*saved.final(), s, list(entries), review, list(findings))


def test_the_page_flags_what_a_reading_doubts_and_shows_the_findings_of_each_mat(tmp_path):
    t = tournament()
    s = read(t, ("hajime", 95), ("not_seen", None), ("started", 1290))
    data = page(t, s, tmp_path, findings=[Finding(Kind.GAP, 1, 2, "v", 36), Finding(Kind.GAP, 1, 3, "w", 40)])
    m = data["mats"][0]
    rows = m["contests"]
    assert [(r["source"], r["doubt"]) for r in rows] == [(VIDEO, False), (VIDEO, True), (VIDEO, True), (JM, False)]
    assert rows[1]["previous"]["start"] == 95 and rows[1]["next"]["start"] == 1290
    assert m["findings"] == [("Il video perde 36 s di diretta: i link presi dagli orari di JudoManager dopo quel punto "
                              "possono essere in ritardo di circa 36 s. Quelli letti dal video non ne risentono.")]
    assert data["video"] == "v"
    assert (m["open"], data["open"]) == (2, 2)  # the two doubtful contests: a finding is information, not a case


def test_a_decision_replaces_the_earlier_review_of_the_same_contest(tmp_path):
    t, by_hand = tournament(), [{"title": "Tidy"}, {"white": "Ada ROSSI", "blue": "Eva BIANCHI", "winner": "Ada ROSSI"}]
    contest = {"white": "Ada ROSSI", "blue": "Eva BIANCHI", "round": "1/32"}

    def decision(entries, review):
        return page(t, None, tmp_path, entries, review)["mats"][0]["contests"][0].get("decision")

    entries, review = decide(by_hand, ReviewState(), {**contest, "verdict": "ok"})
    assert (entries, review.ok) == (by_hand, [contest])  # a link found right corrects nothing
    assert decision(entries, review) == "ok"

    entries, review = decide(entries, review, {**contest, "verdict": "start", "video": "OTHERVIDEO1", "second": 3725.6})
    assert entries == by_hand + [{**contest, "video": "OTHERVIDEO1", "start": "1:02:05", "why": "review"}]
    assert review.ok == []
    first = page(t, None, tmp_path, entries, review)["mats"][0]["contests"][0]
    assert (first["decision"], first["start"], first["source"]) == ("start", 3725, HAND)

    entries, review = decide(entries, review, {**contest, "verdict": "wrong"})
    assert entries == by_hand + [{**contest, "wrong": True, "why": "review"}]
    assert decision(entries, review) == "wrong"

    entries, review = decide(entries, review, {**contest, "verdict": ""})
    assert (entries, review) == (by_hand, ReviewState()) and decision(entries, review) is None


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
    m = page(t, s, tmp_path)["mats"][0]
    kept, between = m["strays"]
    assert kept["i"] == 0 and kept["winner"] == "Ada ROSSI" and "between" not in kept
    assert m["contests"][0]["doubt"] and m["contests"][0]["seen_winner"] == "Eva BIANCHI"
    assert m["contests"][0]["others"] == [{"video": "v", "first": 500, "last": 600, "winner": "Ada ROSSI"}]
    assert [n["white"] for n in between["between"]] == ["Ada ROSSI", "Ola GIALLI"]


def test_a_case_closes_with_a_decision_and_a_passage_when_dealt_with(tmp_path):
    t = tournament()
    s = read(t, ("hajime", 95), ("not_seen", None))
    s["mats"][0]["strays"] = [{"white": "Zoe MARE", "blue": "Ivy LAGO", "round": "1/32", "video": "v", "first": 450,
                               "last": 480, "winner": None}]  # a contest of another mat: no row here
    assert page(t, s, tmp_path)["open"] == 2
    entries, review = decide([], ReviewState(),
                             {"white": "Ida VERDI", "blue": "Uma NERI", "round": "1/32", "verdict": "wrong"})
    review = close(review, {"day": 1, "mat": 2, "video": "v", "first": 450}, True)
    data = page(t, s, tmp_path, entries, review)
    assert data["open"] == 0 and data["mats"][0]["strays"][0]["closed"]
    assert data["mats"][0]["contests"][1]["decision"] == "wrong"  # not found: no link
    assert close(review, {"day": 1, "mat": 2, "video": "v", "first": 450}, False) == ReviewState()


def test_the_labels_say_how_the_links_were_found(tmp_path):
    t = tournament()
    s = read(t, ("hajime", 95))
    s["mats"][0]["method"] = "SCAN_GUIDED_JM"
    labels = page(t, s, tmp_path, review=ReviewState(methods=["AI_CHECK"]))["labels"]
    assert labels == ["JUDOMANAGER", "SCAN_GUIDED_JM", "AI_CHECK"]
    s = read(t, ("hajime", 95), ("hajime", 700), ("hajime", 1300), ("hajime", 1900))
    assert page(t, s, tmp_path)["labels"] == []  # every link read, by a reading that did not say how


def test_a_tournament_checked_is_to_check_again_once_matched_again(tmp_path):
    t = tournament()
    s = {**read(t, ("hajime", 95)), "matched": "2026-12-20T10:00"}
    title, review = [{"title": "Tidy"}], ReviewState(checked="2026-12-21T09:30")
    data = page(t, s, tmp_path, title, review)
    assert (data["checked"], data["read_again"]) == ("2026-12-21T09:30", None)
    s["matched"] = "2026-12-22T08:00"
    data = page(t, s, tmp_path, title, review)
    assert (data["checked"], data["read_again"]) == (None, "2026-12-22T08:00")
    assert summary(t, data) == {"slug": "t", "title": "Tidy", "date": "2026-12-12", "labels": ["JUDOMANAGER"],
                                "checked": None, "read_again": "2026-12-22T08:00", "hidden": False, "open": 0,
                                "notes": 0}


def test_the_page_links_the_tournaments_judomanager_page(tmp_path):
    t = tournament()
    t.source = "https://portal.judomanager.com/competition/some_trophy_2026"
    assert page(t, read(t), tmp_path)["judomanager"] == t.source


def test_a_mat_says_in_grey_what_its_review_tells_and_its_links_stay(tmp_path):
    t = tournament()
    review = ReviewState(info=[{"day": 1, "mat": 2, "info": "The video is frozen for its first 59 minutes."}])
    data = page(t, read(t, ("hajime", 95)), tmp_path, review=review)
    assert data["mats"][0]["findings"] == ["The video is frozen for its first 59 minutes."]
    assert data["mats"][0]["contests"][0]["start"] == 95


@pytest.fixture
def site(tmp_path):
    """The page's server on a tournament: ``ask(path)`` reads, ``ask(path, body)`` clicks."""
    saved = SavedTournament(tmp_path / "tournaments" / "t")
    saved.save(tournament())
    server = serve(tmp_path / "tournaments", 0, tmp_path / "notes")
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def ask(path, body=None):
        data = None if body is None else json.dumps(body).encode()
        with urlopen(f"http://127.0.0.1:{server.server_port}{path}", data) as r:
            return json.loads(r.read())

    yield saved, ask
    server.shutdown()
    server.server_close()


def test_every_click_is_saved_in_the_tournaments_folder(site):
    saved, ask = site
    contest = {"white": "Ada ROSSI", "blue": "Eva BIANCHI", "round": "1/32"}
    case = {"day": 1, "mat": 2, "video": "v", "first": 450}
    ask("/decision?t=t", {**contest, "verdict": "wrong"})
    assert saved.corrections() == [{**contest, "wrong": True, "why": "review"}]
    ask("/decision?t=t", {**contest, "verdict": "ok"})
    ask("/hidden?t=t", {"hidden": True})
    ask("/close?t=t", {"case": case, "closed": True})
    ask("/checked?t=t", {"checked": True})
    review = saved.review()
    assert saved.corrections() == []
    assert (review.ok, review.hidden, review.closed, bool(review.checked)) == ([contest], True, [case], True)
    ask("/note?t=t", {**contest, "text": "a strange one"})
    data = ask("/data?t=t")
    assert data["mats"][0]["contests"][0]["decision"] == "ok"
    assert data["mats"][0]["contests"][0]["note"] == "a strange one"
    (listed,) = ask("/tournaments")
    assert (listed["slug"], listed["hidden"], listed["checked"], listed["notes"]) == ("t", True, review.checked, 1)


def test_a_tournament_not_saved_is_not_found(site):
    with pytest.raises(HTTPError):
        site[1]("/data?t=other")
