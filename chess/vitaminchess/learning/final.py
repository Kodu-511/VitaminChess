#The final comparison of the v2.7 models: errors on the test positions and the time for one position
#Run: python chess/vitaminchess/learning/final.py            (validation positions, as often as needed)
#     python chess/vitaminchess/learning/final.py --final    (test positions, once, after every model is chosen)
#     python chess/vitaminchess/learning/final.py --speed    (times only, on validation positions, with mains power)
import argparse
import array
import json
import platform
import sys
import time
from pathlib import Path

if __package__ in (None, ""): #run as a script: make the vitaminchess package importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import numpy as np

from vitaminchess.arena.benchmark import load_positions
from vitaminchess.arena.full_speed import keep_full_speed
from vitaminchess.core.ChessEngine import GameState
from vitaminchess.eval.evaluation import evaluate
from vitaminchess.heuristics import parse_heuristics
from vitaminchess.learning.compare import MODELS_DIR, load_split, measure
from vitaminchess.learning.dataset import REPO_ROOT
from vitaminchess.learning.evaluate import game_bootstrap
from vitaminchess.learning.features import KINDS, extract
from vitaminchess.learning.linear import expected, score
from vitaminchess.learning.pairs import PLACES, Pairs
from vitaminchess.learning.trees import Trees, columns

FINAL_REPORT = REPO_ROOT / "bench" / "learning" / "models_test.json"
SPEED_REPORT = FINAL_REPORT.with_name("models_speed.json")
SUMS = ("engine default", "handwritten", "tuned on game results", "logistic", "logistic, fast terms", "linear") #a sum of weights
TREES = ("forest", "boosted", "boosted, from logistic")
PAIRS = {"pairs": "logistic", "pairs, fast terms": "logistic, fast terms"} #and the model each one starts from
MODELS = SUMS + tuple(PAIRS) + TREES
BASELINE = "logistic" #the model the others are compared with
TIMED_POSITIONS = 1000
TIMING_RUNS = 3


'''
What every model expects for the side to move
'''
def predict_all(data, folder):
    answers, bases = {}, {}
    for name in SUMS:
        with np.load(folder / (name + ".npz")) as saved:
            bases[name] = score(data, saved["vector"])
            answers[name] = expected(bases[name], float(saved["slope"]))
    pairs = Pairs(data.fens)
    for name, start in PAIRS.items():
        with np.load(folder / (name + ".npz")) as saved:
            answers[name] = expected(bases[start] + pairs.score(saved["weights"]))
    base = bases["logistic"]
    for name in TREES:
        fromLogistic = name.endswith("from logistic")
        answer = Trees.load(folder / (name + ".npz")).predict(columns(data, base if fromLogistic else None))
        answers[name] = np.clip(answer + (expected(base) if fromLogistic else 0), 0, 1)
    return answers


'''
Microseconds for one position: the fastest of several runs over the same positions, one process
'''
def time_each(function, positions):
    runs = []
    for _ in range(TIMING_RUNS):
        start = time.perf_counter()
        for position in positions:
            function(*position)
        runs.append(time.perf_counter() - start)
    return round(min(runs) / len(positions) * 1e6, 1)


'''
Adds up the pair weights of a board with plain Python lists, the way an engine without numpy would
'''
def pair_adder(weights):
    table = weights.reshape(PLACES, PLACES)
    table = (table + table.T).tolist() #both orders of a pair, so the pieces need no sorting
    places = {} #for each side to move and row: place of a piece by (piece, column)
    for whiteToMove in (True, False):
        for r in range(8):
            for piece in (colour + kind for colour in "wb" for kind in KINDS):
                own = (piece[0] == "w") == whiteToMove
                row = r if piece[0] == "w" else 7 - r
                for c in range(8):
                    places[whiteToMove, r, c, piece] = (0 if own else 384) + KINDS.index(piece[1]) * 64 + row * 8 + c
    lookup = {side: [[{piece: places[side, r, c, piece] for piece in (a + b for a in "wb" for b in KINDS)}
                      for c in range(8)] for r in range(8)] for side in (True, False)}

    def add(board, whiteToMove):
        found = [there[square] for line, row in zip(board, lookup[whiteToMove]) for square, there in zip(line, row)
                 if square != "--"]
        total = 0.0
        while found:
            weightsOf = table[found.pop()]
            for place in found:
                total += weightsOf[place]
        return total
    return add


'''
Walks through every tree with plain Python, one position at a time
'''
def tree_walker(trees):
    column, left, right = (array.array("i", part.astype(np.int32).tobytes())
                           for part in (trees.column, trees.left, trees.right))
    limit, value = (array.array("d", part.astype(float).tobytes()) for part in (trees.limit, trees.value))
    roots = trees.roots.tolist()

    def walk(row):
        total = 0.0
        for node in roots:
            asked = column[node]
            while asked >= 0:
                node = left[node] if row[asked] <= limit[node] else right[node]
                asked = column[node]
            total += value[node]
        return total
    return walk


'''
Time for the evaluation the engine has, and what each model adds to it or needs instead. The forests also need the
features, which extract() works out slowly; the time without them is the least a faster version could reach.
'''
def speeds(data, folder):
    chosen = np.flatnonzero(data.fromSearch)[:TIMED_POSITIONS]
    boards = [GameState(data.fens[i]).board for i in chosen]
    table = {}
    default, everything = parse_heuristics("tapered,pawns"), parse_heuristics("tapered,pawns,mobility,king_safety,tuned")
    fast = time_each(evaluate, [(board, default) for board in boards])
    allTerms = time_each(evaluate, [(board, everything) for board in boards])
    for name in SUMS: #the same sums with other weights
        table[name] = fast if name in ("engine default", "logistic, fast terms") else allTerms
    with np.load(folder / "pairs.npz") as saved:
        add = pair_adder(saved["weights"])
    sides = data.whiteToMove[chosen].tolist()
    pairNumbers = Pairs([data.fens[i] for i in chosen]).score(np.load(folder / "pairs.npz")["weights"])
    assert np.abs(pairNumbers - [add(board, side) for board, side in zip(boards, sides)]).max() < 0.01
    adding = time_each(add, list(zip(boards, sides)))
    table["pairs"], table["pairs, fast terms"] = round(allTerms + adding, 1), round(fast + adding, 1)
    features = time_each(extract, [(board,) for board in boards])
    rows = [(row,) for row in columns(data)[chosen].tolist()]
    for name in TREES:
        walk = time_each(tree_walker(Trees.load(folder / (name + ".npz"))), rows)
        before = allTerms if name.endswith("from logistic") else 0
        table[name] = {"with features": round(before + features + walk, 1), "without features": round(before + walk, 1)}
    return table


'''
Microseconds of a depth 3 search for each time it asks for the evaluation, with the engine as it is. It tells how much a
slower evaluation would slow down the whole search.
'''
def search_time():
    from vitaminchess.engines import search
    states = [fen for _, fen in load_positions()]
    calls = 0

    def counted(*args):
        nonlocal calls
        calls += 1
        return evaluate(*args)

    def run():
        for fen in states:
            search.AlphaBetaEngine().choose_move(GameState(fen), search.SearchLimits(3))

    seconds = []
    for _ in range(TIMING_RUNS):
        start = time.perf_counter()
        run()
        seconds.append(time.perf_counter() - start)
    search.evaluate = counted
    run()
    search.evaluate = evaluate
    return round(min(seconds) / calls * 1e6, 1)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Compare the trained models.")
    parser.add_argument("--final", action="store_true", help="open the test split: only once every model is chosen")
    parser.add_argument("--speed", action="store_true", help="measure the times instead of the errors")
    parser.add_argument("--models", default=str(MODELS_DIR), help="folder with the trained models")
    args = parser.parse_args(argv)
    keep_full_speed()
    folder = Path(args.models)
    data = load_split("test", final=True) if args.final else load_split("validation")
    if args.speed:
        report = {"microseconds": speeds(data, folder), "search_microseconds_for_each_evaluation": search_time(),
                  "python": platform.python_version()}
        print(json.dumps(report, indent=2))
        SPEED_REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        return
    answers = predict_all(data, folder)
    squared = {name: (answer - data.target) ** 2 for name, answer in answers.items()}
    table = {}
    for name in MODELS:
        table[name] = measure(answers[name], data)
        if name != BASELINE:
            change = squared[name] - squared[BASELINE]
            table[name]["squared_error_change"] = {"mean": round(float(change.mean()), 5),
                                                   "range_95": [round(v, 5) for v in game_bootstrap(data.games, change)]}
        print(name, json.dumps(table[name]), flush=True)
    if args.final:
        report = {"positions": len(data), "games": len(np.unique(data.games)), "compared_with": BASELINE, "models": table}
        FINAL_REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
