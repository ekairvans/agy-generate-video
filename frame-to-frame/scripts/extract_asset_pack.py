#!/usr/bin/env python3
"""Reusable Studio Asset Extractor for `frame-to-frame/assets/`.

Extracts:
1. Clean alpha-matted 2D character sprites from 5x2 reference sheets in `assets/ref_karakter/`
   using border-seeded flood-fill (protects white eyes/aprons inside outlines!) + name-label removal
   + soft edge anti-aliasing.
2. Clean borderless 16:9 backgrounds from single images or 2x2 mood sheets in `assets/references/02_backgrounds/`.

Outputs reusable assets under `frame-to-frame/assets/extracted/`.
"""

from __future__ import annotations

import argparse
import sys
from collections import deque
from pathlib import Path

from sb_common import STORYBOARD_ROOT, WORKSPACE_ROOT, setup_logger

logger = setup_logger("extract_asset_pack")

# Exact cell locations (sheet_filename, row 0..1, col 0..4) verified by visual inspection
CHARACTER_REGISTRY: dict[str, tuple[str, int, int]] = {
    "rumi": ("Gemini_Generated_Image_zbms0czbms0czbms.jpeg", 1, 2),
    "gala": ("Gemini_Generated_Image_zbms0czbms0czbms.jpeg", 1, 3),
    "mora": ("Gemini_Generated_Image_zbms0czbms0czbms.jpeg", 0, 0),
    "yuna": ("Gemini_Generated_Image_yb8uv1yb8uv1yb8u.jpeg", 1, 1),
    "remi": ("Gemini_Generated_Image_yb8uv1yb8uv1yb8u.jpeg", 0, 2),
    "nora": ("Gemini_Generated_Image_yb8uv1yb8uv1yb8u.jpeg", 1, 3),
    "vano": ("Gemini_Generated_Image_c6autvc6autvc6au.jpeg", 1, 2),
    "nara": ("Gemini_Generated_Image_ld0h5bld0h5bld0h.jpeg", 1, 3),
    "kairo": ("Gemini_Generated_Image_ld0h5bld0h5bld0h.jpeg", 0, 0),
    "daro": ("Gemini_Generated_Image_6pjeu96pjeu96pje.jpeg", 1, 2),
    "kori": ("Gemini_Generated_Image_7i1vfs7i1vfs7i1v.jpeg", 1, 0),
    "sora8": ("Gemini_Generated_Image_qcaxauqcaxauqcax.jpeg", 0, 2),
    "lina": ("Gemini_Generated_Image_qcaxauqcaxauqcax.jpeg", 0, 4),
}


def _relaunch_in_pil_venv() -> int:
    pil_python = WORKSPACE_ROOT / "tools" / "chatterbox_id" / ".venv" / "bin" / "python"
    if pil_python.exists() and Path(sys.executable).resolve() != pil_python.resolve():
        import subprocess
        return subprocess.run([str(pil_python), str(Path(__file__).resolve()), *sys.argv[1:], "--_in-venv"]).returncode
    return -1


def extract_character_sprite(sheet_path: Path, row: int, col: int, out_png: Path) -> Path:
    """Crop cell (row, col) from 5x2 sheet, strip text label below, and flood-fill remove cream BG."""
    import numpy as np
    from PIL import Image, ImageFilter

    img = Image.open(sheet_path).convert("RGB")
    W, H = img.size

    # Sheet layout: top header ~11% height, 2 rows of characters with name labels at bottom of each row
    # Tight horizontal & vertical cell bounds excluding the printed name underneath
    col_w = W / 5.0
    x0 = int(max(0, col * col_w + col_w * 0.03))
    x1 = int(min(W, (col + 1) * col_w - col_w * 0.03))
    if row == 0:
        y0, y1 = int(H * 0.13), int(H * 0.485)
    else:
        y0, y1 = int(H * 0.545), int(H * 0.905)

    cell = img.crop((x0, y0, x1, y1))
    arr = np.asarray(cell, dtype=np.int16)
    ch, cw, _ = arr.shape

    # Sample reference cream paper color from top-left & top-right corners of cell
    corners = np.concatenate([
        arr[0:6, 0:6].reshape(-1, 3),
        arr[0:6, cw - 6 : cw].reshape(-1, 3),
        arr[ch - 6 : ch, 0:6].reshape(-1, 3),
    ], axis=0)
    bg_rgb = np.median(corners, axis=0)

    # Distance to paper color (handles soft paper texture + faint grid lines + ground shadow cleanly)
    diff = np.sqrt(np.sum((arr - bg_rgb[None, None, :]) ** 2, axis=2))
    max_c = np.max(arr, axis=2)
    min_c = np.min(arr, axis=2)
    sat = max_c - min_c
    is_bg_cand = (diff < 36.0) | ((diff < 56.0) & (max_c > 192) & (sat < 38))
    # Strip faint painted paper ground shadow along the very bottom 5% of cell (low saturation gray-cream)
    bottom_band = np.zeros((ch, cw), dtype=bool)
    bottom_band[int(ch * 0.945) :, :] = True
    is_bg_cand = is_bg_cand | (bottom_band & (max_c > 160) & (sat < 28))

    # Border-seeded BFS flood-fill so interior light regions (eyes, apron, paper) stay 100% OPAQUE,
    # PLUS seed enclosed paper-color gaps in lower 45% (e.g. gap between legs when shoes touch bottom)
    visited = np.zeros((ch, cw), dtype=bool)
    q: deque[tuple[int, int]] = deque()
    for x in range(cw):
        if is_bg_cand[0, x]:
            visited[0, x] = True
            q.append((0, x))
        if is_bg_cand[ch - 1, x]:
            visited[ch - 1, x] = True
            q.append((ch - 1, x))
    for y in range(ch):
        if is_bg_cand[y, 0] and not visited[y, 0]:
            visited[y, 0] = True
            q.append((y, 0))
        if is_bg_cand[y, cw - 1] and not visited[y, cw - 1]:
            visited[y, cw - 1] = True
            q.append((y, cw - 1))
    # Also seed exact cream-paper pixels along bottom third vertical center (between legs)
    for y in range(int(ch * 0.62), ch):
        for x in range(int(cw * 0.35), int(cw * 0.65)):
            if not visited[y, x] and diff[y, x] < 22.0 and max_c[y, x] > 218:
                visited[y, x] = True
                q.append((y, x))

    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < ch and 0 <= nx < cw and not visited[ny, nx] and is_bg_cand[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))

    alpha = np.where(visited, 0, 255).astype(np.uint8)
    # Remove any tiny isolated speck noise (e.g. stray grid/text pixels) by keeping main connected foreground
    # + slightly softening outer 1px alpha edge for seamless compositing on dark backgrounds
    alpha_img = Image.fromarray(alpha, "L").filter(ImageFilter.GaussianBlur(radius=0.8))
    alpha_arr = np.asarray(alpha_img, dtype=np.uint8)
    alpha_arr = np.where(alpha_arr < 35, 0, alpha_arr)

    # Trim transparent bounding box with small padding
    ys, xs = np.where(alpha_arr > 120)
    if len(xs) == 0 or len(ys) == 0:
        raise RuntimeError(f"Empty foreground extracted for {out_png.name}")
    pad = 8
    bx0, by0 = max(0, int(xs.min()) - pad), max(0, int(ys.min()) - pad)
    bx1, by1 = min(cw, int(xs.max()) + pad), min(ch, int(ys.max()) + pad)

    rgba = np.dstack([arr.astype(np.uint8), alpha_arr])[by0:by1, bx0:bx1]
    out_png.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgba, "RGBA").save(out_png)
    logger.info("Extracted character sprite %s (%dx%d RGBA)", out_png.name, rgba.shape[1], rgba.shape[0])
    return out_png


def extract_backgrounds(out_dir: Path) -> None:
    """Prepare clean 1920x1080+ studio backgrounds from `assets/references/02_backgrounds/`."""
    from PIL import Image

    bg_src = STORYBOARD_ROOT / "assets" / "references" / "02_backgrounds"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Full-frame 16:9 illustrations (copy/resize cleanly to 2150x1210 with 12% overscan headroom)
    for src_name, dst_name in [
        ("01_cozy_narrator_bedroom_desk.jpg", "bedroom_desk.png"),
        ("02_pastel_city_street_cafe.jpg", "city_street_cafe.png"),
    ]:
        sp = bg_src / src_name
        if sp.exists():
            im = Image.open(sp).convert("RGB").resize((2150, 1210), Image.Resampling.LANCZOS)
            im.save(out_dir / dst_name)
            logger.info("Prepared background -> %s", dst_name)

    # 2x2 Dramatic Mood Backdrops -> crop inner clean quadrants excluding center divider bars
    mood_p = bg_src / "04_dramatic_mood_backdrops.jpg"
    if mood_p.exists():
        im = Image.open(mood_p).convert("RGB")
        W, H = im.size
        margin_x, margin_y = int(W * 0.012), int(H * 0.018)
        quads = {
            "rainy_alley_night.png": (0, 0, W // 2 - margin_x, H // 2 - margin_y),
            "city_rooftop_night.png": (W // 2 + margin_x, H // 2 + margin_y, W, H),
            "night_forest_glow.png": (0, H // 2 + margin_y, W // 2 - margin_x, H),
        }
        for dst_name, box in quads.items():
            q = im.crop(box).resize((2150, 1210), Image.Resampling.LANCZOS)
            q.save(out_dir / dst_name)
            logger.info("Extracted clean quadrant background -> %s", dst_name)


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract clean RGBA character sprites and studio backgrounds")
    parser.add_argument("--chars", nargs="+", default=["rumi", "yuna", "vano"], help="Character IDs to extract")
    parser.add_argument("--_in-venv", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()

    if not args._in_venv:
        rc = _relaunch_in_pil_venv()
        if rc != -1:
            return rc

    ext_root = STORYBOARD_ROOT / "assets" / "extracted"
    ref_dir = STORYBOARD_ROOT / "assets" / "ref_karakter"
    for cid in args.chars:
        if cid not in CHARACTER_REGISTRY:
            logger.warning("Unknown character_id '%s'; skipping.", cid)
            continue
        sheet_name, row, col = CHARACTER_REGISTRY[cid]
        sheet_p = ref_dir / sheet_name
        char_dir = ext_root / "characters" / cid
        extract_character_sprite(sheet_p, row, col, char_dir / "idle_stand.png")

    extract_backgrounds(ext_root / "backgrounds")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
