#Logistic regression with piece pairs: the logistic model of linear.py plus one weight for every pair of pieces on
#their squares, such as "own knight on f3 with an enemy bishop on g4"
#Run: python chess/vitaminchess/learning/pairs.py (after linear.py logistic; with --fast after linear.py logistic --fast)
#The pair weights only learn what the sum of single pieces gets wrong. It never opens the test split.
import argparse
import json
import multiprocessing
import sys
import time
from pathlib import Path

if __package__ in (None, ""): #run as a script: make the vitaminchess package importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import numpy as np

from vitaminchess.arena.full_speed import keep_full_speed
from vitaminchess.learning.compare import MODELS_DIR, REPORT, load_split, measure, save_report
from vitaminchess.learning.features import KINDS
from vitaminchess.learning.linear import expected, score
from vitaminchess.learning.scored_positions import SLOPE

PLACES = 768 #6 kinds and 64 squares, first for the side to move and then for the other side
WEIGHTS = PLACES * PLACES #pair (i, j) with i < j is weight i * PLACES + j; the rest stay 0
STRENGTHS = (1e-9, 2e-9, 5e-9, 1e-8)
EPOCHS = 20
BATCH = 4096
STEP = 1.0 #centipawns: about how far a weight moves in one step at first


'''
The places of the pieces, smallest first, seen by the side to move
'''
def pieces_of(fen):
    board, mover = fen.split()[:2]
    places = []
    for r, line in enumerate(board.split("/")):
        c = 0
        for letter in line:
            if letter.isdigit():
                c += int(letter)
                continue
            white = letter.isupper()
            kind = KINDS.index("p" if letter in "pP" else letter.upper())
            own = white == (mover == "w")
            row = r if mover == "w" else 7 - r
            #like features.py, every piece's square is turned so that its own side moves towards row 0
            places.append((0 if own else 384) + kind * 64 + (row if own else 7 - row) * 8 + c)
            c += 1
    return sorted(places)


'''
All pair numbers of all positions in one long array, and where each position starts
'''
class Pairs:
    def __init__(self, fens):
        places = [np.array(pieces_of(fen), np.int32) for fen in fens]
        corners = [np.triu_indices(n, 1) for n in range(33)]
        counts = np.array([len(p) * (len(p) - 1) // 2 for p in places])
        self.starts = np.concatenate([[0], np.cumsum(counts)])
        self.numbers = np.empty(self.starts[-1], np.int32)
        for i, p in enumerate(places):
            first, second = corners[len(p)]
            self.numbers[self.starts[i]:self.starts[i + 1]] = p[first] * PLACES + p[second]
        self.counts = counts

    def batch(self, chosen):
        numbers = np.concatenate([self.numbers[self.starts[i]:self.starts[i + 1]] for i in chosen])
        return numbers, np.concatenate([[0], np.cumsum(self.counts[chosen])[:-1]])

    def score(self, weights):
        return np.concatenate([np.add.reduceat(weights[self.numbers[self.starts[a]:self.starts[b]]],
                                               self.starts[a:b] - self.starts[a])
                               for a, b in zip(*[iter(self.cuts())] * 2)])

    def cuts(self, size=20000):
        for start in range(0, len(self.counts), size):
            yield start
            yield min(start + size, len(self.counts))


'''
Minimises  cross-entropy + strength / 2 * (weights squared)  with Adam: small steps on random batches, with a step size
of its own for every weight. `base` is the score of the logistic model, which stays as it is. After each round over the
positions, check(weights) gives the validation error, and the weights of the best round are returned.
'''
def fit(pairs, base, target, strength, check, epochs=EPOCHS, step=STEP, seed=1):
    rng = np.random.default_rng(seed)
    weights = np.zeros(WEIGHTS, np.float32)
    mean, square = np.zeros(WEIGHTS, np.float32), np.zeros(WEIGHTS, np.float32)
    steps, best = 0, (np.inf, None, 0)
    total = epochs * -(-len(target) // BATCH)
    errors = []
    for epoch in range(epochs):
        order = rng.permutation(len(target))
        for start in range(0, len(order), BATCH):
            chosen = order[start:start + BATCH]
            numbers, starts = pairs.batch(chosen)
            p = expected(base[chosen] + np.add.reduceat(weights[numbers], starts))
            slope = (SLOPE * (p - target[chosen]) / len(chosen)).astype(np.float32)
            gradient = np.bincount(numbers, np.repeat(slope, pairs.counts[chosen]), WEIGHTS).astype(np.float32)
            gradient += strength * weights
            steps += 1
            mean += 0.1 * (gradient - mean)
            square += 0.001 * (gradient * gradient - square)
            size = step * (1 - steps / (total + 1)) #slower towards the end
            weights -= size * (mean / (1 - 0.9 ** steps)) / (np.sqrt(square / (1 - 0.999 ** steps)) + 1e-9)
        errors.append(check(weights))
        if errors[-1] < best[0]:
            best = errors[-1], weights.copy(), epoch + 1
    return best[1], best[2], errors


shared = {} #the positions, once in each worker process


def start_worker(path):
    keep_full_speed()
    with np.load(path) as saved:
        vector = saved["vector"]
    for split in ("train", "validation"):
        data = load_split(split)
        shared[split] = data, score(data, vector), Pairs(data.fens)
        data.fens = []


def attempt(strength):
    (train, trainBase, trainPairs), (validation, base, pairs) = shared["train"], shared["validation"]

    def predict(weights):
        return expected(base + pairs.score(weights))

    start = time.perf_counter()
    weights, epochs, history = fit(trainPairs, trainBase, train.target, strength,
                                   lambda weights: float(((predict(weights) - validation.target) ** 2).mean()))
    seconds = time.perf_counter() - start
    errors = measure(predict(weights), validation)
    trainError = float(((expected(trainBase + trainPairs.score(weights)) - train.target) ** 2).mean())
    return {"strength": strength, "epochs": epochs, "seconds": round(seconds, 1),
            "train_squared_error": round(trainError, 5), "validation_squared_error": errors["squared_error"],
            "by_epoch": [round(error, 5) for error in history]}, errors, weights


def main(argv=None):
    parser = argparse.ArgumentParser(description="Fit one weight for every pair of pieces.")
    parser.add_argument("--strengths", type=float, nargs="+", default=STRENGTHS)
    parser.add_argument("--fast", action="store_true", help="start from the logistic model with only the fast terms")
    parser.add_argument("--out", default=str(MODELS_DIR), help="folder with logistic.npz, and for the trained model")
    parser.add_argument("--report", default=str(REPORT))
    parser.add_argument("--jobs", type=int, default=4, help="fits at the same time")
    args = parser.parse_args(argv)
    keep_full_speed()
    ending = ", fast terms" if args.fast else ""
    best, runs = None, []
    with multiprocessing.Pool(args.jobs, start_worker, (Path(args.out) / ("logistic%s.npz" % ending),)) as pool:
        for run in pool.imap(attempt, args.strengths, chunksize=1):
            print(json.dumps(run[0]), flush=True)
            runs.append(run[0])
            if best is None or run[1]["squared_error"] < best[1]["squared_error"]:
                best = run
    chosen, errors, weights = best
    print(json.dumps(errors))
    np.savez_compressed(Path(args.out) / ("pairs%s.npz" % ending), weights=weights)
    save_report("pairs" + ending, {"chosen": {name: chosen[name] for name in ("strength", "epochs")},
                          "weights_in_use": int((weights != 0).sum()), "seconds": chosen["seconds"],
                          "validation": errors, "runs": runs}, args.report)


if __name__ == "__main__":
    main()
