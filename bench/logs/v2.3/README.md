# v2.3 logs

The games behind [docs/learning.md](../../../docs/learning.md), played on 22 December 2026 on an Intel Core i5-13420H
with Windows 11 and Python 3.13. The columns are the same as in the [v2.2 logs](../v2.2).

- **`v2.3.2-games-strength-*.csv`**: 200 games for each version of the tuned weights against the v2.2 default engine.
  The number is the strength the weights were fitted with. The tuned side plays white in the odd-numbered games.
- **`v2.3.3-games-*.csv`**: the final matches, 400 games each: the tuned weights with all terms against the v2.2 default
  engine, and against the same terms with the handwritten weights.
- **`v2.3.3-benchmark.csv`**: one row per search on `bench/positions.csv`, at depths 3 and 4.
- **Settings:** 300 ms per move, seed 101 (v2.3.2) or 1001 (v2.3.3), 10 games at a time, openings from `bench/openings.csv`, a draw at 200 plies.
