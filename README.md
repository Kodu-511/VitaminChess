<div align="center">

<img src="assets/banner.svg" alt="VitaminChess" width="100%">

![Python](https://img.shields.io/badge/Python-3-3776AB?style=for-the-badge&logo=python&logoColor=white)
![pygame](https://img.shields.io/badge/pygame-board-6AA84F?style=for-the-badge)
![Course](https://img.shields.io/badge/course-AI--211-A3E635?style=for-the-badge)
![Status](https://img.shields.io/badge/status-cooking-orange?style=for-the-badge)

</div>

## About

An AI-based chess engine that was originally a high school hobby project, now turned into a 3rd semester project for the course AI-211.

The engine's original strength is around 400 Elo (estimated) at depth 3. The goal of this project is to get that up to 1000 Elo with reasonable compute time.

<div align="center">
<img src="assets/gameplay.png" alt="VitaminChess board with the move log" width="640">
</div>

## Requirements and setup

- Python 3
- pygame

```bash
git clone https://github.com/Kodu-511/VitaminChess.git
cd VitaminChess
pip install pygame
python chess/vitaminchess/ui/ChessMain.py
```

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

### v2.0.0 (Latest)

Same search as v1.0, but the rules are now right.

| Change | What it means |
|---|---|
| Full rules | Underpromotion, threefold repetition, fifty-move rule, insufficient material |
| FEN loader | `GameState(fen)` starts from any position |
| Perft | Move generation matches the reference counts: start position to depth 4, Kiwipete to depth 3 |
| Tests | Legal moves, check, mate, stalemate, castling, en passant, promotion, make/undo |
| Layout | `core/` rules, `engines/` search, `eval/` scoring, `ui/` pygame, all under `chess/vitaminchess/` |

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

Known bugs in v1.0 (Legacy). They get ticked off, with a comment, as they die.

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
