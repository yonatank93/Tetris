import random

try:
    from . import config
    from .shapes import shapes, shape_colors
except ImportError:
    import config
    from shapes import shapes, shape_colors


def get_piece_color(shape, use_uniform=None):
    if use_uniform is None:
        use_uniform = config.USE_UNIFORM_PIECE_COLOR
    if use_uniform:
        return config.UNIFORM_PIECE_COLOR
    return shape_colors[shapes.index(shape)]


class Piece(object):
    def __init__(self, x, y, shape, use_uniform=None):
        self.x = x
        self.y = y
        self.shape = shape
        self.color = get_piece_color(shape, use_uniform=use_uniform)
        self.rotation = 0


def create_grid(locked_pos=None):
    if locked_pos is None:
        locked_pos = {}
    grid = [[(0, 0, 0) for _ in range(10)] for _ in range(20)]

    for i in range(len(grid)):
        for j in range(len(grid[i])):
            if (j, i) in locked_pos:
                grid[i][j] = locked_pos[(j, i)]
    return grid


def convert_shape_format(shape):
    positions = []
    shape_format = shape.shape[shape.rotation % len(shape.shape)]

    for i, line in enumerate(shape_format):
        for j, column in enumerate(line):
            if column == "0":
                positions.append((shape.x + j, shape.y + i))

    return [(pos[0] - 2, pos[1] - 4) for pos in positions]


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
    for _, y in positions:
        if y < 1:
            return True
    return False


class SevenBagRandomizer:
    def __init__(self, rng=None):
        self._rng = rng if rng is not None else random
        self._bag = []

    def reset(self):
        self._bag = []

    def next_shape(self):
        if not self._bag:
            self._bag = list(shapes)
            self._rng.shuffle(self._bag)
        return self._bag.pop()

    def next_piece(self):
        return Piece(5, 0, self.next_shape())


_DEFAULT_BAG = SevenBagRandomizer()


def reset_bag():
    _DEFAULT_BAG.reset()


def get_shape():
    return _DEFAULT_BAG.next_piece()


def create_next_pieces(count=config.NEXT_PIECES_COUNT, shape_fn=None):
    factory = get_shape if shape_fn is None else shape_fn
    return [factory() for _ in range(count)]


def pop_next_piece(next_pieces, shape_fn=None):
    factory = get_shape if shape_fn is None else shape_fn
    piece = next_pieces.pop(0)
    next_pieces.append(factory())
    return piece


def hold_current_piece(
    current_piece, held_piece, next_pieces, can_hold, shape_fn=None
):
    if not can_hold or current_piece is None:
        return current_piece, held_piece, False

    new_held = Piece(5, 0, current_piece.shape)
    if held_piece is None:
        new_current = pop_next_piece(next_pieces, shape_fn=shape_fn)
    else:
        new_current = Piece(5, 0, held_piece.shape)
    return new_current, new_held, True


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

    if elapsed_ms < config.LINE_CLEAR_FLASH_DURATION_MS:
        for row_idx in clearing_rows:
            for col in range(num_cols):
                grid[row_idx][col] = config.LINE_CLEAR_FLASH_COLOR
        return grid

    sweep_duration = max(
        1, config.LINE_CLEAR_ANIM_DURATION_MS - config.LINE_CLEAR_FLASH_DURATION_MS
    )
    sweep_elapsed = elapsed_ms - config.LINE_CLEAR_FLASH_DURATION_MS
    step = min(half - 1, int((sweep_elapsed / sweep_duration) * half))

    for row_idx in clearing_rows:
        for col in range(num_cols):
            dist = min(abs(col - (half - 1)), abs(col - half))
            if dist <= step:
                grid[row_idx][col] = (0, 0, 0)
            else:
                grid[row_idx][col] = config.LINE_CLEAR_SWEEP_COLOR
    return grid


def update_fall_speed(level_time, fall_speed):
    if level_time > config.LEVEL_UP_INTERVAL_MS:
        level_time = 0
        if fall_speed > config.MIN_FALL_SPEED:
            fall_speed = max(
                config.MIN_FALL_SPEED, round(fall_speed - config.FALL_SPEED_STEP, 6)
            )
    return level_time, fall_speed


def calculate_line_score(lines_cleared, level=1):
    if lines_cleared <= 0:
        return 0
    base = config.LINE_CLEAR_POINTS.get(lines_cleared, lines_cleared * 200)
    return base * max(1, level)


def calculate_level(total_lines):
    return 1 + max(0, total_lines) // config.LINES_PER_LEVEL


def fall_speed_for_level(level):
    lvl = max(1, level)
    speed = config.BASE_FALL_SPEED * (0.82 ** (lvl - 1))
    return max(config.MIN_LEVEL_FALL_SPEED, round(speed, 4))


def try_move_piece(piece, grid, dx=0, dy=0):
    piece.x += dx
    piece.y += dy
    if not valid_space(piece, grid):
        piece.x -= dx
        piece.y -= dy
        return False
    return True


WALL_KICK_OFFSETS = (
    (0, 0),
    (-1, 0),
    (1, 0),
    (-2, 0),
    (2, 0),
    (0, -1),
    (-1, -1),
    (1, -1),
)


def try_rotate_piece(piece, grid, direction=1, wall_kicks=True):
    orig_x, orig_y, orig_rot = piece.x, piece.y, piece.rotation
    piece.rotation = orig_rot + direction
    offsets = WALL_KICK_OFFSETS if wall_kicks else ((0, 0),)
    for dx, dy in offsets:
        piece.x = orig_x + dx
        piece.y = orig_y + dy
        if valid_space(piece, grid):
            return True
    piece.x, piece.y, piece.rotation = orig_x, orig_y, orig_rot
    return False


def hard_drop(piece, grid):
    dropped = 0
    while try_move_piece(piece, grid, dy=1):
        dropped += 1
    return dropped


def get_ghost_positions(piece, grid):
    ghost = Piece(piece.x, piece.y, piece.shape)
    ghost.rotation = piece.rotation
    hard_drop(ghost, grid)
    return convert_shape_format(ghost)
