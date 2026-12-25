#What every v2.7 model shares: the view of the position it gets, the errors it is measured by and the saved report.
#Every model sees the position from the side to move, so one set of weights or trees works for both colours, and it
#predicts the expected result (0 to 1) for that side. The target is Stockfish's score turned into an expected result.
#Only quiet positions count, for training and for measuring: in the others a capture is due, the quiescence search plays
#it out before it trusts the evaluation, and Stockfish's score already includes it (docs/learning.md, v2.7).
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from vitaminchess.learning.dataset import DATA_DIR, REPO_ROOT
from vitaminchess.learning.features import ATTACK_BLACK, ATTACK_WHITE
from vitaminchess.learning.scored_dataset import SCORED_DIR, read_rows
from vitaminchess.learning.scored_positions import SCORE_LIMIT, SLOPE, load_scored

MODELS_DIR = DATA_DIR / "v2.7" #the trained models, not in git
REPORT = REPO_ROOT / "bench" / "learning" / "models.json"
CLEAR = 50 #centipawns: two positions of one search are only compared when Stockfish sees at least this difference


@dataclass
class Split:
    rows: np.ndarray #features of features.py for the side to move, minus the other side
    phases: np.ndarray
    target: np.ndarray #expected result for the side to move, from Stockfish's score
    scores: np.ndarray #Stockfish's centipawns for the side to move, within SCORE_LIMIT
    whiteToMove: np.ndarray
    results: np.ndarray #how the game ended for white, nan for positions from a search
    fromSearch: np.ndarray
    games: np.ndarray
    pairs: np.ndarray #row numbers (first, second) of two positions from the same search
    fens: list

    def __len__(self):
        return len(self.target)


'''
Rows of features.py are white minus black. This turns them into side to move minus the other side.
'''
def mover_rows(rows, whiteToMove):
    turned = np.where(whiteToMove[:, None], rows, -rows)
    black = ~whiteToMove
    turned[black, ATTACK_WHITE], turned[black, ATTACK_BLACK] = rows[black, ATTACK_BLACK], rows[black, ATTACK_WHITE]
    return turned


'''
Rows next to each other that come from the same search of the same game
'''
def search_pairs(games, plies, fromSearch):
    same = fromSearch[:-1] & fromSearch[1:] & (games[:-1] == games[1:]) & (plies[:-1] == plies[1:])
    first = np.flatnonzero(same)
    return np.stack([first, first + 1], axis=1)


def load_split(name, folder=SCORED_DIR, final=False, everything=False):
    data = load_scored(name, folder, final=final)
    table = [(row["ply"], row["fen"]) for row in read_rows(Path(folder) / (name + ".csv"))]
    if not everything:
        table = [row for row, quiet in zip(table, data.quiet) if quiet]
        data = data.where(data.quiet)
    sign = np.where(data.whiteToMove, 1, -1)
    scores = data.scores.astype(np.float32) * sign
    return Split(mover_rows(data.rows, data.whiteToMove), data.phases, 1 / (1 + np.exp(-SLOPE * scores)), scores,
                 data.whiteToMove, data.results, data.fromSearch, data.games,
                 search_pairs(data.games, np.array([int(ply) for ply, _ in table]), data.fromSearch),
                 [fen for _, fen in table])


'''
An expected result as centipawns, within the same limit as Stockfish's scores
'''
def to_centipawns(expected):
    expected = np.clip(np.asarray(expected, float), 1e-6, 1 - 1e-6)
    return np.clip(np.log(expected / (1 - expected)) / SLOPE, -SCORE_LIMIT, SCORE_LIMIT)


'''
How far a model's expected results are from Stockfish's. squared_error is the number that decides; the others explain it.
right_order: of two positions the engine met in the same search, how often the model prefers the one Stockfish prefers.
winner_picked: how often the side the model prefers won the real game, drawn games left out.
'''
def measure(expected, data):
    expected = np.asarray(expected, float)
    squared = (expected - data.target) ** 2
    safe = np.clip(expected, 1e-6, 1 - 1e-6)
    table = {"squared_error": squared.mean(),
             "squared_error_games": squared[~data.fromSearch].mean(),
             "squared_error_searches": squared[data.fromSearch].mean(),
             "cross_entropy": -(data.target * np.log(safe) + (1 - data.target) * np.log(1 - safe)).mean(),
             "centipawn_error": np.abs(to_centipawns(expected) - data.scores).mean()}
    sign = np.where(data.whiteToMove, 1, -1)
    first, second = data.pairs.T
    truth = data.scores * sign
    guess = (expected - 0.5) * sign
    clear = np.abs(truth[first] - truth[second]) >= CLEAR
    table["right_order"] = (np.sign(guess[first] - guess[second]) == np.sign(truth[first] - truth[second]))[clear].mean()
    decided = ~np.isnan(data.results) & (data.results != 0.5)
    table["winner_picked"] = (np.sign(guess) == np.sign(data.results - 0.5))[decided].mean()
    return {name: round(float(value), 5) for name, value in table.items()}


'''
Adds the settings and errors of one model to the report, and keeps the other models in it
'''
def save_report(name, entry, path=REPORT):
    path = Path(path)
    report = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    report[name] = entry
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
