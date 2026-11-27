"""Pure-Python stateful Tetris controller for browser execution via Pyodide."""

import json

try:
    from . import config, engine
except ImportError:
    import config
    import engine


def _serialize_preview_piece(piece):
    if piece is None:
        return None
    shape_format = piece.shape[piece.rotation % len(piece.shape)]
    cells = [
        [j, i]
        for i, line in enumerate(shape_format)
        for j, col in enumerate(line)
        if col == "0"
    ]
    return {
        "cells": cells,
        "color": list(piece.color),
    }


class WebTetrisGame:
    """Drives the real Python tetris.engine logic with JSON-serializable state."""

    def __init__(
        self,
        high_score=0,
        use_uniform_piece_color=True,
        line_clear_animation=True,
        ghost_piece=True,
    ):
        self.high_score = max(0, int(high_score))
        self.use_uniform_piece_color = bool(use_uniform_piece_color)
        self.line_clear_animation = bool(line_clear_animation)
        self.ghost_piece = bool(ghost_piece)

        self._bag = engine.SevenBagRandomizer()
        self.left_repeat = engine.KeyRepeat(
            config.HORIZONTAL_REPEAT_DELAY_MS, config.HORIZONTAL_REPEAT_INTERVAL_MS
        )
        self.right_repeat = engine.KeyRepeat(
            config.HORIZONTAL_REPEAT_DELAY_MS, config.HORIZONTAL_REPEAT_INTERVAL_MS
        )
        self.down_repeat = engine.KeyRepeat(
            config.SOFT_DROP_INTERVAL_MS, config.SOFT_DROP_INTERVAL_MS
        )

        self._events = []
        self.reset(high_score=self.high_score)

    def _spawn_piece(self):
        piece = self._bag.next_piece()
        piece.color = engine.get_piece_color(
            piece.shape, use_uniform=self.use_uniform_piece_color
        )
        return piece

    def reset(self, high_score=None):
        if high_score is not None:
            self.high_score = max(self.high_score, max(0, int(high_score)))
        self._bag.reset()
        self.locked_positions = {}
        self.current_piece = self._spawn_piece()
        self.next_pieces = [
            self._spawn_piece() for _ in range(config.NEXT_PIECES_COUNT)
        ]
        self.held_piece = None
        self.can_hold = True
        self.score = 0
        self.lines_cleared = 0
        self.level = engine.calculate_level(0)
        self.fall_speed = engine.fall_speed_for_level(self.level)
        self.fall_time = 0.0
        self.paused = False
        self.game_over = False
        self.change_piece = False
        self.clearing_rows = []
        self.clear_anim_elapsed = 0.0
        self._events = []
        self.release_all_keys()
        return self.get_state()

    def release_all_keys(self):
        self.left_repeat.release()
        self.right_repeat.release()
        self.down_repeat.release()

    def _recolor_pieces(self):
        if self.current_piece is not None:
            self.current_piece.color = engine.get_piece_color(
                self.current_piece.shape, use_uniform=self.use_uniform_piece_color
            )
        if self.held_piece is not None:
            self.held_piece.color = engine.get_piece_color(
                self.held_piece.shape, use_uniform=self.use_uniform_piece_color
            )
        for piece in self.next_pieces:
            piece.color = engine.get_piece_color(
                piece.shape, use_uniform=self.use_uniform_piece_color
            )
        if self.use_uniform_piece_color:
            for pos in self.locked_positions:
                self.locked_positions[pos] = config.UNIFORM_PIECE_COLOR

    def _pop_next(self):
        piece = self.next_pieces.pop(0)
        self.next_pieces.append(self._spawn_piece())
        return piece

    def _finish_row_clear(self, rows_to_clear):
        cleared = engine.remove_and_shift_rows(self.locked_positions, rows_to_clear)
        if cleared > 0:
            prev_level = self.level
            self.score += engine.calculate_line_score(cleared, self.level)
            self.high_score = max(self.high_score, self.score)
            self.lines_cleared += cleared
            self.level = engine.calculate_level(self.lines_cleared)
            self.fall_speed = engine.fall_speed_for_level(self.level)
            if self.level > prev_level:
                self._events.append("level_up")
            elif cleared >= 4:
                self._events.append("tetris_clear")
            else:
                self._events.append("line_clear")
        return cleared

    def set_options(
        self,
        use_uniform_piece_color=None,
        line_clear_animation=None,
        ghost_piece=None,
    ):
        if use_uniform_piece_color is not None:
            self.use_uniform_piece_color = bool(use_uniform_piece_color)
            self._recolor_pieces()
        if line_clear_animation is not None:
            self.line_clear_animation = bool(line_clear_animation)
            if not self.line_clear_animation and self.clearing_rows:
                self._finish_row_clear(self.clearing_rows)
                self.clearing_rows = []
                self.clear_anim_elapsed = 0.0
                self.current_piece = self._pop_next()
                self.can_hold = True
                self.fall_time = 0.0
        if ghost_piece is not None:
            self.ghost_piece = bool(ghost_piece)
        return self.get_state()

    def set_paused(self, paused):
        self.paused = bool(paused)
        self.release_all_keys()
        return self.get_state()

    def _lock_current_piece(self):
        if self.current_piece is None:
            return
        grid = engine.create_grid(self.locked_positions)
        shape_pos = engine.convert_shape_format(self.current_piece)
        for x, y in shape_pos:
            self.locked_positions[(x, y)] = self.current_piece.color
            if y >= 0:
                grid[y][x] = self.current_piece.color

        self.change_piece = False
        self.fall_time = 0.0
        full_rows = engine.find_full_rows(grid)
        if full_rows and self.line_clear_animation:
            self.clearing_rows = full_rows
            self.clear_anim_elapsed = 0.0
            self.current_piece = None
            self.down_repeat.release()
        else:
            self._finish_row_clear(full_rows)
            self.current_piece = self._pop_next()
            self.can_hold = True
            self._check_game_over()

    def _check_game_over(self):
        if engine.check_lost(self.locked_positions):
            self.game_over = True
            self.high_score = max(self.high_score, self.score)
            self.release_all_keys()
            self._events.append("game_over")

    def press(self, action):
        if action == "restart":
            return self.reset()
        if action == "pause":
            if not self.game_over:
                self.paused = not self.paused
                self.release_all_keys()
            return self.get_state()
        if action == "toggle_colors":
            return self.set_options(
                use_uniform_piece_color=not self.use_uniform_piece_color
            )
        if action == "toggle_animation":
            return self.set_options(
                line_clear_animation=not self.line_clear_animation
            )
        if action == "toggle_ghost":
            return self.set_options(ghost_piece=not self.ghost_piece)

        if self.paused or self.game_over or self.clearing_rows or self.current_piece is None:
            return self.get_state()

        grid = engine.create_grid(self.locked_positions)
        if action == "move_left":
            if engine.try_move_piece(self.current_piece, grid, dx=-1):
                self._events.append("move")
            self.left_repeat.press()
            self.right_repeat.release()
        elif action == "move_right":
            if engine.try_move_piece(self.current_piece, grid, dx=1):
                self._events.append("move")
            self.right_repeat.press()
            self.left_repeat.release()
        elif action == "soft_drop":
            if engine.try_move_piece(self.current_piece, grid, dy=1):
                self.score += config.SOFT_DROP_POINTS_PER_CELL
                self.high_score = max(self.high_score, self.score)
                self.fall_time = 0.0
            elif self.current_piece.y >= 0:
                self._lock_current_piece()
            self.down_repeat.press()
        elif action == "rotate_cw":
            if engine.try_rotate_piece(self.current_piece, grid, direction=1):
                self._events.append("rotate")
        elif action == "rotate_ccw":
            if engine.try_rotate_piece(self.current_piece, grid, direction=-1):
                self._events.append("rotate")
        elif action == "hard_drop":
            dropped = engine.hard_drop(self.current_piece, grid)
            self.score += dropped * config.HARD_DROP_POINTS_PER_CELL
            self.high_score = max(self.high_score, self.score)
            self._events.append("hard_drop")
            self.down_repeat.release()
            self._lock_current_piece()
        elif action == "hold":
            new_cur, new_held, swapped = engine.hold_current_piece(
                self.current_piece,
                self.held_piece,
                self.next_pieces,
                self.can_hold,
                shape_fn=self._spawn_piece,
            )
            if swapped:
                new_cur.color = engine.get_piece_color(
                    new_cur.shape, use_uniform=self.use_uniform_piece_color
                )
                new_held.color = engine.get_piece_color(
                    new_held.shape, use_uniform=self.use_uniform_piece_color
                )
                self.current_piece = new_cur
                self.held_piece = new_held
                self.can_hold = False
                self.fall_time = 0.0
                self.down_repeat.release()
                self._events.append("hold")

        return self.get_state()

    def release(self, action):
        if action == "move_left":
            self.left_repeat.release()
        elif action == "move_right":
            self.right_repeat.release()
        elif action == "soft_drop":
            self.down_repeat.release()

    def step(self, dt_ms):
        dt = max(0.0, min(250.0, float(dt_ms)))
        if self.paused or self.game_over:
            return self.get_state()

        if self.clearing_rows:
            self.clear_anim_elapsed += dt
            if self.clear_anim_elapsed >= config.LINE_CLEAR_ANIM_DURATION_MS:
                self._finish_row_clear(self.clearing_rows)
                self.clearing_rows = []
                self.clear_anim_elapsed = 0.0
                self.current_piece = self._pop_next()
                self.can_hold = True
                self.fall_time = 0.0
                self._check_game_over()
            return self.get_state()

        if self.current_piece is None:
            return self.get_state()

        grid = engine.create_grid(self.locked_positions)

        self.fall_time += dt
        if self.fall_time / 1000.0 > self.fall_speed:
            self.fall_time = 0.0
            if (
                not engine.try_move_piece(self.current_piece, grid, dy=1)
                and self.current_piece.y >= 0
            ):
                self._lock_current_piece()
                return self.get_state()

        for _ in range(self.left_repeat.update(dt)):
            if engine.try_move_piece(self.current_piece, grid, dx=-1):
                self._events.append("move")
        for _ in range(self.right_repeat.update(dt)):
            if engine.try_move_piece(self.current_piece, grid, dx=1):
                self._events.append("move")
        for _ in range(self.down_repeat.update(dt)):
            if engine.try_move_piece(self.current_piece, grid, dy=1):
                self.score += config.SOFT_DROP_POINTS_PER_CELL
                self.high_score = max(self.high_score, self.score)
                self.fall_time = 0.0
            elif self.current_piece.y >= 0:
                self._lock_current_piece()
                break

        return self.get_state()

    def get_state(self):
        grid = engine.create_grid(self.locked_positions)
        ghost = []
        ghost_color = None

        if self.clearing_rows:
            engine.apply_line_clear_animation(
                grid, self.clearing_rows, self.clear_anim_elapsed
            )
        elif self.current_piece is not None:
            if self.ghost_piece and not self.game_over:
                ghost = [
                    [x, y]
                    for x, y in engine.get_ghost_positions(self.current_piece, grid)
                    if y >= 0
                ]
                ghost_color = list(self.current_piece.color)
            for x, y in engine.convert_shape_format(self.current_piece):
                if y >= 0:
                    grid[y][x] = self.current_piece.color

        serialized_grid = [
            [list(cell) if cell != (0, 0, 0) else None for cell in row]
            for row in grid
        ]
        events = list(self._events)
        self._events.clear()

        return {
            "grid": serialized_grid,
            "ghost": ghost,
            "ghost_color": ghost_color,
            "hold": _serialize_preview_piece(self.held_piece),
            "can_hold": self.can_hold,
            "next_pieces": [
                _serialize_preview_piece(p) for p in self.next_pieces
            ],
            "score": self.score,
            "high_score": self.high_score,
            "level": self.level,
            "lines": self.lines_cleared,
            "paused": self.paused,
            "game_over": self.game_over,
            "clearing": bool(self.clearing_rows),
            "use_uniform_piece_color": self.use_uniform_piece_color,
            "line_clear_animation": self.line_clear_animation,
            "ghost_piece": self.ghost_piece,
            "events": events,
        }


_GAME_INSTANCE = None


def dispatch(command, payload_json=""):
    global _GAME_INSTANCE
    data = json.loads(payload_json) if payload_json else {}

    if command == "init" or _GAME_INSTANCE is None:
        _GAME_INSTANCE = WebTetrisGame(
            high_score=data.get("high_score", 0),
            use_uniform_piece_color=data.get("use_uniform_piece_color", True),
            line_clear_animation=data.get("line_clear_animation", True),
            ghost_piece=data.get("ghost_piece", True),
        )
        return json.dumps(_GAME_INSTANCE.get_state())

    if command == "step":
        return json.dumps(_GAME_INSTANCE.step(data.get("dt", 16.0)))
    if command == "press":
        return json.dumps(_GAME_INSTANCE.press(data.get("action", "")))
    if command == "release":
        _GAME_INSTANCE.release(data.get("action", ""))
        return json.dumps({"ok": True})
    if command == "release_all":
        _GAME_INSTANCE.release_all_keys()
        return json.dumps({"ok": True})
    if command == "reset":
        return json.dumps(_GAME_INSTANCE.reset(high_score=data.get("high_score")))
    if command == "set_paused":
        return json.dumps(_GAME_INSTANCE.set_paused(data.get("paused", False)))
    if command == "set_options":
        return json.dumps(
            _GAME_INSTANCE.set_options(
                use_uniform_piece_color=data.get("use_uniform_piece_color"),
                line_clear_animation=data.get("line_clear_animation"),
                ghost_piece=data.get("ghost_piece"),
            )
        )
    if command == "state":
        return json.dumps(_GAME_INSTANCE.get_state())
    raise ValueError(f"Unknown command: {command}")
