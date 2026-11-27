import copy
import json
from pathlib import Path

try:
    import pygame
except ImportError:
    pygame = None

FILE_DIR = Path(__file__).parent
SCORE_FILE = FILE_DIR / "scores.txt"
SETTINGS_FILE = FILE_DIR / "settings.json"

with open(FILE_DIR / "screen.json", "r", encoding="utf-8") as _f:
    screen = json.load(_f)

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

GHOST_PIECE_ENABLED = screen.get("ghost_piece", True)

FPS = 60
HORIZONTAL_REPEAT_DELAY_MS = 170
HORIZONTAL_REPEAT_INTERVAL_MS = 50
SOFT_DROP_INTERVAL_MS = 50

MIN_FALL_SPEED = 0.12
FALL_SPEED_STEP = 0.005
LEVEL_UP_INTERVAL_MS = 5000

LINE_CLEAR_POINTS = {1: 100, 2: 300, 3: 500, 4: 800}
LINES_PER_LEVEL = 10
BASE_FALL_SPEED = 0.85
MIN_LEVEL_FALL_SPEED = 0.08
SOFT_DROP_POINTS_PER_CELL = 1
HARD_DROP_POINTS_PER_CELL = 2

NEXT_PIECES_COUNT = 3
PREVIEW_BLOCK_SIZE = 22
PREVIEW_SLOT_HEIGHT = 115
HOLD_BOX_WIDTH = 140
HOLD_BOX_HEIGHT = 105

if pygame is not None:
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
else:
    PAUSE_KEYS = ()
    MODIFIER_KEYS = ()

DEFAULT_KEYBINDS = {
    "move_left": ["left", "a"],
    "move_right": ["right", "d"],
    "soft_drop": ["down", "s"],
    "rotate_cw": ["up", "w"],
    "rotate_ccw": ["z", None],
    "hard_drop": ["space", None],
    "hold": ["left shift", "h"],
    "pause": ["p", "escape"],
    "restart": ["r", None],
    "toggle_colors": ["c", None],
    "toggle_animation": ["v", None],
    "toggle_ghost": ["g", None],
    "toggle_mute": ["m", None],
}

ACTION_LABELS = {
    "move_left": "Move Left",
    "move_right": "Move Right",
    "soft_drop": "Soft Drop",
    "rotate_cw": "Rotate CW",
    "rotate_ccw": "Rotate CCW",
    "hard_drop": "Hard Drop",
    "hold": "Hold Piece",
    "pause": "Pause",
    "restart": "Restart",
    "toggle_colors": "Colors",
    "toggle_animation": "Clear FX",
    "toggle_ghost": "Ghost Piece",
    "toggle_mute": "Mute Audio",
}

_PRETTY_KEY_NAMES = {
    "left": "Left",
    "right": "Right",
    "up": "Up",
    "down": "Down",
    "space": "Space",
    "escape": "Esc",
    "return": "Enter",
    "left shift": "LShift",
    "right shift": "RShift",
    "left ctrl": "LCtrl",
    "right ctrl": "RCtrl",
    "tab": "Tab",
}


def format_key_name(key_name):
    if not key_name:
        return "-"
    lower = key_name.lower()
    if lower in _PRETTY_KEY_NAMES:
        return _PRETTY_KEY_NAMES[lower]
    if len(key_name) == 1:
        return key_name.upper()
    return key_name.title()


def key_name_to_code(key_name):
    if not key_name or pygame is None:
        return None
    try:
        return pygame.key.key_code(key_name)
    except ValueError:
        return None


def key_code_to_name(key_code):
    if key_code is None or pygame is None:
        return None
    return pygame.key.name(key_code)


def _clamp_volume(value):
    try:
        return round(max(0.0, min(1.0, float(value))), 2)
    except (TypeError, ValueError):
        return 0.5


class Settings:
    def __init__(
        self,
        use_uniform_piece_color=None,
        line_clear_animation=None,
        ghost_piece=None,
        music_volume=0.5,
        sfx_volume=0.7,
        muted=False,
        keybinds=None,
    ):
        self.use_uniform_piece_color = (
            USE_UNIFORM_PIECE_COLOR
            if use_uniform_piece_color is None
            else bool(use_uniform_piece_color)
        )
        self.line_clear_animation = (
            LINE_CLEAR_ANIMATION_ENABLED
            if line_clear_animation is None
            else bool(line_clear_animation)
        )
        self.ghost_piece = (
            GHOST_PIECE_ENABLED if ghost_piece is None else bool(ghost_piece)
        )
        self.music_volume = _clamp_volume(music_volume)
        self.sfx_volume = _clamp_volume(sfx_volume)
        self.muted = bool(muted)
        self.keybinds = copy.deepcopy(DEFAULT_KEYBINDS)
        if keybinds:
            for action, pair in keybinds.items():
                if action in self.keybinds and isinstance(pair, (list, tuple)):
                    primary = pair[0] if len(pair) > 0 else None
                    alt = pair[1] if len(pair) > 1 else None
                    self.keybinds[action] = [primary, alt]

    def to_dict(self):
        return {
            "use_uniform_piece_color": self.use_uniform_piece_color,
            "line_clear_animation": self.line_clear_animation,
            "ghost_piece": self.ghost_piece,
            "music_volume": self.music_volume,
            "sfx_volume": self.sfx_volume,
            "muted": self.muted,
            "keybinds": copy.deepcopy(self.keybinds),
        }

    def save(self, path=SETTINGS_FILE):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)
            f.write("\n")

    @classmethod
    def load(cls, path=SETTINGS_FILE):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                return cls()
            return cls(
                use_uniform_piece_color=data.get("use_uniform_piece_color"),
                line_clear_animation=data.get("line_clear_animation"),
                ghost_piece=data.get("ghost_piece"),
                music_volume=data.get("music_volume", 0.5),
                sfx_volume=data.get("sfx_volume", 0.7),
                muted=data.get("muted", False),
                keybinds=data.get("keybinds"),
            )
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            return cls()

    def reset_keybinds(self):
        self.keybinds = copy.deepcopy(DEFAULT_KEYBINDS)

    def reset_defaults(self):
        default = Settings()
        self.use_uniform_piece_color = default.use_uniform_piece_color
        self.line_clear_animation = default.line_clear_animation
        self.ghost_piece = default.ghost_piece
        self.music_volume = default.music_volume
        self.sfx_volume = default.sfx_volume
        self.muted = default.muted
        self.reset_keybinds()

    def set_music_volume(self, value):
        self.music_volume = _clamp_volume(value)

    def set_sfx_volume(self, value):
        self.sfx_volume = _clamp_volume(value)

    def keys_for(self, action):
        pair = self.keybinds.get(action, [])
        codes = []
        for name in pair:
            code = key_name_to_code(name)
            if code is not None and code not in codes:
                codes.append(code)
        return tuple(codes)

    def matches(self, action, key_code):
        return key_code in self.keys_for(action)

    def set_keybind(self, action, slot, key_code):
        if action not in self.keybinds or slot not in (0, 1):
            return
        self.keybinds[action][slot] = key_code_to_name(key_code)

    def format_keybind(self, action):
        pair = self.keybinds.get(action, [None, None])
        parts = [format_key_name(name) for name in pair if name]
        return " / ".join(parts) if parts else "-"


def update_score(nscore, score_file=SCORE_FILE):
    score = max_score(score_file)

    with open(score_file, "w", encoding="utf-8") as f:
        f.write(f"{max(score, nscore)}\n")


def max_score(score_file=SCORE_FILE):
    try:
        with open(score_file, "r", encoding="utf-8") as f:
            content = f.readline().strip()
        return int(content) if content else 0
    except (FileNotFoundError, ValueError):
        return 0
