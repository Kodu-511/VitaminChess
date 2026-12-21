import csv

from vitaminchess.arena import benchmark, match
from vitaminchess.core.ChessEngine import GameState
from vitaminchess.engines.search import SearchLimits


def test_benchmark_writes_one_row_per_search(tmp_path):
    positions = benchmark.load_positions()[:2]
    out = tmp_path / "bench.csv"
    benchmark.main(["--engines", "minimax,alphabeta", "--depths", "1,2", "--out", str(out),
                    "--positions", str(benchmark.DEFAULT_POSITIONS)])
    with open(out, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == len(benchmark.load_positions()) * 2 * 2
    assert list(rows[0]) == benchmark.COLUMNS
    assert {row["position"] for row in rows} >= {name for name, _ in positions}
    for row in rows:
        assert int(row["nodes"]) > 0 and float(row["time_ms"]) >= 0
    # the benchmark shows the v2.1 check too: equal root values at equal depth
    values = {}
    for row in rows:
        values.setdefault((row["position"], row["depth"]), set()).add(row["score"])
    assert all(len(v) == 1 for v in values.values())


def test_benchmark_with_time_limit_uses_iterative_deepening():
    rows = benchmark.run_benchmark(benchmark.load_positions()[:1], ["alphabeta"], [3], time_ms=60000)
    assert rows[0]["depth"] == 3 and rows[0]["time_limit_ms"] == 60000


def test_game_ends_with_a_result():
    record = match.play_game("alphabeta", "random", SearchLimits(depth=2), SearchLimits(seed=3),
                             "k7/8/1K6/8/8/8/8/2Q5 w - - 0 1")
    assert (record.result, record.reason, record.moves) == ("1-0", "checkmate", ["c1c8"])


def test_move_limit_adjudicates_a_draw():
    record = match.play_game("random", "random", SearchLimits(seed=1), SearchLimits(seed=2), maxPlies=6)
    assert record.result == "1/2-1/2" and len(record.moves) == 6


def test_match_swaps_colours_and_replays_legally(tmp_path):
    records = match.run_match("alphabeta", "random", 2, SearchLimits(depth=1), SearchLimits(),
                              maxPlies=40, seed=5)
    assert [(r.white, r.black) for r in records] == [("alphabeta", "random"), ("random", "alphabeta")]
    for record in records:
        gs = GameState(record.startFen)
        for uci in record.moves:
            legal = {m.getChessNotation(): m for m in gs.getValidMoves()}
            gs.makeMove(legal[uci])
    wins, draws, losses = match.score_for_a(records)
    assert wins + draws + losses == 2 and losses == 0
    out = match.write_games(records, tmp_path / "games.csv")
    with open(out, newline="", encoding="utf-8") as f:
        assert len(list(csv.DictReader(f))) == 2


def test_same_seed_replays_the_same_games():
    first = match.run_match("random", "random", 2, SearchLimits(), SearchLimits(), maxPlies=20, seed=9)
    second = match.run_match("random", "random", 2, SearchLimits(), SearchLimits(), maxPlies=20, seed=9)
    assert [r.moves for r in first] == [r.moves for r in second]
