#!/usr/bin/env python3
"""01_smart_visual_planner: Build dynamic, non-repeating visual_plan.json for Mac concat assembly."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from typing import Any

from ep_common import (
    DEFAULT_FPS,
    DEFAULT_TARGET_TC,
    get_episode_paths,
    load_episode_spec,
    parse_timecode_to_sec,
    read_json,
    setup_logger,
    write_json,
)

DEFAULT_SHOT_LEN_SEC = 7.5
MIN_SHOT_LEN_SEC = 3.0


def pick_non_repeating_candidate(
    candidates: list[dict[str, Any]],
    prev_asset_id: str | None,
    prev_priority_type: str | None,
    shot_idx: int,
) -> dict[str, Any]:
    if not candidates:
        raise ValueError("No approved candidates available for segment")
    non_repeat = [c for c in candidates if c["asset_id"] != prev_asset_id]
    pool = non_repeat if non_repeat else candidates
    # Prefer visual texture contrast (different priority_type from previous shot) when available
    contrast_pool = [c for c in pool if c.get("priority_type") != prev_priority_type]
    final_pool = contrast_pool if contrast_pool else pool
    return final_pool[shot_idx % len(final_pool)]


def build_shots(
    segments: list[dict[str, Any]],
    target_sec: float,
    max_shot_sec: float,
    scenario_scenes: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    planned_shots: list[dict[str, Any]] = []
    prev_asset_id: str | None = None
    prev_priority_type: str | None = None
    asset_cursor: dict[str, float] = {}
    shot_counter = 1
    scene_map = {i + 1: sc for i, sc in enumerate(scenario_scenes or [])}

    for seg in segments:
        seg_start = float(seg["start_sec"])
        seg_end = min(float(seg["end_sec"]), target_sec)
        if seg_end <= seg_start:
            continue
        candidates = seg.get("approved_candidates", [])
        if not candidates:
            continue

        matched_terms = seg.get("matched_terms", [])
        glossary_term = matched_terms[0]["term_id"] if matched_terms else "abyssal_ambient"
        sc_meta = scene_map.get(seg["segment_index"], {})
        energy_wave = sc_meta.get("energy_wave", "steady")
        retention_role = sc_meta.get("retention_role", "narrative_flow")
        chapter_title = str(sc_meta.get("chapter") or "")

        cursor_t = seg_start
        local_idx = 0
        while cursor_t < seg_end - 0.001:
            remaining = round(seg_end - cursor_t, 3)
            # Reference ATLANTIS rhythm: brisk 3-4.2s cuts in first 30s hook, then calm 6.5-11s storytelling
            if cursor_t < 30.0:
                wave_shot_cap = 4.2
            elif energy_wave in ("rising_curiosity", "peak_tension"):
                wave_shot_cap = min(max_shot_sec, 6.5)
            else:
                wave_shot_cap = max_shot_sec
            cand = pick_non_repeating_candidate(candidates, prev_asset_id, prev_priority_type, local_idx)
            asset_id = cand["asset_id"]
            clip_dur = float(cand.get("duration_sec", 20.0))

            shot_dur = min(wave_shot_cap, remaining, max(MIN_SHOT_LEN_SEC, clip_dur * 0.5))
            if remaining - shot_dur < MIN_SHOT_LEN_SEC and remaining <= wave_shot_cap + MIN_SHOT_LEN_SEC:
                shot_dur = remaining
            shot_dur = round(shot_dur, 3)
            next_t = min(round(cursor_t + shot_dur, 3), seg_end)
            actual_dur = round(next_t - cursor_t, 3)
            if actual_dur <= 0:
                break

            src_in = asset_cursor.get(asset_id, 0.0)
            if src_in + actual_dur > clip_dur:
                src_in = 0.0
            src_out = round(min(src_in + actual_dur, clip_dur), 3)
            asset_cursor[asset_id] = src_out

            shot_id = f"seg_{shot_counter:04d}"
            is_chapter_shift = (local_idx == 0 and shot_counter > 1)
            ptype = cand.get("priority_type", "ambient_deep_sea")
            broll_role = {
                "map_or_chart": "illustrate_abstraction",
                "species": "evidence_detail",
                "ambient_deep_sea": "atmospheric_anchor",
            }.get(ptype, "atmospheric_anchor")
            if is_chapter_shift:
                cut_type = "chapter_shift"
            elif shot_counter % 3 == 0:
                cut_type = "j_cut"
            elif shot_counter % 3 == 1:
                cut_type = "l_cut"
            else:
                cut_type = "match_cut" if ptype == prev_priority_type else "action_cut"

            callout_text = ""
            callout_mode = "title"
            if shot_counter == 1 and chapter_title:
                callout_text = chapter_title
                callout_mode = "title"
            elif is_chapter_shift and (seg["segment_index"] % 4 == 0 or retention_role == "climax_and_payoff") and chapter_title:
                callout_text = chapter_title
                callout_mode = "banner"

            planned_shots.append(
                {
                    "segment_id": shot_id,
                    "narration_segment_index": seg["segment_index"],
                    "asset_id": asset_id,
                    "proxy_file": cand.get("filename", f"{asset_id}.mp4"),
                    "proxy_path": cand.get("proxy_path", f"episodes/EP10COLDSEEPS/workcache/02_proxies/{cand.get('filename', f'{asset_id}.mp4')}"),
                    "timeline_start_sec": round(cursor_t, 3),
                    "timeline_end_sec": next_t,
                    "duration_sec": actual_dur,
                    "source_in_sec": round(src_in, 3),
                    "source_out_sec": src_out,
                    "glossary_term": glossary_term,
                    "priority_type": ptype,
                    "broll_role": broll_role,
                    "cut_type": cut_type,
                    "chapter_shift": is_chapter_shift,
                    "callout_text": callout_text,
                    "callout_mode": callout_mode,
                    "audio_lead_sec": 0.5 if cut_type == "j_cut" else 0.0,
                    "audio_trail_sec": 0.5 if cut_type == "l_cut" else 0.0,
                    "motion_style": cand.get("motion_style", "gentle_zoom_in"),
                    "retention_role": retention_role,
                    "energy_wave": energy_wave,
                    "vision_score": cand.get("vision_score", 0.0),
                    "human_guard_verified": False,
                    "apply_cold_night_git": True,
                    "apply_vignette": True,
                    "concat_intermediate": f"intermediates/{shot_id}.mp4",
                    "simulated": bool(cand.get("simulated", False)),
                }
            )
            prev_asset_id = asset_id
            prev_priority_type = cand.get("priority_type")
            cursor_t = next_t
            shot_counter += 1
            local_idx += 1

    return planned_shots


def main() -> int:
    parser = argparse.ArgumentParser(description="01_smart_visual_planner for deep-sea episodes")
    parser.add_argument("--episode", default="EP10COLDSEEPS", help="Episode ID")
    parser.add_argument("--target-tc", default=None, help="Target duration timecode HH:MM:SS:FF (defaults to episode_spec.json)")
    parser.add_argument("--fps", type=float, default=None, help="Timeline FPS (defaults to episode_spec.json)")
    parser.add_argument("--max-shot-sec", type=float, default=None, help="Max dynamic shot duration (sec)")
    args = parser.parse_args()

    logger = setup_logger("01_smart_visual_planner")
    paths = get_episode_paths(args.episode)
    spec = load_episode_spec(args.episode)
    in_path = paths["workcache_dir"] / "vision_candidates.json"
    if not in_path.exists():
        logger.error("Missing input %s. Run 00e_vision_shot_filter.py first.", in_path)
        return 1

    vision_data = read_json(in_path)
    target_tc = args.target_tc or spec.get("target_duration", DEFAULT_TARGET_TC)
    fps = float(args.fps or spec.get("fps", DEFAULT_FPS))
    max_shot_sec = float(args.max_shot_sec or spec.get("max_shot_sec", DEFAULT_SHOT_LEN_SEC))
    scenario_path = paths["scripts_dir"] / "scenario.json"
    scenario_scenes = read_json(scenario_path).get("scenes", []) if scenario_path.exists() else []
    target_sec = parse_timecode_to_sec(target_tc, fps=fps)
    shots = build_shots(vision_data.get("segments", []), target_sec, max_shot_sec, scenario_scenes=scenario_scenes)

    total_planned_sec = round(sum(s["duration_sec"] for s in shots), 3)
    adjacent_repeats = sum(
        1 for i in range(1, len(shots)) if shots[i]["asset_id"] == shots[i - 1]["asset_id"]
    )
    unique_assets = sorted({s["asset_id"] for s in shots})

    concat_draft_path = paths["workcache_dir"] / "concat_draft.txt"
    concat_lines = [f"file '{s['concat_intermediate']}'" for s in shots]
    concat_draft_path.parent.mkdir(parents=True, exist_ok=True)
    concat_draft_path.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")

    visual_plan = {
        "episode_id": args.episode,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "assembly_method": "ffmpeg_concat_demuxer",
        "simulation_mode": vision_data.get("simulation_mode", False),
        "target_duration_tc": args.target_tc,
        "target_duration_range_sec": {"min": 1200, "max": 2700},
        "max_duration_sec": target_sec,
        "planned_duration_sec": total_planned_sec,
        "audio_master": {
            "path": "vomastered18lufs.wav",
            "target_lufs": -18,
        },
        "srt_path": "narration.srt",
        "glossary_path": str(paths["glossary_path"].relative_to(paths["workspace_root"])),
        "look_profile": {
            "look_preset": spec.get("look_preset", "cold_night_git"),
            "letterbox": bool(spec.get("letterbox", True)),
            "color_preset": "Warm Archival" if spec.get("look_preset") == "warm_archival" else "Cold Night Git",
            "vignette_name": "Vignette",
            "vignette_overlay_path": "softvignettedark.png",
            "vignette_opacity": 0.65,
        },
        "render_spec": {
            "width": 1920,
            "height": 1080,
            "fps": args.fps,
            "pix_fmt": "yuv420p",
            "video_encoder": "h264_videotoolbox",
            "audio_encoder": "aac_at",
        },
        "stats": {
            "total_shots": len(shots),
            "unique_assets_used": len(unique_assets),
            "adjacent_repeats": adjacent_repeats,
            "human_guard_pending": sum(1 for s in shots if not s["human_guard_verified"]),
        },
        "concat_draft_file": str(concat_draft_path.relative_to(paths["workspace_root"])),
        "segments": shots,
    }

    out_path = paths["workcache_dir"] / "visual_plan.json"
    write_json(out_path, visual_plan)
    logger.info(
        "Wrote %s: %d shots, %.2fs (%.2fm), %d unique assets, %d adjacent repeats",
        out_path,
        len(shots),
        total_planned_sec,
        total_planned_sec / 60.0,
        len(unique_assets),
        adjacent_repeats,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
