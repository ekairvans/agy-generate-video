#!/usr/bin/env python3
"""Extract individual shot panels from a composite storyboard sheet or standalone images."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from sb_common import (
    ffprobe_dimensions,
    get_project_paths,
    read_json,
    safe_sb_path,
    setup_logger,
    validate_storyboard_data,
)

logger = setup_logger("01_crop_panels")

LANCZOS_FLAGS = "lanczos+accurate_rnd+full_chroma_int"


def build_upscale_filters(src_w: int, src_h: int, target_min_long: int) -> list[str]:
    """Build multi-stage Lanczos + CAS/unsharp filters when a panel is smaller than target_min_long."""
    cur_long = max(src_w, src_h)
    if target_min_long <= 0 or cur_long >= target_min_long:
        return []

    filters: list[str] = ["hqdn3d=1.2:1.2:0:0"]
    steps = 0
    while cur_long * 2 < target_min_long and steps < 3:
        filters.append(f"scale=iw*2:ih*2:flags={LANCZOS_FLAGS}")
        filters.append("cas=strength=0.25")
        cur_long *= 2
        steps += 1

    if src_w >= src_h:
        filters.append(f"scale={target_min_long}:-2:flags={LANCZOS_FLAGS}")
    else:
        filters.append(f"scale=-2:{target_min_long}:flags={LANCZOS_FLAGS}")
    filters.append("cas=strength=0.35")
    filters.append("unsharp=5:5:0.55:5:5:0.0")
    return filters


def main() -> int:
    parser = argparse.ArgumentParser(description="Crop or collect per-shot panel images")
    parser.add_argument("--project", default="elio_hutan_ajaib", help="Storyboard project_id")
    parser.add_argument(
        "--min-res",
        type=int,
        default=1920,
        help="Minimum long-edge resolution (px) for output panels; 0 disables upscaling",
    )
    args = parser.parse_args()

    paths = get_project_paths(args.project)
    data = read_json(paths["storyboard_json"])
    errors = validate_storyboard_data(data)
    if errors:
        for err in errors:
            logger.error(err)
        return 1

    target_min_long = 0
    if args.min_res > 0:
        res_w = int(data["resolution"]["width"])
        res_h = int(data["resolution"]["height"])
        target_min_long = max(args.min_res, res_w, res_h)

    panels_dir = paths["panels_dir"]
    panels_dir.mkdir(parents=True, exist_ok=True)

    source_sheet = data.get("source_sheet")
    sheet_path: Path | None = safe_sb_path(source_sheet) if source_sheet else None
    sheet_w, sheet_h = (0, 0)
    if sheet_path is not None:
        if not sheet_path.exists():
            logger.error("source_sheet not found: %s", sheet_path)
            return 1
        sheet_w, sheet_h = ffprobe_dimensions(sheet_path)
        logger.info("Loaded source_sheet %s (%dx%d)", sheet_path.name, sheet_w, sheet_h)

    for shot in data["shots"]:
        sid = shot["shot_id"]
        out_panel = panels_dir / f"{sid}.png"

        if shot.get("image_path"):
            src = safe_sb_path(shot["image_path"])
            if not src.exists():
                logger.error("Shot %s image_path missing: %s", sid, src)
                return 1
            src_w, src_h = ffprobe_dimensions(src)
            up_filters = build_upscale_filters(src_w, src_h, target_min_long)
            if not up_filters and src.suffix.lower() == ".png":
                shutil.copy2(src, out_panel)
            else:
                cmd = ["ffmpeg", "-y", "-i", str(src)]
                if up_filters:
                    cmd.extend(["-vf", ",".join(up_filters)])
                cmd.extend(["-frames:v", "1", "-update", "1", str(out_panel)])
                subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            out_w, out_h = ffprobe_dimensions(out_panel)
            logger.info("Prepared standalone image for %s (%dx%d -> %dx%d) -> %s", sid, src_w, src_h, out_w, out_h, out_panel.name)
            continue

        crop = shot.get("crop_box")
        if not crop or sheet_path is None:
            logger.error("Shot %s needs either 'image_path' or ('source_sheet' + 'crop_box').", sid)
            return 1

        unit = crop.get("unit", "norm")
        if unit == "norm":
            cx = int(round(crop["x"] * sheet_w))
            cy = int(round(crop["y"] * sheet_h))
            cw = int(round(crop["w"] * sheet_w))
            ch = int(round(crop["h"] * sheet_h))
        else:
            cx, cy, cw, ch = int(crop["x"]), int(crop["y"]), int(crop["w"]), int(crop["h"])

        # Ensure even dimensions for downstream video encoders
        cw = max(2, cw - (cw % 2))
        ch = max(2, ch - (ch % 2))

        vf_parts = [f"crop={cw}:{ch}:{cx}:{cy}"]
        vf_parts.extend(build_upscale_filters(cw, ch, target_min_long))

        cmd = [
            "ffmpeg", "-y",
            "-i", str(sheet_path),
            "-vf", ",".join(vf_parts),
            "-frames:v", "1",
            "-update", "1",
            str(out_panel),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        out_w, out_h = ffprobe_dimensions(out_panel)
        logger.info("Cropped %s (%dx%d -> %dx%d at %d,%d) -> %s", sid, cw, ch, out_w, out_h, cx, cy, out_panel.name)

    logger.info("All %d panels ready in %s", len(data["shots"]), panels_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
