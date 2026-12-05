# Undervisited Radar

[![bounty](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/c/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/17T-ProGimank/makefun-undervisited-radar/rank.svg)](https://make.fun/c/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/17T-ProGimank/makefun-undervisited-radar/reward.svg)](https://make.fun/c/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

Referral code: `m4psg5rh`

## What it does

Undervisited Radar reads one snapshot of a game platform — a list of games
with total visits, favorites, average session length, and 14 days of daily
visits — and ranks the games most likely to **break out**: to reach 100,000
total visits within the next 30 days. Only games with fewer than 25,000 visits
are eligible.

It scores each eligible game with a Theil–Sen robust level/slope model fitted
on the 12 practice snapshots (predicted 30-day gain divided by the visits
still needed), then gates the list length on the week kind, which it reads
from platform-wide signals: no-breakout weeks get an empty list, quiet weeks
2 picks, normal weeks 5, viral weeks 10.

## How it runs

Python 3, standard library only. No arguments needed in the grader: the case
is mounted at `/input/<id>.in` and the answer is written to
`/output/<id>.out`.

```sh
python3 main.py
```

For local testing, pass the input and output paths explicitly:

```sh
python3 main.py path/to/snapshot.in path/to/answer.out
```

The output is JSON: `{"ranked": ["g123", "g456", ...]}`.

## How it works

See [methodology.md](methodology.md) for the full model: the Theil–Sen robust
level and slope, the OLS gain formula with its exact coefficients, the
week-kind classifier (median ratio, share growing, established drift), the
list-length rule, leave-one-snapshot-out validation (92/100 dev points), and
the honest limits (late risers are unpredictable, launches are a lottery, and
the no-breakout vs quiet boundary is the tightest margin).
