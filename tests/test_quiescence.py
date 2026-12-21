import pytest

from test_engines import NAMES, POSITIONS
from vitaminchess.core.ChessEngine import GameState
from vitaminchess.engines.search import CHECKMATE, SearchLimits, choose_move
from vitaminchess.eval.evaluation import evaluate

OFF = frozenset({"ordering"})
ON = frozenset({"ordering", "quiescence"})


def search(fen, depth, heuristics):
    return choose_move(GameState(fen), SearchLimits(depth=depth, heuristics=heuristics))


def test_sees_that_a_pawn_is_defended():
    # at depth 1 Qxd5 looks like a free pawn, but exd5 wins the queen
    fen = "4k3/8/4p3/3p4/8/8/3Q4/4K3 w - - 0 1"
    assert search(fen, 1, OFF).move.getChessNotation() == "d2d5"
    assert search(fen, 1, ON).move.getChessNotation() != "d2d5"


def test_quiet_position_scores_the_same():
    fen = "4k3/pppp4/8/8/8/8/4PPPP/4K3 w - - 0 1"
    assert search(fen, 2, OFF).score == search(fen, 2, ON).score
    assert search(fen, 2, ON).qnodes == 0


def test_checks_at_the_horizon_are_resolved():
    # Qxf7 is mate one ply after the last full-depth move
    fen = "r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 0 1"
    result = search(fen, 1, ON)
    assert result.score == CHECKMATE - 1 and result.move.getChessNotation() == "h5f7"


# a plain reference with no cutoffs and no ordering: alpha-beta must find exactly the same value
def reference(gs, depth):
    moves = gs.getValidMoves()
    if not moves:
        return -CHECKMATE + len(gs.moveLog) if gs.checkMate else 0
    if gs.draw:
        return 0
    if depth == 0:
        return referenceQuiet(gs)
    return best_of(gs, moves, lambda: reference(gs, depth - 1))


def referenceQuiet(gs):
    inCheck = gs.InCheck()
    if gs.insufficientMaterial():
        return 0
    moves = gs.getValidMoves()
    if inCheck:
        if not moves:
            return -CHECKMATE + len(gs.moveLog)
        if gs.draw:
            return 0
        return best_of(gs, moves, lambda: referenceQuiet(gs))
    static = evaluate(gs.board) * (1 if gs.whiteToMove else -1)
    loud = [m for m in moves if (m.promotionChoice == "Q" if m.isPawnPromote else m.isCapture)]
    return max(static, best_of(gs, loud, lambda: referenceQuiet(gs)))


def best_of(gs, moves, value):
    best = -CHECKMATE - 1
    for move in moves:
        gs.makeMove(move)
        best = max(best, -value())
        gs.undoMove()
    return best


# only positions with few captures: without cutoffs the busy ones take minutes
SMALL = {"start", "rook_endgame", "pawn_endgame", "promotion_race", "mate_in_1_white", "mate_in_1_black"}
REFERENCE = [p for p in POSITIONS if p[0] in SMALL] + [
    ("exchanges", "3r2k1/5ppp/2n1p3/3p4/2PP4/2N1P3/5PPP/3R2K1 w - - 0 1"),
    ("exchanges_black", "3r2k1/5ppp/2n1p3/3p4/2PP4/2N1P3/5PPP/3R2K1 b - - 0 1"),
    ("checks", "6k1/5ppp/8/3q4/8/2N5/5PPP/3R2K1 b - - 0 1")]


@pytest.mark.parametrize("name,fen", REFERENCE, ids=[name for name, _ in REFERENCE])
def test_matches_an_unpruned_reference(name, fen):
    for heuristics in (ON, frozenset({"quiescence"})):
        for depth in (1,) if name.startswith("exchanges") else (1, 2):
            assert search(fen, depth, heuristics).score == reference(GameState(fen), depth)


@pytest.mark.parametrize("name,fen", POSITIONS, ids=NAMES)
def test_capture_generator_matches_the_full_generator(name, fen):
    gs = GameState(fen)
    for move in gs.getValidMoves():
        gs.makeMove(move)
        before = gs.getFen()
        captures = sorted(m.moveId for m in gs.getCaptureMoves())
        assert gs.getFen() == before
        assert captures == sorted(m.moveId for m in gs.getValidMoves() if m.isCapture or m.isPawnPromote)
        gs.undoMove()


def test_search_leaves_the_game_unchanged():
    gs = GameState("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1")
    before = gs.getFen()
    result = choose_move(gs, SearchLimits(depth=2, heuristics=ON))
    assert gs.getFen() == before and not gs.moveLog and 0 < result.qnodes < result.nodes
