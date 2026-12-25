import pytest

np = pytest.importorskip("numpy")

from test_evaluation import random_boards
from vitaminchess.core.ChessEngine import GameState
from vitaminchess.eval.weights import WEIGHTS
from vitaminchess.learning import final, linear, pairs
from vitaminchess.learning.compare import Split, measure, mover_rows, search_pairs, to_centipawns
from vitaminchess.learning.features import extract, to_vector
from vitaminchess.learning.scored_positions import SLOPE
from vitaminchess.learning.trees import Trees, columns, train_boosted, train_forest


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


def test_piece_pairs_see_the_side_to_move():
    white = pairs.pieces_of("4k3/8/8/3p4/8/5N2/8/4K3 w - - 0 1")
    black = pairs.pieces_of("4k3/8/5n2/8/3P4/8/8/4K3 b - - 0 1") #the same with the colours swapped
    assert white == black
    assert white == [64 + 5 * 8 + 5, 5 * 64 + 7 * 8 + 4, 384 + 4 * 8 + 3, 384 + 5 * 64 + 7 * 8 + 4]


def test_pair_score_is_the_sum_over_all_pairs():
    fens = ["4k3/8/8/3p4/8/5N2/8/4K3 w - - 0 1", "8/8/8/8/8/8/8/K1k5 b - - 0 1"]
    weights = np.random.default_rng(1).normal(size=pairs.WEIGHTS)
    for fen, found in zip(fens, pairs.Pairs(fens).score(weights)):
        places = pairs.pieces_of(fen)
        assert found == pytest.approx(sum(weights[a * pairs.PLACES + b] for i, a in enumerate(places)
                                          for b in places[i + 1:]))


def test_pair_fit_learns_what_single_pieces_cannot_say():
    """A knight and a bishop are good together and bad apart: no sum of single pieces can say that"""
    fens = ["4k3/8/8/8/8/8/8/%sK3 w - - 0 1" % pieces for pieces in ("NB2", "N3", "1B2", "4")] * 500
    target = np.array([0.6, 0.4, 0.4, 0.6] * 500)
    data = pairs.Pairs(fens)
    weights, _, history = pairs.fit(data, np.zeros(2000), target, 1e-10, lambda w: float(
        ((linear.expected(data.score(w)) - target) ** 2).mean()), epochs=100, step=10.0)
    assert history[-1] < 0.001 < ((target - target.mean()) ** 2).mean()


def test_tree_columns_hold_the_material():
    boards = random_boards(20)
    x = columns(make_split(boards), np.arange(20))
    for row, board in zip(x, boards):
        pieces = [square for line in board for square in line]
        assert [int(v) for v in row[-6:-1]] == [pieces.count("w" + kind) - pieces.count("b" + kind) for kind in "pNBRQ"]
    assert (x[:, -1] == np.arange(20)).all()


def test_tree_walk_by_hand():
    #is column 2 at most 0.5? yes: 0.25; no: is column 0 at most 1? yes: 0.5, no: 1
    trees = Trees.join([(np.array([2, -1, 0, -1, -1]), np.array([0.5, 0, 1, 0, 0]), np.array([1, 0, 3, 0, 0]),
                         np.array([2, 0, 4, 0, 0]), np.array([0, 0.25, 0, 0.5, 1]))] * 2, 0.1)
    x = np.array([[5, 0, 0], [1, 0, 1], [2, 0, 1]], np.float32)
    assert trees.predict(x) == pytest.approx([0.6, 1.1, 2.1])


@pytest.mark.parametrize("model", ["forest", "boosted"])
def test_saved_trees_answer_like_scikit_learn(model, tmp_path, monkeypatch):
    ensemble = pytest.importorskip("sklearn.ensemble")
    name, train, settings = {
        "forest": ("RandomForestRegressor", train_forest, {"n_estimators": 5, "min_samples_leaf": 3}),
        "boosted": ("HistGradientBoostingRegressor", train_boosted, {"max_iter": 20, "max_leaf_nodes": 8})}[model]
    fitted = []

    class Kept(getattr(ensemble, name)):
        def fit(self, *args, **kwargs):
            fitted.append(super().fit(*args, **kwargs))
            return fitted[-1]

    monkeypatch.setattr(ensemble, name, Kept)
    rng = np.random.default_rng(1)
    x = rng.integers(-3, 4, (600, 6)).astype(np.float32)
    target = 1 / (1 + np.exp(-x[:, 0] * x[:, 1] + x[:, 2]))
    trees = train(x, target, settings, (x[:100], target[:100]))
    trees.save(tmp_path / "trees.npz")
    assert Trees.load(tmp_path / "trees.npz").predict(x) == pytest.approx(fitted[0].predict(x), abs=1e-6)


def test_left_out_terms_stay_zero():
    data = make_split(random_boards(500), np.random.default_rng(1).integers(-300, 300, 500))
    vector = linear.fit(data, linear.logistic_loss, 1e-7, iterations=3, terms=linear.FAST_TERMS)
    off = ~np.append(linear.active_columns(linear.FAST_TERMS), True)
    assert off.any() and (vector[off] == 0).all() and vector[linear.TEMPO] != 0


def test_adding_pairs_square_by_square_gives_the_same_score():
    fens = ["r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R %s KQkq - 0 1" % side for side in "wb"]
    weights = np.triu(np.random.default_rng(1).normal(size=(pairs.PLACES, pairs.PLACES)), 1).ravel()
    add = final.pair_adder(weights)
    assert [add(GameState(fen).board, " w " in fen) for fen in fens] == pytest.approx(pairs.Pairs(fens).score(weights))


def test_walking_the_trees_one_position_at_a_time_gives_the_same_answer():
    trees = Trees.join([(np.array([2, -1, 0, -1, -1]), np.array([0.5, 0, 1, 0, 0]), np.array([1, 0, 3, 0, 0]),
                         np.array([2, 0, 4, 0, 0]), np.array([0, 0.25, 0, 0.5, 1]))] * 2, 0.0)
    x = np.random.default_rng(1).integers(-2, 4, (50, 3)).astype(np.float32)
    walk = final.tree_walker(trees)
    assert [walk(row) for row in x.tolist()] == pytest.approx(trees.predict(x).tolist())
