#!/usr/bin/env python3
"""Storytime Animation Renderer (1280x720, 30fps) built from the Game Dinosaurus Blueprint.

Implements:
- Thick-outline cel-shaded mascot with signature hat & 6 exaggerated expressions
- Fast pose-to-pose hand toggles synced to speech peaks
- Grayscale desaturation + rain comedic contrast -> hard cut to bright vibrant color
- Slide-in character blocking, visual shorthand speech bubbles, top-down tactical map,
  screen shake, speedlines, and bold outlined keyword callouts (no bulky subtitle box).
"""

from __future__ import annotations

import json
import math
import random
import struct
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H = 1280, 720
FPS = 30
PROJ = Path(__file__).resolve().parent
OUTLINE = (24, 22, 48, 255)


def read_frame_rms(wav_path: Path, total_frames: int) -> list[float]:
    if not wav_path.exists():
        return [0.0] * total_frames
    with wave.open(str(wav_path), "rb") as wf:
        n_ch, sw, sr, n_samp = wf.getnchannels(), wf.getsampwidth(), wf.getframerate(), wf.getnframes()
        raw = wf.readframes(n_samp)
    if sw != 2 or n_samp == 0:
        return [0.0] * total_frames
    samples = struct.unpack(f"<{n_samp * n_ch}h", raw)
    mono = samples[::n_ch] if n_ch > 1 else samples
    step = max(1, int(sr / FPS))
    vals = [
        math.sqrt(sum(x * x for x in mono[f * step : (f + 1) * step]) / max(1, len(mono[f * step : (f + 1) * step])))
        for f in range(total_frames)
    ]
    peak = max(vals, default=0.0)
    return [min(1.0, v / (peak * 0.68)) for v in vals] if peak > 150.0 else [0.0] * total_frames


def draw_outlined_text(draw: ImageDraw.ImageDraw, pos: tuple[int, int], text: str, size: int, fill=(255, 255, 255, 255), stroke=(24, 22, 48, 255), stroke_w: int = 6) -> None:
    font = ImageFont.load_default(size=size)
    bbox = font.getbbox(text)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x = pos[0] - tw // 2 - bbox[0]
    y = pos[1] - th // 2 - bbox[1]
    for dx in range(-stroke_w, stroke_w + 1, 2):
        for dy in range(-stroke_w, stroke_w + 1, 2):
            if dx * dx + dy * dy <= stroke_w * stroke_w:
                draw.text((x + dx, y + dy), text, font=font, fill=stroke)
    draw.text((x, y), text, font=font, fill=fill)


def draw_speech_bubble(img: Image.Image, x: int, y: int, text: str, tail_dx: int = -20, tail_dy: int = 42) -> None:
    d = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=32)
    bbox = font.getbbox(text)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    bw, bh = max(110, tw + 44), th + 28
    x0, y0 = x - bw // 2, y - bh // 2
    d.polygon([(x - 10, y0 + bh - 4), (x + 14, y0 + bh - 4), (x + tail_dx, y0 + bh + tail_dy)], fill=(255, 255, 255, 255), outline=OUTLINE)
    d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=22, fill=(255, 255, 255, 255), outline=OUTLINE, width=4)
    d.text((x - tw // 2 - bbox[0], y - th // 2 - bbox[1]), text, font=font, fill=OUTLINE)


def draw_heart(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, alpha: int = 235) -> None:
    fill = (255, 118, 152, alpha)
    draw.ellipse([cx - r, cy - r, cx, cy], fill=fill, outline=OUTLINE, width=2)
    draw.ellipse([cx, cy - r, cx + r, cy], fill=fill, outline=OUTLINE, width=2)
    draw.polygon([(cx - r, cy - r * 0.3), (cx + r, cy - r * 0.3), (cx, cy + r * 1.1)], fill=fill)


def draw_storytime_forest(lit: float = 0.2, cam_x: float = 0.0) -> Image.Image:
    """Pastel-vibrant cel-shaded 2D forest with thick dark outlines (inspired by Game Dinosaurus)."""
    y_t = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None, None]
    sky_top = np.array([115 + 75 * lit, 165 + 45 * lit, 205 + 15 * lit], dtype=np.float32)
    sky_bot = np.array([175 + 65 * lit, 215 + 25 * lit, 210 - 20 * lit], dtype=np.float32)
    bg = np.broadcast_to(sky_top * (1.0 - y_t) + sky_bot * y_t, (H, W, 3)).astype(np.uint8)
    img = Image.fromarray(bg, "RGB").convert("RGBA")
    d = ImageDraw.Draw(img)

    # Distant soft pastel trees (low contrast)
    for tx in range(-80, W + 160, 160):
        px = tx - cam_x * 0.25
        d.rectangle([px - 22, 180, px + 22, 520], fill=(176, 132, 146, 180))
        d.ellipse([px - 85, 80, px + 85, 260], fill=(138, 174, 178, 190))

    # Grassy forest floor + warm dirt path
    d.rectangle([0, 480, W, H], fill=(124 + int(32 * lit), 196 + int(18 * lit), 162 - int(15 * lit), 255))
    d.polygon([(0, 560), (W, 535), (W, 635), (0, 675)], fill=(198, 148, 142, 235), outline=OUTLINE)

    # Midground cel-shaded red-brown trees with thick dark outlines & scalloped canopies
    for i, tx in enumerate([130, 410, 770, 1080]):
        px = tx - cam_x * 0.65
        # Trunk + cel shadow
        d.polygon([(px - 52, 540), (px - 34, 150), (px + 38, 150), (px + 58, 540)], fill=(192, 86, 104, 255), outline=OUTLINE)
        d.polygon([(px - 52, 540), (px - 34, 150), (px - 8, 150), (px - 14, 540)], fill=(154, 62, 82, 255))
        # Bark swirl line
        d.arc([px - 16, 340, px + 18, 415], 20, 290, fill=OUTLINE, width=3)
        # Layered scalloped leafy canopy
        for ox, oy, rx, ry in [(-68, 130, 88, 72), (65, 135, 92, 74), (0, 85, 110, 82)]:
            d.ellipse([px + ox - rx, oy - ry, px + ox + rx, oy + ry], fill=(74 + int(22 * lit), 116 + int(34 * lit), 124, 255), outline=OUTLINE, width=4)
        # Hanging lantern on tree
        if lit > 0.45:
            lx, ly = px + 62, 230
            lg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(lg).ellipse([lx - 65, ly - 65, lx + 65, ly + 65], fill=(255, 224, 115, int(135 * lit)))
            img.alpha_composite(lg.filter(ImageFilter.GaussianBlur(radius=18)))
            d = ImageDraw.Draw(img)
            d.rounded_rectangle([lx - 15, ly - 18, lx + 15, ly + 18], radius=6, fill=(255, 236, 145, 255), outline=OUTLINE, width=3)

    # Foreground cel-shaded bushes
    for bx, by, br in [(110, 640, 75), (200, 665, 58), (1080, 635, 82), (1185, 660, 64)]:
        d.ellipse([bx - br, by - br * 0.65, bx + br, by + br * 0.65], fill=(82, 146, 128, 255), outline=OUTLINE, width=4)

    return img


def draw_mascot(
    img: Image.Image,
    cx: float,
    cy: float,
    scale: float,
    expr: str,
    pose: str,
    speech: float,
    t: float,
    lantern_lit: float = 0.0,
) -> tuple[float, float]:
    """Draw thick-outline cel-shaded Storytime mascot with signature purple wizard/explorer hat."""
    d = ImageDraw.Draw(img)
    s = scale
    bob = -6 * speech * s
    bx, by = cx, cy + bob

    # Rounded capsule body (white with cool cyan cel-shading on left & bottom)
    bw, bh = 145 * s, 210 * s
    d.rounded_rectangle([bx - bw, by - bh * 0.6, bx + bw, by + bh], radius=int(120 * s), fill=(246, 252, 255, 255), outline=OUTLINE, width=max(3, int(6 * s)))
    # Cel-shadow band on left side
    d.rounded_rectangle([bx - bw + 4, by - bh * 0.55, bx - bw * 0.35, by + bh - 4], radius=int(65 * s), fill=(165, 232, 248, 170))
    d.rounded_rectangle([bx - bw, by - bh * 0.6, bx + bw, by + bh], radius=int(120 * s), outline=OUTLINE, width=max(3, int(6 * s)))

    # Signature Purple Explorer/Wizard Hat with Gold Band
    brim = [
        (bx - 195 * s, by - 95 * s),
        (bx - 120 * s, by - 135 * s),
        (bx + 125 * s, by - 135 * s),
        (bx + 205 * s, by - 88 * s),
        (bx + 90 * s, by - 68 * s),
        (bx - 95 * s, by - 68 * s),
    ]
    cone = [
        (bx - 118 * s, by - 115 * s),
        (bx - 55 * s, by - 265 * s),
        (bx + 70 * s, by - 255 * s),
        (bx + 125 * s, by - 295 * s),
        (bx + 92 * s, by - 210 * s),
        (bx + 120 * s, by - 112 * s),
    ]
    d.polygon(cone, fill=(138, 88, 218, 255), outline=OUTLINE)
    d.line(cone + [cone[0]], fill=OUTLINE, width=max(3, int(6 * s)))
    # Gold band
    d.polygon([(bx - 116 * s, by - 122 * s), (bx + 118 * s, by - 122 * s), (bx + 112 * s, by - 146 * s), (bx - 110 * s, by - 146 * s)], fill=(255, 198, 42, 255), outline=OUTLINE)
    d.polygon(brim, fill=(116, 68, 196, 255), outline=OUTLINE)
    d.line(brim + [brim[0]], fill=OUTLINE, width=max(3, int(6 * s)))

    # Expressions!
    ey = by - 12 * s
    if expr == "scribble":
        for ex in (bx - 56 * s, bx + 56 * s):
            d.ellipse([ex - 42 * s, ey - 24 * s, ex + 42 * s, ey + 24 * s], fill=(255, 255, 255, 255), outline=OUTLINE, width=4)
            for k in range(3):
                off = (k - 1) * 4 * s
                d.ellipse([ex - 16 * s + off, ey - 12 * s - off, ex + 16 * s + off, ey + 12 * s - off], outline=OUTLINE, width=3)
        # Sweat drop
        d.ellipse([bx + 108 * s, ey - 45 * s, bx + 126 * s, ey - 15 * s], fill=(125, 220, 255, 255), outline=OUTLINE, width=3)
    elif expr == "deadpan":
        for ex in (bx - 56 * s, bx + 56 * s):
            d.ellipse([ex - 36 * s, ey - 14 * s, ex + 36 * s, ey + 16 * s], fill=(255, 255, 255, 255), outline=OUTLINE, width=4)
            d.ellipse([ex - 7 * s, ey - 3 * s, ex + 7 * s, ey + 7 * s], fill=OUTLINE)
            d.line([(ex - 40 * s, ey - 14 * s), (ex + 40 * s, ey - 14 * s)], fill=OUTLINE, width=5)
    elif expr == "shocked":
        for ex in (bx - 56 * s, bx + 56 * s):
            d.ellipse([ex - 44 * s, ey - 32 * s, ex + 44 * s, ey + 32 * s], fill=(255, 255, 255, 255), outline=OUTLINE, width=5)
            d.ellipse([ex - 7 * s, ey - 7 * s, ex + 7 * s, ey + 7 * s], fill=OUTLINE)
    elif expr == "happy":
        for ex in (bx - 52 * s, bx + 52 * s):
            d.arc([ex - 26 * s, ey - 16 * s, ex + 26 * s, ey + 18 * s], 195, 345, fill=OUTLINE, width=max(3, int(6 * s)))
            d.ellipse([ex - 32 * s, ey + 14 * s, ex + 16 * s, ey + 34 * s], fill=(255, 152, 168, 160))
    elif expr == "smug":
        d.line([(bx - 76 * s, ey - 14 * s), (bx - 30 * s, ey), (bx - 76 * s, ey + 14 * s)], fill=OUTLINE, width=max(3, int(6 * s)))
        d.line([(bx + 76 * s, ey - 14 * s), (bx + 30 * s, ey), (bx + 76 * s, ey + 14 * s)], fill=OUTLINE, width=max(3, int(6 * s)))
    else:  # speaking / normal
        for ex in (bx - 52 * s, bx + 52 * s):
            d.ellipse([ex - 34 * s, ey - 18 * s, ex + 34 * s, ey + 18 * s], fill=(255, 255, 255, 255), outline=OUTLINE, width=4)
            d.ellipse([ex - 9 * s, ey - 6 * s, ex + 9 * s, ey + 8 * s], fill=OUTLINE)

    # Mouth (dynamic with speech RMS)
    my = by + 44 * s
    if expr == "happy" and speech < 0.2:
        d.arc([bx - 22 * s, my - 10 * s, bx, my + 12 * s], 0, 180, fill=OUTLINE, width=4)
        d.arc([bx, my - 10 * s, bx + 22 * s, my + 12 * s], 0, 180, fill=OUTLINE, width=4)
    elif expr == "deadpan" and speech < 0.2:
        d.line([(bx - 24 * s, my), (bx + 24 * s, my)], fill=OUTLINE, width=5)
    elif speech > 0.25 or expr in ("shocked", "smug"):
        mh = (28 if expr == "shocked" else 20) * s * (0.7 + 0.5 * speech)
        mw = (34 if expr == "shocked" else 28) * s
        d.ellipse([bx - mw, my - mh * 0.4, bx + mw, my + mh], fill=(165, 58, 92, 255), outline=OUTLINE, width=4)
        d.chord([bx - mw * 0.8, my + mh * 0.15, bx + mw * 0.8, my + mh], 0, 180, fill=(242, 130, 152, 255))
    else:
        d.arc([bx - 16 * s, my - 8 * s, bx + 16 * s, my + 10 * s], 15, 165, fill=OUTLINE, width=4)

    # Pose-to-Pose Hand + Lantern
    lx, ly = bx + 155 * s, by + 65 * s
    if pose == "point_right":
        arm = [(bx + 85 * s, by + 62 * s), (bx + 235 * s, by - 12 * s)]
        d.line(arm, fill=(246, 252, 255, 255), width=max(10, int(44 * s)))
        d.ellipse([arm[1][0] - 24 * s, arm[1][1] - 24 * s, arm[1][0] + 24 * s, arm[1][1] + 24 * s], fill=(246, 252, 255, 255), outline=OUTLINE, width=4)
    elif pose == "raise_lantern":
        lx, ly = bx + 175 * s, by - 55 * s
        d.ellipse([lx - 26 * s, ly - 26 * s, lx + 26 * s, ly + 26 * s], fill=(246, 252, 255, 255), outline=OUTLINE, width=4)
        if lantern_lit > 0.1:
            g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(g).ellipse([lx - 180 * s, ly - 180 * s, lx + 180 * s, ly + 180 * s], fill=(255, 224, 115, int(145 * lantern_lit)))
            img.alpha_composite(g.filter(ImageFilter.GaussianBlur(radius=28)))
            d = ImageDraw.Draw(img)
        l_col = (255, 238, 138, 255) if lantern_lit > 0.2 else (110, 122, 142, 255)
        d.rounded_rectangle([lx - 26 * s, ly + 16 * s, lx + 26 * s, ly + 78 * s], radius=10, fill=l_col, outline=OUTLINE, width=4)
    else:
        d.ellipse([bx - 155 * s, by + 58 * s, bx - 95 * s, by + 108 * s], fill=(246, 252, 255, 255), outline=OUTLINE, width=4)
        d.ellipse([bx + 95 * s, by + 58 * s, bx + 155 * s, by + 108 * s], fill=(246, 252, 255, 255), outline=OUTLINE, width=4)
    return (lx, ly)


def draw_lumi(img: Image.Image, x: float, y: float, t: float, s: float = 1.0) -> None:
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(g).ellipse([x - 80 * s, y - 80 * s, x + 80 * s, y + 80 * s], fill=(255, 232, 125, 135))
    img.alpha_composite(g.filter(ImageFilter.GaussianBlur(radius=18)))
    d = ImageDraw.Draw(img)
    wy = 16 * s * abs(math.sin(t * 36.0))
    d.ellipse([x - 32 * s, y - 18 * s - wy, x - 2 * s, y + 8 * s], fill=(165, 242, 255, 225), outline=OUTLINE, width=3)
    d.ellipse([x + 2 * s, y - 18 * s - wy, x + 32 * s, y + 8 * s], fill=(165, 242, 255, 225), outline=OUTLINE, width=3)
    d.ellipse([x - 16 * s, y - 16 * s, x + 16 * s, y + 16 * s], fill=(255, 242, 145, 255), outline=OUTLINE, width=3)


def draw_tactical_map(t: float, prog: float) -> Image.Image:
    """Top-down tactical forest map inspired by sheet_f_tactics (Game Dinosaurus)."""
    img = Image.new("RGBA", (W, H), (146, 212, 178, 255))
    d = ImageDraw.Draw(img)
    # Winding river & forest path
    d.polygon([(0, 0), (260, 0), (210, H), (0, H)], fill=(122, 206, 228, 255), outline=OUTLINE)
    d.polygon([(260, 0), (380, 0), (340, H), (210, H)], fill=(246, 222, 168, 255), outline=OUTLINE)
    # Tree lantern nodes lighting up sequentially
    nodes = [(520, 170), (760, 140), (980, 230), (620, 410), (880, 440), (1080, 540)]
    origin = (410, 360)
    # Draw Raka base icon
    d.ellipse([origin[0] - 42, origin[1] - 42, origin[0] + 42, origin[1] + 42], fill=(138, 88, 218, 255), outline=OUTLINE, width=5)
    draw_outlined_text(d, (origin[0], origin[1] - 64), "RAKA", 26, fill=(255, 232, 125, 255), stroke_w=4)

    for i, (nx, ny) in enumerate(nodes):
        lit = prog >= (i / len(nodes)) * 0.85
        if lit:
            d.line([origin, (nx, ny)], fill=(255, 210, 80, 220), width=5)
            d.ellipse([nx - 58, ny - 58, nx + 58, ny + 58], fill=(255, 232, 120, 95), outline=(228, 82, 72, 220), width=3)
            d.ellipse([nx - 24, ny - 24, nx + 24, ny + 24], fill=(255, 238, 130, 255), outline=OUTLINE, width=4)
        else:
            d.ellipse([nx - 22, ny - 22, nx + 22, ny + 22], fill=(112, 134, 138, 255), outline=OUTLINE, width=4)
    draw_outlined_text(d, (W // 2 + 120, 650), "SELURUH HUTAN MENYALA!", 42, fill=(255, 236, 130, 255), stroke_w=6)
    return img


def render_shot(shot: dict, idx: int) -> None:
    sid = shot["shot_id"]
    dur = float(shot["duration"])
    total_frames = max(2, int(round(dur * FPS)))
    rms = read_frame_rms(PROJ / "audio" / f"{sid}.wav", total_frames)

    frames_dir = PROJ / "panels" / f"{sid}_frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    for old in frames_dir.glob("frame_*.png"):
        old.unlink()
    (frames_dir / "frames_meta.json").write_text(json.dumps({"fps": FPS}), encoding="utf-8")

    rng = random.Random(500 + idx)
    rain_pts = [(rng.randint(0, W), rng.randint(0, H)) for _ in range(75)]

    for f in range(total_frames):
        t = f / FPS
        prog = f / max(1, total_frames - 1)
        e = rms[f]

        if idx == 0:
            img = draw_storytime_forest(lit=0.15, cam_x=prog * 40)
            pose = "point_right" if (e > 0.35 and (f // 6) % 2 == 0) else "down"
            draw_mascot(img, 420, 470, 1.0, "scribble", pose, e, t)
            draw_speech_bubble(img, 700, 240, "MATI TOTAL?!")
            draw_outlined_text(ImageDraw.Draw(img), (W // 2, 78), "NYASAR DI HUTAN!", 48, fill=(255, 232, 125, 255))
        elif idx == 1:
            # Deadpan close-up + grayscale drain + diagonal rain!
            img = draw_storytime_forest(lit=0.05, cam_x=0)
            draw_mascot(img, 540, 495, 1.32, "deadpan", "raise_lantern", e, t, lantern_lit=0.0)
            draw_speech_bubble(img, 860, 260, "0%")
            # Drain saturation progressively
            sat = max(0.08, 1.0 - prog * 1.4)
            img = ImageEnhance.Color(img.convert("RGB")).enhance(sat).convert("RGBA")
            rd = ImageDraw.Draw(img)
            for rx, ry in rain_pts:
                ryy = (ry + f * 48) % H
                rxx = (rx - f * 14) % W
                rd.line([(rxx, ryy), (rxx - 14, ryy + 44)], fill=(220, 235, 250, 140), width=2)
        elif idx == 2:
            # HARD CUT back to bright color + shock speedlines + Lumi darts in!
            img = draw_storytime_forest(lit=0.55, cam_x=-prog * 45)
            sd = ImageDraw.Draw(img)
            for a_deg in range(0, 360, 15):
                rad = math.radians(a_deg + f * 3)
                sd.line([(W // 2 + 340 * math.cos(rad), H // 2 + 220 * math.sin(rad)), (W // 2 + 760 * math.cos(rad), H // 2 + 520 * math.sin(rad))], fill=(255, 255, 255, 110), width=4)
            draw_mascot(img, 380, 480, 1.08, "shocked", "point_right", e, t)
            draw_lumi(img, 1160 - 440 * prog, 300 + 35 * math.sin(t * 7.0), t, 1.45)
            draw_outlined_text(ImageDraw.Draw(img), (W // 2, 76), "EH TUNGGU!!", 52, fill=(255, 255, 255, 255))
        elif idx == 3:
            # Smooth slide-in from right edge + happy hearts!
            img = draw_storytime_forest(lit=0.65, cam_x=prog * 25)
            draw_lumi(img, 420 + 25 * math.sin(t * 4.0), 340 + 22 * math.cos(t * 3.5), t, 1.55)
            slide_x = 1280 - 380 * min(1.0, prog * 1.8)
            draw_mascot(img, slide_x, 490, 1.15, "happy", "down", e, t)
            hd = ImageDraw.Draw(img)
            for k in range(3):
                hy = 290 - ((f * 6 + k * 45) % 140)
                draw_heart(hd, slide_x - 130 + k * 55, hy, 18)
        elif idx == 4:
            # Fast pose toggle (down <-> point_right) + idea bubble
            img = draw_storytime_forest(lit=0.65, cam_x=0)
            pose = "point_right" if (e > 0.25 or (f // 10) % 2 == 1) else "down"
            draw_mascot(img, 440, 480, 1.12, "smug", pose, e, t)
            draw_lumi(img, 870 + 18 * math.sin(t * 5), 330 + 15 * math.cos(t * 4), t, 1.35)
            draw_speech_bubble(img, 670, 210, "IDE BRILIAN!")
        elif idx == 5:
            # Golden burst + screen shake + BOOM!
            img = draw_storytime_forest(lit=0.45 + 0.55 * prog, cam_x=0)
            lx, ly = draw_mascot(img, 480, 490, 1.12, "smug" if prog > 0.35 else "shocked", "raise_lantern", e, t, lantern_lit=0.3 + 0.7 * prog)
            draw_lumi(img, 880 * (1 - prog) + lx * prog, 280 * (1 - prog) + ly * prog, t, max(0.4, 1.4 * (1 - 0.6 * prog)))
            if prog > 0.35:
                draw_outlined_text(ImageDraw.Draw(img), (W // 2, 110), "BOOM! TERANG!", 60, fill=(255, 224, 92, 255))
                if prog < 0.65:
                    sx, sy = rng.randint(-10, 10), rng.randint(-10, 10)
                    shaken = Image.new("RGBA", (W, H), (255, 240, 180, 255))
                    shaken.paste(img, (sx, sy))
                    img = shaken
        elif idx == 6:
            # Top-down tactical forest map!
            img = draw_tactical_map(t, prog)
        else:
            # Bright golden happy outro!
            img = draw_storytime_forest(lit=1.0, cam_x=-prog * 30)
            draw_mascot(img, 540, 490, 1.18, "happy", "raise_lantern", e, t, lantern_lit=1.0)
            draw_lumi(img, 360 + 18 * math.sin(t * 4), 275 + 16 * math.cos(t * 4), t, 1.4)
            hd = ImageDraw.Draw(img)
            for k in range(4):
                hy = 340 - ((f * 5 + k * 50) % 180)
                draw_heart(hd, 260 + k * 210, hy, 16)
            draw_outlined_text(ImageDraw.Draw(img), (W // 2, 82), "PETUALANGAN SELESAI!", 48, fill=(255, 236, 130, 255))

        out_fp = frames_dir / f"frame_{f:03d}.png"
        img.convert("RGB").save(out_fp, quality=92)
        if f == 0:
            img.convert("RGB").save(PROJ / "panels" / f"{sid}.png", quality=95)

    print(f"Animated {sid}: {total_frames} storytime 30fps frames")


def main() -> int:
    tl = json.loads((PROJ / "resolved_timeline.json").read_text(encoding="utf-8"))
    for idx, shot in enumerate(tl["shots"]):
        render_shot(shot, idx)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
