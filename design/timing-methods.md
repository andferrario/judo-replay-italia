# Design: three ways to time a tournament's links

Status: **implemented** (2026-12-20). The procedure that follows from it is [docs/import.md](../docs/import.md). Builds on [video-check.md](video-check.md), which
stays the reference for reading, OCR and matching; this document says what changes and why.

## 1. Why

Reading every video from start to end stopped working. On the night of 2026-12-19/20, after the
earlier days' readings and fifteen videos opened at once, YouTube answered yt-dlp with "Sign in to
confirm you're not a bot" from this connection. With an account kept for this, the Master Piemonte
was read whole (14 hours of video in 50 minutes), then the account was asked too. In a browser the
same videos play normally.

The cause is volume: a whole 6-hour video is ~4 GB of segments. Tournaments are added one or two a
month, so the answer is to read less, at a steady pace, and to have a way that needs no yt-dlp.

## 2. Decisions

1. **Three methods, chosen by the user for each tournament** (or for each mat):
   * **A, guided by JudoManager**: read around each contest's expected start;
   * **B, wide + fine**: one picture every 30 s, then densely around each contest found;
   * **C, checks in the browser**: Claude opens sample links in the built-in browser, on the
     user's YouTube account, and writes corrections. No reading code.
   Claude proposes a method from what `check` says (section 5); the user decides.
2. **A and B time every contest from the video**, as decided on 2026-12-18. **C is a sample**: it
   overturns that decision for the tournaments where the user chooses it, knowingly.
3. **Reading the whole video is no longer offered.** Its code and the readings it made (A1, Alpe
   Adria U21, Master Piemonte) are kept in git under a tag (section 8).
4. **The data do not say how they were found.** `starts.json` keeps its format; export and the
   review page use only which video and which second, whatever method wrote it. Hand corrections
   win over `starts.json`, which wins over JudoManager, as today.
5. **A steady pace**: one tournament at a time, at most a set amount of video per hour (one
   number, starting at 3 hours of video per hour). When YouTube refuses, reading **pauses**
   (section 4, Pause): it stops, keeps what was read, and the user is told; the user decides when
   to resume, or to finish with C.
6. **An account kept for this** can be used by yt-dlp (cookies file outside the repository, already
   in the code). It is an option, not a fix: it helped for one tournament, then was refused too.
   On 2026-12-21 the user had the cookies file deleted: reading is done without an account.
7. **yt-dlp always has a JavaScript runtime, and its warnings are shown** (2026-12-22). yt-dlp
   finds only Deno by itself; Node, when installed, is given to it with or without an account.
   Without a runtime it asks YouTube with one fallback client only (`visionos`), and after a night
   of reading every opening was refused, from every IP. Its warnings were hidden; they are shown,
   so that what yt-dlp says about such a choice is seen.
8. **No patch on patch.** Anything not in this document is discussed and added here first.

## 3. The flow

```
fetch    JudoManager + YouTube stream times     tournament.json                    (as today)
check    the saved data alone                   findings, per mat                  (new, seconds)
         → the user picks A, B or C per mat
read     A or B: only the pictures the plan asks .verify/<slug>/<video>.jsonl     (resumable)
match    as today, unchanged                    starts.json
   or C  Claude in the browser, docs/import.md  corrections/<slug>.json
review   the user, every new tournament at once corrections/<slug>.json
export   data for the site                      (as today; push on the user's word)
```

## 4. Reading less (A and B)

The reader, the OCR and the matcher stay as they are. What changes is the **picture plan**: which
segments of a video to download. A plan is given the video's segments and, for A, the mat's
contests in JudoManager's order; it asks for segments one batch at a time and sees what was read.

### A, guided by JudoManager

For each contest of a mat, in JudoManager's order:

1. Expected start = JudoManager's time in the video + the shift measured on the last contest found
   (0 at the first).
2. Read densely (every segment) from 15 s before to 30 s after it.
3. If both names are not on screen there, widen: one picture every 30 s within ±10 min, then
   ±30 min, then every video of the mat.
4. Where the names appear: read back picture by picture to where the board appeared, past pictures
   without it (boards are hidden now and then), until 40 s show none.
5. Read on picture by picture until three pictures show the clock below the first one read: the
   contest has started and one misread clock is outvoted (at most 3 min).
6. If the clock never runs there, that passage was the board shown before the contest: look for
   the next passage within 10 min after it (at most three passages).
7. The shift becomes where the board appeared minus JudoManager's time.

A gap in the broadcast is found by step 3: the contests after it are not where expected, the plan
widens once, and the new shift carries on.

### B, wide + fine

1. One picture every 30 s of every video of the mat.
2. Match those readings; for every contest found, steps 4 and 5 of A from its first sighting, on
   as far as it was seen if its clock has not run by then.
3. Match again on everything read.

For mats whose JudoManager times are unreliable (section 5), where A has nothing to go by.

Finals uploaded apart (a day's extra videos) are read with B, for the day's contests.

### Measured on the saved readings (2026-12-20)

`scripts/bench_plans.py`: on the whole readings of three tournaments, the plan picks among the
saved pictures, the unchanged matcher runs on those only, and the starts are compared with the
whole reading's.

First guesses, before tuning:

| Tournament | Plan | Video read | Same start | Within 10 s | Over 10 s | Lost |
|---|---|---|---|---|---|---|
| Alpe Adria U21 | A | 30% | 454/470 | 8 | 7 | 1 |
| | B | 27% | 405/470 | 50 | 15 | 0 |
| Assoluti A1 | A | 23% | 358/368 | 2 | 8 | 0 |
| | B | 31% | 328/368 | 35 | 5 | 0 |
| Master Piemonte | A | 41% | 184/204 | 4 | 14 | 2 |
| | B | 32% | 183/204 | 15 | 6 | 0 |

Tuned, as written above:

| Tournament | Plan | Video read | Same start | Different |
|---|---|---|---|---|
| Alpe Adria U21 | A | 42% | 470/470 | — |
| | B | 38% | 469/470 | 1 (+7 s) |
| Assoluti A1 | A | 29% | 368/368 | — |
| | B | 38% | 367/368 | 1 (+5 s) |
| Master Piemonte | A | 57% | 201/204 | 3 |
| | B | 49% | 201/204 | 3 |

The three of the Master Piemonte are the same pair met again in a Veterans pool (rounds 1, 2, 3):
names alone cannot tell which round a board is, and the whole reading itself is in doubt there.
They go to the review page, as every pair met more than once. Reading takes about a third to a
half of the video: dense mats (the Veterans, contests a few minutes apart) cost the most.

### Pace

A token bucket over all videos being read: at most `VIDEO_PER_HOUR` seconds of video downloaded
per hour of clock, one tournament at a time, up to one video per mat in parallel within it. A
refusal ("not a bot", "too many requests") pauses the tournament's reading (below).

### Pause (2026-12-21)

A refusal from YouTube is a pause, not an error: it is expected, and nothing done is lost.

1. **Stop at once.** At the first refusal, whether opening a video or downloading a picture, no
   further request goes to YouTube: videos not opened yet are not opened, mats being read stop.
2. **Keep everything.** Every picture is written to `<video>.jsonl` as soon as it is read; a mat
   whose plan has finished has its `.done` marker.
3. **Say it is a pause.** `read` ends with "paused" and exit code **2** (0: done, 1: an error to
   fix, such as a video that does not exist). A refusal while opening is a pause too, never
   reported as a video that does not open.
4. **The user is told.** Claude runs `read` in the background; when it ends, Claude sends the user
   a notification and says which mats are done, which are paused, and the command to resume.
   Claude never resumes on its own: the user says when.
5. **Resume without downloading again.** The same command resumes: mats with their `.done` marker
   are not opened at all, and in the others every second already read (or lost, below) is not
   downloaded again.

### A picture the text reader crashes on (2026-12-21)

Vision crashes on some ordinary frames, the same frame every time: trying that frame again later
is no use, and would cost a download. So, while its segment is still in memory:

1. the frame asked for;
2. the same frame retouched (2 px smaller), as before;
3. a frame half a second later in the same segment, or earlier when the segment ends first: no
   request to YouTube. Its text is kept at the second asked for: half a second is far below what
   a link needs, and the plan reads one picture every few seconds anyway;
4. if that fails too, the picture is **lost** for good: recorded as lost, never tried again, and
   no reason to open a finished mat again.

## 5. `check`: what the saved data say

Rebuilt for this flow (the first `check`, removed on 2026-12-18, is the starting point for the
rules and thresholds, not copied back as it was). Opens no video. Per day and mat:

* **gap**: the video is shorter than its broadcast by more than 20 s (YouTube's end time is off by
  up to ±17 s): how many seconds are missing;
* **unreliable times**: too many contests start less than 30 s after the previous one (a real
  contest never does): JudoManager's times cannot guide A on this mat;
* **outside the video**: contests whose time falls before or after their video;
* **no video** for a mat with contests; **no stream start** for a video.

It prints the findings and gives them to the review page. Suggested method per mat: no finding → A
(or C, if the user prefers); a gap → A (it finds gaps) or C (bisection); unreliable times → B.

## 6. C: checks in the browser

Followed from `docs/import.md`, so every import is done the same way. In short:

* The user is signed in to YouTube in the built-in browser; Claude only watches.
* For each video: open the first and the last contest's link and read the clock. If both open
  just before hajime and `check` reports no gap, the video is done.
* When the shift differs between two checked contests, a gap is between them: halve the stretch
  until the point is found, then write `{"day", "mat", "from", "shift", "why"}`.
* Stop when the shifts found add up to the seconds `check` says are missing. Check after long
  pauses in JudoManager's times (lunch, before the finals) in any case.
* Every correction says what was seen and where.

## 7. Review, tuning, tests

### Review page

* **One page for every tournament**: `judoreplay review` lists them, with how many contests are
  marked and how many findings `check` has; tournaments not fully reviewed come first. Each opens
  as today and writes to its own corrections file.
* Each tournament shows **the links the site will have**, computed as export computes them, with
  their source: JudoManager, JudoManager shifted by a correction, read on the video, set by hand.
* `check`'s findings for the tournament come first, each with a link to where to look.
* What a reading found (clock seen, passages left out, winner read) is shown when `starts.json`
  has it, as today; C's tournaments simply have none.

### Tuning and tests

* The windows of A and B are tuned on the saved readings of the three tournaments until they find
  the whole reading's start, with any exception written here with its reason.
* The tuning runs as a local bench (`scripts/`, or a `bench` command) over `.verify/`, not in CI:
  the readings are 44 MB and not in the main branch.
* CI tests: each plan on small hand-made readings (a gap, a contest not where expected, an
  unreliable mat), and the pace.

## 8. Code

### Kept

`fetch`, the reader and OCR (`read`, `readings`, `isolated`, `vision`, `clock`, `names`), the
matcher (`match`, `starts`), `verify/youtube.py` with the account option, corrections, export, the
review page (reworked as in section 7).

### Changed

* `read`: takes a plan (A or B, per mat) instead of reading every segment; the pace.
* `review`: several tournaments, links as export computes them, `check` findings.

### New

* plans A and B; `check`; `docs/import.md` (procedure C and how to choose).

### Archived

A tag `archive/full-video-reading` on a commit with the code as it is today (whole reading) and the
readings under `archive/video-readings/<slug>/`. The next commit removes that folder. The tag is
pushed to GitHub.

### Order of work, on a branch (done)

1. Tag and archive.
2. Tune A and B on the saved readings (bench), record the result here.
3. Plans in `read`, the pace; tests.
4. `check`; tests.
5. Review page; `docs/import.md`.
6. Merged on the user's word; the first run end to end is a tournament not imported yet, with the
   method chosen for it.

## 9. Open

* `VIDEO_PER_HOUR`: 3 hours of video per hour is a cautious start, to be revised with experience.
* The branch `video-check-all-tournaments` (the three tournaments held back): kept until they are
  imported with this flow.
