import io

import pytest

from vitaminchess.core.ChessEngine import GameState
from vitaminchess.learning.dataset import (is_quiet, parse_san, quiet_positions, read_games, reject_reason, san_moves,
                                           select_games, split_of)

HEADERS = {"Result": "1-0", "Termination": "Normal", "TimeControl": "300+2", "WhiteElo": "1700", "BlackElo": "1750"}
MOVES = ("1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. O-O Nf6 5. d3 d6 6. c3 a6 7. Bb3 Ba7 8. h3 h6 9. Nbd2 O-O 10. Re1 Be6 "
         "11. Nf1 Bxb3 12. Qxb3 Qd7 13. Ng3 Rae8 14. Be3 Bxe3 15. Rxe3 d5 16. exd5 Nxd5 1-0")


def moves_of(fen, san):
    move = parse_san(GameState(fen), san)
    return move.getChessNotation()


def test_reads_headers_and_moves():
    pgn = '[Site "https://lichess.org/a"]\n[Result "1-0"]\n\n1. e4 e5 1-0\n\n[Site "https://lichess.org/b"]\n\n1. d4 *\n'
    games = list(read_games(io.StringIO(pgn)))
    assert games == [({"Site": "https://lichess.org/a", "Result": "1-0"}, "1. e4 e5 1-0"),
                     ({"Site": "https://lichess.org/b"}, "1. d4 *")]


def test_strips_everything_but_the_moves():
    text = "1. e4 { [%eval 0.2] } 1... e5?! 2. Qh5 $6 Nc6 3. Bc4 Nf6?? 4. Qxf7# 1-0"
    assert san_moves(text) == ["e4", "e5", "Qh5", "Nc6", "Bc4", "Nf6", "Qxf7"]


@pytest.mark.parametrize("fen, san, expected", [
    ("4k3/8/8/8/8/5N2/8/1N2K3 w - - 0 1", "Nbd2", "b1d2"),
    ("4k3/8/8/R7/8/8/8/R3K3 w - - 0 1", "R1a3", "a1a3"),
    ("4k3/8/8/8/1b6/2N5/8/4K1N1 w - - 0 1", "Ne2", "g1e2"),  # the other knight is pinned
    ("1r2k3/P7/8/8/8/8/8/4K3 w - - 0 1", "axb8=N", "a7b8n"),
    ("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1", "exd6", "e5d6"),
    ("r3k3/8/8/8/8/8/8/4K3 b q - 0 1", "O-O-O", "e8c8"),
])
def test_san(fen, san, expected):
    assert moves_of(fen, san) == expected


@pytest.mark.parametrize("san", ["e5", "Nd2", "hello"])
def test_san_rejects_moves_that_do_not_fit(san):
    with pytest.raises(ValueError):
        parse_san(GameState("4k3/8/8/8/8/5N2/8/1N2K3 w - - 0 1"), san)


@pytest.mark.parametrize("change", [
    {"Result": "*"}, {"Termination": "Time forfeit"}, {"TimeControl": "60+0"}, {"TimeControl": "-"},
    {"WhiteElo": "1500"}, {"WhiteElo": "?"}, {"BlackElo": "2000"},
])
def test_unsuitable_games_are_left_out(change):
    assert reject_reason(HEADERS) == ""
    assert reject_reason({**HEADERS, **change}) != ""


def test_split_depends_only_on_the_game():
    ids = ["game%d" % i for i in range(2000)]
    splits = [split_of(i) for i in ids]
    assert splits == [split_of(i) for i in ids]
    assert 0.77 < splits.count("train") / 2000 < 0.83
    assert 0.07 < splits.count("validation") / 2000 < 0.13


def test_each_game_lands_in_one_split():
    pgn = "".join("".join('[%s "%s"]\n' % item for item in {**HEADERS, "Site": "https://lichess.org/g%d" % i}.items())
                  + "\n" + MOVES + "\n\n" for i in range(40))
    games, counts = select_games(io.StringIO(pgn))
    ids = [game[0] for split in games.values() for game in split]
    assert counts["games in file"] == 40 and len(ids) == len(set(ids)) == 40


def test_quiet_positions():
    assert is_quiet(GameState())
    assert not is_quiet(GameState("4k3/8/8/3q4/4P3/8/8/4K3 w - - 0 1"))  # the queen can be taken
    assert not is_quiet(GameState("4k3/8/8/8/8/8/4q3/4K2R w - - 0 1"))  # in check
    assert not is_quiet(GameState("8/P3k3/8/8/8/8/8/4K3 w - - 0 1"))  # about to promote
    assert is_quiet(GameState("4k3/2p5/3p4/8/4P3/8/8/3QK3 w - - 0 1"))  # taking the pawn loses the queen


def test_positions_are_repeatable_and_come_from_the_game():
    moves = san_moves(MOVES)
    positions, looked = quiet_positions("abc", moves, 5)
    assert positions == quiet_positions("abc", moves, 5)[0]
    assert len(positions) == 5 and looked >= 5
    gs = GameState()
    fens = []
    for san in moves:
        fens.append(gs.getFen())
        gs.makeMove(parse_san(gs, san))
    assert all(fens[ply] == fen and ply >= 12 for ply, fen in positions)
