# Undervisited Radar — Methodology

## What it does

Given one snapshot of a game platform (a snapshot date and a list of games,
each with total visits, favorites, average session length, days since release,
and daily visits over the last 14 days — 7 on the public example), the program
outputs a ranked list of at most 10 game ids that are most likely to **break
out**: to reach 100,000 total visits within the next 30 days. Only games with
fewer than 25,000 visits are eligible.

## Why list length matters

The score is a discounted sum over the picks (weight `1 / log2(rank + 1)` for
each correct pick) divided by the same weights summed over ranks 1 through
`max(number of picks, number of breakouts)`, capped at 10 ranks. Two
consequences drive the design:

- Extra picks dilute the score, because each pick beyond the number of
  breakouts adds a term to the divisor. The list length must match the
  expected number of breakouts.
- An empty list scores 1 when nothing breaks out and 0 otherwise, and any
  pick scores 0 on a no-breakout week. No-breakout weeks are worth 10 of the
  100 hidden points and are only passed by an empty list, so the week-kind
  gate matters as much as the ranking.

## Per-game features

All features are computed from one game's own record. Daily visits are given
oldest first.

- **Nonzero days, N:** the count of days in the daily-visits window whose
  count is above zero. A game released fewer than 14 days before the snapshot
  has zeros for the days before its release.
- **Robust level L and robust slope S (Theil–Sen):** consider only the nonzero
  days. For every pair of nonzero days, an earlier day `a` and a later day
  `b`, compute `(ln(visits_b) − ln(visits_a)) / (b − a)`. S is the median of
  all those pair values. Then take, for each nonzero day, `ln(visits) − S ·
  index`, and take the median of those values, M. The robust level is
  `L = exp(M + S · last_index)`, where `last_index` is the window length
  minus 1 (13 for a 14-day window). With fewer than two nonzero days, S = 0
  and L = the largest daily count (0 when all daily counts are zero). A
  single-day spike moves only a minority of the pairs, so it cannot inflate
  the level or the slope the way a plain average or a least-squares fit does.
- **Slope trust rule:** if N < 8, S is set to 0. A slope fitted on fewer than
  8 nonzero days is noise; in practice it promoted two-day launches with huge
  but meaningless slopes to the top of the list. After that, S is clipped to
  [−0.5, 0.5].
- **Launch flag:** 1 when N ≤ 5, else 0. A launch has almost no usable growth
  history, so it is treated as its own category.
- **Favorites ratio F:** favorites / visits (0 when visits is 0).
- **Session length T:** the game's average session length in minutes.
- **Need D:** 100,000 − visits, the visits the game still has to gain in the
  next 30 days to break out.

Among eligible games in the 12 practice snapshots, the robust level is the
single strongest signal (correlation about 0.89 with the log of the actual
30-day gain; the top decile of level breaks out about 18% of the time versus
near zero below a level of about 400). Within high-level games, the robust
slope separates strongly (breakout rate about 13% for the top third of slopes
versus about 0.5% for the bottom third). Favorites ratio and session length
are weak but real staying-power signals. Days since release adds nothing once
level, slope, and the launch flag are in the model, so it is not used.

## The scoring formula

Let `A = log10(L + 1)`, `Flog = log10(max(F, 0.001))` (the floor handles games
with zero favorites), and `R` be the snapshot's median ratio (defined below;
the same number for every game in a snapshot).

Predicted log gain:

```
P = 1.2076 + 1.0107·A + 0.4457·S + 0.6549·A·S + 0.1540·Flog
    + 0.0333·(T/10) + 0.5317·launch − 0.2046·launch·A + 0.3501·R
```

Predicted 30-day gain `G = 10^P − 1`. Rank value `V = G / D`.

Eligible games are ranked by V from largest to smallest, ties broken by game
id in plain ascending string order. The coefficients come from an ordinary
least-squares fit of `log10(actual 30-day gain + 1)` on these features, fitted
on all eligible games of the 12 practice snapshots (2,315 games, 69
breakouts). The fit's R² is about 0.85.

Reading the terms:

- The level term (≈1.01 on log level) says the 30-day gain scales almost
  proportionally with the current robust daily rate.
- The slope terms say growth matters more the higher the level is: the
  interaction term (0.6549·A·S) is larger than the slope term alone, so a
  high-level game that is also growing fast ranks far above a high-level game
  that is flat.
- The launch terms say launches get a flat bonus (0.5317) but their level
  counts less (−0.2046·launch·A): launches with a moderate level sometimes
  explode, while launches with a very high level (robust level above roughly
  1,700) almost always fade. Only 18 of 334 practice launches broke out
  (5.4%).
- The R term (0.3501·R) shifts every game's predicted gain by a common factor
  within a snapshot. It barely affects the ranking inside a snapshot; it is
  kept because it was part of the fitted model and it carries the week-kind
  information into the predicted gain.
- Ranking by V (predicted gain divided by need) rather than by predicted gain
  alone matters a little, because a game with 24,000 visits needs only 76,000
  more visits while a game with 1,000 visits needs 99,000.

## Week-kind classification

Three platform features per snapshot:

- **Median ratio R:** for each eligible game, the mean of its last 7 daily
  counts divided by the mean of its first 7 daily counts, skipping games
  whose first-7 mean is zero. R is the median of those ratios across eligible
  games. (On a 7-day window the two halves are the same window, so every
  ratio is 1; that only affects the public example.)
- **Share growing:** the fraction of eligible games whose last-7 mean exceeds
  their first-7 mean.
- **Established drift E:** consider only games with visits ≥ 25,000. Sum
  their daily counts per day across those games. E = mean of the last 3 daily
  totals / mean of the first 3 daily totals − 1.

Rules, applied in order, first match wins:

1. If R < 0.95 and share growing < 0.52 → **no-breakout**.
2. Else if R > 1.19 and E > 0.18 → **viral**.
3. Else if R > 1.02 and share growing > 0.60 → **normal**.
4. Else if R < 0.95 or share growing < 0.52 → no-breakout if R < 0.95 and
   E < −0.05, otherwise **quiet**.
5. Else if R > 1.19 or E > 0.18 → **viral**.
6. Otherwise → **quiet**.

Practice values behind the thresholds: median ratio runs 0.88–0.93 on
no-breakout weeks, 0.97–0.99 on quiet weeks, 1.05–1.13 on normal weeks, and
1.26–1.33 on viral weeks; share growing runs 0.42–0.51, 0.53–0.55, 0.64–0.72,
and 0.84 in the same order; established drift runs −0.15 to −0.12, −0.02 to
+0.10, +0.02 to +0.13, and +0.23 to +0.57. The classifier is correct on all
12 practice snapshots, with the tightest margin on the no-breakout versus
quiet boundary (median ratio 0.93 versus 0.97, threshold 0.95).

## List lengths

- No-breakout week: **0 picks** (empty list — nothing else passes).
- Quiet week: **2 picks**.
- Normal week: **5 picks**.
- Viral week: **10 picks**.

The lengths match the expected breakout counts (quiet 2–4, normal 4–8,
viral 11–18, so more than 10). Quiet takes 2 rather than 3 because the
model's rank-1 pick is a breakout in all 3 practice quiet weeks under
leave-one-snapshot-out evaluation, and with 2 picks a rank-1 hit scores 0.61
against 2 breakouts (0.47 against 3), while a third pick only dilutes the
divisor. Viral takes all 10 because the divisor is capped at 10 ranks, so a
tenth pick can only add. Normal takes 5, the middle of its range.

No second gate on the predicted values is added. In the practice data the
best predicted gain-over-need ratio on no-breakout weeks (0.49–0.74) overlaps
the best ratio on breakout weeks (0.68–1.90), so no threshold on predicted
gain can separate them. The platform signals above are the only gate.

## Validation

Leave-one-snapshot-out evaluation (coefficients fitted on 11 snapshots,
tested on the held-out one — the honest estimate, not the in-sample fit).
Bar is 0.4 for the practice snapshots and 1.0 for the example.

| Snapshot | True kind | Breakouts | Picks | Score |
|---|---|---|---|---|
| ex1 | (example) | 1 | 1 | 1.000 |
| p01 | quiet | 2 | 2 | 0.613 |
| p02 | quiet | 2 | 2 | 0.613 |
| p03 | quiet | 3 | 2 | 0.765 |
| p04 | normal | 5 | 5 | 0.553 |
| p05 | normal | 4 | 5 | 0.553 |
| p06 | normal | 7 | 5 | 0.173 |
| p07 | viral | 15 | 10 | 0.533 |
| p08 | viral | 14 | 10 | 0.773 |
| p09 | viral | 16 | 10 | 0.640 |
| p10 | no-breakout | 0 | 0 | 1.000 |
| p11 | no-breakout | 0 | 0 | 1.000 |
| p12 | no-breakout | 0 | 0 | 1.000 |

Total dev score 9.22 out of 13; total dev points 92 out of 100 (4 points for
the example, 8 for each of the 12 practice snapshots). The kind classifier is
12/12 on practice. Sensitivity: quiet 3 picks with normal 6 picks also gives
88 of 96 practice points, so the length choice is worth a few hundredths, not
the pass/fail outcome; viral 9 picks scores slightly below viral 10.

## Honest limits

- **p06 is the only practice failure** (normal, 0.173, 1 hit in the top 5).
  Three of its seven breakouts are launches with 1–5 days of history whose
  gains (110,000–166,000) carry no usable signal, one is a late riser (robust
  level 585, slope 0.013, gain 154,000), and the model's top pick is an 8-day
  game whose slope is inflated by a late spike (gain only 4,500). Expect
  roughly one normal week in three to fail this way.
- **Late risers are unpredictable by construction:** games flat at the
  snapshot that start rising only inside the 30 days after it. No snapshot
  feature can catch them; this model does not try.
- **Launches remain a lottery** even after the launch penalty: the
  highest-level launches usually fade, but individual launches explode
  without warning.
- **Kind misclassification is the largest avoidable risk on hidden tests.**
  The margins are widest for viral (median ratio gap 1.13–1.26) and tightest
  for no-breakout versus quiet (0.93 versus 0.97). A viral week misread as
  normal still scores around 0.5 with 5 good picks; a quiet week misread as
  no-breakout scores 0, and a no-breakout week misread as quiet also scores 0.
- **Do not overfit further.** The coefficients rest on 69 breakouts in 12
  snapshots; the leave-one-snapshot-out result equals the in-sample result,
  which is the main evidence the rule is not overfit, but the sample is small
  and hidden weeks will differ.

## Approaches tried and rejected

- Flat projection (last-3-days average × 30): 4 of 100 dev points. Breakouts
  need roughly 5× their current daily rate, so a flat projection never
  reaches the threshold.
- Geometric growth projection (recent rate grown at the estimated daily growth
  rate, capped): about 28 of 100 with adaptive lengths. Single-day spikes at
  the end of the window inflate both the rate and the growth estimate.
- Logistic regression on the same features: 56 of 96 practice points under
  leave-one-snapshot-out, versus 88 for the gain regression. The binary label
  discards how far above or below the threshold a game lands.
- Sustained level defined as the median of the last 7 nonzero days instead of
  the Theil–Sen level: 72–82 of 96, worse than the Theil–Sen level's 88.
- Requiring 10+ nonzero days before trusting the slope: loses p02, 80 of 96.
- Launch × favorites and launch × session interactions: no material change,
  rejected for simplicity.
- A predicted-ratio threshold as a second empty-list gate: rejected — the
  ratios overlap (see "List lengths" above).
