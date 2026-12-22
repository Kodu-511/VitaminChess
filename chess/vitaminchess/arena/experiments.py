#The v2.4 experiments (docs/experiments.md): every setting is here, so one command repeats any of them
#Run: python chess/vitaminchess/arena/experiments.py fixed-depth equal-time matches tactics stockfish
#     python chess/vitaminchess/arena/experiments.py summary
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
from vitaminchess.arena.uci import STOCKFISH
from vitaminchess.engines.search import SearchLimits
from vitaminchess.heuristics import HEURISTICS, parse_heuristics

REPO_ROOT = Path(__file__).resolve().parents[3]
LOGS = REPO_ROOT / "bench" / "logs" / "v2.4"
OPENINGS = str(REPO_ROOT / "bench" / "openings.csv")
TRIAL_GAMES = 50 #one trial: each of the 25 openings with both colours
SEED = 2001
TIME_MS = 300
RUNS = 3 #repeats of every timed search

HANDWRITTEN = ",".join(name for name in HEURISTICS if name != "tuned")

#fixed depth: (log name, engine, heuristics, depths). Minimax stops at 3 because depth 4 would take hours.
FIXED_DEPTH = [
    ("minimax", "minimax", "none", "1,2,3"),
    ("baseline", "alphabeta", "none", "1,2,3,4"),
    ("ordering", "alphabeta", "ordering", "1,2,3,4"),
    ("default", "alphabeta", "default", "1,2,3,4,5"),
    ("learned", "alphabeta", "all", "1,2,3,4"),
]

#equal time: the depth each engine finishes on the 25 openings
EQUAL_TIME = [(ms, name, engine, heuristics) for ms in (300, 1000)
              for name, engine, heuristics, _ in FIXED_DEPTH if name != "ordering"]


def match_arguments(a, b, games, heuristicsA="default", heuristicsB="default", seed=SEED):
    return [a, b, "--heuristics-a=" + heuristicsA, "--heuristics-b=" + heuristicsB, "--games", str(games),
            "--depth", "30", "--time-ms", str(TIME_MS), "--max-plies", "200", "--seed", str(seed),
            "--positions", OPENINGS]


def without(name):
    return ",".join(other for other in HEURISTICS if other != name)


#each step of the engine against the one before it, then everything with one part taken out
MATCHES = [
    ("minimax-against-random", match_arguments("minimax", "random", 100, "none", "none")),
    ("baseline-against-minimax", match_arguments("alphabeta", "minimax", 200, "none", "none")),
    ("default-against-baseline", match_arguments("alphabeta", "alphabeta", 200, "default", "none")),
    ("default-without-ordering", match_arguments("alphabeta", "alphabeta", 200, "-ordering", "default")),
    ("default-without-quiescence", match_arguments("alphabeta", "alphabeta", 200, "-quiescence", "default")),
    ("default-without-tapered", match_arguments("alphabeta", "alphabeta", 200, "-tapered", "default")),
] + [("all-without-" + name, match_arguments("alphabeta", "alphabeta", 200, without(name), "all"))
     for name in HEURISTICS]

STOCKFISH_LEVELS = (1320, 1500, 1700, 1900)
STOCKFISH = [("stockfish-%d" % elo, match_arguments("alphabeta", "%s%d" % (STOCKFISH, elo), 100))
             for elo in STOCKFISH_LEVELS]

#tactics: (engine, heuristics), each at every limit
TACTICS_PLAYERS = [("random", "none"), ("minimax", "none"), ("alphabeta", "none"), ("alphabeta", "ordering"),
                   ("alphabeta", "ordering,quiescence"), ("alphabeta", "default"), ("alphabeta", HANDWRITTEN),
                   ("alphabeta", "all")]
TACTICS_TIMES = (100, 300, 1000)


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
    for (name, _), elo in zip(STOCKFISH, STOCKFISH_LEVELS):
        path = LOGS / ("games-%s.csv" % name)
        if path.exists():
            results += [(elo, points(i, row)) for i, row in enumerate(read_rows(path))]
    if results:
        print("\nrating on Stockfish's scale from %d games: %.0f (95%% range %.0f to %.0f)" % (
            len(results), *estimate_rating(results)))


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
    parser = argparse.ArgumentParser(description="Run the v2.4 experiments, or print their tables.")
    parser.add_argument("steps", nargs="+", choices=list(STEPS))
    parser.add_argument("--jobs", type=int, default=10, help="games or puzzles at the same time")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8") #the tables use the plus-minus sign
    for step in args.steps:
        STEPS[step](args.jobs)


if __name__ == "__main__":
    main()
