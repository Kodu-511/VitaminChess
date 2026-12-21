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
