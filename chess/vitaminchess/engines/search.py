#Search: every engine picks a move through one interface, choose_move(state, limits) -> SearchResult
#Scores are centipawns from the point of view of the side to move (positive is good for whoever moves).
#There is no module-level search state: each call keeps its own counters, clock and best move.
import random
import time
from dataclasses import dataclass
from typing import Optional

from vitaminchess.engines.ordering import MoveOrderer
from vitaminchess.eval.evaluation import CHECKMATE, STALEMATE, evaluate
from vitaminchess.heuristics import DEFAULT_HEURISTICS

MAX_DEPTH = 64 #deepest iterative deepening will go when only a time limit is given
INFINITY = CHECKMATE + 1 #outside every real score


@dataclass(frozen=True)
class SearchLimits:
    depth: Optional[int] = 3 #plies to search; with time_ms it is the deepest depth to try (None = no cap)
    time_ms: Optional[int] = None #time limit; when set, iterative deepening runs depth 1, 2, ... until it runs out
    seed: Optional[int] = None #shuffles the root moves (or the random engine's pick) reproducibly; None = no shuffle
    heuristics: frozenset = DEFAULT_HEURISTICS #names of the heuristics that are switched on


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
    def __init__(self, heuristics=DEFAULT_HEURISTICS):
        self.nodes = 0
        self.qnodes = 0
        self.cutoffs = 0
        self.heuristics = heuristics #names of the heuristics that are on
        self.quiescence = "quiescence" in heuristics
        self.orderer = MoveOrderer() if "ordering" in heuristics else None
        self.deadline = None #perf_counter() value after which the search gives up

    def visit(self):
        self.nodes += 1
        #a look at the clock costs far less than a node, so every node checks it
        if self.deadline is not None and time.perf_counter() > self.deadline:
            raise SearchTimeout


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
        stats = SearchStats(limits.heuristics)
        rootMoves = state.getValidMoves()
        if limits.seed is not None:
            random.Random(limits.seed).shuffle(rootMoves)

        if not rootMoves: #checkmated or stalemated: nothing to search
            score = mateScore(0) if state.checkMate else STALEMATE
            return SearchResult(None, score, 0, 1, 0, (time.perf_counter() - start) * 1000)

        if limits.time_ms is None:
            depths = [max(1, limits.depth or 1)]
            deadline = None
        else:
            depths = range(1, (limits.depth or MAX_DEPTH) + 1)
            deadline = start + limits.time_ms / 1000

        best = None #(move, score, depth) of the deepest finished iteration
        rootPly = len(state.moveLog)
        for depth in depths:
            if best is not None and deadline is not None and time.perf_counter() > deadline:
                break
            stats.deadline = deadline
            try:
                move, score = self.searchRoot(state, rootMoves, depth, stats)
            except SearchTimeout:
                while len(state.moveLog) > rootPly: #unwind the moves the aborted search had made
                    state.undoMove()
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
        if stats.orderer is not None:
            moves = stats.orderer.order(moves, 0)
        for move in moves:
            state.makeMove(move)
            score = -self.alphaBeta(state, depth - 1, 1, -INFINITY, -alpha, stats)
            state.undoMove()
            if score > bestScore:
                bestMove, bestScore = move, score
                alpha = max(alpha, score)
        return bestMove, bestScore

    def alphaBeta(self, state, depth, ply, alpha, beta, stats):
        stats.visit()
        moves = state.getValidMoves()
        if not moves: #checkmate or stalemate
            return mateScore(ply) if state.checkMate else STALEMATE
        if state.draw: #repetition, fifty-move rule or insufficient material
            return STALEMATE
        if depth == 0:
            if stats.quiescence:
                return self.quiesce(state, moves, state.InCheck(), ply, alpha, beta, stats)
            return sideToMoveSign(state) * evaluate(state.board, stats.heuristics)

        best = -INFINITY
        if stats.orderer is not None:
            moves = stats.orderer.order(moves, ply)
        for move in moves:
            state.makeMove(move)
            score = -self.alphaBeta(state, depth - 1, ply + 1, -beta, -alpha, stats)
            state.undoMove()
            if score > best:
                best = score
            if best > alpha:
                alpha = best
            if alpha >= beta:
                stats.cutoffs += 1
                if stats.orderer is not None:
                    stats.orderer.cutoff(move, depth, ply)
                break
        return best

    '''
    Quiescence: at depth 0, keeps playing captures and queen promotions until the position is quiet.
    The side to move may stop at any point and take the static score, unless it is in check: then it tries every move.
    moves are the legal moves when in check, otherwise any list that holds all legal captures and promotions.
    '''
    def quiesce(self, state, moves, inCheck, ply, alpha, beta, stats):
        best = -INFINITY
        if not inCheck:
            best = sideToMoveSign(state) * evaluate(state.board, stats.heuristics)
            if best >= beta:
                stats.cutoffs += 1
                return best
            alpha = max(alpha, best)
            moves = [move for move in moves
                     if (move.promotionChoice == "Q" if move.isPawnPromote else move.isCapture)]
        if stats.orderer is not None:
            moves = stats.orderer.order(moves, ply)
        for move in moves:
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
            moves = state.getCaptureMoves() #a stalemate here goes unseen: checking for it costs too much
        return self.quiesce(state, moves, inCheck, ply, alpha, beta, stats)


ENGINES = {engine.name: engine for engine in (RandomEngine(), MinimaxEngine(), AlphaBetaEngine())}


def get_engine(name):
    if name not in ENGINES:
        raise ValueError("unknown engine %r, pick one of %s" % (name, ", ".join(ENGINES)))
    return ENGINES[name]


def choose_move(state, limits=None, engine="alphabeta"):
    return get_engine(engine).choose_move(state, limits)
