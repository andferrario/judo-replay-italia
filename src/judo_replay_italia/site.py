"""A static site of tournament pages, ready for GitHub Pages.

Each tournament page goes to ``<site>/<slug>/index.html``, the code and styles they share to
``<site>/assets/``, and ``<site>/index.html`` lists the tournaments, newest first. Only the pages
go into the site, not the fetched data.
"""

from __future__ import annotations

import html
import json
import re
import shutil
from urllib.parse import urlencode
from dataclasses import dataclass
from pathlib import Path

SITE_NAME = "Judo Replay Italia"
SITE_URL = "https://andferrario.github.io/judo-replay-italia/"
# Feedback goes to a Tally form; the hidden field "gara" says which page it came from.
FEEDBACK_URL = "https://tally.so/r/rDKOgM"
# Link previews (WhatsApp and others) need the image's full address.
PREVIEW_IMAGE = Path(__file__).with_name("og.png")
# Visit statistics: Umami Cloud, no cookies. It sends only from the public site; the page itself
# says when (stats.js in the assets), since Umami's own page tracking is off.
STATS_TAG = ('<script defer src="https://cloud.umami.is/script.js" data-website-id="65c95302-e5cf-4a72-9370-9871830394ed"'
             ' data-domains="andferrario.github.io" data-auto-track="false" data-exclude-hash="true"></script>')
# Code and styles shared by every page.
ASSETS = Path(__file__).with_name("assets")
_TITLE = re.compile(r"<title>(.*?)(?: · " + SITE_NAME + r")?</title>", re.S)
_DESCRIPTION = re.compile(r'<meta name="description" content="(.*?)">')
_DATES = re.compile(r'<meta name="jm-dates" content="(.*?)">')
_COUNTS = re.compile(r'<meta name="jm-counts" content="(\d+) (\d+)">')
_DATA = re.compile(r"^const DATA = (.*);$", re.M)
_MONTHS = "GEN FEB MAR APR MAG GIU LUG AGO SET OTT NOV DIC".split()


@dataclass
class Entry:
    slug: str
    title: str
    description: str  # dates in words and venue
    dates: str  # ISO, "from to"
    categories: int
    contests: int
    athletes: set[str]  # names, to count people across tournaments


def publish(page: str, slug: str, site: Path) -> Path:
    """Write a tournament page into the site, with the shared assets, and rebuild the index."""
    out = site / slug / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    shutil.copyfile(PREVIEW_IMAGE, site / PREVIEW_IMAGE.name)
    shutil.copytree(ASSETS, site / ASSETS.name, dirs_exist_ok=True)
    write_index(site)
    return out


def write_index(site: Path) -> Path:
    entries = sorted((_entry(page) for page in site.glob("*/index.html")),
                     key=lambda e: (e.dates, e.slug), reverse=True)  # newest first
    out = site / "index.html"
    out.write_text(_page(entries), encoding="utf-8")
    return out


def _entry(page: Path) -> Entry:
    text = page.read_text(encoding="utf-8")
    title, description, dates = (m.group(1) if m else "" for m in
                                 (_TITLE.search(text), _DESCRIPTION.search(text), _DATES.search(text)))
    counts = _COUNTS.search(text)
    data = _DATA.search(text)
    athletes = {a["name"] for a in json.loads(data[1])["athletes"]} if data else set()
    return Entry(page.parent.name, title or page.parent.name, description, dates,
                 int(counts[1]) if counts else 0, int(counts[2]) if counts else 0, athletes)


def _page(entries: list[Entry]) -> str:
    years: dict[str, list[Entry]] = {}
    for e in entries:
        years.setdefault(e.dates[:4] or "Altre", []).append(e)
    sections = "\n".join(
        f'<h2>Gare {html.escape(year)}</h2>\n<ul>\n' + "\n".join(_item(e) for e in es) + "\n</ul>"
        for year, es in years.items())
    stats = [(len(entries), "gare" if len(entries) != 1 else "gara"),
             (sum(e.contests for e in entries), "incontri"),
             (len(set().union(*(e.athletes for e in entries))), "atleti")]
    stats_html = "".join(f'<div><b>{n}</b><span>{label}</span></div>' for n, label in stats)
    return (_INDEX.replace("__PREVIEW__", preview_tags(SITE_NAME, _PITCH, SITE_URL))
            .replace("__FEEDBACK__", html.escape(feedback_url("Home")))
            .replace("__STATS__TAG", STATS_TAG)
            .replace("__SITE__", SITE_NAME).replace("__STATS__", stats_html)
            .replace("__SECTIONS__", sections))


def _item(e: Entry) -> str:
    day = month = ""
    if e.dates:
        _, m, d = e.dates.split()[0].split("-")
        day, month = str(int(d)), _MONTHS[int(m) - 1]
    counts = f"{e.categories} categorie · {e.contests} incontri" if e.contests else ""
    return (f'  <li><a href="{html.escape(e.slug)}/"><span class="date">{day}<small>{month}</small></span>'
            f'<span class="txt"><b>{e.title}</b><span>{e.description}</span><span class="n">{counts}</span></span>'
            f'<span class="go">→</span></a></li>')


_PITCH = "Gare italiane di judo, incontro per incontro: scegli l'atleta e guarda il video dal momento giusto."


def feedback_url(page: str) -> str:
    return f"{FEEDBACK_URL}?{urlencode({'gara': page})}"


def preview_tags(title: str, description: str, url: str) -> str:
    """Open Graph tags, so a shared link shows a card with title, description and image."""
    tags = {"og:type": "website", "og:site_name": SITE_NAME, "og:title": title, "og:description": description,
            "og:url": url, "og:image": SITE_URL + PREVIEW_IMAGE.name, "og:image:width": "1200",
            "og:image:height": "630", "og:locale": "it_IT"}
    return "\n".join(f'<meta property="{k}" content="{html.escape(v)}">' for k, v in tags.items()) + \
        '\n<meta name="twitter:card" content="summary_large_image">'


_INDEX = """<!doctype html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__SITE__</title>
<link rel="icon" href="assets/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="assets/apple-touch-icon.png">
<meta name="description" content="Gare italiane di judo, incontro per incontro: scegli l'atleta e guarda il video dal momento giusto.">
__PREVIEW__
<style>
:root { --blue:#0f4fc4; --navy:#0a2a6b; --yellow:#ffd23f; --bg:#eef2f8; --fg:#0b1f44; --muted:#6b7a99;
        --cond:"Avenir Next Condensed", "Roboto Condensed", "sans-serif-condensed", "Arial Narrow", sans-serif; }
* { box-sizing:border-box; }
html, body { height:100%; }
body { margin:0; background:var(--bg); color:var(--fg); display:flex; flex-direction:column;
       font:15px/1.45 -apple-system, system-ui, "Segoe UI", Roboto, sans-serif; }
.in { max-width:900px; margin:0 auto; padding:0 16px; }
.hero { background:linear-gradient(135deg, var(--navy), var(--blue)); color:#fff; }
.hero .in { padding-top:36px; padding-bottom:28px; }
.brand { display:inline-block; background:var(--yellow); color:var(--navy); font:800 12px var(--cond);
         letter-spacing:.14em; text-transform:uppercase; padding:3px 8px; border-radius:4px; }
h1 { font:800 40px/1 var(--cond); text-transform:uppercase; margin:12px 0 10px; letter-spacing:.01em; }
.hero p { margin:0; opacity:.9; max-width:520px; font-size:16px; }
.stats { display:flex; gap:28px; margin-top:22px; padding-top:16px; border-top:1px solid rgba(255,255,255,.2); }
.stats b { display:block; font:800 30px/1 var(--cond); }
.stats span { font-size:12px; text-transform:uppercase; letter-spacing:.1em; opacity:.8; }
main { flex:1; width:100%; padding-bottom:32px; }
h2 { font:800 18px var(--cond); text-transform:uppercase; letter-spacing:.06em; color:var(--navy); margin:26px 0 10px; }
ul { list-style:none; padding:0; margin:0; }
li a { display:flex; align-items:stretch; background:#fff; border-radius:10px; margin-bottom:10px; overflow:hidden;
       color:inherit; text-decoration:none; box-shadow:0 1px 2px rgba(10,42,107,.08); }
li a:hover { box-shadow:0 3px 12px rgba(10,42,107,.18); }
.date { background:var(--blue); color:#fff; width:68px; flex:none; display:grid; place-content:center; text-align:center;
        font:800 26px/1 var(--cond); padding:12px 0; }
.date small { display:block; font-size:12px; letter-spacing:.1em; margin-top:2px; }
.txt { flex:1; padding:12px 14px; min-width:0; }
.txt b { display:block; font:800 18px/1.1 var(--cond); text-transform:uppercase; margin-bottom:2px; }
.txt span { display:block; color:var(--muted); font-size:13px; }
.txt .n { color:var(--blue); font-weight:600; font-size:12px; margin-top:2px; }
.go { flex:none; display:grid; place-items:center; padding:0 16px; color:var(--blue); font-size:20px; }
footer { background:var(--navy); color:#9db6e8; font-size:12px; }
footer .in { padding-top:20px; padding-bottom:24px; }
footer p { margin:0 0 6px; }
footer .fb { color:#fff; font-size:14px; margin-bottom:12px; }
footer .fb a { color:var(--yellow); font-weight:700; text-decoration:none; white-space:nowrap; }
footer .fb a:hover { text-decoration:underline; }
footer b { color:#fff; font:800 13px var(--cond); text-transform:uppercase; letter-spacing:.1em; }
@media (max-width:560px) { h1 { font-size:32px; } .stats { gap:20px; } .stats b { font-size:26px; } }
</style>
__STATS__TAG
</head>
<body>
<header class="hero"><div class="in">
  <span class="brand">Judo · Italia</span>
  <h1>__SITE__</h1>
  <p>Gare italiane di judo, incontro per incontro: scegli l'atleta e guarda il video dal momento giusto.</p>
  <div class="stats">__STATS__</div>
</div></header>
<main class="in">
__SECTIONS__
</main>
<footer><div class="in">
  <p><b>__SITE__</b></p>
  <p class="fb">Hai trovato un errore o hai un suggerimento? <a href="__FEEDBACK__" target="_blank" rel="noopener">Scrivici →</a></p>
  <p>Progetto indipendente, non affiliato a FIJLKAM né a JudoManager. Risultati e orari: JudoManager. Video: YouTube.</p>
  <p>I link sono calcolati dagli orari ufficiali e possono anticipare o ritardare di qualche secondo.</p>
  <p>Nessun cookie: statistiche di visita anonime con Umami. I video sono riprodotti da YouTube, con le sue regole sulla privacy.</p>
</div></footer>
<script src="assets/stats.js"></script>
</body>
</html>
"""
