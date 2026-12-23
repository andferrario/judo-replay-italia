import pytest

from judo_replay_italia.timing import starts
from judo_replay_italia.timing.match import HAJIME, NOT_SEEN, MatResult, Timed
from judo_replay_italia.tournament import Athlete, Contest, Tournament


def contest(white, blue, fight, offset):
    return Contest(day=1, mat=2, video_id="jm", time_utc=f"2026-12-12T08:{offset // 60:02d}:00+00:00", offset=offset,
                   age="Seniors", category="-73 kg", round="1/32", white=Athlete(white), blue=Athlete(blue),
                   winner=None, fight=fight)


def read(tmp_path):
    """A tournament of three contests, and what was read of the first two, as saved and loaded."""
    seen, unseen, other = contest("Ada ROSSI", "Eva BIANCHI", 1, 300), contest("Ida VERDI", "Uma NERI", 2, 900), \
        contest("Ola GIALLI", "Pia BLU", 3, 1200)
    result = MatResult(1, 2, [Timed(seen, HAJIME, "v2", 333.4, hajime=343.4, seen=(330.0, 600.0)),
                              Timed(unseen, NOT_SEEN)], [], {}, [])
    path = tmp_path / "starts.json"
    starts.write(path, [result], {(1, 2): ["v2"]}, {(1, 2): "SCAN_GUIDED_JM"}, "2026-12-23T01:50")
    return Tournament("t", "T", "", "", "", "", contests=[seen, unseen, other]), starts.load(path)


def test_the_starts_read_replace_the_sources(tmp_path):
    t, saved = read(tmp_path)
    starts.apply(t, saved)
    seen, unseen, other = t.contests
    assert (seen.video_id, seen.offset) == ("v2", 333)
    assert unseen.offset is None  # no link rather than the source's
    assert (other.video_id, other.offset) == ("jm", 1200)  # not looked for: untouched
    assert saved["mats"][0]["videos"] == ["v2"]
    assert (saved["matched"], saved["mats"][0]["method"]) == ("2026-12-23T01:50", "SCAN_GUIDED_JM")


def test_a_start_time_the_source_corrects_changes_nothing(tmp_path):
    t, saved = read(tmp_path)
    t.contests[0].time_utc = "2026-12-12T09:00:00+00:00"
    starts.apply(t, saved)
    assert t.contests[0].offset == 333


def test_a_contest_number_given_to_another_pair_stops(tmp_path):
    t, saved = read(tmp_path)
    t.contests[0].white = Athlete("Zoe MARE")
    with pytest.raises(starts.StartsError, match="run judoreplay match again"):
        starts.apply(t, saved)
