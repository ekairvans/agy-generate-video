#!/usr/bin/env python3
"""Render 2D animated/animatic video clips, composite atmospheres, stitch, and master to Rec.709 H.264 (+ optional ProRes 422 HQ)."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from frame_sequencer import build_sequence_clip
from sb_common import (
    STUDIO_FPS_DEFAULT,
    VALID_ATMOSPHERES,
    WORKSPACE_ROOT,
    get_project_paths,
    read_json,
    safe_sb_path,
    setup_logger,
    validate_storyboard_data,
)

logger = setup_logger("03_render_animatic")

BT709_FLAGS = ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]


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
    has_feather_mask: bool = False,
) -> str:
    """Build oversampled, cosine-eased FFmpeg zoompan expression for 2D camera motion."""
    total_frames = max(2, int(round(duration * fps)))
    eased = f"(0.5*(1-cos(PI*min(on,{total_frames})/{total_frames})))"
    delta = max(0.02, intensity - 1.0)

    if motion in ("zoom_in", "push_in_tension"):
        z_delta = delta * (1.25 if motion == "push_in_tension" else 1.0)
        z_expr = f"1.0+{z_delta:.4f}*{eased}"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == "zoom_out":
        z_expr = f"{intensity:.4f}-{delta:.4f}*{eased}"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == "pan_right":
        z_expr = f"{intensity:.4f}"
        x_expr = f"(iw-iw/zoom)*{eased}"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == "pan_left":
        z_expr = f"{intensity:.4f}"
        x_expr = f"(iw-iw/zoom)*(1-{eased})"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == "tilt_down":
        z_expr = f"{intensity:.4f}"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = f"(ih-ih/zoom)*{eased}"
    elif motion == "tilt_up":
        z_expr = f"{intensity:.4f}"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = f"(ih-ih/zoom)*(1-{eased})"
    elif motion == "handheld_subtle":
        z_expr = "1.04"
        x_expr = "iw/2-(iw/zoom/2)+6*sin(on*0.18)"
        y_expr = "ih/2-(ih/zoom/2)+4*cos(on*0.13)"
    else:  # static
        z_expr = "1.0"
        x_expr = "0"
        y_expr = "0"

    if has_feather_mask and height > width:
        fg_size = width
        y_off = max(0, (height - fg_size) // 2 - 70)
        return (
            f"[0:v]format=yuv420p,split[bg][fg];"
            f"[bg]scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},boxblur=30:5,eq=brightness=-0.06:saturation=1.18[bgb];"
            f"[fg]scale={fg_size*2}:{fg_size*2}:force_original_aspect_ratio=decrease:flags=lanczos,"
            f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':d={total_frames}:s={fg_size}x{fg_size}:fps={fps},"
            f"format=rgba[fg_rgba];"
            f"[1:v]loop=-1:size=1,fps={fps},scale={fg_size}:{fg_size},format=gray[mask];"
            f"[fg_rgba][mask]alphamerge[fg_soft];"
            f"[bgb][fg_soft]overlay=(W-w)/2:{y_off}:shortest=1,"
            f"eq=contrast=1.03:saturation=1.03,vignette=angle=PI/5,format=yuv420p[base]"
        )

    return (
        f"[0:v]format=yuv420p,split[bg][fg];"
        f"[bg]scale={width*2}:{height*2}:force_original_aspect_ratio=increase,"
        f"crop={width*2}:{height*2},boxblur=24:4[bgb];"
        f"[fg]scale={width*2}:{height*2}:force_original_aspect_ratio=decrease:flags=lanczos[fgb];"
        f"[bgb][fgb]overlay=(W-w)/2:(H-h)/2,"
        f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':d={total_frames}:s={width}x{height}:fps={fps},"
        f"eq=contrast=1.03:saturation=1.02,vignette=angle=PI/5,format=yuv420p[base]"
    )


def build_atmosphere_inputs_and_filter(
    atmosphere: str,
    width: int,
    height: int,
    fps: int,
    particle_input_idx: int = 1,
) -> tuple[list[str], str]:
    """Return extra FFmpeg lavfi inputs and luma-safe filtergraph transforming [base] -> [out]."""
    if atmosphere == "none":
        return [], "[base]copy[out]"
    if atmosphere == "subtle_grain":
        return [], "[base]noise=alls=2:allf=t,format=yuv420p[out]"
    if atmosphere == "night_room":
        return [], "[base]eq=brightness=-0.02:contrast=1.04:saturation=0.92,noise=alls=2:allf=t,format=yuv420p[out]"
    if atmosphere == "phone_glow":
        return [], "[base]eq=brightness='0.014*sin(2*PI*t/3.1)':contrast=1.05:saturation=0.96,noise=alls=2:allf=t,format=yuv420p[out]"
    if atmosphere == "cafe_warm":
        return [], "[base]colorbalance=rs=0.03:gs=0.01:bs=-0.03,eq=contrast=1.03:saturation=1.04,noise=alls=2:allf=t,format=yuv420p[out]"
    if atmosphere == "overcast_dusk":
        return [], "[base]colorbalance=rs=-0.01:gs=0.0:bs=0.03,eq=contrast=1.03:saturation=0.90,noise=alls=2:allf=t,format=yuv420p[out]"
    if atmosphere == "fluorescent_office":
        return [], "[base]colorbalance=rs=-0.02:gs=0.02:bs=0.02,eq=contrast=1.04:saturation=0.86,format=yuv420p[out]"
    if atmosphere == "warm_flicker":
        return [], "[base]eq=brightness='0.016*sin(2*PI*t/2.4)+0.007*sin(2*PI*t/0.9)':saturation=1.04[out]"

    p_ref = f"[{particle_input_idx}:v]"
    if atmosphere == "city_rain":
        particle_src = (
            f"color=c=black:s={width}x{height}:r={fps},"
            f"noise=alls=75:allf=t,"
            f"lutyuv=y='if(gt(val,242),215,0)':u=128:v=128,"
            f"boxblur=1:12,scroll=h=-0.002:v=0.038"
        )
        blend = (
            f"[base]{p_ref}blend=c0_mode=screen:c1_mode=normal:c2_mode=normal:all_opacity=0.28:shortest=1,"
            f"eq=saturation=0.88:contrast=1.04,format=yuv420p[out]"
        )
    elif atmosphere == "fireflies":
        particle_src = (
            f"color=c=black:s={width}x{height}:r={fps},"
            f"noise=alls=85:allf=u,"
            f"lutyuv=y='if(gt(val,246),240,0)':u=128:v=128,"
            f"gblur=sigma=3.0,scroll=h=0.00025:v=-0.00055"
        )
        blend = (
            f"[base]{p_ref}blend=c0_mode=screen:c1_mode=normal:c2_mode=normal:all_opacity=0.65:shortest=1,"
            f"eq=brightness='0.012*sin(2*PI*t/2.6)':saturation=1.05[out]"
        )
    elif atmosphere == "mist":
        particle_src = (
            f"color=c=black:s={width}x{height}:r={fps},"
            f"noise=alls=70:allf=u,"
            f"lutyuv=y='if(gt(val,185),165,0)':u=128:v=128,"
            f"gblur=sigma=36,scroll=h=0.00045:v=-0.00010"
        )
        blend = (
            f"[base]{p_ref}blend=c0_mode=screen:c1_mode=normal:c2_mode=normal:all_opacity=0.14:shortest=1[out]"
        )
    else:  # magic_dust (legacy v1)
        particle_src = (
            f"color=c=black:s={width}x{height}:r={fps},"
            f"noise=alls=90:allf=u,"
            f"lutyuv=y='if(gt(val,246),225,0)':u=128:v=128,"
            f"gblur=sigma=2.2,scroll=h=0.0003:v=-0.0007"
        )
        blend = (
            f"[base]{p_ref}blend=c0_mode=screen:c1_mode=normal:c2_mode=normal:all_opacity=0.50:shortest=1,"
            f"eq=brightness='0.010*sin(2*PI*t/2.8)'[out]"
        )
    return ["-f", "lavfi", "-i", particle_src], blend


def build_video_fit_filter(
    width: int,
    height: int,
    fps: int,
    has_feather_mask: bool = False,
) -> str:
    """Fit an external video_path or sequence clip cleanly to target resolution and fps -> [base]."""
    if has_feather_mask and height > width:
        fg_size = width
        y_off = max(0, (height - fg_size) // 2 - 70)
        return (
            f"[0:v]fps={fps},format=yuv420p,split[bg][fg];"
            f"[bg]scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},boxblur=30:5,eq=brightness=-0.06:saturation=1.18[bgb];"
            f"[fg]scale={fg_size}:{fg_size}:force_original_aspect_ratio=decrease:flags=lanczos,"
            f"scale='trunc(iw*(1+0.025*t)/2)*2':'trunc(ih*(1+0.025*t)/2)*2':eval=frame:flags=lanczos,"
            f"crop={fg_size}:{fg_size}:(iw-{fg_size})/2:(ih-{fg_size})/2,format=rgba[fg_rgba];"
            f"[1:v]loop=-1:size=1,fps={fps},scale={fg_size}:{fg_size},format=gray[mask];"
            f"[fg_rgba][mask]alphamerge[fg_soft];"
            f"[bgb][fg_soft]overlay=(W-w)/2:{y_off}:shortest=1,"
            f"eq=contrast=1.03:saturation=1.03,vignette=angle=PI/5,format=yuv420p[base]"
        )
    return (
        f"[0:v]fps={fps},format=yuv420p,scale={width}:{height}:force_original_aspect_ratio=decrease:flags=lanczos,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,vignette=angle=PI/5,format=yuv420p[base]"
    )


def export_prores_master(video_in: Path, audio_in: Path | None, out_mov: Path) -> None:
    """Export archival mezzanine master: Apple ProRes 422 HQ (yuv422p10le, Rec.709, PCM 24-bit 48kHz)."""
    cmd = ["ffmpeg", "-y", "-i", str(video_in)]
    if audio_in and audio_in.exists():
        cmd.extend(["-i", str(audio_in), "-map", "0:v:0", "-map", "1:a:0", "-c:a", "pcm_s24le", "-ar", "48000", "-shortest"])
    else:
        cmd.extend(["-map", "0:v:0", "-an"])
    cmd.extend([
        "-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le",
        *BT709_FLAGS,
        str(out_mov),
    ])
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    logger.info("Exported ProRes 422 HQ archival master -> %s", out_mov.name)


def main() -> int:
    parser = argparse.ArgumentParser(description="Render 2D animation/animatic video from storyboard")
    parser.add_argument("--project", required=True, help="Storyboard project_id")
    parser.add_argument("--atmosphere", choices=sorted(VALID_ATMOSPHERES), default=None, help="Override atmospheric FX preset")
    parser.add_argument("--master-prores", action="store_true", help="Also export Apple ProRes 422 HQ .mov master")
    parser.add_argument("--skip-check", action="store_true", help="Skip automated post-render Dailies QC gate")
    args = parser.parse_args()

    paths = get_project_paths(args.project)
    data = read_json(paths["storyboard_json"])
    errors = validate_storyboard_data(data)
    if errors:
        for err in errors:
            logger.error(err)
        return 1

    fps = int(data.get("fps", STUDIO_FPS_DEFAULT))
    width = int(data["resolution"]["width"])
    height = int(data["resolution"]["height"])
    clips_dir = paths["clips_dir"]
    clips_dir.mkdir(parents=True, exist_ok=True)

    timeline_path = paths["project_dir"] / "resolved_timeline.json"
    shots = data["shots"]
    if timeline_path.exists():
        resolved = read_json(timeline_path)
        if resolved.get("shots"):
            sb_by_id = {s["shot_id"]: s for s in shots}
            for rs in resolved["shots"]:
                src_shot = sb_by_id.get(rs["shot_id"], {})
                for key in ("video_path", "atmosphere", "scene"):
                    if key in src_shot and not rs.get(key):
                        rs[key] = src_shot[key]
            shots = resolved["shots"]
            logger.info("Using X-sheet timing from %s", timeline_path.name)

    trans_cfg = data.get("transition", {})
    trans_type = trans_cfg.get("type", "none")
    trans_dur = float(trans_cfg.get("duration", 0.0))
    use_xfade = trans_type != "none" and trans_dur > 0 and len(shots) > 1

    sub_cfg = data.get("subtitles", {})
    want_burn = bool(sub_cfg.get("burn_in", False))
    overlays_dir = clips_dir / "_overlays"
    overlay_manifest: dict = {}
    pil_python = WORKSPACE_ROOT / "tools" / "chatterbox_id" / ".venv" / "bin" / "python"
    overlay_script = Path(__file__).resolve().parent / "render_overlays.py"
    if (want_burn or height > width) and pil_python.exists() and overlay_script.exists():
        tl_src = timeline_path if timeline_path.exists() else paths["storyboard_json"]
        subprocess.run(
            [
                str(pil_python), str(overlay_script),
                "--timeline", str(tl_src),
                "--out-dir", str(overlays_dir),
                "--audio-dir", str(paths["audio_dir"]),
                "--width", str(width),
                "--height", str(height),
                "--fg-size", str(min(width, height)),
            ],
            check=True,
        )
        m_path = overlays_dir / "overlays_manifest.json"
        if m_path.exists():
            overlay_manifest = json.loads(m_path.read_text(encoding="utf-8"))

    mask_path = Path(overlay_manifest["mask_path"]) if overlay_manifest.get("mask_path") else None
    has_mask = bool(mask_path and mask_path.exists() and height > width)

    default_atmo = args.atmosphere or data.get("atmosphere", "subtle_grain")
    rendered_clips: list[tuple[Path, float]] = []
    for idx, shot in enumerate(shots):
        sid = shot["shot_id"]
        dur = float(shot["duration"])
        is_last = idx == len(shots) - 1
        render_dur = (dur + trans_dur) if (use_xfade and not is_last) else dur
        motion = shot.get("camera_motion", "static")
        intensity = float(shot.get("zoom_intensity", 1.08))
        atmo = args.atmosphere or shot.get("atmosphere") or default_atmo
        clip_out = clips_dir / f"{sid}.mp4"

        mask_inputs = ["-i", str(mask_path)] if has_mask else []
        p_idx = 2 if has_mask else 1
        extra_inputs, atmo_filter = build_atmosphere_inputs_and_filter(atmo, width, height, fps, particle_input_idx=p_idx)
        video_rel = shot.get("video_path")
        seq_tmp = clips_dir / f"{sid}_seq_src.mp4"
        has_seq = (not video_rel) and build_sequence_clip(
            sid, paths["panels_dir"], paths["audio_dir"] / f"{sid}.wav", seq_tmp, render_dur, fps=fps
        )

        if video_rel or has_seq:
            vpath = seq_tmp if has_seq else safe_sb_path(video_rel)
            if not vpath.exists():
                logger.error("Missing video_path for %s: %s", sid, vpath)
                return 1
            base_filter = build_video_fit_filter(width, height, fps, has_feather_mask=has_mask)
            cmd = [
                "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(vpath),
                *mask_inputs, *extra_inputs,
                "-t", f"{render_dur:.3f}",
                "-filter_complex", f"{base_filter};{atmo_filter}",
                "-map", "[out]",
                "-an", "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(fps),
                *BT709_FLAGS,
                str(clip_out),
            ]
            mode_lbl = ("2d_seq+" if has_seq else "video_path+") + atmo
        else:
            panel = paths["panels_dir"] / f"{sid}.png"
            if not panel.exists():
                logger.error("Missing panel for %s: %s (run animate_2d_modular.py or 01_crop_panels.py first)", sid, panel)
                return 1
            base_filter = build_zoompan_filter(motion, intensity, render_dur, fps, width, height, has_feather_mask=has_mask)
            cmd = [
                "ffmpeg", "-y", "-loop", "1", "-i", str(panel),
                *mask_inputs, *extra_inputs,
                "-t", f"{render_dur:.3f}",
                "-filter_complex", f"{base_filter};{atmo_filter}",
                "-map", "[out]",
                "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(fps),
                *BT709_FLAGS,
                str(clip_out),
            ]
            mode_lbl = f"{motion}+{atmo}"

        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        seq_tmp.unlink(missing_ok=True)
        rendered_clips.append((clip_out, dur))
        logger.info("Rendered %s (%s, %.2fs)", sid, mode_lbl, dur)

    video_stitched = clips_dir / "_stitched.mp4"
    if use_xfade:
        inputs: list[str] = []
        for clip_path, _ in rendered_clips:
            inputs.extend(["-i", str(clip_path)])
        fc_parts: list[str] = []
        offset = rendered_clips[0][1]
        prev = "[0:v]"
        for idx in range(1, len(rendered_clips)):
            out_lbl = "[v_out]" if idx == len(rendered_clips) - 1 else f"[v{idx}]"
            fc_parts.append(
                f"{prev}[{idx}:v]xfade=transition={trans_type}:duration={trans_dur:.3f}:offset={max(0.1, offset):.3f}{out_lbl}"
            )
            prev = out_lbl
            offset += rendered_clips[idx][1]
        subprocess.run(
            [
                "ffmpeg", "-y", *inputs,
                "-filter_complex", ";".join(fc_parts),
                "-map", "[v_out]", "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(fps),
                *BT709_FLAGS,
                str(video_stitched),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    else:
        concat_txt = clips_dir / "concat_video.txt"
        concat_txt.write_text("\n".join(f"file '{c.resolve()}'" for c, _ in rendered_clips) + "\n", encoding="utf-8")
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(video_stitched)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        concat_txt.unlink(missing_ok=True)

    audio_mix = paths["audio_dir"] / "mix_final.wav"
    srt_path = paths["srt_path"]
    out_mp4 = paths["output_video"]
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    target_lufs = float(data.get("audio", {}).get("target_lufs", -14))

    cmd = ["ffmpeg", "-y", "-i", str(video_stitched)]
    has_audio = audio_mix.exists()
    if has_audio:
        cmd.extend(["-i", str(audio_mix)])

    has_srt = sub_cfg.get("enabled", True) and srt_path.exists() and bool(srt_path.read_text(encoding="utf-8").strip())
    png_overlays = overlay_manifest.get("overlays", []) if (want_burn and has_srt) else []
    burn_in_libass = has_srt and want_burn and not png_overlays and has_ffmpeg_filter("subtitles")
    total_dur = sum(d for _, d in rendered_clips)
    fade_st = max(0.0, total_dur - 0.55)

    audio_encode_flags = [
        "-map", "1:a:0",
        "-af", f"loudnorm=I={target_lufs}:TP=-1.5:LRA=9",
        "-c:a", "aac", "-b:a", "320k", "-ar", "48000",
    ]
    video_encode_flags = [
        "-c:v", "libx264", "-preset", "medium", "-profile:v", "high", "-level", "4.1",
        "-crf", "18", "-pix_fmt", "yuv420p",
        "-x264-params", "colorprim=bt709:transfer=bt709:colormatrix=bt709",
        *BT709_FLAGS, "-t", f"{total_dur:.3f}", "-movflags", "+faststart",
    ]

    if png_overlays:
        fc_ov: list[str] = []
        base_in = "[0:v]"
        ov_start_idx = 2 if has_audio else 1
        for k, ov in enumerate(png_overlays):
            cmd.extend(["-i", ov["path"]])
            in_lbl = f"[{ov_start_idx + k}:v]"
            out_lbl = f"[ov{k}]"
            fc_ov.append(f"{base_in}{in_lbl}overlay=0:{ov['y']}:enable='between(t,{ov['start']:.3f},{ov['end']:.3f})'{out_lbl}")
            base_in = out_lbl
        fc_ov.append(f"{base_in}fade=t=out:st={fade_st:.3f}:d=0.55,format=yuv420p[v_final]")
        cmd.extend(["-filter_complex", ";".join(fc_ov), "-map", "[v_final]"])
        if has_audio:
            cmd.extend(audio_encode_flags)
        cmd.extend([*video_encode_flags, str(out_mp4)])
    elif burn_in_libass:
        escaped_srt = str(srt_path.resolve()).replace(":", "\\:")
        cmd.extend(["-vf", f"subtitles='{escaped_srt}':force_style='FontSize=18,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2,MarginV=36',fade=t=out:st={fade_st:.3f}:d=0.55"])
        cmd.extend(["-map", "0:v:0"])
        if has_audio:
            cmd.extend(audio_encode_flags)
        cmd.extend([*video_encode_flags, str(out_mp4)])
    else:
        if has_srt and not want_burn:
            cmd.extend(["-i", str(srt_path)])
        cmd.extend(["-vf", f"fade=t=out:st={fade_st:.3f}:d=0.55,format=yuv420p", "-map", "0:v:0"])
        if has_audio:
            cmd.extend(audio_encode_flags)
        if has_srt and not want_burn:
            cmd.extend(["-map", f"{2 if has_audio else 1}:s:0", "-c:s", "mov_text", "-metadata:s:s:0", "language=ind"])
        cmd.extend([*video_encode_flags, str(out_mp4)])

    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    want_prores = args.master_prores or bool(data.get("export", {}).get("master_prores", False))
    if want_prores:
        export_prores_master(video_stitched, audio_mix if has_audio else None, paths["master_prores"])

    video_stitched.unlink(missing_ok=True)
    logger.info("Rec.709 H.264 delivery complete -> %s", out_mp4)

    if not args.skip_check:
        check_script = Path(__file__).resolve().parent / "05_check_render.py"
        if check_script.exists():
            res = subprocess.run([sys.executable, str(check_script), "--project", args.project])
            if res.returncode != 0:
                return res.returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
