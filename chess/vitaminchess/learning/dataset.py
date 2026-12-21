#Data pipeline: turns a month of Lichess games into quiet positions labelled with the result of their game
#Run: python chess/vitaminchess/learning/dataset.py
#The games are split into train, validation and test BEFORE any position is taken from them.
import argparse
import csv
import hashlib
import io
import json
import multiprocessing
import random
import re
import sys
import time
import urllib.request
from pathlib import Path

if __package__ in (None, ""): #run as a script: make the vitaminchess package importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from vitaminchess.core.ChessEngine import GameState, Move
from vitaminchess.engines.search import INFINITY, AlphaBetaEngine, SearchStats, sideToMoveSign
from vitaminchess.eval.evaluation import evaluate

REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = REPO_ROOT / "data" #not in git: it can be rebuilt from the source file
MANIFEST = REPO_ROOT / "bench" / "learning" / "dataset.json"
SOURCE = "https://database.lichess.org/standard/"
MONTH = "2013-12"
SHA256 = "a77d132bdf7aece20f7f3b9b3aa69eae891f2a339e59bb148984c1577eba2de9" #from Lichess's own sha256sums.txt

SPLITS = ("train", "validation", "test")
RESULTS = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5} #from white's point of view, like the evaluation
COLUMNS = ["game", "ply", "fen", "result"]

MIN_ELO = 1600
MAX_ELO_GAP = 200 #a big gap decides games by skill, not by the position
MIN_SECONDS = 180 #starting clock; faster games are decided by the clock too often
MIN_PLIES = 30
SKIP_PLIES = 12 #opening moves are known by heart and repeat from game to game
POSITIONS_PER_GAME = 10
QUIET_HEURISTICS = frozenset({"ordering", "quiescence", "tapered"}) #the v2.2 default evaluation decides what is quiet

HEADER = re.compile(r'^\[(\w+) "(.*)"\]')
SAN = re.compile(r"^([NBRQK]?)([a-h]?)([1-8]?)x?([a-h][1-8])(?:=?([NBRQ]))?$")


'''
Yields (headers, movetext) for each game in a PGN text stream
'''
def read_games(lines):
    headers = {}
    for line in lines:
        found = HEADER.match(line)
        if found:
            headers[found.group(1)] = found.group(2)
        elif line.strip():
            yield headers, line.strip()
            headers = {}


'''
Why a game is left out, or "" when it is used. Only the headers are looked at.
'''
def reject_reason(headers):
    if headers.get("Result") not in RESULTS:
        return "no result"
    if headers.get("Termination") != "Normal":
        return "not a normal ending" #lost on time, abandoned or cheating: the result says little about the position
    clock = headers.get("TimeControl", "-").split("+")[0]
    if not clock.isdigit() or int(clock) < MIN_SECONDS:
        return "too fast or no clock"
    elos = [headers.get(name, "?") for name in ("WhiteElo", "BlackElo")]
    if not all(elo.isdigit() for elo in elos) or min(map(int, elos)) < MIN_ELO:
        return "rating too low"
    if abs(int(elos[0]) - int(elos[1])) > MAX_ELO_GAP:
        return "rating gap too big"
    return ""


'''
80% train, 10% validation, 10% test. Depends only on the game id, so a game always lands in the same split.
'''
def split_of(gameId):
    bucket = int(hashlib.sha256(gameId.encode()).hexdigest(), 16) % 10
    return "train" if bucket < 8 else "validation" if bucket == 8 else "test"


'''
The moves of a PGN movetext in SAN, without numbers, comments, annotations and the result
'''
def san_moves(movetext):
    text = re.sub(r"\{[^}]*\}", " ", movetext)
    tokens = (re.sub(r"^\d+\.+", "", token).rstrip("+#!?") for token in text.split())
    return [token for token in tokens if token and token not in RESULTS and token != "*" and token[0] != "$"]


'''
Finds the legal move for a SAN string. Raises ValueError when there is not exactly one.
'''
def parse_san(gs, san):
    castle = {"O-O": 2, "O-O-O": -2}.get(san)
    if castle:
        moves = [move for move in gs.getValidMoves() if move.isCastleMove and move.endCol - move.startCol == castle]
    else:
        found = SAN.match(san)
        if not found:
            raise ValueError("cannot read move " + san)
        kind, file, rank, target, promotion = found.groups()
        piece = ("w" if gs.whiteToMove else "b") + (kind or "p")
        end = Move.ranksToRows[target[1]], Move.filesToCols[target[0]]
        moves = []
        for row in range(8):
            for col in range(8):
                if gs.board[row][col] == piece and (not file or Move.filesToCols[file] == col) \
                        and (not rank or Move.ranksToRows[rank] == row):
                    gs.moveFunctions[piece[1]](row, col, moves)
        moves = [move for move in moves if (move.endRow, move.endCol) == end
                 and (not move.isPawnPromote or move.promotionChoice == promotion)]
        moves = [move for move in moves if is_legal(gs, move)]
    if len(moves) != 1:
        raise ValueError("%d moves match %s in %s" % (len(moves), san, gs.getFen()))
    return moves[0]


def is_legal(gs, move):
    gs.makeMove(move)
    gs.whiteToMove = not gs.whiteToMove
    legal = not gs.InCheck()
    gs.whiteToMove = not gs.whiteToMove
    gs.undoMove()
    return legal


'''
A position is quiet when the side to move is not in check and no capture or queen promotion changes its score:
quiescence search gives back exactly the static evaluation.
'''
def is_quiet(gs):
    if gs.InCheck() or gs.insufficientMaterial():
        return False
    static = sideToMoveSign(gs) * evaluate(gs.board, QUIET_HEURISTICS)
    #a window just above the static score is enough: anything better than static fails high
    score = AlphaBetaEngine().quiesce(gs, gs.getCaptureMoves(), False, 0, static, static + 1,
                                      SearchStats(QUIET_HEURISTICS)) if gs.getValidMoves() else INFINITY
    return score <= static


'''
Up to `count` quiet positions of one game, in game order. The game id seeds the choice, so it is repeatable.
Returns (positions, plies looked at), each position being (ply, fen).
'''
def quiet_positions(gameId, moves, count=POSITIONS_PER_GAME):
    plies = range(SKIP_PLIES, len(moves)) #the final position is left out: it is mate, stalemate or resignation
    order = random.Random(gameId).sample(plies, len(plies))
    gs = GameState()
    fens = {}
    for ply, san in enumerate(moves):
        if ply >= SKIP_PLIES:
            fens[ply] = gs.getFen()
        gs.makeMove(parse_san(gs, san))
    chosen, looked = [], 0
    for ply in order:
        looked += 1
        if is_quiet(GameState(fens[ply])):
            chosen.append((ply, fens[ply]))
            if len(chosen) == count:
                break
    return sorted(chosen), looked


#runs in a worker process; an unreadable game is reported, not hidden
def process_game(game):
    gameId, result, movetext = game
    try:
        positions, looked = quiet_positions(gameId, san_moves(movetext))
    except ValueError as error:
        return gameId, result, [], 0, str(error)
    return gameId, result, positions, looked, ""


def file_hash(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def download(month, folder):
    name = "lichess_db_standard_rated_%s.pgn.zst" % month
    path = Path(folder) / name
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        print("downloading", SOURCE + name, flush=True)
        partial = path.with_suffix(".part")
        urllib.request.urlretrieve(SOURCE + name, partial)
        partial.rename(path)
    return path


'''
Picks the games: reads the headers, drops unsuitable games and splits the rest. Returns (games, counts).
'''
def select_games(lines, limit=None):
    games = {split: [] for split in SPLITS}
    counts = {"games in file": 0}
    for headers, movetext in read_games(lines):
        counts["games in file"] += 1
        reason = reject_reason(headers)
        if not reason and len(san_moves(movetext)) < MIN_PLIES:
            reason = "too short"
        if reason:
            counts[reason] = counts.get(reason, 0) + 1
            continue
        gameId = headers["Site"].rsplit("/", 1)[-1]
        games[split_of(gameId)].append((gameId, headers["Result"], movetext))
        if limit and sum(map(len, games.values())) >= limit:
            break
    return games, counts


'''
Writes one CSV per split and returns the numbers for the manifest.
A board that was already used, in this split or an earlier one, is skipped, so no test position was trained on.
'''
def build(games, folder, jobs):
    seen = set()
    summary = {}
    with multiprocessing.Pool(jobs) as pool:
        for split in SPLITS:
            path = Path(folder) / (split + ".csv")
            stats = {"games": len(games[split]), "unreadable games": 0, "positions checked": 0, "positions": 0,
                     "duplicates dropped": 0, "white wins": 0, "draws": 0, "black wins": 0}
            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f, lineterminator="\n")
                writer.writerow(COLUMNS)
                for gameId, result, positions, looked, error in pool.imap(process_game, games[split], chunksize=50):
                    if error:
                        stats["unreadable games"] += 1
                        print(gameId, error, flush=True)
                        continue
                    stats["positions checked"] += looked
                    stats[{"1-0": "white wins", "0-1": "black wins"}.get(result, "draws")] += 1
                    for ply, fen in positions:
                        key = " ".join(fen.split()[:2])
                        if key in seen:
                            stats["duplicates dropped"] += 1
                            continue
                        seen.add(key)
                        writer.writerow([gameId, ply, fen, RESULTS[result]])
                        stats["positions"] += 1
            stats["sha256"] = file_hash(path)
            summary[split] = stats
            print(split, stats, flush=True)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the training, validation and test positions.")
    parser.add_argument("--data", default=str(DATA_DIR), help="folder for the download and the CSV files")
    parser.add_argument("--manifest", default=str(MANIFEST), help="JSON file that records the source and the counts")
    parser.add_argument("--games", type=int, default=None, help="stop after this many suitable games (for a quick try)")
    parser.add_argument("--jobs", type=int, default=8, help="worker processes")
    args = parser.parse_args(argv)

    import zstandard #only needed here, so the rest of the module works without it
    start = time.perf_counter()
    source = download(MONTH, Path(args.data) / "raw")
    checksum = file_hash(source)
    if checksum != SHA256:
        raise SystemExit("checksum of %s is wrong, delete it and try again" % source)
    with open(source, "rb") as f:
        text = io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8")
        games, counts = select_games(text, args.games)
    print(counts, {split: len(games[split]) for split in SPLITS}, flush=True)
    summary = build(games, args.data, args.jobs)
    manifest = {
        "source": SOURCE + source.name, "license": "CC0 1.0", "sha256": checksum,
        "filters": {"termination": "Normal", "min_elo": MIN_ELO, "max_elo_gap": MAX_ELO_GAP,
                    "min_seconds": MIN_SECONDS, "min_plies": MIN_PLIES, "skip_plies": SKIP_PLIES,
                    "positions_per_game": POSITIONS_PER_GAME},
        "file": counts, "splits": summary,
    }
    path = Path(args.manifest)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("done in %.0f s, wrote %s" % (time.perf_counter() - start, path))


if __name__ == "__main__":
    main()
