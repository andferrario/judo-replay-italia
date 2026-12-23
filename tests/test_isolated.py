import os

import pytest

from judo_replay_italia.timing.isolated import IsolatedReader
from judo_replay_italia.timing.ports import TextLine, Unreadable


class EchoReader:
    """Reads an image's bytes as its only line; aborts the process on any image starting with
    b"crash", fails on b"fail"."""

    def read(self, image: bytes) -> list[TextLine]:
        if image.startswith(b"crash"):
            os.abort()
        if image == b"fail":
            raise ValueError("unreadable")
        return [TextLine(image.decode(), 0, 0, 1, 1)]


def texts(lines):
    return [line.text for line in lines]


@pytest.fixture
def reader():
    r = IsolatedReader(EchoReader, retouch=lambda image: image.replace(b"crash", b"fixed"))
    yield r
    r.close()


def test_reads_through_the_worker(reader):
    assert texts(reader.read(b"4:00")) == ["4:00"]


def test_a_crash_is_retried_on_the_retouched_picture(reader):
    assert texts(reader.read(b"crash 3:59")) == ["fixed 3:59"]
    assert (reader.retouched, reader.unread) == (1, 0)


def test_a_picture_that_always_crashes_is_unread_and_the_next_is_read():
    r = IsolatedReader(EchoReader, retouch=lambda image: image)
    try:
        with pytest.raises(Unreadable):
            r.read(b"crash")
        assert texts(r.read(b"3:58")) == ["3:58"]
        assert (r.retouched, r.unread) == (0, 1)
    finally:
        r.close()


def test_an_ordinary_error_reaches_the_caller(reader):
    with pytest.raises(ValueError):
        reader.read(b"fail")
    assert texts(reader.read(b"3:57")) == ["3:57"]


class BrokenReader:
    def __init__(self):
        raise ImportError("no Vision here")


def test_a_reader_that_cannot_start_stops_the_run():
    r = IsolatedReader(BrokenReader)
    with pytest.raises(RuntimeError):
        r.read(b"4:00")
