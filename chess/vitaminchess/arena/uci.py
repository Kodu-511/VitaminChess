#Stockfish as an opponent, spoken to over UCI, the text protocol chess engines share
#It is held to a rating with UCI_LimitStrength and UCI_Elo. Its choices are random then, and it has no seed.
#The program is not part of this repository: put it anywhere under data/stockfish, or set STOCKFISH_PATH.
import os
import subprocess
import time
from pathlib import Path

from vitaminchess.arena.full_speed import keep_full_speed
from vitaminchess.engines.search import Engine, SearchLimits, SearchResult

STOCKFISH = "stockfish:" #player names look like stockfish:1320
STOCKFISH_DIR = Path(__file__).resolve().parents[3] / "data" / "stockfish"
MATE_SCORE = 100000


def find_stockfish():
    if os.environ.get("STOCKFISH_PATH"):
        return [os.environ["STOCKFISH_PATH"]]
    for path in sorted(STOCKFISH_DIR.rglob("stockfish*")):
        if path.is_file() and (path.suffix == ".exe" or (os.name != "nt" and os.access(path, os.X_OK))):
            return [str(path)]
    raise FileNotFoundError("Stockfish not found: put it under %s or set STOCKFISH_PATH" % STOCKFISH_DIR)


'''
One Stockfish process, for one game that starts from startFen
'''
class StockfishPlayer(Engine):

    def __init__(self, elo, startFen, command=None):
        self.name = STOCKFISH + str(elo)
        self.startFen = startFen
        self.version = ""
        self.options = {} #option name -> the line that describes it
        self.process = subprocess.Popen(command or find_stockfish(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        text=True, bufsize=1)
        keep_full_speed(self.process)
        try:
            self.send("uci")
            for line in self.readUntil("uciok"):
                if line.startswith("id name "):
                    self.version = line.removeprefix("id name ")
                elif line.startswith("option name "):
                    self.options[line.removeprefix("option name ").split(" type ")[0]] = line
            low, high = self.eloRange()
            if not low <= elo <= high:
                raise ValueError("this Stockfish can play from %d to %d, not %d" % (low, high, elo))
            for name, value in (("Threads", 1), ("Hash", 16), ("UCI_LimitStrength", "true"), ("UCI_Elo", elo)):
                self.send("setoption name %s value %s" % (name, value))
            self.send("ucinewgame")
            self.send("isready")
            self.readUntil("readyok")
        except BaseException:
            self.close()
            raise

    def eloRange(self):
        words = self.options["UCI_Elo"].split()
        return int(words[words.index("min") + 1]), int(words[words.index("max") + 1])

    def send(self, line):
        self.process.stdin.write(line + "\n")
        self.process.stdin.flush()

    '''
    The lines up to the one that starts with word, that one included
    '''
    def readUntil(self, word):
        lines = []
        while True:
            line = self.process.stdout.readline()
            if not line:
                raise RuntimeError("the engine stopped without sending %r" % word)
            lines.append(line.strip())
            if lines[-1].split(" ")[0] == word:
                return lines

    def choose_move(self, state, limits=None):
        limits = limits or SearchLimits()
        played = " ".join(move.getChessNotation() for move in state.moveLog)
        self.send("position fen " + self.startFen + (" moves " + played if played else ""))
        start = time.perf_counter()
        self.send("go movetime %d" % limits.time_ms if limits.time_ms is not None else "go depth %d" % limits.depth)
        lines = self.readUntil("bestmove")
        elapsed = (time.perf_counter() - start) * 1000
        chosen = lines[-1].split()[1]
        move = next((m for m in state.getValidMoves() if m.getChessNotation() == chosen), None)
        if move is None:
            raise RuntimeError("%s is not legal in %s" % (chosen, state.getFen()))
        score, depth, nodes = readInfo(lines)
        return SearchResult(move, score, depth, nodes, 0, elapsed)

    def close(self):
        try:
            self.send("quit")
            self.process.wait(timeout=5)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            self.process.kill()
            self.process.wait()
        self.process.stdin.close()
        self.process.stdout.close()


'''
Score, depth and nodes from the last info line that has a score
'''
def readInfo(lines):
    for line in reversed(lines):
        words = line.split()
        if words[:1] == ["info"] and "score" in words:
            kind, value = words[words.index("score") + 1:words.index("score") + 3]
            score = int(value) if kind == "cp" else (MATE_SCORE - abs(int(value))) * (1 if int(value) > 0 else -1)
            numbers = [int(words[words.index(key) + 1]) if key in words else 0 for key in ("depth", "nodes")]
            return score, *numbers
    return 0, 0, 0
