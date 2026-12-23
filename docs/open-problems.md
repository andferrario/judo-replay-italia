# Open problems and ideas

What does not work yet, and what may come later. How things work today is in
[video-timing.md](video-timing.md).

## Known problems of `match`

Collected from the user's notes on the Master Piemonte and Alpe Adria U18 (2026-12-23). Not to be fixed
one by one: how a contest is told apart on the video is to be redesigned as a whole, with these cases
as its tests, then rebuilt.

1. **The same pair fights more than once on a mat** (pools of few athletes; Piemonte mat 1, three pairs
   with 2–3 contests each). The board shows names, not the round: every frame counts for all the pair's
   contests at once, runs are cut into single frames, the first contest is "seen several times" and the
   next ones "clock never started" or "hajime not seen". Every later contest had to be set by hand.
2. **One contest seen as two or more passages**: the board leaves and comes back while the clock goes on
   (Piemonte mat 2 at 3:14:40, the clock is at 0:29); golden score (U18 mats 5 and 6, once almost 9
   minutes); a penalty annulled and the contest resumed (U18 mat 2); part of a contest fought again
   (Piemonte mat 2, bronze). The link is right, but the contest is flagged for nothing.
3. **A passage given to the wrong contest when one athlete is in both** (U18 mat 4 at 1:10:20, a
   repechage of the same athlete; U18 mat 2, the next contest of the same athlete marked "clock not
   read" though it is fine).
4. **The clock is read as still when it runs** (Piemonte mat 1, U18 mat 1 at 1:46:53).
5. **The board stays on screen after the contest** (U18 mat 6, ends at 41:58), or **is shown long before
   it** (U18 mat 4, the board up and then a 10-minute pause): the passage is longer than the contest.
6. **No board on the broadcast** for a while (U18 mat 4 around 4:17–4:23): nothing to read. Only a hand
   link can fix it.
7. **A frozen video** (Piemonte mat 2: the picture is still for the first 59 minutes while the board
   runs). Links there lead to nothing worth watching, and reading cannot know it. It needs a new
   correction of the mat, "frozen from 0:00 to 59:00", with no links inside. Until then the mat says it
   in grey (`"info"`), the doubtful contests in that stretch are marked "not found", and the others keep
   their link. When the correction exists those marks go: "not found" then means only that.

Problems 1–3 have the same root: a passage is a run of frames with both names, cut by time gaps and by
other names. The round, the clock's continuity and who else is on screen are not used to tell contests
apart.

Hard cases already handled, which a redesign must keep working:

* a clock of another mat on a screen in the background (A1 mat 2);
* surnames read inside other words;
* a different board in the morning and in the afternoon, and finals uploaded apart (A1);
* a broadcast that comes back mid-contest (A1 mat 5);
* a small scoreboard (Alpe Adria);
* a stream restarted in a new video (Coppa Italia day 1 mat 1);
* a "made for kids" video, at 480p (Master Piemonte).

## Reading

* **Reading in a browser**, if YouTube refuses the phone too: a program plays the recordings of all mats
  at once, always after the tournament, and takes a picture of the scoreboard where needed. No yt-dlp, so
  no opening to refuse. The whole video at 2× would be `SCAN_FULL_1`, one picture a second. To decide:
  which browser, and how the pictures are taken.
* **Everything through the phone**, downloads included: about 2 GB of mobile data per hour of reading.
* **Use the names already read to jump**: pictures read while looking for one contest often show others,
  and could tell `guided` where to look next.
* **Pace**: 3 hours of video per hour is a cautious start, to be revised with experience.
* **Naming the source on the command line**: today only the plan is chosen (`--plan`).

## Tournaments

* Still on JudoManager's times, at least in part: Assoluti A2, Cadetti A1, Cadetti A2 (hidden), Juniores
  A1, Coppa Italia.
* Finding new JudoManager competitions with video automatically.

## Site

* Changing the site's look. The data still carry some presentation ([contract.md](contract.md)).
