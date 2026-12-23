"""The review page: every tournament, and for each every contest with the link the site will have
and where it comes from, a player that stays open, and buttons to say a link is right, wrong, or
where it should open. Served on this computer only.

The links are the site's own (``SavedTournament.final``, as ``export`` uses it). What a reading found
(how a start was found, passages left out) is shown where a reading was made. ``check``'s findings come
first. What the user decides goes to the tournament's hand corrections when it changes a link, as entries
marked ``"why": "review"``, and to its review state when it does not.

Each tournament shows its method labels and a state: checked, or to check with its open cases, the
ones the user has to decide; and whether the site shows it (docs/video-timing.md, "The review page").
"""
from __future__ import annotations

import json
from dataclasses import replace
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .. import checks
from ..review_state import ReviewState
from ..saved import JM, SHIFTED, Link, SavedTournament, all_in
from ..timing import starts
from ..timing.match import HAJIME, NOT_SEEN
from ..tournament import Contest, ContestId, Tournament
from . import notes

PAGE = Path(__file__).with_name("review.html")
REVIEW = "review"  # the "why" of the entries this page writes
JUDOMANAGER = "JUDOMANAGER"  # the method label of links taken from JudoManager's times


def page_data(t: Tournament, linked: dict[ContestId, Link], starts_data: dict | None, entries: list[dict],
              review: ReviewState, findings: list[checks.Finding]) -> dict:
    """What the page shows of a tournament, from what the site shows of it: per mat, its contests in order
    with their links and sources (doubtful ones flagged when a reading found them doubtful), the passages
    a reading left out, ``check``'s findings, and how many cases are still open; the tournament's method
    labels and its state."""
    decided = _decisions(entries, review)
    read = starts.by_contest(starts_data) if starts_data else {}
    strays = {(m["day"], m["mat"]): m["strays"] for m in _mats(starts_data)}
    by_mat: dict[tuple[int, int], list[Contest]] = {}
    for c in sorted((c for c in t.contests if not c.walkover), key=lambda c: (c.day, c.mat, c.time_utc or "")):
        by_mat.setdefault((c.day, c.mat), []).append(c)
    for slot, s in strays.items():
        if s and slot not in by_mat:
            by_mat[slot] = []
    mats = []
    for (day, mat), contests in sorted(by_mat.items()):
        rows = [_row(c, read.get(c.id), linked[c.id], decided.get(_key_of(c), "")) for c in contests]
        for i, row in enumerate(rows):
            if row["how"] == NOT_SEEN:
                row["previous"] = next((r for r in reversed(rows[:i]) if r["start"] is not None), None)
                row["next"] = next((r for r in rows[i + 1:] if r["start"] is not None), None)
                for near in ("previous", "next"):
                    if row[near]:
                        row[near] = {k: row[near][k] for k in ("white", "blue", "video", "start")}
        left_out = [_stray(s, rows) for s in strays.get((day, mat), [])]
        for s in left_out:
            s["closed"] = {"day": day, "mat": mat, "video": s["video"], "first": s["first"]} in review.closed
        said = [told(f) for f in findings if (f.day, f.mat) == (day, mat)] \
            + [i["info"] for i in review.info if (i["day"], i["mat"]) == (day, mat)]
        m = {"day": day, "mat": mat, "contests": rows, "strays": left_out, "findings": said}
        m["open"] = _open(m)
        mats.append(m)
    first_video = next((r["video"] for m in mats for r in m["contests"] if r["video"]), "")
    return {"title": t.title, "slug": t.slug, "mats": mats, "video": first_video,
            "judomanager": t.source,
            "labels": labels(t, linked, starts_data, review), **state(starts_data, review),
            "open": sum(m["open"] for m in mats)}


def _open(m: dict) -> int:
    """A mat's cases still to decide: doubtful contests, and passages left out that name no contest
    of the mat (the others close with their contest). ``check``'s findings are information, not cases."""
    return (sum(r["doubt"] and not r.get("decision") for r in m["contests"])
            + sum(s["i"] is None and not s["closed"] for s in m["strays"]))


def told(f: checks.Finding) -> str:
    """A finding of ``check`` as the page tells it: what it means for the links, in Italian."""
    n = f.seconds
    return {
        checks.Kind.GAP: f"Il video perde {n} s di diretta: i link presi dagli orari di JudoManager dopo quel punto "
                         f"possono essere in ritardo di circa {n} s. Quelli letti dal video non ne risentono.",
        checks.Kind.OUTSIDE: (f"{n} incontri hanno" if n > 1 else "Un incontro ha")
                             + " l'orario di JudoManager fuori dal video: da quell'orario non avrebbe"
                             + ("ro" if n > 1 else "") + " un link.",
        checks.Kind.UNRELIABLE: f"{n} incontri iniziano a meno di {checks.MIN_GAP} s dal precedente: "
                                "gli orari di JudoManager di questo tatami non sono affidabili.",
        checks.Kind.NO_VIDEO: "Il tatami ha incontri ma nessun video: nessun link.",
        checks.Kind.NO_START: "Il video non ha l'orario d'inizio: i suoi incontri non si possono collocare.",
    }[f.kind]


def labels(t: Tournament, linked: dict[ContestId, Link], starts_data: dict | None, review: ReviewState) -> list[str]:
    """How the tournament's links were found: JudoManager's times when some link comes from them,
    the method each mat was read with, and those its review state adds."""
    out = [JUDOMANAGER] if any(linked[c.id].source in (JM, SHIFTED) for c in t.contests if not c.walkover) else []
    for method in [m.get("method") for m in _mats(starts_data)] + review.methods:
        if method and method not in out:
            out.append(method)
    return out


def state(starts_data: dict | None, review: ReviewState) -> dict:
    """``checked``: when the user marked the tournament checked, unless ``match`` wrote its starts
    again since; then ``read_again`` says when. ``hidden``: left out of the site."""
    matched = (starts_data or {}).get("matched")
    again = bool(review.checked and matched and matched > review.checked)
    return {"checked": None if again else review.checked, "read_again": matched if again else None,
            "hidden": review.hidden}


def _mats(starts_data: dict | None) -> list[dict]:
    return starts_data["mats"] if starts_data else []


def _decisions(entries: list[dict], review: ReviewState) -> dict[tuple, str]:
    """What the user decided on each contest from this page: "ok", "wrong" or "start"."""
    return {_key(e): "wrong" if e.get("wrong") else "start" for e in entries if _from_review(e)} \
        | {_key(e): "ok" for e in review.ok}


def _row(c: Contest, e: dict | None, link: Link, decision: str) -> dict:
    row = {"white": c.white.name, "blue": c.blue.name, "round": c.round, "time": c.time_utc,
           "category": f"{c.category} {c.age}".strip(), "video": link.video or None, "start": link.second,
           "source": link.source,
           "how": e["how"] if e else None, "doubt": bool(e) and e["how"] != HAJIME}
    row["seen"], row["seen_video"] = (e.get("seen"), e["video"]) if e else (None, None)
    row["seen_winner"] = _side(e, e.get("winner")) if e else None
    if decision:
        row["decision"] = decision
    return row


def with_notes(data: dict, written: list[dict]) -> dict:
    """``page_data`` with the user's notes: on each contest (``note``), on the tournament, and how many."""
    by_key = {notes.key(n): n["text"] for n in written}
    for m in data["mats"]:
        for row in m["contests"]:
            row["note"] = by_key.get((row["white"], row["blue"], row["round"]), "")
    return {**data, "note": by_key.get(("", "", ""), ""), "notes": len(written)}


def summary(t: Tournament, data: dict) -> dict:
    """A tournament in the list of the page, from its ``page_data``: its labels, state and notes."""
    return {"slug": t.slug, "title": data["title"], "date": t.date_from, "labels": data["labels"],
            "checked": data["checked"], "read_again": data["read_again"], "hidden": data["hidden"], "open": data["open"],
            "notes": data.get("notes", 0)}


def close(review: ReviewState, case: dict, closed: bool) -> ReviewState:
    """The review with ``case`` (a passage left out) closed, or open again."""
    return replace(review, closed=[c for c in review.closed if c != case] + ([case] if closed else []))


def decide(entries: list[dict], review: ReviewState, decision: dict) -> tuple[list[dict], ReviewState]:
    """The hand corrections and the review with ``decision`` in place of any earlier one of this page on
    the same contest.

    ``decision``: white, blue, round, verdict ("ok", "wrong", "start" or "" to forget), and for
    "start" the video and the second where the user wants the link to open.
    """
    key, verdict = _key(decision), decision["verdict"]
    contest = {"white": decision["white"], "blue": decision["blue"], "round": decision["round"]}
    entries = [e for e in entries if not (_from_review(e) and _key(e) == key)]
    ok = [e for e in review.ok if _key(e) != key]
    if verdict == "ok":
        ok.append(contest)
    elif verdict == "wrong":
        entries.append({**contest, "wrong": True, "why": REVIEW})
    elif verdict == "start":
        entries.append({**contest, "video": decision["video"], "start": _moment(decision["second"]), "why": REVIEW})
    return entries, replace(review, ok=ok)


def serve(tournaments: Path, port: int, notes_dir: Path) -> ThreadingHTTPServer:
    """A server for the page on localhost; call ``serve_forever`` on it. Every tournament saved in
    ``tournaments``; decisions go to its folder, notes to ``notes_dir``/<slug>.json."""

    def listing() -> list[dict]:
        out = [summary(*tournament_data(saved)) for saved in all_in(tournaments)]
        return sorted(out, key=lambda x: (x["checked"] is not None, -_day(x["date"]), x["slug"]))

    def tournament_data(saved: SavedTournament) -> tuple[Tournament, dict]:
        t, linked = saved.final()
        data = page_data(t, linked, saved.starts(), saved.corrections(), saved.review(), checks.check(saved.imported()))
        return t, with_notes(data, notes.load(notes_dir / f"{saved.slug}.json"))

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 - the name http.server calls
            url = urlparse(self.path)
            saved = self._tournament(url.query)
            if url.path == "/":
                self._send(PAGE.read_bytes(), "text/html; charset=utf-8")
            elif url.path == "/tournaments":
                self._json(listing())
            elif url.path == "/data" and saved.exists():
                self._json(tournament_data(saved)[1])
            else:
                self.send_error(404)

        def do_POST(self):  # noqa: N802
            url = urlparse(self.path)
            saved = self._tournament(url.query)
            if url.path not in ("/decision", "/checked", "/hidden", "/close", "/note") \
                    or not saved.exists():
                self.send_error(404)
                return
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            now = datetime.now().isoformat(timespec="minutes")
            if url.path == "/note":
                path = notes_dir / f"{saved.slug}.json"
                notes.save(path, notes.put(notes.load(path), {**body, "written": now}))
            elif url.path == "/decision":
                entries, review = decide(saved.corrections(), saved.review(), body)
                saved.save_corrections(entries)
                saved.save_review(review)
            elif url.path == "/checked":
                saved.save_review(replace(saved.review(), checked=now if body["checked"] else None))
            elif url.path == "/hidden":
                saved.save_review(replace(saved.review(), hidden=body["hidden"]))
            else:
                saved.save_review(close(saved.review(), body["case"], body["closed"]))
            self._json({})

        def _tournament(self, query: str) -> SavedTournament:
            return SavedTournament(tournaments / parse_qs(query).get("t", [""])[0])

        def _json(self, data) -> None:
            self._send(json.dumps(data, ensure_ascii=False).encode(), "application/json")

        def _send(self, body: bytes, kind: str) -> None:
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):  # quiet: the terminal shows only what matters
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def _day(date: str) -> int:
    """A date as a number, newest largest; 0 when unknown."""
    return int(date.replace("-", "")[:8]) if date[:4].isdigit() else 0


def _stray(s: dict, rows: list[dict]) -> dict:
    """A run left out, told plainly: its contest (``i``, flagged on its own row with this other
    passage) and, when the contest has no run of its own, the contests it falls between."""
    out = {**s, "winner": _side(s, s.get("winner"))}
    i = next((k for k, r in enumerate(rows) if (r["white"], r["blue"], r["round"]) == (s["white"], s["blue"], s["round"])),
             None)
    out["i"] = i
    if i is not None:
        rows[i]["doubt"] = True
        rows[i].setdefault("others", []).append({k: out[k] for k in ("video", "first", "last", "winner")})
    if i is None or not rows[i]["seen"]:
        same = [r for r in rows if r["video"] == s["video"] and r["seen"]]
        before = max((r for r in same if r["seen"][0] < s["first"]), key=lambda r: r["seen"][0], default=None)
        after = min((r for r in same if r["seen"][0] > s["first"]), key=lambda r: r["seen"][0], default=None)
        out["between"] = [{k: r[k] for k in ("white", "blue", "start")} if r else None for r in (before, after)]
    return out


def _side(e: dict, side: str | None) -> str | None:
    """The athlete on ``side`` ("white" or "blue") of contest ``e``."""
    return e[side] if side in ("white", "blue") else None


def _key(e: dict) -> tuple[str, str, str]:
    return e["white"].casefold(), e["blue"].casefold(), e.get("round", "")


def _key_of(c: Contest) -> tuple[str, str, str]:
    return c.white.name.casefold(), c.blue.name.casefold(), c.round


def _from_review(e: dict) -> bool:
    return "white" in e and e.get("why") == REVIEW


def _moment(second: float) -> str:
    h, rest = divmod(max(0, int(second)), 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}"
