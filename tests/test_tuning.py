import json

import pytest

np = pytest.importorskip("numpy")

from test_evaluation import random_boards
from vitaminchess.eval.evaluation import evaluate
from vitaminchess.eval.weights import TUNED_WEIGHTS, WEIGHTS
from vitaminchess.learning.features import GROUPS, SIZE, TERMS, design, extract, to_vector, to_weights
from vitaminchess.learning.tune import (ELO, Positions, active_columns, dump_weights, errors, fit, fit_slope,
                                        load_split, scores)


def positions(boards, results=None):
    rows, phases = zip(*(extract(board) for board in boards))
    results = np.zeros(len(rows), np.float32) if results is None else results
    return Positions(np.array(rows), np.array(phases, np.int8), results)


@pytest.mark.parametrize("weights, extra", [(WEIGHTS, set()), (TUNED_WEIGHTS, {"tuned"})], ids=["handwritten", "tuned"])
@pytest.mark.parametrize("terms", [("tapered",)] + [("tapered", t) for t in TERMS if t != "tapered"] + [tuple(TERMS)],
                         ids="+".join)
def test_features_give_the_engine_score(weights, extra, terms):
    boards = random_boards(300)
    vector = np.where(active_columns(terms), to_vector(weights), 0)
    learned = scores(positions(boards), vector)
    engine = [evaluate(board, frozenset(terms) | extra) for board in boards]
    assert np.abs(learned - engine).max() < 1.01  # the engine drops the fraction


def test_every_weight_belongs_to_one_switch():
    names = [name for groups in TERMS.values() for name in groups]
    assert sorted(names) == sorted(GROUPS)
    assert active_columns(TERMS).all()


def test_weights_survive_the_round_trip():
    data = to_weights(to_vector(WEIGHTS))
    assert all(data[name] == WEIGHTS[name] for name in data)
    assert json.loads(dump_weights(data)) == data


def test_slope_is_recovered():
    rng = np.random.default_rng(1)
    score = rng.normal(0, 200, 200000)
    results = (rng.random(len(score)) < 1 / (1 + np.exp(-0.004 * score))).astype(float)
    assert fit_slope(score, results) == pytest.approx(0.004, rel=0.03)


def test_fit_finds_better_weights():
    """Results made up from weights that value the knight more: the fit should move towards them"""
    boards = random_boards(4000)
    hand = to_vector(WEIGHTS)
    truth = hand.copy()
    truth[1] += 200
    data = positions(boards)
    chance = 1 / (1 + np.exp(-ELO * scores(data, truth)))
    data.results = (np.random.default_rng(2).random(len(boards)) < chance).astype(np.float32)
    vector = fit(data, hand, ELO, 1e-7)
    assert errors(scores(data, vector), data.results, ELO)[0] < errors(scores(data, hand), data.results, ELO)[0]
    assert vector[1] > hand[1]
    held = fit(data, hand, ELO, 1.0)
    assert np.abs(held - hand).max() < 0.1  # very strong: stays at the handwritten weights


def test_terms_that_are_off_stay_zero():
    boards = random_boards(500)
    data = positions(boards, np.tile(np.array([0, 1], np.float32), 250))
    vector = fit(data, to_vector(WEIGHTS), ELO, 1e-6, ("tapered", "pawns"))
    assert not vector[~active_columns(("tapered", "pawns"))].any()


def test_tuner_refuses_the_test_split():
    with pytest.raises(ValueError):
        load_split("test")
