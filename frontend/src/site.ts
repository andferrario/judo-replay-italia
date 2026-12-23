// What the whole site shares: its name and address, the feedback form, the visit statistics,
// and how dates and link previews are written. The data comes from ../data (see docs/contract.md).
import fs from "node:fs";
import path from "node:path";

export const SITE_NAME = "Judo Replay Italia";
export const SITE_URL = "https://andferrario.github.io/judo-replay-italia/";
// Feedback goes to a Tally form; the hidden field "gara" says which page it came from.
const FEEDBACK_URL = "https://tally.so/r/rDKOgM";
// Link previews (WhatsApp and others) need the image's full address.
const PREVIEW_IMAGE = "og.png";
// Visit statistics: Umami Cloud, no cookies. It sends only from the public site; the page itself
// says when (assets/stats.js), since Umami's own page tracking is off.
export const STATS_TAG = '<script defer src="https://cloud.umami.is/script.js" data-website-id="65c95302-e5cf-4a72-9370-9871830394ed"'
  + ' data-domains="andferrario.github.io" data-auto-track="false" data-exclude-hash="true"></script>';
export const PITCH = "Gare italiane di judo, incontro per incontro: scegli l'atleta e guarda il video dal momento giusto.";

// Written by `judoreplay export`; DATA_DIR overrides where.
const DATA_DIR = process.env.DATA_DIR ?? path.resolve(process.cwd(), "../data");

export function readData(file: string): any {
  return JSON.parse(fs.readFileSync(path.join(DATA_DIR, file), "utf-8"));
}

export function tournamentSlugs(): string[] {
  return readData("index.json").tournaments.map((t: { slug: string }) => t.slug);
}

export function feedbackUrl(page: string): string {
  return `${FEEDBACK_URL}?${new URLSearchParams({ gara: page })}`;
}

const escape = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
  .replace(/"/g, "&quot;").replace(/'/g, "&#x27;");

/** Open Graph tags, so a shared link shows a card with title, description and image. */
export function previewTags(title: string, description: string, url: string): string {
  const tags: Record<string, string> = {
    "og:type": "website", "og:site_name": SITE_NAME, "og:title": title, "og:description": description,
    "og:url": url, "og:image": SITE_URL + PREVIEW_IMAGE, "og:image:width": "1200",
    "og:image:height": "630", "og:locale": "it_IT",
  };
  return Object.entries(tags).map(([k, v]) => `<meta property="${k}" content="${escape(v)}">`).join("\n")
    + '\n<meta name="twitter:card" content="summary_large_image">';
}

const MONTHS = "gen feb mar apr mag giu lug ago set ott nov dic".split(" ");
const MONTHS_LONG = ("gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre "
  + "novembre dicembre").split(" ");

/** '2026-11-07', '2026-11-08' → '7–8 nov 2026' (or '7–8 novembre 2026' when long).
 *  Not ISO, because WhatsApp turns ISO dates into calendar links. */
export function shareDates(from: string, to: string, long = false): string {
  const names = long ? MONTHS_LONG : MONTHS;
  const parts = (d: string): [number, string, string] => {
    const [y, m, dd] = d.split("-");
    return [Number(dd), names[Number(m) - 1], y];
  };
  if (!from) return "";
  const [d1, m1, y1] = parts(from);
  if (!to || to === from) return `${d1} ${m1} ${y1}`;
  const [d2, m2, y2] = parts(to);
  if (m1 === m2 && y1 === y2) return `${d1}–${d2} ${m1} ${y1}`;
  if (y1 === y2) return `${d1} ${m1} – ${d2} ${m2} ${y1}`;
  return `${d1} ${m1} ${y1} – ${d2} ${m2} ${y2}`;
}
