// Checks on the built site (run `npm run build` first; OUT_DIR says where it is, default dist).
// The tournament pages and the home are compared against ../data, written by `judoreplay export`.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { shareDates } from "../src/site.ts";

const out = path.resolve(process.env.OUT_DIR ?? "dist");
const data = path.resolve(process.env.DATA_DIR ?? "../data");
const read = (...p) => fs.readFileSync(path.join(...p), "utf-8");
const index = JSON.parse(read(data, "index.json"));

test("dates in words, never ISO (WhatsApp turns ISO dates into calendar links)", () => {
  assert.equal(shareDates("2026-11-07", "2026-11-08"), "7–8 nov 2026");
  assert.equal(shareDates("2026-11-07", "2026-11-07"), "7 nov 2026");
  assert.equal(shareDates("2026-10-31", "2026-11-01"), "31 ott – 1 nov 2026");
  assert.equal(shareDates("2026-12-31", "2027-01-01"), "31 dic 2026 – 1 gen 2027");
  assert.equal(shareDates("2026-11-07", "2026-11-08", true), "7–8 novembre 2026");
  assert.equal(shareDates("", ""), "");
});

test("the home lists every tournament, newest first, with the totals", () => {
  const home = read(out, "index.html");
  const at = index.tournaments.map((t) => home.indexOf(`href="${t.slug}/"`));
  assert.ok(at.every((i) => i > 0) && at.every((i, n) => n === 0 || at[n - 1] < i));
  assert.ok(home.includes(`<b>${index.totals.contests}</b><span>incontri</span>`));
  assert.ok(home.includes(`<b>${index.totals.athletes}</b><span>atleti</span>`));
  assert.ok(home.includes("https://tally.so/r/rDKOgM?gara=Home"));
  assert.ok(home.includes('href="assets/favicon.svg"') && home.includes('og:image" content="https://'));
  assert.ok(home.includes('data-domains="andferrario.github.io"') && home.includes('<script src="assets/stats.js"></script>'));
  for (const f of ["og.png", "assets/app.js", "assets/site.css", "assets/stats.js", "assets/favicon.svg"]) {
    assert.ok(fs.existsSync(path.join(out, f)), f);
  }
});

test("each tournament page carries its data and uses the shared assets", () => {
  for (const { slug } of index.tournaments) {
    const page = read(out, slug, "index.html");
    const m = page.match(/<script>const DATA = (.*);<\/script>/s);
    assert.ok(m, slug);
    assert.ok(!m[1].includes("</"), "data must not close the script tag");
    const shown = JSON.parse(m[1]);
    const exported = JSON.parse(read(data, "tournaments", `${slug}.json`));
    assert.deepEqual(Object.fromEntries(Object.keys(exported).map((k) => [k, shown[k]])), exported);
    assert.ok(shown.subtitle && shown.header && shown.url.endsWith(`/${slug}/`));
    assert.ok(page.includes('<link rel="stylesheet" href="../assets/site.css">'));
    assert.ok(page.includes('<script src="../assets/app.js"></script>'));
    assert.ok(!page.includes("function boutRow"), "code stays in the shared assets");
  }
});

test("the shared code plays videos in its own player", () => {
  const app = read(out, "assets", "app.js");
  assert.ok(app.includes('<div id="player" class="idle" hidden>'));
  assert.ok(app.includes(String.raw`/youtu\.be\/([\w-]+)\?t=(\d+)/`));
  assert.ok(app.includes("https://www.youtube.com/iframe_api"));
});
