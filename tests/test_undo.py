from vitaminchess.ui import ChessMain
from vitaminchess.core.ChessEngine import GameState
from helpers import play


# Hall of Shame #6: undo against the engine must give the turn back to the human
def test_undo_against_engine_takes_back_both_plies():
    gs = GameState()
    play(gs, "e2e4", "e7e5")  # human (white) then engine (black)
    ChessMain.undoTurn(gs, playerOne=True, playerTwo=False)
    assert len(gs.moveLog) == 0
    assert gs.whiteToMove


def test_undo_after_human_mates_engine_takes_back_one_ply():
    gs = GameState("rnbqkbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b KQkq - 0 2")
    play(gs, "d8h4")  # human (black) mates the engine
    ChessMain.undoTurn(gs, playerOne=False, playerTwo=True)  # human is black
    assert len(gs.moveLog) == 0
    assert not gs.whiteToMove


def test_undo_two_humans_takes_back_one_ply():
    gs = GameState()
    play(gs, "e2e4", "e7e5")
    ChessMain.undoTurn(gs, playerOne=True, playerTwo=True)
    assert len(gs.moveLog) == 1
    assert not gs.whiteToMove


def test_undo_on_empty_log_is_safe():
    gs = GameState()
    ChessMain.undoTurn(gs, playerOne=True, playerTwo=False)
    assert gs.whiteToMove and len(gs.moveLog) == 0
