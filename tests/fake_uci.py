"""A stand-in for Stockfish that speaks enough UCI for the tests and always plays the first legal move."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "chess"))
from vitaminchess.core.ChessEngine import GameState

gs = GameState()
settings = []
for line in sys.stdin:
    words = line.split()
    if words[0] == "uci":
        print("id name Fake 1\noption name UCI_Elo type spin default 1320 min 1320 max 3190\nuciok", flush=True)
    elif words[0] == "setoption":
        settings.append(" ".join(words[2:]))
    elif words[0] == "isready":
        print("readyok", flush=True)
    elif words[0] == "position":
        gs = GameState(" ".join(words[2:8]))
        for notation in words[9:]:
            gs.makeMove({m.getChessNotation(): m for m in gs.getValidMoves()}[notation])
    elif words[0] == "go":
        assert "UCI_LimitStrength value true" in settings and "UCI_Elo value 1400" in settings
        print("info depth 5 score cp 31 nodes 77 pv e2e4", flush=True)
        print("bestmove", gs.getValidMoves()[0].getChessNotation(), flush=True)
    elif words[0] == "quit":
        break
