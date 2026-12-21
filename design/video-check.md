# Design: timing every contest from the video

Status: **implemented** (approved 2026-12-18, merged 2026-12-19 after A1 and Alpe Adria were
reviewed). Replaces the first design, whose search and correction rules grew patch on patch; that
version is in git history.

## 1. Goal

When a tournament is imported, **every contest gets a link that opens a few seconds before its
hajime**: the athletes stepping on the mat or bowing. Every link is measured on the video; none is
estimated from JudoManager's times.

Where a link opens, relative to hajime:

| Opens | Verdict |
|---|---|
| 15 to 5 s before | **perfect**: the athletes step on or bow |
| 20 to 15 s before, or up to 5 s after | **acceptable** |
| more than 20 s before, or more than 5 s after | **wrong**: the previous contest's result, or the start missed |

So hajime must be known to about ±5 s, for every contest. The link opens `LEAD_SECONDS` (10)
before it, as today. The scoreboard's first appearance is not enough: it comes 10–90 s before
hajime, depending on when the operator loads the contest.

What goes wrong today, by weight: a link off by minutes or hours (a stream cut or restarted, so
every later contest of that mat is off by the same amount) is the worst; too early is worse than
a little late, since the viewer does not know which way to look.

Not goals: reading results, draws or clubs from the video (JudoManager stays the source of *who*
fought and *how it ended*); running in GitHub Actions (it runs on the Mac at home).

## 2. Principles

1. **The video decides when; JudoManager decides who and in what order.** JudoManager's mat and
   order of contests are reliable. Its times only help to tell what is missing.
2. **Reading and deciding are separate steps.** Reading the video knows nothing about the
   contests; deciding works only on what was read, takes seconds and is re-run freely.
3. **Never a wrong link in silence.** What the rules cannot be sure of goes in the review page.
   No rule guesses to avoid sending a case there.
4. **One thing failing never stops the rest.** A picture, a video, a mat that fails is reported;
   the others go on, and a stopped run resumes where it stopped.
5. **Slow is fine.** Hours per tournament are acceptable. A speed-up is allowed only if it gives
   the same result.

## 3. The flow

```
fetch    JudoManager + YouTube              tournaments/<slug>/tournament.json        (as today)
read     every video, frame by frame        .verify/<slug>/<video>.jsonl              (hours, resumable)
match    readings + JudoManager's contests  tournaments/<slug>/starts.json + review page   (seconds)
review   you, in the review page            corrections/<slug>.json                   (your decisions)
export   data for the site                  data/                                      (as today)
```

### Before reading: preflight

The run stops at once, before reading anything, if:

* a day and mat with contests has no video;
* a video does not open (yt-dlp cannot read it).

The message says which ("day 1 mat 2 has no video", "video X does not open: <error>").

### Videos JudoManager does not know

Written by hand in `corrections/<slug>.json` before reading, as today:

* **another video of a mat** (the broadcast stopped and restarted in a new video):
  `{"day": 1, "mat": 1, "video": "<id>"}`. A mat's videos are read in order, as one timeline;
* **a finals video** uploaded apart (A1: `zjeeEX0Il74`): `{"day": 1, "video": "<id>"}`, with no
  mat. See "Finals video" in section 10.

## 4. Reading the video (`judoreplay read <slug>`)

For each video, independently of JudoManager:

* **One frame every 5–7 s**: the first of each HLS segment, skipping segments that start less
  than 5 s after the last one read (some videos come in 3-second segments), the whole video, at
  720p (or the best below it the video has: the Master Piemonte is 480p, and reads well).
* **OCR on the whole frame**, Apple Vision accurate mode: every text line with its box (where on
  the picture). No scoreboard area is assumed at this step.
* **Saved as read**, one line per frame, in `.verify/<slug>/<video>.jsonl` (ignored by git, a
  few MB per video). Downloads are deleted when a video is done; readings stay, so matching can
  be changed and re-run in seconds, without the video.

A video read to the end gets a `<video>.done` file; `match` warns about videos without one.

### Running

* **At most 6 videos at a time** (a day's mats), each one step after the other (download, decode,
  OCR). No pipeline: the Mac stays usable. Reading waits mostly on YouTube (3–9 s a picture on
  A1, the Mac nearly idle), so more videos at once cost little. Measured (section 9): 1.2–1.4 s per frame, so about 70–85 min
  for a 6-hour video; a day of 4 mats in about 1.5–2 hours.
* **YouTube says "too many requests"** (or a download fails): wait and retry, with growing
  pauses. If it goes on, that video stops, is reported as not read, and keeps what it read.
* **A picture Vision crashes on** costs that picture only (it runs in its own process, and is
  retried 2 px smaller, then half a second away in the same segment: timing-methods.md, section 4).
  It is recorded as lost, not as empty, and not tried again.
* **A run stopped** (crash, network, the Mac asleep) resumes at the next frame not read.

## 5. Matching (`judoreplay match <slug>`)

Per day and mat: JudoManager's contests in order, against the mat's readings in time order.

### What counts as a sighting

A frame **shows contest X** when, **inside a scoreboard place** (below), there are:

* **both surnames** of X, each as a whole word (tolerant of OCR errors: `SCARS0` is SCARSO; not
  inside another word: `LOI` is not in `ALOISI`);
* **a clock** (`m:ss`).

**Scoreboard places.** The broadcast's scoreboard is a graphic drawn at a fixed place of the
picture. For each video, the places are learnt from the readings: first where the two surnames of
the same JudoManager contest of that mat appear together, for at least 5 different contests (fewer
on a video with few contests); then, near each, the spot where a clock is read most often: the
scoreboard's clock, not a screen's in the background. A video may have more than one place (A1
has a different board in the morning and in the afternoon; the arena's own screens of the same
mat show the same contest). Text outside every place is ignored, and only the clock at the
place's clock spot is read: screens of other mats in the background, banners, sponsors. A line
counts for a place when it touches it: OCR often joins a name with the club beside it, a line that
runs out of the board.

**A video with no scoreboard place stops** with an error: "no broadcast scoreboard found". Nothing
is written for it; a solution is found when such a tournament comes.

### Placing each contest

The contests of a mat appear in JudoManager's order. Each contest is placed at its **run**: its
consecutive sightings, chosen so that runs follow the order and do not overlap, keeping as many
sightings as possible. Sightings left out (a contest seen out of order, or seen twice) go in the
review page; nothing is guessed from them. The page tells each one plainly: where the board was
seen, and either the passage the contest kept instead (the contest goes to "to check", showing
both) or the two contests it falls between. For every passage it also says who the broadcast named
winner just after it (a frame with "WINNER" and only one of the two surnames): a contest stopped,
decided, and resumed later shows two passages with two different winners.

### Timing a contest

The contest's **full length** is the clock its age group starts from in this tournament (4:00,
3:00, 2:00): the value boards most often wait at, still, before their contest starts (the first
clock of a run, read again unchanged on the next sighting).

1. **Hajime seen**: the clock is first read below full length a few seconds after the board
   appeared. The clock ticks with the time, so hajime is `length − value` seconds before that
   frame (and not before the last frame still at full length): exact to about a second, with no
   more frames to read. **Link: hajime − 10 s.** This holds too when the board appears only once
   the clock runs (often, on real broadcasts): the clock still says when it started.
2. **Hajime not seen**: the video began mid-contest (by the clock, hajime is before the video), or
   the clock is first read with more than 5 s of the contest gone: the board is almost always seen
   waiting at full length before hajime (203 contests of 209 on A1 mats 1–3), so a board first read
   later was missing, and a matte may already have stopped the clock. **Link: where the board first
   appears.** It goes in the review page as "hajime not seen".
3. **Not seen at all**: no run. **No link.** It goes in the review page with links to the previous
   and the next contest of the mat, where to start looking.

Any other case (the clock never read, never counting down within the run, a length unusual for
the category) goes in the review page, with the link at the first frame of the run.

### What it writes

* `tournaments/<slug>/starts.json` (committed: the site is built from it): for each contest, the
  video, the second the link opens, which case of the three, and the evidence (the frame second
  and what was read).
* The review page (section 6).

`export` takes each link from, in order: a hand correction, `starts.json`, else no link. See open
question 3 for tournaments not read yet.

## 6. The review page (`judoreplay review <slug>`)

A local page for checking links quickly, many at a time:

* The contests of a day and mat in a list; a **player that stays open**, as on the site. Clicking
  a contest moves the player to its link, without opening YouTube.
* For each contest: **✅ right** (the link opens before hajime, the athletes stepping on or bowing),
  **❌ wrong**, and **"link here"**: pause the player where the link should open and press it; the
  second is taken from the player and is the link as is. The link is marked rather than hajime
  because where hajime is missing (a stream starting or coming back mid-contest) the user chooses
  what the viewer sees first, such as the broadcast's opening screen.
* **Uncertain contests first**, each with its problem: not found, hajime not seen,
  clock not read, sighting out of order, video not read. Then every other contest, for checks.
* The decisions are saved to `corrections/<slug>.json` as hand corrections, which win over
  `starts.json`: "link here" as `"start"`, ✅ as `"ok": true` (nothing changes, but it is
  what the tests are checked against, section 7), ❌ without a start as `"wrong": true` (no link
  rather than a wrong one).

Served by a small local server started by the command, so the page can write the file. Missing
winners and other JudoManager gaps can be listed here later.

## 7. Testing before trusting

* **Reference**: one whole day and mat is read and matched, then reviewed by the user in the
  review page, contest by contest. Its decisions are the reference.
* **Known hard cases**, each a test:
  * a clock of another mat on a background screen (COUTO HOTTIS; seen also on A1 mat 2);
  * surnames read where they are not (LOI, SIRACUSA, ISONI);
  * Cadetti A1 mat 4, the finals;
  * A1 mat 5, PREJALMINI vs TOMBOLINI: the broadcast comes back mid-contest;
  * Alpe Adria's small scoreboard;
  * Coppa Italia day 1 mat 1: the stream restarted in a new video;
  * the Master Piemonte: a "made for kids" video, 480p.
* **Passing** means: every contest is perfect or acceptable (section 1), or is in the review
  page. No wrong link outside it.
* Matching is pure: tests run on saved readings, without network or OCR.

Merged into `main` only once it passes, on A1 and Alpe Adria first.

## 8. Code

### Kept from the current code, after a line-by-line review

* `IsolatedReader`: Vision in its own process, a crash costs one picture.
* `TextReader` interface and `VisionReader`: another OCR is another class.
* YouTube access (`verify/youtube.py`): HLS segment list and download, only if clean; otherwise
  rewritten. Thumbnails are not used for now.
* In the data: each stream's end time (unused, harmless) and each athlete's JudoManager id (for
  finding an athlete across tournaments later).

### Removed

`judoreplay check` and `checks.py` (the static checks only told the old search how far to look),
`judoreplay verify`, the search, decision, shift and report modules, `corrections/*.auto.json`,
and the code in `export` and `corrections.py` that applies them. One commit, before the new code.

### Dependencies

yt-dlp ≥ 2026.12.12: the version in use (2026.10.26) cannot open "made for kids" videos; the new
one does, without Node or Deno. Video dependencies (ffmpeg, pyobjc) stay an optional extra, so
GitHub Actions installs only what `export` needs.

### Order of work, on a branch

1. This document, approved.
2. Remove the old check (one commit).
3. Reading: `judoreplay read`, resumable, 6 videos at a time.
4. Matching: places, sightings, runs, timing, `starts.json`; tests on saved readings.
5. Review page.
6. One day and mat reviewed by the user: the reference. Then the hard cases.
7. Merge, then whole tournaments; the three held back (Cadetti A2, Juniores A1, Coppa Italia).

## 9. Measured (2026-12-18)

Ten minutes from one hour into the video, one frame every 6 s, on this Mac (Intel i9):

| Video | Download | Decode | OCR | Per frame | 6-hour video |
|---|---|---|---|---|---|
| A1 mat 2, 720p | 0.45 s | 0.35 s | 0.58 s | 1.4 s | ~85 min |
| Master Piemonte mat 1, 480p | 0.64 s | 0.22 s | 0.32 s | 1.2 s | ~70 min |

A 720p segment is ~1.2 MB: reading a whole 6-hour video downloads ~4 GB.

Possible speed-ups, only if the result stays the same: skip what the thumbnails show has no
scoreboard (the still picture before the stream starts, breaks).

## 10. Settled

* **Readings are not committed.** They can always be read again.
* **Tournaments not read yet keep today's JudoManager-based links** until read; every published
  tournament is read before the next new one is added.
* **Hand corrections of *when*** (shifts, starts) are dropped for a tournament once it is read and
  reviewed. Hand entries the video cannot give stay (titles, winners, extra videos).
* **Finals video.** JudoManager gives every final its mat and time, but on A1 that moment is not
  inside the mat's videos (the finals were streamed in a separate "Finali" upload). A contest whose
  moment no video of its mat covers is looked for in the day's extra videos, in JudoManager's time
  order; if not found there either, it is "not seen" in the review page.
