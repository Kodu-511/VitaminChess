#Loads the numbers the evaluator and the heuristics use: weights.json was written by hand, and weights_tuned.json
#holds the evaluation weights learned from Lichess games. weights_fitted.json holds the ones fitted to Stockfish's scores
#(both in docs/learning.md)
import json
from pathlib import Path

WEIGHTS_FILE = Path(__file__).resolve().parent / "weights.json"
TUNED_FILE = WEIGHTS_FILE.with_name("weights_tuned.json")
FITTED_FILE = WEIGHTS_FILE.with_name("weights_fitted.json")


def load_weights(path=WEIGHTS_FILE):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


WEIGHTS = load_weights()


'''
The weights of the pawn, mobility and king safety terms, unpacked once so the evaluator can read them quickly
'''
class TermWeights:
    def __init__(self, weights):
        self.doubled = weights["pawns"]["doubled"]
        self.isolated = weights["pawns"]["isolated"]
        self.passedMiddlegame = weights["pawns"]["passed_middlegame"] #by how many ranks from home: index 1 is the 2nd rank
        self.passedEndgame = weights["pawns"]["passed_endgame"]
        self.typical = weights["mobility"]["typical"]
        self.mobilityMiddlegame = weights["mobility"]["middlegame"]
        self.mobilityEndgame = weights["mobility"]["endgame"]
        self.missingShield = weights["king_safety"]["missing_shield"]
        self.openFile = weights["king_safety"]["open_file"]
        self.attackers = weights["king_safety"]["attackers"]
        self.attackMax = weights["king_safety"]["attack_max"]
        self.tempo = weights.get("tempo", 0) #what it is worth to have the move
        self.material = weights["material"]


TUNED_WEIGHTS = load_weights(TUNED_FILE)
HANDWRITTEN = TermWeights(WEIGHTS)
FITTED_WEIGHTS = load_weights(FITTED_FILE)
TUNED = TermWeights(TUNED_WEIGHTS)
FITTED = TermWeights(FITTED_WEIGHTS)
