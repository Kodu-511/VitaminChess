import pytest

from test_engines import NAMES, POSITIONS
from test_rules import snapshot
from test_time_limit import clock  # the fake clock fixture
from vitaminchess.core.ChessEngine import GameState
from vitaminchess.engines.search import CHECKMATE, SearchLimits, choose_move, get_engine, SearchStats
from vitaminchess.heuristics import DEFAULT_HEURISTICS

PRUNING = ("null_move", "late_moves", "leaf_pruning")
BASE = DEFAULT_HEURISTICS - set(PRUNING)
FULL = BASE | set(PRUNING)
MIDDLEGAME = "r1bq1rk1/pp2bppp/2n1pn2/2pp4/3P1B2/2PBPN2/PP1N1PPP/R2QK2R w KQ - 0 8"


def run(fen, depth, heuristics, time_ms=None):
    gs = GameState(fen)
    result = choose_move(gs, SearchLimits(depth=depth, heuristics=heuristics, time_ms=time_ms))
    assert gs.getFen() == GameState(fen).getFen() and not gs.moveLog
    return result


@pytest.mark.parametrize("name,fen", POSITIONS + [("en passant", "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1")],
                         ids=NAMES + ["en passant"])
def test_a_null_move_only_passes_the_turn(name, fen):
    gs = GameState(fen)
    gs.getValidMoves()
    before = snapshot(gs)
    gs.makeNullMove()
    assert gs.whiteToMove != before["turn"] and gs.board == before["board"] and gs.enPassantPossible == ()
    assert gs.positionKeyLog[-1] == gs.positionKey()
    gs.undoMove()
    gs.getValidMoves()
    assert snapshot(gs) == before and gs.positionKeyLog[-1] == gs.positionKey()


@pytest.mark.parametrize("name", PRUNING)
def test_each_one_visits_fewer_nodes(name):
    assert run(MIDDLEGAME, 4, BASE | {name}).nodes < run(MIDDLEGAME, 4, BASE).nodes


@pytest.mark.parametrize("fen,depth,plies", [
    ("6k1/5ppp/8/8/8/8/5PPP/3RR1K1 w - - 0 1", 3, 1),  # back rank
    ("7k/8/8/8/8/8/R7/1R4K1 w - - 0 1", 4, 3),  # two rooks walk the king down
    ("r1bq2r1/b4pk1/p1pp1p2/1p2pP2/1P2P1PB/3P4/1PPQ2P1/R3K2R w KQ - 0 1", 4, 3),  # queen sacrifice on h6
])
def test_forced_mates_are_still_found(fen, depth, plies):
    assert run(fen, depth, FULL).score == CHECKMATE - plies


# with only pawns, having to move can be what loses, so passing would prove something false
def test_no_null_move_without_pieces(monkeypatch):
    monkeypatch.setattr(GameState, "makeNullMove", None)
    run("8/k7/3p4/p2P1p2/P2P1P2/8/8/K7 w - - 0 1", 6, FULL)


def test_a_defended_pawn_is_still_left_alone():
    assert run("4k3/8/4p3/3p4/8/8/3Q4/4K3 w - - 0 1", 1, FULL).move.getChessNotation() != "d2d5"


def test_draws_are_still_seen_at_the_last_ply():
    gs = GameState("6k1/8/8/8/8/8/8/K6Q b - - 0 1")
    gs.positionCounts[gs.positionKeyLog[-1]] = 3
    assert get_engine("alphabeta").alphaBeta(gs, 0, 1, -CHECKMATE, CHECKMATE, SearchStats(FULL)) == 0
    gs = GameState("6k1/8/8/8/8/8/8/K6Q b - - 100 80")  # fifty moves each without a capture or pawn move
    assert get_engine("alphabeta").alphaBeta(gs, 0, 1, -CHECKMATE, CHECKMATE, SearchStats(FULL)) == 0


def test_running_out_of_time_inside_a_null_move_leaves_the_game_unchanged(clock):
    for time_ms in range(20, 400, 7):
        run(MIDDLEGAME, None, FULL, time_ms)
