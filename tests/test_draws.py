import pytest

from vitaminchess.core.ChessEngine import GameState
from helpers import play


def test_threefold_repetition_is_a_draw():
    gs = GameState()
    shuffle = ("g1f3", "g8f6", "f3g1", "f6g8")
    play(gs, *shuffle)
    gs.getValidMoves()
    assert not gs.draw  # start position seen twice
    play(gs, *shuffle)
    gs.getValidMoves()
    assert gs.draw and gs.drawReason == "threefold repetition"


def test_repetition_needs_the_same_side_to_move():
    gs = GameState("4k3/8/8/8/8/8/8/R3K3 w - - 0 1")
    play(gs, "a1a2", "e8e7", "a2a1", "e7e8", "a1a2", "e8e7", "a2a1")
    gs.getValidMoves()
    assert not gs.draw  # black to move here only once before


def test_castling_rights_make_positions_different():
    gs = GameState("r3k3/8/8/8/8/8/8/R3K3 w Qq - 0 1")
    play(gs, "a1a2", "a8a7", "a2a1", "a7a8")  # rights are gone now
    play(gs, "a1a2", "a8a7", "a2a1", "a7a8")
    gs.getValidMoves()
    assert not gs.draw  # first position had castling rights, so only two repeats
    play(gs, "a1a2", "a8a7", "a2a1", "a7a8")
    gs.getValidMoves()
    assert gs.draw


def test_fifty_move_rule():
    gs = GameState("4k3/8/8/8/8/8/8/R3K3 w - - 99 80")
    gs.getValidMoves()
    assert not gs.draw
    play(gs, "a1a2")
    assert gs.halfmoveClock == 100
    gs.getValidMoves()
    assert gs.draw and gs.drawReason == "fifty-move rule"


def test_pawn_move_and_capture_reset_the_clock():
    gs = GameState("4k3/8/8/8/8/8/4P3/R3K3 w - - 50 1")
    play(gs, "e2e4")
    assert gs.halfmoveClock == 0
    gs = GameState("4k3/8/8/8/8/8/r7/R3K3 w - - 50 1")
    play(gs, "a1a2")
    assert gs.halfmoveClock == 0
    gs.undoMove()
    assert gs.halfmoveClock == 50


def test_checkmate_beats_fifty_move_rule():
    gs = GameState("7k/8/6K1/8/8/8/8/R7 w - - 99 1")
    play(gs, "a1a8")
    gs.getValidMoves()
    assert gs.checkMate and not gs.draw


def test_fullmove_number_counts_black_moves():
    gs = GameState()
    play(gs, "e2e4")
    assert gs.fullmoveNumber == 1
    play(gs, "e7e5")
    assert gs.fullmoveNumber == 2
    gs.undoMove()
    assert gs.fullmoveNumber == 1


@pytest.mark.parametrize("fen", [
    "4k3/8/8/8/8/8/8/4K3 w - - 0 1",        # K v K
    "4k3/8/8/8/8/8/8/2B1K3 w - - 0 1",      # K+B v K
    "4k3/8/8/8/8/8/8/1N2K3 b - - 0 1",      # K+N v K
    "2b1k3/8/8/8/8/8/8/3BK3 w - - 0 1",     # bishops on same colour
])
def test_insufficient_material(fen):
    gs = GameState(fen)
    gs.getValidMoves()
    assert gs.draw and gs.drawReason == "insufficient material"


@pytest.mark.parametrize("fen", [
    "4k3/8/8/8/8/8/4P3/4K3 w - - 0 1",      # pawn
    "4k3/8/8/8/8/8/8/R3K3 w - - 0 1",       # rook
    "1b2k3/8/8/8/8/8/8/3BK3 w - - 0 1",     # bishops on opposite colours
    "4k3/8/8/8/8/8/8/1NN1K3 w - - 0 1",     # two knights can still mate
    "4kn2/8/8/8/8/8/8/2B1K3 w - - 0 1",     # bishop v knight
])
def test_sufficient_material(fen):
    gs = GameState(fen)
    gs.getValidMoves()
    assert not gs.draw
