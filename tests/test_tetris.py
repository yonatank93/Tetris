import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from tetris import main as tetris_main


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


if __name__ == "__main__":
    unittest.main()
