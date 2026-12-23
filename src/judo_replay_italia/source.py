"""Where tournaments come from: what the program asks of any site that publishes results."""

from __future__ import annotations

from typing import Protocol

from .tournament import Tournament


class SourceError(RuntimeError):
    """The source cannot give the tournament asked for."""


class TournamentSource(Protocol):
    def fetch(self, link: str) -> Tournament:
        """The tournament at ``link``, as the site has it now; ``SourceError`` when it cannot be had.

        Rounds and age groups are named as in docs/contract.md, whatever the site calls them, and a
        contest's fight number is unique in its category. Videos have their day and mat, contests the
        video the site links; neither has stream times or a point in the video, which are worked out later.
        """
