#Older versions of this engine as opponents: "version:v2.3.3" plays the code of that git tag, branch or commit.
#The code is copied out of the git history into data/versions, and each player runs it in its own process,
#so two versions of the package never mix.
import io
import json
import subprocess
import sys
import tarfile
from pathlib import Path

from vitaminchess.arena.full_speed import keep_full_speed
from vitaminchess.engines.search import Engine, SearchLimits, SearchResult
from vitaminchess.heuristics import DEFAULT_HEURISTICS

VERSION = "version:" #player names look like version:v2.3.3
REPO_ROOT = Path(__file__).resolve().parents[3]
VERSIONS_DIR = REPO_ROOT / "data" / "versions"
WORKER = Path(__file__).with_name("version_worker.py")


'''
The folder with the code of a revision, copied out of git the first time it is needed
'''
def checkout(revision):
    found = subprocess.run(["git", "rev-parse", "--verify", "--quiet", "--end-of-options", revision + "^{commit}"],
                           cwd=REPO_ROOT, capture_output=True, text=True)
    if found.returncode != 0:
        raise ValueError("git does not know the version %r" % revision)
    commit = found.stdout.strip()
    folder = VERSIONS_DIR / commit[:12]
    if not (folder / "done").exists(): #the marker is written last, so half a copy is never used
        archive = subprocess.run(["git", "archive", commit, "chess/vitaminchess"], cwd=REPO_ROOT, capture_output=True,
                                 check=True).stdout
        with tarfile.open(fileobj=io.BytesIO(archive)) as files:
            files.extractall(folder, filter="data")
        (folder / "done").write_text(revision + "\n", encoding="utf-8")
    return folder


'''
One process running an older version, for one game that starts from startFen
'''
class VersionPlayer(Engine):

    def __init__(self, revision, startFen):
        self.name = VERSION + revision
        self.startFen = startFen
        self.folder = checkout(revision)
        self.process = subprocess.Popen([sys.executable, str(WORKER), str(self.folder / "chess")],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        keep_full_speed(self.process)
        self.search_file = self.read()["search_file"]

    def read(self):
        line = self.process.stdout.readline()
        if not line:
            raise RuntimeError("%s stopped without an answer" % self.name)
        return json.loads(line)

    def choose_move(self, state, limits=None):
        limits = limits or SearchLimits()
        request = {"fen": self.startFen, "moves": [move.getChessNotation() for move in state.moveLog],
                   "depth": limits.depth, "time_ms": limits.time_ms, "seed": limits.seed}
        if limits.heuristics != DEFAULT_HEURISTICS: #otherwise it uses the defaults it had back then
            request["heuristics"] = sorted(limits.heuristics)
        self.process.stdin.write(json.dumps(request) + "\n")
        self.process.stdin.flush()
        answer = self.read()
        move = next((m for m in state.getValidMoves() if m.getChessNotation() == answer["move"]), None)
        if move is None:
            raise RuntimeError("%s played %s, which is not legal in %s" % (self.name, answer["move"], state.getFen()))
        return SearchResult(move, answer["score"], answer["depth"], answer["nodes"], answer["cutoffs"],
                            answer["time_ms"], answer["qnodes"])

    def close(self):
        self.process.stdin.close() #the worker stops when its input ends
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self.process.stdout.close()
