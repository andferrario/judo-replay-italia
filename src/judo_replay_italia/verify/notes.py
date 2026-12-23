"""Notes the user writes in the review page for Claude to read: reading errors to collect, cases
worth explaining (design/timing-methods.md, section 7, "Notes").

One file per tournament, ``<notes>/<slug>.json``, kept on this computer only. A note is about a
contest (its two athletes and round) or, without them, the whole tournament. Each keeps what the
page showed when it was written (``shown``): the data may change after a new ``match``.
"""
from __future__ import annotations

import json
from pathlib import Path


def load(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def save(path: Path, notes: list[dict]) -> None:
    if not notes:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(notes, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def key(note: dict) -> tuple[str, str, str]:
    """The contest a note is about; three empty strings for the tournament."""
    return note.get("white", ""), note.get("blue", ""), note.get("round", "")


def put(notes: list[dict], note: dict) -> list[dict]:
    """``notes`` with ``note`` in place of any earlier one about the same contest; an empty text
    deletes it."""
    kept = [n for n in notes if key(n) != key(note)]
    return kept + [note] if note.get("text", "").strip() else kept


def told(slug: str, notes: list[dict]) -> str:
    """The notes of a tournament as Claude reads them: what the user wrote, with what was shown."""
    lines = [slug]
    for n in sorted(notes, key=lambda n: (bool(n.get("white")), n.get("written", ""))):
        if not n.get("white"):
            lines.append(f"  tournament: {n['text']}")
            continue
        shown = n.get("shown") or {}
        where = ", ".join(f"{k} {shown[k]}" for k in ("mat", "link", "video", "how", "category") if shown.get(k))
        lines.append(f"  {n['white']} – {n['blue']} ({n.get('round', '')})" + (f" [{where}]" if where else "")
                     + f": {n['text']}")
    return "\n".join(lines)
