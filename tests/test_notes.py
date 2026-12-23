from judo_replay_italia.backoffice import notes
from judo_replay_italia.backoffice.review import with_notes


def test_a_note_replaces_the_earlier_one_on_its_contest_and_empty_deletes_it(tmp_path):
    path = tmp_path / "notes" / "t.json"
    one = {"white": "Ada ROSSI", "blue": "Eva BIANCHI", "round": "1/32", "text": "the clock starts at 4:10"}
    saved = notes.put(notes.put([], one), {"text": "mat 3 has a second camera"})
    notes.save(path, notes.put(saved, {**one, "text": "the clock starts at 4:12"}))
    assert [n["text"] for n in notes.load(path)] == ["mat 3 has a second camera", "the clock starts at 4:12"]
    notes.save(path, notes.put(notes.put(notes.load(path), {**one, "text": " "}), {"text": ""}))
    assert not path.exists() and notes.load(path) == []


def test_claude_reads_each_note_with_what_the_page_showed():
    told = notes.told("t", [{"white": "Ada ROSSI", "blue": "Eva BIANCHI", "round": "round 2", "text": "it starts",
                             "shown": {"mat": "day 1 mat 1", "link": "19:57", "how": "clock_still"}},
                            {"text": "whole tournament"}])
    assert told.splitlines() == ["t", "  tournament: whole tournament",
                                 "  Ada ROSSI – Eva BIANCHI (round 2) [mat day 1 mat 1, link 19:57, how clock_still]: it starts"]


def test_the_page_gets_each_contests_note_and_how_many_there_are():
    data = {"mats": [{"contests": [{"white": "Ada ROSSI", "blue": "Eva BIANCHI", "round": "1/32"},
                                   {"white": "Ida VERDI", "blue": "Uma NERI", "round": "1/32"}]}]}
    got = with_notes(data, [{"white": "Ada ROSSI", "blue": "Eva BIANCHI", "round": "1/32", "text": "late"},
                            {"text": "all fine"}])
    assert [r["note"] for r in got["mats"][0]["contests"]] == ["late", ""]
    assert (got["note"], got["notes"]) == ("all fine", 2)
