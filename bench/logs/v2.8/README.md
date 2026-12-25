# v2.8 logs

From 25 December 2026 on an Intel Core i5-13420H with Windows 11 and Python 3.13, on mains power. 300 ms per move, 10 games at a time,
openings from `bench/openings.csv`, a draw at 200 plies.

| Log | First player | Second player | Seed | Stops early |
|---|---|---|---|---|
| `games-fast-against-alphabeta.csv` | `fast` with handwritten weights | `alphabeta` | 2802 | yes |
| `games-fitted-against-handwritten.csv` | `fast` with `pawns,fitted` | `fast` with `pawns` | 2803 | yes |
| `games-shapes-against-fitted.csv` | `fast` with `shapes` | `fast` with `pawns,fitted` | 2804 | yes |
| `games-shapes-against-handwritten.csv` | `fast` with `shapes` | `fast` with `pawns` | 2807 | no |
| `games-fast-against-v2.6.csv` | v2.8 | v2.6.4 | 2801 | no |
| `games-probe-stockfish-*.csv` | `fast` with `shapes` | Stockfish 19 at 2100 and 2300 | 2805 | no |
| `games-stockfish-*.csv` | v2.8 | Stockfish 19 at seven levels | 2001 | no |

The probe games were a first look and are not part of the rating. After them, one change went in: the quiescence search checks the
clock too. `tactics-*.csv` are the 500 puzzles and `equal-time-*.csv` the depths reached on the 25 openings.
