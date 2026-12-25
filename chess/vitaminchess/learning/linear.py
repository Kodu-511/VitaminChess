#The two models that are a sum of weights, like the engine's own evaluation: logistic regression on the expected result,
#and linear regression on Stockfish's centipawns
#Run: python chess/vitaminchess/learning/linear.py logistic   (or linear)
#Fits on the training positions and picks the strength on the validation positions. It never opens the test split.
import argparse
import json
import multiprocessing
import os
import sys
import time
from pathlib import Path

if __package__ in (None, ""): #run as a script: make the vitaminchess package importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("OPENBLAS_NUM_THREADS", "3") #before numpy: several fits run next to each other
import numpy as np

from vitaminchess.arena.full_speed import keep_full_speed
from vitaminchess.eval.weights import TUNED_WEIGHTS, WEIGHTS
from vitaminchess.learning.compare import MODELS_DIR, REPORT, load_split, measure, save_report
from vitaminchess.learning.features import SIZE, design, to_vector
from vitaminchess.learning.scored_positions import SLOPE
from vitaminchess.learning.tune import ALL_TERMS, active_columns, fit_slope

FAST_TERMS = ("tapered", "pawns") #what the engine has on by default; the other terms double the evaluation's time
TEMPO = SIZE #the last weight: what it is worth to have the move
CHUNK = 20000
#how strongly each weight is held near its handwritten value
STRENGTHS = {"logistic": (1e-11, 1e-10, 1e-9, 1e-8, 1e-7), "linear": (1e-11, 1e-10, 1e-9, 1e-8, 1e-7)}


'''
The columns of features.py with one more that is always 1, and the part of the score that no weight changes
'''
def chunks(data, vector):
    for start in range(0, len(data), CHUNK):
        part = slice(start, start + CHUNK)
        x, constant = design(data.rows[part], data.phases[part], vector[:SIZE])
        yield part, np.concatenate([x, np.ones((len(x), 1), np.float32)], axis=1), constant


'''
Centipawns for the side to move
'''
def score(data, vector):
    return np.concatenate([x @ vector + constant for _, x, constant in chunks(data, vector)])


def expected(centipawns, slope=SLOPE):
    return 1 / (1 + np.exp(-slope * centipawns))


'''
Loss of every position for a score, with its first and second derivative by the score
'''
def logistic_loss(centipawns, data, part):
    z = SLOPE * centipawns
    p = 1 / (1 + np.exp(-z))
    return np.logaddexp(0, z) - data.target[part] * z, SLOPE * (p - data.target[part]), SLOPE ** 2 * p * (1 - p)


'''
Half the squared centipawn error, scaled so that near 0 it bends like the logistic loss and the strengths mean the same
'''
def linear_loss(centipawns, data, part):
    scale = SLOPE ** 2 / 4
    difference = centipawns - data.scores[part]
    return scale / 2 * difference ** 2, scale * difference, np.full(len(difference), scale)


LOSSES = {"logistic": logistic_loss, "linear": linear_loss}


'''
Minimises  loss + strength / 2 * (distance from the handwritten weights) squared  with Newton's method, no randomness.
Weights of terms that are left out are 0.
'''
def fit(data, loss, strength, iterations=20, terms=ALL_TERMS):
    active = np.append(active_columns(terms), True)
    prior = np.where(active, np.append(to_vector(WEIGHTS), 0.0), 0.0)
    hold = np.append(np.full(SIZE, strength), 0.0) #the tempo has no handwritten value to stay near

    def objective(vector):
        total = sum(loss(x @ vector + constant, data, part)[0].sum() for part, x, constant in chunks(data, vector))
        return total / len(data) + (hold / 2 * (vector - prior) ** 2).sum()

    vector, value = prior, objective(prior)
    for _ in range(iterations):
        gradient, hessian = np.zeros(SIZE + 1), np.zeros((SIZE + 1, SIZE + 1))
        for part, x, constant in chunks(data, vector):
            _, slope, curve = loss(x @ vector + constant, data, part)
            gradient += slope.astype(np.float32) @ x
            hessian += x.T @ (x * curve.astype(np.float32)[:, None])
        gradient = gradient / len(data) + hold * (vector - prior)
        #the tiny extra keeps columns that are always empty (a pawn on the last rank) solvable
        step = np.zeros(SIZE + 1)
        hessian = hessian / len(data) + np.diag(hold + 1e-14)
        step[active] = -np.linalg.solve(hessian[np.ix_(active, active)], gradient[active])
        size = 1.0
        while objective(vector + size * step) > value and size > 1e-3: #the limit on king attacks can cause overshoot
            size /= 2
        newValue = objective(vector + size * step)
        if newValue >= value:
            break
        finished = value - newValue < 1e-9 * abs(value)
        vector, value = vector + size * step, newValue
        if finished:
            break
    return vector


'''
The weights the engine already has, measured the same way. Each gets the slope that suits it best on the training
positions, because they were not made for this target.
'''
def measure_engine(train, validation):
    for name, weights, terms in (("engine default", WEIGHTS, FAST_TERMS),
                                 ("handwritten", WEIGHTS, ALL_TERMS),
                                 ("tuned on game results", TUNED_WEIGHTS, ALL_TERMS)):
        vector = np.append(np.where(active_columns(terms), to_vector(weights), 0), 0)
        slope = fit_slope(score(train, vector), train.target)
        yield name, vector, slope, measure(expected(score(validation, vector), slope), validation)


shared = {} #the positions, once in each worker process


def start_worker(everything):
    keep_full_speed()
    shared.update(train=load_split("train", everything=everything), validation=load_split("validation"))


def attempt(job):
    model, strength, terms = job
    train, validation = shared["train"], shared["validation"]
    start = time.perf_counter()
    vector = fit(train, LOSSES[model], strength, terms=terms)
    seconds = time.perf_counter() - start
    trainScore = score(train, vector)
    slope = SLOPE if model == "logistic" else fit_slope(trainScore, train.target)
    errors = measure(expected(score(validation, vector), slope), validation)
    trainError = float(((expected(trainScore, slope) - train.target) ** 2).mean())
    return {"strength": strength, "seconds": round(seconds, 1), "train_squared_error": round(trainError, 5),
            "validation_squared_error": errors["squared_error"]}, errors, vector, slope


def main(argv=None):
    parser = argparse.ArgumentParser(description="Fit the evaluation weights to Stockfish's scores.")
    parser.add_argument("model", choices=LOSSES)
    parser.add_argument("--all-positions", action="store_true", help="train on the positions that are not quiet too")
    parser.add_argument("--fast", action="store_true", help="only the terms the engine uses by default: tables and pawns")
    parser.add_argument("--out", default=str(MODELS_DIR), help="folder for the trained model")
    parser.add_argument("--report", default=str(REPORT))
    parser.add_argument("--jobs", type=int, default=4, help="fits at the same time")
    args = parser.parse_args(argv)
    keep_full_speed()
    folder = Path(args.out)
    folder.mkdir(parents=True, exist_ok=True)
    name = args.model + (", fast terms" if args.fast else "") + (", all positions" if args.all_positions else "")
    terms = FAST_TERMS if args.fast else ALL_TERMS

    with multiprocessing.Pool(args.jobs, start_worker, (args.all_positions,)) as pool:
        runs = []
        for run in pool.imap(attempt, [(args.model, strength, terms) for strength in STRENGTHS[args.model]], chunksize=1):
            print(json.dumps(run[0]), flush=True)
            runs.append(run)
    chosen, errors, vector, slope = min(runs, key=lambda run: run[1]["squared_error"])
    print(json.dumps(errors))
    np.savez(folder / (name + ".npz"), vector=vector, slope=slope)
    save_report(name, {"chosen": {"strength": chosen["strength"]}, "slope": slope,
                       "tempo": round(float(vector[TEMPO]), 1), "seconds": chosen["seconds"], "validation": errors,
                       "runs": [run[0] for run in runs]}, args.report)
    if name == "logistic":
        for engine, vector, slope, errors in measure_engine(load_split("train"), load_split("validation")):
            np.savez(folder / (engine + ".npz"), vector=vector, slope=slope)
            save_report(engine, {"slope": slope, "validation": errors}, args.report)
            print(engine, json.dumps(errors), flush=True)


if __name__ == "__main__":
    main()
