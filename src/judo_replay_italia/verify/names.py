"""Recognising two known athletes in text read from the video, despite OCR errors."""
from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher


# How alike a word read and a surname must be: "PADALNO" is PADALINO (0.93), "ROSSI" is not ROSA (0.67).
MIN_SIMILARITY = 0.8
# Shorter surname words ("DI", "LI") are only trusted when read exactly.
MIN_FUZZY_LENGTH = 4


def surname_of(name: str) -> str:
    """The upper-case words at the end of a name: 'Silvia Giuseppa DRAGO' → 'DRAGO'."""
    words = name.split()
    tail: list[str] = []
    for w in reversed(words):
        if w != w.upper() or not any(ch.isalpha() for ch in w):
            break
        tail.insert(0, w)
    return " ".join(tail) or (words[-1] if words else "")


def shows(lines: tuple[str, ...], surname: str) -> bool:
    """Whether any word read is (nearly) one of the surname's words."""
    wanted = _words(surname)
    long = [w for w in wanted if len(w) >= MIN_FUZZY_LENGTH]
    read = {w for line in lines for w in _words(line)}
    if long:
        return any(_alike(w, r) for w in long for r in read)
    return any(w in read for w in wanted)



def _alike(wanted: str, read: str) -> bool:
    if wanted == read:
        return True
    if abs(len(wanted) - len(read)) > 2:
        return False
    return SequenceMatcher(None, wanted, read).ratio() >= MIN_SIMILARITY


_DIGITS_AS_LETTERS = str.maketrans("01", "OI")


def _words(text: str) -> list[str]:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Z]+", " ", plain.upper().translate(_DIGITS_AS_LETTERS)).split()
