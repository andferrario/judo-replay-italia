"""What the review of a tournament has come to: which links were found right, which cases are dealt with,
whether the tournament was checked and whether the site shows it. Nothing here changes a link: the
corrections do (``corrections``).

* ``hidden``: the tournament is left out of the site (a new import, until the user shows it).
* ``checked``: when the user marked the tournament checked, ``"2026-12-23T01:50"``.
* ``methods``: method labels no reading recorded, such as ``"AI_CHECK"``.
* ``info``: what the review page tells in grey about a mat, ``{"day": 1, "mat": 2, "info": "..."}``.
* ``ok``: contests whose link was checked and is right, ``{"white": ..., "blue": ..., "round": ...}``.
* ``closed``: passages left out and dealt with, ``{"day": 1, "mat": 2, "video": "<id>", "first": 1234}``.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field


@dataclass
class ReviewState:
    hidden: bool = False
    checked: str | None = None
    methods: list[str] = field(default_factory=list)
    info: list[dict] = field(default_factory=list)
    ok: list[dict] = field(default_factory=list)
    closed: list[dict] = field(default_factory=list)

    def text(self) -> str:
        """The file as the repository keeps it: one item of a list a line, so a click is a one-line diff."""
        return "{\n" + ",\n".join(f" {json.dumps(k)}: {_value(v)}" for k, v in asdict(self).items()) + "\n}\n"


def _value(v) -> str:
    if not isinstance(v, list) or not v:
        return json.dumps(v, ensure_ascii=False)
    return "[\n" + ",\n".join("  " + json.dumps(x, ensure_ascii=False) for x in v) + "\n ]"
