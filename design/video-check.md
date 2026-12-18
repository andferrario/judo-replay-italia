# Design: checking contest start times against the video

Status: **agreed**, steps 1–4 of the plan done.

## Goal

Every contest link should open the video a few seconds before the contest starts. Today the
moment comes from JudoManager's start time and the stream's start time, fixed by hand where they
are wrong (`corrections/`). That does not scale: broadcast cuts, late or wrong times and restarted
streams each need someone to find them by watching the video.

The check finds these errors by itself, fixes the ones it is sure about, and lists the rest.

Not goals: reading results, draws or clubs from the video (JudoManager stays the source of *who*
fought and *how it ended*; the video only says *when*); running in GitHub Actions (YouTube often
refuses servers, so the check runs on a computer at home, see "Where it runs").

## The flow

```
fetch      JudoManager + YouTube            tournaments/<slug>/tournament.json   (as today)
check      static checks, no video          findings: how far off each stream is
verify     look at the video                corrections/<slug>.auto.json + a report (not committed)
export     data for the site                applies hand corrections, then automatic ones
```

`check` is fast and runs anywhere. `verify` is slow, needs the network and runs at home.
`export` and the site do not change, except that `export` also reads the automatic corrections.

## 1. Static checks (`judoreplay check <slug>`)

Pure functions over the tournament data; no frame is downloaded.

| Check | Finding |
|---|---|
| Stream wall time (end − start) minus video length | the video lacks N seconds somewhere: a broadcast cut |
| A contest placed after the end of its video, or before its start | its time or its video is wrong |
| Contests of one mat overlapping, or one starting before the previous could have ended | JudoManager's times for that mat are unreliable |
| A day and mat with contests but no video, or videos that do not cover all its contests | a stream is missing or restarted |

Needed data change: the stream's wall-clock end, which YouTube gives with its start
(`liveBroadcastDetails.endTimestamp`). It is stored next to `stream_start` on `fetch`.

In the same change, and since every tournament is fetched again for it, `fetch` also keeps each
athlete's JudoManager `idPerson`, for the stats idea. First check that the same person has the
same id in two tournaments; if not, it is left out and identity is solved another way later.

The findings do not change any link: they say *how much* is wrong, not *where*. They tell
`verify` how wide to search, and at the end they check its result (see "Do the numbers add up").

## 2. Looking at the video (`judoreplay verify <slug>`)

### What "start" means

The contest starts, for us, at the first second its clock runs (4:00 becomes 3:59): hajime, the
moment JudoManager records, so where its time is right the two agree within a few seconds. The
scoreboard's names are only how the contest is found: they appear 10–90 s before hajime, as the
athletes walk in, depending on when the operator loads the contest. The link keeps opening
`LEAD_SECONDS` (10) before hajime, which shows the bow.

### Pictures and reading

Measured on A2 day 2 mat 3 and on the Master (see "Test results").

* **Thumbnails**: the preview images YouTube shows over the progress bar, 320x180, one about
  every 10 s (the exact interval is in YouTube's data), nine per sheet. A sheet is ~45 KB and
  takes ~0.35 s, so a whole 5-hour video is ~220 small requests, under half a minute. Their
  moment is exact to a fraction of a second.
* **Frames**: the video's 720p HLS segments, 6 s each. One download (0.1–1 s) gives every second
  in it; ffmpeg decodes them in under 0.2 s. The segment list is fetched once per video. 720p
  reads the clock of Alpe Adria's small scoreboard in every frame, where 360p misses about one
  in five; 1080p reads no more and is three times slower.
* **OCR**: Apple Vision in its accurate mode, ~0.3 s a frame, on the whole frame. The fast mode
  misreads clocks and codes and would save little, since downloads take most of the time.
  Reading the whole frame means no scoreboard area to find or remember: big captions,
  scoreboards that move and other broadcasters need nothing special.

**Thumbnails suggest, frames confirm.** No correction is ever based on a thumbnail: a wrong or
missing thumbnail reading only costs time, never a wrong link. Without thumbnails (YouTube
removing them, say) the check still works, only slower.

### Finding the contests of one video

In JudoManager's order, each contest is:

1. **Suggested** by the thumbnails: the first thumbnail of a run showing its names, nearest its
   expected second and after the previous contest's. Thumbnails showing both names come first.
2. **Searched** around its expected second when the thumbnails did not place it: a frame every
   10 s, outwards up to 10 minutes, between the contests found before and after it.
3. **Confirmed** on a sharp frame. A contest counts as found only here.
4. **Traced back** to where its scoreboard first appears: back 10 s at a time. A name hidden for
   a moment (a banner, a replay) does not stop it: only three probes in a row without it do. The
   exact second, by halving, is needed only when no whole minute is read from there (the clock
   started within those 10 s, or a contest cut in).
5. **Timed** from there forward to the first second its clock runs: a frame every 10 s until it
   runs, then halving. The clock's value before it starts is the contest's length; the time it
   has lost says by when it started at the latest, so the halving starts from there.

What is not trusted, and goes in the report instead of a correction:

* a contest whose scoreboard was found but whose clock never showed a whole minute (first seen
  with the contest under way, or a clock not read);
* a clock of an unusual length for the video: a contest first seen with exactly 3:00 left would
  pass for a 3-minute contest about to start.

### Recognising the names

We do not need to *read* unknown names: we need to *recognise* two names we know. The text read
is compared with the two expected surnames, with tolerance for OCR errors ("SCARS0" is SCARSO).
Small scoreboards often blur one name, so one surname is enough, unless that athlete has
another contest within half an hour: then both are needed, so the two are not mixed up.

## 3. Deciding the corrections

For each found contest: `delta` = where the video shows it − where we expected it.

* **Tolerance, asymmetric.** A link that opens a little *early* is harmless, so a contest found
  up to `EARLY_OK` seconds (15) after where we expected is left alone. A link that opens *late*
  misses the start, so a contest found more than `LATE_OK` seconds (2) before where we expected
  is corrected. To be tuned on whole tournaments: on the videos checked, hajime is found within
  ±3 s of a steady offset (A2: about −5 s), so `LATE_OK` may grow.
* **Runs become one shift.** Consecutive contests of a video with the same `delta` (within a few
  seconds) are a broadcast cut: one `{"day", "mat", "from", "shift"}` entry from the first of them.
  The shift is what most of them are off (their median), not the furthest: on Alpe Adria mat 4
  one contest at −57 s among many at −44 s would otherwise open all the others 13 s early. A
  contest of the run further off than the shift allows gets its own start.
* **Isolated ones become one start.** A contest whose `delta` differs from its neighbours gets
  its own `{"white", "blue", "start"}` entry.
* **A start lost to a cut opens where the contest appears.** When the broadcast is cut into a
  contest (the video jumps from another contest's clock to this one's, already running), its
  hajime is not in the video: it gets a start at the second it appears, rather than being left
  to check by hand (A1 mat 5: PREJALMINI vs TOMBOLINI appears at 3:38 on the clock).

### Do the numbers add up

For each stream, the shifts found should add up to the seconds the static check says the video
lacks. When they do, the result is consistent. When they do not, the stream goes in the report as
an anomaly, with the difference.

## 4. What it writes

* `corrections/<slug>.auto.json`: the automatic corrections, in the same format as the hand ones.
  Each run replaces the entries of the videos it checked and keeps the others'. A hand correction
  wins: an automatic start is dropped for a contest the hand file gives a start, automatic shifts
  for a mat the hand file shifts. Shifts apply before starts, so a start (a moment of the video)
  is never shifted again. Each entry carries its evidence, as hand ones carry a `why`: the names
  read, the second found. This file is data the site is built from, so it is committed, and its
  diff in the commit shows what a run changed.
* A report of the run, `.verify/<slug>.md` (ignored by git, like a build log: what must last is in
  the corrections and their evidence). Markdown. It contains:
  * a summary per video: contests, timed, confirmed, shifts, starts, to check;
  * **every correction**, with its evidence (what was read, the moment, its link);
  * **what to check by hand**, each with a link to the moment in the video: contests whose clock
    was not read, contests not found, anomalies, unread pictures, videos that failed;
  * every contest: where JudoManager puts it, where its clock starts, by how much it is off.

`verify` only writes files: committing and publishing stay as today (publishing only after the
user says so). To revisit if it ever runs on its own.

Mats marked `"times": "wrong"` (JudoManager's times overlap) have no links today. Contests of
those mats that `verify` finds get their links; the ones it does not find stay without and are
listed in the report.

## 5. Code structure

Inside `judo_replay_italia`. The logic is pure and tested without network; YouTube and OCR sit
behind small interfaces, so either can be replaced without touching the rest.

```
checks.py                   static checks: tournament → findings                      (pure)
verify/
  ports.py                  Reading, TextLine; interfaces Viewer and TextReader
  names.py                  recognising a known surname despite OCR errors           (pure)
  clock.py                  reading the contest clock: its length, whether it runs   (pure)
  search.py                 finding where each contest of a video starts             (pure logic)
  decide.py                 sightings → corrections in the hand ones' format          (pure)
  run.py                    one video of a tournament: targets, search, decision
  youtube.py                Viewer for YouTube: yt-dlp, storyboards, HLS segments, ffmpeg
  remembered.py             Viewer that saves every reading, so a stopped run resumes
  vision.py                 TextReader with Apple Vision through pyobjc (macOS)
  isolated.py               TextReader run in its own process: a crash costs one picture
  report.py                 the Markdown report of a run
```

* **Tests**: `search.py` and `decide.py` run against a fake video (a timeline of scoreboards and
  clocks, with blurred thumbnails), so every case (cut, late time, missing contest, unreadable
  thumbnails, same athlete twice, flickering clock, unusual length) is a fast test.
* **Dependencies**: the video ones (ffmpeg, image handling, pyobjc) are an optional extra
  (`uv sync --extra video`), so GitHub Actions keeps installing only what `export` needs.
* **Network manners**: at most 4 downloads at a time (more is not faster), with retries and
  pauses when YouTube slows down.
* **Working folder**: thumbnails, segments and readings go in a folder of the project that git
  ignores, so a run stopped halfway resumes without downloading or reading again. When a video
  is done its downloads (hundreds of MB) are deleted and its readings (a few hundred KB) stay:
  a changed rule is tried again in seconds, without the video. Deleting a video's folder makes
  the next run read it again, as needed after changing how frames are taken or read. The report goes in another ignored folder and stays until
  the next run.
* **Robustness**, for runs of hours over whole tournaments:
  1. Apple Vision aborts the process on some ordinary frames (a memory error in its text
     detector, always the same frames; the first seen was Alpe Adria mat 4 at 5:59:26). So it
     runs in a worker process: a crash costs that picture, not the run.
  2. The picture is read once more 2 pixels smaller, which avoids the fault; only if that fails
     too it stays unread, like a frame where the text is not seen. The run says how many, and an
     unread picture is not saved, so the next run tries it again. A worker that cannot even start
     stops the run at once.
  3. Every reading is saved as it is made, so a stopped run (crash, network, the Mac asleep)
     resumes where it stopped; a video that fails is reported and the next one is checked.

### Where it runs

On the Mac. Later, if publishing should start it, a GitHub "self-hosted runner" on the same Mac
would run it from GitHub with the Mac's connection and Apple Vision. A Linux server would need
another OCR behind `ocr.py` (RapidOCR is the candidate).

## 6. Test results (2026-12-17)

A throwaway script, on this Mac (Intel i9, macOS 26, no Xcode).

* **Apple Vision** installs from PyPI (`pyobjc-framework-Vision`) and runs without Xcode. Accurate
  mode: 0.27 s at 360p, 0.55 s at 1080p. It read every name, club, clock, category and round on
  three scoreboards: A2's big caption, A2's small board during a final, the Master's board.
* **Frames**: YouTube's direct https formats answer 403; HLS works. ffmpeg seeking into HLS gives
  the exact second (360p and 1080p frames match). Time per frame: ~2 s at 360p, ~5 s at 1080p,
  of which the segment download is 0.7–1 s, mostly waiting for the server. Four parallel
  downloads bring it to ~0.1 s a segment. judo-matchmat's partial-segment trick is not needed.
* **Thumbnails**: aligned with the video to 0.2 s at the start, middle and end of A2's video.
  OCR reads A2's big caption ("M. PADALNO", "SCARSO") and pause screens; not the small boards;
  on the Master, not the names but the clock ("3:00", "2:55", "IPPON").

## 7. Plan

1. ~~**Fetch again** every tournament with the stream end time and the athletes' `idPerson`.~~ Done.
2. ~~**Test** Apple Vision and frame access on A2, day 2, mat 3.~~ Done, see above.
3. ~~**Static checks**: `judoreplay check`, tests.~~ Done: `checks.py`. Thresholds from the data:
   whole-broadcast noise up to ±17 s, so cuts from 20 s; real start gaps never under 27 s except on
   the wrong-times mat (median 24 s), so 30 s.
4. ~~**Verify on one video**, against the hand corrections.~~ Done, `judoreplay verify`. Found by
   itself:

   | Video | Hand correction | Found | Contests timed | Time |
   |---|---|---|---|---|
   | A2 day 2 mat 1 | −26 s from 4:18:00 | −22 s from 5:03:17 (no contest between) | 39 / 39 | 9 min |
   | A1 mat 5 | −142 s from 0:21:40 | −139 s from 0:27:19 (one contest before not timed) | 41 / 42 | 7 min |
   | Alpe Adria mat 4, 360p | −40 s from the start | −44 s from the start | 34 / 80 | 24 min |
   | Alpe Adria mat 4, 720p | −40 s from the start | −43 s from the start, 3 contests apart | 79 / 80 | 53 min |

   Timed contests cluster tightly: A2's hajime is 7 s before JudoManager's time for 27 of its
   39 contests, A1's 133–139 s, Alpe Adria's 41–44 s (75 of 80 at −43 or −44). At 360p Alpe
   Adria's small scoreboard was hard to read and 46 contests were found but not timed; at 720p
   one is left. Three of its contests are further off (−50, −57, −115 s) and get their own start.
5. **Corrections and report**: `verify` writes `corrections/<slug>.auto.json` and the report;
   `export` applies the automatic corrections with the hand ones. Next: whole tournaments, and
   tune the thresholds.
6. **The three held-back tournaments** (Cadetti A2, Juniores A1, Coppa Italia).

Once a video is checked, its hand corrections of *when* are deleted (see "Settled").

## Settled in discussion

* **Automatic corrections are the rule, hand ones the exception.** Every checked video gets its
  automatic corrections; hand corrections only override them for single contests that need it.
  Once a video is checked, the hand corrections of *when* (shifts, starts) on it are deleted. Hand
  entries the video cannot give stay: tidied titles, missing winners, extra videos (a mat's
  restarted stream, finals uploaded apart), contests moved to another video.
* **Every contest is timed from the video, none left out.** JudoManager's times and the
  thumbnails only say where to look, never what a start is. Speed-ups are allowed only if they
  find the same contest with fewer frames (starting from the offset just measured, clocks read
  on thumbnails); sampling some contests and trusting JudoManager for the rest is ruled out.
  A run may take hours: it must not stop, and must resume where it stopped.
* Thresholds start from the values above and are tuned on the first real results.
* Found contests on `"times": "wrong"` mats get their links.
* `verify` writes files; committing and publishing stay manual. The run report is not committed.
* `LEAD_SECONDS` stays 10 for now.
* 720p frames only, Vision's accurate mode only.
* Thumbnails speed up the search but never decide a correction alone.
* Downloads live in an ignored working folder and are deleted after each video; readings stay.
* Clean architecture: logic free of YouTube, ffmpeg and Vision, which sit behind `video.py` and
  `ocr.py`; no abstraction without a second implementation or a test that needs it.
