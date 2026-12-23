import json

import pytest

from judo_replay_italia.review_state import ReviewState
from judo_replay_italia.saved import HAND, JM, SHIFTED, VIDEO, Link, SavedError, SavedTournament, all_in
from judo_replay_italia.tournament import Video

from test_tournament import contest, tournament


def starts_of(*contests_start):
    """A starts.json that found each contest at a second of its video."""
    return {"version": 2, "matched": "2026-12-20T10:00", "mats": [{
        "day": 2, "mat": 3, "videos": ["VID3"], "method": None, "no_scoreboard": [], "strays": [],
        "contests": [{**c.id._asdict(), "white": c.white.name, "blue": c.blue.name, "round": c.round, "how": "hajime",
                      "video": "VID3", "start": start} for c, start in contests_start]}]}


def saved(tmp_path, t, starts=None, corrections=()):
    s = SavedTournament(tmp_path / t.slug)
    s.save(t)
    s.save_corrections(list(corrections))
    if starts:
        (tmp_path / t.slug / "starts.json").write_text(json.dumps(starts))
    return s


def test_each_link_comes_from_what_wins_over_the_rest(tmp_path):
    contests = [contest(white=w, fight=i) for i, w in enumerate(("Ada ROSSI", "Ida VERDI", "Ola GIALLI", "Ana LUCI"))]
    t = tournament(*contests)
    for c, offset in zip(contests, (100, 700, 1300, 1900)):
        c.offset = offset
    s = saved(tmp_path, t, starts_of((contests[0], 95), (contests[3], 1890)), [
        {"white": "Ana LUCI", "blue": "Lucia BIANCHI", "start": "30:00"},
        {"day": 2, "mat": 3, "from": "15:00", "shift": -40}, {"title": "Tidy"}])
    final, links = s.final()
    assert [links[c.id] for c in contests] == [
        Link("VID3", 95, VIDEO), Link("VID3", 700, JM), Link("VID3", 1260, SHIFTED), Link("VID3", 1800, HAND)]
    assert [c.offset for c in final.contests] == [95, 700, 1260, 1800] and final.title == "Tidy"
    assert s.imported() == t  # what was imported stays as it was


def test_with_nothing_read_or_corrected_every_link_is_the_sources(tmp_path):
    s = saved(tmp_path, tournament(contest()))
    assert {link.source for link in s.final()[1].values()} == {JM}


def test_what_cannot_be_applied_names_its_file(tmp_path):
    s = saved(tmp_path, tournament(contest()), corrections=[{"white": "Zoe MARE", "blue": "Ivy LAGO", "start": "1:00"}])
    with pytest.raises(SavedError, match=r"corrections\.json: no contest"):
        s.final()
    s = saved(tmp_path, tournament(contest()), starts_of((contest(white="Zoe MARE"), 95)))
    with pytest.raises(SavedError, match=r"starts\.json: .*match again"):
        s.final()


def test_the_videos_to_match_are_in_the_order_they_were_broadcast(tmp_path):
    t = tournament()
    t.videos = [Video("LATE", 1, 1, stream_start=200), Video("EARLY", 1, 1, stream_start=100), Video("OTHER", 1, 2)]
    s = saved(tmp_path, t, corrections=[{"day": 1, "video": "finals12345"}])
    assert s.videos_to_match() == ({(1, 1): ["EARLY", "LATE"], (1, 2): ["OTHER"]}, {1: ["finals12345"]})


def test_the_review_state_is_kept_one_item_a_line(tmp_path):
    s = saved(tmp_path, tournament())
    assert s.review() == ReviewState()  # no file: nothing reviewed, shown on the site
    state = ReviewState(checked="2026-12-23T01:50", methods=["AI_CHECK"],
                        ok=[{"white": "Àda ROSSI", "blue": "Eva BIANCHI", "round": "1/32"}])
    s.save_review(state)
    assert s.review() == state
    assert '  {"white": "Àda ROSSI", "blue": "Eva BIANCHI", "round": "1/32"}' in state.text().splitlines()


def test_no_corrections_leave_no_file(tmp_path):
    s = saved(tmp_path, tournament(), corrections=[{"title": "Tidy"}])
    s.save_corrections([])
    assert s.corrections() == [] and not (tmp_path / "a2_2026" / "corrections.json").exists()


def test_lists_every_tournament_saved(tmp_path):
    saved(tmp_path, tournament())
    (tmp_path / "not_a_tournament").mkdir()
    assert [s.slug for s in all_in(tmp_path)] == ["a2_2026"]
