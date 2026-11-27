# Tetris

Tetris game using Pygame. Credit to [TechWithTim](https://www.techwithtim.net/tutorials/game-development-with-python/tetris-pygame/tutorial-1)
who provided the base code.

## Features

- Classic 7-bag tetromino randomizer, wall kicks, ghost landing preview, and Hold piece
- Classic multi-line scoring (`100 / 300 / 500 / 800 × level`), soft/hard-drop bonuses, and level-based speed curve
- Toggleable Flash + Center-Out Sweep line-clear animation & uniform/multi-color piece themes
- Synthesized 8-bit chiptune background music (*Korobeiniki*, 1861 public domain) + retro sound effects with independent music/SFX volume and mute controls
- Interactive Title Screen, Pause Menu, and persistent Settings & Keybindings editor (primary + alternative keys for every action)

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

CLI flags: `--multicolor`, `--no-animation`, `--no-ghost`, `--mute`.

## Default Controls & Shortcuts

All gameplay/toggle keys can be customized (with primary and alternative bindings) in **Settings → Controls / Keybindings**.

- **Move Left / Right**: `←` / `→` or `A` / `D` (hold to repeat)
- **Soft Drop**: `↓` or `S` (hold to repeat)
- **Rotate CW / CCW**: `↑` / `W` and `Z`
- **Hard Drop**: `Space`
- **Hold Piece**: `Shift` or `H`
- **Pause Menu**: `P` or `Esc`
- **Restart**: `R`
- **Toggle Colors**: `C`
- **Toggle Line-Clear Animation**: `V`
- **Toggle Ghost Piece**: `G`
- **Mute / Volume**: `M` to mute, `-` / `=` (or `[` / `]`) for volume
- **Quit**: `Ctrl+Q` anytime, or `Q` on Title / Pause screens
