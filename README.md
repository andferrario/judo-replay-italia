# judomanager-links

**Timestamped YouTube links for every contest of a tournament run on [JudoManager](https://portal.judomanager.com).**

Many judo tournaments are managed with JudoManager and streamed on YouTube, one long video per mat and per day. JudoManager knows which contest ran on which mat and when; YouTube knows when each live stream started. Put the two together and every contest gets a link that opens the video at the right moment. No video is downloaded or analysed.

```
$ jmlinks fetch https://portal.judomanager.com/competition/campionato_italiano_assoluto_a2_2026/watch
Campionato Italiano Assoluto A2 (2026-11-07) – 778 contests
  day 1 mat 1: YUZ71K4A8oE ok
  …
  day 2 mat 4: z00UvFoD3BM ok
  552 contests, 550 placed in a video, 2 walkovers
Page: tournaments/campionato_italiano_assoluto_a2_2026/index.html
```

A whole two-day, four-mat tournament takes a few seconds. The page lists every contest grouped by day and mat, with filters, an athlete search (click a name to see all of that athlete's contests) and the winner in bold.

## How it works

1. **JudoManager** ([`judomanager.py`](src/judomanager_links/judomanager.py)) gives the days and mats with the YouTube video of each, and every contest with athletes, clubs, category, round, winner and the UTC time it started.
2. **YouTube** ([`youtube.py`](src/judomanager_links/youtube.py)), through `yt-dlp`, gives the time each live stream actually started.
3. **The link** ([`tournament.py`](src/judomanager_links/tournament.py)) starts at `contest start − stream start − 10 s`.

Byes are skipped. Walkovers (contests with no start time and no duration) are listed but have no link.

## Accuracy

Checked on the Campionato Italiano Assoluto A2 2026:

- **Day 2, mat 3:** all 40 contests that were fought match the ones found independently by reading the on-screen scoreboard ([judo-matchmat](https://github.com/andferrario/judo-matchmat)); the two start times differ by a median of 5 seconds. The 41st contest in JudoManager is a walkover.
- **Random contests on other mats and days:** in 8 out of 8, the scoreboard on screen a few seconds after the link shows the expected athletes.

The method assumes one uninterrupted stream per mat and day. If a stream was stopped and restarted, or the recording was trimmed, links after the break will be off.

## Install

You need [uv](https://docs.astral.sh/uv/). Everything else is installed inside the project folder.

```bash
git clone https://github.com/andferrario/judomanager-links.git
cd judomanager-links
uv sync
```

To keep the Python interpreter inside the project too, run the first install as `UV_PYTHON_INSTALL_DIR=.tools/python uv sync`. To uninstall, delete the folder.

## Usage

```bash
uv run jmlinks fetch "https://portal.judomanager.com/competition/<competition>/watch"
```

Output goes to `tournaments/<competition>/`: `tournament.json` with all the data and `index.html`, the page to open in a browser.

Running `fetch` again refreshes the contests (useful during a tournament) but reuses the stream start times already saved; `--refresh-videos` asks YouTube again. `jmlinks report tournaments/<competition>` rebuilds the page from the saved JSON.

## Caveats

- The JudoManager data API is the one its public portal uses. It is not documented and may change without notice; all code that depends on it is in `judomanager.py`.
- Contests only get a link if the organiser linked the YouTube videos in JudoManager (the "Watch" tab of the competition).

## Development

```bash
uv run pytest
```

## License

[MIT](LICENSE). Not affiliated with JudoManager or Datastat d.o.o.
