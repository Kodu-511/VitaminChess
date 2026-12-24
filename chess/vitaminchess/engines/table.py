#Position memory (transposition table): different move orders often reach the same position, so the search keeps what
#it found there. A result deep enough answers straight away; a shallower one still says which move to try first.
from vitaminchess.eval.evaluation import CHECKMATE

EXACT, LOWER, UPPER = 0, 1, 2 #the score is the true value, at least the true value, or at most the true value
TABLE_SIZE = 500000 #positions; when it is full it starts again from empty
MATE_RANGE = CHECKMATE - 1000 #scores beyond this are mates


'''
Results of one call to choose_move, by position key.
Mate scores count half-moves from the root, but the same position can be reached at different distances from it,
so they are stored counted from the position itself.
'''
class PositionTable:
    def __init__(self, size=TABLE_SIZE):
        self.entries = {} #key -> (depth, bound, score, moveId of the best move or None)
        self.size = size

    '''
    The score to use instead of searching, or None when the entry is missing, too shallow or does not settle the window
    '''
    def probe(self, key, depth, ply, alpha, beta):
        entry = self.entries.get(key)
        if entry is None or entry[0] < depth:
            return None
        _, bound, score, _ = entry
        if score > MATE_RANGE:
            score -= ply
        elif score < -MATE_RANGE:
            score += ply
        if bound == EXACT or (score >= beta if bound == LOWER else score <= alpha):
            return score
        return None

    def move(self, key):
        entry = self.entries.get(key)
        return entry[3] if entry is not None else None

    def store(self, key, depth, ply, score, bound, moveId):
        old = self.entries.get(key)
        if old is not None and old[0] > depth:
            return
        if old is None and len(self.entries) >= self.size:
            self.entries.clear()
        if score > MATE_RANGE:
            score += ply
        elif score < -MATE_RANGE:
            score -= ply
        self.entries[key] = (depth, bound, score, moveId)
