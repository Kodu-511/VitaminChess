#Benchmark: runs engines on a fixed position file and writes one CSV row per search
#Run: python chess/vitaminchess/arena/benchmark.py --engines minimax,alphabeta --depths 1,2,3
import argparse
import csv
import platform
import sys
import time
from pathlib import Path

if __package__ in (None, ""): #run as a script: make the vitaminchess package importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from vitaminchess.arena.full_speed import keep_full_speed
from vitaminchess.core.ChessEngine import GameState
from vitaminchess.engines.search import ENGINES, SearchLimits, get_engine
from vitaminchess.heuristics import DEFAULT_HEURISTICS, describe_heuristics, parse_heuristics

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_POSITIONS = REPO_ROOT / "bench" / "positions.csv"
DEFAULT_RESULTS = REPO_ROOT / "bench" / "results"
COLUMNS = ["position", "engine", "heuristics", "depth_limit", "time_limit_ms", "run", "move", "score", "depth",
           "nodes", "qnodes", "cutoffs", "time_ms", "nodes_per_s", "fen", "python", "platform"]


'''
Reads a CSV with name and fen columns
'''
def load_positions(path=DEFAULT_POSITIONS):
    with open(path, newline="", encoding="utf-8") as f:
        return [(row["name"], row["fen"]) for row in csv.DictReader(f)]


def run_benchmark(positions, engines, depths, time_ms=None, runs=1, progress=None, configs=(DEFAULT_HEURISTICS,)):
    pythonVersion, machine = platform.python_version(), platform.platform()
    rows = []
    for name, fen in positions:
        for engineName in engines:
            engine = get_engine(engineName)
            for heuristics in configs:
                for depth in depths:
                    for run in range(1, runs + 1):
                        gs = GameState(fen)
                        result = engine.choose_move(gs, SearchLimits(depth=depth, time_ms=time_ms,
                                                                     heuristics=heuristics))
                        row = {
                            "position": name, "engine": engineName, "heuristics": describe_heuristics(heuristics),
                            "depth_limit": depth, "time_limit_ms": time_ms if time_ms is not None else "", "run": run,
                            "move": result.move.getChessNotation() if result.move else "",
                            "score": result.score, "depth": result.depth, "nodes": result.nodes, "qnodes": result.qnodes,
                            "cutoffs": result.cutoffs, "time_ms": round(result.time_ms, 2),
                            "nodes_per_s": round(result.nodes / (result.time_ms / 1000)) if result.time_ms > 0 else "",
                            "fen": fen, "python": pythonVersion, "platform": machine,
                        }
                        rows.append(row)
                        if progress:
                            progress(row)
    return rows


'''
Adds up nodes, cutoffs and time over all positions, for each engine, heuristics set and depth limit
'''
def total_rows(rows):
    totals = {}
    for row in rows:
        total = totals.setdefault((row["engine"], row["heuristics"], row["depth_limit"]), [0, 0, 0.0])
        for i, column in enumerate(("nodes", "cutoffs", "time_ms")):
            total[i] += row[column]
    return totals


def write_csv(rows, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description="Benchmark the engines on a fixed set of positions.")
    parser.add_argument("--engines", default="minimax,alphabeta",
                        help="comma-separated, from: " + ", ".join(ENGINES))
    parser.add_argument("--depths", default="1,2,3", help="comma-separated depths in plies")
    parser.add_argument("--time-ms", type=int, default=None,
                        help="time limit per search; turns on iterative deepening up to each depth")
    parser.add_argument("--runs", type=int, default=1, help="repeat every search this many times")
    parser.add_argument("--heuristics", action="append", default=None,
                        help="all, none, default or a list like ordering; repeat the option to compare sets")
    parser.add_argument("--positions", default=str(DEFAULT_POSITIONS), help="CSV with name and fen columns")
    parser.add_argument("--out", default=None, help="output CSV (default: bench/results/benchmark-<time>.csv)")
    args = parser.parse_args(argv)

    keep_full_speed()
    engines = [name.strip() for name in args.engines.split(",") if name.strip()]
    for name in engines:
        get_engine(name) #fail early on a typo
    depths = [int(d) for d in args.depths.split(",") if d.strip()]
    configs = [parse_heuristics(text) for text in args.heuristics or ["default"]]
    out = args.out or DEFAULT_RESULTS / time.strftime("benchmark-%Y%m%d-%H%M%S.csv")

    def progress(row):
        print("%-18s %-9s depth %-2s score %7s  nodes %8s  cutoffs %6s  %9.1f ms  %s" % (
            row["position"], row["engine"], row["depth"], row["score"], row["nodes"],
            row["cutoffs"], row["time_ms"], row["move"]), flush=True)

    rows = run_benchmark(load_positions(args.positions), engines, depths, args.time_ms, args.runs, progress,
                         configs)
    print("\ntotals over all positions")
    for (engine, heuristics, depth), (nodes, cutoffs, timeMs) in total_rows(rows).items():
        print("%-9s depth %-2s nodes %9d  cutoffs %8d  %10.1f ms  %s" % (
            engine, depth, nodes, cutoffs, timeMs, heuristics))
    print("wrote", len(rows), "rows to", write_csv(rows, out))


if __name__ == "__main__":
    main()
