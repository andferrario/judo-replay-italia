# Adding a tournament

How a tournament goes from JudoManager to the site. How the reading works, and why it is done this way:
[video-timing.md](video-timing.md). Every step is the same each time: what is not written here is
discussed and added here first.

## 1. Fetch and check

```bash
.tools/uv run judoreplay fetch <JudoManager link>
.tools/uv run judoreplay check <slug>
```

JudoManager is the only source today; everything that depends on it is in `judomanager.py`. Its data come
from the address its public portal uses, which is not documented and may change without notice. A contest
gets a link only if the organiser linked the videos there (the competition's "Watch" tab) or they are
added by hand, below. Running `fetch` again updates the contests and keeps the stream times already
known; `--refresh-videos` asks YouTube again.

A tournament fetched for the first time is **hidden** from the site (`{"hidden": true}` in its
corrections) until the user shows it.

`check` opens no video. Per day and mat it says:

* **gap**: the video lacks so many seconds of its broadcast; every contest after the gap is that much
  earlier in the video than JudoManager says;
* **unreliable times**: JudoManager's times cannot guide anything on that mat;
* **outside the video**: contests whose time falls before or after their video (often the finals,
  uploaded apart: add their video to the corrections, `{"day": 1, "video": "<id>"}`);
* **no video**, **no stream start**.

A mat's video that JudoManager does not know (the broadcast restarted in a new one) goes in the
corrections before reading, `{"day": 1, "mat": 1, "video": "<id>"}`, then `fetch` again.

The last line is the plan it suggests for each mat.

## 2. Choose the method

The user chooses, for the tournament or for each mat; Claude proposes from `check`.

| Method | When | What it gives |
|---|---|---|
| **`guided`** | the usual one | every contest timed on the video |
| **`wide`** | mats with unreliable times | every contest timed on the video, whatever JudoManager's times say |
| **checks in the browser** | YouTube refuses the reading, or the user prefers it | JudoManager's times, corrected where samples show they are off |

## 3a. Reading the video

On a Mac, with the video extra (`uv sync --extra video`):

```bash
.tools/uv run judoreplay read <slug> --plan guided                 # every mat
.tools/uv run judoreplay read <slug> --plan wide --mat 1:5         # one mat, wide
.tools/uv run judoreplay match <slug>                              # writes tournaments/<slug>/starts.json
```

* One tournament at a time. `--per-hour` (3 hours of video per hour by default) is the pace of all mats
  together; it is not raised without agreeing first.
* Mats to read `wide` are read first, with `--mat`: then the command for every mat skips them.
* Claude runs `read` in the background and tells the user when it ends: which mats are done, which are
  paused, and the command to resume.

**When YouTube refuses** ("not a bot", "too many requests"), reading pauses by itself and keeps what it
read. Claude does not resume on its own: when the user says so, the same command goes on from there. If
it is refused again while opening the videos, open them through the phone:

1. The user connects the phone by USB, turns on Personal Hotspot, and turns the VPN off. The first time,
   in System Settings → Network → iPhone USB, "Disable unless needed" must be unticked.
2. Find the phone's interface, "iPhone USB" in `networksetup -listallhardwareports` (for example `en7`).
3. Run the same command with `--open-through <interface>`. The phone stays connected until the reading
   ends.

## 3b. Checks in the browser

Claude does this in the built-in browser, where the user has signed in to YouTube. Claude only watches
videos; it never signs in, out, or changes anything on the account.

A link opens 10 s before hajime. A link is **right** when the video opens with the contest's scoreboard on
screen and its clock still at full length, and hajime comes within about 20 s. Otherwise the **shift** is
(where hajime really is − 10 s) − the link's second.

For each video, after reading what `check` says about it:

1. Open the first and the last contest's link; read names and clock. Note each shift.
2. If both are right (or have the same shift) and `check` reports no gap, the video is done; a shift common
   to the whole video is one correction from its start.
3. If the shift differs between two checked contests, a gap is between them: check the contest halfway, and
   keep halving the stretch where the shift changes, until two neighbouring contests tell where. Write
   `{"day": D, "mat": M, "from": "<h:mm:ss of the first contest after it>", "shift": -<seconds>,
   "why": "<what was seen, where>"}`.
4. Stop when the shifts found add up to the seconds `check` says are missing. Whatever the sum, check the
   first contest after each long pause in JudoManager's times (lunch, before the finals): broadcasts
   restart there.
5. Check one contest on each side of every shift written.

On a mat with unreliable times no shift can help: leave it without links
(`{"day": D, "mat": M, "times": "wrong"}`) unless the user asks for its contests by hand.

Links Claude found by looking at the video are recorded once: `{"method": "AI_CHECK"}`.

## 4. Review

```bash
.tools/uv run judoreplay review        # http://localhost:8765/: every tournament
```

1. Decide the open cases of each mat, and check some of the other contests: ✅ right, ❌ not found (no
   link), ⏱ link here.
2. Write a note 📝 where the reading got something wrong. Claude reads them with `judoreplay notes <slug>`.
3. Press "Gara controllata" when done.
4. Turn the switch from "hidden" to "sul sito" when the site should show it.

Every click is saved at once in `corrections/<slug>.json`. An untidy title is corrected there by hand:
`{"title": "..."}`.

## 5. Publish

On the user's word: commit `tournaments/<slug>/` (with `starts.json` when read) and
`corrections/<slug>.json`, and push to `main`. A hidden tournament is pushed too, and stays off the site.
Then check the "Publish the site" run through the GitHub API. No person's name in commit messages.
