from judo_replay_italia.timing import plans
from judo_replay_italia.timing.match import match_mat
from judo_replay_italia.timing.ports import TextLine
from judo_replay_italia.timing.readings import Reading
from judo_replay_italia.tournament import Athlete, Contest

STEP = 6.0
LENGTH = 6000.0
NAMES = [("ROSSI", "BIANCHI"), ("VERDI", "NERI"), ("GIALLI", "BRUNI"), ("FERRARI", "ESPOSITO"),
         ("COLOMBO", "RICCI"), ("MARINO", "GRECO")]


def contest(i, white, blue, offset):
    return Contest(day=1, mat=1, video_id="v", time_utc=f"2026-12-12T08:{i:02d}:00+00:00", offset=offset,
                   age="Seniors", category="-73 kg", round="1/32", white=Athlete(f"Mario {white}"),
                   blue=Athlete(f"Luca {blue}"), winner=None, walkover=False)


def board(white, blue, clk):
    return (TextLine(white, 0.10, 0.90, 0.15, 0.03), TextLine(blue, 0.60, 0.90, 0.15, 0.03),
            TextLine(clk, 0.45, 0.90, 0.05, 0.03))


def video(fights, shows=()):
    """A video's pictures, one every STEP seconds: for each fight (names, board shown from, hajime,
    end), the board with its clock at 4:00 until hajime and running after; ``shows`` are boards
    shown with their clock still, before the contest (names, from, to)."""
    frames = {}
    for i in range(int(LENGTH / STEP)):
        s = i * STEP
        lines = ()
        for (white, blue), first, hajime, last in fights:
            if first <= s <= last:
                gone = max(0, int(s - hajime))
                lines = board(white, blue, f"{(240 - gone) // 60}:{(240 - gone) % 60:02d}")
        for (white, blue), first, last in shows:
            if first <= s <= last:
                lines = board(white, blue, "4:00")
        frames[s] = Reading(s, lines)
    return frames


class Looker:
    def __init__(self, frames):
        self.frames, self.asked = frames, set()

    def __call__(self, video_id, seconds):
        self.asked.update(seconds)
        return [self.frames[s] for s in seconds]

    def read(self):
        return [self.frames[s] for s in sorted(self.asked)]


def starts(contests, readings):
    return [t.second for t in match_mat(1, 1, contests, [("v", readings)]).timed]


def fights_every(gap_at=None, gap=0.0):
    """Six fights 900 s apart; from ``gap_at`` on, ``gap`` seconds earlier in the video than
    JudoManager says (the broadcast was cut there). With JudoManager's offsets."""
    fights, offsets = [], []
    for i, names in enumerate(NAMES):
        jm = 300.0 + 900.0 * i
        at = jm - (gap if gap_at is not None and jm >= gap_at else 0.0)
        fights.append((names, at - 20, at, at + 400))
        offsets.append(int(jm))
    return fights, [contest(i, w, b, o) for i, ((w, b), o) in enumerate(zip(NAMES, offsets))]


def test_guided_finds_every_start_a_whole_reading_finds_reading_a_part():
    fights, contests = fights_every()
    frames = video(fights)
    look = Looker(frames)
    plans.guided(contests, [plans.MatVideo("v", sorted(frames))], look)
    assert starts(contests, look.read()) == starts(contests, list(frames.values()))
    assert len(look.asked) < len(frames) / 4


def test_guided_carries_a_gap_in_the_broadcast_on_to_the_contests_after_it():
    fights, contests = fights_every(gap_at=2000, gap=420)
    frames = video(fights)
    look = Looker(frames)
    plans.guided(contests, [plans.MatVideo("v", sorted(frames))], look)
    whole = starts(contests, list(frames.values()))
    assert starts(contests, look.read()) == whole
    assert all(s is not None for s in whole)


def test_guided_passes_a_board_shown_before_the_contest_and_finds_where_its_clock_runs():
    fights, contests = fights_every()
    names, first, hajime, last = fights[2]
    frames = video(fights, shows=[(names, hajime - 260, hajime - 220)])  # shown, then the contest before ends
    look = Looker(frames)
    plans.guided(contests, [plans.MatVideo("v", sorted(frames))], look)
    assert starts(contests, look.read()) == starts(contests, list(frames.values()))


def test_wide_fine_reads_one_picture_in_five_and_densely_where_contests_start():
    fights, contests = fights_every(gap_at=2000, gap=420)
    for c in contests:
        c.offset = None  # JudoManager's times are no help here
    frames = video(fights)
    look = Looker(frames)
    plans.wide_fine(contests, [plans.MatVideo("v", sorted(frames))], look)
    assert starts(contests, look.read()) == starts(contests, list(frames.values()))
    assert len(look.asked) < len(frames) / 2
