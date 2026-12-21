"""What the video check needs from the outside: pictures of a video, and the text in a picture."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class Unreadable(Exception):
    """A text reader failed on a picture, and no retry helped."""


class Refused(Exception):
    """YouTube refused to serve a video ("confirm you're not a bot", "too many requests"): reading
    stops at once rather than insisting."""


@dataclass(frozen=True)
class TextLine:
    text: str
    # Where on the picture, as fractions of its size, from the top left corner.
    left: float
    top: float
    width: float
    height: float


class TextReader(Protocol):
    def read(self, image: bytes) -> list[TextLine]:
        """The lines of text in an encoded image (PNG, JPEG); raises Unreadable if it cannot tell."""


class Pictures(Protocol):
    starts: list[float]  # the second of each picture of a whole reading: one per segment of the video

    def picture(self, second: float) -> bytes | None:
        """The picture at this second, PNG-encoded; None past the end of the video."""

    def beside(self, second: float) -> bytes | None:
        """A picture half a second from ``second``, just after ``picture(second)``, at no further
        download: for when the text reader crashes on that one. None if there is none."""
