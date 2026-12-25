#Piece pairs the fast engine can afford: only the pairs with a pawn or a king in them, such as "own knight on f5 with the
#enemy king on g8". While pawns and kings stay where they are, such a pair is only another number in the table of the other
#piece, so the engine works out one table for each shape of pawns and kings and remembers it (engines/fasteval.py).
#Run: python chess/vitaminchess/learning/shapes.py --data data/v2.6 --out data/v2.8/shapes.npz
#Like pairs.py it learns what the logistic model with fast terms gets wrong. Two changes: a pair counts the same for both
#sides, with the opposite sign, and every pair has a middlegame and an endgame weight. It never opens the test split.
import argparse
import json
import multiprocessing
import sys
import time
import zlib
from pathlib import Path

if __package__ in (None, ""): #run as a script: make the vitaminchess package importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import numpy as np

from vitaminchess.arena.full_speed import keep_full_speed
from vitaminchess.engines.fasteval import SCALE, SHAPES_FILE
from vitaminchess.learning.compare import MODELS_DIR, load_split, measure
from vitaminchess.learning.linear import expected, score
from vitaminchess.learning.pairs import pieces_of
from vitaminchess.learning.scored_positions import SLOPE

OWN = 384 #places of one side: 6 kinds and 64 squares
PAIRS = 2 * OWN * OWN #first both pieces of one side (i < j), then one of each side (i < j, by place and not by side)
STRENGTHS = (3e-9, 1e-8, 3e-8)
EPOCHS = 15
BATCH = 8192
STEP = 1.0


'''
The pair numbers of one position for the side to move. A number of PAIRS or more stands for the opposite of that weight.
'''
def pair_numbers(places, corners):
    first, second = places[corners[0]], places[corners[1]] #first < second, so own pieces come first
    a, b = first % OWN, second % OWN
    kinds = a // 64, b // 64
    shaped = (kinds[0] % 5 == 0) | (kinds[1] % 5 == 0) #kind 0 is the pawn and 5 the king
    mixed = (first < OWN) & (second >= OWN)
    numbers = np.minimum(a, b) * OWN + np.maximum(a, b)
    numbers += np.where(mixed, OWN * OWN + np.where(a > b, PAIRS, 0), np.where(first < OWN, 0, PAIRS))
    return numbers[shaped & ~(mixed & (a == b))] #a piece facing its mirror image is worth nothing to either side


class ShapePairs:
    def __init__(self, fens, phases):
        corners = [np.triu_indices(n, 1) for n in range(33)]
        found = []
        for fen in fens:
            places = np.array(pieces_of(fen), np.int32)
            found.append(pair_numbers(places, corners[len(places)]).astype(np.int32))
        self.counts = np.array([len(numbers) for numbers in found])
        self.starts = np.concatenate([[0], np.cumsum(self.counts)])
        self.numbers = np.concatenate(found)
        self.middlegame = (np.minimum(phases, 24) / 24).astype(np.float32)

    def score(self, weights, size=20000):
        parts = []
        for a in range(0, len(self.counts), size):
            b = min(a + size, len(self.counts))
            numbers, starts = self.numbers[self.starts[a]:self.starts[b]], self.starts[a:b] - self.starts[a]
            parts.append(self.add(weights, numbers, starts, self.middlegame[a:b]))
        return np.concatenate(parts)

    @staticmethod
    def add(weights, numbers, starts, middlegame):
        signed = np.concatenate([weights, -weights], axis=1)
        mg, eg = (np.add.reduceat(part[numbers], starts) for part in signed)
        return mg * middlegame + eg * (1 - middlegame)


'''
The same loss and the same steps as pairs.py. weights[0] is for the middlegame and weights[1] for the endgame.
'''
def fit(pairs, base, target, strength, check, epochs=EPOCHS, seed=1):
    rng = np.random.default_rng(seed)
    weights, mean, square = (np.zeros((2, PAIRS), np.float32) for _ in range(3))
    steps, best, errors = 0, (np.inf, None, 0), []
    total = epochs * -(-len(target) // BATCH)
    for epoch in range(epochs):
        #whole blocks of neighbours, in a random order: much faster to collect than single positions
        blocks = rng.permutation(-(-len(target) // 256))
        order = (blocks[:, None] * 256 + np.arange(256)).ravel()
        order = order[order < len(target)]
        for start in range(0, len(order), BATCH):
            chosen = order[start:start + BATCH]
            runs = np.flatnonzero(np.diff(chosen) != 1) + 1
            numbers = np.concatenate([pairs.numbers[pairs.starts[run[0]]:pairs.starts[run[-1] + 1]]
                                      for run in np.split(chosen, runs)])
            counts = pairs.counts[chosen]
            starts = np.concatenate([[0], np.cumsum(counts)[:-1]])
            middlegame = pairs.middlegame[chosen]
            p = expected(base[chosen] + pairs.add(weights, numbers, starts, middlegame))
            slope = SLOPE * (p - target[chosen]) / len(chosen)
            steps += 1
            size = STEP * (1 - steps / (total + 1))
            for part, share in enumerate((middlegame, 1 - middlegame)):
                both = np.bincount(numbers, np.repeat((slope * share).astype(np.float32), counts), 2 * PAIRS)
                gradient = (both[:PAIRS] - both[PAIRS:]).astype(np.float32) + strength * weights[part]
                mean[part] += 0.1 * (gradient - mean[part])
                square[part] += 0.001 * (gradient * gradient - square[part])
                weights[part] -= size * (mean[part] / (1 - 0.9 ** steps)) / (np.sqrt(square[part] / (1 - 0.999 ** steps)) + 1e-9)
        errors.append(check(weights))
        print("strength %g, round %d: %.5f" % (strength, epoch + 1, errors[-1]), flush=True)
        if errors[-1] < best[0]:
            best = errors[-1], weights.copy(), epoch + 1
    return best[1], best[2], errors


'''
The weights file of the engine: eighths of a centipawn, 16 bits each, middlegame first (engines/fasteval.py reads it)
'''
def write_engine_weights(weights, path):
    numbers = np.clip(np.rint(weights * SCALE), -32767, 32767).astype("<i2")
    Path(path).write_bytes(zlib.compress(numbers.tobytes(), 9))


shared = {} #the positions, once in each worker process


def start_worker(folder, model):
    keep_full_speed()
    with np.load(model) as saved:
        vector = saved["vector"]
    for split in ("train", "validation"):
        data = load_split(split, folder)
        shared[split] = data, score(data, vector), ShapePairs(data.fens, data.phases)
        data.fens = []


def attempt(job):
    strength, epochs = job
    (train, trainBase, trainPairs), (validation, base, pairs) = shared["train"], shared["validation"]
    start = time.perf_counter()
    weights, best, history = fit(trainPairs, trainBase, train.target, strength,
                                 lambda w: float(((expected(base + pairs.score(w)) - validation.target) ** 2).mean()), epochs)
    errors = measure(expected(base + pairs.score(weights)), validation)
    return {"strength": strength, "epochs": best, "seconds": round(time.perf_counter() - start, 1),
            "by_epoch": [round(error, 5) for error in history]}, errors, weights


def main(argv=None):
    parser = argparse.ArgumentParser(description="Fit weights for the pairs with a pawn or a king.")
    parser.add_argument("--data", default="data/v2.6", help="folder with train.csv and validation.csv")
    parser.add_argument("--model", default=str(MODELS_DIR / "logistic, fast terms.npz"), help="the model it adds to")
    parser.add_argument("--strengths", type=float, nargs="+", default=STRENGTHS)
    parser.add_argument("--epochs", type=int, default=EPOCHS)
    parser.add_argument("--out", required=True, help="npz file for the trained weights")
    parser.add_argument("--engine-file", help="also write the weights for the engine here, normally %s" % SHAPES_FILE.name)
    parser.add_argument("--jobs", type=int, default=3, help="fits at the same time")
    args = parser.parse_args(argv)
    keep_full_speed()
    best, runs = None, []
    with multiprocessing.Pool(min(args.jobs, len(args.strengths)), start_worker, (args.data, args.model)) as pool:
        for run in pool.imap(attempt, [(strength, args.epochs) for strength in args.strengths], chunksize=1):
            print(json.dumps(run[0]), json.dumps(run[1]), flush=True)
            runs.append(run[0])
            if best is None or run[1]["squared_error"] < best[1]["squared_error"]:
                best = run
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with np.load(args.model) as saved:
        np.savez_compressed(args.out, weights=best[2], vector=saved["vector"])
    if args.engine_file:
        write_engine_weights(best[2], args.engine_file)
    Path(args.out).with_suffix(".json").write_text(json.dumps(
        {"data": args.data, "chosen": {name: best[0][name] for name in ("strength", "epochs")},
         "weights_in_use": int((best[2] != 0).any(axis=0).sum()), "validation": best[1], "runs": runs}, indent=2) + "\n",
        encoding="utf-8")


if __name__ == "__main__":
    main()
