#The two models made of decision trees: a random forest (the average of many deep trees) and boosted trees (a sum of small
#trees, each correcting the ones before it)
#Run: python chess/vitaminchess/learning/trees.py forest   (or boosted, after linear.py logistic)
#Training needs scikit-learn. The trees are saved as plain arrays, so using them needs only numpy.
#It never opens the test split.
import argparse
import json
import sys
import time
from pathlib import Path

if __package__ in (None, ""): #run as a script: make the vitaminchess package importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import numpy as np

from vitaminchess.arena.full_speed import keep_full_speed
from vitaminchess.learning.compare import MODELS_DIR, REPORT, load_split, measure, save_report
from vitaminchess.learning.features import FEATURES
from vitaminchess.learning.linear import expected, score

COLUMNS = FEATURES + 7 #the feature row, the phase, 5 material counts, and the logistic model's score (or 0)
JOBS = 10


'''
One row for each position. A tree asks about one column at a time, so it also gets the piece counts, which a sum of
weights gets by adding up squares. The last column is only used by the boosted trees that start from the logistic model.
'''
def columns(data, base=None):
    x = np.zeros((len(data), COLUMNS), np.float32)
    x[:, :FEATURES] = data.rows
    x[:, FEATURES] = data.phases
    x[:, FEATURES + 1:FEATURES + 6] = data.rows[:, :320].reshape(-1, 5, 64).sum(axis=2)
    if base is not None:
        x[:, FEATURES + 6] = base
    return x


'''
Trees in one set of arrays. At node n a position goes to left[n] when its column[n] is at most limit[n], else to
right[n]. A leaf has column -1 and its value. The model's answer is start plus the values of all trees.
'''
class Trees:
    def __init__(self, column, limit, left, right, value, roots, start):
        self.column, self.limit, self.left, self.right = column, limit, left, right
        self.value, self.roots, self.start = value, roots, start

    @classmethod
    def join(cls, parts, start):
        sizes = np.cumsum([0] + [len(part[0]) for part in parts])
        column, limit, left, right, value = (np.concatenate(arrays) for arrays in zip(*parts))
        shift = np.repeat(sizes[:-1], np.diff(sizes))
        return cls(column.astype(np.int16), limit.astype(float), (left + shift).astype(np.int32),
                   (right + shift).astype(np.int32), value.astype(np.float32), sizes[:-1].astype(np.int32), start)

    def predict(self, x):
        total = np.full(len(x), self.start, float)
        rows = np.arange(len(x))
        for root in self.roots:
            node = np.full(len(x), root)
            active = rows[self.column[node] >= 0]
            while len(active):
                at = node[active]
                node[active] = np.where(x[active, self.column[at]] <= self.limit[at], self.left[at], self.right[at])
                active = active[self.column[node[active]] >= 0]
            total += self.value[node]
        return total

    def save(self, path):
        np.savez_compressed(path, **vars(self))

    @classmethod
    def load(cls, path):
        with np.load(path) as saved:
            return cls(**saved)


def from_forest(forest):
    parts = []
    for estimator in forest.estimators_:
        tree = estimator.tree_
        leaf = tree.children_left < 0
        parts.append((np.where(leaf, -1, tree.feature), tree.threshold, np.where(leaf, 0, tree.children_left),
                      np.where(leaf, 0, tree.children_right), tree.value[:, 0, 0] / len(forest.estimators_)))
    return Trees.join(parts, 0.0)


def from_boosted(model):
    parts = []
    for (predictor,) in model._predictors:
        nodes = predictor.nodes
        leaf = nodes["is_leaf"].astype(bool)
        parts.append((np.where(leaf, -1, nodes["feature_idx"]), nodes["num_threshold"], np.where(leaf, 0, nodes["left"]),
                      np.where(leaf, 0, nodes["right"]), np.where(leaf, nodes["value"], 0)))
    return Trees.join(parts, float(model._baseline_prediction[0, 0]))


'''
A forest: every tree gets its own random sample of positions and looks at a part of the columns for each question
'''
def forest_settings():
    for leaf, share in ((10, 0.5), (3, 0.5), (3, 1.0)):
        yield {"min_samples_leaf": leaf, "max_features": share, "n_estimators": 100}


def boosted_settings():
    for leaves, rate in ((15, 0.1), (63, 0.1), (255, 0.05)):
        yield {"max_leaf_nodes": leaves, "learning_rate": rate, "max_iter": 2000}


def train_forest(x, target, settings, check):
    from sklearn.ensemble import RandomForestRegressor
    return from_forest(RandomForestRegressor(n_jobs=JOBS, random_state=1, **settings).fit(x, target))


'''
Adds trees until 30 in a row do not help on the validation positions
'''
def train_boosted(x, target, settings, check):
    from sklearn.ensemble import HistGradientBoostingRegressor
    model = HistGradientBoostingRegressor(early_stopping=True, n_iter_no_change=30, l2_regularization=1.0,
                                          min_samples_leaf=40, random_state=1, **settings)
    return from_boosted(model.fit(x, target, X_val=check[0], y_val=check[1]))


'''
Forests learn the expected result itself. "boosted, from logistic" learns what the logistic model still gets wrong and
adds it to that model's answer.
'''
def main(argv=None):
    parser = argparse.ArgumentParser(description="Train a random forest or boosted trees on Stockfish's scores.")
    parser.add_argument("model", choices=("forest", "boosted"))
    parser.add_argument("--out", default=str(MODELS_DIR), help="folder with logistic.npz, and for the trained models")
    parser.add_argument("--report", default=str(REPORT))
    args = parser.parse_args(argv)
    keep_full_speed()
    folder = Path(args.out)
    train, validation = load_split("train"), load_split("validation")
    kinds = {"forest": [("forest", False)], "boosted": [("boosted", False), ("boosted, from logistic", True)]}
    for name, fromLogistic in kinds[args.model]:
        bases = [base_score(data, folder) if fromLogistic else None for data in (train, validation)]
        x, xCheck = (columns(data, base) for data, base in zip((train, validation), bases))
        start, startCheck = (expected(base) if fromLogistic else 0.0 for base in bases)
        best, runs = None, []
        for settings in (forest_settings() if args.model == "forest" else boosted_settings()):
            begin = time.perf_counter()
            trainer = train_forest if args.model == "forest" else train_boosted
            trees = trainer(x, train.target - start, settings, (xCheck, validation.target - startCheck))
            seconds = time.perf_counter() - begin
            errors = measure(np.clip(startCheck + trees.predict(xCheck), 0, 1), validation)
            trainGuess = np.clip(start + trees.predict(x), 0, 1)
            runs.append({**settings, "trees": len(trees.roots), "nodes": len(trees.column), "seconds": round(seconds, 1),
                         "train_squared_error": round(float(((trainGuess - train.target) ** 2).mean()), 5),
                         "validation_squared_error": errors["squared_error"]})
            print(name, json.dumps(runs[-1]), flush=True)
            if best is None or errors["squared_error"] < best[0]["squared_error"]:
                best = errors, trees, runs[-1]
        errors, trees, chosen = best
        print(name, json.dumps(errors), flush=True)
        trees.save(folder / (name + ".npz"))
        save_report(name, {"chosen": {key: chosen[key] for key in (*settings, "trees", "nodes")},
                           "seconds": chosen["seconds"], "validation": errors, "runs": runs}, args.report)


def base_score(data, folder):
    with np.load(folder / "logistic.npz") as saved:
        return score(data, saved["vector"])


if __name__ == "__main__":
    main()
