#Search: picks the engine's move. Scores come from the evaluation module
import random
from vitaminchess.eval.evaluation import CHECKMATE, STALEMATE, scoreBoard, scoreMaterial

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
