#!/usr/bin/env python3
"""Shared utilities for the AntiGrafity storyboard-to-video pipeline."""

from __future__ import annotations

import json
import logging
import re
import subprocess
from pathlib import Path
from typing import Any

STORYBOARD_ROOT = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = STORYBOARD_ROOT.parent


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
    }


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def validate_storyboard_data(data: dict[str, Any]) -> list[str]:
    """Validate storyboard.json structure without external dependencies."""
    errors: list[str] = []
    for req in ("project_id", "title", "fps", "resolution", "shots"):
        if req not in data:
            errors.append(f"Missing required root key: {req}")
    if "shots" in data:
        if not isinstance(data["shots"], list) or not data["shots"]:
            errors.append("'shots' must be a non-empty list.")
        else:
            valid_motions = {
                "zoom_in", "zoom_out", "pan_left", "pan_right",
                "tilt_up", "tilt_down", "static",
            }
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
                motion = shot.get("camera_motion", "zoom_in")
                if motion not in valid_motions:
                    errors.append(f"Shot {sid or idx} has invalid camera_motion: {motion}")
    return errors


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
