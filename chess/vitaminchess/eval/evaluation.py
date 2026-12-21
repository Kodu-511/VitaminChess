#Evaluation: the one shared evaluator (material + piece-square tables). Every number comes from weights.json.
#Scores are whole centipawns from WHITE's point of view (positive is good for white).
#The engines turn this into "good for the side to move", so every reported score uses that one perspective.
from vitaminchess.eval.weights import WEIGHTS

CHECKMATE = 100000 #bigger than any material score; being mated in n plies scores -(CHECKMATE - n)
STALEMATE = 0 #every draw scores 0


'''
Value of each piece on each square: material plus the square bonus. The king has no table, so it scores 0.
Row 0 is the 8th rank. Pawn tables are flipped for black.
'''
def buildPieceValues(weights):
    values = {}
    noBonus = [[0] * 8 for _ in range(8)]
    for kind, material in weights["material"].items():
        table = weights["piece_square"].get(kind, noBonus)
        blackTable = table[::-1] if kind == "p" else table
        values["w" + kind] = [[material + bonus for bonus in row] for row in table]
        values["b" + kind] = [[-(material + bonus) for bonus in row] for row in blackTable]
    return values


PIECE_VALUES = buildPieceValues(WEIGHTS)


'''
Material plus piece-square bonus, in centipawns, from white's point of view.
Mate, stalemate and the draw rules are scored by the search, not here.
'''
def evaluate(board):
    score = 0
    for row in range(8):
        for col in range(8):
            square = board[row][col]
            if square != "--":
                score += PIECE_VALUES[square][row][col]
    return score
