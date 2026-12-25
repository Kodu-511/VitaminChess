# v2.6 logs

From 25 December 2026 on an Intel Core i5-13420H with Windows 11 and Python 3.13.

## The switched-off heuristics again
Each match is the default set of v2.6.1 with the named switches added, against that default set.

300 ms per move, 10 games at a time, openings from `bench/openings.csv`, a draw at 200 plies. The first six matches stop as soon as
the result is clear (`--sprt 0 30`, at most 400 games). The engine with the switches plays white in the odd-numbered games.

| Log | Switches added | Seed | Wins | Draws | Losses | Elo difference | Verdict |
|---|---|---|---|---|---|---|---|
| `games-pawns.csv` | `pawns` | 2601 | 88 | 44 | 52 | +69 ± 44 | stronger |
| `games-mobility.csv` | `mobility` | 2602 | 159 | 82 | 159 | 0 ± 30 | none |
| `games-king-safety.csv` | `king_safety` | 2603 | 109 | 56 | 127 | -21 ± 36 | not stronger |
| `games-tuned-tables.csv` | `tuned` | 2604 | 53 | 7 | 78 | -64 ± 57 | not stronger |
| `games-handwritten-terms.csv` | `pawns`, `mobility`, `king_safety` | 2605 | 165 | 81 | 154 | +10 ± 30 | none |
| `games-all-tuned.csv` | `pawns`, `mobility`, `king_safety`, `tuned` | 2606 | 160 | 49 | 175 | -14 ± 32 | not stronger |
| `games-pawns-again.csv` | `pawns` | 2607 | 190 | 70 | 140 | +44 ± 31 | played in full |

A match that stops early tends to overstate the difference, so the last row is the better number for `pawns`. With six tries, one
lucky win is likely enough that `pawns` had to win this second match before it was switched on by default (v2.6.2).

## Rating

`games-stockfish-*.csv`: v2.6 with its default set against Stockfish 19 held to that rating, 50 games each with seed 2001 and the
settings above, without early stopping. The rating that fits best is 1740 (95% range 1685 to 1794).
