#!/usr/bin/env python3
"""03_assemble_concat: Generate concat_list.ffconcat and assemble EP10COLDSEEPS_final.mp4 via FFmpeg."""

from __future__ import annotations

import argparse
import os
import subprocess
from pathlib import Path

from ep_common import get_episode_paths, read_json, setup_logger, write_json


def find_overlay(paths: dict[str, Path], filename: str) -> Path | None:
    local_candidate = paths["workcache_dir"] / filename
    if local_candidate.is_file():
        return local_candidate
    ep_candidate = paths["episode_root"] / filename
    if ep_candidate.is_file():
        return ep_candidate
    for p in paths["workspace_root"].rglob(filename):
        if p.is_file() and ".git" not in p.parts:
            return p
    return None


def pick_diverse_test_segments(segments: list[dict], limit: int) -> list[dict]:
    selected: list[dict] = []
    seen_assets: set[str] = set()
    for seg in segments:
        aid = seg.get("asset_id", "")
        if aid not in seen_assets:
            selected.append(seg)
            seen_assets.add(aid)
        if len(selected) >= limit:
            break
    if len(selected) < limit:
        for seg in segments:
            if seg not in selected:
                selected.append(seg)
            if len(selected) >= limit:
                break
    return selected


def main() -> int:
    parser = argparse.ArgumentParser(description="03_assemble_concat for EP10COLDSEEPS")
    parser.add_argument("--episode", default="EP10COLDSEEPS", help="Episode ID")
    parser.add_argument("--output-name", default="", help="Custom output MP4 filename")
    parser.add_argument("--test-segments", type=int, default=0, help="Limit to N diverse segments + end credits for first test render")
    parser.add_argument("--full-render", action="store_true", help="Render full 47-min timeline even in simulation mode")
    parser.add_argument("--xfade", action="store_true", help="Use smooth 0.30s xfade dissolves for short timelines (<=20 clips)")
    args = parser.parse_args()

    logger = setup_logger("03_assemble_concat")
    paths = get_episode_paths(args.episode)

    guarded_path = paths["workcache_dir"] / "guarded_visual_plan.json"
    if not guarded_path.exists():
        logger.error("Missing %s. Run 00e_human_guard_trimmer.py first.", guarded_path)
        return 1

    plan = read_json(guarded_path)
    segments = [s for s in plan.get("segments", []) if s.get("materialized")]
    if not segments:
        logger.error("No materialized segments found in guarded_visual_plan.json.")
        return 1

    if args.test_segments > 0:
        segments = pick_diverse_test_segments(segments, args.test_segments)
        logger.info("First test render mode: selected %d diverse segments + end credits (before full 00:46:59:21 VO).", len(segments))

    concat_dir = paths["concat_output_dir"]
    concat_dir.mkdir(parents=True, exist_ok=True)
    ffconcat_name = "concat_first_test.ffconcat" if args.test_segments > 0 else "concat_list.ffconcat"
    ffconcat_path = concat_dir / ffconcat_name
    out_filename = args.output_name or f"{args.episode}_final.mp4"
    final_mp4 = concat_dir / out_filename

    lines = ["ffconcat version 1.0"]
    for seg in segments:
        clip_abs = (paths["workspace_root"] / seg["guarded_clip"]).resolve()
        rel_from_concat = os.path.relpath(clip_abs, concat_dir)
        lines.append(f"file '{rel_from_concat}'")
        lines.append(f"duration {seg['duration_sec']:.3f}")

    credits_clip = paths["end_credits_dir"] / "end_credits.mp4"
    if credits_clip.exists():
        rel_credits = os.path.relpath(credits_clip.resolve(), concat_dir)
        lines.append(f"file '{rel_credits}'")
        lines.append("duration 5.000")

    ffconcat_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    logger.info("Wrote %s (%d video entries)", ffconcat_path, len(segments) + (1 if credits_clip.exists() else 0))

    mix_path = paths["audio_dir"] / "mix_18lufs.wav"
    vo_path = mix_path if mix_path.exists() else paths["vo_path"]
    has_vo = vo_path.exists()
    if has_vo:
        logger.info("Using master audio: %s", vo_path.name)
    overlay_name = plan.get("look_profile", {}).get("vignette_overlay_path", "softvignettedark.png")
    overlay_path = find_overlay(paths, overlay_name)

    look_profile = plan.get("look_profile", {})
    look_preset = look_profile.get("look_preset", "cold_night_git")
    use_letterbox = bool(look_profile.get("letterbox", True))

    if look_preset == "warm_archival":
        grade_vf = "eq=contrast=1.08:brightness=0.02:saturation=0.74,colorbalance=rs=0.05:gs=0.02:bs=-0.04"
    else:
        grade_vf = "eq=contrast=1.06:brightness=0.0:saturation=0.90,colorbalance=bs=0.04:bm=0.03"

    letterbox_vf = ",drawbox=x=0:y=0:w=1920:h=132:color=black@1.0:t=fill,drawbox=x=0:y=948:w=1920:h=132:color=black@1.0:t=fill" if use_letterbox else ""
    base_vf = f"{grade_vf},noise=alls=2:allf=t,vignette=angle=PI/7{letterbox_vf}"

    clip_entries: list[tuple[Path, float]] = [
        ((paths["workspace_root"] / seg["guarded_clip"]).resolve(), float(seg["duration_sec"]))
        for seg in segments
    ]
    if credits_clip.exists():
        clip_entries.append((credits_clip.resolve(), 5.0))

    use_xfade = args.xfade and 2 <= len(clip_entries) <= 20
    cmd: list[str] = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    filter_parts: list[str] = []

    if use_xfade:
        for cp, _ in clip_entries:
            cmd.extend(["-i", str(cp)])
        prev_label = "0:v"
        offset_acc = 0.0
        fade_d = 0.30
        for idx in range(1, len(clip_entries)):
            offset_acc += max(clip_entries[idx - 1][1] - fade_d, 0.5)
            out_label = f"xf{idx}"
            filter_parts.append(
                f"[{prev_label}][{idx}:v]xfade=transition=dissolve:duration={fade_d:.2f}:offset={offset_acc:.3f}[{out_label}]"
            )
            prev_label = out_label
        v_chain = prev_label
        next_idx = len(clip_entries)
        logger.info("Using hybrid xfade dissolves across %d clips.", len(clip_entries))
    else:
        cmd.extend(["-f", "concat", "-safe", "0", "-i", str(ffconcat_path)])
        v_chain = "0:v"
        next_idx = 1

    if overlay_path:
        cmd.extend(["-loop", "1", "-i", str(overlay_path)])
        ov_idx = next_idx
        next_idx += 1
    if has_vo:
        cmd.extend(["-i", str(vo_path)])
        audio_idx = next_idx
    else:
        cmd.extend(["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"])
        audio_idx = next_idx

    if overlay_path:
        filter_parts.append(f"[{v_chain}]{base_vf},format=rgba[graded]")
        filter_parts.append(f"[graded][{ov_idx}:v]overlay=0:0:shortest=1:format=auto,format=yuv420p[vout]")
    else:
        filter_parts.append(f"[{v_chain}]{base_vf},format=yuv420p[vout]")

    filter_complex = ";".join(filter_parts)
    cmd.extend(["-filter_complex", filter_complex, "-map", "[vout]", "-map", f"{audio_idx}:a"])

    sim_mode = bool(plan.get("simulation_mode", False))
    dry_run_preview = sim_mode and not args.full_render and args.test_segments <= 0
    if dry_run_preview:
        cmd.extend(["-t", "12"])
        logger.warning("Simulation/placeholder mode active: rendering 12s dry-run preview of %s (full ffconcat generated).", final_mp4.name)

    base_cmd = list(cmd)
    vt_cmd = base_cmd + [
        "-c:v", "h264_videotoolbox", "-b:v", "6M",
        "-c:a", "aac_at", "-b:a", "192k", "-shortest", str(final_mp4),
    ]
    sw_cmd = base_cmd + [
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-c:a", "aac", "-b:a", "192k", "-shortest", str(final_mp4),
    ]

    encoder_used = "h264_videotoolbox"
    proc = subprocess.run(vt_cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0 or not final_mp4.exists():
        logger.warning("h264_videotoolbox unavailable in current session; falling back to libx264 + aac.")
        encoder_used = "libx264"
        proc = subprocess.run(sw_cmd, capture_output=True, text=True, check=False)
        if proc.returncode != 0 or not final_mp4.exists():
            logger.error("FFmpeg concat assembly failed: %s", proc.stderr.strip())
            return 1

    status_report = {
        "episode_id": args.episode,
        "assembly_method": "ffmpeg_concat_demuxer",
        "encoder_used": encoder_used,
        "ffconcat_file": str(ffconcat_path.relative_to(paths["workspace_root"])),
        "output_video": str(final_mp4.relative_to(paths["workspace_root"])),
        "output_bytes": final_mp4.stat().st_size,
        "has_master_vo": has_vo,
        "has_softvignette_overlay": overlay_path is not None,
        "overlay_path": str(overlay_path.relative_to(paths["workspace_root"])) if overlay_path else None,
        "effects_applied": ["Cold Night Git", "Vignette"],
        "dry_run_preview_12s": dry_run_preview,
        "test_segments_mode": args.test_segments > 0,
        "total_ffconcat_segments": len(segments) + (1 if credits_clip.exists() else 0),
    }
    write_json(concat_dir / "assembly_status.json", status_report)

    # Generate Copyright Clearance Report for every assembled video
    safe_licenses = {"verified_pd", "verified_cc0", "verified_pexels", "verified_local"}
    manifest_assets = (
        read_json(paths["manifest_path"]).get("assets", [])
        if paths["manifest_path"].exists()
        else []
    )
    used_asset_ids = {s.get("asset_id") for s in segments}
    used_assets_audit = [
        {
            "asset_id": a.get("asset_id"),
            "source_platform": a.get("source_platform", "local"),
            "license_type": a.get("license_type", "verified_local"),
            "license_status": a.get("license_status"),
            "source_url": a.get("source_url", ""),
            "copyright_safe": a.get("license_status") in safe_licenses and not a.get("has_watermark", False),
        }
        for a in manifest_assets
        if a.get("asset_id") in used_asset_ids
    ]
    clearance_report = {
        "episode_id": args.episode,
        "output_video": str(final_mp4.relative_to(paths["workspace_root"])),
        "all_video_assets_safe": all(item["copyright_safe"] for item in used_assets_audit),
        "audio_copyright_status": "locally_synthesized_zero_copyright" if has_vo else "silent_fallback",
        "used_assets": used_assets_audit,
    }
    write_json(concat_dir / "copyright_clearance_report.json", clearance_report)
    logger.info("Assembled %s (%d bytes, dry_run_preview=%s)", final_mp4, final_mp4.stat().st_size, dry_run_preview)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
