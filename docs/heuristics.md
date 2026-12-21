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

## Pawn structure (`pawns`, v2.2.4, off by default)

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

**This did not help.** The margin is much larger than the difference, so the match does not show whether it is slightly
good or slightly bad. The default set holds only heuristics that won their match, so this one is off. The weights were
written by hand and were not tuned.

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

## Raw data

Every game and benchmark run on this page is saved in [`bench/logs/v2.2`](../bench/logs/v2.2).
