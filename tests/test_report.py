from judo_replay_italia.tournament import Video
from judo_replay_italia.verify.decide import decide
from judo_replay_italia.verify.report import Checked, report

from test_verify import sightings

VIDEO = Video("PjpfQn4-e3w", 1, 4)


def test_the_report_shows_corrections_what_to_check_and_every_contest():
    found = sightings([-43, -44, -57, -43, None])
    found[3] = found[3].__class__(found[3].target, None, None, board=1180)  # scoreboard seen, no clock
    checked = [Checked(1, 4, VIDEO.video_id, decide(VIDEO, found, missing_seconds=44), unread=2),
               Checked(1, 5, "ccccccccccc", failed="ConnectionError()")]
    text = report("Alpe Adria", checked, "2026-12-18 10:00")
    corrections = text.split("## Corrections")[1].split("## To check")[0]
    assert "**Shift -44 s from 0:04:50**" in corrections
    assert "**BRUNI vs NERO** (1/32) from 0:13:53" in corrections
    assert "https://youtu.be/PjpfQn4-e3w?t=" in corrections
    to_check = text.split("## To check by hand")[1].split("## Every contest")[0]
    assert "GIALLI vs BLU (1/32): scoreboard seen at [0:19:40]" in to_check
    assert "ROSA vs VIOLA (1/32): not found; JudoManager puts it at [0:25:00]" in to_check
    assert "2 pictures could not be read" in to_check and "video failed: ConnectionError()" in to_check
    assert text.count("\n| 0:") == 5  # one row per contest
