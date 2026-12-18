from judo_replay_italia.verify.ports import Reading
from judo_replay_italia.verify.remembered import RememberingViewer


class CountingViewer:
    duration = 100

    def __init__(self):
        self.asked = []

    def thumbnails(self):
        self.asked.append("thumbnails")
        return [Reading(0.0, ("31ST ALPE ADRIA",)), Reading(10.2, ("ROSSI", "4:00"))]

    def frame(self, second):
        self.asked.append(second)
        return Reading(second, (f"{second}", "POTOČNIK"))


def test_a_new_run_asks_only_for_what_was_not_read(tmp_path):
    first = CountingViewer()
    seen = RememberingViewer(first, tmp_path)
    thumbs, frame = seen.thumbnails(), seen.frame(42)
    assert seen.frame(42) == frame and first.asked == ["thumbnails", 42]

    again = CountingViewer()
    resumed = RememberingViewer(again, tmp_path)
    assert resumed.thumbnails() == thumbs and resumed.frame(42) == frame
    assert resumed.frame(43).lines == ("43", "POTOČNIK")
    assert again.asked == [43]


def test_a_line_cut_short_by_a_stop_is_read_again(tmp_path):
    RememberingViewer(CountingViewer(), tmp_path).frame(7)
    with (tmp_path / "frames.jsonl").open("a") as f:
        f.write('{"second": 8, "li')
    again = CountingViewer()
    resumed = RememberingViewer(again, tmp_path)
    resumed.frame(7), resumed.frame(8)
    assert again.asked == [8]

    third = CountingViewer()
    RememberingViewer(third, tmp_path).frame(8)
    assert third.asked == []


class FailingOnce(CountingViewer):
    def frame(self, second):
        if not self.asked:
            self.asked.append(second)
            return Reading(second, (), lost=True)
        return super().frame(second)


def test_a_picture_the_reader_failed_on_is_read_again_next_time(tmp_path):
    viewer = FailingOnce()
    seen = RememberingViewer(viewer, tmp_path)
    assert seen.frame(5).lost
    assert seen.frame(5).lines == ("5", "POTOČNIK")
    assert viewer.asked == [5, 5]
