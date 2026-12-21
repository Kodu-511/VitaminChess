import pytest

from vitaminchess.core.ChessEngine import GameState, STARTING_FEN

KIWIPETE = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"


def test_starting_fen_matches_default_board():
    assert GameState(STARTING_FEN).board == GameState().board
    assert GameState().getFen() == STARTING_FEN


@pytest.mark.parametrize("fen", [
    STARTING_FEN,
    KIWIPETE,
    "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
    "rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3",
    "4k3/8/8/8/8/8/8/4K3 b - - 37 80",
])
def test_fen_round_trip(fen):
    assert GameState(fen).getFen() == fen


def test_fen_fields_are_loaded():
    gs = GameState("rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w Kq f6 4 3")
    assert gs.whiteToMove
    assert gs.enPassantPossible == (2, 5)
    rights = gs.currentCastlingRight
    assert (rights.wks, rights.wqs, rights.bks, rights.bqs) == (True, False, False, True)
    assert gs.halfmoveClock == 4
    assert gs.fullmoveNumber == 3
    assert gs.whiteKingLocation == (7, 4)
    assert gs.blackKingLocation == (0, 4)


def test_king_locations_from_fen():
    gs = GameState("8/8/3k4/8/8/8/1K6/8 b - - 0 1")
    assert gs.whiteKingLocation == (6, 1)
    assert gs.blackKingLocation == (2, 3)
    assert not gs.whiteToMove


@pytest.mark.parametrize("bad", [
    "8/8/8/8/8/8/8 w - - 0 1",
    "9/8/8/8/8/8/8/8 w - - 0 1",
    "8/8/8/8/8/8/8/8 x - - 0 1",
    "8/8/8/8/8/8/8/7X w - - 0 1",
])
def test_bad_fen_raises(bad):
    with pytest.raises(ValueError):
        GameState(bad)
