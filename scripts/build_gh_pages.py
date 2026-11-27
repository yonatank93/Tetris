#!/usr/bin/env python3
"""Build a self-contained static GitHub Pages bundle for Tetris (Pyodide mode)."""

import argparse
import shutil
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = REPO_ROOT / "web"

STATIC_FILES = ("index.html", "style.css", "app.js", "audio.js")

PACKAGE_FILES = (
    "tetris/__init__.py",
    "tetris/screen.json",
    "tetris/shapes.py",
    "tetris/config.py",
    "tetris/engine.py",
    "tetris/web_engine.py",
)


def build_site(out_dir: Path) -> Path:
    """Generate the static GitHub Pages bundle inside out_dir."""
    out_dir = Path(out_dir)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    for fname in STATIC_FILES:
        src = WEB_DIR / fname
        if not src.is_file():
            raise FileNotFoundError(f"Expected web asset not found: {src}")
        shutil.copy2(src, out_dir / fname)

    (out_dir / ".nojekyll").write_text("", encoding="utf-8")

    zip_path = out_dir / "tetris_pkg.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel_path in PACKAGE_FILES:
            src = REPO_ROOT / rel_path
            if not src.is_file():
                raise FileNotFoundError(f"Expected package file not found: {src}")
            zf.write(src, arcname=rel_path)

    return out_dir


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Build static GitHub Pages bundle for Tetris web app."
    )
    parser.add_argument(
        "--out-dir",
        default=str(REPO_ROOT / "site"),
        help="Output directory for the static site (default: ./site)",
    )
    args = parser.parse_args(argv)
    out = build_site(Path(args.out_dir))
    print(f"Built static Tetris site in {out}")


if __name__ == "__main__":
    main()
