#!/usr/bin/env python3
"""01_visual_planner: Map narration.srt segments & abyssglossary.json to proxy candidates."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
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

PRIORITY_WEIGHT = {"species": 3, "map_or_chart": 2, "ambient_deep_sea": 1}
PROXY_EXTS = {".mp4", ".mov", ".mkv"}

SIMULATED_PROXIES: list[dict[str, Any]] = [
    {"asset_id": "01.01", "filename": "01.01.mp4", "tags": ["bathymetry", "ocean floor map", "in the deep"], "priority_type": "map_or_chart", "duration_sec": 34.0},
    {"asset_id": "01.02", "filename": "01.02.mp4", "tags": ["bathymetry", "continental slope", "depth profile"], "priority_type": "map_or_chart", "duration_sec": 28.0},
    {"asset_id": "01.03", "filename": "01.03.mp4", "tags": ["cold seep", "methane plume", "bubbles"], "priority_type": "ambient_deep_sea", "duration_sec": 42.0},
    {"asset_id": "01.04", "filename": "01.04.mp4", "tags": ["lizardfish", "bathysaurus", "deep sea lizardfish"], "priority_type": "species", "duration_sec": 26.0},
    {"asset_id": "01.05", "filename": "01.05.mp4", "tags": ["shrimp", "alvinocaridid", "cold seep crustaceans"], "priority_type": "species", "duration_sec": 30.0},
    {"asset_id": "01.06", "filename": "01.06.mp4", "tags": ["sunfish", "mola mola", "ocean sunfish"], "priority_type": "species", "duration_sec": 32.0},
    {"asset_id": "01.07", "filename": "01.07.mp4", "tags": ["tube worm", "vestimentiferan", "chemosynthetic"], "priority_type": "species", "duration_sec": 36.0},
    {"asset_id": "01.08", "filename": "01.08.mp4", "tags": ["mussel", "bathymodiolus", "mussel bed"], "priority_type": "species", "duration_sec": 29.0},
    {"asset_id": "01.09", "filename": "01.09.mp4", "tags": ["brine pool", "underwater lake", "halocline"], "priority_type": "ambient_deep_sea", "duration_sec": 38.0},
    {"asset_id": "01.10", "filename": "01.10.mp4", "tags": ["methane hydrate", "gas clathrate", "flammable ice"], "priority_type": "ambient_deep_sea", "duration_sec": 25.0},
    {"asset_id": "01.11", "filename": "01.11.mp4", "tags": ["marine snow", "abyssal plain", "rov", "midnight zone"], "priority_type": "ambient_deep_sea", "duration_sec": 45.0},
    {"asset_id": "01.12", "filename": "01.12.mp4", "tags": ["cold seep", "abyssal darkness", "seafloor"], "priority_type": "ambient_deep_sea", "duration_sec": 40.0},
]

FALLBACK_CUE_TEMPLATES: list[tuple[str, str]] = [
    ("bathymetry", "IN THE DEEP along the continental slope, bathymetric sonar reveals a hidden trench."),
    ("cold_seeps", "Cold seeps release methane bubbles slowly from the fractured ocean floor."),
    ("methane_hydrate", "Below the sediment, methane hydrate forms frozen clathrate layers under crushing pressure."),
    ("tube_worm", "Dense colonies of chemosynthetic tube worms anchor around the cold seep vents."),
    ("chemosynthetic_mussel", "Bathymodiolus seep mussels carpet the carbonate rocks in complete darkness."),
    ("shrimp", "Translucent deep sea shrimp swarm near the chemical plumes to graze on bacteria."),
    ("lizardfish", "Resting motionless on the sediment, a deep-sea lizardfish waits to ambush passing prey."),
    ("brine_pool", "An eerie underwater lake known as a subsea brine pool forms a sharp halocline shoreline."),
    ("sunfish", "Far above in the twilight waters, an ocean sunfish dives toward the cold deep boundary."),
    ("abyssal_ambient", "Marine snow drifts endlessly across the abyssal plain under the ROV spotlight."),
]


def parse_srt(srt_path: Path) -> list[dict[str, Any]]:
    content = srt_path.read_text(encoding="utf-8", errors="ignore").strip()
    blocks = re.split(r"\r?\n\r?\n+", content)
    segments: list[dict[str, Any]] = []
    for idx, block in enumerate(blocks, start=1):
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if len(lines) < 2:
            continue
        tc_line = lines[1] if "-->" in lines[1] else lines[0]
        if "-->" not in tc_line:
            continue
        start_tc, end_tc = [p.strip() for p in tc_line.split("-->", 1)]
        text_lines = lines[2:] if "-->" in lines[1] else lines[1:]
        segments.append(
            {
                "segment_index": idx,
                "start_sec": parse_timecode_to_sec(start_tc),
                "end_sec": parse_timecode_to_sec(end_tc),
                "text": " ".join(text_lines),
                "source": "narration.srt",
            }
        )
    return segments


def build_fallback_segments(target_sec: float, chunk_sec: float = 120.0) -> list[dict[str, Any]]:
    segments: list[dict[str, Any]] = []
    t = 0.0
    idx = 1
    while t < target_sec - 0.01:
        end_t = min(round(t + chunk_sec, 3), target_sec)
        _, text = FALLBACK_CUE_TEMPLATES[(idx - 1) % len(FALLBACK_CUE_TEMPLATES)]
        segments.append(
            {
                "segment_index": idx,
                "start_sec": round(t, 3),
                "end_sec": end_t,
                "text": text,
                "source": "fallback_structured",
            }
        )
        t = end_t
        idx += 1
    return segments


def probe_proxy_file(path: Path) -> dict[str, Any]:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration:stream=codec_name,width,height,r_frame_rate",
        "-select_streams",
        "v:0",
        "-of",
        "json",
        str(path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    width, height, fps, dur, codec = 1920, 1080, 30.0, 20.0, "h264"
    if proc.returncode == 0:
        try:
            data = json.loads(proc.stdout)
            dur = float(data.get("format", {}).get("duration") or dur)
            streams = data.get("streams", [])
            if streams:
                s = streams[0]
                width = int(s.get("width") or width)
                height = int(s.get("height") or height)
                codec = str(s.get("codec_name") or codec)
                r_fps = str(s.get("r_frame_rate") or "30/1")
                if "/" in r_fps:
                    num, den = r_fps.split("/", 1)
                    if float(den) > 0:
                        fps = round(float(num) / float(den), 3)
        except (ValueError, TypeError):
            pass
    stem_tokens = [tok for tok in re.split(r"[^a-z0-9]+", path.stem.lower()) if tok]
    return {
        "asset_id": path.stem,
        "filename": path.name,
        "local_path": str(path),
        "tags": stem_tokens,
        "priority_type": "ambient_deep_sea",
        "duration_sec": round(dur, 3),
        "width": width,
        "height": height,
        "fps": fps,
        "codec": codec,
        "source_type": "pexels",
        "license_status": "verified_pexels",
        "simulated": False,
    }


def load_proxy_pool(paths: dict[str, Path], logger: Any) -> tuple[list[dict[str, Any]], bool]:
    manifest_path = paths["manifest_path"]
    if manifest_path.exists():
        manifest = read_json(manifest_path)
        manifest_assets = manifest.get("assets", [])
        if manifest_assets:
            pool: list[dict[str, Any]] = []
            for a in manifest_assets:
                proxy_rel = a.get("proxy_path") or a.get("local_path", "")
                proxy_abs = (paths["workspace_root"] / proxy_rel).resolve() if proxy_rel else Path("")
                pool.append(
                    {
                        "asset_id": a["asset_id"],
                        "filename": proxy_abs.name if proxy_rel else f"Proxy {a['asset_id']}.mp4",
                        "local_path": str(proxy_abs),
                        "proxy_path": proxy_rel,
                        "tags": a.get("tags", []),
                        "priority_type": a.get("priority_type", "ambient_deep_sea"),
                        "duration_sec": float(a.get("duration_sec", 8.0)),
                        "width": int(a.get("width", 1920)),
                        "height": int(a.get("height", 1080)),
                        "fps": float(a.get("fps", 30.0)),
                        "codec": "h264",
                        "source_type": a.get("source_type", "local_overlay"),
                        "license_status": a.get("license_status", "verified_local"),
                        "has_watermark": bool(a.get("has_watermark", False)),
                        "simulated": bool(a.get("is_placeholder", False)),
                    }
                )
            logger.info("Loaded %d asset(s) from %s", len(pool), manifest_path)
            return pool, any(p["simulated"] for p in pool)

    proxies_dir = paths["proxies_dir"]
    if proxies_dir.exists():
        files = sorted(p for p in proxies_dir.iterdir() if p.is_file() and p.suffix.lower() in PROXY_EXTS)
        if files:
            logger.info("Found %d proxy video(s) in %s", len(files), proxies_dir)
            return [probe_proxy_file(f) for f in files], False

    logger.warning("Proxy folder %s is missing or empty; using simulated proxy pool.", proxies_dir)
    pool = []
    for item in SIMULATED_PROXIES:
        pool.append(
            {
                "asset_id": item["asset_id"],
                "filename": item["filename"],
                "local_path": str(proxies_dir / item["filename"]),
                "tags": item["tags"],
                "priority_type": item["priority_type"],
                "duration_sec": item["duration_sec"],
                "width": 1920,
                "height": 1080,
                "fps": 30.0,
                "codec": "h264",
                "source_type": "pexels",
                "license_status": "verified_pexels",
                "has_watermark": False,
                "simulated": True,
            }
        )
    return pool, True


def match_segment(
    segment: dict[str, Any],
    glossary_entries: list[dict[str, Any]],
    proxy_pool: list[dict[str, Any]],
) -> dict[str, Any]:
    text_lower = segment["text"].lower()
    matched_terms: list[dict[str, Any]] = []
    for entry in glossary_entries:
        hits = [alias for alias in entry.get("aliases", []) if alias.lower() in text_lower]
        if hits:
            matched_terms.append(
                {
                    "term_id": entry["term_id"],
                    "priority_type": entry["priority_type"],
                    "matched_aliases": hits,
                    "visual_keywords": entry.get("visual_keywords", []),
                    "weight": PRIORITY_WEIGHT.get(entry["priority_type"], 1),
                }
            )

    matched_terms.sort(key=lambda x: (-x["weight"], -len(x["matched_aliases"])))
    primary_term = matched_terms[0] if matched_terms else None
    desired_priority = primary_term["priority_type"] if primary_term else "ambient_deep_sea"
    search_tokens = set()
    for mt in matched_terms:
        search_tokens.add(mt["term_id"].replace("_", " "))
        for kw in mt["visual_keywords"]:
            search_tokens.update(kw.lower().split())
        for al in mt["matched_aliases"]:
            search_tokens.add(al.lower())

    candidates: list[dict[str, Any]] = []
    for proxy in proxy_pool:
        proxy_tag_str = " ".join(proxy.get("tags", [])).lower()
        overlap = sum(1 for tok in search_tokens if tok in proxy_tag_str)
        type_bonus = 2.0 if proxy.get("priority_type") == desired_priority else 0.0
        score = round(overlap + type_bonus, 3)
        if score > 0 or proxy.get("priority_type") == "ambient_deep_sea":
            candidates.append(
                {
                    **proxy,
                    "relevance_score": score if score > 0 else 0.5,
                    "matched_priority_type": desired_priority,
                }
            )

    candidates.sort(key=lambda c: (-c["relevance_score"], c["asset_id"]))
    return {
        **segment,
        "matched_terms": matched_terms,
        "desired_priority_type": desired_priority,
        "candidates": candidates[:5],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="01_visual_planner for deep-sea episodes")
    parser.add_argument("--episode", default="EP10COLDSEEPS", help="Episode ID")
    parser.add_argument("--fps", type=float, default=None, help="Timeline FPS (defaults to episode_spec.json)")
    parser.add_argument("--target-tc", default=None, help="Target duration timecode HH:MM:SS:FF (defaults to episode_spec.json)")
    args = parser.parse_args()

    logger = setup_logger("01_visual_planner")
    paths = get_episode_paths(args.episode)
    spec = load_episode_spec(args.episode)
    target_tc = args.target_tc or spec.get("target_duration", DEFAULT_TARGET_TC)
    fps = float(args.fps or spec.get("fps", DEFAULT_FPS))
    target_sec = parse_timecode_to_sec(target_tc, fps=fps)

    if not paths["glossary_path"].exists():
        logger.error("Missing glossary: %s", paths["glossary_path"])
        return 1
    glossary = read_json(paths["glossary_path"])
    entries = glossary.get("entries", [])
    logger.info("Loaded %d glossary entries from %s", len(entries), paths["glossary_path"])

    srt_candidates = [
        paths["srt_path"],
        paths["episode_root"] / "narration.srt",
    ]
    srt_path = next((p for p in srt_candidates if p.exists()), None)
    if srt_path:
        segments = parse_srt(srt_path)
        logger.info("Loaded %d segments from %s", len(segments), srt_path)
    else:
        segments = build_fallback_segments(target_sec)
        logger.warning("narration.srt not found; generated %d structured fallback segments (%.2fs)", len(segments), target_sec)

    proxy_pool, sim_mode = load_proxy_pool(paths, logger)
    mapped_segments = [match_segment(seg, entries, proxy_pool) for seg in segments]

    out_path = paths["workcache_dir"] / "planner_matches.json"
    payload = {
        "episode_id": args.episode,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "target_duration_tc": args.target_tc,
        "target_duration_sec": target_sec,
        "fps": args.fps,
        "simulation_mode": sim_mode,
        "segment_count": len(mapped_segments),
        "segments": mapped_segments,
    }
    write_json(out_path, payload)
    logger.info("Wrote %s (%d segments, simulation_mode=%s)", out_path, len(mapped_segments), sim_mode)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
