#!/usr/bin/env python3
"""Render 2D Ken Burns animatic clips from storyboard panels, stitch with xfade, and burn subtitles."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from sb_common import (
    get_project_paths,
    read_json,
    setup_logger,
    validate_storyboard_data,
)

logger = setup_logger("03_render_animatic")


def has_ffmpeg_filter(filter_name: str) -> bool:
    try:
        out = subprocess.check_output(["ffmpeg", "-hide_banner", "-filters"], text=True, stderr=subprocess.STDOUT)
        return any(line.split()[1] == filter_name for line in out.splitlines() if len(line.split()) >= 2)
    except Exception:
        return False


def build_zoompan_filter(
    motion: str,
    intensity: float,
    duration: float,
    fps: int,
    width: int,
    height: int,
) -> str:
    """Build oversampled, jitter-free FFmpeg zoompan expression for 2D camera motion."""
    total_frames = max(2, int(round(duration * fps)))
    step = (intensity - 1.0) / total_frames

    if motion == "zoom_in":
        z_expr = f"min(zoom+{step:.6f},{intensity:.4f})"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == "zoom_out":
        z_expr = f"if(eq(on,1),{intensity:.4f},max(zoom-{step:.6f},1.0))"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == "pan_right":
        z_expr = f"{intensity:.4f}"
        x_expr = f"(iw-iw/zoom)*on/{total_frames}"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == "pan_left":
        z_expr = f"{intensity:.4f}"
        x_expr = f"(iw-iw/zoom)*(1-on/{total_frames})"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == "tilt_down":
        z_expr = f"{intensity:.4f}"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = f"(ih-ih/zoom)*on/{total_frames}"
    elif motion == "tilt_up":
        z_expr = f"{intensity:.4f}"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = f"(ih-ih/zoom)*(1-on/{total_frames})"
    else:  # static
        z_expr = "1.0"
        x_expr = "0"
        y_expr = "0"

    # Fit panel cleanly into target aspect ratio with subtle blurred backdrop if needed, then oversample 2x
    pre_scale = (
        f"split[bg][fg];"
        f"[bg]scale={width*2}:{height*2}:force_original_aspect_ratio=increase,"
        f"crop={width*2}:{height*2},boxblur=24:4[bgb];"
        f"[fg]scale={width*2}:{height*2}:force_original_aspect_ratio=decrease:flags=lanczos[fgb];"
        f"[bgb][fgb]overlay=(W-w)/2:(H-h)/2,"
        f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':d={total_frames}:s={width}x{height}:fps={fps},"
        f"format=yuv420p"
    )
    return pre_scale


def main() -> int:
    parser = argparse.ArgumentParser(description="Render 2D animatic video from storyboard")
    parser.add_argument("--project", default="elio_hutan_ajaib", help="Storyboard project_id")
    args = parser.parse_args()

    paths = get_project_paths(args.project)
    data = read_json(paths["storyboard_json"])
    errors = validate_storyboard_data(data)
    if errors:
        for err in errors:
            logger.error(err)
        return 1

    fps = int(data.get("fps", 30))
    width = int(data["resolution"]["width"])
    height = int(data["resolution"]["height"])
    clips_dir = paths["clips_dir"]
    clips_dir.mkdir(parents=True, exist_ok=True)

    timeline_path = paths["project_dir"] / "resolved_timeline.json"
    shots = data["shots"]
    if timeline_path.exists():
        resolved = read_json(timeline_path)
        if resolved.get("shots"):
            shots = resolved["shots"]
            logger.info("Using audio-driven timing from %s", timeline_path.name)

    rendered_clips: list[tuple[Path, float]] = []
    for shot in shots:
        sid = shot["shot_id"]
        panel = paths["panels_dir"] / f"{sid}.png"
        if not panel.exists():
            logger.error("Missing panel for %s: %s (run 01_crop_panels.py first)", sid, panel)
            return 1

        dur = float(shot["duration"])
        motion = shot.get("camera_motion", "zoom_in")
        intensity = float(shot.get("zoom_intensity", 1.15))
        clip_out = clips_dir / f"{sid}.mp4"

        vf = build_zoompan_filter(motion, intensity, dur, fps, width, height)
        subprocess.run(
            [
                "ffmpeg", "-y", "-loop", "1", "-i", str(panel),
                "-t", f"{dur:.3f}", "-filter_complex", vf,
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(fps),
                str(clip_out),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        rendered_clips.append((clip_out, dur))
        logger.info("Rendered %s (%s, %.2fs)", sid, motion, dur)

    trans_cfg = data.get("transition", {})
    trans_type = trans_cfg.get("type", "fade")
    trans_dur = float(trans_cfg.get("duration", 0.25))
    video_stitched = clips_dir / "_stitched.mp4"

    if trans_type != "none" and trans_dur > 0 and len(rendered_clips) > 1:
        inputs: list[str] = []
        for clip_path, _ in rendered_clips:
            inputs.extend(["-i", str(clip_path)])
        fc_parts: list[str] = []
        offset = rendered_clips[0][1] - trans_dur
        prev = "[0:v]"
        for idx in range(1, len(rendered_clips)):
            out_lbl = "[v_out]" if idx == len(rendered_clips) - 1 else f"[v{idx}]"
            fc_parts.append(
                f"{prev}[{idx}:v]xfade=transition={trans_type}:duration={trans_dur:.3f}:offset={max(0.1, offset):.3f}{out_lbl}"
            )
            prev = out_lbl
            offset += rendered_clips[idx][1] - trans_dur

        subprocess.run(
            [
                "ffmpeg", "-y", *inputs,
                "-filter_complex", ";".join(fc_parts),
                "-map", "[v_out]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(fps),
                str(video_stitched),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    else:
        concat_txt = clips_dir / "concat_video.txt"
        concat_txt.write_text(
            "\n".join(f"file '{c.resolve()}'" for c, _ in rendered_clips) + "\n",
            encoding="utf-8",
        )
        subprocess.run(
            [
                "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
                "-c", "copy", str(video_stitched),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        concat_txt.unlink(missing_ok=True)

    audio_mix = paths["audio_dir"] / "mix_final.wav"
    sub_cfg = data.get("subtitles", {})
    srt_path = paths["srt_path"]
    out_mp4 = paths["output_video"]
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    cmd = ["ffmpeg", "-y", "-i", str(video_stitched)]
    has_audio = audio_mix.exists()
    if has_audio:
        cmd.extend(["-i", str(audio_mix)])

    has_srt = sub_cfg.get("enabled", True) and srt_path.exists() and bool(srt_path.read_text(encoding="utf-8").strip())
    burn_in = has_srt and sub_cfg.get("burn_in", True) and has_ffmpeg_filter("subtitles")

    if burn_in:
        escaped_srt = str(srt_path.resolve()).replace(":", "\\:")
        cmd.extend(["-vf", f"subtitles='{escaped_srt}':force_style='FontSize=18,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2,MarginV=36'"])
        cmd.extend(["-map", "0:v:0"])
        if has_audio:
            cmd.extend(["-map", "1:a:0", "-c:a", "aac", "-b:a", "192k", "-shortest"])
        cmd.extend(["-c:v", "libx264", "-pix_fmt", "yuv420p", str(out_mp4)])
    elif has_srt:
        if sub_cfg.get("burn_in", True):
            logger.info("FFmpeg 'subtitles' (libass) filter unavailable; embedding SRT as mov_text soft-subtitle track.")
        cmd.extend(["-i", str(srt_path)])
        cmd.extend(["-map", "0:v:0"])
        if has_audio:
            cmd.extend(["-map", "1:a:0", "-c:a", "aac", "-b:a", "192k", "-shortest"])
            cmd.extend(["-map", "2:s:0", "-c:s", "mov_text", "-metadata:s:s:0", "language=ind"])
        else:
            cmd.extend(["-map", "1:s:0", "-c:s", "mov_text", "-metadata:s:s:0", "language=ind"])
        cmd.extend(["-c:v", "copy" if not has_audio else "libx264", "-pix_fmt", "yuv420p", str(out_mp4)])
    else:
        cmd.extend(["-map", "0:v:0"])
        if has_audio:
            cmd.extend(["-map", "1:a:0", "-c:a", "aac", "-b:a", "192k", "-shortest"])
        cmd.extend(["-c:v", "libx264", "-pix_fmt", "yuv420p", str(out_mp4)])

    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    video_stitched.unlink(missing_ok=True)

    logger.info("Animatic video complete -> %s", out_mp4)
    return 0


if __name__ == "__main__":
    sys.exit(main())
