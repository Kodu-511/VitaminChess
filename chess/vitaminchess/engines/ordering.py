#Move ordering: tries the moves most likely to cause a cutoff first. It never changes the root value.
#Order: captures and promotions (MVV-LVA), then killer moves, then quiet moves by history.
from vitaminchess.eval.weights import WEIGHTS

MATERIAL = WEIGHTS["material"]
CAPTURE = WEIGHTS["ordering"]["capture"]
VICTIM_FACTOR = WEIGHTS["ordering"]["victim_factor"]
KILLERS = WEIGHTS["ordering"]["killers"]
HISTORY_MAX = WEIGHTS["ordering"]["history_max"]


'''
Killer and history tables for one call to choose_move
'''
class MoveOrderer:
    def __init__(self):
        self.killers = {} #ply -> moveIds of the last quiet moves that caused a cutoff there, newest first
        self.history = {} #(colour, moveId) -> sum of depth squared over the cutoffs the quiet move caused

    #sorted is stable, so moves with equal scores keep the order they came in
    def order(self, moves, ply):
        killers = self.killers.get(ply, ())
        return sorted(moves, key=lambda move: self.score(move, killers), reverse=True)

    def score(self, move, killers=()):
        if move.isCapture or move.isPawnPromote:
            #most valuable victim first, then the least valuable attacker
            gain = MATERIAL[move.pieceCaptured[1]] if move.isCapture else 0
            if move.isPawnPromote:
                gain += MATERIAL[move.promotionChoice] - MATERIAL["p"]
            return CAPTURE + VICTIM_FACTOR * gain - MATERIAL[move.pieceMoved[1]]
        if move.moveId in killers:
            return KILLERS[killers.index(move.moveId)]
        return min(HISTORY_MAX, self.history.get((move.pieceMoved[0], move.moveId), 0))

    #records a move that caused a cutoff; captures are ordered well already, so only quiet moves count
    def cutoff(self, move, depth, ply):
        if move.isCapture or move.isPawnPromote:
            return
        killers = self.killers.get(ply, ())
        if move.moveId not in killers:
            self.killers[ply] = (move.moveId,) + killers[:len(KILLERS) - 1]
        key = (move.pieceMoved[0], move.moveId)
        self.history[key] = self.history.get(key, 0) + depth * depth
