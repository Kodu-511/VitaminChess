#The v2.6 training data: positions the search really scores, and positions from games, each with a Stockfish score
#Run: python chess/vitaminchess/learning/scored_dataset.py
#It uses the same games and the same split by game as dataset.py. A stopped run carries on where it was.
import argparse
import csv
import io
import json
import multiprocessing
import random
import subprocess
import sys
import time
from pathlib import Path

if __package__ in (None, ""): #run as a script: make the vitaminchess package importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from vitaminchess.arena.full_speed import keep_full_speed
from vitaminchess.arena.uci import find_stockfish
from vitaminchess.core.ChessEngine import GameState
from vitaminchess.engines.search import AlphaBetaEngine, SearchLimits
from vitaminchess.learning.dataset import (DATA_DIR, MONTH, REPO_ROOT, RESULTS, SHA256, SKIP_PLIES, SOURCE, SPLITS,
                                           download, file_hash, is_quiet, parse_san, san_moves, select_games)

SCORED_DIR = DATA_DIR / "v2.6" #not in git: it can be rebuilt from the source file
MANIFEST = REPO_ROOT / "bench" / "learning" / "scored_dataset.json"
#source: "game" is a position from the game itself, "search" one the engine scored while thinking about a position
#in it. quiet: no capture or promotion changes the engine's own score. result: how the game ended, for white (1, 0.5
#or 0), only for game positions, because a line the search made up has no result.
POSITION_COLUMNS = ["game", "ply", "source", "quiet", "fen", "result"]
#score: centipawns for white, empty when there is a forced mate; mate: moves to it, negative when black gives it
COLUMNS = POSITION_COLUMNS + ["score", "mate"]

GAME_POSITIONS = 2 #from each game
SEARCHES = 2 #searched positions of each game
SEARCH_POSITIONS = 2 #kept from each search
SEARCH_DEPTH = 3 #about what the engine reaches in 300 ms
NODES = 20000 #Stockfish's effort for one position; a fixed node count gives the same score on every computer


'''
Alpha-beta that also keeps a random sample of the positions it scores: each one is equally likely to be kept
'''
class SamplingEngine(AlphaBetaEngine):

    def __init__(self, count, rng):
        self.count, self.rng = count, rng
        self.scored = 0
        self.sample = []

    def quiesce(self, state, moves, inCheck, ply, alpha, beta, stats):
        if not inCheck: #in check it tries every move instead of using the static score
            self.scored += 1
            if len(self.sample) < self.count:
                self.sample.append(state.getFen())
            else:
                place = self.rng.randrange(self.scored)
                if place < self.count:
                    self.sample[place] = state.getFen()
        return super().quiesce(state, moves, inCheck, ply, alpha, beta, stats)


'''
The positions taken from one game, as (ply, source, quiet, fen). The game id seeds every choice, so it is repeatable.
'''
def game_positions(gameId, moves):
    rng = random.Random("v2.6 " + gameId)
    plies = range(SKIP_PLIES, len(moves)) #the final position is left out, as in dataset.py
    chosen = rng.sample(plies, min(len(plies), GAME_POSITIONS + SEARCHES))
    gs = GameState()
    fens = {}
    for ply, san in enumerate(moves):
        if ply in chosen:
            fens[ply] = gs.getFen()
        gs.makeMove(parse_san(gs, san))
    found = [(ply, "game", fens[ply]) for ply in chosen[:GAME_POSITIONS]]
    for ply in chosen[GAME_POSITIONS:]:
        engine = SamplingEngine(SEARCH_POSITIONS, rng)
        engine.choose_move(GameState(fens[ply]), SearchLimits(SEARCH_DEPTH))
        found += [(ply, "search", fen) for fen in engine.sample]
    positions = []
    for ply, source, fen in found:
        gs = GameState(fen)
        if gs.getValidMoves() and not gs.draw: #nothing to score when the game is over
            positions.append((ply, source, int(is_quiet(gs)), fen))
    return positions


#runs in a worker process; an unreadable game is reported, not hidden
def process_game(game):
    gameId, result, movetext = game
    try:
        return gameId, result, game_positions(gameId, san_moves(movetext)), ""
    except ValueError as error:
        return gameId, result, [], str(error)


'''
Writes the positions of every split, without scores. A board that was already used is skipped, so no position is in two
splits. The file gets its name only when it is complete.
'''
def write_positions(games, folder, jobs):
    if all((folder / (split + "-positions.csv")).exists() for split in SPLITS):
        print("positions are already there", flush=True)
        return
    seen = set()
    with multiprocessing.Pool(jobs, keep_full_speed) as pool:
        for split in SPLITS:
            path = folder / (split + "-positions.csv")
            partial = path.with_suffix(".part")
            dropped = unreadable = written = 0
            with open(partial, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f, lineterminator="\n")
                writer.writerow(POSITION_COLUMNS)
                for gameId, result, positions, error in pool.imap(process_game, games[split], chunksize=20):
                    if error:
                        unreadable += 1
                        print(gameId, error, flush=True)
                    for ply, source, quiet, fen in positions:
                        key = " ".join(fen.split()[:2])
                        if key in seen:
                            dropped += 1
                            continue
                        seen.add(key)
                        written += 1
                        writer.writerow([gameId, ply, source, quiet, fen, RESULTS[result] if source == "game" else ""])
            partial.replace(path)
            print("%s: %d positions, %d repeats dropped, %d unreadable games" % (split, written, dropped, unreadable),
                  flush=True)


'''
One Stockfish process at full strength that scores positions
'''
class Scorer:

    def __init__(self, nodes=NODES, command=None):
        self.nodes = nodes
        self.name = ""
        self.process = subprocess.Popen(command or find_stockfish(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        text=True, bufsize=1)
        keep_full_speed(self.process)
        self.send("uci")
        for line in self.read_until("uciok"):
            if line.startswith("id name "):
                self.name = line.removeprefix("id name ")
        self.send("setoption name Threads value 1")
        self.send("setoption name Hash value 8")

    def send(self, line):
        self.process.stdin.write(line + "\n")
        self.process.stdin.flush()

    def read_until(self, word):
        lines = []
        while not lines or lines[-1].split(" ")[0] != word:
            line = self.process.stdout.readline()
            if not line:
                raise RuntimeError("Stockfish stopped without sending %r" % word)
            lines.append(line.strip())
        return lines

    '''
    (score, mate) for white; one of them is None
    '''
    def score(self, fen):
        self.send("ucinewgame") #forgets the last position, so the order of the positions does not matter
        self.send("position fen " + fen)
        self.send("go nodes %d" % self.nodes)
        kind, value = read_score(self.read_until("bestmove"))
        if fen.split()[1] == "b":
            value = -value
        return (value, None) if kind == "cp" else (None, value)

    def close(self):
        self.process.stdin.close() #Stockfish stops when its input ends
        self.process.wait(timeout=10)
        self.process.stdout.close()


'''
("cp" or "mate", value) for the side to move, from the last score that is exact and not only a bound
'''
def read_score(lines):
    for line in reversed(lines):
        words = line.split()
        if words[:1] == ["info"] and "score" in words and "lowerbound" not in words and "upperbound" not in words:
            place = words.index("score")
            return words[place + 1], int(words[place + 2])
    raise RuntimeError("Stockfish gave no score")


scorer = None #each worker process has its own


def start_scorer(nodes):
    global scorer
    keep_full_speed()
    scorer = Scorer(nodes)


def score_row(row):
    score, mate = scorer.score(row["fen"])
    return {**row, "score": "" if score is None else score, "mate": "" if mate is None else mate}


def read_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        yield from csv.DictReader(f)


'''
Adds the scores to one split. A stopped run left a .part file: its whole lines are kept.
'''
def score_split(split, folder, jobs, nodes=NODES):
    path = folder / (split + ".csv")
    if path.exists():
        return path
    partial = path.with_suffix(".part")
    done = b""
    if partial.exists():
        done = partial.read_bytes()
        done = done[:done.rfind(b"\n") + 1]
    rows = list(read_rows(folder / (split + "-positions.csv")))
    skip = max(0, done.count(b"\n") - 1)
    start = time.perf_counter()
    with open(partial, "wb") as f:
        f.write(done or (",".join(COLUMNS) + "\n").encode())
    with open(partial, "a", newline="", encoding="utf-8") as f, multiprocessing.Pool(jobs, start_scorer, (nodes,)) as pool:
        writer = csv.DictWriter(f, COLUMNS, lineterminator="\n")
        for i, row in enumerate(pool.imap(score_row, rows[skip:], chunksize=50), skip + 1):
            writer.writerow(row)
            if i % 20000 == 0:
                f.flush()
                print("%s: %d of %d scored, %.0f s" % (split, i, len(rows), time.perf_counter() - start), flush=True)
    partial.replace(path)
    return path


def describe(path):
    counts = {"games": set(), "positions": 0, "from games": 0, "from searches": 0, "quiet": 0, "forced mates": 0,
              "white to move": 0}
    for row in read_rows(path):
        counts["games"].add(row["game"])
        counts["positions"] += 1
        counts["from games" if row["source"] == "game" else "from searches"] += 1
        counts["quiet"] += row["quiet"] == "1"
        counts["forced mates"] += row["mate"] != ""
        counts["white to move"] += row["fen"].split()[1] == "w"
    return {**counts, "games": len(counts["games"]), "sha256": file_hash(path)}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the positions with Stockfish scores.")
    parser.add_argument("--data", default=str(DATA_DIR), help="folder with the downloaded games")
    parser.add_argument("--out", default=str(SCORED_DIR), help="folder for the CSV files")
    parser.add_argument("--manifest", default=str(MANIFEST), help="JSON file that records the settings and the counts")
    parser.add_argument("--games", type=int, default=None, help="stop after this many suitable games (for a quick try)")
    parser.add_argument("--nodes", type=int, default=NODES, help="Stockfish nodes per position")
    parser.add_argument("--jobs", type=int, default=10, help="worker processes")
    args = parser.parse_args(argv)

    import zstandard #only needed here, so the rest of the module works without it
    keep_full_speed()
    folder = Path(args.out)
    folder.mkdir(parents=True, exist_ok=True)
    source = download(MONTH, Path(args.data) / "raw")
    if file_hash(source) != SHA256:
        raise SystemExit("checksum of %s is wrong, delete it and try again" % source)
    with open(source, "rb") as f:
        text = io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8")
        games, _ = select_games(text, args.games)
    write_positions(games, folder, args.jobs)
    splits = {}
    for split in SPLITS:
        splits[split] = describe(score_split(split, folder, args.jobs, args.nodes))
        print(split, splits[split], flush=True)
    judge = Scorer(args.nodes)
    judge.close()
    manifest = {
        "source": SOURCE + source.name, "license": "CC0 1.0", "sha256": SHA256,
        "games": "the same filters and split as dataset.json",
        "per game": {"game positions": GAME_POSITIONS, "searches": SEARCHES, "positions per search": SEARCH_POSITIONS,
                     "search depth": SEARCH_DEPTH, "skip_plies": SKIP_PLIES},
        "scores": {"engine": judge.name, "nodes": args.nodes, "point of view": "white"},
        "splits": splits,
    }
    path = Path(args.manifest)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("wrote", path)


if __name__ == "__main__":
    main()
