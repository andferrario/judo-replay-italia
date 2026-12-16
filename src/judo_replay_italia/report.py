"""Self-contained HTML page for one tournament, in Italian.

Two views: Categories (podiums, then each category's ranking and its draw as JudoManager lays
it out) and Search (athletes by name, club, region and province with their bouts; with nothing
searched, clubs by region and province). Both can be copied as WhatsApp-ready text.
"""

from __future__ import annotations

import html
import json
from dataclasses import asdict
from pathlib import Path

from .athletes import records
from .categories import views
from .clubs import regions
from .site import SITE_NAME, SITE_URL, feedback_url, preview_tags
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
            .replace("__FEEDBACK__", html.escape(feedback_url(t.title))).replace("__SITE__", SITE_NAME)
            .replace("__TITLE__", html.escape(t.title))
            .replace("__DESCRIPTION__", html.escape(subtitle))
            .replace("__DATES__", html.escape(" ".join(x for x in (t.date_from, t.date_to) if x)))
            .replace("__COUNTS__", f"{len(data['categories'])} {len(t.contests)}")
            .replace("__DATA__", payload))


def write(t: Tournament, folder: Path) -> Path:
    out = folder / "index.html"
    out.write_text(build(t), encoding="utf-8")
    return out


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
<style>
:root { --blue:#0f4fc4; --navy:#0a2a6b; --yellow:#ffd23f; --bg:#eef2f8; --fg:#0b1f44; --muted:#6b7a99;
        --line:#e3e9f3; --card:#fff; --hover:#f5f8fd; --won:#14804a; --won-bg:#e2f6ea; --lost:#c42b3c; --lost-bg:#fde7e9;
        --gold:#c99700; --silver:#8a97ad; --bronze:#b0673a;
        --cond:"Avenir Next Condensed", "Roboto Condensed", "sans-serif-condensed", "Arial Narrow", sans-serif; }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--fg);
       font:15px/1.45 -apple-system, system-ui, "Segoe UI", Roboto, sans-serif; }
.hero { background:linear-gradient(135deg, var(--navy), var(--blue)); color:#fff; }
.hero-in, main, .tabs-in { max-width:900px; margin:0 auto; padding-left:16px; padding-right:16px; }
.hero-in { padding-top:18px; padding-bottom:18px; }
.home { color:#c9d8f5; font-size:13px; text-decoration:none; font-weight:600; }
.home:hover { color:#fff; }
.eyebrow { font-size:12px; letter-spacing:.12em; text-transform:uppercase; font-weight:700; opacity:.8; margin-top:12px; }
h1 { font:800 30px/1.05 var(--cond); text-transform:uppercase; margin:6px 0 4px; letter-spacing:.01em; }
.meta { font-size:13px; opacity:.85; }
.tabs { background:var(--navy); position:sticky; top:0; z-index:5; }
.tabs-in { display:flex; }
.tabs a { flex:1; max-width:180px; text-align:center; padding:11px 0; color:#9db6e8; text-decoration:none;
          font:700 14px var(--cond); text-transform:uppercase; letter-spacing:.08em; border-bottom:3px solid transparent; }
.tabs a.on { color:#fff; border-bottom-color:var(--yellow); }
main { padding-top:14px; padding-bottom:96px; }
h2 { font:800 18px var(--cond); text-transform:uppercase; letter-spacing:.04em; margin:22px 0 10px; color:var(--navy); }
.bar { display:flex; align-items:center; gap:8px; flex-wrap:wrap; margin:6px 0 14px; }
.summary { color:var(--muted); margin-right:auto; font-size:14px; }
input[type=search] { width:100%; font:inherit; color:inherit; background:var(--card); border:0;
  border-radius:99px; padding:12px 18px; box-shadow:0 1px 3px rgba(10,42,107,.15); }
input[type=search]:focus { outline:2px solid var(--blue); outline-offset:1px; }
button.act { font:700 14px var(--cond); text-transform:uppercase; letter-spacing:.06em; border-radius:8px;
  padding:9px 14px; cursor:pointer; border:0; background:var(--card); color:var(--navy);
  box-shadow:0 1px 2px rgba(10,42,107,.15); }
button.act.primary { background:var(--yellow); }
button.act:disabled { opacity:.45; cursor:default; }
button.link, a.back { all:unset; cursor:pointer; color:var(--blue); font-size:14px; font-weight:600; }
button.name { all:unset; cursor:pointer; }
button.name:hover { color:var(--blue); text-decoration:underline; }
.card { background:var(--card); border-radius:10px; padding:12px 14px; box-shadow:0 1px 2px rgba(10,42,107,.08); }
.grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(260px, 1fr)); gap:10px; }
a.cat { display:block; color:inherit; text-decoration:none; }
a.cat:hover { background:var(--hover); }
.cat-name { font:800 20px var(--cond); text-transform:uppercase; display:flex; justify-content:space-between; align-items:baseline; }
.cat-name span { color:var(--muted); font:600 12px -apple-system, system-ui, sans-serif; text-transform:none; }
.podium { margin:6px 0 0; padding:0; list-style:none; font-size:14px; }
.podium li { display:flex; gap:8px; align-items:baseline; padding:4px 0; border-top:1px solid var(--line); white-space:nowrap; }
.podium li:first-child { border-top:0; }
.podium .club { margin-left:auto; overflow:hidden; text-overflow:ellipsis; }
.pl { font:800 14px var(--cond); width:14px; text-align:center; flex:none; color:var(--muted); }
.pl.p1 { color:var(--gold); } .pl.p2 { color:var(--silver); } .pl.p3 { color:var(--bronze); }
.club { color:var(--muted); font-size:12px; text-transform:uppercase; }
.ranking { list-style:none; margin:0; padding:0; }
.ranking li { display:flex; gap:10px; align-items:baseline; padding:7px 0; border-top:1px solid var(--line); }
.ranking li:first-child { border-top:0; }
.none { color:var(--muted); font-size:13px; white-space:nowrap; }
.ath { margin-bottom:10px; }
.head { display:flex; align-items:baseline; gap:10px; }
.head b { font:800 17px var(--cond); text-transform:uppercase; }
.head > span:first-child { flex:1; min-width:0; }
button.act svg { vertical-align:-2px; }
.share-one { all:unset; cursor:pointer; flex:none; align-self:center; width:32px; height:32px; border-radius:50%;
  display:grid; place-items:center; color:var(--blue); background:#e8eefa; }
.share-one:hover { background:#d6e1f6; }
.medal { margin-left:auto; font-size:18px; }
.bouts { margin-top:10px; display:grid; gap:8px; }
.bout { display:flex; align-items:center; gap:12px; padding:10px 12px; border-radius:10px; background:#f3f6fc;
        color:inherit; text-decoration:none; }
a.bout:hover { background:#e6edf9; }
/* Won or lost at a glance: a thick coloured edge, the box itself stays neutral. */
.bout.w, .bout.l { border-left:7px solid; padding-left:10px; }
.bout.w { border-left-color:var(--won); } .bout.l { border-left-color:var(--lost); }
a.bout:active { background:#d6e1f6; }
.bout .txt { flex:1; min-width:0; display:flex; flex-direction:column; gap:2px; }
.bout .opp { font-size:15px; }
.bout .res { margin-left:6px; }
.bout .go { flex:none; display:flex; align-items:center; gap:7px; color:var(--blue);
            font:800 13px var(--cond); text-transform:uppercase; letter-spacing:.06em; }
.bout .go i { font-style:normal; width:32px; height:32px; border-radius:50%; background:var(--blue); color:#fff;
              display:grid; place-items:center; font-size:11px; padding-left:2px; box-sizing:border-box; }
.bout.off .go { color:var(--muted); font-weight:600; text-transform:none; letter-spacing:0; font-family:inherit; font-size:12px; }
.round { color:var(--blue); font:800 13px var(--cond); text-transform:uppercase; letter-spacing:.04em; }
.res { font:800 11px var(--cond); text-transform:uppercase; letter-spacing:.06em; padding:2px 7px; border-radius:4px; }
.res.w { color:var(--won); background:var(--won-bg); } .res.l { color:var(--lost); background:var(--lost-bg); }
.empty { color:var(--muted); padding:24px 0; }
.filters { display:flex; gap:8px; flex-wrap:wrap; }
.filters input[type=search] { flex:1 1 260px; width:auto; min-width:0; }
.selects { display:flex; gap:8px; flex:1 1 260px; min-width:0; }
.selects select { flex:1; min-width:0; }
.chip { display:inline-flex; align-items:center; gap:6px; margin:10px 0 0; background:var(--navy); color:#fff;
        border-radius:99px; padding:5px 6px 5px 12px; font-size:13px; }
.chip button { all:unset; cursor:pointer; width:22px; height:22px; border-radius:50%; background:rgba(255,255,255,.2);
               display:grid; place-items:center; font-size:11px; }
button.act.more { display:block; width:100%; padding:12px; }
.hint { color:var(--muted); font-size:14px; margin:14px 0 10px; }
details.region { background:var(--card); border-radius:10px; margin-bottom:8px; box-shadow:0 1px 2px rgba(10,42,107,.08); }
details.region summary { display:flex; justify-content:space-between; align-items:baseline; gap:10px; cursor:pointer;
  padding:12px 14px; font:800 17px var(--cond); text-transform:uppercase; letter-spacing:.03em; color:var(--navy); list-style:none; }
details.region summary::-webkit-details-marker { display:none; }
details.region summary::after { content:"▾"; color:var(--blue); margin-left:6px; }
details.region[open] summary::after { content:"▴"; }
details.region summary > span:first-child { margin-right:auto; }
details.region summary .count { white-space:nowrap; font-size:12px; }
.region-in { padding:0 14px 10px; }
.region-in.card { padding:12px 14px; margin-bottom:8px; }
.prov { padding:8px 0; border-top:1px solid var(--line); }
.filters select { font:600 14px -apple-system, system-ui, sans-serif; color:var(--navy); background:var(--card); border:0;
                  border-radius:8px; padding:10px 12px; max-width:100%; box-shadow:0 1px 2px rgba(10,42,107,.15); }
h2 a { color:inherit; text-decoration:none; }
h2 a:hover, .prov-name:hover, .club-row:hover .club-name { color:var(--blue); }
.prov-name { display:flex; justify-content:space-between; align-items:baseline; font:800 17px var(--cond);
             text-transform:uppercase; color:inherit; text-decoration:none; }
.prov-name span, .count { color:var(--muted); font:400 13px -apple-system, system-ui, sans-serif; text-transform:none; }
.club-row { display:flex; justify-content:space-between; gap:8px; padding:5px 0; font-size:14px;
            color:inherit; text-decoration:none; border-top:1px solid var(--line); }
.club-row:first-of-type { margin-top:6px; }
.bracket { display:flex; gap:14px; overflow-x:auto; padding:2px 2px 14px; scroll-snap-type:x proximity; }
.b-col { flex:none; width:190px; display:flex; flex-direction:column; scroll-snap-align:start; }
.b-col h5 { margin:0 0 8px; font:800 13px var(--cond); text-transform:uppercase; letter-spacing:.08em; color:var(--blue); }
.b-ms { flex:1; display:flex; flex-direction:column; justify-content:space-around; gap:10px; }
.panel { background:var(--card); border-radius:12px; box-shadow:0 1px 3px rgba(10,42,107,.12); margin:0 0 14px; overflow:hidden; }
.panel-h { background:var(--navy); color:#fff; font:800 15px var(--cond); text-transform:uppercase; letter-spacing:.08em; padding:8px 14px; }
.panel.final .panel-h { background:var(--yellow); color:var(--navy); }
.panel.rep .panel-h { background:#5b6b8c; }
.panel .bracket { padding:12px 14px 14px; gap:22px; scroll-padding-left:14px; }
.panel .m { background:#f4f7fc; box-shadow:none; border:1px solid var(--line); position:relative; }
.b-ms.paired { justify-content:stretch; gap:0; }
.pair { flex:1; display:flex; flex-direction:column; justify-content:space-around; gap:10px; position:relative; padding:5px 0; }
.panel .pair.join::after { content:""; position:absolute; right:-11px; top:25%; bottom:25%; width:11px;
  border:2px solid #c9d6ec; border-left:0; border-radius:0 6px 6px 0; }
.panel .b-ms.in .m:not(.empty)::before { content:""; position:absolute; right:100%; top:50%; width:11px; border-top:2px solid #c9d6ec; }
.panel .b-ms.straight .m:not(.empty)::after { content:""; position:absolute; left:100%; top:50%; width:11px; border-top:2px solid #c9d6ec; }
.m { display:flex; align-items:center; background:var(--card); border-radius:8px; box-shadow:0 1px 2px rgba(10,42,107,.12); }
.m.empty { visibility:hidden; min-height:58px; }
.m-sides { flex:1; min-width:0; padding:4px 10px; }
.m-side { white-space:nowrap; overflow:hidden; text-overflow:ellipsis; font-size:13px; color:var(--muted); padding:4px 0; }
.m-side + .m-side { border-top:1px solid var(--line); }
.m-side.w { color:var(--fg); font-weight:700; }
.m-side.bye { font-style:italic; font-size:12px; }
.pbtn { flex:none; width:30px; height:30px; margin-right:8px; border-radius:50%; background:var(--blue); color:#fff;
        display:grid; place-items:center; font-size:10px; text-decoration:none; }
.pbtn:hover { background:var(--navy); }
.wo { flex:none; margin-right:8px; font-size:10px; line-height:1.2; color:var(--muted); text-align:right; }
main > .fb { text-align:center; color:var(--muted); font-size:13px; margin:36px 0 0; }
main > .fb a { color:var(--blue); font-weight:600; }
.toast { position:fixed; left:50%; bottom:24px; transform:translateX(-50%); background:var(--navy);
         color:#fff; padding:10px 16px; border-radius:10px; font-size:14px; opacity:0;
         transition:opacity .2s; pointer-events:none; }
.toast.show { opacity:1; }
@media (max-width:560px) {
  h1 { font-size:26px; }
  input[type=search], .filters select { font-size:16px; }
}
</style>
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
<div class="toast" id="toast"></div>
<script>
const DATA = __DATA__;
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const fold = (s) => s.normalize("NFD").replace(/[\\u0300-\\u036f]/g, "").toLowerCase();
const MEDAL = { gold: "🥇", silver: "🥈", bronze: "🥉" };
const PLACE_MEDAL = { 1: "🥇", 2: "🥈", 3: "🥉" };
const CATS = DATA.categories.map((c, i) => ({ ...c, id: i }));
// Search finds the text anywhere ("kumiai" also finds "ASDKUMIAI"), but lists first the athletes
// with a word that starts with it ("como": Como clubs before Giacomo).
const tokens = (s) => fold(s).split(/[^a-z0-9]+/).filter(Boolean);
const ATH = DATA.athletes.map((a, i) => {
  const words = tokens([a.name, a.club, a.category].join(" "));
  return { ...a, id: i, words, hay: words.join(" ") };
});
const PAGE = 40;  // athletes drawn at a time, so typing stays quick on a phone
let visible = [];
let exportText = () => "";
// A phone opens its own share menu (WhatsApp, Telegram, …); a computer copies the text instead.
const CAN_SHARE = !!navigator.share && matchMedia("(pointer: coarse)").matches;
const icon = (d) => `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg>`;
const SHARE_ICON = CAN_SHARE ? icon("M12 15V3M7 8l5-5 5 5M5 13v7h14v-7") : icon("M9 9h11v11H9zM5 15H4V4h11v1");
const SHARE_VERB = CAN_SHARE ? "Condividi" : "Copia";

$("#sub").textContent = DATA.subtitle;
$("#meta").textContent = `${CATS.length} categorie · ${DATA.contests} incontri`;
// Labels come from JudoManager in English; the page is in Italian.
const AGE_IT = { Seniors: "Seniores", Juniors: "Juniores", Cadets: "Cadetti", Veterans: "Master", Male: "Maschile", Female: "Femminile" };
const ageIt = (a) => a.split(" - ").map((w) => AGE_IT[w] || w).join(" ");
const ROUND_IT = { "Quarter-final": "Quarti", "Semi-final": "Semifinale", "Repechage final": "Finale ripescaggi",
                   "Bronze": "Bronzo", "Final": "Finale" };
const roundIt = (r) => ROUND_IT[r] || r.replace(/^Repechage /, "Ripescaggio ");
const nameBtn = (name, label = name) => `<button class="name" data-name="${esc(name)}">${esc(label)}</button>`;
const catTitle = (c) => `${c.name} ${ageIt(c.age)}`;

// ---------- routing: #  |  #category/<id>  |  #search?q=&region=&province=&club= ----------
const OTHER = "Other";
const placeName = (n) => (n === OTHER ? "Altro" : n);  // athletes whose region or province is unknown
const searchHash = (o) => "#search?" + new URLSearchParams(Object.entries(o).filter(([, v]) => v));
function route() {
  const [path, query] = location.hash.slice(1).split("?");
  const params = new URLSearchParams(query || "");
  const search = ["search", "athletes", "clubs"].includes(path);  // the last two: links from older pages
  $("#tab-cat").classList.toggle("on", !search);
  $("#tab-search").classList.toggle("on", search);
  if (path.startsWith("category/")) return showCategory(CATS[Number(path.split("/")[1])]);
  if (search) {
    const p = (k) => params.get(k) || "";
    return showSearch(p("q"), p("region"), p("province"), p("club"));
  }
  showOverview();
}
window.addEventListener("hashchange", route);

function toolbar(summary, label = CAN_SHARE ? "Condividi" : "Copia testo") {
  return `<div class="bar"><span class="summary" id="summary">${summary}</span>
    <button class="act primary" id="share">${SHARE_ICON} ${label}</button></div>`;
}

// ---------- Categories overview ----------
function podiumLines(c) {
  return c.ranking.filter((r) => r.place <= 3)
    .map((r) => `<li><span class="pl p${r.place}">${r.place}</span>${esc(r.name)} <span class="club">${esc(r.club)}</span></li>`).join("");
}

function showOverview() {
  let out = toolbar(`${CATS.length} categorie`), age = null;
  for (const c of CATS) {
    if (c.age !== age) { out += (age === null ? "" : "</div>") + `<h2>${esc(ageIt(c.age))}</h2><div class="grid">`; age = c.age; }
    out += `<a class="card cat" href="#category/${c.id}">
      <div class="cat-name">${esc(c.name)} <span>${c.athletes} atleti</span></div>
      <ul class="podium">${podiumLines(c) || `<li class="club">Nessun risultato</li>`}</ul></a>`;
  }
  $("#view").innerHTML = out + (age === null ? "" : "</div>");
  exportText = () => [DATA.header, ...CATS.filter((c) => c.ranking.length).map((c) => categoryText(c, false))].join("\\n\\n");
  $("#share").addEventListener("click", () => share(exportText()));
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
const ROUND_SHORT = { "Quarter-final": "Quarti", "Semi-final": "Semi", "Repechage final": "Rip F", "Final": "Finale", "Bronze": "Bronzo" };
const shortRound = (r) => ROUND_SHORT[r] || r.replace(/^Repechage /, "Rip ");
const shortLink = (l) => l.replace(/^https?:\\/\\//, "");
const shortCat = (c) => `${c.name} · ${ageIt(c.age)}`;

// ---------- Category detail ----------
function categoryText(c, full) {
  const lines = c.ranking.filter((r) => full || r.place <= 3).map((r) =>
    `- ${PLACE_MEDAL[r.place] || r.place + "."} ${shortName(r.name)}${r.club ? ` · ${r.club}` : ""}`);
  if (c.final_link) lines.push(`▶ Finale ${shortLink(c.final_link)}`);
  return [`*${shortCat(c)}*`, ...lines].join("\\n");
}

// The draw as JudoManager lays it out. Fight numbers run through the draw round by round, so a
// round's boxes are the fight numbers from its first fight up to the next round's first fight.
// Main rounds are split into pools A–D, then the semi-finals and final, then the repechage in two halves.
const isMainRound = (r) => r.startsWith("1/") || r === "quarter-final";
const isRepRound = (r) => r.startsWith("rep-") || r === "bronze";
const ROUND_NAME = { "quarter-final": "Quarti", "semi-final": "Semifinali", "final": "Finale",
                     "rep-final": "Finale ripescaggi", "bronze": "Bronzo" };
const roundName = (r) => ROUND_NAME[r] || r.replace(/^rep-round /, "Ripescaggio ");

function drawRounds(c) {
  const by = {};
  for (const e of c.draw) (by[e.round] ||= []).push(e);
  const rounds = Object.entries(by).map(([round, es]) => ({
    round, start: Math.min(...es.map((e) => e.fight)), end: Math.max(...es.map((e) => e.fight)), es }));
  rounds.sort((a, b) => a.start - b.start);
  return rounds.map((r, i) => {
    const end = i + 1 < rounds.length ? rounds[i + 1].start - 1 : r.end;
    const slots = Array(Math.max(end - r.start + 1, 0)).fill(null);
    for (const e of r.es) slots[e.fight - r.start] = e;
    return { round: r.round, slots };
  });
}

// Split every round into n equal parts; null when a round does not divide evenly.
function split(rounds, n) {
  if (!rounds.length || rounds.some((r) => r.slots.length % n)) return null;
  return Array.from({ length: n }, (_, k) => rounds.map((r) => {
    const size = r.slots.length / n;
    return { round: r.round, slots: r.slots.slice(k * size, (k + 1) * size) };
  }));
}

const sideName = (a, won) => `<div class="m-side${won ? " w" : ""}">${nameBtn(a.name, shortName(a.name))}</div>`;
function matchCard(x) {
  if (!x) return `<div class="m empty"></div>`;
  if (!x.blue) return `<div class="m"><div class="m-sides">${sideName(x.white, true)}<div class="m-side bye">passa il turno</div></div></div>`;
  const end = x.walkover ? `<span class="wo">senza<br>incontro</span>`
    : x.link ? `<a class="pbtn" href="${esc(x.link)}" target="_blank" rel="noopener" aria-label="Guarda su YouTube">▶</a>` : "";
  return `<div class="m"><div class="m-sides">${sideName(x.white, x.winner === "white")}${sideName(x.blue, x.winner === "blue")}</div>${end}</div>`;
}
// Lines join each pair of boxes to the box they lead to when the next round has half as many;
// otherwise (repechage rounds of equal size) each box gets a straight line to the next column.
function tree(cols) {
  return `<div class="bracket">${cols.map((col, i) => {
    const next = cols[i + 1], cls = i ? "b-ms in" : "b-ms";
    let body;
    if (next && next.slots.length * 2 === col.slots.length) {
      const pairs = [];
      for (let k = 0; k < col.slots.length; k += 2) {
        const pair = col.slots.slice(k, k + 2);
        pairs.push(`<div class="pair${pair.some(Boolean) ? " join" : ""}">${pair.map(matchCard).join("")}</div>`);
      }
      body = `<div class="${cls} paired">${pairs.join("")}</div>`;
    } else {
      body = `<div class="${cls}${next ? " straight" : ""}">${col.slots.map(matchCard).join("")}</div>`;
    }
    return `<div class="b-col"><h5>${esc(roundName(col.round))}</h5>${body}</div>`;
  }).join("")}</div>`;
}
const hasContest = (cols) => cols.some((col) => col.slots.some(Boolean));
const panel = (title, kind, cols) => `<section class="panel ${kind}"><div class="panel-h">${title}</div>${tree(cols)}</section>`;

function drawHtml(c) {
  const rounds = drawRounds(c);
  const main = rounds.filter((r) => isMainRound(r.round));
  const last = rounds.filter((r) => r.round === "semi-final" || r.round === "final");
  const rep = rounds.filter((r) => isRepRound(r.round));
  let out = "";
  const pools = split(main, 4);
  if (pools) {
    pools.forEach((cols, k) => {
      if (hasContest(cols)) out += panel(`Pool ${"ABCD"[k]}`, "pool", cols);
    });
  } else if (main.length) {
    out += panel("Tabellone", "pool", main);
  }
  if (last.length) out += panel("Fase finale", "final", last);
  if (rep.length) {
    const halves = split(rep, 2);
    if (halves) {
      halves.forEach((cols, k) => {
        if (hasContest(cols)) out += panel(`Ripescaggi · Pool ${k ? "C e D" : "A e B"}`, "rep", cols);
      });
    } else {
      out += panel("Ripescaggi", "rep", rep);
    }
  }
  return out;
}

function showCategory(c) {
  if (!c) return showOverview();
  let out = `<p><a class="back" href="#">← Tutte le categorie</a></p>
    <h2 style="font-size:24px;margin-top:8px">${esc(catTitle(c))} <span class="count">· ${c.athletes} atleti</span></h2>`;
  out += toolbar("");
  if (c.ranking.length) {
    out += `<div class="card"><ul class="ranking">${c.ranking.map((r) =>
      `<li><span class="pl p${Math.min(r.place, 4)}">${r.place}</span>
        <span>${nameBtn(r.name)} <span class="club">${esc(r.club)}</span></span></li>`).join("")}</ul></div>`;
  }
  out += `<h2>Tabellone</h2>${drawHtml(c)}`;
  $("#view").innerHTML = out;
  exportText = () => [DATA.header, categoryText(c, true)].join("\\n\\n");
  $("#share").addEventListener("click", () => share(exportText()));
  window.scrollTo({ top: 0 });
}

// ---------- Search: athletes by name, club, region and province; clubs by region when nothing is searched ----------
const regionOf = (a) => a.region || OTHER;
const provinceOf = (a) => a.province || OTHER;
const hasRegions = DATA.regions.some((r) => r.name !== OTHER);

function provinceOptions(region) {
  const list = region
    ? (DATA.regions.find((r) => r.name === region)?.provinces || []).map((p) => p.name)
    : [...new Set(DATA.regions.flatMap((r) => r.provinces.map((p) => p.name)))].sort((a, b) => a.localeCompare(b));
  return `<option value="">Tutte le province</option>` + list.map((p) => `<option value="${esc(p)}">${esc(placeName(p))}</option>`).join("");
}

function showSearch(query, region, province, club) {
  $("#view").innerHTML = `<div class="filters">
      <input id="q" type="search" placeholder="Cerca atleta o società…" autocomplete="off" enterkeyhint="search">
      <div class="selects">
        ${hasRegions ? `<select id="region" aria-label="Regione"><option value="">Tutte le regioni</option>${
          DATA.regions.map((r) => `<option value="${esc(r.name)}">${esc(placeName(r.name))}</option>`).join("")}</select>` : ""}
        <select id="province" aria-label="Provincia"></select>
      </div>
    </div>
    <div id="chip"></div>
    <div id="results"></div>`;
  const q = $("#q"), reg = $("#region"), prov = $("#province");
  let clubFilter = club;
  q.value = query;
  if (reg) reg.value = region;
  prov.innerHTML = provinceOptions(reg ? reg.value : "");
  prov.value = province;
  const state = () => ({ q: q.value.trim(), region: reg ? reg.value : "", province: prov.value, club: clubFilter });
  const update = () => {
    history.replaceState(null, "", searchHash(state()));
    renderSearch(state(), () => { clubFilter = ""; update(); });
  };
  let timer;
  q.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(update, 150); });
  reg?.addEventListener("change", () => {
    const keep = prov.value;
    prov.innerHTML = provinceOptions(reg.value);
    prov.value = [...prov.options].some((o) => o.value === keep) ? keep : "";
    update();
  });
  prov.addEventListener("change", update);
  update();
}

function renderSearch(s, clearClub) {
  $("#chip").innerHTML = s.club
    ? `<div class="chip">Società: <b>${esc(s.club)}</b> <button aria-label="Togli il filtro società">✕</button></div>` : "";
  $("#chip").querySelector("button")?.addEventListener("click", clearClub);
  if (!s.q && !s.region && !s.province && !s.club) return showClubList();
  $("#results").innerHTML = toolbar("", `${SHARE_VERB} tutti`) + `<div id="list"></div>`;
  $("#share").addEventListener("click", () => share(athletesText(visible)));
  // Each athlete card has its own share button.
  $("#list").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-share]");
    if (b) share(athletesText([ATH[Number(b.dataset.share)]]));
  });
  renderAthletes(s);
}

function renderAthletes(s) {
  const words = tokens(s.q);
  const starts = (a) => words.every((w) => a.words.some((t) => t.startsWith(w)));
  visible = ATH.filter((a) => (!s.region || regionOf(a) === s.region) && (!s.province || provinceOf(a) === s.province)
    && (!s.club || a.club === s.club) && words.every((w) => a.hay.includes(w)));
  if (words.length) visible = [...visible.filter(starts), ...visible.filter((a) => !starts(a))];
  shown = PAGE;
  drawAthletes();
}

let shown = PAGE;
// One bout: the whole row opens the video at the right moment.
function boutRow(b) {
  const res = b.won ? `<span class="res w">vinto</span>` : b.won === false ? `<span class="res l">perso</span>` : "";
  const body = `<span class="txt"><span class="round">${esc(roundIt(b.round))} ${res}</span>
      <span class="opp">vs ${esc(b.opponent.name)}</span></span>`;
  const cls = b.won ? " w" : b.won === false ? " l" : "";
  if (!b.link) return `<div class="bout off${cls}">${body}<span class="go">${b.walkover ? "senza incontro" : "video non disponibile"}</span></div>`;
  return `<a class="bout${cls}" href="${esc(b.link)}" target="_blank" rel="noopener">${body}
      <span class="go">Guarda <i>▶</i></span></a>`;
}

function drawAthletes() {
  $("#list").innerHTML = visible.slice(0, shown).map((a) => {
    return `<section class="card ath">
      <div class="head"><span><b>${esc(a.name)}</b> <span class="club">${esc(a.club)} · ${esc(a.category)}</span></span>
        <span class="medal">${MEDAL[a.medal] || ""}</span>
        <button class="share-one" data-share="${a.id}" aria-label="${SHARE_VERB} ${esc(a.name)}">${SHARE_ICON}</button></div>
      <div class="bouts">${a.bouts.map(boutRow).join("")}</div></section>`;
  }).join("") + (visible.length > shown
    ? `<button class="act more" id="more">Mostra altri ${Math.min(PAGE, visible.length - shown)} di ${visible.length - shown}</button>` : "")
    || `<p class="empty">Nessun atleta trovato.</p>`;
  $("#more")?.addEventListener("click", () => { shown += PAGE; drawAthletes(); });
  athleteSummary();
}

// The bouts of these athletes as WhatsApp text, with the club in the heading when they share one.
function athletesText(list) {
  const clubs = new Set(list.map((a) => a.club));
  const oneClub = clubs.size === 1 && list[0].club ? list[0].club : null;
  const header = oneClub ? `*${oneClub}* · ${DATA.header}` : DATA.header;
  return [header, ...list.map((a) => athleteText(a, !oneClub))].join("\\n\\n");
}

function athleteSummary() {
  const m = { gold: 0, silver: 0, bronze: 0 };
  for (const a of visible) if (a.medal) m[a.medal]++;
  const medals = Object.entries(m).filter(([, n]) => n).map(([k, n]) => `${MEDAL[k]} ${n}`).join("  ");
  $("#summary").textContent = `${visible.length} atlet${visible.length === 1 ? "a" : "i"}`
    + (medals ? ` · ${medals}` : "");
  $("#share").disabled = visible.length === 0;
}

function athleteText(a, withClub) {
  const head = `*${shortName(a.name)}*` + (withClub && a.club ? ` (${a.club})` : "")
             + (a.category ? ` · ${a.category}` : "") + (a.medal ? ` ${MEDAL[a.medal]}` : "");
  const lines = a.bouts.map((b) => {
    const res = b.won ? "✅ " : b.won === false ? "❌ " : "";
    const tail = b.walkover ? " (senza incontro)" : b.link ? ` ${shortLink(b.link)}` : "";
    return `- ${res}${shortRound(b.round)} vs ${surname(b.opponent.name)}${tail}`;
  });
  return [head, ...lines].join("\\n");
}

// Nothing searched yet: every club, grouped by region (closed) and province.
function medalText(m) {
  return [["gold", m.gold], ["silver", m.silver], ["bronze", m.bronze]]
    .filter(([, n]) => n).map(([k, n]) => `${MEDAL[k]}${n}`).join(" ");
}
const countText = (x) => `${x.athletes} atlet${x.athletes === 1 ? "a" : "i"}${medalText(x.medals) ? " · " + medalText(x.medals) : ""}`;

function showClubList() {
  const provinces = (r) => r.provinces.map((p) => `<div class="prov">
      <a class="prov-name" href="${searchHash({ region: r.name, province: p.name })}">${esc(placeName(p.name))} <span>${countText(p)}</span></a>
      ${p.clubs.map((c) => `<a class="club-row" href="${searchHash({ club: c.name })}">
        <span class="club-name">${esc(c.name)}</span><span class="count">${countText(c)}</span></a>`).join("")}
    </div>`).join("");
  $("#results").innerHTML = `<p class="hint">Cerca un atleta o una società, oppure sfoglia le società ${hasRegions ? "per regione" : "per provincia"}.</p>`
    + (hasRegions
      ? DATA.regions.map((r) => `<details class="region"><summary><span>${esc(placeName(r.name))}</span>
          <span class="count">${countText(r)}</span></summary><div class="region-in">${provinces(r)}</div></details>`).join("")
      : DATA.regions.map((r) => `<div class="region-in card">${provinces(r)}</div>`).join(""));
}

// ---------- export ----------

function toast(msg) {
  const t = $("#toast"); t.textContent = msg; t.classList.add("show");
  clearTimeout(toast.timer); toast.timer = setTimeout(() => t.classList.remove("show"), 1800);
}

// On a phone, open the phone's share menu (WhatsApp, Telegram, …); elsewhere copy the text.
async function share(text) {
  text += `\\n\\nTutti gli incontri: ${shortLink(DATA.url)}`;
  if (CAN_SHARE) {
    try { await navigator.share({ text }); return; }
    catch (e) { if (e.name === "AbortError") return; }
  }
  copy(text);
}

async function copy(text) {
  try { await navigator.clipboard.writeText(text); }
  catch {
    const ta = document.createElement("textarea"); ta.value = text; document.body.appendChild(ta);
    ta.select(); document.execCommand("copy"); ta.remove();
  }
  toast("Testo copiato");
}

// Clicking any athlete name opens their bouts.
$("#view").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-name]");
  if (b) location.hash = searchHash({ q: b.dataset.name });
});
route();
</script>
</body>
</html>
"""
