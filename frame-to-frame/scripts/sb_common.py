#!/usr/bin/env python3
"""Shared utilities, v2 schema validation, frame timing math, and grounded story audit."""

from __future__ import annotations

import json
import logging
import re
import subprocess
from pathlib import Path
from typing import Any

STORYBOARD_ROOT = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = STORYBOARD_ROOT.parent
STUDIO_FPS_DEFAULT = 24

VALID_CAMERA_MOTIONS = {
    "zoom_in",
    "zoom_out",
    "pan_left",
    "pan_right",
    "tilt_up",
    "tilt_down",
    "static",
    "handheld_subtle",
    "push_in_tension",
}

VALID_EXPOSURES = {"1s", "2s", "3s", "hold", "moving_hold"}

VALID_ATMOSPHERES = {
    "none",
    "city_rain",
    "night_room",
    "cafe_warm",
    "overcast_dusk",
    "fluorescent_office",
    "phone_glow",
    "subtle_grain",
    "magic_dust",
    "fireflies",
    "warm_flicker",
    "mist",
}

CHILDISH_FANTASY_MARKERS = (
    "peri kecil",
    "kerajaan ajaib",
    "sihir ajaib",
    "pulau melayang",
    "pelangi di balik bulan",
    "debu bintang",
    "keajaiban terbuka",
    "rasi bintang mulai menyala",
    "hutan ajaib",
)

PREACHY_MARKERS = (
    "dari sini kita belajar",
    "pesan moralnya adalah",
    "kita harus selalu bersyukur",
    "jangan lupa untuk selalu",
    "oleh karena itu teman-teman",
)


def setup_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("[%(asctime)s] [%(name)s] %(levelname)s: %(message)s", "%H:%M:%S")
        )
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    return logger


def safe_sb_path(rel_or_abs: str | Path) -> Path:
    """Resolve a path and enforce that it stays strictly inside STORYBOARD_ROOT."""
    p = Path(rel_or_abs)
    resolved = p.resolve() if p.is_absolute() else (STORYBOARD_ROOT / p).resolve()
    if resolved != STORYBOARD_ROOT and STORYBOARD_ROOT not in resolved.parents:
        raise ValueError(f"Storyboard boundary violation: {resolved}")
    return resolved


def sec_to_frame(seconds: float, fps: int = STUDIO_FPS_DEFAULT) -> int:
    return max(0, int(round(seconds * fps)))


def frame_to_sec(frame: int, fps: int = STUDIO_FPS_DEFAULT) -> float:
    return round(frame / max(1, fps), 4)


def get_project_paths(project_id: str) -> dict[str, Path]:
    if not re.fullmatch(r"[A-Za-z0-9_-]+", project_id):
        raise ValueError(f"Invalid project_id: {project_id!r}")
    proj_dir = safe_sb_path(Path("projects") / project_id)
    return {
        "storyboard_root": STORYBOARD_ROOT,
        "workspace_root": WORKSPACE_ROOT,
        "project_dir": proj_dir,
        "storyboard_json": proj_dir / "storyboard.json",
        "panels_dir": proj_dir / "panels",
        "audio_dir": proj_dir / "audio",
        "clips_dir": proj_dir / "clips",
        "srt_path": proj_dir / "narration.srt",
        "output_video": safe_sb_path(Path("output") / f"{project_id}_animatic.mp4"),
        "master_prores": safe_sb_path(Path("output") / f"{project_id}_master_prores.mov"),
    }


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def validate_storyboard_data(data: dict[str, Any]) -> list[str]:
    """Validate storyboard.json (v1 & v2 backward-compatible) without external dependencies."""
    errors: list[str] = []
    for req in ("project_id", "title", "fps", "resolution", "shots"):
        if req not in data:
            errors.append(f"Missing required root key: {req}")

    atmo_root = data.get("atmosphere")
    if atmo_root is not None and atmo_root not in VALID_ATMOSPHERES:
        errors.append(f"Invalid root atmosphere: {atmo_root}")

    if "shots" in data:
        if not isinstance(data["shots"], list) or not data["shots"]:
            errors.append("'shots' must be a non-empty list.")
        else:
            seen_ids: set[str] = set()
            for idx, shot in enumerate(data["shots"], start=1):
                sid = shot.get("shot_id")
                if not sid or not isinstance(sid, str):
                    errors.append(f"Shot #{idx} missing valid 'shot_id'.")
                elif sid in seen_ids:
                    errors.append(f"Duplicate shot_id: {sid}")
                else:
                    seen_ids.add(sid)
                dur = shot.get("duration")
                if not isinstance(dur, (int, float)) or dur < 0.5:
                    errors.append(f"Shot {sid or idx} has invalid duration: {dur}")
                motion = shot.get("camera_motion", "static")
                if motion not in VALID_CAMERA_MOTIONS:
                    errors.append(f"Shot {sid or idx} has invalid camera_motion: {motion}")
                exp = shot.get("exposure")
                if exp is not None and exp not in VALID_EXPOSURES:
                    errors.append(f"Shot {sid or idx} has invalid exposure: {exp}")
                atmo = shot.get("atmosphere")
                if atmo is not None and atmo not in VALID_ATMOSPHERES:
                    errors.append(f"Shot {sid or idx} has invalid atmosphere: {atmo}")
                ma_pause = shot.get("ma_pause_sec", 0.0)
                if not isinstance(ma_pause, (int, float)) or ma_pause < 0.0 or ma_pause > 6.0:
                    errors.append(f"Shot {sid or idx} has invalid ma_pause_sec: {ma_pause}")
    return errors


def audit_grounded_story(data: dict[str, Any]) -> dict[str, Any]:
    """Audit storyboard narrative quality against Teen+ Grounded Storytelling Mastery standards."""
    audience = data.get("audience", "teen_adult")
    shots = data.get("shots", [])
    chars = data.get("characters", [])
    issues: list[str] = []
    warnings: list[str] = []
    score = 100

    all_text = " ".join(
        f"{data.get('title', '')} {s.get('dialogue', '')} {s.get('action', '')}"
        for s in shots
    ).lower()

    if audience in ("teen_adult", "young_adult", "adult"):
        for marker in CHILDISH_FANTASY_MARKERS:
            if marker in all_text:
                issues.append(f"Childish/over-fantastical trope detected ('{marker}') for teen+ audience.")
                score -= 20
        for marker in PREACHY_MARKERS:
            if marker in all_text:
                issues.append(f"Preachy moral lecture detected ('{marker}'); let audience infer via 2+2 rule.")
                score -= 15

    # Check 3D character depth
    if not chars:
        warnings.append("No character profiles defined in 'characters'.")
        score -= 10
    else:
        incomplete_chars = [
            c.get("name", "?") for c in chars
            if not (c.get("want") and c.get("need") and c.get("flaw"))
        ]
        if incomplete_chars:
            warnings.append(f"Characters missing 3D Want/Need/Flaw: {', '.join(incomplete_chars)}.")
            score -= 8

    # Check Ma breathing room / reaction shots
    has_ma = any(float(s.get("ma_pause_sec", 0.0)) >= 0.8 or bool(s.get("reaction_shot")) for s in shots)
    if not has_ma:
        warnings.append("No Ma breathing pause (>=0.8s) or reaction_shot found; risk of flat pacing.")
        score -= 10

    # Check scene value shifts
    shifts = [s for s in shots if isinstance(s.get("value_shift"), dict) and s["value_shift"].get("from") != s["value_shift"].get("to")]
    if len(shifts) < max(2, len(shots) // 3):
        warnings.append("Few explicit scene value shifts (+/-); ensure each beat changes emotional polarity.")
        score -= 8

    # Check 2+2 Rule: avoid literal overlap between dialogue and visual action
    redundant_shots = []
    for s in shots:
        d_words = {w for w in re.findall(r"[a-z]{5,}", str(s.get("dialogue", "")).lower())}
        a_words = {w for w in re.findall(r"[a-z]{5,}", str(s.get("action", "")).lower())}
        if d_words and a_words:
            overlap = len(d_words & a_words) / max(1, min(len(d_words), len(a_words)))
            if overlap > 0.65:
                redundant_shots.append(s.get("shot_id", "?"))
    if redundant_shots:
        warnings.append(f"2+2 Rule warning — dialogue repeats visual action closely in: {', '.join(redundant_shots)}.")
        score -= 6

    # Check Silence Drop / Audio contrast
    has_silence_drop = any(s.get("bgm_cue") in ("silence_drop", "none") for s in shots)
    if not has_silence_drop and data.get("audio", {}).get("bgm_mood", "none") != "none":
        warnings.append("Consider adding at least one 'silence_drop' bgm_cue at the emotional turning point.")
        score -= 4

    score = max(0, min(100, score))
    return {
        "audience": audience,
        "score": score,
        "passed": len(issues) == 0 and score >= 70,
        "issues": issues,
        "warnings": warnings,
        "metrics": {
            "shot_count": len(shots),
            "character_count": len(chars),
            "value_shift_count": len(shifts),
            "has_ma_or_reaction": has_ma,
            "has_silence_drop": has_silence_drop,
        },
    }


def ffprobe_dimensions(media_path: Path) -> tuple[int, int]:
    cmd = [
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height", "-of", "csv=p=0",
        str(media_path),
    ]
    out = subprocess.check_output(cmd, text=True).strip()
    w, h = out.split(",")
    return int(w), int(h)


def format_srt_time(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    h = ms_total // 3_600_000
    ms_total %= 3_600_000
    m = ms_total // 60_000
    ms_total %= 60_000
    s = ms_total // 1000
    ms = ms_total % 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
