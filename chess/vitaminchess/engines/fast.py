#The fast engine: the ideas of the alphabeta engine in search.py on a board laid out for speed (fastboard.py), so it looks
#deeper in the same time. It is still plain Python and one thread.
#Differences from alphabeta: it gives up on hopeless quiet moves near the leaves, looks one move further when in check, does
#not follow checks in the quiescence search, always promotes to a queen, and remembers positions from one move of a game to
#the next. Of the switches, it only listens to the ones for the evaluation: pawns, tuned, fitted and shapes.
import math
import random
import time
import weakref

from vitaminchess.engines.fastboard import (KING_TAKEN, LAST_ROWS, PASSANT, PASSANT_KEYS, PHASE, QUEEN_REACH, TURN_KEY,
                                            FastBoard)
from vitaminchess.engines.fasteval import ALL, HALF, MIXED, SHIFT, evaluator_for

CHECKMATE = 100000
INFINITY = CHECKMATE + 1
MATE_RANGE = CHECKMATE - 1000
DRAW = 0
EXACT, LOWER, UPPER = 0, 1, 2
MAX_DEPTH = 64
MOST_POSITIONS = 400000 #remembered for one player; when there are more, the memory starts again from empty
HISTORY_LIMIT = 1 << 14
KILLER = 1 << 20 #added to the history of a move that refuted another line at the same distance from the root

#margins in centipawns, by depth left
GIVE_UP_ABOVE = [0, 120, 240, 360, 500, 650] #this far above beta, the opponent will not get back into it
GIVE_UP_BELOW = [0, 200, 330, 460] #this far below alpha, no quiet move will reach it
RAZOR = [0, 350, 600] #this far below alpha, only captures can help
MOST_QUIET = [0, 6, 10, 16] #quiet moves tried before the rest is left out
CAPTURE_MARGIN = 120 #a capture gains at most the piece and this much
#how much less deep the later moves are looked at, by depth left and number of the move
REDUCTION = [[0 if depth < 2 or i < 3 else int(0.6 + math.log(depth) * math.log(i) / 2.2) for i in range(256)]
             for depth in range(MAX_DEPTH + 40)]


#the order a position's moves are tried in: remembered move, captures, quiet moves, captures that probably lose something
STAGES = (0, 1, 2, 3)
STAGES_WITHOUT_FIRST = (1, 2, 3)


class OutOfTime(Exception):
    pass


'''
What a player remembers during a game
'''
class Memory:
    def __init__(self):
        self.positions = {} #key -> (depth, bound, score, move)
        self.history = [0] * 1024 #by piece << 6 | end: how often a quiet move of this piece to this square was good

    def next_move(self):
        if len(self.positions) > MOST_POSITIONS:
            self.positions.clear()
        self.history = [value // 4 for value in self.history]


'''
One call to choose_move
'''
class Search:
    def __init__(self, state, evaluator, memory, deadline, mostNodes):
        self.board = FastBoard(state, evaluator)
        self.evaluator = evaluator
        self.memory = memory
        self.deadline, self.mostNodes = deadline, mostNodes
        self.nodes = self.captureNodes = self.cutoffs = 0
        self.killers = [[0, 0] for _ in range(MAX_DEPTH * 4)]
        self.best = None #(move, score) of the best root move so far in this iteration
        board, seen = self.board, set()
        #the positions of the game since the last capture or pawn move: coming back to one counts as a draw
        if state.halfmoveClock and state.moveLog:
            moves = state.moveLog[-state.halfmoveClock:]
            for _ in moves:
                state.undoMove()
            for move in moves:
                past = FastBoard(state, evaluator)
                seen.add(past.start[0])
                state.makeMove(move)
        self.seen = seen

    def check_limits(self):
        if time.perf_counter() > self.deadline or self.nodes + self.captureNodes > self.mostNodes:
            raise OutOfTime

    '''
    Searches every root move to this depth. moves is sorted for the next iteration: the best one comes first.
    '''
    def root(self, moves, depth, alpha, beta):
        board, side = self.board, self.board.side
        key, *_ = start = board.start
        self.best = None
        bestScore = -INFINITY
        self.nodes += 1
        fresh = key not in self.seen
        self.seen.add(key)
        for i, move in enumerate(moves):
            undo, *after = board.push(move, side, *start)
            if after[4] > 3 and after[0] in self.seen:
                score = DRAW
            elif i == 0:
                score = -self.search(depth - 1, -beta, -alpha, 1, side ^ 8, *after, True)
            else:
                less = 0 if undo or i < 5 else min(depth - 1, REDUCTION[depth][i] >> 1)
                score = -self.search(depth - 1 - less, -alpha - 1, -alpha, 1, side ^ 8, *after, True)
                if score > alpha:
                    score = -self.search(depth - 1, -beta, -alpha, 1, side ^ 8, *after, True)
            board.pop(move, side, undo)
            if score > bestScore:
                bestScore = score
                if score > alpha or i == 0:
                    self.best = move, score
                    moves.insert(0, moves.pop(i))
                    alpha = max(alpha, score)
                    if alpha >= beta:
                        break
        if fresh:
            self.seen.discard(key)
        return bestScore

    '''
    Score for `side`, which is to move, within alpha and beta: a score at or beyond one of them is only a limit.
    '''
    def search(self, depth, alpha, beta, ply, side, key, score, phase, flags, quietMoves, shape, mayPass):
        self.nodes += 1
        if not self.nodes & 7:
            self.check_limits()
        positions = self.memory.positions
        remembered = positions.get(key)
        first = 0
        if remembered is not None:
            oldDepth, bound, oldScore, first = remembered
            if oldDepth >= depth:
                if oldScore > MATE_RANGE:
                    oldScore -= ply
                elif oldScore < -MATE_RANGE:
                    oldScore += ply
                if bound == EXACT or (oldScore >= beta if bound == LOWER else oldScore <= alpha):
                    return oldScore
        if quietMoves > 99:
            return DRAW
        board = self.board
        pieces, sets, kings = board.pieces, board.sets, board.kings
        king = kings[side]
        inCheck = board.attacked(king, side)
        if inCheck:
            depth += 1
        if depth <= 0:
            return self.captures_only(alpha, beta, side, score, phase, shape)
        if phase < 2 and not sets[1] | sets[9]:
            return DRAW #a knight or bishop alone cannot win
        enemy = side ^ 8
        narrow = beta - alpha == 1
        skipQuiet = False
        if narrow and not inCheck and -MATE_RANGE < alpha and beta < MATE_RANGE:
            packed = score + shape[0]
            middlegame = (packed + HALF & ALL) - HALF
            part = phase if phase < 24 else 24
            static = middlegame * part + (packed - middlegame >> SHIFT) * (24 - part)
            static = (-static if side else static) // MIXED + self.evaluator.tempo
            hasPieces = sets[side] != sets[side | 1] | sets[side | 6]
            if depth < 6 and static - GIVE_UP_ABOVE[depth] >= beta and hasPieces:
                return static
            if depth < 3 and static + RAZOR[depth] <= alpha:
                found = self.captures_only(alpha, beta, side, score, phase, shape)
                if found <= alpha:
                    return found
            if mayPass and depth > 1 and static >= beta and hasPieces:
                #null move: when passing is good enough, a real move is too
                passKey = key ^ TURN_KEY
                if flags > 15:
                    passKey ^= PASSANT_KEYS[flags >> 4]
                found = -self.search(depth - 3 - depth // 4, -beta, -alpha, ply + 1, enemy, passKey, score, phase,
                                     flags & 15, quietMoves + 1, shape, False)
                if found >= beta:
                    return found if found < MATE_RANGE else beta
            skipQuiet = depth < 4 and static + GIVE_UP_BELOW[depth] <= alpha
        if not first and depth > 3:
            depth -= 1 #without a remembered move this is expensive, and probably not an important line

        seen = self.seen
        fresh = key not in seen
        seen.add(key)
        kingLines = QUEEN_REACH[king]
        best, bestMove, startAlpha = -INFINITY, 0, alpha
        history = self.memory.history
        reductions = REDUCTION[depth]
        tried = [] #quiet moves so far
        count = 0
        bad = ()
        for stage in STAGES if first else STAGES_WITHOUT_FIRST:
            if stage == 0:
                entries = (first,)
            elif stage == 1:
                entries, bad = board.captures(side, sets[enemy], 1 << (flags >> 4) if flags > 15 else 0)
            elif stage == 2:
                if skipQuiet and count:
                    continue
                one, two = self.killers[ply]
                #the killers borrow a high place in the history while the moves are sorted
                if one:
                    placeOne = pieces[one >> 6] << 6 | one & 63
                    placeTwo = pieces[two >> 6] << 6 | two & 63
                    history[placeOne] += KILLER
                    history[placeTwo] += KILLER
                    entries = board.quiets(side, flags, inCheck, history)
                    history[placeOne] -= KILLER
                    history[placeTwo] -= KILLER
                else:
                    entries = board.quiets(side, flags, inCheck, history)
            else:
                entries = bad
            for entry in entries:
                move = entry & 4095
                if stage and move == first:
                    continue
                start, end = move >> 6, move & 63
                piece = pieces[start]
                quiet = stage == 2 or (stage == 0 and not pieces[end] and (piece & 7 != 1 or start - end & 7 == 0
                                                                          and not 1 << end & LAST_ROWS))
                if quiet and narrow and not inCheck and depth < 4 and len(tried) >= MOST_QUIET[depth] and best > -MATE_RANGE:
                    break
                undo, newKey, newScore, newPhase, newFlags, newQuiet, newShape = board.push(
                    move, side, key, score, phase, flags, quietMoves, shape)
                if (inCheck or start == king or kingLines >> start & 1 or undo & PASSANT) \
                        and board.attacked(kings[side], side):
                    board.pop(move, side, undo) #not legal
                    continue
                count += 1
                if newQuiet > 3 and newKey in seen:
                    value = DRAW
                elif count == 1:
                    value = -self.search(depth - 1, -beta, -alpha, ply + 1, enemy, newKey, newScore, newPhase, newFlags,
                                         newQuiet, newShape, True)
                else:
                    less = 0
                    if quiet and not inCheck:
                        less = reductions[count]
                        if less:
                            past = history[piece << 6 | end]
                            if past > 1000:
                                less -= 1
                            elif past < -1000:
                                less += 1
                            if not narrow:
                                less -= 1
                            less = max(0, min(less, depth - 1))
                    value = -self.search(depth - 1 - less, -alpha - 1, -alpha, ply + 1, enemy, newKey, newScore, newPhase,
                                         newFlags, newQuiet, newShape, True)
                    if less and value > alpha:
                        value = -self.search(depth - 1, -alpha - 1, -alpha, ply + 1, enemy, newKey, newScore, newPhase,
                                             newFlags, newQuiet, newShape, True)
                    if alpha < value < beta:
                        value = -self.search(depth - 1, -beta, -alpha, ply + 1, enemy, newKey, newScore, newPhase, newFlags,
                                             newQuiet, newShape, True)
                board.pop(move, side, undo)
                if value > best:
                    best = value
                    if value > alpha:
                        alpha = value
                        bestMove = move
                        if value >= beta:
                            self.cutoffs += 1
                            if quiet:
                                self.reward(piece << 6 | end, tried, depth, ply, move)
                            break
                if quiet:
                    tried.append(piece << 6 | end)
            else:
                continue
            break
        if fresh:
            seen.discard(key)
        if not count:
            if skipQuiet:
                return alpha
            return ply - CHECKMATE if inCheck else DRAW
        if skipQuiet and best < startAlpha:
            best = startAlpha #the quiet moves were left out, so less than this is not certain
        kept = best
        if kept > MATE_RANGE:
            kept += ply
        elif kept < -MATE_RANGE:
            kept -= ply
        positions[key] = depth, LOWER if best >= beta else EXACT if best > startAlpha else UPPER, kept, bestMove or first
        return best

    '''
    Remembers a quiet move that refuted a line, and that the quiet moves tried before it did not
    '''
    def reward(self, place, tried, depth, ply, move):
        killers = self.killers[ply]
        if killers[0] != move:
            killers[1], killers[0] = killers[0], move
        history = self.memory.history
        bonus = min(depth * depth * 16, 1600)
        history[place] += bonus - history[place] * bonus // HISTORY_LIMIT
        for other in tried:
            history[other] -= bonus + history[other] * bonus // HISTORY_LIMIT

    '''
    Quiescence: plays captures and promotions out until the position is quiet. The side to move may stop at any point and
    take the static score. Checks are not looked at. Returns alpha when nothing beats it.
    '''
    def captures_only(self, alpha, beta, side, score, phase, shape):
        self.captureNodes += 1
        if not self.captureNodes & 255: #wild positions can have thousands of these in a row
            self.check_limits()
        packed = score + shape[0]
        middlegame = (packed + HALF & ALL) - HALF
        part = phase if phase < 24 else 24
        static = middlegame * part + (packed - middlegame >> SHIFT) * (24 - part)
        static = (-static if side else static) // MIXED + self.evaluator.tempo
        if static >= beta:
            return static
        board = self.board
        sets = board.sets
        enemy = side ^ 8
        if phase < 2 and not sets[1] | sets[9]:
            return DRAW
        if static > alpha:
            alpha = static
        #only capture what can bring the score up to alpha
        targets = sets[enemy]
        missing = alpha - static - CAPTURE_MARGIN
        worth = self.evaluator.worth
        if missing > worth[1]:
            targets ^= sets[enemy | 1]
            if missing > worth[3]:
                targets ^= sets[enemy | 2] | sets[enemy | 3]
                if missing > worth[4]:
                    targets ^= sets[enemy | 4]
                    if missing > worth[5]:
                        targets ^= sets[enemy | 5]
        entries, _ = board.captures(side, targets)
        if not entries:
            return alpha
        if entries[0] >= KING_TAKEN:
            return INFINITY #the opponent's last move was not legal
        pieces, kings, table = board.pieces, board.kings, shape[1]
        for entry in entries:
            move = entry & 4095
            start, end = move >> 6, move & 63
            piece, captured = pieces[start], pieces[end]
            if piece & 7 == 1 and 1 << end & LAST_ROWS or piece & 7 in self.evaluator.shaping or captured & 7 == 1:
                undo, _, newScore, newPhase, _, _, newShape = board.push(move, side, 0, score, phase, 0, 0, shape)
                value = -self.captures_only(-beta, -alpha, enemy, newScore, newPhase, newShape)
                if value > alpha and board.attacked(kings[side], side):
                    value = alpha
                board.pop(move, side, undo)
            else:
                #the same as push() and pop(), without the parts that a plain capture does not need
                bit = 1 << end
                both = 1 << start | bit
                sets[piece] ^= both
                sets[side] ^= both
                sets[captured] ^= bit
                sets[enemy] ^= bit
                pieces[start], pieces[end] = 0, piece
                if start == kings[side]:
                    kings[side] = end
                value = -self.captures_only(-beta, -alpha, enemy,
                                            score + table[piece << 6 | end] - table[piece << 6 | start] - table[captured << 6 | end],
                                            phase - PHASE[captured], shape)
                if value > alpha and board.attacked(kings[side], side):
                    value = alpha
                if end == kings[side]:
                    kings[side] = start
                pieces[start], pieces[end] = piece, captured
                sets[piece] ^= both
                sets[side] ^= both
                sets[captured] ^= bit
                sets[enemy] ^= bit
            if value > alpha:
                if value >= beta:
                    return value
                alpha = value
        return alpha


games = weakref.WeakKeyDictionary() #GameState -> {(side, evaluator): Memory}, forgotten together with the game


'''
Deepens one ply at a time until a limit is reached. Returns (move, score, depth, nodes, nodes in quiescence, cutoffs), where
move is start << 6 | end. rootMoves are the legal moves, in the order to try them first.
'''
def think(state, rootMoves, heuristics, depth=None, deadline=None, nodes=None):
    evaluator = evaluator_for(heuristics)
    memories = games.setdefault(state, {})
    player = state.whiteToMove, evaluator
    memory = memories.get(player)
    if memory is None:
        memory = memories[player] = Memory()
    memory.next_move()
    search = Search(state, evaluator, memory, math.inf if deadline is None else deadline, math.inf if nodes is None else nodes)
    moves = list(rootMoves)
    remembered = memory.positions.get(search.board.start[0])
    if remembered is not None and remembered[3] in moves:
        moves.insert(0, moves.pop(moves.index(remembered[3])))
    best, score, finished = moves[0], 0, 0
    for current in range(1, min(depth or MAX_DEPTH, MAX_DEPTH) + 1):
        try:
            score = search.root(moves, current, -INFINITY, INFINITY)
        except OutOfTime:
            if search.best is not None: #the last iteration's best move came first, so this one is at least as good
                best, score = search.best
            break
        best, finished = moves[0], current
        if abs(score) >= CHECKMATE - current: #a forced mate that deeper search cannot change
            break
    return best, score, finished, search.nodes, search.captureNodes, search.cutoffs
