"""A stand-in for Stockfish that gives the side to move 31 centipawns in every position."""
import sys

for line in sys.stdin:
    if line.startswith("uci\n"):
        print("id name Fake 1\nuciok", flush=True)
    elif line.startswith("go"):
        print("info depth 5 score cp 31 nodes 77 pv e2e4\nbestmove e2e4", flush=True)
