/* Browser frontend driving the real Python tetris.web_engine via Pyodide. */

(function () {
  "use strict";

  const PYODIDE_INDEX_URL = "https://cdn.jsdelivr.net/pyodide/v0.27.4/full/";
  const STORAGE_SETTINGS_KEY = "yonatank_tetris_settings_v1";
  const STORAGE_HIGHSCORE_KEY = "yonatank_tetris_highscore_v1";

  const DESKTOP_W = 900;
  const DESKTOP_H = 700;
  const MOBILE_W = 540;
  const MOBILE_H = 640;
  const PLAY_W = 300;
  const PLAY_H = 600;
  const BLOCK = 30;
  const OUTLINE_COLOR = "#ebf5ff";

  const MOBILE_MEDIA_QUERY = "(hover: none) and (pointer: coarse), (max-width: 720px)";
  let isMobileLayout = window.matchMedia(MOBILE_MEDIA_QUERY).matches;

  const DEFAULT_KEYBINDS = {
    move_left: ["ArrowLeft", "KeyA"],
    move_right: ["ArrowRight", "KeyD"],
    soft_drop: ["ArrowDown", "KeyS"],
    rotate_cw: ["ArrowUp", "KeyW"],
    rotate_ccw: ["KeyZ", null],
    hard_drop: ["Space", null],
    pause: ["KeyP", "Escape"],
    restart: ["KeyR", null],
    toggle_colors: ["KeyC", null],
    toggle_animation: ["KeyV", null],
    toggle_ghost: ["KeyG", null],
    toggle_mute: ["KeyM", null],
  };

  const ACTION_LABELS = {
    move_left: "Move Left",
    move_right: "Move Right",
    soft_drop: "Soft Drop",
    rotate_cw: "Rotate CW",
    rotate_ccw: "Rotate CCW",
    hard_drop: "Hard Drop",
    pause: "Pause",
    restart: "Restart",
    toggle_colors: "Colors",
    toggle_animation: "Clear FX",
    toggle_ghost: "Ghost Piece",
    toggle_mute: "Mute Audio",
  };

  const DEFAULT_SETTINGS = {
    useUniformColor: true,
    lineClearAnimation: true,
    ghostPiece: true,
    muted: false,
    musicVolume: 0.5,
    sfxVolume: 0.7,
    keybinds: cloneKeybinds(DEFAULT_KEYBINDS),
  };

  function cloneKeybinds(src) {
    const out = {};
    for (const [k, v] of Object.entries(src)) {
      out[k] = [v[0] ?? null, v[1] ?? null];
    }
    return out;
  }

  function loadSettings() {
    try {
      const raw = localStorage.getItem(STORAGE_SETTINGS_KEY);
      if (!raw) return { ...DEFAULT_SETTINGS, keybinds: cloneKeybinds(DEFAULT_KEYBINDS) };
      const parsed = JSON.parse(raw);
      const kb = cloneKeybinds(DEFAULT_KEYBINDS);
      if (parsed.keybinds && typeof parsed.keybinds === "object") {
        for (const action of Object.keys(kb)) {
          const pair = parsed.keybinds[action];
          if (Array.isArray(pair)) {
            kb[action] = [pair[0] ?? null, pair[1] ?? null];
          }
        }
      }
      return {
        useUniformColor: parsed.useUniformColor ?? true,
        lineClearAnimation: parsed.lineClearAnimation ?? true,
        ghostPiece: parsed.ghostPiece ?? true,
        muted: parsed.muted ?? false,
        musicVolume: typeof parsed.musicVolume === "number" ? parsed.musicVolume : 0.5,
        sfxVolume: typeof parsed.sfxVolume === "number" ? parsed.sfxVolume : 0.7,
        keybinds: kb,
      };
    } catch (_) {
      return { ...DEFAULT_SETTINGS, keybinds: cloneKeybinds(DEFAULT_KEYBINDS) };
    }
  }

  function saveSettings(s) {
    try {
      localStorage.setItem(STORAGE_SETTINGS_KEY, JSON.stringify(s));
    } catch (_) {}
  }

  function loadHighScore() {
    try {
      const val = parseInt(localStorage.getItem(STORAGE_HIGHSCORE_KEY) || "0", 10);
      return Number.isFinite(val) && val > 0 ? val : 0;
    } catch (_) {
      return 0;
    }
  }

  function saveHighScore(score) {
    try {
      const cur = loadHighScore();
      if (score > cur) {
        localStorage.setItem(STORAGE_HIGHSCORE_KEY, String(score));
      }
    } catch (_) {}
  }

  function formatKeyCode(code) {
    if (!code) return "-";
    const map = {
      ArrowLeft: "Left",
      ArrowRight: "Right",
      ArrowUp: "Up",
      ArrowDown: "Down",
      Space: "Space",
      Escape: "Esc",
      Enter: "Enter",
      ShiftLeft: "LShift",
      ShiftRight: "RShift",
      ControlLeft: "LCtrl",
      ControlRight: "RCtrl",
      Tab: "Tab",
    };
    if (map[code]) return map[code];
    if (code.startsWith("Key")) return code.slice(3);
    if (code.startsWith("Digit")) return code.slice(5);
    return code;
  }

  function formatPair(pair) {
    const parts = (pair || []).filter(Boolean).map(formatKeyCode);
    return parts.length ? parts.join(" / ") : "-";
  }

  function matchesAction(settings, action, code) {
    const pair = settings.keybinds[action] || [];
    return pair.includes(code);
  }

  // DOM elements
  const canvas = document.getElementById("tetris-canvas");
  const ctx = canvas.getContext("2d");
  const loadingOverlay = document.getElementById("loading-overlay");
  const loadingStatus = document.getElementById("loading-status");
  const titleOverlay = document.getElementById("title-overlay");
  const pauseOverlay = document.getElementById("pause-overlay");
  const gameoverOverlay = document.getElementById("gameover-overlay");
  const settingsOverlay = document.getElementById("settings-overlay");
  const keybindsOverlay = document.getElementById("keybinds-overlay");
  const titleHighScoreEl = document.getElementById("title-high-score");
  const gameoverScoreEl = document.getElementById("gameover-score");
  const gameoverHighScoreEl = document.getElementById("gameover-high-score");

  const optUniform = document.getElementById("opt-uniform");
  const optAnimation = document.getElementById("opt-animation");
  const optGhost = document.getElementById("opt-ghost");
  const optMuted = document.getElementById("opt-muted");
  const optMusicVol = document.getElementById("opt-music-vol");
  const optSfxVol = document.getElementById("opt-sfx-vol");
  const valMusicVol = document.getElementById("val-music-vol");
  const valSfxVol = document.getElementById("val-sfx-vol");
  const keybindsTable = document.getElementById("keybinds-table");
  const keybindHint = document.getElementById("keybind-hint");
  const btnTouchMute = document.getElementById("btn-touch-mute");
  const touchMuteLabel = document.getElementById("touch-mute-label");
  const focusBanner = document.getElementById("focus-banner");

  let canvasDirty = true;

  function markCanvasDirty() {
    canvasDirty = true;
  }

  function focusGame() {
    if (document.activeElement && document.activeElement !== canvas && document.activeElement.blur) {
      document.activeElement.blur();
    }
    try {
      window.focus();
      canvas.focus({ preventScroll: true });
    } catch (_) {}
    if (focusBanner) focusBanner.classList.add("hidden");
  }

  function syncCanvasResolution() {
    isMobileLayout = window.matchMedia(MOBILE_MEDIA_QUERY).matches;
    const targetW = isMobileLayout ? MOBILE_W : DESKTOP_W;
    const targetH = isMobileLayout ? MOBILE_H : DESKTOP_H;
    if (canvas.width !== targetW || canvas.height !== targetH) {
      canvas.width = targetW;
      canvas.height = targetH;
      canvasDirty = true;
    }
  }

  function syncTouchMuteUI() {
    if (!btnTouchMute || !touchMuteLabel) return;
    btnTouchMute.classList.toggle("muted", settings.muted);
    touchMuteLabel.textContent = settings.muted ? "MUTED" : "SOUND";
  }

  syncCanvasResolution();
  window.addEventListener("resize", syncCanvasResolution);

  const audio = new window.WebAudioEngine();
  let settings = loadSettings();
  let pyDispatch = null;
  let gameState = null;
  let screenMode = "loading"; // loading | title | playing | paused | gameover | settings | keybinds
  let settingsReturnTo = "title";
  let listeningTarget = null; // { action, slot }
  let lastFrameTime = performance.now();
  let titleSelection = 0;
  let pauseSelection = 0;

  audio.applySettings(settings);
  syncTouchMuteUI();

  function callPy(cmd, payload) {
    if (!pyDispatch) return null;
    const raw = pyDispatch(cmd, payload ? JSON.stringify(payload) : "");
    return JSON.parse(raw);
  }

  function applyState(nextState) {
    if (!nextState || nextState.unchanged) return;
    gameState = nextState;
    canvasDirty = true;
    if (gameState.high_score > loadHighScore()) {
      saveHighScore(gameState.high_score);
    }
    if (Array.isArray(gameState.events)) {
      for (const ev of gameState.events) {
        audio.playSfx(ev);
      }
    }
    if (gameState.game_over && screenMode === "playing") {
      saveHighScore(gameState.score);
      audio.stopMusic();
      gameoverScoreEl.textContent = String(gameState.score);
      gameoverHighScoreEl.textContent = String(Math.max(loadHighScore(), gameState.high_score));
      setScreen("gameover");
    }
  }

  function setScreen(mode) {
    screenMode = mode;
    canvasDirty = true;
    loadingOverlay.classList.toggle("hidden", mode !== "loading");
    titleOverlay.classList.toggle("hidden", mode !== "title");
    pauseOverlay.classList.toggle("hidden", mode !== "paused");
    gameoverOverlay.classList.toggle("hidden", mode !== "gameover");
    settingsOverlay.classList.toggle("hidden", mode !== "settings");
    keybindsOverlay.classList.toggle("hidden", mode !== "keybinds");
    if (focusBanner && mode !== "playing") {
      focusBanner.classList.add("hidden");
    }

    if (mode === "title") {
      titleHighScoreEl.textContent = String(loadHighScore());
      audio.setDucked(false);
      updateMenuHighlight("title-menu-buttons", titleSelection);
      focusGame();
    } else if (mode === "paused") {
      audio.setDucked(true);
      updateMenuHighlight("pause-menu-buttons", pauseSelection);
      focusGame();
    } else if (mode === "playing") {
      audio.setDucked(false);
      audio.startMusic();
      focusGame();
    } else if (mode === "settings") {
      audio.setDucked(false);
      syncSettingsUI();
    } else if (mode === "keybinds") {
      listeningTarget = null;
      renderKeybindsTable();
    }
  }

  function updateMenuHighlight(containerId, index) {
    const btns = document.querySelectorAll(`#${containerId} .menu-btn`);
    btns.forEach((b, i) => b.classList.toggle("active", i === index));
  }

  function startNewGame() {
    audio.unlock();
    const state = callPy("init", {
      high_score: loadHighScore(),
      use_uniform_piece_color: settings.useUniformColor,
      line_clear_animation: settings.lineClearAnimation,
      ghost_piece: settings.ghostPiece,
    });
    applyState(state);
    setScreen("playing");
  }

  function resumeGame() {
    audio.unlock();
    if (gameState) {
      applyState(callPy("set_paused", { paused: false }));
    }
    setScreen("playing");
  }

  function pauseGame() {
    if (screenMode !== "playing" || !gameState || gameState.game_over) return;
    applyState(callPy("set_paused", { paused: true }));
    pauseSelection = 0;
    setScreen("paused");
  }

  function syncSettingsUI() {
    optUniform.checked = settings.useUniformColor;
    optAnimation.checked = settings.lineClearAnimation;
    optGhost.checked = settings.ghostPiece;
    optMuted.checked = settings.muted;
    optMusicVol.value = String(Math.round(settings.musicVolume * 100));
    optSfxVol.value = String(Math.round(settings.sfxVolume * 100));
    valMusicVol.textContent = `${optMusicVol.value}%`;
    valSfxVol.textContent = `${optSfxVol.value}%`;
  }

  function pushSettingsToEngine() {
    saveSettings(settings);
    audio.applySettings(settings);
    syncTouchMuteUI();
    markCanvasDirty();
    if (pyDispatch && gameState) {
      applyState(
        callPy("set_options", {
          use_uniform_piece_color: settings.useUniformColor,
          line_clear_animation: settings.lineClearAnimation,
          ghost_piece: settings.ghostPiece,
        })
      );
    }
  }

  function renderKeybindsTable() {
    keybindsTable.innerHTML = "";
    for (const heading of ["Action", "Primary", "Alternative"]) {
      const h = document.createElement("div");
      h.className = "kb-header";
      h.textContent = heading;
      keybindsTable.appendChild(h);
    }

    for (const [action, label] of Object.entries(ACTION_LABELS)) {
      const actEl = document.createElement("div");
      actEl.className = "kb-action";
      actEl.textContent = label;
      keybindsTable.appendChild(actEl);

      const pair = settings.keybinds[action] || [null, null];
      for (let slot = 0; slot < 2; slot++) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "kb-btn";
        const isListening =
          listeningTarget &&
          listeningTarget.action === action &&
          listeningTarget.slot === slot;
        if (isListening) {
          btn.classList.add("listening");
          btn.textContent = "Press key...";
        } else {
          btn.textContent = formatKeyCode(pair[slot]);
        }
        btn.addEventListener("click", () => {
          listeningTarget = { action, slot };
          keybindHint.textContent =
            slot === 1
              ? `Press a new key for ${label} (Alternative) — Esc cancels, Backspace clears.`
              : `Press a new key for ${label} (Primary) — Esc cancels.`;
          renderKeybindsTable();
        });
        keybindsTable.appendChild(btn);
      }
    }
  }

  // Canvas drawing (exact 900x700 desktop layout)
  function rgbStr(rgb) {
    return `rgb(${rgb[0]}, ${rgb[1]}, ${rgb[2]})`;
  }

  function drawBlock(x, y, size, color, outlineColor = OUTLINE_COLOR, outlineWidth = 2) {
    ctx.fillStyle = rgbStr(color);
    ctx.fillRect(x, y, size, size);
    if (outlineWidth > 0) {
      ctx.strokeStyle = outlineColor;
      ctx.lineWidth = outlineWidth;
      ctx.strokeRect(
        x + outlineWidth / 2,
        y + outlineWidth / 2,
        size - outlineWidth,
        size - outlineWidth
      );
    }
  }

  function drawPreviewPiece(piece, centerX, topY, cellSize, slotHeight, dimmed = false) {
    if (!piece || !piece.cells || !piece.cells.length) return;
    let minJ = Infinity, maxJ = -Infinity, minI = Infinity, maxI = -Infinity;
    for (const [j, i] of piece.cells) {
      if (j < minJ) minJ = j;
      if (j > maxJ) maxJ = j;
      if (i < minI) minI = i;
      if (i > maxI) maxI = i;
    }
    const w = (maxJ - minJ + 1) * cellSize;
    const h = (maxI - minI + 1) * cellSize;
    const sx = Math.round(centerX - w / 2);
    const sy = Math.round(topY + (slotHeight - h) / 2);
    const color = dimmed
      ? piece.color.map(c => Math.max(40, Math.floor(c / 2)))
      : piece.color;
    const outline = dimmed ? "#828282" : OUTLINE_COLOR;
    for (const [j, i] of piece.cells) {
      drawBlock(
        sx + (j - minJ) * cellSize,
        sy + (i - minI) * cellSize,
        cellSize,
        color,
        outline,
        2
      );
    }
  }

  function drawPlayfield(s, topX, topY) {
    // Playfield grid lines
    ctx.strokeStyle = "#525252";
    ctx.lineWidth = 1;
    for (let i = 0; i < 20; i++) {
      const y = topY + i * BLOCK + 0.5;
      ctx.beginPath();
      ctx.moveTo(topX, y);
      ctx.lineTo(topX + PLAY_W, y);
      ctx.stroke();
    }
    for (let j = 0; j < 10; j++) {
      const x = topX + j * BLOCK + 0.5;
      ctx.beginPath();
      ctx.moveTo(x, topY);
      ctx.lineTo(x, topY + PLAY_H);
      ctx.stroke();
    }

    // Ghost piece
    if (s.ghost && s.ghost.length && s.ghost_color) {
      const [r, g, b] = s.ghost_color;
      ctx.fillStyle = `rgba(${r}, ${g}, ${b}, 0.2)`;
      ctx.strokeStyle = `rgb(${Math.min(255, r + 60)}, ${Math.min(255, g + 60)}, ${Math.min(255, b + 60)})`;
      ctx.lineWidth = 2;
      for (const [gx, gy] of s.ghost) {
        const px = topX + gx * BLOCK;
        const py = topY + gy * BLOCK;
        ctx.fillRect(px, py, BLOCK, BLOCK);
        ctx.strokeRect(px + 1, py + 1, BLOCK - 2, BLOCK - 2);
      }
    }

    // Filled grid cells
    for (let i = 0; i < 20; i++) {
      for (let j = 0; j < 10; j++) {
        const cell = s.grid[i][j];
        if (cell) {
          drawBlock(topX + j * BLOCK, topY + i * BLOCK, BLOCK, cell);
        }
      }
    }

    // Playfield border
    ctx.strokeStyle = "#ff0000";
    ctx.lineWidth = 5;
    ctx.strokeRect(topX + 2.5, topY + 2.5, PLAY_W - 5, PLAY_H - 5);
  }

  function drawMobileCanvas(s) {
    const topX = (MOBILE_W - PLAY_W) / 2; // 120
    const topY = (MOBILE_H - PLAY_H) / 2; // 20

    ctx.fillStyle = "#000000";
    ctx.fillRect(0, 0, MOBILE_W, MOBILE_H);

    // Compact left stats column (0..120)
    const leftCx = topX / 2;
    ctx.textAlign = "center";
    ctx.textBaseline = "top";

    const statBlocks = [
      ["BEST", String(Math.max(loadHighScore(), s.high_score)), topY + 24],
      ["SCORE", String(s.score), topY + 124],
      ["LEVEL", String(s.level), topY + 224],
      ["LINES", String(s.lines), topY + 324],
    ];
    for (const [label, val, y] of statBlocks) {
      ctx.fillStyle = "#94a3b8";
      ctx.font = "700 15px 'Segoe UI', system-ui, sans-serif";
      ctx.fillText(label, leftCx, y);
      ctx.fillStyle = "#ffffff";
      ctx.font = "700 22px 'Segoe UI', system-ui, sans-serif";
      ctx.fillText(val, leftCx, y + 24);
    }

    // Center playfield (300x600 -> 55.6% of total width for large mobile blocks!)
    drawPlayfield(s, topX, topY);

    // Compact right column (420..540): 3 NEXT pieces cleanly spaced
    const rightX = topX + PLAY_W;
    const rightCx = rightX + (MOBILE_W - rightX) / 2;

    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    ctx.font = "700 16px 'Segoe UI', system-ui, sans-serif";
    ctx.fillStyle = "#ffffff";
    ctx.fillText("NEXT", rightCx, topY + 24);

    const slotStart = topY + 62;
    const slotH = 148;
    (s.next_pieces || []).forEach((piece, idx) => {
      drawPreviewPiece(piece, rightCx, slotStart + idx * slotH, 18, slotH, false);
    });
  }

  function drawDesktopCanvas(s) {
    const topX = (DESKTOP_W - PLAY_W) / 2; // 300
    const topY = DESKTOP_H - PLAY_H - 20;  // 80

    ctx.fillStyle = "#000000";
    ctx.fillRect(0, 0, DESKTOP_W, DESKTOP_H);

    // Title
    ctx.fillStyle = "#ffffff";
    ctx.font = "bold 42px 'Segoe UI', system-ui, sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("Tetris", topX + PLAY_W / 2, topY / 2);

    // Left sidebar: High Score, Score, Level/Lines
    const leftCx = topX / 2;
    ctx.textBaseline = "top";
    ctx.textAlign = "center";

    ctx.fillStyle = "#ffffff";
    ctx.font = "600 22px 'Segoe UI', system-ui, sans-serif";
    ctx.fillText("High Score", leftCx, topY + 10);
    ctx.fillText(String(Math.max(loadHighScore(), s.high_score)), leftCx, topY + 38);

    ctx.fillText("Score", leftCx, topY + 78);
    ctx.fillText(String(s.score), leftCx, topY + 106);

    ctx.font = "600 18px 'Segoe UI', system-ui, sans-serif";
    ctx.fillStyle = "#cccccc";
    ctx.fillText("Level", topX * 0.28, topY + 148);
    ctx.fillText("Lines", topX * 0.72, topY + 148);
    ctx.fillStyle = "#ffffff";
    ctx.fillText(String(s.level), topX * 0.28, topY + 172);
    ctx.fillText(String(s.lines), topX * 0.72, topY + 172);

    // Divider + dynamic Controls guide
    const divY = topY + 208;
    ctx.strokeStyle = "#5a5a5a";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(24, divY);
    ctx.lineTo(topX - 24, divY);
    ctx.stroke();

    ctx.fillStyle = "#ffffff";
    ctx.font = "bold 19px 'Segoe UI', system-ui, sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("Controls", leftCx, divY + 10);

    const isDefaultMove =
      settings.keybinds.move_left[0] === "ArrowLeft" &&
      settings.keybinds.move_left[1] === "KeyA" &&
      settings.keybinds.move_right[0] === "ArrowRight" &&
      settings.keybinds.move_right[1] === "KeyD";
    const moveText = isDefaultMove
      ? "Left/Right, A/D"
      : `${formatPair(settings.keybinds.move_left)}, ${formatPair(settings.keybinds.move_right)}`;

    const guideRows = [
      [moveText, "Move"],
      [formatPair(settings.keybinds.soft_drop), "Soft Drop"],
      [formatPair(settings.keybinds.rotate_cw), "Rotate CW"],
      [formatPair(settings.keybinds.rotate_ccw), "Rotate CCW"],
      [formatPair(settings.keybinds.hard_drop), "Hard Drop"],
      [formatPair(settings.keybinds.pause), "Pause"],
      [formatPair(settings.keybinds.restart), "Restart"],
      [formatPair(settings.keybinds.toggle_colors), "Colors"],
      [formatPair(settings.keybinds.toggle_animation), s.line_clear_animation ? "Anim: On" : "Anim: Off"],
      [formatPair(settings.keybinds.toggle_ghost), s.ghost_piece ? "Ghost: On" : "Ghost: Off"],
      [formatPair(settings.keybinds.toggle_mute), settings.muted ? "Audio: Off" : "Audio: On"],
    ];

    ctx.font = "14px 'Segoe UI', system-ui, sans-serif";
    let rowY = divY + 40;
    for (const [keys, action] of guideRows) {
      ctx.textAlign = "left";
      ctx.fillStyle = "#87cefa";
      ctx.fillText(keys, 24, rowY);
      ctx.textAlign = "right";
      ctx.fillStyle = "#d7d7d7";
      ctx.fillText(action, topX - 24, rowY);
      rowY += 27;
    }

    drawPlayfield(s, topX, topY);

    // Right sidebar: Next Shapes
    const rightX = topX + PLAY_W;
    const rightCx = rightX + (DESKTOP_W - rightX) / 2;

    ctx.textAlign = "center";
    ctx.font = "600 24px 'Segoe UI', system-ui, sans-serif";
    ctx.fillStyle = "#ffffff";
    ctx.fillText("Next Shapes", rightCx, topY + 40);

    const slotTopStart = topY + 86;
    const slotH = 130;
    (s.next_pieces || []).forEach((piece, idx) => {
      drawPreviewPiece(piece, rightCx, slotTopStart + idx * slotH, 24, slotH, false);
    });
  }

  function drawCanvas() {
    syncCanvasResolution();
    const s = gameState || {
      grid: Array.from({ length: 20 }, () => Array(10).fill(null)),
      ghost: [],
      ghost_color: null,
      next_pieces: [],
      score: 0,
      high_score: loadHighScore(),
      level: 1,
      lines: 0,
      use_uniform_piece_color: settings.useUniformColor,
      line_clear_animation: settings.lineClearAnimation,
      ghost_piece: settings.ghostPiece,
    };

    if (isMobileLayout) {
      drawMobileCanvas(s);
    } else {
      drawDesktopCanvas(s);
    }
  }

  function frameLoop(now) {
    const dt = Math.min(100, Math.max(0, now - lastFrameTime));
    lastFrameTime = now;

    if (screenMode === "playing" && pyDispatch && gameState && !gameState.game_over) {
      applyState(callPy("step", { dt, skip_unchanged: true }));
    }

    syncCanvasResolution();
    if (canvasDirty) {
      drawCanvas();
      canvasDirty = false;
    }
    requestAnimationFrame(frameLoop);
  }

  // Keyboard handling
  window.addEventListener("keydown", event => {
    audio.unlock();

    if (screenMode === "keybinds") {
      if (listeningTarget) {
        event.preventDefault();
        if (event.code === "Escape") {
          listeningTarget = null;
        } else if (event.code === "Backspace" || event.code === "Delete") {
          if (listeningTarget.slot === 1) {
            settings.keybinds[listeningTarget.action][1] = null;
            pushSettingsToEngine();
          }
          listeningTarget = null;
        } else {
          settings.keybinds[listeningTarget.action][listeningTarget.slot] = event.code;
          pushSettingsToEngine();
          listeningTarget = null;
        }
        keybindHint.textContent =
          "Click a binding to rebind (Esc cancels; Backspace clears Alternative).";
        renderKeybindsTable();
        return;
      }
      if (event.code === "Escape") {
        event.preventDefault();
        setScreen("settings");
      }
      return;
    }

    if (screenMode === "settings") {
      if (event.code === "Escape") {
        event.preventDefault();
        pushSettingsToEngine();
        setScreen(settingsReturnTo);
      }
      return;
    }

    if (screenMode === "title") {
      if (event.code === "ArrowUp" || event.code === "KeyW") {
        event.preventDefault();
        titleSelection = (titleSelection + 1) % 2;
        updateMenuHighlight("title-menu-buttons", titleSelection);
      } else if (event.code === "ArrowDown" || event.code === "KeyS") {
        event.preventDefault();
        titleSelection = (titleSelection + 1) % 2;
        updateMenuHighlight("title-menu-buttons", titleSelection);
      } else if (event.code === "Enter" || event.code === "Space") {
        event.preventDefault();
        if (titleSelection === 0) {
          startNewGame();
        } else {
          settingsReturnTo = "title";
          setScreen("settings");
        }
      }
      return;
    }

    if (screenMode === "paused") {
      if (matchesAction(settings, "pause", event.code)) {
        event.preventDefault();
        resumeGame();
      } else if (matchesAction(settings, "restart", event.code)) {
        event.preventDefault();
        startNewGame();
      } else if (event.code === "ArrowUp" || event.code === "KeyW") {
        event.preventDefault();
        pauseSelection = (pauseSelection + 3) % 4;
        updateMenuHighlight("pause-menu-buttons", pauseSelection);
      } else if (event.code === "ArrowDown" || event.code === "KeyS") {
        event.preventDefault();
        pauseSelection = (pauseSelection + 1) % 4;
        updateMenuHighlight("pause-menu-buttons", pauseSelection);
      } else if (event.code === "Enter" || event.code === "Space") {
        event.preventDefault();
        if (pauseSelection === 0) resumeGame();
        else if (pauseSelection === 1) startNewGame();
        else if (pauseSelection === 2) {
          settingsReturnTo = "paused";
          setScreen("settings");
        } else {
          setScreen("title");
        }
      }
      return;
    }

    if (screenMode === "gameover") {
      if (event.code === "Enter" || event.code === "Space" || matchesAction(settings, "restart", event.code)) {
        event.preventDefault();
        startNewGame();
      }
      return;
    }

    if (screenMode !== "playing" || !pyDispatch) return;

    // Ignore OS key-repeat so Python's KeyRepeat DAS/ARR handles repeats smoothly
    if (event.repeat) {
      event.preventDefault();
      return;
    }

    // Volume quick shortcuts
    if (event.code === "Minus" || event.code === "BracketLeft") {
      event.preventDefault();
      settings.musicVolume = Math.max(0, Math.round((settings.musicVolume - 0.1) * 10) / 10);
      settings.sfxVolume = Math.max(0, Math.round((settings.sfxVolume - 0.1) * 10) / 10);
      pushSettingsToEngine();
      return;
    }
    if (event.code === "Equal" || event.code === "BracketRight") {
      event.preventDefault();
      settings.musicVolume = Math.min(1, Math.round((settings.musicVolume + 0.1) * 10) / 10);
      settings.sfxVolume = Math.min(1, Math.round((settings.sfxVolume + 0.1) * 10) / 10);
      settings.muted = false;
      pushSettingsToEngine();
      return;
    }

    if (matchesAction(settings, "pause", event.code)) {
      event.preventDefault();
      pauseGame();
      return;
    }
    if (matchesAction(settings, "restart", event.code)) {
      event.preventDefault();
      startNewGame();
      return;
    }
    if (matchesAction(settings, "toggle_mute", event.code)) {
      event.preventDefault();
      settings.muted = !settings.muted;
      pushSettingsToEngine();
      return;
    }
    if (matchesAction(settings, "toggle_colors", event.code)) {
      event.preventDefault();
      settings.useUniformColor = !settings.useUniformColor;
      pushSettingsToEngine();
      return;
    }
    if (matchesAction(settings, "toggle_animation", event.code)) {
      event.preventDefault();
      settings.lineClearAnimation = !settings.lineClearAnimation;
      pushSettingsToEngine();
      return;
    }
    if (matchesAction(settings, "toggle_ghost", event.code)) {
      event.preventDefault();
      settings.ghostPiece = !settings.ghostPiece;
      pushSettingsToEngine();
      return;
    }

    const playActions = [
      "move_left",
      "move_right",
      "soft_drop",
      "rotate_cw",
      "rotate_ccw",
      "hard_drop",
    ];
    for (const action of playActions) {
      if (matchesAction(settings, action, event.code)) {
        event.preventDefault();
        applyState(callPy("press", { action }));
        return;
      }
    }
  });

  window.addEventListener("keyup", event => {
    if (!pyDispatch) return;
    for (const action of ["move_left", "move_right", "soft_drop"]) {
      if (matchesAction(settings, action, event.code)) {
        callPy("release", { action });
      }
    }
  });

  window.addEventListener("blur", () => {
    if (pyDispatch) callPy("release_all");
    if (focusBanner && screenMode === "playing" && !isMobileLayout) {
      focusBanner.classList.remove("hidden");
    }
  });

  window.addEventListener("focus", () => {
    if (focusBanner) focusBanner.classList.add("hidden");
    if (screenMode === "playing") {
      canvas.focus({ preventScroll: true });
    }
  });

  canvas.addEventListener("pointerdown", () => {
    audio.unlock();
    focusGame();
  });

  if (focusBanner) {
    focusBanner.addEventListener("click", () => {
      audio.unlock();
      focusGame();
    });
  }

  // Button event wiring
  document.querySelectorAll("#title-menu-buttons .menu-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      audio.unlock();
      if (btn.dataset.action === "start") startNewGame();
      else {
        settingsReturnTo = "title";
        setScreen("settings");
      }
    });
  });

  document.querySelectorAll("#pause-menu-buttons .menu-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      audio.unlock();
      const act = btn.dataset.action;
      if (act === "resume") resumeGame();
      else if (act === "restart") startNewGame();
      else if (act === "settings") {
        settingsReturnTo = "paused";
        setScreen("settings");
      } else if (act === "title") {
        setScreen("title");
      }
    });
  });

  document.getElementById("btn-play-again").addEventListener("click", startNewGame);
  document.getElementById("btn-gameover-title").addEventListener("click", () => {
    audio.startMusic();
    setScreen("title");
  });

  optUniform.addEventListener("change", () => {
    settings.useUniformColor = optUniform.checked;
    pushSettingsToEngine();
  });
  optAnimation.addEventListener("change", () => {
    settings.lineClearAnimation = optAnimation.checked;
    pushSettingsToEngine();
  });
  optGhost.addEventListener("change", () => {
    settings.ghostPiece = optGhost.checked;
    pushSettingsToEngine();
  });
  optMuted.addEventListener("change", () => {
    settings.muted = optMuted.checked;
    pushSettingsToEngine();
  });
  optMusicVol.addEventListener("input", () => {
    const v = parseInt(optMusicVol.value, 10) / 100;
    valMusicVol.textContent = `${optMusicVol.value}%`;
    settings.musicVolume = v;
    if (v > 0 && settings.muted) {
      settings.muted = false;
      optMuted.checked = false;
    }
    audio.unlock();
    audio.startMusic();
    pushSettingsToEngine();
  });
  optSfxVol.addEventListener("input", () => {
    const v = parseInt(optSfxVol.value, 10) / 100;
    valSfxVol.textContent = `${optSfxVol.value}%`;
    settings.sfxVolume = v;
    if (v > 0 && settings.muted) {
      settings.muted = false;
      optMuted.checked = false;
    }
    audio.unlock();
    pushSettingsToEngine();
    audio.playSfx("rotate");
  });

  document.getElementById("btn-open-keybinds").addEventListener("click", () => {
    setScreen("keybinds");
  });
  document.getElementById("btn-reset-settings").addEventListener("click", () => {
    settings = { ...DEFAULT_SETTINGS, keybinds: cloneKeybinds(DEFAULT_KEYBINDS) };
    syncSettingsUI();
    pushSettingsToEngine();
  });
  document.getElementById("btn-close-settings").addEventListener("click", () => {
    pushSettingsToEngine();
    setScreen(settingsReturnTo);
  });

  document.getElementById("btn-reset-keybinds").addEventListener("click", () => {
    settings.keybinds = cloneKeybinds(DEFAULT_KEYBINDS);
    listeningTarget = null;
    pushSettingsToEngine();
    renderKeybindsTable();
  });
  document.getElementById("btn-close-keybinds").addEventListener("click", () => {
    listeningTarget = null;
    setScreen("settings");
  });

  // Handheld console touch buttons with pointer capture & subtle haptic feedback
  function hapticTap(ms = 10) {
    if (navigator.vibrate) {
      try {
        navigator.vibrate(ms);
      } catch (_) {}
    }
  }

  document.querySelectorAll("[data-touch]").forEach(btn => {
    const action = btn.dataset.touch;
    const isRepeatable = ["move_left", "move_right", "soft_drop"].includes(action);

    btn.addEventListener("pointerdown", e => {
      e.preventDefault();
      audio.unlock();
      btn.classList.add("pressed");
      if (btn.setPointerCapture) {
        try {
          btn.setPointerCapture(e.pointerId);
        } catch (_) {}
      }
      hapticTap(action === "hard_drop" ? 16 : 8);

      if (action === "toggle_mute") {
        settings.muted = !settings.muted;
        pushSettingsToEngine();
        return;
      }
      if (action === "pause") {
        if (screenMode === "playing") pauseGame();
        else if (screenMode === "paused") resumeGame();
        return;
      }
      if (screenMode === "playing" && pyDispatch) {
        applyState(callPy("press", { action }));
      }
    });

    const endTouch = () => {
      btn.classList.remove("pressed");
      if (pyDispatch && isRepeatable) {
        callPy("release", { action });
      }
    };

    btn.addEventListener("pointerup", endTouch);
    btn.addEventListener("pointercancel", () => {
      btn.classList.remove("pressed");
      if (pyDispatch) callPy("release_all");
    });
  });

  // Boot Pyodide & load our real Python tetris package
  async function boot() {
    try {
      loadingStatus.textContent = "Loading Python WebAssembly runtime (Pyodide)...";
      const pyodide = await window.loadPyodide({ indexURL: PYODIDE_INDEX_URL });

      loadingStatus.textContent = "Loading Python Tetris engine...";
      const resp = await fetch("./tetris_pkg.zip");
      if (!resp.ok) {
        throw new Error(`Failed to fetch tetris_pkg.zip (${resp.status})`);
      }
      const buf = await resp.arrayBuffer();
      pyodide.unpackArchive(buf, "zip");

      await pyodide.runPythonAsync(`
import sys
if "." not in sys.path:
    sys.path.insert(0, ".")
from tetris import web_engine as _tetris_web
_tetris_dispatch = _tetris_web.dispatch
`);
      pyDispatch = pyodide.globals.get("_tetris_dispatch");

      // Initialize preview state behind title screen
      applyState(
        callPy("init", {
          high_score: loadHighScore(),
          use_uniform_piece_color: settings.useUniformColor,
          line_clear_animation: settings.lineClearAnimation,
          ghost_piece: settings.ghostPiece,
        })
      );
      setScreen("title");
      lastFrameTime = performance.now();
      requestAnimationFrame(frameLoop);
    } catch (err) {
      loadingStatus.textContent = `Failed to start Tetris: ${err && err.message ? err.message : err}`;
    }
  }

  boot();
})();
