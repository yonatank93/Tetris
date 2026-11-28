import ast
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from tetris import main as tetris_main
from tetris import shapes as tetris_shapes


class TestStage1StartupAndIO(unittest.TestCase):
    def test_max_score_missing_empty_invalid_and_valid(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            score_path = Path(tmpdir) / "scores.txt"

            # Missing file defaults to 0
            self.assertEqual(tetris_main.max_score(score_path), 0)

            # Empty file defaults to 0
            score_path.write_text("")
            self.assertEqual(tetris_main.max_score(score_path), 0)

            # Corrupt file defaults to 0
            score_path.write_text("not-a-number\n")
            self.assertEqual(tetris_main.max_score(score_path), 0)

            # Valid file returns int
            score_path.write_text("120\n")
            self.assertEqual(tetris_main.max_score(score_path), 120)

    def test_update_score_keeps_higher_value(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            score_path = Path(tmpdir) / "scores.txt"

            tetris_main.update_score(50, score_path)
            self.assertEqual(tetris_main.max_score(score_path), 50)

            # Lower score does not overwrite high score
            tetris_main.update_score(30, score_path)
            self.assertEqual(tetris_main.max_score(score_path), 50)

            # Higher score updates high score
            tetris_main.update_score(90, score_path)
            self.assertEqual(tetris_main.max_score(score_path), 90)

    def test_default_score_file_is_resolved_relative_to_module(self):
        self.assertEqual(
            tetris_main.SCORE_FILE,
            Path(tetris_main.__file__).parent / "scores.txt",
        )
        self.assertTrue(tetris_main.SCORE_FILE.exists())

    def test_create_grid_default_and_locked_positions(self):
        grid = tetris_main.create_grid()
        self.assertEqual(len(grid), 20)
        self.assertTrue(all(len(row) == 10 for row in grid))
        self.assertEqual(grid[0][0], (0, 0, 0))

        locked = {(3, 19): (255, 0, 0)}
        grid_with_locked = tetris_main.create_grid(locked)
        self.assertEqual(grid_with_locked[19][3], (255, 0, 0))
        self.assertEqual(grid_with_locked[0][0], (0, 0, 0))

    def test_quit_mid_game_exits_cleanly_without_video_error(self):
        pygame.init()
        try:
            win = pygame.display.set_mode(
                (tetris_main.screen_width, tetris_main.screen_height)
            )
            quit_event = pygame.event.Event(pygame.QUIT)
            with mock.patch.object(pygame.event, "get", return_value=[quit_event]):
                should_continue = tetris_main.main(win)
            self.assertFalse(should_continue)
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()

    def test_main_menu_exits_cleanly_when_main_returns_false(self):
        pygame.init()
        win = pygame.display.set_mode(
            (tetris_main.screen_width, tetris_main.screen_height)
        )
        key_event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE)
        with mock.patch.object(pygame.event, "get", return_value=[key_event]), \
             mock.patch.object(tetris_main, "main", return_value=False) as mock_main:
            tetris_main.main_menu(win)
        mock_main.assert_called_once_with(win)

    def test_draw_window_accepts_int_last_score(self):
        pygame.init()
        try:
            surface = pygame.Surface(
                (tetris_main.screen_width, tetris_main.screen_height)
            )
            grid = tetris_main.create_grid()
            tetris_main.draw_window(surface, grid, score=10, last_score=50)
            tetris_main.draw_window(surface, grid)
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()


class TestStage2GameplayLogic(unittest.TestCase):
    def test_all_shapes_are_strictly_5x5_with_4_blocks(self):
        self.assertEqual(len(tetris_shapes.shapes), len(tetris_shapes.shape_colors))
        for shape_idx, rotations in enumerate(tetris_shapes.shapes):
            for rot_idx, grid_lines in enumerate(rotations):
                self.assertEqual(
                    len(grid_lines),
                    5,
                    f"Shape {shape_idx} rot {rot_idx} should have 5 rows",
                )
                block_count = 0
                for row in grid_lines:
                    self.assertEqual(
                        len(row),
                        5,
                        f"Shape {shape_idx} rot {rot_idx} row {row!r} should have length 5",
                    )
                    self.assertTrue(set(row).issubset({".", "0"}))
                    block_count += row.count("0")
                self.assertEqual(
                    block_count,
                    4,
                    f"Shape {shape_idx} rot {rot_idx} should have 4 blocks",
                )

    def test_valid_space_enforces_horizontal_bounds_when_spawning_above_top(self):
        grid = tetris_main.create_grid()
        # Piece spawned at y=0 has blocks with y < 0
        piece = tetris_main.Piece(5, 0, tetris_shapes.O)
        self.assertTrue(tetris_main.valid_space(piece, grid))

        # Moving too far left while y < 0 must be rejected
        piece.x = 0
        self.assertFalse(tetris_main.valid_space(piece, grid))

        # Moving too far right while y < 0 must be rejected
        piece.x = 10
        self.assertFalse(tetris_main.valid_space(piece, grid))

    def test_valid_space_enforces_floor_and_locked_collisions(self):
        locked = {(5, 10): (255, 0, 0)}
        grid = tetris_main.create_grid(locked)

        # Piece overlapping locked cell (5, 10)
        piece = tetris_main.Piece(5, 12, tetris_shapes.O)
        self.assertFalse(tetris_main.valid_space(piece, grid))

        # Piece below bottom of board
        piece_floor = tetris_main.Piece(5, 22, tetris_shapes.O)
        self.assertFalse(tetris_main.valid_space(piece_floor, grid))

        # Open space inside board
        piece_ok = tetris_main.Piece(2, 10, tetris_shapes.O)
        self.assertTrue(tetris_main.valid_space(piece_ok, grid))

    def test_clear_rows_no_full_rows(self):
        locked = {(0, 19): (255, 0, 0), (1, 19): (255, 0, 0)}
        grid = tetris_main.create_grid(locked)
        cleared = tetris_main.clear_rows(grid, locked)
        self.assertEqual(cleared, 0)
        self.assertEqual(locked, {(0, 19): (255, 0, 0), (1, 19): (255, 0, 0)})

    def test_clear_rows_single_and_adjacent_rows(self):
        locked = {
            **{(x, 19): (0, 255, 0) for x in range(10)},
            **{(x, 18): (0, 255, 0) for x in range(10)},
            (3, 17): (255, 0, 0),
        }
        grid = tetris_main.create_grid(locked)
        cleared = tetris_main.clear_rows(grid, locked)
        self.assertEqual(cleared, 2)
        self.assertEqual(locked, {(3, 19): (255, 0, 0)})

    def test_clear_rows_non_adjacent_rows_preserves_middle_row(self):
        # Rows 17 and 19 are full; row 18 and row 16 have surviving blocks
        locked = {
            **{(x, 19): (0, 255, 0) for x in range(10)},
            (4, 18): (0, 0, 255),
            **{(x, 17): (0, 255, 0) for x in range(10)},
            (2, 16): (255, 255, 0),
        }
        grid = tetris_main.create_grid(locked)
        cleared = tetris_main.clear_rows(grid, locked)
        self.assertEqual(cleared, 2)
        self.assertEqual(
            locked,
            {
                (4, 19): (0, 0, 255),  # row 18 shifted down by 1
                (2, 18): (255, 255, 0),  # row 16 shifted down by 2
            },
        )

    def test_update_fall_speed_progresses_and_clamps(self):
        # Below threshold: unchanged
        level_time, speed = tetris_main.update_fall_speed(4000, 1.0)
        self.assertEqual(level_time, 4000)
        self.assertEqual(speed, 1.0)

        # Above threshold: resets timer and speeds up
        level_time, speed = tetris_main.update_fall_speed(5001, 1.0)
        self.assertEqual(level_time, 0)
        self.assertAlmostEqual(speed, 0.995)

        # Clamps at MIN_FALL_SPEED
        level_time, speed = tetris_main.update_fall_speed(5001, 0.122)
        self.assertEqual(level_time, 0)
        self.assertEqual(speed, tetris_main.MIN_FALL_SPEED)


class TestStage3ControlsAndRendering(unittest.TestCase):
    def tearDown(self):
        tetris_main.clear_font_cache()

    def test_key_repeat_initial_delay_and_interval(self):
        repeater = tetris_main.KeyRepeat(delay_ms=170, interval_ms=50)
        # Not active -> never triggers
        self.assertEqual(repeater.update(200), 0)

        repeater.press()
        # Same-frame update immediately after press should not double-trigger
        self.assertEqual(repeater.update(200), 0)
        # Before initial delay expires
        self.assertEqual(repeater.update(100), 0)
        self.assertEqual(repeater.update(69), 0)
        # Crosses initial delay (170ms) -> 1 trigger
        self.assertEqual(repeater.update(1), 1)
        # Subsequent intervals of 50ms
        self.assertEqual(repeater.update(49), 0)
        self.assertEqual(repeater.update(51), 2)

        # Release stops repeating
        repeater.release()
        self.assertEqual(repeater.update(200), 0)

    def test_try_move_piece_rolls_back_on_collision(self):
        grid = tetris_main.create_grid()
        piece = tetris_main.Piece(5, 5, tetris_shapes.O)
        self.assertTrue(tetris_main.try_move_piece(piece, grid, dx=-1))
        self.assertEqual(piece.x, 4)

        # Move to left wall, then verify further left move rolls back
        piece.x = 1
        self.assertFalse(tetris_main.try_move_piece(piece, grid, dx=-1))
        self.assertEqual(piece.x, 1)

    def test_draw_grid_draws_each_line_once(self):
        pygame.init()
        try:
            surface = pygame.Surface(
                (tetris_main.screen_width, tetris_main.screen_height)
            )
            grid = tetris_main.create_grid()
            with mock.patch.object(pygame.draw, "line", wraps=pygame.draw.line) as mock_line:
                tetris_main.draw_grid(surface, grid)
            # 20 horizontal lines + 10 vertical lines = 30 calls (not 220)
            self.assertEqual(mock_line.call_count, 30)
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()

    def test_get_font_caches_instances(self):
        pygame.init()
        try:
            tetris_main.clear_font_cache()
            with mock.patch.object(
                pygame.font, "SysFont", wraps=pygame.font.SysFont
            ) as mock_sysfont:
                f1 = tetris_main.get_font(30)
                f2 = tetris_main.get_font(30)
                f3 = tetris_main.get_font(60)
            self.assertIs(f1, f2)
            self.assertIsNot(f1, f3)
            self.assertEqual(mock_sysfont.call_count, 2)
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()

    def test_main_loop_handles_held_key_repeat_and_caps_fps(self):
        pygame.init()
        try:
            win = pygame.display.set_mode(
                (tetris_main.screen_width, tetris_main.screen_height)
            )
            piece = tetris_main.Piece(5, 5, tetris_shapes.O)
            next_piece = tetris_main.Piece(5, 0, tetris_shapes.I)

            # Frame 1: KEYDOWN Left -> immediate move (-1 -> x=4)
            # Frame 2..4: no events, dt=100ms each -> after 170ms triggers repeat (-1 -> x=3),
            #   total 300ms after press => 170ms (1st) + 50ms (2nd) + 50ms (3rd) = 3 repeats -> x=1
            # Frame 5: KEYUP Left + QUIT
            event_frames = [
                [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LEFT)],
                [],
                [],
                [],
                [
                    pygame.event.Event(pygame.KEYUP, key=pygame.K_LEFT),
                    pygame.event.Event(pygame.QUIT),
                ],
            ]

            mock_clock = mock.MagicMock()
            mock_clock.tick.return_value = 100

            with mock.patch.object(pygame.time, "Clock", return_value=mock_clock), \
                 mock.patch.object(pygame.event, "get", side_effect=event_frames), \
                 mock.patch.object(
                     tetris_main,
                     "get_shape",
                     side_effect=[
                         piece,
                         next_piece,
                         tetris_main.Piece(5, 0, tetris_shapes.S),
                         tetris_main.Piece(5, 0, tetris_shapes.Z),
                     ],
                 ):
                result = tetris_main.main(win)

            self.assertFalse(result)
            # Verify FPS cap was passed to clock.tick
            mock_clock.tick.assert_called_with(tetris_main.FPS)
            # Piece moved smoothly left from 5 to 1 via initial press + held repeats
            self.assertEqual(piece.x, 1)
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()


class TestStage4Layout(unittest.TestCase):
    def tearDown(self):
        tetris_main.clear_font_cache()

    def test_playfield_has_top_and_bottom_margins(self):
        self.assertGreater(tetris_main.top_left_y, 0)
        self.assertLess(
            tetris_main.top_left_y + tetris_main.play_height,
            tetris_main.screen_height,
        )

    def test_scores_stay_inside_left_sidebar_without_overlapping_board(self):
        pygame.init()
        try:
            surface = pygame.Surface(
                (tetris_main.screen_width, tetris_main.screen_height)
            )
            grid = tetris_main.create_grid()
            rects = tetris_main.draw_window(
                surface, grid, score=123456, last_score=999999
            )
            playfield_rect = pygame.Rect(
                tetris_main.top_left_x,
                tetris_main.top_left_y,
                tetris_main.play_width,
                tetris_main.play_height,
            )

            # Title stays above playfield and within window
            self.assertGreaterEqual(rects["title"].top, 0)
            self.assertLessEqual(rects["title"].bottom, playfield_rect.top)

            # High Score and Score sit strictly inside left column, stacked vertically
            for key in (
                "high_score_label",
                "high_score_value",
                "score_label",
                "score_value",
            ):
                rect = rects[key]
                self.assertGreaterEqual(rect.left, 0)
                self.assertLess(rect.right, playfield_rect.left)
                self.assertFalse(rect.colliderect(playfield_rect))

            self.assertLess(rects["high_score_label"].bottom, rects["high_score_value"].top)
            self.assertLess(rects["high_score_value"].bottom, rects["score_label"].top)
            self.assertLess(rects["score_label"].bottom, rects["score_value"].top)
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()

    def test_next_shape_centered_inside_right_sidebar_for_all_shapes(self):
        pygame.init()
        try:
            surface = pygame.Surface(
                (tetris_main.screen_width, tetris_main.screen_height)
            )
            right_edge_of_board = tetris_main.top_left_x + tetris_main.play_width
            right_center_x = (right_edge_of_board + tetris_main.screen_width) / 2

            for shape_template in tetris_shapes.shapes:
                piece = tetris_main.Piece(5, 0, shape_template)
                heading_rect, preview_rects = tetris_main.draw_next_shape(piece, surface)

                self.assertGreater(heading_rect.left, right_edge_of_board)
                self.assertLess(heading_rect.right, tetris_main.screen_width)
                self.assertEqual(len(preview_rects), 4)

                min_left = min(r.left for r in preview_rects)
                max_right = max(r.right for r in preview_rects)
                self.assertGreater(min_left, right_edge_of_board)
                self.assertLess(max_right, tetris_main.screen_width)
                self.assertAlmostEqual(
                    (min_left + max_right) / 2, right_center_x, delta=1
                )
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()

    def test_red_border_drawn_over_grid_lines(self):
        pygame.init()
        try:
            surface = pygame.Surface(
                (tetris_main.screen_width, tetris_main.screen_height)
            )
            grid = tetris_main.create_grid()
            tetris_main.draw_window(surface, grid, score=10, last_score=20)
            # Check a pixel on the right red border aligned with a horizontal grid line
            border_x = tetris_main.top_left_x + tetris_main.play_width - 1
            grid_line_y = tetris_main.top_left_y + 3 * tetris_main.block_size
            self.assertEqual(surface.get_at((border_x, grid_line_y))[:3], (255, 0, 0))
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()


class TestStage5Pause(unittest.TestCase):
    def tearDown(self):
        tetris_main.clear_font_cache()

    def test_pause_freezes_gravity_and_inputs_and_resumes_cleanly(self):
        pygame.init()
        try:
            win = pygame.display.set_mode(
                (tetris_main.screen_width, tetris_main.screen_height)
            )
            piece = tetris_main.Piece(5, 5, tetris_shapes.T)
            next_piece = tetris_main.Piece(5, 0, tetris_shapes.I)

            # Frame 1: Pause with P (dt=2000ms would normally drop piece!)
            # Frame 2: While paused, try moving left, rotating, and advancing 2000ms
            # Frame 3: Resume with Esc and move right once
            # Frame 4: Quit
            event_frames = [
                [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p)],
                [
                    pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LEFT),
                    pygame.event.Event(pygame.KEYDOWN, key=pygame.K_UP),
                ],
                [
                    pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE),
                    pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT),
                ],
                [pygame.event.Event(pygame.QUIT)],
            ]

            mock_clock = mock.MagicMock()
            mock_clock.tick.return_value = 2000

            with mock.patch.object(pygame.time, "Clock", return_value=mock_clock), \
                 mock.patch.object(pygame.event, "get", side_effect=event_frames), \
                 mock.patch.object(
                     tetris_main,
                     "get_shape",
                     side_effect=[
                         piece,
                         next_piece,
                         tetris_main.Piece(5, 0, tetris_shapes.S),
                         tetris_main.Piece(5, 0, tetris_shapes.Z),
                     ],
                 ):
                result = tetris_main.main(win)

            self.assertFalse(result)
            # Only the post-resume K_RIGHT (+1) and post-resume 1 gravity drop (+1) should apply
            self.assertEqual(piece.x, 6)
            self.assertEqual(piece.y, 6)
            self.assertEqual(piece.rotation, 0)
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()

    def test_pause_clears_held_repeat_and_allows_quit(self):
        pygame.init()
        try:
            win = pygame.display.set_mode(
                (tetris_main.screen_width, tetris_main.screen_height)
            )
            piece = tetris_main.Piece(5, 5, tetris_shapes.O)
            next_piece = tetris_main.Piece(5, 0, tetris_shapes.I)

            # Frame 1: Hold Left (moves once to x=4)
            # Frame 2: Pause -> should release held Left repeat
            # Frame 3: Resume (no keys) -> should NOT auto-repeat Left
            # Frame 4: Pause again and QUIT while paused
            event_frames = [
                [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LEFT)],
                [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p)],
                [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p)],
                [
                    pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p),
                    pygame.event.Event(pygame.QUIT),
                ],
            ]

            mock_clock = mock.MagicMock()
            mock_clock.tick.return_value = 300

            with mock.patch.object(pygame.time, "Clock", return_value=mock_clock), \
                 mock.patch.object(pygame.event, "get", side_effect=event_frames), \
                 mock.patch.object(
                     tetris_main,
                     "get_shape",
                     side_effect=[
                         piece,
                         next_piece,
                         tetris_main.Piece(5, 0, tetris_shapes.S),
                         tetris_main.Piece(5, 0, tetris_shapes.Z),
                     ],
                 ):
                result = tetris_main.main(win)

            self.assertFalse(result)
            self.assertEqual(piece.x, 4)
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()

    def test_pause_overlay_stays_inside_playfield(self):
        pygame.init()
        try:
            surface = pygame.Surface(
                (tetris_main.screen_width, tetris_main.screen_height)
            )
            playfield_rect = pygame.Rect(
                tetris_main.top_left_x,
                tetris_main.top_left_y,
                tetris_main.play_width,
                tetris_main.play_height,
            )
            title_rect, hint_rect = tetris_main.draw_pause_overlay(surface)
            self.assertTrue(playfield_rect.contains(title_rect))
            self.assertTrue(playfield_rect.contains(hint_rect))
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()


class TestStage6NextPiecesQueue(unittest.TestCase):
    def tearDown(self):
        tetris_main.clear_font_cache()

    def test_create_and_pop_next_pieces_fifo_queue(self):
        p1 = tetris_main.Piece(5, 0, tetris_shapes.I)
        p2 = tetris_main.Piece(5, 0, tetris_shapes.O)
        p3 = tetris_main.Piece(5, 0, tetris_shapes.T)
        p4 = tetris_main.Piece(5, 0, tetris_shapes.L)

        with mock.patch.object(
            tetris_main, "get_shape", side_effect=[p1, p2, p3, p4]
        ):
            queue = tetris_main.create_next_pieces()
            self.assertEqual(queue, [p1, p2, p3])

            popped = tetris_main.pop_next_piece(queue)
            self.assertIs(popped, p1)
            self.assertEqual(queue, [p2, p3, p4])
            self.assertEqual(len(queue), tetris_main.NEXT_PIECES_COUNT)

    def test_draw_next_shapes_centers_and_stacks_three_tall_pieces_without_overlap(self):
        pygame.init()
        try:
            surface = pygame.Surface(
                (tetris_main.screen_width, tetris_main.screen_height)
            )
            right_edge_of_board = tetris_main.top_left_x + tetris_main.play_width
            right_center_x = (right_edge_of_board + tetris_main.screen_width) / 2

            # Worst-case vertical height: 3 vertical I pieces
            pieces = [tetris_main.Piece(5, 0, tetris_shapes.I) for _ in range(3)]
            heading_rect, all_rects = tetris_main.draw_next_shapes(pieces, surface)

            self.assertEqual(len(all_rects), 3)
            self.assertGreater(heading_rect.left, right_edge_of_board)
            self.assertLess(heading_rect.right, tetris_main.screen_width)

            prev_bottom = heading_rect.bottom
            for piece_rects in all_rects:
                self.assertEqual(len(piece_rects), 4)
                min_left = min(r.left for r in piece_rects)
                max_right = max(r.right for r in piece_rects)
                min_top = min(r.top for r in piece_rects)
                max_bottom = max(r.bottom for r in piece_rects)

                self.assertGreater(min_left, right_edge_of_board)
                self.assertLess(max_right, tetris_main.screen_width)
                self.assertAlmostEqual(
                    (min_left + max_right) / 2, right_center_x, delta=1
                )
                self.assertGreater(min_top, prev_bottom)
                self.assertLess(max_bottom, tetris_main.screen_height)
                prev_bottom = max_bottom
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()


class TestStage7UniformColorAndOutline(unittest.TestCase):
    def tearDown(self):
        tetris_main.clear_font_cache()

    def test_all_pieces_use_uniform_color_when_enabled(self):
        self.assertTrue(tetris_main.USE_UNIFORM_PIECE_COLOR)
        for shape_template in tetris_shapes.shapes:
            piece = tetris_main.Piece(5, 0, shape_template)
            self.assertEqual(piece.color, tetris_main.UNIFORM_PIECE_COLOR)
            self.assertNotEqual(piece.color, (0, 0, 0))

        # Explicit multi-color mode still maps each shape to shape_colors
        for idx, shape_template in enumerate(tetris_shapes.shapes):
            self.assertEqual(
                tetris_main.get_piece_color(shape_template, use_uniform=False),
                tetris_shapes.shape_colors[idx],
            )

    def test_draw_block_renders_fill_and_outline(self):
        pygame.init()
        try:
            surface = pygame.Surface((60, 60))
            surface.fill((0, 0, 0))
            rect = pygame.Rect(10, 10, 30, 30)
            tetris_main.draw_block(surface, tetris_main.UNIFORM_PIECE_COLOR, rect)

            # Border pixel uses outline color; interior pixel uses fill color
            self.assertEqual(
                surface.get_at((10, 10))[:3], tetris_main.BLOCK_OUTLINE_COLOR
            )
            self.assertEqual(
                surface.get_at((25, 25))[:3], tetris_main.UNIFORM_PIECE_COLOR
            )
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()

    def test_draw_window_outlines_only_filled_cells(self):
        pygame.init()
        try:
            surface = pygame.Surface(
                (tetris_main.screen_width, tetris_main.screen_height)
            )
            locked = {(4, 10): tetris_main.UNIFORM_PIECE_COLOR}
            grid = tetris_main.create_grid(locked)
            tetris_main.draw_window(surface, grid, score=10, last_score=20)

            filled_x = tetris_main.top_left_x + 4 * tetris_main.block_size
            filled_y = tetris_main.top_left_y + 10 * tetris_main.block_size
            self.assertEqual(
                surface.get_at((filled_x, filled_y))[:3],
                tetris_main.BLOCK_OUTLINE_COLOR,
            )
            self.assertEqual(
                surface.get_at((filled_x + 15, filled_y + 15))[:3],
                tetris_main.UNIFORM_PIECE_COLOR,
            )

            # Interior of an empty cell remains black
            empty_x = tetris_main.top_left_x + 2 * tetris_main.block_size + 15
            empty_y = tetris_main.top_left_y + 5 * tetris_main.block_size + 15
            self.assertEqual(surface.get_at((empty_x, empty_y))[:3], (0, 0, 0))
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()


class TestStage8PackagingAndCLI(unittest.TestCase):
    def test_setup_py_and_pyproject_define_package_and_console_script(self):
        repo_root = Path(__file__).resolve().parent.parent
        setup_path = repo_root / "setup.py"
        pyproject_path = repo_root / "pyproject.toml"

        self.assertTrue(setup_path.exists())
        self.assertTrue(pyproject_path.exists())

        setup_source = setup_path.read_text(encoding="utf-8")
        # Valid Python syntax
        ast.parse(setup_source)
        self.assertIn("tetris=tetris.main:run_game", setup_source)
        self.assertIn("screen.json", setup_source)

        pyproject_source = pyproject_path.read_text(encoding="utf-8")
        self.assertIn("setuptools.build_meta", pyproject_source)

    def test_cli_module_help_exits_cleanly(self):
        repo_root = Path(__file__).resolve().parent.parent
        proc = subprocess.run(
            [sys.executable, "-m", "tetris", "--help"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("usage: tetris", proc.stdout)
        self.assertIn("--multicolor", proc.stdout)

    def test_parse_args_and_run_game(self):
        args_default = tetris_main.parse_args([])
        self.assertFalse(args_default.multicolor)

        args_multi = tetris_main.parse_args(["--multicolor"])
        self.assertTrue(args_multi.multicolor)

        with mock.patch.object(tetris_main, "main_menu") as mock_menu:
            try:
                tetris_main.run_game([])
                mock_menu.assert_called_once()
            finally:
                tetris_main.clear_font_cache()
                pygame.quit()


class TestStage9Shortcuts(unittest.TestCase):
    def setUp(self):
        self._orig_uniform = tetris_main.USE_UNIFORM_PIECE_COLOR

    def tearDown(self):
        tetris_main.USE_UNIFORM_PIECE_COLOR = self._orig_uniform
        tetris_main.clear_font_cache()

    def test_is_quit_shortcut_ctrl_q_vs_plain_q(self):
        plain_q = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_q, mod=0)
        ctrl_q = pygame.event.Event(
            pygame.KEYDOWN, key=pygame.K_q, mod=pygame.KMOD_LCTRL
        )
        other_key = pygame.event.Event(
            pygame.KEYDOWN, key=pygame.K_a, mod=pygame.KMOD_LCTRL
        )

        self.assertFalse(tetris_main.is_quit_shortcut(plain_q, allow_plain_q=False))
        self.assertTrue(tetris_main.is_quit_shortcut(plain_q, allow_plain_q=True))
        self.assertTrue(tetris_main.is_quit_shortcut(ctrl_q, allow_plain_q=False))
        self.assertTrue(tetris_main.is_quit_shortcut(ctrl_q, allow_plain_q=True))
        self.assertFalse(tetris_main.is_quit_shortcut(other_key, allow_plain_q=True))

    def test_plain_q_ignored_in_game_but_quits_when_paused_and_ctrl_q_quits_anytime(self):
        pygame.init()
        try:
            win = pygame.display.set_mode(
                (tetris_main.screen_width, tetris_main.screen_height)
            )
            pieces = [
                tetris_main.Piece(5, 5, tetris_shapes.O),
                tetris_main.Piece(5, 0, tetris_shapes.I),
                tetris_main.Piece(5, 0, tetris_shapes.S),
                tetris_main.Piece(5, 0, tetris_shapes.Z),
            ]

            # Frame 1: plain Q during active gameplay -> ignored, loop continues
            # Frame 2: Ctrl+Q during active gameplay -> quits cleanly
            event_frames = [
                [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_q, mod=0)],
                [
                    pygame.event.Event(
                        pygame.KEYDOWN, key=pygame.K_q, mod=pygame.KMOD_LCTRL
                    )
                ],
            ]
            mock_clock = mock.MagicMock()
            mock_clock.tick.return_value = 16
            with mock.patch.object(pygame.time, "Clock", return_value=mock_clock), \
                 mock.patch.object(pygame.event, "get", side_effect=event_frames) as mock_get, \
                 mock.patch.object(tetris_main, "get_shape", side_effect=pieces):
                result = tetris_main.main(win)
            self.assertFalse(result)
            self.assertEqual(mock_get.call_count, 2)

            # While paused, plain Q quits immediately
            pieces2 = [tetris_main.Piece(5, 5, tetris_shapes.O) for _ in range(4)]
            paused_frames = [
                [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p, mod=0)],
                [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_q, mod=0)],
            ]
            with mock.patch.object(pygame.time, "Clock", return_value=mock_clock), \
                 mock.patch.object(pygame.event, "get", side_effect=paused_frames) as mock_get2, \
                 mock.patch.object(tetris_main, "get_shape", side_effect=pieces2):
                result2 = tetris_main.main(win)
            self.assertFalse(result2)
            self.assertEqual(mock_get2.call_count, 2)
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()

    def test_main_menu_quits_on_plain_q_and_ignores_modifier_before_ctrl_q(self):
        pygame.init()
        win = pygame.display.set_mode(
            (tetris_main.screen_width, tetris_main.screen_height)
        )
        # Pressing LCTRL then Ctrl+Q should quit without calling main()
        frames = [
            [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LCTRL, mod=pygame.KMOD_LCTRL)],
            [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_q, mod=pygame.KMOD_LCTRL)],
        ]
        with mock.patch.object(pygame.event, "get", side_effect=frames), \
             mock.patch.object(tetris_main, "main") as mock_main:
            tetris_main.main_menu(win)
        mock_main.assert_not_called()

        # Plain Q on menu also quits without calling main()
        pygame.init()
        win = pygame.display.set_mode(
            (tetris_main.screen_width, tetris_main.screen_height)
        )
        q_frame = [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_q, mod=0)]
        with mock.patch.object(pygame.event, "get", return_value=q_frame), \
             mock.patch.object(tetris_main, "main") as mock_main2:
            tetris_main.main_menu(win)
        mock_main2.assert_not_called()

    def test_hard_drop_and_ccw_rotation_helpers(self):
        grid = tetris_main.create_grid({(5, 15): (70, 175, 225)})
        piece = tetris_main.Piece(5, 5, tetris_shapes.O)
        dropped = tetris_main.hard_drop(piece, grid)
        self.assertGreater(dropped, 0)
        # Next step down must collide
        self.assertFalse(tetris_main.try_move_piece(piece, grid, dy=1))

        # CCW rotation updates rotation by -1 and wraps cleanly in convert_shape_format
        t_piece = tetris_main.Piece(5, 5, tetris_shapes.T)
        self.assertTrue(tetris_main.try_rotate_piece(t_piece, grid, direction=-1))
        self.assertEqual(t_piece.rotation, -1)
        self.assertEqual(len(tetris_main.convert_shape_format(t_piece)), 4)

    def test_restart_hard_drop_ccw_and_color_toggle_in_main_loop(self):
        pygame.init()
        try:
            win = pygame.display.set_mode(
                (tetris_main.screen_width, tetris_main.screen_height)
            )
            p_initial = tetris_main.Piece(5, 5, tetris_shapes.T)
            p_next1 = tetris_main.Piece(5, 0, tetris_shapes.I)
            p_next2 = tetris_main.Piece(5, 0, tetris_shapes.O)
            p_next3 = tetris_main.Piece(5, 0, tetris_shapes.L)
            p_after_drop = tetris_main.Piece(5, 0, tetris_shapes.S)
            p_restarted = tetris_main.Piece(5, 5, tetris_shapes.J)
            p_restart_q = [tetris_main.Piece(5, 0, tetris_shapes.Z) for _ in range(3)]

            # Frame 1: Z (rotate CCW) + C (toggle to multicolor) + Space (hard drop & lock)
            # Frame 2: R (restart fresh game)
            # Frame 3: Ctrl+Q (quit)
            event_frames = [
                [
                    pygame.event.Event(pygame.KEYDOWN, key=pygame.K_z, mod=0),
                    pygame.event.Event(pygame.KEYDOWN, key=pygame.K_c, mod=0),
                    pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE, mod=0),
                ],
                [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r, mod=0)],
                [
                    pygame.event.Event(
                        pygame.KEYDOWN, key=pygame.K_q, mod=pygame.KMOD_LCTRL
                    )
                ],
            ]
            mock_clock = mock.MagicMock()
            mock_clock.tick.return_value = 16

            all_pieces = [
                p_initial,
                p_next1,
                p_next2,
                p_next3,
                p_after_drop,
                p_restarted,
                *p_restart_q,
            ]
            with mock.patch.object(pygame.time, "Clock", return_value=mock_clock), \
                 mock.patch.object(pygame.event, "get", side_effect=event_frames), \
                 mock.patch.object(tetris_main, "get_shape", side_effect=all_pieces) as mock_get_shape:
                result = tetris_main.main(win)

            self.assertFalse(result)
            # CCW rotation applied before hard drop
            self.assertEqual(p_initial.rotation, -1)
            # Hard drop moved p_initial down to the floor
            self.assertGreater(p_initial.y, 15)
            # C toggled uniform color mode off
            self.assertFalse(tetris_main.USE_UNIFORM_PIECE_COLOR)
            # Restart consumed fresh pieces (4 initial + 1 post-drop + 4 post-restart = 9)
            self.assertEqual(mock_get_shape.call_count, 9)
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()


class TestStage10ControlsGuideLayout(unittest.TestCase):
    def tearDown(self):
        tetris_main.clear_font_cache()

    def test_wider_window_has_symmetric_sidebars(self):
        self.assertEqual(tetris_main.screen_width, 900)
        left_width = tetris_main.top_left_x
        right_width = tetris_main.screen_width - (
            tetris_main.top_left_x + tetris_main.play_width
        )
        self.assertEqual(left_width, 300)
        self.assertEqual(right_width, 300)

    def test_controls_guide_fits_left_sidebar_below_score_without_overlap(self):
        pygame.init()
        try:
            surface = pygame.Surface(
                (tetris_main.screen_width, tetris_main.screen_height)
            )
            grid = tetris_main.create_grid()
            rects = tetris_main.draw_window(surface, grid, score=1250, last_score=9870)

            heading_rect = rects["controls_heading"]
            rows = rects["controls_rows"]

            self.assertGreater(heading_rect.top, rects["score_value"].bottom)
            self.assertGreaterEqual(heading_rect.left, 0)
            self.assertLess(heading_rect.right, tetris_main.top_left_x)
            self.assertEqual(len(rows), len(tetris_main.CONTROLS_GUIDE))

            prev_bottom = heading_rect.bottom
            for key_rect, action_rect in rows:
                self.assertGreaterEqual(key_rect.left, 0)
                self.assertLess(key_rect.right, action_rect.left)
                self.assertLess(action_rect.right, tetris_main.top_left_x)
                self.assertGreater(key_rect.top, prev_bottom)
                self.assertLess(max(key_rect.bottom, action_rect.bottom), tetris_main.screen_height)
                prev_bottom = max(key_rect.bottom, action_rect.bottom)
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()

    def test_draw_main_menu_stays_within_window(self):
        pygame.init()
        try:
            surface = pygame.Surface(
                (tetris_main.screen_width, tetris_main.screen_height)
            )
            win_rect = surface.get_rect()
            title_rect, hint_rect = tetris_main.draw_main_menu(surface)
            self.assertTrue(win_rect.contains(title_rect))
            self.assertTrue(win_rect.contains(hint_rect))
            self.assertLess(title_rect.bottom, hint_rect.top)
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()


class TestStage11LineClearAnimation(unittest.TestCase):
    def setUp(self):
        self._orig_anim = tetris_main.LINE_CLEAR_ANIMATION_ENABLED

    def tearDown(self):
        tetris_main.LINE_CLEAR_ANIMATION_ENABLED = self._orig_anim
        tetris_main.clear_font_cache()

    def test_flash_then_center_out_sweep_animation_frames(self):
        c = tetris_main.UNIFORM_PIECE_COLOR
        locked = {(x, 19): c for x in range(10)}

        # Phase 1: Flash (0ms and 50ms) -> all 10 columns bright white
        grid_flash = tetris_main.create_grid(locked)
        tetris_main.apply_line_clear_animation(grid_flash, [19], elapsed_ms=50)
        self.assertTrue(
            all(cell == tetris_main.LINE_CLEAR_FLASH_COLOR for cell in grid_flash[19])
        )

        # Phase 2 start: Center pair (cols 4, 5) swept to black, outer cols still highlighted
        grid_sweep_start = tetris_main.create_grid(locked)
        tetris_main.apply_line_clear_animation(
            grid_sweep_start, [19], elapsed_ms=tetris_main.LINE_CLEAR_FLASH_DURATION_MS
        )
        self.assertEqual(grid_sweep_start[19][4], (0, 0, 0))
        self.assertEqual(grid_sweep_start[19][5], (0, 0, 0))
        self.assertEqual(grid_sweep_start[19][0], tetris_main.LINE_CLEAR_SWEEP_COLOR)
        self.assertEqual(grid_sweep_start[19][9], tetris_main.LINE_CLEAR_SWEEP_COLOR)

        # Phase 2 end: All 10 columns swept away to black
        grid_sweep_end = tetris_main.create_grid(locked)
        tetris_main.apply_line_clear_animation(
            grid_sweep_end, [19], elapsed_ms=tetris_main.LINE_CLEAR_ANIM_DURATION_MS - 1
        )
        self.assertTrue(all(cell == (0, 0, 0) for cell in grid_sweep_end[19]))

    def test_cli_no_animation_flag_and_live_toggle(self):
        self.assertFalse(tetris_main.parse_args([]).no_animation)
        self.assertTrue(tetris_main.parse_args(["--no-animation"]).no_animation)

        tetris_main.LINE_CLEAR_ANIMATION_ENABLED = True
        self.assertFalse(tetris_main.toggle_line_clear_animation())
        self.assertFalse(tetris_main.LINE_CLEAR_ANIMATION_ENABLED)
        self.assertTrue(tetris_main.toggle_line_clear_animation())
        self.assertTrue(tetris_main.LINE_CLEAR_ANIMATION_ENABLED)

    def test_main_loop_runs_line_clear_animation_and_respects_pause_and_toggle(self):
        pygame.init()
        try:
            win = pygame.display.set_mode(
                (tetris_main.screen_width, tetris_main.screen_height)
            )
            tetris_main.LINE_CLEAR_ANIMATION_ENABLED = True

            # Pre-fill bottom row except columns 3..6 so a horizontal I piece completes row 19
            # Horizontal I (rotation 1) at x=5 has cells (3, y-3)..(6, y-3)
            c = tetris_main.UNIFORM_PIECE_COLOR
            prefilled = {
                (x, 19): c for x in (0, 1, 2, 7, 8, 9)
            }
            p_i = tetris_main.Piece(5, 5, tetris_shapes.I)
            p_i.rotation = 1  # horizontal 4-wide
            next_q = [tetris_main.Piece(5, 0, tetris_shapes.O) for _ in range(4)]

            # Inject prefilled locked_positions via create_grid on first empty call?
            # Easier: drop 2 pieces or patch create_grid only when empty? Better: use real gameplay
            # with a helper: drop horizontal I onto row 19 with pre-locked edges by patching dict?
            # Actually we can just patch find_full_rows on first lock to return [19] cleanly!
            # Frame 1: Space (hard drop -> triggers animation; next piece NOT spawned yet!)
            # Frame 2: P pauses -> dt=100ms ignored while paused (elapsed=0)
            # Frame 3: dt=500ms while paused -> animation frozen (elapsed=0)
            # Frame 4: unpause P (dt=100ms -> elapsed=100ms < 260ms, still animating)
            # Frame 5: dt=200ms -> elapsed=300ms >= 260ms -> animation finishes, spawns next piece!
            # Frame 6: Ctrl+Q
            event_frames = [
                [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE, mod=0)],
                [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p, mod=0)],
                [],
                [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p, mod=0)],
                [],
                [
                    pygame.event.Event(
                        pygame.KEYDOWN, key=pygame.K_q, mod=pygame.KMOD_LCTRL
                    )
                ],
            ]

            mock_clock = mock.MagicMock()
            mock_clock.tick.side_effect = [16, 100, 500, 100, 200, 16]

            with mock.patch.object(pygame.time, "Clock", return_value=mock_clock), \
                 mock.patch.object(pygame.event, "get", side_effect=event_frames), \
                 mock.patch.object(tetris_main, "find_full_rows", side_effect=[[19]]), \
                 mock.patch.object(tetris_main, "update_score"), \
                 mock.patch.object(tetris_main, "get_shape", side_effect=[p_i, *next_q]) as mock_get_shape, \
                 mock.patch.object(tetris_main, "draw_window", wraps=tetris_main.draw_window) as mock_draw:
                result = tetris_main.main(win)

            self.assertFalse(result)
            # 4 initial pieces + 1 spawned ONLY after animation completed on frame 5
            self.assertEqual(mock_get_shape.call_count, 5)
            # Score stayed at hard-drop bonus during animation frames 1..4, then added +100 on frame 5
            scores_rendered = [call.args[2] for call in mock_draw.call_args_list]
            self.assertEqual(len(set(scores_rendered[:4])), 1)
            self.assertEqual(scores_rendered[4] - scores_rendered[0], 100)
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()

    def test_disabled_animation_clears_row_immediately(self):
        pygame.init()
        try:
            win = pygame.display.set_mode(
                (tetris_main.screen_width, tetris_main.screen_height)
            )
            tetris_main.LINE_CLEAR_ANIMATION_ENABLED = False

            p_i = tetris_main.Piece(5, 5, tetris_shapes.I)
            next_q = [tetris_main.Piece(5, 0, tetris_shapes.O) for _ in range(4)]

            event_frames = [
                [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE, mod=0)],
                [
                    pygame.event.Event(
                        pygame.KEYDOWN, key=pygame.K_q, mod=pygame.KMOD_LCTRL
                    )
                ],
            ]
            mock_clock = mock.MagicMock()
            mock_clock.tick.return_value = 16

            with mock.patch.object(pygame.time, "Clock", return_value=mock_clock), \
                 mock.patch.object(pygame.event, "get", side_effect=event_frames), \
                 mock.patch.object(tetris_main, "find_full_rows", side_effect=[[19]]), \
                 mock.patch.object(tetris_main, "update_score"), \
                 mock.patch.object(tetris_main, "get_shape", side_effect=[p_i, *next_q]) as mock_get_shape, \
                 mock.patch.object(tetris_main, "draw_window", wraps=tetris_main.draw_window) as mock_draw:
                result = tetris_main.main(win)

            self.assertFalse(result)
            self.assertEqual(mock_get_shape.call_count, 5)
            # Score increased immediately on frame 1 (hard drop + 100 single clear)!
            self.assertGreaterEqual(mock_draw.call_args_list[0].args[2], 100)
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()


class TestStage12ModularAndSettings(unittest.TestCase):
    def test_modules_import_cleanly(self):
        from tetris import config, engine, renderer

        self.assertTrue(hasattr(config, "Settings"))
        self.assertTrue(hasattr(engine, "Piece"))
        self.assertTrue(hasattr(renderer, "draw_window"))

    def test_settings_save_load_defaults_and_keybinds(self):
        from tetris.config import Settings

        pygame.init()
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                path = Path(tmpdir) / "settings.json"
                # Missing file falls back to defaults
                s = Settings.load(path)
                self.assertTrue(s.use_uniform_piece_color)
                self.assertTrue(s.line_clear_animation)
                self.assertTrue(s.ghost_piece)
                self.assertFalse(s.muted)
                self.assertTrue(s.matches("move_left", pygame.K_LEFT))
                self.assertTrue(s.matches("move_left", pygame.K_a))
                self.assertEqual(s.format_keybind("move_left"), "Left / A")

                # Mutate, rebind primary & alt, clamp volumes, save & reload
                s.use_uniform_piece_color = False
                s.muted = True
                s.set_music_volume(1.5)
                s.set_sfx_volume(-0.2)
                s.set_keybind("hard_drop", 1, pygame.K_x)
                s.save(path)

                loaded = Settings.load(path)
                self.assertFalse(loaded.use_uniform_piece_color)
                self.assertTrue(loaded.muted)
                self.assertEqual(loaded.music_volume, 1.0)
                self.assertEqual(loaded.sfx_volume, 0.0)
                self.assertTrue(loaded.matches("hard_drop", pygame.K_SPACE))
                self.assertTrue(loaded.matches("hard_drop", pygame.K_x))
                self.assertEqual(loaded.format_keybind("hard_drop"), "Space / X")

                # Reset restores defaults
                loaded.reset_defaults()
                self.assertTrue(loaded.use_uniform_piece_color)
                self.assertFalse(loaded.muted)
                self.assertFalse(loaded.matches("hard_drop", pygame.K_x))

                # Corrupt file falls back cleanly
                path.write_text("{bad json", encoding="utf-8")
                corrupt = Settings.load(path)
                self.assertTrue(corrupt.use_uniform_piece_color)
        finally:
            pygame.quit()


class TestStage13GhostAndWallKicks(unittest.TestCase):
    def setUp(self):
        self._orig_ghost = tetris_main.GHOST_PIECE_ENABLED

    def tearDown(self):
        tetris_main.GHOST_PIECE_ENABLED = self._orig_ghost
        tetris_main.config.GHOST_PIECE_ENABLED = self._orig_ghost
        tetris_main.clear_font_cache()

    def test_wall_kick_rotates_i_and_t_pieces_against_walls(self):
        grid = tetris_main.create_grid()

        # Vertical I piece flush against left wall (x=0 puts column at j=2 -> 0+2-2=0)
        i_left = tetris_main.Piece(0, 8, tetris_shapes.I)
        self.assertTrue(tetris_main.valid_space(i_left, grid))
        # Without wall kicks it would go out of bounds; with wall kicks it shifts right
        self.assertTrue(tetris_main.try_rotate_piece(i_left, grid, direction=1))
        self.assertEqual(i_left.rotation, 1)
        self.assertTrue(tetris_main.valid_space(i_left, grid))
        self.assertGreater(i_left.x, 0)

        # Vertical I piece flush against right wall (x=9 puts column at 9+2-2=9)
        i_right = tetris_main.Piece(9, 8, tetris_shapes.I)
        self.assertTrue(tetris_main.valid_space(i_right, grid))
        self.assertTrue(tetris_main.try_rotate_piece(i_right, grid, direction=1))
        self.assertEqual(i_right.rotation, 1)
        self.assertTrue(tetris_main.valid_space(i_right, grid))
        self.assertLess(i_right.x, 9)

        # Boxed-in piece cannot rotate even with kicks and preserves original state
        locked = {
            (x, y): (70, 175, 225)
            for y in range(3, 12)
            for x in range(10)
            if x != 5
        }
        tight_grid = tetris_main.create_grid(locked)
        i_boxed = tetris_main.Piece(5, 8, tetris_shapes.I)
        self.assertFalse(tetris_main.try_rotate_piece(i_boxed, tight_grid, direction=1))
        self.assertEqual((i_boxed.x, i_boxed.y, i_boxed.rotation), (5, 8, 0))

    def test_ghost_positions_land_on_floor_and_locked_blocks_without_mutating_piece(self):
        grid_empty = tetris_main.create_grid()
        piece = tetris_main.Piece(5, 4, tetris_shapes.O)
        ghost_pos = tetris_main.get_ghost_positions(piece, grid_empty)
        self.assertEqual(piece.y, 4)  # Original piece untouched
        self.assertEqual(max(y for _, y in ghost_pos), 19)

        # With a locked block at (4, 15), O piece lands directly above it (max y == 14)
        grid_locked = tetris_main.create_grid({(4, 15): (70, 175, 225)})
        ghost_pos2 = tetris_main.get_ghost_positions(piece, grid_locked)
        self.assertEqual(max(y for _, y in ghost_pos2), 14)

    def test_ghost_renders_and_toggles_via_shortcut_and_cli(self):
        self.assertFalse(tetris_main.parse_args([]).no_ghost)
        self.assertTrue(tetris_main.parse_args(["--no-ghost"]).no_ghost)

        tetris_main.GHOST_PIECE_ENABLED = True
        self.assertFalse(tetris_main.toggle_ghost_piece())
        self.assertFalse(tetris_main.GHOST_PIECE_ENABLED)
        self.assertTrue(tetris_main.toggle_ghost_piece())
        self.assertTrue(tetris_main.GHOST_PIECE_ENABLED)

        pygame.init()
        try:
            surface = pygame.Surface(
                (tetris_main.screen_width, tetris_main.screen_height)
            )
            grid = tetris_main.create_grid()
            piece = tetris_main.Piece(5, 4, tetris_shapes.O)
            ghost_pos = tetris_main.get_ghost_positions(piece, grid)
            tetris_main.draw_window(
                surface,
                grid,
                ghost_positions=ghost_pos,
                ghost_color=piece.color,
                ghost_enabled=True,
            )
            gx, gy = ghost_pos[0]
            px = tetris_main.top_left_x + gx * tetris_main.block_size + 15
            py = tetris_main.top_left_y + gy * tetris_main.block_size + 15
            # Ghost interior is tinted non-black
            self.assertNotEqual(surface.get_at((px, py))[:3], (0, 0, 0))
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()


class TestStage14BagAndHold(unittest.TestCase):
    def tearDown(self):
        tetris_main.clear_font_cache()

    def test_seven_bag_deals_all_seven_shapes_every_bag(self):
        import random

        bag = tetris_main.SevenBagRandomizer(rng=random.Random(42))
        for _ in range(5):
            drawn = [bag.next_shape() for _ in range(7)]
            self.assertEqual(len(drawn), 7)
            for shape_template in tetris_shapes.shapes:
                self.assertIn(shape_template, drawn)

    def test_hold_piece_swaps_once_per_drop_and_resets_position_rotation(self):
        p_cur = tetris_main.Piece(2, 10, tetris_shapes.T)
        p_cur.rotation = 2
        p_n1 = tetris_main.Piece(5, 0, tetris_shapes.I)
        p_n2 = tetris_main.Piece(5, 0, tetris_shapes.O)
        p_n3 = tetris_main.Piece(5, 0, tetris_shapes.L)
        p_extra = tetris_main.Piece(5, 0, tetris_shapes.S)
        queue = [p_n1, p_n2, p_n3]

        # First hold: current T stashed (reset to 5,0,rot=0), I popped from queue
        cur, held, swapped = tetris_main.hold_current_piece(
            p_cur, None, queue, True, shape_fn=lambda: p_extra
        )
        self.assertTrue(swapped)
        self.assertIs(cur, p_n1)
        self.assertIs(held.shape, tetris_shapes.T)
        self.assertEqual((held.x, held.y, held.rotation), (5, 0, 0))
        self.assertEqual(queue, [p_n2, p_n3, p_extra])

        # Second hold before lock (can_hold=False) is ignored
        cur2, held2, swapped2 = tetris_main.hold_current_piece(
            cur, held, queue, False, shape_fn=lambda: p_extra
        )
        self.assertFalse(swapped2)
        self.assertIs(cur2, cur)
        self.assertIs(held2, held)

        # Next hold after lock swaps current I with held T without touching queue
        cur3, held3, swapped3 = tetris_main.hold_current_piece(
            cur, held, queue, True, shape_fn=lambda: p_extra
        )
        self.assertTrue(swapped3)
        self.assertIs(cur3.shape, tetris_shapes.T)
        self.assertIs(held3.shape, tetris_shapes.I)
        self.assertEqual(queue, [p_n2, p_n3, p_extra])

    def test_hold_box_renders_above_next_shapes_without_overlap(self):
        pygame.init()
        try:
            surface = pygame.Surface(
                (tetris_main.screen_width, tetris_main.screen_height)
            )
            right_edge = tetris_main.top_left_x + tetris_main.play_width
            held = tetris_main.Piece(5, 0, tetris_shapes.T)
            next_q = [tetris_main.Piece(5, 0, tetris_shapes.I) for _ in range(3)]

            h_head, h_box, h_rects = tetris_main.draw_hold_piece(held, surface, True)
            n_head, n_rects = tetris_main.draw_next_shapes(next_q, surface)

            self.assertGreater(h_box.left, right_edge)
            self.assertLess(h_box.right, tetris_main.screen_width)
            self.assertEqual(len(h_rects), 4)
            self.assertLess(h_box.bottom, n_head.top)
            for piece_rects in n_rects:
                for rect in piece_rects:
                    self.assertLess(rect.bottom, tetris_main.screen_height)
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()


class TestStage15ClassicScoringAndLevels(unittest.TestCase):
    def tearDown(self):
        tetris_main.clear_font_cache()

    def test_classic_multi_line_scoring(self):
        self.assertEqual(tetris_main.calculate_line_score(0, 1), 0)
        self.assertEqual(tetris_main.calculate_line_score(1, 1), 100)
        self.assertEqual(tetris_main.calculate_line_score(2, 1), 300)
        self.assertEqual(tetris_main.calculate_line_score(3, 1), 500)
        self.assertEqual(tetris_main.calculate_line_score(4, 1), 800)
        self.assertEqual(tetris_main.calculate_line_score(4, 3), 2400)

    def test_level_progression_and_fall_speed_curve(self):
        self.assertEqual(tetris_main.calculate_level(0), 1)
        self.assertEqual(tetris_main.calculate_level(9), 1)
        self.assertEqual(tetris_main.calculate_level(10), 2)
        self.assertEqual(tetris_main.calculate_level(25), 3)

        s1 = tetris_main.fall_speed_for_level(1)
        s2 = tetris_main.fall_speed_for_level(2)
        s5 = tetris_main.fall_speed_for_level(5)
        s30 = tetris_main.fall_speed_for_level(30)
        self.assertGreater(s1, s2)
        self.assertGreater(s2, s5)
        self.assertEqual(s30, tetris_main.config.MIN_LEVEL_FALL_SPEED)

    def test_level_and_lines_layout_in_left_sidebar(self):
        pygame.init()
        try:
            surface = pygame.Surface(
                (tetris_main.screen_width, tetris_main.screen_height)
            )
            grid = tetris_main.create_grid()
            rects = tetris_main.draw_window(
                surface, grid, score=2400, last_score=5000, level=3, lines=22
            )
            self.assertGreater(rects["level_label"].top, rects["score_value"].bottom)
            self.assertLess(rects["level_label"].right, rects["lines_label"].left)
            self.assertLess(rects["level_value"].bottom, rects["controls_heading"].top)
            self.assertLess(rects["lines_value"].bottom, rects["controls_heading"].top)
            self.assertLess(rects["lines_label"].right, tetris_main.top_left_x)
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()


class TestStage16AudioAndChiptune(unittest.TestCase):
    def test_korobeiniki_and_sfx_wav_generation(self):
        import io
        import time
        import wave
        from tetris import audio

        start = time.perf_counter()
        music_wav = audio.generate_korobeiniki_wav()
        sfx_map = audio.generate_sfx_wavs()
        elapsed = time.perf_counter() - start

        # Synthesis should be fast (< 2s) and produce valid 16-bit mono WAV
        self.assertLess(elapsed, 2.0)
        with wave.open(io.BytesIO(music_wav), "rb") as wf:
            self.assertEqual(wf.getnchannels(), 1)
            self.assertEqual(wf.getsampwidth(), 2)
            self.assertEqual(wf.getframerate(), audio.SAMPLE_RATE)
            self.assertGreater(wf.getnframes(), audio.SAMPLE_RATE * 10)

        for name in (
            "move",
            "rotate",
            "hold",
            "hard_drop",
            "line_clear",
            "tetris_clear",
            "level_up",
            "game_over",
        ):
            self.assertIn(name, sfx_map)
            with wave.open(io.BytesIO(sfx_map[name]), "rb") as wf:
                self.assertEqual(wf.getnchannels(), 1)
                self.assertGreater(wf.getnframes(), 100)

    def test_audio_manager_volume_mute_and_headless_safety(self):
        from tetris.audio import AudioManager

        mgr = AudioManager(music_volume=0.5, sfx_volume=0.7, muted=False, init_mixer=False)
        self.assertFalse(mgr.available)
        # Safe no-op calls when mixer unavailable
        mgr.start_music()
        mgr.pause_music()
        mgr.unpause_music()
        mgr.play_sfx("move")
        mgr.stop_music()

        # Volume clamping and mute toggle
        self.assertEqual(mgr.set_music_volume(1.4), 1.0)
        self.assertEqual(mgr.set_sfx_volume(-0.5), 0.0)
        self.assertTrue(mgr.toggle_mute())
        self.assertTrue(mgr.muted)
        mgr.adjust_volume(0.1)
        self.assertFalse(mgr.muted)
        self.assertAlmostEqual(mgr.sfx_volume, 0.1)

        # CLI --mute flag
        self.assertFalse(tetris_main.parse_args([]).mute)
        self.assertTrue(tetris_main.parse_args(["--mute"]).mute)

    def test_audio_manager_initializes_under_dummy_driver(self):
        from tetris import audio
        from tetris.audio import AudioManager

        audio.pre_init_mixer()
        pygame.init()
        try:
            mgr = AudioManager(music_volume=0.4, sfx_volume=0.6, muted=False)
            self.assertTrue(mgr.available)
            mgr.start_music()
            self.assertTrue(mgr.is_music_playing())
            # Playing many SFX must never interrupt the reserved music channel
            for _ in range(20):
                mgr.play_sfx("move")
            self.assertTrue(mgr.is_music_playing())
            mgr.set_music_ducked(True)
            self.assertAlmostEqual(mgr._effective_music_volume(), 0.14)
            mgr.set_music_ducked(False)
            self.assertAlmostEqual(mgr._effective_music_volume(), 0.4)
            # Watchdog restarts music automatically if channel stops unexpectedly
            mgr._music_channel.stop()
            self.assertFalse(mgr.is_music_playing())
            mgr.ensure_music_playing()
            self.assertTrue(mgr.is_music_playing())
            mgr.pause_music()
            mgr.unpause_music()
            mgr.toggle_mute()
            mgr.shutdown()
        finally:
            pygame.quit()


class TestStage17MenusAndSettingsUI(unittest.TestCase):
    def setUp(self):
        self._orig_uniform = tetris_main.USE_UNIFORM_PIECE_COLOR
        self._orig_anim = tetris_main.LINE_CLEAR_ANIMATION_ENABLED
        self._orig_ghost = tetris_main.GHOST_PIECE_ENABLED

    def tearDown(self):
        tetris_main.USE_UNIFORM_PIECE_COLOR = self._orig_uniform
        tetris_main.config.USE_UNIFORM_PIECE_COLOR = self._orig_uniform
        tetris_main.LINE_CLEAR_ANIMATION_ENABLED = self._orig_anim
        tetris_main.config.LINE_CLEAR_ANIMATION_ENABLED = self._orig_anim
        tetris_main.GHOST_PIECE_ENABLED = self._orig_ghost
        tetris_main.config.GHOST_PIECE_ENABLED = self._orig_ghost
        tetris_main.clear_font_cache()

    def test_title_settings_and_keybinds_screens_render_inside_window(self):
        from tetris.config import Settings

        pygame.init()
        try:
            surface = pygame.Surface(
                (tetris_main.screen_width, tetris_main.screen_height)
            )
            win_rect = surface.get_rect()
            settings = Settings()

            t_rect, t_items, t_footer = tetris_main.draw_title_screen(surface, 0)
            self.assertTrue(win_rect.contains(t_rect))
            self.assertEqual(len(t_items), 3)
            self.assertTrue(win_rect.contains(t_footer))

            s_rect, s_rows, s_footer = tetris_main.draw_settings_screen(
                surface, settings, 4
            )
            self.assertTrue(win_rect.contains(s_rect))
            self.assertTrue(all(win_rect.contains(r) for r in s_rows))
            self.assertTrue(win_rect.contains(s_footer))

            k_rect, k_rows, k_footer = tetris_main.draw_keybinds_screen(
                surface, settings, selected_row=0, selected_col=1, listening=True
            )
            self.assertTrue(win_rect.contains(k_rect))
            self.assertTrue(all(win_rect.contains(r) for r in k_rows))
            self.assertTrue(win_rect.contains(k_footer))
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()

    def test_settings_menu_updates_values_and_persists(self):
        from tetris.audio import AudioManager
        from tetris.config import Settings

        pygame.init()
        try:
            win = pygame.display.set_mode(
                (tetris_main.screen_width, tetris_main.screen_height)
            )
            settings = Settings(music_volume=0.5, sfx_volume=0.5, muted=False)
            audio_mgr = AudioManager(init_mixer=False)

            with tempfile.TemporaryDirectory() as tmpdir:
                save_path = Path(tmpdir) / "settings.json"
                # Row 0: toggle uniform color (Enter) -> False
                # Down x4 -> Row 4 (music_volume): Right (+0.1 -> 0.6)
                # Down -> Row 5 (sfx_volume): Left (-0.1 -> 0.4)
                # Esc -> save & exit
                frames = [
                    [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=0)],
                    [
                        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN, mod=0),
                        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN, mod=0),
                        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN, mod=0),
                        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN, mod=0),
                        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT, mod=0),
                    ],
                    [
                        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN, mod=0),
                        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LEFT, mod=0),
                    ],
                    [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0)],
                ]
                with mock.patch.object(pygame.event, "get", side_effect=frames):
                    keep_running = tetris_main.run_settings_menu(
                        win, settings, audio_manager=audio_mgr, save_path=save_path
                    )

                self.assertTrue(keep_running)
                loaded = Settings.load(save_path)
                self.assertFalse(loaded.use_uniform_piece_color)
                self.assertAlmostEqual(loaded.music_volume, 0.6)
                self.assertAlmostEqual(loaded.sfx_volume, 0.4)
                self.assertAlmostEqual(audio_mgr.music_volume, 0.6)
                self.assertAlmostEqual(audio_mgr.sfx_volume, 0.4)
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()

    def test_keybinds_menu_rebinds_alternative_and_clears_with_backspace(self):
        from tetris.config import Settings

        pygame.init()
        try:
            win = pygame.display.set_mode(
                (tetris_main.screen_width, tetris_main.screen_height)
            )
            settings = Settings()
            # Row 0 (move_left), move right to Alternative col, Enter -> press 'j',
            # then Esc to exit
            frames = [
                [
                    pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT, mod=0),
                    pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=0),
                ],
                [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_j, mod=0)],
                [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0)],
            ]
            with mock.patch.object(pygame.event, "get", side_effect=frames):
                ok = tetris_main.run_keybinds_menu(win, settings)
            self.assertTrue(ok)
            self.assertTrue(settings.matches("move_left", pygame.K_LEFT))
            self.assertTrue(settings.matches("move_left", pygame.K_j))
            self.assertFalse(settings.matches("move_left", pygame.K_a))

            # Clear alternative with Backspace
            frames_clear = [
                [
                    pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT, mod=0),
                    pygame.event.Event(pygame.KEYDOWN, key=pygame.K_BACKSPACE, mod=0),
                    pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0),
                ]
            ]
            with mock.patch.object(pygame.event, "get", side_effect=frames_clear):
                ok2 = tetris_main.run_keybinds_menu(win, settings)
            self.assertTrue(ok2)
            self.assertEqual(settings.keybinds["move_left"], ["left", None])
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()

    def test_custom_keybind_works_in_gameplay_and_pause_menu_main_menu_option(self):
        from tetris.config import Settings

        pygame.init()
        try:
            win = pygame.display.set_mode(
                (tetris_main.screen_width, tetris_main.screen_height)
            )
            settings = Settings()
            settings.set_keybind("move_left", 1, pygame.K_j)

            p_cur = tetris_main.Piece(5, 5, tetris_shapes.O)
            next_q = [tetris_main.Piece(5, 0, tetris_shapes.I) for _ in range(3)]

            # Frame 1: Press custom alt key 'j' -> moves piece left to x=4
            # Frame 2: Pause -> Down x3 to "Main Menu" -> Enter (returns True, not quit!)
            frames = [
                [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_j, mod=0)],
                [
                    pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p, mod=0),
                    pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN, mod=0),
                    pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN, mod=0),
                    pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN, mod=0),
                    pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=0),
                ],
            ]
            mock_clock = mock.MagicMock()
            mock_clock.tick.return_value = 16
            with mock.patch.object(pygame.time, "Clock", return_value=mock_clock), \
                 mock.patch.object(pygame.event, "get", side_effect=frames), \
                 mock.patch.object(tetris_main, "update_score"), \
                 mock.patch.object(tetris_main, "get_shape", side_effect=[p_cur, *next_q]):
                returned_to_menu = tetris_main.main(win, settings=settings)

            self.assertTrue(returned_to_menu)
            self.assertEqual(p_cur.x, 4)
        finally:
            tetris_main.clear_font_cache()
            pygame.quit()


class TestStage20WebEngineAndCleanup(unittest.TestCase):
    def test_web_engine_runs_pure_python_without_pygame(self):
        repo_root = Path(__file__).resolve().parent.parent
        code = (
            "import json, sys; "
            "sys.modules['pygame'] = None; "
            "from tetris import web_engine; "
            "s = json.loads(web_engine.dispatch('init', json.dumps({'high_score': 50}))); "
            "assert s['high_score'] == 50; "
            "assert len(s['grid']) == 20 and len(s['grid'][0]) == 10; "
            "assert len(s['next_pieces']) == 3; "
            "s2 = json.loads(web_engine.dispatch('press', json.dumps({'action': 'hold'}))); "
            "assert s2['hold'] is not None and not s2['can_hold']; "
            "s3 = json.loads(web_engine.dispatch('press', json.dumps({'action': 'hard_drop'}))); "
            "assert s3['score'] > 0 and 'hard_drop' in s3['events']; "
            "print('PURE_PYTHON_OK')"
        )
        proc = subprocess.run(
            [sys.executable, "-c", code],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("PURE_PYTHON_OK", proc.stdout)

    def test_web_tetris_game_movement_animation_pause_and_options(self):
        from tetris.web_engine import WebTetrisGame

        game = WebTetrisGame(high_score=100, line_clear_animation=True)
        state = game.get_state()
        self.assertEqual(state["level"], 1)
        self.assertEqual(state["lines"], 0)
        self.assertTrue(len(state["ghost"]) == 4)

        # Toggle ghost off
        state = game.press("toggle_ghost")
        self.assertFalse(state["ghost_piece"])
        self.assertEqual(state["ghost"], [])

        # Pause freezes gravity
        y_before = game.current_piece.y
        game.set_paused(True)
        game.step(2000)
        self.assertEqual(game.current_piece.y, y_before)
        game.set_paused(False)

        # Complete a row and verify animation lifecycle + line_clear event
        c = tetris_main.UNIFORM_PIECE_COLOR
        game.locked_positions = {(x, 19): c for x in range(10) if x not in (3, 4, 5, 6)}
        game.current_piece = tetris_main.Piece(5, 5, tetris_shapes.I)
        game.current_piece.rotation = 1
        s_drop = game.press("hard_drop")
        self.assertTrue(s_drop["clearing"])
        self.assertIn("hard_drop", s_drop["events"])

        # Advance animation past 260ms -> clears row, adds 100 pts, emits line_clear
        s_done = game.step(150)
        self.assertTrue(s_done["clearing"])
        s_done = game.step(150)
        self.assertFalse(s_done["clearing"])
        self.assertEqual(s_done["lines"], 1)
        self.assertIn("line_clear", s_done["events"])


class TestStage21WebBundleAndWorkflow(unittest.TestCase):
    def test_build_gh_pages_creates_self_contained_pyodide_bundle(self):
        import zipfile
        from scripts import build_gh_pages

        repo_root = Path(__file__).resolve().parent.parent
        workflow_path = repo_root / ".github" / "workflows" / "deploy-pages.yml"
        self.assertTrue(workflow_path.exists())
        self.assertIn(
            "scripts/build_gh_pages.py", workflow_path.read_text(encoding="utf-8")
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir) / "site"
            build_gh_pages.build_site(out_dir)

            for fname in (
                "index.html",
                "style.css",
                "app.js",
                "audio.js",
                ".nojekyll",
                "tetris_pkg.zip",
            ):
                self.assertTrue((out_dir / fname).is_file(), f"Missing {fname}")

            # Verify retro handheld mobile console controls are bundled
            html = (out_dir / "index.html").read_text(encoding="utf-8")
            css = (out_dir / "style.css").read_text(encoding="utf-8")
            js = (out_dir / "app.js").read_text(encoding="utf-8")
            for token in (
                "handheld-deck",
                "dpad",
                "ab-cluster",
                'data-touch="hard_drop"',
                'data-touch="move_left"',
                'data-touch="move_right"',
                'data-touch="soft_drop"',
                'data-touch="rotate_cw"',
                'data-touch="rotate_ccw"',
                'data-touch="hold"',
                'data-touch="toggle_mute"',
                'data-touch="pause"',
            ):
                self.assertIn(token, html)
            self.assertIn(".dpad-up", css)
            self.assertIn(".ab-cradle", css)
            self.assertIn("drawMobileCanvas", js)

            # Extract zip into an isolated folder and verify it runs without pygame or repo root
            extract_dir = Path(tmpdir) / "unpacked"
            with zipfile.ZipFile(out_dir / "tetris_pkg.zip", "r") as zf:
                zf.extractall(extract_dir)

            code = (
                "import json, sys; "
                "sys.modules['pygame'] = None; "
                f"sys.path.insert(0, {str(extract_dir)!r}); "
                "from tetris import web_engine; "
                "s = json.loads(web_engine.dispatch('init', '{}')); "
                "assert len(s['grid']) == 20 and len(s['next_pieces']) == 3; "
                "print('BUNDLE_OK')"
            )
            proc = subprocess.run(
                [sys.executable, "-c", code],
                cwd=str(extract_dir),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("BUNDLE_OK", proc.stdout)


if __name__ == "__main__":
    unittest.main()
