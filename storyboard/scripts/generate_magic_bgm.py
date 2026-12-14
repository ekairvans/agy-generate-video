#!/usr/bin/env python3
"""Generate a warm, magical fantasy BGM track (celesta/harp + soft pad) for storyboard animatics."""

from __future__ import annotations

import argparse
import wave
from pathlib import Path

import numpy as np


def note_freq(midi: int) -> float:
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def synthesize_magic_bgm(out_path: Path, duration: float = 20.0, sr: int = 48000) -> None:
    n_samples = int(duration * sr)
    t = np.linspace(0.0, duration, n_samples, endpoint=False)
    left = np.zeros(n_samples, dtype=np.float64)
    right = np.zeros(n_samples, dtype=np.float64)

    # Warm fantasy progression: Cmaj7 -> Fmaj7 -> G6 -> Am7 (5s each)
    chords = [
        (0.0, 5.0, [48, 60, 64, 67, 71]),  # Cmaj7
        (5.0, 5.0, [53, 60, 65, 69, 72]),  # Fmaj7
        (10.0, 5.0, [55, 62, 67, 71, 74]), # G6
        (15.0, 5.0, [57, 64, 67, 72, 76]), # Am7
    ]

    # 1. Soft warm ambient pad
    for start_s, dur_s, notes in chords:
        s0 = int(start_s * sr)
        s1 = min(n_samples, int((start_s + dur_s) * sr))
        seg_t = np.linspace(0.0, (s1 - s0) / sr, s1 - s0, endpoint=False)
        env = np.minimum(1.0, seg_t / 0.8) * np.minimum(1.0, (dur_s - seg_t) / 0.8)
        env = np.clip(env, 0.0, 1.0)
        pad = np.zeros_like(seg_t)
        for m in notes[:3]:
            f = note_freq(m)
            pad += 0.55 * np.sin(2 * np.pi * f * seg_t) + 0.15 * np.sin(2 * np.pi * f * 2.0 * seg_t)
        pad = (pad / 3.0) * env * 0.16
        left[s0:s1] += pad
        right[s0:s1] += pad

    # 2. Gentle magical celesta / music-box arpeggio
    arp_pattern = [0, 1, 2, 3, 4, 3, 2, 1]
    step_dur = 0.5  # 8 notes per 4s, 10 notes per 5s
    for start_s, dur_s, notes in chords:
        steps = int(dur_s / step_dur)
        for idx in range(steps):
            t0 = start_s + idx * step_dur
            s0 = int(t0 * sr)
            note_len = min(1.8, duration - t0)
            if note_len <= 0.05:
                continue
            s1 = min(n_samples, s0 + int(note_len * sr))
            nt = np.linspace(0.0, (s1 - s0) / sr, s1 - s0, endpoint=False)
            freq = note_freq(notes[arp_pattern[idx % len(arp_pattern)]] + 12)
            attack = np.minimum(1.0, nt / 0.012)
            decay = np.exp(-nt * 3.2)
            bell = (
                0.75 * np.sin(2 * np.pi * freq * nt)
                + 0.25 * np.sin(2 * np.pi * freq * 2.0 * nt) * np.exp(-nt * 5.0)
            ) * attack * decay * 0.20
            pan = 0.35 if idx % 2 == 0 else 0.65
            left[s0:s1] += bell * (1.0 - pan * 0.5)
            right[s0:s1] += bell * (0.5 + pan * 0.5)

    # Master fade-in / fade-out
    fade_in = np.minimum(1.0, t / 0.6)
    fade_out = np.minimum(1.0, (duration - t) / 1.2)
    master_env = np.clip(fade_in * fade_out, 0.0, 1.0)
    stereo = np.stack([left * master_env, right * master_env], axis=1)
    peak = np.max(np.abs(stereo))
    if peak > 0:
        stereo = stereo / peak * 0.65

    pcm = (stereo * 32767.0).astype(np.int16)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate magical fantasy BGM WAV")
    parser.add_argument("--out", default="storyboard/projects/elio_hutan_ajaib/audio/bgm_magic.wav")
    parser.add_argument("--duration", type=float, default=20.0)
    args = parser.parse_args()
    out_path = Path(args.out)
    synthesize_magic_bgm(out_path, duration=args.duration)
    print(f"Generated magical BGM -> {out_path} ({args.duration:.1f}s)")


if __name__ == "__main__":
    main()
