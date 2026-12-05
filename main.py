#!/usr/bin/env python3
"""Undervisited Radar — round 3 entrypoint.

Ranks eligible Roblox games (visits < 25000) by predicted breakout value.

Model: per-game Theil-Sen level/slope on log daily visits, plus spike,
last-day, recency and trend signals and launch interactions, scored by an
OLS model for log gain; a week-kind gate (none / quiet / normal / viral)
built from platform signals decides how many games to list.

Python 3 standard library only. Deterministic, no network, no randomness,
no time dependence.

Usage:
    python3 main.py                 # grader mode: /input/*.in -> /output/<id>.out
    python3 main.py <input> <output>
    python3 main.py <input>         # writes <input> with a .out extension
"""

import glob
import json
import math
import os
import sys


# ---------------------------------------------------------------------------
# Helpers (pure functions)
# ---------------------------------------------------------------------------

def median(values):
    """Median of a non-empty list (average of the two middles)."""
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    if n % 2 == 1:
        return float(ordered[mid])
    return (float(ordered[mid - 1]) + float(ordered[mid])) / 2.0


def mean(values):
    """Arithmetic mean."""
    return sum(values) / len(values)


def robust_level_slope(daily):
    """Theil-Sen level/slope on log nonzero daily counts.

    Returns (level, slope). The level is the fitted value at the last
    day index, so it represents the game's current daily-visit level.
    """
    nonzero = [(i, v) for i, v in enumerate(daily) if v > 0]
    if len(nonzero) < 2:
        return (float(max(daily)) if daily else 0.0, 0.0)
    slopes = []
    for a in range(len(nonzero)):
        ia, va = nonzero[a]
        for b in range(a + 1, len(nonzero)):
            ib, vb = nonzero[b]
            slopes.append((math.log(vb) - math.log(va)) / (ib - ia))
    slope = median(slopes)
    intercepts = [math.log(v) - slope * i for i, v in nonzero]
    level = math.exp(median(intercepts) + slope * (len(daily) - 1))
    return (level, slope)


def num(value, default=0.0):
    """Coerce a value to float, falling back to default when unparseable."""
    if value is None:
        return float(default)
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)


# ---------------------------------------------------------------------------
# Platform signals (over eligible games, visits < 25000)
# ---------------------------------------------------------------------------

def platform_signals(eligible, established):
    """Return (R, share_growing, E) for the snapshot."""
    ratios = []
    growing = 0
    for game in eligible:
        daily = game["daily"]
        if not daily:
            continue
        first = mean(daily[:7])
        last = mean(daily[-7:])
        if first > 0:
            ratios.append(last / first)
            if last > first:
                growing += 1
    if ratios:
        ratio_median = median(ratios)
        share_growing = growing / len(ratios)
    else:
        ratio_median = 1.0
        share_growing = 0.0

    drift = 0.0
    if established:
        width = max(len(game["daily"]) for game in established)
        totals = []
        for day in range(width):
            total = 0.0
            for game in established:
                daily = game["daily"]
                if day < len(daily):
                    total += daily[day]
            totals.append(total)
        if len(totals) >= 3 and mean(totals[:3]) > 0:
            drift = mean(totals[-3:]) / mean(totals[:3]) - 1.0
    return (ratio_median, share_growing, drift)


def week_kind(ratio_median, share_growing, drift):
    """Week-kind classifier; rules in order, first match wins.

    The 0.52 share-growing threshold in rules 1, 3 and 4 is the round-3
    change: practice quiet weeks max out at a 0.471 growing share, while
    normal weeks sit above 0.52, so the threshold separates the two kinds
    with margin on both sides (round 1 used 0.60 and misclassified p06,
    a normal week with share 0.549, as quiet).
    """
    if ratio_median < 0.95 and share_growing < 0.52:
        return "none"
    if ratio_median > 1.19 and drift > 0.18:
        return "viral"
    if ratio_median > 1.02 and share_growing > 0.52:
        return "normal"
    if ratio_median < 0.95 or share_growing < 0.52:
        if ratio_median < 0.95 and drift < -0.05:
            return "none"
        return "quiet"
    if ratio_median > 1.19 or drift > 0.18:
        return "viral"
    return "quiet"


LIST_LENGTHS = {"none": 0, "quiet": 2, "normal": 7, "viral": 10}


# ---------------------------------------------------------------------------
# Per-game scoring
# ---------------------------------------------------------------------------

def game_value(game, ratio_median):
    """Predicted breakout value V for one eligible game."""
    daily = game["daily"]
    visits = game["visits"]
    favorites = game["favorites"]
    session = game["session"]

    nonzero_count = sum(1 for v in daily if v > 0)
    level, slope = robust_level_slope(daily)
    if nonzero_count < 8:
        slope = 0.0
    slope = max(-0.5, min(0.5, slope))

    launch = 1.0 if nonzero_count <= 5 else 0.0

    fav_ratio = favorites / visits if visits > 0 else 0.0
    level_log = math.log10(level + 1.0)
    fav_log = math.log10(max(fav_ratio, 0.001))

    peak = max(daily) if daily else 0.0
    spike = math.log10(max(peak, 1.0) / max(level, 1.0))

    if daily:
        last_ratio = math.log10(max(daily[-1], 1.0) / max(level, 1.0))
    else:
        last_ratio = 0.0

    if len(daily) >= 3:
        last3 = mean(daily[-3:])
    else:
        last3 = 0.0
    if len(daily) >= 6:
        prev = mean(daily[-6:-3])
    else:
        prev = last3
    if prev > 0:
        recency = math.log10(max(last3, 1.0) / max(prev, 1.0))
    else:
        recency = 0.0

    nz = [v for v in daily if v > 0]
    if len(nz) >= 3:
        first3 = mean(nz[:3])
        last_nz3 = mean(nz[-3:])
    elif nz:
        first3 = nz[0]
        last_nz3 = nz[-1]
    else:
        first3 = 0.0
        last_nz3 = 0.0
    if first3 > 0:
        trend = math.log10(max(last_nz3, 1.0) / max(first3, 1.0))
    else:
        trend = 0.0

    log_visits = math.log10(visits + 1.0)
    nonzero_frac = nonzero_count / 14.0
    session_scaled = session / 10.0

    # OLS for predicted log gain P, fitted on the 12 practice snapshots
    # (2,325 eligible games, 68 breakouts; R^2 0.875).
    predicted = (
        0.9820
        + 1.1019 * level_log
        + 0.6367 * slope
        + 0.5833 * level_log * slope
        + 0.0978 * fav_log
        + 0.0259 * session_scaled
        + 1.0582 * launch
        - 0.2658 * launch * level_log
        + 0.3223 * ratio_median
        - 0.2733 * spike
        + 0.3707 * last_ratio
        + 0.1589 * recency
        - 0.1572 * trend
        + 0.0612 * launch * session_scaled
        + 0.2130 * launch * fav_log
        - 0.6551 * launch * spike
        + 0.6862 * launch * trend
        - 0.0807 * log_visits
        + 0.3966 * nonzero_frac
    )
    gain = 10.0 ** predicted - 1.0
    need = 100000.0 - visits
    if need <= 0:
        return 0.0
    return gain / need


def rank_games(snapshot):
    """Return the ranked list of game ids for one snapshot."""
    games = []
    for raw in snapshot.get("games", []):
        if not isinstance(raw, dict):
            continue
        daily_raw = raw.get("daily_visits") or []
        daily = [num(v) for v in daily_raw]
        games.append({
            "id": str(raw.get("id", "")),
            "visits": num(raw.get("visits")),
            "favorites": num(raw.get("favorites")),
            "session": num(raw.get("avg_session_min")),
            "daily": daily,
        })

    eligible = [g for g in games if g["visits"] < 25000]
    established = [g for g in games if g["visits"] >= 25000]

    ratio_median, share_growing, drift = platform_signals(eligible, established)
    kind = week_kind(ratio_median, share_growing, drift)
    length = LIST_LENGTHS[kind]
    if length == 0 or not eligible:
        return []

    scored = [(game_value(g, ratio_median), g["id"]) for g in eligible]
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [game_id for _, game_id in scored[:length]]


# ---------------------------------------------------------------------------
# I/O modes
# ---------------------------------------------------------------------------

def run_file(input_path, output_path):
    """Read one snapshot, write {"ranked": [...]} as JSON."""
    with open(input_path, "r", encoding="utf-8") as handle:
        snapshot = json.load(handle)
    ranked = rank_games(snapshot)
    out_dir = os.path.dirname(output_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as handle:
        json.dump({"ranked": ranked}, handle)
        handle.write("\n")


def main(argv):
    if len(argv) >= 3:
        run_file(argv[1], argv[2])
        return 0
    if len(argv) == 2:
        input_path = argv[1]
        if input_path.endswith(".in"):
            output_path = input_path[:-3] + ".out"
        else:
            output_path = input_path + ".out"
        run_file(input_path, output_path)
        return 0
    # Grader mode: the single *.in under /input -> /output/<same id>.out
    inputs = sorted(glob.glob("/input/*.in"))
    if not inputs:
        raise SystemExit("no input file found under /input")
    input_path = inputs[0]
    stem = os.path.splitext(os.path.basename(input_path))[0]
    run_file(input_path, os.path.join("/output", stem + ".out"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
