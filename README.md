# Undervisited Radar — Rank the Next Roblox Breakout

[![bounty](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/c/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/17T-ProGimank/makefun-undervisited-radar/rank.svg)](https://make.fun/c/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/17T-ProGimank/makefun-undervisited-radar/reward.svg)](https://make.fun/c/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

Entry for the [Undervisited Radar bounty](https://make.fun/c/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4) ($500): rank the small Roblox games most likely to break out next.

Referral code: `m4psg5rh`

## What it does

Given one JSON snapshot of Roblox games — each with visits, favorites, average session length, days since release, and 14 days of daily visits — `main.py` ranks the undervisited games (fewer than 25,000 visits) most likely to cross 100,000 visits in the coming week, and outputs the top picks as a ranked list of game ids.

A game counts as a breakout if its visits reach 100,000 within the week after the snapshot. The entry only ever picks games below 25,000 visits, so every pick is genuinely undervisited. Round 3 is the final round of this competition.

## Model summary

Each eligible game is scored from its 14-day daily-visits history and its profile:

- **Theil-Sen level and slope** — a robust trend fit on the log of nonzero daily visits: the slope is the median of all pairwise log-differences, and the level is the fitted value at the last day. This resists single-day spikes far better than a plain mean.
- **Spike, last-day, recency, and trend signals** — how the biggest day, the most recent day, the last 3 days, and the last 3 nonzero days compare with the fitted level and with the game's own earlier days.
- **Launch interactions** — a launch flag (5 or fewer nonzero days) interacted with level, session length, favorites ratio, spike, and trend, because brand-new games behave differently from established ones.
- **Favorites ratio, session length, log-visits, and nonzero-days count** — how much players like the game, how long they stay, its current size, and how many days it has actually had traffic.

These features feed an OLS model predicting log gain (fitted on the 12 practice snapshots: 2,325 eligible games, 68 breakouts, R² 0.875). Predicted gain is turned into a value score — predicted gain divided by the visits still needed to reach 100,000 — and games are ranked by that value, ties broken by game id.

Before ranking, a **week-kind gate** classifies the snapshot week from platform-wide signals (the median week-over-week ratio of daily visits across eligible games, the share of games growing, and the drift of established games with 25,000+ visits):

| Week kind | List length |
|-----------|-------------|
| none      | 0           |
| quiet     | 2           |
| normal    | 7           |
| viral     | 10          |

A quiet week gets only 2 picks (the rank-1 pick was a breakout in all 3 practice quiet weeks), a normal week gets 7 (normal weeks have 4–8 breakouts), and a viral week gets the full 10. When the week looks like a none week, the entry outputs an empty list rather than guessing.

Full details — exact feature definitions, the OLS formula with all coefficients, the week-kind rules, and the validation table — are in [methodology.md](methodology.md).

## How it runs

Python 3, standard library only. No network, no randomness, no time dependence — fully deterministic.

Grader mode (no arguments): reads the single `*.in` file under `/input` and writes `/output/<same id>.out`.

```sh
python3 main.py
```

Local mode: pass input and output paths.

```sh
python3 main.py input.json output.json
```

With a single argument, the output is written next to the input with a `.out` extension.

```sh
python3 main.py input.json
```

## Dev score

**100/100** — 13/13 public examples pass, and leave-one-snapshot-out validation also totals 100/100. See [methodology.md](methodology.md) for the per-case LOSO scores.

## Files

- `main.py` — the entrypoint (stdlib only, deterministic)
- `methodology.md` — full model, features, week-kind rules, and validation
- `README.md` — this file
- `LICENSE` — MIT

## License

MIT — see [LICENSE](LICENSE).
