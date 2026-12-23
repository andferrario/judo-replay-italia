# Timing contests from the video

How the program finds where each contest starts, and why it does it this way. The steps to follow for
a tournament are in [import.md](import.md); what does not work yet is in
[open-problems.md](open-problems.md).

**No patch on patch.** Anything not written here is discussed and added here first; when an
approach changes, the whole flow is thought through again, then rebuilt.

## Words used here

* **Hajime**: the referee's call that starts a contest.
* **Board**: the scoreboard drawn on the video, with the two names and the clock.
* **Segment**: a piece of a YouTube video, a few seconds long; what is downloaded to get one picture.
* **Sighting**: a picture where a contest's board is seen. **Run** or **passage**: its sightings in a row.
* **Shift**: how far the video is from JudoManager's time.
* **Slug**: a tournament's name in addresses and folders, `campionato_italiano_assoluto_a1_2026`.

## Goal

Every contest gets a link that opens a few seconds before its hajime, with the athletes stepping on
the mat or bowing.

| The link opens | Verdict |
|---|---|
| 15 to 5 s before hajime | **perfect** |
| 20 to 15 s before, or up to 5 s after | **acceptable** |
| more than 20 s before, or more than 5 s after | **wrong**: the previous contest's result, or the start missed |

So hajime must be known to about ±5 s. The link opens 10 s before it. The scoreboard's first
appearance is not enough: it comes 10–90 s before hajime. The worst error is a link off by minutes
or hours (a stream cut or restarted moves every later contest of the mat); then a link too early,
since the viewer does not know which way to look.

The video is not used for results, draws or clubs: JudoManager says who fought and how it ended.

## Principles

1. **The video decides when; JudoManager decides who and in what order.** Its mats and order of
   contests are reliable. Its times are only a guide.
2. **Reading and deciding are separate steps.** What is read on screen is saved; deciding works on
   that alone, takes seconds and is run again freely.
3. **Never a wrong link in silence.** What the rules cannot be sure of goes to the review page. No
   rule guesses to avoid sending a case there.
4. **One thing failing never stops the rest.** A picture or a mat that fails is reported and the
   others go on; a stopped run resumes where it stopped. Only YouTube refusing stops everything.
5. **Read little, at a steady pace.** YouTube refuses whoever downloads too much. Hours per
   tournament are fine.

## The flow

```
fetch    JudoManager + YouTube stream times     tournaments/<slug>/tournament.json
check    the saved data alone                   findings and the plan, per mat        (seconds)
read     only the pictures the plan asks for    .verify/<slug>/<video>.jsonl          (hours, resumable)
match    what was read + JudoManager's order    tournaments/<slug>/starts.json        (seconds)
review   the user                               tournaments/<slug>/corrections.json, review.json
export   data for the site                      data/
```

`export` takes each link from, in order: a hand correction, `starts.json`, JudoManager's time. A
tournament not read keeps JudoManager's times. Hand corrections of *when* (shifts, starts) made
before a reading are dropped once the tournament is read and reviewed; what the video cannot give
(titles, winners, extra videos) stays. Every kind of correction is described in
[`corrections.py`](../src/judo_replay_italia/corrections.py), and what the review keeps without changing a link in
[`review_state.py`](../src/judo_replay_italia/review_state.py). How the files combine is in one place,
[`saved.py`](../src/judo_replay_italia/saved.py), for the site and the review page alike.

A contest is told by its age group, category and fight number, which stay the same when JudoManager
corrects a start time. If a number is given to another pair, `export` stops and asks for a new `match`.

What was read stays in `.verify/`, out of git: it can be read again.

In the code, `read` and `match` are in `src/judo_replay_italia/timing/`; the review page and its notes in
`src/judo_replay_italia/backoffice/`.

## From a time of day to a point of the video

JudoManager does not say where a contest is in the video. It gives the time of day (UTC) when the contest
started; YouTube gives the time of day when the broadcast started. The program works out the rest, on
`fetch`:

```
point of the video = contest's start − broadcast's start − 10 s
```

For example, a broadcast that started at 08:30:00 and a contest at 09:50:00: the contest is at 1:20:00 of
the video, and the link opens at 1:19:50.

In these documents, "JudoManager's time in the video" is this calculated point. It is only as good as what
it starts from, and it is wrong when:

* the contest was recorded late or early in JudoManager;
* the broadcast was cut: the video lacks those seconds, and every later contest comes earlier in it;
* the broadcast stopped and restarted in another video;
* YouTube does not say when the broadcast started: then nothing can be calculated.

So it is where to start looking, and the video decides. A tournament not read yet uses it as it is.

## `check`: what the saved data say

Opens no video. Per day and mat:

* **gap**: the video is shorter than its broadcast by more than 20 s (YouTube's end time is off by up
  to ±17 s);
* **unreliable times**: too many contests start less than 30 s after the one before, which a real
  contest never does;
* **outside the video**: contests whose time falls before or after their video;
* **no video** for a mat with contests; **no stream start** for a video.

It suggests the plan: `wide` where the times are unreliable, `guided` everywhere else (it finds gaps
by itself).

## Methods

A method is a **source** (where the video is seen and who reads it) and a **plan** (which pictures to
look at). Today:

| Source | Plans |
|---|---|
| **yt-dlp**: segments downloaded from YouTube, a frame taken with ffmpeg, read by Vision, the Mac's text recognition | `guided`, `wide` |
| **browser AI**: Claude looks at the video in the built-in browser; fit for tens of pictures, not thousands | samples: the first and last contest, then halving where the shift changes ([import.md](import.md)) |

Reading the whole video was dropped: about 4 GB for 6 hours, YouTube refused after a few tournaments, and
the plans above find the same starts ([Measured](#measured)).

### `guided`: around JudoManager's times

For each contest of a mat, in JudoManager's order:

1. Expected start = JudoManager's time in the video + the shift measured on the last contest found.
2. Read every segment from 15 s before to 30 s after it.
3. If both names are not on screen, widen: one picture every 30 s within ±10 min, then ±30 min, then
   every video of the mat.
4. Where the names appear, read back to where the board appeared, past pictures without it, until
   40 s show none.
5. Read on until three pictures show the clock below the first one read (one misread clock is
   outvoted), at most 3 min.
6. If the clock never runs, that was the board shown before the contest: look for the next passage
   within 10 min, at most three passages.
7. The shift becomes where the board appeared minus JudoManager's time.

After a gap the contests are not where expected: step 3 widens once, and the new shift carries on.

### `wide`: every 30 s, then densely

For mats whose times are unreliable, and for the finals uploaded apart:

1. One picture every 30 s of every video of the mat.
2. `match` on those; for every contest found, steps 4 and 5 above.
3. `match` again, on everything read.

### Measured

`scripts/bench_plans.py` lets a plan choose among the pictures of a whole reading and compares the
starts found (2026-12-20):

| Tournament | Plan | Video read | Same start | Different |
|---|---|---|---|---|
| Alpe Adria U21 | guided | 42% | 470/470 | — |
| | wide | 38% | 469/470 | 1 (+7 s) |
| Assoluti A1 | guided | 29% | 368/368 | — |
| | wide | 38% | 367/368 | 1 (+5 s) |
| Master Piemonte | guided | 57% | 201/204 | 3 |
| | wide | 49% | 201/204 | 3 |

The three of the Master Piemonte are pairs met more than once in a pool: the whole reading itself is
in doubt there ([open-problems.md](open-problems.md)). The bench runs by hand, not in CI: it
needs the whole readings of the first three tournaments, kept in `.verify/` on the Mac that made them.

### Method labels

Each tournament shows in the review page how its links were found: what was done, not with which
tool, with the parameter that changes the result. A tournament has as many labels as were used.

| Label | How the links were found |
|---|---|
| `JUDOMANAGER` | JudoManager's times, shifted by a mat's correction or not; nothing read |
| `SCAN_GUIDED_JM` | pictures read around JudoManager's times (`guided`) |
| `SCAN_WIDE_30` | one picture every 30 s, then densely where a contest is found (`wide`) |
| `SCAN_FULL_5` | the whole video, one picture every ~5 s (no longer used) |
| `AI_CHECK` | found by the AI looking at the video |

A new parameter makes a new label (`SCAN_WIDE_60`). `plans.label` builds it, `read` writes it in the
mat's `.done` marker, and `match` copies it into `starts.json`. `JUDOMANAGER` is computed. What no
reading recorded is written once in `review.json`: `"methods": ["AI_CHECK"]`.

## Reading (`judoreplay read`)

* **A picture is the first frame of an HLS segment**, at 720p or the best below it, at least 5 s from
  the one before. The text of the whole frame is saved with where each line is; nothing is assumed
  about where the scoreboard is.
* **Before reading**, it stops if a mat with contests has no video, or a video does not open.
* **Pace**: at most 3 hours of video per hour of clock (`--per-hour`), over all mats together, one
  tournament at a time, up to 6 mats at once.
* **A picture Vision crashes on** crashes it every time. The same frame 2 px smaller is tried, then the
  one half a second away in the segment still in memory: nothing more is downloaded. If that fails
  too the picture is recorded as lost and never tried again. Vision runs in its own process, so a
  crash costs one picture.
* **JavaScript runtime**: yt-dlp is given Node when it is installed. Without a runtime it asks YouTube
  with one fallback client only. Its warnings are shown.
* **No account.** One kept for this was refused too after a tournament. The code still takes a cookies
  file (`youtube.py`), but reading is done without.

### Pause

YouTube refusing ("not a bot", "too many requests") is a pause, not an error:

1. **Everything stops at the first refusal**, opening a video or downloading a picture: no further
   request goes to YouTube.
2. **Everything is kept.** Each picture is saved as soon as it is read; a finished mat has its `.done`
   marker.
3. **`read` ends with "paused"**, exit code 2 (0: done, 1: an error to fix), and the command to resume.
4. **The same command resumes**: finished mats are not opened, and nothing already read is downloaded
   again.

The user decides when to resume.

### Opening through the phone

YouTube refuses to *open* videos from an address it distrusts; the segments then come from anywhere.
A phone's mobile address is still accepted (tested on 2026-12-22, then used to finish the Alpe
Adria U18). So `read --open-through <interface>` opens the videos through the phone, a few KB, and downloads
the segments, about 2 GB an hour, over the home connection. The steps are in [import.md](import.md#opening-the-videos-through-the-phone).

* Opening happens at the start and again when the segments' addresses expire, about every 6 hours: the
  phone must stay connected.
* The interface must have an address, or `read` stops before opening anything.
* A VPN must be off: it takes the default route, and the segments would go through it.

## Matching (`judoreplay match`)

Per day and mat: JudoManager's contests in order, against what was read in the mat's videos, in time
order. No network and no text recognition.

### What counts as a sighting

A frame **shows a contest** when both its surnames are inside a scoreboard place, each as a whole word,
tolerant of misread letters (`ESEMPI0` is ESEMPIO; `TAL` is not in `ITALO`). The clock is read at the
place's clock spot, when it is there.

**Scoreboard places** are learnt for each video, since the broadcast draws its board at a fixed spot:
where the two surnames of the same contest appear together, for at least 5 different contests (fewer
on a video with few); then, near there, the spot where a clock is read most often. A video may have
more than one: a different board in the afternoon, or the arena's own screens. Text outside every
place is ignored: screens of other mats, banners, sponsors. A line counts when it touches the place,
because a name is often read together with the club beside it.

A video with no scoreboard place stops `match` with an error, and nothing is written.

### Placing each contest

Sightings of a contest form a **run**, which ends when another contest is seen or after 10 minutes
without its own. Each contest gets one run at most: runs follow JudoManager's order, do not overlap,
and keep as many sightings as possible. A run left out (a contest seen out of order, or twice) goes to
the review page, with the winner the broadcast named just after it.

A contest not seen in its mat's videos is looked for in the day's extra videos, such as the finals
uploaded apart.

### Timing a contest

The **full length** of an age group's contests is the value boards most often wait at, still, before
the start.

| Case | When | Where the link opens |
|---|---|---|
| `hajime` | the clock is read below full length: hajime is `length − value` seconds before, exact to about a second | 10 s before hajime |
| `started` | hajime is before the video, or the clock is first read with more than 5 s gone: a matte may already have stopped it | where the board appears |
| `no_clock` | the clock was never read | where the board appears |
| `clock_still` | the clock never left the full length | where the board appears |
| `unusual_length` | the clock shows more than the age group's length | where the board appears |
| `not_seen` | the contest was never seen | no link |

Every case but `hajime` goes to the review page. `starts.json` keeps, for each contest, the video, the
second, the case and what was read as evidence.

## The review page (`judoreplay review`)

A local page with every tournament and, for each, every contest with the link the site will have, where
that link comes from, and a player that stays open.

* **States.** A tournament is **to check**, with its number of open cases, or **checked**, with the
  date. The user checks samples, not every contest, so the number of contests marked is not shown. A
  tournament matched again after being checked goes back to "to check".
* **Open cases** are what the user has to decide: a contest found doubtful, or a passage left out whose
  contest is not on that mat. `check`'s findings and a mat's `"info"` are shown in grey, as information:
  there is nothing to decide about them.
* **Decisions** on a contest: ✅ right, ❌ not found (no link rather than a wrong one), ⏱ link here: the
  player's second is the link as is. The start of the link is marked, not hajime: where hajime is
  missing, the user chooses what the viewer sees first.
* **On the site or hidden.** A switch for each tournament, in the list and in its page. Hidden ones are
  in the repository but `export` leaves them out. A tournament fetched for the first time is hidden.
* **Everything decided is saved at once** in the tournament's folder (❌ and ⏱ in `corrections.json`, the
  rest in `review.json`), and survives a new `match`. It
  reaches the site with the user's push.
* **Notes** 📝 on a contest or on the tournament, for Claude: reading errors above all, so the program
  can be improved. They stay on this computer (`.verify/notes/<slug>.json`), never in git, and keep what
  the page showed when they were written. `judoreplay notes [slug]` prints them. A note is emptied only
  when the user agrees.
