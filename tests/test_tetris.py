import os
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


if __name__ == "__main__":
    unittest.main()
