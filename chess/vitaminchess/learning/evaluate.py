#Final check of the tuned weights on the test positions, which were never used for training or for picking settings
#Run once, after the weights are frozen: python chess/vitaminchess/learning/evaluate.py
#It scores with the engine's own evaluate(), so this is exactly what the engine plays with.
import argparse
import csv
import hashlib
import json
import multiprocessing
import platform
import sys
import time
from pathlib import Path

if __package__ in (None, ""): #run as a script: make the vitaminchess package importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import numpy as np

from vitaminchess.core.ChessEngine import GameState
from vitaminchess.eval.evaluation import evaluate
from vitaminchess.eval.weights import TUNED_FILE
from vitaminchess.heuristics import parse_heuristics
from vitaminchess.learning.dataset import DATA_DIR, REPO_ROOT, file_hash
from vitaminchess.learning.tune import errors, fit_slope

REPORT = REPO_ROOT / "bench" / "learning" / "test.json"
TERMS = "tapered,pawns,mobility,king_safety"
VERSIONS = {"v2.1 tables, handwritten": "none", "v2.2 default, handwritten": "tapered",
            "all terms, handwritten": TERMS, "all terms, tuned": TERMS + ",tuned"}
BEFORE, AFTER = "all terms, handwritten", "all terms, tuned"
SAMPLES = 2000 #bootstrap samples for the margin
TIMED_POSITIONS = 20000
TIMING_RUNS = 5


def read_split(name, folder=DATA_DIR):
    with open(Path(folder) / (name + ".csv"), newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return [row["game"] for row in rows], [row["fen"] for row in rows], np.array([float(row["result"]) for row in rows])


def score_fen(fen):
    board = GameState(fen).board
    return [evaluate(board, parse_heuristics(names)) for names in VERSIONS.values()]


def score_all(fens, jobs):
    with multiprocessing.Pool(jobs) as pool:
        return np.array(pool.map(score_fen, fens, chunksize=500), float)


'''
95% range of the average difference. Whole games are resampled, because positions of one game are not independent.
'''
def game_bootstrap(games, difference, samples=SAMPLES, seed=1):
    _, index = np.unique(games, return_inverse=True)
    total = np.bincount(index, weights=difference)
    count = np.bincount(index)
    rng = np.random.default_rng(seed)
    means = []
    for _ in range(samples):
        pick = rng.integers(0, len(total), len(total))
        means.append(total[pick].sum() / count[pick].sum())
    return [float(value) for value in np.percentile(means, [2.5, 97.5])]


def position_errors(score, results, slope):
    z = slope * score
    return np.logaddexp(0, z) - results * z


'''
Microseconds for one evaluation: the fastest of several runs over the same positions, one process
'''
def evaluation_time(fens):
    boards = [GameState(fen).board for fen in fens]
    times = {}
    for name, names in VERSIONS.items():
        heuristics = parse_heuristics(names)
        runs = []
        for _ in range(TIMING_RUNS):
            start = time.perf_counter()
            for board in boards:
                evaluate(board, heuristics)
            runs.append(time.perf_counter() - start)
        times[name] = min(runs) / len(boards) * 1e6
    return times


def main(argv=None):
    parser = argparse.ArgumentParser(description="Measure the tuned and handwritten weights on held-out positions.")
    parser.add_argument("--data", default=str(DATA_DIR), help="folder with train.csv and test.csv")
    parser.add_argument("--positions", default=None, help="another CSV to measure instead of test.csv")
    parser.add_argument("--report", default=str(REPORT), help="JSON file for the results")
    parser.add_argument("--jobs", type=int, default=8, help="worker processes")
    args = parser.parse_args(argv)

    #the slope of every version is fitted on the training positions, so the test positions decide nothing
    _, trainFens, trainResults = read_split("train", args.data)
    trainScores = score_all(trainFens, args.jobs)
    slopes = {name: fit_slope(trainScores[:, i], trainResults) for i, name in enumerate(VERSIONS)}
    average = trainResults.mean()

    source = Path(args.positions) if args.positions else Path(args.data) / "test.csv"
    games, fens, results = read_split(source.stem, source.parent)
    scores = score_all(fens, args.jobs)
    table = {"always the training average": {
        "cross_entropy": float(-(results * np.log(average) + (1 - results) * np.log(1 - average)).mean()),
        "squared_error": float(((average - results) ** 2).mean())}}
    decided = results != 0.5
    for i, name in enumerate(VERSIONS):
        crossEntropy, squaredError = errors(scores[:, i], results, slopes[name])
        right = np.sign(scores[:, i]) == np.sign(results - 0.5) #a score of exactly 0 counts as wrong
        table[name] = {"slope": slopes[name], "cross_entropy": crossEntropy, "squared_error": squaredError,
                       "winner_picked": float(right[decided].mean())}
    names = list(VERSIONS)
    before, after = (position_errors(scores[:, names.index(name)], results, slopes[name]) for name in (BEFORE, AFTER))
    report = {"positions": len(fens), "games": len(set(games)), "positions_sha256": file_hash(source),
              #read as text, so the line endings of the checkout do not change it
              "weights_sha256": hashlib.sha256(TUNED_FILE.read_text(encoding="utf-8").encode()).hexdigest(), "results": table,
              "cross_entropy_change": {"from": BEFORE, "to": AFTER, "mean": float((after - before).mean()),
                                       "range_95": game_bootstrap(games, after - before)},
              "evaluation_microseconds": evaluation_time(fens[:TIMED_POSITIONS]),
              "python": platform.python_version()}
    text = json.dumps(report, indent=2)
    print(text)
    Path(args.report).parent.mkdir(parents=True, exist_ok=True)
    Path(args.report).write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
