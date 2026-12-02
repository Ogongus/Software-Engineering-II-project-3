import asyncio
import math
import random
import sys

import pygame

pygame.init()

# --------------------------------------------------
# WINDOW / GAME SETTINGS
# --------------------------------------------------

WIDTH = 520
HEIGHT = 680

SIZE = 4                # 4x4 grid
CELL_SIZE = 104
GAP = 12

BOARD_SIZE = SIZE * CELL_SIZE + (SIZE + 1) * GAP
BOARD_LEFT = (WIDTH - BOARD_SIZE) // 2
BOARD_TOP = 160

WIN_VALUE = 2048

SLIDE_MS = 110          # tiles sliding into place
POP_MS = 160            # new / merged tiles popping
SWIPE_MIN = 30          # pixels before a drag counts as a swipe

BEST_KEY = "pygbag_2048_best"

UP, DOWN, LEFT, RIGHT = "up", "down", "left", "right"

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("2048")

clock = pygame.time.Clock()

# --------------------------------------------------
# FONTS
# --------------------------------------------------

title_font = pygame.font.Font(None, 96)
big_font = pygame.font.Font(None, 64)
font = pygame.font.Font(None, 36)
small_font = pygame.font.Font(None, 24)
label_font = pygame.font.Font(None, 20)

# Tile digits shrink as numbers get longer
TILE_FONTS = {
    1: pygame.font.Font(None, 72),
    2: pygame.font.Font(None, 68),
    3: pygame.font.Font(None, 58),
    4: pygame.font.Font(None, 46),
    5: pygame.font.Font(None, 38),
}

