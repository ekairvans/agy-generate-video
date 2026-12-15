#!/usr/bin/env python3
"""Generate feathered edge masks, opening title badge, and audio-aligned word-highlighted caption PNGs."""

from __future__ import annotations

import argparse
import json
import math
import struct
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def make_vertical_feather_mask(width: int, height: int, out_path: Path, fade_frac: float = 0.12) -> None:
    """Create a grayscale mask that softly feathers top and bottom edges to black."""
    fade_px = max(1, int(round(height * fade_frac)))
    col = Image.new("L", (1, height), 255)
    px = col.load()
    for y in range(fade_px):
        t = y / fade_px
        alpha = int(round(255 * 0.5 * (1.0 - math.cos(math.pi * t))))
        px[0, y] = alpha
        px[0, height - 1 - y] = alpha
    mask = col.resize((width, height), Image.Resampling.BILINEAR)
    mask.save(out_path)


def wrap_words(words: list[str], font: ImageFont.ImageFont, max_width: int, space_w: int) -> list[list[tuple[int, str]]]:
    """Wrap indexed words into lines that fit within max_width."""
    lines: list[list[tuple[int, str]]] = []
    cur_line: list[tuple[int, str]] = []
    cur_w = 0
    for idx, w in enumerate(words):
        bbox = font.getbbox(w)
        ww = bbox[2] - bbox[0]
        needed = ww if not cur_line else cur_w + space_w + ww
        if cur_line and needed > max_width:
            lines.append(cur_line)
            cur_line = [(idx, w)]
            cur_w = ww
        else:
            cur_line.append((idx, w))
            cur_w = needed
    if cur_line:
        lines.append(cur_line)
    return lines


def wav_active_span(wav_path: Path, default_start: float, default_dur: float) -> tuple[float, float]:
    """Return (active_start_offset, active_end_offset) within a shot WAV using RMS envelope."""
    if not wav_path.exists():
        return (0.14, max(0.35, default_dur - 0.18))
    try:
        with wave.open(str(wav_path), "rb") as wf:
            n_ch = wf.getnchannels()
            sw = wf.getsampwidth()
            sr = wf.getframerate()
            n_frames = wf.getnframes()
            raw = wf.readframes(n_frames)
        if sw != 2 or n_frames == 0:
            return (0.14, max(0.35, default_dur - 0.18))
        samples = struct.unpack(f"<{n_frames * n_ch}h", raw)
        mono = samples[::n_ch] if n_ch > 1 else samples
        win = max(1, int(sr * 0.03))  # 30ms windows
        rms_vals = []
        for i in range(0, len(mono), win):
            chunk = mono[i : i + win]
            rms = math.sqrt(sum(s * s for s in chunk) / len(chunk))
            rms_vals.append(rms)
        peak = max(rms_vals, default=0.0)
        if peak < 150.0:
            return (0.14, max(0.35, default_dur - 0.18))
        thresh = peak * 0.08
        active_idx = [i for i, v in enumerate(rms_vals) if v >= thresh]
        if not active_idx:
            return (0.14, max(0.35, default_dur - 0.18))
        t0 = active_idx[0] * 0.03
        t1 = min(default_dur - 0.05, (active_idx[-1] + 1) * 0.03)
        if t1 - t0 < 0.25:
            return (0.14, max(0.35, default_dur - 0.18))
        return (t0, t1)
    except Exception:
        return (0.14, max(0.35, default_dur - 0.18))


def compute_word_timings(words: list[str], speak_start: float, speak_end: float) -> list[tuple[float, float]]:
    """Weight word durations by syllable/character length and punctuation pauses."""
    weights: list[float] = []
    for w in words:
        clean_len = max(2, len(w.strip(".,!?;:\"'")))
        pause_bonus = 2.5 if w.endswith(("...", ".", "!", "?")) else (1.4 if w.endswith((",", ";", ":")) else 0.0)
        weights.append(clean_len + pause_bonus)
    total_w = sum(weights) or 1.0
    span = max(0.25, speak_end - speak_start)
    timings: list[tuple[float, float]] = []
    cur = speak_start
    for wt in weights:
        dur = span * (wt / total_w)
        timings.append((cur, cur + dur))
        cur += dur
    return timings


def render_title_badge(title: str, width: int, out_path: Path) -> None:
    """Render a sleek top title pill PNG (width x 160 RGBA)."""
    h = 160
    img = Image.new("RGBA", (width, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=28)
    label = title.upper()
    bbox = font.getbbox(label)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = 34, 16
    box_w = min(width - 80, tw + pad_x * 2)
    box_h = th + pad_y * 2
    x0 = (width - box_w) // 2
    y0 = (h - box_h) // 2

    draw.rounded_rectangle(
        [x0, y0, x0 + box_w, y0 + box_h],
        radius=box_h // 2,
        fill=(9, 14, 28, 205),
        outline=(255, 216, 107, 175),
        width=2,
    )
    draw.text(
        (x0 + (box_w - tw) // 2 - bbox[0], y0 + (box_h - th) // 2 - bbox[1]),
        label,
        font=font,
        fill=(255, 232, 158, 255),
    )
    img.save(out_path)


def render_caption_card(
    words: list[str],
    active_idx: int,
    width: int,
    out_path: Path,
) -> None:
    """Render a fixed-width, bottom-consistent caption card with active word highlighted in gold."""
    font = ImageFont.load_default(size=40)
    space_w = 12
    box_w = int(width * 0.86)
    max_text_w = box_w - 64
    lines = wrap_words(words, font, max_text_w, space_w)
    line_h = 52
    pad_y = 22

    # Fixed 2-line height so caption box never jumps vertically between shots
    fixed_lines = max(2, len(lines))
    box_h = fixed_lines * line_h + pad_y * 2
    card_h = box_h + 24

    img = Image.new("RGBA", (width, card_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    x0 = (width - box_w) // 2
    y0 = 12
    draw.rounded_rectangle(
        [x0, y0, x0 + box_w, y0 + box_h],
        radius=26,
        fill=(8, 12, 24, 214),
        outline=(255, 216, 107, 140),
        width=2,
    )

    line_widths = [
        sum((font.getbbox(w)[2] - font.getbbox(w)[0]) for _, w in line) + space_w * max(0, len(line) - 1)
        for line in lines
    ]
    total_text_h = len(lines) * line_h
    start_y = y0 + (box_h - total_text_h) // 2

    for li, line in enumerate(lines):
        lw = line_widths[li]
        cx = (width - lw) // 2
        cy = start_y + li * line_h
        for idx, word in line:
            wb = font.getbbox(word)
            ww = wb[2] - wb[0]
            if idx == active_idx:
                color = (255, 216, 107, 255)
            elif idx < active_idx:
                color = (248, 250, 252, 255)
            else:
                color = (210, 220, 235, 200)
            draw.text((cx - wb[0] + 2, cy - wb[1] + 2), word, font=font, fill=(0, 0, 0, 195))
            draw.text((cx - wb[0], cy - wb[1]), word, font=font, fill=color)
            cx += ww + space_w

    img.save(out_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate overlay PNGs for storyboard rendering")
    parser.add_argument("--timeline", required=True, help="Path to resolved_timeline.json or storyboard.json")
    parser.add_argument("--out-dir", required=True, help="Directory to write overlay PNGs and manifest")
    parser.add_argument("--audio-dir", default=None, help="Optional audio dir containing shot_XX.wav for word timing")
    parser.add_argument("--width", type=int, default=1080)
    parser.add_argument("--height", type=int, default=1920)
    parser.add_argument("--fg-size", type=int, default=1080, help="Square foreground size for feather mask")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    data = json.loads(Path(args.timeline).read_text(encoding="utf-8"))
    audio_dir = Path(args.audio_dir) if args.audio_dir else None

    mask_path = out_dir / "feather_mask.png"
    make_vertical_feather_mask(args.fg_size, args.fg_size, mask_path)

    overlays: list[dict] = []
    title = data.get("title", "").strip()
    if title:
        title_path = out_dir / "title_badge.png"
        render_title_badge(title, args.width, title_path)
        overlays.append({
            "kind": "title",
            "path": str(title_path),
            "start": 0.12,
            "end": 2.35,
            "y": 100,
        })

    cap_y = int(round(args.height * 0.72))
    for shot in data.get("shots", []):
        dialogue = (shot.get("dialogue") or "").strip()
        if not dialogue:
            continue
        words = dialogue.split()
        s_start = float(shot["start_sec"])
        s_dur = float(shot["duration"])

        wav_path = (audio_dir / f"{shot['shot_id']}.wav") if audio_dir else Path("__none__")
        a0, a1 = wav_active_span(wav_path, 0.14, s_dur)
        w_timings = compute_word_timings(words, s_start + a0, s_start + a1)

        for k, (t0, t1) in enumerate(w_timings):
            if k == len(w_timings) - 1:
                t1 = s_start + s_dur - 0.04
            cap_path = out_dir / f"cap_{shot['shot_id']}_{k}.png"
            render_caption_card(words, k, args.width, cap_path)
            overlays.append({
                "kind": "caption",
                "path": str(cap_path),
                "start": round(t0, 3),
                "end": round(t1, 3),
                "y": cap_y,
            })

    manifest_path = out_dir / "overlays_manifest.json"
    manifest_path.write_text(
        json.dumps({"mask_path": str(mask_path), "overlays": overlays}, indent=2),
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
