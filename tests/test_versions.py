import subprocess

import pytest

from vitaminchess.arena import experiments, match, versions
from vitaminchess.core.ChessEngine import GameState
from vitaminchess.engines.search import SearchLimits, choose_move
from vitaminchess.heuristics import DEFAULT_HEURISTICS


def has(revision):
    return subprocess.run(["git", "rev-parse", "--verify", "--quiet", revision + "^{commit}"],
                          cwd=versions.REPO_ROOT, capture_output=True).returncode == 0


pytestmark = pytest.mark.skipif(not has("v2.3.3"), reason="needs the git history with the v2.3.3 tag")
KIWIPETE = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"


@pytest.fixture
def player():
    player = versions.VersionPlayer("v2.3.3", KIWIPETE)
    yield player
    player.close()


def test_runs_the_code_of_that_version(player):
    assert "bestStaticMove" not in (player.folder / "chess/vitaminchess/engines/search.py").read_text(encoding="utf-8")
    assert player.search_file.startswith(str(player.folder))


def test_plays_the_position_it_is_given(player):
    gs = GameState(KIWIPETE)
    for _ in range(2):
        result = player.choose_move(gs, SearchLimits(depth=1))
        assert result.move in gs.getValidMoves()
        assert result.depth == 1 and result.nodes > 0
        gs.makeMove(result.move)


def test_own_default_heuristics_unless_told_otherwise(player):
    gs = GameState(KIWIPETE)
    default = player.choose_move(gs, SearchLimits(depth=1, heuristics=DEFAULT_HEURISTICS))
    plain = player.choose_move(gs, SearchLimits(depth=1, heuristics=frozenset()))
    assert default.nodes > plain.nodes and plain.qnodes == 0


def test_match_against_an_older_version():
    first, second = match.run_match("alphabeta", "version:v2.3.3", 2, SearchLimits(depth=1), SearchLimits(depth=1),
                                    maxPlies=4)
    assert (first.black, second.white) == ("version:v2.3.3", "version:v2.3.3")
    assert len(first.moves) == len(second.moves) == 4


def test_unknown_version_is_rejected():
    with pytest.raises(ValueError):
        versions.checkout("no-such-version")


# v2.8 added the fast engine and plays it by default. The search module's own default stayed alphabeta.
def test_newer_versions_play_the_fast_engine():
    frozen = experiments.FROZEN.removeprefix(versions.VERSION)
    if not has(frozen):
        pytest.skip("needs the git history with the frozen engine")
    player = versions.VersionPlayer(frozen, KIWIPETE)
    try:
        old = player.choose_move(GameState(KIWIPETE), SearchLimits(depth=4))
    finally:
        player.close()
    new = choose_move(GameState(KIWIPETE), SearchLimits(depth=4), "fast")
    assert (old.move.getChessNotation(), old.score, old.nodes) == (new.move.getChessNotation(), new.score, new.nodes)
