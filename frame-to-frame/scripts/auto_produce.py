#!/usr/bin/env python3
"""Studio-Gated Autonomous Storyboard-to-2D-Video Orchestrator.

Supports Pre-Production Lock stages:
  --stage script    : Generate Grounded Storyboard v2 + Story Audit, then stop for script lock.
  --stage animatic  : Generate 4-layer audio/X-sheet + fast rough animatic pass for pacing lock.
  --stage final     : Full 24fps 2D modular animation + Rec.709 H.264 (+ optional ProRes master) + Dailies QC.

Usage:
  python3 frame-to-frame/scripts/auto_produce.py --stage script --topic "Gaji Pertama"
  python3 frame-to-frame/scripts/auto_produce.py --project centang_dua_jam_satu --stage animatic
  python3 frame-to-frame/scripts/auto_produce.py --project centang_dua_jam_satu --stage final --master-prores
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from sb_common import (
    STORYBOARD_ROOT,
    STUDIO_FPS_DEFAULT,
    audit_grounded_story,
    get_project_paths,
    read_json,
    setup_logger,
    write_json,
)

logger = setup_logger("auto_produce")
SCRIPTS_DIR = Path(__file__).resolve().parent


def run_step(script_name: str, args: list[str], capture: bool = False) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(SCRIPTS_DIR / script_name), *args]
    logger.info("Running: %s %s", script_name, " ".join(args))
    return subprocess.run(cmd, text=True, capture_output=capture, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Studio-Gated 2D Frame-by-Frame Production Orchestrator")
    parser.add_argument("--project", default=None, help="Existing or target project_id")
    parser.add_argument("--topic", default=None, help="Optional grounded story topic/title for a new project")
    parser.add_argument("--sheet", default=None, help="Optional composite storyboard sheet relative to frame-to-frame/")
    parser.add_argument("--aspect", default="16:9", choices=["16:9", "9:16"], help="Aspect ratio for new project")
    parser.add_argument("--fps", type=int, default=STUDIO_FPS_DEFAULT, help="Target FPS (default 24)")
    parser.add_argument("--tts-engine", default=None, choices=["chatterbox_id", "edge-tts", "macos_say", "none"])
    parser.add_argument(
        "--stage",
        default="final",
        choices=["script", "animatic", "final"],
        help="Production gate: 'script' (story lock), 'animatic' (rough timing lock), 'final' (full 2D render)",
    )
    parser.add_argument("--master-prores", action="store_true", help="Also export ProRes 422 HQ archival .mov")
    args = parser.parse_args()

    pid = args.project
    if not pid or not (STORYBOARD_ROOT / "projects" / pid / "storyboard.json").exists():
        idea_args: list[str] = ["--aspect", args.aspect, "--fps", str(args.fps)]
        if pid:
            idea_args.extend(["--project", pid])
        if args.topic:
            idea_args.extend(["--topic", args.topic])
        if args.sheet:
            idea_args.extend(["--sheet", args.sheet])
        if args.tts_engine:
            idea_args.extend(["--tts-engine", args.tts_engine])
        res = run_step("00_idea_to_storyboard.py", idea_args, capture=True)
        pid = res.stdout.strip().splitlines()[-1].strip()
        logger.info("Selected/created project_id: %s", pid)

    paths = get_project_paths(pid)
    sb_data = read_json(paths["storyboard_json"])

    # Stage 1 Gate: Grounded Storytelling Audit
    story_audit = audit_grounded_story(sb_data)
    write_json(paths["project_dir"] / "story_audit.json", story_audit)
    logger.info("Stage 1 Story Audit: score=%d/100 passed=%s warnings=%d",
                story_audit["score"], story_audit["passed"], len(story_audit["warnings"]))
    if not story_audit["passed"]:
        logger.error("Blocked at Stage 1 (Story Lock): %s", story_audit["issues"])
        return 1

    if args.stage == "script":
        logger.info("Stage 1 (Script Lock) complete -> %s (review storyboard.json & story_audit.json before --stage animatic)",
                    paths["storyboard_json"])
        return 0

    # Stage 2: 4-Layer Audio + X-Sheet Timeline Lock
    run_step("02_generate_audio.py", ["--project", pid])

    # Visual Frames Generation: either crop composite sheet OR run Reusable 2D Modular Animator
    if sb_data.get("source_sheet"):
        run_step("01_crop_panels.py", ["--project", pid, "--auto-grid"])
    else:
        anim_mode = "animatic" if args.stage == "animatic" else "final"
        run_step("animate_2d_modular.py", ["--project", pid, "--mode", anim_mode])

    # Stage 3: Compositing, Rec.709 Mastering & Dailies Quality Gate (with 1 self-healing retry)
    render_args = ["--project", pid]
    if args.master_prores and args.stage == "final":
        render_args.append("--master-prores")

    render_proc = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "03_render_animatic.py"), *render_args],
        text=True,
    )
    report_path = paths["project_dir"] / "render_check_report.json"
    if render_proc.returncode != 0:
        if report_path.exists():
            report = read_json(report_path)
            logger.warning("Dailies QC failed (%s). Applying self-healing retry...", report.get("issues"))
            if any("sync drift" in iss.lower() or "mismatch" in iss.lower() for iss in report.get("issues", [])):
                sb_data.setdefault("transition", {})["type"] = "none"
                write_json(paths["storyboard_json"], sb_data)
            run_step("03_render_animatic.py", render_args)
        else:
            logger.error("Render step failed before Dailies QC (exit=%d).", render_proc.returncode)
            return render_proc.returncode

    summary = {
        "project_id": pid,
        "stage": args.stage,
        "title": sb_data.get("title"),
        "output_video": str(paths["output_video"]),
        "master_prores": str(paths["master_prores"]) if (args.master_prores and paths["master_prores"].exists()) else None,
        "story_audit": story_audit,
        "check_report": read_json(report_path) if report_path.exists() else None,
    }
    write_json(paths["project_dir"] / "production_summary.json", summary)
    logger.info("Stage '%s' complete -> %s", args.stage, paths["output_video"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
