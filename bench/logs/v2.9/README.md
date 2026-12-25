# v2.9 logs

From 25 December 2026 on an Intel Core i5-13420H with Windows 11 and Python 3.13, on mains power. The settings are in
[`docs/benchmark.md`](../../../docs/benchmark.md).

| Log | What it is | Seed |
|---|---|---|
| `games-stockfish-*.csv` | v2.9 against Stockfish 19 at seven levels, 200 games each | 2001 |
| `games-against-frozen.csv` | v2.9 against the frozen copy of the same engine, 200 games | 2901 |
| `tactics-*.csv` | the 500 puzzles at 100 and 300 ms per move | 2001 |
| `equal-time-*.csv` | the depth reached on the 25 openings at 300 and 1000 ms | none |

The match against the frozen engine was started twice. The first time the runner used the wrong engine of that version, so those
23 games are not here.
