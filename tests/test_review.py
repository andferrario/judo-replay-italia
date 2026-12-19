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
                              "start": "1:02:05", "why": "review"}]
    assert decide(two, {"white": "Ada ROSSI", "blue": "Eva BIANCHI", "round": "1/32", "verdict": ""}) == entries
    rows = page_data("T", starts_data(), two, {})["mats"][0]["contests"]
    assert (rows[0]["decision"], rows[0]["start"]) == ("start", 3725)


def test_a_passage_left_out_says_where_the_contest_was_seen_and_who_won_each_time():
    data = starts_data()
    rows = data["mats"][0]["contests"]
    rows[0].update(seen=[90, 400], winner="blue")
    rows[2].update(seen=[690, 900])
    data["mats"][0]["strays"] = [
        {"white": "Ada ROSSI", "blue": "Eva BIANCHI", "round": "1/32", "video": "v", "first": 500, "last": 600,
         "winner": "white"},
        {"white": "Ida VERDI", "blue": "Uma NERI", "round": "1/32", "video": "v", "first": 450, "last": 480,
         "winner": None}]
    mat = page_data("T", data, [], {})["mats"][0]
    kept, between = mat["strays"]
    assert kept["i"] == 0 and kept["winner"] == "Ada ROSSI" and "between" not in kept
    assert mat["contests"][0]["doubt"] and mat["contests"][0]["seen_winner"] == "Eva BIANCHI"
    assert mat["contests"][0]["others"] == [{"video": "v", "first": 500, "last": 600, "winner": "Ada ROSSI"}]
    assert [n["white"] for n in between["between"]] == ["Ada ROSSI", "Ola GIALLI"]
