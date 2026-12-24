import random

import pytest

from test_engines import NAMES, POSITIONS
from vitaminchess.core.ChessEngine import GameState

TRICKY = [
    ("en passant opens the rank", "8/8/8/K2pP2r/8/8/8/7k w - d6 0 1"),
    ("en passant opens a diagonal", "4k3/8/8/2bpP3/8/8/5K2/8 w - d6 0 1"),
    ("en passant takes the checking pawn", "8/8/8/3pP3/4K3/8/8/7k w - d6 0 1"),
    ("en passant blocks a check", "7k/b7/8/2pP4/8/4K3/8/8 w - c6 0 1"),
    ("double check", "4k3/8/8/8/1b6/8/4r3/2N1K2R w K - 0 1"),
    ("king cannot step back along the check", "4k3/8/8/8/4r3/8/4K3/8 w - - 0 1"),
    ("pinned pieces", "4r1k1/8/8/b7/4B3/2N5/3P4/4K2R w K - 0 1"),
    ("pinned queen may slide", "4k3/4r3/8/8/4Q3/8/8/4K3 w - - 0 1"),
    ("promotion while in check", "3rk3/2P5/8/8/8/8/8/3K4 w - - 0 1"),
    ("no castling through an attack", "4k3/8/8/8/8/8/6p1/R3K2R w KQ - 0 1"),
]


# plays every pseudo-legal move and looks whether the king is left in check
def reference_moves(gs):
    moves = gs.getPossibleMoves()
    gs.getCastleMoves(*(gs.whiteKingLocation if gs.whiteToMove else gs.blackKingLocation), moves)
    legal = []
    for move in moves:
        gs.makeMove(move)
        gs.whiteToMove = not gs.whiteToMove
        if not gs.InCheck():
            legal.append(move.moveId)
        gs.whiteToMove = not gs.whiteToMove
        gs.undoMove()
    return legal


# compares the move lists (order included) and the position key all the way through random games
def check_random_game(fen, seed, plies=80):
    gs, rng = GameState(fen), random.Random(seed)
    for _ in range(plies):
        moves = gs.getValidMoves()
        expected = reference_moves(gs)
        assert [m.moveId for m in moves] == expected, gs.getFen()
        loud = [m.moveId for m in moves if m.isCapture or m.isPawnPromote]
        assert [m.moveId for m in gs.getCaptureMoves()] == loud, gs.getFen()
        assert gs.positionKeyLog[-1] == gs.positionKey() == GameState(gs.getFen()).positionKey(), gs.getFen()
        if not moves:
            break
        gs.makeMove(rng.choice(moves))
    while gs.moveLog:
        gs.undoMove()
    assert gs.getFen() == GameState(fen).getFen() and gs.positionKeyLog == [gs.positionKey()]


@pytest.mark.parametrize("name,fen", POSITIONS + TRICKY, ids=NAMES + [name for name, _ in TRICKY])
def test_moves_and_keys_match_the_slow_way(name, fen):
    for seed in range(4):
        check_random_game(fen, seed)


# playing and undoing every move was most of the search time
@pytest.mark.parametrize("name,fen", POSITIONS + TRICKY, ids=NAMES + [name for name, _ in TRICKY])
def test_finding_legal_moves_plays_none_of_them(name, fen, monkeypatch):
    gs = GameState(fen)
    monkeypatch.setattr(gs, "makeMove", None)
    assert gs.getValidMoves()
    gs.getCaptureMoves()


def test_position_keys_tell_positions_apart():
    fens = ["4k3/8/8/8/8/8/8/R3K2R w KQ - 0 1", "4k3/8/8/8/8/8/8/R3K2R b KQ - 0 1", "4k3/8/8/8/8/8/8/R3K2R w K - 0 1",
            "4k3/8/8/8/8/8/8/R3K1R1 w Q - 0 1", "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1", "4k3/8/8/3pP3/8/8/8/4K3 w - - 0 1"]
    keys = [GameState(fen).positionKey() for fen in fens]
    assert len(set(keys)) == len(keys)
    assert all(isinstance(key, int) for key in keys)
    # an en passant square nobody can use does not make a different position
    assert GameState("4k3/8/8/3p4/8/8/8/4K3 w - d6 0 1").positionKey() == \
        GameState("4k3/8/8/3p4/8/8/8/4K3 w - - 0 1").positionKey()
