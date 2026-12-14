#!/usr/bin/env python3
"""Preflight readiness check for EP10COLDSEEPS on macOS.

Strictly scoped to the AntiGrafity workspace. Never prints secret values from .env.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from ep_common import get_episode_paths

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
IGNORED_DIRS = {".git", ".wolf", ".claude", ".opencode", ".venv", "__pycache__", "point-me-time"}
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm"}


def run_cmd(cmd: list[str]) -> tuple[int, str]:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        out = (proc.stdout or proc.stderr or "").strip()
        return proc.returncode, out
    except OSError as exc:
        return 1, str(exc)


def find_workspace_files() -> list[Path]:
    results: list[Path] = []
    for path in WORKSPACE_ROOT.rglob("*"):
        if any(part in IGNORED_DIRS for part in path.relative_to(WORKSPACE_ROOT).parts):
            continue
        if path.is_file():
            results.append(path)
    return results


def parse_env_keys(env_path: Path) -> dict[str, bool]:
    """Return {KEY: is_non_empty} without ever exposing values."""
    status: dict[str, bool] = {}
    for raw_line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key:
            status[key] = bool(val)
    return status


def probe_media(path: Path) -> str:
    code, out = run_cmd(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration:stream=codec_type,codec_name,width,height,sample_rate,channels",
            "-of",
            "json",
            str(path),
        ]
    )
    if code != 0:
        return "ffprobe failed"
    try:
        data = json.loads(out)
        fmt = data.get("format", {})
        dur = float(fmt.get("duration", 0) or 0)
        mins = dur / 60.0
        streams = data.get("streams", [])
        parts = [f"dur={dur:.1f}s ({mins:.2f}m)"] if dur > 0 else []
        for s in streams:
            stype = s.get("codec_type")
            if stype == "video":
                parts.append(f"video={s.get('codec_name')} {s.get('width')}x{s.get('height')}")
            elif stype == "audio":
                parts.append(
                    f"audio={s.get('codec_name')} {s.get('sample_rate')}Hz ch={s.get('channels')}"
                )
        return ", ".join(parts) if parts else "probed"
    except (ValueError, TypeError):
        return "ffprobe parse error"


def main() -> int:
    parser = argparse.ArgumentParser(description="macOS Preflight Check")
    parser.add_argument("--episode", default="EP10COLDSEEPS", help="Episode ID")
    args = parser.parse_args()

    ep_paths = get_episode_paths(args.episode)
    print(f"=== {args.episode} macOS Preflight Check ===")
    print(f"Workspace: {WORKSPACE_ROOT}")

    ready: list[str] = []
    missing: list[str] = []
    warnings: list[str] = []

    print("\n[1] Runtime & Encoders")
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    print(f"  - python3: {py_ver} ({sys.executable})")
    ready.append(f"python3 {py_ver}")

    pip_code, pip_out = run_cmd([sys.executable, "-m", "pip", "--version"])
    if pip_code == 0:
        print(f"  - python3 -m pip: {pip_out}")
        ready.append("python3 -m pip")
    else:
        print(f"  - python3 -m pip: MISSING ({pip_out})")
        missing.append("python3 -m pip")

    bare_pip3 = shutil.which("pip3")
    if bare_pip3:
        _, bare_out = run_cmd(["pip3", "--version"])
        if f"python {sys.version_info.major}.{sys.version_info.minor}" not in bare_out:
            warnings.append(
                f"Bare `pip3` points to a different Python ({bare_out}); use `python3 -m pip` instead."
            )

    for tool in ("ffmpeg", "ffprobe"):
        path = shutil.which(tool)
        code, out = run_cmd([tool, "-version"])
        if path and code == 0:
            first_line = out.splitlines()[0] if out else tool
            print(f"  - {tool}: {first_line} ({path})")
            ready.append(tool)
        else:
            print(f"  - {tool}: MISSING")
            missing.append(tool)

    _, enc_out = run_cmd(["ffmpeg", "-hide_banner", "-encoders"])
    for enc in ("h264_videotoolbox", "aac_at"):
        if enc in enc_out:
            print(f"  - encoder {enc}: available")
            ready.append(f"ffmpeg encoder {enc}")
        else:
            print(f"  - encoder {enc}: not found (software fallback libx264/aac)")
            warnings.append(f"FFmpeg encoder {enc} not found; will use software fallback.")

    print("\n[2] Environment & Credentials (.env)")
    env_example = next((b / ".env.example" for b in (WORKSPACE_ROOT, WORKSPACE_ROOT.parent) if (b / ".env.example").exists()), WORKSPACE_ROOT / ".env.example")
    env_file = next((b / ".env" for b in (WORKSPACE_ROOT, WORKSPACE_ROOT.parent) if (b / ".env").exists()), WORKSPACE_ROOT / ".env")
    print(f"  - .env.example: {'PRESENT' if env_example.exists() else 'MISSING'}")
    if env_example.exists():
        ready.append(".env.example")
    else:
        missing.append(".env.example")

    if env_file.exists():
        keys = parse_env_keys(env_file)
        print("  - .env: PRESENT (values redacted)")
        ready.append(".env")
        for req_key in ("EPISODE_ID", "PEXELS_API_KEY"):
            state = "SET" if keys.get(req_key) else "EMPTY/MISSING"
            print(f"    * {req_key}: {state}")
            if not keys.get(req_key):
                missing.append(f".env key {req_key}")
    else:
        print("  - .env: MISSING (optional unless using Pexels API)")
        missing.append(".env (from .env.example)")

    print(f"\n[3] {args.episode} Structure & Inputs")
    checks = [
        ("episode_spec.json", ep_paths["spec_path"]),
        ("abyssglossary.json", ep_paths["glossary_path"]),
        ("narration.srt", ep_paths["srt_path"]),
        ("vomastered18lufs.wav", ep_paths["vo_path"]),
        ("manifest_assets.json", ep_paths["manifest_path"]),
    ]
    for label, p in checks:
        if p.exists():
            info = probe_media(p) if p.suffix.lower() == ".wav" else f"{p.stat().st_size} bytes"
            print(f"  - {label}: PRESENT ({p.relative_to(WORKSPACE_ROOT)}) [{info}]")
            ready.append(label)
        else:
            print(f"  - {label}: MISSING ({p.relative_to(WORKSPACE_ROOT)})")
            missing.append(label)

    files = find_workspace_files()
    overlay_found = next((f for f in files if f.name == "softvignettedark.png"), None)
    if overlay_found:
        print(f"  - softvignettedark.png: PRESENT ({overlay_found.relative_to(WORKSPACE_ROOT)})")
        ready.append("softvignettedark.png")
    else:
        print("  - softvignettedark.png: MISSING (will use ffmpeg vignette filter fallback)")
        missing.append("softvignettedark.png")

    proxies = (
        sorted(p for p in ep_paths["proxies_dir"].iterdir() if p.is_file() and p.suffix.lower() in VIDEO_EXTS)
        if ep_paths["proxies_dir"].exists()
        else []
    )
    if proxies:
        print(f"  - 02_proxies/: {len(proxies)} proxy video(s) found")
        ready.append(f"{len(proxies)} proxy video(s)")
    else:
        print("  - 02_proxies/: EMPTY (00d_fetch_and_proxy.py can generate local placeholders)")
        missing.append("02_proxies/ clips")

    print("\n=== SUMMARY ===")
    print(f"READY ({len(ready)}):")
    for item in ready:
        print(f"  [OK] {item}")
    print(f"MISSING / ACTION NEEDED ({len(missing)}):")
    for item in missing:
        print(f"  [!!] {item}")
    if warnings:
        print(f"WARNINGS ({len(warnings)}):")
        for w in warnings:
            print(f"  [WARN] {w}")

    return 1 if any(t in missing for t in ("ffmpeg", "ffprobe")) else 0


if __name__ == "__main__":
    raise SystemExit(main())
