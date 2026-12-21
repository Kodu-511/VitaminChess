#Engine-vs-engine runner: plays games between two engines, swapping colours every game
#Run: python chess/vitaminchess/arena/match.py alphabeta random --games 4 --depth 2
import argparse
import csv
import sys
from dataclasses import dataclass, field
from pathlib import Path

if __package__ in (None, ""): #run as a script: make the vitaminchess package importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from vitaminchess.core.ChessEngine import GameState
from vitaminchess.engines.search import ENGINES, SearchLimits, get_engine

START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
GAME_COLUMNS = ["game", "white", "black", "result", "reason", "plies", "white_avg_ms", "black_avg_ms",
                "start_fen", "moves"]


@dataclass
class GameRecord:
    white: str
    black: str
    startFen: str
    result: str = "*" #1-0, 0-1 or 1/2-1/2
    reason: str = ""
    moves: list = field(default_factory=list) #moves in coordinate notation, e.g. e2e4
    thinkMs: dict = field(default_factory=lambda: {"w": [], "b": []})

    def averageMs(self, colour):
        times = self.thinkMs[colour]
        return round(sum(times) / len(times), 2) if times else 0.0


'''
Plays one game. maxPlies adjudicates a draw when the game runs too long.
'''
def play_game(white, black, whiteLimits, blackLimits, fen=None, maxPlies=200):
    gs = GameState(fen)
    record = GameRecord(white, black, gs.getFen())
    players = {True: (get_engine(white), whiteLimits), False: (get_engine(black), blackLimits)}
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
'''
def run_match(a, b, games, limitsA, limitsB, startFens=None, maxPlies=200, seed=1, progress=None):
    startFens = startFens or [START_FEN]
    records = []
    for game in range(games):
        aIsWhite = game % 2 == 0
        fen = startFens[(game // 2) % len(startFens)]
        seedA = None if seed is None else seed + 2 * game
        seedB = None if seed is None else seed + 2 * game + 1
        la = SearchLimits(limitsA.depth, limitsA.time_ms, seedA)
        lb = SearchLimits(limitsB.depth, limitsB.time_ms, seedB)
        if aIsWhite:
            record = play_game(a, b, la, lb, fen, maxPlies)
        else:
            record = play_game(b, a, lb, la, fen, maxPlies)
        records.append(record)
        if progress:
            progress(game + 1, record)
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


def write_games(records, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(GAME_COLUMNS)
        for i, r in enumerate(records, 1):
            writer.writerow([i, r.white, r.black, r.result, r.reason, len(r.moves), r.averageMs("w"),
                             r.averageMs("b"), r.startFen, " ".join(r.moves)])
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description="Play engine-vs-engine games.")
    parser.add_argument("a", choices=list(ENGINES), help="first engine")
    parser.add_argument("b", choices=list(ENGINES), help="second engine")
    parser.add_argument("--games", type=int, default=2, help="games to play; colours swap every game")
    parser.add_argument("--depth", type=int, default=2, help="search depth for both engines")
    parser.add_argument("--depth-a", type=int, default=None, help="depth for engine a only")
    parser.add_argument("--depth-b", type=int, default=None, help="depth for engine b only")
    parser.add_argument("--time-ms", type=int, default=None,
                        help="time per move for both engines (iterative deepening up to the depth)")
    parser.add_argument("--max-plies", type=int, default=200, help="adjudicate a draw after this many plies")
    parser.add_argument("--seed", type=int, default=1, help="base seed for tie-breaking; -1 turns shuffling off")
    parser.add_argument("--positions", default=None, help="CSV with name and fen columns to use as openings")
    parser.add_argument("--out", default=None, help="write one CSV row per game here")
    args = parser.parse_args(argv)

    limitsA = SearchLimits(args.depth_a or args.depth, args.time_ms)
    limitsB = SearchLimits(args.depth_b or args.depth, args.time_ms)
    startFens = None
    if args.positions:
        from vitaminchess.arena.benchmark import load_positions
        startFens = [fen for _, fen in load_positions(args.positions)]

    def progress(n, record):
        print("game %d: %s (white) vs %s (black)  %s  %s, %d plies" % (
            n, record.white, record.black, record.result, record.reason, len(record.moves)), flush=True)

    records = run_match(args.a, args.b, args.games, limitsA, limitsB, startFens, args.max_plies,
                        None if args.seed == -1 else args.seed, progress)
    wins, draws, losses = score_for_a(records)
    print("%s vs %s: +%d =%d -%d" % (args.a, args.b, wins, draws, losses))
    if args.out:
        print("wrote", write_games(records, args.out))


if __name__ == "__main__":
    main()
