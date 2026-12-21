import random

from vitaminchess import VitaminChess
from vitaminchess.ChessEngine import GameState


def best_move(fen, seed):
    random.seed(seed)
    gs = GameState(fen)
    return gs, VitaminChess.findBestMove(gs, gs.getValidMoves())


# Hall of Shame #1: a stalemate is a draw, not a win
def test_stalemate_scores_zero_inside_search():
    gs = GameState("k7/2Q5/1K6/8/8/8/8/8 b - - 0 1")  # black is stalemated
    moves = gs.getValidMoves()
    assert moves == [] and gs.staleMate
    score = VitaminChess.findMoveNegaMaxAlphaBeta(gs, moves, 2, -VitaminChess.CHECKMATE,
                                                  VitaminChess.CHECKMATE, -1)
    assert score == 0


def test_engine_mates_instead_of_stalemating():
    fen = "k7/8/1K6/8/8/8/8/2Q5 w - - 0 1"  # Qc7 stalemates, Qc8 mates
    for seed in range(8):
        gs, move = best_move(fen, seed)
        gs.makeMove(move)
        gs.getValidMoves()
        assert not gs.staleMate, "seed %d played %s" % (seed, move.getChessNotation())
