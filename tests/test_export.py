import json

from judo_replay_italia.cli import main
from judo_replay_italia.export import VERSION, index_data, tournament_data, venue
from judo_replay_italia.review_state import ReviewState
from judo_replay_italia.saved import SavedTournament

from test_tournament import contest, placed


def test_venue_drops_the_cut_address():
    assert venue("Pala Pellicone - Via della Stazione di Castel Fusa") == "Pala Pellicone"


def test_tournament_data_has_the_contract_fields():
    d = tournament_data(placed(contest()))
    assert d["version"] == VERSION
    assert set(d) == {"version", "slug", "title", "date_from", "date_to", "venue", "contests",
                      "athletes", "regions", "categories"}
    a = d["athletes"][0]
    assert set(a) == {"name", "club", "province", "region", "age", "category", "medal", "bouts"}
    assert set(a["bouts"][0]) == {"round", "opponent", "won", "walkover", "link"}
    assert set(d["categories"][0]) == {"age", "name", "athletes", "ranking", "draw"}
    assert "person_id" not in json.dumps(d)  # kept in the saved tournament, not in the contract


def test_index_counts_people_once_and_lists_newest_first():
    one = tournament_data(placed(contest()))
    two = one | {"slug": "later", "date_from": "2099-01-01"}
    idx = index_data([one, two])
    assert [t["slug"] for t in idx["tournaments"]] == ["later", one["slug"]]
    assert idx["totals"] == {"tournaments": 2, "contests": 2, "athletes": len(one["athletes"])}


def test_export_writes_the_files_with_corrections(tmp_path):
    t = placed(contest())
    saved = SavedTournament(tmp_path / "tournaments" / t.slug)
    saved.save(t)
    saved.save_corrections([{"white": "Maria ROSSI", "blue": "Lucia BIANCHI", "start": "4:29"}])
    assert main(["export", "--tournaments", str(tmp_path / "tournaments"), "-o", str(tmp_path / "data")]) == 0
    index = json.loads((tmp_path / "data" / "index.json").read_text())
    page = json.loads((tmp_path / "data" / "tournaments" / f"{t.slug}.json").read_text())
    assert index["tournaments"][0]["slug"] == t.slug
    assert page["athletes"][0]["bouts"][0]["link"].endswith("t=269")


def test_export_leaves_hidden_tournaments_out(tmp_path):
    shown, hidden = placed(contest()), placed(contest())
    hidden.slug = "hidden_one"
    for t in (shown, hidden):
        SavedTournament(tmp_path / "tournaments" / t.slug).save(t)
    SavedTournament(tmp_path / "tournaments" / "hidden_one").save_review(ReviewState(hidden=True))
    assert main(["export", "--tournaments", str(tmp_path / "tournaments"), "-o", str(tmp_path / "data")]) == 0
    index = json.loads((tmp_path / "data" / "index.json").read_text())
    assert [x["slug"] for x in index["tournaments"]] == [shown.slug]
    assert not (tmp_path / "data" / "tournaments" / "hidden_one.json").exists()


def test_a_correction_that_cannot_be_applied_is_told_and_nothing_is_written(tmp_path, capsys):
    t = placed(contest())
    saved = SavedTournament(tmp_path / "tournaments" / t.slug)
    saved.save(t)
    saved.save_corrections([{"white": "Zoe MARE", "blue": "Ivy LAGO", "start": "4:29"}])
    assert main(["export", "--tournaments", str(tmp_path / "tournaments"), "-o", str(tmp_path / "data")]) == 1
    assert "corrections.json: no contest" in capsys.readouterr().err
    assert not (tmp_path / "data").exists()
