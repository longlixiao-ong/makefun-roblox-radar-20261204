[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/longlixiao-ong/makefun-roblox-radar-20261204/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/longlixiao-ong/makefun-roblox-radar-20261204/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

# Roblox Breakout Radar

An entry for the [make.fun "Undervisited Radar: Rank the Next Roblox Breakout" bounty](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4).

Given one snapshot of Roblox games (total visits, favorites, session
length, days since release, and 14 days of daily visits), it ranks the
under-25,000-visit games most likely to pass 100,000 total visits within
the next 30 days.

## How it works

For each eligible game the program fits a log-linear trend to its daily
visits and projects the next 30 days under that trend, with the growth
rate itself decaying a little each day. Projected 30-day volume divided
by the visits still needed to reach 100,000 is the coverage score.

Four adjustments, all fitted on the 13 public examples:

- **Shrinkage:** a slope fitted from only a few days of history is
  noisy, so it is pulled toward a small positive prior — and capped,
  so a two-day launch cannot fake explosive growth.
- **Retention:** favorites share and average session length nudge the
  score up a little (staying power is a weak but real signal).
- **Spike penalties:** a game whose biggest day towers over its fitted
  trend had a one-day spike; a game whose last day is far below its
  recent maximum already peaked and is fading. Both are cut hard.
- **Week gate:** the platform-wide drift (total daily visits, last day
  vs first day) tells the week type. Below the gate the answer is an
  empty list — worth 1 point on a no-breakout week, while any pick
  scores 0. The pick count also follows the week: 2 on a quiet week,
  5 on a normal week, 10 on a viral week, because extra picks only
  dilute the score when few games break out.

Single-day games score 0: with no trend to fit, their future is
invisible in the snapshot.

## Usage

```sh
python3 main.py <snapshot.json> <answer.json>
```

With no arguments it mirrors the first `*.in` file under `/input` to
`/output`. The answer is `{"ranked": ["g123", ...]}`.

## Local results (public examples, official checker)

| case | score | case | score |
| ---- | ----- | ---- | ----- |
| ex1  | 1.000 | p07  | 0.669 |
| p01  | 0.613 | p08  | 0.860 |
| p02  | 0.613 | p09  | 0.739 |
| p03  | 0.765 | p10  | 1.000 |
| p04  | 0.616 | p11  | 1.000 |
| p05  | 0.553 | p12  | 1.000 |
| p06  | 0.637 |      |       |

Total NDCG 9.56; **100 of 100 dev points (13 of 13 cases pass)**.
Each case runs in ~0.05 s, far inside the 2 s cap. Output is fully
deterministic (no randomness, ties broken by game id).

## License

MIT. See [LICENSE](LICENSE).
