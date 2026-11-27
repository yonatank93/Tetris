import argparse
from pathlib import Path
import json
import random

import pygame

try:
    from .shapes import shapes, shape_colors
except ImportError:
    from shapes import shapes, shape_colors

# Screen size
FILE_DIR = Path(__file__).parent
SCORE_FILE = FILE_DIR / "scores.txt"
with open(FILE_DIR / "screen.json", "r") as f:
    screen = json.load(f)
screen_width = screen["screen_width"]
screen_height = screen["screen_height"]
play_width = screen["play_width"]
play_height = screen["play_height"]
block_size = screen["block_size"]
BOTTOM_MARGIN = 20
top_left_x = (screen_width - play_width) // 2
top_left_y = screen_height - play_height - BOTTOM_MARGIN

USE_UNIFORM_PIECE_COLOR = screen.get("use_uniform_piece_color", True)
UNIFORM_PIECE_COLOR = tuple(screen.get("uniform_piece_color", (70, 175, 225)))
BLOCK_OUTLINE_COLOR = tuple(screen.get("block_outline_color", (235, 245, 255)))
BLOCK_OUTLINE_WIDTH = screen.get("block_outline_width", 2)

LINE_CLEAR_ANIMATION_ENABLED = screen.get("line_clear_animation", True)
LINE_CLEAR_FLASH_DURATION_MS = 100
LINE_CLEAR_ANIM_DURATION_MS = 260
LINE_CLEAR_FLASH_COLOR = (255, 255, 255)
LINE_CLEAR_SWEEP_COLOR = (225, 245, 255)


pygame.font.init()


def get_piece_color(shape, use_uniform=None):
    if use_uniform is None:
        use_uniform = USE_UNIFORM_PIECE_COLOR
    if use_uniform:
        return UNIFORM_PIECE_COLOR
    return shape_colors[shapes.index(shape)]


def draw_block(
    surface,
    color,
    rect,
    outline_color=BLOCK_OUTLINE_COLOR,
    outline_width=BLOCK_OUTLINE_WIDTH,
):
    pygame.draw.rect(surface, color, rect, 0)
    if outline_width > 0:
        pygame.draw.rect(surface, outline_color, rect, outline_width)


class Piece(object):  # *
    def __init__(self, x, y, shape):
        self.x = x
        self.y = y
        self.shape = shape
        self.color = get_piece_color(shape)
        self.rotation = 0


def create_grid(locked_pos=None):  # *
    if locked_pos is None:
        locked_pos = {}
    grid = [[(0, 0, 0) for _ in range(10)] for _ in range(20)]

    for i in range(len(grid)):
        for j in range(len(grid[i])):
            if (j, i) in locked_pos:
                c = locked_pos[(j, i)]
                grid[i][j] = c
    return grid


def convert_shape_format(shape):
    positions = []
    format = shape.shape[shape.rotation % len(shape.shape)]

    for i, line in enumerate(format):
        row = list(line)
        for j, column in enumerate(row):
            if column == "0":
                positions.append((shape.x + j, shape.y + i))

    for i, pos in enumerate(positions):
        positions[i] = (pos[0] - 2, pos[1] - 4)

    return positions


def valid_space(shape, grid):
    height = len(grid)
    width = len(grid[0])
    formatted = convert_shape_format(shape)

    for x, y in formatted:
        if x < 0 or x >= width or y >= height:
            return False
        if y >= 0 and grid[y][x] != (0, 0, 0):
            return False
    return True


def check_lost(positions):
    for pos in positions:
        x, y = pos
        if y < 1:
            return True

    return False


def get_shape():
    return Piece(5, 0, random.choice(shapes))


FPS = 60
HORIZONTAL_REPEAT_DELAY_MS = 170
HORIZONTAL_REPEAT_INTERVAL_MS = 50
SOFT_DROP_INTERVAL_MS = 50

_FONT_CACHE = {}


def get_font(size, bold=False):
    if not pygame.font.get_init():
        pygame.font.init()
        _FONT_CACHE.clear()
    key = (size, bold)
    font = _FONT_CACHE.get(key)
    if font is None:
        font = pygame.font.SysFont("comicsans", size, bold=bold)
        _FONT_CACHE[key] = font
    return font


def clear_font_cache():
    _FONT_CACHE.clear()


class KeyRepeat:
    def __init__(self, delay_ms, interval_ms):
        self.delay_ms = delay_ms
        self.interval_ms = interval_ms
        self.active = False
        self.elapsed_ms = 0
        self.repeating = False
        self.just_pressed = False

    def press(self):
        self.active = True
        self.elapsed_ms = 0
        self.repeating = False
        self.just_pressed = True

    def release(self):
        self.active = False
        self.elapsed_ms = 0
        self.repeating = False
        self.just_pressed = False

    def update(self, dt_ms):
        if not self.active:
            return 0
        if self.just_pressed:
            self.just_pressed = False
            return 0
        self.elapsed_ms += dt_ms
        triggers = 0
        if not self.repeating:
            if self.elapsed_ms >= self.delay_ms:
                self.elapsed_ms -= self.delay_ms
                self.repeating = True
                triggers += 1
        if self.repeating and self.interval_ms > 0:
            while self.elapsed_ms >= self.interval_ms:
                self.elapsed_ms -= self.interval_ms
                triggers += 1
        return triggers


def draw_centered_text(surface, text, font, color, center_x, y):
    label = font.render(text, 1, color)
    rect = label.get_rect(midtop=(int(center_x), int(y)))
    surface.blit(label, rect)
    return rect


def draw_text_middle(surface, text, size, color):
    font = get_font(size, bold=True)
    label = font.render(text, 1, color)

    surface.blit(
        label,
        (
            top_left_x + play_width / 2 - (label.get_width() / 2),
            top_left_y + play_height / 2 - label.get_height() / 2,
        ),
    )


def draw_grid(surface, grid):
    sx = top_left_x
    sy = top_left_y

    for i in range(len(grid)):
        pygame.draw.line(
            surface,
            (128, 128, 128),
            (sx, sy + i * block_size),
            (sx + play_width - 1, sy + i * block_size),
        )
    if grid:
        for j in range(len(grid[0])):
            pygame.draw.line(
                surface,
                (128, 128, 128),
                (sx + j * block_size, sy),
                (sx + j * block_size, sy + play_height - 1),
            )


def find_full_rows(grid):
    return [i for i in range(len(grid)) if (0, 0, 0) not in grid[i]]


def remove_and_shift_rows(locked, cleared_rows):
    if not cleared_rows:
        return 0

    cleared_set = set(cleared_rows)
    for pos in list(locked):
        if pos[1] in cleared_set:
            del locked[pos]

    for key in sorted(list(locked), key=lambda pos: pos[1], reverse=True):
        x, y = key
        shift = sum(1 for row_idx in cleared_rows if row_idx > y)
        if shift > 0:
            locked[(x, y + shift)] = locked.pop(key)

    return len(cleared_rows)


def clear_rows(grid, locked):
    return remove_and_shift_rows(locked, find_full_rows(grid))


def apply_line_clear_animation(grid, clearing_rows, elapsed_ms):
    if not clearing_rows or not grid:
        return grid

    num_cols = len(grid[0])
    half = num_cols // 2

    if elapsed_ms < LINE_CLEAR_FLASH_DURATION_MS:
        for row_idx in clearing_rows:
            for col in range(num_cols):
                grid[row_idx][col] = LINE_CLEAR_FLASH_COLOR
        return grid

    sweep_duration = max(1, LINE_CLEAR_ANIM_DURATION_MS - LINE_CLEAR_FLASH_DURATION_MS)
    sweep_elapsed = elapsed_ms - LINE_CLEAR_FLASH_DURATION_MS
    step = min(half - 1, int((sweep_elapsed / sweep_duration) * half))

    for row_idx in clearing_rows:
        for col in range(num_cols):
            dist = min(abs(col - (half - 1)), abs(col - half))
            if dist <= step:
                grid[row_idx][col] = (0, 0, 0)
            else:
                grid[row_idx][col] = LINE_CLEAR_SWEEP_COLOR
    return grid


NEXT_PIECES_COUNT = 3
PREVIEW_BLOCK_SIZE = 24
PREVIEW_SLOT_HEIGHT = 130


def create_next_pieces(count=NEXT_PIECES_COUNT):
    return [get_shape() for _ in range(count)]


def pop_next_piece(next_pieces):
    piece = next_pieces.pop(0)
    next_pieces.append(get_shape())
    return piece


def get_shape_preview_rects(
    shape, center_x, top_y, cell_size=block_size, slot_height=None
):
    shape_format = shape.shape[shape.rotation % len(shape.shape)]
    cells = [
        (j, i)
        for i, line in enumerate(shape_format)
        for j, column in enumerate(line)
        if column == "0"
    ]
    if not cells:
        return []

    min_j = min(j for j, _ in cells)
    max_j = max(j for j, _ in cells)
    min_i = min(i for _, i in cells)
    max_i = max(i for _, i in cells)

    piece_width = (max_j - min_j + 1) * cell_size
    piece_height = (max_i - min_i + 1) * cell_size
    start_x = int(center_x - piece_width / 2)
    if slot_height is not None:
        start_y = int(top_y + (slot_height - piece_height) / 2)
    else:
        start_y = int(top_y)

    return [
        pygame.Rect(
            start_x + (j - min_j) * cell_size,
            start_y + (i - min_i) * cell_size,
            cell_size,
            cell_size,
        )
        for j, i in cells
    ]


def draw_next_shape(shape, surface):
    font = get_font(28)
    right_panel_x = top_left_x + play_width
    right_panel_center_x = right_panel_x + (screen_width - right_panel_x) / 2

    heading_rect = draw_centered_text(
        surface, "Next Shape", font, (255, 255, 255), right_panel_center_x, top_left_y + 120
    )

    preview_rects = get_shape_preview_rects(
        shape, right_panel_center_x, heading_rect.bottom + 20
    )
    for rect in preview_rects:
        draw_block(surface, shape.color, rect)

    return heading_rect, preview_rects


def draw_next_shapes(next_pieces, surface):
    font = get_font(28)
    right_panel_x = top_left_x + play_width
    right_panel_center_x = right_panel_x + (screen_width - right_panel_x) / 2

    heading_rect = draw_centered_text(
        surface,
        "Next Shapes",
        font,
        (255, 255, 255),
        right_panel_center_x,
        top_left_y + 40,
    )

    slots_top = heading_rect.bottom + 15
    all_preview_rects = []
    for idx, shape in enumerate(next_pieces):
        slot_top = slots_top + idx * PREVIEW_SLOT_HEIGHT
        preview_rects = get_shape_preview_rects(
            shape,
            right_panel_center_x,
            slot_top,
            cell_size=PREVIEW_BLOCK_SIZE,
            slot_height=PREVIEW_SLOT_HEIGHT,
        )
        for rect in preview_rects:
            draw_block(surface, shape.color, rect)
        all_preview_rects.append(preview_rects)

    return heading_rect, all_preview_rects


def update_score(nscore, score_file=SCORE_FILE):
    score = max_score(score_file)

    with open(score_file, "w") as f:
        f.write(f"{max(score, nscore)}\n")


def max_score(score_file=SCORE_FILE):
    try:
        with open(score_file, "r") as f:
            content = f.readline().strip()
        return int(content) if content else 0
    except (FileNotFoundError, ValueError):
        return 0


CONTROLS_GUIDE = [
    ("Left/Right, A/D", "Move"),
    ("Down / S", "Soft Drop"),
    ("Up / W", "Rotate CW"),
    ("Z", "Rotate CCW"),
    ("Space", "Hard Drop"),
    ("P / Esc", "Pause"),
    ("R", "Restart"),
    ("C", "Colors"),
    ("V", "Clear FX"),
    ("Ctrl+Q", "Quit"),
]


def draw_controls_guide(surface, top_y):
    left_margin = 24
    right_margin = top_left_x - 24
    left_panel_center_x = top_left_x / 2

    pygame.draw.line(
        surface, (90, 90, 90), (left_margin, int(top_y)), (right_margin, int(top_y)), 1
    )

    heading_font = get_font(22, bold=True)
    heading_rect = draw_centered_text(
        surface, "Controls", heading_font, (255, 255, 255), left_panel_center_x, top_y + 10
    )

    row_font = get_font(16)
    row_y = heading_rect.bottom + 8
    row_rects = []
    for key_text, action_text in CONTROLS_GUIDE:
        if key_text == "V":
            action_text = "Anim: On" if LINE_CLEAR_ANIMATION_ENABLED else "Anim: Off"
        key_label = row_font.render(key_text, 1, (135, 206, 250))
        action_label = row_font.render(action_text, 1, (215, 215, 215))

        key_rect = key_label.get_rect(topleft=(left_margin, int(row_y)))
        action_rect = action_label.get_rect(topright=(right_margin, int(row_y)))

        surface.blit(key_label, key_rect)
        surface.blit(action_label, action_rect)
        row_rects.append((key_rect, action_rect))

        row_y += max(key_rect.height, action_rect.height) + 4

    return heading_rect, row_rects


def draw_window(surface, grid, score=0, last_score=0):
    surface.fill((0, 0, 0))

    title_font = get_font(48)
    title_label = title_font.render("Tetris", 1, (255, 255, 255))
    title_rect = title_label.get_rect(
        center=(top_left_x + play_width // 2, top_left_y // 2)
    )
    surface.blit(title_label, title_rect)

    # Left panel: High Score, Score, and Controls guide
    label_font = get_font(26)
    left_panel_center_x = top_left_x / 2

    high_score_label_rect = draw_centered_text(
        surface,
        "High Score",
        label_font,
        (255, 255, 255),
        left_panel_center_x,
        top_left_y + 40,
    )
    high_score_val_rect = draw_centered_text(
        surface,
        str(last_score),
        label_font,
        (255, 255, 255),
        left_panel_center_x,
        high_score_label_rect.bottom + 4,
    )

    score_label_rect = draw_centered_text(
        surface,
        "Score",
        label_font,
        (255, 255, 255),
        left_panel_center_x,
        high_score_val_rect.bottom + 24,
    )
    score_val_rect = draw_centered_text(
        surface,
        str(score),
        label_font,
        (255, 255, 255),
        left_panel_center_x,
        score_label_rect.bottom + 4,
    )

    controls_heading_rect, controls_rows = draw_controls_guide(
        surface, score_val_rect.bottom + 24
    )

    draw_grid(surface, grid)

    for i in range(len(grid)):
        for j in range(len(grid[i])):
            if grid[i][j] != (0, 0, 0):
                cell_rect = pygame.Rect(
                    top_left_x + j * block_size,
                    top_left_y + i * block_size,
                    block_size,
                    block_size,
                )
                draw_block(surface, grid[i][j], cell_rect)

    pygame.draw.rect(
        surface, (255, 0, 0), (top_left_x, top_left_y, play_width, play_height), 5
    )

    return {
        "title": title_rect,
        "high_score_label": high_score_label_rect,
        "high_score_value": high_score_val_rect,
        "score_label": score_label_rect,
        "score_value": score_val_rect,
        "controls_heading": controls_heading_rect,
        "controls_rows": controls_rows,
    }


MIN_FALL_SPEED = 0.12
FALL_SPEED_STEP = 0.005
LEVEL_UP_INTERVAL_MS = 5000


def update_fall_speed(level_time, fall_speed):
    if level_time > LEVEL_UP_INTERVAL_MS:
        level_time = 0
        if fall_speed > MIN_FALL_SPEED:
            fall_speed = max(MIN_FALL_SPEED, round(fall_speed - FALL_SPEED_STEP, 6))
    return level_time, fall_speed


def try_move_piece(piece, grid, dx=0, dy=0):
    piece.x += dx
    piece.y += dy
    if not valid_space(piece, grid):
        piece.x -= dx
        piece.y -= dy
        return False
    return True


def try_rotate_piece(piece, grid, direction=1):
    piece.rotation += direction
    if not valid_space(piece, grid):
        piece.rotation -= direction
        return False
    return True


def hard_drop(piece, grid):
    dropped = 0
    while try_move_piece(piece, grid, dy=1):
        dropped += 1
    return dropped


def is_quit_shortcut(event, allow_plain_q=False):
    if event.type != pygame.KEYDOWN or event.key != pygame.K_q:
        return False
    mod = getattr(event, "mod", 0)
    if mod & pygame.KMOD_CTRL:
        return True
    return allow_plain_q


def toggle_color_mode(current_piece, next_pieces, locked_positions=None):
    global USE_UNIFORM_PIECE_COLOR
    USE_UNIFORM_PIECE_COLOR = not USE_UNIFORM_PIECE_COLOR
    if current_piece is not None:
        current_piece.color = get_piece_color(current_piece.shape)
    for piece in next_pieces:
        piece.color = get_piece_color(piece.shape)
    if USE_UNIFORM_PIECE_COLOR and locked_positions is not None:
        for pos in locked_positions:
            locked_positions[pos] = UNIFORM_PIECE_COLOR
    return USE_UNIFORM_PIECE_COLOR


def toggle_line_clear_animation():
    global LINE_CLEAR_ANIMATION_ENABLED
    LINE_CLEAR_ANIMATION_ENABLED = not LINE_CLEAR_ANIMATION_ENABLED
    return LINE_CLEAR_ANIMATION_ENABLED


PAUSE_KEYS = (pygame.K_p, pygame.K_ESCAPE)
MODIFIER_KEYS = (
    pygame.K_LCTRL,
    pygame.K_RCTRL,
    pygame.K_LSHIFT,
    pygame.K_RSHIFT,
    pygame.K_LALT,
    pygame.K_RALT,
    pygame.K_LMETA,
    pygame.K_RMETA,
)


def draw_pause_overlay(surface):
    overlay = pygame.Surface((play_width, play_height), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 185))
    surface.blit(overlay, (top_left_x, top_left_y))

    center_x = top_left_x + play_width / 2
    center_y = top_left_y + play_height / 2

    title_font = get_font(44, bold=True)
    hint_font = get_font(20)

    title_label = title_font.render("PAUSED", 1, (255, 255, 255))
    title_rect = title_label.get_rect(center=(int(center_x), int(center_y - 50)))
    surface.blit(title_label, title_rect)

    hints = ["P / Esc : Resume", "R : Restart", "Q : Quit"]
    hint_rects = []
    hint_y = title_rect.bottom + 18
    for text in hints:
        rect = draw_centered_text(surface, text, hint_font, (215, 215, 215), center_x, hint_y)
        hint_rects.append(rect)
        hint_y = rect.bottom + 8

    combined_hint_rect = hint_rects[0].unionall(hint_rects[1:])
    return title_rect, combined_hint_rect


def main(win):  # *
    last_score = max_score()
    locked_positions = {}
    grid = create_grid(locked_positions)

    change_piece = False
    run = True
    quit_game = False
    paused = False
    clearing_rows = []
    clear_anim_elapsed = 0
    current_piece = get_shape()
    next_pieces = create_next_pieces()
    clock = pygame.time.Clock()
    fall_time = 0
    fall_speed = 1.0
    level_time = 0
    score = 0

    left_repeat = KeyRepeat(HORIZONTAL_REPEAT_DELAY_MS, HORIZONTAL_REPEAT_INTERVAL_MS)
    right_repeat = KeyRepeat(HORIZONTAL_REPEAT_DELAY_MS, HORIZONTAL_REPEAT_INTERVAL_MS)
    down_repeat = KeyRepeat(SOFT_DROP_INTERVAL_MS, SOFT_DROP_INTERVAL_MS)

    while run:
        grid = create_grid(locked_positions)
        dt = clock.tick(FPS)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                if score > last_score:
                    update_score(score)
                run = False
                quit_game = True
                break

            if event.type == pygame.KEYDOWN:
                if is_quit_shortcut(event, allow_plain_q=paused):
                    if score > last_score:
                        update_score(score)
                    run = False
                    quit_game = True
                    break

                if event.key in PAUSE_KEYS:
                    paused = not paused
                    left_repeat.release()
                    right_repeat.release()
                    down_repeat.release()
                    continue

                if event.key == pygame.K_r:
                    if score > last_score:
                        update_score(score)
                        last_score = max_score()
                    locked_positions = {}
                    grid = create_grid(locked_positions)
                    current_piece = get_shape()
                    next_pieces = create_next_pieces()
                    change_piece = False
                    paused = False
                    clearing_rows = []
                    clear_anim_elapsed = 0
                    fall_time = 0
                    fall_speed = 1.0
                    level_time = 0
                    score = 0
                    left_repeat.release()
                    right_repeat.release()
                    down_repeat.release()
                    continue

                if event.key == pygame.K_c:
                    toggle_color_mode(current_piece, next_pieces, locked_positions)
                    continue

                if event.key == pygame.K_v:
                    enabled = toggle_line_clear_animation()
                    if not enabled and clearing_rows:
                        score += remove_and_shift_rows(locked_positions, clearing_rows) * 10
                        clearing_rows = []
                        clear_anim_elapsed = 0
                        current_piece = pop_next_piece(next_pieces)
                        fall_time = 0
                        grid = create_grid(locked_positions)
                    continue

                if paused or clearing_rows:
                    continue

                if event.key in (pygame.K_LEFT, pygame.K_a):
                    try_move_piece(current_piece, grid, dx=-1)
                    left_repeat.press()
                    right_repeat.release()
                elif event.key in (pygame.K_RIGHT, pygame.K_d):
                    try_move_piece(current_piece, grid, dx=1)
                    right_repeat.press()
                    left_repeat.release()
                elif event.key in (pygame.K_DOWN, pygame.K_s):
                    if try_move_piece(current_piece, grid, dy=1):
                        fall_time = 0
                    elif current_piece.y >= 0:
                        change_piece = True
                    down_repeat.press()
                elif event.key in (pygame.K_UP, pygame.K_w):
                    try_rotate_piece(current_piece, grid, direction=1)
                elif event.key == pygame.K_z:
                    try_rotate_piece(current_piece, grid, direction=-1)
                elif event.key == pygame.K_SPACE:
                    hard_drop(current_piece, grid)
                    fall_time = 0
                    change_piece = True
                    down_repeat.release()

            elif event.type == pygame.KEYUP:
                if event.key in (pygame.K_LEFT, pygame.K_a):
                    left_repeat.release()
                elif event.key in (pygame.K_RIGHT, pygame.K_d):
                    right_repeat.release()
                elif event.key in (pygame.K_DOWN, pygame.K_s):
                    down_repeat.release()

        if not run:
            break

        if clearing_rows:
            if not paused:
                clear_anim_elapsed += dt
                if clear_anim_elapsed >= LINE_CLEAR_ANIM_DURATION_MS:
                    score += remove_and_shift_rows(locked_positions, clearing_rows) * 10
                    clearing_rows = []
                    clear_anim_elapsed = 0
                    current_piece = pop_next_piece(next_pieces)
                    fall_time = 0
                    grid = create_grid(locked_positions)

            if clearing_rows:
                apply_line_clear_animation(grid, clearing_rows, clear_anim_elapsed)

        if not clearing_rows:
            if not paused and not change_piece:
                fall_time += dt
                level_time += dt

                level_time, fall_speed = update_fall_speed(level_time, fall_speed)

                if fall_time / 1000 > fall_speed:
                    fall_time = 0
                    if (
                        not try_move_piece(current_piece, grid, dy=1)
                        and current_piece.y >= 0
                    ):
                        change_piece = True

                for _ in range(left_repeat.update(dt)):
                    try_move_piece(current_piece, grid, dx=-1)
                for _ in range(right_repeat.update(dt)):
                    try_move_piece(current_piece, grid, dx=1)
                for _ in range(down_repeat.update(dt)):
                    if try_move_piece(current_piece, grid, dy=1):
                        fall_time = 0
                    elif current_piece.y >= 0:
                        change_piece = True
                        break

            shape_pos = convert_shape_format(current_piece)

            for i in range(len(shape_pos)):
                x, y = shape_pos[i]
                if y > -1:
                    grid[y][x] = current_piece.color

            if not paused and change_piece:
                for pos in shape_pos:
                    p = (pos[0], pos[1])
                    locked_positions[p] = current_piece.color
                change_piece = False
                fall_time = 0
                full_rows = find_full_rows(grid)
                if full_rows and LINE_CLEAR_ANIMATION_ENABLED:
                    clearing_rows = full_rows
                    clear_anim_elapsed = 0
                    current_piece = None
                    down_repeat.release()
                    apply_line_clear_animation(grid, clearing_rows, clear_anim_elapsed)
                else:
                    score += remove_and_shift_rows(locked_positions, full_rows) * 10
                    current_piece = pop_next_piece(next_pieces)

        draw_window(win, grid, score, last_score)
        draw_next_shapes(next_pieces, win)
        if paused:
            draw_pause_overlay(win)
        pygame.display.update()

        if not paused and not clearing_rows and check_lost(locked_positions):
            draw_text_middle(win, "YOU LOST!", 80, (255, 255, 255))
            pygame.display.update()
            pygame.time.delay(1500)
            run = False
            update_score(score)

    return not quit_game


def draw_main_menu(surface):
    surface.fill((0, 0, 0))
    center_x = screen_width / 2
    center_y = screen_height / 2

    title_font = get_font(54, bold=True)
    hint_font = get_font(22)

    title_label = title_font.render("Press Any Key To Play", 1, (255, 255, 255))
    title_rect = title_label.get_rect(center=(int(center_x), int(center_y - 24)))
    surface.blit(title_label, title_rect)

    hint_rect = draw_centered_text(
        surface, "Q or Ctrl+Q to Quit", hint_font, (195, 195, 195), center_x, title_rect.bottom + 20
    )
    return title_rect, hint_rect


def main_menu(win):  # *
    run = True
    clock = pygame.time.Clock()
    while run:
        clock.tick(FPS)
        draw_main_menu(win)
        pygame.display.update()
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                run = False
                break
            if event.type == pygame.KEYDOWN:
                if is_quit_shortcut(event, allow_plain_q=True):
                    run = False
                    break
                if event.key in MODIFIER_KEYS:
                    continue
                if not main(win):
                    run = False
                    break

    clear_font_cache()
    pygame.quit()


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        prog="tetris",
        description="Play Tetris in Pygame.",
    )
    parser.add_argument(
        "--multicolor",
        action="store_true",
        help="Use classic multi-color pieces instead of uniform color with outline.",
    )
    parser.add_argument(
        "--no-animation",
        action="store_true",
        help="Disable line-clear animation for instant row clears.",
    )
    return parser.parse_args(argv)


def run_game(argv=None):
    global USE_UNIFORM_PIECE_COLOR, LINE_CLEAR_ANIMATION_ENABLED
    args = parse_args(argv)
    if args.multicolor:
        USE_UNIFORM_PIECE_COLOR = False
    if args.no_animation:
        LINE_CLEAR_ANIMATION_ENABLED = False
    pygame.init()
    win = pygame.display.set_mode((screen_width, screen_height))
    pygame.display.set_caption("Tetris")
    main_menu(win)


if __name__ == "__main__":
    run_game()
