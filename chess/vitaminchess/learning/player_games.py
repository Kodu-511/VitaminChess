#Side test: quiet positions from one chess.com player's own public games, for evaluate.py --positions
#Run: python chess/vitaminchess/learning/player_games.py NAME
#These games are never used for training. They have no open licence, so they stay in data/, which is not in git.
import argparse
import csv
import io
import json
import multiprocessing
import sys
import urllib.request
from pathlib import Path

if __package__ in (None, ""): #run as a script: make the vitaminchess package importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from vitaminchess.learning.dataset import (COLUMNS, DATA_DIR, MAX_ELO_GAP, MIN_PLIES, RESULTS, process_game,
                                           read_games, san_moves)

ARCHIVES = "https://api.chess.com/pub/player/%s/games/archives"
UNFAIR_ENDINGS = {"timeout", "timevsinsufficient", "abandoned"} #the same endings the Lichess data leaves out


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "python-pgn-reader"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


'''
(game id, result, movetext) for a game that can be used, or the reason it cannot.
The rating and clock filters of the Lichess data are left out: this is about the player's own level.
'''
def read_game(game):
    if game.get("rules") != "chess" or not game.get("pgn"):
        return "not standard chess"
    if game.get("initial_setup") and not game["initial_setup"].startswith("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w"):
        return "custom start"
    if not game.get("rated"):
        return "not rated"
    if {game["white"]["result"], game["black"]["result"]} & UNFAIR_ENDINGS:
        return "not a normal ending"
    if abs(game["white"]["rating"] - game["black"]["rating"]) > MAX_ELO_GAP:
        return "rating gap too big"
    headers, movetext = next(read_games(io.StringIO(game["pgn"])))
    if headers.get("Result") not in RESULTS:
        return "no result"
    if len(san_moves(movetext)) < MIN_PLIES:
        return "too short"
    return game["url"].rsplit("/", 1)[-1], headers["Result"], movetext


def main(argv=None):
    parser = argparse.ArgumentParser(description="Take quiet positions from a chess.com player's public games.")
    parser.add_argument("player", help="chess.com username")
    parser.add_argument("--out", default=str(DATA_DIR / "player.csv"))
    parser.add_argument("--jobs", type=int, default=8, help="worker processes")
    args = parser.parse_args(argv)

    games, dropped = [], {}
    for url in fetch(ARCHIVES % args.player.lower())["archives"]: #one at a time, as chess.com asks
        for game in fetch(url)["games"]:
            read = read_game(game)
            if isinstance(read, str):
                dropped[read] = dropped.get(read, 0) + 1
            else:
                games.append(read)
    print("%d games used, dropped: %s" % (len(games), dropped))

    seen = set()
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with multiprocessing.Pool(args.jobs) as pool, open(args.out, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(COLUMNS)
        for gameId, result, positions, _, error in pool.imap(process_game, games, chunksize=10):
            if error:
                print(gameId, error)
            for ply, fen in positions:
                key = " ".join(fen.split()[:2])
                if key not in seen:
                    seen.add(key)
                    writer.writerow([gameId, ply, fen, RESULTS[result]])
    print("%d positions written to %s" % (len(seen), args.out))


if __name__ == "__main__":
    main()
