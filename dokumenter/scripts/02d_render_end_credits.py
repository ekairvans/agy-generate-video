#!/usr/bin/env python3
"""02d_render_end_credits: Render closing credits clip into 05_end_credits/."""

from __future__ import annotations

import argparse
import subprocess
from datetime import datetime, timezone

from ep_common import get_episode_paths, setup_logger, write_json


def main() -> int:
    parser = argparse.ArgumentParser(description="02d_render_end_credits for EP10COLDSEEPS")
    parser.add_argument("--episode", default="EP10COLDSEEPS", help="Episode ID")
    parser.add_argument("--duration", type=float, default=5.0, help="End credits duration (sec)")
    args = parser.parse_args()

    logger = setup_logger("02d_end_credits")
    paths = get_episode_paths(args.episode)
    credits_dir = paths["end_credits_dir"]
    credits_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = credits_dir / "end_credits.mp4"

    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"gradients=s=1920x1080:r=30:d={args.duration:.2f}:c0=#102a43:c1=#243b53:c2=#1d4e89:c3=#00b4d8:speed=0.04",
        "-vf",
        f"drawbox=x=360:y=340:w=1200:h=400:color=0x90e0ef@0.85:t=8,fade=t=in:st=0:d=0.8,fade=t=out:st={max(args.duration - 0.8, 0.5):.2f}:d=0.8,format=yuv420p",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-crf",
        "20",
        str(out_mp4),
    ]
    proc = subprocess.run(cmd, check=False)
    if proc.returncode != 0 or not out_mp4.exists():
        logger.error("Failed to render end credits clip at %s", out_mp4)
        return 1

    meta = {
        "episode_id": args.episode,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "credits_clip": str(out_mp4.relative_to(paths["workspace_root"])),
        "duration_sec": args.duration,
        "resolution": "1920x1080",
        "fps": 30,
    }
    write_json(credits_dir / "credits_manifest.json", meta)
    logger.info("Rendered end credits clip %s (%.1fs)", out_mp4, args.duration)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
