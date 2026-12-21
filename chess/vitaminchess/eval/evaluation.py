#Evaluation: the one shared baseline evaluator (material + piece-square tables)
#Scores are whole centipawns from WHITE's point of view (positive is good for white).
#The engines turn this into "good for the side to move", so every reported score uses that one perspective.

pieceScore = {"K": 0, "Q": 900, "R": 500, "B": 300, "N": 300, "p": 100} #centipawns
PST_WEIGHT = 10 #one table point is worth a tenth of a pawn

'''
PIECE SCORES FOR AI
'''
knightScores = [[1, 1, 1, 1, 1, 1, 1, 1],
                [1, 2, 2, 2, 2, 2, 2, 1],
                [1, 2, 3, 2, 2, 3, 2, 1],
                [1, 2, 3, 5, 5, 3, 2, 1],
                [1, 2, 3, 5, 5, 3, 2, 1],
                [1, 2, 3, 2, 2, 3, 2, 1],
                [1, 2, 2, 2, 2, 2, 2, 1],
                [1, 1, 1, 1, 1, 1, 1, 1]]

bishopScores = [[3, 3, 1, 1, 1, 1, 3, 3],
                [3, 5, 3, 2, 2, 3, 5, 3],
                [1, 2, 4, 3, 2, 4, 2, 1],
                [1, 2, 3, 4, 4, 3, 2, 1],
                [1, 2, 3, 4, 4, 3, 2, 1],
                [1, 2, 4, 2, 2, 4, 2, 1],
                [3, 5, 3, 2, 2, 3, 5, 3],
                [3, 3, 1, 1, 1, 1, 3, 3]]

rookScores =   [[4, 4, 4, 4, 4, 4, 4, 4],
                [2, 2, 2, 2, 2, 2, 2, 2],
                [1, 1, 1, 1, 1, 1, 1, 1],
                [1, 1, 1, 1, 1, 1, 1, 1],
                [1, 1, 1, 1, 1, 1, 1, 1],
                [1, 1, 1, 1, 1, 1, 1, 1],
                [2, 2, 2, 2, 2, 2, 2, 2],
                [4, 4, 4, 4, 4, 4, 4, 4]]

whitepawnScores=[[9, 9, 9, 9, 9, 9, 9, 9],
                [7, 7, 7, 7, 7, 7, 7, 7],
                [4, 4, 4, 4, 4, 4, 4, 4],
                [2, 2, 2, 2, 2, 2, 2, 2],
                [1, 1, 1, 1, 1, 1, 1, 1],
                [1, 1, 1, 1, 1, 1, 1, 1],
                [1, 1, 1, 1, 1, 1, 1, 1],
                [0, 0, 0, 0, 0, 0, 0, 0]]

blackpawnScores=[[0, 0, 0, 0, 0, 0, 0, 0],
                [1, 1, 1, 1, 1, 1, 1, 1],
                [1, 1, 1, 1, 1, 1, 1, 1],
                [1, 1, 1, 1, 1, 1, 1, 1],
                [2, 2, 2, 2, 2, 2, 2, 2],
                [4, 4, 4, 4, 4, 4, 4, 4],
                [7, 7, 7, 7, 7, 7, 7, 7],
                [9, 9, 9, 9, 9, 9, 9, 9]]


queenScores =  [[3, 3, 3, 3, 3, 3, 3, 3],
                [3, 3, 3, 3, 3, 3, 3, 3],
                [3, 3, 3, 3, 3, 3, 3, 3],
                [4, 4, 4, 4, 4, 4, 4, 4],
                [4, 4, 4, 4, 4, 4, 4, 4],
                [3, 3, 3, 3, 3, 3, 3, 3],
                [3, 3, 3, 3, 3, 3, 3, 3],
                [3, 3, 3, 3, 3, 3, 3, 3]]


piecePositionScores = {"N": knightScores, "wp": whitepawnScores, "bp": blackpawnScores,
                       "B": bishopScores, "R": rookScores, "Q": queenScores}


CHECKMATE = 100000 #bigger than any material score; being mated in n plies scores -(CHECKMATE - n)
STALEMATE = 0 #every draw scores 0


'''
Material plus piece-square bonus, in centipawns, from white's point of view.
Mate, stalemate and the draw rules are scored by the search, not here.
'''
def evaluate(board):
    score = 0
    for row in range(8):
        for col in range(8):
            square = board[row][col]
            if square == "--":
                continue
            kind = square[1]
            if kind == "K": #kings get no square bonus
                positional = 0
            elif kind == "p": #pawn tables differ by colour
                positional = piecePositionScores[square][row][col]
            else:
                positional = piecePositionScores[kind][row][col]
            value = pieceScore[kind] + positional * PST_WEIGHT
            score += value if square[0] == "w" else -value
    return score
