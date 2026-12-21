from vitaminchess.core.ChessEngine import GameState
from helpers import find_move, play, sq


def test_white_can_capture_en_passant():
    gs = GameState("4k3/3p4/8/4P3/8/8/8/4K3 b - - 0 1")
    play(gs, "d7d5")
    assert gs.enPassantPossible == sq("d6")
    move = find_move(gs, "e5d6")
    assert move is not None and move.isEnpassantMove


def test_black_can_capture_en_passant():
    # Hall of Shame #3
    gs = GameState("4k3/8/8/8/3p4/8/4P3/4K3 w - - 0 1")
    play(gs, "e2e4")
    assert gs.enPassantPossible == sq("e3")
    move = find_move(gs, "d4e3")
    assert move is not None and move.isEnpassantMove
    gs.makeMove(move)
    assert gs.board[4][4] == "--"  # the e4 pawn is gone
    assert gs.board[5][4] == "bp"


def test_en_passant_expires_after_one_move():
    gs = GameState("4k3/8/8/8/3p4/8/4P3/4K3 w - - 0 1")
    play(gs, "e2e4", "e8e7", "e1e2")
    assert find_move(gs, "d4e3") is None
