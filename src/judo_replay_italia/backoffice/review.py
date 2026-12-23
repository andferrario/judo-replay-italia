"""The review page: every tournament, and for each every contest with the link the site will have
and where it comes from, a player that stays open, and buttons to say a link is right, wrong, or
where it should open. Served on this computer only.

Links are computed as ``export`` computes them: JudoManager's times, shifted by the hand
corrections of a mat, replaced by the starts read on the video (``starts.json``), replaced by the
hand corrections of a contest. What a reading found (how a start was found, passages left out) is
shown where ``starts.json`` has it. ``check``'s findings come first. What the user decides is
written to the tournament's hand corrections, as entries marked ``"why": "review"``.

Each tournament shows its method labels and a state: checked, or to check with its open cases, the
ones the user has to decide; and whether the site shows it (docs/video-timing.md, "The review page").
"""
from __future__ import annotations

import copy
import json
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .. import checks, corrections
from ..corrections import seconds
from ..judomanager import competition_page
from ..timing import starts
from ..timing.match import HAJIME, NOT_SEEN
from ..tournament import Contest, Tournament
from . import notes

PAGE = Path(__file__).with_name("review.html")
REVIEW = "review"  # the "why" of the entries this page writes
JM, SHIFTED, VIDEO, HAND = "jm", "shifted", "video", "hand"  # where a link comes from
JUDOMANAGER = "JUDOMANAGER"  # the method label of links taken from JudoManager's times


def links(t: Tournament, corrections_path: Path, starts_path: Path) -> dict[tuple, tuple[str, int | None, str]]:
    """Each contest's link as export makes it (video, second), with where it comes from."""
    jm = {starts.key(c): (c.video_id, c.offset) for c in t.contests}
    done = copy.deepcopy(t)
    stages: dict[str, dict] = {}

    def measured(x: Tournament) -> None:
        stages[SHIFTED] = {starts.key(c): (c.video_id, c.offset) for c in x.contests}
        starts.apply(x, starts_path)
        stages[VIDEO] = {starts.key(c): (c.video_id, c.offset) for c in x.contests}

    corrections.apply(done, corrections_path, measured=measured)
    read = _read_keys(starts_path)
    out = {}
    for c in done.contests:
        k = starts.key(c)
        final = (c.video_id, c.offset)
        source = HAND if final != stages[VIDEO][k] else VIDEO if k in read else \
            SHIFTED if stages[SHIFTED][k] != jm[k] else JM
        out[k] = (*final, source)
    return out


def _read_keys(starts_path: Path) -> set[tuple]:
    if not starts_path.exists():
        return set()
    return {(e["white"], e["blue"], e["round"], e["time"]) for m in starts.load(starts_path)["mats"]
            for e in m["contests"]}


def page_data(t: Tournament, starts_data: dict | None, entries: list[dict],
              linked: dict[tuple, tuple[str, int | None, str]], findings: list[checks.Finding]) -> dict:
    """What the page shows of a tournament: per mat, its contests in order with their links and
    sources (doubtful ones flagged when a reading found them doubtful), the passages a reading
    left out, ``check``'s findings, and how many cases are still open; the tournament's method
    labels and its state."""
    closed = [e["closed"] for e in entries if "closed" in e]
    decided = {_key(e): e for e in entries if "white" in e}
    read = {(e["white"], e["blue"], e["round"], e["time"]): e
            for m in (starts_data or {"mats": []})["mats"] for e in m["contests"]}
    strays = {(m["day"], m["mat"]): m["strays"] for m in (starts_data or {"mats": []})["mats"]}
    by_mat: dict[tuple[int, int], list[Contest]] = {}
    for c in sorted((c for c in t.contests if not c.walkover), key=lambda c: (c.day, c.mat, c.time_utc or "")):
        by_mat.setdefault((c.day, c.mat), []).append(c)
    for slot, s in strays.items():
        if s and slot not in by_mat:
            by_mat[slot] = []
    mats = []
    for (day, mat), contests in sorted(by_mat.items()):
        rows = [_row(c, read.get(starts.key(c)), linked[starts.key(c)], decided) for c in contests]
        for i, row in enumerate(rows):
            if row["how"] == NOT_SEEN:
                row["previous"] = next((r for r in reversed(rows[:i]) if r["start"] is not None), None)
                row["next"] = next((r for r in rows[i + 1:] if r["start"] is not None), None)
                for near in ("previous", "next"):
                    if row[near]:
                        row[near] = {k: row[near][k] for k in ("white", "blue", "video", "start")}
        left_out = [_stray(s, rows) for s in strays.get((day, mat), [])]
        for s in left_out:
            s["closed"] = {"day": day, "mat": mat, "video": s["video"], "first": s["first"]} in closed
        said = [told(f) for f in findings if (f.day, f.mat) == (day, mat)] \
            + [e["info"] for e in entries if "info" in e and (int(e["day"]), int(e["mat"])) == (day, mat)]
        m = {"day": day, "mat": mat, "contests": rows, "strays": left_out, "findings": said}
        m["open"] = _open(m)
        mats.append(m)
    first_video = next((r["video"] for m in mats for r in m["contests"] if r["video"]), "")
    return {"title": _title(t, entries), "slug": t.slug, "mats": mats, "video": first_video,
            "judomanager": competition_page(t.source or t.slug),
            "labels": labels(t, starts_data, entries, linked), **state(starts_data, entries),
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


def labels(t: Tournament, starts_data: dict | None, entries: list[dict],
           linked: dict[tuple, tuple[str, int | None, str]]) -> list[str]:
    """How the tournament's links were found: JudoManager's times when some link comes from them,
    the method each mat was read with, and those written by hand in its corrections."""
    out = [JUDOMANAGER] if any(linked[starts.key(c)][2] in (JM, SHIFTED) for c in t.contests if not c.walkover) \
        else []
    for method in [m.get("method") for m in (starts_data or {"mats": []})["mats"]] + [e.get("method") for e in entries]:
        if method and method not in out:
            out.append(method)
    return out


def state(starts_data: dict | None, entries: list[dict]) -> dict:
    """``checked``: when the user marked the tournament checked, unless ``match`` wrote its starts
    again since; then ``read_again`` says when. ``hidden``: left out of the site."""
    checked = next((e["checked"] for e in reversed(entries) if "checked" in e), None)
    matched = (starts_data or {}).get("matched")
    again = bool(checked and matched and matched > checked)
    return {"checked": None if again else checked, "read_again": matched if again else None,
            "hidden": any(e.get("hidden") for e in entries)}


def _row(c: Contest, e: dict | None, link: tuple[str, int | None, str], decided: dict) -> dict:
    video, start, source = link
    row = {"white": c.white.name, "blue": c.blue.name, "round": c.round, "time": c.time_utc,
           "category": f"{c.category} {c.age}".strip(), "video": video or None, "start": start, "source": source,
           "how": e["how"] if e else None, "doubt": bool(e) and e["how"] != HAJIME}
    row["seen"], row["seen_video"] = (e.get("seen"), e["video"]) if e else (None, None)
    row["seen_winner"] = _side(e, e.get("winner")) if e else None
    d = decided.get(_key(row)) or decided.get(_key({**row, "round": ""}))
    if d is not None and d.get("why") == REVIEW:
        row["decision"] = "ok" if d.get("ok") else "wrong" if d.get("wrong") else "start" if "start" in d else ""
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


def mark_checked(entries: list[dict], when: str | None) -> list[dict]:
    """The hand corrections with the tournament checked ``when``, or no longer checked (None)."""
    return [e for e in entries if "checked" not in e] + ([{"checked": when}] if when else [])


def close(entries: list[dict], case: dict, closed: bool) -> list[dict]:
    """The hand corrections with ``case`` (a passage left out) closed, or open again."""
    return [e for e in entries if e.get("closed") != case] + ([{"closed": case}] if closed else [])


def decide(entries: list[dict], decision: dict) -> list[dict]:
    """The hand corrections with ``decision`` in place of any earlier review of the same contest.

    ``decision``: white, blue, round, verdict ("ok", "wrong", "start" or "" to forget), and for
    "start" the video and the second where the user wants the link to open.
    """
    key = _key(decision)
    kept = [e for e in entries if not ("white" in e and _key(e) == key and e.get("why") == REVIEW)]
    entry = {"white": decision["white"], "blue": decision["blue"], "round": decision["round"]}
    if decision["verdict"] == "ok":
        entry["ok"] = True
    elif decision["verdict"] == "wrong":
        entry["wrong"] = True
    elif decision["verdict"] == "start":
        entry["video"] = decision["video"]
        entry["start"] = _moment(decision["second"])
    else:
        return kept
    entry["why"] = REVIEW
    return kept + [entry]


def serve(tournaments: Path, corrections_dir: Path, port: int, notes_dir: Path) -> ThreadingHTTPServer:
    """A server for the page on localhost; call ``serve_forever`` on it. Every tournament saved
    in ``tournaments``; decisions go to ``corrections_dir``/<slug>.json, notes to
    ``notes_dir``/<slug>.json."""

    def entries(slug: str) -> list[dict]:
        path = corrections_dir / f"{slug}.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []

    def load(slug: str) -> Tournament:
        return Tournament.load(tournaments / slug / "tournament.json")

    def listing() -> list[dict]:
        out = [summary(load(path.parent.name), tournament_data(path.parent.name))
               for path in sorted(tournaments.glob("*/tournament.json"))]
        return sorted(out, key=lambda x: (x["checked"] is not None, -_day(x["date"]), x["slug"]))

    def tournament_data(slug: str) -> dict:
        t, folder = load(slug), tournaments / slug
        path = folder / "starts.json"
        data = page_data(t, starts.load(path) if path.exists() else None, entries(slug),
                         links(t, corrections_dir / f"{slug}.json", path), checks.check(t))
        return with_notes(data, notes.load(notes_dir / f"{slug}.json"))

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 - the name http.server calls
            url = urlparse(self.path)
            slug = parse_qs(url.query).get("t", [""])[0]
            if url.path == "/":
                self._send(PAGE.read_bytes(), "text/html; charset=utf-8")
            elif url.path == "/tournaments":
                self._json(listing())
            elif url.path == "/data" and (tournaments / slug / "tournament.json").exists():
                self._json(tournament_data(slug))
            else:
                self.send_error(404)

        def do_POST(self):  # noqa: N802
            url = urlparse(self.path)
            slug = parse_qs(url.query).get("t", [""])[0]
            if url.path not in ("/decision", "/checked", "/hidden", "/close", "/note") \
                    or not (tournaments / slug / "tournament.json").exists():
                self.send_error(404)
                return
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if url.path == "/note":
                path = notes_dir / f"{slug}.json"
                notes.save(path, notes.put(notes.load(path), {**body, "written": datetime.now().isoformat(timespec="minutes")}))
                self._json({})
                return
            if url.path == "/decision":
                out = decide(entries(slug), body)
            elif url.path == "/checked":
                out = mark_checked(entries(slug), datetime.now().isoformat(timespec="minutes") if body["checked"] else None)
            elif url.path == "/hidden":
                out = corrections.with_hidden(entries(slug), body["hidden"])
            else:
                out = close(entries(slug), body["case"], body["closed"])
            (corrections_dir / f"{slug}.json").write_text(corrections.text(out), encoding="utf-8")
            self._json({})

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


def _title(t: Tournament, entries: list[dict]) -> str:
    """The tournament's title as the site shows it: a hand correction may tidy JudoManager's."""
    return next((e["title"] for e in entries if "title" in e), t.title)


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


def _moment(second: float) -> str:
    h, rest = divmod(max(0, int(second)), 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}"
