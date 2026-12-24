import pytest

from test_engines import DEPTH_3, NAMES, POSITIONS
from vitaminchess.core.ChessEngine import GameState
from vitaminchess.engines import search
from vitaminchess.engines.search import CHECKMATE, SearchLimits, choose_move
from vitaminchess.engines.table import EXACT, LOWER, UPPER, PositionTable

PLAIN = frozenset({"ordering", "tapered"})
KIWIPETE = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"


def run(fen, depth, heuristics, time_ms=None):
    return choose_move(GameState(fen), SearchLimits(depth=depth, heuristics=heuristics, time_ms=time_ms))


# up to depth 4 no position can come back at another depth, so remembering it must not change the value
@pytest.mark.parametrize("extra", [{"table"}, {"pvs"}, {"table", "pvs"}, {"table", "pvs", "quiescence"}],
                         ids=lambda extra: "+".join(sorted(extra)))
@pytest.mark.parametrize("name,fen", POSITIONS, ids=NAMES)
def test_root_value_is_unchanged(name, fen, extra):
    plain = PLAIN | (extra & {"quiescence"})
    for depth in (1, 2, 3, 4) if name in DEPTH_3 else (1, 2):
        assert run(fen, depth, plain | extra).score == run(fen, depth, plain).score


@pytest.mark.parametrize("extra", [{"table"}, {"pvs"}], ids=["table", "pvs"])
def test_works_without_move_ordering(extra):
    assert run(KIWIPETE, 2, frozenset({"tapered"}) | extra).score == run(KIWIPETE, 2, frozenset({"tapered"})).score


def test_table_visits_fewer_nodes():
    fen = "8/k7/3p4/p2P1p2/P2P1P2/8/8/K7 w - - 0 1"  # locked pawns: the kings reach every square by many routes
    assert run(fen, 7, PLAIN | {"table"}).nodes < 0.5 * run(fen, 7, PLAIN).nodes


# with the best move of the last iteration first, iterative deepening costs little more than one deep search
def test_the_table_move_is_searched_first(monkeypatch):
    firsts = []
    original = search.AlphaBetaEngine.searchRoot

    def searchRoot(self, state, moves, depth, stats):
        remembered = stats.table.move(state.positionKeyLog[-1])
        order = stats.arrange(moves, 0, remembered)
        firsts.append((remembered, order[0].moveId))
        return original(self, state, moves, depth, stats)

    monkeypatch.setattr(search.AlphaBetaEngine, "searchRoot", searchRoot)
    run(KIWIPETE, 3, PLAIN | {"table"}, time_ms=60000)
    assert firsts[0][0] is None
    assert len(firsts) == 3 and all(remembered == first for remembered, first in firsts[1:])


def test_bounds_only_answer_when_they_settle_the_window():
    table = PositionTable()
    table.store(1, 3, 0, 50, LOWER, 77)
    assert table.probe(1, 3, 0, 0, 50) == 50  # at least 50 is enough to beat beta = 50
    assert table.probe(1, 3, 0, 0, 60) is None
    table.store(2, 3, 0, 50, UPPER, None)
    assert table.probe(2, 3, 0, 50, 90) == 50
    assert table.probe(2, 3, 0, 40, 90) is None
    table.store(3, 3, 0, 50, EXACT, 5)
    assert table.probe(3, 3, 0, -10, 10) == 50
    assert table.probe(3, 4, 0, -10, 10) is None  # not searched deep enough
    assert table.probe(4, 0, 0, -10, 10) is None
    assert table.move(1) == 77 and table.move(4) is None


def test_mate_scores_count_from_the_node_not_the_root():
    table = PositionTable()
    # mate in 2 plies from a node at ply 3 is 5 plies from the root; reached at ply 7 it is 9
    table.store(1, 2, 3, CHECKMATE - 5, EXACT, 9)
    assert table.probe(1, 2, 7, -10, 10) == CHECKMATE - 9
    table.store(2, 2, 3, -(CHECKMATE - 5), EXACT, 9)
    assert table.probe(2, 2, 7, -10, 10) == -(CHECKMATE - 9)


def test_a_deeper_result_is_not_overwritten():
    table = PositionTable()
    table.store(1, 5, 0, 50, EXACT, 7)
    table.store(1, 2, 0, 10, EXACT, 8)
    assert table.probe(1, 5, 0, -10, 10) == 50


def test_table_does_not_grow_without_end(monkeypatch):
    table = PositionTable(size=100)
    for key in range(1000):
        table.store(key, 1, 0, 0, EXACT, None)
    assert len(table.entries) <= 100


# the best move of the last finished depth is searched first, so what an unfinished depth found is at least as good
def test_an_unfinished_depth_can_still_improve_the_move(monkeypatch):
    calls = []

    def searchRoot(self, state, moves, depth, stats):
        calls.append(depth)
        if depth == 1:
            stats.rootBest = moves[0], 10
            return stats.rootBest
        stats.rootBest = moves[1], 20
        raise search.SearchTimeout

    monkeypatch.setattr(search.AlphaBetaEngine, "searchRoot", searchRoot)
    gs = GameState()
    second = gs.getValidMoves()[1]
    result = choose_move(gs, SearchLimits(depth=5, time_ms=60000, heuristics=PLAIN | {"table"}))
    assert (result.move, result.score, result.depth) == (second, 20, 1)
