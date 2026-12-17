# Design: checking contest start times against the video

Status: **proposal**, to be discussed before any code is written.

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

The contest starts, for us, at the first second the scoreboard shows its two athletes. The link
keeps opening `LEAD_SECONDS` (10) before that, which also covers broadcasts where the athletes
bow before the scoreboard appears. It stays one constant, to be revisited once whole tournaments
have been checked.

### Two kinds of frames

* **Light** (low resolution, ~40 KB): only to tell whether the scoreboard is there and whether it
  is the same as in another frame (a fingerprint of the names area, ignoring clock and scores).
* **Sharp** (the best resolution offered, usually 1080p): read with OCR, to find the names.
  One or two per contest.

### Finding one contest

The expected moment is JudoManager's time with the hand corrections applied.

1. Read a sharp frame a little after the expected moment (about 20 s, when the contest is surely
   on). If it shows the two athletes, take the fingerprint of that scoreboard.
2. Go back with light frames and halve the interval until the second where the scoreboard
   changes to this one: about 7 frames for a 2-minute window.
3. If step 1 does not find the athletes, take light frames every ~10 s across a window, group
   them by fingerprint, and read one sharp frame per group until the athletes appear. If they do
   not, widen the window and try again.

### Windows come from the neighbours

On one mat contests follow each other in JudoManager's order. Once a contest is found, the next
one must start after it, and before the following found one. So the search goes contest by
contest along each video, and every found contest narrows the window of the next. The first
window of a video is sized by its static findings (for example at least the length of its cut).

When widening the window between two found contests still finds nothing, the whole stretch
between them is scanned, and only that stretch. If the contest is still not there, it keeps
JudoManager's time and goes in the report as an anomaly.

### Recognising the names

We do not need to *read* unknown names: we need to *recognise* two names we know. The text read
from the frame is compared with the two expected surnames, with tolerance for OCR errors
("SCARS0" is SCARSO). One surname clearly recognised is enough when the other is hidden (an
"Ippon" banner, a graphic); a later frame is tried when neither is.

### Where the scoreboard is

Not written anywhere by hand. On the first frame of a video, OCR reads the whole frame and the
scoreboard is where the expected names are. That area is remembered as a hint for the next
frames, so OCR reads a small crop (faster, fewer sponsor texts in the way). When the names are not
in the hint, the whole frame is read again and the hint moves: this covers scoreboards that move,
big name captions before the scoreboard, and every broadcaster without configuring any.

## 3. Deciding the corrections

For each found contest: `delta` = where the video shows it − where we expected it.

* **Tolerance, asymmetric.** A link that opens a little *early* is harmless, so a contest found
  up to `EARLY_OK` seconds (around 15) after where we expected is left alone. A link that opens
  *late* misses the start, so a contest found more than `LATE_OK` seconds (around 2) before where
  we expected is corrected. Both numbers are to be tuned on real results.
* **Runs become one shift.** Consecutive contests of a video with the same `delta` (within a few
  seconds) are a broadcast cut: one `{"day", "mat", "from", "shift"}` entry from the first of them.
* **Isolated ones become one start.** A contest whose `delta` differs from its neighbours gets
  its own `{"white", "blue", "start"}` entry.

### Do the numbers add up

For each stream, the shifts found should add up to the seconds the static check says the video
lacks. When they do, the result is consistent. When they do not, the stream goes in the report as
an anomaly, with the difference.

## 4. What it writes

* `corrections/<slug>.auto.json`: the automatic corrections, in the same format as the hand ones,
  rewritten on every `verify`. A hand correction for the same contest or mat wins over an
  automatic one. Each entry carries its evidence, as hand ones carry a `why`: the names read, the
  second found, the frame's moment. This file is data the site is built from, so it is committed,
  and its diff in the commit shows what a run changed.
* A report of the run, in a folder git ignores (like a build log, which projects keep out of the
  repository: what must last is in the corrections and their evidence). Markdown, readable on a
  phone. It contains:
  * a summary: contests checked, confirmed, corrected, anomalies;
  * **every correction**, with its evidence (the names read, the second found, the link);
  * confirmed contests as a count only;
  * **anomalies** to check by hand, each with a link to the moment in the video.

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
  model.py                  Finding, Observation, Correction, Anomaly                 (data)
  frames.py                 interface: frame(video, second, light|sharp) → image
  frames_youtube.py         its implementation: yt-dlp for the stream address, ffmpeg for one frame
  ocr.py                    interface: read(image) → text boxes with positions
  ocr_vision.py             its implementation: Apple Vision through pyobjc (macOS)
  scoreboard.py             fingerprint, same/different, name recognition, board area (pure)
  search.py                 finding contests along a video, given frames and OCR      (pure logic)
  decide.py                 observations + findings → corrections + anomalies         (pure)
  report.py                 the Markdown report
```

* **Tests**: `search.py` and `decide.py` run against a fake video (a timeline of which scoreboard
  is on screen at each second), so every case (cut, late time, missing contest, moving board) is
  a fast test. A few real frames, cropped, test the OCR and fingerprint code.
* **Dependencies**: the video ones (ffmpeg, image handling, pyobjc) are an optional extra
  (`uv sync --extra video`), so GitHub Actions keeps installing only what `export` needs.
* **Network manners**: frames and readings are cached on disk, so a second run or a run stopped
  halfway does not download again; requests are few at a time, with retries and pauses when
  YouTube slows down.

### Where it runs

On the Mac. Later, if publishing should start it, a GitHub "self-hosted runner" on the same Mac
would run it from GitHub with the Mac's connection and Apple Vision. A Linux server would need
another OCR behind `ocr.py` (RapidOCR is the candidate).

## 6. Choices to settle with a test first

* **Apple Vision on this Mac** (Intel, no Xcode): does it run from Python, how fast, how
  accurately on our scoreboards.
* **One frame at a given second**: ffmpeg seeking straight into the stream address versus
  judo-matchmat's trick of downloading the start of an HLS segment. The first gives the exact
  second and is standard; the second is proven fast. Measure both.

Both are a throwaway script, not part of the code.

## 7. Plan

1. **Fetch again** every tournament with the stream end time and the athletes' `idPerson`.
2. **Test** the two choices above on A2, day 2, mat 3 (judo-matchmat already found its 40
   contests there).
3. **Static checks**: `judoreplay check`, tests.
4. **Verify on one video**, against answers we already know from the hand corrections:
   A2 day 2 mat 1 (−26 s from 4:18:00), Alpe Adria mat 4 (−40 s from the start),
   A1 mat 5 (−142 s from 0:21:40). It must find them by itself.
5. **Corrections and report**, then whole tournaments; tune the thresholds.
6. **The three held-back tournaments** (Cadetti A2, Juniores A1, Coppa Italia).

When the automatic corrections reproduce the hand ones, the hand ones can be deleted.

## Settled in discussion

* Thresholds start from the values above and are tuned on the first real results.
* Found contests on `"times": "wrong"` mats get their links.
* `verify` writes files; committing and publishing stay manual. The run report is not committed.
* `LEAD_SECONDS` stays 10 for now.
