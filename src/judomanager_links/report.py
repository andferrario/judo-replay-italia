"""Self-contained HTML page for one tournament: filters by day and mat, athlete search."""

from __future__ import annotations

import html
import json
from dataclasses import asdict
from pathlib import Path

from .tournament import Tournament


def build(t: Tournament) -> str:
    data = {
        "title": t.title,
        "subtitle": " · ".join(x for x in (_dates(t), t.place) if x),
        "contests": [{**asdict(c), "link": t.link(c)} for c in t.contests],
    }
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return _TEMPLATE.replace("__TITLE__", html.escape(t.title)).replace("__DATA__", payload)


def write(t: Tournament, folder: Path) -> Path:
    out = folder / "index.html"
    out.write_text(build(t), encoding="utf-8")
    return out


def _dates(t: Tournament) -> str:
    if t.date_from and t.date_to and t.date_from != t.date_to:
        return f"{t.date_from} – {t.date_to}"
    return t.date_from


_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
:root { --bg:#fafaf9; --fg:#1c1917; --muted:#78716c; --line:#e7e5e4; --card:#fff;
        --white:#f5f5f4; --blue:#1d4ed8; --accent:#b91c1c; }
@media (prefers-color-scheme: dark) {
  :root { --bg:#1c1917; --fg:#f5f5f4; --muted:#a8a29e; --line:#44403c; --card:#292524;
          --white:#44403c; --blue:#60a5fa; --accent:#f87171; }
}
* { box-sizing: border-box; }
body { margin:0; background:var(--bg); color:var(--fg);
       font:15px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width:980px; margin:0 auto; padding:24px 16px 64px; }
h1 { font-size:22px; margin:0 0 4px; }
.sub { color:var(--muted); margin:0 0 20px; }
.controls { display:flex; gap:8px; flex-wrap:wrap; margin-bottom:20px; }
input, select { font:inherit; color:inherit; background:var(--card); border:1px solid var(--line);
                border-radius:10px; padding:10px 12px; }
input { flex:1 1 260px; min-width:0; }
input:focus, select:focus { outline:2px solid var(--accent); outline-offset:1px; }
h2 { font-size:15px; margin:28px 0 8px; color:var(--muted); font-weight:600; }
.c { display:grid; grid-template-columns:64px 1fr auto; gap:12px; align-items:center;
     padding:10px 12px; background:var(--card); border:1px solid var(--line);
     border-radius:10px; margin-bottom:6px; }
.time { font-variant-numeric:tabular-nums; color:var(--muted); }
.who { min-width:0; }
.who button { all:unset; cursor:pointer; border-bottom:1px dotted var(--muted); }
.who button:hover { color:var(--accent); }
.win { font-weight:700; }
.club { color:var(--muted); font-size:13px; }
.vs { color:var(--muted); margin:0 6px; }
.dot { display:inline-block; width:9px; height:9px; border-radius:50%; margin-right:6px;
       border:1px solid var(--muted); vertical-align:middle; }
.dot.w { background:var(--white); } .dot.b { background:var(--blue); border-color:var(--blue); }
.meta { font-size:13px; color:var(--muted); margin-top:2px; }
a.play { color:var(--accent); text-decoration:none; font-weight:600; white-space:nowrap; }
a.play:hover { text-decoration:underline; }
.none { color:var(--muted); font-size:13px; white-space:nowrap; }
.empty { color:var(--muted); padding:24px 0; }
@media (max-width:560px) {
  .c { grid-template-columns:1fr auto; }
  .time { grid-column:1 / -1; }
}
</style>
</head>
<body>
<main>
  <h1>__TITLE__</h1>
  <p class="sub" id="sub"></p>
  <div class="controls">
    <input id="q" type="search" placeholder="Search athlete, club, category…" autocomplete="off">
    <select id="day" aria-label="Day"></select>
    <select id="mat" aria-label="Mat"></select>
  </div>
  <div id="list"></div>
</main>
<script>
const DATA = __DATA__;
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const fold = (s) => s.normalize("NFD").replace(/[\\u0300-\\u036f]/g, "").toLowerCase();
const hms = (s) => { const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = s % 60;
  return (h ? h + ":" + String(m).padStart(2, "0") : m) + ":" + String(x).padStart(2, "0"); };
const all = DATA.contests;

function options(sel, label, values) {
  sel.innerHTML = `<option value="">All ${label}s</option>` +
    values.map((v) => `<option value="${v}">${label[0].toUpperCase() + label.slice(1)} ${v}</option>`).join("");
}
options($("#day"), "day", [...new Set(all.map((c) => c.day))].sort((a, b) => a - b));
options($("#mat"), "mat", [...new Set(all.map((c) => c.mat))].sort((a, b) => a - b));

function who(a, side, won) {
  return `<span class="dot ${side}"></span><button data-name="${esc(a.name)}" class="${won ? "win" : ""}">${esc(a.name)}</button>`
       + (a.club ? ` <span class="club">${esc(a.club)}</span>` : "");
}

function render() {
  const words = fold($("#q").value).split(/\\s+/).filter(Boolean);
  const day = $("#day").value, mat = $("#mat").value;
  const rows = all.filter((c) => {
    if (day && String(c.day) !== day) return false;
    if (mat && String(c.mat) !== mat) return false;
    const hay = fold([c.white.name, c.white.club, c.blue.name, c.blue.club, c.category, c.age, c.round].join(" "));
    return words.every((w) => hay.includes(w));
  });
  let out = "", group = "";
  for (const c of rows) {
    const g = `Day ${c.day} · Mat ${c.mat}`;
    if (g !== group) { out += `<h2>${g}</h2>`; group = g; }
    const action = c.walkover ? `<span class="none">walkover</span>`
      : c.offset !== null && c.link ? `<a class="play" href="${esc(c.link)}" target="_blank" rel="noopener">Watch ▶</a>`
      : c.link ? `<a class="play" href="${esc(c.link)}" target="_blank" rel="noopener">Video ▶</a>`
      : `<span class="none">no video</span>`;
    out += `<div class="c"><span class="time">${c.offset !== null ? hms(c.offset) : "–"}</span>
      <div class="who">${who(c.white, "w", c.winner === "white")}<span class="vs">vs</span>${who(c.blue, "b", c.winner === "blue")}
        <div class="meta">${esc([c.category, c.age, c.round].filter(Boolean).join(" · "))}</div></div>${action}</div>`;
  }
  $("#list").innerHTML = out || `<p class="empty">No contests found.</p>`;
  const filtered = words.length || day || mat;
  $("#sub").textContent = (DATA.subtitle ? DATA.subtitle + " · " : "")
    + (filtered ? `${rows.length} of ${all.length} contests` : `${all.length} contests`);
}

for (const id of ["#q", "#day", "#mat"]) $(id).addEventListener("input", render);
$("#list").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-name]");
  if (b) { $("#q").value = b.dataset.name; $("#day").value = ""; $("#mat").value = ""; render(); window.scrollTo({ top: 0 }); }
});
render();
</script>
</body>
</html>
"""
