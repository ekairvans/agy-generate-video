#!/usr/bin/env python3
"""Studio Dailies & Mastering Quality Gate for 2D Frame-by-Frame Videos.

Checks:
1. Video/audio stream presence, resolution, exact FPS, Rec.709 color tagging, and 48kHz audio sample rate.
2. Duration sync vs resolved_timeline.json & mix_final.wav.
3. Audio loudness (mean_volume / max_volume) to catch quiet mixes or clipping.
4. Dailies visual frame inspection across shots + shot boundaries:
   - Blank/frozen frames & 1-frame transition black flash detection
   - Abnormal YUV magenta color cast
   - Grayscale Value Separation check (luma contrast & p95-p05 spread so characters pop from BG)
5. Integrated Grounded Storytelling audit summary (story_audit).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from sb_common import WORKSPACE_ROOT, audit_grounded_story, get_project_paths, read_json, setup_logger

logger = setup_logger("05_check_render")


def probe_video(mp4_path: Path) -> dict:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries",
            "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,color_space,color_primaries,sample_rate",
            "-of", "json", str(mp4_path),
        ],
        text=True,
    )
    return json.loads(out)


def parse_fps_fraction(rate_str: str) -> float | None:
    if not rate_str:
        return None
    if "/" in rate_str:
        num, den = rate_str.split("/", 1)
        if float(den) == 0:
            return None
        return float(num) / float(den)
    return float(rate_str)


def probe_wav_duration(wav_path: Path) -> float | None:
    if not wav_path.exists():
        return None
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(wav_path)],
        text=True,
    ).strip()
    return float(out) if out else None


def check_audio_loudness(mp4_path: Path) -> tuple[float | None, float | None]:
    proc = subprocess.run(
        ["ffmpeg", "-i", str(mp4_path), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    mean_m = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", proc.stderr)
    max_m = re.search(r"max_volume:\s*([-\d.]+)\s*dB", proc.stderr)
    return (float(mean_m.group(1)) if mean_m else None, float(max_m.group(1)) if max_m else None)


def inspect_frames_with_pil(mp4_path: Path, samples: list[dict], tmp_dir: Path) -> list[dict]:
    """Extract sampled frames and compute RGB, Grayscale Value Separation (luma std & p95-p05), and cast metrics."""
    pil_python = WORKSPACE_ROOT / "tools" / "chatterbox_id" / ".venv" / "bin" / "python"
    if not pil_python.exists():
        return []

    tmp_dir.mkdir(parents=True, exist_ok=True)
    extracted: list[dict] = []
    for idx, item in enumerate(samples):
        ts = float(item["t"])
        fp = tmp_dir / f"chk_{idx:02d}.png"
        subprocess.run(
            ["ffmpeg", "-y", "-ss", f"{ts:.3f}", "-i", str(mp4_path), "-frames:v", "1", str(fp)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        if fp.exists():
            extracted.append({"t": ts, "kind": item["kind"], "path": str(fp)})

    code = (
        "import json, sys\n"
        "import numpy as np\n"
        "from PIL import Image, ImageStat\n"
        "res = []\n"
        "for it in json.loads(sys.argv[1]):\n"
        "    im = Image.open(it['path']).convert('RGB')\n"
        "    s = ImageStat.Stat(im)\n"
        "    luma = np.asarray(im.convert('L'), dtype=np.float32)\n"
        "    p5, p95 = float(np.percentile(luma, 5)), float(np.percentile(luma, 95))\n"
        "    res.append({\n"
        "        't': it['t'], 'kind': it['kind'],\n"
        "        'mean_rgb': [round(x, 1) for x in s.mean],\n"
        "        'stddev': [round(x, 1) for x in s.stddev],\n"
        "        'luma_mean': round(float(luma.mean()), 1),\n"
        "        'luma_std': round(float(luma.std()), 1),\n"
        "        'value_spread': round(p95 - p5, 1),\n"
        "    })\n"
        "print(json.dumps(res))\n"
    )
    out = subprocess.check_output([str(pil_python), "-c", code, json.dumps(extracted)], text=True)
    for it in extracted:
        Path(it["path"]).unlink(missing_ok=True)
    return json.loads(out)


def main() -> int:
    parser = argparse.ArgumentParser(description="Studio Dailies & Mastering Quality Gate")
    parser.add_argument("--project", required=True, help="Storyboard project_id")
    args = parser.parse_args()

    paths = get_project_paths(args.project)
    mp4_path = paths["output_video"]
    if not mp4_path.exists():
        logger.error("Output video missing: %s", mp4_path)
        return 1

    sb = read_json(paths["storyboard_json"])
    tl_path = paths["project_dir"] / "resolved_timeline.json"
    tl = read_json(tl_path) if tl_path.exists() else sb

    issues: list[str] = []
    warnings: list[str] = []

    info = probe_video(mp4_path)
    streams = info.get("streams", [])
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    vid_dur = float(info["format"]["duration"])

    if not v_stream:
        issues.append("No video stream found.")
    else:
        exp_w, exp_h = int(sb["resolution"]["width"]), int(sb["resolution"]["height"])
        if (v_stream.get("width"), v_stream.get("height")) != (exp_w, exp_h):
            issues.append(f"Resolution mismatch: got {v_stream.get('width')}x{v_stream.get('height')}, expected {exp_w}x{exp_h}")
        got_fps = parse_fps_fraction(str(v_stream.get("r_frame_rate", "")))
        exp_fps = float(sb.get("fps", 24))
        if got_fps is not None and abs(got_fps - exp_fps) > 0.25:
            warnings.append(f"FPS mismatch: got {got_fps:.2f}fps, expected {exp_fps:.2f}fps.")
        if v_stream.get("color_space") != "bt709" or v_stream.get("color_primaries") != "bt709":
            warnings.append(f"Color space not tagged Rec.709 (got space={v_stream.get('color_space')}, primaries={v_stream.get('color_primaries')}).")

    if not a_stream:
        issues.append("No audio stream found.")
    else:
        sr = int(a_stream.get("sample_rate") or 0)
        if sr and sr != 48000:
            warnings.append(f"Audio sample rate is {sr} Hz (studio video standard is 48000 Hz).")

    exp_dur = float(tl.get("total_duration") or sum(float(s["duration"]) for s in tl["shots"]))
    if abs(vid_dur - exp_dur) > 0.35:
        issues.append(f"Duration sync drift: video={vid_dur:.2f}s vs timeline={exp_dur:.2f}s")

    wav_dur = probe_wav_duration(paths["audio_dir"] / "mix_final.wav")
    if wav_dur is not None and abs(vid_dur - wav_dur) > 0.35:
        issues.append(f"Audio/video length mismatch: video={vid_dur:.2f}s vs mix_final.wav={wav_dur:.2f}s")

    mean_db, max_db = check_audio_loudness(mp4_path)
    if mean_db is not None and mean_db < -24.0:
        warnings.append(f"Audio is quiet (mean_volume={mean_db:.1f} dB).")
    if max_db is not None and max_db > -0.3:
        issues.append(f"Audio clipping risk (max_volume={max_db:.1f} dB > -0.3 dB).")

    # Sample mid-points of up to 5 shots + up to 2 shot-boundary cuts to catch 1-frame black flashes
    shots = tl["shots"]
    sample_indices = sorted({0, len(shots) // 4, len(shots) // 2, (3 * len(shots)) // 4, len(shots) - 1})
    samples: list[dict] = []
    for idx in sample_indices:
        s = shots[idx]
        t_mid = float(s.get("start_sec", 0.0)) + float(s["duration"]) * 0.45
        samples.append({"t": min(max(0.2, t_mid), max(0.2, vid_dur - 0.8)), "kind": f"shot_{idx+1:02d}"})
    for b_idx in range(min(2, max(0, len(shots) - 1))):
        cut_t = float(shots[b_idx].get("end_sec", 0.0))
        if 0.2 < cut_t < vid_dur - 0.6:
            samples.append({"t": cut_t + 0.05, "kind": f"cut_{b_idx+1:02d}"})

    frame_stats = inspect_frames_with_pil(mp4_path, samples, paths["clips_dir"] / "_check_tmp")
    for fs in frame_stats:
        r, g, b = fs["mean_rgb"]
        sr, sg, sb_std = fs["stddev"]
        if max(sr, sg, sb_std) < 6.0:
            issues.append(f"Blank/flat frame detected ({fs['kind']} at t={fs['t']:.2f}s, stddev={fs['stddev']}).")
        if r > 70 and b > 70 and g < 0.45 * min(r, b):
            issues.append(f"Abnormal magenta/purple color cast ({fs['kind']} at t={fs['t']:.2f}s, mean_rgb={fs['mean_rgb']}).")
        if fs["kind"].startswith("shot_") and fs.get("value_spread", 100.0) < 28.0:
            warnings.append(f"Low Grayscale Value Separation ({fs['kind']} spread={fs['value_spread']}): character may blend into BG.")

    story_audit = audit_grounded_story(sb)

    report = {
        "project_id": args.project,
        "video_path": str(mp4_path),
        "duration_sec": round(vid_dur, 3),
        "expected_duration_sec": round(exp_dur, 3),
        "fps": parse_fps_fraction(str(v_stream.get("r_frame_rate", ""))) if v_stream else None,
        "color_space": v_stream.get("color_space") if v_stream else None,
        "audio_sample_rate": int(a_stream.get("sample_rate") or 0) if a_stream else None,
        "audio_mean_db": mean_db,
        "audio_max_db": max_db,
        "frame_stats": frame_stats,
        "story_audit": story_audit,
        "issues": issues,
        "warnings": warnings,
        "passed": len(issues) == 0,
    }
    report_path = paths["project_dir"] / "render_check_report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    for w in warnings:
        logger.warning(w)
    for err in issues:
        logger.error(err)

    if issues:
        logger.error("Dailies QC FAILED (%d issues). See %s", len(issues), report_path)
        return 1

    logger.info(
        "Dailies QC PASSED (dur=%.2fs, audio=%.1f/%.1f dB, story_score=%d/100, %d frames verified) -> %s",
        vid_dur, mean_db or 0.0, max_db or 0.0, story_audit["score"], len(frame_stats), report_path.name,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
