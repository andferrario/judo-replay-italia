"""What the video check needs from a text reader: the lines of text in a picture, with where they are."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class Unreadable(Exception):
    """A text reader failed on a picture, and no retry helped."""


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
