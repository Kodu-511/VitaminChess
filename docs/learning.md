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

## The result (v2.3.3)

The weights were frozen and committed in v2.3.2. Only then was the test split opened, once, with
[`evaluate.py`](../chess/vitaminchess/learning/evaluate.py). It scores with the engine's own `evaluate()`. Each row uses
the slope that fits it best on the training positions.

### Prediction error

82,139 positions from 8,458 games that were not used for training or for picking settings:

| Weights | Cross-entropy | Squared error | Winner picked | One evaluation |
|---|---|---|---|---|
| Always the training average | 0.6923 | 0.2357 | – | – |
| v2.1 tables, handwritten | 0.5954 | 0.1933 | 62.1% | 3.7 µs |
| v2.2 default, handwritten | 0.5871 | 0.1895 | 66.7% | 6.6 µs |
| All terms, handwritten | 0.5811 | 0.1871 | 67.4% | 19.7 µs |
| **All terms, tuned** | **0.5698** | **0.1823** | **68.8%** | 19.5 µs |

"Winner picked" is how often the side with the better score won, drawn games left out.

With the same terms, tuning lowers the cross-entropy by 0.0113. The 95% range is 0.0091 to 0.0135, from resampling whole
games, because positions from one game are not independent. **The tuned weights predict results better.**

Training took 702 seconds for all eleven fits, or about a minute for one. The tuned weights cost no extra time in the engine.

### Playing strength

New games with seed 1001, 400 per match, at 300 ms per move:

| Tuned weights, all terms, against | Wins | Draws | Losses | Elo difference |
|---|---|---|---|---|
| v2.2 default, handwritten | 163 | 66 | 171 | -7 ± 31 |
| The same terms, handwritten | 146 | 86 | 168 | -19 ± 30 |

| Fixed depth, 10 benchmark positions | Nodes, depth 3 | Time, depth 3 | Nodes, depth 4 | Time, depth 4 |
|---|---|---|---|---|
| v2.2 default, handwritten | 47,736 | 5.9 s | 134,993 | 19.0 s |
| All terms, handwritten | 53,551 | 7.4 s | 141,186 | 21.7 s |
| All terms, tuned | 51,179 | 7.1 s | 143,621 | 22.1 s |

**The tuned weights do not play better.** Both margins include zero, so the matches do not show that they play worse
either. `tuned` stays off by default, like every heuristic that did not win its match.

So predicting who wins a game between people is not the same as choosing good moves. Two possible reasons, not tested:

- The weights learned what decides games between 1600+ players. Material counts for less there in the middlegame, because
  the games still turn around. The engine may then give up material too easily.
- Every training position is quiet and comes from a real game. The search also scores many odd positions that people
  never reach.

Reproduce (the first command needs the data from above):

```bash
python chess/vitaminchess/learning/evaluate.py
python chess/vitaminchess/arena/match.py alphabeta alphabeta --heuristics-a all --heuristics-b default --games 400 --depth 30 --time-ms 300 --seed 1001 --positions bench/openings.csv --jobs 10
python chess/vitaminchess/arena/match.py alphabeta alphabeta --heuristics-a all --heuristics-b ordering,quiescence,tapered,pawns,mobility,king_safety --games 400 --depth 30 --time-ms 300 --seed 1001 --positions bench/openings.csv --jobs 10
```

The numbers are in [`bench/learning/test.json`](../bench/learning/test.json), and every game is in
[`bench/logs/v2.3`](../bench/logs/v2.3).

[`player_games.py`](../chess/vitaminchess/learning/player_games.py) can also test the weights on the public games of any
chess.com player. Those games are never used for training and stay out of the repository.

## Better training data (v2.6.3)

The v2.3 data had two weak points: every position was quiet and came from a game, and its label was only who won in the end.
The new data has positions the engine really scores, and each has a Stockfish score. Training on it belongs to v2.7.

From each of the same 84,523 games, with the same split by game:

- **2 positions from the game**, at random moves after the first 12 plies. They also keep the result of the game.
- **4 positions from 2 searches.** The engine searches another random position of the game to depth 3, and 2 of the positions it
  scores on the way are kept, each equally likely. They have no game result, because nobody played those lines.

Stockfish 19 scores every position with 20,000 nodes, in centipawns for white. On 360 positions, that differed from 1,000,000 nodes
by a median of 40 centipawns, or 0.019 in the expected result on average.

| Split | Games | Positions | From games | From searches | Quiet | Forced mates |
|---|---|---|---|---|---|---|
| Train | 67,396 | 403,864 | 134,422 | 269,442 | 201,221 | 17,409 |
| Validation | 8,669 | 51,914 | 17,251 | 34,663 | 25,827 | 2,274 |
| Test | 8,458 | 50,646 | 16,832 | 33,814 | 25,320 | 2,162 |

- No game and no board is in two splits. The test split has to be asked for with `final=True`.
- `quiet` marks the positions where no capture or promotion changes the engine's own score. The others are kept, because the search
  scores them too, but part of their value is in the next move, which an evaluation cannot see.
- Against real results in the validation split, the usual slope of 0.0048 is too steep for Stockfish's scores: positions it scores
  between +100 and +400 were worth 0.69 to white, not 0.73.
- Before using it to compare with the v2.3 weights: 169 of its test boards were also in the v2.3 training file, from other games.

A first linear fit on the quiet training positions, only to check that the data can be learned from, had a mean error of 194
centipawns on the quiet validation positions. The handwritten weights had 221.

[`scored_positions.py`](../chess/vitaminchess/learning/scored_positions.py) loads a split as arrays for any model: 406 features, the
phase, whose move it is, the score, the expected result and the game result. Rebuild the data (about 2 hours, needs Stockfish):

```bash
python chess/vitaminchess/learning/scored_dataset.py
```

The files go to `data/v2.6`, which is not in git. Counts, settings and checksums are in
[`bench/learning/scored_dataset.json`](../bench/learning/scored_dataset.json).
