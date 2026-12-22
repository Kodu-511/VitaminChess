# v2.4 logs

The data behind [docs/report.md](../../../docs/report.md), from 22 December 2026 on an Intel Core i5-13420H with Windows 11
and Python 3.13. `python chess/vitaminchess/arena/experiments.py summary` prints the report's tables from these files.

- **`fixed-depth-*.csv`** and **`equal-time-*.csv`**: one row per search, 3 runs each, one search at a time.
- **`games-*.csv`**: one row per game, with the same columns as the [v2.2 logs](../v2.2). The engine named first plays white
  in the odd-numbered games. In `games-stockfish-*.csv` that is the default engine, against Stockfish 19 held to the rating
  in the file name.
- **`tactics-*.csv`**: one row per puzzle and engine, at 100 or 300 ms per move, on the puzzles in `bench/tactics.csv`.
- **Settings for the games:** 300 ms per move, seed 2001, 10 games at a time, openings from `bench/openings.csv`, a draw at
  200 plies.
