import random

from vitaminchess.engines import VitaminChess
from vitaminchess.core.ChessEngine import GameState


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


# Hall of Shame #2: when every move loses, still return a legal move
def test_engine_returns_a_move_when_every_move_loses():
    fen = "7k/8/6K1/8/8/8/8/R7 b - - 0 1"  # Kg8 is forced, then Ra8 mates
    for seed in range(4):
        gs, move = best_move(fen, seed)
        assert move is not None
        assert move in gs.getValidMoves()


def test_engine_prefers_the_fastest_mate():
    fen = "k7/8/1K6/8/8/8/8/2Q5 w - - 0 1"  # Qc8 mates now, other moves mate later
    for seed in range(8):
        gs, move = best_move(fen, seed)
        gs.makeMove(move)
        gs.getValidMoves()
        assert gs.checkMate, "seed %d played %s" % (seed, move.getChessNotation())


def test_mate_scores_include_distance():
    gs = GameState("k7/8/1K6/8/8/8/8/2Q5 w - - 0 1")
    VitaminChess.findBestMove(gs, gs.getValidMoves())
    score = VitaminChess.findMoveNegaMaxAlphaBeta(gs, gs.getValidMoves(), VitaminChess.DEPTH,
                                                  -VitaminChess.CHECKMATE, VitaminChess.CHECKMATE, 1)
    assert score == VitaminChess.CHECKMATE - 1


def test_drawn_positions_score_zero_inside_search():
    gs = GameState("4k3/8/8/8/8/8/8/2B1K3 w - - 0 1")  # a lone bishop cannot win
    moves = gs.getValidMoves()
    assert gs.draw
    score = VitaminChess.findMoveNegaMaxAlphaBeta(gs, moves, 2, -VitaminChess.CHECKMATE,
                                                  VitaminChess.CHECKMATE, 1)
    assert score == 0
