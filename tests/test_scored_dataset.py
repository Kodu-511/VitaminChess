import random
import sys
from pathlib import Path

import numpy as np
import pytest

from vitaminchess.core.ChessEngine import GameState
from vitaminchess.engines.search import AlphaBetaEngine, SearchLimits
from vitaminchess.learning import scored_dataset
from vitaminchess.learning.dataset import san_moves
from vitaminchess.learning.scored_dataset import SamplingEngine, game_positions, read_score
from vitaminchess.learning.scored_positions import SCORE_LIMIT, load_scored

MOVES = san_moves("1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. O-O Nf6 5. d3 d6 6. c3 a6 7. Bb3 Ba7 8. h3 h6 9. Nbd2 O-O 10. Re1 Be6 "
                  "11. Nf1 Bxb3 12. Qxb3 Qd7 13. Ng3 Rae8 14. Be3 Bxe3 15. Rxe3 d5 16. exd5 Nxd5 1-0")
FAKE = [sys.executable, str(Path(__file__).with_name("fake_scorer.py"))]


def test_sampling_does_not_change_the_search():
    fen = "r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/3P1N2/PPP2PPP/RNBQK2R w KQkq - 0 5"
    plain = AlphaBetaEngine().choose_move(GameState(fen), SearchLimits(3))
    engine = SamplingEngine(5, random.Random(1))
    sampled = engine.choose_move(GameState(fen), SearchLimits(3))
    assert (plain.move.getChessNotation(), plain.score, plain.nodes) == \
        (sampled.move.getChessNotation(), sampled.score, sampled.nodes)
    assert engine.scored > 100 and len(set(engine.sample)) == 5
    assert not any(GameState(fen).InCheck() for fen in engine.sample)


def test_game_positions_are_repeatable_and_of_both_kinds():
    positions = game_positions("abc", MOVES)
    assert positions == game_positions("abc", MOVES) != game_positions("abd", MOVES)
    assert {source for _, source, _, _ in positions} == {"game", "search"}
    assert all(ply >= 12 and GameState(fen).getValidMoves() for ply, _, _, fen in positions)


def test_reads_the_last_exact_score():
    lines = ["info depth 3 score cp 31 nodes 50", "info depth 4 score cp 90 lowerbound nodes 70", "bestmove e2e4"]
    assert read_score(lines) == ("cp", 31)
    assert read_score(["info depth 3 score mate -2 nodes 5", "bestmove e2e4"]) == ("mate", -2)
    with pytest.raises(RuntimeError):
        read_score(["bestmove e2e4"])


def test_scores_are_for_white():
    scorer = scored_dataset.Scorer(command=FAKE)
    try:
        assert scorer.name == "Fake 1"
        assert scorer.score("4k3/8/8/8/8/8/4P3/4K3 w - - 0 1") == (31, None)
        assert scorer.score("4k3/8/8/8/8/8/4P3/4K3 b - - 0 1") == (-31, None)
    finally:
        scorer.close()


@pytest.fixture
def split(tmp_path, monkeypatch):
    fens = ["4k3/8/8/8/8/8/4P3/4K3 w - - 0 %d" % i for i in range(1, 6)]
    with open(tmp_path / "train-positions.csv", "w") as f:
        f.write(",".join(scored_dataset.POSITION_COLUMNS) + "\n")
        for i, fen in enumerate(fens):
            f.write("g%d,%d,%s,1,%s,%s\n" % (i // 2, i, "search" if i % 2 else "game", fen, "" if i % 2 else "0.5"))
    return tmp_path


class OneProcess:
    """Stands in for the pool, so the test's own scorer is used"""
    def __init__(self, *arguments):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *arguments):
        pass

    def imap(self, function, items, chunksize):
        return map(function, items)


def test_a_stopped_run_carries_on(split, monkeypatch):
    class Counter:
        scored = 0

        def score(self, fen):
            self.scored += 1
            return (None, 3) if fen.endswith("5") else (int(fen.split()[-1]) * 1000, None)

    monkeypatch.setattr(scored_dataset.multiprocessing, "Pool", OneProcess)
    monkeypatch.setattr(scored_dataset, "scorer", Counter())
    whole = scored_dataset.score_split("train", split, 1).read_bytes()
    assert whole.count(b"\n") == 6 and b"\r" not in whole
    lines = whole.splitlines(keepends=True)
    (split / "train.csv").unlink()
    (split / "train.part").write_bytes(b"".join(lines[:3]) + lines[3][:7])  # stopped in the middle of a line
    scored_dataset.scorer = Counter()
    assert scored_dataset.score_split("train", split, 1).read_bytes() == whole
    assert scored_dataset.scorer.scored == 3

    monkeypatch.undo()
    for data in (load_scored("train", split, 1), load_scored("train", split, 1)):  # worked out, then from the cache
        assert data.scores.tolist() == [1000, SCORE_LIMIT, SCORE_LIMIT, SCORE_LIMIT, SCORE_LIMIT]
        assert data.games.tolist() == [0, 0, 1, 1, 2] and data.fromSearch.tolist() == [False, True] * 2 + [False]
        assert np.isnan(data.results).tolist() == data.fromSearch.tolist()
        assert data.rows.shape == (5, 406) and len(data.where(data.fromSearch)) == 2
        assert ((0.5 < data.expected) & (data.expected < 1)).all()


def test_the_test_split_is_guarded(tmp_path):
    with pytest.raises(ValueError):
        load_scored("test", tmp_path)
