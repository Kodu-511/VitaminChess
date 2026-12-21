#Evaluation: the one shared evaluator (material + piece-square tables). Every number comes from weights.json.
#Scores are whole centipawns from WHITE's point of view (positive is good for white).
#The engines turn this into "good for the side to move", so every reported score uses that one perspective.
from vitaminchess.eval.weights import WEIGHTS

CHECKMATE = 100000 #bigger than any material score; being mated in n plies scores -(CHECKMATE - n)
STALEMATE = 0 #every draw scores 0


'''
Value of each piece on each square: material plus the square bonus, negative for black. Pieces without a table get
no bonus. Row 0 is the 8th rank. flipped names the pieces whose table is turned round for black.
'''
def buildPieceValues(material, tables, flipped):
    values = {}
    noBonus = [[0] * 8 for _ in range(8)]
    for kind, worth in material.items():
        table = tables.get(kind, noBonus)
        blackTable = table[::-1] if kind in flipped else table
        values["w" + kind] = [[worth + bonus for bonus in row] for row in table]
        values["b" + kind] = [[-(worth + bonus) for bonus in row] for row in blackTable]
    return values


BASELINE = buildPieceValues(WEIGHTS["material"], WEIGHTS["piece_square"], "p")
MIDDLEGAME = buildPieceValues(WEIGHTS["material"], WEIGHTS["tapered"]["middlegame"], "pNBRQK")
ENDGAME = buildPieceValues(WEIGHTS["material"], WEIGHTS["tapered"]["endgame"], "pNBRQK")
PHASE = {colour + kind: value for kind, value in WEIGHTS["tapered"]["phase"].items() for colour in "wb"}
FULL_PHASE = 24 #phase of the starting position: every knight, bishop, rook and queen on the board


'''
Mixes the two scores by how many pieces are left. Rounds towards zero, so both colours are treated the same.
'''
def taper(middlegame, endgame, phase):
    phase = min(phase, FULL_PHASE) #promotions can push it over
    return int((middlegame * phase + endgame * (FULL_PHASE - phase)) / FULL_PHASE)


'''
Score in centipawns from white's point of view: material plus piece-square bonus, plus the heuristics that are on.
Mate, stalemate and the draw rules are scored by the search, not here.
'''
def evaluate(board, heuristics=frozenset()):
    if "tapered" not in heuristics:
        return baselineScore(board)
    middlegame = endgame = phase = 0
    for row in range(8):
        for col in range(8):
            square = board[row][col]
            if square != "--":
                middlegame += MIDDLEGAME[square][row][col]
                endgame += ENDGAME[square][row][col]
                phase += PHASE[square]
    return taper(middlegame, endgame, phase)


def baselineScore(board):
    score = 0
    for row in range(8):
        for col in range(8):
            square = board[row][col]
            if square != "--":
                score += BASELINE[square][row][col]
    return score
