import pytest

np = pytest.importorskip("numpy")

from vitaminchess.learning.evaluate import game_bootstrap
from vitaminchess.learning.player_games import read_game

MOVES = " ".join("%d. Nf3 Nf6 %d. Ng1 Ng8" % (i, i + 1) for i in range(1, 17, 2))
GAME = {"rules": "chess", "rated": True, "url": "https://www.chess.com/game/live/12", "pgn": '[Result "1-0"]\n\n' + MOVES + " 1-0\n",
        "white": {"result": "win", "rating": 900}, "black": {"result": "resigned", "rating": 950}}


def test_bootstrap_resamples_whole_games():
    rng = np.random.default_rng(1)
    perGame = rng.normal(0.1, 1, 400)
    single = game_bootstrap(np.arange(400), perGame)
    repeated = game_bootstrap(np.repeat(np.arange(400), 10), np.repeat(perGame, 10))
    assert single[0] < perGame.mean() < single[1]
    # ten copies of a game are still one game, so the range must not shrink
    assert repeated[1] - repeated[0] == pytest.approx(single[1] - single[0], rel=0.1)


def test_player_games():
    assert read_game(GAME) == ("12", "1-0", MOVES + " 1-0")


@pytest.mark.parametrize("change", [
    {"rules": "chess960"}, {"rated": False}, {"black": {"result": "timeout", "rating": 950}},
    {"black": {"result": "resigned", "rating": 1200}}, {"pgn": '[Result "1-0"]\n\n1. e4 1-0\n'},
])
def test_unsuitable_player_games_are_left_out(change):
    assert isinstance(read_game({**GAME, **change}), str)
