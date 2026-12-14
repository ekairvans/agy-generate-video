#!/usr/bin/env python3
"""00e_human_guard_trimmer: Verify license/watermark, trim over-long shots, populate 04_guarded_assets/."""

from __future__ import annotations

import argparse
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ep_common import get_episode_paths, load_episode_spec, read_json, setup_logger, write_json

# Strict zero-copyright / Content-ID safe licenses only (Public Domain, CC0, Pexels, Local)
ALLOWED_LICENSES = {"verified_pd", "verified_cc0", "verified_pexels", "verified_local"}


def trim_proxy_clip(
    src: Path,
    dst: Path,
    start_sec: float,
    duration_sec: float,
    chapter_shift: bool = False,
    broll_role: str = "atmospheric_anchor",
    is_final_shot: bool = False,
    callout_png: Path | None = None,
) -> bool:
    dst.parent.mkdir(parents=True, exist_ok=True)
    filters: list[str] = []

    if broll_role == "evidence_detail":
        filters.append("crop=iw*0.95:ih*0.95,scale=1920:1080:flags=lanczos,unsharp=3:3:0.5:3:3:0.0")
    elif broll_role == "illustrate_abstraction":
        filters.append("colorbalance=bs=0.05:bm=0.03")

    if chapter_shift:
        filters.append("fade=t=in:st=0:d=0.35")
    if is_final_shot and duration_sec > 1.2:
        filters.append(f"fade=t=out:st={max(duration_sec - 0.6, 0.2):.3f}:d=0.60")

    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{start_sec:.3f}", "-i", str(src)]
    if callout_png and callout_png.exists():
        cmd.extend(["-loop", "1", "-i", str(callout_png)])
        base_f = ",".join(filters) if filters else "null"
        fc = f"[0:v]{base_f},format=rgba[b];[b][1:v]overlay=0:0:shortest=1:format=auto,format=yuv420p[vout]"
        cmd.extend(["-t", f"{duration_sec:.3f}", "-filter_complex", fc, "-map", "[vout]"])
    else:
        filters.append("format=yuv420p")
        cmd.extend(["-t", f"{duration_sec:.3f}", "-vf", ",".join(filters)])

    cmd.extend(["-an", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20", "-bf", "0", str(dst)])
    return subprocess.run(cmd, check=False).returncode == 0


def main() -> int:
    parser = argparse.ArgumentParser(description="00e_human_guard_trimmer for EP10COLDSEEPS")
    parser.add_argument("--episode", default="EP10COLDSEEPS", help="Episode ID")
    args = parser.parse_args()

    logger = setup_logger("00e_human_guard")
    paths = get_episode_paths(args.episode)
    spec = load_episode_spec(args.episode)
    max_shot_sec = float(spec.get("max_shot_sec", 8.0))
    min_shot_sec = float(spec.get("min_shot_sec", 3.0))

    plan_path = paths["workcache_dir"] / "visual_plan.json"
    if not plan_path.exists():
        logger.error("Missing %s. Run 01_smart_visual_planner.py first.", plan_path)
        return 1
    plan = read_json(plan_path)

    manifest_assets: dict[str, dict[str, Any]] = {}
    if paths["manifest_path"].exists():
        manifest = read_json(paths["manifest_path"])
        manifest_assets = {a["asset_id"]: a for a in manifest.get("assets", [])}

    guarded_dir = paths["guarded_assets_dir"]
    guarded_dir.mkdir(parents=True, exist_ok=True)

    guarded_segments: list[dict[str, Any]] = []
    rejected_segments: list[dict[str, Any]] = []
    trimmed_count = 0
    trim_cache: dict[tuple[str, float, float], Path] = {}

    total_segs = len(plan.get("segments", []))
    for idx, seg in enumerate(plan.get("segments", [])):
        asset_id = seg["asset_id"]
        meta = manifest_assets.get(asset_id, {})
        lic = str(meta.get("license_status", "verified_local")).lower()
        watermarked = bool(meta.get("has_watermark", False))

        if watermarked or lic not in ALLOWED_LICENSES:
            reason = "watermarked" if watermarked else f"invalid_license:{lic}"
            rejected_segments.append({"segment_id": seg["segment_id"], "asset_id": asset_id, "reason": reason})
            continue

        dur = float(seg["duration_sec"])
        src_in = float(seg["source_in_sec"])
        src_out = float(seg["source_out_sec"])
        tl_start = float(seg["timeline_start_sec"])
        tl_end = float(seg["timeline_end_sec"])

        if dur > max_shot_sec:
            dur = max_shot_sec
            src_out = round(src_in + dur, 3)
            tl_end = round(tl_start + dur, 3)
            trimmed_count += 1
        elif dur < min_shot_sec:
            dur = round(dur, 3)

        proxy_rel = seg.get("proxy_path") or meta.get("proxy_path", "")
        proxy_abs = (paths["workspace_root"] / proxy_rel).resolve() if proxy_rel else None
        out_clip = guarded_dir / f"{seg['segment_id']}.mp4"

        materialized = False
        chapter_shift = bool(seg.get("chapter_shift", False))
        broll_role = str(seg.get("broll_role", "atmospheric_anchor"))
        is_final_shot = (idx == total_segs - 1)
        callout_text = str(seg.get("callout_text", "")).strip()
        callout_mode = str(seg.get("callout_mode", "title"))
        callout_png: Path | None = None
        if callout_text:
            cand_png = paths["workcache_dir"] / "callouts" / f"{seg['segment_id']}.png"
            renderer = paths["workspace_root"] / "scripts" / "render_callout_png.py"
            if renderer.exists():
                r_proc = subprocess.run(
                    ["python3", str(renderer), "--text", callout_text, "--mode", callout_mode, "--output", str(cand_png)],
                    capture_output=True,
                    check=False,
                )
                if r_proc.returncode == 0 and cand_png.exists():
                    callout_png = cand_png

        if proxy_abs and proxy_abs.exists():
            cache_key = (asset_id, round(src_in, 2), round(dur, 2), chapter_shift, broll_role, is_final_shot, str(callout_png or ""))
            if cache_key in trim_cache and trim_cache[cache_key].exists():
                shutil.copy2(trim_cache[cache_key], out_clip)
                materialized = True
            else:
                if trim_proxy_clip(
                    proxy_abs,
                    out_clip,
                    src_in,
                    dur,
                    chapter_shift=chapter_shift,
                    broll_role=broll_role,
                    is_final_shot=is_final_shot,
                    callout_png=callout_png,
                ):
                    trim_cache[cache_key] = out_clip
                    materialized = True

        guarded_segments.append(
            {
                **seg,
                "duration_sec": round(dur, 3),
                "source_out_sec": src_out,
                "timeline_end_sec": tl_end,
                "human_guard_verified": True,
                "guarded_clip": str(out_clip.relative_to(paths["workspace_root"])),
                "materialized": materialized,
            }
        )

    guarded_plan = {
        **plan,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "guard_summary": {
            "approved_segments": len(guarded_segments),
            "rejected_segments": len(rejected_segments),
            "trimmed_segments": trimmed_count,
            "materialized_clips": sum(1 for s in guarded_segments if s["materialized"]),
        },
        "rejected_segments": rejected_segments,
        "segments": guarded_segments,
    }
    out_path = paths["workcache_dir"] / "guarded_visual_plan.json"
    write_json(out_path, guarded_plan)
    logger.info(
        "Wrote %s (%d approved, %d rejected, %d trimmed, %d materialized in %s)",
        out_path,
        len(guarded_segments),
        len(rejected_segments),
        trimmed_count,
        guarded_plan["guard_summary"]["materialized_clips"],
        guarded_dir,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
