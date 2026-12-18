"""The video check against a fake video: a timeline of which scoreboard is on screen each second."""
from judo_replay_italia.tournament import Athlete, Contest, Video
from judo_replay_italia.verify.clock import clocks, full_time, running
from judo_replay_italia.verify.decide import decide
from judo_replay_italia.verify.names import shows, surname_of
from judo_replay_italia.verify.ports import Reading
from judo_replay_italia.verify.search import Sighting, Target, find_starts


def contest(white, blue, rnd="1/32"):
    return Contest(1, 1, "VID", None, 0, "Seniors", "-63 kg", rnd, Athlete(white), Athlete(blue), "white")


class FakeVideo:
    """``boards`` maps (appears, goes) seconds to (names, hajime[, length]): the scoreboard shows the
    names and a clock (4:00 unless ``length`` says) that runs from hajime (None: no clock on screen). Thumbnails are
    every 10 s and show only what ``thumb`` lets through (blurred: small boards unreadable)."""

    def __init__(self, boards, duration=3600, thumb=lambda text: text):
        self.boards, self.duration, self.thumb = boards, duration, thumb
        self.frames_read = 0

    def _text(self, second):
        for (appears, goes), (names, hajime, *length) in self.boards.items():
            if appears <= second < goes:
                if hajime is None:
                    return names
                left = (length or [240])[0] - max(0, second - hajime)
                return f"{names} {left // 60}:{left % 60:02d}"
        return "MAT 1"

    def thumbnails(self):
        return [Reading(s, (self.thumb(self._text(s)),)) for s in range(0, self.duration, 10)]

    def frame(self, second):
        self.frames_read += 1
        return Reading(second, (self._text(second),))


A = contest("Martina PADALINO", "Chiara SCARSO")
B = contest("Cristina BARDUCA", "Rossana RAIMONDI")
C = contest("Federica FIORITI", "Chiara SCARSO", "1/16")
VIDEO = Video("VID", 1, 1)


def test_surname_is_the_upper_case_end_of_the_name():
    assert surname_of("Silvia Giuseppa DRAGO") == "DRAGO"
    assert surname_of("Alex Faustin NTIPADEM NOUNI") == "NTIPADEM NOUNI"


def test_names_recognised_despite_ocr_errors():
    assert shows(("M. PADALNO",), "PADALINO")
    assert shows(("SCARS0",), "SCARSO")
    assert shows(("D'ISANTO N.",), "D'ISANTO")
    assert not shows(("ROSA",), "ROSSI")
    assert not shows(("DIONISI",), "DI")


def test_start_is_where_the_clock_starts_running():
    video = FakeVideo({(133, 400): ("M. PADALINO C. SCARSO", 151), (457, 700): ("C. BARDUCA R. RAIMONDI", 470)})
    found = find_starts([Target(A, 150), Target(B, 470)], video)
    assert [s.start for s in found] == [151, 470]
    assert [0 <= s.board - appeared < 10 for s, appeared in zip(found, (133, 457))] == [True, True]
    assert video.frames_read < 40



def test_a_clock_started_soon_after_the_scoreboard_appears_is_timed():
    # Frames every 10 s from 246 first see the scoreboard at 256, its clock already running.
    video = FakeVideo({(250, 500): ("C. SCARSO V. GIORDANO", 253)}, thumb=lambda _: "")
    found = find_starts([Target(A, 246)], video)
    assert [(s.start, s.board) for s in found] == [(253, 250)]


def test_progress_names_each_contest_searched_for_then_timed():
    video = FakeVideo({(133, 400): ("M. PADALINO C. SCARSO", 151), (457, 700): ("C. BARDUCA R. RAIMONDI", 470)})
    heard = []
    find_starts([Target(A, 150), Target(B, 470)], video, lambda *step: heard.append(step))
    assert heard == [("searching", 1, 2), ("searching", 2, 2), ("timing", 1, 2), ("timing", 2, 2)]


def test_unreadable_thumbnails_fall_back_to_frames_around_the_expected_second():
    video = FakeVideo({(133, 400): ("PADALINO SCARSO", 140), (457, 700): ("BARDUCA RAIMONDI", 475)},
                      thumb=lambda _: "")
    found = find_starts([Target(A, 100), Target(B, 480)], video)
    assert [s.start for s in found] == [140, 475]


def test_same_athlete_twice_is_told_apart_by_the_other_name():
    video = FakeVideo({(100, 300): ("PADALINO SCARSO", 120), (300, 600): ("BARDUCA RAIMONDI", 320),
                       (900, 1100): ("FIORITI SCARSO", 920)})
    found = find_starts([Target(A, 120), Target(B, 320), Target(C, 920)], video)
    assert [s.start for s in found] == [120, 320, 920]


def test_a_contest_not_on_screen_is_not_found():
    video = FakeVideo({(100, 300): ("PADALINO SCARSO", 120)})
    found = find_starts([Target(A, 120), Target(B, 400)], video)
    assert [s.start for s in found] == [120, None]


def test_a_scoreboard_without_a_readable_clock_is_seen_but_not_placed():
    video = FakeVideo({(100, 300): ("PADALINO SCARSO", None)})
    [s] = find_starts([Target(A, 120)], video)
    assert (s.board, s.start) == (100, None)


def test_a_name_hidden_for_a_moment_does_not_cut_the_contest_short():
    video = FakeVideo({(100, 200): ("PADALINO SCARSO", 120), (200, 215): ("PADALINO IPPON", None),
                       (215, 400): ("PADALINO SCARSO", 120)})
    [s] = find_starts([Target(A, 120)], video)
    assert (s.board, s.start) == (100, 120)


def test_one_surname_is_enough_to_follow_a_small_scoreboard():
    video = FakeVideo({(100, 300): ("STEFANIZZI Lorenzo OLUKAS", 130)})
    [s] = find_starts([Target(contest("Lorenzo STEFANIZZI", "Lukas MORO"), 130)], video)
    assert (s.board, s.start) == (100, 130)


def test_a_clock_read_only_now_and_then_is_enough():
    class Flicker(FakeVideo):
        def frame(self, second):
            r = super().frame(second)
            return r if second % 3 == 0 else Reading(second, (r.lines[0].rsplit(" ", 1)[0],))

    video = Flicker({(100, 300): ("PADALINO SCARSO", 140)})
    [s] = find_starts([Target(A, 140)], video)
    assert (s.board, s.start) == (100, 140)


def test_an_athlete_fighting_again_soon_needs_both_names():
    d = contest("Angelica TAIT", "Laura DE MARTINO")
    e = contest("Angelica TAIT", "Sofia GUION")
    video = FakeVideo({(100, 300): ("A. TAIT L. DE MART", 130), (1000, 1200): ("A. TAIT S. GUION", 1030)})
    found = find_starts([Target(d, 130), Target(e, 1030)], video)
    assert [s.start for s in found] == [None, 1030]


def test_a_clock_of_unusual_length_is_not_trusted():
    """FIORITI is first seen with exactly 3:00 left: taken for a 3-minute contest, it would
    start two minutes late. Every other contest of the video lasts 4 minutes."""
    video = FakeVideo({(100, 300): ("PADALINO SCARSO", 120), (400, 600): ("BARDUCA RAIMONDI", 420),
                       (980, 1200): ("FIORITI SCARSO", 990, 180)})
    found = find_starts([Target(A, 120), Target(B, 420), Target(C, 920)], video)
    assert [(s.start, s.length) for s in found] == [(120, 240), (420, 240), (None, 180)]


def test_the_next_contests_clock_is_not_taken_for_this_one():
    """ANACARDI is first recognised on the winner screen, after his contest; the next clock to
    start is the next contest's."""
    d = contest("Matteo ANACARDI", "Matteo CHICCOLI")
    video = FakeVideo({(5437, 5470): ("ANACARDI Matteo WINNER", None), (5480, 5800): ("RAMAZZOTTO HAITAM", 5572)})
    [s] = find_starts([Target(d, 5437)], video)
    assert s.start is None


def test_a_contest_seen_only_under_way_is_not_placed():
    assert full_time(("PADALINO 2:37 SCARSO",)) is None


def test_a_contest_whose_start_the_broadcast_lost_opens_where_it_appears():
    # The video jumps from A's last minute into B, its clock already at 3:38 (hajime at 278).
    video = FakeVideo({(100, 300): ("M. PADALINO C. SCARSO", 130), (300, 340): ("C. BARDUCA R. RAIMONDI", 278)})
    found = find_starts([Target(A, 130), Target(B, 420)], video)
    assert (found[1].start, found[1].board, found[1].cut_in) == (None, 300, True)
    assert "BARDUCA" in found[1].evidence.lines[0]
    d = decide(VIDEO, found, missing_seconds=None)
    assert d.missing == [] and [(c["white"], c["start"]) for c in d.corrections] == [("Cristina BARDUCA", "0:05:00")]


def test_a_contest_first_seen_under_way_on_its_own_is_left_to_check():
    video = FakeVideo({(300, 340): ("C. BARDUCA R. RAIMONDI", 278)})
    [s] = find_starts([Target(B, 300)], video)
    assert (s.start, s.board, s.cut_in) == (None, 300, False)


def test_clocks_of_other_mats_are_not_taken_for_this_one():
    assert clocks(("Lm4:00 1:23", "08MO0401-CORASSORI")) == [240, 83]
    assert full_time(("PADALINO 4:00 SCARSO",)) == 240
    assert not running(("4:00", "1:23"), full=240, since=10)
    assert running(("3:52",), full=240, since=10)


def sightings(deltas):
    """Contests expected every 300 s, found ``delta`` seconds from there (None: not found)."""
    names = [("Anna ROSSI", "Lucia BIANCHI"), ("Carla VERDI", "Sara NERI"), ("Paola BRUNI", "Elena NERO"),
             ("Ida GIALLI", "Eva BLU"), ("Rita ROSA", "Lia VIOLA"), ("Ada GRIGI", "Noemi AZZURRI"), ("Gaia MORI", "Bianca FERRI")]
    targets = [Target(contest(*names[i]), 300 * (i + 1)) for i in range(len(deltas))]
    return [Sighting(t, None if d is None else t.expected + d, Reading(0, ("x",)))
            for t, d in zip(targets, deltas)]


def test_contests_where_expected_need_nothing():
    d = decide(VIDEO, sightings([0, 5, 14, -2]), missing_seconds=0)
    assert d.corrections == [] and d.confirmed == 4 and d.anomalies == []


def test_a_cut_becomes_one_shift_from_its_first_contest():
    d = decide(VIDEO, sightings([3, 0, -26, -24, -27, -25]), missing_seconds=26)
    assert [(c["from"], c["shift"]) for c in d.corrections] == [("0:14:50", -26)]
    assert d.confirmed == 2 and d.anomalies == []


def test_a_shift_follows_most_of_its_run_and_one_further_off_gets_its_own_start():
    d = decide(VIDEO, sightings([-44, -43, -57, -44, -42]), missing_seconds=44)
    shift, start = d.corrections
    assert shift["shift"] == -44 and "4 contests" in shift["why"]
    assert (start["white"], start["start"]) == ("Paola BRUNI", "0:13:53")


def test_two_cuts_add_up():
    d = decide(VIDEO, sightings([-20, -21, -60, -61]), missing_seconds=61)
    assert [c["shift"] for c in d.corrections] == [-21, -40]


def test_a_contest_off_on_its_own_gets_its_own_start():
    d = decide(VIDEO, sightings([0, -400, 1, 0]), missing_seconds=0)
    assert [(c["white"], c["start"]) for c in d.corrections] == [("Carla VERDI", "0:03:10")]


def test_shifts_that_do_not_match_the_missing_seconds_are_an_anomaly():
    d = decide(VIDEO, sightings([-26, -25, None]), missing_seconds=90)
    assert len(d.anomalies) == 1 and len(d.missing) == 1


def test_applied_corrections_open_every_contest_just_before_its_clock(tmp_path):
    import json
    from types import SimpleNamespace

    from judo_replay_italia.corrections import apply
    from judo_replay_italia.tournament import LEAD_SECONDS

    video = Video("PjpfQn4-e3w", 1, 1)
    found = sightings([0, -7, -6, -29, -57, -30, -29])  # two cuts, contests off on their own
    for s in found:
        s.target.contest.video_id = video.video_id
        s.target.contest.offset = s.target.expected - LEAD_SECONDS  # JudoManager's link
    (tmp_path / "t.auto.json").write_text(json.dumps(decide(video, found, missing_seconds=29).corrections))
    apply(SimpleNamespace(title="", contests=[s.target.contest for s in found]), tmp_path / "t.json")
    for s in found:
        assert -2 <= s.target.contest.offset - (s.start - LEAD_SECONDS) <= 15
    assert found[4].target.contest.offset == found[4].start - LEAD_SECONDS
