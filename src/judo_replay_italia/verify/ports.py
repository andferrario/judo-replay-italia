"""What the check needs from the outside world: pictures of a video, and text read from them."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Reading:
    """The text read from one picture of the video, at ``second`` into it."""

    second: float
    lines: tuple[str, ...]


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
        """The lines of text in an encoded image (PNG, JPEG)."""


class Viewer(Protocol):
    duration: int  # seconds

    def thumbnails(self) -> list[Reading]:
        """A rough reading of the whole video: one small picture every few seconds."""

    def frame(self, second: int) -> Reading:
        """A sharp reading of the video at this second."""
