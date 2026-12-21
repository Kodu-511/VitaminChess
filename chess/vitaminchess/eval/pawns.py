#Pawn structure: doubled, isolated and passed pawns. Scores are (middlegame, endgame) pairs in centipawns.
from functools import lru_cache

from vitaminchess.eval.weights import WEIGHTS

DOUBLED = WEIGHTS["pawns"]["doubled"]
ISOLATED = WEIGHTS["pawns"]["isolated"]
PASSED_MIDDLEGAME = WEIGHTS["pawns"]["passed_middlegame"] #by how many ranks from home: index 1 is the 2nd rank
PASSED_ENDGAME = WEIGHTS["pawns"]["passed_endgame"]


'''
Score of white's pawns minus black's. Each argument is a tuple of (row, col) squares.
Most moves leave the pawns alone, so the results are remembered.
'''
@lru_cache(maxsize=50000)
def pawnStructure(whitePawns, blackPawns):
    white = sidePawns(whitePawns, blackPawns)
    #turning the board round makes black's pawns move up it, like white's
    black = sidePawns([(7 - row, col) for row, col in blackPawns], [(7 - row, col) for row, col in whitePawns])
    return white[0] - black[0], white[1] - black[1]


'''
own pawns move towards row 0
'''
def sidePawns(own, enemy):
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
            middlegame += DOUBLED[0] * (onFile - 1)
            endgame += DOUBLED[1] * (onFile - 1)
    for row, col in own:
        if count[col] == 0 and count[col + 2] == 0: #no own pawn on a neighbouring file
            middlegame += ISOLATED[0]
            endgame += ISOLATED[1]
        if min(enemyFront[col:col + 3]) >= row: #no enemy pawn ahead on this file or a neighbouring one
            middlegame += PASSED_MIDDLEGAME[7 - row]
            endgame += PASSED_ENDGAME[7 - row]
    return middlegame, endgame
