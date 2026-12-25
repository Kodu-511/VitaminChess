#Pawn structure: doubled, isolated and passed pawns. Scores are (middlegame, endgame) pairs in centipawns.
from functools import lru_cache

from vitaminchess.eval.weights import HANDWRITTEN


'''
Score of white's pawns minus black's. Each argument is a tuple of (row, col) squares.
'''
def pawnStructure(whitePawns, blackPawns, weights=HANDWRITTEN):
    white = sidePawns(whitePawns, blackPawns, weights)
    #turning the board round makes black's pawns move up it, like white's
    black = sidePawns([(7 - row, col) for row, col in blackPawns], [(7 - row, col) for row, col in whitePawns],
                      weights)
    return white[0] - black[0], white[1] - black[1]


'''
The (row, col) squares of a set of squares, which is one number with bit row * 8 + col on for each of them
'''
def squaresOf(bits):
    return tuple((square // 8, square % 8) for square in range(64) if bits >> square & 1)


'''
The score of a pawn position, packed like the tables in evaluation.py: the middlegame part plus the endgame part << 24.
Most moves leave the pawns alone, so the results are remembered.
'''
@lru_cache(maxsize=50000)
def packedPawns(whitePawns, blackPawns, weights):
    middlegame, endgame = pawnStructure(squaresOf(whitePawns), squaresOf(blackPawns), weights)
    return middlegame + (endgame << 24)


'''
own pawns move towards row 0
'''
def sidePawns(own, enemy, weights):
    #index 0 and 9 stand for the files off the board, so every pawn has two neighbours
    count = [0] * 10
    for _, col in own:
        count[col + 1] += 1
    enemyFront = [8] * 10 #row of the enemy pawn furthest from its promotion square on each file, 8 when there is none
    for row, col in enemy:
        enemyFront[col + 1] = min(enemyFront[col + 1], row)

    middlegame = endgame = 0
    for onFile in count:
        if onFile > 1: #every pawn after the first on a file is doubled
            middlegame += weights.doubled[0] * (onFile - 1)
            endgame += weights.doubled[1] * (onFile - 1)
    for row, col in own:
        if count[col] == 0 and count[col + 2] == 0: #no own pawn on a neighbouring file
            middlegame += weights.isolated[0]
            endgame += weights.isolated[1]
        if min(enemyFront[col:col + 3]) >= row: #no enemy pawn ahead on this file or a neighbouring one
            middlegame += weights.passedMiddlegame[7 - row]
            endgame += weights.passedEndgame[7 - row]
    return middlegame, endgame
