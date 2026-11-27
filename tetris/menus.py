import pygame

try:
    from . import config, renderer
except ImportError:
    import config
    import renderer

TITLE_MENU_OPTIONS = ("Start Game", "Settings", "Quit")
PAUSE_MENU_OPTIONS = ("Resume", "Restart", "Settings", "Main Menu", "Quit")

SETTINGS_ROWS = (
    "use_uniform_piece_color",
    "line_clear_animation",
    "ghost_piece",
    "muted",
    "music_volume",
    "sfx_volume",
    "keybinds",
    "reset_defaults",
    "back",
)

KEYBIND_ACTIONS = tuple(config.DEFAULT_KEYBINDS.keys())


def _is_ctrl_q(event):
    return (
        event.type == pygame.KEYDOWN
        and event.key == pygame.K_q
        and bool(getattr(event, "mod", 0) & pygame.KMOD_CTRL)
    )


def _format_volume_bar(volume):
    filled = int(round(volume * 10))
    bar = "#" * filled + "-" * (10 - filled)
    return f"[{bar}] {int(round(volume * 100))}%"


def draw_title_screen(surface, selected_index=0):
    surface.fill((0, 0, 0))
    center_x = config.screen_width / 2

    title_font = renderer.get_font(68, bold=True)
    sub_font = renderer.get_font(20)
    item_font = renderer.get_font(30, bold=True)
    footer_font = renderer.get_font(17)

    title_rect = renderer.draw_centered_text(
        surface, "TETRIS", title_font, (70, 175, 225), center_x, 95
    )

    # Decorative mini tetromino row beneath title
    accent_y = title_rect.bottom + 14
    accent_size = 18
    accent_colors = [
        (0, 255, 255),
        (255, 255, 0),
        (128, 0, 128),
        (0, 255, 0),
        (255, 0, 0),
        (0, 0, 255),
        (255, 165, 0),
    ]
    total_w = len(accent_colors) * (accent_size + 6) - 6
    start_x = int(center_x - total_w / 2)
    for idx, col in enumerate(accent_colors):
        rect = pygame.Rect(
            start_x + idx * (accent_size + 6), accent_y, accent_size, accent_size
        )
        renderer.draw_block(surface, col, rect, outline_width=1)

    high_score_rect = renderer.draw_centered_text(
        surface,
        f"High Score: {config.max_score()}",
        sub_font,
        (200, 200, 200),
        center_x,
        accent_y + accent_size + 26,
    )

    menu_y = high_score_rect.bottom + 46
    item_rects = []
    for idx, label_text in enumerate(TITLE_MENU_OPTIONS):
        is_sel = idx == selected_index
        text = f">  {label_text}  <" if is_sel else label_text
        color = (255, 255, 255) if is_sel else (155, 155, 155)
        rect = renderer.draw_centered_text(
            surface, text, item_font, color, center_x, menu_y
        )
        item_rects.append(rect)
        menu_y = rect.bottom + 20

    footer_rect = renderer.draw_centered_text(
        surface,
        "Up/Down: Navigate   Enter/Space: Select   Q / Ctrl+Q: Quit",
        footer_font,
        (140, 140, 140),
        center_x,
        config.screen_height - 52,
    )
    return title_rect, item_rects, footer_rect


def draw_settings_screen(surface, settings, selected_index=0):
    surface.fill((0, 0, 0))
    center_x = config.screen_width / 2

    title_font = renderer.get_font(44, bold=True)
    row_font = renderer.get_font(22)
    footer_font = renderer.get_font(16)

    title_rect = renderer.draw_centered_text(
        surface, "SETTINGS", title_font, (70, 175, 225), center_x, 38
    )

    left_x = 170
    right_x = config.screen_width - 170
    pygame.draw.line(
        surface,
        (80, 80, 80),
        (left_x, title_rect.bottom + 12),
        (right_x, title_rect.bottom + 12),
        1,
    )

    row_display = [
        (
            "Uniform Piece Color",
            "< On >" if settings.use_uniform_piece_color else "< Off >",
        ),
        (
            "Line-Clear Animation",
            "< On >" if settings.line_clear_animation else "< Off >",
        ),
        ("Ghost Piece", "< On >" if settings.ghost_piece else "< Off >"),
        ("Audio", "< Muted >" if settings.muted else "< Active >"),
        ("Music Volume", _format_volume_bar(settings.music_volume)),
        ("SFX Volume", _format_volume_bar(settings.sfx_volume)),
        ("Controls / Keybindings", "Edit  >"),
        ("Reset All Defaults", ""),
        ("Back", ""),
    ]

    row_y = title_rect.bottom + 34
    row_rects = []
    for idx, (name, value) in enumerate(row_display):
        is_sel = idx == selected_index
        bg_rect = pygame.Rect(left_x - 16, int(row_y - 4), (right_x - left_x) + 32, 40)
        if is_sel:
            pygame.draw.rect(surface, (28, 48, 66), bg_rect, 0, border_radius=6)
            pygame.draw.rect(surface, (70, 175, 225), bg_rect, 2, border_radius=6)

        name_color = (255, 255, 255) if is_sel else (190, 190, 190)
        val_color = (135, 206, 250) if is_sel else (160, 185, 205)

        name_surf = row_font.render(name, 1, name_color)
        name_rect = name_surf.get_rect(midleft=(left_x, bg_rect.centery))
        surface.blit(name_surf, name_rect)

        if value:
            val_surf = row_font.render(value, 1, val_color)
            val_rect = val_surf.get_rect(midright=(right_x, bg_rect.centery))
            surface.blit(val_surf, val_rect)

        row_rects.append(bg_rect)
        row_y += 52

    footer_rect = renderer.draw_centered_text(
        surface,
        "Up/Down: Select   Left/Right or Enter: Change   Esc: Back & Save",
        footer_font,
        (140, 140, 140),
        center_x,
        config.screen_height - 42,
    )
    return title_rect, row_rects, footer_rect


def draw_keybinds_screen(
    surface, settings, selected_row=0, selected_col=0, listening=False
):
    surface.fill((0, 0, 0))
    center_x = config.screen_width / 2

    title_font = renderer.get_font(38, bold=True)
    header_font = renderer.get_font(18, bold=True)
    row_font = renderer.get_font(17)
    footer_font = renderer.get_font(15)

    title_rect = renderer.draw_centered_text(
        surface, "CONTROLS & KEYBINDINGS", title_font, (70, 175, 225), center_x, 22
    )

    action_x = 130
    primary_cx = 520
    alt_cx = 710
    header_y = title_rect.bottom + 14

    hdr_action = header_font.render("Action", 1, (200, 200, 200))
    surface.blit(hdr_action, (action_x, header_y))
    renderer.draw_centered_text(
        surface, "Primary", header_font, (200, 200, 200), primary_cx, header_y
    )
    renderer.draw_centered_text(
        surface, "Alternative", header_font, (200, 200, 200), alt_cx, header_y
    )

    line_y = header_y + 28
    pygame.draw.line(surface, (80, 80, 80), (110, line_y), (790, line_y), 1)

    row_y = line_y + 10
    row_height = 34
    row_rects = []
    for idx, action in enumerate(KEYBIND_ACTIONS):
        is_row_sel = idx == selected_row
        bg_rect = pygame.Rect(110, int(row_y), 680, row_height - 4)
        if is_row_sel:
            pygame.draw.rect(surface, (24, 38, 52), bg_rect, 0, border_radius=4)

        label = config.ACTION_LABELS.get(action, action)
        lbl_surf = row_font.render(
            label, 1, (255, 255, 255) if is_row_sel else (190, 190, 190)
        )
        surface.blit(lbl_surf, lbl_surf.get_rect(midleft=(action_x, bg_rect.centery)))

        pair = settings.keybinds.get(action, [None, None])
        for col_idx, col_cx in enumerate((primary_cx, alt_cx)):
            cell_rect = pygame.Rect(col_cx - 75, bg_rect.top + 1, 150, bg_rect.height - 2)
            is_cell_sel = is_row_sel and selected_col == col_idx
            if is_cell_sel:
                border_col = (255, 215, 0) if listening else (70, 175, 225)
                pygame.draw.rect(surface, border_col, cell_rect, 2, border_radius=4)

            if is_cell_sel and listening:
                text = "Press key..."
                color = (255, 220, 90)
            else:
                text = config.format_key_name(pair[col_idx])
                color = (135, 206, 250) if is_cell_sel else (200, 210, 220)

            cell_surf = row_font.render(text, 1, color)
            surface.blit(cell_surf, cell_surf.get_rect(center=cell_rect.center))

        row_rects.append(bg_rect)
        row_y += row_height

    # Bottom action buttons: Reset Defaults and Back
    btn_y = row_y + 10
    reset_idx = len(KEYBIND_ACTIONS)
    back_idx = reset_idx + 1
    for btn_idx, text, cx in (
        (reset_idx, "Reset Defaults", center_x - 130),
        (back_idx, "Back", center_x + 130),
    ):
        is_sel = selected_row == btn_idx
        btn_rect = pygame.Rect(int(cx - 105), int(btn_y), 210, 34)
        if is_sel:
            pygame.draw.rect(surface, (28, 48, 66), btn_rect, 0, border_radius=6)
            pygame.draw.rect(surface, (70, 175, 225), btn_rect, 2, border_radius=6)
        surf = row_font.render(
            text, 1, (255, 255, 255) if is_sel else (175, 175, 175)
        )
        surface.blit(surf, surf.get_rect(center=btn_rect.center))
        row_rects.append(btn_rect)

    hint = (
        "Press a new key (Esc: Cancel, Backspace: Clear Alt)"
        if listening
        else "Arrows: Select   Enter: Rebind   Backspace: Clear Alt   Esc: Back"
    )
    footer_rect = renderer.draw_centered_text(
        surface, hint, footer_font, (140, 140, 140), center_x, config.screen_height - 32
    )
    return title_rect, row_rects, footer_rect


def run_keybinds_menu(win, settings):
    """Interactive keybindings editor. Returns False if user quit app, True otherwise."""
    clock = pygame.time.Clock()
    selected_row = 0
    selected_col = 0
    listening = False
    total_rows = len(KEYBIND_ACTIONS) + 2  # + Reset Defaults, + Back

    while True:
        clock.tick(config.FPS)
        draw_keybinds_screen(
            win,
            settings,
            selected_row=selected_row,
            selected_col=selected_col,
            listening=listening,
        )
        pygame.display.update()

        for event in pygame.event.get():
            if event.type == pygame.QUIT or _is_ctrl_q(event):
                return False

            if event.type != pygame.KEYDOWN:
                continue

            if listening:
                if event.key == pygame.K_ESCAPE:
                    listening = False
                elif event.key in (pygame.K_BACKSPACE, pygame.K_DELETE):
                    if selected_col == 1:
                        action = KEYBIND_ACTIONS[selected_row]
                        settings.keybinds[action][1] = None
                    listening = False
                else:
                    action = KEYBIND_ACTIONS[selected_row]
                    settings.set_keybind(action, selected_col, event.key)
                    listening = False
                continue

            if event.key == pygame.K_ESCAPE:
                return True
            elif event.key in (pygame.K_UP, pygame.K_w):
                selected_row = (selected_row - 1) % total_rows
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                selected_row = (selected_row + 1) % total_rows
            elif event.key in (pygame.K_LEFT, pygame.K_a):
                if selected_row < len(KEYBIND_ACTIONS):
                    selected_col = (selected_col - 1) % 2
                else:
                    selected_row = len(KEYBIND_ACTIONS)
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                if selected_row < len(KEYBIND_ACTIONS):
                    selected_col = (selected_col + 1) % 2
                else:
                    selected_row = len(KEYBIND_ACTIONS) + 1
            elif event.key in (pygame.K_BACKSPACE, pygame.K_DELETE):
                if selected_row < len(KEYBIND_ACTIONS) and selected_col == 1:
                    action = KEYBIND_ACTIONS[selected_row]
                    settings.keybinds[action][1] = None
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                if selected_row < len(KEYBIND_ACTIONS):
                    listening = True
                elif selected_row == len(KEYBIND_ACTIONS):
                    settings.reset_keybinds()
                else:
                    return True


def run_settings_menu(win, settings, audio_manager=None, save_path=config.SETTINGS_FILE):
    """Interactive settings screen. Returns False if user quit app, True otherwise."""
    clock = pygame.time.Clock()
    selected = 0

    def _sync_audio(play_test_sfx=False):
        if audio_manager is not None:
            audio_manager.apply_settings(settings)
            if play_test_sfx:
                audio_manager.play_sfx("rotate")

    while True:
        clock.tick(config.FPS)
        if audio_manager is not None:
            audio_manager.ensure_music_playing()
        draw_settings_screen(win, settings, selected_index=selected)
        pygame.display.update()

        for event in pygame.event.get():
            if event.type == pygame.QUIT or _is_ctrl_q(event):
                settings.save(save_path)
                return False

            if event.type != pygame.KEYDOWN:
                continue

            if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                settings.save(save_path)
                return True
            elif event.key in (pygame.K_UP, pygame.K_w):
                selected = (selected - 1) % len(SETTINGS_ROWS)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                selected = (selected + 1) % len(SETTINGS_ROWS)
            elif event.key in (
                pygame.K_LEFT,
                pygame.K_RIGHT,
                pygame.K_a,
                pygame.K_d,
                pygame.K_RETURN,
                pygame.K_SPACE,
            ):
                row = SETTINGS_ROWS[selected]
                is_left = event.key in (pygame.K_LEFT, pygame.K_a)
                is_right = event.key in (pygame.K_RIGHT, pygame.K_d)
                is_confirm = event.key in (pygame.K_RETURN, pygame.K_SPACE)

                if row == "use_uniform_piece_color":
                    settings.use_uniform_piece_color = (
                        not settings.use_uniform_piece_color
                    )
                elif row == "line_clear_animation":
                    settings.line_clear_animation = not settings.line_clear_animation
                elif row == "ghost_piece":
                    settings.ghost_piece = not settings.ghost_piece
                elif row == "muted":
                    settings.muted = not settings.muted
                    _sync_audio()
                elif row == "music_volume":
                    delta = -0.1 if is_left else 0.1
                    settings.set_music_volume(settings.music_volume + delta)
                    if delta > 0 and settings.muted:
                        settings.muted = False
                    _sync_audio()
                elif row == "sfx_volume":
                    delta = -0.1 if is_left else 0.1
                    settings.set_sfx_volume(settings.sfx_volume + delta)
                    if delta > 0 and settings.muted:
                        settings.muted = False
                    _sync_audio(play_test_sfx=True)
                elif row == "keybinds" and (is_confirm or is_right):
                    if not run_keybinds_menu(win, settings):
                        settings.save(save_path)
                        return False
                elif row == "reset_defaults" and is_confirm:
                    settings.reset_defaults()
                    _sync_audio()
                elif row == "back" and is_confirm:
                    settings.save(save_path)
                    return True
