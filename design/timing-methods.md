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
4. **Export uses only which video and which second**, whatever method found them. Hand
   corrections win over `starts.json`, which wins over JudoManager, as today. Since 2026-12-23 the
   data also say which method found them, for the review page only (section 7, "Method labels").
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
8. **Videos can be opened through the phone** (2026-12-22): `read --open-through <interface>`
   opens them from the phone's mobile IP and downloads at home. See "Opening through the phone".
9. **No patch on patch.** Anything not in this document is discussed and added here first.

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

### Opening through the phone (2026-12-22)

When YouTube refuses to open videos from home and from the VPN, the phone's mobile IP is still
accepted. Opening is a few KB; the segments, about 2 GB an hour, are better on the home Wi-Fi.
Tested on 2026-12-22: a video opened from the phone (USB, 4G), its playlist and a segment
downloaded over the home Wi-Fi. YouTube redirects the segment a few times (its address carries
the IP that opened it) and then serves it whole, the same bytes as through the phone.

1. **One option, of the yt-dlp source only:** `read --open-through <interface>`, the Mac's network
   interface of the phone (the phone on USB with Personal Hotspot on is `en7` here; `networksetup
   -listallhardwareports` names it "iPhone USB"). Without it, nothing changes.
2. **Only the opening goes through it**, at the start and again when the segments' addresses
   expire: yt-dlp's `source_address` is the interface's IPv4 address, read when `read` starts
   (`ipconfig getifaddr`). Playlists and segments go by the Mac's default route, the Wi-Fi.
3. **The interface must be up**, or `read` stops before opening anything: an error, not a pause.
4. **The VPN must be off**: it takes the default route, and the segments would go through it.
5. On macOS the phone's interface keeps "Disable unless needed" unticked in System Settings →
   Network → iPhone USB, or it is off while the Wi-Fi is on.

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

* **One page for every tournament**: `judoreplay review` lists them. Each opens as today and writes
  to its own corrections file.
* **What the list shows (2026-12-23).** The user checks samples, not every contest: how many
  contests are marked says nothing, and `check`'s findings are facts of the data that stay after
  they are dealt with. So each tournament shows its method labels and one of two states:
  * **to check**: never marked as checked, or matched again after the mark (`starts.json` says
    when `match` wrote it: then "read again on <date>"); with the number of open cases;
  * **checked**: with the date it was marked.
  Tournaments to check come first, newest first; checked ones last.
* **Open cases** are the ones the user has to decide, each until it has a decision:
  * a contest a reading found doubtful (clock never started, hajime not seen, not seen at all...);
  * a passage a reading left out.
  `check`'s findings are not cases (2026-12-23): they tell the plan to read with, not something
  the user can fix; what they cause shows on the contests themselves.
* **Every open case can be closed from the page**:
  * a contest: right (O), link here (L), or **not found (X)**: checked, no start found, **no link**
    rather than a wrong one (`"wrong": true`, as today);
  * a passage left out: dealt with (whatever was done about its contest).
  A closed case leaves the count; it stays shown in its mat, marked as closed.
* **Each mat has two lists** (2026-12-23): "to check" (its open cases) and every contest in order.
  A passage left out is told on its contest's row ("board seen: … ← used · …") and closes with it;
  one whose contest is not on the mat is a row of its own in "to check". No list of passages apart.
* **A link to the tournament's JudoManager page** (its general page, not a contest's), to look at
  its draws and results when a case needs it.
* **"Tournament checked"**, a button in the tournament, when the user's samples are done:
  `{"checked": "<date>"}` in its corrections file. Open cases left then are left on purpose.
* **Shown on the site or hidden (2026-12-23).** Everything is always committed (the repository is
  the backup, a tournament half reviewed included); being in the repository is not being shown.
  Each tournament has a switch, "on the site" or "hidden", on its row in the list (both lists, no
  list of its own) and in the tournament: `{"hidden": true}` in its corrections file, an entry
  that changes no link. `export` leaves hidden tournaments out of the site. `fetch` writes it for
  a tournament it saves for the first time: a new import is hidden until the user shows it.
  Publishing stays the user's push: what the page decided is already in the corrections file.
* Closing a passage is also written in the corrections file, so the state survives a new `match`:
  `{"closed": {"day": 1, "mat": 2, "video": "<id>", "first": 1234}}`. A passage whose contest is
  decided is closed with it.

### Method labels (2026-12-23)

Each tournament shows how its links were found, as labels: what was done, not with which tool,
with the parameter that changes the result. A tournament has as many as were used.

| Label | How the links were found |
|---|---|
| `JUDOMANAGER` | JudoManager's times (shifted by a mat's correction or not), nothing read |
| `SCAN_GUIDED_JM` | pictures read around JudoManager's times |
| `SCAN_WIDE_30` | one picture every 30 s, then densely where a contest is found |
| `SCAN_FULL_5` | the whole video, one picture every ~5 s |
| `SCAN_FULL_1` | the whole video, one picture a second (the browser at 2×, to come) |
| `AI_CHECK` | found by the AI looking at the video |

* A new parameter makes a new label (`SCAN_WIDE_60`, a guided scan around other times than
  JudoManager's): results found differently are told apart. The label is built from the plan and
  its parameter in the code (`plans.label`), never written by hand in the code twice.
* `read` writes the label of each mat's plan in its `.done` marker; `match` copies it into each
  mat of `starts.json`, with the time it wrote the file (`"matched"`).
* `JUDOMANAGER` is computed: some contest's link comes from JudoManager.
* What no reading recorded (tournaments read before 2026-12-23, links the AI found) is written
  once in the corrections file: `{"method": "SCAN_FULL_5"}`, `{"method": "AI_CHECK"}`.
* `{"checked": "<date and time>"}` in the corrections file marks the tournament checked.
* Each tournament shows **the links the site will have**, computed as export computes them, with
  their source: JudoManager, JudoManager shifted by a correction, read on the video, set by hand.
* `check`'s findings for each mat come first, as information in plain Italian (grey, no button, not
  counted): what they mean for the links, so a doubtful contest near them is understood.
* What a reading found (clock seen, passages left out, winner read) is shown when `starts.json`
  has it, as today; C's tournaments simply have none.

### Notes (2026-12-23)

The user writes notes in the review page, for Claude to read: above all reading errors ("clock never
started", but on the video it starts), so they are collected and the program improved; also any
case worth explaining (a pair JudoManager has fight twice).

* **A note on each contest, and one on the tournament.** A field under the contest, opened with a
  button; saved when left; emptied, it is deleted.
* **Local, not in git, not on the site**: `.verify/notes/<slug>.json`. They change no link; a
  decision still goes through the buttons.
* **Each note keeps what the page showed when written**: the contest, its link and video, how the
  reading found it. The data may change after a new `match`; the note still says what was wrong.
* **The list of tournaments shows how many notes each has.**
* **`judoreplay notes [slug]`** prints them, for Claude: what the user wrote, with what was shown.
  Claude reads them when asked, answers or fixes, and empties a note only when the user agrees.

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

### Known problems of `match`, from the review (2026-12-23, to design, not to patch)

Collected from the user's notes on Master Piemonte and Alpe Adria U18 (`.verify/notes`). Not to be
fixed one by one: the way a contest is told apart on the video is to be redesigned as a whole,
with these cases as its tests, then rebuilt (rule "No patch on patch").

1. **The same pair fights more than once on a mat** (round robins of few athletes; Piemonte mat 1,
   three pairs with 2–3 contests each). The board shows names, not the round: every frame counts
   for all the pair's contests at once, runs are cut into single frames, the first contest is
   "seen several times" and the next ones "clock never started" / "hajime not seen". Every later
   contest had to be set by hand.
2. **One contest seen as two or more passages**: the board leaves and comes back while the clock
   goes on (a replay, a graphic; Piemonte mat 2 at 3:14:40 the clock is at 0:29); golden score
   (U18 mats 5 and 6, once almost 9 minutes); a penalty annulled and the contest resumed (U18
   mat 2); part of a contest fought again (Piemonte mat 2, bronze). The link is right, but the
   contest is flagged "seen twice" for nothing.
3. **A passage given to the wrong contest when one athlete is in both** (U18 mat 4 at 1:10:20, a
   repechage of the same athlete; U18 mat 2, the next contest of the same athlete marked "clock
   not read" though it is fine). The other name was matched on something else on screen.
4. **The clock is read as still when it runs** (Piemonte mat 1, U18 mat 1 at 1:46:53).
5. **The board stays on screen after the contest** (U18 mat 6, ends at 41:58), or **is shown long
   before it** (U18 mat 4, the board up and then a 10-minute pause): the passage is longer than
   the contest.
6. **No board on the broadcast** for a while (U18 mat 4 around 4:17–4:23): nothing to read, the
   contest is not seen. Only a hand link can fix it.
7. **A frozen video**: Piemonte mat 2, the picture is still for the first 59 minutes while the
   board runs. Links there lead to nothing worth watching. Not something reading can know: a hand
   correction of the mat ("frozen from 0:00 to 59:00", no links inside), a new kind to design.
   Meanwhile the mat says it in grey in the review page (`{"day": 1, "mat": 2, "info": "..."}`, an
   entry that changes no link), and the user marked the doubtful contests in that stretch "not found" (X); the others
   there keep their link. When the correction exists, those X inside it go: an X then means only
   "start not found".

Problems 1–3 point to the same root: a passage is a run of frames with both names, cut by time
gaps and by other names; the round, the clock's continuity and who else is on screen are not used
to tell contests apart.

### When YouTube refuses every opening (2026-12-22)

Since about 2026-12-20, yt-dlp without an account is refused ("Sign in to confirm you're not a
bot") when it opens a video, from four VPN servers and from a home connection. yt-dlp issues #10128,
#15865, #18219 and #18294 treat it as the reputation of the IP and of the session, not something a
yt-dlp release fixes. Opening a video is needed once at the start and again about every 6 hours,
when the segments' addresses expire. The Alpe Adria U18 was read for 6 hours (474 of 686 contests
timed) before such a reopening was refused.

Three ways kept for later, not designed yet:

1. **Reading in the browser.** A program plays the six mats' recordings at once in a browser,
   visible (always after the tournament, never during the live broadcast), and
   takes a picture of the scoreboard where needed: no yt-dlp, so no opening to refuse. About the
   length of the broadcast at 1× (some 10 hours), half at 2×, less if it jumps where method A
   expects contests. To decide: which browser and session, and how the pictures are taken.
2. **Opening through the phone, downloading at home.** The Mac on the home Wi-Fi and the phone
   (USB) at once; yt-dlp opens the video through the phone (`source_address`), segments are
   downloaded at home. Opening costs a few KB of mobile data. Tested on 2026-12-22: it works;
   chosen, see "Opening through the phone" in section 4.
3. **Everything through the phone's hotspot.** A mobile IP, shared by many, is rarely refused;
   about 2 GB of mobile data per hour of reading at 3 hours of video per hour.

### Methods, clear and chosen in the code (2026-12-22, to design later)

The user wants the ways of finding where each contest starts to be plain in the code and chosen by
the user. The letters A, B, C, D go: a way is two choices, each with its own name in the code.

**1. Source: where the video is seen, how a picture is taken, and who reads it** (one choice)
* **yt-dlp**: segments downloaded from YouTube, a frame taken with ffmpeg, read by Vision (the
  Mac's text recognition). Today: `YouTubePictures` and `VisionReader`.
* **browser**: the video played in a browser, a screenshot of the player taken by a program, read
  by Vision. To design: way 1 above.
* **browser AI**: the video in the built-in browser, looked at by Claude. Fit for tens of
  pictures, not thousands.

**2. Plan: which pictures, and where to jump**
* **guided**: around JudoManager's times (today `plans.guided`, was A).
* **wide**: one every 30 s, then densely where a contest is found (today `plans.wide_fine`, was B).
* **whole**: every picture of the whole video (one every ~5 s with yt-dlp; the code is under the
  tag `archive/full-video-reading`). With the browser: the whole video played at 2×.
* **samples**: first and last contest, then halving where the shift changes (was C).
* **by the AI**: the AI looks and decides where to jump next (browser AI only).

What was called A is yt-dlp + guided; B is yt-dlp + wide; C is browser AI + samples; the whole
reading was yt-dlp + whole. New ones follow, as browser + guided, or browser + whole at 2×.

The code already keeps the source apart from the plan (`read_tournament` is given both). What is
missing: the choices named on the command line, the browser source, browser AI and its plans
(today a procedure in `docs/import.md`), and the whole plan back from the archive.

**The connection** (VPN, home, phone) is not one of the choices: the program needs to know it
only for way 2 above (open through the phone, download at home), where it is an option of the
yt-dlp source: `--open-through` (section 4, "Opening through the phone").
