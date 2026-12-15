#!/usr/bin/env python3
"""Multi-layer 30fps character & environment animator for 'Petualangan Lentera Kecil'.

Every element (sky, parallax trees, lantern glow, Lumi the firefly, Raka's body/arms/legs/eyes/mouth)
is drawn and animated independently per frame at 30fps, driven by speech RMS and continuous time.
"""

from __future__ import annotations

import json
import math
import random
import struct
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

S = 1080
FPS = 30
PROJ = Path(__file__).resolve().parent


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
    if peak < 150.0:
        return [0.0] * total_frames
    return [min(1.0, v / (peak * 0.7)) for v in vals]


def blink_amount(t: float, blink_times: list[float]) -> float:
    for bt in blink_times:
        dt = t - bt
        if 0.0 <= dt <= 0.18:
            return math.sin(math.pi * (dt / 0.18))
    return 0.0


def draw_raka(
    img: Image.Image,
    cx: float,
    cy: float,
    scale: float,
    t: float,
    speech: float,
    blink: float,
    walk_phase: float = 0.0,
    arm_raise: float = 0.0,
    lantern_lit: float = 0.0,
    look_dx: float = 0.0,
    look_dy: float = 0.0,
    smile: bool = True,
) -> tuple[float, float]:
    """Draw articulated Raka character; returns lantern center (lx, ly)."""
    d = ImageDraw.Draw(img)
    sc = scale
    bob = (-4.0 * speech + 3.0 * abs(math.sin(walk_phase))) * sc if walk_phase > 0 else (-3.5 * speech + 2.0 * math.sin(t * 2.0)) * sc
    bx, by = cx, cy + bob

    def p(x: float, y: float) -> tuple[float, float]:
        return (bx + x * sc, by + y * sc)

    # Legs (walking stride when walk_phase > 0)
    if sc < 1.25:
        stride = 26 * math.sin(walk_phase) if walk_phase > 0 else 0.0
        for side, st in ((-22, stride), (22, -stride)):
            lx0, ly0 = p(side - 14, 130)
            lx1, ly1 = p(side + 14 + st * 0.4, 235)
            d.line([(lx0 + 14 * sc, ly0), (lx1, ly1)], fill=(32, 42, 68, 255), width=max(4, int(28 * sc)))
            d.ellipse([lx1 - 18 * sc, ly1 - 8 * sc, lx1 + 22 * sc, ly1 + 14 * sc], fill=(168, 52, 48, 255))

    # Torso (navy hoodie)
    tl, tt = p(-68, 18)
    tr, tb = p(68, 148)
    d.rounded_rectangle([tl, tt, tr, tb], radius=int(36 * sc), fill=(38, 62, 104, 255), outline=(22, 34, 58, 255), width=max(2, int(4 * sc)))
    d.polygon([p(-26, 20), p(26, 20), p(0, 95)], fill=(242, 244, 248, 255))

    # Left arm (hanging/swinging)
    swing = -18 * math.sin(walk_phase) if walk_phase > 0 else 4 * math.sin(t * 1.6)
    ax0, ay0 = p(-58, 36)
    ax1, ay1 = p(-84 + swing, 128)
    d.line([(ax0, ay0), (ax1, ay1)], fill=(34, 56, 94, 255), width=max(4, int(24 * sc)))
    d.ellipse([ax1 - 14 * sc, ay1 - 14 * sc, ax1 + 14 * sc, ay1 + 14 * sc], fill=(246, 202, 168, 255))

    # Right arm (holding lantern, raises with arm_raise 0..1)
    rax0, ray0 = p(58, 36)
    hand_x = 92 + 12 * arm_raise
    hand_y = 112 - 95 * arm_raise
    rax1, ray1 = p(hand_x, hand_y)
    d.line([(rax0, ray0), (rax1, ray1)], fill=(38, 62, 104, 255), width=max(4, int(24 * sc)))
    d.ellipse([rax1 - 14 * sc, ray1 - 14 * sc, rax1 + 14 * sc, ray1 + 14 * sc], fill=(246, 202, 168, 255))

    # Lantern hanging from right hand
    lx, ly = rax1, ray1 + 42 * sc
    d.line([(rax1, ray1), (lx, ly - 18 * sc)], fill=(180, 150, 90, 255), width=max(2, int(3 * sc)))
    if lantern_lit > 0.05:
        glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        for r_g, a_g in [(210 * lantern_lit, 55), (120 * lantern_lit, 95), (55 * lantern_lit, 155)]:
            rad = r_g * sc
            gd.ellipse([lx - rad, ly - rad, lx + rad, ly + rad], fill=(255, 220, 120, int(a_g)))
        img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(radius=24)))
    l_fill = (255, 236, 155, 255) if lantern_lit > 0.2 else (75, 92, 118, 220)
    d.rounded_rectangle([lx - 18 * sc, ly - 20 * sc, lx + 18 * sc, ly + 22 * sc], radius=int(6 * sc), fill=l_fill, outline=(120, 92, 54, 255), width=max(2, int(3 * sc)))

    # Neck & Head
    nl, nt = p(-18, -14)
    nr, nb = p(18, 26)
    d.rounded_rectangle([nl, nt, nr, nb], radius=int(10 * sc), fill=(235, 186, 150, 255))
    hl, ht = p(-78, -148)
    hr, hb = p(78, 8)
    d.ellipse([hl, ht, hr, hb], fill=(250, 208, 176, 255), outline=(115, 74, 52, 255), width=max(2, int(4 * sc)))

    # Cheek blush
    for sx in (-46, 46):
        cl, ct = p(sx - 15, -52)
        cr, cb = p(sx + 15, -36)
        d.ellipse([cl, ct, cr, cb], fill=(244, 146, 136, 105))

    # Spiky hair
    hair = [
        p(-80, -88), p(-86, -135), p(-60, -172), p(-18, -190), p(25, -186),
        p(68, -162), p(84, -122), p(78, -86), p(56, -122), p(30, -108),
        p(4, -132), p(-24, -106), p(-52, -128),
    ]
    d.polygon(hair, fill=(90, 54, 34, 255), outline=(56, 32, 18, 255))

    # Eyebrows
    blift = -5 * speech
    for sx in (-34, 34):
        el, et = p(sx - 18, -106 + blift)
        er, eb = p(sx + 18, -90 + blift)
        d.arc([el, et, er, eb], 195, 345, fill=(56, 32, 18, 255), width=max(2, int(4 * sc)))

    # Eyes (blink + pupil tracking)
    for sx in (-34, 34):
        ex, ey = p(sx, -76)
        er = 18 * sc
        if blink > 0.55:
            d.arc([ex - er, ey - er * 0.4, ex + er, ey + er * 0.6], 10, 170, fill=(46, 26, 16, 255), width=max(2, int(4 * sc)))
        else:
            d.ellipse([ex - er, ey - er, ex + er, ey + er], fill=(255, 255, 255, 255), outline=(46, 26, 16, 255), width=max(2, int(3 * sc)))
            px, py = ex + look_dx * 5 * sc, ey + look_dy * 5 * sc
            pr = 10 * sc
            d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(78, 46, 26, 255))
            d.ellipse([px - pr * 0.5, py - pr * 0.5, px + pr * 0.5, py + pr * 0.5], fill=(20, 14, 10, 255))
            d.ellipse([px - pr * 0.6, py - pr * 0.7, px - pr * 0.1, py - pr * 0.2], fill=(255, 255, 255, 255))

    # Mouth (speech-synced)
    mx, my = p(0, -32)
    if speech > 0.35:
        d.ellipse([mx - 18 * sc, my - 8 * sc, mx + 18 * sc, my + 14 * sc], fill=(122, 34, 44, 255), outline=(78, 26, 30, 255), width=max(1, int(2 * sc)))
        d.chord([mx - 12 * sc, my + 2 * sc, mx + 12 * sc, my + 14 * sc], 0, 180, fill=(228, 114, 118, 255))
    elif speech > 0.12:
        d.ellipse([mx - 14 * sc, my - 4 * sc, mx + 14 * sc, my + 9 * sc], fill=(134, 42, 50, 255))
    else:
        if smile:
            d.arc([mx - 16 * sc, my - 8 * sc, mx + 16 * sc, my + 8 * sc], 15, 165, fill=(108, 48, 44, 255), width=max(2, int(3 * sc)))
        else:
            d.line([p(-10, -32), p(10, -32)], fill=(108, 48, 44, 255), width=max(2, int(3 * sc)))

    return (lx, ly)


def draw_lumi(img: Image.Image, x: float, y: float, t: float, scale: float = 1.0) -> None:
    """Draw animated golden-cyan firefly companion Lumi with flapping wings."""
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    pulse = 1.0 + 0.14 * math.sin(t * 7.0)
    for r, a in [(95 * scale * pulse, 45), (52 * scale * pulse, 95), (24 * scale, 180)]:
        gd.ellipse([x - r, y - r, x + r, y + r], fill=(255, 232, 130, a))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(radius=14)))

    d = ImageDraw.Draw(img)
    wing_y = 14 * scale * math.sin(t * 42.0)
    d.ellipse([x - 24 * scale, y - 14 * scale - abs(wing_y), x - 2 * scale, y + 4 * scale], fill=(175, 242, 255, 185))
    d.ellipse([x + 2 * scale, y - 14 * scale - abs(wing_y), x + 24 * scale, y + 4 * scale], fill=(175, 242, 255, 185))
    d.ellipse([x - 10 * scale, y - 10 * scale, x + 10 * scale, y + 10 * scale], fill=(255, 245, 185, 255))


def draw_forest_bg(t: float, lit_level: float, cam_x: float, tree_lit_progress: float = 1.0, mist_alpha: float = 0.0) -> Image.Image:
    """Draw multi-layer parallax night/enchanted forest with creeping mist and sequential tree lanterns."""
    y_grad = np.linspace(0.0, 1.0, S, dtype=np.float32)[:, None, None]
    top = np.array([10 + 18 * lit_level, 16 + 20 * lit_level, 38 + 18 * lit_level], dtype=np.float32)
    bot = np.array([22 + 44 * lit_level, 34 + 38 * lit_level, 62 + 20 * lit_level], dtype=np.float32)
    bg = np.broadcast_to(top * (1.0 - y_grad) + bot * y_grad, (S, S, 3)).astype(np.uint8)
    img = Image.fromarray(bg, "RGB").convert("RGBA")

    # Full moon cool blue-silver halo at top-right
    mx, my = 820 - cam_x * 0.15, 205
    moon_halo = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    mhd = ImageDraw.Draw(moon_halo)
    mhd.ellipse([mx - 150, my - 150, mx + 150, my + 150], fill=(175, 205, 245, 42))
    img.alpha_composite(moon_halo.filter(ImageFilter.GaussianBlur(radius=32)))

    d = ImageDraw.Draw(img)
    d.ellipse([mx - 56, my - 56, mx + 56, my + 56], fill=(245, 248, 255, 230))

    # Parallax pine tree silhouettes + sequential tree lanterns
    tree_xs = list(range(-120, S + 160, 130))
    for layer, speed, base_y, shade in [(0, 0.25, 650, (16, 26, 44, 210)), (1, 0.55, 740, (10, 18, 32, 240))]:
        for ti, tx in enumerate(tree_xs):
            px = tx - cam_x * speed
            th = 240 + ((tx * 17) % 90)
            d.polygon([(px, base_y - th), (px - 68, base_y), (px + 68, base_y)], fill=shade)
            if lit_level > 0.25 and layer == 1 and (ti % 2 == 0):
                thresh = (ti / max(1, len(tree_xs) - 1)) * 0.85
                local_lit = max(0.0, min(1.0, (tree_lit_progress - thresh) * 4.5)) * lit_level
                if local_lit > 0.05:
                    lx, ly = px + 22, base_y - th * 0.45
                    lg = Image.new("RGBA", (S, S), (0, 0, 0, 0))
                    ImageDraw.Draw(lg).ellipse([lx - 44, ly - 44, lx + 44, ly + 44], fill=(255, 215, 110, int(115 * local_lit)))
                    img.alpha_composite(lg.filter(ImageFilter.GaussianBlur(radius=14)))
                    d = ImageDraw.Draw(img)
                    d.ellipse([lx - 13, ly - 13, lx + 13, ly + 13], fill=(255, 232, 145, int(245 * local_lit)))

    # Damp forest floor + subtle dirt path
    d.rectangle([0, 740, S, S], fill=(14, 20, 32, 255))
    d.polygon([(0, 825), (S, 805), (S, 920), (0, 955)], fill=(24, 30, 44, 195))

    # Low-creeping ground mist in Scene 1
    if mist_alpha > 0.02:
        mist = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        md = ImageDraw.Draw(mist)
        for k in range(5):
            mx_c = ((k * 290 + t * 38) % (S + 420)) - 210
            my_c = 710 + (k % 3) * 48
            md.ellipse([mx_c - 220, my_c - 38, mx_c + 220, my_c + 38], fill=(165, 195, 225, int(52 * mist_alpha)))
        img.alpha_composite(mist.filter(ImageFilter.GaussianBlur(radius=28)))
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

    rng = random.Random(100 + idx)
    blink_times = [rng.uniform(0.6, 1.3), rng.uniform(2.0, 2.8)]
    motes = [(rng.uniform(40, S - 40), rng.uniform(120, S - 140), rng.uniform(25, 65), rng.uniform(0, 6.28)) for _ in range(26)]

    for f in range(total_frames):
        t = f / FPS
        prog = f / max(1, total_frames - 1)
        e = rms[f]
        blink = blink_amount(t, blink_times)

        lit_level = 0.05 if idx < 3 else (0.12 + 0.18 * prog if idx == 3 else (0.25 + 0.65 * prog if idx == 4 else 0.92))
        tree_lit_prog = 1.0 if idx >= 6 else (prog if idx == 5 else (0.35 * prog if idx == 4 else 0.0))
        mist_alpha = 1.0 if idx < 2 else (0.65 if idx == 2 else 0.0)
        cam_x = prog * 65.0 * (1 if idx % 2 == 0 else -1)
        img = draw_forest_bg(t, lit_level, cam_x, tree_lit_progress=tree_lit_prog, mist_alpha=mist_alpha)

        if idx == 0:
            # Shot 1: Raka walking across dark forest path
            rx = 320 + 260 * prog
            draw_raka(img, rx, 560, 1.15, t, e, blink, walk_phase=t * 7.5, lantern_lit=0.1, look_dx=0.6)
        elif idx == 1:
            # Shot 2: Raka leaning near glowing crystal lantern on stump
            draw_raka(img, 410, 565, 1.35, t, e, blink, lantern_lit=0.35, look_dx=0.8, look_dy=0.3, smile=False)
        elif idx == 2:
            # Shot 3: Lumi flies in toward Raka
            draw_raka(img, 360, 570, 1.30, t, e, blink, arm_raise=0.25, lantern_lit=0.3, look_dx=1.0, look_dy=-0.2)
            draw_lumi(img, 820 - 220 * prog, 420 + 28 * math.sin(t * 5.0), t, 1.2)
        elif idx == 3:
            # Shot 4: Close-up Raka talking to Lumi
            draw_raka(img, 420, 650, 1.95, t, e, blink, arm_raise=0.35, lantern_lit=0.4, look_dx=0.8)
            draw_lumi(img, 760 + 18 * math.sin(t * 4.0), 470 + 22 * math.cos(t * 3.5), t, 1.35)
        elif idx == 4:
            # Shot 5: Lumi enters lantern -> soft golden burst!
            lx, ly = draw_raka(img, 430, 580, 1.40, t, e, blink, arm_raise=0.6 + 0.3 * prog, lantern_lit=0.3 + 0.7 * prog)
            lumi_x = (760 * (1 - prog)) + lx * prog
            lumi_y = (420 * (1 - prog)) + ly * prog
            draw_lumi(img, lumi_x, lumi_y, t, max(0.4, 1.2 * (1 - 0.6 * prog)))
            if prog > 0.45:
                burst = Image.new("RGBA", (S, S), (0, 0, 0, 0))
                b_r = int(120 + 480 * ((prog - 0.45) / 0.55))
                b_a = int(95 * (1.0 - (prog - 0.45) / 0.65))
                ImageDraw.Draw(burst).ellipse([lx - b_r, ly - b_r, lx + b_r, ly + b_r], fill=(255, 224, 130, max(0, b_a)))
                img.alpha_composite(burst.filter(ImageFilter.GaussianBlur(radius=36)))
        elif idx == 5:
            # Shot 6: Raka raises lantern high, forest lights up
            draw_raka(img, 500, 610, 1.45, t, e, blink, arm_raise=0.85 + 0.15 * math.sin(t * 2.5), lantern_lit=1.0, look_dy=-0.4)
        elif idx == 6:
            # Shot 7: Raka & Lumi overlooking glowing valley
            draw_raka(img, 440, 585, 1.32, t, e, blink, arm_raise=0.4, lantern_lit=0.95, look_dx=0.5)
            draw_lumi(img, 580 + 25 * math.sin(t * 3.0), 460 + 18 * math.cos(t * 4.0), t, 1.1)
        else:
            # Shot 8: Warm close-up ending with Lumi on shoulder
            draw_raka(img, 470, 665, 2.05, t, e, blink, arm_raise=0.25, lantern_lit=0.95, look_dx=0.2)
            draw_lumi(img, 635 + 10 * math.sin(t * 3.5), 575 + 12 * math.cos(t * 4.2), t, 1.25)

        # Floating fireflies / glowing dust
        fd = ImageDraw.Draw(img)
        for mx0, my0, spd, mp in motes:
            py = (my0 - t * spd) % (S - 120) + 60
            px = (mx0 + 18 * math.sin(t * 1.8 + mp)) % S
            a = int((90 + 130 * (0.5 + 0.5 * math.sin(t * 3.5 + mp))) * (0.4 + 0.6 * lit_level))
            fd.ellipse([px - 4, py - 4, px + 4, py + 4], fill=(255, 230, 135, a))

        out_fp = frames_dir / f"frame_{f:03d}.png"
        img.convert("RGB").save(out_fp, quality=92)
        if f == 0:
            img.convert("RGB").save(PROJ / "panels" / f"{sid}.png", quality=95)

    print(f"Animated {sid}: {total_frames} multi-layer 30fps frames")


def main() -> int:
    tl = json.loads((PROJ / "resolved_timeline.json").read_text(encoding="utf-8"))
    for idx, shot in enumerate(tl["shots"]):
        render_shot(shot, idx)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
