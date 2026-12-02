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

# --------------------------------------------------
# COLORS
# --------------------------------------------------

BACKGROUND = (20, 20, 20)
HUD_COLOR = (28, 28, 28)
BORDER_COLOR = (65, 65, 65)

BOARD_COLOR = (60, 56, 50)
EMPTY_CELL = (84, 78, 70)

TEXT_COLOR = (240, 240, 240)
MUTED_TEXT = (170, 170, 170)
ACCENT = (237, 194, 46)

DARK_DIGITS = (119, 110, 101)
LIGHT_DIGITS = (249, 246, 242)

BUTTON_COLOR = (143, 122, 102)
BUTTON_HOVER = (170, 148, 126)
BUTTON_TEXT = (249, 246, 242)

TILE_COLORS = {
    2: (238, 228, 218),
    4: (237, 224, 200),
    8: (242, 177, 121),
    16: (245, 149, 99),
    32: (246, 124, 95),
    64: (246, 94, 59),
    128: (237, 207, 114),
    256: (237, 204, 97),
    512: (237, 200, 80),
    1024: (237, 197, 63),
    2048: (237, 194, 46),
}
SUPER_TILE = (150, 90, 200)  # anything past 2048

# --------------------------------------------------
# BUTTONS
# --------------------------------------------------

new_game_button = pygame.Rect(WIDTH - 22 - 140, 100, 140, 40)

# --------------------------------------------------
# BEST SCORE (browser localStorage when running in pygbag)
# --------------------------------------------------

def load_best():
    if sys.platform == "emscripten":
        try:
            import platform
            value = platform.window.localStorage.getItem(BEST_KEY)
            return int(value) if value else 0
        except Exception:
            pass
    return 0


def save_best(value):
    if sys.platform == "emscripten":
        try:
            import platform
            platform.window.localStorage.setItem(BEST_KEY, str(value))
        except Exception:
            pass