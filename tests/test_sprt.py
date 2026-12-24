import csv

import pytest

from vitaminchess.arena import match, sprt
from vitaminchess.engines.search import SearchLimits


def test_verdict_needs_enough_evidence():
    test = sprt.Sprt(0, 30)
    assert test.verdict([1, 0.5]) is None  # too few pairs to say anything
    assert test.verdict([1, 0, 0.5, 0.5] * 5) is None  # dead level over 20 pairs is not enough either way


def test_verdict_accepts_a_clearly_stronger_engine():
    assert sprt.Sprt(0, 30).verdict([1, 0.75, 0.5, 1] * 10) == "stronger"


def test_verdict_rejects_a_clearly_weaker_engine():
    assert sprt.Sprt(0, 30).verdict([0, 0.25, 0.5, 0] * 10) == "not stronger"


def test_level_engines_are_rejected_in_the_end():
    assert sprt.Sprt(0, 30).verdict([1, 0, 0.5, 0.5] * 200) == "not stronger"


def test_every_pair_won_counts_as_stronger():
    assert sprt.Sprt(0, 30).verdict([1] * 20) == "stronger"  # no spread at all must not divide by zero


def test_pair_scores_are_from_engine_a():
    def game(white, result):
        return match.GameRecord(white, "", "", result)
    # a is white in the first game of each pair and black in the second; an unfinished pair is left out
    records = [game("a", "1-0"), game("b", "0-1"), game("a", "1/2-1/2"), game("b", "1-0"), game("a", "1-0")]
    assert sprt.pair_scores(records) == [1, 0.25]


def test_match_stops_early_and_logs_the_games_it_played(tmp_path):
    out = tmp_path / "games.csv"
    # alpha-beta beats the random engine almost every time, so the verdict comes long before 400 games
    match.main(["alphabeta", "random", "--games", "400", "--depth", "1", "--sprt", "0", "30", "--max-plies", "30",
                "--positions", str(openings(tmp_path)), "--out", str(out)])
    with open(out, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert 2 * sprt.MIN_PAIRS <= len(rows) < 400 and len(rows) % 2 == 0


def openings(folder):
    path = folder / "openings.csv"
    path.write_text("name,fen\nqueen_up_both,7k/8/8/8/8/8/PPPPPPPP/4K3 w - - 0 1\nmate,k7/8/1K6/8/8/8/8/2Q5 w - - 0 1\n")
    return path


def test_sprt_needs_an_even_number_of_games():
    with pytest.raises(SystemExit):
        match.main(["random", "random", "--games", "3", "--sprt", "0", "30"])


def test_log_is_kept_when_a_match_is_interrupted(tmp_path, monkeypatch):
    played = []

    def play(*arguments):
        if len(played) == 2:
            raise KeyboardInterrupt
        played.append(1)
        return match.GameRecord("random", "random", "fen", "1-0", "checkmate", ["e2e4"])

    monkeypatch.setattr(match, "play_game", play)
    out = tmp_path / "games.csv"
    with pytest.raises(KeyboardInterrupt):
        match.main(["random", "random", "--games", "4", "--out", str(out)])
    with open(out, newline="", encoding="utf-8") as f:
        assert len(list(csv.DictReader(f))) == 2
