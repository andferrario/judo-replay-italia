# Judo Replay Italia

**Timestamped YouTube links for every contest of a tournament run on [JudoManager](https://portal.judomanager.com).**

Many judo tournaments are managed with JudoManager and streamed on YouTube, one long video per mat and per day. JudoManager knows which contest ran on which mat and when; YouTube knows when each live stream started. Put the two together and every contest gets a link near the right moment; then the scoreboard is read on the video itself, and every link opens a few seconds before hajime.

```
$ judoreplay fetch https://portal.judomanager.com/competition/campionato_italiano_assoluto_a2_2026/watch
Campionato Italiano Assoluto A2 (2026-11-07) – 778 contests
  day 1 mat 1: YUZ71K4A8oE ok
  …
  day 2 mat 4: z00UvFoD3BM ok
  552 contests, 550 placed in a video, 2 walkovers
Saved: tournaments/campionato_italiano_assoluto_a2_2026/tournament.json
```

A whole two-day, four-mat tournament takes a few seconds. The page is in Italian (code and docs stay in English) and has two views:

- **Categories** (the start page): every weight category with its podium. Open one to see the official final ranking (1, 2, 3, 3, 5, 5, 7, 7) and the draw laid out like JudoManager's: pools A–D, the final block and the repechage, each in its own panel, with every contest and bye in its place (from JudoManager's fight numbers). On a phone the rounds scroll sideways.
- **Search**: find athletes by name or club, filtered by region and province, each with their bouts in round order, the result of each bout and any medal won. With nothing searched it lists every club by region and province, with its athletes and medals; tap a club to see its athletes. The province is read from the FIJLKAM club code (`03CO2853-…` → Como) and gives the region when JudoManager does not.

Every bout with a video plays in a player on the page instead of opening YouTube: choosing another bout of the same live stream just moves the video to its moment. (Opened in the YouTube app, a second link to a video already open there often kept the old position.) On phones, tablets and smaller computers the player appears at the bottom; on screens 1400 px wide or more it has a fixed place on the right of the page. A button in the player opens the video on YouTube from where it is.

Click any name to see that athlete's bouts. The **Condividi** button shares what is on screen — the podiums, a category, the athletes found by the search, or one athlete (each athlete card has its own button) — as one summary line and a link that opens the same view of the site, so what is shared stays up to date. On a phone it opens the phone's share menu; on a computer it is labelled Copia link and copies the text:

```
Maria ROSSI · -57 kg Seniores Femminile 🥇 · Campionato Italiano Assoluto A2 · 7–8 nov 2026
Tutti i suoi incontri con i video: https://andferrario.github.io/judo-replay-italia/campionato_italiano_assoluto_a2_2026/?utm_source=shared#search?q=Maria+ROSSI
```

A category's address uses its name (`#category/57-kg-seniores-femminile`), so a shared link keeps working when the list of categories changes; addresses with its position (`#category/3`) still open. `utm_source=shared` lets the visit statistics count visits from shared links, whatever app carried them.

## Online pages

The pages are published as **Judo Replay Italia** at https://andferrario.github.io/judo-replay-italia/. The project has two halves that meet in a data contract ([CONTRACT.md](CONTRACT.md)):

- **The Python package** (`src/`) fetches each tournament from JudoManager and YouTube into `tournaments/<slug>/tournament.json`, times its contests on the video into `tournaments/<slug>/starts.json` (or takes JudoManager's times, corrected where checks in the browser show they are off) and, with `judoreplay export`, writes the website's data into `data/`, with the hand corrections applied.
- **The website** (`frontend/`, built with [Astro](https://astro.build)) reads `data/` and builds static pages: the home (`src/pages/index.astro`) and one page per tournament (`src/pages/[slug]/index.astro`). A tournament page holds only its title, link preview and data; the code and styles every page shares are in `frontend/public/assets/` (`app.js`, `site.css`), so a change to the site's look or behaviour changes those files, not every page. The same folder holds the icon: `favicon.svg` for browser tabs and `apple-touch-icon.png` (180 px, square: iOS rounds the corners itself) for a phone's home screen.

The site's name, address, feedback form and statistics tag are in `frontend/src/site.ts`. Every page links to a feedback form on Tally, passing the page's name in the hidden field `gara`. Shared links show a preview card (Open Graph tags and `og.png`, drawn by `scripts/og_image.py`).

Visits are counted with [Umami Cloud](https://umami.is), without cookies; [ANALYTICS.md](ANALYTICS.md) lists the events the pages send and when.

Publishing is automatic: at every push to `main`, GitHub Actions (`.github/workflows/deploy.yml`) runs the tests, exports the data, builds the site with Astro, checks it and puts it on GitHub Pages. Adding a tournament is therefore a fetch, a check, the timing of its links, a review, a commit and a push; every step is in [docs/import.md](docs/import.md):

```bash
.tools/uv run judoreplay fetch <JudoManager link>
.tools/uv run judoreplay check <slug>
.tools/uv run judoreplay read <slug> --plan guided && .tools/uv run judoreplay match <slug>
.tools/uv run judoreplay review
git add tournaments corrections && git commit -m "Add <tournament>" && git push
```

The fetched data in `tournaments/` is kept in git, so every page can be rebuilt even if JudoManager drops an old competition, and YouTube is not asked again for the stream start times. Neither `data/` nor the built site is kept: the workflow writes them again from `tournaments/` and `corrections/`.

## How it works

1. **JudoManager** ([`judomanager.py`](src/judo_replay_italia/judomanager.py)) gives the days and mats with the YouTube video of each, every contest with athletes, clubs, category, round, winner and the UTC time it started, and the official final ranking.
2. **YouTube** ([`youtube.py`](src/judo_replay_italia/youtube.py)), through `yt-dlp`, gives the time each live stream actually started.
3. **The first guess** ([`tournament.py`](src/judo_replay_italia/tournament.py)) is `contest start − stream start − 10 s`. JudoManager's times are often late or early, so for a tournament checked on the video this guess is only where to look.
4. **The video** ([`verify/`](src/judo_replay_italia/verify)) gives the links: the broadcast's scoreboard is read on screen where a reading plan asks (around JudoManager's times, or every 30 s then densely), each contest is found by its two surnames in JudoManager's order, and its clock says when hajime was. The rules are in [design/video-check.md](design/video-check.md) and [design/timing-methods.md](design/timing-methods.md). Where the video is not read, links come from JudoManager's times, corrected where checks in the browser show they are off.

Byes are skipped. Walkovers (contests with no start time and no duration) are listed but have no link.

## Timing from the video

On a Mac, with the video extra (`uv sync --extra video`):

```bash
uv run judoreplay check <slug>                  # gaps, unreliable times, the plan for each mat; opens no video
uv run judoreplay read <slug> --plan guided     # reads around JudoManager's times, at a steady pace; resumable
uv run judoreplay read <slug> --plan wide --mat 1:5   # a mat whose times are unreliable: every 30 s, then densely
uv run judoreplay match <slug>                  # finds each contest and its hajime, writes tournaments/<slug>/starts.json
uv run judoreplay review                        # a page on http://localhost:8765/ for every tournament
```

Reading stops at YouTube's first refusal and resumes when run again. What was read stays in `.verify/` (not in git). The review page shows, for every contest, its link as the site will have it and where it comes from, with a player beside it; each decision (✅ right, ❌ no link, ⏱ link here) is saved in `corrections/<slug>.json`. `scripts/bench_plans.py` measures the reading plans against whole readings (kept under the git tag `archive/full-video-reading`).

Tournaments not read yet keep the links from JudoManager's times. Read so far: Campionato Italiano Assoluto A1 2026 and Alpe Adria U21 2026.

## Install

You need [uv](https://docs.astral.sh/uv/) for the Python package and [Node](https://nodejs.org) for the website. Everything else is installed inside the project folder.

```bash
git clone https://github.com/andferrario/judo-replay-italia.git
cd judo-replay-italia
uv sync
```

To keep the Python interpreter inside the project too, run the first install as `UV_PYTHON_INSTALL_DIR=.tools/python uv sync`. To uninstall, delete the folder.

## Usage

```bash
uv run judoreplay fetch "https://portal.judomanager.com/competition/<competition>/watch"
```

The fetched data goes to `tournaments/<competition>/tournament.json`. Running `fetch` again refreshes the contests (useful during a tournament) but reuses the stream times already saved; `--refresh-videos` asks YouTube again. Besides what the site shows, the saved data keeps each stream's end time and each athlete's JudoManager id, the same in every tournament (for finding an athlete across tournaments later).

`judoreplay export` writes the website's data, with the corrections applied, into `data/`: `index.json` and one `tournaments/<competition>.json` each. That is the contract between this package and the website, described in [CONTRACT.md](CONTRACT.md).

### Correcting a start time

The review page writes these entries itself; for a tournament not read yet, or a case the page cannot handle, write the real start in `corrections/<competition>.json` then export and build the site again:

```json
[
  {"white": "Francesco LAPI", "blue": "Matteo GUALANDI", "start": "4:29",
   "why": "JudoManager logged the start about 7 minutes late"}
]
```

`start` is the moment in that contest's video (`m:ss` or `h:mm:ss`); add `"round"` if the two athletes met twice, and `"video": "<YouTube id>"` if the contest is in another video than the one JudoManager links, or in none (the A1 2026 finals of the first session are only in a "Finali" video uploaded later). An entry may also name the `"winner"` of a contest JudoManager left without a result. Entries with a `"day"` and `"mat"` instead of two athletes are about a whole mat: `"video"` adds a stream that restarted in a new video, `"from": "h:mm:ss", "shift": -30` moves that mat's links from that moment of the video on (the broadcast was cut and the video lacks those seconds), and `"times": "wrong"` drops the links of a mat whose JudoManager times overlap. Corrections are applied on every `export`, so a new `fetch` keeps them, and `tournament.json` keeps JudoManager's own times.

## Caveats

- The JudoManager data API is the one its public portal uses. It is not documented and may change without notice; all code that depends on it is in `judomanager.py`.
- Contests only get a link if the organiser linked the YouTube videos in JudoManager (the "Watch" tab of the competition).

## Development

```bash
uv run pytest                      # the Python package
uv run judoreplay export           # data for the site
cd frontend && npm install         # once
npm run dev                        # the site at http://localhost:4321/judo-replay-italia/, reloading on changes
npm run build && npm test          # build into frontend/dist and check it
```

## License

[MIT](LICENSE). Not affiliated with JudoManager or Datastat d.o.o.
