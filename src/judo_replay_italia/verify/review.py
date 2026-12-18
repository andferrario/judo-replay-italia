"""The review page: every contest of a tournament with its link, a player that stays open, and
buttons to say a link is right, wrong, or where it should open. Served on this computer only.

What the page shows comes from ``starts.json`` (written by ``match``) and the hand corrections;
what the user decides is written to the hand corrections, as entries marked ``"why": "review"``.
"""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from ..corrections import seconds
from .match import HAJIME, LEAD_SECONDS, NOT_SEEN

PAGE = Path(__file__).with_name("review.html")
REVIEW = "review"  # the "why" of the entries this page writes


def page_data(title: str, starts_data: dict, entries: list[dict], jm_videos: dict[tuple[int, int], list[str]]
              ) -> dict:
    """What the page shows: per mat, its contests in order (doubtful ones flagged) and its strays,
    each with the link read on the video and the user's decision so far."""
    decided = {_key(e): e for e in entries if "white" in e}
    mats = []
    for mat in starts_data["mats"]:
        rows = []
        for e in mat["contests"]:
            row = {k: e[k] for k in ("white", "blue", "round", "time", "category", "how", "video", "start")}
            row["doubt"] = e["how"] != HAJIME
            d = decided.get(_key(e)) or decided.get(_key({**e, "round": ""}))
            if d is not None:
                row["decision"] = "ok" if d.get("ok") else "wrong" if d.get("wrong") else "start" if "start" in d else ""
                if "start" in d:
                    row["video"], row["start"] = d.get("video", row["video"]), seconds(d["start"])
            rows.append(row)
        for i, row in enumerate(rows):
            if row["how"] == NOT_SEEN:
                row["previous"] = next((r for r in reversed(rows[:i]) if r["start"] is not None), None)
                row["next"] = next((r for r in rows[i + 1:] if r["start"] is not None), None)
                for near in ("previous", "next"):
                    if row[near]:
                        row[near] = {k: row[near][k] for k in ("white", "blue", "video", "start")}
        mats.append({"day": mat["day"], "mat": mat["mat"], "videos": mat["videos"],
                     "contests": rows, "strays": mat["strays"]})
    first_video = next((v for ids in jm_videos.values() for v in ids), "")
    return {"title": title, "mats": mats, "video": first_video}


def decide(entries: list[dict], decision: dict) -> list[dict]:
    """The hand corrections with ``decision`` in place of any earlier review of the same contest.

    ``decision``: white, blue, round, verdict ("ok", "wrong", "start" or "" to forget), and for
    "start" the video and the second of hajime, marked by the user: the link opens LEAD_SECONDS
    before it, as for the starts read on the video.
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
        entry["start"] = _moment(decision["second"] - LEAD_SECONDS)
    else:
        return kept
    entry["why"] = REVIEW
    return kept + [entry]


def serve(title: str, starts_path: Path, corrections_path: Path, jm_videos: dict[tuple[int, int], list[str]],
          port: int) -> ThreadingHTTPServer:
    """A server for the page on localhost; call ``serve_forever`` on it."""

    def entries() -> list[dict]:
        if not corrections_path.exists():
            return []
        return json.loads(corrections_path.read_text(encoding="utf-8"))

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 - the name http.server calls
            if self.path == "/":
                self._send(PAGE.read_bytes(), "text/html; charset=utf-8")
            elif self.path == "/data":
                data = page_data(title, json.loads(starts_path.read_text(encoding="utf-8")), entries(), jm_videos)
                self._send(json.dumps(data, ensure_ascii=False).encode(), "application/json")
            else:
                self.send_error(404)

        def do_POST(self):  # noqa: N802
            if self.path != "/decision":
                self.send_error(404)
                return
            decision = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            out = decide(entries(), decision)
            corrections_path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            self._send(b"{}", "application/json")

        def _send(self, body: bytes, kind: str) -> None:
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):  # quiet: the terminal shows only what matters
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def _key(e: dict) -> tuple[str, str, str]:
    return e["white"].casefold(), e["blue"].casefold(), e.get("round", "")


def _moment(second: float) -> str:
    h, rest = divmod(max(0, int(second)), 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}"
