"""Recognising a known surname in text read on screen, despite the reader's errors.

We never need to read an unknown name: only to tell whether a line shows one we expect. A surname
is recognised by its longest word, as a whole word of the line: "TAL" is not in "ITALO". Long
words may differ by a letter or two ("ESEMPI0" is ESEMPIO), short ones must be read exactly.
"""
from __future__ import annotations

import re
import unicodedata

_CONFUSED = str.maketrans({"0": "O", "1": "I", "|": "I", "5": "S"})


def words(text: str) -> list[str]:
    """The words of a line, upper case, without accents; anything not a letter separates them."""
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().upper().translate(_CONFUSED)
    return re.findall(r"[A-Z]+", plain)


def surname(name: str) -> str:
    """The word that recognises an athlete: the longest word of the surname, which JudoManager
    writes in capitals ("Ugo Pio LUNGHISSIMO CORTO" → "LUNGHISSIMO")."""
    capitals = [w for w in name.split() if w.isupper() and len(w) > 1] or name.split()[-1:]
    return max((w for part in capitals for w in words(part)), key=len, default="")


def shows(line_words: list[str], word: str) -> bool:
    """Whether one of ``line_words`` is ``word``, allowing for the reader's errors."""
    allowed = 2 if len(word) >= 9 else 1 if len(word) >= 5 else 0
    return any(abs(len(w) - len(word)) <= allowed and _distance(w, word, allowed) <= allowed for w in line_words)


def _distance(a: str, b: str, limit: int) -> int:
    """Edit distance between a and b, or limit + 1 once it is known to be larger."""
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ca != cb)))
        if min(current) > limit:
            return limit + 1
        previous = current
    return previous[-1]
