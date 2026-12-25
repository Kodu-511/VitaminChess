<div align="center">

<img src="assets/banner.svg" alt="VitaminChess" width="100%">

![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)
![pygame](https://img.shields.io/badge/pygame-board-6AA84F?style=for-the-badge)
![Course](https://img.shields.io/badge/course-AI--211-A3E635?style=for-the-badge)
![Version](https://img.shields.io/badge/version-2.8.4-brightgreen?style=for-the-badge)

</div>

## About

An AI-based chess engine that was originally a high school hobby project, now turned into a 3rd semester project for the course AI-211.

The engine started at around 400 Elo (estimated) at depth 3. The goal was to get that up to 1000 Elo with reasonable compute time.

It now measures about **2173 Elo** (95% range 2114 to 2231), from 350 games at 300 ms per move. That is on Stockfish 19's scale, not a chess.com rating. [How it was measured](docs/heuristics.md#rating-against-stockfish-v28). The [report](docs/report.md) covers v2.4, which measured 1456.

<div align="center">
<img src="assets/gameplay.png" alt="VitaminChess board with the move log" width="640">
</div>

## Requirements and setup

- Python 3.13 (the version it is tested on; pygame may not install on newer ones)
- pygame

```bash
git clone https://github.com/Kodu-511/VitaminChess.git
cd VitaminChess
pip install pygame
python chess/vitaminchess/ui/ChessMain.py
```

On Windows with more than one Python installed, use `py -3.13` instead of `python`, and `py -3.13 -m pip` instead of `pip`. If you see `No module named pygame`, pygame was installed for a different Python version.

To run the tests (rules, perft and the bug regressions):

```bash
pip install pytest
python -m pytest tests -q
```

## How to play

You're white. The engine is black and has no mercy (it has some bugs instead).

| Do this | To |
|---|---|
| Click a piece, then a square | Move |
| <kbd>Z</kbd> | Undo your last move (and the engine's reply) |
| <kbd>R</kbd> | Start over |
| <kbd>E</kbd> | Switch engine: random, minimax, alphabeta, fast (<kbd>Shift</kbd>+<kbd>E</kbd> for white when both sides are engines) |
| <kbd>↑</kbd> / <kbd>↓</kbd> | Search deeper or shallower |

Pick the players and the search from the command line:

```bash
python chess/vitaminchess/ui/ChessMain.py --white human --black minimax --depth 2
python chess/vitaminchess/ui/ChessMain.py --white alphabeta --black random --time-ms 1000
# the engine at the strength it was rated at
python chess/vitaminchess/ui/ChessMain.py --time-ms 300 --depth 40
```

Each side is `human`, `random`, `minimax`, `alphabeta` or `fast` (the strongest, and the default for black). `--depth` is in plies; `--time-ms` gives the engine a time limit per move and searches deeper until it runs out, but never beyond `--depth`, which is 3 unless you change it. `--heuristics` picks the heuristics: `all`, `none`, `default`, a list such as `ordering`, or `--heuristics=-ordering` to leave one out.

## Engine vs engine and benchmarks

```bash
# 4 games, colours swapped every game, one CSV row per game
python chess/vitaminchess/arena/match.py alphabeta random --games 4 --depth 2 --out bench/results/games.csv

# every position in bench/positions.csv, at depths 1 to 3, to CSV
python chess/vitaminchess/arena/benchmark.py --engines minimax,alphabeta --depths 1,2,3

# the same engine with a heuristic on and off
python chess/vitaminchess/arena/benchmark.py --engines alphabeta --depths 3 --heuristics none --heuristics ordering
python chess/vitaminchess/arena/match.py alphabeta alphabeta --heuristics-a ordering --heuristics-b none --games 20 --depth 30 --time-ms 300 --positions bench/openings.csv --jobs 4
```

The benchmark records the move, root value, depth reached, nodes, cutoffs and time for each search. Results go to `bench/results/`. Scores are in centipawns for the side to move.

## How It Works

### v1.0 (Legacy)

Every turn, the bot plays out the game in its head before touching a piece.

| Step | What it does |
|---|---|
| Looks ahead | 3 moves deep (half-moves, so: mine, yours, mine) |
| Searches | NegaMax, assuming you'll always play your best reply |
| Prunes | Alpha-beta drops lines already worse than something it found |
| Scores | Counts material, plus bonus points for pieces on good squares |

Knights love the centre. Pawns dream of promotion. Kings get no bonus, they just try not to die.

### v2.x.x (Latest)

#### What's new in v2.8

- A new engine, `fast`, now plays by default. It is still plain Python, and looks 6 to 7 half-moves ahead at 300 ms, where the old one reached about 4
- Its evaluation weights were fitted to Stockfish's scores, with weights for pairs of pieces that include a pawn or a king
- Beat v2.6 with 92 wins, 6 draws and 2 losses at 300 ms per move
- Solves 407 of 500 Lichess puzzles at 300 ms per move, up from 343 in v2.5
- New rating: 2173 on Stockfish's scale. On the same five levels v2.6 was rated on, it is 2076, up from 1740
- v2.7 compared five kinds of models for the evaluation: logistic and linear regression, piece pairs, a random forest and boosted trees
- Matches can be limited by positions instead of time (`--nodes`), so they do not depend on the speed of the computer
- Measurements are in [docs/heuristics.md](docs/heuristics.md#the-fast-engine-v28), the models in [docs/learning.md](docs/learning.md#five-kinds-of-models-v27), and all games in [bench/logs/v2.8](bench/logs/v2.8)

Older versions are in the [release notes](RELEASE_NOTES.md). What each heuristic does and what it gained is in [docs/heuristics.md](docs/heuristics.md).

## Elo Ladder

VitaminChess vs the [chess.com](https://www.chess.com/play/computer) bots, climbing one rung at a time.

| Bot | Elo | Result | Version |
|---|---|---|---|
| Zach | 100 | — | — |
| Pepe | 150 | — | — |
| Martin | 250 | — | — |
| Elani | 400 | — | — |
| Janjay | 700 | — | — |
| Maria | 1000 | — | — |
| Magnus Carlsen | 2882 | 🥀 | — |

✅ Won · 🤝 Draw · ❌ Lost · — Not played yet

## 🪦 Hall of Shame

Known bugs in v1.0 (Legacy). All six are dead as of v2.0.

- [x] **Stalemate looks like winning.** With a queen up, the engine happily stalemates you and throws the win away. *Fixed in v2.0: no legal moves now scores as mate only when in check, otherwise a draw.*
- [x] **Crashes when it's doomed.** If every move leads to it getting mated, the game crashes instead of losing with dignity. *Fixed in v2.0: the search always returns a legal move, and prefers the slowest loss.*
- [x] **Black can't capture en passant.** White can. Very unfair, mostly to the engine. *Fixed in v2.0: the en passant square was off by a bracket.*
- [x] **Ghost rook castling.** Move the a1 rook and you can still castle queenside with it. *Fixed in v2.0: rights now check the rook's rank and file.*
- [x] **Castling through danger.** Pawn-attacked squares don't always count as attacked. *Fixed in v2.0: attacks are detected directly, pawn diagonals included.*
- [x] **Undo doesn't really undo.** <kbd>Z</kbd> takes back the engine's move, and it immediately moves again. *Fixed in v2.0: undo takes back both your move and the engine's reply.*

Any new bugs and issues go in the [Issues](https://github.com/Kodu-511/VitaminChess/issues) section. Found one? Open an issue with the position and the move. Bonus points if the move was truly unhinged.

---

<div align="center">

*Built for fun first. The grade is a side quest.*

</div>
