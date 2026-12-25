import pytest

np = pytest.importorskip("numpy")

from test_evaluation import random_boards
from vitaminchess.eval.weights import WEIGHTS
from vitaminchess.learning import linear
from vitaminchess.learning.compare import Split, measure, mover_rows, search_pairs, to_centipawns
from vitaminchess.learning.features import extract, to_vector
from vitaminchess.learning.scored_positions import SLOPE


def turned(board):
    """The same position with the colours swapped"""
    swap = {"w": "b", "b": "w", "-": "-"}
    return [[swap[square[0]] + square[1] for square in row] for row in board[::-1]]


def make_split(boards, scores=None):
    rows, phases = zip(*(extract(board) for board in boards))
    n = len(boards)
    scores = np.zeros(n, np.float32) if scores is None else np.asarray(scores, np.float32)
    return Split(np.array(rows), np.array(phases), 1 / (1 + np.exp(-SLOPE * scores)), scores, np.ones(n, bool),
                 np.full(n, 0.5), np.arange(n) % 2 == 0, np.arange(n), np.array([[i, i + 1] for i in range(0, n - 1, 2)]), [])


def test_both_colours_look_the_same_to_the_side_to_move():
    boards = random_boards(100)
    white = np.array([extract(board)[0] for board in boards])
    black = np.array([extract(turned(board))[0] for board in boards])
    n = len(boards)
    rows = mover_rows(np.concatenate([white, black]), np.array([True] * n + [False] * n))
    assert (rows[:n] == rows[n:]).all()


def test_pairs_need_the_same_search():
    games, plies = np.array([1, 1, 1, 1, 2, 2]), np.array([5, 5, 5, 8, 8, 8])
    fromSearch = np.array([False, True, True, True, True, True])
    assert search_pairs(games, plies, fromSearch).tolist() == [[1, 2], [4, 5]]


def test_stockfish_itself_has_no_error():
    scores = np.random.default_rng(1).integers(-1400, 1400, 200)
    data = make_split(random_boards(200), scores)
    data.results = np.where(scores > 0, 1.0, 0.0)
    errors = measure(data.target, data)
    assert errors["squared_error"] == 0 and errors["right_order"] == 1 and errors["winner_picked"] == 1
    assert errors["centipawn_error"] < 0.01
    assert np.abs(to_centipawns(data.target) - scores).max() < 0.1


@pytest.mark.parametrize("model", list(linear.LOSSES))
def test_fit_finds_the_weights_behind_the_scores(model):
    boards = random_boards(3000)
    truth = np.append(to_vector(WEIGHTS), 25.0)
    truth[1] += 200 #a knight is worth more
    data = make_split(boards)
    scores = linear.score(data, truth)
    data = make_split(boards, scores)
    hand = np.append(to_vector(WEIGHTS), 0.0)
    before = np.abs(linear.score(data, hand) - scores).mean()
    vector = linear.fit(data, linear.LOSSES[model], 1e-9)
    assert np.abs(linear.score(data, vector) - scores).mean() < before / 5
    assert vector[linear.TEMPO] == pytest.approx(25, abs=5)
