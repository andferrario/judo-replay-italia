# Adding a tournament

How a tournament goes from JudoManager to the site. Why it is done this way:
[design/timing-methods.md](../design/timing-methods.md). Every step is the same each time: what is not
written here is discussed and added here first.

## 1. Fetch and check

```bash
.tools/uv run judoreplay fetch <JudoManager link>
.tools/uv run judoreplay check <slug>
```

`check` opens no video. Per day and mat it says:

* **gap**: the video lacks so many seconds of its broadcast; every contest after the gap is that much
  earlier in the video than JudoManager says;
* **unreliable times**: many contests start less than 30 s after the one before, which never
  happens: JudoManager's times cannot guide anything on that mat;
* **outside the video**: contests whose time falls before or after their video (often the finals,
  uploaded apart: add the finals video to the corrections, `{"day": 1, "video": "<id>"}`);
* **no video**, **no stream start**.

Its last line is the plan it suggests for each mat.

## 2. Choose a method, per tournament or per mat

The user chooses; Claude proposes from `check`.

| Method | When | What it gives |
|---|---|---|
| **A, guided** | the usual one | every contest timed on the video |
| **B, wide** | mats with unreliable times | every contest timed on the video, reading more |
| **C, browser** | YouTube refuses the reading, or the user prefers it | links from JudoManager, corrected where samples show they are off |

## 3a. A and B: reading the video

On a Mac, with the video extra (`uv sync --extra video`):

```bash
.tools/uv run judoreplay read <slug> --plan guided                 # every mat
.tools/uv run judoreplay read <slug> --plan wide --mat 1:5         # one mat, wide
.tools/uv run judoreplay match <slug>                              # writes tournaments/<slug>/starts.json
```

* One tournament at a time. `--per-hour` (default 3 hours of video per hour) is the pace for all
  mats together; do not raise it without agreeing first.
* Claude runs `read` in the background and tells the user (a notification, then a line here) when
  it ends: which mats are done, which are paused, and the command to resume.
* YouTube refusing ("not a bot", "too many requests"), even while opening the videos, is a
  **pause**: reading stops at once, keeps what was read, and `read` ends with "paused" (exit code
  2). Claude does not resume on its own. When the user says so (hours later), run the same command
  again: finished mats are not opened, and nothing already read is downloaded again. Or finish with C.
* An account kept for this can be used: its cookies, exported once with
  `yt-dlp --cookies-from-browser "chrome:<profile>" --cookies ~/.config/judoreplay/youtube-cookies.txt --skip-download <url>`,
  are used whenever that file exists. Close that browser profile afterwards and never sign out of
  it: either makes YouTube renew the cookies, and the saved ones stop working.

## 3b. C: checks in the browser

Claude does this in the built-in browser, where the user has signed in to YouTube. Claude only
watches videos; it never signs in, out, or changes anything on the account.

A link opens 10 s before hajime. A link is **right** when the video opens with the contest's
scoreboard on screen and its clock still at full length, and hajime comes within about 20 s.
Otherwise the **shift** is (where hajime really is − 10 s) − the link's second.

For each video, after reading what `check` says about it:

1. Open the first and the last contest's link; read names and clock. Note each shift.
2. If both are right (or have the same shift) and `check` reports no gap: the video is done; a
   shift common to the whole video is one correction from its start.
3. If the shift differs between two checked contests, a gap is between them: check the contest
   halfway, and keep halving the stretch where the shift changes, until two neighbouring contests
   tell where. Write `{"day": D, "mat": M, "from": "<h:mm:ss of the first contest after it>",
   "shift": -<seconds>, "why": "<what was seen, where>"}`.
4. Stop when the shifts found add up to the seconds `check` says are missing. Whatever the sum,
   check the first contest after each long pause in JudoManager's times (lunch, before the finals):
   broadcasts restart there.
5. Check one contest on each side of every shift written.

On a mat with unreliable times no shift can help: leave it without links
(`{"day": D, "mat": M, "times": "wrong"}`) unless the user asks for its contests by hand.

## 4. Review

```bash
.tools/uv run judoreplay review        # http://localhost:8765/: every tournament
```

The new tournaments come first. Each mat shows `check`'s findings at the top, then every contest
with its link and where it comes from (JudoManager, JudoManager shifted, from the video, by hand).
✅ right, ❌ no link, ⏱ link here: each decision goes to `corrections/<slug>.json`.

## 5. Publish

Only on the user's word: commit `tournaments/<slug>/` (with `starts.json` when read) and
`corrections/<slug>.json`, push to `main`, and check the "Publish the site" run through the GitHub
API. No person's name in commit messages.
