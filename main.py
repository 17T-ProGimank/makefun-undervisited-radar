#!/usr/bin/env python3
"""Undervisited Radar — rank the games most likely to break out.

Reads one snapshot JSON ({"snapshot_date": ..., "games": [...]}) and writes
{"ranked": [game ids]}. See methodology.md for the model design.

Usage:
    main.py                 # grader mode: reads the single *.in under /input,
                            # writes /output/<same id>.out
    main.py <input> <output>  # local testing
Only the Python standard library is used. Fully deterministic.
"""

import json
import math
import os
import sys

VISITS_CAP = 25000
BREAKOUT_TARGET = 100000

# OLS coefficients (fit on the 12 practice snapshots; see methodology.md).
C0 = 1.2076
C_LEVEL = 1.0107
C_SLOPE = 0.4457
C_LEVEL_SLOPE = 0.6549
C_FAV = 0.1540
C_SESSION = 0.0333
C_LAUNCH = 0.5317
C_LAUNCH_LEVEL = -0.2046
C_RATIO = 0.3501

LIST_LENGTHS = {"none": 0, "quiet": 2, "normal": 5, "viral": 10}


def median(values):
    """Median of a non-empty list of numbers (average of the two middles)."""
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    if n % 2 == 1:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def mean(values):
    return sum(values) / len(values)


def robust_level_slope(daily):
    """Theil-Sen robust level L and slope S on log nonzero daily counts.

    S is the median of all pairwise log-slopes between nonzero days.
    L = exp(median(log(day) - S*index) + S*last_index).
    Fewer than two nonzero days: S = 0 and L = the largest daily count.
    """
    nonzero = [(i, v) for i, v in enumerate(daily) if v > 0]
    if len(nonzero) < 2:
        level = max(daily) if daily else 0
        return float(level), 0.0
    slopes = []
    for a in range(len(nonzero)):
        ia, va = nonzero[a]
        la = math.log(va)
        for b in range(a + 1, len(nonzero)):
            ib, vb = nonzero[b]
            slopes.append((math.log(vb) - la) / (ib - ia))
    slope = median(slopes)
    last_index = len(daily) - 1
    intercepts = [math.log(v) - slope * i for i, v in nonzero]
    level = math.exp(median(intercepts) + slope * last_index)
    return level, slope


def classify_week(median_ratio, share_growing, established_drift):
    """Week-kind gate, rules applied in order, first match wins."""
    r = median_ratio
    s = share_growing
    e = established_drift
    if r < 0.95 and s < 0.52:
        return "none"
    if r > 1.19 and e > 0.18:
        return "viral"
    if r > 1.02 and s > 0.60:
        return "normal"
    if r < 0.95 or s < 0.52:
        if r < 0.95 and e < -0.05:
            return "none"
        return "quiet"
    if r > 1.19 or e > 0.18:
        return "viral"
    return "quiet"


def num(value, default=0.0):
    """Coerce a possibly missing/null snapshot field to a float."""
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def rank_snapshot(snapshot):
    games = snapshot.get("games", [])
    eligible = [g for g in games if num(g.get("visits")) < VISITS_CAP]

    # Platform signals, computed over the eligible games.
    ratios = []
    growing = 0
    for g in eligible:
        daily = [num(v) for v in g.get("daily_visits", []) or []]
        if not daily:
            continue
        first = mean(daily[:7])
        last = mean(daily[-7:])
        if first > 0:
            ratios.append(last / first)
            if last > first:
                growing += 1
    median_ratio = median(ratios) if ratios else 1.0
    share_growing = (growing / len(ratios)) if ratios else 0.0

    # Established drift: games at or above the visits cap, summed per day.
    established = [g for g in games if num(g.get("visits")) >= VISITS_CAP]
    established_drift = 0.0
    if established:
        width = max(len(g.get("daily_visits", []) or []) for g in established)
        totals = []
        for day in range(width):
            totals.append(sum(num(g.get("daily_visits", [])[day])
                              for g in established
                              if len(g.get("daily_visits", []) or []) > day))
        if len(totals) >= 3 and mean(totals[:3]) > 0:
            established_drift = mean(totals[-3:]) / mean(totals[:3]) - 1.0

    kind = classify_week(median_ratio, share_growing, established_drift)
    picks_wanted = LIST_LENGTHS[kind]
    if picks_wanted == 0 or not eligible:
        return []

    scored = []
    for g in eligible:
        daily = [num(v) for v in g.get("daily_visits", []) or []]
        visits = num(g.get("visits"))
        favorites = num(g.get("favorites"))
        session = num(g.get("avg_session_min"))

        nonzero_days = sum(1 for v in daily if v > 0)
        level, slope = robust_level_slope(daily)
        # A slope fitted on fewer than 8 nonzero days is noise.
        if nonzero_days < 8:
            slope = 0.0
        slope = max(-0.5, min(0.5, slope))
        launch = 1.0 if nonzero_days <= 5 else 0.0

        fav_ratio = (favorites / visits) if visits > 0 else 0.0
        a = math.log10(level + 1.0)
        flog = math.log10(max(fav_ratio, 0.001))

        predicted_log_gain = (
            C0
            + C_LEVEL * a
            + C_SLOPE * slope
            + C_LEVEL_SLOPE * a * slope
            + C_FAV * flog
            + C_SESSION * (session / 10.0)
            + C_LAUNCH * launch
            + C_LAUNCH_LEVEL * launch * a
            + C_RATIO * median_ratio
        )
        predicted_gain = 10.0 ** predicted_log_gain - 1.0
        need = BREAKOUT_TARGET - visits
        value = predicted_gain / need if need > 0 else 0.0
        scored.append((value, str(g.get("id", ""))))

    # Rank by value descending, ties by game id ascending (plain string sort).
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [game_id for _, game_id in scored[:picks_wanted]]


def main(argv):
    if len(argv) >= 3:
        input_path, output_path = argv[1], argv[2]
    elif len(argv) == 2:
        input_path, output_path = argv[1], None
    else:
        inputs = sorted(
            name for name in os.listdir("/input") if name.endswith(".in")
        )
        if not inputs:
            raise SystemExit("no .in file found under /input")
        case_id = inputs[0][:-3]  # strip ".in"
        input_path = os.path.join("/input", inputs[0])
        output_path = os.path.join("/output", case_id + ".out")
    if output_path is None:
        output_path = os.path.splitext(input_path)[0] + ".out"

    with open(input_path, "r", encoding="utf-8") as handle:
        snapshot = json.load(handle)
    ranked = rank_snapshot(snapshot)
    out_dir = os.path.dirname(output_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as handle:
        json.dump({"ranked": ranked}, handle)
        handle.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
