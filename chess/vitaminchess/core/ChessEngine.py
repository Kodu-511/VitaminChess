#This Program is responsible for storing all the information regarding current position
#It will also determine the current Valid moves
#It will also keep a move log

import random

STARTING_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

#Lookup tables, indexed [row][col], so move generation never has to test for the edge of the board
KNIGHT_STEPS = ((-2, 1), (2, 1), (-2, -1), (2, -1), (1, -2), (1, 2), (-1, 2), (-1, -2))
KING_STEPS = ((1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1), (0, -1), (0, 1))
ROOK_STEPS = ((-1, 0), (1, 0), (0, -1), (0, 1))
BISHOP_STEPS = ((1, 1), (1, -1), (-1, 1), (-1, -1))


'''
The squares each step leads to, up to `reach` times in a row: one tuple of (row, col) per step, empty ones left out
'''
def buildRays(steps, reach):
    table = []
    for r in range(8):
        table.append([])
        for c in range(8):
            rays = (tuple((r + dr * i, c + dc * i) for i in range(1, reach + 1)
                          if 0 <= r + dr * i <= 7 and 0 <= c + dc * i <= 7) for dr, dc in steps)
            table[r].append(tuple(ray for ray in rays if ray))
    return table


def buildTargets(steps):
    return [[tuple(ray[0] for ray in rays) for rays in row] for row in buildRays(steps, 1)]


KNIGHT_TARGETS = buildTargets(KNIGHT_STEPS)
KING_TARGETS = buildTargets(KING_STEPS)
ROOK_RAYS = buildRays(ROOK_STEPS, 7)
BISHOP_RAYS = buildRays(BISHOP_STEPS, 7)
PAWN_ATTACKERS = {'b': buildTargets(((-1, -1), (-1, 1))), #where an enemy pawn of this color would attack the square from
                  'w': buildTargets(((1, -1), (1, 1)))}

#Zobrist keys: a position's key is the xor of one random number per feature, so a move only changes a few of them
_random = random.Random(2005) #fixed seed: the keys are the same in every run
PIECE_KEYS = {color + kind: [[_random.getrandbits(64) for _ in range(8)] for _ in range(8)]
              for color in 'wb' for kind in 'pNBRQK'}
BLACK_TO_MOVE_KEY = _random.getrandbits(64)
CASTLE_KEYS = [_random.getrandbits(64) for _ in range(4)] #wks, bks, wqs, bqs
EN_PASSANT_KEYS = [_random.getrandbits(64) for _ in range(8)] #by file
SLIDER_RAYS = {'R': (ROOK_RAYS,), 'B': (BISHOP_RAYS,), 'Q': (BISHOP_RAYS, ROOK_RAYS)}
CASTLE_CORNERS = frozenset({(7, 0), (7, 7), (0, 0), (0, 7)})


class GameState():
    def __init__(self, fen=None):
        #chess board is 8x8, each element in the list has 2 charas
     #first one represents color of the piece, second one represents the piece
        #"--" represents an empty space with no piece
        self.board = [
            ["bR", "bN", "bB", "bQ", "bK", "bB", "bN", "bR"],
            ["bp", "bp", "bp", "bp", "bp", "bp", "bp", "bp"],
            ["--", "--", "--", "--", "--", "--", "--", "--"],
            ["--", "--", "--", "--", "--", "--", "--", "--"],
            ["--", "--", "--", "--", "--", "--", "--", "--"],
            ["--", "--", "--", "--", "--", "--", "--", "--"],
            ["wp", "wp", "wp", "wp", "wp", "wp", "wp", "wp"],
            ["wR", "wN", "wB", "wQ", "wK", "wB", "wN", "wR"]]

        self.moveFunctions = {'p': self.getPawnMoves, 'R':self.getRookMoves, 'N': self.getKnightMoves,
                              'B': self.getBishopMoves, 'Q':self.getQueenMoves, 'K': self.getKingMoves}

        self.whiteToMove = True
        self.moveLog = []
        self.whiteKingLocation = (7, 4)
        self.blackKingLocation = (0, 4)
        self.checkMate = False
        self.staleMate = False
        self.enPassantPossible = ()
        self.enPassantPossibleLog = [self.enPassantPossible]
        self.currentCastlingRight = CastleRights(True, True, True, True)
        self.castleRightsLog = [self.currentCastlingRight]
        self.halfmoveClock = 0 #half moves since the last capture or pawn move
        self.fullmoveNumber = 1
        self.draw = False
        self.drawReason = ""
        if fen is not None:
            self.loadFen(fen)
        else:
            self.resetHistory()

    '''
    Starts the draw counters from the current position
    '''
    def resetHistory(self):
        self.halfmoveClockLog = []
        key = self.positionKey()
        self.positionKeyLog = [key]
        self.positionCounts = {key: 1} #how often each position has been seen, for threefold repetition
        self.draw = False
        self.drawReason = ""

    '''
    Sets up the board from a FEN string
    '''
    def loadFen(self, fen):
        fields = fen.split()
        if len(fields) < 4:
            raise ValueError("FEN needs at least 4 fields: " + fen)
        rows = fields[0].split('/')
        if len(rows) != 8:
            raise ValueError("FEN board needs 8 ranks: " + fen)
        board = []
        for r, rowText in enumerate(rows):
            row = []
            for ch in rowText:
                if ch.isdigit():
                    row.extend(["--"] * int(ch))
                elif ch.lower() in "pnbrqk":
                    color = 'w' if ch.isupper() else 'b'
                    piece = 'p' if ch.lower() == 'p' else ch.upper()
                    row.append(color + piece)
                    if piece == 'K':
                        if color == 'w':
                            self.whiteKingLocation = (r, len(row) - 1)
                        else:
                            self.blackKingLocation = (r, len(row) - 1)
                else:
                    raise ValueError("Bad FEN character '" + ch + "': " + fen)
            if len(row) != 8:
                raise ValueError("FEN rank needs 8 squares: " + rowText)
            board.append(row)
        self.board = board

        if fields[1] not in ('w', 'b'):
            raise ValueError("FEN side to move must be w or b: " + fen)
        self.whiteToMove = fields[1] == 'w'

        castling = fields[2]
        self.currentCastlingRight = CastleRights('K' in castling, 'k' in castling, 'Q' in castling, 'q' in castling)
        self.castleRightsLog = [self.currentCastlingRight]

        if fields[3] == '-':
            self.enPassantPossible = ()
        else:
            self.enPassantPossible = (Move.ranksToRows[fields[3][1]], Move.filesToCols[fields[3][0]])
        self.enPassantPossibleLog = [self.enPassantPossible]

        self.halfmoveClock = int(fields[4]) if len(fields) > 4 else 0
        self.fullmoveNumber = int(fields[5]) if len(fields) > 5 else 1
        self.moveLog = []
        self.checkMate = False
        self.staleMate = False
        self.resetHistory()

    '''
    Returns the current position as a FEN string
    '''
    def getFen(self):
        rows = []
        for row in self.board:
            text = ""
            empty = 0
            for square in row:
                if square == "--":
                    empty += 1
                    continue
                if empty:
                    text += str(empty)
                    empty = 0
                letter = square[1].upper()
                text += letter if square[0] == 'w' else letter.lower()
            if empty:
                text += str(empty)
            rows.append(text)
        rights = self.currentCastlingRight
        castling = ("K" if rights.wks else "") + ("Q" if rights.wqs else "") + \
                   ("k" if rights.bks else "") + ("q" if rights.bqs else "")
        enPassant = "-"
        if self.enPassantPossible:
            enPassant = Move.colsToFiles[self.enPassantPossible[1]] + Move.rowsToRanks[self.enPassantPossible[0]]
        return " ".join(["/".join(rows), 'w' if self.whiteToMove else 'b', castling or "-", enPassant,
                         str(self.halfmoveClock), str(self.fullmoveNumber)])

    '''
    Takes a move as a parameter and executes it(This will not work special movies like en passant, castling or Pawn Promotion)
    '''
    def makeMove(self, move):
        board = self.board
        startRow, startCol, endRow, endCol = move.startRow, move.startCol, move.endRow, move.endCol
        piece, captured = move.pieceMoved, move.pieceCaptured
        rights = self.currentCastlingRight
        #the key of the new position: take out what this move removes, put in what it adds
        key = self.positionKeyLog[-1] ^ BLACK_TO_MOVE_KEY ^ self.enPassantKey() ^ PIECE_KEYS[piece][startRow][startCol]
        placed = piece if not move.isPawnPromote else piece[0] + move.promotionChoice #PAWN PROMOTION
        key ^= PIECE_KEYS[placed][endRow][endCol]
        board[startRow][startCol] = "--"
        board[endRow][endCol] = placed
        self.moveLog.append(move)#this logs in the move, so we can undo it later
        self.whiteToMove = not self.whiteToMove #swap turns

        if captured != "--":
            if move.isEnpassantMove:
                board[startRow][endCol] = "--" #capturing the pawn
                key ^= PIECE_KEYS[captured][startRow][endCol]
            else:
                key ^= PIECE_KEYS[captured][endRow][endCol]

        #UPDATING THE KING LOCATION
        if piece == 'wK':
            self.whiteKingLocation = (endRow, endCol)
        elif piece == 'bK':
            self.blackKingLocation = (endRow, endCol)

        #updating enpassant variable
        if piece[1] == 'p' and (startRow - endRow == 2 or endRow - startRow == 2): #the pawn moved two squares up
            self.enPassantPossible = ((startRow + endRow) // 2, startCol)
            key ^= self.enPassantKey()
        else:
            self.enPassantPossible = ()
        self.enPassantPossibleLog.append(self.enPassantPossible)

        #UPDATING CASTLING RIGHTS
        if rights.key: #once every right is gone, nothing can change
            self.updateCastleRights(move)
            key ^= rights.key ^ self.currentCastlingRight.key
        self.castleRightsLog.append(self.currentCastlingRight)

        #CASTLE MOVES
        if move.isCastleMove:
            rookFrom, rookTo = (endCol + 1, endCol - 1) if endCol > startCol else (endCol - 2, endCol + 1)
            rook = board[endRow][rookFrom]
            board[endRow][rookTo] = rook#moves the rook
            board[endRow][rookFrom] = "--"#removes rook from prev position
            if rook != "--":
                key ^= PIECE_KEYS[rook][endRow][rookFrom] ^ PIECE_KEYS[rook][endRow][rookTo]

        #DRAW COUNTERS
        self.halfmoveClockLog.append(self.halfmoveClock)
        if captured != "--" or piece[1] == 'p':
            self.halfmoveClock = 0
        else:
            self.halfmoveClock += 1
        if piece[0] == 'b':
            self.fullmoveNumber += 1
        self.positionKeyLog.append(key)
        self.positionCounts[key] = self.positionCounts.get(key, 0) + 1

    '''
    Passes the turn without moving, which the rules do not allow. Only the search uses it, and never when in check.
    '''
    def makeNullMove(self):
        key = self.positionKeyLog[-1] ^ BLACK_TO_MOVE_KEY ^ self.enPassantKey()
        self.moveLog.append(None)
        self.whiteToMove = not self.whiteToMove
        self.enPassantPossible = ()
        self.enPassantPossibleLog.append(())
        self.castleRightsLog.append(self.currentCastlingRight)
        self.halfmoveClockLog.append(self.halfmoveClock)
        self.positionKeyLog.append(key)
        self.positionCounts[key] = self.positionCounts.get(key, 0) + 1

    def undoNullMove(self):
        self.whiteToMove = not self.whiteToMove
        self.enPassantPossibleLog.pop()
        self.enPassantPossible = self.enPassantPossibleLog[-1]
        self.castleRightsLog.pop()
        self.halfmoveClock = self.halfmoveClockLog.pop()
        self.forgetPosition()

    '''
    Takes the current position out of the repetition count
    '''
    def forgetPosition(self):
        key = self.positionKeyLog.pop()
        seen = self.positionCounts.pop(key)
        if seen > 1:
            self.positionCounts[key] = seen - 1

    '''
    undo the last move made
    '''
    def undoMove(self):
        if len(self.moveLog) != 0:  #making sure there is a move to undo
            move = self.moveLog.pop()
            if move is None:
                self.undoNullMove()
                return
            self.board[move.startRow][move.startCol] = move.pieceMoved
            self.board[move.endRow][move.endCol] = move.pieceCaptured
            self.whiteToMove = not self.whiteToMove

            #UPDATING THE KINGS LOCATION
            if move.pieceMoved == 'wK':
                self.whiteKingLocation = (move.startRow, move.startCol)
            if move.pieceMoved == 'bK':
                self.blackKingLocation = (move.startRow, move.startCol)

            #UNDO ENPASSANT
            if move.isEnpassantMove:
                self.board[move.endRow][move.endCol] = '--' #Leave the ending block blank
                self.board[move.startRow][move.endCol] = move.pieceCaptured
            self.enPassantPossibleLog.pop()
            self.enPassantPossible = self.enPassantPossibleLog[-1]

            #UNDO CASTLE RIGHTS
            self.castleRightsLog.pop() #get rid of new castle rights from the move we are undoing
            self.currentCastlingRight = self.castleRightsLog[-1]

            #UNDO CASTLE MOVES
            if move.isCastleMove:
                if move.endCol - move.startCol == 2:#kingside
                    self.board[move.endRow][move.endCol+1] = self.board[move.endRow][move.endCol-1]
                    self.board[move.endRow][move.endCol-1] = "--"
                else: #kingside
                    self.board[move.endRow][move.endCol-2] = self.board[move.endRow][move.endCol+1]
                    self.board[move.endRow][move.endCol+1] = "--"
            #UNDO DRAW COUNTERS
            self.forgetPosition()
            self.halfmoveClock = self.halfmoveClockLog.pop()
            if move.pieceMoved[0] == 'b':
                self.fullmoveNumber -= 1

            #GAME END
            self.checkMate = False
            self.staleMate = False
            self.draw = False
            self.drawReason = ""

    """
    Castle Rights
    """
    def updateCastleRights(self,move):
        piece, captured = move.pieceMoved, move.pieceCaptured
        rights = self.currentCastlingRight
        wks, bks, wqs, bqs = rights.wks, rights.bks, rights.wqs, rights.bqs
        if piece == 'wK':
            wks = wqs = False
        elif piece == 'bK':
            bks = bqs = False
        #a rook leaving its home square, or captured on it
        for rook, square in ((piece, (move.startRow, move.startCol)), (captured, (move.endRow, move.endCol))):
            if rook[1] == 'R' and square in CASTLE_CORNERS:
                if rook == 'wR':
                    if square == (7, 0): #left rook
                        wqs = False
                    elif square == (7, 7): #right rook
                        wks = False
                elif square == (0, 0): #left rook
                    bqs = False
                elif square == (0, 7): #right rook
                    bks = False
        if (wks, bks, wqs, bqs) != (rights.wks, rights.bks, rights.wqs, rights.bqs):
            self.currentCastlingRight = CastleRights(wks, bks, wqs, bqs) #a new object: the log still holds the old one


    '''
    ALL MOVES CONSIDERING CHECKS
    '''
    def getValidMoves(self):
        checkers, pins = self.findChecksAndPins()
        moves = self.keepLegalMoves(self.getPossibleMoves(), checkers, pins)
        if not checkers and self.currentCastlingRight.key: #cannot castle while in check
            self.getCastleMoves(*self.kingSquare(), moves) #adds only legal ones
        self.draw = False
        self.drawReason = ""
        self.checkMate = not moves and bool(checkers)
        self.staleMate = not moves and not checkers
        if moves:
            self.drawReason = self.getDrawReason()
            self.draw = self.drawReason != ""
        return moves

    '''
    Legal captures and promotions only. Faster than getValidMoves, but it leaves the mate and draw flags alone
    '''
    def getCaptureMoves(self):
        checkers, pins = self.findChecksAndPins()
        return self.keepLegalMoves(self.getPossibleCaptures(), checkers, pins)

    def kingSquare(self):
        return self.whiteKingLocation if self.whiteToMove else self.blackKingLocation

    '''
    Looks outwards from the king of the side to move. Returns
    checkers: for each piece giving check, the squares that stop it (its own square and the ones in between)
    pins: square of each pinned piece -> the line it has to stay on
    '''
    def findChecksAndPins(self):
        board = self.board
        r, c = self.kingSquare()
        own, enemy = ('w', 'b') if self.whiteToMove else ('b', 'w')
        checkers, pins = [], {}
        queen = enemy + 'Q'
        for table, slider in ((ROOK_RAYS, enemy + 'R'), (BISHOP_RAYS, enemy + 'B')):
            for ray in table[r][c]:
                blocker = None
                for square in ray:
                    piece = board[square[0]][square[1]]
                    if piece == "--":
                        continue
                    if piece[0] == own:
                        if blocker is not None:
                            break #two own pieces in the way: neither is pinned
                        blocker = square
                    else:
                        if piece == slider or piece == queen:
                            if blocker is None:
                                checkers.append(ray[:ray.index(square) + 1])
                            else:
                                pins[blocker] = ray
                        break
        knight, pawn = enemy + 'N', enemy + 'p'
        for square in KNIGHT_TARGETS[r][c]:
            if board[square[0]][square[1]] == knight:
                checkers.append((square,))
        for square in PAWN_ATTACKERS[enemy][r][c]:
            if board[square[0]][square[1]] == pawn:
                checkers.append((square,))
        return checkers, pins

    '''
    Drops the moves that leave the king in check, without playing them
    '''
    def keepLegalMoves(self, moves, checkers, pins):
        king = self.kingSquare()
        kingRow, kingCol = king
        board = self.board
        legal = []
        for move in moves:
            if move.startRow == kingRow and move.startCol == kingCol:
                piece = board[kingRow][kingCol]
                board[kingRow][kingCol] = "--" #the king cannot hide behind itself
                attacked = self.squareUnderAttack(move.endRow, move.endCol)
                board[kingRow][kingCol] = piece
                if attacked:
                    continue
            elif move.isEnpassantMove:
                if self.enPassantExposesKing(move):
                    continue
            else:
                if checkers and (len(checkers) > 1 or (move.endRow, move.endCol) not in checkers[0]):
                    continue #only a king move answers a double check
                if pins:
                    line = pins.get((move.startRow, move.startCol))
                    if line is not None and (move.endRow, move.endCol) not in line:
                        continue
            legal.append(move)
        return legal

    '''
    En passant empties two squares at once, which pins do not cover, so it is tried on the board
    '''
    def enPassantExposesKing(self, move):
        board = self.board
        board[move.startRow][move.startCol] = "--"
        board[move.startRow][move.endCol] = "--"
        board[move.endRow][move.endCol] = move.pieceMoved
        exposed = self.InCheck()
        board[move.startRow][move.startCol] = move.pieceMoved
        board[move.startRow][move.endCol] = move.pieceCaptured
        board[move.endRow][move.endCol] = "--"
        return exposed

    '''
    Returns why the position is a draw (other than stalemate), or "" if it isn't
    '''
    def getDrawReason(self):
        if self.halfmoveClock >= 100:
            return "fifty-move rule"
        if self.positionCounts.get(self.positionKeyLog[-1], 0) >= 3:
            return "threefold repetition"
        if self.insufficientMaterial():
            return "insufficient material"
        return ""

    '''
    True when the side to move has more than its king and pawns
    '''
    def hasPieces(self):
        color = 'w' if self.whiteToMove else 'b'
        pieces = (color + 'Q', color + 'R', color + 'B', color + 'N')
        return any(piece in row for row in self.board for piece in pieces)

    '''
    True when neither side can possibly checkmate: K v K, K+minor v K, or only bishops on one colour
    '''
    def insufficientMaterial(self):
        minors = []
        for r in range(8):
            for c in range(8):
                piece = self.board[r][c][1]
                if piece in 'pRQ':
                    return False
                if piece in 'BN':
                    minors.append((piece, (r + c) % 2))
        if len(minors) <= 1:
            return True
        return all(piece == 'B' for piece, _ in minors) and len(set(colour for _, colour in minors)) == 1

    '''
    A number that identifies a position: board, side to move, castling rights, and en passant if it can be taken.
    makeMove works out the new key from the old one, so this full version only runs when a position is set up.
    '''
    def positionKey(self):
        key = self.currentCastlingRight.key ^ self.enPassantKey()
        if not self.whiteToMove:
            key ^= BLACK_TO_MOVE_KEY
        for r, row in enumerate(self.board):
            for c, square in enumerate(row):
                if square != "--":
                    key ^= PIECE_KEYS[square][r][c]
        return key

    def enPassantKey(self):
        if not self.enPassantPossible:
            return 0
        r, c = self.enPassantPossible
        pawn, row = ('wp', self.board[r + 1]) if self.whiteToMove else ('bp', self.board[r - 1])
        if (c > 0 and row[c - 1] == pawn) or (c < 7 and row[c + 1] == pawn):
            return EN_PASSANT_KEYS[c]
        return 0

    '''
    Determine if the current square is in check
    '''
    def InCheck(self):#returns true or false
        if self.whiteToMove:
            return self.squareUnderAttack(self.whiteKingLocation[0], self.whiteKingLocation[1])
        else:
            return self.squareUnderAttack(self.blackKingLocation[0], self.blackKingLocation[1])

    """
    Determing if the current square is under attack
    """

    def squareUnderAttack(self, r, c):
        #looks outwards from the square for enemy pieces, so empty squares count too
        enemy = 'b' if self.whiteToMove else 'w'
        board = self.board
        queen = enemy + 'Q'
        for table, slider in ((ROOK_RAYS, enemy + 'R'), (BISHOP_RAYS, enemy + 'B')):
            for ray in table[r][c]:
                for endRow, endCol in ray:
                    square = board[endRow][endCol]
                    if square != "--":
                        if square == slider or square == queen:
                            return True
                        break
        for table, piece in ((KNIGHT_TARGETS, enemy + 'N'), (PAWN_ATTACKERS[enemy], enemy + 'p'),
                             (KING_TARGETS, enemy + 'K')):
            for endRow, endCol in table[r][c]:
                if board[endRow][endCol] == piece:
                    return True
        return False

    '''
    All moves without considering checks
    '''

    def getPossibleMoves(self):
        moves = []
        color = 'w' if self.whiteToMove else 'b'
        for r, row in enumerate(self.board):
            for c, square in enumerate(row):
                if square[0] == color:
                    self.moveFunctions[square[1]](r, c, moves)# calls the appropriate piece function to get its moves
        return moves

    '''
    The captures and promotions among getPossibleMoves, in the same order
    '''
    def getPossibleCaptures(self):
        moves = []
        board = self.board
        color, enemy = ('w', 'b') if self.whiteToMove else ('b', 'w')
        lastRow = 1 if self.whiteToMove else 6 #a pawn here promotes on its next step
        for r, row in enumerate(board):
            for c, square in enumerate(row):
                if square[0] != color:
                    continue
                kind = square[1]
                if kind == 'p':
                    self.getPawnMoves(r, c, moves, pushes=r == lastRow)
                elif kind == 'N' or kind == 'K':
                    for end in (KNIGHT_TARGETS if kind == 'N' else KING_TARGETS)[r][c]:
                        if board[end[0]][end[1]][0] == enemy:
                            moves.append(Move((r, c), end, board))
                else:
                    for table in SLIDER_RAYS[kind]:
                        for ray in table[r][c]:
                            for end in ray:
                                target = board[end[0]][end[1]]
                                if target != "--":
                                    if target[0] == enemy:
                                        moves.append(Move((r, c), end, board))
                                    break
        return moves

    '''
    GET POSSIBLE PIECES MOVES AT ROW, COL AND ADD THEM TO THE LIST
    '''

    def getPawnMoves(self, r, c, moves, pushes=True):
        board = self.board
        forward, homeRow, enemy = (-1, 6, 'b') if self.whiteToMove else (1, 1, 'w')
        endRow = r + forward
        row = board[endRow]
        if pushes and row[c] == "--": #1 sq pawn advance
            self.addPawnMove(moves, Move((r, c), (endRow, c), board))
            if r == homeRow and board[endRow + forward][c] == "--": # 2 sq pawn advance
                moves.append(Move((r, c), (endRow + forward, c), board))
        for endCol in (c - 1, c + 1):
            if 0 <= endCol <= 7: #checking if its not the edge
                if row[endCol][0] == enemy: # capturing enemy piece
                    self.addPawnMove(moves, Move((r, c), (endRow, endCol), board))
                elif (endRow, endCol) == self.enPassantPossible:
                    moves.append(Move((r, c), (endRow, endCol), board, isEnpassantMove=True))

    def addPawnMove(self, moves, move):
        #a pawn reaching the last rank can become any of these pieces
        if move.isPawnPromote:
            for piece in ('Q', 'R', 'B', 'N'):
                moves.append(Move((move.startRow, move.startCol), (move.endRow, move.endCol), self.board,
                                  promotionChoice=piece))
        else:
            moves.append(move)

    def getRookMoves(self, r, c, moves):
        self.slide(ROOK_RAYS[r][c], r, c, moves)

    def getBishopMoves(self, r, c, moves):
        self.slide(BISHOP_RAYS[r][c], r, c, moves)

    def getQueenMoves(self, r, c, moves):
        self.slide(BISHOP_RAYS[r][c], r, c, moves)
        self.slide(ROOK_RAYS[r][c], r, c, moves)

    def getKnightMoves(self, r, c, moves):
        self.step(KNIGHT_TARGETS[r][c], r, c, moves)

    def getKingMoves(self, r, c, moves):
        self.step(KING_TARGETS[r][c], r, c, moves)

    '''
    Moves along each line until something is in the way; an enemy piece can be taken
    '''
    def slide(self, rays, r, c, moves):
        board = self.board
        start = (r, c)
        enemy = 'b' if self.whiteToMove else 'w'
        for ray in rays:
            for end in ray:
                square = board[end[0]][end[1]]
                if square == "--": #empty space
                    moves.append(Move(start, end, board))
                else:
                    if square[0] == enemy: #enemy piece
                        moves.append(Move(start, end, board))
                    break

    def step(self, targets, r, c, moves):
        board = self.board
        start = (r, c)
        own = 'w' if self.whiteToMove else 'b'
        for end in targets:
            if board[end[0]][end[1]][0] != own:
                moves.append(Move(start, end, board))

    """
    Generate All valid Castle moves for the king
    """
    def getCastleMoves(self, r, c, moves):
        if self.squareUnderAttack(r, c):
            return #cannot castle while in check
        if (self.whiteToMove and self.currentCastlingRight.wks) or (not self.whiteToMove and self.currentCastlingRight.bks):
            self.getKingSideCastleMoves(r, c, moves)
        if (self.whiteToMove and self.currentCastlingRight.wqs) or (not self.whiteToMove and self.currentCastlingRight.bqs):
            self.getQueenSideCastleMoves(r, c, moves)


    def getKingSideCastleMoves(self,r ,c , moves):
        if self.board[r][c+1] == self.board [r][c+2] == "--":
            if not self.squareUnderAttack(r, c+1) and not self.squareUnderAttack(r, c+2):
                moves.append(Move((r,c), (r,c+2), self.board, isCastleMove=True))

    def getQueenSideCastleMoves(self,r ,c , moves):
        if self.board[r][c-1] == self.board [r][c-2] == self.board[r][c-3] == "--":
            if not self.squareUnderAttack(r, c-1) and not self.squareUnderAttack(r, c-2):
                moves.append(Move((r,c), (r,c-2), self.board, isCastleMove=True))




'''
Which castling moves are still allowed. Never changed once made: the undo log shares these objects.
'''
class CastleRights():
    def __init__(self,wks,bks,wqs,bqs): #w and b for color, k and q for king and queen, s for side

        self.wks = wks
        self.bks = bks
        self.wqs = wqs
        self.bqs = bqs
        self.key = 0 #this part of the position key; 0 means no rights are left
        for right, key in zip((wks, bks, wqs, bqs), CASTLE_KEYS):
            if right:
                self.key ^= key




class Move():
    # maps keys to values
    # key : value
    ranksToRows = {"1": 7, "2": 6, "3": 5, "4": 4, "5": 3, "6": 2, "7": 1, "8": 0}
    rowsToRanks = {v: k for k, v in ranksToRows.items()}
    filesToCols =  {"a": 0, "b": 1, "c": 2, "d": 3, "e": 4, "f": 5, "g": 6, "h": 7}
    colsToFiles = {v: k for k, v in filesToCols.items()}

    promotionCodes = {'Q': 1, 'R': 2, 'B': 3, 'N': 4}

    #most moves are none of these, so only the special ones store their own value
    isEnpassantMove = False
    isCastleMove = False
    isPawnPromote = False
    promotionChoice = 'Q' #piece the pawn becomes: Q, R, B or N

    def __init__(self, startSq, endSq, board, isEnpassantMove = False, isCastleMove=False, promotionChoice='Q'):
        startRow, startCol = self.startRow, self.startCol = startSq
        endRow, endCol = self.endRow, self.endCol = endSq
        self.pieceMoved = piece = board[startRow][startCol]
        self.pieceCaptured = captured = board[endRow][endCol]
        self.moveId = startRow * 1000 + startCol * 100 + endRow * 10 + endCol
        self.isCapture = captured != "--"
        if isCastleMove:
            self.isCastleMove = True
        elif piece[1] == 'p':
            if isEnpassantMove:
                self.isEnpassantMove = self.isCapture = True
                self.pieceCaptured = 'wp' if piece == 'bp' else 'bp'
            elif endRow == (0 if piece == 'wp' else 7):
                self.isPawnPromote = True
                self.promotionChoice = promotionChoice
                self.moveId += self.promotionCodes[promotionChoice] * 10000

    """
    Overriding the equals method
    """
    def __eq__(self, other):
        if isinstance(other, Move):
            return self.moveId == other.moveId
        return False

    def getChessNotation(self):
        notation = self.getRankFile(self.startRow, self.startCol) + self.getRankFile(self.endRow, self.endCol)
        if self.isPawnPromote:
            notation += self.promotionChoice.lower()
        return notation

    def getRankFile(self, r, c):
        return self.colsToFiles[c] + self.rowsToRanks[r]

   #overriding the str() function
    def __str__(self):
        if self.isCastleMove:
            return "O-O" if self.endCol == 6 else "O-O-O"

        endSquare = self.getRankFile(self.endRow, self.endCol)
        #pawn moves
        if self.pieceMoved[1]=="p":
            moveString = self.colsToFiles[self.startCol] + "x" + endSquare if self.isCapture else endSquare
            if self.isPawnPromote: #pawn promotions
                moveString += "=" + self.promotionChoice
            return moveString


        #piece moves
        moveString = self.pieceMoved[1]
        if self.isCapture:
            moveString += 'x'
        return moveString + endSquare


























'''
Counts the leaf nodes of the legal move tree to the given depth, to check move generation
'''
def perft(gs, depth):
    if depth == 0:
        return 1
    moves = gs.getValidMoves()
    if depth == 1:
        return len(moves)
    nodes = 0
    for move in moves:
        gs.makeMove(move)
        nodes += perft(gs, depth - 1)
        gs.undoMove()
    return nodes
