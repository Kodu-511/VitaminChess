import random

import pytest

from vitaminchess.core.ChessEngine import GameState
from vitaminchess.eval import evaluation
from vitaminchess.eval.evaluation import FULL_PHASE, PHASE, evaluate, taper
from vitaminchess.eval.pawns import pawnStructure
from vitaminchess.eval.pieces import attackScore, shieldScore
from vitaminchess.eval.weights import FITTED, FITTED_WEIGHTS, HANDWRITTEN, TUNED, TUNED_WEIGHTS, WEIGHTS
from vitaminchess.heuristics import HEURISTICS

DOUBLED, ISOLATED = HANDWRITTEN.doubled, HANDWRITTEN.isolated
PASSED_MIDDLEGAME, PASSED_ENDGAME = HANDWRITTEN.passedMiddlegame, HANDWRITTEN.passedEndgame
TYPICAL, MOBILITY_ENDGAME = HANDWRITTEN.typical, HANDWRITTEN.mobilityEndgame
MISSING_SHIELD, OPEN_FILE = HANDWRITTEN.missingShield, HANDWRITTEN.openFile
ATTACKERS, ATTACK_MAX = HANDWRITTEN.attackers, HANDWRITTEN.attackMax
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
    for weights in (WEIGHTS, TUNED_WEIGHTS, FITTED_WEIGHTS):
        for stage in ("middlegame", "endgame"):
            tables = weights["tapered"][stage]
            assert set(tables) == set("pNBRQK")
            assert all(len(table) == 8 and all(len(row) == 8 for row in table) for table in tables.values())


def test_tuned_switch_uses_the_tuned_weights():
    board = GameState("4k3/8/8/8/4P3/8/8/4K3 w - - 0 1").board
    table = TUNED_WEIGHTS["tapered"]["endgame"]
    expected = TUNED_WEIGHTS["material"]["p"] + table["p"][4][4] + table["K"][7][4] - table["K"][7][4]
    assert evaluate(board, frozenset({"tapered", "tuned"})) == expected
    pawnTerms = TUNED_WEIGHTS["pawns"]
    assert evaluate(board, frozenset({"tapered", "tuned", "pawns"})) == \
        expected + pawnTerms["isolated"][1] + pawnTerms["passed_endgame"][3]
    assert evaluate(board, frozenset({"tuned"})) == evaluate(board)  # the v2.1 tables have no tuned version


def test_fitted_switch_uses_the_fitted_weights_and_wins_over_tuned():
    board = GameState("4k3/8/8/8/4P3/8/8/4K3 w - - 0 1").board
    table = FITTED_WEIGHTS["tapered"]["endgame"]
    expected = FITTED_WEIGHTS["material"]["p"] + table["p"][4][4]
    assert evaluate(board, frozenset({"tapered", "fitted"})) == expected
    assert evaluate(board, frozenset({"tapered", "fitted", "tuned"})) == expected


def pawns(*names):
    return tuple((8 - int(name[1]), "abcdefgh".index(name[0])) for name in names)


def total(*terms):
    return tuple(sum(values) for values in zip(*terms))


def passed(rank):
    return PASSED_MIDDLEGAME[rank - 1], PASSED_ENDGAME[rank - 1]


def test_pawn_structure_terms():
    wall = pawns("a7", "b7", "c7", "d7", "e7", "f7", "g7", "h7")  # stops every pawn from being passed
    assert pawnStructure(pawns("a2", "b2", "c2", "d2", "e2", "f2", "g2", "h2"), wall) == (0, 0)
    # a lone pawn is isolated and passed
    assert pawnStructure(pawns("e4"), ()) == total(ISOLATED, passed(4))
    # neighbours are not isolated
    assert pawnStructure(pawns("e4", "d4"), ()) == total(passed(4), passed(4))
    # two pawns on one file: one doubled penalty, both isolated
    assert pawnStructure(pawns("e4", "e3"), ()) == total(DOUBLED, ISOLATED, ISOLATED, passed(4), passed(3))
    # an enemy pawn ahead on a neighbouring file stops it being passed; one level with it does not
    assert pawnStructure(pawns("e4"), pawns("d5")) == (0, 0)
    assert pawnStructure(pawns("e5"), pawns("d5")) == total(passed(5), [-v for v in passed(4)])
    # the a and h files are not neighbours
    assert pawnStructure(pawns("a4", "h4"), ()) == total(ISOLATED, ISOLATED, passed(4), passed(4))


def test_pawn_switch_changes_the_score():
    board = GameState("4k3/8/8/8/4P3/8/8/4K3 w - - 0 1").board
    assert evaluate(board, frozenset({"pawns"})) == 110 + ISOLATED[1] + PASSED_ENDGAME[3]


def test_mobility_counts_reachable_squares():
    mobility = frozenset({"mobility"})
    free = GameState("4k3/8/8/8/8/8/8/1N2K3 w - - 0 1").board  # 3 squares: a3, c3, d2
    plain = evaluate(free)
    extra = evaluate(free, mobility) - plain
    assert extra == (3 - TYPICAL["N"]) * MOBILITY_ENDGAME["N"]  # knight weights are equal in both stages
    blocked = GameState("4k3/8/8/8/8/P1P5/3P4/1N2K3 w - - 0 1").board  # own pawns take all three squares
    assert evaluate(blocked, mobility) - evaluate(blocked) == (0 - TYPICAL["N"]) * MOBILITY_ENDGAME["N"]


def test_king_attack_needs_two_attackers():
    assert attackScore(0, 0) == attackScore(1, ATTACKERS["Q"]) == 0
    assert attackScore(2, 30) == 30 and attackScore(3, 45) == 90
    assert attackScore(6, 90) == ATTACK_MAX


def test_pawn_shield():
    g1 = (7, 6)
    assert shieldScore(g1, pawns("f2", "g2", "h2"), -1) == 0
    assert shieldScore(g1, pawns("f2", "g3", "h3"), -1) == 0
    assert shieldScore(g1, pawns("f2", "g4", "h2"), -1) == MISSING_SHIELD
    assert shieldScore(g1, pawns("f2", "h2"), -1) == MISSING_SHIELD + OPEN_FILE
    assert shieldScore((7, 7), pawns("g2", "h2"), -1) == 0  # a king on the edge has only two files
    assert shieldScore((0, 6), pawns("f7", "g7", "h7"), 1) == 0  # black's pawns stand the other way


def test_king_safety_prefers_an_intact_shield():
    safety = frozenset({"king_safety"})
    fen = "r1bq1rk1/pppp1ppp/2n2n2/4p3/4P3/2N2N2/%s/R1BQ1RK1 w - - 0 1"
    whole, broken = (GameState(fen % rank).board for rank in ("PPPP1PPP", "PPPPP1P1"))
    assert evaluate(whole, safety) - evaluate(whole) > evaluate(broken, safety) - evaluate(broken)


# the default evaluation has its own faster path, which must never disagree with the plain sum
@pytest.mark.parametrize("name", ["handwritten", "tuned", "fitted"])
def test_packed_tables_match_the_plain_sum(name):
    middlegame, endgame, weights = {
        "handwritten": (evaluation.MIDDLEGAME, evaluation.ENDGAME, HANDWRITTEN),
        "tuned": (evaluation.TUNED_MIDDLEGAME, evaluation.TUNED_ENDGAME, TUNED),
        "fitted": (evaluation.FITTED_MIDDLEGAME, evaluation.FITTED_ENDGAME, FITTED)}[name]
    queens = GameState("QQQQQQQQ/QQQQQQQQ/8/k7/8/7K/8/8 w - - 0 1").board  # far from zero on both sides
    for board in random_boards(150) + [queens, GameState("qqqqqqqq/qqqqqqqq/8/k7/8/7K/8/8 w - - 0 1").board]:
        total = [0, 0, 0]
        for row in range(8):
            for col in range(8):
                square = board[row][col]
                if square != "--":
                    total[0] += middlegame[square][row][col]
                    total[1] += endgame[square][row][col]
                    total[2] += PHASE[square]
        assert evaluation.packedScore(board, evaluation.PACKED[weights]) == evaluation.taper(*total)
