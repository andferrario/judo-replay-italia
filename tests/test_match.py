from judo_replay_italia.tournament import Athlete, Contest
from judo_replay_italia.verify.clock import clock
from judo_replay_italia.verify.match import (HAJIME, NO_CLOCK, NOT_SEEN, STARTED, STOPPED, UNUSUAL, match_mat)
from judo_replay_italia.verify.names import shows, surname, words
from judo_replay_italia.verify.ports import TextLine
from judo_replay_italia.verify.readings import Reading

STEP = 6.0


def test_a_surname_is_its_longest_capitalised_word():
    assert surname("Vittorio LE GRAZIE") == "GRAZIE"
    assert surname("Alex Faustin NTIPADEM NOUNI") == "NTIPADEM"
    assert surname("Nicolle D'ISANTO") == "ISANTO"
    assert surname("Mario Rossi") == "ROSSI"


def test_a_surname_is_recognised_as_a_whole_word_despite_reading_errors():
    assert shows(words("T.SASSI"), "SASSI")
    assert shows(words("SCARS0"), "SCARSO")
    assert shows(words("D. MANCIOPPl"), "MANCIOPPI")
    assert not shows(words("ALOISI"), "LOI")
    assert shows(words("LOI"), "LOI")
    assert not shows(words("LOT"), "LOI")  # a short name must be read exactly
    assert shows(words("Bàcci"), "BACCI")


def test_a_clock_is_a_line_that_is_a_clock():
    assert clock("4:00") == 240
    assert clock("ж 1:45") == 105
    assert clock("-2:21") == 141
    assert clock("Round of 32 1:45 pm") is None
    assert clock("12:30:45") is None


def athlete(name):
    return Athlete(name)


def contest(i, white, blue, category="-73 kg", walkover=False):
    return Contest(day=1, mat=1, video_id="v", time_utc=f"2026-12-12T08:{i:02d}:00+00:00", offset=None,
                   age="Seniors", category=category, round="1/32", white=athlete(white), blue=athlete(blue),
                   winner=None, walkover=walkover)


def board(white, blue, clk=None, *, background=None):
    """A frame with a scoreboard at the bottom (names left and right, clock between), and maybe a
    clock of another mat on a screen in the background."""
    lines = [TextLine(white, 0.10, 0.90, 0.15, 0.03), TextLine(blue, 0.60, 0.90, 0.15, 0.03),
             TextLine("SPONSOR", 0.40, 0.05, 0.2, 0.03)]
    if clk:
        lines.append(TextLine(clk, 0.45, 0.90, 0.05, 0.03))
    if background:
        lines.append(TextLine(background, 0.80, 0.40, 0.03, 0.02))
    return lines


def mm(seconds):
    return f"{seconds // 60}:{seconds % 60:02d}"


class Video:
    """Builds the readings of one video, a frame every STEP seconds."""

    def __init__(self):
        self.readings: list[Reading] = []
        self.at = 0.0

    def frame(self, lines=()):
        self.readings.append(Reading(self.at, tuple(lines)))
        self.at += STEP

    def nothing(self, frames):
        for _ in range(frames):
            self.frame()

    def fought(self, white, blue, *, waiting=3, running=6, length=240, start_at=None, background=None):
        """A contest: its board waits at full length, then its clock runs one second a second."""
        for _ in range(waiting):
            self.frame(board(white, blue, mm(length), background=background))
        clk = length if start_at is None else start_at
        for _ in range(running):
            clk -= int(STEP)
            self.frame(board(white, blue, mm(clk), background=background))


def surnames(i):
    return f"Anna WHITE{chr(65 + i)}{chr(65 + i)}", f"Bea BLUE{chr(65 + i)}{chr(65 + i)}"


def contests_and_video(n=6):
    contests = [contest(i, *surnames(i)) for i in range(n)]
    video = Video()
    video.nothing(5)
    for i in range(n):
        w, b = surnames(i)
        video.fought(w.split()[1], b.split()[1])
        video.nothing(2)
    return contests, video


def test_every_contest_is_timed_from_its_clock():
    contests, video = contests_and_video()
    result = match_mat(1, 1, contests, [("v", video.readings)])
    assert [t.how for t in result.timed] == [HAJIME] * 6
    first = result.timed[0]
    # Waiting at 4:00 at 30, 36, 42 s; 3:54 at 48 s: hajime at 42 s, the link 10 s before.
    assert (first.hajime, first.second) == (42.0, 32.0)
    assert result.strays == [] and result.no_scoreboard == []


def test_a_clock_on_a_background_screen_is_not_the_contests():
    contests = [contest(i, *surnames(i)) for i in range(6)]
    video = Video()
    for i in range(6):
        w, b = (s.split()[1] for s in surnames(i))
        video.fought(w, b, background="3:12")
    result = match_mat(1, 1, contests, [("v", video.readings)])
    assert [t.how for t in result.timed] == [HAJIME] * 6


def test_a_board_first_seen_late_opens_where_it_appears():
    contests, video = contests_and_video()
    w, b = (s.split()[1] for s in surnames(6))
    contests.append(contest(6, *surnames(6)))
    at = video.at
    video.fought(w, b, waiting=0, start_at=200)
    result = match_mat(1, 1, contests, [("v", video.readings)])
    late = result.timed[-1]
    assert (late.how, late.second) == (STARTED, at)


def test_a_board_shown_only_once_the_clock_runs_is_timed_by_its_clock():
    contests, video = contests_and_video()
    w, b = (s.split()[1] for s in surnames(6))
    contests.append(contest(6, *surnames(6)))
    at = video.at
    video.fought(w, b, waiting=0, start_at=240 - 4 + int(STEP))
    result = match_mat(1, 1, contests, [("v", video.readings)])
    late = result.timed[-1]
    assert (late.how, late.hajime, late.second) == (HAJIME, at - 4, at - 4 - 10)


def test_a_name_read_with_its_club_beyond_the_board_still_counts():
    contests, video = contests_and_video()
    w, b = (s.split()[1] for s in surnames(6))
    contests.append(contest(6, *surnames(6)))
    for _ in range(2):  # a big board in the middle: OCR joins the blue name with its club
        video.frame([TextLine(w, 0.10, 0.90, 0.15, 0.03), TextLine(mm(240), 0.45, 0.90, 0.05, 0.03),
                     TextLine(f"{b} 05VR1810-VALPOLICELLA", 0.60, 0.90, 0.38, 0.03)])
    waited = video.at - STEP
    video.at += 6
    video.fought(w, b, waiting=0, start_at=240 - 12 + int(STEP))
    late = match_mat(1, 1, contests, [("v", video.readings)]).timed[-1]
    assert (late.how, late.hajime) == (HAJIME, max(waited, video.at - 6 * STEP - 12))


def test_a_contest_never_seen_has_no_link():
    contests, video = contests_and_video()
    contests.insert(3, contest(2, "Carla NEVERSEEN", "Dora ABSENT"))
    contests[3].time_utc = "2026-12-12T08:02:30+00:00"
    result = match_mat(1, 1, contests, [("v", video.readings)])
    missing = [t for t in result.timed if t.how == NOT_SEEN]
    assert [t.contest.white.name for t in missing] == ["Carla NEVERSEEN"]
    assert missing[0].second is None


def test_a_contest_seen_out_of_order_is_left_out_and_reported():
    contests, video = contests_and_video()
    w, b = (s.split()[1] for s in surnames(1))
    video.fought(w, b)  # contest 1 seen again after the last one
    result = match_mat(1, 1, contests, [("v", video.readings)])
    assert [t.how for t in result.timed] == [HAJIME] * 6
    assert [s.contest.white.name for s in result.strays] == [surnames(1)[0]]


def test_the_winner_screen_after_each_passage_is_kept():
    contests, video = contests_and_video(6)
    w, b = (s.split()[1] for s in surnames(1))
    video.frame([TextLine(w, 0.1, 0.9, 0.15, 0.03), TextLine("WINNER", 0.3, 0.9, 0.1, 0.03)])
    video.fought(w, b)  # the contest resumed after a decision was overturned
    video.frame([TextLine(b, 0.1, 0.9, 0.15, 0.03), TextLine("WINNER", 0.3, 0.9, 0.1, 0.03)])
    result = match_mat(1, 1, contests, [("v", video.readings)])
    assert [(s.contest.white.name, s.winner) for s in result.strays] == [(surnames(1)[0], "blue")]
    assert result.timed[0].winner is None


def test_a_mats_videos_are_one_timeline():
    contests, first = contests_and_video(6)
    second = Video()
    more = [contest(10 + i, *surnames(10 + i)) for i in range(6)]
    for i in range(10, 16):
        w, b = (s.split()[1] for s in surnames(i))
        second.fought(w, b)
    result = match_mat(1, 1, contests + more, [("v1", first.readings), ("v2", second.readings)])
    assert [t.video for t in result.timed] == ["v1"] * 6 + ["v2"] * 6
    assert all(t.how == HAJIME for t in result.timed)


def test_clocks_that_never_run_or_were_never_read_go_to_review():
    contests, video = contests_and_video()
    contests += [contest(20, "Ada STILLCLOCK", "Eva WAITING"), contest(21, "Ida NOCLOCK", "Uma UNREAD"),
                 contest(22, "Ola TOOLONG", "Pia FIVEMIN")]
    for i in range(3):
        video.frame(board("STILLCLOCK", "WAITING", "4:00"))
    for i in range(3):
        video.frame(board("NOCLOCK", "UNREAD"))
    for i in range(3):
        video.frame(board("TOOLONG", "FIVEMIN", "5:00"))
    result = match_mat(1, 1, contests, [("v", video.readings)])
    assert [t.how for t in result.timed[-3:]] == [STOPPED, NO_CLOCK, UNUSUAL]


def test_a_video_without_a_scoreboard_is_named():
    contests = [contest(i, *surnames(i)) for i in range(6)]
    video = Video()
    video.nothing(20)
    result = match_mat(1, 1, contests, [("v", video.readings)])
    assert result.no_scoreboard == ["v"]
    assert all(t.how == NOT_SEEN for t in result.timed)


def test_walkovers_are_not_looked_for():
    contests, video = contests_and_video()
    contests.append(contest(30, "Rita NOSHOW", "Sara ABSENT", walkover=True))
    result = match_mat(1, 1, contests, [("v", video.readings)])
    assert len(result.timed) == 6


def test_a_clock_first_read_running_soon_after_its_board_appeared_still_times_the_contest():
    contests, video = contests_and_video()
    contests.append(contest(40, "Lia LATEREAD", "Mia CLOCKLESS"))
    at = video.at
    video.frame(board("LATEREAD", "CLOCKLESS"))  # the clock not read while waiting
    video.frame(board("LATEREAD", "CLOCKLESS", "3:58"))
    result = match_mat(1, 1, contests, [("v", video.readings)])
    last = result.timed[-1]
    assert (last.how, last.hajime) == (HAJIME, at + STEP - 2)


def test_each_age_group_has_its_own_length():
    contests, video = contests_and_video()
    masters = [contest(50 + i, f"Ugo MASTER{chr(65 + i)}{chr(65 + i)}", f"Ivo VETERAN{chr(65 + i)}{chr(65 + i)}")
               for i in range(3)]
    for c in masters:
        c.age = "Veterans M5"
        video.fought(c.white.name.split()[1], c.blue.name.split()[1], length=180)
    result = match_mat(1, 1, contests + masters, [("v", video.readings)])
    assert [t.how for t in result.timed] == [HAJIME] * 9


def test_a_contest_not_in_its_mats_videos_is_found_in_the_days_extra_video():
    from judo_replay_italia.verify.match import match_tournament

    contests, video = contests_and_video()
    finals = [contest(60 + i, f"Gea FINAL{chr(65 + i)}{chr(65 + i)}", f"Rea GOLD{chr(65 + i)}{chr(65 + i)}")
              for i in range(3)]
    apart = Video()
    for c in finals:
        apart.fought(c.white.name.split()[1], c.blue.name.split()[1])
    readings = {"v": video.readings, "finals": apart.readings}
    results = match_tournament(contests + finals, {(1, 1): ["v"]}, {1: ["finals"]}, readings.__getitem__)
    mat = results[0]
    assert [t.video for t in mat.timed] == ["v"] * 6 + ["finals"] * 3
    assert all(t.how == HAJIME for t in mat.timed)
