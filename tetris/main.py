import argparse

import pygame

try:
    from . import audio, config, engine, renderer
    from .audio import AudioManager
    from .config import (
        BLOCK_OUTLINE_COLOR,
        BLOCK_OUTLINE_WIDTH,
        BOTTOM_MARGIN,
        FALL_SPEED_STEP,
        FILE_DIR,
        FPS,
        GHOST_PIECE_ENABLED,
        HORIZONTAL_REPEAT_DELAY_MS,
        HORIZONTAL_REPEAT_INTERVAL_MS,
        LEVEL_UP_INTERVAL_MS,
        LINE_CLEAR_ANIM_DURATION_MS,
        LINE_CLEAR_ANIMATION_ENABLED,
        LINE_CLEAR_FLASH_COLOR,
        LINE_CLEAR_FLASH_DURATION_MS,
        LINE_CLEAR_SWEEP_COLOR,
        MIN_FALL_SPEED,
        MODIFIER_KEYS,
        NEXT_PIECES_COUNT,
        PAUSE_KEYS,
        PREVIEW_BLOCK_SIZE,
        PREVIEW_SLOT_HEIGHT,
        SCORE_FILE,
        SETTINGS_FILE,
        SOFT_DROP_INTERVAL_MS,
        UNIFORM_PIECE_COLOR,
        USE_UNIFORM_PIECE_COLOR,
        Settings,
        block_size,
        max_score,
        play_height,
        play_width,
        screen_height,
        screen_width,
        top_left_x,
        top_left_y,
        update_score,
    )
    from .engine import (
        KeyRepeat,
        Piece,
        SevenBagRandomizer,
        apply_line_clear_animation,
        calculate_level,
        calculate_line_score,
        check_lost,
        clear_rows,
        convert_shape_format,
        create_grid,
        fall_speed_for_level,
        find_full_rows,
        get_ghost_positions,
        get_piece_color,
        get_shape,
        hard_drop,
        hold_current_piece,
        remove_and_shift_rows,
        reset_bag,
        try_move_piece,
        try_rotate_piece,
        update_fall_speed,
        valid_space,
    )
    from .renderer import (
        CONTROLS_GUIDE,
        clear_font_cache,
        draw_block,
        draw_centered_text,
        draw_controls_guide,
        draw_grid,
        draw_hold_piece,
        draw_main_menu,
        draw_next_shape,
        draw_next_shapes,
        draw_pause_overlay,
        draw_text_middle,
        draw_window,
        get_font,
        get_shape_preview_rects,
    )
except ImportError:
    import audio
    import config
    import engine
    import renderer
    from audio import AudioManager
    from config import (
        BLOCK_OUTLINE_COLOR,
        BLOCK_OUTLINE_WIDTH,
        BOTTOM_MARGIN,
        FALL_SPEED_STEP,
        FILE_DIR,
        FPS,
        GHOST_PIECE_ENABLED,
        HORIZONTAL_REPEAT_DELAY_MS,
        HORIZONTAL_REPEAT_INTERVAL_MS,
        LEVEL_UP_INTERVAL_MS,
        LINE_CLEAR_ANIM_DURATION_MS,
        LINE_CLEAR_ANIMATION_ENABLED,
        LINE_CLEAR_FLASH_COLOR,
        LINE_CLEAR_FLASH_DURATION_MS,
        LINE_CLEAR_SWEEP_COLOR,
        MIN_FALL_SPEED,
        MODIFIER_KEYS,
        NEXT_PIECES_COUNT,
        PAUSE_KEYS,
        PREVIEW_BLOCK_SIZE,
        PREVIEW_SLOT_HEIGHT,
        SCORE_FILE,
        SETTINGS_FILE,
        SOFT_DROP_INTERVAL_MS,
        UNIFORM_PIECE_COLOR,
        USE_UNIFORM_PIECE_COLOR,
        Settings,
        block_size,
        max_score,
        play_height,
        play_width,
        screen_height,
        screen_width,
        top_left_x,
        top_left_y,
        update_score,
    )
    from engine import (
        KeyRepeat,
        Piece,
        SevenBagRandomizer,
        apply_line_clear_animation,
        calculate_level,
        calculate_line_score,
        check_lost,
        clear_rows,
        convert_shape_format,
        create_grid,
        fall_speed_for_level,
        find_full_rows,
        get_ghost_positions,
        get_piece_color,
        get_shape,
        hard_drop,
        hold_current_piece,
        remove_and_shift_rows,
        reset_bag,
        try_move_piece,
        try_rotate_piece,
        update_fall_speed,
        valid_space,
    )
    from renderer import (
        CONTROLS_GUIDE,
        clear_font_cache,
        draw_block,
        draw_centered_text,
        draw_controls_guide,
        draw_grid,
        draw_hold_piece,
        draw_main_menu,
        draw_next_shape,
        draw_next_shapes,
        draw_pause_overlay,
        draw_text_middle,
        draw_window,
        get_font,
        get_shape_preview_rects,
    )


def create_next_pieces(count=NEXT_PIECES_COUNT):
    return engine.create_next_pieces(count=count, shape_fn=get_shape)


def pop_next_piece(next_pieces):
    return engine.pop_next_piece(next_pieces, shape_fn=get_shape)


def is_quit_shortcut(event, allow_plain_q=False):
    if event.type != pygame.KEYDOWN or event.key != pygame.K_q:
        return False
    mod = getattr(event, "mod", 0)
    if mod & pygame.KMOD_CTRL:
        return True
    return allow_plain_q


def toggle_color_mode(
    current_piece, next_pieces, locked_positions=None, held_piece=None
):
    global USE_UNIFORM_PIECE_COLOR
    USE_UNIFORM_PIECE_COLOR = not USE_UNIFORM_PIECE_COLOR
    config.USE_UNIFORM_PIECE_COLOR = USE_UNIFORM_PIECE_COLOR
    if current_piece is not None:
        current_piece.color = get_piece_color(
            current_piece.shape, use_uniform=USE_UNIFORM_PIECE_COLOR
        )
    if held_piece is not None:
        held_piece.color = get_piece_color(
            held_piece.shape, use_uniform=USE_UNIFORM_PIECE_COLOR
        )
    for piece in next_pieces:
        piece.color = get_piece_color(piece.shape, use_uniform=USE_UNIFORM_PIECE_COLOR)
    if USE_UNIFORM_PIECE_COLOR and locked_positions is not None:
        for pos in locked_positions:
            locked_positions[pos] = UNIFORM_PIECE_COLOR
    return USE_UNIFORM_PIECE_COLOR


def toggle_line_clear_animation():
    global LINE_CLEAR_ANIMATION_ENABLED
    LINE_CLEAR_ANIMATION_ENABLED = not LINE_CLEAR_ANIMATION_ENABLED
    config.LINE_CLEAR_ANIMATION_ENABLED = LINE_CLEAR_ANIMATION_ENABLED
    return LINE_CLEAR_ANIMATION_ENABLED


def toggle_ghost_piece():
    global GHOST_PIECE_ENABLED
    GHOST_PIECE_ENABLED = not GHOST_PIECE_ENABLED
    config.GHOST_PIECE_ENABLED = GHOST_PIECE_ENABLED
    return GHOST_PIECE_ENABLED


def main(win, audio_manager=None):
    config.USE_UNIFORM_PIECE_COLOR = USE_UNIFORM_PIECE_COLOR
    config.LINE_CLEAR_ANIMATION_ENABLED = LINE_CLEAR_ANIMATION_ENABLED
    config.GHOST_PIECE_ENABLED = GHOST_PIECE_ENABLED
    reset_bag()

    if audio_manager is not None:
        audio_manager.start_music()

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
    held_piece = None
    can_hold = True
    clock = pygame.time.Clock()
    fall_time = 0
    lines_cleared = 0
    level = calculate_level(lines_cleared)
    fall_speed = fall_speed_for_level(level)
    score = 0

    left_repeat = KeyRepeat(HORIZONTAL_REPEAT_DELAY_MS, HORIZONTAL_REPEAT_INTERVAL_MS)
    right_repeat = KeyRepeat(HORIZONTAL_REPEAT_DELAY_MS, HORIZONTAL_REPEAT_INTERVAL_MS)
    down_repeat = KeyRepeat(SOFT_DROP_INTERVAL_MS, SOFT_DROP_INTERVAL_MS)

    def _play_sfx(name):
        if audio_manager is not None:
            audio_manager.play_sfx(name)

    def _finish_row_clear(rows_to_clear):
        nonlocal score, lines_cleared, level, fall_speed
        cleared = remove_and_shift_rows(locked_positions, rows_to_clear)
        if cleared > 0:
            prev_level = level
            score += calculate_line_score(cleared, level)
            lines_cleared += cleared
            level = calculate_level(lines_cleared)
            fall_speed = fall_speed_for_level(level)
            if level > prev_level:
                _play_sfx("level_up")
            elif cleared >= 4:
                _play_sfx("tetris_clear")
            else:
                _play_sfx("line_clear")
        return cleared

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
                    if audio_manager is not None:
                        if paused:
                            audio_manager.pause_music()
                        else:
                            audio_manager.unpause_music()
                    left_repeat.release()
                    right_repeat.release()
                    down_repeat.release()
                    continue

                if event.key == pygame.K_m and audio_manager is not None:
                    audio_manager.toggle_mute()
                    continue
                if event.key in (pygame.K_MINUS, pygame.K_LEFTBRACKET) and audio_manager is not None:
                    audio_manager.adjust_volume(-0.1)
                    continue
                if event.key in (pygame.K_EQUALS, pygame.K_RIGHTBRACKET) and audio_manager is not None:
                    audio_manager.adjust_volume(0.1)
                    continue

                if event.key == pygame.K_r:
                    if score > last_score:
                        update_score(score)
                        last_score = max_score()
                    reset_bag()
                    locked_positions = {}
                    grid = create_grid(locked_positions)
                    current_piece = get_shape()
                    next_pieces = create_next_pieces()
                    held_piece = None
                    can_hold = True
                    change_piece = False
                    paused = False
                    if audio_manager is not None:
                        audio_manager.unpause_music()
                    clearing_rows = []
                    clear_anim_elapsed = 0
                    fall_time = 0
                    lines_cleared = 0
                    level = calculate_level(lines_cleared)
                    fall_speed = fall_speed_for_level(level)
                    score = 0
                    left_repeat.release()
                    right_repeat.release()
                    down_repeat.release()
                    continue

                if event.key == pygame.K_c:
                    toggle_color_mode(
                        current_piece, next_pieces, locked_positions, held_piece
                    )
                    continue

                if event.key == pygame.K_v:
                    enabled = toggle_line_clear_animation()
                    if not enabled and clearing_rows:
                        _finish_row_clear(clearing_rows)
                        clearing_rows = []
                        clear_anim_elapsed = 0
                        current_piece = pop_next_piece(next_pieces)
                        can_hold = True
                        fall_time = 0
                        grid = create_grid(locked_positions)
                    continue

                if event.key == pygame.K_g:
                    toggle_ghost_piece()
                    continue

                if paused or clearing_rows:
                    continue

                if event.key in (pygame.K_LEFT, pygame.K_a):
                    if try_move_piece(current_piece, grid, dx=-1):
                        _play_sfx("move")
                    left_repeat.press()
                    right_repeat.release()
                elif event.key in (pygame.K_RIGHT, pygame.K_d):
                    if try_move_piece(current_piece, grid, dx=1):
                        _play_sfx("move")
                    right_repeat.press()
                    left_repeat.release()
                elif event.key in (pygame.K_DOWN, pygame.K_s):
                    if try_move_piece(current_piece, grid, dy=1):
                        score += config.SOFT_DROP_POINTS_PER_CELL
                        fall_time = 0
                    elif current_piece.y >= 0:
                        change_piece = True
                    down_repeat.press()
                elif event.key in (pygame.K_UP, pygame.K_w):
                    if try_rotate_piece(current_piece, grid, direction=1):
                        _play_sfx("rotate")
                elif event.key == pygame.K_z:
                    if try_rotate_piece(current_piece, grid, direction=-1):
                        _play_sfx("rotate")
                elif event.key == pygame.K_SPACE:
                    dropped = hard_drop(current_piece, grid)
                    score += dropped * config.HARD_DROP_POINTS_PER_CELL
                    _play_sfx("hard_drop")
                    fall_time = 0
                    change_piece = True
                    down_repeat.release()
                elif event.key in (pygame.K_LSHIFT, pygame.K_RSHIFT, pygame.K_h):
                    current_piece, held_piece, swapped = hold_current_piece(
                        current_piece,
                        held_piece,
                        next_pieces,
                        can_hold,
                        shape_fn=get_shape,
                    )
                    if swapped:
                        _play_sfx("hold")
                        can_hold = False
                        fall_time = 0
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
                    _finish_row_clear(clearing_rows)
                    clearing_rows = []
                    clear_anim_elapsed = 0
                    current_piece = pop_next_piece(next_pieces)
                    can_hold = True
                    fall_time = 0
                    grid = create_grid(locked_positions)

            if clearing_rows:
                apply_line_clear_animation(grid, clearing_rows, clear_anim_elapsed)

        ghost_positions = None
        ghost_color = None
        if not clearing_rows:
            if not paused and not change_piece:
                fall_time += dt

                if fall_time / 1000 > fall_speed:
                    fall_time = 0
                    if (
                        not try_move_piece(current_piece, grid, dy=1)
                        and current_piece.y >= 0
                    ):
                        change_piece = True

                for _ in range(left_repeat.update(dt)):
                    if try_move_piece(current_piece, grid, dx=-1):
                        _play_sfx("move")
                for _ in range(right_repeat.update(dt)):
                    if try_move_piece(current_piece, grid, dx=1):
                        _play_sfx("move")
                for _ in range(down_repeat.update(dt)):
                    if try_move_piece(current_piece, grid, dy=1):
                        score += config.SOFT_DROP_POINTS_PER_CELL
                        fall_time = 0
                    elif current_piece.y >= 0:
                        change_piece = True
                        break

            if GHOST_PIECE_ENABLED and not change_piece:
                ghost_positions = get_ghost_positions(current_piece, grid)
                ghost_color = current_piece.color

            shape_pos = convert_shape_format(current_piece)

            for x, y in shape_pos:
                if y > -1:
                    grid[y][x] = current_piece.color

            if not paused and change_piece:
                for pos in shape_pos:
                    locked_positions[(pos[0], pos[1])] = current_piece.color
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
                    _finish_row_clear(full_rows)
                    current_piece = pop_next_piece(next_pieces)
                    can_hold = True

        draw_window(
            win,
            grid,
            score,
            last_score,
            animation_enabled=LINE_CLEAR_ANIMATION_ENABLED,
            ghost_positions=ghost_positions,
            ghost_color=ghost_color,
            ghost_enabled=GHOST_PIECE_ENABLED,
            level=level,
            lines=lines_cleared,
        )
        draw_hold_piece(held_piece, win, can_hold=can_hold)
        draw_next_shapes(next_pieces, win)
        if paused:
            draw_pause_overlay(win)
        pygame.display.update()

        if not paused and not clearing_rows and check_lost(locked_positions):
            if audio_manager is not None:
                audio_manager.stop_music()
                audio_manager.play_sfx("game_over")
            draw_text_middle(win, "YOU LOST!", 80, (255, 255, 255))
            pygame.display.update()
            pygame.time.delay(1500)
            run = False
            update_score(score)

    if audio_manager is not None:
        audio_manager.stop_music()
    return not quit_game


def main_menu(win, audio_manager=None):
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
                if audio_manager is not None:
                    keep_going = main(win, audio_manager=audio_manager)
                else:
                    keep_going = main(win)
                if not keep_going:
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
    parser.add_argument(
        "--no-ghost",
        action="store_true",
        help="Disable ghost piece landing preview.",
    )
    parser.add_argument(
        "--mute",
        action="store_true",
        help="Start with background music and sound effects muted.",
    )
    return parser.parse_args(argv)


def run_game(argv=None):
    global USE_UNIFORM_PIECE_COLOR, LINE_CLEAR_ANIMATION_ENABLED, GHOST_PIECE_ENABLED
    args = parse_args(argv)
    settings = Settings.load()
    if args.multicolor:
        settings.use_uniform_piece_color = False
    if args.no_animation:
        settings.line_clear_animation = False
    if args.no_ghost:
        settings.ghost_piece = False
    if args.mute:
        settings.muted = True

    USE_UNIFORM_PIECE_COLOR = settings.use_uniform_piece_color
    config.USE_UNIFORM_PIECE_COLOR = settings.use_uniform_piece_color
    LINE_CLEAR_ANIMATION_ENABLED = settings.line_clear_animation
    config.LINE_CLEAR_ANIMATION_ENABLED = settings.line_clear_animation
    GHOST_PIECE_ENABLED = settings.ghost_piece
    config.GHOST_PIECE_ENABLED = settings.ghost_piece

    pygame.init()
    win = pygame.display.set_mode((screen_width, screen_height))
    pygame.display.set_caption("Tetris")
    audio_mgr = AudioManager(
        music_volume=settings.music_volume,
        sfx_volume=settings.sfx_volume,
        muted=settings.muted,
    )
    try:
        main_menu(win, audio_manager=audio_mgr)
    finally:
        audio_mgr.shutdown()


if __name__ == "__main__":
    run_game()
