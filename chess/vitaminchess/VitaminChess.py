import random
from vitaminchess import ChessEngine
gs = ChessEngine.GameState()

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
DEPTH = 3



'''
returns a random move
'''
def  findRandomMove(validMoves):
    return validMoves[random.randint(0, len(validMoves)-1)]

'''
Finds the best move in terms of Material
'''
"""def findBestMove(gs, validMoves):
    turnMultiplier= 1 if gs.whiteToMove else -1
    opponentMinmaxScore = CHECKMATE
    bestPlayerMove = None
    random.shuffle(validMoves)
    for playerMove in validMoves:
        gs.makeMove(playerMove)
        opponentMoves = gs.getValidMoves()
        if gs.staleMate:
            opponentMaxScore = STALEMATE
        elif gs.checkMate:
            opponentMaxScore = -CHECKMATE
        else:
            opponentMaxScore = -CHECKMATE
            for opponentMoves in opponentMoves:
                gs.makeMove(opponentMoves)
                gs.getValidMoves()
                if gs.checkMate:
                    score = CHECKMATE
                elif gs.staleMate:
                    score = STALEMATE
                else:
                    score = -turnMultiplier * scoreMaterial(gs.board)
                if score > opponentMaxScore:
                    opponentMaxScore = score
                gs.undoMove()
        if opponentMinmaxScore > opponentMaxScore:
            opponentMinmaxScore = opponentMaxScore
            bestPlayerMove = playerMove
        gs.undoMove()
    return bestPlayerMove
"""
"""
Helper method to make first recursive call
"""
def findBestMove(gs, validMoves):
    global  nextMove
    nextMove = None
    random.shuffle(validMoves)
    #findMoveMinmax(gs,validMoves, DEPTH, gs.whiteToMove)
    findMoveNegaMaxAlphaBeta(gs, validMoves, DEPTH,-CHECKMATE, CHECKMATE, 1 if gs.whiteToMove else -1)
    if nextMove is None and len(validMoves) > 0: #never leave the caller without a move
        nextMove = validMoves[0]
    return nextMove

def findMoveMinmax(gs, validMoves, depth, whiteToMove):
    global  nextMove
    if len(validMoves) == 0: #no legal moves: checkmate or stalemate
        if gs.InCheck(): #mates found sooner score higher
            ply = DEPTH - depth
            return -(CHECKMATE - ply) if whiteToMove else CHECKMATE - ply
        return STALEMATE
    if gs.draw and depth != DEPTH: #repetition, fifty-move rule or insufficient material
        return STALEMATE
    if depth == 0:
        return  scoreMaterial(gs.board)

    if whiteToMove:
        maxScore = -CHECKMATE - 1 #below any real score, so a move is always picked
        for move in validMoves:
            gs.makeMove(move)
            nextMoves = gs.getValidMoves()
            score = findMoveMinmax(gs, nextMoves, depth - 1, False)
            if score > maxScore:
                maxScore = score
                if depth == DEPTH:
                    nextMove = move
            gs.undoMove()
        return maxScore

    else:
        minScore = CHECKMATE + 1
        for move in validMoves:
            gs.makeMove(move)
            nextMoves = gs.getValidMoves()
            score = findMoveMinmax(gs, nextMoves, depth - 1, True)
            if score < minScore:
                minScore = score
                if depth == DEPTH:
                    nextMove = move
            gs.undoMove()
        return minScore


    # POSITIVE SCORE IS GOOD FOR WHITE, NEGATIVE IS GOOD FOR BLACK

def findMoveNegaMax(gs, validMoves, depth, turnMultiplier):
    global nextMove
    if len(validMoves) == 0: #no legal moves: checkmate or stalemate
        return -(CHECKMATE - (DEPTH - depth)) if gs.InCheck() else STALEMATE #mates found sooner score higher
    if gs.draw and depth != DEPTH: #repetition, fifty-move rule or insufficient material
        return STALEMATE
    if depth == 0:
        return  turnMultiplier * scoreBoard(gs)

    maxScore = -CHECKMATE - 1 #below any real score, so a move is always picked
    for move in validMoves:
        gs.makeMove(move)
        nextMoves = gs.getValidMoves()
        score = -findMoveNegaMax(gs, nextMoves, depth-1, -turnMultiplier)
        if score > maxScore:
            maxScore = score
            if depth == DEPTH:
                nextMove = move
        gs.undoMove()
    return maxScore

def findMoveNegaMaxAlphaBeta(gs, validMoves, depth,alpha ,beta, turnMultiplier):
    global nextMove
    if len(validMoves) == 0: #no legal moves: checkmate or stalemate
        return -(CHECKMATE - (DEPTH - depth)) if gs.InCheck() else STALEMATE #mates found sooner score higher
    if gs.draw and depth != DEPTH: #repetition, fifty-move rule or insufficient material
        return STALEMATE
    if depth == 0:
        return  turnMultiplier * scoreBoard(gs)


    #move ordering - implement later(to make algo more efficient)
    maxScore = -CHECKMATE - 1 #below any real score, so a move is always picked
    for move in validMoves:
        gs.makeMove(move)
        nextMoves = gs.getValidMoves()
        score = -findMoveNegaMaxAlphaBeta(gs, nextMoves, depth-1,-beta , -alpha, -turnMultiplier)
        if score > maxScore:
            maxScore = score
            if depth == DEPTH:
                nextMove = move
        gs.undoMove()
        if maxScore > alpha:
            alpha = maxScore
        if alpha >= beta:
            break

    return maxScore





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

