import random

import pytest

from helpers import play
from test_engines import NAMES, POSITIONS
from vitaminchess.arena.benchmark import load_positions
from vitaminchess.core.ChessEngine import GameState
from vitaminchess.engines.fast import Memory, Search, games
from vitaminchess.engines.fastboard import FastBoard, fast_perft
from vitaminchess.engines.fasteval import evaluator_for, mix
from vitaminchess.engines.search import CHECKMATE, SearchLimits, choose_move
from vitaminchess.eval.evaluation import evaluate
from vitaminchess.heuristics import DEFAULT_HEURISTICS

EVALUATORS = [frozenset({"tapered", "pawns"}), frozenset({"tapered", "pawns", "fitted"}), DEFAULT_HEURISTICS]


def fast_moves(board, side, start):
    flags = start[3]
    inCheck = board.attacked(board.kings[side], side)
    found, bad = board.captures(side, board.sets[side ^ 8], 1 << (flags >> 4) if flags > 15 else 0)
    return [entry & 4095 for entry in found + bad + board.quiets(side, flags, inCheck, [0] * 1024)]


def number(move):
    return (move.startRow * 8 + move.startCol) << 6 | move.endRow * 8 + move.endCol


# plays random games on both boards at once: same legal moves, same score, and everything push() keeps up to date is right
@pytest.mark.parametrize("heuristics", EVALUATORS, ids=["handwritten", "fitted", "shapes"])
def test_same_moves_and_scores_as_the_slow_board(heuristics):
    rng = random.Random(28)
    evaluator = evaluator_for(heuristics)
    for name, fen in list(POSITIONS) + [("start", None), ("promotions", "n1n5/PPPk4/8/8/8/8/4Kppp/5N1N b - - 0 1"),
                                        ("passant", "4k3/2p1p1p1/8/1P1P1P2/1p1p1p2/8/2P1P1P1/4K3 w - - 0 1")]:
        for _ in range(3):
            gs = GameState(fen)
            for _ in range(60):
                board = FastBoard(gs, evaluator)
                side, start = board.side, board.start
                if "shapes" not in heuristics:
                    assert abs(mix(start[1] + start[5][0], start[2], side) - (-1 if side else 1) * evaluate(gs.board, heuristics)) <= 1
                before = list(board.pieces), list(board.sets), list(board.kings)
                expected = {number(move): move for move in gs.getValidMoves() if move.promotionChoice == "Q"}
                legal = set()
                for move in fast_moves(board, side, start):
                    undo, *after = board.push(move, side, *start)
                    if not board.attacked(board.kings[side], side):
                        legal.add(move)
                        gs.makeMove(expected[move])
                        fresh = FastBoard(gs, evaluator)
                        assert fresh.pieces == board.pieces and fresh.sets == board.sets and fresh.kings == board.kings
                        assert tuple(after[:-1]) == fresh.start[:-1] and after[-1][0] == fresh.start[-1][0]
                        gs.undoMove()
                    board.pop(move, side, undo)
                    assert before == (board.pieces, board.sets, board.kings)
                assert legal == set(expected)
                if not expected or gs.draw:
                    break
                gs.makeMove(expected[rng.choice(sorted(expected))])


@pytest.mark.parametrize("fen, depth, nodes", [
    (None, 4, 197281),
    ("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 3, 97862),
    ("8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 4, 43238)])
def test_known_move_counts(fen, depth, nodes):
    assert fast_perft(FastBoard(GameState(fen), evaluator_for(DEFAULT_HEURISTICS)), depth) == nodes


KIWIPETE = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"


@pytest.mark.parametrize("name, fen", POSITIONS, ids=NAMES)
def test_keeps_its_limits_and_leaves_the_game_as_it_was(name, fen):
    gs = GameState(fen)
    before = gs.getFen()
    result = choose_move(gs, SearchLimits(depth=None, time_ms=100), "fast")
    assert result.time_ms <= 150 and result.move in gs.getValidMoves()
    assert gs.getFen() == before and not gs.moveLog
    result = choose_move(gs, SearchLimits(depth=None, nodes=2000), "fast")
    assert result.nodes <= 2000 + 256


def test_a_node_limit_repeats_exactly():
    limits = SearchLimits(depth=None, nodes=3000, seed=4)
    first, second = (choose_move(GameState(KIWIPETE), limits, "fast") for _ in range(2))
    assert (first.move, first.score, first.depth, first.nodes) == (second.move, second.score, second.depth, second.nodes)


def test_a_limit_too_short_for_depth_1_still_gives_a_legal_move():
    gs = GameState(KIWIPETE)
    result = choose_move(gs, SearchLimits(depth=None, nodes=1), "fast")
    assert result.move in gs.getValidMoves()


def test_finds_a_mate_in_two():
    # a rook ladder
    result = choose_move(GameState("6k1/8/8/8/8/8/R7/1R4K1 w - - 0 1"), SearchLimits(depth=6), "fast")
    assert result.score > CHECKMATE - 10


def test_repeating_a_position_of_the_game_counts_as_a_draw():
    # the queens went out and back, so the four positions before this one are remembered, and this one is among them
    gs = GameState("6k1/5ppp/8/8/8/q7/5PPP/3Q2K1 w - - 0 1")
    play(gs, "d1d8", "a3f8", "d8d1", "f8a3")
    board = FastBoard(gs, evaluator_for(DEFAULT_HEURISTICS))
    search = Search(gs, evaluator_for(DEFAULT_HEURISTICS), Memory(), 1e18, 1e18)
    assert len(search.seen) == 4 and board.start[0] in search.seen
    assert gs.getFen().startswith("6k1/5ppp/8/8/8/q7/5PPP/3Q2K1 w") and len(gs.moveLog) == 4


def test_memory_belongs_to_one_side_of_one_game():
    gs = GameState()
    choose_move(gs, SearchLimits(depth=3), "fast")
    assert len(games[gs]) == 1
    play(gs, "e2e4")
    choose_move(gs, SearchLimits(depth=3), "fast")
    assert len(games[gs]) == 2 and GameState() not in games


# the classic engine is frozen since v2.9: the same moves, scores and node counts on every computer (docs/benchmark.md)
FROZEN_DEPTH_5 = {
    "start": ("g1f3", 34, 6382), "italian_black": ("g8f6", -37, 7070), "kiwipete": ("e2a6", -72, 15545),
    "promotion_tactics": ("c4c5", -470, 3175), "pinned_knight": ("d7c8q", 770, 1134), "rook_endgame": ("b4f4", 83, 1776),
    "pawn_endgame": ("e1f2", 66, 1849), "promotion_race": ("a1b2", 1493, 856), "mate_in_1_white": ("c1c8", 99999, 76),
    "mate_in_1_black": ("a8a1", 99999, 43),
}


def test_the_classic_engine_is_frozen():
    for name, fen in load_positions():
        result = choose_move(GameState(fen), SearchLimits(depth=5), "fast")
        assert (result.move.getChessNotation(), result.score, result.nodes) == FROZEN_DEPTH_5[name], name
