import pytest

from vitaminchess.core.ChessEngine import GameState, STARTING_FEN, perft

# reference counts from https://www.chessprogramming.org/Perft_Results
KIWIPETE = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"
POSITION_3 = "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1"
POSITION_4 = "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1"
POSITION_5 = "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8"


@pytest.mark.parametrize("depth, nodes", [(1, 20), (2, 400), (3, 8902), (4, 197281)])
def test_perft_start_position(depth, nodes):
    assert perft(GameState(STARTING_FEN), depth) == nodes


@pytest.mark.parametrize("depth, nodes", [(1, 48), (2, 2039), (3, 97862)])
def test_perft_kiwipete(depth, nodes):
    assert perft(GameState(KIWIPETE), depth) == nodes


@pytest.mark.parametrize("fen, depth, nodes", [
    (POSITION_3, 4, 43238),   # en passant, checks along ranks
    (POSITION_4, 3, 9467),    # promotions, castling, pins
    (POSITION_5, 3, 62379),   # promotion with check
])
def test_perft_other_positions(fen, depth, nodes):
    assert perft(GameState(fen), depth) == nodes


def test_perft_leaves_the_position_unchanged():
    gs = GameState(KIWIPETE)
    perft(gs, 3)
    assert gs.getFen() == KIWIPETE
    assert len(gs.moveLog) == 0
