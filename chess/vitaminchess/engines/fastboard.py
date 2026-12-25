#The board of the fast engine (fast.py): the same rules as core/ChessEngine.py, laid out for speed instead of for reading.
#- Squares are 0 to 63, row * 8 + col, so 0 is a8 and 63 is h1.
#- Pieces are numbers: 1 to 6 for white's pawn, knight, bishop, rook, queen and king, 9 to 14 for black's, 0 for an empty square.
#  A side is 0 (white) or 8 (black), so side + kind is a piece and side ^ 8 is the other side.
#- `sets` has a set of squares for every piece, and at 0 and 8 everything white and black has. A set is one whole number with
#  bit 1 << square on for each of its squares, so one "and" finds every enemy a rook attacks.
#- A move is start << 6 | end. Castling, en passant and promotion (always to a queen) follow from the piece that moves.
#tests/test_fast.py compares its moves, position by position, with core/ChessEngine.py.
import random

from vitaminchess.eval.pieces import BISHOP, KING_ZONE, KNIGHT_SQUARES, ROOK

KINDS = "-pNBRQK"
CODES = {"--": 0, **{colour + kind: side + number for colour, side in (("w", 0), ("b", 8))
                     for number, kind in enumerate(KINDS) if number}}
ROOK_LINES = [(table.mask, table) for table in ROOK]
BISHOP_LINES = [(table.mask, table) for table in BISHOP]
KING_SQUARES = [zone & ~(1 << square) for square, zone in enumerate(KING_ZONE)]
QUEEN_REACH = [ROOK[square][0] | BISHOP[square][0] for square in range(64)] #on an empty board

FILE_A = sum(1 << row * 8 for row in range(8))
NOT_A, NOT_H = ~FILE_A & (1 << 64) - 1, ~(FILE_A << 7) & (1 << 64) - 1
ROW = [0xFF << row * 8 for row in range(8)]
LAST_ROWS = ROW[0] | ROW[7]
#the squares a pawn of that side attacks from each square
PAWN_HITS = {0: [(1 << s & NOT_A) >> 9 | (1 << s & NOT_H) >> 7 for s in range(64)],
             8: [((1 << s & NOT_A) << 7 | (1 << s & NOT_H) << 9) & (1 << 64) - 1 for s in range(64)]}

#castling rights are bits: white short 1, white long 2, black short 4, black long 8. A move keeps the rights that are left
#after "and" with the numbers of its two squares.
RIGHTS_KEPT = [15] * 64
for _square, _lost in ((63, 1), (56, 2), (60, 3), (7, 4), (0, 8), (4, 12)):
    RIGHTS_KEPT[_square] = 15 & ~_lost
#side -> (right, squares that must be empty, squares that must not be attacked, king's move, rook's start, rook's end)
CASTLES = {side: ((1 if side == 0 else 4, 3 << home + 5, (home + 5, home + 6), home + 4 << 6 | home + 6, home + 7, home + 5),
                  (2 if side == 0 else 8, 7 << home + 1, (home + 3, home + 2), home + 4 << 6 | home + 2, home, home + 3))
           for side, home in ((0, 56), (8, 0))}
ROOK_JUMP = {move: (rookFrom, rookTo) for castles in CASTLES.values() for _, _, _, move, rookFrom, rookTo in castles}

_random = random.Random(2008) #fixed seed: the keys are the same in every run
#60 bits and not 64: Python stores a whole number in blocks of 30 bits, so these are handled faster
PIECE_KEYS = [0 if number >> 6 & 7 in (0, 7) else _random.getrandbits(60) for number in range(1024)] #by piece << 6 | square
RIGHTS_KEYS = [_random.getrandbits(60) for _ in range(16)]
PASSANT_KEYS = [0] + [_random.getrandbits(60) for _ in range(63)]
TURN_KEY = _random.getrandbits(60)
PROMOTED, PASSANT = 16, 32
#the order to try captures in: the most valuable victim first, and of those the cheapest attacker (up to 5 more)
TAKE = [8, 8, 16, 24, 32, 40, 1000, 0] * 2 #en passant finds an empty square
PROMOTION_ORDER = 45
KING_TAKEN = 1000 << 12 #entries from here on take the king, so the move before was not legal
PHASE = [0, 0, 1, 1, 2, 4, 0, 0] * 2 #how much each piece counts towards the middlegame, 24 for all of them


'''
The squares of a set, as a tuple. The same sets come back all the time, so the answers are remembered.
'''
class SquaresOf(dict):
    MOST = 300000

    def __missing__(self, squares):
        found, rest = [], squares
        while rest:
            low = rest & -rest
            found.append(low.bit_length() - 1)
            rest ^= low
        if len(self) >= self.MOST:
            self.clear()
        found = self[squares] = tuple(found)
        return found


SQUARES = SquaresOf()


class FastBoard:
    '''
    Copies the position of a GameState. The score of the position is kept up to date by the moves: `evaluator` gives the
    tables for that (fasteval.py).
    '''
    def __init__(self, state, evaluator):
        self.evaluator = evaluator
        self.pieces = [CODES[piece] for row in state.board for piece in row]
        self.sets = [0] * 16
        for square, piece in enumerate(self.pieces):
            if piece:
                self.sets[piece] |= 1 << square
                self.sets[piece & 8] |= 1 << square
        self.kings = [0] * 9 #where the king of side 0 and side 8 is
        for side, (row, col) in ((0, state.whiteKingLocation), (8, state.blackKingLocation)):
            self.kings[side] = row * 8 + col
        side = 0 if state.whiteToMove else 8
        rights = state.currentCastlingRight
        flags = rights.wks + 2 * rights.wqs + 4 * rights.bks + 8 * rights.bqs
        if state.enPassantPossible:
            row, col = state.enPassantPossible
            square = row * 8 + col
            if PAWN_HITS[side ^ 8][square] & self.sets[side + 1]:
                flags |= square << 4
        shape = evaluator.shape(self.sets, self.kings, self.pieces)
        #everything about the position that push() hands on: key, score, phase, flags, half moves since a capture or pawn
        #move, and the shape. flags is the castling rights, plus the en passant square << 4 when a pawn can take there.
        self.start = (self.key(side, flags), evaluator.total(self.sets, self.pieces, shape),
                      sum(PHASE[piece] for piece in self.pieces), flags, state.halfmoveClock, shape)
        self.side = side

    def key(self, side, flags):
        key = RIGHTS_KEYS[flags & 15] ^ PASSANT_KEYS[flags >> 4] ^ (TURN_KEY if side else 0)
        for square, piece in enumerate(self.pieces):
            key ^= PIECE_KEYS[piece << 6 | square]
        return key

    '''
    Whether the other side attacks this square of `side`
    '''
    def attacked(self, square, side):
        sets = self.sets
        enemy = side ^ 8
        if KNIGHT_SQUARES[square] & sets[enemy | 2] or PAWN_HITS[side][square] & sets[enemy | 1] \
                or KING_SQUARES[square] & sets[enemy | 6]:
            return True
        queens = sets[enemy | 5]
        if QUEEN_REACH[square] & (sets[enemy | 4] | sets[enemy | 3] | queens):
            taken = sets[0] | sets[8]
            mask, lines = ROOK_LINES[square]
            if lines[taken & mask] & (sets[enemy | 4] | queens):
                return True
            mask, lines = BISHOP_LINES[square]
            return lines[taken & mask] & (sets[enemy | 3] | queens) != 0
        return False

    '''
    Plays a move of `side`. Returns what pop() needs, and the new key, score, phase, flags, half moves and shape.
    What pop() needs is the captured piece, plus PROMOTED or PASSANT for those moves.
    The move may leave the king in check: the caller has to look.
    '''
    def push(self, move, side, key, score, phase, flags, quietMoves, shape):
        pieces, sets = self.pieces, self.sets
        start, end = move >> 6, move & 63
        piece, captured = pieces[start], pieces[end]
        table = shape[1]
        placeStart, placeEnd = piece << 6 | start, piece << 6 | end
        both = 1 << start | 1 << end
        sets[piece] ^= both
        sets[side] ^= both
        pieces[start] = 0
        pieces[end] = piece
        key ^= PIECE_KEYS[placeStart] ^ PIECE_KEYS[placeEnd] ^ TURN_KEY
        score += table[placeEnd] - table[placeStart]
        quietMoves += 1
        if captured:
            bit = 1 << end
            sets[captured] ^= bit
            sets[side ^ 8] ^= bit
            key ^= PIECE_KEYS[captured << 6 | end]
            score -= table[captured << 6 | end]
            phase -= PHASE[captured]
            quietMoves = 0
        newFlags = flags & 15
        if newFlags:
            newFlags &= RIGHTS_KEPT[start] & RIGHTS_KEPT[end]
            if newFlags != flags & 15:
                key ^= RIGHTS_KEYS[newFlags] ^ RIGHTS_KEYS[flags & 15]
        if flags > 15:
            key ^= PASSANT_KEYS[flags >> 4]
        kind = piece & 7
        if kind == 1:
            quietMoves = 0
            if end - start == 16 or start - end == 16:
                middle = start + end >> 1
                if PAWN_HITS[side][middle] & sets[side ^ 9]:
                    newFlags |= middle << 4
                    key ^= PASSANT_KEYS[middle]
            elif flags > 15 and end == flags >> 4:
                taken = end + 8 if side == 0 else end - 8
                captured = side ^ 9 | PASSANT
                pieces[taken] = 0
                sets[side ^ 9] ^= 1 << taken
                sets[side ^ 8] ^= 1 << taken
                key ^= PIECE_KEYS[(side ^ 9) << 6 | taken]
                score -= table[(side ^ 9) << 6 | taken]
            elif 1 << end & LAST_ROWS:
                queen = side | 5
                pieces[end] = queen
                sets[piece] ^= 1 << end
                sets[queen] ^= 1 << end
                key ^= PIECE_KEYS[placeEnd] ^ PIECE_KEYS[queen << 6 | end]
                score += table[queen << 6 | end] - table[placeEnd]
                phase += 4
                captured |= PROMOTED
        elif kind == 6:
            self.kings[side] = end
            if move in ROOK_JUMP:
                rookFrom, rookTo = ROOK_JUMP[move]
                rook = side | 4
                pieces[rookFrom], pieces[rookTo] = 0, rook
                both = 1 << rookFrom | 1 << rookTo
                sets[rook] ^= both
                sets[side] ^= both
                key ^= PIECE_KEYS[rook << 6 | rookFrom] ^ PIECE_KEYS[rook << 6 | rookTo]
                score += table[rook << 6 | rookTo] - table[rook << 6 | rookFrom]
        if kind in self.evaluator.shaping or captured & 7 == 1:
            newShape = self.evaluator.shape(sets, self.kings, pieces, shape)
            if newShape[1] is not table: #other tables: everything counts differently
                score = self.evaluator.total(sets, pieces, newShape)
            shape = newShape
        return captured, key, score, phase, newFlags, quietMoves, shape

    '''
    Takes a move back. undo is what push() returned first.
    '''
    def pop(self, move, side, undo):
        pieces, sets = self.pieces, self.sets
        start, end = move >> 6, move & 63
        piece = pieces[end]
        if undo & PROMOTED:
            sets[piece] ^= 1 << end
            piece = side | 1
            sets[piece] ^= 1 << end
        both = 1 << start | 1 << end
        sets[piece] ^= both
        sets[side] ^= both
        pieces[start] = piece
        captured = undo & 15
        if undo & PASSANT:
            pieces[end] = 0
            end = end + 8 if side == 0 else end - 8
        pieces[end] = captured
        if captured:
            sets[captured] ^= 1 << end
            sets[side ^ 8] ^= 1 << end
        if piece & 7 == 6:
            self.kings[side] = start
            if move in ROOK_JUMP:
                rookFrom, rookTo = ROOK_JUMP[move]
                rook = side | 4
                pieces[rookFrom], pieces[rookTo] = rook, 0
                both = 1 << rookFrom | 1 << rookTo
                sets[rook] ^= both
                sets[side] ^= both

    '''
    Captures and promotions of `side` as two sorted lists: the ones to try first, and the ones where a piece takes something
    cheaper that a pawn guards. Every entry is a number to sort by << 12 | move. targets are the squares worth capturing on.
    '''
    def captures(self, side, targets, passant=0):
        pieces, sets = self.pieces, self.sets
        enemy = side ^ 8
        taken = sets[0] | sets[8]
        found, bad = [], []
        pawns = sets[side | 1]
        enemyPawns = sets[enemy | 1]
        if side:
            low, high, lowStep, highStep = (pawns & NOT_A) << 7, (pawns & NOT_H) << 9, 7, 9
            guarded = (enemyPawns & NOT_A) >> 9 | (enemyPawns & NOT_H) >> 7
            promoting = pawns & ROW[6]
            pushed = promoting << 8 & ~taken if promoting else 0
        else:
            low, high, lowStep, highStep = (pawns & NOT_A) >> 9, (pawns & NOT_H) >> 7, -9, -7
            guarded = (enemyPawns & NOT_A) << 7 | (enemyPawns & NOT_H) << 9
            promoting = pawns & ROW[1]
            pushed = promoting >> 8 & ~taken if promoting else 0
        forPawns = targets | passant
        if low & forPawns:
            for end in SQUARES[low & forPawns]:
                found.append(TAKE[pieces[end]] + 5 << 12 | end - lowStep << 6 | end)
        if high & forPawns:
            for end in SQUARES[high & forPawns]:
                found.append(TAKE[pieces[end]] + 5 << 12 | end - highStep << 6 | end)
        if pushed:
            for end in SQUARES[pushed]:
                found.append(PROMOTION_ORDER << 12 | (end - 8 if side else end + 8) << 6 | end)

        cheap = guarded & enemyPawns
        for start in SQUARES[sets[side | 2]]:
            hits = KNIGHT_SQUARES[start] & targets
            if hits:
                for end in SQUARES[hits]:
                    (bad if cheap >> end & 1 else found).append(TAKE[pieces[end]] + 4 << 12 | start << 6 | end)
        for start in SQUARES[sets[side | 3]]:
            mask, lines = BISHOP_LINES[start]
            hits = lines[taken & mask] & targets
            if hits:
                for end in SQUARES[hits]:
                    (bad if cheap >> end & 1 else found).append(TAKE[pieces[end]] + 3 << 12 | start << 6 | end)
        cheap |= guarded & (sets[enemy | 2] | sets[enemy | 3])
        for start in SQUARES[sets[side | 4]]:
            mask, lines = ROOK_LINES[start]
            hits = lines[taken & mask] & targets
            if hits:
                for end in SQUARES[hits]:
                    (bad if cheap >> end & 1 else found).append(TAKE[pieces[end]] + 2 << 12 | start << 6 | end)
        cheap |= guarded & sets[enemy | 4]
        for start in SQUARES[sets[side | 5]]:
            mask, lines = ROOK_LINES[start]
            hits = lines[taken & mask]
            mask, lines = BISHOP_LINES[start]
            hits = (hits | lines[taken & mask]) & targets
            if hits:
                for end in SQUARES[hits]:
                    (bad if cheap >> end & 1 else found).append(TAKE[pieces[end]] + 1 << 12 | start << 6 | end)
        start = self.kings[side]
        hits = KING_SQUARES[start] & targets
        if hits:
            for end in SQUARES[hits]:
                (bad if guarded >> end & 1 else found).append(TAKE[pieces[end]] << 12 | start << 6 | end)
        if len(found) > 1:
            found.sort(reverse=True)
        return found, bad

    '''
    The other moves, each as history[piece << 6 | end] << 12 | move, best first. A move may leave the king in check.
    '''
    def quiets(self, side, flags, inCheck, history):
        sets = self.sets
        taken = sets[0] | sets[8]
        empty = ~taken
        found = []
        pawns = sets[side | 1]
        place = (side | 1) << 6
        if side:
            one = pawns << 8 & empty & ~ROW[7]
            for end in SQUARES[one]:
                found.append(history[place | end] << 12 | end - 8 << 6 | end)
            for end in SQUARES[(one & ROW[2]) << 8 & empty]:
                found.append(history[place | end] << 12 | end - 16 << 6 | end)
        else:
            one = pawns >> 8 & empty & ~ROW[0]
            for end in SQUARES[one]:
                found.append(history[place | end] << 12 | end + 8 << 6 | end)
            for end in SQUARES[(one & ROW[5]) >> 8 & empty]:
                found.append(history[place | end] << 12 | end + 16 << 6 | end)
        place += 64
        for start in SQUARES[sets[side | 2]]:
            for end in SQUARES[KNIGHT_SQUARES[start] & empty]:
                found.append(history[place | end] << 12 | start << 6 | end)
        place += 64
        for start in SQUARES[sets[side | 3]]:
            mask, lines = BISHOP_LINES[start]
            for end in SQUARES[lines[taken & mask] & empty]:
                found.append(history[place | end] << 12 | start << 6 | end)
        place += 64
        for start in SQUARES[sets[side | 4]]:
            mask, lines = ROOK_LINES[start]
            for end in SQUARES[lines[taken & mask] & empty]:
                found.append(history[place | end] << 12 | start << 6 | end)
        place += 64
        for start in SQUARES[sets[side | 5]]:
            mask, lines = ROOK_LINES[start]
            hits = lines[taken & mask]
            mask, lines = BISHOP_LINES[start]
            for end in SQUARES[(hits | lines[taken & mask]) & empty]:
                found.append(history[place | end] << 12 | start << 6 | end)
        place += 64
        start = self.kings[side]
        for end in SQUARES[KING_SQUARES[start] & empty]:
            found.append(history[place | end] << 12 | start << 6 | end)
        if flags & (12 if side else 3) and not inCheck:
            for right, between, safe, move, _, _ in CASTLES[side]:
                if flags & right and not taken & between and not self.attacked(safe[0], side) \
                        and not self.attacked(safe[1], side):
                    found.append(history[place | move & 63] << 12 | move)
        found.sort(reverse=True)
        return found


'''
Counts the leaf nodes of the legal move tree, like perft() in core/ChessEngine.py. A promotion counts once, not four times.
'''
def fast_perft(board, depth, side=None, start=None):
    if start is None:
        side, start = board.side, board.start
    if depth == 0:
        return 1
    key, score, phase, flags, quietMoves, shape = start
    passant = 1 << (flags >> 4) if flags > 15 else 0
    inCheck = board.attacked(board.kings[side], side)
    found, bad = board.captures(side, board.sets[side ^ 8], passant)
    nodes = 0
    for entry in found + bad + board.quiets(side, flags, inCheck, [0] * 1024):
        undo, *after = board.push(entry & 4095, side, *start)
        if not board.attacked(board.kings[side], side):
            nodes += fast_perft(board, depth - 1, side ^ 8, after)
        board.pop(entry & 4095, side, undo)
    return nodes
