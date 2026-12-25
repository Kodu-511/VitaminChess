# v2.5 logs

The data behind the v2.5 parts of [docs/heuristics.md](../../../docs/heuristics.md#search-heuristics-v25), from 25 December 2026 on
an Intel Core i5-13420H with Windows 11 and Python 3.13.
`python chess/vitaminchess/arena/experiments.py --release v2.5 summary` prints the tables. The columns are the same as in the
[v2.4 logs](../v2.4).

- **`fixed-depth-*.csv`** and **`equal-time-*.csv`**: `before` is the v2.4 heuristics on the faster v2.5 code, `table` adds
  `table` and `pvs`, and `default` adds `null_move`, `late_moves` and `leaf_pruning`.
- **`games-pruning-on-against-off.csv`**, **`games-v2.5-against-v2.4.csv`** and **`games-stockfish-*.csv`**: the second round. The
  engine named first plays white in the odd-numbered games.
- **`slow-cpu/`**: the first round of the same matches, played while the battery was charging from 18%. It was set aside because the
  processor ran slowly, but the second round was slowed too, so the rating uses both.
- **`games-v2.4-stockfish-*.csv`**: v2.4.2 against the same Stockfish levels, played right after the second round.
- **`tactics-*.csv`**: the puzzles in `bench/tactics.csv`, with the v2.4 heuristics and with the full set.
- **`early-stop-*.csv`**: the matches that decided each step, stopped as soon as the result was clear (seeds 2501 to 2503). The
  laptop lost power about 40 seconds before the end of `early-stop-pruning.csv`, which slowed both sides.
- **`speed/`**: v2.4 and v2.5.2 measured back to back, one search at a time, and v2.5 at 300 ms on a cooler laptop.
- **Settings for the games:** 300 ms per move, 10 games at a time, openings from `bench/openings.csv`, a draw at 200 plies. The
  seed is 2001, or 2504 for `games-pruning-on-against-off.csv`.
