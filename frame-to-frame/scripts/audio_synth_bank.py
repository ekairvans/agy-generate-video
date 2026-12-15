#!/usr/bin/env python3
"""Zero-copyright procedural 48kHz audio bank for Grounded 2D Animation.

Synthesizes:
- Realistic Ambient Beds (room_fan, rain_night, city_dusk, cafe_murmur, clock_quiet, train_station)
- Frame-accurate Foley & SFX (phone_ping, phone_vibrate, typing_click, door_close, mug_set,
  footstep_soft, rain_thunder_distant, train_bell, sigh_breath, whoosh_cut, impact_thud, clock_tick)
- Grounded Minimalist BGM Beds (grounded_lofi, melancholy_piano, tense_minimal, warm_acoustic)
- Per-shot Dynamic BGM Envelope (including hard Silence Drops & swells)
"""

from __future__ import annotations

import array
import math
import random
import wave
from pathlib import Path

SR = 48000


def _write_stereo_wav(path: Path, left: list[float], right: list[float] | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if right is None:
        right = left
    n = min(len(left), len(right))
    pcm = array.array("h")
    for i in range(n):
        lv = max(-0.98, min(0.98, left[i]))
        rv = max(-0.98, min(0.98, right[i]))
        pcm.append(int(lv * 32767.0))
        pcm.append(int(rv * 32767.0))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    return path


def _lowpass(samples: list[float], cutoff_hz: float) -> list[float]:
    rc = 1.0 / (2.0 * math.pi * max(20.0, cutoff_hz))
    dt = 1.0 / SR
    alpha = dt / (rc + dt)
    out = [0.0] * len(samples)
    prev = 0.0
    for i, x in enumerate(samples):
        prev = prev + alpha * (x - prev)
        out[i] = prev
    return out


def _highpass(samples: list[float], cutoff_hz: float) -> list[float]:
    rc = 1.0 / (2.0 * math.pi * max(20.0, cutoff_hz))
    dt = 1.0 / SR
    alpha = rc / (rc + dt)
    out = [0.0] * len(samples)
    prev_y = 0.0
    prev_x = 0.0
    for i, x in enumerate(samples):
        y = alpha * (prev_y + x - prev_x)
        out[i] = y
        prev_y = y
        prev_x = x
    return out


def synthesize_ambient_bed(bed_type: str, duration: float, out_wav: Path, seed: int = 42) -> Path:
    """Generate continuous realistic ambient room tone / environment bed at 48kHz stereo."""
    n = max(SR // 2, int(round(duration * SR)))
    rng = random.Random(seed)
    white_l = [rng.uniform(-1.0, 1.0) for _ in range(n)]
    white_r = [rng.uniform(-1.0, 1.0) for _ in range(n)]

    if bed_type == "rain_night":
        l = _highpass(_lowpass(white_l, 2600.0), 320.0)
        r = _highpass(_lowpass(white_r, 2600.0), 320.0)
        rumble = _lowpass(white_l, 140.0)
        for i in range(n):
            t = i / SR
            swell = 0.85 + 0.15 * math.sin(2.0 * math.pi * t / 7.5)
            l[i] = l[i] * 0.24 * swell + rumble[i] * 0.20
            r[i] = r[i] * 0.24 * swell + rumble[i] * 0.20
    elif bed_type == "city_dusk":
        l = _lowpass(white_l, 420.0)
        r = _lowpass(white_r, 420.0)
        for i in range(n):
            t = i / SR
            passby = 0.7 + 0.3 * math.sin(2.0 * math.pi * t / 9.2)
            l[i] *= 0.35 * passby
            r[i] *= 0.35 * (1.4 - passby) * 0.7
    elif bed_type == "cafe_murmur":
        l = _highpass(_lowpass(white_l, 950.0), 180.0)
        r = _highpass(_lowpass(white_r, 950.0), 180.0)
        for i in range(n):
            t = i / SR
            mod = 0.75 + 0.25 * math.sin(2.0 * math.pi * t * 0.45)
            l[i] *= 0.28 * mod
            r[i] *= 0.28 * (1.5 - mod) * 0.68
    elif bed_type == "clock_quiet":
        l = [x * 0.04 for x in _lowpass(white_l, 320.0)]
        r = [x * 0.04 for x in _lowpass(white_r, 320.0)]
        for sec in range(int(duration) + 1):
            base = int(sec * SR)
            freq = 1650.0 if (sec % 2 == 0) else 1320.0
            for k in range(min(int(0.03 * SR), n - base)):
                env = math.exp(-k / (0.005 * SR))
                val = math.sin(2.0 * math.pi * freq * k / SR) * env * 0.14
                l[base + k] += val
                r[base + k] += val * 0.9
    elif bed_type == "train_station":
        l = _lowpass(white_l, 680.0)
        r = _lowpass(white_r, 680.0)
        for i in range(n):
            t = i / SR
            hum = math.sin(2.0 * math.pi * 62.0 * t) * 0.035
            l[i] = l[i] * 0.26 + hum
            r[i] = r[i] * 0.26 + hum
    else:  # room_fan (default grounded indoor tone)
        l = _lowpass(white_l, 340.0)
        r = _lowpass(white_r, 340.0)
        for i in range(n):
            t = i / SR
            blade = 0.88 + 0.12 * math.sin(2.0 * math.pi * 1.45 * t)
            motor = math.sin(2.0 * math.pi * 100.0 * t) * 0.015
            l[i] = l[i] * 0.30 * blade + motor
            r[i] = r[i] * 0.30 * blade + motor

    # Smooth 0.4s fade in/out
    fade = min(int(0.4 * SR), n // 4)
    for i in range(fade):
        g = i / max(1, fade)
        l[i] *= g
        r[i] *= g
        l[n - 1 - i] *= g
        r[n - 1 - i] *= g
    return _write_stereo_wav(out_wav, l, r)


def synthesize_sfx(sfx_name: str, out_wav: Path) -> Path:
    """Synthesize a crisp, grounded Foley/SFX clip at 48kHz stereo."""
    rng = random.Random(hash(sfx_name) & 0xFFFFFFFF)

    def _make_buf(sec: float) -> list[float]:
        return [0.0] * max(1, int(round(sec * SR)))

    if sfx_name == "phone_ping":
        buf = _make_buf(0.45)
        for i in range(len(buf)):
            t = i / SR
            n1 = math.sin(2.0 * math.pi * 987.77 * t) * math.exp(-t * 14.0)
            n2 = math.sin(2.0 * math.pi * 1318.51 * max(0.0, t - 0.07)) * math.exp(-max(0.0, t - 0.07) * 11.0) if t >= 0.07 else 0.0
            buf[i] = (n1 * 0.45 + n2 * 0.40) * 0.7
    elif sfx_name == "phone_vibrate":
        buf = _make_buf(0.55)
        for i in range(len(buf)):
            t = i / SR
            gate = 1.0 if (0.02 <= t <= 0.18 or 0.26 <= t <= 0.44) else 0.0
            val = (math.sin(2.0 * math.pi * 155.0 * t) + 0.4 * math.sin(2.0 * math.pi * 310.0 * t)) * gate
            buf[i] = val * 0.35
    elif sfx_name == "typing_click":
        buf = _make_buf(0.65)
        for tap_t in (0.04, 0.16, 0.27, 0.41, 0.52):
            idx0 = int(tap_t * SR)
            for k in range(min(int(0.018 * SR), len(buf) - idx0)):
                env = math.exp(-k / (0.0025 * SR))
                buf[idx0 + k] += (rng.uniform(-1.0, 1.0) * 0.5 + math.sin(2.0 * math.pi * 2400.0 * k / SR) * 0.5) * env * 0.45
    elif sfx_name == "mug_set":
        buf = _make_buf(0.32)
        for i in range(len(buf)):
            t = i / SR
            ceramic = math.sin(2.0 * math.pi * 1180.0 * t) * math.exp(-t * 28.0) * 0.35
            wood = math.sin(2.0 * math.pi * 195.0 * t) * math.exp(-t * 18.0) * 0.55
            buf[i] = (ceramic + wood) * 0.8
    elif sfx_name == "door_close":
        buf = _make_buf(0.45)
        raw = [rng.uniform(-1.0, 1.0) for _ in range(len(buf))]
        low = _lowpass(raw, 220.0)
        for i in range(len(buf)):
            t = i / SR
            thud = math.sin(2.0 * math.pi * 78.0 * t) * math.exp(-t * 14.0) * 0.7
            buf[i] = thud + low[i] * math.exp(-t * 12.0) * 0.5
    elif sfx_name == "train_bell":
        buf = _make_buf(1.1)
        for i in range(len(buf)):
            t = i / SR
            g1 = math.sin(2.0 * math.pi * 659.25 * t) * math.exp(-t * 3.8)
            g2 = math.sin(2.0 * math.pi * 523.25 * max(0.0, t - 0.32)) * math.exp(-max(0.0, t - 0.32) * 3.2) if t >= 0.32 else 0.0
            buf[i] = (g1 * 0.38 + g2 * 0.38) * 0.65
    elif sfx_name == "sigh_breath":
        buf = _make_buf(0.95)
        raw = [rng.uniform(-1.0, 1.0) for _ in range(len(buf))]
        filt = _highpass(_lowpass(raw, 1250.0), 280.0)
        for i in range(len(buf)):
            t = i / SR
            env = math.sin(math.pi * min(1.0, t / 0.92)) ** 1.4
            buf[i] = filt[i] * env * 0.42
    elif sfx_name == "impact_thud":
        buf = _make_buf(0.40)
        for i in range(len(buf)):
            t = i / SR
            freq = 115.0 * math.exp(-t * 8.0) + 38.0
            buf[i] = math.sin(2.0 * math.pi * freq * t) * math.exp(-t * 11.0) * 0.85
    elif sfx_name == "whoosh_cut":
        buf = _make_buf(0.32)
        raw = [rng.uniform(-1.0, 1.0) for _ in range(len(buf))]
        filt = _lowpass(raw, 1400.0)
        for i in range(len(buf)):
            t = i / SR
            env = math.sin(math.pi * t / 0.32) ** 2
            buf[i] = filt[i] * env * 0.55
    elif sfx_name == "rain_thunder_distant":
        buf = _make_buf(2.0)
        raw = [rng.uniform(-1.0, 1.0) for _ in range(len(buf))]
        low = _lowpass(raw, 130.0)
        for i in range(len(buf)):
            t = i / SR
            env = min(1.0, t / 0.25) * math.exp(-max(0.0, t - 0.25) * 1.4)
            buf[i] = low[i] * env * 0.9
    elif sfx_name == "footstep_soft":
        buf = _make_buf(0.25)
        raw = [rng.uniform(-1.0, 1.0) for _ in range(len(buf))]
        low = _lowpass(raw, 300.0)
        for i in range(len(buf)):
            t = i / SR
            buf[i] = (low[i] * 0.7 + math.sin(2.0 * math.pi * 95.0 * t) * 0.3) * math.exp(-t * 22.0)
    else:  # clock_tick
        buf = _make_buf(0.12)
        for i in range(len(buf)):
            t = i / SR
            buf[i] = math.sin(2.0 * math.pi * 1750.0 * t) * math.exp(-t * 85.0) * 0.5

    return _write_stereo_wav(out_wav, buf, buf)


def synthesize_grounded_bgm(
    mood: str,
    duration: float,
    out_wav: Path,
    shot_cues: list[dict] | None = None,
) -> Path:
    """Generate understated, grounded BGM with per-shot dynamic envelope (normal/duck/swell/silence_drop/fade_out)."""
    n = max(SR, int(round(duration * SR)))
    left = [0.0] * n
    right = [0.0] * n

    if mood == "tense_minimal":
        chords = [(110.0, 130.81, 164.81), (98.0, 116.54, 146.83), (103.83, 123.47, 155.56), (98.0, 123.47, 146.83)]
        bar_sec = 4.0
    elif mood == "melancholy_piano":
        chords = [(220.0, 261.63, 329.63, 392.0), (174.61, 220.0, 261.63, 329.63), (130.81, 196.0, 246.94, 329.63), (196.0, 246.94, 293.66, 392.0)]
        bar_sec = 3.2
    elif mood == "warm_acoustic":
        chords = [(196.0, 246.94, 293.66, 392.0), (164.81, 196.0, 246.94, 329.63), (130.81, 164.81, 196.0, 246.94), (146.83, 185.0, 220.0, 293.66)]
        bar_sec = 3.0
    else:  # grounded_lofi
        chords = [(130.81, 164.81, 196.0, 246.94), (110.0, 130.81, 164.81, 196.0), (174.61, 220.0, 261.63, 329.63), (196.0, 246.94, 293.66, 329.63)]
        bar_sec = 3.6

    # Build per-sample dynamic cue gain envelope (supports hard Silence Drops)
    env_gain = [1.0] * n
    if shot_cues:
        cue_map = {"normal": 1.0, "duck": 0.48, "swell": 1.32, "silence_drop": 0.0, "none": 0.0, "fade_out": 0.0}
        cur_g = 1.0
        for sc in shot_cues:
            i0 = max(0, min(n, int(round(sc["start_sec"] * SR))))
            i1 = max(i0, min(n, int(round(sc["end_sec"] * SR))))
            cue = sc.get("bgm_cue", "normal")
            target_g = cue_map.get(cue, 1.0)
            if cue == "fade_out":
                span = max(1, i1 - i0)
                for i in range(i0, i1):
                    env_gain[i] = cur_g * (1.0 - (i - i0) / span)
                cur_g = 0.0
            else:
                ramp = min(i1 - i0, int((0.05 if cue == "silence_drop" else 0.30) * SR))
                for i in range(i0, i0 + ramp):
                    t_r = (i - i0) / max(1, ramp)
                    env_gain[i] = cur_g + (target_g - cur_g) * t_r
                for i in range(i0 + ramp, i1):
                    env_gain[i] = target_g
                cur_g = target_g

    for i in range(n):
        t = i / SR
        bar_idx = int(t / bar_sec) % len(chords)
        bar_t = t % bar_sec
        chord = chords[bar_idx]
        pad_env = min(1.0, bar_t / 0.35) * math.exp(-max(0.0, bar_t - 0.35) * 0.45)
        sig_l = 0.0
        sig_r = 0.0
        for k, f in enumerate(chord):
            # Subtle stereo detune for warm electric-piano / lo-fi depth
            phase_l = 2.0 * math.pi * f * t
            phase_r = 2.0 * math.pi * (f * 1.0015) * t
            note_gate = 1.0 if bar_t >= k * 0.14 else 0.0
            w = 0.22 / len(chord)
            sig_l += (math.sin(phase_l) + 0.18 * math.sin(2.0 * phase_l)) * note_gate * w
            sig_r += (math.sin(phase_r) + 0.18 * math.sin(2.0 * phase_r)) * note_gate * w
        g = env_gain[i] * pad_env
        left[i] = sig_l * g
        right[i] = sig_r * g

    # Gentle intro fade-in
    fade_in = min(int(0.45 * SR), n // 4)
    for i in range(fade_in):
        g = i / max(1, fade_in)
        left[i] *= g
        right[i] *= g

    return _write_stereo_wav(out_wav, left, right)
