from judo_replay_italia.verify.review import decide, page_data


def starts_data():
    def c(white, blue, how, video, start):
        return {"white": white, "blue": blue, "round": "1/32", "time": None, "category": "-73 kg Seniors",
                "how": how, "video": video, "start": start}

    return {"mats": [{"day": 1, "mat": 2, "videos": ["v"], "strays": [], "contests": [
        c("Ada ROSSI", "Eva BIANCHI", "hajime", "v", 100),
        c("Ida VERDI", "Uma NERI", "not_seen", None, None),
        c("Ola GIALLI", "Pia BLU", "started", "v", 700),
    ]}]}


def test_the_page_flags_doubts_and_points_an_unseen_contest_to_its_neighbours():
    data = page_data("T", starts_data(), [], {(1, 2): ["v"]})
    rows = data["mats"][0]["contests"]
    assert [r["doubt"] for r in rows] == [False, True, True]
    assert rows[1]["previous"]["start"] == 100 and rows[1]["next"]["start"] == 700
    assert data["video"] == "v"


def test_a_decision_replaces_the_earlier_review_of_the_same_contest():
    entries = [{"title": "Tidy"}, {"white": "Ada ROSSI", "blue": "Eva BIANCHI", "winner": "Ada ROSSI"}]
    one = decide(entries, {"white": "Ada ROSSI", "blue": "Eva BIANCHI", "round": "1/32", "verdict": "ok"})
    two = decide(one, {"white": "Ada ROSSI", "blue": "Eva BIANCHI", "round": "1/32", "verdict": "start",
                       "video": "v", "second": 3725.6})
    assert two == entries + [{"white": "Ada ROSSI", "blue": "Eva BIANCHI", "round": "1/32", "video": "v",
                              "start": "1:01:55", "why": "review"}]
    assert decide(two, {"white": "Ada ROSSI", "blue": "Eva BIANCHI", "round": "1/32", "verdict": ""}) == entries
    rows = page_data("T", starts_data(), two, {})["mats"][0]["contests"]
    assert (rows[0]["decision"], rows[0]["start"]) == ("start", 3715)
