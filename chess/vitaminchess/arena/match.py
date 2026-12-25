#Engine-vs-engine runner: plays games between two engines, swapping colours every game
#Run: python chess/vitaminchess/arena/match.py alphabeta random --games 4 --depth 2
#A player can also be Stockfish held to a rating: match.py alphabeta stockfish:1320 --games 4 --time-ms 300
#or an older version of this engine: match.py alphabeta version:v2.3.3 --games 400 --time-ms 300 --sprt 0 30
import argparse
import csv
import math
import multiprocessing
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path

if __package__ in (None, ""): #run as a script: make the vitaminchess package importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from vitaminchess.arena.full_speed import keep_full_speed
from vitaminchess.arena.sprt import Sprt, pair_scores
from vitaminchess.arena.uci import STOCKFISH, StockfishPlayer
from vitaminchess.arena.versions import VERSION, VersionPlayer, checkout
from vitaminchess.core.ChessEngine import GameState
from vitaminchess.engines.search import ENGINES, SearchLimits, get_engine
from vitaminchess.heuristics import DEFAULT_HEURISTICS, describe_heuristics, parse_heuristics

START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
GAME_COLUMNS = ["game", "white", "black", "result", "reason", "plies", "white_avg_ms", "black_avg_ms",
                "white_heuristics", "black_heuristics", "start_fen", "moves"]


@dataclass
class GameRecord:
    white: str
    black: str
    startFen: str
    result: str = "*" #1-0, 0-1 or 1/2-1/2
    reason: str = ""
    moves: list = field(default_factory=list) #moves in coordinate notation, e.g. e2e4
    whiteHeuristics: str = ""
    blackHeuristics: str = ""
    thinkMs: dict = field(default_factory=lambda: {"w": [], "b": []})

    def averageMs(self, colour):
        times = self.thinkMs[colour]
        return round(sum(times) / len(times), 2) if times else 0.0


'''
The engine behind a player name: one of ours, "stockfish:1320" for Stockfish held to that rating, or
"version:v2.3.3" for an older version of ours.
'''
def open_player(name, startFen):
    if name.startswith(STOCKFISH):
        return StockfishPlayer(int(name.removeprefix(STOCKFISH)), startFen)
    if name.startswith(VERSION):
        return VersionPlayer(name.removeprefix(VERSION), startFen)
    return get_engine(name)


def describe_player(name, limits):
    if name.startswith(VERSION) and limits.heuristics == DEFAULT_HEURISTICS:
        return "its own defaults"
    return "" if name.startswith(STOCKFISH) else describe_heuristics(limits.heuristics)


def player_name(text):
    if text.startswith(VERSION):
        try:
            checkout(text.removeprefix(VERSION)) #once, before the games start in parallel
        except ValueError as error:
            raise argparse.ArgumentTypeError(str(error))
        return text
    if text not in ENGINES and not (text.startswith(STOCKFISH) and text.removeprefix(STOCKFISH).isdigit()):
        raise argparse.ArgumentTypeError("pick one of %s, stockfish:RATING or version:TAG" % ", ".join(ENGINES))
    return text


'''
Plays one game. maxPlies adjudicates a draw when the game runs too long.
'''
def play_game(white, black, whiteLimits, blackLimits, fen=None, maxPlies=200):
    gs = GameState(fen)
    record = GameRecord(white, black, gs.getFen(),
                        whiteHeuristics=describe_player(white, whiteLimits),
                        blackHeuristics=describe_player(black, blackLimits))
    players = {}
    try:
        players[True] = open_player(white, record.startFen), whiteLimits
        players[False] = open_player(black, record.startFen), blackLimits
        return play_moves(gs, record, players, maxPlies)
    finally:
        for engine, _ in players.values():
            if isinstance(engine, (StockfishPlayer, VersionPlayer)):
                engine.close()


def play_moves(gs, record, players, maxPlies):
    while True:
        gs.getValidMoves()
        if gs.checkMate:
            record.result, record.reason = ("0-1" if gs.whiteToMove else "1-0"), "checkmate"
            break
        if gs.staleMate:
            record.result, record.reason = "1/2-1/2", "stalemate"
            break
        if gs.draw:
            record.result, record.reason = "1/2-1/2", gs.drawReason
            break
        if len(record.moves) >= maxPlies:
            record.result, record.reason = "1/2-1/2", "move limit (%d plies)" % maxPlies
            break
        engine, limits = players[gs.whiteToMove]
        result = engine.choose_move(gs, limits)
        record.thinkMs["w" if gs.whiteToMove else "b"].append(result.time_ms)
        record.moves.append(result.move.getChessNotation())
        gs.makeMove(result.move)
    return record


'''
Plays `games` games between engines a and b, a taking white in the even-numbered ones.
Every start position is played with both colours. seed varies the games reproducibly; None repeats them.
jobs is how many games run at the same time, each in its own process.
stop(records) is asked after every pair of games whether the match can end early.
'''
def run_match(a, b, games, limitsA, limitsB, startFens=None, maxPlies=200, seed=1, progress=None, jobs=1,
              stop=None):
    startFens = startFens or [START_FEN]
    schedule = [] #play_game arguments for every game
    for game in range(games):
        aIsWhite = game % 2 == 0
        fen = startFens[(game // 2) % len(startFens)]
        seedA = None if seed is None else seed + 2 * game
        seedB = None if seed is None else seed + 2 * game + 1
        la = replace(limitsA, seed=seedA)
        lb = replace(limitsB, seed=seedB)
        if aIsWhite:
            schedule.append((a, b, la, lb, fen, maxPlies))
        else:
            schedule.append((b, a, lb, la, fen, maxPlies))
    if jobs > 1:
        with multiprocessing.Pool(jobs, keep_full_speed) as pool:
            return collect(pool.imap(playScheduled, schedule), progress, stop)
    return collect(map(playScheduled, schedule), progress, stop)


def playScheduled(arguments):
    return play_game(*arguments)


def collect(games, progress, stop=None):
    records = []
    for record in games:
        records.append(record)
        if progress:
            progress(len(records), record)
        if stop and len(records) % 2 == 0 and stop(records):
            break
    return records


'''
Wins, draws and losses from engine a's point of view (a is white in games 1, 3, 5, ...)
'''
def score_for_a(records):
    wins = draws = losses = 0
    for game, record in enumerate(records):
        if record.result == "1/2-1/2":
            draws += 1
        elif (record.result == "1-0") == (game % 2 == 0):
            wins += 1
        else:
            losses += 1
    return wins, draws, losses


'''
Elo difference for engine a and its 95% margin, from the wins, draws and losses.
None when a scored 0% or 100%, where the formula has no finite answer.
'''
def elo_difference(wins, draws, losses):
    games = wins + draws + losses
    score = (wins + draws / 2) / games if games else 0
    if score <= 0 or score >= 1:
        return None
    variance = (wins * (1 - score) ** 2 + draws * (0.5 - score) ** 2 + losses * score ** 2) / games
    error = 1.96 * math.sqrt(variance / games)
    slope = 400 / math.log(10) / (score * (1 - score)) #Elo per unit of score at this point
    return 400 * math.log10(score / (1 - score)), slope * error


def write_games(records, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(GAME_COLUMNS)
        for i, r in enumerate(records, 1):
            writer.writerow([i, r.white, r.black, r.result, r.reason, len(r.moves), r.averageMs("w"),
                             r.averageMs("b"), r.whiteHeuristics, r.blackHeuristics, r.startFen, " ".join(r.moves)])
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description="Play engine-vs-engine games.")
    parser.add_argument("a", type=player_name, help="first engine: %s, stockfish:RATING or version:TAG" % ", ".join(ENGINES))
    parser.add_argument("b", type=player_name, help="second engine, same choices")
    parser.add_argument("--games", type=int, default=2, help="games to play; colours swap every game")
    parser.add_argument("--depth", type=int, default=2, help="search depth for both engines")
    parser.add_argument("--depth-a", type=int, default=None, help="depth for engine a only")
    parser.add_argument("--depth-b", type=int, default=None, help="depth for engine b only")
    parser.add_argument("--time-ms", type=int, default=None,
                        help="time per move for both engines (iterative deepening up to the depth)")
    parser.add_argument("--nodes", type=int, default=None,
                        help="most positions per move for both engines: a fair match for engines that cost the same per "
                             "position, whatever the speed of the computer")
    parser.add_argument("--max-plies", type=int, default=200, help="adjudicate a draw after this many plies")
    parser.add_argument("--seed", type=int, default=1, help="base seed for tie-breaking; -1 turns shuffling off")
    parser.add_argument("--heuristics-a", default="default", help="engine a: all, none, default or a list")
    parser.add_argument("--heuristics-b", default="default", help="engine b: all, none, default or a list")
    parser.add_argument("--jobs", type=int, default=1, help="games to play at the same time")
    parser.add_argument("--positions", default=None, help="CSV with name and fen columns to use as openings")
    parser.add_argument("--sprt", type=float, nargs=2, metavar=("ELO0", "ELO1"), default=None,
                        help="stop as soon as it is clear whether a is ELO1 stronger or only ELO0; --games is the most")
    parser.add_argument("--out", default=None, help="write one CSV row per game here")
    args = parser.parse_args(argv)

    if args.sprt and (args.games % 2 or args.sprt[0] >= args.sprt[1]):
        parser.error("--sprt needs an even number of games, and ELO0 below ELO1")

    keep_full_speed()
    limitsA = SearchLimits(args.depth_a or args.depth, args.time_ms,
                           heuristics=parse_heuristics(args.heuristics_a), nodes=args.nodes)
    limitsB = SearchLimits(args.depth_b or args.depth, args.time_ms,
                           heuristics=parse_heuristics(args.heuristics_b), nodes=args.nodes)
    startFens = None
    if args.positions:
        from vitaminchess.arena.benchmark import load_positions
        startFens = [fen for _, fen in load_positions(args.positions)]

    played = []

    def progress(n, record):
        played.append(record)
        if args.out: #written after every game, so a stopped match keeps its log
            write_games(played, args.out)
        print("game %d: %s (white) vs %s (black)  %s  %s, %d plies" % (
            n, record.white, record.black, record.result, record.reason, len(record.moves)), flush=True)

    test = Sprt(*args.sprt) if args.sprt else None
    records = run_match(args.a, args.b, args.games, limitsA, limitsB, startFens, args.max_plies,
                        None if args.seed == -1 else args.seed, progress, args.jobs,
                        test and (lambda records: test.verdict(pair_scores(records)) is not None))
    wins, draws, losses = score_for_a(records)
    print("%s (%s) vs %s (%s): +%d =%d -%d" % (
        args.a, describe_player(args.a, limitsA), args.b, describe_player(args.b, limitsB),
        wins, draws, losses))
    elo = elo_difference(wins, draws, losses)
    if elo is not None:
        print("Elo difference: %+.0f +/- %.0f (95%%)" % elo)
    if test:
        scores = pair_scores(records)
        print("Early stopping test, %+g against %+g Elo: %s after %d of at most %d games (log ratio %.2f, bound %.2f)" % (
            *args.sprt, test.verdict(scores) or "no verdict", len(records), args.games, test.ratio(scores), test.bound))
    if args.out:
        print("wrote", write_games(records, args.out))


if __name__ == "__main__":
    main()
