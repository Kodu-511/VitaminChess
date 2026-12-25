import os

import pytest

pygame = pytest.importorskip("pygame")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from vitaminchess.engines.search import SearchLimits, choose_move  # noqa: E402
from vitaminchess.core.ChessEngine import GameState  # noqa: E402
from vitaminchess.ui import ChessMain  # noqa: E402


def test_players_and_depth_come_from_the_command_line():
    args = ChessMain.parseArgs(["--white", "minimax", "--black", "random", "--depth", "2", "--time-ms", "500"])
    assert (args.white, args.black, args.depth, args.time_ms) == ("minimax", "random", 2, 500)
    assert ChessMain.parseArgs([]).black == "alphabeta"


def test_e_cycles_the_engine_side_only():
    players = {"w": "human", "b": "alphabeta"}
    seen = []
    for _ in range(4):
        ChessMain.nextEngine(players, shift=False)
        seen.append(players["b"])
    assert players["w"] == "human" and sorted(seen) == ["alphabeta", "fast", "minimax", "random"]


def test_shift_e_changes_white_when_both_sides_are_engines():
    players = {"w": "random", "b": "random"}
    ChessMain.nextEngine(players, shift=True)
    assert players["b"] == "random" and players["w"] != "random"


def test_engine_panel_draws():
    pygame.init()
    screen = pygame.display.set_mode((ChessMain.BOARD_WIDTH + ChessMain.MoveLogPanelWidth, ChessMain.BOARD_HEIGHT))
    font = pygame.font.SysFont("Arial", 14)
    result = choose_move(GameState(), SearchLimits(depth=1))
    ChessMain.drawEngineInfo(screen, {"w": "human", "b": "alphabeta"}, 3, ("alphabeta", result), font)
    ChessMain.drawEngineInfo(screen, {"w": "human", "b": "alphabeta"}, 3, None, font)
    pygame.quit()
