from vitaminchess.ChessEngine import GameState
from helpers import find_move, play

OPEN = "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1"


def rights(gs):
    r = gs.currentCastlingRight
    return r.wks, r.wqs, r.bks, r.bqs


def test_both_sides_can_castle_when_clear():
    gs = GameState(OPEN)
    assert find_move(gs, "e1g1").isCastleMove
    assert find_move(gs, "e1c1").isCastleMove
    play(gs, "a1a2")
    assert find_move(gs, "e8g8").isCastleMove
    assert find_move(gs, "e8c8").isCastleMove


def test_castling_moves_the_rook():
    gs = GameState(OPEN)
    play(gs, "e1g1")
    assert gs.board[7][5] == "wR" and gs.board[7][7] == "--"
    play(gs, "e8c8")
    assert gs.board[0][3] == "bR" and gs.board[0][0] == "--"


# Hall of Shame #4: moving a rook must only remove the right on its own side
def test_moving_a1_rook_removes_only_white_queenside():
    gs = GameState(OPEN)
    play(gs, "a1a2")
    assert rights(gs) == (True, False, True, True)
    play(gs, "e8e7", "a2a1", "e7e8")
    assert find_move(gs, "e1c1") is None
    assert find_move(gs, "e1g1") is not None


def test_moving_h1_rook_removes_only_white_kingside():
    gs = GameState(OPEN)
    play(gs, "h1h2")
    assert rights(gs) == (False, True, True, True)


def test_moving_black_rooks_removes_black_rights():
    gs = GameState(OPEN)
    play(gs, "e1e2", "a8a7")
    assert rights(gs) == (False, False, True, False)
    play(gs, "e2e1", "h8h7")
    assert rights(gs) == (False, False, False, False)


def test_rook_moving_on_other_files_keeps_rights():
    gs = GameState("r3k2r/8/8/8/8/8/8/1R2K1R1 w kq - 0 1")
    play(gs, "b1b2")
    assert rights(gs) == (False, False, True, True)


def test_capturing_a_rook_removes_its_right():
    gs = GameState("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
    play(gs, "a1a8")
    assert rights(gs) == (True, False, True, False)


def test_no_castling_out_of_check():
    gs = GameState("4k3/8/8/8/8/8/4r3/R3K2R w KQ - 0 1")
    assert find_move(gs, "e1g1") is None
    assert find_move(gs, "e1c1") is None


def test_no_castling_through_or_into_check():
    gs = GameState("4k3/8/8/8/8/8/5r2/R3K2R w KQ - 0 1")
    assert find_move(gs, "e1g1") is None  # f1 attacked
    gs = GameState("4k3/8/8/8/8/8/6r1/R3K2R w KQ - 0 1")
    assert find_move(gs, "e1g1") is None  # g1 attacked


def test_no_castling_when_blocked():
    gs = GameState("4k3/8/8/8/8/8/8/RN2K1NR w KQ - 0 1")
    assert find_move(gs, "e1g1") is None
    assert find_move(gs, "e1c1") is None


def test_queenside_allowed_when_only_b1_attacked():
    gs = GameState("4k3/8/8/8/8/8/1r6/R3K3 w Q - 0 1")
    assert find_move(gs, "e1c1") is not None
