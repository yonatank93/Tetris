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
top_left_x = (screen_width - play_width) // 2
top_left_y = screen_height - play_height


pygame.font.init()


class Piece(object):  # *
    def __init__(self, x, y, shape):
        self.x = x
        self.y = y
        self.shape = shape
        self.color = shape_colors[shapes.index(shape)]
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


def draw_text_middle(surface, text, size, color):
    font = pygame.font.SysFont("comicsans", size, bold=True)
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
            (sx + play_width, sy + i * block_size),
        )
        for j in range(len(grid[i])):
            pygame.draw.line(
                surface,
                (128, 128, 128),
                (sx + j * block_size, sy),
                (sx + j * block_size, sy + play_height),
            )


def clear_rows(grid, locked):
    cleared_rows = [i for i in range(len(grid)) if (0, 0, 0) not in grid[i]]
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


def draw_next_shape(shape, surface):
    font = pygame.font.SysFont("comicsans", 30)
    label = font.render("Next Shape", 1, (255, 255, 255))

    sx = top_left_x + play_width + 50
    sy = top_left_y + play_height / 2 - 100
    format = shape.shape[shape.rotation % len(shape.shape)]

    for i, line in enumerate(format):
        row = list(line)
        for j, column in enumerate(row):
            if column == "0":
                pygame.draw.rect(
                    surface,
                    shape.color,
                    (sx + j * block_size, sy + i * block_size, block_size, block_size),
                    0,
                )

    surface.blit(label, (sx + 10, sy - 30))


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


def draw_window(surface, grid, score=0, last_score=0):
    surface.fill((0, 0, 0))

    pygame.font.init()
    font = pygame.font.SysFont("comicsans", 60)
    label = font.render("Tetris", 1, (255, 255, 255))

    surface.blit(label, (top_left_x + play_width / 2 - (label.get_width() / 2), 30))

    # current score
    font = pygame.font.SysFont("comicsans", 30)
    label = font.render("Score: " + str(score), 1, (255, 255, 255))

    sx = top_left_x + play_width + 50
    sy = top_left_y + play_height / 2 - 100

    surface.blit(label, (sx + 20, sy + 160))
    # last score
    label = font.render("High Score: " + str(last_score), 1, (255, 255, 255))

    sx = top_left_x - 200
    sy = top_left_y + 200

    surface.blit(label, (sx + 20, sy + 160))

    for i in range(len(grid)):
        for j in range(len(grid[i])):
            pygame.draw.rect(
                surface,
                grid[i][j],
                (
                    top_left_x + j * block_size,
                    top_left_y + i * block_size,
                    block_size,
                    block_size,
                ),
                0,
            )

    pygame.draw.rect(
        surface, (255, 0, 0), (top_left_x, top_left_y, play_width, play_height), 5
    )

    draw_grid(surface, grid)
    # pygame.display.update()


MIN_FALL_SPEED = 0.12
FALL_SPEED_STEP = 0.005
LEVEL_UP_INTERVAL_MS = 5000


def update_fall_speed(level_time, fall_speed):
    if level_time > LEVEL_UP_INTERVAL_MS:
        level_time = 0
        if fall_speed > MIN_FALL_SPEED:
            fall_speed = max(MIN_FALL_SPEED, round(fall_speed - FALL_SPEED_STEP, 6))
    return level_time, fall_speed


def main(win):  # *
    last_score = max_score()
    locked_positions = {}
    grid = create_grid(locked_positions)

    change_piece = False
    run = True
    quit_game = False
    current_piece = get_shape()
    next_piece = get_shape()
    clock = pygame.time.Clock()
    fall_time = 0
    fall_speed = 1.0
    level_time = 0
    score = 0

    move_left = False
    move_right = False
    move_down = False

    while run:
        grid = create_grid(locked_positions)
        fall_time += clock.get_rawtime()
        level_time += clock.get_rawtime()
        clock.tick()

        level_time, fall_speed = update_fall_speed(level_time, fall_speed)

        if fall_time / 1000 > fall_speed:
            fall_time = 0
            current_piece.y += 1
            if not (valid_space(current_piece, grid)) and current_piece.y > 0:
                current_piece.y -= 1
                change_piece = True

        for event in pygame.event.get():
            print(event.type == pygame.KEYDOWN)
            print(event.type == pygame.KEYUP)
            if event.type == pygame.QUIT:
                run = False
                quit_game = True
                break

            if event.type == pygame.KEYDOWN:
                if event.key in [pygame.K_LEFT, pygame.K_a]:
                    move_left = True
                    move_right = False
                if event.key in [pygame.K_RIGHT, pygame.K_d]:
                    move_right = True
                    move_left = False
                if event.key in [pygame.K_DOWN, pygame.K_s]:
                    move_down = True
                if event.key in [pygame.K_UP, pygame.K_w]:
                    current_piece.rotation += 1
                    if not (valid_space(current_piece, grid)):
                        current_piece.rotation -= 1

            elif event.type == pygame.KEYUP:
                if event.key in [pygame.K_LEFT, pygame.K_a]:
                    move_left = False
                if event.key in [pygame.K_RIGHT, pygame.K_d]:
                    move_right = False
                if event.key in [pygame.K_DOWN, pygame.K_s]:
                    move_down = False

            if move_left:
                current_piece.x -= 1
                if not (valid_space(current_piece, grid)):
                    current_piece.x += 1
            if move_right:
                current_piece.x += 1
                if not (valid_space(current_piece, grid)):
                    current_piece.x -= 1
            if move_down:
                current_piece.y += 1
                if not (valid_space(current_piece, grid)):
                    current_piece.y -= 1
                    change_piece = True

        if not run:
            break

        shape_pos = convert_shape_format(current_piece)

        for i in range(len(shape_pos)):
            x, y = shape_pos[i]
            if y > -1:
                grid[y][x] = current_piece.color

        if change_piece:
            for pos in shape_pos:
                p = (pos[0], pos[1])
                locked_positions[p] = current_piece.color
            current_piece = next_piece
            next_piece = get_shape()
            change_piece = False
            score += clear_rows(grid, locked_positions) * 10

        draw_window(win, grid, score, last_score)
        draw_next_shape(next_piece, win)
        pygame.display.update()

        if check_lost(locked_positions):
            draw_text_middle(win, "YOU LOST!", 80, (255, 255, 255))
            pygame.display.update()
            pygame.time.delay(1500)
            run = False
            update_score(score)

    return not quit_game


def main_menu(win):  # *
    run = True
    while run:
        win.fill((0, 0, 0))
        draw_text_middle(win, "Press Any Key To Play", 60, (255, 255, 255))
        pygame.display.update()
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                run = False
                break
            if event.type == pygame.KEYDOWN:
                if not main(win):
                    run = False
                    break

    pygame.quit()


def run_game():
    pygame.init()
    win = pygame.display.set_mode((screen_width, screen_height))
    pygame.display.set_caption("Tetris")
    main_menu(win)


if __name__ == "__main__":
    run_game()
