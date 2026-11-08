"""Self-contained HTML page for one tournament: athletes with their bouts, search and text export."""

from __future__ import annotations

import html
import json
from dataclasses import asdict
from pathlib import Path

from .athletes import records
from .tournament import Tournament


def build(t: Tournament) -> str:
    data = {
        "title": t.title,
        "subtitle": " · ".join(x for x in (_dates(t), t.place) if x),
        "header": f"{t.title} · {_dates(t)}" if _dates(t) else t.title,
        "athletes": [asdict(r) for r in records(t)],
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
        --accent:#b91c1c; --won:#15803d; --lost:#b91c1c; --btn:#1c1917; --btn-fg:#fff; }
@media (prefers-color-scheme: dark) {
  :root { --bg:#1c1917; --fg:#f5f5f4; --muted:#a8a29e; --line:#44403c; --card:#292524;
          --accent:#f87171; --won:#4ade80; --lost:#f87171; --btn:#f5f5f4; --btn-fg:#1c1917; }
}
* { box-sizing: border-box; }
body { margin:0; background:var(--bg); color:var(--fg);
       font:15px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width:860px; margin:0 auto; padding:24px 16px 96px; }
h1 { font-size:22px; margin:0 0 4px; }
.sub { color:var(--muted); margin:0 0 20px; }
input[type=search] { width:100%; font:inherit; color:inherit; background:var(--card);
  border:1px solid var(--line); border-radius:10px; padding:12px 14px; }
input[type=search]:focus { outline:2px solid var(--accent); outline-offset:1px; }
.bar { display:flex; align-items:center; gap:8px; flex-wrap:wrap; margin:12px 0 16px; }
.summary { color:var(--muted); margin-right:auto; }
button.act { font:inherit; font-size:14px; border-radius:9px; padding:8px 12px; cursor:pointer;
  border:1px solid var(--line); background:var(--card); color:var(--fg); }
button.act.primary { background:var(--btn); color:var(--btn-fg); border-color:var(--btn); font-weight:600; }
button.act:disabled { opacity:.45; cursor:default; }
button.link { all:unset; cursor:pointer; color:var(--muted); font-size:14px; text-decoration:underline; }
.ath { background:var(--card); border:1px solid var(--line); border-radius:12px;
       padding:12px 14px; margin-bottom:10px; }
.ath.off { opacity:.5; }
.head { display:flex; align-items:baseline; gap:10px; }
.head input { transform:translateY(2px); accent-color:var(--accent); width:16px; height:16px; flex:none; }
.name { font-weight:700; }
.club, .cat { color:var(--muted); font-size:13px; }
.medal { margin-left:auto; font-size:18px; }
.bouts { margin:8px 0 0 26px; padding:0; list-style:none; }
.bouts li { display:grid; grid-template-columns:118px 1fr auto auto; gap:10px; align-items:baseline;
            padding:5px 0; border-top:1px solid var(--line); font-size:14px; }
.round { color:var(--muted); }
.opp button { all:unset; cursor:pointer; }
.opp button:hover { color:var(--accent); text-decoration:underline; }
.res { font-size:13px; font-weight:600; }
.res.w { color:var(--won); } .res.l { color:var(--lost); }
a.play { color:var(--accent); text-decoration:none; font-weight:600; white-space:nowrap; }
a.play:hover { text-decoration:underline; }
.none { color:var(--muted); font-size:13px; }
.empty { color:var(--muted); padding:24px 0; }
.toast { position:fixed; left:50%; bottom:24px; transform:translateX(-50%); background:var(--btn);
         color:var(--btn-fg); padding:10px 16px; border-radius:10px; font-size:14px; opacity:0;
         transition:opacity .2s; pointer-events:none; }
.toast.show { opacity:1; }
@media (max-width:560px) {
  .bouts { margin-left:0; }
  .bouts li { grid-template-columns:1fr auto auto; }
  .round { grid-column:1 / -1; }
}
</style>
</head>
<body>
<main>
  <h1>__TITLE__</h1>
  <p class="sub" id="sub"></p>
  <input id="q" type="search" placeholder="Search athlete, club, category…" autocomplete="off" autofocus>
  <div class="bar">
    <span class="summary" id="summary"></span>
    <button class="link" id="all">Select all</button>
    <button class="link" id="none">Select none</button>
    <button class="act" id="download">Download .txt</button>
    <button class="act primary" id="copy">Copy for WhatsApp</button>
  </div>
  <div id="list"></div>
</main>
<div class="toast" id="toast"></div>
<script>
const DATA = __DATA__;
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const fold = (s) => s.normalize("NFD").replace(/[\\u0300-\\u036f]/g, "").toLowerCase();
const MEDAL = { gold: "🥇", silver: "🥈", bronze: "🥉" };
const ATH = DATA.athletes.map((a, i) => ({ ...a, id: i, hay: fold([a.name, a.club, a.category].join(" ")) }));
const deselected = new Set();
let visible = [];

$("#sub").textContent = DATA.subtitle;

function render() {
  const words = fold($("#q").value).split(/\\s+/).filter(Boolean);
  visible = ATH.filter((a) => words.every((w) => a.hay.includes(w)));
  let out = "";
  for (const a of visible) {
    const on = !deselected.has(a.id);
    out += `<section class="ath${on ? "" : " off"}">
      <div class="head"><input type="checkbox" data-id="${a.id}" ${on ? "checked" : ""} aria-label="Include ${esc(a.name)}">
        <span><span class="name">${esc(a.name)}</span> <span class="club">${esc(a.club)}</span>
        <span class="cat">· ${esc(a.category)}</span></span>
        <span class="medal">${MEDAL[a.medal] || ""}</span></div>
      <ul class="bouts">${a.bouts.map((b) => `<li>
        <span class="round">${esc(b.round)}</span>
        <span class="opp">vs <button data-name="${esc(b.opponent.name)}">${esc(b.opponent.name)}</button></span>
        <span class="res ${b.won ? "w" : b.won === false ? "l" : ""}">${b.won ? "won" : b.won === false ? "lost" : ""}${b.walkover ? " (walkover)" : ""}</span>
        ${b.link ? `<a class="play" href="${esc(b.link)}" target="_blank" rel="noopener">Watch ▶</a>` : `<span class="none">–</span>`}
      </li>`).join("")}</ul></section>`;
  }
  $("#list").innerHTML = out || `<p class="empty">No athletes found.</p>`;
  updateSummary();
}

function selected() { return visible.filter((a) => !deselected.has(a.id)); }

function updateSummary() {
  const sel = selected();
  const m = { gold: 0, silver: 0, bronze: 0 };
  for (const a of visible) if (a.medal) m[a.medal]++;
  const medals = Object.entries(m).filter(([, n]) => n).map(([k, n]) => `${MEDAL[k]} ${n}`).join("  ");
  $("#summary").textContent = `${visible.length} athlete${visible.length === 1 ? "" : "s"}`
    + (medals ? ` · ${medals}` : "") + (sel.length !== visible.length ? ` · ${sel.length} selected` : "");
  $("#copy").disabled = $("#download").disabled = sel.length === 0;
}

function exportText() {
  const blocks = selected().map((a) => {
    const head = `*${a.name}*` + (a.club ? ` (${a.club})` : "") + (a.category ? ` ${a.category}` : "")
               + (a.medal ? ` ${MEDAL[a.medal]}` : "");
    const lines = a.bouts.map((b) => {
      const res = b.won ? " ✅" : b.won === false ? " ❌" : "";
      const tail = b.walkover ? " (walkover)" : b.link ? ` ${b.link}` : "";
      return `${b.round} vs ${b.opponent.name}${res}${tail}`;
    });
    return [head, ...lines].join("\\n");
  });
  return [DATA.header, ...blocks].join("\\n\\n");
}

function toast(msg) {
  const t = $("#toast"); t.textContent = msg; t.classList.add("show");
  clearTimeout(toast.timer); toast.timer = setTimeout(() => t.classList.remove("show"), 1800);
}

async function copy() {
  const text = exportText();
  try { await navigator.clipboard.writeText(text); }
  catch {
    const ta = document.createElement("textarea"); ta.value = text; document.body.appendChild(ta);
    ta.select(); document.execCommand("copy"); ta.remove();
  }
  toast(`Copied ${selected().length} athlete${selected().length === 1 ? "" : "s"}`);
}

function download() {
  const q = fold($("#q").value).trim().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  const blob = new Blob([exportText() + "\\n"], { type: "text/plain;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `${fold(DATA.title).replace(/[^a-z0-9]+/g, "-")}${q ? "-" + q : ""}.txt`;
  a.click(); URL.revokeObjectURL(a.href);
}

$("#q").addEventListener("input", render);
$("#copy").addEventListener("click", copy);
$("#download").addEventListener("click", download);
$("#all").addEventListener("click", () => { visible.forEach((a) => deselected.delete(a.id)); render(); });
$("#none").addEventListener("click", () => { visible.forEach((a) => deselected.add(a.id)); render(); });
$("#list").addEventListener("change", (e) => {
  const id = Number(e.target.dataset.id);
  if (e.target.checked) deselected.delete(id); else deselected.add(id);
  e.target.closest(".ath").classList.toggle("off", !e.target.checked);
  updateSummary();
});
$("#list").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-name]");
  if (b) { $("#q").value = b.dataset.name; render(); window.scrollTo({ top: 0 }); }
});
render();
</script>
</body>
</html>
"""
