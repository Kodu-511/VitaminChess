import random

import pytest

from vitaminchess.core.ChessEngine import GameState
from vitaminchess.eval.evaluation import FULL_PHASE, PHASE, evaluate, taper
from vitaminchess.eval.weights import WEIGHTS
from vitaminchess.heuristics import HEURISTICS

EVALUATION = [name for name in HEURISTICS if name not in ("ordering", "quiescence")]


def flip(board):
    """The same position with the colours swapped and the board turned upside down"""
    swap = {"w": "b", "b": "w", "-": "-"}
    return [[swap[square[0]] + square[1] for square in row] for row in board[::-1]]


def random_boards(count, seed=3):
    rng = random.Random(seed)
    gs = GameState()
    boards = []
    while len(boards) < count:
        moves = gs.getValidMoves()
        if not moves or gs.draw or len(gs.moveLog) > 120:
            gs = GameState()
            continue
        gs.makeMove(rng.choice(moves))
        boards.append([list(row) for row in gs.board])
    return boards


@pytest.mark.parametrize("names", [[name] for name in EVALUATION] + [EVALUATION], ids=lambda n: "+".join(n))
def test_both_colours_are_scored_the_same(names):
    for board in random_boards(150):
        assert evaluate(board, frozenset(names)) == -evaluate(flip(board), frozenset(names))


def test_baseline_is_unchanged_from_v2_1():
    assert evaluate(GameState().board) == 0
    assert evaluate(GameState("4k3/8/8/8/4P3/8/8/4K3 w - - 0 1").board) == 110
    assert evaluate(GameState("4k3/8/8/3q4/8/8/8/4K3 w - - 0 1").board) == -940


def test_starting_position_is_full_middlegame():
    assert sum(PHASE.get(square, 0) for row in GameState().board for square in row) == FULL_PHASE
    assert taper(100, 0, FULL_PHASE) == 100 and taper(100, 0, 0) == 0 and taper(100, 0, FULL_PHASE // 2) == 50
    assert taper(100, 0, 40) == 100


def test_tapered_king_hides_in_the_middlegame_and_centralises_in_the_endgame():
    tapered = frozenset({"tapered"})
    pieces = "rnbq1rk1/pppppppp/8/8/8/8/PPPPPPPP/%s w - - 0 1"
    castled, central = (GameState(pieces % rank).board for rank in ("RNBQ1RK1", "RNBQKR2"))
    assert evaluate(castled, tapered) > evaluate(central, tapered)
    corner, centre = (GameState(fen).board for fen in ("4k3/8/8/8/8/8/4P3/K7 w - - 0 1", "4k3/8/8/8/3K4/8/4P3/8 w - - 0 1"))
    assert evaluate(centre, tapered) > evaluate(corner, tapered)


def test_every_table_is_complete():
    for stage in ("middlegame", "endgame"):
        tables = WEIGHTS["tapered"][stage]
        assert set(tables) == set("pNBRQK")
        assert all(len(table) == 8 and all(len(row) == 8 for row in table) for table in tables.values())
