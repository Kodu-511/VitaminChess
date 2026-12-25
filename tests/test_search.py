from vitaminchess.core.ChessEngine import GameState
from vitaminchess.engines.search import CHECKMATE, SearchLimits, choose_move

ENGINES = ("minimax", "alphabeta", "fast")


def best_move(fen, seed, engine="alphabeta", depth=3):
    gs = GameState(fen)
    return gs, choose_move(gs, SearchLimits(depth=depth, seed=seed), engine).move


# Hall of Shame #1: a stalemate is a draw, not a win
def test_stalemated_root_scores_zero():
    gs = GameState("k7/2Q5/1K6/8/8/8/8/8 b - - 0 1")  # black is stalemated
    for engine in ENGINES:
        result = choose_move(gs, SearchLimits(depth=2), engine)
        assert result.move is None and result.score == 0


def test_engine_mates_instead_of_stalemating():
    fen = "k7/8/1K6/8/8/8/8/2Q5 w - - 0 1"  # Qc7 stalemates, Qc8 mates
    for engine in ENGINES:
        for seed in range(8):
            gs, move = best_move(fen, seed, engine)
            gs.makeMove(move)
            gs.getValidMoves()
            assert not gs.staleMate, "%s seed %d played %s" % (engine, seed, move.getChessNotation())


# Hall of Shame #2: when every move loses, still return a legal move
def test_engine_returns_a_move_when_every_move_loses():
    fen = "7k/8/6K1/8/8/8/8/R7 b - - 0 1"  # Kg8 is forced, then Ra8 mates
    for engine in ENGINES:
        for seed in range(4):
            gs, move = best_move(fen, seed, engine)
            assert move is not None
            assert move in gs.getValidMoves()


def test_engine_prefers_the_fastest_mate():
    fen = "k7/8/1K6/8/8/8/8/2Q5 w - - 0 1"  # Qc8 mates now, other moves mate later
    for engine in ENGINES:
        for seed in range(8):
            gs, move = best_move(fen, seed, engine)
            gs.makeMove(move)
            gs.getValidMoves()
            assert gs.checkMate, "%s seed %d played %s" % (engine, seed, move.getChessNotation())


def test_mate_scores_include_distance():
    for engine in ENGINES:
        gs = GameState("k7/8/1K6/8/8/8/8/2Q5 w - - 0 1")
        assert choose_move(gs, SearchLimits(depth=3), engine).score == CHECKMATE - 1


def test_checkmated_root_scores_as_lost():
    gs = GameState("rnbqkbnr/ppppp2p/5p2/6pQ/4P3/8/PPPP1PPP/RNB1KBNR b KQkq - 1 3")  # black is mated
    for engine in ENGINES:
        result = choose_move(gs, SearchLimits(depth=2), engine)
        assert result.move is None and result.score == -CHECKMATE


def test_drawn_positions_score_zero_inside_search():
    gs = GameState("4k3/8/8/8/8/8/8/2B1K3 w - - 0 1")  # a lone bishop cannot win
    for engine in ENGINES:
        assert choose_move(gs, SearchLimits(depth=2), engine).score == 0
