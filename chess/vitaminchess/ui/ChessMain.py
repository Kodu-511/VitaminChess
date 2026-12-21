#This program is responsible for handling User input and display image of current position


import sys
from pathlib import Path

import pygame as p

sys.path.insert(0, str(Path(__file__).resolve().parents[2])) #the chess/ folder, so vitaminchess imports work
from vitaminchess.core import ChessEngine
from vitaminchess.engines import VitaminChess

BOARD_WIDTH = BOARD_HEIGHT = 512
MoveLogPanelWidth = 250
MoveLogPanelHeight = BOARD_HEIGHT
DIMENSION = 8 #because of chess board
SQ_SIZE = BOARD_HEIGHT // DIMENSION
FPS = 15
IMAGES = {}

'''
Initializing a globing dictionary of images. This will be called exactly once to avoid load on program
'''
def load_images():
    pieces = ["wp", "wR", "wN", "wB", "wQ", "wK", "bp", "bR", "bN", "bB", "bQ", "bK"]
    for piece in pieces:
        IMAGES[piece] = p.transform.scale(p.image.load(str(Path(__file__).resolve().parent / "images" / (piece + ".png"))), (SQ_SIZE, SQ_SIZE))
    #we can access an image by saying 'IMAGES['wp']' for example

'''
This is the main driver for handling user inputs and updating the graphics
'''

def main():
    p.init()
    screen = p.display.set_mode((BOARD_WIDTH + MoveLogPanelWidth, BOARD_HEIGHT))
    clock = p.time.Clock()
    screen.fill(p.Color("white"))
    moveLogFont = p.font.SysFont('Arial', 14, False, False)
    gs = ChessEngine.GameState()
    validMoves = gs.getValidMoves()
    moveMade = False #flag variable for when a move is made
    animate = False #flag variable for when we should animate
    load_images()#only want to load it once, so doing it before the loop
    running = True # checks if the game is running
    sqSelected = () #if no sq is selected, it keeps track of last sq(in form of a tuple: (row, col))
    playerClicks = [] #keep track of player clicks (two tuples:[(6,4),(4, 4)] this moves a pawn)
    gameOver = False
    playerOne = True #if human is playing white then true, if AI then false
    playerTwo = False #for black

    while running:
        humanTurn = (gs.whiteToMove and playerOne) or (not gs.whiteToMove and playerTwo)
        for e in p.event.get():
            if e.type == p.QUIT:
                running = False
            #/////////////////////MOUSE HANDLERS////////////////////////////
            elif e.type == p.MOUSEBUTTONDOWN:
                if not gameOver and humanTurn:
                    location = p.mouse.get_pos()#(x,y) location of mouse
                    col = location[0]//SQ_SIZE
                    row = location[1]//SQ_SIZE
                    #sometimes user selects same box twice to select and unselect, so we gonna check for a condition
                    #if its true then we implement select unselect function
                    if sqSelected == (row, col) or col >= 8: #user clicked same sq twice or clicked Move log:
                        sqSelected = ()#deselect
                        playerClicks = [] #reset the Player clicks
                    else:
                        sqSelected = (row, col)
                        playerClicks.append(sqSelected) #append for both 1st and 2nd clicks
                    if len(playerClicks) == 2: #meaning this was users second click
                        move = ChessEngine.Move(playerClicks[0], playerClicks[1], gs.board)
                        if move.isPawnPromote and any(move == m for m in validMoves):
                            #the queen promotion is legal, so ask which piece the pawn becomes
                            choice = choosePromotion(screen, clock, move.pieceMoved[0], move.endCol)
                            move = ChessEngine.Move(playerClicks[0], playerClicks[1], gs.board, promotionChoice=choice)
                        print(move.getChessNotation())
                        for i in range(len(validMoves)):
                            if move == validMoves[i]:
                                gs.makeMove(validMoves[i])
                                moveMade = True
                                animate = True
                                sqSelected = () #reset user clicks
                                playerClicks = []
                                break
                        if not moveMade:
                            playerClicks = [sqSelected]
            #///////////////KEY HANDLERS//////////////////
            elif e.type == p.KEYDOWN:
                if e.key == p.K_z: #undo when z is pressed
                    undoTurn(gs, playerOne, playerTwo)
                    sqSelected = ()
                    playerClicks = []
                    moveMade = True #so that it regenerates the set of Valid Moves
                    animate = False
                    gameOver = False
                if e.key == p.K_r: # reset the board when r is pressed
                    gs = ChessEngine.GameState()
                    validMoves = gs.getValidMoves()
                    sqSelected = ()
                    playerClicks = []
                    moveMade = False
                    animate = False
                    gameOver = False

        #AI move finder
        if not gameOver and not humanTurn:
            AImove = VitaminChess.findBestMove(gs, validMoves)
            if AImove is None and len(validMoves) > 0:
                AImove = VitaminChess.findRandomMove(validMoves)
            if AImove is not None:
                gs.makeMove(AImove)
                moveMade = True
                animate = True


        if moveMade: #If a move is made, we have to make a new list of Valid moves
            if animate:
                animatedMove(gs.moveLog[-1], screen, gs.board, clock)
            validMoves = gs.getValidMoves()
            moveMade = False
            animate = False

        drawGameState(screen, gs, validMoves, sqSelected, moveLogFont)

        if gs.checkMate:
            gameOver = True
            if gs.whiteToMove:
                drawEndGameText(screen, 'Black Wins by CHECKMATE')
            else:
                drawEndGameText(screen, 'White Wins by CHECKMATE')
        elif gs.staleMate:
            gameOver = True
            drawEndGameText(screen, 'The Game is a DRAW by STALEMATE')
        elif gs.draw:
            gameOver = True
            drawEndGameText(screen, 'DRAW by ' + gs.drawReason)

        clock.tick(FPS)
        p.display.flip()

'''
Undo back to the last position where a human was to move, so the engine doesn't replay straight away
'''
def undoTurn(gs, playerOne, playerTwo):
    if len(gs.moveLog) == 0:
        return
    gs.undoMove()
    humanTurn = (gs.whiteToMove and playerOne) or (not gs.whiteToMove and playerTwo)
    if not humanTurn and (playerOne or playerTwo) and len(gs.moveLog) > 0:
        gs.undoMove() #take back the engine's move as well as the human's

'''
Lets the player pick the promotion piece: click one, or press Q, R, B or N
'''
def choosePromotion(screen, clock, color, col):
    choices = ['Q', 'R', 'B', 'N']
    keys = {p.K_q: 'Q', p.K_r: 'R', p.K_b: 'B', p.K_n: 'N'}
    #draw the choices in a column on the promotion file, starting from the promotion square
    startRow = 0 if color == 'w' else DIMENSION - len(choices)
    if color == 'b':
        choices.reverse()
    while True:
        for i, piece in enumerate(choices):
            rect = p.Rect(col * SQ_SIZE, (startRow + i) * SQ_SIZE, SQ_SIZE, SQ_SIZE)
            p.draw.rect(screen, p.Color('lightyellow'), rect)
            p.draw.rect(screen, p.Color('black'), rect, 1)
            screen.blit(IMAGES[color + piece], rect)
        p.display.flip()
        for e in p.event.get():
            if e.type == p.QUIT:
                return 'Q'
            if e.type == p.KEYDOWN and e.key in keys:
                return keys[e.key]
            if e.type == p.MOUSEBUTTONDOWN:
                x, y = e.pos
                if x // SQ_SIZE == col and 0 <= y // SQ_SIZE - startRow < len(choices):
                    return choices[y // SQ_SIZE - startRow]
        clock.tick(FPS)

'''
HIGHLIGHT SQUARES
'''
def highlightSquare(screen, gs, validMoves, sqSelected):
    if sqSelected != ():
        r, c= sqSelected
        if gs.board[r][c][0] == ('w' if gs.whiteToMove else 'b'): #sq selected is a piece that can be moved
            #highlight selected square
            s = p.Surface((SQ_SIZE, SQ_SIZE))
            s.set_alpha(100) #transparency value, 0 means transparent and 255 means solid
            s.fill(p.Color('red'))
            screen.blit(s, (c*SQ_SIZE, r*SQ_SIZE))
            #highlight moves from that sq
            s.fill(p.Color(' blue'))
            for move in validMoves:
                if move.startRow == r and move.startCol == c:
                    screen.blit(s, (SQ_SIZE*move.endCol, SQ_SIZE*move.endRow))

'''
Responsible for Graphics within current game state
'''
def drawGameState(screen, gs, validMoves, sqSelected, moveLogFont):
    drawBoard(screen) #this draws squares on the board
    highlightSquare(screen, gs, validMoves, sqSelected)
    drawPieces(screen, gs.board) #this draws the pieces on top of the board square
    drawMoveLog(screen, gs, moveLogFont)

'''
Draw the squares on the board
'''
def drawBoard(screen):
    global colors
    colors = [p.Color("white"), p.Color("gray50")]
    #in chess, if u add up coordinates(row,column) of colored boxes, you will notice a pattern
    #all the white odd will have even number, and all the black spaces will have odd
    #we are gonna use this property
    for r in range(DIMENSION):
        for c in range(DIMENSION):
            color = colors[((r+c) % 2)]
            p.draw.rect(screen, color, p.Rect(c*SQ_SIZE, r*SQ_SIZE, SQ_SIZE, SQ_SIZE))

'''
Draws pieces on board using current Gamestate
'''
def drawPieces(screen, board):
    for r in range(DIMENSION):
        for c in range(DIMENSION):
            piece = board[r][c]
            if piece != "--" :
                screen.blit(IMAGES[piece], p.Rect(c * SQ_SIZE, r * SQ_SIZE, SQ_SIZE, SQ_SIZE))

"""
MoveLog
"""
def drawMoveLog(screen, gs, font):
    moveLogRect = p.Rect(BOARD_WIDTH,0, MoveLogPanelWidth, MoveLogPanelHeight)
    p.draw.rect(screen, p.Color('gray14'), moveLogRect)
    moveLog = gs.moveLog
    moveTexts = []
    for i in range(0, len(moveLog),2):
        moveString = str(i//2 + 1) + "." + str(moveLog[i]) + " "
        if i+1 < len(moveLog): #making sure black made a move
            moveString += str(moveLog[i+1]) +"   "
        moveTexts.append(moveString)

    movesPerRow = 3
    padding = 5
    textY = padding
    lineSpace = 2
    for i in range(0, len(moveTexts), movesPerRow):
        text = ""
        for j in range(movesPerRow):
            if i + j <len(moveTexts):
                text += moveTexts[i+j]
        textObject = font.render(text, True, p.Color("white"))
        textLocation = moveLogRect.move(padding, textY)
        screen.blit(textObject, textLocation)
        textY += textObject.get_height() + lineSpace



"""
Animating a move
"""
def animatedMove(move, screen, board, clock):
    global colors
    dR = move.endRow - move.startRow
    dC = move.endCol - move.startCol
    fpsquare = 5 # frames to move per square
    frameCount = (abs(dR)+abs(dC)) * fpsquare
    for frame in range(frameCount +1):
        r, c = (move.startRow + dR*frame/frameCount, move.startCol + dC*frame/frameCount)
        drawBoard(screen)
        drawPieces(screen, board)
        color = colors[(move.endRow + move.endCol) % 2]
        endSquare = p.Rect(move.endCol*SQ_SIZE, move.endRow*SQ_SIZE, SQ_SIZE, SQ_SIZE)
        p.draw.rect(screen,color, endSquare)
        #draw the capture pieceon the rectangle
        if move.pieceCaptured != '--':
            if move.isEnpassantMove:
                enPassantRow = move.endRow + 1 if move.pieceCaptured[0] == 'b' else move.endRow - 1
                endSquare = p.Rect(move.endCol * SQ_SIZE, enPassantRow * SQ_SIZE, SQ_SIZE, SQ_SIZE)
            screen.blit(IMAGES[move.pieceCaptured], endSquare)
        screen.blit(IMAGES[move.pieceMoved],p.Rect(c*SQ_SIZE, r*SQ_SIZE, SQ_SIZE, SQ_SIZE))
        p.display.flip()
        clock.tick(60)


def drawEndGameText(screen, text):
    font = p.font.SysFont('Helvitca', 48, False, True)
    textObject = font.render(text, 0, p.Color("Dark Gray"))
    textLocation = p.Rect(0, 0, BOARD_WIDTH, BOARD_HEIGHT).move(BOARD_WIDTH / 2 - textObject.get_width() / 2, BOARD_HEIGHT / 2 - textObject.get_height() / 2)
    screen.blit(textObject, textLocation)
    textObject = font.render(text,0,p.Color('Black'))
    screen.blit(textObject, textLocation.move(2, 2))

if __name__ == "__main__":
    main()

