#Loads the splits of scored_dataset.py as arrays, one row for each position, for every kind of model:
#- linear and logistic regression use `rows` with design() from features.py
#- piece pairs come from `rows[:, SQUARES]`, one number for each kind of piece and square
#- trees and forests can use `rows`, `phases` and `whiteToMove` as they are
#The target is `scores` (centipawns for white) or `expected` (0 to 1), and `results` for positions from games.
import multiprocessing
from dataclasses import dataclass, fields
from pathlib import Path

import numpy as np

from vitaminchess.core.ChessEngine import GameState
from vitaminchess.learning.features import FEATURES, extract
from vitaminchess.learning.scored_dataset import SCORED_DIR, read_rows

SCORE_LIMIT = 1500 #bigger scores and forced mates count as this much: the game is won either way
SLOPE = 0.0048 #from centipawns to the expected result, fitted to real games in v2.3 (docs/learning.md)


@dataclass
class ScoredPositions:
    rows: np.ndarray #features, white minus black (features.py)
    phases: np.ndarray #0 to 24
    whiteToMove: np.ndarray
    scores: np.ndarray #Stockfish's centipawns for white, within SCORE_LIMIT
    results: np.ndarray #1, 0.5 or 0 for white, nan for positions from a search
    quiet: np.ndarray
    fromSearch: np.ndarray
    games: np.ndarray #a number for each game, to keep the positions of one game together

    def __len__(self):
        return len(self.scores)

    @property
    def expected(self):
        return expected_result(self.scores)

    '''
    The positions where mask is true, for example data.where(data.quiet)
    '''
    def where(self, mask):
        return ScoredPositions(*(getattr(self, field.name)[mask] for field in fields(self)))


def expected_result(scores, slope=SLOPE):
    return 1 / (1 + np.exp(-slope * np.asarray(scores, np.float32)))


def limited_score(score, mate):
    if mate != "":
        return SCORE_LIMIT if int(mate) > 0 else -SCORE_LIMIT
    return max(-SCORE_LIMIT, min(SCORE_LIMIT, int(score)))


def extract_fen(fen):
    return extract(GameState(fen).board)


'''
Reads a split. The arrays are kept next to the CSV file, because working out the features takes a few minutes.
The test split is only for the final comparison, so it has to be asked for with final=True.
'''
def load_scored(split, folder=SCORED_DIR, jobs=8, final=False):
    if split == "test" and not final:
        raise ValueError("the test split is only for the final comparison")
    source = Path(folder) / (split + ".csv")
    cache = source.with_suffix(".npz")
    if cache.exists() and cache.stat().st_mtime > source.stat().st_mtime:
        with np.load(cache) as saved:
            return ScoredPositions(**saved)
    table = list(read_rows(source))
    rows = np.empty((len(table), FEATURES), np.int8)
    phases = np.empty(len(table), np.int8)
    with multiprocessing.Pool(jobs) as pool:
        for i, (row, phase) in enumerate(pool.imap(extract_fen, (row["fen"] for row in table), chunksize=500)):
            rows[i], phases[i] = row, phase
    data = ScoredPositions(
        rows, phases,
        np.array([row["fen"].split()[1] == "w" for row in table]),
        np.array([limited_score(row["score"], row["mate"]) for row in table], np.int16),
        np.array([float(row["result"] or "nan") for row in table], np.float32),
        np.array([row["quiet"] == "1" for row in table]),
        np.array([row["source"] == "search" for row in table]),
        np.unique([row["game"] for row in table], return_inverse=True)[1].astype(np.int32))
    np.savez_compressed(cache, **{field.name: getattr(data, field.name) for field in fields(data)})
    return data
