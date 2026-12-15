#!/usr/bin/env python3
"""Reusable 24fps Cinematic Multi-Layer 2D Frame-by-Frame Animator for Grounded Teen–Adult Stories.

Studio Craft v2 (Post-Dailies Visual Polish):
- Grounded rounded-shoulder human anatomy with separate arms, forearms, collarbones, full-frame torso
  grounding (never floating cut-off trapezoids), soft cel shadows, and smooth curved rim lights
- Correct psychological brow orientation (inner brows UP for anxious/hurt, DOWN for guarded/angry)
- True deterministic PRNG rain streaks & morning dust motes (zero grid/line artifacts)
- Proper foreground table + cups + receipt layering in cafe_window so actors truly sit behind the table
- Custom vector double-checkmarks (✓✓) in Phone Chat UI (zero font tofu boxes)
- +2f lip-sync lead, eye dart ahead of reaction, natural non-robotic blinks, subtle breathing & hair sway
"""

from __future__ import annotations

import argparse
import json
import math
import random
import struct
import sys
import wave
from pathlib import Path
from typing import Any

from sb_common import STUDIO_FPS_DEFAULT, WORKSPACE_ROOT, get_project_paths, read_json, setup_logger

logger = setup_logger("animate_2d_modular")


def hex_to_rgba(hex_str: str, alpha: int = 255) -> tuple[int, int, int, int]:
    h = hex_str.lstrip("#")
    if len(h) != 6:
        return (40, 44, 58, alpha)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)


def shade_color(c: tuple[int, int, int, int], delta: int) -> tuple[int, int, int, int]:
    return (
        max(0, min(255, c[0] + delta)),
        max(0, min(255, c[1] + delta)),
        max(0, min(255, c[2] + delta)),
        c[3],
    )


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def ease_in_out_cosine(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 0.5 * (1.0 - math.cos(math.pi * t))


def read_wav_rms_with_lead(wav_path: Path, fps: int, total_frames: int, lead_frames: int = 2) -> list[float]:
    if not wav_path.exists():
        return [0.0] * total_frames
    try:
        with wave.open(str(wav_path), "rb") as wf:
            n_ch, sw, sr, n_samp = wf.getnchannels(), wf.getsampwidth(), wf.getframerate(), wf.getnframes()
            raw = wf.readframes(n_samp)
        if sw != 2 or n_samp == 0:
            return [0.0] * total_frames
        samples = struct.unpack(f"<{n_samp * n_ch}h", raw)
        mono = samples[::n_ch] if n_ch > 1 else samples
        step = max(1, int(sr / max(1, fps)))
        raw_rms: list[float] = []
        for f in range(total_frames):
            src_f = min(total_frames - 1, f + lead_frames)
            s0 = src_f * step
            chunk = mono[s0 : s0 + step]
            raw_rms.append(math.sqrt(sum(x * x for x in chunk) / len(chunk)) if chunk else 0.0)
        peak = max(raw_rms, default=0.0)
        return [min(1.0, v / (peak * 0.65)) for v in raw_rms] if peak > 150.0 else [0.0] * total_frames
    except Exception:
        return [0.0] * total_frames


def compute_blink_closedness(frame_idx: int, fps: int, emotion: str = "neutral", seed_offset: int = 0) -> float:
    cycle_frames = max(48, int(round(3.4 * fps)))
    pos = (frame_idx + seed_offset) % cycle_frames
    if emotion == "shocked":
        if pos in (12, 13):
            return 1.0
        if pos == 14:
            return 0.4
        return 0.0
    rel = pos - 18
    if rel < 0 or rel > 8:
        return 0.0
    curve = (0.55, 1.0, 1.0, 0.85, 0.55, 0.30, 0.12, 0.0, 0.0)
    return curve[rel]


def exposure_step(exposure: str) -> int:
    return {"1s": 1, "2s": 2, "3s": 3, "hold": 6, "moving_hold": 2}.get(exposure, 2)


def _render_with_pil_env(project_id: str, mode: str, force_fps: int | None) -> int:
    pil_python = WORKSPACE_ROOT / "tools" / "chatterbox_id" / ".venv" / "bin" / "python"
    if pil_python.exists() and Path(sys.executable).resolve() != pil_python.resolve():
        import subprocess
        cmd = [str(pil_python), str(Path(__file__).resolve()), "--project", project_id, "--mode", mode, "--_in-venv"]
        if force_fps:
            cmd.extend(["--fps", str(force_fps)])
        return subprocess.run(cmd).returncode
    return -1


def render_project_frames(project_id: str, mode: str = "final", force_fps: int | None = None) -> int:
    import numpy as np
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

    paths = get_project_paths(project_id)
    tl_path = paths["project_dir"] / "resolved_timeline.json"
    sb = read_json(paths["storyboard_json"])
    tl = read_json(tl_path) if tl_path.exists() else sb

    fps = force_fps or int(tl.get("fps", sb.get("fps", STUDIO_FPS_DEFAULT)))
    out_w = int(sb["resolution"]["width"])
    out_h = int(sb["resolution"]["height"])
    W = out_w // 2 if mode == "animatic" else out_w
    H = out_h // 2 if mode == "animatic" else out_h
    u = min(W / 1920.0, H / 1080.0)

    chars_by_id: dict[str, dict[str, Any]] = {}
    for ch in sb.get("characters", []):
        cid = ch.get("character_id") or ch.get("name", "").lower()
        chars_by_id[cid] = ch

    bg_cache: dict[tuple[str, str], Image.Image] = {}
    sprite_cache: dict[str, Image.Image] = {}

    # Deterministic organic PRNG particle seeds (prevents diagonal grid lines!)
    rng_rain = random.Random(20261214)
    rain_drops = [
        (rng_rain.random(), rng_rain.random(), rng_rain.uniform(0.7, 1.4), rng_rain.uniform(18, 34), rng_rain.randint(55, 115))
        for _ in range(44)
    ]
    rng_motes = random.Random(987654)
    dust_motes = [
        (rng_motes.uniform(0.38, 0.90), rng_motes.uniform(0.12, 0.78), rng_motes.uniform(2.0, 5.0), rng_motes.uniform(0.5, 1.3), rng_motes.uniform(0, 6.28))
        for _ in range(28)
    ]

    def _font(sz: int):
        return ImageFont.load_default(size=max(10, int(sz * u)))

    def make_radial_glow(size: tuple[int, int], center: tuple[int, int], radius: int, color: tuple[int, int, int, int]) -> Image.Image:
        glow = Image.new("RGBA", size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        cx, cy = center
        gd.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=color)
        return glow.filter(ImageFilter.GaussianBlur(radius=max(6, radius // 2)))

    def load_asset_bg(bg_rel: str, bg_grade: str, cam_x: float, t_sec: float, shot_size: str, atmo: str) -> Image.Image:
        """Load high-res studio background image with overscan pan, mood color grading & organic atmospheric overlays."""
        key = (bg_rel, bg_grade)
        if key not in bg_cache:
            src_p = paths["storyboard_root"] / bg_rel
            im = Image.open(src_p).convert("RGB")
            # Resize to 12% overscan over target WxH for smooth panning without black borders
            ov_w, ov_h = int(W * 1.12), int(H * 1.12)
            im = im.resize((ov_w, ov_h), Image.Resampling.LANCZOS)
            if bg_grade == "night_cool":
                im = ImageEnhance.Color(im).enhance(0.65)
                im = ImageEnhance.Brightness(im).enhance(0.46)
                arr = np.asarray(im, dtype=np.float32)
                arr[:, :, 0] *= 0.84
                arr[:, :, 1] *= 0.94
                arr[:, :, 2] = np.clip(arr[:, :, 2] * 1.18 + 10.0, 0, 255)
                im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
            elif bg_grade == "dusk_warm":
                im = ImageEnhance.Color(im).enhance(0.88)
                im = ImageEnhance.Brightness(im).enhance(0.76)
                arr = np.asarray(im, dtype=np.float32)
                arr[:, :, 0] = np.clip(arr[:, :, 0] * 1.10 + 8.0, 0, 255)
                arr[:, :, 1] *= 0.96
                arr[:, :, 2] *= 0.84
                im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
            elif bg_grade == "rain_muted":
                im = ImageEnhance.Color(im).enhance(0.74)
                im = ImageEnhance.Brightness(im).enhance(0.78)
            elif bg_grade == "dawn_soft":
                im = ImageEnhance.Color(im).enhance(0.96)
                im = ImageEnhance.Brightness(im).enhance(0.92)
                arr = np.asarray(im, dtype=np.float32)
                arr[:, :, 0] = np.clip(arr[:, :, 0] * 1.06 + 6.0, 0, 255)
                arr[:, :, 1] = np.clip(arr[:, :, 1] * 1.02 + 3.0, 0, 255)
                im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
            bg_cache[key] = im

        base_ov = bg_cache[key]
        ov_w, ov_h = base_ov.size
        max_shift = max(0, (ov_w - W) // 2)
        shift_x = int(max(-max_shift, min(max_shift, cam_x)))
        x0 = (ov_w - W) // 2 + shift_x
        y0 = (ov_h - H) // 2
        img = base_ov.crop((x0, y0, x0 + W, y0 + H)).convert("RGBA")

        if shot_size in ("CU", "ECU"):
            img = img.filter(ImageFilter.GaussianBlur(radius=max(1.8, 3.5 * u)))

        # Organic animated atmospheric pass on top of studio BG
        if bg_grade == "rain_muted" or atmo == "city_rain":
            rain_ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            rd = ImageDraw.Draw(rain_ov)
            for rx0, ry0, spd, rlen, ralpha in rain_drops:
                rx = int((rx0 * W - t_sec * 65 * spd) % W)
                ry = int((ry0 * H + t_sec * 360 * spd) % H)
                rd.line([(rx, ry), (rx - int(6 * u), ry + int(rlen * 1.25 * u))], fill=(195, 220, 245, int(ralpha * 0.85)), width=max(1, int(2 * u)))
            img = Image.alpha_composite(img, rain_ov)
        elif bg_grade in ("dawn_soft", "original"):
            mote_ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            md = ImageDraw.Draw(mote_ov)
            for mx0, my0, mr_f, spd, ph in dust_motes:
                mx = int((mx0 * W + math.sin(t_sec * 0.7 + ph) * 24 * u + t_sec * 9 * spd) % W)
                my = int((my0 * H - t_sec * 11 * spd) % H)
                mr = max(2, int(mr_f * u))
                md.ellipse([mx - mr, my - mr, mx + mr, my + mr], fill=(255, 242, 206, 115))
            img = Image.alpha_composite(img, mote_ov)
        return img

    def draw_bg(location: str, time_of_day: str, cam_x: float, t_sec: float, shot_size: str) -> Image.Image:
        """Cinematic layered 2D background with realistic atmospheric lighting & value separation."""
        if time_of_day == "morning":
            sky_top, sky_bot = (84, 110, 152), (234, 192, 148)
            wall_top, wall_bot = (66, 76, 96), (46, 52, 68)
            floor_c = (40, 46, 60)
        elif time_of_day == "dusk":
            sky_top, sky_bot = (46, 50, 78), (182, 114, 96)
            wall_top, wall_bot = (48, 52, 70), (32, 34, 48)
            floor_c = (28, 30, 42)
        else:  # night (lifted cinematic slate-navy so details breathe cleanly)
            sky_top, sky_bot = (20, 30, 52), (46, 64, 98)
            wall_top, wall_bot = (40, 48, 68), (24, 30, 44)
            floor_c = (20, 24, 36)

        y_t = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None, None]
        bg_arr = np.broadcast_to(
            np.array(wall_top, dtype=np.float32) * (1.0 - y_t) + np.array(wall_bot, dtype=np.float32) * y_t,
            (H, W, 3),
        ).astype(np.uint8)
        img = Image.fromarray(bg_arr, "RGB").convert("RGBA")
        d = ImageDraw.Draw(img)
        ol = (16, 18, 28, 215)
        far_x = -cam_x * 0.22
        mid_x = -cam_x * 0.58

        if location == "kos_room_night":
            d.rectangle([0, int(H * 0.77), W, H], fill=(*floor_c, 255))
            d.line([(0, int(H * 0.77)), (W, int(H * 0.77))], fill=(58, 68, 92, 210), width=max(2, int(4 * u)))
            # Subtle warm bedside night-lamp glow on left wall so night scene has warm/cool color contrast
            if time_of_day == "night":
                img = Image.alpha_composite(img, make_radial_glow((W, H), (int(W * 0.14 + mid_x), int(H * 0.74)), int(220 * u), (235, 168, 96, 36)))
                d = ImageDraw.Draw(img)

            # Framed poster & wall shelf
            px0, py0 = int(W * 0.08 + mid_x), int(H * 0.18)
            d.rectangle([px0, py0, px0 + int(146 * u), py0 + int(192 * u)], fill=(48, 56, 76, 235), outline=(72, 84, 108, 195), width=2)
            d.rectangle([px0 + int(14 * u), py0 + int(16 * u), px0 + int(132 * u), py0 + int(116 * u)], fill=(66, 86, 114, 195))
            d.line([(px0 + int(14 * u), py0 + int(142 * u)), (px0 + int(106 * u), py0 + int(142 * u))], fill=(110, 124, 148, 165), width=max(2, int(4 * u)))

            sh_x0, sh_y0 = int(W * 0.24 + mid_x), int(H * 0.29)
            d.rectangle([sh_x0, sh_y0, sh_x0 + int(220 * u), sh_y0 + int(14 * u)], fill=(66, 58, 62, 240), outline=ol, width=2)
            for bi, (bw, bh, bc) in enumerate([(22, 64, (86, 100, 126)), (18, 56, (124, 92, 86)), (24, 70, (78, 108, 102)), (20, 52, (116, 108, 90))]):
                bx = sh_x0 + int((18 + bi * 26) * u)
                d.rectangle([bx, sh_y0 - int(bh * u), bx + int(bw * u), sh_y0], fill=(*bc, 230), outline=ol, width=1)

            # Window showing outside skyline + randomized organic rain
            wx0, wy0 = int(W * 0.56 + far_x), int(H * 0.10)
            wx1, wy1 = int(W * 0.90 + far_x), int(H * 0.56)
            win_h, win_w = max(10, wy1 - wy0), max(10, wx1 - wx0)
            wy_t = np.linspace(0.0, 1.0, win_h, dtype=np.float32)[:, None, None]
            w_arr = np.broadcast_to(
                np.array(sky_top, dtype=np.float32) * (1.0 - wy_t) + np.array(sky_bot, dtype=np.float32) * wy_t,
                (win_h, win_w, 3),
            ).astype(np.uint8)
            win_img = Image.fromarray(w_arr, "RGB").convert("RGBA")
            wd = ImageDraw.Draw(win_img)
            for k in range(7):
                bx = int(k * win_w / 7)
                bh = int(win_h * (0.28 + ((k * 37) % 25) / 100.0))
                wd.rectangle([bx, win_h - bh, bx + int(win_w / 7) - 3, win_h], fill=(20, 24, 38, 225))
                if time_of_day == "night":
                    for wy_l in range(win_h - bh + 12, win_h - 14, int(24 * u) or 12):
                        if (k * 3 + wy_l) % 4 != 0:
                            wd.rectangle([bx + 8, wy_l, bx + 16, wy_l + 10], fill=(240, 194, 124, 170))
            if time_of_day == "night":
                for rx0, ry0, spd, rlen, ralpha in rain_drops[:30]:
                    rx = int((rx0 * win_w - t_sec * 42 * spd) % win_w)
                    ry = int((ry0 * win_h + t_sec * 250 * spd) % win_h)
                    wd.line([(rx, ry), (rx - int(4 * u), ry + int(rlen * u))], fill=(182, 214, 244, ralpha), width=max(1, int(2 * u)))
            img.alpha_composite(win_img, (max(0, wx0), wy0))
            d = ImageDraw.Draw(img)
            d.rectangle([wx0, wy0, wx1, wy1], outline=(50, 58, 76, 255), width=max(4, int(10 * u)))
            d.line([(wx0 + win_w // 2, wy0), (wx0 + win_w // 2, wy1)], fill=(50, 58, 76, 255), width=max(3, int(7 * u)))
            d.line([(wx0, wy0 + win_h // 2), (wx1, wy0 + win_h // 2)], fill=(50, 58, 76, 255), width=max(2, int(5 * u)))
            d.polygon([(wx0 - int(18 * u), wy0 - int(12 * u)), (wx0 + int(46 * u), wy0 - int(12 * u)), (wx0 + int(22 * u), wy1 + int(50 * u)), (wx0 - int(22 * u), wy1 + int(50 * u))], fill=(56, 64, 86, 235), outline=ol)

            # Volumetric window beam
            beam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            beam_col = (250, 212, 152, 54) if time_of_day == "morning" else (126, 174, 232, 34)
            ImageDraw.Draw(beam).polygon([(wx0, wy0), (wx1, wy0), (wx1 - int(220 * u), H), (wx0 - int(360 * u), H)], fill=beam_col)
            img = Image.alpha_composite(img, beam.filter(ImageFilter.GaussianBlur(radius=max(10, int(28 * u)))))
            d = ImageDraw.Draw(img)

            # Organic randomized floating morning dust motes
            if time_of_day == "morning":
                for mx0, my0, mr_f, spd, ph in dust_motes:
                    mx = int((mx0 * W + math.sin(t_sec * 0.7 + ph) * 26 * u + t_sec * 10 * spd) % W)
                    my = int((my0 * H - t_sec * 12 * spd) % H)
                    mr = max(2, int(mr_f * u))
                    d.ellipse([mx - mr, my - mr, mx + mr, my + mr], fill=(255, 236, 192, 130))

            # Oscillating standing electric fan
            fx, fy = int(W * 0.14 + mid_x), int(H * 0.56)
            osc = math.sin(t_sec * 0.85) * 14 * u
            fr = int(76 * u)
            d.line([(fx, fy + fr), (fx, int(H * 0.84))], fill=(58, 66, 84, 255), width=max(4, int(10 * u)))
            d.ellipse([fx - int(54 * u), int(H * 0.82), fx + int(54 * u), int(H * 0.87)], fill=(50, 58, 74, 255), outline=ol, width=2)
            d.ellipse([fx + osc - fr, fy - fr, fx + osc + fr, fy + fr], fill=(38, 46, 62, 215), outline=(88, 100, 122, 230), width=max(2, int(4 * u)))
            for b in range(3):
                ang = t_sec * 6.8 + b * (2.0 * math.pi / 3.0)
                d.line([(fx + osc, fy), (fx + osc + math.cos(ang) * fr * 0.80, fy + math.sin(ang) * fr * 0.80)], fill=(116, 130, 154, 175), width=max(4, int(16 * u)))
            d.ellipse([fx + osc - int(14 * u), fy - int(14 * u), fx + osc + int(14 * u), fy + int(14 * u)], fill=(78, 88, 108, 255), outline=ol, width=2)

            # Lived-in desk & mug on right
            dk_y = int(H * 0.73)
            d.rectangle([int(W * 0.60 + mid_x), dk_y, int(W * 0.96 + mid_x), dk_y + int(18 * u)], fill=(72, 60, 58, 255), outline=ol, width=2)
            d.rectangle([int(W * 0.64 + mid_x), dk_y + int(18 * u), int(W * 0.66 + mid_x), H], fill=(54, 44, 44, 255))
            mg_x = int(W * 0.78 + mid_x)
            d.rounded_rectangle([mg_x, dk_y - int(42 * u), mg_x + int(34 * u), dk_y], radius=int(6 * u), fill=(172, 160, 148, 240), outline=ol, width=2)
            d.arc([mg_x + int(28 * u), dk_y - int(34 * u), mg_x + int(46 * u), dk_y - int(10 * u)], 270, 90, fill=(172, 160, 148, 240), width=max(2, int(4 * u)))
            if time_of_day == "morning":
                img = Image.alpha_composite(img, make_radial_glow((W, H), (wx0 + win_w // 2, wy0 + win_h // 2), int(270 * u), (255, 218, 158, 60)))

        elif location == "cafe_window":
            w_arr = np.broadcast_to(
                np.array((28, 32, 48), dtype=np.float32) * (1.0 - y_t) + np.array((52, 44, 52), dtype=np.float32) * y_t,
                (H, W, 3),
            ).astype(np.uint8)
            img = Image.fromarray(w_arr, "RGB").convert("RGBA")
            bokeh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            bkd = ImageDraw.Draw(bokeh)
            for bx_n, by_n, br, bc in [
                (0.12, 0.28, 44, (242, 178, 100, 115)), (0.24, 0.36, 30, (220, 122, 94, 105)),
                (0.38, 0.24, 54, (122, 180, 228, 95)), (0.56, 0.32, 40, (246, 196, 122, 115)),
                (0.74, 0.26, 50, (234, 158, 92, 105)), (0.86, 0.38, 34, (136, 188, 230, 95)),
            ]:
                bx, by, r_px = int(W * bx_n + far_x), int(H * by_n), int(br * u)
                bkd.ellipse([bx - r_px, by - r_px, bx + r_px, by + r_px], fill=bc)
            img = Image.alpha_composite(img, bokeh.filter(ImageFilter.GaussianBlur(radius=max(8, int(18 * u)))))
            d = ImageDraw.Draw(img)
            # Organic randomized exterior rain
            for rx0, ry0, spd, rlen, ralpha in rain_drops:
                rx = int((rx0 * W - t_sec * 32 * spd) % W)
                ry = int((ry0 * H * 0.72 + t_sec * 185 * spd) % (H * 0.72))
                d.line([(rx, ry), (rx - int(4 * u), ry + int(rlen * u))], fill=(195, 218, 240, int(ralpha * 0.65)), width=max(1, int(2 * u)))
            for mx_n in (0.04, 0.35, 0.68, 0.96):
                mx = int(W * mx_n + mid_x * 0.5)
                d.rectangle([mx - int(10 * u), 0, mx + int(10 * u), int(H * 0.76)], fill=(32, 28, 32, 240))
            d.rectangle([0, int(H * 0.74), W, H], fill=(42, 34, 34, 255))
            # Hanging warm pendant lamp + golden glow cone
            lx, ly = int(W * 0.50 + mid_x), int(H * 0.13)
            cone = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(cone).polygon([(lx - int(35 * u), ly + int(25 * u)), (lx + int(35 * u), ly + int(25 * u)), (lx + int(390 * u), int(H * 0.90)), (lx - int(390 * u), int(H * 0.90))], fill=(252, 198, 122, 48))
            img = Image.alpha_composite(img, cone.filter(ImageFilter.GaussianBlur(radius=max(12, int(34 * u)))))
            d = ImageDraw.Draw(img)
            d.line([(lx, 0), (lx, ly)], fill=ol, width=max(2, int(4 * u)))
            d.polygon([(lx - int(58 * u), ly + int(34 * u)), (lx + int(58 * u), ly + int(34 * u)), (lx + int(20 * u), ly), (lx - int(20 * u), ly)], fill=(62, 52, 56, 255), outline=ol)
            d.ellipse([lx - int(24 * u), ly + int(24 * u), lx + int(24 * u), ly + int(42 * u)], fill=(255, 226, 158, 245))

        else:  # train_platform_dusk & urban exterior
            s_arr = np.broadcast_to(
                np.array(sky_top, dtype=np.float32) * (1.0 - y_t) + np.array(sky_bot, dtype=np.float32) * y_t,
                (H, W, 3),
            ).astype(np.uint8)
            img = Image.fromarray(s_arr, "RGB").convert("RGBA")
            d = ImageDraw.Draw(img)
            for bx in range(0, W + int(160 * u), int(125 * u)):
                bh = int((110 + ((bx * 37) % 165)) * u)
                d.rectangle([int(bx + far_x), int(H * 0.62) - bh, int(bx + 104 * u + far_x), int(H * 0.62)], fill=(26, 28, 42, 220))
            d.rectangle([0, 0, W, int(H * 0.13)], fill=(32, 34, 46, 255))
            d.rectangle([0, int(H * 0.62), W, H], fill=(42, 44, 54, 255))
            d.line([(0, int(H * 0.68)), (W, int(H * 0.68))], fill=(214, 178, 88, 195), width=max(3, int(6 * u)))
            cx0, cy0 = int(W * 0.43 + mid_x), int(H * 0.17)
            d.rounded_rectangle([cx0, cy0, cx0 + int(220 * u), cy0 + int(68 * u)], radius=int(8 * u), fill=(22, 24, 34, 242), outline=ol, width=2)
            d.text((cx0 + int(52 * u), cy0 + int(15 * u)), "17:15", font=_font(34), fill=(242, 182, 104, 240))

        if shot_size in ("CU", "ECU"):
            img = img.filter(ImageFilter.GaussianBlur(radius=max(1.5, 3.0 * u)))
        return img

    def draw_cafe_foreground_table(canvas: Image.Image, cam_x: float) -> None:
        """Draw cafe table, two coffee cups, and the shared bill receipt IN FRONT of seated actors."""
        d = ImageDraw.Draw(canvas)
        ol = (16, 18, 28, 225)
        mid_x = -cam_x * 0.72
        ty = int(H * 0.77)
        d.rectangle([0, ty, W, ty + int(24 * u)], fill=(86, 64, 54, 255), outline=ol, width=max(2, int(3 * u)))
        d.rectangle([0, ty + int(24 * u), W, H], fill=(46, 36, 34, 255))
        # Coffee cups resting naturally on table
        for cx_n in (0.37, 0.62):
            cx_m = int(W * cx_n + mid_x)
            d.rounded_rectangle([cx_m - int(22 * u), ty - int(52 * u), cx_m + int(22 * u), ty + int(2 * u)], radius=int(7 * u), fill=(220, 212, 200, 245), outline=ol, width=max(2, int(3 * u)))
            d.arc([cx_m + int(16 * u), ty - int(40 * u), cx_m + int(36 * u), ty - int(14 * u)], 270, 90, fill=(220, 212, 200, 245), width=max(2, int(4 * u)))
        # Folded patungan bill receipt in center (Chekhov's prop!)
        rc_x = int(W * 0.49 + mid_x)
        d.polygon([
            (rc_x - int(26 * u), ty - int(4 * u)),
            (rc_x + int(28 * u), ty - int(12 * u)),
            (rc_x + int(36 * u), ty + int(14 * u)),
            (rc_x - int(18 * u), ty + int(18 * u)),
        ], fill=(242, 238, 228, 240), outline=ol)
        d.line([(rc_x - int(10 * u), ty), (rc_x + int(16 * u), ty - int(3 * u))], fill=(120, 120, 126, 180), width=2)

    def draw_grounded_actor(
        canvas: Image.Image,
        actor: dict[str, Any],
        frame_idx: int,
        total_frames: int,
        rms: float,
        is_speaker: bool,
        shot_emotion: str,
        step: int,
        atmo: str,
        time_of_day: str,
        bg_grade: str = "original",
    ) -> None:
        """Render 100% original grounded teen-adult 2D human character with organic shoulders, arms & accurate brows."""
        cid = str(actor.get("character_id", "raka"))
        char_def = chars_by_id.get(cid, {})
        pal = char_def.get("palette", {})
        skin = hex_to_rgba(pal.get("skin", "#E6C1A3"))
        skin_sh = shade_color(skin, -26)
        hair = hex_to_rgba(pal.get("hair", "#212432"))
        hair_hi = shade_color(hair, 36)
        top_c = hex_to_rgba(pal.get("top", "#4A5A54"))
        top_sh = shade_color(top_c, -28)
        accent = hex_to_rgba(pal.get("accent", "#C89D66"))
        outline = hex_to_rgba(pal.get("outline", "#1C1F2B"))
        rim_c = (252, 218, 162, 195) if time_of_day == "morning" else ((148, 206, 252, 185) if atmo == "phone_glow" else (222, 210, 196, 155))

        q_frame = (frame_idx // step) * step
        t_q = q_frame / max(1, fps)
        prog_shot = frame_idx / max(1, total_frames - 1)

        base_x = float(actor.get("x", 0.5)) * W
        base_y = float(actor.get("y", 0.68)) * H
        slide = actor.get("slide_in", "none")
        if slide in ("left", "right"):
            prog = ease_out_cubic(min(1.0, frame_idx / max(1, int(0.45 * fps))))
            base_x += (-W * 0.30 if slide == "left" else W * 0.30) * (1.0 - prog)

        sc = float(actor.get("scale", 1.0)) * u
        pose = str(actor.get("pose", "idle_stand"))
        expr = str(actor.get("expression", shot_emotion or "neutral"))
        facing = str(actor.get("facing", "front"))
        dir_sign = -1 if facing == "left" else (1 if facing == "right" else 0)

        acting_drop = int(14 * sc * ease_in_out_cosine(prog_shot)) if expr == "hurt" else 0
        acting_lean = int(10 * sc * ease_out_cubic(min(1.0, prog_shot * 2.2))) if expr == "anxious" else 0
        breath = math.sin(t_q * 2.0 + (0.0 if cid == "raka" else 1.4)) * 3.6 * sc
        boil_x = ((q_frame * 13 + hash(cid)) % 3 - 1) * 0.4 * sc
        boil_y = ((q_frame * 7 + hash(cid)) % 3 - 1) * 0.4 * sc
        cx = base_x + boil_x + acting_lean * (dir_sign or 1)
        cy = base_y + breath + boil_y + acting_drop

        model_pack_rel = char_def.get("model_pack", "")
        if model_pack_rel:
            mp_dir = paths["storyboard_root"] / model_pack_rel
            sprite_p = mp_dir / f"{pose}_{expr}.png"
            if not sprite_p.exists():
                sprite_p = mp_dir / f"{pose}.png"
            if not sprite_p.exists():
                sprite_p = mp_dir / "idle_stand.png"
            if sprite_p.exists():
                sp_key = str(sprite_p)
                if sp_key not in sprite_cache:
                    sprite_cache[sp_key] = Image.open(sprite_p).convert("RGBA")
                sp = sprite_cache[sp_key].copy()

                # Flip horizontally when facing left (most ref_karakter sprites face slightly right/front)
                if facing == "left":
                    sp = sp.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

                # Foot-anchored constant-volume breathing + audio-driven acting squash & stretch (+2f lead)
                breath_phase = math.sin(t_q * 2.1 + (0.0 if cid == "rumi" else 1.5))
                talk_energy = (min(1.0, rms) if (is_speaker and rms > 0.14) else 0.0)
                talk_bob = talk_energy * 0.022
                sy_factor = 1.0 + 0.012 * breath_phase + talk_bob
                sx_factor = 1.0 - 0.006 * breath_phase - talk_bob * 0.45

                # Scale sprite relative to 1080p height (~62% frame height at scale=1.0)
                target_h = int(H * 0.62 * float(actor.get("scale", 1.0)) * sy_factor)
                aspect_sp = sp.width / max(1, sp.height)
                nw = max(24, int(target_h * aspect_sp * sx_factor))
                nh = max(24, target_h)
                sp = sp.resize((nw, nh), Image.Resampling.LANCZOS)

                # Match character lighting & temperature to background grade so it sits naturally in the world
                if bg_grade in ("night_cool", "rain_muted", "dusk_warm"):
                    r_ch, g_ch, b_ch, a_ch = sp.split()
                    rgb_sp = Image.merge("RGB", (r_ch, g_ch, b_ch))
                    if bg_grade == "night_cool":
                        rgb_sp = ImageEnhance.Brightness(ImageEnhance.Color(rgb_sp).enhance(0.84)).enhance(0.76)
                        arr_sp = np.asarray(rgb_sp, dtype=np.float32)
                        arr_sp[:, :, 0] *= 0.90
                        arr_sp[:, :, 2] = np.clip(arr_sp[:, :, 2] * 1.12 + 6.0, 0, 255)
                        rgb_sp = Image.fromarray(np.clip(arr_sp, 0, 255).astype(np.uint8), "RGB")
                    elif bg_grade == "rain_muted":
                        rgb_sp = ImageEnhance.Brightness(ImageEnhance.Color(rgb_sp).enhance(0.82)).enhance(0.82)
                    elif bg_grade == "dusk_warm":
                        rgb_sp = ImageEnhance.Brightness(rgb_sp).enhance(0.90)
                        arr_sp = np.asarray(rgb_sp, dtype=np.float32)
                        arr_sp[:, :, 0] = np.clip(arr_sp[:, :, 0] * 1.06 + 4.0, 0, 255)
                        arr_sp[:, :, 2] *= 0.92
                        rgb_sp = Image.fromarray(np.clip(arr_sp, 0, 255).astype(np.uint8), "RGB")
                    r2, g2, b2 = rgb_sp.split()
                    sp = Image.merge("RGBA", (r2, g2, b2, a_ch))

                # Anchor feet solidly at base_y (zero foot sliding / anti-floating!)
                foot_y = int(base_y + acting_drop * 0.35)
                px = int(cx - nw // 2)
                py = int(foot_y - nh)

                # Grounded soft contact shadow under shoes
                sh_ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                sh_rx = max(24, int(nw * 0.36))
                sh_ry = max(8, int(14 * u * float(actor.get("scale", 1.0))))
                ImageDraw.Draw(sh_ov).ellipse([int(cx) - sh_rx, foot_y - sh_ry, int(cx) + sh_rx, foot_y + sh_ry], fill=(8, 10, 18, 115))
                canvas.alpha_composite(sh_ov.filter(ImageFilter.GaussianBlur(radius=max(4, int(9 * u)))))

                # Subtle rim-light aura on backlit night/morning silhouettes (clip-safe)
                if bg_grade in ("night_cool", "dawn_soft", "original"):
                    rim_col = (140, 195, 255, 75) if bg_grade == "night_cool" else (255, 224, 162, 65)
                    rim_mask = sp.split()[3].filter(ImageFilter.GaussianBlur(radius=max(3, int(6 * u))))
                    rim_layer = Image.new("RGBA", sp.size, rim_col)
                    rim_layer.putalpha(rim_mask.point(lambda p: int(p * 0.45)))
                    rim_canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                    rim_canvas.paste(rim_layer, (px - int(5 * u), py - int(2 * u)), rim_layer)
                    canvas.alpha_composite(rim_canvas)

                # Clip-safe paste onto canvas
                paste_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                paste_layer.paste(sp, (px, py), sp)
                canvas.alpha_composite(paste_layer)
                return

        d = ImageDraw.Draw(canvas)
        ow = max(2, int(4.0 * sc))
        slouch_y = int(16 * sc) if pose in ("sit_slouch", "lean_forward") else 0
        lean_x = int(14 * sc * (dir_sign or 1)) if pose == "lean_forward" else 0

        # 1. Grounded Full-Frame Torso + Rounded Shoulders & Separate Sleeves (extends cleanly to bottom edge H!)
        sh_w = int(124 * sc)
        ty0 = int(cy - int(18 * sc) + slouch_y)
        bottom_y = H + int(30 * sc)  # Anchored cleanly below frame bottom (no floating trapezoid!)

        # Left & right hanging outer arms (drawn behind/integrated with rounded shoulder caps)
        arm_w = int(42 * sc)
        for side in (-1, 1):
            sh_cx = int(cx + side * (sh_w - int(14 * sc)) + lean_x)
            sh_cy = ty0 + int(34 * sc)
            arm_col = top_sh if side == 1 else top_c
            # Rounded shoulder cap
            d.ellipse([sh_cx - arm_w, sh_cy - int(40 * sc), sh_cx + arm_w, sh_cy + int(46 * sc)], fill=arm_col, outline=outline, width=ow)
            # Natural arm sleeve descending to bottom edge
            d.rounded_rectangle([sh_cx - int(34 * sc), sh_cy, sh_cx + int(34 * sc), bottom_y], radius=int(24 * sc), fill=arm_col, outline=outline, width=ow)

        # Central chest/jacket body (smooth rounded shoulders merging cleanly)
        d.rounded_rectangle([int(cx - sh_w + int(16 * sc) + lean_x), ty0 - int(12 * sc), int(cx + sh_w - int(16 * sc) + lean_x), bottom_y], radius=int(56 * sc), fill=top_c, outline=outline, width=ow)
        # Cel shadow half on jacket
        d.rounded_rectangle([int(cx + int(8 * sc) + lean_x), ty0 - int(8 * sc), int(cx + sh_w - int(20 * sc) + lean_x), bottom_y], radius=int(40 * sc), fill=top_sh)
        # Collar & inner shirt
        d.polygon([
            (cx - int(38 * sc) + lean_x, ty0 - int(10 * sc)),
            (cx + int(38 * sc) + lean_x, ty0 - int(10 * sc)),
            (cx + int(4 * sc * dir_sign) + lean_x, ty0 + int(76 * sc)),
        ], fill=accent, outline=outline)
        # Jacket lapels & zipper/seam line
        d.line([(cx - int(38 * sc) + lean_x, ty0 - int(10 * sc)), (cx - int(10 * sc) + lean_x, ty0 + int(95 * sc))], fill=outline, width=max(2, int(3.2 * sc)))
        d.line([(cx + int(38 * sc) + lean_x, ty0 - int(10 * sc)), (cx + int(14 * sc) + lean_x, ty0 + int(95 * sc))], fill=outline, width=max(2, int(3.2 * sc)))
        d.line([(cx + int(2 * sc) + lean_x, ty0 + int(92 * sc)), (cx + int(2 * sc) + lean_x, bottom_y)], fill=top_sh, width=max(2, int(3.5 * sc)))
        # Curved Shoulder Rim Light (organic arc, not sharp stick)
        sh_lx = int(cx - (sh_w - int(14 * sc)) + lean_x)
        d.arc([sh_lx - arm_w - 2, ty0 - int(8 * sc), sh_lx + arm_w, ty0 + int(82 * sc)], 175, 275, fill=rim_c, width=max(2, int(4.5 * sc)))

        # 2. Expressive Foreground Poses (natural arm bending)
        if pose == "hold_phone":
            ax = int(cx + int(84 * sc) * (dir_sign or 1))
            ay = int(cy + int(84 * sc) + slouch_y)
            # Bent forearm reaching up to hold smartphone
            d.line([(cx + int(104 * sc) * (dir_sign or 1), ty0 + int(180 * sc)), (ax, ay + int(22 * sc))], fill=top_c, width=max(10, int(44 * sc)))
            d.ellipse([ax - int(22 * sc), ay + int(4 * sc), ax + int(22 * sc), ay + int(42 * sc)], fill=skin, outline=outline, width=max(2, int(3 * sc)))
            d.rounded_rectangle([ax - int(22 * sc), ay - int(44 * sc), ax + int(22 * sc), ay + int(30 * sc)], radius=int(7 * sc), fill=(26, 30, 42, 255), outline=outline, width=max(2, int(3 * sc)))
            d.rectangle([ax - int(17 * sc), ay - int(36 * sc), ax + int(17 * sc), ay + int(20 * sc)], fill=(158, 208, 252, 245))
            if atmo == "phone_glow":
                canvas.alpha_composite(make_radial_glow((W, H), (ax, ay - int(8 * sc)), int(145 * sc), (116, 188, 255, 58)))
                d = ImageDraw.Draw(canvas)
        elif pose == "arms_crossed":
            d.rounded_rectangle([cx - int(112 * sc) + lean_x, ty0 + int(98 * sc), cx + int(112 * sc) + lean_x, ty0 + int(152 * sc)], radius=int(24 * sc), fill=top_sh, outline=outline, width=ow)
            d.line([(cx - int(34 * sc) + lean_x, ty0 + int(102 * sc)), (cx + int(36 * sc) + lean_x, ty0 + int(148 * sc))], fill=outline, width=max(2, int(3 * sc)))
        elif pose == "gesture_explain":
            lift = int(math.sin(t_q * 5.2) * 12 * sc) if is_speaker else 0
            gx = int(cx + int(134 * sc) * (dir_sign or 1))
            gy = int(cy + int(76 * sc) + lift)
            d.line([(cx + int(96 * sc) * (dir_sign or 1), ty0 + int(120 * sc)), (gx, gy)], fill=top_c, width=max(10, int(38 * sc)))
            d.ellipse([gx - int(20 * sc), gy - int(18 * sc), gx + int(20 * sc), gy + int(18 * sc)], fill=skin, outline=outline, width=max(2, int(3 * sc)))

        # 3. Neck & Under-Jaw Cast Shadow
        hx = int(cx + lean_x)
        hy = int(cy - int(112 * sc) + slouch_y)
        d.rectangle([hx - int(24 * sc), hy + int(56 * sc), hx + int(24 * sc), ty0 + int(14 * sc)], fill=skin, outline=outline, width=max(2, int(3 * sc)))
        d.polygon([(hx - int(23 * sc), hy + int(56 * sc)), (hx + int(23 * sc), hy + int(56 * sc)), (hx + int(23 * sc), hy + int(88 * sc)), (hx - int(8 * sc), hy + int(80 * sc))], fill=skin_sh)

        # 4. Back Hair + Ears + Organic Jawline Head
        hair_sway = math.sin(t_q * 1.9 + 0.6) * 2.4 * sc
        hrx, hry = int(68 * sc), int(80 * sc)
        d.ellipse([hx - hrx - int(12 * sc), hy - hry - int(16 * sc), hx + hrx + int(12 * sc), hy + int(38 * sc)], fill=hair, outline=outline, width=ow)
        for ex_s in (-1, 1):
            ear_x = hx + ex_s * (hrx - int(3 * sc))
            d.ellipse([ear_x - int(12 * sc), hy - int(8 * sc), ear_x + int(12 * sc), hy + int(22 * sc)], fill=skin_sh if ex_s == 1 else skin, outline=outline, width=max(2, int(3 * sc)))
        head_poly = [
            (hx - hrx, hy - int(12 * sc)),
            (hx - int(62 * sc), hy - int(62 * sc)),
            (hx, hy - hry),
            (hx + int(62 * sc), hy - int(62 * sc)),
            (hx + hrx, hy - int(12 * sc)),
            (hx + int(54 * sc), hy + int(42 * sc)),
            (hx + int(12 * sc * dir_sign), hy + int(76 * sc)),
            (hx - int(54 * sc), hy + int(42 * sc)),
        ]
        d.polygon(head_poly, fill=skin)
        d.polygon([
            (hx + int(26 * sc), hy - int(12 * sc)),
            (hx + hrx - int(2 * sc), hy - int(12 * sc)),
            (hx + int(52 * sc), hy + int(42 * sc)),
            (hx + int(12 * sc * dir_sign), hy + int(74 * sc)),
            (hx + int(20 * sc), hy + int(38 * sc)),
        ], fill=skin_sh)
        if atmo == "phone_glow":
            face_glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(face_glow).ellipse([hx - int(48 * sc), hy - int(16 * sc), hx + int(54 * sc), hy + int(66 * sc)], fill=(132, 198, 255, 44))
            canvas.alpha_composite(face_glow.filter(ImageFilter.GaussianBlur(radius=max(4, int(12 * sc)))))
            d = ImageDraw.Draw(canvas)
        d.line(head_poly + [head_poly[0]], fill=outline, width=ow, joint="curve")

        # 5. Eyes + Catchlight + Eye Dart
        eye_dart = str(actor.get("eye_dart_dir", "center"))
        dart_active = frame_idx >= min(5, total_frames // 5)
        px_off = int((6.5 if eye_dart == "right" else (-6.5 if eye_dart == "left" else dir_sign * 3.5)) * sc) if dart_active else int(dir_sign * 2.5 * sc)
        py_off = int(4.5 * sc) if (eye_dart == "down" and dart_active) else 0

        blink_amt = compute_blink_closedness(frame_idx, fps, emotion=expr, seed_offset=0 if cid == "raka" else 23)
        ey = hy + int(2 * sc)
        for ex in (hx - int(26 * sc) + dir_sign * int(9 * sc), hx + int(26 * sc) + dir_sign * int(9 * sc)):
            if expr in ("guarded", "anxious", "hurt") and time_of_day == "night":
                d.arc([ex - int(14 * sc), ey + int(6 * sc), ex + int(14 * sc), ey + int(19 * sc)], 20, 160, fill=(skin_sh[0] - 12, skin_sh[1] - 14, skin_sh[2] - 8, 160), width=max(1, int(2 * sc)))
            if blink_amt >= 0.75:
                d.arc([ex - int(14 * sc), ey - int(4 * sc), ex + int(14 * sc), ey + int(8 * sc)], 10, 170, fill=outline, width=max(2, int(4 * sc)))
            else:
                open_h = max(3, int((11.5 * (1.0 - blink_amt * 0.72)) * sc))
                d.ellipse([ex - int(14 * sc), ey - open_h, ex + int(14 * sc), ey + open_h], fill=(248, 249, 252, 255), outline=outline, width=max(1, int(2 * sc)))
                pr = max(3, int((6.2 if expr != "shocked" else 4.2) * sc))
                d.ellipse([ex + px_off - pr, ey + py_off - pr, ex + px_off + pr, ey + py_off + pr], fill=(32, 36, 52, 255))
                cr = max(1, int(2.2 * sc))
                d.ellipse([ex + px_off - int(2.5 * sc) - cr, ey + py_off - int(2.5 * sc) - cr, ex + px_off - int(2.5 * sc) + cr, ey + py_off - int(2.5 * sc) + cr], fill=(255, 255, 255, 240))
                d.arc([ex - int(15 * sc), ey - open_h - int(2 * sc), ex + int(15 * sc), ey + open_h], 195, 345, fill=outline, width=max(2, int(4.5 * sc)))

        # Minimal clean nose
        nx = hx + dir_sign * int(10 * sc)
        d.line([(nx, ey + int(14 * sc)), (nx + int(3 * sc * (dir_sign or 1)), ey + int(24 * sc)), (nx - int(2 * sc), ey + int(26 * sc))], fill=outline, width=max(1, int(2.5 * sc)))

        # 6. Psychologically Accurate Eyebrows (FIXED: inner brows UP / \ for anxious & hurt!)
        brow_y = ey - int(21 * sc)
        for idx_b, ex in enumerate((hx - int(26 * sc) + dir_sign * int(9 * sc), hx + int(26 * sc) + dir_sign * int(9 * sc))):
            # idx_b == 0 is viewer's LEFT brow (inner end is RIGHT side); idx_b == 1 is viewer's RIGHT brow (inner end is LEFT side)
            if expr in ("anxious", "hurt"):
                # Inner ends raised: left brow slopes UP to right (/), right brow slopes DOWN to right (\)
                dy_l, dy_r = (int(5 * sc), -int(5 * sc)) if idx_b == 0 else (-int(5 * sc), int(5 * sc))
                d.line([(ex - int(14 * sc), brow_y + dy_l), (ex + int(14 * sc), brow_y + dy_r)], fill=outline, width=max(2, int(4 * sc)))
            elif expr in ("angry_quiet", "guarded"):
                # Inner ends furrowed down (\ /)
                dy_l, dy_r = (-int(3 * sc), int(4 * sc)) if idx_b == 0 else (int(4 * sc), -int(3 * sc))
                d.line([(ex - int(14 * sc), brow_y + dy_l), (ex + int(14 * sc), brow_y + dy_r)], fill=outline, width=max(2, int(4 * sc)))
            elif expr == "shocked":
                d.arc([ex - int(15 * sc), brow_y - int(11 * sc), ex + int(15 * sc), brow_y + int(5 * sc)], 185, 355, fill=outline, width=max(2, int(4 * sc)))
            else:
                d.line([(ex - int(13 * sc), brow_y), (ex + int(13 * sc), brow_y)], fill=outline, width=max(2, int(3.5 * sc)))

        # 7. Layered Front Hair Bangs + Specular Arc
        bangs_poly = [
            (hx - hrx - int(6 * sc), hy - int(12 * sc)),
            (hx - int(58 * sc), hy - int(68 * sc)),
            (hx, hy - hry - int(18 * sc)),
            (hx + int(62 * sc), hy - int(66 * sc)),
            (hx + hrx + int(6 * sc), hy - int(8 * sc)),
            (hx + int(50 * sc) + hair_sway, hy - int(22 * sc)),
            (hx + int(32 * sc) + hair_sway, hy - int(48 * sc)),
            (hx + int(8 * sc) + hair_sway, hy - int(14 * sc)),
            (hx - int(16 * sc) + hair_sway, hy - int(44 * sc)),
            (hx - int(42 * sc) + hair_sway, hy - int(16 * sc)),
        ]
        d.polygon(bangs_poly, fill=hair, outline=outline)
        d.arc([hx - int(44 * sc), hy - hry - int(2 * sc), hx + int(44 * sc), hy - int(26 * sc)], 205, 330, fill=hair_hi, width=max(2, int(5 * sc)))

        # 8. Lip-Sync Mouth (+2f Audio Lead)
        mx = hx + dir_sign * int(9 * sc)
        my = hy + int(44 * sc)
        if is_speaker and rms > 0.16:
            mh = int((5 + min(1.0, rms) * 14) * sc)
            mw = int((12 + min(1.0, rms) * 7) * sc)
            d.rounded_rectangle([mx - mw, my - mh // 2, mx + mw, my + mh], radius=int(8 * sc), fill=(122, 52, 60, 255), outline=outline, width=max(2, int(3 * sc)))
            if rms > 0.50:
                d.line([(mx - mw + int(4 * sc), my - mh // 2 + int(3 * sc)), (mx + mw - int(4 * sc), my - mh // 2 + int(3 * sc))], fill=(245, 242, 238, 225), width=max(2, int(3 * sc)))
        else:
            if expr == "relieved":
                d.arc([mx - int(17 * sc), my - int(7 * sc), mx + int(17 * sc), my + int(11 * sc)], 15, 165, fill=outline, width=max(2, int(3.5 * sc)))
            elif expr in ("hurt", "anxious", "awkward"):
                d.arc([mx - int(14 * sc), my + int(1 * sc), mx + int(14 * sc), my + int(14 * sc)], 195, 345, fill=outline, width=max(2, int(3.5 * sc)))
            else:
                d.line([(mx - int(13 * sc), my + int(2 * sc)), (mx + int(13 * sc), my + int(2 * sc))], fill=outline, width=max(2, int(3.5 * sc)))

    def draw_double_check(d, x: int, y: int, scale: float, color: tuple[int, int, int, int]) -> None:
        """Draw crisp vector double-checkmarks (✓✓) so it never depends on Unicode font glyph support."""
        w = max(2, int(2.6 * scale))
        for dx in (0, int(9 * scale)):
            d.line([
                (x + dx, y + int(7 * scale)),
                (x + dx + int(4 * scale), y + int(12 * scale)),
                (x + dx + int(12 * scale), y + int(2 * scale)),
            ], fill=color, width=w, joint="curve")

    def draw_phone_chat_ui(canvas: Image.Image, chat_cfg: dict[str, Any], frame_idx: int) -> None:
        px0, py0 = int(W * 0.60), int(H * 0.13)
        px1, py1 = int(W * 0.93), int(H * 0.66)

        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([px0 + int(8 * u), py0 + int(12 * u), px1 + int(8 * u), py1 + int(12 * u)], radius=int(26 * u), fill=(0, 0, 0, 135))
        canvas.alpha_composite(sh.filter(ImageFilter.GaussianBlur(radius=max(6, int(14 * u)))))

        d = ImageDraw.Draw(canvas)
        d.rounded_rectangle([px0, py0, px1, py1], radius=int(26 * u), fill=(18, 22, 32, 238), outline=(92, 118, 156, 220), width=max(2, int(3 * u)))

        contact = str(chat_cfg.get("contact", "Kontak"))
        av_x, av_y, av_r = px0 + int(42 * u), py0 + int(36 * u), int(20 * u)
        d.ellipse([av_x - av_r, av_y - av_r, av_x + av_r, av_y + av_r], fill=(64, 96, 134, 255), outline=(140, 174, 214, 200), width=2)
        d.text((av_x - int(7 * u), av_y - int(13 * u)), contact[:1].upper(), font=_font(22), fill=(245, 248, 255, 255))
        d.text((px0 + int(74 * u), py0 + int(22 * u)), contact, font=_font(26), fill=(242, 246, 252, 255))
        d.text((px1 - int(96 * u), py0 + int(26 * u)), str(chat_cfg.get("timestamp", "")), font=_font(20), fill=(154, 168, 192, 230))
        d.line([(px0 + int(16 * u), py0 + int(68 * u)), (px1 - int(16 * u), py0 + int(68 * u))], fill=(58, 70, 92, 190), width=1)

        cur_y = py0 + int(88 * u)
        for idx_m, msg in enumerate(chat_cfg.get("messages", [])[:3]):
            words, lines_w, line_buf = str(msg).split(), [], ""
            for w_tok in words:
                cand = f"{line_buf} {w_tok}".strip()
                if len(cand) > 25 and line_buf:
                    lines_w.append(line_buf)
                    line_buf = w_tok
                else:
                    line_buf = cand
            if line_buf:
                lines_w.append(line_buf)
            bh = int((28 + len(lines_w) * 30) * u)
            bubble_fill = (38, 68, 98, 245) if idx_m == 0 and len(chat_cfg.get("messages", [])) == 1 else (44, 54, 72, 245)
            d.rounded_rectangle([px0 + int(22 * u), cur_y, px1 - int(22 * u), cur_y + bh], radius=int(16 * u), fill=bubble_fill, outline=(96, 126, 162, 170), width=1)
            for li, ltxt in enumerate(lines_w):
                d.text((px0 + int(38 * u), cur_y + int((14 + li * 28) * u)), ltxt, font=_font(22), fill=(245, 248, 255, 255))
            cur_y += bh + int(14 * u)

        if chat_cfg.get("typing_bubble"):
            bx0, by0 = px0 + int(22 * u), cur_y + int(6 * u)
            d.rounded_rectangle([bx0, by0, bx0 + int(124 * u), by0 + int(46 * u)], radius=int(18 * u), fill=(48, 58, 78, 245), outline=(92, 118, 152, 180), width=1)
            for k in range(3):
                bob = math.sin(frame_idx * 0.36 - k * 0.9)
                dy = int(bob * 6 * u)
                alpha_dot = int(140 + 110 * max(0.0, bob))
                dx = bx0 + int((32 + k * 30) * u)
                r_dot = int(6.5 * u)
                d.ellipse([dx - r_dot, by0 + int(23 * u) + dy - r_dot, dx + r_dot, by0 + int(23 * u) + dy + r_dot], fill=(215, 230, 250, alpha_dot))
            d.text((bx0 + int(138 * u), by0 + int(11 * u)), "sedang mengetik...", font=_font(18), fill=(138, 194, 246, 225))
        elif chat_cfg.get("read_receipt"):
            rr = str(chat_cfg["read_receipt"])
            rf = _font(19)
            bbox = d.textbbox((0, 0), rr, font=rf)
            rr_w = bbox[2] - bbox[0]
            tx = px1 - int(28 * u) - rr_w
            ty = cur_y + int(6 * u)
            draw_double_check(d, tx - int(28 * u), ty + int(3 * u), u, (98, 190, 255, 255))
            d.text((tx, ty), rr, font=rf, fill=(134, 198, 252, 245))

    panels_dir = paths["panels_dir"]
    panels_dir.mkdir(parents=True, exist_ok=True)
    shots = tl.get("shots", [])
    title_str = str(sb.get("title", ""))

    for shot_idx, shot in enumerate(shots):
        sid = shot["shot_id"]
        dur = float(shot["duration"])
        total_frames = max(2, int(round(dur * fps)))
        wav_path = paths["audio_dir"] / f"{sid}.wav"
        rms_lead = read_wav_rms_with_lead(wav_path, fps, total_frames, lead_frames=2)

        blocking = shot.get("blocking") or {}
        location = str(blocking.get("location", "kos_room_night"))
        bg_image_rel = str(blocking.get("bg_image", ""))
        bg_grade = str(blocking.get("bg_grade", "original"))
        time_of_day = str(blocking.get("time_of_day", "night"))
        actors = blocking.get("actors") or [{"character_id": "raka", "x": 0.5, "y": 0.68, "scale": 1.0, "facing": "front", "pose": "idle_stand", "expression": shot.get("emotion", "neutral")}]
        has_barrier = bool(blocking.get("foreground_barrier", False))
        speaker = str(shot.get("speaker", ""))
        emotion = str(shot.get("emotion", "neutral"))
        exposure = str(shot.get("exposure", "2s"))
        shot_size = str(shot.get("shot_size", "MCU"))
        atmo = str(shot.get("atmosphere") or sb.get("atmosphere", "subtle_grain"))
        step = exposure_step(exposure) if mode == "final" else max(4, exposure_step(exposure) * 2)
        visual_ui = shot.get("visual_ui") or {}
        motion = str(shot.get("camera_motion", "static"))

        frames_dir = panels_dir / f"{sid}_frames"
        frames_dir.mkdir(parents=True, exist_ok=True)
        for old_p in frames_dir.glob("*.png"):
            old_p.unlink(missing_ok=True)

        render_stride = 4 if mode == "animatic" else 1
        out_idx = 1
        for f in range(0, total_frames, render_stride):
            prog = ease_in_out_cosine(f / max(1, total_frames - 1))
            cam_x = 0.0
            if motion == "pan_right":
                cam_x = (prog - 0.5) * 140.0 * u
            elif motion == "pan_left":
                cam_x = (0.5 - prog) * 140.0 * u
            elif motion == "handheld_subtle":
                cam_x = math.sin(f * 0.25) * 6.0 * u

            if bg_image_rel:
                frame_img = load_asset_bg(bg_image_rel, bg_grade, cam_x, f / max(1, fps), shot_size, atmo)
            else:
                frame_img = draw_bg(location, time_of_day, cam_x, f / max(1, fps), shot_size)

            for actor in actors:
                is_spk = bool(speaker and actor.get("character_id") == speaker)
                draw_grounded_actor(frame_img, actor, f, total_frames, rms_lead[f], is_spk, emotion, step, atmo, time_of_day, bg_grade=bg_grade)

            # Foreground cafe table & props IN FRONT of seated characters (true depth!)
            if location == "cafe_window":
                draw_cafe_foreground_table(frame_img, cam_x)

            # Foreground barrier (1.35x parallax)
            if has_barrier:
                fg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                bx = int(W * 0.51 - cam_x * 1.35)
                ImageDraw.Draw(fg).rectangle([bx - int(16 * u), 0, bx + int(16 * u), H], fill=(16, 16, 22, 160))
                frame_img = Image.alpha_composite(frame_img, fg.filter(ImageFilter.GaussianBlur(radius=max(2, int(4 * u)))))

            if motion in ("push_in_tension", "zoom_in", "zoom_out"):
                zoom_amt = 1.0 + 0.075 * prog if motion in ("push_in_tension", "zoom_in") else 1.075 - 0.075 * prog
                if zoom_amt > 1.001:
                    cw, ch = int(W / zoom_amt), int(H / zoom_amt)
                    cx0, cy0 = (W - cw) // 2, (H - ch) // 2
                    frame_img = frame_img.crop((cx0, cy0, cx0 + cw, cy0 + ch)).resize((W, H), Image.Resampling.LANCZOS)

            if visual_ui.get("phone_chat"):
                draw_phone_chat_ui(frame_img, visual_ui["phone_chat"], f)

            if visual_ui.get("grayscale_contrast"):
                sat = max(0.12, 0.85 - 0.73 * ease_out_cubic(min(1.0, prog * 1.4)))
                bright = max(0.78, 1.0 - 0.20 * prog)
                rgb = ImageEnhance.Color(frame_img.convert("RGB")).enhance(sat)
                rgb = ImageEnhance.Brightness(rgb).enhance(bright)
                frame_img = rgb.convert("RGBA")

            if visual_ui.get("impact_frame") and f in (2, 3):
                arr = np.array(frame_img.convert("RGB"), dtype=np.uint8)
                frame_img = Image.fromarray(255 - arr, "RGB").convert("RGBA")

            if shot_idx == 0 and title_str and f < int(2.4 * fps) and mode == "final":
                t_sec_now = f / max(1, fps)
                alpha_t = min(1.0, t_sec_now / 0.35) * min(1.0, max(0.0, (2.35 - t_sec_now) / 0.45))
                if alpha_t > 0.03:
                    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                    od = ImageDraw.Draw(ov)
                    od.text((int(W * 0.06), int(H * 0.08)), title_str.upper(), font=_font(44), fill=(246, 244, 238, int(240 * alpha_t)))
                    od.line([(int(W * 0.06), int(H * 0.145)), (int(W * 0.24), int(H * 0.145))], fill=(142, 196, 245, int(205 * alpha_t)), width=max(2, int(3 * u)))
                    od.text((int(W * 0.06), int(H * 0.16)), "CERITA PENDEK 2D", font=_font(20), fill=(186, 200, 220, int(200 * alpha_t)))
                    frame_img = Image.alpha_composite(frame_img, ov)

            if visual_ui.get("keyword_callout"):
                d_kw = ImageDraw.Draw(frame_img)
                kw = str(visual_ui["keyword_callout"])
                kf = _font(56)
                bbox = d_kw.textbbox((0, 0), kw, font=kf)
                kw_w = bbox[2] - bbox[0]
                kx, ky = (W - kw_w) // 2, int(H * 0.11)
                for ox in (-3, 0, 3):
                    for oy in (-3, 0, 3):
                        if ox or oy:
                            d_kw.text((kx + ox, ky + oy), kw, font=kf, fill=(14, 16, 24, 240))
                d_kw.text((kx, ky), kw, font=kf, fill=(248, 246, 240, 255))

            if mode == "animatic":
                d_sl = ImageDraw.Draw(frame_img)
                slate = f"ANIMATIC | {sid} | {shot.get('beat_type', '-')} | exp:{exposure} | f:{f:03d}/{total_frames:03d}"
                d_sl.rectangle([0, 0, W, int(34 * u) + 12], fill=(10, 12, 18, 205))
                d_sl.text((12, 8), slate, font=_font(22), fill=(235, 220, 160, 255))

            out_fp = frames_dir / f"frame_{out_idx:04d}.png"
            frame_img.convert("RGB").save(out_fp, compress_level=3)
            if out_idx == 1:
                frame_img.convert("RGB").save(panels_dir / f"{sid}.png", compress_level=3)
            out_idx += 1

        meta = {
            "fps": max(1, fps // render_stride),
            "source_fps": fps,
            "mode": mode,
            "exposure": exposure,
            "frame_count": out_idx - 1,
        }
        (frames_dir / "frames_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        logger.info("Animated %s (%s, %d frames @ %dfps, exp=%s)", sid, mode, out_idx - 1, meta["fps"], exposure)

    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Reusable 24fps Cinematic 2D Multi-Layer Animator")
    parser.add_argument("--project", required=True, help="Storyboard project_id")
    parser.add_argument("--mode", default="final", choices=["animatic", "final"])
    parser.add_argument("--fps", type=int, default=None)
    parser.add_argument("--_in-venv", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()

    if not args._in_venv:
        rc = _render_with_pil_env(args.project, args.mode, args.fps)
        if rc != -1:
            return rc

    return render_project_frames(args.project, mode=args.mode, force_fps=args.fps)


if __name__ == "__main__":
    raise SystemExit(main())
