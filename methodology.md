# Undervisited Radar — Methodology (Round 3)

Competition: **Undervisited Radar: Rank the Next Roblox Breakout**
(`u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4`, $500, no entry
fee). Round 3 is the final round.

## What it does

Given one JSON snapshot of Roblox games — each game with cumulative `visits`,
`favorites`, average session length, days since release, and a 14-day
`daily_visits` series (oldest first; 7 days on the public example) — the
program ranks the games most likely to break out in the coming week, and
outputs a ranked list of at most 10 game ids.

A game is **eligible** if it has fewer than 25,000 visits. Only eligible
games can be ranked. The output is gated by a **week-kind classifier**: the
program first decides what kind of week the whole platform is having —
`none`, `quiet`, `normal`, or `viral` — from platform-wide signals, and that
decision sets how many games to list. In a dead week it lists nothing rather
than guessing; in a viral week it lists the full 10.

The ranking itself is a value score: for each eligible game the model
predicts the log of next-week's visit gain, converts it to a predicted gain,
and divides by the "room to grow" — the distance from the game's current
visits to the 100,000-visit breakout line. Games are ranked by that value
descending, ties broken by game id ascending (plain string sort).

## Per-game features

All features are computed from the game's own snapshot fields. Let
`daily` be the list of daily visit counts as floats, `visits`,
`favorites`, and `session` the corresponding fields as floats.

### Nonzero-day count and launch flag

- `N` = the number of daily values greater than 0 — the number of days the
  game actually had visits in the window.
- `launch = 1.0` if `N <= 5`, else `0.0`. A game with five or fewer nonzero
  days is treated as a launch: it has barely any history, so its signal is
  mostly its level and its launch interactions rather than its trend.

### Theil–Sen level and slope

The level `L` and slope `S` come from a robust Theil–Sen fit on the log of
the nonzero daily counts:

- Take the nonzero entries as `(index, value)` pairs. If there are fewer
  than 2 nonzero entries, the level is `max(daily)` (or `0.0` if `daily` is
  empty) and the slope is `0.0`.
- Otherwise, compute every pairwise slope
  `(log(v_b) − log(v_a)) / (b − a)` for earlier `a` and later `b`. The slope
  `S` is the median of those pairwise slopes.
- The level is `exp(median(log(v) − S·index over nonzero entries)
  + S·(len(daily) − 1))`, i.e. the fitted log-level extrapolated to the last
  day of the window.

If `N < 8`, the slope is forced to `0.0` — a short history cannot support a
trend estimate. The slope is clipped to `[−0.5, 0.5]`.

The level enters the model as `A = log10(L + 1)`.

### Favorites ratio and session

- `fav_ratio = favorites / visits` if `visits > 0`, else `0.0`.
  It enters the model as `Flog = log10(max(fav_ratio, 0.001))`.
- Session length enters as `session / 10`, i.e. session length in units of
  10 minutes.

### Spike, last-day ratio, recency, trend

These four signals describe *how* the game's recent days compare with its
own level and its own earlier days. All are log10 ratios, so 0 means "same
as the reference" and positive means "above it".

- **Spike.** `spike = log10(max(max(daily), 1) / max(L, 1))`.
  `max(daily)` is taken as 0 when `daily` is empty, so the numerator is 1
  in that case. A spike measures the single biggest day against the fitted
  level — a one-day burst.
- **Last-day ratio.** `last_ratio = log10(max(daily[-1], 1) / max(L, 1))`,
  `0.0` when `daily` is empty. This is the most recent day against the
  fitted level — whether the game ended the window hot.
- **Recency.** `last3 = mean(daily[-3:])` if `len(daily) >= 3`, else `0.0`;
  `prev = mean(daily[-6:-3])` if `len(daily) >= 6`, else `last3`.
  `recency = log10(max(last3, 1) / max(prev, 1))` if `prev > 0`, else `0.0`.
  This compares the last 3 days with the 3 days before them — a short-window
  momentum check.
- **Trend.** Let `nz` be the nonzero daily values in order.
  `f3 = mean(nz[:3])` if `len(nz) >= 3`, else `nz[0]` if `nz` is nonempty,
  else `0.0`; `l3 = mean(nz[-3:])` if `len(nz) >= 3`, else `nz[-1]` if `nz`
  is nonempty, else `0.0`. Then
  `trend = log10(max(l3, 1) / max(f3, 1))` if `f3 > 0`, else `0.0`.
  This compares the first 3 nonzero days with the last 3 nonzero days —
  the game's trajectory over its whole observed life, ignoring zero days.

### Log-visits and nonzero-days fraction

- `logVis = log10(visits + 1)` — the game's cumulative scale.
- `nfrac = N / 14.0` — the fraction of the 14-day window with nonzero
  visits, a measure of how consistently the game has been played.

## Predicted log gain — the OLS model

The predicted log gain `P` is an ordinary least squares regression, fitted
on all 12 practice snapshots: 2,325 eligible games, 68 breakouts,
R² 0.875, residual standard deviation 0.266.

```
P = 0.9820
  + 1.1019*A
  + 0.6367*S
  + 0.5833*A*S
  + 0.0978*Flog
  + 0.0259*(session/10)
  + 1.0582*launch
  - 0.2658*launch*A
  + 0.3223*R
  - 0.2733*spike
  + 0.3707*last_ratio
  + 0.1589*recency
  - 0.1572*trend
  + 0.0612*launch*(session/10)
  + 0.2130*launch*Flog
  - 0.6551*launch*spike
  + 0.6862*launch*trend
  - 0.0807*logVis
  + 0.3966*nfrac
```

where `A = log10(L + 1)`, `S` is the clipped Theil–Sen slope, `R` is the
platform median growth ratio (defined below), and the other terms are the
features defined above.

Reading the coefficients: the level `A` is the dominant positive driver
(1.1019), and it interacts positively with the slope (`A*S`, 0.5833) — a
large game that is also growing is worth much more than either alone. The
launch flag is large and positive (1.0582) but its interaction with the
level is negative (−0.2658), so launches are boosted as a class while the
biggest launches are discounted. Launch interactions with session
(0.0612), favorites (0.2130), and trend (0.6862) are positive, while the
launch × spike interaction is strongly negative (−0.6551): a launch whose
best day is a one-day burst is penalized, but a launch with a genuine
upward trend is rewarded. Outside launches, the last-day ratio (0.3707)
and recency (0.1589) are positive, while a raw spike (−0.2733) and the
long-window trend (−0.1572) are negative on their own — the model trusts
the most recent days, not a single big day or a slow drift. Log-visits
(−0.0807) slightly penalizes games that are already large.

The predicted gain is `G = 10**P − 1`. The value used for ranking is

```
V = G / (100000 - visits)      (0 when 100000 - visits <= 0)
```

i.e. predicted gain per unit of room left before the 100,000-visit
breakout line. Ranking by `V` rather than by raw predicted gain favors
games that can plausibly reach the breakout line soon over games that
merely grow a lot from a tiny base.

One term in the formula deserves a note: `R`, the platform median growth
ratio, is the same number for every game in a given snapshot — it is a
week-level signal, not a per-game feature. It enters the OLS formula so
that the predicted gains shift up or down with the health of the whole
week, while the per-game ranking within a week is driven by the game's
own features. Because `R` is constant within a snapshot, it cannot change
the order of games by itself; it matters only through its interaction
with the week-kind gate, which decides how many of the ranked games are
actually listed.

## Week-kind classification

Before any game is ranked, the program computes three platform-wide
signals over the eligible games (visits < 25,000), using each eligible
game with a non-empty daily list:

- For each such game, `first = mean(daily[:7])` and
  `last = mean(daily[-7:])`. If `first > 0`, the ratio is `last / first`
  and the game counts as growing if `last > first`.
- `R` = the median of those ratios (1.0 if there are no ratios).
- `share_growing` = the fraction of games with a ratio that are growing
  (0 if there are none).

A third signal, **established drift** `E`, comes from the established games
(visits ≥ 25,000): take per-day totals across them (day index 0..width−1,
where width is the longest daily list among them). If there are at least 3
totals and `mean(first 3) > 0`, then
`E = mean(last 3 totals) / mean(first 3 totals) − 1`, else `E = 0`.

The week kind is decided by the following rules, in order, first match
wins:

1. `R < 0.95` and `share_growing < 0.52` → `"none"`
2. `R > 1.19` and `E > 0.18` → `"viral"`
3. `R > 1.02` and `share_growing > 0.52` → `"normal"`
4. `R < 0.95` or `share_growing < 0.52` → `"none"` if
   (`R < 0.95` and `E < −0.05`), else `"quiet"`
5. `R > 1.19` or `E > 0.18` → `"viral"`
6. otherwise → `"quiet"`

The key threshold is **0.52** on `share_growing`. Quiet weeks in the
practice data max out at a growing share of 0.471, while normal weeks sit
above 0.52, so 0.52 separates the two with margin on both sides. Rule 1
catches outright dead weeks early; rule 4 then splits the remaining
low-signal weeks into `"none"` (platform actually shrinking, `E < −0.05`)
versus `"quiet"` (flat but not shrinking); rule 5 catches viral weeks that
only one of the two viral signals fires for.

## List lengths

| Week kind | Games listed |
|-----------|-------------:|
| none      | 0 |
| quiet     | 2 |
| normal    | 7 |
| viral     | 10 |

The list is empty when the length is 0 or when there are no eligible games.

Reasoning:

- **Normal → 7.** Normal weeks have 4–8 breakouts. Listing 7 covers the
  typical count without diluting a 4-breakout week below the scoring bar
  (a longer list spreads the score thinner), and without missing breakouts
  in an 8-breakout week by much.
- **Quiet → 2.** In quiet weeks the signal is weak, so a long list would
  mostly be noise. The rank-1 pick is a breakout in all 3 practice quiet
  weeks, so 2 picks capture the reliable top of the list while keeping the
  downside small.
- **Viral → 10.** In a viral week breakouts are plentiful and the divisor
  is capped at 10, so listing the full 10 maximizes coverage at no extra
  cost.
- **None → 0.** Listing nothing in a dead week avoids spending picks on
  games that will not break out.

## Validation

Validation is **leave-one-snapshot-out (LOSO)**: the model is refit on 11
of the 12 practice snapshots and scored on the held-out one, repeated for
each snapshot, plus the public example. The scoring bar is 0.4 on practice
cases and 1.0 on the example.

| Case | LOSO score |
|------|-----------:|
| ex1  | 1.000 |
| p01  | 0.613 |
| p02  | 0.613 |
| p03  | 0.765 |
| p04  | 0.546 |
| p05  | 0.448 |
| p06  | 0.469 |
| p07  | 0.565 |
| p08  | 0.791 |
| p09  | 0.611 |
| p10  | 1.000 |
| p11  | 1.000 |
| p12  | 1.000 |

**LOSO total: 100/100 — all 13 cases pass.**

In-sample, using the final coefficients above (fitted on all 12 practice
snapshots), the total is also **100/100** (p08 0.786, p09 0.627; all other
cases as in the LOSO table). The model therefore reproduces its own
validation score when fitted on the full practice set, which is the
coefficient set shipped in the entry.

## What changed vs round 1, and why

Round 1 scored 92/100 on the dev set: only p06 failed, at 0.173. Round 3
makes three changes, each measured, not guessed:

1. **Week-kind rule 3 threshold 0.60 → 0.52.** p06 is a normal week with
   `R = 1.054` and `share_growing = 0.549`. Under round 1's 0.60 threshold
   it was misclassified as quiet, so only 2 games were listed and it
   scored 0.173. With the 0.52 threshold it is correctly classified as
   normal. Quiet weeks max out at a growing share of 0.471, so 0.52
   separates normal from quiet with margin on both sides. Under the new
   model p06 scores 0.469 with 7 picks.
2. **Normal-week list length 5 → 7.** Normal weeks have 4–8 breakouts;
   5 picks under-covered the typical count. p06 has 7 breakouts, and 7
   picks is what lifts it from 0.173 (2 picks, round 1) to 0.469
   (7 picks, new model).
3. **New features: spike / last-day / recency / trend signals and launch
   interactions** (launch × session, launch × favorites, launch × spike,
   launch × trend), **plus log-visits and the nonzero-days count.**
   Round 1 had no way to tell a genuine recent surge from a one-day burst,
   and no way to treat launches differently from established games. The
   new signals and interactions are what let the model separate those
   cases, and they contribute to the LOSO total rising from 92/100 to
   100/100.

## Honest limits

- **Late risers are unpredictable.** A game that is flat for the whole
  14-day window and only breaks out after the snapshot carries no signal
  in its history; no feature in this model can see it coming.
- **1-day launches are unpredictable.** A game with a single nonzero day
  has no trend, no recency, and no last-day comparison worth the name —
  its slope is forced to 0 and its trend is 0. The launch flag and its
  interactions give it a class-level boost, but its individual outcome
  is essentially a coin flip.
- **Thin margins on p05 and p06.** The LOSO scores on p05 (0.448) and
  p06 (0.469) sit just above the 0.4 practice bar. Both are normal weeks,
  so hidden normal weeks are the risk: a normal week slightly weaker than
  p05/p06 could fall below the bar even though the dev total is 100/100.
  The 0.52 threshold and the 7-pick normal list are exactly the defenses
  against that risk, and they are what the validation above measures —
  but the margin is thin, and it should not be overstated.
- **The model is fitted on 12 practice snapshots.** That is a small
  sample of weeks. The LOSO procedure guards against overfitting to any
  single week, but a hidden week with a regime the practice set never
  showed (e.g. a platform-wide event driving established games up while
  eligible games stay flat) would not be handled well by the week-kind
  rules as fitted.
