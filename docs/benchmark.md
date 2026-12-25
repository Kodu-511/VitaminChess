# The fixed benchmark

v2.9 is the last version with classic search and machine learning. This page fixes the test it was rated with, so that later
versions can be compared with it. The settings were committed before the v2.9 matches were played, and the results were added after.

## What is frozen

- **The engine:** `fast` with its default heuristics, the same engine as v2.8. Commit `73f84bd` holds it, and
  `version:73f84bd` plays it as an opponent.
- **A check:** at depth 5 the engine always visits the same number of positions. `test_the_classic_engine_is_frozen` compares the move,
  score and count on the 10 benchmark positions, so any change to the engine shows up on any computer.
- **The settings:** `V2_9` in [`experiments.py`](../chess/vitaminchess/arena/experiments.py). A later version gets its own entry
  with the same values.

## The tests

| Test | Setup | Result |
|---|---|---|
| Rating | Stockfish 19 held to 1320, 1500, 1700, 1900, 2100, 2300 and 2500, 200 games each | rating with 95% range |
| Against the frozen engine | 200 games against `version:73f84bd` | Elo difference with 95% margin |
| Puzzles | the 500 Lichess puzzles in `bench/tactics.csv`, at 100 and 300 ms per move | puzzles solved |
| Depth and speed | the 25 openings, 3 runs, 300 and 1000 ms, one search at a time | mean depth, positions per second |

| Setting | Value |
|---|---|
| Time | 300 ms per move for both players, one thread each |
| Openings | the 25 in `bench/openings.csv`, each with both colours |
| Seed | 2001 for the rating, 2901 against the frozen engine |
| Draws | threefold repetition, fifty-move rule, stalemate, insufficient material, or 200 plies |
| Stockfish | version 19, `UCI_LimitStrength` on, 1 thread, 16 MB hash |
| At the same time | 10 games |
| Computer | Intel Core i5-13420H, Windows 11, mains power, Python 3.13 |

These are the v2.8 settings with 200 games per level and not 50.

## The numbers to compare with

| Test | v2.9 |
|---|---|
| **Rating, all seven levels** | **2120 (2088 to 2154)** |
| Rating, levels 1320 to 2100 | 2010 (1978 to 2041) |
| Score against 1320, 1500, 1700, 1900, 2100, 2300, 2500 | 96.0, 92.0, 77.5, 64.0, 52.0, 42.0, 31.8% |
| Against the frozen engine | 68 wins, 65 draws, 67 losses: +2 ± 40 |
| Puzzles | 412 at 300 ms, 360 at 100 ms |
| Mean depth | 6.49 at 300 ms, 8.40 at 1000 ms |
| Positions per second | 77,272 at 300 ms, 76,197 at 1000 ms |

The levels do not agree well with each other ([report](report.md#412-the-final-rating-v29)), so compare the scores at each level too,
and not only the rating.

## Rules for comparing

1. **Compare the same levels only.** The rating changes with the levels that are used. v2.8 measured 2173 on all seven levels and
   2076 on the five that v2.5 and v2.6 used.
2. **Do not change the levels in the main number.** If a later version wins almost every game, add higher levels and give that
   rating as a second number.
3. **On another computer, rate the frozen engine again first.** Every timed result depends on the speed of the computer. The depth
   and speed test shows whether two computers are alike.
4. **Check the time used.** Both players should average 270 to 305 ms per move. If not, the run does not count.
5. **Do not stop early,** and do not add games after seeing the result.

The match of v2.9 against the frozen engine is the same engine on both sides. It ended at 50.2%, which shows that the match runner treats both sides alike.

## Run it

Needs Stockfish 19 under `data/stockfish`, or its path in `STOCKFISH_PATH`.

```bash
python chess/vitaminchess/arena/experiments.py --release v2.9 equal-time tactics stockfish matches summary
```

Finished logs in `bench/logs/v2.9` are skipped. The rating is on Stockfish's scale at 300 ms per move. It is not a chess.com or
FIDE rating.
