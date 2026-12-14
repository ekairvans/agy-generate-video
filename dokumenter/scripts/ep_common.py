#!/usr/bin/env python3
"""Shared utilities for EP10COLDSEEPS visual planning and concat modules on macOS."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TARGET_TC = "00:46:59:21"
DEFAULT_FPS = 30.0


def setup_logger(name: str) -> logging.Logger:
    """Configure consistent console logging for macOS CLI execution."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter("[%(asctime)s] [%(name)s] %(levelname)s: %(message)s", "%H:%M:%S")
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    return logger


def get_episode_paths(episode_id: str) -> dict[str, Path]:
    """Resolve and validate all episode paths strictly inside WORKSPACE_ROOT."""
    if not re.fullmatch(r"[A-Za-z0-9_-]+", episode_id):
        raise ValueError(f"Invalid episode_id: {episode_id!r}")
    ep_root = (WORKSPACE_ROOT / "episodes" / episode_id).resolve()
    if WORKSPACE_ROOT not in ep_root.parents:
        raise ValueError(f"Workspace boundary violation: {ep_root}")
    workcache = ep_root / "workcache"
    return {
        "workspace_root": WORKSPACE_ROOT,
        "episode_root": ep_root,
        "config_dir": ep_root / "config",
        "spec_path": ep_root / "config" / "episode_spec.json",
        "scripts_dir": ep_root / "scripts",
        "audio_dir": ep_root / "audio",
        "vo_path": ep_root / "audio" / "vomastered18lufs.wav",
        "srt_path": ep_root / "scripts" / "narration.srt",
        "glossary_path": ep_root / "scripts" / "abyssglossary.json",
        "workcache_dir": workcache,
        "raw_assets_dir": workcache / "01_raw_assets",
        "proxies_dir": workcache / "02_proxies",
        "vision_filtered_dir": workcache / "03_vision_filtered",
        "guarded_assets_dir": workcache / "04_guarded_assets",
        "end_credits_dir": workcache / "05_end_credits",
        "manifest_path": workcache / "manifest_assets.json",
        "concat_output_dir": ep_root / "concat_output",
    }


def parse_timecode_to_sec(tc: str, fps: float = DEFAULT_FPS) -> float:
    """Convert HH:MM:SS:FF or HH:MM:SS,mmm to seconds."""
    tc = tc.strip()
    if "," in tc or "." in tc:
        hms, ms_part = re.split(r"[,.]", tc, maxsplit=1)
        h, m, s = (int(x) for x in hms.split(":"))
        ms = int(ms_part.ljust(3, "0")[:3])
        return round(h * 3600 + m * 60 + s + ms / 1000.0, 3)
    parts = [int(x) for x in tc.split(":")]
    if len(parts) == 4:
        h, m, s, frames = parts
        return round(h * 3600 + m * 60 + s + frames / fps, 3)
    if len(parts) == 3:
        h, m, s = parts
        return float(h * 3600 + m * 60 + s)
    raise ValueError(f"Unsupported timecode format: {tc!r}")


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_episode_spec(episode_id: str) -> dict[str, Any]:
    paths = get_episode_paths(episode_id)
    if paths["spec_path"].exists():
        return read_json(paths["spec_path"])
    return {
        "episode_id": episode_id,
        "target_duration": DEFAULT_TARGET_TC,
        "fps": DEFAULT_FPS,
        "target_lufs": -18,
        "assembly_mode": "concat",
        "proxy_pattern": "Proxy {id}.mp4",
        "overlay": "softvignettedark.png",
        "effects": ["Cold Night Git", "Vignette"],
        "min_shot_sec": 3.0,
        "max_shot_sec": 8.0,
    }
