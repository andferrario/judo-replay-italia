from judo_replay_italia.tournament import Athlete, Contest, Tournament
from judo_replay_italia.verify import starts
from judo_replay_italia.verify.match import HAJIME, NOT_SEEN, MatResult, Timed


def contest(white, blue, offset):
    return Contest(day=1, mat=2, video_id="jm", time_utc=f"2026-12-12T08:{offset // 60:02d}:00+00:00", offset=offset,
                   age="Seniors", category="-73 kg", round="1/32", white=Athlete(white), blue=Athlete(blue),
                   winner=None)


def test_the_starts_read_replace_judomanagers(tmp_path):
    seen, unseen, other = contest("Ada ROSSI", "Eva BIANCHI", 300), contest("Ida VERDI", "Uma NERI", 900), \
        contest("Ola GIALLI", "Pia BLU", 1200)
    t = Tournament("t", "T", "", "", "", "", contests=[seen, unseen, other])
    result = MatResult(1, 2, [Timed(seen, HAJIME, "v2", 333.4, hajime=343.4, seen=(330.0, 600.0)),
                              Timed(unseen, NOT_SEEN)], [], {}, [])
    path = tmp_path / "starts.json"
    starts.write(path, [result], {(1, 2): ["v2"]}, {(1, 2): "SCAN_GUIDED_JM"}, "2026-12-23T01:50")
    starts.apply(t, path)
    assert (seen.video_id, seen.offset) == ("v2", 333)
    assert unseen.offset is None  # no link rather than JudoManager's
    assert (other.video_id, other.offset) == ("jm", 1200)  # not looked for: untouched
    saved = starts.load(path)
    assert saved["mats"][0]["videos"] == ["v2"]
    assert (saved["matched"], saved["mats"][0]["method"]) == ("2026-12-23T01:50", "SCAN_GUIDED_JM")
