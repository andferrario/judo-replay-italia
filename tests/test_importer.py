import copy

from judo_replay_italia.importer import import_tournament
from judo_replay_italia.review_state import ReviewState
from judo_replay_italia.saved import SavedTournament
from judo_replay_italia.tournament import Video
from judo_replay_italia.youtube import StreamInfo

from test_tournament import START, contest, tournament


class Site:
    """Another source: gives the tournament it was made with, whatever the link."""

    def __init__(self, t):
        self.t = t

    def fetch(self, link):
        return copy.deepcopy(self.t)


class YouTube:
    def __init__(self):
        self.asked = []

    def __call__(self, video_id):
        self.asked.append(video_id)
        if video_id == "PRIVATE":
            raise RuntimeError("private video")
        return StreamInfo(video_id, "Day 2 mat 3", START, 19789)


def listed():
    """A tournament as a source gives it: videos without stream times."""
    t = tournament(contest())
    t.videos = [Video("VID3", 2, 3)]
    return t


def run(t, folder, youtube, **kw):
    lines = []
    done = import_tournament(Site(t), "link", folder, youtube, say=lines.append, warn=lines.append, **kw)
    return done, lines


def test_a_first_import_places_the_contests_and_is_hidden(tmp_path):
    done, _ = run(listed(), tmp_path, YouTube())
    assert done.new and done.saved.review().hidden
    assert done.saved.imported() == done.tournament
    assert [(c.video_id, c.offset) for c in done.tournament.contests] == [("VID3", 131)]


def test_a_new_import_keeps_what_is_known_and_decided(tmp_path):
    youtube = YouTube()
    first, _ = run(listed(), tmp_path, youtube)
    first.saved.save_review(ReviewState(checked="2026-12-23T01:50"))
    first.saved.save_corrections([{"title": "Tidy"}, {"day": 2, "mat": 3, "video": "733f3stBarY"}])
    again, _ = run(listed(), tmp_path, youtube)
    assert not again.new and youtube.asked == ["VID3", "733f3stBarY"]  # only the mat's video added by hand
    assert again.saved.review().checked == "2026-12-23T01:50" and not again.saved.review().hidden
    assert again.saved.corrections()[0] == {"title": "Tidy"} and again.tournament.title == "A2"
    run(listed(), tmp_path, youtube, refresh_videos=True)
    assert sorted(youtube.asked[2:]) == ["733f3stBarY", "VID3"]


def test_a_video_that_cannot_be_read_does_not_stop_the_others(tmp_path):
    t = listed()
    t.videos.insert(0, Video("PRIVATE", 1, 1))
    done, lines = run(t, tmp_path, YouTube())
    assert "  day 1 mat 1: cannot read video PRIVATE (private video)" in lines
    assert done.tournament.contests[0].offset == 131
    assert SavedTournament(tmp_path / t.slug).exists()
