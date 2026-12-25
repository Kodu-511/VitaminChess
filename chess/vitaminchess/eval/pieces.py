#Mobility and king safety: lookup tables and scores. Both look at the squares each piece attacks, so evaluation.py goes
#through the pieces once for the two of them.
from functools import lru_cache

from vitaminchess.eval.pawns import squaresOf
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
The squares a rook or bishop on this square attacks, by which of the squares on its lines are taken. A set of squares is
one whole number with a bit for each square: bit row * 8 + col. Every answer is worked out once and then remembered.
'''
class LineAttacks(dict):
    def __init__(self, kind, row, col):
        self.lines = [[1 << (r * 8 + c) for r, c in ray] for ray in LINES[kind, row, col]]
        self.mask = sum(bit for line in self.lines for bit in line[:-1]) #the last square of a line blocks nothing

    def __missing__(self, taken):
        attacks = 0
        for line in self.lines:
            for bit in line:
                attacks |= bit
                if taken & bit:
                    break
        self[taken] = attacks
        return attacks


ROOK = [LineAttacks("R", square // 8, square % 8) for square in range(64)]
BISHOP = [LineAttacks("B", square // 8, square % 8) for square in range(64)]
KNIGHT_SQUARES = [sum(1 << (r * 8 + c) for ray in LINES["N", square // 8, square % 8] for r, c in ray)
                  for square in range(64)]
#the king's square and the ones around it
KING_ZONE = [sum(1 << (r * 8 + c) for r in range(8) for c in range(8)
                 if abs(r - square // 8) <= 1 and abs(c - square % 8) <= 1) for square in range(64)]


'''
(mask, attacks, mask, attacks): what a piece on this square attacks is the two attacks together, each looked up with
the taken squares under its mask. A knight has no lines, so its mask is empty.
'''
def attackTables(kind, square):
    straight = (ROOK[square].mask, ROOK[square]) if kind in "RQ" else (0, {0: 0})
    diagonal = (BISHOP[square].mask, BISHOP[square]) if kind in "BQ" else (0, {0: 0})
    return (0, {0: KNIGHT_SQUARES[square]}) + diagonal if kind == "N" else straight + diagonal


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


'''
The same for pawns given as a set of squares. The king and its pawns rarely move, so the results are remembered.
'''
@lru_cache(maxsize=50000)
def shieldOf(kingSquare, pawns, forward, weights):
    return shieldScore((kingSquare // 8, kingSquare % 8), squaresOf(pawns), forward, weights)
