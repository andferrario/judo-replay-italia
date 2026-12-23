// Judo Replay Italia: the shared code of every tournament page. Each page holds only its data
// (DATA, in the page itself); this file draws the views, the search, the draw and the player.

// Toast and video player, the same on every page.
document.body.insertAdjacentHTML("beforeend", `<div class="toast" id="toast"></div>
<div id="player" class="idle" hidden>
  <div class="pl-bar">
    <div class="pl-t"><span class="pl-r">Video</span><span class="pl-n">Nessun incontro selezionato</span></div>
    <a class="pl-yt" target="_blank" rel="noopener" title="Apri su YouTube" aria-label="Apri su YouTube"><b>▶</b>↗</a>
    <button class="pl-x" aria-label="Chiudi il video">✕</button>
  </div>
  <div class="pl-v">
    <div class="pl-empty"><svg width="64" height="44" viewBox="0 0 64 44" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true"><rect x="2" y="2" width="60" height="40" rx="6"/><path d="M27 14v16l13-8z" stroke-linejoin="round"/></svg>
      <p>Premi <b>Guarda</b> o <b>▶</b> su un incontro<br>per vederlo qui.</p></div>
    <div id="pl-frame"></div>
  </div>
</div>`);

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const fold = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const MEDAL = { gold: "🥇", silver: "🥈", bronze: "🥉" };
const CATS = DATA.categories.map((c, i) => ({ ...c, id: i }));
// Search finds the text anywhere ("kumiai" also finds "ASDKUMIAI"), but lists first the athletes
// with a word that starts with it ("como": Como clubs before Giacomo).
const tokens = (s) => fold(s).split(/[^a-z0-9]+/).filter(Boolean);
const ATH = DATA.athletes.map((a, i) => {
  const words = tokens([a.name, a.club, a.category, a.age].join(" "));
  return { ...a, id: i, words, hay: words.join(" ") };
});
const PAGE = 40;  // athletes drawn at a time, so typing stays quick on a phone
let visible = [];
// A phone opens its own share menu (WhatsApp, Telegram, …); a computer copies the text instead.
const CAN_SHARE = !!navigator.share && matchMedia("(pointer: coarse)").matches;
const icon = (d) => `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg>`;
const SHARE_ICON = CAN_SHARE ? icon("M12 15V3M7 8l5-5 5 5M5 13v7h14v-7") : icon("M9 9h11v11H9zM5 15H4V4h11v1");
const SHARE_VERB = CAN_SHARE ? "Condividi" : "Copia il link di";

$("#sub").textContent = DATA.subtitle;
$("#meta").textContent = `${CATS.length} categorie · ${DATA.contests} incontri`;
// Labels come from JudoManager in English; the page is in Italian.
const AGE_IT = { Seniors: "Seniores", Juniors: "Juniores", Cadets: "Cadetti", Veterans: "Master", Male: "Maschile", Female: "Femminile" };
const ageIt = (a) => a.split(/ - | /).map((w) => AGE_IT[w] || w).join(" ");
// One contest's round, from JudoManager's name ("quarter-final", "rep-round 1", "round 2" in a pool).
const ROUND_IT = { "quarter-final": "Quarti", "semi-final": "Semifinale", "rep-final": "Finale ripescaggi",
                   "bronze": "Bronzo", "final": "Finale" };
const roundIt = (r) => ROUND_IT[r] || r.replace(/^rep-round /, "Ripescaggio ").replace(/^round (\d+)$/, "Girone · $1° turno");
const nameBtn = (name, label = name) => `<button class="name" data-name="${esc(name)}">${esc(label)}</button>`;
const catTitle = (c) => `${c.name} ${ageIt(c.age)}`;
// An athlete's category with the age group when the weight alone is ambiguous ("-66 kg" in Master M2 and M4).
const AMBIGUOUS = new Set(CATS.map((c) => c.name).filter((n, i, all) => all.indexOf(n) !== i));
const athCat = (a) => (AMBIGUOUS.has(a.category) && a.age ? `${a.category} ${ageIt(a.age)}` : a.category);
// "-60 kg Seniores Maschile" → "60-kg-seniores-maschile", "+78 kg" → "oltre-78-kg-…": a category's
// address keeps working when the list of categories changes, unlike its position in the list.
const catSlug = (c) => catTitle(c).replace(/^\+/, "oltre-").normalize("NFD").replace(/[\u0300-\u036f]/g, "")
  .toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
const catHash = (c) => `#category/${catSlug(c)}`;

// ---------- routing: #  |  #category/<slug> (or <position>, in older links)  |  #search?q=&region=&province=&club= ----------
const OTHER = "Other";
const placeName = (n) => (n === OTHER ? "Altro" : n);  // athletes whose region or province is unknown
const searchHash = (o) => "#search?" + new URLSearchParams(Object.entries(o).filter(([, v]) => v));
function route() {
  const [path, query] = location.hash.slice(1).split("?");
  const params = new URLSearchParams(query || "");
  const search = ["search", "athletes", "clubs"].includes(path);  // the last two: links from older pages
  $("#tab-cat").classList.toggle("on", !search);
  $("#tab-search").classList.toggle("on", search);
  if (path.startsWith("category/")) {
    const key = path.slice("category/".length);
    const c = /^\d+$/.test(key) ? CATS[Number(key)] : CATS.find((x) => catSlug(x) === key);
    if (c) stat("open_section", catTitle(c));
    return showCategory(c, Number(params.get("incontro")));
  }
  stat("open_section", search ? "search" : "categories");
  if (search) {
    const p = (k) => params.get(k) || "";
    return showSearch(p("q"), p("region"), p("province"), p("club"));
  }
  showOverview();
}
window.addEventListener("hashchange", route);

function toolbar(summary, label = CAN_SHARE ? "Condividi" : "Copia link") {
  return `<div class="bar"><span class="summary" id="summary">${summary}</span>
    <button class="act primary" id="share">${SHARE_ICON} ${label}</button></div>`;
}

// ---------- Categories overview ----------
function podiumLines(c) {
  return c.ranking.filter((r) => r.place <= 3)
    .map((r) => `<li><span class="pl p${r.place}">${r.place}</span>${esc(r.name)} <span class="club">${esc(r.club)}</span></li>`).join("");
}

// The podium as shared text, one line per medallist: "🥉 L. BIANCHI · CS Esercito".
const PLACE_MEDAL = { 1: MEDAL.gold, 2: MEDAL.silver, 3: MEDAL.bronze };
function podiumText(c) {
  return c.ranking.filter((r) => r.place <= 3)
    .map((r) => `${PLACE_MEDAL[r.place]} ${shortName(r.name)}${r.club ? ` · ${r.club}` : ""}\n`).join("");
}

function showOverview() {
  let out = toolbar(`${CATS.length} categorie`), age = null;
  for (const c of CATS) {
    if (c.age !== age) { out += (age === null ? "" : "</div>") + `<h2>${esc(ageIt(c.age))}</h2><div class="grid">`; age = c.age; }
    out += `<a class="card cat" href="${catHash(c)}">
      <div class="cat-name">${esc(c.name)} <span>${c.athletes} atleti</span></div>
      <ul class="podium">${podiumLines(c) || `<li class="club">Nessun risultato</li>`}</ul></a>`;
  }
  $("#view").innerHTML = out + (age === null ? "" : "</div>");
  $("#share").addEventListener("click", () =>
    share(`${DATA.header}\nPodi, tabelloni e video di ogni incontro: ${shareLink()}`, "all categories"));
}

const isFamily = (w) => w === w.toUpperCase() && /\p{L}/u.test(w);
function shortName(name) {           // "Aaron Isaac Serse FRAZZINI" → "A. FRAZZINI"
  const words = name.split(" ");
  const given = words.filter((w) => !isFamily(w)), family = words.filter(isFamily);
  if (!family.length) return name;
  return (given.length ? given[0][0] + ". " : "") + family.join(" ");
}

// ---------- Category detail ----------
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
  return `<div class="m" data-fight="${x.fight}"><div class="m-sides">${sideName(x.white, x.winner === "white")}${sideName(x.blue, x.winner === "blue")}</div>${end}</div>`;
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

// Round-robin pools ("round 1", "round 2", …): everyone meets everyone, so there is no tree to draw.
// Each pool shows its contests turn by turn, and a table of wins and losses.
const isPoolRound = (r) => /^round \d+$/.test(r);
const poolEntries = (c) => c.draw.filter((e) => isPoolRound(e.round) && e.blue);
const onlyOnePool = (c) => c.draw.every((e) => isPoolRound(e.round)) && new Set(c.draw.map((e) => e.pool)).size === 1;

// Wins and losses of each athlete of a pool, in the order of the official ranking (which settles ties).
function poolRecord(c, es) {
  const rec = new Map();
  const add = (a, won) => {
    const r = rec.get(a.name) || rec.set(a.name, { name: a.name, club: a.club, won: 0, lost: 0 }).get(a.name);
    if (won === true) r.won++; else if (won === false) r.lost++;
  };
  for (const e of es) {
    const done = e.winner === "white" || e.winner === "blue";
    add(e.white, done ? e.winner === "white" : null);
    add(e.blue, done ? e.winner === "blue" : null);
  }
  const place = new Map(c.ranking.map((r) => [r.name, r.place]));
  return [...rec.values()].sort((a, b) =>
    (place.get(a.name) ?? 99) - (place.get(b.name) ?? 99) || b.won - a.won || a.lost - b.lost);
}

function recordRows(c, rows) {
  const place = new Map(c.ranking.map((r) => [r.name, r.place]));
  return `<ul class="ranking record"><li class="rec-h"><span class="pl"></span><span class="rec-n">Atleta</span><b>V</b><b>P</b></li>${rows.map((r) => {
    const p = place.get(r.name);
    return `<li><span class="pl p${Math.min(p || 4, 4)}">${p || ""}</span>
      <span class="rec-n">${nameBtn(r.name)} <span class="club">${esc(r.club)}</span></span>
      <b class="rec-w">${r.won}</b><b class="rec-l">${r.lost}</b></li>`;
  }).join("")}</ul>`;
}

function poolsHtml(c, withTable) {
  const byPool = new Map();
  for (const e of poolEntries(c)) (byPool.get(e.pool) || byPool.set(e.pool, []).get(e.pool)).push(e);
  const many = byPool.size > 1;
  return [...byPool.entries()].sort((a, b) => a[0] - b[0]).map(([pool, es], k) => {
    const turns = new Map();
    for (const e of es) (turns.get(e.round) || turns.set(e.round, []).get(e.round)).push(e);
    const body = [...turns.entries()].sort((a, b) => parseInt(a[0].slice(6)) - parseInt(b[0].slice(6)))
      .map(([r, xs]) => `<div class="turn"><h5>${r.slice(6)}° turno</h5>${xs.map(matchCard).join("")}</div>`).join("");
    const table = withTable ? `<div class="pool-table">${recordRows(c, poolRecord(c, es))}</div>` : "";
    return `<section class="panel pool"><div class="panel-h">Girone${many ? " " + "ABCDEFGH"[k] : ""}</div>${table}<div class="turns">${body}</div></section>`;
  }).join("");
}

function drawHtml(c) {
  const rounds = drawRounds({ draw: c.draw.filter((e) => !isPoolRound(e.round)) });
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

// fight: the contest a shared link points to. The page scrolls to it, marks it and puts its video
// in the player, paused: it waits for ▶, so it does not play while nobody is watching yet.
function showCategory(c, fight) {
  if (!c) return showOverview();
  let out = `<p><a class="back" href="#">← Tutte le categorie</a></p>
    <h2 style="font-size:24px;margin-top:8px">${esc(catTitle(c))} <span class="count">· ${c.athletes} atleti</span></h2>`;
  out += toolbar("");
  const pool = onlyOnePool(c) && poolEntries(c).length;
  if (pool) {
    out += `<div class="card">${recordRows(c, poolRecord(c, poolEntries(c)))}</div>`;
  } else if (c.ranking.length) {
    out += `<div class="card"><ul class="ranking">${c.ranking.map((r) =>
      `<li><span class="pl p${Math.min(r.place, 4)}">${r.place}</span>
        <span>${nameBtn(r.name)} <span class="club">${esc(r.club)}</span></span></li>`).join("")}</ul></div>`;
  }
  out += pool ? `<h2>Incontri</h2>${poolsHtml(c, false)}`
    : `<h2>Tabellone</h2>${poolEntries(c).length ? poolsHtml(c, true) : ""}${drawHtml(c)}`;
  $("#view").innerHTML = out;
  $("#share").addEventListener("click", () => share(
    `${catTitle(c)} · ${DATA.header}\n${podiumText(c)}`
    + `Tabellone e video degli incontri: ${shareLink(catHash(c))}`, `category ${catTitle(c)}`));
  const shared = fight && $(`#view .m[data-fight="${fight}"]`);
  if (shared) {
    shared.classList.add("shared");
    const video = shared.querySelector('a[href*="youtu.be/"]');
    if (video) openBout(video, false);  // first, so the scroll leaves room for a player docked at the bottom
    shared.scrollIntoView({ block: "center", inline: "center" });
  } else {
    window.scrollTo({ top: 0 });
  }
}

// ---------- Search: athletes by name, club, region and province; clubs by region when nothing is searched ----------
const regionOf = (a) => a.region || OTHER;
const provinceOf = (a) => a.province || OTHER;
const hasRegions = DATA.regions.some((r) => r.name !== OTHER);

function provinceOptions(region) {
  const list = region
    ? (DATA.regions.find((r) => r.name === region)?.provinces || []).map((p) => p.name)
    : [...new Set(DATA.regions.flatMap((r) => r.provinces.map((p) => p.name)))];
  list.sort((a, b) => (a === OTHER) - (b === OTHER) || a.localeCompare(b));  // "Altro" last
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
  // A search counts once the person stops typing, and only when they typed or picked it.
  let timer, statTimer, counted = searchLabel(state());
  const changed = () => {
    clearTimeout(statTimer);
    statTimer = setTimeout(() => {
      const s = state(), label = searchLabel(s);
      if (label !== counted && (s.q.length >= 3 || s.region || s.province)) stat("search", counted = label);
    }, 1500);
  };
  q.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(update, 150); changed(); });
  reg?.addEventListener("change", changed);
  prov.addEventListener("change", changed);
  reg?.addEventListener("change", () => {
    const keep = prov.value;
    prov.innerHTML = provinceOptions(reg.value);
    prov.value = [...prov.options].some((o) => o.value === keep) ? keep : "";
    update();
  });
  prov.addEventListener("change", update);
  update();
}

// "fiamme" · società FIAMME GIALLE · Lazio · Roma
const searchLabel = (s) => [s.q && `"${s.q}"`, s.club && `società ${s.club}`, s.region && placeName(s.region),
                            s.province && placeName(s.province)].filter(Boolean).join(" · ");

function renderSearch(s, clearClub) {
  $("#chip").innerHTML = s.club
    ? `<div class="chip">Società: <b>${esc(s.club)}</b> <button aria-label="Togli il filtro società">✕</button></div>` : "";
  $("#chip").querySelector("button")?.addEventListener("click", clearClub);
  if (!s.q && !s.region && !s.province && !s.club) return showClubList();
  $("#results").innerHTML = toolbar("") + `<div id="list"></div>`;
  $("#share").addEventListener("click", () => share(
    `Ricerca ${searchLabel(s)} · ${$("#summary").textContent} · ${DATA.header}\n`
    + `Gli incontri con i video: ${shareLink(searchHash(s))}`, `search ${searchLabel(s)} · ${visible.length} athletes`));
  // Each athlete card has its own share button.
  $("#list").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-share]");
    if (!b) return;
    const a = ATH[Number(b.dataset.share)];
    share(`${a.name}${a.category ? ` · ${athCat(a)}` : ""}${a.medal ? ` ${MEDAL[a.medal]}` : ""} · ${DATA.header}\n`
          + `Tutti i suoi incontri con i video: ${shareLink(searchHash({ q: a.name }))}`, `athlete ${a.name}`);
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
      <div class="head"><span><b>${esc(a.name)}</b> <span class="club">${esc(a.club)} · ${esc(athCat(a))}</span></span>
        <span class="medal">${MEDAL[a.medal] || ""}</span>
        <button class="share-one" data-share="${a.id}" aria-label="${SHARE_VERB} ${esc(a.name)}">${SHARE_ICON}</button></div>
      <div class="bouts">${a.bouts.map(boutRow).join("")}</div></section>`;
  }).join("") + (visible.length > shown
    ? `<button class="act more" id="more">Mostra altri ${Math.min(PAGE, visible.length - shown)} di ${visible.length - shown}</button>` : "")
    || `<p class="empty">Nessun atleta trovato.</p>`;
  $("#more")?.addEventListener("click", () => { shown += PAGE; drawAthletes(); });
  athleteSummary();
}

function athleteSummary() {
  const m = { gold: 0, silver: 0, bronze: 0 };
  for (const a of visible) if (a.medal) m[a.medal]++;
  const medals = Object.entries(m).filter(([, n]) => n).map(([k, n]) => `${MEDAL[k]} ${n}`).join("  ");
  $("#summary").textContent = `${visible.length} atlet${visible.length === 1 ? "a" : "i"}`
    + (medals ? ` · ${medals}` : "");
  $("#share").disabled = visible.length === 0;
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

// ---------- sharing ----------
// A summary line and a link to the same view of the site, so what is shared stays up to date.
// utm_source tells the visit statistics that a visit came from a shared link, whatever app carried it.
const shareLink = (hash = "") => `${DATA.url}?utm_source=shared${hash}`;

function toast(msg) {
  const t = $("#toast"); t.textContent = msg; t.classList.add("show");
  clearTimeout(toast.timer); toast.timer = setTimeout(() => t.classList.remove("show"), 1800);
}

// On a phone, open the phone's share menu (WhatsApp, Telegram, …); elsewhere copy the text.
async function share(text, what) {
  stat("share", what);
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
  toast("Link copiato");
}

// Clicking any athlete name opens their bouts.
$("#view").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-name]");
  if (b) location.hash = searchHash({ q: b.dataset.name });
});

// Video player. Every link to a moment of a YouTube video plays in one player on the page:
// a second bout of the same live stream only moves the playhead. Opening the links in the
// YouTube app instead often kept the old position when that video was already open there.
const PLAYER = $("#player");
let playing = null;  // {c, e}: the category and draw entry of the contest in the player, to share it
PLAYER.querySelector(".pl-yt").insertAdjacentHTML("beforebegin",
  `<button class="pl-sh" hidden aria-label="${CAN_SHARE ? "Condividi" : "Copia il link di"} questo incontro">${SHARE_ICON}<span>${CAN_SHARE ? "Condividi" : "Copia link"}</span></button>`);
let yt = null, ytReady = false, ytVideo = null, ytWanted = null, playingHref = null;
const ytMoment = (url) => { const m = url.match(/youtu\.be\/([\w-]+)\?t=(\d+)/); return m && { id: m[1], t: +m[2] }; };

function boutLabel(a) {
  if (a.classList.contains("bout")) {
    const who = a.closest(".ath")?.querySelector(".head b")?.textContent || "";
    return [a.querySelector(".round")?.firstChild?.textContent.trim() || "", `${who} ${a.querySelector(".opp")?.textContent || ""}`];
  }
  const sides = [...(a.closest(".m")?.querySelectorAll(".m-side") || [])].map((s) => s.textContent.trim());
  return [a.closest(".b-col")?.querySelector("h5")?.textContent || "", sides.join(" vs ")];
}
function markPlaying() {
  document.querySelectorAll("a.playing").forEach((a) => a.classList.remove("playing"));
  if (playingHref) $("#view").querySelectorAll(`a[href="${playingHref}"]`).forEach((a) => a.classList.add("playing"));
}
new MutationObserver(markPlaying).observe($("#view"), { childList: true, subtree: true });

function seek(v) {
  if (v.id === ytVideo) yt.seekTo(v.t, true);
  else { yt.loadVideoById({ videoId: v.id, startSeconds: v.t }); ytVideo = v.id; }
  yt.playVideo();
  startAnyway();
}
// A contest opened from a shared link waits in the player, at its start, for ▶.
function cue(v) {
  yt.cueVideoById({ videoId: v.id, startSeconds: v.t });
  ytVideo = v.id;
}
// Videos start muted: every browser lets a muted video start by itself, while Safari on iPhone
// plays sound only right after a tap, and the first video waits for the player to load. The
// stream's sound is mostly the hall anyway; YouTube's own button turns it on, and it stays on for
// the next bouts. In case a video still does not start, it is muted and started again.
let ytTimer = 0;
function startAnyway() {
  clearTimeout(ytTimer);
  ytTimer = setTimeout(() => {
    const s = yt.getPlayerState();
    if (s !== YT.PlayerState.PLAYING && s !== YT.PlayerState.BUFFERING) { yt.mute(); yt.playVideo(); }
  }, 1500);
}
// Safari on iPhone may also forget the start time when the video does not start by itself
// and play from 0:00 once tapped: the first time it plays, it is moved to the bout.
let ytCheck = false;
function onYtState(e) {
  if (e.data !== YT.PlayerState.PLAYING || !ytCheck) return;
  ytCheck = false;
  if (ytVideo === ytWanted.id && Math.abs(yt.getCurrentTime() - ytWanted.t) > 3) yt.seekTo(ytWanted.t, true);
}
// The YouTube player script loads only when the first video is asked for.
function playMoment(v, play = true) {
  ytWanted = v;
  ytCheck = true;
  if (ytReady) return play ? seek(v) : cue(v);
  if (yt) return;
  yt = "loading";
  window.onYouTubeIframeAPIReady = () => {
    const first = ytWanted;
    ytVideo = first.id;
    yt = new YT.Player("pl-frame", {
      videoId: first.id,
      playerVars: { start: first.t, autoplay: play ? 1 : 0, mute: 1, playsinline: 1, rel: 0 },
      events: {
        onReady: () => {
          ytReady = true;
          if (ytWanted !== first) seek(ytWanted);
          else if (play) { yt.playVideo(); startAnyway(); }
        },
        onStateChange: onYtState,
      },
    });
  };
  const s = document.createElement("script");
  s.src = "https://www.youtube.com/iframe_api";
  document.head.append(s);
}

document.addEventListener("click", (e) => {
  const a = e.target.closest('a[href*="youtu.be/"]');
  if (!a || a.closest("#player") || e.metaKey || e.ctrlKey || e.shiftKey) return;
  if (!ytMoment(a.href)) return;
  e.preventDefault();
  openBout(a, true);
});
// Puts a contest's video in the player: playing when its link was tapped, paused when a shared link points to it.
function openBout(a, play) {
  const v = ytMoment(a.href);
  const [round, names] = boutLabel(a);
  PLAYER.querySelector(".pl-r").textContent = round;
  PLAYER.querySelector(".pl-n").textContent = names;
  if (play) stat("play_video", [names, round].filter(Boolean).join(" · "));
  PLAYER.querySelector(".pl-yt").href = a.href;
  PLAYER.hidden = false;
  PLAYER.classList.remove("idle");
  document.body.classList.add("pl-open");
  playingHref = a.getAttribute("href");
  playing = contestOf(playingHref);
  PLAYER.querySelector(".pl-sh").hidden = !playing;
  markPlaying();
  playMoment(v, play);
}
// "Apri su YouTube" carries on from where the player is now. While an ad plays, or before the
// video has started, the player reports a time near 0:00: then it opens at the bout instead.
PLAYER.querySelector(".pl-yt").addEventListener("click", (e) => {
  stat("open_youtube", PLAYER.querySelector(".pl-n").textContent);
  if (!ytReady) return;
  const now = Math.floor(yt.getCurrentTime());
  const t = ytCheck || now < 5 ? ytWanted.t : now;
  e.currentTarget.href = `https://youtu.be/${ytVideo}?t=${t}`;
  clearTimeout(ytTimer);
  yt.pauseVideo();
});
// The contest of a video link, found in the draws: athletes' bouts carry the same link.
function contestOf(href) {
  for (const c of CATS) {
    const e = c.draw.find((x) => x.link === href);
    if (e) return { c, e };
  }
  return null;
}
// The winner is left out, so the link does not give the result away.
PLAYER.querySelector(".pl-sh").addEventListener("click", () => {
  const { c, e } = playing;
  const names = `${shortName(e.white.name)} vs ${shortName(e.blue.name)}`;
  share(`🥋 ${names} · ${roundIt(e.round)}\n${catTitle(c)} · ${DATA.header}\n`
    + `Guarda l'incontro: ${shareLink(`${catHash(c)}?incontro=${e.fight}`)}`, `contest ${names} · ${catTitle(c)}`);
});
PLAYER.querySelector(".pl-x").addEventListener("click", () => {
  clearTimeout(ytTimer);
  if (ytReady) yt.pauseVideo();
  PLAYER.hidden = true;
  PLAYER.classList.add("idle");
  document.body.classList.remove("pl-open");
  PLAYER.querySelector(".pl-r").textContent = "Video";
  PLAYER.querySelector(".pl-n").textContent = "Nessun incontro selezionato";
  playingHref = null;
  playing = null;
  PLAYER.querySelector(".pl-sh").hidden = true;
  markPlaying();
});
// On wide screens the player sits just under the blue header, and under the sticky tabs once the header scrolls away.
const placePlayer = () => document.body.style.setProperty("--pl-top", `${$(".tabs").getBoundingClientRect().bottom + 16}px`);
addEventListener("scroll", placePlayer, { passive: true });
addEventListener("resize", placePlayer);
placePlayer();
route();
