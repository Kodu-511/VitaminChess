#Mobility and king safety. Both look at the squares each piece attacks, so they share one scan of the board.
from vitaminchess.eval.weights import HANDWRITTEN

STRAIGHT = ((1, 0), (-1, 0), (0, 1), (0, -1))
DIAGONAL = ((1, 1), (1, -1), (-1, 1), (-1, -1))
KNIGHT = ((-2, 1), (2, 1), (-2, -1), (2, -1), (1, -2), (1, 2), (-1, 2), (-1, -2))


'''
For every square and piece: the lines of squares it could move along on an empty board
'''
def buildLines():
    lines = {}
    for kind, directions, reach in (("N", KNIGHT, 1), ("B", DIAGONAL, 7), ("R", STRAIGHT, 7),
                                    ("Q", STRAIGHT + DIAGONAL, 7)):
        for row in range(8):
            for col in range(8):
                rays = []
                for dr, dc in directions:
                    ray = [(row + dr * i, col + dc * i) for i in range(1, reach + 1)
                           if 0 <= row + dr * i <= 7 and 0 <= col + dc * i <= 7]
                    if ray:
                        rays.append(ray)
                lines[kind, row, col] = rays
    return lines


LINES = buildLines()


'''
(middlegame, endgame) score for white minus black.
pieces holds (square, row, col) for every knight, bishop, rook and queen; kings maps "w" and "b" to their squares.
Mobility counts the squares a piece can move to, compared with a typical number for that piece. Pins are ignored.
'''
def pieceActivity(board, pieces, kings, whitePawns, blackPawns, mobility, kingSafety, weights=HANDWRITTEN):
    middlegame = endgame = 0
    attackers = {"w": 0, "b": 0} #how many pieces of this colour reach the squares around the enemy king
    attackWeight = {"w": 0, "b": 0}
    for square, row, col in pieces:
        colour, kind = square
        kingRow, kingCol = kings["b" if colour == "w" else "w"]
        reach = 0
        nearKing = False
        for ray in LINES[kind, row, col]:
            for endRow, endCol in ray:
                target = board[endRow][endCol]
                if target[0] != colour:
                    reach += 1
                    if -1 <= endRow - kingRow <= 1 and -1 <= endCol - kingCol <= 1:
                        nearKing = True
                if target != "--":
                    break
        if mobility:
            sign = 1 if colour == "w" else -1
            extra = sign * (reach - weights.typical[kind])
            middlegame += extra * weights.mobilityMiddlegame[kind]
            endgame += extra * weights.mobilityEndgame[kind]
        if nearKing:
            attackers[colour] += 1
            attackWeight[colour] += weights.attackers[kind]
    if kingSafety: #only matters while there are pieces left to attack with, so it has no endgame part
        middlegame += (attackScore(attackers["w"], attackWeight["w"], weights)
                       - attackScore(attackers["b"], attackWeight["b"], weights))
        middlegame += shieldScore(kings["w"], whitePawns, -1, weights) - shieldScore(kings["b"], blackPawns, 1, weights)
    return middlegame, endgame


'''
One attacker alone is no danger. Each further one makes all of them count more.
'''
def attackScore(attackers, weight, weights=HANDWRITTEN):
    return min(weights.attackMax, weight * (attackers - 1)) if attackers > 1 else 0


'''
Looks at the king's file and the ones next to it. forward is the row step towards the enemy.
A file is missing its shield when no own pawn stands one or two rows ahead of the king; it costs more with no own pawn at all.
'''
def shieldScore(king, pawns, forward, weights=HANDWRITTEN):
    row, col = king
    score = 0
    for file in range(max(0, col - 1), min(7, col + 1) + 1):
        ahead = [(pawnRow - row) * forward for pawnRow, pawnCol in pawns if pawnCol == file]
        if not any(distance in (1, 2) for distance in ahead):
            score += weights.missingShield
            if not ahead:
                score += weights.openFile
    return score
