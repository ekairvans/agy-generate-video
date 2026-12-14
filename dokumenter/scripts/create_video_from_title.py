#!/usr/bin/env python3
"""Autonomous Title-to-Video orchestrator: title -> script -> VO+BGM -> assets -> concat MP4."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from ep_common import setup_logger

SCRIPTS_DIR = Path(__file__).resolve().parent


def run_step(script_name: str, args: list[str], logger: object) -> None:
    cmd = [sys.executable, str(SCRIPTS_DIR / script_name), *args]
    proc = subprocess.run(cmd, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"Step {script_name} failed with exit code {proc.returncode}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Create complete video autonomously from a title")
    parser.add_argument("--title", required=True, help="Video title / topic")
    parser.add_argument("--episode", required=True, help="Episode ID (e.g. EP12DEEPSEA)")
    parser.add_argument("--lang", default="auto", choices=("auto", "id", "en"), help="Narration language (auto, id, en)")
    parser.add_argument("--duration", default="", help="Target duration (e.g. 60, 5m, 45m, 00:46:59:21)")
    parser.add_argument("--script-file", default="", help="Agent-authored script_source.json (auto-detected in episode scripts/)")
    parser.add_argument("--voice", default="auto", help="macOS say voice name (auto selects Damayanti for id, Daniel for en)")
    parser.add_argument("--skip-fetch", action="store_true", help="Skip online asset fetch (use existing raw/proxies)")
    args = parser.parse_args()

    logger = setup_logger("create_video")
    ep = args.episode

    logger.info("=== AUTONOMOUS TITLE-TO-VIDEO: %r (%s, lang=%s, duration=%s) ===", args.title, ep, args.lang, args.duration or "auto")
    step_a_args = ["--title", args.title, "--episode", ep, "--lang", args.lang]
    if args.duration:
        step_a_args.extend(["--duration", args.duration])
    if args.script_file:
        step_a_args.extend(["--script-file", args.script_file])
    run_step("00a_generate_script_and_scenario.py", step_a_args, logger)
    run_step("00c_generate_srt_and_vo.py", ["--episode", ep, "--auto-voice", "--voice", args.voice], logger)

    if not args.skip_fetch:
        run_step("00d_fetch_and_proxy.py", ["--episode", ep], logger)

    run_step("01_visual_planner.py", ["--episode", ep], logger)
    run_step("00e_vision_shot_filter.py", ["--episode", ep], logger)
    run_step("01_smart_visual_planner.py", ["--episode", ep], logger)
    run_step("00e_human_guard_trimmer.py", ["--episode", ep], logger)
    run_step("02d_render_end_credits.py", ["--episode", ep], logger)
    run_step("03_assemble_concat.py", ["--episode", ep, "--full-render"], logger)
    run_step("04_generate_youtube_package.py", ["--episode", ep], logger)

    logger.info("=== COMPLETED: episodes/%s/concat_output/%s_final.mp4 + youtube_package/ ===", ep, ep)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
