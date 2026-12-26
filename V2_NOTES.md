# VitaminChess 2.x: the final notes

This page sums up the whole 2.x series, v2.0 to v2.9.3, for someone new to the project. The 2.x versions were made from 21 to 25
December 2026 for the course AI-211. The series is finished and its engine is frozen.

VitaminChess is a chess engine written in Python, with a board to play against it. The 2.x series uses classic search and machine
learning, but no neural networks.

**In one line:** 2.x started from a hobby engine with six known bugs that looked 3 half-moves ahead, and ended with a tested engine
that looks 6 to 7 half-moves ahead in 0.3 seconds and measures about 2120 on Stockfish's scale.

## Start and end

| | Start: v1.0 (Legacy) | End: v2.9.3 |
|---|---|---|
| Rules | six known bugs, such as black never capturing en passant | all six fixed, checked against published position counts |
| Search | alpha-beta, always 3 half-moves deep | alpha-beta with position memory and pruning, depth set by the time limit |
| Evaluation | material and square bonuses, written by hand | weights learned from positions scored by Stockfish |
| Rating | never measured, "around 400" was a guess | 2120 (95% range 2088 to 2154), from 1,400 games |
| Automated tests | none | 462 |
| Choice of opponent | one engine | random, minimax, alphabeta and fast |

The v1.0 guess and the v2.9 rating are not on the same scale, so the difference between them is not a measured gain. The first
measured rating is the 1456 of v2.4.

## Major changes, version by version

A half-move is one move by one side. Elo differences here come from the engine playing itself, at 300 ms per move.

| Version | What changed | What it gave |
|---|---|---|
| v2.0 | All six bugs fixed, underpromotion and the draw rules added, code split into parts | correct rules |
| v2.1 | One search interface for all engines, a match runner and a benchmark | a way to measure changes |
| v2.2 | Move ordering, quiescence search and tapered tables | +315, +424 and +166 Elo |
| v2.3 | 803 weights learned from who won 67,396 Lichess games | better predictions, no gain in play |
| v2.4 | The experiments, 500 puzzles and the first Stockfish rating | 1456, and the first full report |
| v2.5 | Moves found 4 to 5 times faster, position memory, more pruning, a time limit that holds | +377 Elo against v2.4.2 |
| v2.6 | Pawn structure on by default, test tools at full speed on Windows | +44 Elo from pawn structure |
| v2.7 | Five kinds of models trained on Stockfish's scores and compared | the model used in v2.8 |
| v2.8 | The `fast` engine, with learned weights | 92 wins, 6 draws and 2 losses against v2.6.4 |
| v2.9 | The engine frozen, a fixed benchmark, a larger rating test | the final rating |

What the search terms mean:

- **Move ordering** tries the most promising moves first, so more of the others can be skipped.
- **Quiescence search** follows captures to the end, so the engine does not stop halfway through a trade.
- **Tapered tables** give each piece different square bonuses in the middlegame and the endgame.
- **Position memory** (a transposition table) reuses results when different move orders reach the same position.

The Elo differences cannot be added up. Matches between versions of the same engine usually exaggerate the gain.

## Benchmarks

### Rating

Stockfish 19 was held to fixed levels and played at 300 ms per move. The rating is the one that fits the results best. It is on
Stockfish's scale, and it is not a chess.com or FIDE rating.

| Version | Games | Levels played | Rating | 95% range |
|---|---|---|---|---|
| v2.4 | 150 | 1320 to 1700 | 1456 | 1396 to 1517 |
| v2.5 | 500 | 1320 to 2100 | 1553 | 1515 to 1593 |
| v2.6 | 250 | 1320 to 2100 | 1740 | 1685 to 1794 |
| v2.8 | 250 | 1320 to 2100 | 2076 | 2016 to 2145 |
| v2.9 | 1,000 | 1320 to 2100 | 2010 | 1978 to 2041 |
| v2.8 | 350 | 1320 to 2500 | 2173 | 2114 to 2231 |
| **v2.9** | **1,400** | **1320 to 2500** | **2120** | **2088 to 2154** |

How to read this table:

- **Compare rows with the same levels only.** The fairest comparison is v2.6 at 1740 with v2.9 at 2010.
- **v2.5 is probably rated too low.** Windows was slowing the engine down during those games. Much of the step to v2.6 is likely the
  computer running at full speed, not a better engine.
- **v2.8 and v2.9 play exactly the same.** v2.9 played four times as many games, so its numbers replace those of v2.8.
- **The real uncertainty is larger than the ranges.** Taken alone, the seven levels give ratings between 1872 and 2367.

The final test, 200 games per level:

| Stockfish level | Wins | Draws | Losses | Score |
|---|---|---|---|---|
| 1320 | 191 | 2 | 7 | 96.0% |
| 1500 | 183 | 2 | 15 | 92.0% |
| 1700 | 149 | 12 | 39 | 77.5% |
| 1900 | 119 | 18 | 63 | 64.0% |
| 2100 | 84 | 40 | 76 | 52.0% |
| 2300 | 69 | 30 | 101 | 42.0% |
| 2500 | 46 | 35 | 119 | 31.8% |

### Depth and puzzles

Both at 300 ms per move. The depth is the mean over 25 openings. The puzzles are the same 500 from Lichess, and one counts as solved
only if every move is right.

| Version | Mean depth, in half-moves | Puzzles solved |
|---|---|---|
| v2.4 | 2.0 | 281 (56.2%) |
| v2.5 | 3.2 | 343 (68.6%) |
| v2.8 | 6.5 | 407 (81.4%) |
| v2.9 | 6.5 | 412 (82.4%) |

v2.6 and v2.7 were not measured on these. v2.8 and v2.9 are the same engine, so 407 and 412 show how much a timed test varies.

### Pruning

Positions searched at depth 3, over 10 test positions. All three pick moves with the same value.

| Search | Positions searched | Compared with minimax |
|---|---|---|
| minimax | 222,593 | |
| alpha-beta | 37,680 | 5.9 times fewer |
| alpha-beta with move ordering | 8,500 | 26 times fewer |

## What we learned

1. **Looking deeper gave the most strength.** Faster code and more pruning raised the depth at 300 ms from 2.0 to 6.5 half-moves.
2. **Good predictions do not always mean good play.** The v2.3 weights, learned from who won human games, predicted results better
   than the handwritten ones and still scored -7 ± 31 Elo in 400 games.
3. **The training data mattered.** The v2.8 weights learned from Stockfish's scores and from pairs of pieces. They beat the
   handwritten weights by 147 ± 48 Elo in the same engine.
4. **The most accurate model was too slow.** Boosted trees had the lowest error, but would have slowed the search at least 22 times.
5. **Some sensible ideas did not help.** Mobility and king safety showed no clear gain, in v2.2 or again in v2.6. Both are off.
6. **The test setup can change the result.** Windows slowed programs in the background to about a quarter of their speed, which
   affected the v2.5 rating. The test tools prevent this since v2.6.

## Known limits

- The rating depends on which Stockfish levels are played and on the speed of the computer.
- The search parts of `fast` were not tested one by one, so the gain of each is not known.
- `fast` always promotes to a queen when it picks a move. The game itself supports every promotion.
- Two ideas were left untried: tuning the search settings of `fast` with matches, and training on about 634,000 more positions.
- The engine has not played the chess.com bots, so it has no chess.com rating.

## Try it

Setup is in the [README](README.md#requirements-and-setup). To play the engine at the strength it was rated at:

```bash
python chess/vitaminchess/ui/ChessMain.py --time-ms 300 --depth 40
```

## Where the details are

| File | What is in it |
|---|---|
| [docs/report.md](docs/report.md) | the full report, with the method and every result |
| [docs/benchmark.md](docs/benchmark.md) | the fixed test for comparing later versions |
| [docs/heuristics.md](docs/heuristics.md) | every search and evaluation part, with its matches |
| [docs/learning.md](docs/learning.md) | the training data and the models |
| [bench/logs](bench/logs) | the 10,640 saved games, with puzzle and speed results |
| [RELEASE_NOTES.md](RELEASE_NOTES.md) | short notes for every version |
| [Releases](https://github.com/Kodu-511/VitaminChess/releases) | the source of each release as a zip |
