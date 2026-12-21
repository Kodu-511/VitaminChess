from vitaminchess.core.ChessEngine import Move


def sq(name):
    """'e4' -> (row, col)"""
    return Move.ranksToRows[name[1]], Move.filesToCols[name[0]]


def find_move(gs, uci):
    """Returns the legal move for a UCI string like 'e2e4' or 'a7a8n', or None."""
    start, end = sq(uci[:2]), sq(uci[2:4])
    promo = uci[4:].upper() or None
    for move in gs.getValidMoves():
        if (move.startRow, move.startCol) == start and (move.endRow, move.endCol) == end:
            if promo is None or getattr(move, "promotionChoice", "Q") == promo:
                return move
    return None


def play(gs, *ucis):
    for uci in ucis:
        move = find_move(gs, uci)
        assert move is not None, uci + " is not legal in " + gs.getFen()
        gs.makeMove(move)
