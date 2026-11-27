# Tetris

Tetris game using Pygame. Credit to [TechWithTim](https://www.techwithtim.net/tutorials/game-development-with-python/tetris-pygame/tutorial-1)
who provided the base code.

## Installation

```bash
pip install -e .
```

## Running the Game

After installing, start the game from the command line:

```bash
tetris
```

Or run directly as a Python module:

```bash
python -m tetris
```

Pass `--multicolor` to use classic per-shape colors instead of the uniform color theme, or `--no-animation` to disable the line-clear animation.

## Controls & Shortcuts

- **Left / Right** (`←`/`→` or `A`/`D`): Move piece (hold to repeat)
- **Down** (`↓` or `S`): Soft drop (hold to repeat)
- **Up** (`↑` or `W`): Rotate clockwise
- **Z**: Rotate counter-clockwise
- **Space**: Hard drop
- **P** or **Esc**: Pause / Resume
- **R**: Restart game
- **C**: Toggle uniform / multi-color pieces
- **V**: Toggle line-clear animation (Flash + Center-Out Sweep)
- **Ctrl+Q**: Quit anytime
- **Q**: Quit from Main Menu or Pause screen
