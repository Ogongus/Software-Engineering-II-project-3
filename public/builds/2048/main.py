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

# --------------------------------------------------
# BOARD LOGIC
# --------------------------------------------------

def new_grid():
    """Grid is a list of rows; row 0 is the TOP row. 0 = empty."""

    return [[0] * SIZE for _ in range(SIZE)]

def empty_cells(grid):
    return [
        (r, c)
        for r in range(SIZE)
        for c in range(SIZE)
        if grid[r][c] == 0
    ]

def add_random_tile(grid):
    """Drop a 2 (90%) or 4 (10%) in a random empty cell."""

    cells = empty_cells(grid)

    if not cells:
        return None

    r, c = random.choice(cells)
    grid[r][c] = 4 if random.random() < 0.1 else 2
    return r, c

def lines_for(direction):
    """Cell coordinates for each line, ordered from the edge tiles slide toward."""

    lines = []

    for i in range(SIZE):
        if direction == LEFT:
            lines.append([(i, c) for c in range(SIZE)])
        elif direction == RIGHT:
            lines.append([(i, c) for c in range(SIZE - 1, -1, -1)])
        elif direction == UP:
            lines.append([(r, i) for r in range(SIZE)])
        else:
            lines.append([(r, i) for r in range(SIZE - 1, -1, -1)])

    return lines

def slide(grid, direction):
    """
    Apply a move. Returns (new_grid, points, moves, merged, changed)
      moves  = [(value, (from_r, from_c), (to_r, to_c)), ...] for animation
      merged = set of cells that hold a freshly merged tile
    """

    result = new_grid()
    points = 0
    moves = []
    merged = set()
    changed = False

    for line in lines_for(direction):

        # Each entry: [value, [source cells], already_merged]
        packed = []

        for r, c in line:
            value = grid[r][c]

            if value == 0:
                continue

            if packed and packed[-1][0] == value and not packed[-1][2]:
                packed[-1][0] *= 2
                packed[-1][1].append((r, c))
                packed[-1][2] = True
            else:
                packed.append([value, [(r, c)], False])

        for i, (value, sources, did_merge) in enumerate(packed):
            dest = line[i]
            result[dest[0]][dest[1]] = value

            for src in sources:
                moves.append((grid[src[0]][src[1]], src, dest))
                if src != dest:
                    changed = True

            if did_merge:
                merged.add(dest)
                points += value

    return result, points, moves, merged, changed

def can_move(grid):
    if empty_cells(grid):
        return True

    for r in range(SIZE):
        for c in range(SIZE):
            if c + 1 < SIZE and grid[r][c] == grid[r][c + 1]:
                return True
            if r + 1 < SIZE and grid[r][c] == grid[r + 1][c]:
                return True

    return False

def has_tile(grid, value):
    return any(value in row for row in grid)

# --------------------------------------------------
# DRAWING HELPERS
# --------------------------------------------------

def cell_pos(row, col):
    """Top-left pixel of a cell."""

    x = BOARD_LEFT + GAP + col * (CELL_SIZE + GAP)
    y = BOARD_TOP + GAP + row * (CELL_SIZE + GAP)
    return x, y

def ease_out(t):
    return 1 - (1 - t) ** 3

_tile_cache = {}

def tile_surface(value):
    """Pre-rendered tile, cached per value so scaling is cheap."""

    if value in _tile_cache:
        return _tile_cache[value]

    surf = pygame.Surface((CELL_SIZE, CELL_SIZE), pygame.SRCALPHA)
    color = TILE_COLORS.get(value, SUPER_TILE)

    pygame.draw.rect(surf, color, surf.get_rect(), border_radius=8)

    digits = len(str(value))
    tile_font = TILE_FONTS[min(digits, 5)]
    text_color = DARK_DIGITS if value <= 4 else LIGHT_DIGITS

    text = tile_font.render(str(value), True, text_color)
    surf.blit(text, text.get_rect(center=(CELL_SIZE // 2, CELL_SIZE // 2 + 2)))

    _tile_cache[value] = surf
    return surf

def draw_tile(value, x, y, scale=1.0):
    """Draw a tile whose unscaled top-left corner is (x, y)."""

    surf = tile_surface(value)

    if abs(scale - 1.0) > 0.01:
        size = max(1, int(CELL_SIZE * scale))
        surf = pygame.transform.smoothscale(surf, (size, size))

    center = (int(x) + CELL_SIZE // 2, int(y) + CELL_SIZE // 2)
    screen.blit(surf, surf.get_rect(center=center))

def draw_button(rect, label):
    if rect.collidepoint(pygame.mouse.get_pos()):
        color = BUTTON_HOVER
    else:
        color = BUTTON_COLOR

    pygame.draw.rect(screen, color, rect, border_radius=6)

    text = small_font.render(label, True, BUTTON_TEXT)
    screen.blit(text, text.get_rect(center=rect.center))

def draw_centered(text_surface, center):
    screen.blit(text_surface, text_surface.get_rect(center=center))

#---------------------------------------------------
# DRAWING
# --------------------------------------------------

def draw_score_box(rect, label, value):
    pygame.draw.rect(screen, BOARD_COLOR, rect, border_radius=6)

    draw_centered(
        label_font.render(label, True, MUTED_TEXT),
        (rect.centerx, rect.top + 14)
    )
    draw_centered(
        font.render(str(value), True, TEXT_COLOR),
        (rect.centerx, rect.top + 38)
    )

def draw_hud(score, best, popups, now):
    pygame.draw.rect(screen, HUD_COLOR, (0, 0, WIDTH, 150))
    pygame.draw.line(screen, BORDER_COLOR, (0, 150), (WIDTH, 150), 2)

    title = title_font.render("2048", True, ACCENT)
    screen.blit(title, (BOARD_LEFT, 20))

    screen.blit(
        small_font.render("Join the tiles, get to 2048!", True, MUTED_TEXT),
        (BOARD_LEFT + 2, 112)
    )

    # Both boxes right-aligned with the New Game button
    best_rect = pygame.Rect(0, 24, 100, 58)
    best_rect.right = new_game_button.right
    score_rect = pygame.Rect(0, 24, 100, 58)
    score_rect.right = best_rect.left - 10

    draw_score_box(score_rect, "SCORE", score)
    draw_score_box(best_rect, "BEST", best)

    draw_button(new_game_button, "New Game")

    # "+points" floating up from the score box
    for popup in popups:
        t = (now - popup["start"]) / 700
        if t >= 1:
            continue

        text = font.render(f"+{popup['points']}", True, TEXT_COLOR)
        text.set_alpha(int(255 * (1 - t)))
        draw_centered(text, (score_rect.centerx, score_rect.top + 38 - int(40 * t)))

def draw_board(grid, anim, now):
    pygame.draw.rect(
        screen,
        BOARD_COLOR,
        (BOARD_LEFT, BOARD_TOP, BOARD_SIZE, BOARD_SIZE),
        border_radius=10
    )

    for r in range(SIZE):
        for c in range(SIZE):
            x, y = cell_pos(r, c)
            pygame.draw.rect(
                screen,
                EMPTY_CELL,
                (x, y, CELL_SIZE, CELL_SIZE),
                border_radius=8
            )

    elapsed = now - anim["start"] if anim else None

    # Phase 1: old tiles sliding toward their destinations
    if anim and elapsed < SLIDE_MS:
        p = ease_out(elapsed / SLIDE_MS)

        for value, src, dest in anim["moves"]:
            sx, sy = cell_pos(*src)
            dx, dy = cell_pos(*dest)
            draw_tile(value, sx + (dx - sx) * p, sy + (dy - sy) * p)

        return

    # Phase 2: settled grid, with new tiles growing and merges popping
    pop_t = None
    if anim:
        pop_t = min((elapsed - SLIDE_MS) / POP_MS, 1.0)

    for r in range(SIZE):
        for c in range(SIZE):
            value = grid[r][c]

            if value == 0:
                continue

            scale = 1.0

            if pop_t is not None:
                if (r, c) in anim["spawn"]:
                    scale = ease_out(pop_t)
                elif (r, c) in anim["merged"]:
                    scale = 1.0 + 0.18 * math.sin(math.pi * pop_t)

            x, y = cell_pos(r, c)
            draw_tile(value, x, y, scale)

def draw_overlay(title, color, lines, alpha):
    """Translucent panel over the board, fading in."""

    shade = pygame.Surface((BOARD_SIZE, BOARD_SIZE), pygame.SRCALPHA)
    shade.fill((20, 20, 20, int(195 * alpha)))
    screen.blit(shade, (BOARD_LEFT, BOARD_TOP))

    center_x = BOARD_LEFT + BOARD_SIZE // 2
    center_y = BOARD_TOP + BOARD_SIZE // 2

    title_surf = big_font.render(title, True, color)
    title_surf.set_alpha(int(255 * alpha))
    draw_centered(title_surf, (center_x, center_y - 40))

    for i, line in enumerate(lines):
        text = small_font.render(line, True, TEXT_COLOR)
        text.set_alpha(int(255 * alpha))
        draw_centered(text, (center_x, center_y + 15 + i * 28))

def draw_footer():
    draw_centered(
        small_font.render(
            "Arrows / WASD or swipe   -   U = undo   -   N = new game",
            True,
            MUTED_TEXT
        ),
        (WIDTH // 2, BOARD_TOP + BOARD_SIZE + 22)
    )

def draw_game(state, grid, score, best, anim, popups, state_since):
    now = pygame.time.get_ticks()

    screen.fill(BACKGROUND)

    draw_hud(score, best, popups, now)
    draw_board(grid, anim, now)
    draw_footer()

    # Overlays wait for the last move's animation to finish
    if state != "playing" and anim is None:
        alpha = min((now - state_since) / 400, 1.0)

        if state == "won":
            draw_overlay(
                "YOU WIN!",
                ACCENT,
                ["Enter or click = keep going", "N = new game"],
                alpha
            )
        elif state == "over":
            draw_overlay(
                "GAME OVER",
                TEXT_COLOR,
                ["R or click = try again", "U = undo last move"],
                alpha
            )

    pygame.display.update()

# --------------------------------------------------
# MAIN GAME LOOP
# --------------------------------------------------

async def main():

    grid = new_grid()
    score = 0
    best = load_best()

    state = "playing"       # "playing", "won", "over"
    state_since = 0
    keep_going = False      # player chose to continue past 2048

    anim = None             # current slide/pop animation
    pending = None          # one buffered move pressed mid-slide
    popups = []             # floating "+points"

    undo = None             # (grid, score) before the last move

    swipe_start = None

    def set_state(new_state):
        nonlocal state, state_since
        state = new_state
        state_since = pygame.time.get_ticks()

    def start_game():
        nonlocal grid, score, keep_going, anim, pending, popups, undo

        grid = new_grid()
        score = 0
        keep_going = False
        pending = None
        popups = []
        undo = None

        spawns = [add_random_tile(grid), add_random_tile(grid)]

        # New-game tiles just pop in, no slide
        anim = {
            "start": pygame.time.get_ticks() - SLIDE_MS,
            "moves": [],
            "merged": set(),
            "spawn": spawns,
        }

        set_state("playing")

    def do_move(direction):
        nonlocal grid, score, best, anim, undo

        result, points, moves, merged, changed = slide(grid, direction)

        if not changed:
            return

        undo = ([row[:] for row in grid], score)

        grid = result
        score += points

        if points:
            popups.append({"points": points, "start": pygame.time.get_ticks()})

        if score > best:
            best = score
            save_best(best)

        spawn = add_random_tile(grid)

        anim = {
            "start": pygame.time.get_ticks(),
            "moves": moves,
            "merged": merged,
            "spawn": [spawn] if spawn else [],
        }

        if not keep_going and has_tile(grid, WIN_VALUE):
            set_state("won")
        elif not can_move(grid):
            set_state("over")

    def do_undo():
        nonlocal grid, score, anim, pending, undo

        if undo is None:
            return

        grid, score = undo
        undo = None
        anim = None
        pending = None
        set_state("playing")

    def request_move(direction):
        """Move now, or buffer it if tiles are still sliding."""

        nonlocal pending

        now = pygame.time.get_ticks()

        if anim and now - anim["start"] < SLIDE_MS:
            pending = direction
        else:
            do_move(direction)

    def keep_playing():
        nonlocal keep_going
        keep_going = True
        set_state("playing")

    start_game()

    key_dirs = {
        pygame.K_UP: UP, pygame.K_w: UP,
        pygame.K_DOWN: DOWN, pygame.K_s: DOWN,
        pygame.K_LEFT: LEFT, pygame.K_a: LEFT,
        pygame.K_RIGHT: RIGHT, pygame.K_d: RIGHT,
    }

    running = True

    while running:

        # ------------------------------------------
        # INPUT
        # ------------------------------------------

        for event in pygame.event.get():

            if event.type == pygame.QUIT:
                running = False

            # Works in every state
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_n:
                    start_game()
                    continue
                if event.key in (pygame.K_u, pygame.K_BACKSPACE, pygame.K_z):
                    do_undo()
                    continue

            if (
                event.type == pygame.MOUSEBUTTONDOWN
                and event.button == 1
                and new_game_button.collidepoint(event.pos)
            ):
                start_game()
                swipe_start = None
                continue

            # PLAYING
            if state == "playing":

                if event.type == pygame.KEYDOWN and event.key in key_dirs:
                    request_move(key_dirs[event.key])

                elif (
                    event.type == pygame.MOUSEBUTTONDOWN
                    and event.button == 1
                ):
                    swipe_start = event.pos

                elif (
                    event.type == pygame.MOUSEBUTTONUP
                    and event.button == 1
                    and swipe_start is not None
                ):
                    dx = event.pos[0] - swipe_start[0]
                    dy = event.pos[1] - swipe_start[1]
                    swipe_start = None

                    if max(abs(dx), abs(dy)) >= SWIPE_MIN:
                        if abs(dx) > abs(dy):
                            request_move(RIGHT if dx > 0 else LEFT)
                        else:
                            request_move(DOWN if dy > 0 else UP)

            # WON (reached 2048)
            elif state == "won":

                if event.type == pygame.KEYDOWN and event.key in (
                    pygame.K_RETURN,
                    pygame.K_SPACE,
                    pygame.K_c,
                ):
                    keep_playing()

                elif (
                    event.type == pygame.MOUSEBUTTONDOWN
                    and event.button == 1
                ):
                    keep_playing()

            # GAME OVER
            elif state == "over":

                if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                    start_game()

                elif (
                    event.type == pygame.MOUSEBUTTONDOWN
                    and event.button == 1
                ):
                    start_game()

        # ------------------------------------------
        # UPDATE
        # ------------------------------------------

        now = pygame.time.get_ticks()

        # Run a buffered move once the slide finishes
        if pending and state == "playing":
            if anim is None or now - anim["start"] >= SLIDE_MS:
                direction, pending = pending, None
                do_move(direction)

        if anim and now - anim["start"] >= SLIDE_MS + POP_MS:
            anim = None

        popups = [p for p in popups if now - p["start"] < 700]

        # ------------------------------------------
        # DRAW
        # ------------------------------------------

        draw_game(state, grid, score, best, anim, popups, state_since)

        clock.tick(60)

        # Required for Pygbag/browser compatibility
        await asyncio.sleep(0)

    pygame.quit()

asyncio.run(main())