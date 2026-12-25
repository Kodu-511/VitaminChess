# Heuristics

Each heuristic has a definition, a switch and a before/after measurement. All numbers come from
[`weights.json`](../chess/vitaminchess/eval/weights.json).

Turn them on and off with `--heuristics` in the app and the benchmark, and `--heuristics-a` / `--heuristics-b` in
the match runner. The value is `all`, `none`, `default`, or a list of names. To leave one out of the default set,
write `--heuristics=-ordering` (the `=` is needed because of the minus sign).

Since v2.3.2 there is also `tuned`, which swaps in weights learned from games ([learning.md](learning.md)). `all` includes
it, so `all` no longer means the handwritten v2.2 set.

## How they are measured

- **Fixed depth:** the 10 positions in `bench/positions.csv`, one run each, nodes and time added up.
- **Equal time:** 100 games of alpha-beta against itself, heuristic on against off, 300 ms per move. The games use
  the 25 openings in `bench/openings.csv`, each played with both colours, twice. Seed 1, 10 games at a time. A game
  that reaches 200 plies counts as a draw.
- **Elo difference** comes from the match score and is shown with its 95% margin. It compares the two versions with
  each other. It is not a chess.com rating.
- Machine: Intel Core i5-13420H, Windows 11, Python 3.13.

Timed games depend on the speed of the computer, so a rerun will not give exactly the same games.

## Move ordering (`ordering`, v2.2.1)

Alpha-beta skips more lines when it sees the best move first. This heuristic sorts the moves before searching them:

1. **Captures and promotions, by MVV-LVA:** the most valuable victim first, then the least valuable attacker.
   The score is `10 * (victim + promotion gain) - attacker`.
2. **Killer moves:** the last two quiet moves that caused a cutoff at the same distance from the root.
3. **History:** other quiet moves, by the sum of depth squared over the cutoffs they caused in this search.

It changes the speed and never the root value. Every benchmark position gave the same value with it on and off.

| Fixed depth | Nodes before | Nodes after | Time before | Time after |
|---|---|---|---|---|
| Depth 3 | 37,680 | 8,500 | 10.0 s | 1.9 s |
| Depth 4 | 574,287 | 33,682 | 172.3 s | 7.9 s |

| Equal time, on against off | Wins | Draws | Losses | Elo difference |
|---|---|---|---|---|
| `ordering` against `none` | 82 | 8 | 10 | +315 ± 90 |

Reproduce:

```bash
python chess/vitaminchess/arena/benchmark.py --engines alphabeta --depths 3,4 --heuristics none --heuristics ordering
python chess/vitaminchess/arena/match.py alphabeta alphabeta --heuristics-a ordering --heuristics-b none --games 100 --depth 30 --time-ms 300 --positions bench/openings.csv --jobs 10
```

## Quiescence search (`quiescence`, v2.2.2)

A fixed-depth search can stop right after a queen takes a defended pawn and count the pawn as won. At depth 0,
quiescence search keeps going until there is nothing left to capture:

- The side to move may **stop and take the static score**, or try a **capture or queen promotion**.
- **In check** it cannot stop, so it tries every legal move, and it can see checkmate.
- It has no depth limit. Captures run out by themselves.

It applies to alpha-beta only. Minimax stays the plain reference engine, so compare the two with
`--heuristics=-quiescence`. After the first capture it does not test for stalemate, because that needs every legal
move. The tests check it against a version with no pruning, and the values match.

"Before" is ordering alone and "after" is ordering plus quiescence.

| Fixed depth | Nodes before | Nodes after | Time before | Time after |
|---|---|---|---|---|
| Depth 3 | 8,500 | 43,350 | 1.8 s | 5.3 s |
| Depth 4 | 33,682 | 116,384 | 8.0 s | 15.5 s |

| 100 games, on against off | Wins | Draws | Losses | Elo difference |
|---|---|---|---|---|
| 300 ms per move | 87 | 10 | 3 | +424 ± 102 |
| Depth 2, no time limit | 91 | 8 | 1 | +512 ± 119 |

At depth 2 the version with quiescence used 187 ms per move on average and the one without used 61 ms.

Reproduce:

```bash
python chess/vitaminchess/arena/benchmark.py --engines alphabeta --depths 3,4 --heuristics ordering --heuristics ordering,quiescence
python chess/vitaminchess/arena/match.py alphabeta alphabeta --heuristics-a ordering,quiescence --heuristics-b ordering --games 100 --depth 30 --time-ms 300 --positions bench/openings.csv --jobs 10
```

## Tapered piece-square tables (`tapered`, v2.2.3)

The v2.1 evaluator has one table per piece and none for the king. This heuristic replaces them with two tables per
piece, king included: one for the middlegame and one for the endgame.

- **Phase** measures how much is left on the board: knight 1, bishop 1, rook 2, queen 4. The starting position is 24.
- **Score** = `(middlegame * phase + endgame * (24 - phase)) / 24`, rounded towards zero.
- In the middlegame the king is safest in the corner and centre pawns are pushed first. In the endgame the king goes
  to the centre and advanced pawns are worth more.

The tables were written by hand. Material values did not change. "Before" is ordering plus quiescence.

| Fixed depth | Nodes before | Nodes after | Time before | Time after |
|---|---|---|---|---|
| Depth 3 | 43,350 | 47,736 | 5.5 s | 6.1 s |
| Depth 4 | 116,384 | 134,993 | 15.9 s | 19.5 s |

| 200 games, on against off | Wins | Draws | Losses | Elo difference |
|---|---|---|---|---|
| 300 ms per move | 127 | 35 | 38 | +166 ± 48 |

One evaluation takes 4.6 µs instead of 3.2 µs.

From here on the matches use 200 games (each opening four times per colour), because the differences are smaller.

Reproduce:

```bash
python chess/vitaminchess/arena/match.py alphabeta alphabeta --heuristics-a ordering,quiescence,tapered --heuristics-b ordering,quiescence --games 200 --depth 30 --time-ms 300 --positions bench/openings.csv --jobs 10
```

## Pawn structure (`pawns`, v2.2.4, on by default since v2.6.2)

Adds three terms to the evaluation. Each has a middlegame and an endgame value, mixed by the phase defined above.

- **Doubled:** every pawn after the first on a file. -10 in the middlegame, -20 in the endgame.
- **Isolated:** no own pawn on a neighbouring file. -12 and -15.
- **Passed:** no enemy pawn ahead on its own or a neighbouring file. The bonus grows with each rank, up to 55 and
  120 on the 7th rank.

"Before" is ordering, quiescence and tapered tables.

| Fixed depth | Nodes before | Nodes after | Time before | Time after |
|---|---|---|---|---|
| Depth 3 | 47,736 | 53,583 | 6.2 s | 6.7 s |
| Depth 4 | 134,993 | 141,165 | 19.6 s | 20.7 s |

| 200 games, on against off | Wins | Draws | Losses | Elo difference |
|---|---|---|---|---|
| 300 ms per move | 73 | 49 | 78 | -9 ± 42 |

**This did not help in v2.2.** The margin is much larger than the difference, so the match does not show whether it was
slightly good or slightly bad. The default set holds only heuristics that won their match, so it stayed off until it won two
matches [with the v2.6 engine](#the-switched-off-heuristics-again-v26). The weights were written by hand and were not tuned.

Reproduce:

```bash
python chess/vitaminchess/arena/match.py alphabeta alphabeta --heuristics-a ordering,quiescence,tapered,pawns --heuristics-b ordering,quiescence,tapered --games 200 --depth 30 --time-ms 300 --positions bench/openings.csv --jobs 10
```

## Mobility and king safety (`mobility`, `king_safety`, v2.2.5, off by default)

Two switches that share one scan of the board.

**Mobility** counts the squares each knight, bishop, rook and queen can move to, minus a typical number for that piece
(4, 6, 7 and 13), times a weight. Pins are ignored.

**King safety** has two parts and counts only in the middlegame score:

- **Shield:** looks at the king's file and the files next to it. A file costs 12 when no own pawn stands one or two rows
  ahead of the king, and another 10 when the file has no own pawn at all.
- **Attackers:** when two or more enemy pieces reach the squares around the king, their weights (knight 10, bishop 10,
  rook 15, queen 20) are added up and multiplied by the number of attackers minus one, up to 150.

"Before" is ordering, quiescence and tapered tables: 47,736 nodes in 6.1 s at depth 3, and 134,993 nodes in 20.1 s at
depth 4.

| After adding | Nodes, depth 3 | Time, depth 3 | Nodes, depth 4 | Time, depth 4 |
|---|---|---|---|---|
| `mobility` | 46,204 | 6.4 s | 136,361 | 21.3 s |
| `king_safety` | 44,662 | 6.3 s | 129,149 | 20.2 s |
| both | 48,258 | 7.0 s | 137,526 | 22.0 s |

| 200 games at 300 ms per move, on against off | Wins | Draws | Losses | Elo difference |
|---|---|---|---|---|
| `mobility` | 67 | 56 | 77 | -17 ± 41 |
| `king_safety` | 81 | 47 | 72 | +16 ± 42 |
| both | 75 | 62 | 63 | +21 ± 40 |

**None of the three matches shows a clear gain.** Every margin is larger than the difference, so all of them could be
zero. Both switches stay off by default. One evaluation takes about 19 µs with both on and 6 µs without them. The
weights were written by hand and were not tuned.

Reproduce, changing the list for the other two rows:

```bash
python chess/vitaminchess/arena/match.py alphabeta alphabeta --heuristics-a ordering,quiescence,tapered,mobility --heuristics-b ordering,quiescence,tapered --games 200 --depth 30 --time-ms 300 --positions bench/openings.csv --jobs 10
```

## Search heuristics (v2.5)

These change how the search spends its time, not the evaluation. All are on by default. They apply to alpha-beta only.
Before them, v2.5.2 made the search 4 to 5 times faster by finding legal moves without playing them, with the same moves, scores and node counts as v2.4.

- **`table`, position memory (transposition table, v2.5.4):** the same position is often reached by different move orders. The
  search keeps each result by position key and reuses it when it was searched deep enough. A shallower result still says
  which move to try first. An unfinished depth can now improve the move, because the last best move is searched first.
- **`pvs`, principal variation search (v2.5.4):** only the first move gets a full search window. The others get a window of
  one point, which is enough to show that they are not better. A move that does better is searched again.
- **`null_move` (v2.5.5):** when the side to move is already ahead, it gives the opponent a free move and searches 2 plies less.
  If it is still ahead, the position is not searched further. Never in check, never with only king and pawns, and only with at
  least 3 plies left.
- **`late_moves`, late move reductions (v2.5.5):** after the first 3 moves, quiet moves are searched 1 ply less, or 2 from the
  11th move on. A move that surprises is searched again at full depth. Checks and answers to checks are not reduced.
- **`leaf_pruning` (v2.5.5):** at the last ply it only looks for captures, so a stalemate exactly there goes unseen. Captures
  that could not reach the best score so far, even with 150 centipawns to spare, are skipped.

`table` and `pvs` keep the root value on every test position up to depth 4. The other three can change it, because they skip
moves on purpose.

"Off" is the v2.4 set (ordering, quiescence and tapered) with the faster v2.5 move generation. Each row adds to the one above.

| Fixed depth, 10 positions | Nodes, depth 4 | Time, depth 4 | Nodes, depth 5 | Time, depth 5 |
|---|---|---|---|---|
| v2.4 engine, for comparison | 134,993 | 20.2 s | 807,496 | 130.3 s |
| Off | 134,993 | 8.7 s | 807,496 | 61.8 s |
| + `table`, `pvs` | 96,096 | 7.5 s | 399,264 | 34.3 s |
| + `null_move`, `late_moves`, `leaf_pruning` | 44,542 | 3.0 s | 115,167 | 7.6 s |

| Equal time, 25 openings | Mean depth at 300 ms | Mean depth at 1000 ms |
|---|---|---|
| v2.4 engine, for comparison | 2.00 | 2.85 |
| Off | 2.11 | 3.15 |
| + `table`, `pvs` | 2.60 | 4.04 |
| + `null_move`, `late_moves`, `leaf_pruning` | 3.21 | 5.11 |

The goal was depth 4 at 300 ms. It was not reached: a cooler laptop gave 3.46 on average, and depth 4 on half of the searches.

| Match at 300 ms per move | Games | Wins | Draws | Losses | Elo difference |
|---|---|---|---|---|---|
| `table` and `pvs`, on against off | 74, stopped early | 45 | 14 | 15 | +149 ± 76 |
| `null_move`, `late_moves` and `leaf_pruning`, on against off | 200 | 99 | 47 | 54 | +80 ± 43 |
| v2.5 against v2.4.2 | 200 | 166 | 27 | 7 | +377 ± 63 |

A match that stops early tends to overstate the difference, so read the first row as "clearly better" and not as an exact
number.

| 500 Lichess puzzles solved | 100 ms | 300 ms |
|---|---|---|
| Off | 269 | 297 |
| All on | 273 | 343 |

**The laptop was slower during these runs than during v2.4's.** With 10 games at once the processor lowers its speed after a
few minutes. v2.4.2 also runs past its time limit by more on a slow processor: it used 412 ms per move in the match above and
v2.5 used 291 ms. Both matches between versions were played twice, and the other round agrees: +63 ± 45 and +334 ± 57.

Reproduce:

```bash
python chess/vitaminchess/arena/experiments.py --release v2.5 fixed-depth equal-time matches tactics stockfish
python chess/vitaminchess/arena/experiments.py --release v2.5 summary
```

## Rating against Stockfish (v2.5)

Stockfish 19 held to five ratings, 50 games each per round, 300 ms per move, with v2.4's openings, seed and settings.

| Stockfish level | v2.5, round 1 | v2.5, round 2 | v2.4.2 the same morning |
|---|---|---|---|
| 1320 | 38-3-9 | 30-7-13 | 22-5-23 |
| 1500 | 21-5-24 | 19-5-26 | 20-1-29 |
| 1700 | 12-5-33 | 12-9-29 | 4-4-42 |
| 1900 | 7-8-35 | 5-7-38 | 1-2-47 |
| 2100 | 5-10-35 | 2-5-43 | 4-0-46 |
| Rating that fits best | 1585 (1528 to 1638) | 1521 (1464 to 1576) | 1385 (1320 to 1443) |

Results are wins-draws-losses, and ranges are 95%. **Both v2.5 rounds together give 1553 (1515 to 1593) from 500 games.**

- The first round was repeated because the laptop turned out to be slow. The second round was slowed as well, so both count.
- v2.4 measured 1456 on 22 December, when the laptop ran faster. That is why v2.4.2 played again under the same slow conditions. By
  that comparison v2.5 is about 167 points stronger (99 to 246).
- That gain may be too high. The laptop kept slowing down during the v2.4.2 games: it used 427 ms per move in the
  first match and about 650 ms in the last two.
- The gain is much smaller than the +377 from playing v2.4.2 directly. Matches between versions of the same engine usually
  exaggerate the difference.

## The switched-off heuristics again (v2.6)

**Faster code first (v2.6.1).** One evaluation with pawn structure, mobility and king safety now takes about 7 µs, against about
4 µs for the piece tables alone. It used to take several times as long as the tables. The squares a piece attacks come from
lookup tables, and rows and pawn positions that were seen before are remembered. The scores are the same as in v2.5.6 on 2,000
positions with all 32 combinations of switches.

**Then the matches (v2.6.2).** Each row adds switches to the v2.6.1 default and plays against that default, at 300 ms per move.

| Added | Games | Wins | Draws | Losses | Elo difference |
|---|---|---|---|---|---|
| `pawns` | 184, stopped early | 88 | 44 | 52 | +69 ± 44 |
| `mobility` | 400 | 159 | 82 | 159 | 0 ± 30 |
| `king_safety` | 292, stopped early | 109 | 56 | 127 | -21 ± 36 |
| `tuned` | 138, stopped early | 53 | 7 | 78 | -64 ± 57 |
| `pawns`, `mobility`, `king_safety` | 400 | 165 | 81 | 154 | +10 ± 30 |
| all four | 384, stopped early | 160 | 49 | 175 | -14 ± 32 |
| **`pawns` again, new seed** | 400 | 190 | 70 | 140 | **+44 ± 31** |

**Pawn structure is now on by default.** With six tries, one lucky win is likely enough that it had to win a second match. The
others stay off. `tuned` alone uses only the learned piece tables. Their weights were learned together with the other three terms, so
the row with all four is the fairer test of the learned weights.

## Full speed on Windows (v2.6.1)

Windows moves a program without a window in front to a power saving mode after a few seconds. The benchmark positions at depth 4
then took 5.5 s instead of 1.5 s. The match runner, the benchmark and the tactics test now ask Windows to leave them at full speed,
for their own processes only. With 10 games at once the speed stayed level for as long as it was measured.

This is probably also why the laptop was slow in the v2.5 runs, so their rating may be too low.

## Rating against Stockfish (v2.6)

The same test as for v2.5: Stockfish 19 held to five ratings, 50 games each, 300 ms per move, same openings and seed. This time
the engine ran at full speed throughout and used 279 to 285 ms per move at every level.

| Stockfish level | Wins | Draws | Losses |
|---|---|---|---|
| 1320 | 45 | 4 | 1 |
| 1500 | 34 | 1 | 15 |
| 1700 | 23 | 6 | 21 |
| 1900 | 12 | 9 | 29 |
| 2100 | 7 | 5 | 38 |

**Rating that fits best: 1740 (95% range 1685 to 1794), from 250 games.** v2.5 measured 1553, but probably in the power saving mode.
Most of the difference is likely the full speed, not a better engine: pawn structure gained about 44 Elo in its own match. v2.5 was not
rated again at full speed.

## The fast engine (v2.8)

`fast` uses the search ideas of `alphabeta` on a board laid out for speed. It is plain Python with one thread and no compiled
parts. `alphabeta` stays as it was, for comparison.

- **Board** ([`fastboard.py`](../chess/vitaminchess/engines/fastboard.py)): squares and moves are plain numbers, and every kind of
  piece has a set of squares in one whole number, so one operation finds everything a rook attacks. Tests compare its moves with
  the normal board, position by position.
- **Evaluation** ([`fasteval.py`](../chess/vitaminchess/engines/fasteval.py)): a running sum that changes with each move. The
  weights are the learned ones ([learning.md](learning.md#in-the-engine-v28)).
- **Search** ([`fast.py`](../chess/vitaminchess/engines/fast.py)): also gives up on hopeless quiet moves near the leaves, looks one
  move further when in check, and remembers positions from one move of a game to the next.
- **Limits:** it always promotes to a queen, and does not look at checks in the quiescence search.
- **Switches:** it only listens to the evaluation ones: `pawns`, `tuned`, `fitted` and `shapes`. The search parts were not tested one by one.

| 25 openings, 3 runs | Mean depth at 300 ms | Mean depth at 1 s | Positions per second |
|---|---|---|---|
| `alphabeta` | 3.75 | 5.12 | about 25,000 |
| `fast` | 6.49 | 8.28 | about 72,000 |

| Match at 300 ms per move | Wins | Draws | Losses | Elo difference |
|---|---|---|---|---|
| v2.8 against v2.6.4 | 92 | 6 | 2 | +512 ± 129 |

It solves 407 of the 500 Lichess puzzles at 300 ms per move and 354 at 100 ms.

## Rating against Stockfish (v2.8)

The same test as for v2.6: Stockfish 19 held to a rating, 50 games each, 300 ms per move, same openings and seed. Two higher levels
were added, because the engine now beats the old ones. It used 276 to 284 ms per move on average.

| Stockfish level | Wins | Draws | Losses |
|---|---|---|---|
| 1320 | 50 | 0 | 0 |
| 1500 | 46 | 1 | 3 |
| 1700 | 39 | 3 | 8 |
| 1900 | 32 | 6 | 12 |
| 2100 | 26 | 9 | 15 |
| 2300 | 26 | 3 | 21 |
| 2500 | 5 | 10 | 35 |

**Rating that fits best: 2173 (95% range 2114 to 2231), from 350 games.** With only the five levels
v2.6 was rated on, it is 2076 (2016 to 2145), so that is the number to compare with 1740. Both are above 2000. They differ because
the engine did better against 2300 than its results at the lower levels suggest.

```bash
python chess/vitaminchess/arena/experiments.py --release v2.8 stockfish matches tactics equal-time summary
```

## Final rating against Stockfish (v2.9)

The engine of v2.8 again, with 200 games per level and not 50. **All seven levels give 2120 (95% range 2088 to 2154), and the five
levels of v2.6 give 2010 (1978 to 2041).** These numbers replace the ones above. The levels do not agree well with each other, so the
real uncertainty is larger: see the [report](report.md#412-the-final-rating-v29). The settings are fixed in [benchmark.md](benchmark.md).

## Matches that stop early and older versions (v2.5.3)

`--sprt 0 30` stops a match as soon as the games show whether the first engine is 30 Elo stronger or not stronger at all, with
a 5% chance of a wrong verdict each way. It looks at the score of each pair of games with the same opening. `version:` plays an
older version from the git history, with `fast` since v2.8 and `alphabeta` before that:

```bash
python chess/vitaminchess/arena/match.py alphabeta version:v2.4.2 --games 400 --depth 30 --time-ms 300 --positions bench/openings.csv --jobs 10 --sprt 0 30 --out bench/results/games.csv
```

## Raw data

Every game and benchmark run on this page is saved in [`bench/logs/v2.2`](../bench/logs/v2.2), for v2.5 in
[`bench/logs/v2.5`](../bench/logs/v2.5), for v2.6 in [`bench/logs/v2.6`](../bench/logs/v2.6),
for v2.8 in [`bench/logs/v2.8`](../bench/logs/v2.8), and for v2.9 in [`bench/logs/v2.9`](../bench/logs/v2.9).
