#Tactics test: how many puzzles from a fixed set each engine solves
#Run: python chess/vitaminchess/arena/tactics.py --heuristics none --heuristics default --time-ms 300 --jobs 10
#The set, bench/tactics.csv, was picked once from the first 120,000,000 bytes of the Lichess puzzle
#database (CC0) with --build.
import argparse
import csv
import hashlib
import io
import multiprocessing
import platform
import sys
from pathlib import Path

if __package__ in (None, ""): #run as a script: make the vitaminchess package importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from vitaminchess.arena.full_speed import keep_full_speed
from vitaminchess.core.ChessEngine import GameState
from vitaminchess.engines.search import ENGINES, SearchLimits, get_engine
from vitaminchess.heuristics import describe_heuristics, parse_heuristics

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_PUZZLES = REPO_ROOT / "bench" / "tactics.csv"
PUZZLE_COLUMNS = ["id", "rating", "fen", "moves", "themes"]
RESULT_COLUMNS = ["puzzle", "rating", "engine", "heuristics", "depth_limit", "time_limit_ms", "seed", "solved",
                  "first_move", "moves_found", "moves_needed", "answer", "nodes", "time_ms", "average_depth", "python"]

#how the set is picked
BANDS = ((600, 1000), (1000, 1400), (1400, 1800), (1800, 2200), (2200, 2600))
PER_BAND = 100
MIN_PLAYS, MIN_POPULARITY, MAX_DEVIATION = 1000, 90, 80


'''
Picks PER_BAND puzzles from every rating band. The order is a hash of the puzzle id, so the choice is random but
always the same for the same file.
'''
def pick_puzzles(rows, perBand=PER_BAND):
    bands = {band: [] for band in BANDS}
    for row in rows:
        if int(row["NbPlays"]) < MIN_PLAYS or int(row["Popularity"]) < MIN_POPULARITY \
                or int(row["RatingDeviation"]) > MAX_DEVIATION:
            continue
        rating = int(row["Rating"])
        for low, high in BANDS:
            if low <= rating < high:
                key = hashlib.sha256(row["PuzzleId"].encode()).hexdigest()
                bands[low, high].append((key, {"id": row["PuzzleId"], "rating": rating, "fen": row["FEN"],
                                               "moves": row["Moves"], "themes": row["Themes"]}))
    return [puzzle for band in BANDS for _, puzzle in sorted(bands[band], key=lambda pair: pair[0])[:perBand]]


'''
Leaves out the last row, which is cut off when the file is only the first part of the database
'''
def all_but_last(rows):
    previous = None
    for row in rows:
        if previous is not None:
            yield previous
        previous = row


def build_set(source, out):
    import zstandard #only needed to rebuild the set
    with open(source, "rb") as f:
        text = io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8", newline="",
                                errors="ignore")
        puzzles = pick_puzzles(all_but_last(csv.DictReader(text)))
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=PUZZLE_COLUMNS)
        writer.writeheader()
        writer.writerows(puzzles)
    return puzzles


def load_puzzles(path=DEFAULT_PUZZLES):
    with open(path, newline="", encoding="utf-8") as f:
        return [dict(row, rating=int(row["rating"])) for row in csv.DictReader(f)]


def make(gs, notation):
    move = next((m for m in gs.getValidMoves() if m.getChessNotation() == notation), None)
    if move is None:
        raise ValueError("%s is not legal in %s" % (notation, gs.getFen()))
    gs.makeMove(move)


'''
Plays through one puzzle. The first listed move sets it up; after that the engine has to find every second move.
It stops at the first wrong one. Any move that gives checkmate is right, as on Lichess.
'''
def solve(puzzle, engineName, limits):
    gs = GameState(puzzle["fen"])
    line = puzzle["moves"].split()
    make(gs, line[0])
    results, found = [], 0
    needed = len(line) // 2
    for i in range(1, len(line), 2):
        result = get_engine(engineName).choose_move(gs, limits)
        results.append(result)
        gs.makeMove(result.move)
        gs.getValidMoves()
        if result.move.getChessNotation() != line[i] and not gs.checkMate:
            break
        found += 1
        if gs.checkMate:
            found = needed
            break
        if i + 1 < len(line):
            make(gs, line[i + 1])
    return {
        "puzzle": puzzle["id"], "rating": puzzle["rating"], "engine": engineName,
        "heuristics": describe_heuristics(limits.heuristics), "depth_limit": limits.depth,
        "time_limit_ms": "" if limits.time_ms is None else limits.time_ms,
        "seed": "" if limits.seed is None else limits.seed, "solved": int(found == needed),
        "first_move": int(found > 0), "moves_found": found, "moves_needed": needed,
        "answer": " ".join(r.move.getChessNotation() for r in results), "nodes": sum(r.nodes for r in results),
        "time_ms": round(sum(r.time_ms for r in results), 1),
        "average_depth": round(sum(r.depth for r in results) / len(results), 2), "python": platform.python_version(),
    }


def solve_scheduled(arguments):
    return solve(*arguments)


'''
One row for every puzzle, for each (engine name, limits) pair
'''
def run_tactics(puzzles, players, jobs=1):
    schedule = [(puzzle, name, limits) for name, limits in players for puzzle in puzzles]
    if jobs > 1:
        with multiprocessing.Pool(jobs, keep_full_speed) as pool:
            return pool.map(solve_scheduled, schedule, chunksize=1)
    return list(map(solve_scheduled, schedule))


def write_results(rows, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=RESULT_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description="Count the tactics puzzles each engine solves.")
    parser.add_argument("--engine", default="alphabeta", choices=list(ENGINES))
    parser.add_argument("--heuristics", action="append", default=None,
                        help="all, none, default or a list; repeat the option to compare sets")
    parser.add_argument("--depth", type=int, default=30, help="search depth, or the deepest one with a time limit")
    parser.add_argument("--time-ms", type=int, default=None, help="time per move")
    parser.add_argument("--seed", type=int, default=1, help="seed for tie-breaking; -1 turns shuffling off")
    parser.add_argument("--puzzles", default=str(DEFAULT_PUZZLES))
    parser.add_argument("--jobs", type=int, default=1, help="puzzles to solve at the same time")
    parser.add_argument("--out", default=None, help="write one CSV row per puzzle here")
    parser.add_argument("--build", metavar="FILE", default=None,
                        help="pick the set again from lichess_db_puzzle.csv.zst instead of running it")
    args = parser.parse_args(argv)
    if args.build:
        print("wrote", len(build_set(args.build, args.puzzles)), "puzzles to", args.puzzles)
        return

    keep_full_speed()
    puzzles = load_puzzles(args.puzzles)
    seed = None if args.seed == -1 else args.seed
    players = [(args.engine, SearchLimits(args.depth, args.time_ms, seed, parse_heuristics(text)))
               for text in args.heuristics or ["default"]]
    rows = run_tactics(puzzles, players, args.jobs)
    for i, (name, limits) in enumerate(players):
        part = rows[i * len(puzzles):(i + 1) * len(puzzles)]
        print("%-9s solved %d of %d, first move right in %d  %s" % (
            name, sum(r["solved"] for r in part), len(part), sum(r["first_move"] for r in part),
            describe_heuristics(limits.heuristics)))
    if args.out:
        print("wrote", write_results(rows, args.out))


if __name__ == "__main__":
    main()
