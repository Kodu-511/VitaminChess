import pytest

from test_engines import NAMES, POSITIONS
from vitaminchess.core.ChessEngine import GameState
from vitaminchess.engines import search
from vitaminchess.engines.search import CHECKMATE, SearchLimits, choose_move
from vitaminchess.heuristics import DEFAULT_HEURISTICS

KIWIPETE = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"
SLACK_MS = 50


# a clock that moves 1 ms per evaluation, so these tests do not depend on the speed of the computer
@pytest.fixture
def clock(monkeypatch):
    class Clock:
        now = 0.0

        def perf_counter(self):
            return self.now

    fake = Clock()
    realEvaluate = search.evaluate

    def evaluate(*arguments):
        fake.now += 0.001
        return realEvaluate(*arguments)

    monkeypatch.setattr(search, "time", fake)
    monkeypatch.setattr(search, "evaluate", evaluate)
    return fake


# depth 1 used to run without a clock, and quiescence can make depth 1 very long
@pytest.mark.parametrize("name,fen", POSITIONS, ids=NAMES)
def test_default_engine_keeps_its_time_limit(name, fen, clock):
    result = choose_move(GameState(fen), SearchLimits(depth=None, time_ms=100))
    assert result.time_ms <= 100 + SLACK_MS


# "italian_black" finishes depth 1 without ordering in seconds, not hours, so a regression fails instead of hanging
def test_quiescence_without_ordering_keeps_its_time_limit(clock):
    fen = dict(POSITIONS)["italian_black"]
    limits = SearchLimits(depth=None, time_ms=100, heuristics=DEFAULT_HEURISTICS - {"ordering"})
    assert choose_move(GameState(fen), limits).time_ms <= 100 + SLACK_MS


def test_a_limit_too_short_for_depth_1_still_gives_a_sensible_move(clock):
    gs = GameState(KIWIPETE)
    result = choose_move(gs, SearchLimits(depth=None, time_ms=1))
    assert result.depth == 0 and abs(result.score) < CHECKMATE
    assert result.move in gs.getValidMoves()
    assert gs.getFen() == KIWIPETE and not gs.moveLog


def test_a_node_limit_stops_the_search_at_the_same_place_every_time():
    limits = SearchLimits(depth=None, nodes=500)
    first, second = (choose_move(GameState(KIWIPETE), limits) for _ in range(2))
    assert first.nodes == second.nodes == 501
    assert (first.move, first.score, first.depth) == (second.move, second.score, second.depth)
