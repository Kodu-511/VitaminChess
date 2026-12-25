# VitaminChess: experimental report

AI-211 semester project, GIKI. December 2026.

| Name | Registration number |
|---|---|
| Abdul Moiz Murtaza | 2025018 |
| Muhammad Sami | 2025617 |
| Muhammad Wasif Shehraz | 2025654 |

This report covers v2.4. The faster and deeper search of v2.5 is measured in [heuristics.md](heuristics.md#search-heuristics-v25).

## Summary

We rebuilt a school chess engine in Python and measured what each part adds.

- **Pruning works as the theory says.** At depth 3, alpha-beta visits 5.9 times fewer nodes than minimax and returns the same
  values. With move ordering it is 26 times fewer.
- **Three heuristics clearly help:** move ordering, quiescence search and tapered piece-square tables. Pawn structure,
  mobility and king safety made no clear difference in games.
- **The learned weights predict results better but do not win more games.** Over 400 games they scored -7 ± 31 Elo against the
  default engine.
- **The default engine's rating is about 1456** (95% range 1396 to 1517), measured against Stockfish 19 at 300 ms per move and
  on Stockfish's scale. It solves 56% of 500 Lichess puzzles.

## 1. Aim

The proposal asks three questions:

1. How do search depth and alpha-beta pruning affect the amount of computation?
2. How do handwritten heuristics affect the moves the engine picks?
3. Does a machine learning component improve play under the same limits?

An engine cannot search every continuation, so it stops at some depth and estimates the value of the position there [1].
Alpha-beta pruning skips lines that cannot change the result [2]. DeepChess [3] and AlphaZero [4] learned their evaluation
with neural networks. This project learns the weights of a small handwritten evaluation instead.

## 2. The system

The code keeps the rules, search, evaluation and interface apart, so parts can be swapped without touching the rules.

| Name in this report | Search | Evaluation and heuristics |
|---|---|---|
| random | any legal move | none |
| minimax | unpruned depth-first search to a fixed depth | material and one table per piece |
| baseline | alpha-beta | the same as minimax |
| default | alpha-beta | adds move ordering, quiescence search and tapered tables |
| learned | alpha-beta | adds pawn structure, mobility and king safety, with all weights learned from games |

The heuristics are defined in [heuristics.md](heuristics.md) and the learning method in [learning.md](learning.md).
The proposal says the original prototype searched to depth 2. Its code used depth 3.

## 3. Method

The plan was fixed and committed before the experiments ([experiments.md](experiments.md)). It was then shortened, as
section 5 explains.

- **Computer:** Intel Core i5-13420H, Windows 11, Python 3.13.17. Each engine uses one thread.
- **Start positions:** 25 openings, each played with both colours. The fixed-depth tests use 10 other positions.
- **Time:** 300 ms per move in every match, 10 games at a time.
- **Seed:** 2001, different for every game and side. It breaks ties between root moves.
- **Endings:** checkmate, stalemate, threefold repetition, fifty-move rule and insufficient material. A game that reaches
  200 plies is a draw. Nobody resigns.
- **Variation:** 50 games play every opening once with both colours, which is one trial. Matches show the mean and standard
  deviation over trials, and the Elo difference with a 95% margin.

An Elo difference between two versions of this engine is not a rating. Only section 4.6 estimates a rating.

## 4. Results

### 4.1 Rules and correctness

- **Tests:** 257 automated tests pass. They cover legal moves, check, checkmate, stalemate, castling, en passant,
  promotion, draws, and restoring the exact position after undo.
- **Move generation:** the number of positions matches the published counts for the start position to depth 4 (197,281)
  and for Kiwipete, a standard test position, to depth 3 (97,862).
- **Real games:** the rules replayed 84,523 Lichess games without an illegal move.
- **Pruning:** minimax, baseline, and baseline with ordering gave the same root value in all 40 pairs of position and depth
  that were compared. For depths 1 to 3 that includes minimax. Depth 4 compares the two alpha-beta versions.

### 4.2 Fixed depth: what pruning saves

Totals over the 10 positions. Times are the mean and standard deviation of 3 runs. Node counts do not vary.

| Engine | Depth | Nodes | Cutoffs | Time |
|---|---|---|---|---|
| minimax | 1 | 229 | 0 | 0.04 ± 0.00 s |
| minimax | 2 | 5,871 | 0 | 1.66 ± 0.02 s |
| minimax | 3 | 222,593 | 0 | 60.41 ± 0.24 s |
| baseline | 2 | 2,275 | 194 | 0.62 ± 0.02 s |
| baseline | 3 | 37,680 | 1,627 | 10.42 ± 0.10 s |
| baseline | 4 | 574,287 | 32,160 | 185.46 ± 0.42 s |
| baseline + ordering | 2 | 754 | 200 | 0.18 ± 0.00 s |
| baseline + ordering | 3 | 8,500 | 517 | 1.99 ± 0.04 s |
| baseline + ordering | 4 | 33,682 | 8,021 | 8.57 ± 0.15 s |
| default | 3 | 47,736 | 36,700 | 6.36 ± 0.05 s |
| default | 4 | 134,993 | 102,235 | 20.21 ± 0.13 s |
| default | 5 | 807,496 | 642,219 | 130.34 ± 0.51 s |
| learned | 3 | 51,179 | 38,811 | 7.78 ± 0.08 s |
| learned | 4 | 143,621 | 107,289 | 23.32 ± 0.13 s |

At depth 3, pruning visits 5.9 times fewer nodes than minimax and gives the same values. Trying good moves first makes it
26 times fewer. At depth 4, ordering alone cuts the nodes 17 times. The default engine visits more nodes than
ordering alone at the same depth, because quiescence search follows captures past the depth limit.

### 4.3 Equal time: how deep each engine gets

The 25 openings, 3 runs each, one search at a time. "Depth" is the deepest search that finished.

| Engine | 300 ms: mean depth | 1000 ms: mean depth | Nodes per second at 300 ms |
|---|---|---|---|
| minimax | 1.64 ± 0.48 | 2.00 ± 0.00 | 3,933 |
| baseline | 1.97 ± 0.16 | 2.29 ± 0.46 | 4,075 |
| default | 2.00 ± 0.00 | 2.85 ± 0.43 | 6,518 |
| learned | 2.00 ± 0.00 | 2.56 ± 0.50 | 5,912 |

Every engine is shallow at 300 ms. Python searches only a few thousand positions per second, so the matches below compare
engines that look about two plies ahead, plus captures for the default and learned engines.

### 4.4 Matches

Each row is the first engine's result against the second, at 300 ms per move.

| Match | Games | Wins | Draws | Losses | Score per trial | Elo difference |
|---|---|---|---|---|---|---|
| minimax against random | 100 | 100 | 0 | 0 | 100.0 ± 0.0% | too one-sided to calculate |
| baseline against minimax | 200 | 157 | 31 | 12 | 86.2 ± 2.2% | +319 ± 57 |
| default against baseline | 200 | 196 | 1 | 3 | 98.2 ± 0.5% | +700 ± 177 |
| default without quiescence against default | 100 | 5 | 4 | 91 | 7.0 ± 1.4% | -449 ± 123 |

24 of the 31 draws between baseline and minimax came from the 200-ply limit.

Every step up is clearly stronger. Minimax and baseline share the same evaluation, so that gain comes only from searching
faster. Taking quiescence search out of the default engine costs most of its strength.

The other heuristics were measured in v2.2 by adding them one at a time ([heuristics.md](heuristics.md)):

| Added part | Games | Wins | Draws | Losses | Elo difference | In the default engine |
|---|---|---|---|---|---|---|
| Move ordering | 100 | 82 | 8 | 10 | +315 ± 90 | yes |
| Quiescence search | 100 | 87 | 10 | 3 | +424 ± 102 | yes |
| Tapered tables | 200 | 127 | 35 | 38 | +166 ± 48 | yes |
| Pawn structure | 200 | 73 | 49 | 78 | -9 ± 42 | no |
| Mobility | 200 | 67 | 56 | 77 | -17 ± 41 | no |
| King safety | 200 | 81 | 47 | 72 | +16 ± 42 | no |

The last three are too close to call, so they are off by default. The Elo differences cannot be added up into a rating.

### 4.5 Tactics

500 Lichess puzzles, 100 in each rating band from 600 to 2600. A puzzle counts as solved only when every move is right.
The engines ran over the limit here too: the default engine averaged 132 ms and 311 ms per move.

| Engine | 100 ms | 300 ms | Share at 300 ms, with 95% range |
|---|---|---|---|
| random | 1 | 1 | 0.2% (0.0 to 1.1) |
| minimax | 83 | 91 | 18.2% (15.1 to 21.8) |
| baseline | 106 | 142 | 28.4% (24.6 to 32.5) |
| baseline + ordering | 154 | 171 | 34.2% (30.2 to 38.5) |
| baseline + ordering + quiescence | 256 | 276 | 55.2% (50.8 to 59.5) |
| default | 262 | 281 | 56.2% (51.8 to 60.5) |
| all terms, handwritten | 281 | 297 | 59.4% (55.0 to 63.6) |
| learned | 287 | 295 | 59.0% (54.6 to 63.2) |

| Solved at 300 ms, by puzzle rating | 600-1000 | 1000-1400 | 1400-1800 | 1800-2200 | 2200-2600 |
|---|---|---|---|---|---|
| minimax | 42 | 21 | 15 | 11 | 2 |
| baseline | 57 | 39 | 25 | 14 | 7 |
| default | 85 | 72 | 60 | 39 | 25 |
| learned | 86 | 75 | 64 | 44 | 26 |

**Better search logic was worth more than more time.** Tripling the time limit gave the default engine 19 more puzzles. Adding
quiescence search gave 105 more at the same limit.

The full handwritten set solved more puzzles than the default at both limits (30 gained and 14 lost at 300 ms), although its extra
terms did not clearly help in games. The learned weights solved about as many as the handwritten ones.

### 4.6 Rating against Stockfish

The default engine played Stockfish 19 held to three ratings with its `UCI_Elo` setting, 50 games each, both at 300 ms per move.

| Stockfish level | Wins | Draws | Losses | Score |
|---|---|---|---|---|
| 1320 | 33 | 4 | 13 | 70% |
| 1500 | 17 | 5 | 28 | 39% |
| 1700 | 10 | 3 | 37 | 23% |

The rating that fits all 150 games best is **1456, with a 95% range of 1396 to 1517**. It is on Stockfish's scale at this time
per move. It is not a chess.com or FIDE rating. The engine used 336 to 347 ms per move on average and Stockfish about 292 ms,
which helps the engine a little.

### 4.7 Machine learning

803 evaluation weights were tuned by logistic regression on 662,249 quiet positions from Lichess games (CC0). Games were split
into training, validation and test sets before any position was taken. The test set was used once, after the weights were frozen.

| Weights, on 82,139 test positions | Cross-entropy | Winner picked | One evaluation |
|---|---|---|---|
| Default, handwritten | 0.5871 | 66.7% | 6.6 µs |
| All terms, handwritten | 0.5811 | 67.4% | 19.7 µs |
| All terms, learned | 0.5698 | 68.8% | 19.5 µs |

| 400 games each at 300 ms per move, from v2.3 | Wins | Draws | Losses | Elo difference |
|---|---|---|---|---|
| Learned against default | 163 | 66 | 171 | -7 ± 31 |
| Learned against the same terms, handwritten | 146 | 86 | 168 | -19 ± 30 |

The learned weights predict game results better: the error falls by 0.0113, with a 95% range of 0.0091 to 0.0135. They do not
play measurably better or worse. Fitting them once takes about a minute, and they cost no extra time per evaluation.

## 5. What changed from the plan

The plan had 2,500 comparison games, 400 Stockfish games and three time limits for the puzzles. Less was run, for two reasons:

- **A clock problem.** The match without move ordering stopped making progress, and was ended after about 40 minutes. The
  engine always finishes depth 1 before it looks at the clock, and depth 1 includes the whole quiescence search. Without
  ordering that can take extremely long. On two busy test positions it did not finish within 10 seconds, while the same
  search with ordering took 2.6 and 1.2 seconds. That match has no result, and its unfinished games were not saved.
- **Limited time.** The remaining matches that remove one part from the full set were dropped, along with the 1900 level of
  Stockfish and the 1000 ms puzzle test. The Stockfish matches went from 100 games to 50 per level, and the match without
  quiescence from 200 games to 100. These cuts were made before any Stockfish or puzzle result was known.

The puzzle set was picked from the first 120,000,000 bytes of the database file, not from all of it.

## 6. Limitations

- **The time limit is not exact.** The default engine used 320 to 347 ms per move on average in its matches, because it checks the
  clock only every 256 nodes. In busy positions depth 1 alone can take longer than the limit.
- **Shallow search.** Results at two plies may not hold for a faster engine that searches deeper.
- **Small differences stay hidden.** 200 games leave a margin of about 40 Elo, so pawn structure, mobility, king safety and
  the learned weights may have small effects that were not seen.
- **Removing parts from the full set was not finished.** The effects of single parts come mostly from adding them one at a
  time in v2.2.
- **Games depend on the computer.** Timed games will not repeat move for move. Fixed-depth node counts will.
- **Draws at 200 plies** hide some wins that the engine was too slow to finish.
- **Quiescence search** does not notice stalemate after the first capture.
- **The Stockfish rating** comes from a small number of games, at a faster speed than Stockfish's scale was made for.

## 7. Conclusions

1. **Depth and pruning.** Each extra ply costs many times more nodes. Pruning and move ordering save most of that work without
   changing the answer, and the time saved turns into a large gain in strength.
2. **Heuristics.** Quiescence search matters most. Move ordering and tapered tables also clearly help. The other three terms
   showed no clear gain in games.
3. **Machine learning.** Learning from human games gave better predictions but no measurable gain in play. For this engine
   and time limit, the learned weights do not add playing strength.

### Future work

- Let the engine stop during depth 1, so that the time limit always holds. Then rerun the unfinished comparisons.
- Make move generation faster and add a transposition table. More speed means more depth.
- Train on positions the search really reaches, not only on quiet positions from human games.
- Play longer matches for the parts that were too close to call.

## 8. Reproducing the results

```bash
pip install -r requirements-learning.txt pytest pygame
python -m pytest tests -q
python chess/vitaminchess/arena/experiments.py fixed-depth equal-time matches tactics stockfish
python chess/vitaminchess/arena/experiments.py summary
```

Finished logs are skipped, so move the files out of `bench/logs/v2.4` to run everything again. The Stockfish games need
Stockfish 19 under `data/stockfish`, or its path in `STOCKFISH_PATH`. `summary` prints the tables in sections 4.2 to 4.6.

- Games and measurements of this report: [`bench/logs/v2.4`](../bench/logs/v2.4)
- Earlier games: [`bench/logs/v2.2`](../bench/logs/v2.2) and [`bench/logs/v2.3`](../bench/logs/v2.3)
- Rebuilding the training data and the weights: [learning.md](learning.md)

## References

1. C. E. Shannon, "Programming a Computer for Playing Chess," *Philosophical Magazine*, vol. 41, no. 314, pp. 256-275, 1950.
2. D. E. Knuth and R. W. Moore, "An Analysis of Alpha-Beta Pruning," *Artificial Intelligence*, vol. 6, no. 4, pp. 293-326, 1975.
3. E. David, N. S. Netanyahu, and L. Wolf, "DeepChess: End-to-End Deep Neural Network for Automatic Learning in Chess," in *ICANN 2016*, LNCS vol. 9887, pp. 88-96, 2016.
4. D. Silver et al., "A General Reinforcement Learning Algorithm That Masters Chess, Shogi, and Go through Self-Play," *Science*, vol. 362, no. 6419, pp. 1140-1144, 2018.
5. Lichess open database, database.lichess.org, CC0. Standard rated games of December 2013, and the puzzle database of December 2026.
6. Stockfish 19, stockfishchess.org.
