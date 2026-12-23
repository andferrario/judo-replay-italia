"""JudoManager as a source of tournaments."""

from __future__ import annotations

from ..tournament import Tournament
from . import client, mapper


class JudoManager:
    def fetch(self, link: str) -> Tournament:
        return mapper.tournament(client.fetch(link), client.competition_page(link))
