#The evaluations of the fast engine. A score is one number for white, middlegame + (endgame << 20), in eighths of a centipawn.
#The board adds and subtracts table entries as pieces move, so looking at a position costs only the mixing of the two parts.
#- TableEvaluator: the tables and pawn structure of eval/evaluation.py
#- ShapeEvaluator: the same, plus a weight for every pair of pieces with a pawn or a king in it (learning/shapes.py)
#Pawns and kings are the shape of a position. The score of a shape and its table for the other pieces are remembered.
import array
import zlib
from pathlib import Path

from vitaminchess.engines.fastboard import CODES, SQUARES
from vitaminchess.eval.evaluation import FULL_PHASE, buildPieceValues, chosen_weights
from vitaminchess.eval.weights import FITTED, FITTED_WEIGHTS, HANDWRITTEN, TUNED, TUNED_WEIGHTS, WEIGHTS

SCALE = 8 #parts of a centipawn
SHIFT = 20
HALF, ALL = 1 << SHIFT - 1, (1 << SHIFT) - 1
MIXED = FULL_PHASE * SCALE #what a mixed score is divided by to get centipawns
SHAPES_FILE = Path(__file__).resolve().parents[1] / "eval" / "weights_shapes.bin"
OWN = 384 #6 kinds and 64 squares, as in learning/shapes.py


'''
The middlegame and endgame parts of a score
'''
def score_parts(score):
    middlegame = (score + HALF & ALL) - HALF
    return middlegame, score - middlegame >> SHIFT


'''
Centipawns for `side`, without the bonus for having the move. fast.py has a copy of this where it is needed most.
'''
def mix(score, phase, side):
    middlegame, endgame = score_parts(score)
    phase = min(phase, FULL_PHASE)
    total = middlegame * phase + endgame * (FULL_PHASE - phase)
    return (-total if side else total) // MIXED


FILE = [sum(1 << row * 8 + col for row in range(8)) for col in range(8)]
NEIGHBOURS = [(FILE[col - 1] if col else 0) | (FILE[col + 1] if col < 7 else 0) for _ in range(8) for col in range(8)]
#where an enemy pawn stops a pawn of that side from being passed: ahead of it, on its file or next to it
AHEAD = {side: [(NEIGHBOURS[square] | FILE[square & 7]) & sum(0xFF << row * 8 for row in range(8)
                                                              if (row > square >> 3 if side else row < square >> 3))
                for square in range(64)] for side in (0, 8)}


'''
The files that hold a pawn, as a number of 8 bits
'''
def files_of(pawns):
    pawns |= pawns >> 32
    pawns |= pawns >> 16
    return (pawns | pawns >> 8) & 0xFF


def pack(parts):
    return parts[0] * SCALE + (parts[1] * SCALE << SHIFT)


class TableEvaluator:
    shaping = frozenset({1}) #kinds of pieces whose moves change the shape
    MOST_SHAPES = 50000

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
                    self.table[piece << 6 | square] = middlegame * SCALE + (endgame * SCALE << SHIFT)
        #the most that capturing each kind gains, in centipawns
        self.worth = [0] + [max(max(score_parts(self.table[kind << 6 | square])) for square in range(64)) // SCALE
                            for kind in range(1, 6)]
        self.shapes = {}
        self.pawnScores = {}
        self.doubled, self.isolated = (pack(pair) for pair in (terms.doubled, terms.isolated))
        self.passed = [pack(pair) for pair in zip(terms.passedMiddlegame, terms.passedEndgame)] #by ranks from home

    '''
    (score of the shape, table for the pieces). old is the shape before the last move, which can save work.
    '''
    def shape(self, sets, kings, pieces, old=None):
        pawns = sets[1], sets[9]
        found = self.shapes.get(pawns)
        if found is None:
            if len(self.shapes) >= self.MOST_SHAPES:
                self.shapes.clear()
            found = self.shapes[pawns] = self.pawn_score(pawns), self.table
        return found

    '''
    Doubled, isolated and passed pawns, the same as eval/pawns.py
    '''
    def pawn_score(self, pawns):
        if self.terms is None:
            return 0
        score = self.pawnScores.get(pawns)
        if score is not None:
            return score
        if len(self.pawnScores) >= self.MOST_SHAPES:
            self.pawnScores.clear()
        white, black = pawns
        score = (white.bit_count() - files_of(white).bit_count()
                 - black.bit_count() + files_of(black).bit_count()) * self.doubled
        isolated, passed, ahead = self.isolated, self.passed, AHEAD[0]
        for square in SQUARES[white]:
            if not white & NEIGHBOURS[square]:
                score += isolated
            if not black & ahead[square]:
                score += passed[7 - (square >> 3)]
        ahead = AHEAD[8]
        for square in SQUARES[black]:
            if not black & NEIGHBOURS[square]:
                score -= isolated
            if not white & ahead[square]:
                score -= passed[square >> 3]
        self.pawnScores[pawns] = score
        return score

    def total(self, sets, pieces, shape):
        table = shape[1]
        return sum([table[pieces[square] << 6 | square] for square in SQUARES[sets[0] | sets[8]]])


TABLE_PIECES = tuple(side | kind for side in (0, 8) for kind in range(1, 7))


'''
The pair weights as written by learning/shapes.py: two lists, for the middlegame and the endgame
'''
def read_pairs(path=SHAPES_FILE):
    numbers = array.array("h")
    numbers.frombytes(zlib.decompress(Path(path).read_bytes()))
    half = len(numbers) // 2
    return numbers[:half], numbers[half:]


'''
The table of one shape: what a piece is worth on a square with these pawns and kings. Entries are worked out when they are
first asked for, because most of them never are.
'''
class ShapeTable(dict):
    __slots__ = ("base", "pairs", "members")

    def __init__(self, base, pairs, members):
        self.base, self.pairs, self.members = base, pairs, members

    def __missing__(self, place):
        value = self.base[place]
        row = self.pairs[place]
        for member in self.members:
            value += row[member]
        self[place] = value
        return value


MEMBERS = {1: 0, 6: 64, 9: 128, 14: 192} #pawns and kings by member number: this plus the square
MEMBER = {piece << 6 | square: first + square for piece, first in MEMBERS.items() for square in range(64)}


class ShapeEvaluator(TableEvaluator):
    shaping = frozenset({1, 6})
    MOST_SHAPES = 12000

    def __init__(self, values, terms, path=SHAPES_FILE):
        super().__init__(values, terms)
        self.pairs = self.build_pairs(*read_pairs(path)) #by piece << 6 | square, then by member number
        #the same by member number first
        self.byMember = [[row[member] if row else 0 for row in self.pairs] for member in range(256)]

    '''
    What every piece on every square is worth together with every pawn and king on every square, for white
    '''
    def build_pairs(self, middlegame, endgame):
        packed = [m + (e << SHIFT) for m, e in zip(middlegame, endgame)]
        pairs = [None] * 1024
        for piece in TABLE_PIECES:
            for square in range(64):
                a = ((piece & 7) - 1) * 64 + (square ^ 56 if piece & 8 else square) #seen by its own side
                row = []
                for member in MEMBERS:
                    turn, first = 56 if member & 8 else 0, ((member & 7) - 1) * 64
                    for b in [first + (other ^ turn) for other in range(64)]:
                        value = packed[(a * OWN + b if a < b else b * OWN + a) + (OWN * OWN if (piece ^ member) & 8 else 0)]
                        if (piece ^ member) & 8: #one of each side: the one with the lower place owns the weight
                            sign = 0 if a == b else 1 if (a < b) == (piece < 8) else -1
                        else:
                            sign = 1 if piece < 8 else -1
                        row.append(value * sign)
                pairs[piece << 6 | square] = row
        return pairs

    '''
    A shape is (score, table, score without the pawn structure, white pawns, black pawns, white king, black king). Most new
    shapes differ from the one before in one or two pawns or a king, so only the pairs of those are added up, and the entries
    for the pieces on the board follow from the old table.
    '''
    def shape(self, sets, kings, pieces, old=None):
        white, black, whiteKing, blackKing = sets[1], sets[9], kings[0], kings[8]
        key = white, black, whiteKing << 6 | blackKing
        found = self.shapes.get(key)
        if found is not None:
            return found
        if len(self.shapes) >= self.MOST_SHAPES:
            self.shapes.clear()
        table, pairs = self.table, self.pairs
        if old is None:
            score, members, gone = 0, [], ()
            came = [64 | square for square in SQUARES[white]] + [576 | square for square in SQUARES[black]]
            came += [384 | whiteKing, 896 | blackKing]
        else:
            _, oldTable, score, oldWhite, oldBlack, oldWhiteKing, oldBlackKing = old
            members = oldTable.members[:]
            gone, came = [], []
            if white != oldWhite:
                gone += [64 | square for square in SQUARES[oldWhite & ~white]]
                came += [64 | square for square in SQUARES[white & ~oldWhite]]
            if black != oldBlack:
                gone += [576 | square for square in SQUARES[oldBlack & ~black]]
                came += [576 | square for square in SQUARES[black & ~oldBlack]]
            if whiteKing != oldWhiteKing:
                gone.append(384 | oldWhiteKing)
                came.append(384 | whiteKing)
            if blackKing != oldBlackKing:
                gone.append(896 | oldBlackKing)
                came.append(896 | blackKing)
        for place in gone:
            members.remove(MEMBER[place])
            row = pairs[place]
            score -= table[place]
            for member in members:
                score -= row[member]
        for place in came:
            score += table[place]
            row = pairs[place]
            for member in members:
                score += row[member]
            members.append(MEMBER[place])
        newTable = ShapeTable(table, pairs, members)
        if old is not None:
            byMember = self.byMember
            less, more = [byMember[MEMBER[place]] for place in gone], [byMember[MEMBER[place]] for place in came]
            for square in SQUARES[(sets[0] | sets[8]) ^ (white | black | sets[6] | sets[14])]:
                place = pieces[square] << 6 | square
                value = oldTable[place]
                for column in less:
                    value -= column[place]
                for column in more:
                    value += column[place]
                newTable[place] = value
        found = self.shapes[key] = (score + self.pawn_score((white, black)), newTable, score, white, black, whiteKing,
                                    blackKing)
        return found

    #pawns and kings are already in the score of the shape
    def total(self, sets, pieces, shape):
        table = shape[1]
        score = 0
        for square in SQUARES[(sets[0] | sets[8]) ^ (sets[1] | sets[9] | sets[6] | sets[14])]:
            score += table[pieces[square] << 6 | square]
        return score


evaluators = {} #built the first time they are asked for


def evaluator_for(heuristics):
    key = "shapes" if "shapes" in heuristics else (chosen_weights(heuristics), "pawns" in heuristics)
    if key not in evaluators:
        if key == "shapes":
            evaluators[key] = ShapeEvaluator(FITTED_WEIGHTS, FITTED)
        else:
            values = {HANDWRITTEN: WEIGHTS, TUNED: TUNED_WEIGHTS, FITTED: FITTED_WEIGHTS}[key[0]]
            evaluators[key] = TableEvaluator(values, *key)
    return evaluators[key]
