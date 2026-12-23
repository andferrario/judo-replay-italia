# Adding a tournament

The steps that take a tournament from its online results to the site. How the reading works and why is in
[video-timing.md](video-timing.md).

In short, where `<slug>` is the name of the tournament's folder, for example
`campionato_italiano_assoluto_a1_2026`:

```bash
.tools/uv run judoreplay fetch <JudoManager link>      # 1. import the results and the videos' addresses
.tools/uv run judoreplay check <slug>                  # 2. choose the method
.tools/uv run judoreplay read <slug> --plan guided     # 3. read the videos: hours
.tools/uv run judoreplay match <slug>                  #    find where each contest starts: seconds
.tools/uv run judoreplay review                        # 4. check the links
```

Then a commit and a push publish it (step 5). Any step can be run again: nothing decided by hand is lost.

Everything about a tournament is in its folder, `tournaments/<slug>/`:

| File | What it holds | Written by |
|---|---|---|
| `tournament.json` | athletes, contests, results, videos, JudoManager's times | `fetch` |
| `starts.json` | where each contest starts, as read on the video | `match` |
| `corrections.json` | what is corrected by hand; it wins over the other two | the review page, or by hand |
| `review.json` | the state of the review: links found right, cases dealt with, checked, hidden from the site | `fetch`, the review page |

## 1. Import

```bash
.tools/uv run judoreplay fetch <JudoManager link>
```

The tournament starts **hidden**: it is not on the site until you show it (step 4).

JudoManager gives a video for each day and mat, if the organiser linked them (the competition's "Watch"
tab). Add the missing ones to `corrections.json` before reading:

* **a mat's second video**, when the broadcast stopped and restarted: `{"day": 1, "mat": 1, "video": "<id>"}`,
  then run `fetch` again;
* **a video of the whole day**, such as the finals uploaded apart: `{"day": 1, "video": "<id>"}`.

Running `fetch` again updates the contests and keeps what is known of the videos; `--refresh-videos` asks
YouTube again. JudoManager is the only source today, and all that depends on it is in
[`judomanager/`](../src/judo_replay_italia/judomanager/): its data address is not documented and may change
without notice. Another site would be another package that gives the same tournament, as
[`source.py`](../src/judo_replay_italia/source.py) asks.

## 2. Choose the method

```bash
.tools/uv run judoreplay check <slug>
```

`check` opens no video. For each mat it says what may go wrong, and suggests a method:

| It says | It means |
|---|---|
| **gap** | the video lacks some seconds of its broadcast: every contest after that point is earlier than JudoManager says |
| **unreliable times** | contests that start too close to each other: JudoManager's times on that mat are no guide |
| **outside the video** | contests whose time falls before or after their video, often finals uploaded apart |
| **no video**, **no stream start** | a mat without a video, or a video whose start time YouTube does not say |

Every method ends the same way: a link for each contest. What changes is **how the start of each contest
is looked for**, and so how much video is downloaded: the more, the longer it takes and the sooner YouTube
refuses.

| Method | How it looks for the start | When to use it | Video read | Label |
|---|---|---|---|---|
| **`--plan guided`** | It starts from the point of the video [calculated from JudoManager's time](video-timing.md#from-a-time-of-day-to-a-point-of-the-video): it goes there, looks for the scoreboard with the two names, and reads on until the clock starts. Not there? It looks further and further around. | The usual choice: JudoManager's times are about right | 30–60% | `SCAN_GUIDED_JM` |
| **`--plan wide`** | It ignores JudoManager's times: it looks at one picture every 30 seconds of the whole video to see which contest is on, then reads closely around each one found. | `check` says "unreliable times" | 40–50% | `SCAN_WIDE_30` |
| **checks in the browser** | It reads nothing: it keeps JudoManager's times, Claude looks at a few contests on the video, and moves the links where they are off. Only those few are checked. | YouTube refuses the reading, or a quick result is enough | almost none | `JUDOMANAGER` |

For example, for a contest calculated at 1:20:00 of the video, `guided` starts reading at about 1:19:35.
`wide` finds it because the picture at 1:21:30 shows its two names.

The label `SCAN_FULL_5` on the first tournaments is a method no longer used: the whole video, one picture
every 5 seconds or so. It downloaded everything, YouTube started refusing, and `guided` and `wide` found
the same starts in all but a few cases ([video-timing.md](video-timing.md#measured)).

The user decides the method, for the whole tournament or for a single mat.

## 3. Read the videos

It needs a Mac, and the video extra installed once (`uv sync --extra video`).

```bash
.tools/uv run judoreplay read <slug> --plan guided       # every mat
.tools/uv run judoreplay match <slug>
```

If `check` suggests `wide` for some mats, read those first, one `--mat DAY:MAT` each. The command for every
mat then skips them:

```bash
.tools/uv run judoreplay read <slug> --plan wide --mat 1:5
```

* **It takes hours**: at most 3 hours of video per hour, all mats together, so that YouTube does not refuse
  (`--per-hour`; not raised without agreeing first). One tournament at a time.
* **It can be stopped.** The same command goes on from where it was: nothing read is downloaded again.
* **It ends with** the mats done and, if YouTube refused, "Paused" and the command to resume.

Claude usually runs it in the background and tells the user when it ends. After a pause, Claude resumes only
when the user says so.

### When YouTube refuses

YouTube sometimes answers "Sign in to confirm you're not a bot" or "too many requests". Reading pauses by
itself and keeps everything. In order:

1. wait some hours and run the same command again;
2. if it is refused again at once, open the videos through the phone (below);
3. if that fails too, use the [checks in the browser](#checks-in-the-browser).

### Opening the videos through the phone

YouTube refuses to *open* videos from a connection it distrusts. So the videos are opened with the phone's
mobile connection (a few KB), which YouTube accepts, and downloaded over the home Wi-Fi. It can also be
used from the start.

1. On the iPhone, turn on Personal Hotspot and connect it to the Mac by USB. Keep the Mac on the home Wi-Fi
   and turn the VPN off.
2. The first time only: System Settings → Network → iPhone USB, untick "Disable unless needed". Otherwise
   macOS turns the phone's connection off while the Wi-Fi is on.
3. Find the name of the phone's connection: the "Device" under "iPhone USB", for example `en7`.

   ```bash
   networksetup -listallhardwareports
   ```

4. Run the reading with `--open-through` and that name. On a paused reading, it goes on from where it
   stopped.

   ```bash
   .tools/uv run judoreplay read <slug> --plan guided --open-through en7
   ```

It prints "Opening the videos through en7". Leave the phone connected until the reading ends: the videos
are opened again about every 6 hours.

Or ask Claude: connect the phone (steps 1 and 2) and say to read the tournament through the phone.

## 4. Review

```bash
.tools/uv run judoreplay review        # http://localhost:8765/
```

1. Open the tournament and decide the cases under "Da controllare", mat by mat: ✅ the link is right, ❌ not
   found (the contest gets no link), ⏱ the link should open where the player is now.
2. Check a few of the other contests too.
3. Where the reading got something wrong, write a note 📝. Notes stay on this computer; Claude reads them
   with `judoreplay notes <slug>`.
4. Press "Gara controllata".
5. Turn the switch from "hidden" to "sul sito".

Every click is saved at once in the tournament's folder: what changes a link in `corrections.json`, the rest in
`review.json`. A title to tidy is corrected by hand in `corrections.json`: `{"title": "..."}`.

## 5. Publish

Commit the tournament's folder and push to `main`: the site is online in a couple of minutes. A hidden
tournament is committed too, and stays off the site.

When Claude does it, only on the user's word, with no person's name in the commit message, and checking
afterwards that "Publish the site" succeeded on GitHub.

## Checks in the browser

The method that reads nothing: JudoManager's times are kept, and moved where they are off.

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

Links Claude found by looking at the video are recorded once, in `review.json`: `"methods": ["AI_CHECK"]`.
