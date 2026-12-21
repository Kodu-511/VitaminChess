#Loads weights.json, the one place for every number the evaluator and the heuristics use
import json
from pathlib import Path

WEIGHTS_FILE = Path(__file__).resolve().parent / "weights.json"


def load_weights(path=WEIGHTS_FILE):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


WEIGHTS = load_weights()
