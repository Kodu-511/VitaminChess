#Evaluation: the one shared evaluator (material + piece-square tables). The numbers come from weights.json,
#or from weights_tuned.json when the "tuned" switch is on.
#Scores are whole centipawns from WHITE's point of view (positive is good for white).
#The engines turn this into "good for the side to move", so every reported score uses that one perspective.
from vitaminchess.eval.pawns import pawnStructure
from vitaminchess.eval.pieces import pieceActivity
from vitaminchess.eval.weights import HANDWRITTEN, TUNED, TUNED_WEIGHTS, WEIGHTS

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


PACKED = (packTables(MIDDLEGAME, ENDGAME), packTables(TUNED_MIDDLEGAME, TUNED_ENDGAME))


def packedScore(board, tables):
    total = 0
    for line, table in zip(board, tables):
        a, b, c, d, e, f, g, h = line
        ta, tb, tc, td, te, tf, tg, th = table
        total += ta[a] + tb[b] + tc[c] + td[d] + te[e] + tf[f] + tg[g] + th[h]
    #unpack from the bottom; the offset brings negative values back
    middlegame = ((total + 0x800000) & 0xFFFFFF) - 0x800000
    total = (total - middlegame) >> 24
    endgame = ((total + 0x800000) & 0xFFFFFF) - 0x800000
    return taper(middlegame, endgame, (total - endgame) >> 24)


'''
Mixes the two scores by how many pieces are left. Rounds towards zero, so both colours are treated the same.
'''
def taper(middlegame, endgame, phase):
    phase = min(phase, FULL_PHASE) #promotions can push it over
    return int((middlegame * phase + endgame * (FULL_PHASE - phase)) / FULL_PHASE)


'''
Score in centipawns from white's point of view: material plus piece-square bonus, plus the heuristics that are on.
Mate, stalemate and the draw rules are scored by the search, not here.
"tuned" swaps the weights of whichever terms are on. It has no weights for the v2.1 tables, which "tapered" replaces.
'''
def evaluate(board, heuristics=frozenset()):
    if heuristics.isdisjoint(EVALUATION_HEURISTICS):
        return baselineScore(board)
    tapered = "tapered" in heuristics
    if tapered and heuristics.isdisjoint(BOARD_TERMS):
        return packedScore(board, PACKED["tuned" in heuristics])
    weights = TUNED if "tuned" in heuristics else HANDWRITTEN
    if not tapered:
        middlegameValues = endgameValues = BASELINE
    elif weights is TUNED:
        middlegameValues, endgameValues = TUNED_MIDDLEGAME, TUNED_ENDGAME
    else:
        middlegameValues, endgameValues = MIDDLEGAME, ENDGAME
    middlegame = endgame = phase = 0
    whitePawns, blackPawns, pieces = [], [], []
    kings = {}
    for row in range(8):
        for col in range(8):
            square = board[row][col]
            if square != "--":
                middlegame += middlegameValues[square][row][col]
                endgame += endgameValues[square][row][col]
                phase += PHASE[square]
                if square == "wp":
                    whitePawns.append((row, col))
                elif square == "bp":
                    blackPawns.append((row, col))
                elif square[1] == "K":
                    kings[square[0]] = (row, col)
                else:
                    pieces.append((square, row, col))
    if "pawns" in heuristics:
        pawnMiddlegame, pawnEndgame = pawnStructure(tuple(whitePawns), tuple(blackPawns), weights)
        middlegame += pawnMiddlegame
        endgame += pawnEndgame
    mobility, kingSafety = "mobility" in heuristics, "king_safety" in heuristics
    if mobility or kingSafety:
        activityMiddlegame, activityEndgame = pieceActivity(board, pieces, kings, whitePawns, blackPawns,
                                                            mobility, kingSafety, weights)
        middlegame += activityMiddlegame
        endgame += activityEndgame
    return taper(middlegame, endgame, phase)


def baselineScore(board):
    score = 0
    for row in range(8):
        for col in range(8):
            square = board[row][col]
            if square != "--":
                score += BASELINE[square][row][col]
    return score
