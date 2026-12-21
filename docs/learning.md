# Learning the evaluation weights

The v2.2 weights were written by hand. v2.3 learns them from real games with **Texel tuning**: logistic regression that
predicts the result of a game from the evaluation of a position in it.

## The data (v2.3.1)

| | |
|---|---|
| Source | [Lichess database](https://database.lichess.org/), standard rated games, December 2013 |
| Licence | CC0 (public domain) |
| File | `lichess_db_standard_rated_2013-12.pgn.zst`, 578,262 games, checked against Lichess's SHA-256 |
| Record | [`bench/learning/dataset.json`](../bench/learning/dataset.json): filters, counts and checksums |

**1. Pick the games.** Each game is kept or dropped by its headers and length. The filters are tried in this order:

| Dropped because | Games |
|---|---|
| It did not end normally (time forfeit, abandoned) | 194,538 |
| Less than 3 minutes on the starting clock, or no clock | 84,750 |
| A player is rated under 1600 | 195,605 |
| The ratings are more than 200 apart | 13,325 |
| Fewer than 30 plies | 5,521 |
| **Kept** | **84,523** |

These filters keep games where the position says something about the result.

**2. Split by game, before taking any position.** A hash of the game id decides: 80% train, 10% validation, 10% test.
Positions from one game are alike, so splitting by position would leak answers into the test set.

**3. Take quiet positions.** Up to 10 per game, in random order seeded by the game id, never from the first 12 plies.
A position is quiet when the side to move is not in check and quiescence search gives exactly the static score, so no
capture or queen promotion improves it. The evaluator does not see captures coming, so other positions would teach it
the wrong thing.

**4. Drop repeats.** A board already used in this split or an earlier one is skipped, so no test position was trained on.

| Split | Games | Quiet positions | White won | Drawn | Black won |
|---|---|---|---|---|---|
| Train | 67,396 | 662,249 | 32,663 | 3,700 | 31,033 |
| Validation | 8,669 | 84,442 | 4,306 | 447 | 3,916 |
| Test | 8,458 | 82,139 | 4,196 | 470 | 3,792 |

Each row of the CSV files has the game id, the ply, the position as a FEN and the result for white (1, 0.5 or 0).
Player names are not kept.

The project's own rules replayed all 84,523 games without one illegal move, which is a good extra test of move
generation.

Rebuild it (a 92 MB download, then about 10 minutes):

```bash
pip install -r requirements-learning.txt
python chess/vitaminchess/learning/dataset.py
```

The files go to `data/`, which is not in git. The same source file always gives the same checksums.

## The tuner (v2.3.2)

The evaluation is a sum of weights times counts, such as "one knight more" or "two isolated pawns fewer", mixed by phase.
[`features.py`](../chess/vitaminchess/learning/features.py) works out the counts, and a test checks that counts times
weights gives the same score as the engine.

- **Model:** expected result = `1 / (1 + e^(-slope * score))`, with the score in centipawns from white's point of view.
- **Loss:** cross-entropy between the expected result and the real one (1, 0.5 or 0). Lower is better.
- **Slope:** fitted once to the handwritten weights on the training positions (0.0048) and then kept, so the tuned
  weights stay in centipawns.
- **Strength:** a penalty, `strength / 2 * (distance from the handwritten weight)^2`, added up over all weights. It stops
  rare squares from getting wild values.
- **Fitting:** Newton's method over all 662,249 training positions. There is no learning rate and no randomness. One fit
  takes about a minute.

It tunes 803 numbers: material, both sets of piece-square tables, pawn structure, mobility and king safety. The "typical"
mobility numbers and the limit on king attacks stay as they were. The search and move ordering numbers are not touched.

### Which terms to use

Validation error with everything else equal. The handwritten column uses its own best slope for each row.

| Terms | Handwritten | Tuned |
|---|---|---|
| `tapered` | 0.5895 | 0.5767 |
| `tapered+pawns` | 0.5887 | 0.5757 |
| `tapered+mobility` | 0.5859 | 0.5739 |
| `tapered+king_safety` | 0.5878 | 0.5752 |
| `tapered+pawns+mobility+king_safety` | 0.5836 | 0.5717 |

Every term lowers the error, so the tuned weights are made for all four together.

### How strongly to hold the weights

| Strength | Training error | Validation error | Wins | Draws | Losses | Elo difference |
|---|---|---|---|---|---|---|
| 1e-12 | 0.5675 | 0.5703 | 79 | 34 | 87 | -14 ± 44 |
| 1e-11 | 0.5675 | 0.5703 | – | – | – | not played |
| 1e-10 | 0.5678 | 0.5705 | 68 | 49 | 83 | -26 ± 42 |
| 1e-9 | 0.5688 | 0.5710 | 81 | 39 | 80 | +2 ± 43 |
| 1e-8 | 0.5703 | 0.5717 | 81 | 46 | 73 | +14 ± 42 |
| 1e-7 | 0.5727 | 0.5733 | 75 | 47 | 78 | -5 ± 42 |
| 1e-6 | 0.5758 | 0.5760 | – | – | – | not played |

The games are the tuned weights with all four terms against the v2.2 default engine: 200 games each at 300 ms per move,
seed 101.

**A lower prediction error did not give stronger play.** The lowest error came with almost no penalty, but there the
squares with few examples get extreme values (a king on the enemy's back rank is worth +468 on one square and -503 on
another), and it did not score better. All five matches are too close to call. The weights in use have strength **1e-8**: the best match score, a much lower error than
the handwritten weights, and tables without extreme values. Picking it by its score favours it, so v2.3.3 plays a new
match with new seeds.

### Using them

The tuned weights are in [`weights_tuned.json`](../chess/vitaminchess/eval/weights_tuned.json) and the handwritten ones
stay in `weights.json`. The `tuned` switch changes from one to the other for every term that is on. It is off by default.

```bash
python chess/vitaminchess/ui/ChessMain.py --heuristics all
python chess/vitaminchess/arena/match.py alphabeta alphabeta --heuristics-a all --heuristics-b default --games 200 --depth 30 --time-ms 300 --seed 101 --positions bench/openings.csv --jobs 10
```

`all` now includes `tuned`. For the v2.2 version of `all`, list the names without it.

Train again (about 15 minutes):

```bash
python chess/vitaminchess/learning/tune.py --strength 1e-8
```

Every error is saved in [`bench/learning/tuning.json`](../bench/learning/tuning.json).
