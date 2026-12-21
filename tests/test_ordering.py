import pytest

from test_engines import NAMES, POSITIONS
from vitaminchess.core.ChessEngine import GameState
from vitaminchess.engines.ordering import MoveOrderer
from vitaminchess.engines.search import SearchLimits, choose_move
from vitaminchess.heuristics import (DEFAULT_HEURISTICS, HEURISTICS, describe_heuristics, parse_heuristics)

OFF = frozenset()
ON = frozenset({"ordering"})
KIWIPETE = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"


def ordered(fen, orderer=None, ply=0):
    return [m.getChessNotation() for m in (orderer or MoveOrderer()).order(GameState(fen).getValidMoves(), ply)]


# ordering may only change how fast the answer is found, never the answer
@pytest.mark.parametrize("name,fen", POSITIONS, ids=NAMES)
def test_ordering_keeps_the_root_value(name, fen):
    for depth in (1, 2):
        plain = choose_move(GameState(fen), SearchLimits(depth=depth, heuristics=OFF))
        fast = choose_move(GameState(fen), SearchLimits(depth=depth, heuristics=ON))
        assert plain.score == fast.score


def test_ordering_visits_fewer_nodes():
    plain = choose_move(GameState(KIWIPETE), SearchLimits(depth=3, heuristics=OFF))
    fast = choose_move(GameState(KIWIPETE), SearchLimits(depth=3, heuristics=ON))
    assert plain.score == fast.score and fast.nodes < plain.nodes


def test_most_valuable_victim_then_least_valuable_attacker():
    # the queen on d5 can be taken by the pawn or the rook, and the pawn on h6 by the bishop
    moves = ordered("4k3/8/7p/3q4/4P3/4B3/8/3RK3 w - - 0 1")
    assert moves[:3] == ["e4d5", "d1d5", "e3h6"]


def test_queen_promotion_comes_before_quiet_moves():
    moves = ordered("8/4P2k/8/8/8/8/8/K7 w - - 0 1")
    assert moves[:4] == ["e7e8q", "e7e8r", "e7e8b", "e7e8n"]


def test_killers_come_after_captures_and_before_history():
    gs = GameState(KIWIPETE)
    moves = {m.getChessNotation(): m for m in gs.getValidMoves()}
    orderer = MoveOrderer()
    orderer.cutoff(moves["a2a3"], 5, 7)  # a killer at another ply, so here it only has history
    orderer.cutoff(moves["g2g3"], 1, 2)
    orderer.cutoff(moves["a2a4"], 1, 2)
    result = [m.getChessNotation() for m in orderer.order(gs.getValidMoves(), 2)]
    captures = [m for m in result if moves[m].isCapture]
    assert result[:len(captures)] == captures
    assert result[len(captures):len(captures) + 3] == ["a2a4", "g2g3", "a2a3"]


def test_captures_are_not_stored_as_killers():
    gs = GameState(KIWIPETE)
    capture = next(m for m in gs.getValidMoves() if m.isCapture)
    orderer = MoveOrderer()
    orderer.cutoff(capture, 3, 1)
    assert not orderer.killers and not orderer.history


def test_heuristics_text_round_trips():
    assert parse_heuristics("all") == frozenset(HEURISTICS)
    assert parse_heuristics("default") == DEFAULT_HEURISTICS
    assert parse_heuristics("none") == frozenset()
    assert parse_heuristics("ordering") == {"ordering"}
    assert parse_heuristics("-ordering") == DEFAULT_HEURISTICS - {"ordering"}
    assert describe_heuristics(ON) == "ordering" and describe_heuristics(OFF) == "none"
    with pytest.raises(ValueError):
        parse_heuristics("crystal_ball")
