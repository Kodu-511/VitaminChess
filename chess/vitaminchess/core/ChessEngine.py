#This Program is responsible for storing all the information regarding current position
#It will also determine the current Valid moves
#It will also keep a move log

STARTING_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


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
        self.castleRightsLog = [CastleRights(self.currentCastlingRight.wks, self.currentCastlingRight.bks,
                                             self.currentCastlingRight.wqs,self.currentCastlingRight.bqs)]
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
        self.castleRightsLog = [CastleRights(self.currentCastlingRight.wks, self.currentCastlingRight.bks,
                                             self.currentCastlingRight.wqs, self.currentCastlingRight.bqs)]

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
        self.board[move.startRow][move.startCol] = "--"
        self.board[move.endRow][move.endCol] = move.pieceMoved
        self.moveLog.append(move)#this logs in the move, so we can undo it later
        self.whiteToMove = not self.whiteToMove #swap turns

        #UPDATING THE KING LOCATION
        if move.pieceMoved == 'wK':
            self.whiteKingLocation = (move.endRow, move.endCol)
        if move.pieceMoved == 'bK':
            self.blackKingLocation = (move.endRow, move.endCol)

        #PAWN PROMOTION
        if move.isPawnPromote:
            self.board[move.endRow][move.endCol] = move.pieceMoved[0] + move.promotionChoice

        #ENPASSANT MOVE
        if move.isEnpassantMove:
            self.board[move.startRow][move.endCol] = "--" #capturing the pawn

        #updating enpassant variable
        if move.pieceMoved[1] == 'p' and abs(move.startRow - move.endRow) == 2: #diff btw values is 2 so the pawn moved two squares up
            self.enPassantPossible = ((move.startRow + move.endRow) // 2, move.startCol)
        else:
            self.enPassantPossible = ()
        self.enPassantPossibleLog.append(self.enPassantPossible)

        #UPDATING CASTLING RIGHTS
        self.updateCastleRights(move)
        self.castleRightsLog.append(CastleRights(self.currentCastlingRight.wks, self.currentCastlingRight.bks,
                                             self.currentCastlingRight.wqs,self.currentCastlingRight.bqs))
        #CASTLE MOVES
        if move.isCastleMove:
            if move.endCol - move.startCol == 2:#king side castle
                self.board[move.endRow][move.endCol-1] = self.board[move.endRow][move.endCol + 1]#moves the rook
                self.board[move.endRow][move.endCol + 1] = "--"#removes rook from prev position

            else: #Queen side castle
                self.board[move.endRow][move.endCol+1] = self.board[move.endRow][move.endCol - 2]#moves the rook
                self.board[move.endRow][move.endCol - 2] = "--"#removes rook from prev position

        #DRAW COUNTERS
        self.halfmoveClockLog.append(self.halfmoveClock)
        if move.pieceMoved[1] == 'p' or move.isCapture:
            self.halfmoveClock = 0
        else:
            self.halfmoveClock += 1
        if move.pieceMoved[0] == 'b':
            self.fullmoveNumber += 1
        key = self.positionKey()
        self.positionKeyLog.append(key)
        self.positionCounts[key] = self.positionCounts.get(key, 0) + 1

    '''
    undo the last move made
    '''
    def undoMove(self):
        if len(self.moveLog) != 0:  #making sure there is a move to undo
            move = self.moveLog.pop()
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
            newRights = self.castleRightsLog[-1]
            self.currentCastlingRight = CastleRights(newRights.wks, newRights.bks, newRights.wqs, newRights.bqs)

            #UNDO CASTLE MOVES
            if move.isCastleMove:
                if move.endCol - move.startCol == 2:#kingside
                    self.board[move.endRow][move.endCol+1] = self.board[move.endRow][move.endCol-1]
                    self.board[move.endRow][move.endCol-1] = "--"
                else: #kingside
                    self.board[move.endRow][move.endCol-2] = self.board[move.endRow][move.endCol+1]
                    self.board[move.endRow][move.endCol+1] = "--"
            #UNDO DRAW COUNTERS
            key = self.positionKeyLog.pop()
            self.positionCounts[key] -= 1
            if self.positionCounts[key] == 0:
                del self.positionCounts[key]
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
        if move.pieceMoved == 'wK':
            self.currentCastlingRight.wks = False
            self.currentCastlingRight.wqs = False
        elif move.pieceMoved == 'bK':
            self.currentCastlingRight.bks = False
            self.currentCastlingRight.bqs = False
        elif move.pieceMoved == 'wR' and move.startRow == 7: #rook leaving its home square
            if move.startCol == 0: #left rook
                self.currentCastlingRight.wqs = False
            elif move.startCol == 7: #right rook
                self.currentCastlingRight.wks = False
        elif move.pieceMoved == 'bR' and move.startRow == 0:
            if move.startCol == 0: #left rook
                self.currentCastlingRight.bqs = False
            elif move.startCol == 7: #right rook
                self.currentCastlingRight.bks = False

        #if rook is captured
        if move.pieceCaptured == 'wR':
            if move.endRow == 7 and move.endCol == 0:
                self.currentCastlingRight.wqs = False
            elif move.endRow == 7 and move.endCol == 7:
                self.currentCastlingRight.wks = False
        elif move.pieceCaptured == 'bR':
            if move.endRow == 0 and move.endCol == 0:
                self.currentCastlingRight.bqs = False
            elif move.endRow == 0 and move.endCol == 7:
                self.currentCastlingRight.bks = False


    '''
    ALL MOVES CONSIDERING CHECKS
    '''
    def getValidMoves(self):
        tempEnpassantPossible = self.enPassantPossible #saving the value so it doesnt get messed up by the in check algorithm
        tempCastleRights = CastleRights(self.currentCastlingRight.wks, self.currentCastlingRight.bks,
                                        self.currentCastlingRight.wqs, self.currentCastlingRight.bqs)
        moves = self.getPossibleMoves()
        if self.whiteToMove:
            self.getCastleMoves(self.whiteKingLocation[0],self.whiteKingLocation[1], moves)
        else:
            self.getCastleMoves(self.blackKingLocation[0], self.blackKingLocation[1], moves)
        for i in range(len(moves)-1, -1, -1):# when removing something from a list, go backwards
            self.makeMove(moves[i])
            self.whiteToMove = not self.whiteToMove
            if self.InCheck():
                moves.remove(moves[i])
            self.whiteToMove = not self.whiteToMove
            self.undoMove()
        self.draw = False
        self.drawReason = ""
        if len(moves) == 0:#either checkmate or stalemate
            if self.InCheck():
                self.checkMate = True
            else:
                self.staleMate = True
        else:
            self.checkMate = False
            self.staleMate = False
            self.drawReason = self.getDrawReason()
            self.draw = self.drawReason != ""

        self.currentCastlingRight = tempCastleRights
        self.enPassantPossible = tempEnpassantPossible #returning the value back
        return moves

    '''
    Legal captures and promotions only. Faster than getValidMoves, but it leaves the mate and draw flags alone
    '''
    def getCaptureMoves(self):
        moves = []
        for move in self.getPossibleMoves():
            if move.isCapture or move.isPawnPromote:
                self.makeMove(move)
                self.whiteToMove = not self.whiteToMove
                legal = not self.InCheck()
                self.whiteToMove = not self.whiteToMove
                self.undoMove()
                if legal:
                    moves.append(move)
        return moves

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
    Identifies a position for repetition: board, side to move, castling rights, and en passant if it can be taken
    '''
    def positionKey(self):
        rights = self.currentCastlingRight
        enPassant = ()
        if self.enPassantPossible:
            r, c = self.enPassantPossible
            pawn, pawnRow = ('wp', r + 1) if self.whiteToMove else ('bp', r - 1)
            if any(0 <= c + dc <= 7 and self.board[pawnRow][c + dc] == pawn for dc in (-1, 1)):
                enPassant = self.enPassantPossible
        return ("".join("".join(row) for row in self.board), self.whiteToMove,
                rights.wks, rights.wqs, rights.bks, rights.bqs, enPassant)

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
        #pawns attack diagonally forwards, so look one row back towards the enemy side
        pawnRow = r - 1 if enemy == 'b' else r + 1
        if 0 <= pawnRow <= 7:
            for dc in (-1, 1):
                if 0 <= c + dc <= 7 and board[pawnRow][c + dc] == enemy + 'p':
                    return True
        for dr, dc in ((-2, 1), (2, 1), (-2, -1), (2, -1), (1, -2), (1, 2), (-1, 2), (-1, -2)):
            endRow, endCol = r + dr, c + dc
            if 0 <= endRow <= 7 and 0 <= endCol <= 7 and board[endRow][endCol] == enemy + 'N':
                return True
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            endRow, endCol = r + dr, c + dc
            if 0 <= endRow <= 7 and 0 <= endCol <= 7 and board[endRow][endCol] == enemy + 'K':
                return True
        for directions, sliders in ((((1, 0), (-1, 0), (0, 1), (0, -1)), 'RQ'),
                                    (((1, 1), (1, -1), (-1, 1), (-1, -1)), 'BQ')):
            for dr, dc in directions:
                endRow, endCol = r + dr, c + dc
                while 0 <= endRow <= 7 and 0 <= endCol <= 7:
                    square = board[endRow][endCol]
                    if square != "--":
                        if square[0] == enemy and square[1] in sliders:
                            return True
                        break
                    endRow += dr
                    endCol += dc
        return False

    '''
    All moves without considering checks
    '''

    def getPossibleMoves(self):
        moves = []
        for r in range(8): #because length of the board is 8x8
            for c in range(8):
                turn = self.board[r][c][0]
                if (turn == 'w' and self.whiteToMove) or (turn == 'b' and not self.whiteToMove):
                    piece = self.board[r][c][1]# getting the type of piece
                    self.moveFunctions[piece](r, c, moves)# calls the appropriate piece function to get its moves
        return moves

    '''
    GET POSSIBLE PIECES MOVES AT ROW, COL AND ADD THEM TO THE LIST
    '''

    def getPawnMoves(self, r, c, moves):

        if self.whiteToMove: #white pawn moves
            if self.board[r-1][c] == "--": #1 sq pawn advance
                self.addPawnMove(moves, Move((r,c),(r-1, c), self.board))
                if r == 6 and self.board[r-2][c] == "--": # 2 sq pawn advance
                    self.addPawnMove(moves, Move((r, c), (r-2, c), self.board))
            if c-1 >= 0 :#checking if its not the edge
                if self.board[r-1][c-1][0] == 'b':   # capturing enemy piece
                    self.addPawnMove(moves, Move((r,c),(r-1,c-1), self.board))
                elif  (r-1,c-1) == self.enPassantPossible:
                    self.addPawnMove(moves, Move((r,c), (r-1,c-1), self.board, isEnpassantMove=True))

            if c+1 <= 7 :#checking if its not the edge
                if self.board[r-1][c+1][0] == 'b':   # capturing e
                    self.addPawnMove(moves, Move((r,c),(r-1,c+1), self.board))
                elif (r - 1, c + 1) == self.enPassantPossible:
                    self.addPawnMove(moves, Move((r, c), (r - 1, c + 1), self.board, isEnpassantMove=True))

        if not self.whiteToMove: #black pawn moves
            if self.board[r+1][c] == "--": #1 sq pawn advance
                self.addPawnMove(moves, Move((r,c),(r+1, c), self.board))
                if r == 1 and self.board[r+2][c] == "--": # 2 sq pawn
                    self.addPawnMove(moves, Move((r, c), (r+2, c), self.board))
            if c-1 >= 0 :#checking if its not the edge
                if self.board[r+1][c-1][0] == 'w':   # capturing enemy piece
                    self.addPawnMove(moves, Move((r,c),(r+1,c-1), self.board))
                elif (r + 1, c - 1) == self.enPassantPossible:
                    self.addPawnMove(moves, Move((r, c), (r + 1, c - 1), self.board, isEnpassantMove=True))

            if c+1 <= 7 :#checking if its not the edge
                if self.board[r+1][c+1][0] == 'w':   # capturing e
                    self.addPawnMove(moves, Move((r,c),(r+1,c+1), self.board))
                elif (r + 1, c + 1) == self.enPassantPossible:
                    self.addPawnMove(moves, Move((r, c), (r + 1, c + 1), self.board, isEnpassantMove=True))

    def addPawnMove(self, moves, move):
        #a pawn reaching the last rank can become any of these pieces
        if move.isPawnPromote:
            for piece in ('Q', 'R', 'B', 'N'):
                moves.append(Move((move.startRow, move.startCol), (move.endRow, move.endCol), self.board,
                                  promotionChoice=piece))
        else:
            moves.append(move)

    def getRookMoves(self, r, c, moves):
        directions = ((-1,0), (1,0), (0,-1), (0,1))
        enemyColor = 'b' if self.whiteToMove else 'w'
        for d in directions:
            for i in range(1,8):
                endRow = r + d[0]*i
                endCol = c + d[1]*i
                if 0<= endRow <=7 and 0 <= endCol <=7:
                    if self.board[endRow][endCol][0] == enemyColor: #Enemy piece
                        moves.append(Move((r, c), (endRow, endCol), self.board))
                        break
                    elif self.board [endRow][endCol] == "--":#empty space
                        moves.append(Move((r, c), (endRow, endCol), self.board))
                    else: # Friendly piece present
                        break

    def getKnightMoves(self, r, c, moves):
        directions = ((-2,1), (2,1), (-2,-1), (2,-1),
                      (1,-2), (1,2), (-1,2), (-1,-2))
        enemyColor = 'b' if self.whiteToMove else 'w'
        for d in directions:
            endRow = r + d[0]
            endCol = c + d[1]
            if 0 <= endRow <=7 and 0<= endCol <= 7:
                if self.board[endRow][endCol][0] == enemyColor: #enemy piece
                    moves.append(Move((r,c), (endRow,endCol), self.board))
                elif self.board[endRow][endCol] == "--":#empty space
                    moves.append(Move((r,c), (endRow,endCol), self.board))

    def getBishopMoves(self, r, c, moves):
        directions = ((1,1), (1,-1),(-1,1),(-1,-1))
        enemyColor = "b" if self.whiteToMove else "w"
        for d in directions:
            for i in range(1,8):
                endRow = r + d[0]*i
                endCol = c + d[1]*i
                if 0 <= endRow <=7 and 0<= endCol <= 7:
                    if self.board[endRow][endCol][0] == enemyColor: #enemy piece
                        moves.append(Move((r,c),(endRow,endCol), self.board))
                        break
                    elif self.board[endRow][endCol] == "--": #empty space
                        moves.append(Move((r,c), (endRow,endCol), self.board))
                    else: #friendly piece
                        break

    def getQueenMoves(self, r, c, moves):
        self.getBishopMoves(r, c, moves)
        self.getRookMoves(r, c, moves)

    def getKingMoves(self, r, c, moves):
        directions = ((1, 0), (-1,0), (1,1), (1, -1),
                      (-1, 1), (-1, -1), (0, -1), (0, 1))
        enemyPiece = 'b' if self.whiteToMove else "w"
        for i in range(8):
            endRow = r + directions[i][0]
            endCol = c + directions[i][1]
            if 0 <= endRow <= 7 and 0 <= endCol <= 7:
                if self.board[endRow][endCol][0] == enemyPiece:
                    moves.append(Move((r, c), (endRow, endCol), self.board))
                elif self.board[endRow][endCol] == "--":
                    moves.append(Move((r, c), (endRow,endCol), self.board))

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




class CastleRights():
    def __init__(self,wks,bks,wqs,bqs): #w and b for color, k and q for king and queen, s for side

        self.wks = wks
        self.bks = bks
        self.wqs = wqs
        self.bqs = bqs




class Move():
    # maps keys to values
    # key : value
    ranksToRows = {"1": 7, "2": 6, "3": 5, "4": 4, "5": 3, "6": 2, "7": 1, "8": 0}
    rowsToRanks = {v: k for k, v in ranksToRows.items()}
    filesToCols =  {"a": 0, "b": 1, "c": 2, "d": 3, "e": 4, "f": 5, "g": 6, "h": 7}
    colsToFiles = {v: k for k, v in filesToCols.items()}

    promotionCodes = {'Q': 1, 'R': 2, 'B': 3, 'N': 4}

    def __init__(self, startSq, endSq, board, isEnpassantMove = False, isCastleMove=False, promotionChoice='Q'):
        self.startRow = startSq[0]
        self.startCol = startSq[1]
        self.endRow = endSq[0]
        self.endCol = endSq[1]
        self.pieceMoved = board[self.startRow][self.startCol]
        self.pieceCaptured = board[self.endRow][self.endCol]
        self.moveId = self.startRow * 1000 + self.startCol * 100 + self.endRow*10 + self.endCol
        #En Passant
        self.isEnpassantMove = isEnpassantMove
        if self.isEnpassantMove:
            self.pieceCaptured = 'wp' if self.pieceMoved == 'bp' else 'bp'

        self.isCapture = self.pieceCaptured != "--"

        #Pawn promotion
        self.isPawnPromote = False
        if (self.pieceMoved == 'wp' and self.endRow == 0) or (self.pieceMoved == 'bp' and self.endRow == 7):
            self.isPawnPromote = True
        self.promotionChoice = promotionChoice #piece the pawn becomes: Q, R, B or N
        if self.isPawnPromote:
            self.moveId += self.promotionCodes[promotionChoice] * 10000

        #Castle Moves
        self.isCastleMove = isCastleMove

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
