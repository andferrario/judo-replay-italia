"""Self-contained HTML page for one tournament.

Three views: Categories (podiums, then each category's ranking and contests by round),
Athletes (each athlete's bouts, search, region and province filters, selection) and Clubs
(regions, provinces and clubs with athletes and medals). Categories and Athletes can be copied
as WhatsApp-ready text.
"""

from __future__ import annotations

import html
import json
from dataclasses import asdict
from pathlib import Path

from .athletes import records
from .categories import views
from .clubs import regions
from .tournament import Tournament


def build(t: Tournament) -> str:
    recs = records(t)
    data = {
        "title": t.title,
        "subtitle": " · ".join(x for x in (_dates(t), t.place) if x),
        "header": " · ".join(x for x in (t.title, share_dates(t.date_from, t.date_to)) if x),
        "athletes": [asdict(r) for r in recs],
        "regions": [asdict(r) for r in regions(recs)],
        "categories": [asdict(v) for v in views(t)],
    }
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return (_TEMPLATE.replace("__TITLE__", html.escape(t.title))
            .replace("__DESCRIPTION__", html.escape(data["subtitle"]))
            .replace("__DATA__", payload))


def write(t: Tournament, folder: Path) -> Path:
    out = folder / "index.html"
    out.write_text(build(t), encoding="utf-8")
    return out


_MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def share_dates(date_from: str, date_to: str) -> str:
    """'2026-11-07', '2026-11-08' → '7–8 Nov 2026'. WhatsApp turns ISO dates into calendar links."""
    def parts(d: str) -> tuple[int, str, str]:
        y, m, dd = d.split("-")
        return int(dd), _MONTHS[int(m) - 1], y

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
<meta name="description" content="__DESCRIPTION__">
<style>
:root { --bg:#fafaf9; --fg:#1c1917; --muted:#78716c; --line:#e7e5e4; --card:#fff; --hover:#f5f5f4;
        --accent:#b91c1c; --won:#15803d; --lost:#b91c1c; --btn:#1c1917; --btn-fg:#fff; }
@media (prefers-color-scheme: dark) {
  :root { --bg:#1c1917; --fg:#f5f5f4; --muted:#a8a29e; --line:#44403c; --card:#292524; --hover:#35302d;
          --accent:#f87171; --won:#4ade80; --lost:#f87171; --btn:#f5f5f4; --btn-fg:#1c1917; }
}
* { box-sizing: border-box; }
body { margin:0; background:var(--bg); color:var(--fg);
       font:15px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width:900px; margin:0 auto; padding:24px 16px 96px; }
h1 { font-size:22px; margin:0 0 4px; }
h2 { font-size:15px; margin:24px 0 10px; color:var(--muted); font-weight:600; }
.sub { color:var(--muted); margin:0 0 16px; }
nav { display:flex; gap:4px; border-bottom:1px solid var(--line); margin-bottom:16px; }
nav a { padding:8px 14px; color:var(--muted); text-decoration:none; font-weight:600;
        border-bottom:2px solid transparent; margin-bottom:-1px; }
nav a.on { color:var(--fg); border-bottom-color:var(--accent); }
.bar { display:flex; align-items:center; gap:8px; flex-wrap:wrap; margin:12px 0 16px; }
.summary { color:var(--muted); margin-right:auto; }
input[type=search] { width:100%; font:inherit; color:inherit; background:var(--card);
  border:1px solid var(--line); border-radius:10px; padding:12px 14px; }
input[type=search]:focus { outline:2px solid var(--accent); outline-offset:1px; }
button.act { font:inherit; font-size:14px; border-radius:9px; padding:8px 12px; cursor:pointer;
  border:1px solid var(--line); background:var(--card); color:var(--fg); }
button.act.primary { background:var(--btn); color:var(--btn-fg); border-color:var(--btn); font-weight:600; }
button.act:disabled { opacity:.45; cursor:default; }
button.link, a.back { all:unset; cursor:pointer; color:var(--muted); font-size:14px; text-decoration:underline; }
button.name { all:unset; cursor:pointer; }
button.name:hover { color:var(--accent); text-decoration:underline; }
.card { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:12px 14px; }
.grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(260px, 1fr)); gap:10px; }
a.cat { display:block; color:inherit; text-decoration:none; }
a.cat:hover { background:var(--hover); }
.cat-name { font-weight:700; display:flex; justify-content:space-between; align-items:baseline; }
.cat-name span { color:var(--muted); font-weight:400; font-size:13px; }
.podium { margin:6px 0 0; padding:0; list-style:none; font-size:14px; }
.podium li { padding:1px 0; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.club { color:var(--muted); font-size:13px; }
.ranking { list-style:none; margin:0; padding:0; }
.ranking li { display:grid; grid-template-columns:36px 1fr; padding:6px 0; border-top:1px solid var(--line); }
.ranking li:first-child { border-top:0; }
.place { color:var(--muted); font-variant-numeric:tabular-nums; }
details { margin-top:10px; }
summary { cursor:pointer; font-weight:600; padding:6px 0; }
summary span { color:var(--muted); font-weight:400; }
.rows { list-style:none; margin:0; padding:0; }
.rows li { display:grid; grid-template-columns:1fr auto; gap:10px; align-items:baseline;
           padding:6px 0; border-top:1px solid var(--line); font-size:14px; }
.win { font-weight:700; }
.vs { color:var(--muted); margin:0 6px; }
a.play { color:var(--accent); text-decoration:none; font-weight:600; white-space:nowrap; }
a.play:hover { text-decoration:underline; }
.none { color:var(--muted); font-size:13px; white-space:nowrap; }
.ath { margin-bottom:10px; }
.ath.off { opacity:.5; }
.head { display:flex; align-items:baseline; gap:10px; }
.head input { transform:translateY(2px); accent-color:var(--accent); width:16px; height:16px; flex:none; }
.medal { margin-left:auto; font-size:18px; }
.bouts { margin:8px 0 0 26px; padding:0; list-style:none; }
.bouts li { display:grid; grid-template-columns:118px 1fr auto auto; gap:10px; align-items:baseline;
            padding:5px 0; border-top:1px solid var(--line); font-size:14px; }
.round { color:var(--muted); }
.res { font-size:13px; font-weight:600; }
.res.w { color:var(--won); } .res.l { color:var(--lost); }
.empty { color:var(--muted); padding:24px 0; }
.filters { display:flex; gap:8px; flex-wrap:wrap; }
.filters input[type=search] { flex:1 1 260px; width:auto; min-width:0; }
.filters select { font:inherit; color:inherit; background:var(--card); border:1px solid var(--line);
                  border-radius:10px; padding:10px 12px; max-width:100%; }
h2 a { color:inherit; text-decoration:none; }
h2 a:hover, .prov-name:hover, .club-row:hover .club-name { color:var(--accent); }
.prov-name { display:flex; justify-content:space-between; align-items:baseline; font-weight:700;
             color:inherit; text-decoration:none; }
.prov-name span, .count { color:var(--muted); font-weight:400; font-size:13px; }
.club-row { display:flex; justify-content:space-between; gap:8px; padding:4px 0; font-size:14px;
            color:inherit; text-decoration:none; border-top:1px solid var(--line); }
.club-row:first-of-type { margin-top:6px; }
.toast { position:fixed; left:50%; bottom:24px; transform:translateX(-50%); background:var(--btn);
         color:var(--btn-fg); padding:10px 16px; border-radius:10px; font-size:14px; opacity:0;
         transition:opacity .2s; pointer-events:none; }
.toast.show { opacity:1; }
@media (max-width:560px) {
  .bouts { margin-left:0; }
  .bouts li { grid-template-columns:1fr auto auto; }
  .bouts .round { grid-column:1 / -1; }
}
</style>
</head>
<body>
<main>
  <h1>__TITLE__</h1>
  <p class="sub" id="sub"></p>
  <nav><a href="#" id="tab-cat">Categories</a><a href="#athletes" id="tab-ath">Athletes</a><a href="#clubs" id="tab-club">Clubs</a></nav>
  <div id="view"></div>
</main>
<div class="toast" id="toast"></div>
<script>
const DATA = __DATA__;
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const fold = (s) => s.normalize("NFD").replace(/[\\u0300-\\u036f]/g, "").toLowerCase();
const MEDAL = { gold: "🥇", silver: "🥈", bronze: "🥉" };
const PLACE_MEDAL = { 1: "🥇", 2: "🥈", 3: "🥉" };
const CATS = DATA.categories.map((c, i) => ({ ...c, id: i }));
const ATH = DATA.athletes.map((a, i) => ({ ...a, id: i, hay: fold([a.name, a.club, a.category].join(" ")) }));
const deselected = new Set();
let visible = [];
let exportText = () => "";

$("#sub").textContent = DATA.subtitle;
const nameBtn = (name) => `<button class="name" data-name="${esc(name)}">${esc(name)}</button>`;
const catTitle = (c) => `${c.age} ${c.name}`;

// ---------- routing: #  |  #category/<id>  |  #athletes?q=&region=&province=  |  #clubs ----------
const OTHER = "Other";  // athletes whose region or province is unknown
const athletesHash = (o) => "#athletes?" + new URLSearchParams(Object.entries(o).filter(([, v]) => v));
function route() {
  const [path, query] = location.hash.slice(1).split("?");
  const params = new URLSearchParams(query || "");
  $("#tab-cat").classList.toggle("on", !path.startsWith("athletes") && !path.startsWith("clubs"));
  $("#tab-ath").classList.toggle("on", path.startsWith("athletes"));
  $("#tab-club").classList.toggle("on", path.startsWith("clubs"));
  if (path.startsWith("category/")) return showCategory(CATS[Number(path.split("/")[1])]);
  if (path.startsWith("athletes")) {
    return showAthletes(params.get("q") || "", params.get("region") || "", params.get("province") || "");
  }
  if (path.startsWith("clubs")) return showClubs();
  showOverview();
}
window.addEventListener("hashchange", route);

function toolbar(summary) {
  return `<div class="bar"><span class="summary" id="summary">${summary}</span>
    <button class="act" id="download">Download .txt</button>
    <button class="act primary" id="copy">Copy for WhatsApp</button></div>`;
}

// ---------- Categories overview ----------
function podiumLines(c) {
  return c.ranking.filter((r) => r.place <= 3)
    .map((r) => `<li>${PLACE_MEDAL[r.place]} ${esc(r.name)} <span class="club">${esc(r.club)}</span></li>`).join("");
}

function showOverview() {
  let out = toolbar(`${CATS.length} categories`), age = null;
  for (const c of CATS) {
    if (c.age !== age) { out += (age === null ? "" : "</div>") + `<h2>${esc(c.age)}</h2><div class="grid">`; age = c.age; }
    out += `<a class="card cat" href="#category/${c.id}">
      <div class="cat-name">${esc(c.name)} <span>${c.athletes} athletes</span></div>
      <ul class="podium">${podiumLines(c) || `<li class="club">No results yet</li>`}</ul></a>`;
  }
  $("#view").innerHTML = out + (age === null ? "" : "</div>");
  exportText = () => [DATA.header, ...CATS.filter((c) => c.ranking.length).map((c) => categoryText(c, false))].join("\\n\\n");
  bindExport("podiums");
}

// ---------- WhatsApp text helpers ----------
// Short lines so nothing wraps badly on a phone; one bullet per bout or placing.
const isFamily = (w) => w === w.toUpperCase() && /\\p{L}/u.test(w);
function shortName(name) {           // "Aaron Isaac Serse FRAZZINI" → "A. FRAZZINI"
  const words = name.split(" ");
  const given = words.filter((w) => !isFamily(w)), family = words.filter(isFamily);
  if (!family.length) return name;
  return (given.length ? given[0][0] + ". " : "") + family.join(" ");
}
function surname(name) {             // "Giuseppe BRACCIOFORTE" → "Braccioforte"
  const family = name.split(" ").filter(isFamily);
  if (!family.length) return name;
  return family.map((w) => w.toLowerCase().replace(/(^|[\\s'-])\\p{L}/gu, (m) => m.toUpperCase())).join(" ");
}
const ROUND_SHORT = { "Quarter-final": "QF", "Semi-final": "SF", "Repechage final": "Rep F" };
const shortRound = (r) => ROUND_SHORT[r] || r.replace(/^Repechage /, "Rep ");
const shortLink = (l) => l.replace(/^https?:\\/\\//, "");
const shortCat = (c) => `${c.name} · ${c.age}`;

// ---------- Category detail ----------
function categoryText(c, full) {
  const lines = c.ranking.filter((r) => full || r.place <= 3).map((r) =>
    `- ${PLACE_MEDAL[r.place] || r.place + "."} ${shortName(r.name)}${r.club ? ` · ${r.club}` : ""}`);
  if (c.final_link) lines.push(`▶ Final ${shortLink(c.final_link)}`);
  return [`*${shortCat(c)}*`, ...lines].join("\\n");
}

function showCategory(c) {
  if (!c) return showOverview();
  let out = `<p><a class="back" href="#">← All categories</a></p>
    <h2 style="color:var(--fg);font-size:18px">${esc(catTitle(c))} <span class="club">· ${c.athletes} athletes</span></h2>`;
  out += toolbar("");
  if (c.ranking.length) {
    out += `<div class="card"><ul class="ranking">${c.ranking.map((r) =>
      `<li><span class="place">${PLACE_MEDAL[r.place] || r.place}</span>
        <span>${nameBtn(r.name)} <span class="club">${esc(r.club)}</span></span></li>`).join("")}</ul></div>`;
  }
  for (const g of c.rounds) {
    out += `<details ${g.open ? "open" : ""}><summary>${esc(g.round)} <span>· ${g.contests.length}</span></summary>
      <ul class="rows">${g.contests.map((x) => `<li><span>
        <span class="${x.winner === "white" ? "win" : ""}">${nameBtn(x.white.name)}</span><span class="vs">vs</span>
        <span class="${x.winner === "blue" ? "win" : ""}">${nameBtn(x.blue.name)}</span></span>
        ${x.walkover ? `<span class="none">walkover</span>` : x.link
          ? `<a class="play" href="${esc(x.link)}" target="_blank" rel="noopener">Watch ▶</a>` : `<span class="none">–</span>`}
      </li>`).join("")}</ul></details>`;
  }
  $("#view").innerHTML = out;
  exportText = () => [DATA.header, categoryText(c, true)].join("\\n\\n");
  bindExport(catTitle(c));
  window.scrollTo({ top: 0 });
}

// ---------- Athletes ----------
const regionOf = (a) => a.region || OTHER;
const provinceOf = (a) => a.province || OTHER;

function provinceOptions(region) {
  const list = region
    ? (DATA.regions.find((r) => r.name === region)?.provinces || []).map((p) => p.name)
    : [...new Set(DATA.regions.flatMap((r) => r.provinces.map((p) => p.name)))].sort((a, b) => a.localeCompare(b));
  return `<option value="">All provinces</option>` + list.map((p) => `<option>${esc(p)}</option>`).join("");
}

function showAthletes(query, region, province) {
  $("#view").innerHTML = `<div class="filters">
      <input id="q" type="search" placeholder="Search athlete, club, category…" autocomplete="off">
      <select id="region" aria-label="Region"><option value="">All regions</option>${
        DATA.regions.map((r) => `<option>${esc(r.name)}</option>`).join("")}</select>
      <select id="province" aria-label="Province"></select>
    </div>
    <div class="bar"><span class="summary" id="summary"></span>
      <button class="link" id="all">Select all</button> <button class="link" id="none">Select none</button>
      <button class="act" id="download">Download .txt</button>
      <button class="act primary" id="copy">Copy for WhatsApp</button></div>
    <div id="list"></div>`;
  const q = $("#q"), reg = $("#region"), prov = $("#province");
  q.value = query;
  reg.value = region;
  prov.innerHTML = provinceOptions(reg.value);
  prov.value = province;
  const update = () => {
    history.replaceState(null, "", athletesHash({ q: q.value, region: reg.value, province: prov.value }));
    renderAthletes();
  };
  q.addEventListener("input", update);
  reg.addEventListener("change", () => {
    const keep = prov.value;
    prov.innerHTML = provinceOptions(reg.value);
    prov.value = [...prov.options].some((o) => o.value === keep) ? keep : "";
    update();
  });
  prov.addEventListener("change", update);
  $("#all").addEventListener("click", () => { visible.forEach((a) => deselected.delete(a.id)); renderAthletes(); });
  $("#none").addEventListener("click", () => { visible.forEach((a) => deselected.add(a.id)); renderAthletes(); });
  $("#list").addEventListener("change", (e) => {
    const id = Number(e.target.dataset.id);
    if (e.target.checked) deselected.delete(id); else deselected.add(id);
    e.target.closest(".ath").classList.toggle("off", !e.target.checked);
    athleteSummary();
  });
  exportText = () => {
    const sel = selectedAthletes();
    const clubs = new Set(sel.map((a) => a.club));
    const oneClub = clubs.size === 1 && sel[0].club ? sel[0].club : null;
    const header = oneClub ? `*${oneClub}* · ${DATA.header}` : DATA.header;
    return [header, ...sel.map((a) => athleteText(a, !oneClub))].join("\\n\\n");
  };
  bindExport(null);
  renderAthletes();
  if (!query && !region && !province) q.focus();
}

function renderAthletes() {
  const words = fold($("#q").value).split(/\\s+/).filter(Boolean);
  const region = $("#region").value, province = $("#province").value;
  visible = ATH.filter((a) => (!region || regionOf(a) === region) && (!province || provinceOf(a) === province)
    && words.every((w) => a.hay.includes(w)));
  $("#list").innerHTML = visible.map((a) => {
    const on = !deselected.has(a.id);
    return `<section class="card ath${on ? "" : " off"}">
      <div class="head"><input type="checkbox" data-id="${a.id}" ${on ? "checked" : ""} aria-label="Include ${esc(a.name)}">
        <span><b>${esc(a.name)}</b> <span class="club">${esc(a.club)} · ${esc(a.category)}</span></span>
        <span class="medal">${MEDAL[a.medal] || ""}</span></div>
      <ul class="bouts">${a.bouts.map((b) => `<li>
        <span class="round">${esc(b.round)}</span>
        <span>vs ${nameBtn(b.opponent.name)}</span>
        <span class="res ${b.won ? "w" : b.won === false ? "l" : ""}">${b.won ? "won" : b.won === false ? "lost" : ""}${b.walkover ? " (walkover)" : ""}</span>
        ${b.link ? `<a class="play" href="${esc(b.link)}" target="_blank" rel="noopener">Watch ▶</a>` : `<span class="none">–</span>`}
      </li>`).join("")}</ul></section>`;
  }).join("") || `<p class="empty">No athletes found.</p>`;
  athleteSummary();
}

const selectedAthletes = () => visible.filter((a) => !deselected.has(a.id));

function athleteSummary() {
  const sel = selectedAthletes();
  const m = { gold: 0, silver: 0, bronze: 0 };
  for (const a of visible) if (a.medal) m[a.medal]++;
  const medals = Object.entries(m).filter(([, n]) => n).map(([k, n]) => `${MEDAL[k]} ${n}`).join("  ");
  $("#summary").textContent = `${visible.length} athlete${visible.length === 1 ? "" : "s"}`
    + (medals ? ` · ${medals}` : "") + (sel.length !== visible.length ? ` · ${sel.length} selected` : "");
  $("#copy").disabled = $("#download").disabled = sel.length === 0;
}

function athleteText(a, withClub) {
  const head = `*${shortName(a.name)}*` + (withClub && a.club ? ` (${a.club})` : "")
             + (a.category ? ` · ${a.category}` : "") + (a.medal ? ` ${MEDAL[a.medal]}` : "");
  const lines = a.bouts.map((b) => {
    const res = b.won ? "✅ " : b.won === false ? "❌ " : "";
    const tail = b.walkover ? " (walkover)" : b.link ? ` ${shortLink(b.link)}` : "";
    return `- ${res}${shortRound(b.round)} vs ${surname(b.opponent.name)}${tail}`;
  });
  return [head, ...lines].join("\\n");
}

// ---------- Clubs ----------
function medalText(m) {
  return [["gold", m.gold], ["silver", m.silver], ["bronze", m.bronze]]
    .filter(([, n]) => n).map(([k, n]) => `${MEDAL[k]}${n}`).join(" ");
}
const countText = (x) => `${x.athletes} athlete${x.athletes === 1 ? "" : "s"}${medalText(x.medals) ? " · " + medalText(x.medals) : ""}`;

function showClubs() {
  let out = `<p class="summary">${DATA.regions.length} regions · click a region, province or club to see its athletes</p>`;
  for (const r of DATA.regions) {
    out += `<h2><a href="${athletesHash({ region: r.name })}">${esc(r.name)}</a> <span class="count">· ${countText(r)}</span></h2>
      <div class="grid">${r.provinces.map((p) => `<div class="card">
        <a class="prov-name" href="${athletesHash({ region: r.name, province: p.name })}">${esc(p.name)} <span>${countText(p)}</span></a>
        ${p.clubs.map((c) => `<a class="club-row" href="${athletesHash({ q: c.name, region: r.name, province: p.name })}">
          <span class="club-name">${esc(c.name)}</span><span class="count">${countText(c)}</span></a>`).join("")}
      </div>`).join("")}</div>`;
  }
  $("#view").innerHTML = out;
  window.scrollTo({ top: 0 });
}

// ---------- export ----------
function bindExport(fileHint) {
  $("#copy").addEventListener("click", copy);
  $("#download").addEventListener("click", () => download(fileHint ?? $("#q")?.value ?? ""));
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
  toast("Copied");
}

function download(hint) {
  const slug = (s) => fold(s).replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  const blob = new Blob([exportText() + "\\n"], { type: "text/plain;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = [slug(DATA.title), slug(hint)].filter(Boolean).join("-") + ".txt";
  a.click(); URL.revokeObjectURL(a.href);
}

// Clicking any athlete name opens their bouts.
$("#view").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-name]");
  if (b) location.hash = athletesHash({ q: b.dataset.name });
});
route();
</script>
</body>
</html>
"""
