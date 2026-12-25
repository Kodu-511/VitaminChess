#Evaluation: the one shared evaluator (material + piece-square tables). The numbers come from weights.json,
#from weights_tuned.json when the "tuned" switch is on, or from weights_fitted.json when "fitted" is on.
#Scores are whole centipawns from WHITE's point of view (positive is good for white).
#The engines turn this into "good for the side to move", so every reported score uses that one perspective.
from vitaminchess.eval.pawns import packedPawns
from vitaminchess.eval.pieces import KING_ZONE, attackScore, attackTables, shieldOf
from vitaminchess.eval.weights import FITTED, FITTED_WEIGHTS, HANDWRITTEN, TUNED, TUNED_WEIGHTS, WEIGHTS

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
TUNED_MIDDLEGAME = buildPieceValues(TUNED_WEIGHTS["material"], TUNED_WEIGHTS["tapered"]["middlegame"], "pNBRQK")
TUNED_ENDGAME = buildPieceValues(TUNED_WEIGHTS["material"], TUNED_WEIGHTS["tapered"]["endgame"], "pNBRQK")
FITTED_MIDDLEGAME = buildPieceValues(FITTED_WEIGHTS["material"], FITTED_WEIGHTS["tapered"]["middlegame"], "pNBRQK")
FITTED_ENDGAME = buildPieceValues(FITTED_WEIGHTS["material"], FITTED_WEIGHTS["tapered"]["endgame"], "pNBRQK")
PHASE = {colour + kind: value for kind, value in WEIGHTS["tapered"]["phase"].items() for colour in "wb"}
EVALUATION_HEURISTICS = frozenset({"tapered", "pawns", "mobility", "king_safety"}) #the switches that change this score
BOARD_TERMS = EVALUATION_HEURISTICS - {"tapered"} #the ones that need more than the tables
FULL_PHASE = 24 #phase of the starting position: every knight, bishop, rook and queen on the board


'''
The tapered tables packed for speed: one number per square and piece holds the middlegame value, the endgame value and
the phase, 24 bits each, so one sum adds up all three. An empty square is worth 0, so it needs no test.
'''
def packTables(middlegame, endgame):
    return tuple(tuple({"--": 0, **{piece: middlegame[piece][row][col] + (endgame[piece][row][col] << 24)
                                    + (PHASE[piece] << 48) for piece in PHASE}}
                       for col in range(8)) for row in range(8))


PACKED = {HANDWRITTEN: packTables(MIDDLEGAME, ENDGAME), TUNED: packTables(TUNED_MIDDLEGAME, TUNED_ENDGAME),
          FITTED: packTables(FITTED_MIDDLEGAME, FITTED_ENDGAME)}


def packedScore(board, tables):
    total = 0
    for line, table in zip(board, tables):
        a, b, c, d, e, f, g, h = line
        ta, tb, tc, td, te, tf, tg, th = table
        total += ta[a] + tb[b] + tc[c] + td[d] + te[e] + tf[f] + tg[g] + th[h]
    return unpack(total)


'''
Splits a packed sum from the bottom and mixes its parts; the offset brings negative values back
'''
def unpack(total):
    middlegame = ((total + 0x800000) & 0xFFFFFF) - 0x800000
    total = (total - middlegame) >> 24
    endgame = ((total + 0x800000) & 0xFFFFFF) - 0x800000
    return taper(middlegame, endgame, (total - endgame) >> 24)


'''
Everything the pawn, mobility and king safety terms need to know about a row of the board, remembered by its contents:
the packed tables, the sets of squares (white, black, white pawns, black pawns, 64 bits each), the squares of the kings
and a tuple for each knight, bishop, rook and queen. The same rows come back all the time during a search.
'''
class RowReader:
    MOST_ROWS = 20000 #remembered for each of the 8 rows, then it starts again

    def __init__(self, middlegame, endgame, weights):
        self.tables = packTables(middlegame, endgame)
        self.weights = weights
        self.rows = [{} for _ in range(8)]
        #packed score of a piece by how many squares it reaches
        self.reach = {kind: [(count - typical) * weights.mobilityMiddlegame[kind]
                             + ((count - typical) * weights.mobilityEndgame[kind] << 24) for count in range(28)]
                      for kind, typical in weights.typical.items()}

    def read(self, row, line):
        total = squares = 0
        whiteKing = blackKing = 0
        pieces = []
        for col, piece in enumerate(line):
            if piece == "--":
                continue
            colour, kind = piece
            total += self.tables[row][col][piece]
            square = row * 8 + col
            squares |= 1 << (square if colour == "w" else square + 64)
            if kind == "p":
                squares |= 1 << (square + (128 if colour == "w" else 192))
            elif kind == "K":
                if colour == "w":
                    whiteKing = square
                else:
                    blackKing = square
            else:
                pieces.append((colour == "w", *attackTables(kind, square), self.reach[kind],
                               self.weights.attackers[kind]))
        if len(self.rows[row]) >= self.MOST_ROWS:
            self.rows[row].clear()
        found = self.rows[row][line] = total, squares, whiteKing, blackKing, pieces
        return found


ALL_SQUARES = (1 << 64) - 1
#by (tapered, weights): the v2.1 tables have no learned version, but the other terms do
READERS = {**{(False, weights): RowReader(BASELINE, BASELINE, weights) for weights in (HANDWRITTEN, TUNED, FITTED)},
           (True, HANDWRITTEN): RowReader(MIDDLEGAME, ENDGAME, HANDWRITTEN),
           (True, TUNED): RowReader(TUNED_MIDDLEGAME, TUNED_ENDGAME, TUNED),
           (True, FITTED): RowReader(FITTED_MIDDLEGAME, FITTED_ENDGAME, FITTED)}


def chosen_weights(heuristics):
    return FITTED if "fitted" in heuristics else TUNED if "tuned" in heuristics else HANDWRITTEN


'''
Mixes the two scores by how many pieces are left. Rounds towards zero, so both colours are treated the same.
'''
def taper(middlegame, endgame, phase):
    phase = min(phase, FULL_PHASE) #promotions can push it over
    return int((middlegame * phase + endgame * (FULL_PHASE - phase)) / FULL_PHASE)


'''
Score in centipawns from white's point of view: material plus piece-square bonus, plus the heuristics that are on.
Mate, stalemate and the draw rules are scored by the search, not here.
"tuned" and "fitted" swap the weights of whichever terms are on. They have no weights for the v2.1 tables, which "tapered" replaces.
'''
def evaluate(board, heuristics=frozenset()):
    if heuristics.isdisjoint(EVALUATION_HEURISTICS):
        return baselineScore(board)
    tapered, weights = "tapered" in heuristics, chosen_weights(heuristics)
    if tapered and heuristics.isdisjoint(BOARD_TERMS):
        return packedScore(board, PACKED[weights])
    reader = READERS[tapered, weights]
    total = squares = whiteKing = blackKing = 0
    pieces = []
    for row, line in enumerate(board):
        line = tuple(line)
        found = reader.rows[row].get(line) or reader.read(row, line)
        total += found[0]
        squares |= found[1]
        whiteKing += found[2] #0 in the rows without it
        blackKing += found[3]
        pieces += found[4]
    whitePawns, blackPawns = squares >> 128 & ALL_SQUARES, squares >> 192
    if "pawns" in heuristics:
        total += packedPawns(whitePawns, blackPawns, weights)
    mobility, kingSafety = "mobility" in heuristics, "king_safety" in heuristics
    if mobility or kingSafety:
        white, black = squares & ALL_SQUARES, squares >> 64 & ALL_SQUARES
        taken = white | black
        notWhite, notBlack = ~white, ~black
        whiteZone, blackZone = KING_ZONE[whiteKing], KING_ZONE[blackKing]
        whiteAttackers = whiteWeight = blackAttackers = blackWeight = 0 #pieces that reach the squares around the enemy king
        for isWhite, straightMask, straight, diagonalMask, diagonal, reachScore, attackWeight in pieces:
            reach = straight[taken & straightMask] | diagonal[taken & diagonalMask]
            if isWhite:
                reach &= notWhite
                if reach & blackZone:
                    whiteAttackers += 1
                    whiteWeight += attackWeight
                if mobility:
                    total += reachScore[reach.bit_count()]
            else:
                reach &= notBlack
                if reach & whiteZone:
                    blackAttackers += 1
                    blackWeight += attackWeight
                if mobility:
                    total -= reachScore[reach.bit_count()]
        if kingSafety: #only matters while there are pieces left to attack with, so it has no endgame part
            total += (attackScore(whiteAttackers, whiteWeight, weights) - attackScore(blackAttackers, blackWeight, weights)
                      + shieldOf(whiteKing, whitePawns, -1, weights) - shieldOf(blackKing, blackPawns, 1, weights))
    return unpack(total)


def baselineScore(board):
    score = 0
    for row in range(8):
        for col in range(8):
            square = board[row][col]
            if square != "--":
                score += BASELINE[square][row][col]
    return score
