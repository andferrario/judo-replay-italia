"""How the reading plans do against a whole reading, on readings already saved: no download.

    .tools/uv run python scripts/bench_plans.py <slug>... [--plan guided|wide_fine] [--show N]

For each tournament whose whole readings are in .verify/<slug>/ (the first three, read before the
plans): match on every picture (the reference), then let the plan choose pictures among the saved
ones, match on those only, and compare the starts.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from judo_replay_italia import corrections
from judo_replay_italia.tournament import Tournament
from judo_replay_italia.timing import plans
from judo_replay_italia.timing.match import match_tournament
from judo_replay_italia.timing.readings import ReadingsFile
from judo_replay_italia.timing.starts import key

ROOT = Path(__file__).resolve().parent.parent


def bench(slug: str, plan, show: int) -> None:
    t = Tournament.load(ROOT / "tournaments" / slug / "tournament.json")
    mat_videos: dict[tuple[int, int], list[str]] = {}
    for v in sorted(t.videos, key=lambda v: (v.day, v.mat, v.stream_start or float("inf"))):
        mat_videos.setdefault((v.day, v.mat), []).append(v.video_id)
    day_videos: dict[int, list[str]] = {}
    for v in corrections.day_videos(ROOT / "tournaments" / slug / corrections.FILE):
        day_videos.setdefault(v.day, []).append(v.video_id)
    every = [v for ids in [*mat_videos.values(), *day_videos.values()] for v in ids]
    saved = {v: {r.second: r for r in ReadingsFile(ROOT / ".verify" / slug / f"{v}.jsonl").all()} for v in every}
    asked: dict[str, set[float]] = {v: set() for v in every}

    def look(video, seconds):
        asked[video].update(seconds)
        return [saved[video][s] for s in seconds if s in saved[video]]

    for (day, mat), ids in mat_videos.items():
        plan([c for c in t.contests if (c.day, c.mat) == (day, mat)],
             [plans.MatVideo(v, sorted(saved[v])) for v in ids], look)
    for day, ids in day_videos.items():  # finals uploaded apart: wide + fine, with the day's contests
        plans.wide_fine([c for c in t.contests if c.day == day], [plans.MatVideo(v, sorted(saved[v])) for v in ids],
                        look)

    def starts(readings):
        return {key(x.contest): x for r in match_tournament(t.contests, mat_videos, day_videos, readings)
                for x in r.timed}

    whole = starts(lambda v: sorted(saved[v].values(), key=lambda r: r.second))
    part = starts(lambda v: sorted((saved[v][s] for s in asked[v] if s in saved[v]), key=lambda r: r.second))
    same = near = far = lost = new = 0
    wrong = []
    for k, w in whole.items():
        video, second = w.video, w.second
        p = part.get(k)
        p_video, p_second = (p.video, p.second) if p else (None, None)
        if second is None:
            new += p_second is not None
            continue
        if p_second is None:
            lost += 1
            wrong.append((k, "lost", w, p))
        elif p_video != video or abs(p_second - second) > 10:
            far += 1
            wrong.append((k, f"{p_second - second:+.0f} s" if p_video == video else "other video",
                          w, p))
        elif abs(p_second - second) > 2:
            near += 1
            wrong.append((k, f"{p_second - second:+.0f} s", w, p))
        else:
            same += 1
    read = sum(len(a) for a in asked.values()) / sum(len(s) for s in saved.values())
    print(f"{slug}: {plan.__name__} reads {read:.0%}; of {same + near + far + lost} starts: same {same}, "
          f"within 10 s {near}, further {far}, lost {lost}; new {new}")
    for (white, blue, rnd, _), what, w, p in wrong[:show]:
        print(f"    {white} – {blue} ({rnd}): {what}; whole {w.how} {w.video} {w.second} seen {w.seen}"
              f" | part {p.how if p else '-'} {p.video if p else ''} {p.second if p else ''} seen {p.seen if p else ''}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("slugs", nargs="+")
    p.add_argument("--plan", choices=["guided", "wide_fine"], default="guided")
    p.add_argument("--show", type=int, default=0)
    a = p.parse_args()
    for s in a.slugs:
        bench(s, getattr(plans, a.plan), a.show)
