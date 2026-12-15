"""A static site of tournament pages, ready for GitHub Pages.

Each tournament page is copied to ``<site>/<slug>/index.html`` and ``<site>/index.html``
lists them all, newest first. Only the pages go into the site, not the fetched data.
"""

from __future__ import annotations

import html
import re
import shutil
from pathlib import Path

_TITLE = re.compile(r"<title>(.*?)</title>", re.S)
_DESCRIPTION = re.compile(r'<meta name="description" content="(.*?)">')
_DATES = re.compile(r'<meta name="jm-dates" content="(.*?)">')
_MONTHS = "GEN FEB MAR APR MAG GIU LUG AGO SET OTT NOV DIC".split()


def publish(page: Path, slug: str, site: Path) -> Path:
    """Copy a tournament page into the site and rebuild the site's index."""
    out = site / slug / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(page, out)
    write_index(site)
    return out


def write_index(site: Path) -> Path:
    entries = []
    for page in site.glob("*/index.html"):
        text = page.read_text(encoding="utf-8")
        title, description, dates = (m.group(1) if m else "" for m in
                                     (_TITLE.search(text), _DESCRIPTION.search(text), _DATES.search(text)))
        entries.append((dates, page.parent.name, title or page.parent.name, description))
    entries.sort(reverse=True)  # newest first
    out = site / "index.html"
    out.write_text(_INDEX.replace("__ITEMS__", "\n".join(_item(*e) for e in entries)), encoding="utf-8")
    return out


def _item(dates: str, slug: str, title: str, description: str) -> str:
    day = month = ""
    if dates:
        _, m, d = dates.split()[0].split("-")
        day, month = str(int(d)), _MONTHS[int(m) - 1]
    return (f'  <li><a href="{html.escape(slug)}/"><span class="date">{day}<small>{month}</small></span>'
            f'<span class="txt"><b>{title}</b><span>{description}</span></span></a></li>')


_INDEX = """<!doctype html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Judo · Link agli incontri</title>
<meta name="description" content="Ogni incontro dei tornei di judo con il link al momento esatto della diretta YouTube.">
<style>
:root { --blue:#0f4fc4; --navy:#0a2a6b; --bg:#eef2f8; --fg:#0b1f44; --muted:#6b7a99;
        --cond:"Avenir Next Condensed", "Roboto Condensed", "sans-serif-condensed", "Arial Narrow", sans-serif; }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--fg); font:15px/1.45 -apple-system, system-ui, "Segoe UI", Roboto, sans-serif; }
.hero { background:linear-gradient(135deg, var(--navy), var(--blue)); color:#fff; }
.in { max-width:900px; margin:0 auto; padding:0 16px; }
.hero .in { padding-top:28px; padding-bottom:24px; }
.eyebrow { font-size:12px; letter-spacing:.12em; text-transform:uppercase; font-weight:700; opacity:.8; }
h1 { font:800 34px/1.05 var(--cond); text-transform:uppercase; margin:6px 0 6px; }
.hero p { margin:0; opacity:.85; max-width:520px; }
ul { list-style:none; padding:0; margin:18px 0 0; }
li a { display:flex; background:#fff; border-radius:10px; margin-bottom:10px; overflow:hidden; color:inherit;
       text-decoration:none; box-shadow:0 1px 2px rgba(10,42,107,.08); }
li a:hover { box-shadow:0 3px 10px rgba(10,42,107,.18); }
.date { background:var(--blue); color:#fff; width:68px; flex:none; display:grid; place-content:center; text-align:center;
        font:800 26px/1 var(--cond); padding:12px 0; }
.date small { display:block; font-size:12px; letter-spacing:.1em; margin-top:2px; }
.txt { padding:12px 14px; }
.txt b { display:block; font:800 18px/1.1 var(--cond); text-transform:uppercase; }
.txt span { color:var(--muted); font-size:13px; }
footer { color:var(--muted); font-size:13px; margin:28px 0 40px; }
footer p { margin:0 0 6px; }
</style>
</head>
<body>
<header class="hero"><div class="in">
  <div class="eyebrow">Judo · Link agli incontri</div>
  <h1>I tornei</h1>
  <p>Ogni incontro con il link al momento in cui inizia nella diretta YouTube.</p>
</div></header>
<main class="in">
<ul>
__ITEMS__
</ul>
<footer>
  <p>Sito non ufficiale, non collegato a FIJLKAM né a JudoManager. Risultati e orari vengono da JudoManager, i video da YouTube.</p>
  <p>I link sono calcolati dagli orari degli incontri: possono partire qualche secondo prima o dopo.</p>
  <p>Questo sito non usa cookie e non raccoglie dati.</p>
</footer>
</main>
</body>
</html>
"""
