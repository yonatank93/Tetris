import pygame

try:
    from . import config
except ImportError:
    import config

pygame.font.init()

_FONT_CACHE = {}

CONTROLS_GUIDE = [
    ("Left/Right, A/D", "Move"),
    ("Down / S", "Soft Drop"),
    ("Up / W", "Rotate CW"),
    ("Z", "Rotate CCW"),
    ("Space", "Hard Drop"),
    ("Shift / H", "Hold"),
    ("P / Esc", "Pause"),
    ("R", "Restart"),
    ("C", "Colors"),
    ("V", "Clear FX"),
    ("G", "Ghost"),
    ("Ctrl+Q", "Quit"),
]


def get_font(size, bold=False):
    if not pygame.font.get_init():
        pygame.font.init()
        _FONT_CACHE.clear()
    key = (size, bold)
    font = _FONT_CACHE.get(key)
    if font is None:
        font = pygame.font.SysFont("comicsans", size, bold=bold)
        _FONT_CACHE[key] = font
    return font


def clear_font_cache():
    _FONT_CACHE.clear()


def draw_block(
    surface,
    color,
    rect,
    outline_color=config.BLOCK_OUTLINE_COLOR,
    outline_width=config.BLOCK_OUTLINE_WIDTH,
):
    pygame.draw.rect(surface, color, rect, 0)
    if outline_width > 0:
        pygame.draw.rect(surface, outline_color, rect, outline_width)


def draw_centered_text(surface, text, font, color, center_x, y):
    label = font.render(text, 1, color)
    rect = label.get_rect(midtop=(int(center_x), int(y)))
    surface.blit(label, rect)
    return rect


def draw_text_middle(surface, text, size, color):
    font = get_font(size, bold=True)
    label = font.render(text, 1, color)

    surface.blit(
        label,
        (
            config.top_left_x + config.play_width / 2 - (label.get_width() / 2),
            config.top_left_y + config.play_height / 2 - label.get_height() / 2,
        ),
    )


def draw_grid(surface, grid):
    sx = config.top_left_x
    sy = config.top_left_y

    for i in range(len(grid)):
        pygame.draw.line(
            surface,
            (128, 128, 128),
            (sx, sy + i * config.block_size),
            (sx + config.play_width - 1, sy + i * config.block_size),
        )
    if grid:
        for j in range(len(grid[0])):
            pygame.draw.line(
                surface,
                (128, 128, 128),
                (sx + j * config.block_size, sy),
                (sx + j * config.block_size, sy + config.play_height - 1),
            )


def get_shape_preview_rects(
    shape, center_x, top_y, cell_size=config.block_size, slot_height=None
):
    shape_format = shape.shape[shape.rotation % len(shape.shape)]
    cells = [
        (j, i)
        for i, line in enumerate(shape_format)
        for j, column in enumerate(line)
        if column == "0"
    ]
    if not cells:
        return []

    min_j = min(j for j, _ in cells)
    max_j = max(j for j, _ in cells)
    min_i = min(i for _, i in cells)
    max_i = max(i for _, i in cells)

    piece_width = (max_j - min_j + 1) * cell_size
    piece_height = (max_i - min_i + 1) * cell_size
    start_x = int(center_x - piece_width / 2)
    if slot_height is not None:
        start_y = int(top_y + (slot_height - piece_height) / 2)
    else:
        start_y = int(top_y)

    return [
        pygame.Rect(
            start_x + (j - min_j) * cell_size,
            start_y + (i - min_i) * cell_size,
            cell_size,
            cell_size,
        )
        for j, i in cells
    ]


def draw_next_shape(shape, surface):
    font = get_font(28)
    right_panel_x = config.top_left_x + config.play_width
    right_panel_center_x = right_panel_x + (config.screen_width - right_panel_x) / 2

    heading_rect = draw_centered_text(
        surface,
        "Next Shape",
        font,
        (255, 255, 255),
        right_panel_center_x,
        config.top_left_y + 120,
    )

    preview_rects = get_shape_preview_rects(
        shape, right_panel_center_x, heading_rect.bottom + 20
    )
    for rect in preview_rects:
        draw_block(surface, shape.color, rect)

    return heading_rect, preview_rects


def draw_hold_piece(held_piece, surface, can_hold=True):
    font = get_font(24)
    right_panel_x = config.top_left_x + config.play_width
    right_panel_center_x = right_panel_x + (config.screen_width - right_panel_x) / 2

    heading_rect = draw_centered_text(
        surface,
        "Hold",
        font,
        (255, 255, 255) if can_hold else (140, 140, 140),
        right_panel_center_x,
        config.top_left_y + 18,
    )

    box_rect = pygame.Rect(
        int(right_panel_center_x - config.HOLD_BOX_WIDTH / 2),
        heading_rect.bottom + 8,
        config.HOLD_BOX_WIDTH,
        config.HOLD_BOX_HEIGHT,
    )
    border_color = (110, 110, 110) if can_hold else (70, 70, 70)
    pygame.draw.rect(surface, border_color, box_rect, 2)

    preview_rects = []
    if held_piece is not None:
        preview_rects = get_shape_preview_rects(
            held_piece,
            right_panel_center_x,
            box_rect.top,
            cell_size=config.PREVIEW_BLOCK_SIZE,
            slot_height=box_rect.height,
        )
        color = (
            held_piece.color
            if can_hold
            else tuple(max(40, c // 2) for c in held_piece.color)
        )
        outline = config.BLOCK_OUTLINE_COLOR if can_hold else (130, 130, 130)
        for rect in preview_rects:
            draw_block(surface, color, rect, outline_color=outline)

    return heading_rect, box_rect, preview_rects


def draw_next_shapes(next_pieces, surface):
    font = get_font(24)
    right_panel_x = config.top_left_x + config.play_width
    right_panel_center_x = right_panel_x + (config.screen_width - right_panel_x) / 2

    heading_rect = draw_centered_text(
        surface,
        "Next Shapes",
        font,
        (255, 255, 255),
        right_panel_center_x,
        config.top_left_y + 180,
    )

    slots_top = heading_rect.bottom + 10
    all_preview_rects = []
    for idx, shape in enumerate(next_pieces):
        slot_top = slots_top + idx * config.PREVIEW_SLOT_HEIGHT
        preview_rects = get_shape_preview_rects(
            shape,
            right_panel_center_x,
            slot_top,
            cell_size=config.PREVIEW_BLOCK_SIZE,
            slot_height=config.PREVIEW_SLOT_HEIGHT,
        )
        for rect in preview_rects:
            draw_block(surface, shape.color, rect)
        all_preview_rects.append(preview_rects)

    return heading_rect, all_preview_rects


def draw_ghost_piece(surface, ghost_positions, color):
    if not ghost_positions:
        return
    fill_surf = pygame.Surface(
        (config.block_size, config.block_size), pygame.SRCALPHA
    )
    fill_surf.fill((color[0], color[1], color[2], 45))
    outline_color = (
        min(255, color[0] + 60),
        min(255, color[1] + 60),
        min(255, color[2] + 60),
    )
    for x, y in ghost_positions:
        if y >= 0:
            rect = pygame.Rect(
                config.top_left_x + x * config.block_size,
                config.top_left_y + y * config.block_size,
                config.block_size,
                config.block_size,
            )
            surface.blit(fill_surf, rect.topleft)
            pygame.draw.rect(surface, outline_color, rect, 2)


def _build_controls_rows(
    settings=None,
    animation_enabled=None,
    ghost_enabled=None,
    muted=None,
):
    if settings is not None:
        anim_on = settings.line_clear_animation if animation_enabled is None else animation_enabled
        ghost_on = settings.ghost_piece if ghost_enabled is None else ghost_enabled
        is_muted = settings.muted if muted is None else muted
        move_keys = (
            f"{settings.format_keybind('move_left')}, "
            f"{settings.format_keybind('move_right')}"
        )
        # Keep Move compact when default arrow+WASD
        if (
            settings.keybinds.get("move_left") == ["left", "a"]
            and settings.keybinds.get("move_right") == ["right", "d"]
        ):
            move_keys = "Left/Right, A/D"
        return [
            (move_keys, "Move"),
            (settings.format_keybind("soft_drop"), "Soft Drop"),
            (settings.format_keybind("rotate_cw"), "Rotate CW"),
            (settings.format_keybind("rotate_ccw"), "Rotate CCW"),
            (settings.format_keybind("hard_drop"), "Hard Drop"),
            (settings.format_keybind("hold"), "Hold"),
            (settings.format_keybind("pause"), "Pause"),
            (settings.format_keybind("restart"), "Restart"),
            (settings.format_keybind("toggle_colors"), "Colors"),
            (settings.format_keybind("toggle_animation"), "Anim: On" if anim_on else "Anim: Off"),
            (settings.format_keybind("toggle_ghost"), "Ghost: On" if ghost_on else "Ghost: Off"),
            (settings.format_keybind("toggle_mute"), "Audio: Off" if is_muted else "Audio: On"),
        ]

    if animation_enabled is None:
        animation_enabled = config.LINE_CLEAR_ANIMATION_ENABLED
    if ghost_enabled is None:
        ghost_enabled = config.GHOST_PIECE_ENABLED

    rows = []
    for key_text, action_text in CONTROLS_GUIDE:
        if key_text == "V":
            action_text = "Anim: On" if animation_enabled else "Anim: Off"
        elif key_text == "G":
            action_text = "Ghost: On" if ghost_enabled else "Ghost: Off"
        rows.append((key_text, action_text))
    return rows


def draw_controls_guide(
    surface,
    top_y,
    animation_enabled=None,
    ghost_enabled=None,
    settings=None,
    muted=None,
):
    left_margin = 24
    right_margin = config.top_left_x - 24
    left_panel_center_x = config.top_left_x / 2

    pygame.draw.line(
        surface, (90, 90, 90), (left_margin, int(top_y)), (right_margin, int(top_y)), 1
    )

    heading_font = get_font(20, bold=True)
    heading_rect = draw_centered_text(
        surface,
        "Controls",
        heading_font,
        (255, 255, 255),
        left_panel_center_x,
        top_y + 8,
    )

    rows = _build_controls_rows(
        settings=settings,
        animation_enabled=animation_enabled,
        ghost_enabled=ghost_enabled,
        muted=muted,
    )

    row_font = get_font(15)
    row_y = heading_rect.bottom + 6
    row_rects = []
    for key_text, action_text in rows:
        key_label = row_font.render(key_text, 1, (135, 206, 250))
        action_label = row_font.render(action_text, 1, (215, 215, 215))

        key_rect = key_label.get_rect(topleft=(left_margin, int(row_y)))
        action_rect = action_label.get_rect(topright=(right_margin, int(row_y)))

        surface.blit(key_label, key_rect)
        surface.blit(action_label, action_rect)
        row_rects.append((key_rect, action_rect))

        row_y += max(key_rect.height, action_rect.height) + 3

    return heading_rect, row_rects


def draw_window(
    surface,
    grid,
    score=0,
    last_score=0,
    animation_enabled=None,
    ghost_positions=None,
    ghost_color=None,
    ghost_enabled=None,
    level=1,
    lines=0,
    settings=None,
    muted=None,
):
    surface.fill((0, 0, 0))

    title_font = get_font(48)
    title_label = title_font.render("Tetris", 1, (255, 255, 255))
    title_rect = title_label.get_rect(
        center=(config.top_left_x + config.play_width // 2, config.top_left_y // 2)
    )
    surface.blit(title_label, title_rect)

    # Left panel: High Score, Score, Level/Lines, and Controls guide
    label_font = get_font(22)
    stat_font = get_font(19)
    left_panel_center_x = config.top_left_x / 2

    high_score_label_rect = draw_centered_text(
        surface,
        "High Score",
        label_font,
        (255, 255, 255),
        left_panel_center_x,
        config.top_left_y + 10,
    )
    high_score_val_rect = draw_centered_text(
        surface,
        str(last_score),
        label_font,
        (255, 255, 255),
        left_panel_center_x,
        high_score_label_rect.bottom + 2,
    )

    score_label_rect = draw_centered_text(
        surface,
        "Score",
        label_font,
        (255, 255, 255),
        left_panel_center_x,
        high_score_val_rect.bottom + 8,
    )
    score_val_rect = draw_centered_text(
        surface,
        str(score),
        label_font,
        (255, 255, 255),
        left_panel_center_x,
        score_label_rect.bottom + 2,
    )

    # Level & Lines side-by-side below Score
    col_left_x = config.top_left_x * 0.28
    col_right_x = config.top_left_x * 0.72
    stat_top_y = score_val_rect.bottom + 10

    level_label_rect = draw_centered_text(
        surface, "Level", stat_font, (200, 200, 200), col_left_x, stat_top_y
    )
    level_val_rect = draw_centered_text(
        surface,
        str(level),
        stat_font,
        (255, 255, 255),
        col_left_x,
        level_label_rect.bottom + 2,
    )

    lines_label_rect = draw_centered_text(
        surface, "Lines", stat_font, (200, 200, 200), col_right_x, stat_top_y
    )
    lines_val_rect = draw_centered_text(
        surface,
        str(lines),
        stat_font,
        (255, 255, 255),
        col_right_x,
        lines_label_rect.bottom + 2,
    )

    stats_bottom = max(level_val_rect.bottom, lines_val_rect.bottom)
    controls_heading_rect, controls_rows = draw_controls_guide(
        surface,
        stats_bottom + 12,
        animation_enabled=animation_enabled,
        ghost_enabled=ghost_enabled,
        settings=settings,
        muted=muted,
    )

    draw_grid(surface, grid)

    if ghost_positions and ghost_color is not None:
        draw_ghost_piece(surface, ghost_positions, ghost_color)

    for i in range(len(grid)):
        for j in range(len(grid[i])):
            if grid[i][j] != (0, 0, 0):
                cell_rect = pygame.Rect(
                    config.top_left_x + j * config.block_size,
                    config.top_left_y + i * config.block_size,
                    config.block_size,
                    config.block_size,
                )
                draw_block(surface, grid[i][j], cell_rect)

    pygame.draw.rect(
        surface,
        (255, 0, 0),
        (config.top_left_x, config.top_left_y, config.play_width, config.play_height),
        5,
    )

    return {
        "title": title_rect,
        "high_score_label": high_score_label_rect,
        "high_score_value": high_score_val_rect,
        "score_label": score_label_rect,
        "score_value": score_val_rect,
        "level_label": level_label_rect,
        "level_value": level_val_rect,
        "lines_label": lines_label_rect,
        "lines_value": lines_val_rect,
        "controls_heading": controls_heading_rect,
        "controls_rows": controls_rows,
    }


def draw_pause_overlay(surface, selected_index=0):
    overlay = pygame.Surface((config.play_width, config.play_height), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 195))
    surface.blit(overlay, (config.top_left_x, config.top_left_y))

    center_x = config.top_left_x + config.play_width / 2
    center_y = config.top_left_y + config.play_height / 2

    title_font = get_font(42, bold=True)
    item_font = get_font(22, bold=True)
    hint_font = get_font(15)

    title_label = title_font.render("PAUSED", 1, (255, 255, 255))
    title_rect = title_label.get_rect(center=(int(center_x), int(center_y - 125)))
    surface.blit(title_label, title_rect)

    options = ("Resume", "Restart", "Settings", "Main Menu", "Quit")
    item_rects = []
    item_y = title_rect.bottom + 24
    for idx, label_text in enumerate(options):
        is_sel = idx == selected_index
        text = f"> {label_text} <" if is_sel else label_text
        color = (135, 206, 250) if is_sel else (210, 210, 210)
        rect = draw_centered_text(surface, text, item_font, color, center_x, item_y)
        item_rects.append(rect)
        item_y = rect.bottom + 12

    hint_rect = draw_centered_text(
        surface,
        "Enter: Select  |  Q: Quit",
        hint_font,
        (150, 150, 150),
        center_x,
        item_y + 12,
    )
    item_rects.append(hint_rect)

    combined_hint_rect = item_rects[0].unionall(item_rects[1:])
    return title_rect, combined_hint_rect


def draw_main_menu(surface):
    surface.fill((0, 0, 0))
    center_x = config.screen_width / 2
    center_y = config.screen_height / 2

    title_font = get_font(54, bold=True)
    hint_font = get_font(22)

    title_label = title_font.render("Press Any Key To Play", 1, (255, 255, 255))
    title_rect = title_label.get_rect(center=(int(center_x), int(center_y - 24)))
    surface.blit(title_label, title_rect)

    hint_rect = draw_centered_text(
        surface,
        "Q or Ctrl+Q to Quit",
        hint_font,
        (195, 195, 195),
        center_x,
        title_rect.bottom + 20,
    )
    return title_rect, hint_rect
