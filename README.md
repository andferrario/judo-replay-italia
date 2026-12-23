# Judo Replay Italia

[![Site](https://github.com/andferrario/judo-replay-italia/actions/workflows/deploy.yml/badge.svg?branch=main)](https://github.com/andferrario/judo-replay-italia/actions/workflows/deploy.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11+-3776AB?logo=python&logoColor=white)
![Astro 7](https://img.shields.io/badge/astro-7-BC52EE?logo=astro&logoColor=white)
![JavaScript](https://img.shields.io/badge/javascript-F7DF1E?logo=javascript&logoColor=black)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

**Every contest of Italian judo tournaments, on video from the right moment.**

Pick an athlete or a category, tap a contest, and the video starts a few seconds before hajime.

➡️ **[andferrario.github.io/judo-replay-italia](https://andferrario.github.io/judo-replay-italia/)** (in Italian)

## The problem

Judo tournaments are streamed on YouTube as one long video per mat, often eight hours or longer. A contest lasts a few minutes. Finding the one you care about means knowing the mat, guessing the time and scrolling.

The official results do not always say who fought, on which mat and when. Even when they do, the right point of the video still has to be worked out, and it moves every time a stream is cut or restarted.

## The solution

The scoreboard shown in the video knows better. The program reads it: when the two athletes' names appear and the clock starts, that is the contest and that is its hajime. The link opens ten seconds before.

When the program is not sure, it says so, and a person decides.

## How it works

```mermaid
flowchart LR
  A["1 · Import<br/>results and videos"] --> B["2 · Read<br/>the scoreboard"]
  B --> C["3 · Review<br/>the doubtful ones"]
  C --> D["4 · Publish<br/>the website"]
```

1. **Import.** Athletes, categories, contests and links to the videos come from the tournament's online results.
2. **Read.** The program looks at the videos only where it needs to, reads the scoreboard and finds where each contest starts.
3. **Review.** A page on your own computer lists every contest next to a video player. Confirm a link, correct it, or leave the contest without one. A new tournament stays hidden from the site until you show it.
4. **Publish.** Push to `main`: the website is rebuilt and online in a couple of minutes.

## Getting started

You need:

- [uv](https://docs.astral.sh/uv/), which installs Python and the libraries and runs the program;
- [Node](https://nodejs.org), which builds the website and helps open YouTube's videos;
- a Mac, only to read the videos: it uses the text recognition built into macOS.

```bash
git clone https://github.com/andferrario/judo-replay-italia.git
cd judo-replay-italia
uv sync --extra video        # just "uv sync" if you do not read videos
```

The four steps, for one tournament:

```bash
uv run judoreplay fetch <tournament link>          # 1. import
uv run judoreplay read <tournament> --plan guided  # 2. read the videos (takes hours, can be resumed)
uv run judoreplay match <tournament>               #    and find where each contest starts
uv run judoreplay review                           # 3. open the review page
git add tournaments                                # 4. publish
git commit -m "Add a tournament" && git push
```

To see the website on your computer:

```bash
uv run judoreplay export
cd frontend && npm install && npm run dev
```

The tests run with `uv run pytest`, and in `frontend/` with `npm run build && npm test`.

## What is where

| Folder | What it holds |
|---|---|
| `src/` | the Python program: import, reading of the videos, review page |
| `frontend/` | the website |
| `tournaments/` | one folder per tournament: its results, the starts found on the videos, what was corrected by hand, and the state of its review |
| `docs/` | the details |

## Documentation

- [Adding a tournament](docs/import.md), step by step
- [Timing contests from the video](docs/video-timing.md): how it works and why
- [The website](docs/website.md): pages, player, sharing, publishing
- [Data contract](docs/contract.md) between the program and the website
- [Visit statistics](docs/analytics.md)
- [Open problems and ideas](docs/open-problems.md)

## License

[MIT](LICENSE). Not affiliated with any federation, organiser or results service. The videos belong to their owners and are played from YouTube.
