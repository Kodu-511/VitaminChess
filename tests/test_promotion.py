from vitaminchess.core.ChessEngine import GameState
from helpers import find_move, play


def promotions(gs, start_end):
    return sorted(m.promotionChoice for m in gs.getValidMoves()
                  if m.getChessNotation()[:4] == start_end)


def test_all_four_promotions_are_generated():
    gs = GameState("8/P6k/8/8/8/8/8/K7 w - - 0 1")
    assert promotions(gs, "a7a8") == ["B", "N", "Q", "R"]


def test_capture_promotions_are_generated():
    gs = GameState("1r5k/P7/8/8/8/8/8/K7 w - - 0 1")
    assert promotions(gs, "a7b8") == ["B", "N", "Q", "R"]
    assert promotions(gs, "a7a8") == ["B", "N", "Q", "R"]


def test_black_promotions_are_generated():
    gs = GameState("k7/8/8/8/8/8/p6K/8 b - - 0 1")
    assert promotions(gs, "a2a1") == ["B", "N", "Q", "R"]


def test_underpromotion_places_the_chosen_piece_and_undo_restores_the_pawn():
    gs = GameState("8/P6k/8/8/8/8/8/K7 w - - 0 1")
    play(gs, "a7a8n")
    assert gs.board[0][0] == "wN"
    gs.undoMove()
    assert gs.board[0][0] == "--" and gs.board[1][0] == "wp"


def test_promotion_moves_are_distinct():
    gs = GameState("8/P6k/8/8/8/8/8/K7 w - - 0 1")
    queen, knight = find_move(gs, "a7a8q"), find_move(gs, "a7a8n")
    assert queen != knight
    assert str(knight) == "a8=N"
