# Release notes

Older v2.x.x versions, newest first. The latest version is in the [README](README.md#v2xx-latest). The whole series is summed up in the [2.x notes](V2_NOTES.md).

## v2.8.1 to v2.8.4

- A new engine, `fast`, now plays by default. It is still plain Python, and looks 6 to 7 half-moves ahead at 300 ms, where the old one reached about 4
- Its evaluation weights were fitted to Stockfish's scores, with weights for pairs of pieces that include a pawn or a king
- Beat v2.6 with 92 wins, 6 draws and 2 losses at 300 ms per move
- Solves 407 of 500 Lichess puzzles at 300 ms per move, up from 343 in v2.5
- New rating: 2173 on Stockfish's scale, measured again in v2.9 as 2120. On the same five levels v2.6 was rated on, it is 2076, up from 1740
- Matches can be limited by positions instead of time (`--nodes`), so they do not depend on the speed of the computer
- Measurements are in [docs/heuristics.md](docs/heuristics.md#the-fast-engine-v28), the models in [docs/learning.md](docs/learning.md#five-kinds-of-models-v27), and all games in [bench/logs/v2.8](bench/logs/v2.8)

## v2.7.1 to v2.7.5

- Five kinds of models learned to predict Stockfish's scores from the same positions: logistic and linear regression, piece pairs, a random forest and boosted trees
- Piece pairs and boosted trees predicted best; the trees are at least 17 times too slow for the engine
- The engine itself plays the same as v2.6.4
- The comparison is in [docs/learning.md](docs/learning.md#five-kinds-of-models-v27)

## v2.6.1 to v2.6.4

- Pawn structure is on by default: it won two matches, the second with 190 wins, 70 draws and 140 losses over 400 games
- Mobility, king safety and the learned weights were tested again with the deeper search, and still do not help
- Pawn structure, mobility and king safety are scored much faster, with the same scores as before
- The test tools run at full speed on Windows, which used to slow them down to about a quarter after a few seconds
- New training data: 506,424 positions scored by Stockfish, most of them positions the engine reaches while thinking
- New rating at full speed: 1740 on Stockfish's scale
- Measurements are in [docs/heuristics.md](docs/heuristics.md#the-switched-off-heuristics-again-v26), the data is described in [docs/learning.md](docs/learning.md#better-training-data-v263), and all games are in [bench/logs/v2.6](bench/logs/v2.6)

## v2.5.1 to v2.5.6

- Every search now stops on time. Before, a 300 ms move could take seconds
- The search runs 4 to 5 times faster on its own, with the same moves and scores as before
- The engine remembers positions it has already searched, and spends less time on weak moves
- At 300 ms per move it finishes 3 to 4 half-moves instead of 2, and about 5 at one second
- Beat v2.4.2 with 166 wins, 27 draws and 7 losses at 300 ms per move
- Solves 343 of 500 Lichess puzzles at 300 ms per move, up from 281 in v2.4
- Matches can stop early once the result is clear (`--sprt`), and older versions can play as opponents (`version:v2.3.3`)
- Definitions and measurements are in [docs/heuristics.md](docs/heuristics.md#search-heuristics-v25), and all games are in [bench/logs/v2.5](bench/logs/v2.5)
- Rating: 1553 on Stockfish's scale from 500 games, probably too low because Windows was slowing the engine down

## v2.4.2

- The [experimental report](docs/report.md) is finished
- Estimated rating of the default engine: 1456 (95% range 1396 to 1517), from 150 games against Stockfish 19 at 300 ms per move, on Stockfish's scale
- It solves 281 of 500 Lichess puzzles at 300 ms per move
- Without quiescence search it loses 91 of 100 games against itself
- Known problem, fixed in v2.5: with move ordering off and quiescence on, the engine can run far past its time limit
- All games and measurements are in [bench/logs/v2.4](bench/logs/v2.4); the engine itself plays the same as v2.3.3

## v2.4.1

- The plan for the final experiments, fixed before running them: [docs/experiments.md](docs/experiments.md)
- One script runs every experiment and prints the tables
- A tactics test that counts the puzzles each engine solves
- The match runner can play against Stockfish held to a rating (`stockfish:1320`)
- The engine itself plays the same as v2.3.3

## v2.3.3

- The learned weights were tested once on 8,458 Lichess games they had never seen
- They predict results better than the handwritten weights: error 0.570 against 0.581
- They do not play better: 163 wins, 66 draws and 171 losses over 400 games against the default engine
- So the default engine stays the same as v2.2.5; try the learned weights with `--heuristics all`
- The full results are in [docs/learning.md](docs/learning.md), and all 1,800 test games are in [bench/logs/v2.3](bench/logs/v2.3)

## v2.3.2

- Texel tuning: 803 evaluation weights learned from 662,249 Lichess positions by logistic regression
- The tuned weights predict results better than the handwritten ones: validation error 0.5717, down from 0.5836
- That did not make the engine stronger: 81 wins, 46 draws and 73 losses against v2.2.5, too close to call
- So they are off by default; turn them on with `--heuristics all`
- Settings and measurements are in [docs/learning.md](docs/learning.md)

## v2.3.1

- A data pipeline for learning the evaluation weights from real games
- 828,830 quiet positions from 84,523 Lichess games (CC0), split into train, validation and test by game
- The rebuild is repeatable: same source file, same positions
- The engine itself plays the same as v2.2.5
- How the data was picked is in [docs/learning.md](docs/learning.md)

## v2.2.5

- Mobility: a bonus for pieces that can move to more squares
- King safety: penalties for a broken pawn shield and for several pieces attacking the king
- Neither one clearly helped over 200 games each, so both are off by default; turn them on with `--heuristics all`
- The default engine plays the same as v2.2.3
- The logs of all 1,300 test games are in [bench/logs/v2.2](bench/logs/v2.2)

## v2.2.4

- Pawn structure: penalties for doubled and isolated pawns, bonuses for passed pawns
- It did not help: 73 wins, 49 draws and 78 losses against v2.2.3 at 300 ms per move, which is too close to call
- So it is off by default; turn it on with `--heuristics all`

## v2.2.3

- Tapered piece-square tables: separate middlegame and endgame tables, mixed by how many pieces are left
- Kings now have tables too: hide in the middlegame, walk to the centre in the endgame
- Beat v2.2.2 127-38 with 35 draws at 300 ms per move

## v2.2.2

- Quiescence search: keeps following captures and queen promotions, so the engine no longer stops halfway through a trade
- Beat v2.2.1 87-3 with 10 draws at 300 ms per move
- The cost: 3.5 times more nodes at depth 4
- The benchmark counts quiescence nodes in their own `qnodes` column

## v2.2.1

- Move ordering: captures by MVV-LVA, then killer moves, then history
- Same answers, 17 times fewer nodes at depth 4 on the benchmark positions
- Beat v2.1 82-10 with 8 draws at 300 ms per move
- Every heuristic has an on/off switch (`--heuristics`)
- All evaluation and ordering numbers now live in `weights.json`
- Definitions and measurements are in [docs/heuristics.md](docs/heuristics.md)

## v2.1

- One search interface for every engine: random, minimax and alpha-beta
- No search globals; depth is configurable, with an optional time limit
- One shared evaluator, scored in centipawns for the side to move
- Engine selector in the app
- Engine-vs-engine runner and a CSV benchmark on fixed positions
- Tests check minimax and alpha-beta agree on every test position

## v2.0

- Fixed all six Hall of Shame bugs
- Added underpromotion and draws by repetition, fifty moves and insufficient material
- Added a FEN loader
- Move generation verified by perft
- Added tests for every rule
- Split the code into `core/`, `engines/`, `eval/` and `ui/`
