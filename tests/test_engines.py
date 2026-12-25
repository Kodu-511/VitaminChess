import csv
from pathlib import Path

import pytest

from vitaminchess.core.ChessEngine import GameState
from vitaminchess.engines import search
from vitaminchess.engines.search import SearchLimits, choose_move, get_engine
from vitaminchess.heuristics import DEFAULT_HEURISTICS

POSITIONS_FILE = Path(__file__).resolve().parent.parent / "bench" / "positions.csv"
with open(POSITIONS_FILE, newline="", encoding="utf-8") as f:
    POSITIONS = [(row["name"], row["fen"]) for row in csv.DictReader(f)]
NAMES = [name for name, _ in POSITIONS]
# unpruned minimax at depth 3 takes too long on the busy middlegames, so depth 3 runs on these
DEPTH_3 = {"start", "rook_endgame", "pawn_endgame", "promotion_race", "mate_in_1_white", "mate_in_1_black"}


# quiescence searches past the depth limit and the pruning ones skip moves, which minimax never does, so they are off
# when the values are compared
SAME_DEPTH = DEFAULT_HEURISTICS - {"quiescence", "null_move", "late_moves", "leaf_pruning"}


def search_both(fen, depth):
    results = {}
    for engine in ("minimax", "alphabeta"):
        gs = GameState(fen)
        results[engine] = choose_move(gs, SearchLimits(depth=depth, heuristics=SAME_DEPTH), engine)
    return results["minimax"], results["alphabeta"]


# v2.1 done-when: minimax and alpha-beta agree on the root value at equal depth.
# Moves can differ when two moves tie, so only values are compared.
@pytest.mark.parametrize("depth", [1, 2])
@pytest.mark.parametrize("name,fen", POSITIONS, ids=NAMES)
def test_minimax_and_alphabeta_agree_on_root_value(name, fen, depth):
    minimax, alphabeta = search_both(fen, depth)
    assert minimax.score == alphabeta.score
    assert minimax.depth == alphabeta.depth == depth


# "pvs" and "table" may search a move twice, so the node counts are only compared without them
@pytest.mark.parametrize("name,fen", POSITIONS, ids=NAMES)
def test_plain_alphabeta_never_visits_more_nodes_than_minimax(name, fen):
    for depth in (1, 2):
        limits = SearchLimits(depth=depth, heuristics=SAME_DEPTH - {"pvs", "table"})
        minimax, alphabeta = (choose_move(GameState(fen), limits, engine) for engine in ("minimax", "alphabeta"))
        assert alphabeta.score == minimax.score and alphabeta.nodes <= minimax.nodes


@pytest.mark.parametrize("name,fen", [p for p in POSITIONS if p[0] in DEPTH_3], ids=sorted(DEPTH_3, key=NAMES.index))
def test_minimax_and_alphabeta_agree_at_depth_3(name, fen):
    minimax, alphabeta = search_both(fen, 3)
    assert minimax.score == alphabeta.score


def test_position_file_loads_and_every_position_has_moves():
    assert len(POSITIONS) >= 10
    for name, fen in POSITIONS:
        assert GameState(fen).getValidMoves(), name


def test_scores_are_from_the_side_to_move():
    # the same material edge must score positive for whoever has it and is to move
    white_up = GameState("4k3/8/8/8/8/8/8/Q3K3 w - - 0 1")
    black_up = GameState("q3k3/8/8/8/8/8/8/4K3 b - - 0 1")
    for engine in ("random", "minimax", "alphabeta", "fast"):
        assert choose_move(white_up, SearchLimits(depth=1), engine).score > 0
        assert choose_move(black_up, SearchLimits(depth=1), engine).score > 0


def test_mirrored_positions_score_the_same():
    white = GameState("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1")
    black = GameState("r3k2r/pppbbppp/2n2q1P/1P2p3/3pn3/BN2PNP1/P1PPQPB1/R3K2R b KQkq - 0 1")
    assert choose_move(white, SearchLimits(depth=2)).score == choose_move(black, SearchLimits(depth=2)).score


@pytest.mark.parametrize("engine", ["random", "minimax", "alphabeta", "fast"])
def test_search_leaves_the_game_unchanged(engine):
    gs = GameState("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1")
    before = (gs.getFen(), len(gs.moveLog), gs.checkMate, gs.staleMate, gs.draw)
    result = choose_move(gs, SearchLimits(depth=2), engine)
    assert result.move in gs.getValidMoves()
    assert (gs.getFen(), len(gs.moveLog), gs.checkMate, gs.staleMate, gs.draw) == before


def test_result_reports_search_effort():
    gs = GameState()
    minimax = choose_move(gs, SearchLimits(depth=2), "minimax")
    alphabeta = choose_move(gs, SearchLimits(depth=2), "alphabeta")
    assert minimax.nodes == 1 + 20 + 400 and minimax.cutoffs == 0
    assert alphabeta.cutoffs > 0 and alphabeta.nodes < minimax.nodes
    assert minimax.time_ms > 0 and alphabeta.time_ms > 0


def test_depth_is_configurable():
    gs = GameState()
    for depth in (1, 2, 3):
        assert choose_move(gs, SearchLimits(depth=depth)).depth == depth


def test_iterative_deepening_stops_at_the_time_limit():
    gs = GameState("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1")
    fen = gs.getFen()
    result = choose_move(gs, SearchLimits(depth=None, time_ms=300), "alphabeta")
    assert result.move in gs.getValidMoves()
    assert result.time_ms < 300 + 200  # tests/test_time_limit.py checks the limit without depending on the computer
    assert gs.getFen() == fen and len(gs.moveLog) == 0


def test_iterative_deepening_stops_at_the_depth_cap():
    result = choose_move(GameState(), SearchLimits(depth=2, time_ms=60000), "alphabeta")
    assert result.depth == 2


def test_iterative_deepening_matches_fixed_depth_value():
    for heuristics in (DEFAULT_HEURISTICS, DEFAULT_HEURISTICS - {"table"}):
        fixed = choose_move(GameState(), SearchLimits(depth=3, heuristics=heuristics), "alphabeta")
        deepened = choose_move(GameState(), SearchLimits(depth=3, time_ms=60000, heuristics=heuristics), "alphabeta")
        assert deepened.score == fixed.score and deepened.depth == fixed.depth == 3


def test_seed_makes_the_random_engine_reproducible():
    picks = {choose_move(GameState(), SearchLimits(seed=7), "random").move.moveId for _ in range(5)}
    assert len(picks) == 1


def test_unknown_engine_is_rejected():
    with pytest.raises(ValueError):
        get_engine("stockfish")


def test_search_keeps_no_module_level_state():
    source = Path(search.__file__).read_text(encoding="utf-8")
    assert "global " not in source
    assert not hasattr(search, "nextMove") and not hasattr(search, "DEPTH")
