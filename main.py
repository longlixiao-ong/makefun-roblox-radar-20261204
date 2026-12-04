"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot JSON ({"snapshot_date": ..., "games": [...]}) and writes
a ranked list of at most 10 eligible game ids (visits < 25,000) most likely
to pass 100,000 total visits within 30 days after the snapshot.

Method
------
For every eligible game we fit a log-linear trend to its last 10 daily
visit counts and project the next 30 days under that trend (daily growth
rate capped, since raw exponentials explode).  The projected 30-day
volume, divided by the visits still needed to reach 100,000, is the
coverage score; games are ranked by it and only games whose coverage
clears a threshold are listed.

Three adjustments, all fitted on the 13 public examples:

* Retention: a game's favorites share and session length shift its
  coverage up or down a little (staying power).
* Spike decay: a game whose biggest day towers over its last three days
  and happened at least two days ago had one spike that is already
  fading; its coverage is cut hard.
* Empty week: when the established games (visits >= 25,000) drift down
  across the snapshot and almost no game looks strong, the week is a
  no-breakout week and the honest answer is an empty list (which scores
  1 there and any pick scores 0).

Usage: python3 main.py [input.json] [output.json]
With no arguments it mirrors the first *.in file under /input to /output.
"""

import json
import math
import os
import sys

# Fitted constants (tuned on the 13 public examples; see README).
WINDOW = 10          # days of history used for the log-linear fit
RATE_CAP = 0.14      # max daily log-growth rate projected forward
COVER_MIN = 2.0      # minimum projected coverage to be listed
RETENTION_W = 0.3    # weight of the favorites/session adjustment
SPIKE_MULT = 2.5     # a day this many times the last-3 mean counts as a spike
SPIKE_GAP = 2        # spike must be at least this many days old to penalise
SPIKE_CUT = 0.7      # coverage cut for a decaying spike
DRIFT_MIN = 1.0      # platform drift below this smells like a dead week
STRONG_MIN = 3.0     # coverage that counts as "strong" for the dead-week test
HORIZON = 30         # days projected forward
TARGET = 100000      # breakout threshold on total visits
ELIGIBLE_MAX = 25000
MAX_PICKS = 10


def mean(values):
    return sum(values) / len(values) if values else 0.0


def log_trend(days, window):
    """Least-squares fit of log(daily + 1) over the last `window` days.

    Returns (intercept, slope) with x = day index (0-based, oldest first).
    An empty or single-day history has no slope to fit, so it returns a
    flat trend at that day's level.
    """
    seg = days[-window:] if days else []
    if not seg:
        return 0.0, 0.0
    start = len(days) - len(seg)
    xs = range(start, start + len(seg))
    ys = [math.log(v + 1.0) for v in seg]
    n = len(xs)
    mx = mean(list(xs))
    my = mean(ys)
    denom = sum((x - mx) ** 2 for x in xs)
    if denom == 0:
        return my, 0.0
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / denom
    return my - slope * mx, slope


def projected_volume(days, intercept, rate):
    """Sum of predicted daily visits over the next HORIZON days."""
    n = len(days)
    total = 0.0
    for t in range(1, HORIZON + 1):
        total += max(0.0, math.exp(intercept + rate * (n - 1 + t)) - 1.0)
    return total


def coverage(game):
    """Projected 30-day volume / visits still needed to reach TARGET."""
    days = game["daily_visits"]
    intercept, slope = log_trend(days, WINDOW)
    rate = min(max(slope, 0.0), RATE_CAP)
    future = projected_volume(days, intercept, rate)
    need = TARGET - game["visits"]
    if need <= 0:
        return 0.0
    score = future / need
    fav_share = game["favorites"] / game["visits"] if game["visits"] else 0.0
    session = game.get("avg_session_min") or 0.0
    score *= 1.0 + RETENTION_W * (fav_share - 0.05) * 4.0
    score *= 1.0 + RETENTION_W * (session - 13.0) / 13.0 * 0.5
    peak = max(days) if days else 0
    peak_day = days.index(peak) if days else 0
    recent = mean(days[-3:]) if days else 0.0
    if peak > SPIKE_MULT * max(1.0, recent) and len(days) - 1 - peak_day >= SPIKE_GAP:
        score *= 1.0 - SPIKE_CUT
    return score


def platform_drift(games):
    """Second-half / first-half daily totals over the established games."""
    big = [g for g in games if g["visits"] >= ELIGIBLE_MAX]
    if not big:
        return 1.0
    width = min(len(g["daily_visits"]) for g in big)
    if width < 2:
        return 1.0
    totals = [sum(g["daily_visits"][i] for g in big) for i in range(width)]
    half = width // 2
    early = mean(totals[:half])
    return mean(totals[half:]) / early if early > 0 else 1.0


def rank(snapshot):
    games = snapshot.get("games", [])
    scored = []
    for game in games:
        if game["visits"] >= ELIGIBLE_MAX:
            continue
        scored.append((coverage(game), game["id"]))
    scored.sort(key=lambda item: (-item[0], item[1]))
    picks = [gid for score, gid in scored if score >= COVER_MIN][:MAX_PICKS]
    strong = sum(1 for score, _ in scored if score >= STRONG_MIN)
    if platform_drift(games) < DRIFT_MIN and strong <= 1:
        return []
    return picks


def resolve_paths(argv):
    if len(argv) >= 3:
        return argv[1], argv[2]
    in_dir = "/input"
    out_dir = "/output"
    if os.path.isdir(in_dir):
        names = sorted(n for n in os.listdir(in_dir) if n.endswith(".in"))
        if names:
            return os.path.join(in_dir, names[0]), os.path.join(
                out_dir, names[0][:-3] + ".out"
            )
    if len(argv) >= 2:
        return argv[1], argv[1] + ".out"
    return None, None


def main(argv):
    in_path, out_path = resolve_paths(argv)
    if in_path is None:
        data = json.load(sys.stdin)
    else:
        with open(in_path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    answer = {"ranked": rank(data)}
    text = json.dumps(answer, separators=(",", ":"))
    if out_path is None:
        sys.stdout.write(text + "\n")
    else:
        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as handle:
            handle.write(text + "\n")


if __name__ == "__main__":
    main(sys.argv)
