# Judo Replay Italia

**Timestamped YouTube links for every contest of a tournament run on [JudoManager](https://portal.judomanager.com).**

Many judo tournaments are managed with JudoManager and streamed on YouTube, one long video per mat and per day. JudoManager knows which contest ran on which mat and when; YouTube knows when each live stream started. Put the two together and every contest gets a link that opens the video at the right moment. No video is downloaded or analysed.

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

- **The Python package** (`src/`) fetches each tournament from JudoManager and YouTube into `tournaments/<slug>/tournament.json` and, with `judoreplay export`, writes the website's data into `data/`, with the hand corrections applied.
- **The website** (`frontend/`, built with [Astro](https://astro.build)) reads `data/` and builds static pages: the home (`src/pages/index.astro`) and one page per tournament (`src/pages/[slug]/index.astro`). A tournament page holds only its title, link preview and data; the code and styles every page shares are in `frontend/public/assets/` (`app.js`, `site.css`), so a change to the site's look or behaviour changes those files, not every page. The same folder holds the icon: `favicon.svg` for browser tabs and `apple-touch-icon.png` (180 px, square: iOS rounds the corners itself) for a phone's home screen.

The site's name, address, feedback form and statistics tag are in `frontend/src/site.ts`. Every page links to a feedback form on Tally, passing the page's name in the hidden field `gara`. Shared links show a preview card (Open Graph tags and `og.png`, drawn by `scripts/og_image.py`).

Visits are counted with [Umami Cloud](https://umami.is), without cookies; [ANALYTICS.md](ANALYTICS.md) lists the events the pages send and when.

Publishing is automatic: at every push to `main`, GitHub Actions (`.github/workflows/deploy.yml`) runs the tests, exports the data, builds the site with Astro, checks it and puts it on GitHub Pages. Adding a tournament is therefore a fetch, a commit and a push:

```bash
.tools/uv run judoreplay fetch <JudoManager link>
git add tournaments && git commit -m "Add <tournament>" && git push
```

The fetched data in `tournaments/` is kept in git, so every page can be rebuilt even if JudoManager drops an old competition, and YouTube is not asked again for the stream start times. Neither `data/` nor the built site is kept: the workflow writes them again from `tournaments/` and `corrections/`.

## How it works

1. **JudoManager** ([`judomanager.py`](src/judo_replay_italia/judomanager.py)) gives the days and mats with the YouTube video of each, every contest with athletes, clubs, category, round, winner and the UTC time it started, and the official final ranking.
2. **YouTube** ([`youtube.py`](src/judo_replay_italia/youtube.py)), through `yt-dlp`, gives the time each live stream actually started.
3. **The link** ([`tournament.py`](src/judo_replay_italia/tournament.py)) starts at `contest start − stream start − 10 s`.

Byes are skipped. Walkovers (contests with no start time and no duration) are listed but have no link.

## Accuracy

Checked on the Campionato Italiano Assoluto A2 2026:

- **Day 2, mat 3:** all 40 contests that were fought match the ones found independently by reading the on-screen scoreboard ([judo-matchmat](https://github.com/andferrario/judo-matchmat)); the two start times differ by a median of 5 seconds. The 41st contest in JudoManager is a walkover.
- **Random contests on other mats and days:** in 8 out of 8, the scoreboard on screen a few seconds after the link shows the expected athletes.

The method assumes one uninterrupted stream per mat and day. If a stream was stopped and restarted, or the recording was trimmed, links after the break will be off.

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

The fetched data goes to `tournaments/<competition>/tournament.json`. Running `fetch` again refreshes the contests (useful during a tournament) but reuses the stream times already saved; `--refresh-videos` asks YouTube again. Besides what the site shows, the saved data keeps each stream's end time (end − start − length is what a cut broadcast lacks) and each athlete's JudoManager id, the same in every tournament.

`judoreplay export` writes the website's data, with the corrections applied, into `data/`: `index.json` and one `tournaments/<competition>.json` each. That is the contract between this package and the website, described in [CONTRACT.md](CONTRACT.md).

`judoreplay check [<competition>…]` lists what the saved data alone says is wrong with the links, without looking at any video: broadcasts the video lacks seconds of, mats whose start times are too close to be true, contests whose time falls outside their video, mats without a video. It reads JudoManager's data as fetched, so problems already fixed by hand corrections still show. It is the first step of checking start times against the video, see [design/video-check.md](design/video-check.md).

`judoreplay verify <competition> [--video <YouTube id>]` then looks at the videos themselves (on a Mac: `uv sync --extra video` first). For each contest it finds the second its clock starts, and writes the corrections it finds to `corrections/<competition>.auto.json`, in the format of the hand ones, with what it read on screen as evidence; `export` applies them, and a hand correction for the same contest or mat wins. A report of the run, with links to every correction and to what is left to check by hand, goes to `.verify/<competition>.md`. Its working folder is `.verify/`, which git ignores: downloads are deleted after each video, while what was read on screen stays, so a stopped run resumes and a changed rule is tried again without the video (delete a video's folder to read it again). Videos are checked four at a time (`--at-once` to change it).

### Correcting a start time

Now and then JudoManager records a contest's start late, and its link opens near the end of the contest. Write the real start in `corrections/<competition>.json` then export and build the site again:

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
