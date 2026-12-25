#The experiments of v2.4 (docs/experiments.md) and v2.5: every setting is here, so one command repeats any of them
#Run: python chess/vitaminchess/arena/experiments.py fixed-depth equal-time matches tactics stockfish
#     python chess/vitaminchess/arena/experiments.py summary
#Add --release v2.5, v2.8 or v2.9 for those. v2.9 is the fixed benchmark (docs/benchmark.md). Each release has its own folder in bench/logs.
#Finished logs are skipped, so a stopped run carries on where it was.
import argparse
import csv
import math
import random
import statistics
import sys
from pathlib import Path

if __package__ in (None, ""): #run as a script: make the vitaminchess package importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from vitaminchess.arena import benchmark, match, tactics
from vitaminchess.arena.uci import STOCKFISH as STOCKFISH_PREFIX
from vitaminchess.engines.search import SearchLimits
from vitaminchess.heuristics import parse_heuristics

REPO_ROOT = Path(__file__).resolve().parents[3]
LOGS = REPO_ROOT / "bench" / "logs" / "v2.4"
OPENINGS = str(REPO_ROOT / "bench" / "openings.csv")
TRIAL_GAMES = 50 #one trial: each of the 25 openings with both colours
SEED = 2001
TIME_MS = 300
RUNS = 3 #repeats of every timed search

#the sets as they were in v2.4: "default" and "all" have gained search heuristics since
DEFAULT = "ordering,quiescence,tapered"
HANDWRITTEN = DEFAULT + ",pawns,mobility,king_safety"
LEARNED = HANDWRITTEN + ",tuned"

#fixed depth: (log name, engine, heuristics, depths). Minimax stops at 3 because depth 4 would take hours.
FIXED_DEPTH = [
    ("minimax", "minimax", "none", "1,2,3"),
    ("baseline", "alphabeta", "none", "1,2,3,4"),
    ("ordering", "alphabeta", "ordering", "1,2,3,4"),
    ("default", "alphabeta", DEFAULT, "1,2,3,4,5"),
    ("learned", "alphabeta", LEARNED, "1,2,3,4"),
]

#equal time: the depth each engine finishes on the 25 openings
EQUAL_TIME = [(ms, name, engine, heuristics) for ms in (300, 1000)
              for name, engine, heuristics, _ in FIXED_DEPTH if name != "ordering"]


def match_arguments(a, b, games, heuristicsA=DEFAULT, heuristicsB=DEFAULT, seed=SEED):
    return [a, b, "--heuristics-a=" + heuristicsA, "--heuristics-b=" + heuristicsB, "--games", str(games),
            "--depth", "30", "--time-ms", str(TIME_MS), "--max-plies", "200", "--seed", str(seed),
            "--positions", OPENINGS]


#each step of the engine against the one before it, then the default engine without quiescence
#the other ablations are the matches of v2.2 and v2.3 (docs/heuristics.md and docs/learning.md)
MATCHES = [
    ("minimax-against-random", match_arguments("minimax", "random", 100, "none", "none")),
    ("baseline-against-minimax", match_arguments("alphabeta", "minimax", 200, "none", "none")),
    ("default-against-baseline", match_arguments("alphabeta", "alphabeta", 200, DEFAULT, "none")),
    ("default-without-quiescence", match_arguments("alphabeta", "alphabeta", 100, "ordering,tapered", DEFAULT)),
]

STOCKFISH_LEVELS = (1320, 1500, 1700)
STOCKFISH = [("stockfish-%d" % elo, match_arguments("alphabeta", "%s%d" % (STOCKFISH_PREFIX, elo), 50))
             for elo in STOCKFISH_LEVELS]

#tactics: (engine, heuristics), each at every limit
TACTICS_PLAYERS = [("random", "none"), ("minimax", "none"), ("alphabeta", "none"), ("alphabeta", "ordering"),
                   ("alphabeta", "ordering,quiescence"), ("alphabeta", DEFAULT), ("alphabeta", HANDWRITTEN),
                   ("alphabeta", LEARNED)]
TACTICS_TIMES = (300, 100)

#v2.5: the search heuristics added one group at a time
WITH_TABLE = DEFAULT + ",table,pvs"
WITH_PRUNING = WITH_TABLE + ",null_move,late_moves,leaf_pruning"
V2_5_FIXED_DEPTH = [
    ("before", "alphabeta", DEFAULT, "3,4,5"),
    ("table", "alphabeta", WITH_TABLE, "3,4,5"),
    ("default", "alphabeta", WITH_PRUNING, "3,4,5,6"),
]
V2_5_STOCKFISH_LEVELS = STOCKFISH_LEVELS + (1900, 2100)
V2_5 = {
    "LOGS": LOGS.with_name("v2.5"),
    "FIXED_DEPTH": V2_5_FIXED_DEPTH,
    "EQUAL_TIME": [(ms, name, engine, heuristics) for ms in (300, 1000)
                   for name, engine, heuristics, _ in V2_5_FIXED_DEPTH],
    "MATCHES": [
        ("pruning-on-against-off", match_arguments("alphabeta", "alphabeta", 200, WITH_PRUNING, WITH_TABLE, seed=2504)),
        #an older version runs its own defaults when it is given ours
        ("v2.5-against-v2.4", match_arguments("alphabeta", "version:v2.4.2", 200, WITH_PRUNING, "default")),
    ],
    "STOCKFISH_LEVELS": V2_5_STOCKFISH_LEVELS,
    "STOCKFISH": [("stockfish-%d" % elo, match_arguments("alphabeta", "%s%d" % (STOCKFISH_PREFIX, elo), 50, WITH_PRUNING))
                  for elo in V2_5_STOCKFISH_LEVELS],
    "TACTICS_PLAYERS": [("alphabeta", DEFAULT), ("alphabeta", WITH_PRUNING)],
}
#v2.8: the fast engine with its default set, against the levels of v2.5 and v2.6 and two higher ones
V2_8_STOCKFISH_LEVELS = V2_5_STOCKFISH_LEVELS + (2300, 2500)
V2_8 = {
    "LOGS": LOGS.with_name("v2.8"),
    "FIXED_DEPTH": [],
    "EQUAL_TIME": [(ms, name, engine, "default") for ms in (300, 1000)
                   for name, engine in (("alphabeta", "alphabeta"), ("fast", "fast"))],
    "MATCHES": [("fast-against-v2.6", match_arguments("fast", "version:v2.6.4", 100, "default", "default", seed=2801))],
    "STOCKFISH_LEVELS": V2_8_STOCKFISH_LEVELS,
    "STOCKFISH": [("stockfish-%d" % elo, match_arguments("fast", "%s%d" % (STOCKFISH_PREFIX, elo), 50, "default"))
                  for elo in V2_8_STOCKFISH_LEVELS],
    "TACTICS_PLAYERS": [("fast", "default")],
}
#v2.9: the fixed benchmark. The settings are v2.8's with four times the games. Do not change them: later versions are
#compared with these numbers. FROZEN is the last classic engine, by commit, so the name can never point at other code.
FROZEN = "version:73f84bd7df11bde7f3adc207d46ba8c6c0f200f5"
V2_9 = {
    "LOGS": LOGS.with_name("v2.9"),
    "FIXED_DEPTH": [],
    "EQUAL_TIME": [(ms, "fast", "fast", "default") for ms in (300, 1000)],
    "MATCHES": [("against-frozen", match_arguments("fast", FROZEN, 200, "default", "default", seed=2901))],
    "STOCKFISH_LEVELS": V2_8_STOCKFISH_LEVELS,
    "STOCKFISH": [("stockfish-%d" % elo, match_arguments("fast", "%s%d" % (STOCKFISH_PREFIX, elo), 200, "default"))
                  for elo in V2_8_STOCKFISH_LEVELS],
    "TACTICS_PLAYERS": [("fast", "default")],
}


'''
Switches every step to the plan of that release. The settings above are the v2.4 plan.
'''
def use_release(release):
    if release == "v2.5":
        globals().update(V2_5)
    elif release == "v2.8":
        globals().update(V2_8)
    elif release == "v2.9":
        globals().update(V2_9)


def run_fixed_depth(jobs):
    for name, engine, heuristics, depths in FIXED_DEPTH:
        run(benchmark.main, "fixed-depth-" + name, ["--engines", engine, "--heuristics=" + heuristics,
                                                    "--depths", depths, "--runs", str(RUNS)])


def run_equal_time(jobs):
    for ms, name, engine, heuristics in EQUAL_TIME:
        run(benchmark.main, "equal-time-%d-%s" % (ms, name),
            ["--engines", engine, "--heuristics=" + heuristics, "--depths", "30", "--time-ms", str(ms),
             "--runs", str(RUNS), "--positions", OPENINGS])


def run_matches(jobs):
    for name, arguments in MATCHES:
        run(match.main, "games-" + name, arguments + ["--jobs", str(jobs)])


def run_stockfish(jobs):
    for name, arguments in STOCKFISH:
        run(match.main, "games-" + name, arguments + ["--jobs", str(jobs)])


def run_tactics(jobs):
    puzzles = tactics.load_puzzles()
    for ms in TACTICS_TIMES:
        out = LOGS / ("tactics-%d.csv" % ms)
        if not out.exists():
            players = [(engine, SearchLimits(30, ms, SEED, parse_heuristics(text)))
                       for engine, text in TACTICS_PLAYERS]
            print("wrote", tactics.write_results(tactics.run_tactics(puzzles, players, jobs), out), flush=True)


def run(tool, name, arguments):
    out = LOGS / (name + ".csv")
    if out.exists():
        print("already done:", out.name, flush=True)
        return
    print("==", out.name, flush=True)
    tool(arguments + ["--out", str(out)])


def read_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


'''
Engine a's points in game i of a match log, where a is white in games 0, 2, 4, ...
'''
def points(i, row):
    if row["result"] == "1/2-1/2":
        return 0.5
    return float((row["result"] == "1-0") == (i % 2 == 0))


'''
Engine a's score in each block of TRIAL_GAMES games. Every block plays all openings with both colours.
'''
def trial_scores(rows):
    scores = [points(i, row) for i, row in enumerate(rows)]
    return [sum(scores[i:i + TRIAL_GAMES]) / TRIAL_GAMES for i in range(0, len(scores), TRIAL_GAMES)]


def expected_score(rating, opponent):
    return 1 / (1 + 10 ** ((opponent - rating) / 400))


'''
The rating that makes the results most likely, from (opponent rating, points) pairs, with a 95% range from
resampling the games.
'''
def estimate_rating(results, resamples=1000):
    def fit(sample):
        low, high = 0.0, 4000.0
        scored = sum(score for _, score in sample)
        while high - low > 0.5: #the expected total grows with the rating, so halve the range until it fits
            middle = (low + high) / 2
            if sum(expected_score(middle, opponent) for opponent, _ in sample) < scored:
                low = middle
            else:
                high = middle
        return (low + high) / 2

    rng = random.Random(1)
    fits = sorted(fit([rng.choice(results) for _ in results]) for _ in range(resamples))
    return fit(results), fits[int(0.025 * resamples)], fits[int(0.975 * resamples)]


def mean_and_deviation(values):
    return statistics.mean(values), statistics.stdev(values) if len(values) > 1 else 0.0


def summarise_fixed_depth():
    values, disagreements = {}, 0
    print("\n### Fixed depth: totals over the 10 positions, mean and standard deviation over %d runs\n" % RUNS)
    print("| Engine | Depth | Nodes | Cutoffs | Time |\n|---|---|---|---|---|")
    for name, *_ in FIXED_DEPTH:
        path = LOGS / ("fixed-depth-%s.csv" % name)
        if not path.exists():
            continue
        rows = read_rows(path)
        for depth in sorted({int(r["depth_limit"]) for r in rows}):
            part = [r for r in rows if int(r["depth_limit"]) == depth]
            times = [sum(float(r["time_ms"]) for r in part if int(r["run"]) == run) / 1000 for run in range(1, RUNS + 1)]
            first = [r for r in part if r["run"] == "1"]
            print("| %s | %d | %s | %s | %.2f ± %.2f s |" % (
                name, depth, format(sum(int(r["nodes"]) for r in first), ","),
                format(sum(int(r["cutoffs"]) for r in first), ","), *mean_and_deviation(times)))
            if name in ("minimax", "baseline", "ordering"): #same evaluation and no quiescence: values must agree
                for r in part:
                    disagreements += values.setdefault((r["position"], depth), r["score"]) != r["score"]
    print("\nroot values compared: %d position and depth pairs, %d disagreements" % (len(values), disagreements))


def summarise_equal_time():
    print("\n### Equal time: depth finished on the 25 openings\n")
    print("| Engine | Time | Mean depth | Range | Nodes per second |\n|---|---|---|---|---|")
    for ms, name, *_ in EQUAL_TIME:
        path = LOGS / ("equal-time-%d-%s.csv" % (ms, name))
        if path.exists():
            rows = read_rows(path)
            depths = [int(r["depth"]) for r in rows]
            print("| %s | %d ms | %.2f ± %.2f | %d to %d | %s |" % (
                name, ms, *mean_and_deviation(depths), min(depths), max(depths),
                format(round(sum(int(r["nodes"]) for r in rows) / sum(float(r["time_ms"]) for r in rows) * 1000), ",")))


def summarise_matches():
    print("\n### Matches: %d ms per move\n" % TIME_MS)
    print("| Match | Wins | Draws | Losses | Score | Per trial of %d | Elo difference | Move limit draws |" % TRIAL_GAMES)
    print("|---|---|---|---|---|---|---|---|")
    for name, _ in MATCHES + STOCKFISH:
        path = LOGS / ("games-%s.csv" % name)
        if not path.exists():
            continue
        rows = read_rows(path)
        scores = [points(i, row) for i, row in enumerate(rows)]
        wins, draws, losses = (scores.count(value) for value in (1.0, 0.5, 0.0))
        elo = match.elo_difference(wins, draws, losses)
        mean, deviation = mean_and_deviation(trial_scores(rows))
        print("| %s | %d | %d | %d | %.1f%% | %.1f ± %.1f%% | %s | %d |" % (
            name, wins, draws, losses, 100 * mean, 100 * mean, 100 * deviation,
            "no finite value" if elo is None else "%+.0f ± %.0f" % elo,
            sum(row["reason"].startswith("move limit") for row in rows)))


def summarise_stockfish():
    results = []
    print("\n### Rating on Stockfish's scale\n")
    print("| Level | Games | Score | Expected at the rating below | Our ms per move | Stockfish's |\n|---|---|---|---|---|---|")
    levels = []
    for (name, _), elo in zip(STOCKFISH, STOCKFISH_LEVELS):
        path = LOGS / ("games-%s.csv" % name)
        if path.exists():
            rows = read_rows(path)
            levels.append((elo, rows))
            results += [(elo, points(i, row)) for i, row in enumerate(rows)]
    if not results:
        return
    rating, low, high = estimate_rating(results)
    for elo, rows in levels:
        ours = statistics.mean(float(row["black_avg_ms" if i % 2 else "white_avg_ms"]) for i, row in enumerate(rows))
        theirs = statistics.mean(float(row["white_avg_ms" if i % 2 else "black_avg_ms"]) for i, row in enumerate(rows))
        print("| %d | %d | %.1f%% | %.1f%% | %.0f | %.0f |" % (
            elo, len(rows), 100 * sum(points(i, row) for i, row in enumerate(rows)) / len(rows),
            100 * expected_score(rating, elo), ours, theirs))
    print("\nall %d games: %.0f (95%% range %.0f to %.0f)" % (len(results), rating, low, high))
    shared = [(elo, score) for elo, score in results if elo in V2_5_STOCKFISH_LEVELS]
    if 0 < len(shared) < len(results): #v2.5 and v2.6 only played these levels
        print("only the levels of v2.5 and v2.6, %d games: %.0f (95%% range %.0f to %.0f)" % (
            len(shared), *estimate_rating(shared)))


'''
Share of puzzles solved, with the 95% Wilson range
'''
def share(solved, total):
    z = 1.96
    p = solved / total
    middle = (p + z * z / (2 * total)) / (1 + z * z / total)
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return "%.1f%% (%.1f to %.1f)" % (100 * p, 100 * (middle - half), 100 * (middle + half))


def summarise_tactics():
    print("\n### Tactics: puzzles solved\n")
    print("| Engine | Heuristics | Time | Solved | %s | First move right | Mean depth |" % " | ".join(
        "%d-%d" % band for band in tactics.BANDS))
    print("|---" * (6 + len(tactics.BANDS)) + "|")
    for ms in TACTICS_TIMES:
        path = LOGS / ("tactics-%d.csv" % ms)
        if not path.exists():
            continue
        groups = {}
        for row in read_rows(path):
            groups.setdefault((row["engine"], row["heuristics"]), []).append(row)
        for (engine, heuristics), rows in groups.items():
            bands = [sum(int(r["solved"]) for r in rows if low <= int(r["rating"]) < high)
                     for low, high in tactics.BANDS]
            print("| %s | %s | %d ms | %s | %s | %d | %.2f |" % (
                engine, heuristics, ms, share(sum(bands), len(rows)), " | ".join(map(str, bands)),
                sum(int(r["first_move"]) for r in rows), statistics.mean(float(r["average_depth"]) for r in rows)))


def summary(jobs):
    summarise_fixed_depth()
    summarise_equal_time()
    summarise_matches()
    summarise_stockfish()
    summarise_tactics()


STEPS = {"fixed-depth": run_fixed_depth, "equal-time": run_equal_time, "matches": run_matches,
         "tactics": run_tactics, "stockfish": run_stockfish, "summary": summary}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the experiments of a release, or print their tables.")
    parser.add_argument("steps", nargs="+", choices=list(STEPS))
    parser.add_argument("--jobs", type=int, default=10, help="games or puzzles at the same time")
    parser.add_argument("--release", choices=("v2.4", "v2.5", "v2.8", "v2.9"), default="v2.4")
    args = parser.parse_args(argv)
    use_release(args.release)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8") #the tables use the plus-minus sign
    for step in args.steps:
        STEPS[step](args.jobs)


if __name__ == "__main__":
    main()
