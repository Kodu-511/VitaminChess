#The evaluation of the fast engine: the tables and pawn structure of eval/evaluation.py, kept as a running sum.
#A score is one number for white, middlegame + (endgame << 16). The board adds and subtracts table entries as pieces move,
#so looking at a position costs only the mixing of the two parts.
from vitaminchess.engines.fastboard import CODES
from vitaminchess.eval.evaluation import FULL_PHASE, buildPieceValues, chosen_weights
from vitaminchess.eval.pawns import packedPawns
from vitaminchess.eval.weights import FITTED_WEIGHTS, HANDWRITTEN, TUNED, TUNED_WEIGHTS, WEIGHTS


class TableEvaluator:
    shaping = frozenset({1}) #kinds of pieces whose moves change the shape: only pawns
    MOST_SHAPES = 100000

    '''
    values has "material" and "tapered" like weights.json, and terms are the same weights from weights.py
    '''
    def __init__(self, values, terms, pawns=True):
        self.terms = terms if pawns else None
        self.tempo = terms.tempo
        tables = [buildPieceValues(values["material"], values["tapered"][stage], "pNBRQK")
                  for stage in ("middlegame", "endgame")]
        self.table = [0] * 1024 #by piece << 6 | square
        for name, piece in CODES.items():
            if piece:
                for square in range(64):
                    middlegame, endgame = (table[name][square >> 3][square & 7] for table in tables)
                    self.table[piece << 6 | square] = middlegame + (endgame << 16)
        #the most that capturing each kind can gain
        self.worth = [0] + [max(max(entry_parts(self.table[kind << 6 | square])) for square in range(64))
                            for kind in range(1, 6)]
        self.shapes = {}

    '''
    (score of the pawn structure, table for the pieces). The pawns rarely change, so shapes are remembered.
    '''
    def shape(self, sets, kings):
        pawns = sets[1], sets[9]
        found = self.shapes.get(pawns)
        if found is None:
            if len(self.shapes) >= self.MOST_SHAPES:
                self.shapes.clear()
            score = 0
            if self.terms is not None:
                packed = packedPawns(*pawns, self.terms) #24 bits apart
                middlegame = (packed + 0x800000 & 0xFFFFFF) - 0x800000
                score = middlegame + (packed - middlegame >> 24 << 16)
            found = self.shapes[pawns] = score, self.table
        return found

    def total(self, pieces, shape):
        table = shape[1]
        return sum(table[piece << 6 | square] for square, piece in enumerate(pieces) if piece)


'''
The middlegame and endgame parts of a score
'''
def entry_parts(score):
    middlegame = (score + 0x8000 & 0xFFFF) - 0x8000
    return middlegame, score - middlegame >> 16


'''
Centipawns for `side`, without the bonus for having the move
'''
def mix(score, phase, side):
    middlegame, endgame = entry_parts(score)
    phase = min(phase, FULL_PHASE)
    total = middlegame * phase + endgame * (FULL_PHASE - phase)
    return (-total if side else total) // FULL_PHASE


evaluators = {} #built the first time they are asked for


def evaluator_for(heuristics):
    terms, pawns = chosen_weights(heuristics), "pawns" in heuristics
    if (terms, pawns) not in evaluators:
        values = {HANDWRITTEN: WEIGHTS, TUNED: TUNED_WEIGHTS}.get(terms, FITTED_WEIGHTS)
        evaluators[terms, pawns] = TableEvaluator(values, terms, pawns)
    return evaluators[terms, pawns]
