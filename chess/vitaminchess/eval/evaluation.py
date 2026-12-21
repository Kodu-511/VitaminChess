#Evaluation: scores a position from white's point of view (positive is good for white)

pieceScore = {"K": 0, "Q": 9, "R": 5, "B": 3, "N": 3, "p": 1}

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


CHECKMATE = 10000
STALEMATE = 0


def scoreBoard(gs):
    if gs.checkMate:
        if gs.whiteToMove:
            return -CHECKMATE #black wins
        else:
            return  CHECKMATE # white wins
    elif gs.staleMate:
        return  STALEMATE


    score = 0
    for row in range(len(gs.board)):
        for col in range(len(gs.board[row])):
            square = gs.board[row][col]
            if square != "--":
                #score it positionally based on piece type
                piecePositionScore = 0
                if square[1] != "K":
                    if square[1] == "p":#for pawns
                        piecePositionScore = piecePositionScores[square][row][col]
                    else: # for other pieces
                        piecePositionScore = piecePositionScores[square[1]][row][col]


                if square[0] == "w":
                    score += pieceScore[square[1]] + piecePositionScore * .1
                elif square[0] == "b":
                    score -= pieceScore[square[1]] + piecePositionScore * .1
    return score









'''
Score the board based on Material
'''
def scoreMaterial(board):
    score = 0
    for row in board:
        for square in row:
            if square[0] == "w":
                score += pieceScore[square[1]]
            elif square[0] == "b":
                score -= pieceScore[square[1]]
    return score
