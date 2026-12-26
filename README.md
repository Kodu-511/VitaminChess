<div align="center">

<img src="assets/banner.svg" alt="VitaminChess" width="100%">

![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)
![pygame](https://img.shields.io/badge/pygame-board-6AA84F?style=for-the-badge)
![Course](https://img.shields.io/badge/course-AI--211-A3E635?style=for-the-badge)
![Version](https://img.shields.io/badge/version-2.9.3-brightgreen?style=for-the-badge)

</div>

## About

An AI-based chess engine that was originally a high school hobby project, now turned into a 3rd semester project for the course AI-211.

It is written in Python and rated about **2120 Elo** (95% range 2088 to 2154), from 1,400 games against Stockfish 19 at 300 ms per move. In that time it looks 6 to 7 half-moves ahead, and it scores positions with weights learned from Stockfish's evaluations.

The rating is on Stockfish's scale, not chess.com's, and it depends on which Stockfish levels are played. The [report](docs/report.md) covers everything up to v2.9.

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

#### What's new in v2.9

- The last version with classic search and machine learning. The engine plays exactly like v2.8 and is now frozen
- Final rating: 2120 on Stockfish's scale, from 1,400 games. This replaces the 2173 of v2.8, which came from 350
- On the five levels v2.6 was rated on, it is 2010, up from 1740
- Solves 412 of 500 Lichess puzzles at 300 ms per move
- The [report](docs/report.md) covers all of v2, and a [fixed benchmark](docs/benchmark.md) is there to compare later versions with
- Fixed: `version:` opponents from v2.8 on played the older `alphabeta` engine, not `fast`
- All games are in [bench/logs/v2.9](bench/logs/v2.9)

The whole 2.x series, from start to end, is summed up in the [2.x notes](V2_NOTES.md). Older versions are in the [release notes](RELEASE_NOTES.md). What each heuristic does and what it gained is in [docs/heuristics.md](docs/heuristics.md).

## Elo by version

Every rating comes from games against Stockfish 19 at 300 ms per move. It is on Stockfish's scale, not chess.com's.

| Version | What changed | Elo, levels up to 2100 | Elo, levels up to 2500 |
|---|---|---|---|
| v2.4 | First measured rating | 1456 | — |
| v2.5 | Moves found 4 to 5 times faster, more pruning | 1553 | — |
| v2.6 | Pawn structure, tests at full speed on Windows | 1740 | — |
| v2.8 | New `fast` engine with learned weights | 2076 | 2173 |
| **v2.9** | Same engine as v2.8, four times as many games | **2010** | **2120** |

- **Compare numbers in the same column only.** The rating changes with the Stockfish levels played. v2.4 played levels up to 1700 only.
- **v2.9 is not weaker than v2.8.** Both play the same, and the v2.9 numbers replace v2.8's because they come from more games.
- **v2.5 is probably rated too low.** Windows was slowing the engine down, so much of the step to v2.6 is likely the laptop back at full speed.
- **Not listed:** v2.0 to v2.3 were never rated against Stockfish, and v2.7 plays the same as v2.6.

The games and 95% ranges are in the [2.x notes](V2_NOTES.md#rating).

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
