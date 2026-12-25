#Runs inside the process of an older version (see versions.py). Reads one search per line and answers with one line.
#Run: python version_worker.py <folder that holds that version's vitaminchess package>
import json
import sys

sys.path[0] = sys.argv[1] #only that version's package can be found, not the one this file belongs to
from vitaminchess.core.ChessEngine import GameState
from vitaminchess.engines import search

print(json.dumps({"search_file": search.__file__}), flush=True)
#its strongest engine, the one its app plays with: fast since v2.8, alphabeta before that
engine = "fast" if "fast" in search.ENGINES else "alphabeta"
state, startFen, played = None, None, []
for line in sys.stdin:
    request = json.loads(line)
    #the same GameState for the whole game: the fast engine remembers what it searched before as long as it exists
    if state is None or request["fen"] != startFen or request["moves"][:len(played)] != played:
        startFen, played, state = request["fen"], [], GameState(request["fen"])
    for notation in request["moves"][len(played):]:
        state.makeMove(next(move for move in state.getValidMoves() if move.getChessNotation() == notation))
    played = request["moves"]
    options = {name: request[name] for name in ("depth", "time_ms", "seed")}
    if "heuristics" in request:
        options["heuristics"] = frozenset(request["heuristics"])
    result = search.choose_move(state, search.SearchLimits(**options), engine)
    print(json.dumps({"move": result.move.getChessNotation(), "score": result.score, "depth": result.depth,
                      "nodes": result.nodes, "cutoffs": result.cutoffs, "time_ms": result.time_ms,
                      "qnodes": getattr(result, "qnodes", 0)}), flush=True)
