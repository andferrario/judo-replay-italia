"""The HTML page of one tournament, in Italian.

Two views: Categories (podiums, then each category's ranking and its draw as JudoManager lays
it out) and Search (athletes by name, club, region and province with their bouts; with nothing
searched, clubs by region and province). Each view can be shared as a summary line with a link
to it.
The page carries the tournament's data; the code and styles shared by all pages are in
``assets/`` (``app.js`` and ``site.css``), copied into the site next to the pages.
"""

from __future__ import annotations

import html
import json
from dataclasses import asdict

from .athletes import records
from .categories import views
from .clubs import regions
from .site import SITE_NAME, SITE_URL, STATS_TAG, feedback_url, preview_tags
from .tournament import Tournament


def build(t: Tournament) -> str:
    recs = records(t)
    subtitle = " · ".join(x for x in (share_dates(t.date_from, t.date_to, long=True), venue(t.place)) if x)
    data = {
        "title": t.title,
        "subtitle": subtitle,
        "header": " · ".join(x for x in (t.title, share_dates(t.date_from, t.date_to)) if x),
        "contests": len(t.contests),
        "url": f"{SITE_URL}{t.slug}/",
        "athletes": [asdict(r) for r in recs],
        "regions": [asdict(r) for r in regions(recs)],
        "categories": [asdict(v) for v in views(t)],
    }
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    preview = preview_tags(t.title, f"{subtitle}. Ogni incontro con il link al video, dal momento giusto.",
                           f"{SITE_URL}{t.slug}/")
    return (_TEMPLATE.replace("__PREVIEW__", preview)
            .replace("__FEEDBACK__", html.escape(feedback_url(t.title))).replace("__SITE__", SITE_NAME).replace("__STATS__", STATS_TAG)
            .replace("__TITLE__", html.escape(t.title))
            .replace("__DESCRIPTION__", html.escape(subtitle))
            .replace("__DATES__", html.escape(" ".join(x for x in (t.date_from, t.date_to) if x)))
            .replace("__COUNTS__", f"{len(data['categories'])} {len(t.contests)}")
            .replace("__DATA__", payload))


def venue(place: str) -> str:
    """'Pala Pellicone - Via della Stazione di Castel Fusa' → 'Pala Pellicone'.

    JudoManager cuts the address short, so only the venue name before it is kept.
    """
    return place.split(" - ")[0].strip()


MONTHS = "gen feb mar apr mag giu lug ago set ott nov dic".split()
MONTHS_LONG = ("gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre "
               "novembre dicembre").split()


def share_dates(date_from: str, date_to: str, long: bool = False) -> str:
    """'2026-11-07', '2026-11-08' → '7–8 nov 2026' (or '7–8 novembre 2026' when long).

    Not ISO, because WhatsApp turns ISO dates into calendar links.
    """
    names = MONTHS_LONG if long else MONTHS

    def parts(d: str) -> tuple[int, str, str]:
        y, m, dd = d.split("-")
        return int(dd), names[int(m) - 1], y

    if not date_from:
        return ""
    d1, m1, y1 = parts(date_from)
    if not date_to or date_to == date_from:
        return f"{d1} {m1} {y1}"
    d2, m2, y2 = parts(date_to)
    if (m1, y1) == (m2, y2):
        return f"{d1}–{d2} {m1} {y1}"
    if y1 == y2:
        return f"{d1} {m1} – {d2} {m2} {y1}"
    return f"{d1} {m1} {y1} – {d2} {m2} {y2}"


# The page holds only what is particular to the tournament: its title, the link preview, the
# feedback link and the data. Look and behaviour come from the site's shared assets, so a change
# to them does not touch the tournament pages.
_TEMPLATE = """<!doctype html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__ · __SITE__</title>
<meta name="description" content="__DESCRIPTION__">
__PREVIEW__
<meta name="jm-dates" content="__DATES__">
<meta name="jm-counts" content="__COUNTS__">
<link rel="stylesheet" href="../assets/site.css">
<link rel="icon" href="../assets/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="../assets/apple-touch-icon.png">
__STATS__
</head>
<body>
<header class="hero"><div class="hero-in">
  <a class="home" href="../">← __SITE__</a>
  <div class="eyebrow" id="sub"></div>
  <h1>__TITLE__</h1>
  <div class="meta" id="meta"></div>
</div></header>
<nav class="tabs"><div class="tabs-in"><a href="#" id="tab-cat">Categorie</a><a href="#search" id="tab-search">Cerca</a></div></nav>
<main>
  <div id="view"></div>
  <p class="fb">Un errore nei dati o un link sbagliato? <a href="__FEEDBACK__" target="_blank" rel="noopener">Segnalalo</a></p>
</main>
<script>
const DATA = __DATA__;
</script>
<script src="../assets/stats.js"></script>
<script src="../assets/app.js"></script>
</body>
</html>
"""
