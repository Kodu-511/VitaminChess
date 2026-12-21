import copy

import pytest

from vitaminchess.core.ChessEngine import GameState
from helpers import find_move, play


def test_start_position_has_twenty_moves():
    moves = GameState().getValidMoves()
    assert len(moves) == 20
    assert sorted(m.getChessNotation() for m in moves if m.pieceMoved[1] == "N") == [
        "b1a3", "b1c3", "g1f3", "g1h3"]


def test_pinned_piece_cannot_leave_the_pin():
    gs = GameState("4k3/4r3/8/8/8/8/4N3/4K3 w - - 0 1")
    assert all(m.pieceMoved != "wN" for m in gs.getValidMoves())


def test_king_cannot_step_into_check():
    gs = GameState("4k3/8/8/8/8/8/3r4/4K3 w - - 0 1")
    # d2 rook covers rank 2 and the d file; only Kf1 or Kxd2 stay legal
    assert sorted(m.getChessNotation() for m in gs.getValidMoves()) == ["e1d2", "e1f1"]


def test_check_is_detected_and_must_be_answered():
    gs = GameState("4k3/8/8/8/8/8/8/R3K2r w - - 0 1")
    assert gs.InCheck()
    for move in gs.getValidMoves():
        gs.makeMove(move)
        gs.whiteToMove = not gs.whiteToMove
        assert not gs.InCheck(), move.getChessNotation()
        gs.whiteToMove = not gs.whiteToMove
        gs.undoMove()


def test_fools_mate_is_checkmate():
    gs = GameState()
    play(gs, "f2f3", "e7e5", "g2g4", "d8h4")
    assert gs.getValidMoves() == []
    assert gs.checkMate and not gs.staleMate


def test_back_rank_mate():
    gs = GameState("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")
    play(gs, "a1a8")
    gs.getValidMoves()
    assert gs.checkMate


def test_stalemate():
    gs = GameState("k7/8/1K6/8/8/8/8/2Q5 w - - 0 1")
    play(gs, "c1c7")
    assert gs.getValidMoves() == []
    assert gs.staleMate and not gs.checkMate


def test_en_passant_that_exposes_the_king_is_illegal():
    gs = GameState("8/8/8/K2pP2r/8/8/8/7k w - d6 0 1")
    assert find_move(gs, "e5d6") is None


def snapshot(gs):
    rights = gs.currentCastlingRight
    return {
        "board": copy.deepcopy(gs.board),
        "turn": gs.whiteToMove,
        "castling": (rights.wks, rights.wqs, rights.bks, rights.bqs),
        "en passant": gs.enPassantPossible,
        "kings": (gs.whiteKingLocation, gs.blackKingLocation),
        "mate flags": (gs.checkMate, gs.staleMate, gs.draw, gs.drawReason),
        "clocks": (gs.halfmoveClock, gs.fullmoveNumber),
        "repetition": dict(gs.positionCounts),
        "log": len(gs.moveLog),
        "fen": gs.getFen(),
    }


@pytest.mark.parametrize("fen", [
    "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    "rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3",
    "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 b kq - 0 1",
    "4k3/8/8/8/8/8/8/R3K2R w KQ - 98 60",
])
def test_make_then_undo_restores_everything(fen):
    gs = GameState(fen)
    gs.getValidMoves()
    before = snapshot(gs)
    for move in gs.getValidMoves():
        gs.makeMove(move)
        gs.getValidMoves()  # sets mate and draw flags for the new position
        gs.undoMove()
        gs.getValidMoves()
        assert snapshot(gs) == before, move.getChessNotation()


def test_undo_after_checkmate_clears_the_flag():
    gs = GameState()
    play(gs, "f2f3", "e7e5", "g2g4", "d8h4")
    gs.getValidMoves()
    assert gs.checkMate
    gs.undoMove()
    gs.getValidMoves()
    assert not gs.checkMate
