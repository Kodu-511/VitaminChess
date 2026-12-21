#Turns positions into the numbers the evaluation weights are multiplied by, so the weights can be learned
#The evaluation is a sum of weight * feature, mixed by phase. A test checks that this file and evaluate() agree.
import copy

import numpy as np

from vitaminchess.eval.evaluation import FULL_PHASE, PHASE
from vitaminchess.eval.pieces import LINES
from vitaminchess.eval.weights import WEIGHTS

KINDS = "pNBRQK"
PIECES = "NBRQ"
TYPICAL = WEIGHTS["mobility"]["typical"] #kept as it is: changing it only moves value into the material weights
ATTACK_MAX = WEIGHTS["king_safety"]["attack_max"] #kept as it is: it is a limit, not a multiplier

#columns of a feature row, every one white minus black except the attack ones
SQUARES = slice(0, 384) #a piece of this kind on this square; black's squares are turned round
PAWNS = slice(384, 392) #doubled, isolated, passed on the 2nd to 7th rank
MOBILITY = slice(392, 396) #squares reached minus the typical number, by piece
SHIELD = slice(396, 398) #files with a missing shield, files with no own pawn
ATTACK_WHITE = slice(398, 402) #attackers of each kind, times the number of attackers minus one
ATTACK_BLACK = slice(402, 406)
FEATURES = 406

#places of the weights in the weight vector
GROUPS = {}
SIZE = 0
for _name, _count in (("material", 5), ("squares_mg", 384), ("squares_eg", 384), ("pawns_mg", 8), ("pawns_eg", 8),
                      ("mobility_mg", 4), ("mobility_eg", 4), ("shield", 2), ("attack", 4)):
    GROUPS[_name] = slice(SIZE, SIZE + _count)
    SIZE += _count
#the weights each evaluation switch owns
TERMS = {"tapered": ("material", "squares_mg", "squares_eg"), "pawns": ("pawns_mg", "pawns_eg"),
         "mobility": ("mobility_mg", "mobility_eg"), "king_safety": ("shield", "attack")}


'''
Feature row and phase of one position. The definitions are the ones in eval/pawns.py and eval/pieces.py.
'''
def extract(board):
    row = np.zeros(FEATURES, np.int8)
    phase = 0
    pawns, kings, pieces = {"w": [], "b": []}, {}, []
    for r in range(8):
        for c in range(8):
            square = board[r][c]
            if square == "--":
                continue
            colour, kind = square
            phase += PHASE[square]
            sign, ownRow = (1, r) if colour == "w" else (-1, 7 - r)
            row[KINDS.index(kind) * 64 + ownRow * 8 + c] += sign
            if kind == "p":
                pawns[colour].append((ownRow, c)) #both sides' pawns move towards row 0 here
            elif kind == "K":
                kings[colour] = (r, c)
            else:
                pieces.append((colour, kind, r, c))
    for colour, other, sign in (("w", "b", 1), ("b", "w", -1)):
        row[PAWNS] += sign * pawnFeatures(pawns[colour], [(7 - r, c) for r, c in pawns[other]])
        kingRow, kingCol = kings[colour]
        row[SHIELD] += sign * shieldFeatures(kingRow if colour == "w" else 7 - kingRow, kingCol, pawns[colour])
    attackers = {"w": [0] * 4, "b": [0] * 4}
    for colour, kind, r, c in pieces:
        reach, nearKing = reachOf(board, colour, kind, r, c, kings["b" if colour == "w" else "w"])
        index = PIECES.index(kind)
        row[MOBILITY.start + index] += (1 if colour == "w" else -1) * (reach - TYPICAL[kind])
        attackers[colour][index] += nearKing
    for colour, place in (("w", ATTACK_WHITE), ("b", ATTACK_BLACK)):
        row[place] = np.array(attackers[colour]) * max(0, sum(attackers[colour]) - 1)
    return row, min(phase, FULL_PHASE)


def pawnFeatures(own, enemy):
    counts = np.zeros(8, np.int8)
    files = [col for _, col in own]
    for file in set(files):
        counts[0] += files.count(file) - 1
    for row, col in own:
        counts[1] += col - 1 not in files and col + 1 not in files
        if not any(abs(enemyCol - col) <= 1 and enemyRow < row for enemyRow, enemyCol in enemy):
            counts[2 + 6 - row] += 1 #row 6 is the 2nd rank
    return counts


def shieldFeatures(row, col, own):
    missing = openFiles = 0
    for file in range(max(0, col - 1), min(7, col + 1) + 1):
        ahead = [row - pawnRow for pawnRow, pawnCol in own if pawnCol == file]
        if not any(distance in (1, 2) for distance in ahead):
            missing += 1
            openFiles += not ahead
    return np.array([missing, openFiles], np.int8)


def reachOf(board, colour, kind, r, c, king):
    reach, nearKing = 0, False
    for ray in LINES[kind, r, c]:
        for endRow, endCol in ray:
            target = board[endRow][endCol]
            if target[0] != colour:
                reach += 1
                nearKing = nearKing or max(abs(endRow - king[0]), abs(endCol - king[1])) <= 1
            if target != "--":
                break
    return reach, nearKing


'''
weights.json as one vector, and back
'''
def to_vector(data):
    v = np.zeros(SIZE)
    v[GROUPS["material"]] = [data["material"][kind] for kind in KINDS[:5]]
    for name, stage in (("squares_mg", "middlegame"), ("squares_eg", "endgame")):
        v[GROUPS[name]] = np.array([data["tapered"][stage][kind] for kind in KINDS]).ravel()
    pawns = data["pawns"]
    for i, (name, table) in enumerate((("pawns_mg", "passed_middlegame"), ("pawns_eg", "passed_endgame"))):
        v[GROUPS[name]] = [pawns["doubled"][i], pawns["isolated"][i]] + pawns[table][1:7]
    v[GROUPS["mobility_mg"]] = [data["mobility"]["middlegame"][kind] for kind in PIECES]
    v[GROUPS["mobility_eg"]] = [data["mobility"]["endgame"][kind] for kind in PIECES]
    v[GROUPS["shield"]] = [data["king_safety"]["missing_shield"], data["king_safety"]["open_file"]]
    v[GROUPS["attack"]] = [data["king_safety"]["attackers"][kind] for kind in PIECES]
    return v


'''
Only the parts of weights.json that are learned, in the same layout, as whole centipawns.
'''
def to_weights(vector):
    whole = [int(value) for value in np.rint(vector)]
    part = {name: whole[place] for name, place in GROUPS.items()}
    data = {"material": {"K": 0, **dict(zip(KINDS[:5], part["material"]))}, "tapered": {}}
    data["tapered"]["phase"] = copy.deepcopy(WEIGHTS["tapered"]["phase"])
    for name, stage in (("squares_mg", "middlegame"), ("squares_eg", "endgame")):
        data["tapered"][stage] = {kind: [part[name][64 * i + 8 * r:64 * i + 8 * r + 8] for r in range(8)]
                                  for i, kind in enumerate(KINDS)}
    mg, eg = part["pawns_mg"], part["pawns_eg"]
    data["pawns"] = {"doubled": [mg[0], eg[0]], "isolated": [mg[1], eg[1]],
                     "passed_middlegame": [0] + mg[2:] + [0], "passed_endgame": [0] + eg[2:] + [0]}
    data["mobility"] = {"typical": dict(TYPICAL), "middlegame": dict(zip(PIECES, part["mobility_mg"])),
                        "endgame": dict(zip(PIECES, part["mobility_eg"]))}
    data["king_safety"] = {"missing_shield": part["shield"][0], "open_file": part["shield"][1],
                           "attackers": dict(zip(PIECES, part["attack"])), "attack_max": ATTACK_MAX}
    return data


'''
What each weight is multiplied by in every row, and the part of the score that no weight changes.
`vector` is only used to see which king attacks are over the limit; those add the limit itself.
'''
def design(rows, phases, vector):
    squares = rows[:, SQUARES].astype(np.float32)
    mg = (phases / FULL_PHASE).astype(np.float32)[:, None]
    eg = 1 - mg
    x = np.empty((len(rows), SIZE), np.float32)
    x[:, GROUPS["material"]] = squares[:, :320].reshape(-1, 5, 64).sum(axis=2)
    x[:, GROUPS["squares_mg"]], x[:, GROUPS["squares_eg"]] = squares * mg, squares * eg
    x[:, GROUPS["pawns_mg"]], x[:, GROUPS["pawns_eg"]] = rows[:, PAWNS] * mg, rows[:, PAWNS] * eg
    x[:, GROUPS["mobility_mg"]], x[:, GROUPS["mobility_eg"]] = rows[:, MOBILITY] * mg, rows[:, MOBILITY] * eg
    x[:, GROUPS["shield"]] = rows[:, SHIELD] * mg
    white, black = rows[:, ATTACK_WHITE], rows[:, ATTACK_BLACK]
    attack = vector[GROUPS["attack"]]
    whiteOver, blackOver = (white @ attack > ATTACK_MAX)[:, None], (black @ attack > ATTACK_MAX)[:, None]
    x[:, GROUPS["attack"]] = (white * ~whiteOver - black * ~blackOver) * mg
    constant = ATTACK_MAX * (whiteOver.astype(np.float32) - blackOver) * mg
    return x, constant[:, 0]
