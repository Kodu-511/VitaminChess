# Heuristics

Each heuristic has a definition, a switch and a before/after measurement. All numbers come from
[`weights.json`](../chess/vitaminchess/eval/weights.json).

Turn them on and off with `--heuristics` in the app and the benchmark, and `--heuristics-a` / `--heuristics-b` in
the match runner. The value is `all`, `none`, `default`, or a list of names. To leave one out of the default set,
write `--heuristics=-ordering` (the `=` is needed because of the minus sign).

## How they are measured

- **Fixed depth:** the 10 positions in `bench/positions.csv`, one run each, nodes and time added up.
- **Equal time:** 100 games of alpha-beta against itself, heuristic on against off, 300 ms per move. The games use
  the 25 openings in `bench/openings.csv`, each played with both colours, twice. Seed 1, 10 games at a time. A game
  that reaches 200 plies counts as a draw.
- **Elo difference** comes from the match score and is shown with its 95% margin. It compares the two versions with
  each other. It is not a chess.com rating.
- Machine: Intel Core i5-13420H, Windows 11, Python 3.13.

Timed games depend on the speed of the computer, so a rerun will not give exactly the same games.

## Move ordering (`ordering`, v2.2.1)

Alpha-beta skips more lines when it sees the best move first. This heuristic sorts the moves before searching them:

1. **Captures and promotions, by MVV-LVA:** the most valuable victim first, then the least valuable attacker.
   The score is `10 * (victim + promotion gain) - attacker`.
2. **Killer moves:** the last two quiet moves that caused a cutoff at the same distance from the root.
3. **History:** other quiet moves, by the sum of depth squared over the cutoffs they caused in this search.

It changes the speed and never the root value. Every benchmark position gave the same value with it on and off.

| Fixed depth | Nodes before | Nodes after | Time before | Time after |
|---|---|---|---|---|
| Depth 3 | 37,680 | 8,500 | 10.0 s | 1.9 s |
| Depth 4 | 574,287 | 33,682 | 172.3 s | 7.9 s |

| Equal time, on against off | Wins | Draws | Losses | Elo difference |
|---|---|---|---|---|
| `ordering` against `none` | 82 | 8 | 10 | +315 ± 90 |

Reproduce:

```bash
python chess/vitaminchess/arena/benchmark.py --engines alphabeta --depths 3,4 --heuristics none --heuristics ordering
python chess/vitaminchess/arena/match.py alphabeta alphabeta --heuristics-a ordering --heuristics-b none --games 100 --depth 30 --time-ms 300 --positions bench/openings.csv --jobs 10
```
