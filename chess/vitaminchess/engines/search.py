#Search: every engine picks a move through one interface, choose_move(state, limits) -> SearchResult
#Scores are centipawns from the point of view of the side to move (positive is good for whoever moves).
#There is no module-level search state: each call keeps its own counters, clock and best move.
import random
import time
from dataclasses import dataclass
from typing import Optional

from vitaminchess.engines.fast import think
from vitaminchess.engines.ordering import MoveOrderer
from vitaminchess.engines.table import EXACT, LOWER, MATE_RANGE, UPPER, PositionTable
from vitaminchess.eval.evaluation import CHECKMATE, STALEMATE, chosen_weights, evaluate
from vitaminchess.heuristics import DEFAULT_HEURISTICS

MAX_DEPTH = 64 #deepest iterative deepening will go when only a time limit is given
INFINITY = CHECKMATE + 1 #outside every real score
UNLIMITED = float("inf")
NULL_MOVE_DEPTH = 3 #null move and late move reductions need at least this much depth left
NULL_MOVE_REDUCTION = 2
FULL_DEPTH_MOVES = 3 #moves searched at full depth before the reductions start
LATE_MOVES = 10 #from here on moves are reduced by two instead of one
LEAF_MARGIN = 150 #most that a capture's square bonuses are expected to add to the piece it wins


@dataclass(frozen=True)
class SearchLimits:
    depth: Optional[int] = 3 #plies to search; with time_ms it is the deepest depth to try (None = no cap)
    time_ms: Optional[int] = None #time limit; when set, iterative deepening runs depth 1, 2, ... until it runs out
    seed: Optional[int] = None #shuffles the root moves (or the random engine's pick) reproducibly; None = no shuffle
    heuristics: frozenset = DEFAULT_HEURISTICS #names of the heuristics that are switched on
    nodes: Optional[int] = None #most positions to visit; like time_ms, but the same on every computer and at any speed


@dataclass
class SearchResult:
    move: object #the chosen Move, or None when there are no legal moves
    score: int #centipawns for the side to move; mating in n plies scores CHECKMATE - n
    depth: int #deepest depth that was searched completely; 0 when the time ran out before depth 1 did
    nodes: int #positions visited, the root included
    cutoffs: int #alpha-beta cutoffs (always 0 for random and minimax)
    time_ms: float #wall-clock time of the whole call
    qnodes: int = 0 #how many of the nodes were visited by quiescence search


class SearchTimeout(Exception):
    pass


'''
Counters and clock for one call to choose_move
'''
class SearchStats:
    def __init__(self, heuristics=DEFAULT_HEURISTICS, nodes=None):
        self.nodes = 0
        self.qnodes = 0
        self.cutoffs = 0
        self.heuristics = heuristics #names of the heuristics that are on
        self.quiescence = "quiescence" in heuristics
        self.orderer = MoveOrderer() if "ordering" in heuristics else None
        self.table = PositionTable() if "table" in heuristics else None
        self.pvs = "pvs" in heuristics
        self.nullMove = "null_move" in heuristics
        self.lateMoves = "late_moves" in heuristics
        self.leafPruning = "leaf_pruning" in heuristics
        self.rootBest = None #(move, score) of the best root move so far in the current iteration
        self.deadline = None #perf_counter() value after which the search gives up
        self.mostNodes = UNLIMITED if nodes is None else nodes #the same as a number of positions
        weights = chosen_weights(heuristics)
        self.material = weights.material
        self.tempo = weights.tempo if "tapered" in heuristics else 0

    def visit(self):
        self.nodes += 1
        #a look at the clock costs far less than a node, so every node checks it
        if self.deadline is not None and time.perf_counter() > self.deadline:
            raise SearchTimeout
        if self.nodes > self.mostNodes:
            raise SearchTimeout

    #the static score for the side to move
    def staticScore(self, state):
        return sideToMoveSign(state) * evaluate(state.board, self.heuristics) + self.tempo

    '''
    The moves in the order to search them: the one the table remembers first, then as the orderer sorts them
    '''
    def arrange(self, moves, ply, first=None):
        if self.orderer is not None:
            moves = self.orderer.order(moves, ply)
        if first is not None:
            for i, move in enumerate(moves):
                if move.moveId == first:
                    return [move] + moves[:i] + moves[i + 1:]
        return moves


def sideToMoveSign(state):
    return 1 if state.whiteToMove else -1


def mateScore(ply):
    #the side to move is checkmated, ply half-moves from the root
    return -(CHECKMATE - ply)


class Engine:
    name = ""

    def choose_move(self, state, limits=None):
        raise NotImplementedError


'''
Picks any legal move. The baseline every other engine has to beat.
'''
class RandomEngine(Engine):
    name = "random"

    def choose_move(self, state, limits=None):
        limits = limits or SearchLimits()
        start = time.perf_counter()
        moves = state.getValidMoves()
        rng = random.Random(limits.seed) if limits.seed is not None else random
        move = rng.choice(moves) if moves else None
        score = sideToMoveSign(state) * evaluate(state.board, limits.heuristics) #static score of the current position
        return SearchResult(move, score, 0, 1, 0, (time.perf_counter() - start) * 1000)


'''
Shared driver for the tree searches: fixed depth, or iterative deepening when there is a time limit
'''
class TreeSearchEngine(Engine):

    def choose_move(self, state, limits=None):
        limits = limits or SearchLimits()
        start = time.perf_counter()
        stats = SearchStats(limits.heuristics, limits.nodes)
        rootMoves = state.getValidMoves()
        if limits.seed is not None:
            random.Random(limits.seed).shuffle(rootMoves)

        if not rootMoves: #checkmated or stalemated: nothing to search
            score = mateScore(0) if state.checkMate else STALEMATE
            return SearchResult(None, score, 0, 1, 0, (time.perf_counter() - start) * 1000)

        if limits.time_ms is None and limits.nodes is None:
            depths = [max(1, limits.depth or 1)]
            deadline = None
        else:
            depths = range(1, (limits.depth or MAX_DEPTH) + 1)
            deadline = start + limits.time_ms / 1000 if limits.time_ms is not None else None

        best = None #(move, score, depth) of the deepest finished iteration
        rootPly = len(state.moveLog)
        for depth in depths:
            if best is not None and deadline is not None and time.perf_counter() > deadline:
                break
            stats.deadline = deadline
            stats.rootBest = None
            try:
                move, score = self.searchRoot(state, rootMoves, depth, stats)
            except SearchTimeout:
                while len(state.moveLog) > rootPly: #unwind the moves the aborted search had made
                    state.undoMove()
                #the table puts the last iteration's best move first, so anything found after it is at least as good
                if best is not None and stats.table is not None and stats.rootBest is not None:
                    best = (*stats.rootBest, best[2])
                break
            best = (move, score, depth)
            if abs(score) >= CHECKMATE - MAX_DEPTH: #a forced mate was found; deeper search cannot change it
                break

        if best is None: #not even depth 1 finished
            best = self.bestStaticMove(state, rootMoves, stats)

        state.getValidMoves() #restore the root's mate and draw flags, which undoMove clears
        move, score, depth = best
        return SearchResult(move, score, depth, stats.nodes, stats.cutoffs, (time.perf_counter() - start) * 1000,
                            stats.qnodes)

    '''
    Fallback when the time runs out during depth 1: the move with the best static score right after it.
    Quiescence can make depth 1 very long, so it cannot be allowed to ignore the clock.
    '''
    def bestStaticMove(self, state, moves, stats):
        sign = sideToMoveSign(state)
        bestMove, bestScore = None, -INFINITY
        for move in moves:
            state.makeMove(move)
            score = sign * evaluate(state.board, stats.heuristics)
            state.undoMove()
            if score > bestScore:
                bestMove, bestScore = move, score
        return bestMove, bestScore, 0

    def searchRoot(self, state, moves, depth, stats):
        raise NotImplementedError


'''
Unpruned minimax: a depth-limited depth-first search over every line.
White maximises and black minimises a score from white's point of view.
It is the plain reference engine, so ordering and quiescence do not apply to it.
'''
class MinimaxEngine(TreeSearchEngine):
    name = "minimax"

    def searchRoot(self, state, moves, depth, stats):
        stats.visit()
        maximising = state.whiteToMove
        bestMove, bestScore = None, None
        for move in moves:
            state.makeMove(move)
            score = self.minimax(state, depth - 1, 1, stats)
            state.undoMove()
            if bestScore is None or (score > bestScore if maximising else score < bestScore):
                bestMove, bestScore = move, score
        return bestMove, bestScore if maximising else -bestScore #report it for the side to move

    def minimax(self, state, depth, ply, stats):
        stats.visit()
        moves = state.getValidMoves()
        if not moves: #checkmate or stalemate
            if state.checkMate:
                return sideToMoveSign(state) * mateScore(ply) #mates found sooner score higher
            return STALEMATE
        if state.draw: #repetition, fifty-move rule or insufficient material
            return STALEMATE
        if depth == 0:
            return evaluate(state.board, stats.heuristics)

        if state.whiteToMove:
            best = -INFINITY
            for move in moves:
                state.makeMove(move)
                best = max(best, self.minimax(state, depth - 1, ply + 1, stats))
                state.undoMove()
        else:
            best = INFINITY
            for move in moves:
                state.makeMove(move)
                best = min(best, self.minimax(state, depth - 1, ply + 1, stats))
                state.undoMove()
        return best


'''
Alpha-beta in negamax form: skips lines that cannot change the result.
Same root value as minimax at the same depth, usually from far fewer nodes.
'''
class AlphaBetaEngine(TreeSearchEngine):
    name = "alphabeta"

    def searchRoot(self, state, moves, depth, stats):
        stats.visit()
        alpha = -INFINITY
        bestMove, bestScore = None, -INFINITY
        key = state.positionKeyLog[-1]
        moves = stats.arrange(moves, 0, stats.table.move(key) if stats.table is not None else None)
        for move in moves:
            state.makeMove(move)
            if stats.pvs and bestMove is not None:
                score = -self.alphaBeta(state, depth - 1, 1, -alpha - 1, -alpha, stats)
                if score > alpha:
                    score = -self.alphaBeta(state, depth - 1, 1, -INFINITY, -alpha, stats)
            else:
                score = -self.alphaBeta(state, depth - 1, 1, -INFINITY, -alpha, stats)
            state.undoMove()
            if score > bestScore:
                bestMove, bestScore = move, score
                stats.rootBest = move, score
                alpha = max(alpha, score)
        if stats.table is not None:
            stats.table.store(key, depth, 0, bestScore, EXACT, bestMove.moveId)
        return bestMove, bestScore

    '''
    With "pvs" (principal variation search) the first move gets the full window. The others only have to prove that they
    are not better, which a window of one point does with far fewer nodes; a move that does better is searched again.
    '''
    def alphaBeta(self, state, depth, ply, alpha, beta, stats, nullAllowed=True):
        stats.visit()
        table = stats.table
        if table is not None:
            key = state.positionKeyLog[-1]
            remembered = table.probe(key, depth, ply, alpha, beta)
            #a stored position has legal moves, so only the draw rules, which depend on the game so far, need a look
            if remembered is not None:
                return STALEMATE if state.getDrawReason() else remembered

        inCheck = None #only looked up when something needs it
        if depth == 0 and stats.leafPruning and stats.quiescence:
            inCheck = state.InCheck()
            if not inCheck: #skips the full move list, so a stalemate exactly here goes unseen
                if state.getDrawReason():
                    return STALEMATE
                return self.quiesce(state, None, False, ply, alpha, beta, stats)
        if stats.nullMove and nullAllowed and depth >= NULL_MOVE_DEPTH and -MATE_RANGE < beta < MATE_RANGE:
            inCheck = state.InCheck()
            if not inCheck and self.passingIsEnough(state, depth, ply, beta, stats):
                stats.cutoffs += 1
                return beta
        moves = state.getValidMoves()
        if not moves: #checkmate or stalemate
            return mateScore(ply) if state.checkMate else STALEMATE
        if state.draw: #repetition, fifty-move rule or insufficient material
            return STALEMATE
        if depth == 0:
            if not stats.quiescence:
                return stats.staticScore(state)
            score = self.quiesce(state, moves, state.InCheck(), ply, alpha, beta, stats)
            if table is not None:
                table.store(key, 0, ply, score, LOWER if score >= beta else EXACT if score > alpha else UPPER, None)
            return score

        best, bestMove, startAlpha = -INFINITY, None, alpha
        moves = stats.arrange(moves, ply, table.move(key) if table is not None else None)
        reduceLate = stats.lateMoves and depth >= NULL_MOVE_DEPTH and len(moves) > FULL_DEPTH_MOVES
        if reduceLate:
            reduceLate = not (state.InCheck() if inCheck is None else inCheck)
        for i, move in enumerate(moves):
            state.makeMove(move)
            score = None
            if reduceLate and i >= FULL_DEPTH_MOVES and not move.isCapture and not move.isPawnPromote \
                    and alpha > -MATE_RANGE and not state.InCheck():
                #a late quiet move is rarely the best one: look less deep, and only come back when it surprises
                reduction = 2 if i >= LATE_MOVES and depth > NULL_MOVE_DEPTH else 1
                score = -self.alphaBeta(state, depth - 1 - reduction, ply + 1, -alpha - 1, -alpha, stats)
                if score > alpha:
                    score = None
            if score is None and stats.pvs and bestMove is not None:
                score = -self.alphaBeta(state, depth - 1, ply + 1, -alpha - 1, -alpha, stats)
                if alpha < score < beta:
                    score = None
            if score is None:
                score = -self.alphaBeta(state, depth - 1, ply + 1, -beta, -alpha, stats)
            state.undoMove()
            if score > best:
                best, bestMove = score, move
            if best > alpha:
                alpha = best
            if alpha >= beta:
                stats.cutoffs += 1
                if stats.orderer is not None:
                    stats.orderer.cutoff(move, depth, ply)
                break
        if table is not None:
            bound = LOWER if best >= beta else EXACT if best > startAlpha else UPPER
            table.store(key, depth, ply, best, bound, bestMove.moveId)
        return best

    '''
    Null move: when the side to move is already ahead of beta and stays there after giving the opponent a free move,
    a real move will do at least as well. Not true with only king and pawns, where having to move can lose the game.
    '''
    def passingIsEnough(self, state, depth, ply, beta, stats):
        if stats.staticScore(state) < beta or not state.hasPieces() \
                or state.getDrawReason():
            return False
        state.makeNullMove()
        score = -self.alphaBeta(state, max(0, depth - 1 - NULL_MOVE_REDUCTION), ply + 1, -beta, -beta + 1, stats, False)
        state.undoMove()
        return score >= beta

    '''
    Quiescence: at depth 0, keeps playing captures and queen promotions until the position is quiet.
    The side to move may stop at any point and take the static score, unless it is in check: then it tries every move.
    moves are the legal moves when in check, otherwise any list that holds all legal captures and promotions, or None
    to find them here, after the static score had its chance to end the search.
    With "leaf_pruning", captures that cannot reach alpha even with a good square on top are skipped.
    '''
    def quiesce(self, state, moves, inCheck, ply, alpha, beta, stats):
        best = -INFINITY
        if not inCheck:
            best = stats.staticScore(state)
            if best >= beta:
                stats.cutoffs += 1
                return best
            static = best
            alpha = max(alpha, best)
            moves = [move for move in (state.getCaptureMoves() if moves is None else moves)
                     if (move.promotionChoice == "Q" if move.isPawnPromote else move.isCapture)]
        skipHopeless = stats.leafPruning and not inCheck and alpha > -MATE_RANGE
        for move in stats.arrange(moves, ply):
            if skipHopeless and not move.isPawnPromote:
                most = static + stats.material[move.pieceCaptured[1]] + LEAF_MARGIN
                if most <= alpha:
                    best = max(best, most)
                    continue
            state.makeMove(move)
            score = -self.quiesceNode(state, ply + 1, -beta, -alpha, stats)
            state.undoMove()
            best = max(best, score)
            alpha = max(alpha, best)
            if alpha >= beta:
                stats.cutoffs += 1
                break
        return best

    def quiesceNode(self, state, ply, alpha, beta, stats):
        stats.visit()
        stats.qnodes += 1
        inCheck = state.InCheck()
        if inCheck:
            moves = state.getValidMoves()
            if not moves:
                return mateScore(ply)
            if state.draw:
                return STALEMATE
        elif state.insufficientMaterial():
            return STALEMATE
        else:
            moves = None #a stalemate here goes unseen: checking for it costs too much
        return self.quiesce(state, moves, inCheck, ply, alpha, beta, stats)


'''
The strongest engine: fast.py behind the same interface as the others
'''
class FastEngine(Engine):
    name = "fast"

    def choose_move(self, state, limits=None):
        limits = limits or SearchLimits()
        start = time.perf_counter()
        moves = {}
        for move in state.getValidMoves():
            if move.promotionChoice == "Q": #it never picks another piece
                moves[(move.startRow * 8 + move.startCol) << 6 | move.endRow * 8 + move.endCol] = move
        if not moves: #checkmated or stalemated: nothing to search
            score = mateScore(0) if state.checkMate else STALEMATE
            return SearchResult(None, score, 0, 1, 0, (time.perf_counter() - start) * 1000)
        order = list(moves)
        if limits.seed is not None:
            random.Random(limits.seed).shuffle(order)
        limited = limits.time_ms is not None or limits.nodes is not None
        found = think(state, order, limits.heuristics, limits.depth if limited else max(1, limits.depth or 1),
                      None if limits.time_ms is None else start + limits.time_ms / 1000, limits.nodes)
        best, score, depth, nodes, captureNodes, cutoffs = found
        state.getValidMoves() #restore the mate and draw flags
        return SearchResult(moves[best], score, depth, nodes + captureNodes, cutoffs, (time.perf_counter() - start) * 1000,
                            captureNodes)


ENGINES = {engine.name: engine for engine in (RandomEngine(), MinimaxEngine(), AlphaBetaEngine(), FastEngine())}


def get_engine(name):
    if name not in ENGINES:
        raise ValueError("unknown engine %r, pick one of %s" % (name, ", ".join(ENGINES)))
    return ENGINES[name]


def choose_move(state, limits=None, engine="alphabeta"):
    return get_engine(engine).choose_move(state, limits)
