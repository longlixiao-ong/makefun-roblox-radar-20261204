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

For each eligible game the program fits a log-linear trend to its last
10 daily visit counts and projects the next 30 days under that trend
(daily growth capped at 0.14, so raw exponentials cannot explode). The
projected 30-day volume divided by the visits still needed to reach
100,000 is the coverage score; only games with coverage >= 2.0 are
listed, best first, at most 10.

Three adjustments, all fitted on the 13 public examples:

- **Retention:** favorites share and average session length nudge the
  score up or down (staying power).
- **Spike decay:** a game whose biggest day towers over its last three
  days and happened at least two days ago had one spike that is already
  fading; its score is cut by 70%.
- **Empty week:** when the established games (25,000+ visits) drift down
  across the snapshot and almost no game looks strong, the week is a
  no-breakout week and the program answers with an empty list (which
  scores 1 there, while any pick scores 0).

## Usage

```sh
python3 main.py <snapshot.json> <answer.json>
```

With no arguments it mirrors the first `*.in` file under `/input` to
`/output`. The answer is `{"ranked": ["g123", ...]}`.

## Local results (public examples)

| case | score | case | score |
| ---- | ----- | ---- | ----- |
| ex1  | 1.000 | p07  | 0.498 |
| p01  | 0.339 | p08  | 0.434 |
| p02  | 0.613 | p09  | 0.278 |
| p03  | 0.765 | p10  | 1.000 |
| p04  | 0.655 | p11  | 1.000 |
| p05  | 0.413 | p12  | 1.000 |
| p06  | 0.448 |      |       |

Total NDCG 8.44; 84 of 100 dev points (11 of 13 cases pass the 0.4 bar).
Each case runs in ~0.04 s, far inside the 2 s cap. Output is fully
deterministic (no randomness, ties broken by game id).

## License

MIT. See [LICENSE](LICENSE).
