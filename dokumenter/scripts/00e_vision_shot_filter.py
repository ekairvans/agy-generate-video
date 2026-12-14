#!/usr/bin/env python3
"""00e_vision_shot_filter: Score and filter shot candidates for quality and safe licensing."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from typing import Any

from ep_common import get_episode_paths, read_json, setup_logger, write_json

# Strict zero-copyright / Content-ID safe licenses only (Public Domain, CC0, Pexels, Local)
ALLOWED_LICENSES = {"verified_pd", "verified_cc0", "verified_pexels", "verified_local"}
DISALLOWED_SOURCES = {"youtube_bulk_scrape", "youtube_random", "unknown_scrape", "shutterstock", "gettyimages"}
MIN_DURATION_SEC = 3.0
MIN_WIDTH = 1280
MIN_HEIGHT = 720


def evaluate_candidate(cand: dict[str, Any]) -> tuple[bool, float, str]:
    source_type = str(cand.get("source_type", "")).lower()
    license_status = str(cand.get("license_status", "")).lower()
    if source_type in DISALLOWED_SOURCES:
        return False, 0.0, f"disallowed_source:{source_type}"
    if license_status not in ALLOWED_LICENSES:
        return False, 0.0, f"unverified_license:{license_status}"

    dur = float(cand.get("duration_sec", 0.0))
    width = int(cand.get("width", 0))
    height = int(cand.get("height", 0))
    if dur < MIN_DURATION_SEC:
        return False, 0.0, f"too_short:{dur}s"
    if width < MIN_WIDTH or height < MIN_HEIGHT:
        return False, 0.0, f"low_res:{width}x{height}"

    aspect = width / max(height, 1)
    if not (1.60 <= aspect <= 1.90):
        return False, 0.0, f"non_16_9_aspect:{aspect:.2f}"

    relevance = float(cand.get("relevance_score", 0.5))
    res_bonus = 1.0 if (width >= 1920 and height >= 1080) else 0.5
    dur_bonus = min(dur / 30.0, 1.0)
    vision_score = round(relevance * 2.0 + res_bonus + dur_bonus, 3)
    return True, vision_score, "approved"


def main() -> int:
    parser = argparse.ArgumentParser(description="00e_vision_shot_filter for EP10COLDSEEPS")
    parser.add_argument("--episode", default="EP10COLDSEEPS", help="Episode ID")
    args = parser.parse_args()

    logger = setup_logger("00e_vision_shot_filter")
    paths = get_episode_paths(args.episode)
    in_path = paths["workcache_dir"] / "planner_matches.json"
    if not in_path.exists():
        logger.error("Missing input %s. Run 01_visual_planner.py first.", in_path)
        return 1

    planner_data = read_json(in_path)
    filtered_segments: list[dict[str, Any]] = []
    total_approved = 0
    total_rejected = 0

    for seg in planner_data.get("segments", []):
        approved: list[dict[str, Any]] = []
        rejected: list[dict[str, str]] = []
        for cand in seg.get("candidates", []):
            ok, score, reason = evaluate_candidate(cand)
            if ok:
                approved.append({**cand, "vision_score": score, "filter_status": reason})
                total_approved += 1
            else:
                rejected.append({"asset_id": cand.get("asset_id", "?"), "reason": reason})
                total_rejected += 1
        approved.sort(key=lambda c: (-c["vision_score"], c["asset_id"]))
        filtered_segments.append(
            {
                "segment_index": seg["segment_index"],
                "start_sec": seg["start_sec"],
                "end_sec": seg["end_sec"],
                "text": seg["text"],
                "desired_priority_type": seg.get("desired_priority_type", "ambient_deep_sea"),
                "matched_terms": seg.get("matched_terms", []),
                "approved_candidates": approved,
                "rejected_count": len(rejected),
            }
        )

    out_path = paths["workcache_dir"] / "vision_candidates.json"
    filtered_mirror = paths["vision_filtered_dir"] / "vision_candidates.json"
    payload = {
        "episode_id": args.episode,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "target_duration_tc": planner_data.get("target_duration_tc"),
        "target_duration_sec": planner_data.get("target_duration_sec"),
        "fps": planner_data.get("fps", 30.0),
        "simulation_mode": planner_data.get("simulation_mode", False),
        "summary": {
            "segment_count": len(filtered_segments),
            "approved_candidates": total_approved,
            "rejected_candidates": total_rejected,
        },
        "segments": filtered_segments,
    }
    write_json(out_path, payload)
    write_json(filtered_mirror, payload)
    logger.info(
        "Wrote %s (%d segments, %d approved, %d rejected)",
        out_path,
        len(filtered_segments),
        total_approved,
        total_rejected,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
