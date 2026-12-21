# v2.2 logs

The raw data behind [docs/heuristics.md](../../../docs/heuristics.md): 1,300 games and six benchmark runs, played on
21 and 22 December 2026 on an Intel Core i5-13420H with Windows 11 and Python 3.13.

- **`*-games-*.csv`** has one row per game: the heuristics of each side, the result, how the game ended, its length, the
  average time per move, the starting position and every move.
- **`*-benchmark.csv`** has one row per search on the positions in `bench/positions.csv`, at depths 3 and 4.
- **Settings for every match:** alpha-beta on both sides, seed 1, 10 games at a time, openings from
  `bench/openings.csv`, and a draw at 200 plies. Each side had 300 ms per move, except in
  `v2.2.2-games-quiescence-depth-2.csv`, where both sides searched to depth 2 with no time limit.
- The heuristic under test plays white in the odd-numbered games and black in the even-numbered ones.
