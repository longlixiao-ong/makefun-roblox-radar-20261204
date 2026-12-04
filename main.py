#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot of Roblox games and writes a ranked list of at most
10 game ids: the games under 25,000 total visits most likely to pass
100,000 total visits within the 30 days after the snapshot.

Method (fitted on the 12 public practice snapshots + the worked example):

1. Log-linear trend. For each eligible game, fit log(daily visits)
   against day over the 14 days before the snapshot (positive days
   only). The fitted slope is the game's daily growth rate.
2. Shrinkage. Few observations mean a noisy slope, so the slope is
   shrunk toward a small positive prior, more so the fewer positive
   days the game has. The slope is also capped: a two-day launch can
   otherwise fake an enormous growth rate.
3. Damped projection. Extrapolate the fitted level 30 days out, with
   the slope itself decaying a little each day (growth cools off).
   Projected 30-day volume divided by the visits still needed to
   reach 100,000 is the coverage score.
4. Retention nudge. Favorites share above the baseline and a long
   average session both lift the score a little; staying power is a
   weak but real signal.
5. Spike penalties. A game whose biggest day towers over its fitted
   trend had a one-day spike; a game whose last day is far below its
   recent maximum already peaked and is fading. Both are cut.
6. Week gate. The platform-wide drift (total daily visits, last day
   vs first day of the window) tells the week type: viral weeks drift
   up hard, quiet weeks drift up a little, no-breakout weeks drift
   down or flat. Below the gate the answer is an empty list (worth
   1 point on a no-breakout week, 0 for any pick). The number of
   picks also follows the week: few breakouts expected in a quiet
   week, so fewer picks (extra picks only dilute the score). If the
   week looks like a breakout week but nothing clears the coverage
   bar, the single best-scoring game is listed as a shot instead of
   an empty list (which would score 0 for sure there).

Single-day games (only one positive day, no trend to fit) score 0:
their future is invisible in the snapshot.

Deterministic: no randomness anywhere, ties broken by game id.
Pure standard library, runs in ~0.05 s per snapshot.
"""

import glob
import json
import math
import os
import sys

# --- tuned constants (fitted on the 13 public examples) -------------------
TARGET = 100000          # breakout threshold, total visits
ELIGIBLE_MAX = 25000     # a game is eligible below this many visits
HORIZON = 30             # days to project forward
DECAY = 0.97             # per-day decay applied to the fitted slope
SHRINK_K = 2.0           # shrinkage weight toward PRIOR_SLOPE
PRIOR_SLOPE = 0.03       # prior daily log-growth for a barely-seen game
SLOPE_CAP = 0.25         # fastest daily growth rate we believe
SLOPE_MIN = -1.0         # slowest (steepest decline) we believe
SPIKE_RATIO = 2.0        # max-day / fitted-value above which it is a spike
SPIKE_PEN = 0.2          # multiplier for a spike game
DECAY_RATIO = 0.7        # last-day / recent-max below which it is fading
DECAY_PEN = 0.3          # multiplier for a fading-after-spike game
FAV_W = 2.0              # weight on favorites share above FAV_BASE
FAV_BASE = 0.04          # baseline favorites share
SESS_W = 1.0             # weight on session length above SESS_BASE
SESS_BASE = 12.0         # baseline average session, minutes
COV_MIN = 0.5            # minimum coverage to be listed at all
DRIFT_GATE = 0.08        # platform drift below this -> empty list
BAND_Q = 0.30            # drift below this -> quiet week
BAND_N = 0.70            # drift below this -> normal week, else viral
K_QUIET = 2              # picks on a quiet week (2-4 breakouts expected)
K_NORMAL = 5             # picks on a normal week (4-8 breakouts expected)
K_VIRAL = 10             # picks on a viral week (11-18 breakouts expected)


def score_game(game):
    """Coverage-style score: projected 30-day visits / visits still needed.

    Returns 0.0 for games with no usable trend (fewer than two positive
    days) and for games already at or above the eligibility cap.
    """
    visits = game["visits"]
    if visits >= ELIGIBLE_MAX:
        return 0.0
    daily = game["daily_visits"]
    n = len(daily)
    positive = [(t, v) for t, v in enumerate(daily) if v > 0]
    if len(positive) < 2:
        return 0.0

    # Log-linear fit of daily visits against day.
    xs = [t for t, _ in positive]
    ys = [math.log(v) for _, v in positive]
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    denom = sum((x - mx) ** 2 for x in xs)
    if denom <= 0:
        return 0.0
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / denom
    intercept = my - slope * mx

    # Shrink the slope toward the prior (noisy when few observations),
    # then cap it so short histories cannot fake explosive growth.
    slope = (len(positive) * slope + SHRINK_K * PRIOR_SLOPE) / (
        len(positive) + SHRINK_K
    )
    slope = max(SLOPE_MIN, min(slope, SLOPE_CAP))

    # Spike penalty: the biggest day towers over its fitted value.
    mult = 1.0
    peak_day, peak_val = max(positive, key=lambda p: p[1])
    fitted_peak = math.exp(intercept + slope * peak_day)
    if fitted_peak > 0 and peak_val / fitted_peak > SPIKE_RATIO:
        mult *= SPIKE_PEN
    # Fading penalty: the last day is far below the recent maximum.
    recent_max = max(daily[-7:])
    if recent_max > 0 and daily[-1] / recent_max < DECAY_RATIO:
        mult *= DECAY_PEN

    # Retention nudge from favorites share and session length.
    fav_share = game["favorites"] / visits if visits > 0 else 0.0
    retention = 1.0
    retention += FAV_W * max(0.0, fav_share - FAV_BASE)
    retention += SESS_W * max(0.0, game["avg_session_min"] - SESS_BASE) / 10.0

    # Damped 30-day projection from the fitted level at the last day.
    level = math.exp(intercept + slope * (n - 1))
    total = 0.0
    running_slope = slope
    for _ in range(HORIZON):
        running_slope *= DECAY
        level *= math.exp(running_slope)
        total += level

    gap = TARGET - visits
    return (total / gap) * retention * mult if gap > 0 else 0.0


def platform_drift(games):
    """Total daily visits, last day vs first day, as a fraction."""
    if not games:
        return 0.0
    n = len(games[0]["daily_visits"])
    first = sum(g["daily_visits"][0] for g in games)
    last = sum(g["daily_visits"][n - 1] for g in games)
    return (last - first) / first if first > 0 else 0.0


def rank(snapshot):
    """Return the ranked list of game ids for one snapshot."""
    games = snapshot["games"]
    drift = platform_drift(games)
    if drift < DRIFT_GATE:
        return []  # no-breakout week: an empty list scores 1, any pick 0
    if drift < BAND_Q:
        limit = K_QUIET
    elif drift < BAND_N:
        limit = K_NORMAL
    else:
        limit = K_VIRAL

    scored = []
    for game in games:
        if game["visits"] >= ELIGIBLE_MAX:
            continue
        score = score_game(game)
        if score >= COV_MIN:
            scored.append((-score, game["id"]))
    scored.sort()
    picks = [gid for _, gid in scored[:limit]]
    if not picks and drift >= DRIFT_GATE:
        # The week looks like a breakout week but nothing cleared the
        # coverage bar: an empty list would score 0 for sure, so take
        # the single best-scoring game as a shot instead.
        best = None
        for game in games:
            if game["visits"] >= ELIGIBLE_MAX:
                continue
            score = score_game(game)
            if best is None or score > best[0]:
                best = (score, game["id"])
        if best is not None and best[0] > 0:
            picks = [best[1]]
    return picks


def find_paths(argv):
    """Input/output paths: argv wins, else the /input + /output mount."""
    if len(argv) >= 3:
        return argv[1], argv[2]
    inputs = sorted(glob.glob("/input/*.in"))
    if inputs:
        stem = os.path.splitext(os.path.basename(inputs[0]))[0]
        return inputs[0], os.path.join("/output", stem + ".out")
    if len(argv) >= 2:
        return argv[1], argv[1] + ".out"
    raise SystemExit("no input file: pass <snapshot.json> <answer.json>")


def main(argv):
    in_path, out_path = find_paths(argv)
    with open(in_path, "r", encoding="utf-8") as fh:
        snapshot = json.load(fh)
    answer = {"ranked": rank(snapshot)}
    out_dir = os.path.dirname(out_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(answer) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
