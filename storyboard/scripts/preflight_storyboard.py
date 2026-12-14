#!/usr/bin/env python3
"""Preflight check for the AntiGrafity storyboard-to-video pipeline."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from sb_common import (
    STORYBOARD_ROOT,
    WORKSPACE_ROOT,
    get_project_paths,
    read_json,
    safe_sb_path,
    validate_storyboard_data,
)


def check_bin(name: str) -> str | None:
    return shutil.which(name)


def check_ffmpeg_encoder(encoder: str) -> bool:
    try:
        out = subprocess.check_output(["ffmpeg", "-hide_banner", "-encoders"], text=True, stderr=subprocess.STDOUT)
        return encoder in out
    except Exception:
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Preflight check for storyboard pipeline")
    parser.add_argument("--project", default="elio_hutan_ajaib", help="Storyboard project_id")
    args = parser.parse_args()

    print(f"=== Storyboard Preflight Check: {args.project} ===")
    print(f"Storyboard Root: {STORYBOARD_ROOT}")

    ok = True
    for tool in ("ffmpeg", "ffprobe"):
        path = check_bin(tool)
        print(f"  - {tool}: {path or 'MISSING'}")
        if not path:
            ok = False

    print(f"  - h264_videotoolbox: {'available' if check_ffmpeg_encoder('h264_videotoolbox') else 'fallback libx264'}")

    venv_edge_tts = WORKSPACE_ROOT / ".venv" / "bin" / "edge-tts"
    edge_tts_path = str(venv_edge_tts) if venv_edge_tts.exists() else check_bin("edge-tts")
    print(f"  - edge-tts: {edge_tts_path or 'NOT FOUND (macos say fallback available)'}")
    print(f"  - macOS say: {check_bin('say') or 'NOT FOUND'}")

    paths = get_project_paths(args.project)
    sb_json = paths["storyboard_json"]
    if not sb_json.exists():
        print(f"  - storyboard.json: MISSING ({sb_json})")
        return 1

    data = read_json(sb_json)
    errors = validate_storyboard_data(data)
    if errors:
        print("  - storyboard.json validation: FAILED")
        for err in errors:
            print(f"    * {err}")
        return 1

    print(f"  - storyboard.json: VALID ({len(data['shots'])} shots, {data['resolution']['width']}x{data['resolution']['height']} @ {data['fps']}fps)")

    source_sheet = data.get("source_sheet")
    if source_sheet:
        sheet_path = safe_sb_path(source_sheet)
        print(f"  - source_sheet: {'PRESENT' if sheet_path.exists() else 'MISSING'} ({sheet_path.relative_to(STORYBOARD_ROOT)})")
        if not sheet_path.exists():
            ok = False

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
