import csv
import sys
from pathlib import Path

import pytest

from vitaminchess.arena import experiments, match, tactics, uci
from vitaminchess.core.ChessEngine import GameState
from vitaminchess.engines.search import SearchLimits

FAKE = [sys.executable, str(Path(__file__).with_name("fake_uci.py"))]
MATE_IN_TWO = {"id": "m2", "rating": 1000, "fen": "7k/8/8/8/8/8/R7/1R4K1 b - - 0 1", "moves": "h8g8 a2a7 g8f8 b1b8"}


def test_stockfish_player_plays_a_legal_game(monkeypatch):
    monkeypatch.setattr(uci, "find_stockfish", lambda: FAKE)
    records = match.run_match("alphabeta", "stockfish:1400", 2, SearchLimits(depth=1), SearchLimits(time_ms=50),
                              maxPlies=12, seed=1)
    assert [(r.white, r.black) for r in records] == [("alphabeta", "stockfish:1400"), ("stockfish:1400", "alphabeta")]
    assert records[0].whiteHeuristics != "" and records[0].blackHeuristics == ""
    for record in records:
        gs = GameState(record.startFen)
        for notation in record.moves:
            gs.makeMove({m.getChessNotation(): m for m in gs.getValidMoves()}[notation])


def test_stockfish_player_reads_the_search_info():
    player = uci.StockfishPlayer(1400, match.START_FEN, FAKE)
    try:
        result = player.choose_move(GameState(), SearchLimits(time_ms=50))
    finally:
        player.close()
    assert (player.version, result.score, result.depth, result.nodes) == ("Fake 1", 31, 5, 77)
    assert uci.readInfo(["info depth 3 score mate -2 nodes 9"])[0] == -uci.MATE_SCORE + 2


def test_stockfish_rejects_a_rating_it_cannot_play():
    with pytest.raises(ValueError):
        uci.StockfishPlayer(1000, match.START_FEN, FAKE)


def test_player_names():
    assert match.player_name("stockfish:1500") == "stockfish:1500"
    for bad in ("stockfish:", "stockfish", "nobody"):
        with pytest.raises(Exception):
            match.player_name(bad)


def test_puzzle_is_solved_only_with_every_move():
    solved = tactics.solve(MATE_IN_TWO, "alphabeta", SearchLimits(depth=3))
    assert (solved["solved"], solved["first_move"], solved["moves_found"], solved["moves_needed"]) == (1, 1, 2, 2)
    # a wrong answer key for the second move, which is not mate, must fail it there
    wrong = dict(MATE_IN_TWO, moves="h8g8 a2a7 g8f8 b1b2 f8g8 b2b1")
    wrong["fen"] = MATE_IN_TWO["fen"].replace("R7/1R4K1", "R7/1Q4K1")
    row = tactics.solve(dict(wrong, moves="h8g8 a2a3"), "alphabeta", SearchLimits(depth=3))
    assert (row["solved"], row["first_move"]) == (0, 0)


def test_another_checkmate_also_counts():
    puzzle = {"id": "m1", "rating": 700, "fen": "k7/7p/1K6/8/8/8/8/2Q5 b - - 0 1", "moves": "h7h6 c1h1"}
    assert tactics.solve(puzzle, "alphabeta", SearchLimits(depth=2, seed=1))["solved"] == 1


def test_puzzle_choice_is_repeatable_and_filtered():
    def row(i, **changes):
        return dict({"PuzzleId": "p%d" % i, "FEN": "f", "Moves": "a b", "Rating": str(600 + i), "RatingDeviation": "75",
                     "Popularity": "95", "NbPlays": "5000", "Themes": "fork"}, **changes)
    rows = [row(i) for i in range(2000)] + [row(5000, Rating="700", Popularity="10"), row(5001, Rating="3000")]
    picked = tactics.pick_puzzles(rows, 5)
    assert len(picked) == 25 and picked == tactics.pick_puzzles(rows[::-1], 5)
    assert not {"p5000", "p5001"} & {p["id"] for p in picked}


def test_every_planned_match_is_valid():
    names = [name for name, _ in experiments.MATCHES + experiments.STOCKFISH]
    assert len(names) == len(set(names))
    for _, arguments in experiments.MATCHES + experiments.STOCKFISH:
        assert int(arguments[arguments.index("--games") + 1]) % experiments.TRIAL_GAMES == 0


def test_rating_estimate_recovers_a_known_rating():
    # 50% against 1500 and the expected 24% against 1700 both point at 1500
    results = [(1500, 1.0)] * 50 + [(1500, 0.0)] * 50 + [(1700, 1.0)] * 24 + [(1700, 0.0)] * 76
    rating, low, high = experiments.estimate_rating(results)
    assert abs(rating - 1500) < 5 and low < rating < high


def test_trials_split_a_match_into_whole_opening_rounds():
    rows = [{"result": "1-0" if i % 2 == 0 else "0-1"} for i in range(50)] + [{"result": "1/2-1/2"}] * 50
    assert experiments.trial_scores(rows) == [1.0, 0.5]


def test_v2_5_plan_has_its_own_logs_and_settings(monkeypatch):
    for name in ("LOGS", "FIXED_DEPTH", "EQUAL_TIME", "MATCHES", "STOCKFISH", "STOCKFISH_LEVELS", "TACTICS_PLAYERS"):
        monkeypatch.setattr(experiments, name, getattr(experiments, name))  # put the v2.4 plan back afterwards
    old = dict(experiments.STOCKFISH)
    experiments.use_release("v2.5")
    assert experiments.LOGS.name == "v2.5"
    test_every_planned_match_is_valid()
    assert "version:v2.4.2" in dict(experiments.MATCHES)["v2.5-against-v2.4"]
    # same settings as v2.4 at the same levels, apart from the engine's own heuristics, so the ratings compare
    new = dict(experiments.STOCKFISH)
    for name, arguments in old.items():
        assert [a for a in new[name] if "heuristics" not in a] == [a for a in arguments if "heuristics" not in a]
    assert len(new) > len(old)


def test_benchmark_keeps_the_settings_of_v2_8(monkeypatch):
    for name in ("LOGS", "FIXED_DEPTH", "EQUAL_TIME", "MATCHES", "STOCKFISH", "STOCKFISH_LEVELS", "TACTICS_PLAYERS"):
        monkeypatch.setattr(experiments, name, getattr(experiments, name))
    experiments.use_release("v2.8")
    old, puzzles = dict(experiments.STOCKFISH), experiments.TACTICS_PLAYERS
    experiments.use_release("v2.9")
    assert experiments.LOGS.name == "v2.9" and experiments.TACTICS_PLAYERS == puzzles
    test_every_planned_match_is_valid()
    # the rating match differs from v2.8 in the number of games and nothing else
    new = dict(experiments.STOCKFISH)
    assert new.keys() == old.keys()
    for name, arguments in old.items():
        changed = list(arguments)
        changed[changed.index("--games") + 1] = "200"
        assert new[name] == changed
