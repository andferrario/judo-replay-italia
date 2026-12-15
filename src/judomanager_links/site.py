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
        title = _TITLE.search(text)
        description = _DESCRIPTION.search(text)
        entries.append((page.parent.name,
                        title.group(1) if title else page.parent.name,
                        description.group(1) if description else ""))
    entries.sort(key=lambda e: (e[2], e[0]), reverse=True)  # the description starts with the dates
    items = "\n".join(
        f'  <li><a href="{html.escape(slug)}/">{title}</a><span>{description}</span></li>'
        for slug, title, description in entries
    )
    out = site / "index.html"
    out.write_text(_INDEX.replace("__ITEMS__", items), encoding="utf-8")
    return out


_INDEX = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Judo tournaments</title>
<style>
:root { --bg:#fafaf9; --fg:#1c1917; --muted:#78716c; --line:#e7e5e4; --card:#fff; --accent:#b91c1c; }
@media (prefers-color-scheme: dark) {
  :root { --bg:#1c1917; --fg:#f5f5f4; --muted:#a8a29e; --line:#44403c; --card:#292524; --accent:#f87171; }
}
body { margin:0; background:var(--bg); color:var(--fg);
       font:15px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width:900px; margin:0 auto; padding:24px 16px; }
h1 { font-size:22px; margin:0 0 4px; }
p { color:var(--muted); margin:0 0 16px; }
ul { list-style:none; padding:0; margin:0; }
li { background:var(--card); border:1px solid var(--line); border-radius:10px; margin-bottom:8px; }
li a { display:block; padding:12px 14px 2px; color:var(--fg); font-weight:600; text-decoration:none; }
li a:hover { color:var(--accent); }
li span { display:block; padding:0 14px 12px; color:var(--muted); font-size:14px; }
</style>
</head>
<body>
<main>
<h1>Judo tournaments</h1>
<p>Every contest with a link to the moment it starts in the live stream.</p>
<ul>
__ITEMS__
</ul>
</main>
</body>
</html>
"""
