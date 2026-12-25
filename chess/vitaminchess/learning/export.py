#Writes a trained logistic model as a weights file that the engine can read
#Run: python chess/vitaminchess/learning/export.py "data/v2.7/logistic, fast terms.npz" chess/vitaminchess/eval/weights_fitted.json
import argparse
import sys
from pathlib import Path

if __package__ in (None, ""): #run as a script: make the vitaminchess package importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import numpy as np

from vitaminchess.learning.features import SIZE, to_weights
from vitaminchess.learning.tune import dump_weights


'''
The weights file of a vector from linear.py: the weights of features.py, then what it is worth to have the move
'''
def engine_weights(vector):
    return {**to_weights(vector[:SIZE]), "tempo": round(float(vector[SIZE]))}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Turn a trained model into a weights file.")
    parser.add_argument("model", help="npz file from linear.py")
    parser.add_argument("out", help="json file to write")
    args = parser.parse_args(argv)
    with np.load(args.model) as saved:
        text = dump_weights(engine_weights(saved["vector"]))
    Path(args.out).write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
