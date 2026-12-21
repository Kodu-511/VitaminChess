#Texel tuning: logistic regression on the evaluation weights
#Run: python chess/vitaminchess/learning/tune.py
#Fits on the training positions and picks the settings on the validation positions. It never opens test.csv.
import argparse
import csv
import json
import math
import multiprocessing
import platform
import sys
import time
from pathlib import Path

if __package__ in (None, ""): #run as a script: make the vitaminchess package importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import numpy as np

from vitaminchess.core.ChessEngine import GameState
from vitaminchess.eval.weights import TUNED_FILE, WEIGHTS
from vitaminchess.learning.dataset import DATA_DIR, REPO_ROOT
from vitaminchess.learning.features import FEATURES, GROUPS, SIZE, TERMS, design, extract, to_vector, to_weights

REPORT = REPO_ROOT / "bench" / "learning" / "tuning.json"
#how strongly each weight is held near its handwritten value; bigger is stronger
STRENGTHS = (1e-12, 1e-11, 1e-10, 1e-9, 1e-8, 1e-7, 1e-6)
TERM_SETS = (("tapered",), ("tapered", "pawns"), ("tapered", "mobility"), ("tapered", "king_safety"),
             ("tapered", "pawns", "mobility", "king_safety"))
ALL_TERMS = TERM_SETS[-1]
CHUNK = 20000
ELO = math.log(10) / 400 #slope of the usual Elo curve: 400 centipawns is 10 to 1


class Positions:
    def __init__(self, rows, phases, results):
        self.rows, self.phases, self.results = rows, phases, results

    def __len__(self):
        return len(self.results)

    def chunks(self):
        for start in range(0, len(self), CHUNK):
            part = slice(start, start + CHUNK)
            yield self.rows[part], self.phases[part], self.results[part]


def extract_fen(fen):
    return extract(GameState(fen).board)


'''
Reads a split and works out its features. They are kept next to the CSV, because this takes a few minutes.
'''
def load_split(name, folder=DATA_DIR, jobs=8):
    if name == "test":
        raise ValueError("the test split is only for evaluate.py")
    source = Path(folder) / (name + ".csv")
    cache = source.with_suffix(".npz")
    if cache.exists() and cache.stat().st_mtime > source.stat().st_mtime:
        saved = np.load(cache)
        return Positions(saved["rows"], saved["phases"], saved["results"])
    with open(source, newline="", encoding="utf-8") as f:
        table = [(row["fen"], float(row["result"])) for row in csv.DictReader(f)]
    rows = np.empty((len(table), FEATURES), np.int8)
    phases = np.empty(len(table), np.int8)
    with multiprocessing.Pool(jobs) as pool:
        for i, (row, phase) in enumerate(pool.imap(extract_fen, (fen for fen, _ in table), chunksize=500)):
            rows[i], phases[i] = row, phase
    results = np.array([result for _, result in table], np.float32)
    np.savez(cache, rows=rows, phases=phases, results=results)
    return Positions(rows, phases, results)


def scores(data, vector):
    parts = []
    for rows, phases, _ in data.chunks():
        x, constant = design(rows, phases, vector)
        parts.append(x @ vector + constant)
    return np.concatenate(parts)


'''
Cross-entropy and mean squared error of the expected result 1 / (1 + e^(-slope * score))
'''
def errors(score, results, slope):
    z = slope * np.asarray(score, float)
    crossEntropy = np.logaddexp(0, z) - results * z
    squared = (1 / (1 + np.exp(-z)) - results) ** 2
    return float(crossEntropy.mean()), float(squared.mean())


'''
The slope that turns centipawns into the expected result best (Newton's method on one number)
'''
def fit_slope(score, results, slope=ELO):
    score = np.asarray(score, float)
    for _ in range(50):
        p = 1 / (1 + np.exp(-slope * score))
        step = ((p - results) * score).mean() / (p * (1 - p) * score ** 2).mean()
        slope -= step
        if abs(step) < 1e-10:
            break
    return float(slope)


def active_columns(terms):
    active = np.zeros(SIZE, bool)
    for term in terms:
        for group in TERMS[term]:
            active[GROUPS[group]] = True
    return active


'''
Minimises  cross-entropy + strength / 2 * (distance from the handwritten weights) squared  with Newton's method.
The slope is fixed, so the weights stay in centipawns. Weights of terms that are off are 0. No randomness anywhere.
'''
def fit(data, start, slope, strength, terms=ALL_TERMS, iterations=20, log=None):
    active = active_columns(terms)
    prior = np.where(active, start, 0.0)

    def objective(vector):
        return errors(scores(data, vector), data.results, slope)[0] + strength / 2 * ((vector - prior) ** 2).sum()

    vector = prior.copy()
    value = objective(vector)
    for iteration in range(iterations):
        gradient, hessian = np.zeros(active.sum()), np.zeros((active.sum(), active.sum()))
        for rows, phases, results in data.chunks():
            x, constant = design(rows, phases, vector)
            p = 1 / (1 + np.exp(-slope * (x @ vector + constant)))
            x = x[:, active]
            gradient += slope * ((p - results).astype(np.float32) @ x)
            hessian += slope ** 2 * (x.T @ (x * (p * (1 - p)).astype(np.float32)[:, None]))
        gradient = gradient / len(data) + strength * (vector - prior)[active]
        hessian = hessian / len(data) + strength * np.eye(len(gradient))
        step = np.zeros(SIZE)
        step[active] = -np.linalg.solve(hessian, gradient)
        size = 1.0
        while objective(vector + size * step) > value and size > 1e-3: #the limit on king attacks can cause overshoot
            size /= 2
        newValue = objective(vector + size * step)
        if newValue >= value:
            break
        vector = vector + size * step
        if log:
            log("  iteration %d: %.6f" % (iteration + 1, newValue))
        finished = value - newValue < 1e-9
        value = newValue
        if finished:
            break
    return vector


def main(argv=None):
    parser = argparse.ArgumentParser(description="Fit the evaluation weights to game results.")
    parser.add_argument("--data", default=str(DATA_DIR), help="folder with train.csv and validation.csv")
    parser.add_argument("--out", default=str(TUNED_FILE), help="where to write the tuned weights")
    parser.add_argument("--report", default=str(REPORT), help="JSON file with the settings and the errors")
    parser.add_argument("--strength", type=float, default=None,
                        help="use this strength for the weights file instead of the one with the lowest validation error")
    parser.add_argument("--quick", action="store_true", help="only fit --strength with every term, and skip the report")
    parser.add_argument("--jobs", type=int, default=8, help="worker processes for reading the positions")
    args = parser.parse_args(argv)
    if args.quick and args.strength is None:
        parser.error("--quick needs --strength")

    def log(text):
        print(text, flush=True)

    start = time.perf_counter()
    train, validation = (load_split(name, args.data, args.jobs) for name in ("train", "validation"))
    featureSeconds = time.perf_counter() - start
    log("%d training and %d validation positions, %.0f s" % (len(train), len(validation), featureSeconds))

    hand = to_vector(WEIGHTS)
    start = time.perf_counter()
    handwritten, runs = {}, []
    for terms in TERM_SETS:
        vector = np.where(active_columns(terms), hand, 0.0)
        slope = fit_slope(scores(train, vector), train.results)
        handwritten["+".join(terms)] = dict(zip(("cross_entropy", "squared_error"),
                                                errors(scores(validation, vector), validation.results, slope)),
                                            slope=float(slope))
        log("handwritten %s: %s" % ("+".join(terms), handwritten["+".join(terms)]))
    slope = handwritten["+".join(ALL_TERMS)]["slope"]

    if args.quick:
        vector = fit(train, hand, slope, args.strength, log=log)
        Path(args.out).write_text(dump_weights(to_weights(vector)), encoding="utf-8")
        log("wrote %s" % args.out)
        return

    #first the strength with every term, then the terms with the strength in use
    def attempt(terms, strength):
        begin = time.perf_counter()
        vector = fit(train, hand, slope, strength, terms)
        seconds = time.perf_counter() - begin
        trainError = errors(scores(train, vector), train.results, slope)
        validationError = errors(scores(validation, vector), validation.results, slope)
        runs.append({"terms": "+".join(terms), "strength": strength, "seconds": round(seconds, 1),
                     "train_cross_entropy": trainError[0], "validation_cross_entropy": validationError[0],
                     "validation_squared_error": validationError[1]})
        log(json.dumps(runs[-1]))
        return validationError[0], vector

    strengths = STRENGTHS if args.strength in STRENGTHS + (None,) else STRENGTHS + (args.strength,)
    tried = {strength: attempt(ALL_TERMS, strength) for strength in strengths}
    lowest = min(tried, key=lambda s: tried[s][0])
    strength = args.strength or lowest
    results = {terms: attempt(terms, strength) for terms in TERM_SETS[:-1]}
    results[ALL_TERMS] = tried[strength]
    best = min(results, key=lambda terms: results[terms][0])
    log("chosen: strength %g, terms %s" % (strength, "+".join(best)))
    trainingSeconds = time.perf_counter() - start

    Path(args.out).write_text(dump_weights(to_weights(results[best][1])), encoding="utf-8")
    report = {"train_positions": len(train), "validation_positions": len(validation), "slope": slope,
              "lowest_validation_error": {"strength": lowest},
              "chosen": {"strength": strength, "terms": "+".join(best)}, "handwritten": handwritten, "runs": runs,
              "feature_seconds": round(featureSeconds, 1), "training_seconds": round(trainingSeconds, 1),
              "python": platform.python_version(), "numpy": np.__version__}
    Path(args.report).parent.mkdir(parents=True, exist_ok=True)
    Path(args.report).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    log("wrote %s and %s" % (args.out, args.report))


'''
JSON with each table row on its own line, like weights.json
'''
def dump_weights(data):
    lines = []
    for name, value in data.items():
        if name != "tapered":
            lines.append('  "%s": %s' % (name, json.dumps(value)))
            continue
        stages = ['    "phase": %s' % json.dumps(value["phase"])]
        for stage in ("middlegame", "endgame"):
            tables = []
            for kind, table in value[stage].items():
                rows = ",\n".join("        [" + ", ".join("%4d" % v for v in row) + "]" for row in table)
                tables.append('      "%s": [\n%s\n      ]' % (kind, rows))
            stages.append('    "%s": {\n%s\n    }' % (stage, ",\n".join(tables)))
        lines.append('  "tapered": {\n%s\n  }' % ",\n".join(stages))
    return "{\n" + ",\n".join(lines) + "\n}\n"


if __name__ == "__main__":
    main()
