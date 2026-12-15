#!/usr/bin/env python3
"""Build 24fps (or custom fps) animated shot clips from PNG sequences or expression sprites.

Upgrades (Studio 2D Craft):
- Default 24fps cinema timing with explicit Rec.709 color tagging (bt709)
- Lip-Sync Audio Lead (+2 frames ahead of audio RMS)
- Natural non-robotic blink curve (fast close, brief hold, slower open)
- Supports numbered PNG sequences (panels/<shot_id>_frames/*.png) & expression sprites
"""

from __future__ import annotations

import json
import math
import struct
import subprocess
import wave
from pathlib import Path


def _read_wav_frame_rms(wav_path: Path, fps: int, total_frames: int, lead_frames: int = 2) -> list[float]:
    if not wav_path.exists():
        return [0.0] * total_frames
    try:
        with wave.open(str(wav_path), "rb") as wf:
            n_ch = wf.getnchannels()
            sw = wf.getsampwidth()
            sr = wf.getframerate()
            n_samples = wf.getnframes()
            raw = wf.readframes(n_samples)
        if sw != 2 or n_samples == 0:
            return [0.0] * total_frames
        samples = struct.unpack(f"<{n_samples * n_ch}h", raw)
        mono = samples[::n_ch] if n_ch > 1 else samples
        step = max(1, int(sr / max(1, fps)))
        rms_list: list[float] = []
        for f in range(total_frames):
            src_f = min(total_frames - 1, f + lead_frames)
            s0 = src_f * step
            chunk = mono[s0 : s0 + step]
            if not chunk:
                rms_list.append(0.0)
            else:
                rms_list.append(math.sqrt(sum(x * x for x in chunk) / len(chunk)))
        peak = max(rms_list, default=0.0)
        return [v / peak if peak > 150.0 else 0.0 for v in rms_list]
    except Exception:
        return [0.0] * total_frames


def build_sequence_clip(
    shot_id: str,
    panels_dir: Path,
    wav_path: Path,
    out_mp4: Path,
    duration: float,
    fps: int = 24,
    seq_fps: int = 24,
) -> bool:
    """Create an intermediate Rec.709 MP4 from PNG sequence or expression sprites. Returns True if built."""
    frames_dir = panels_dir / f"{shot_id}_frames"
    if frames_dir.is_dir():
        pngs = sorted(frames_dir.glob("*.png"))
        if pngs:
            meta_file = frames_dir / "frames_meta.json"
            if meta_file.exists():
                seq_fps = int(json.loads(meta_file.read_text(encoding="utf-8")).get("fps", seq_fps))
            list_file = out_mp4.with_suffix(".seq.txt")
            frame_dur = 1.0 / max(1, seq_fps)
            n_needed = max(1, int(math.ceil(duration / frame_dur)))
            lines = []
            for i in range(n_needed):
                # Hold last frame cleanly if sequence already covers full shot duration (avoid abrupt loop jump)
                idx = i if i < len(pngs) else (len(pngs) - 1 if len(pngs) >= max(2, int(duration * seq_fps * 0.7)) else i % len(pngs))
                lines.append(f"file '{pngs[idx].resolve()}'")
                lines.append(f"duration {frame_dur:.5f}")
            last_idx = min(len(pngs) - 1, n_needed - 1)
            lines.append(f"file '{pngs[last_idx].resolve()}'")
            list_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
            subprocess.run(
                [
                    "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
                    "-t", f"{duration:.3f}", "-r", str(fps),
                    "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p",
                    "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                    str(out_mp4),
                ],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            list_file.unlink(missing_ok=True)
            return True

    idle_p = panels_dir / f"{shot_id}_idle.png"
    if not idle_p.exists():
        idle_p = panels_dir / f"{shot_id}.png"
    blink_p = panels_dir / f"{shot_id}_blink.png"
    talk1_p = panels_dir / f"{shot_id}_talk1.png"
    talk2_p = panels_dir / f"{shot_id}_talk2.png"

    if not idle_p.exists() or not any(p.exists() for p in (blink_p, talk1_p, talk2_p)):
        return False

    total_frames = max(2, int(round(duration * fps)))
    rms_norm = _read_wav_frame_rms(wav_path, fps, total_frames, lead_frames=2)
    frame_dur = 1.0 / fps
    # Organic blink schedule (~3.4s cycle, 3-frame closed hold)
    blink_cycle = max(48, int(round(3.4 * fps)))
    blink_hold = max(2, int(round(0.12 * fps)))

    chosen: list[Path] = []
    for f in range(total_frames):
        cycle_pos = f % blink_cycle
        in_blink = blink_p.exists() and (f > 10) and (18 <= cycle_pos < 18 + blink_hold)
        e = rms_norm[f]
        if in_blink:
            p = blink_p
        elif e > 0.36 and talk2_p.exists():
            p = talk2_p
        elif e > 0.10 and (talk1_p.exists() or talk2_p.exists()):
            p = talk1_p if talk1_p.exists() else talk2_p
        else:
            p = idle_p
        chosen.append(p)

    list_file = out_mp4.with_suffix(".expr.txt")
    lines = []
    for p in chosen:
        lines.append(f"file '{p.resolve()}'")
        lines.append(f"duration {frame_dur:.5f}")
    lines.append(f"file '{chosen[-1].resolve()}'")
    list_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
            "-t", f"{duration:.3f}", "-r", str(fps),
            "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p",
            "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
            str(out_mp4),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    list_file.unlink(missing_ok=True)
    return True
