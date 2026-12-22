# The v2.4 experiments: plan

This page was written and committed before any of these experiments were run. It fixes what is measured, how, and with
which settings. The results are in the [report](report.md).

**Not all of it was run.** Section 5 of the report lists what was cut and why. The script holds the settings that were used.

Everything is in one script, [`experiments.py`](../chess/vitaminchess/arena/experiments.py):

```bash
python chess/vitaminchess/arena/experiments.py fixed-depth equal-time matches tactics stockfish
python chess/vitaminchess/arena/experiments.py summary
```

The first command writes the logs to `bench/logs/v2.4` and skips the ones that are already there. The second prints every
table from the logs.

## Fixed settings

| | |
|---|---|
| Computer | Intel Core i5-13420H (8 cores, 12 threads), Windows 11 |
| Software | Python 3.13, no compiled extensions, one thread per engine |
| Start positions | the 25 openings in `bench/openings.csv`, each played with both colours |
| Time per move | 300 ms in every match |
| Seed | 2001, different for every game and side. It shuffles the root moves, which breaks ties |
| Game length limit | a draw after 200 plies, counted from the start position |
| Other endings | checkmate, stalemate, threefold repetition, fifty-move rule, insufficient material. Nobody resigns |
| Games at the same time | 10, each in its own process |

Timed games depend on the speed of the computer, so a rerun will not repeat them move for move. Fixed-depth node counts
do repeat exactly.

## The engines

| Name | Search | Heuristics |
|---|---|---|
| random | any legal move | none |
| minimax | unpruned, depth-limited depth-first search | none |
| baseline | alpha-beta | none: material and one table per piece |
| default | alpha-beta | ordering, quiescence, tapered |
| learned | alpha-beta | all handwritten terms, with the weights learned in v2.3 |

## What is measured

| Experiment | Setup | Recorded |
|---|---|---|
| Fixed depth | 10 positions, depths 1 to 5 (minimax to 3), 3 runs, one search at a time | nodes, cutoffs, time, root value |
| Equal time | 25 openings, 300 and 1000 ms, 3 runs, one search at a time | depth finished, nodes per second |
| Steps | each engine against the one before it, 100 or 200 games | wins, draws, losses |
| Ablations | the default engine and the full set, each with one part removed, against the complete one, 200 games each | wins, draws, losses |
| Tactics | 500 Lichess puzzles, 100 in each of five rating bands from 600 to 2600, at 100, 300 and 1000 ms | puzzles solved |
| Stockfish | the default engine against Stockfish held to 1320, 1500, 1700 and 1900, 100 games each | wins, draws, losses, rating |

- **Root values:** minimax, baseline and baseline with ordering must give the same value for every position and depth.
  Different moves with equal values are ties, not errors.
- **Variation:** 50 games play every opening once with both colours. That is one trial, so a 200-game match is four
  trials. The tables give the mean and standard deviation over trials, and the Elo difference with its 95% margin.
- **Learned against default:** not played again. The engine has not changed since the 400 games in
  [learning.md](learning.md).
- **Puzzles:** picked from the Lichess puzzle database (CC0) by a hash of the puzzle id, among those with at least 1,000
  plays, a popularity of 90 or more and a rating deviation of 80 or less. A puzzle counts as solved when the engine finds
  every move. Any checkmate counts.
- **Rating:** the one that makes the results against all four levels most likely, with a 95% range from resampling the
  games. It is on the scale Stockfish uses for `UCI_Elo`, at 300 ms per move. It is not a chess.com or FIDE rating.
  Stockfish's choices are random when it is held to a rating, and it takes no seed.
