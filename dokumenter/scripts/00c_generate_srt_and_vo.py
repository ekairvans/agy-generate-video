#!/usr/bin/env python3
"""00c_generate_srt_and_vo: Validate narration.srt, synthesize macOS TTS VO (-18 LUFS), and mix BGM."""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from ep_common import get_episode_paths, load_episode_spec, parse_timecode_to_sec, read_json, setup_logger

DEFAULT_SAMPLE_SRT = """1
00:00:00,000 --> 00:00:06,000
IN THE DEEP along the continental slope, bathymetric sonar reveals a hidden trench far below the sunlit surface.
"""


def measure_lufs(audio_path: str) -> float | None:
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-nostats",
        "-i",
        audio_path,
        "-af",
        "ebur128=framelog=quiet",
        "-f",
        "null",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    matches = re.findall(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", proc.stderr or "")
    return float(matches[-1]) if matches else None


def parse_srt_cues(srt_path: Path) -> list[dict[str, Any]]:
    content = srt_path.read_text(encoding="utf-8", errors="ignore").strip()
    blocks = re.split(r"\r?\n\r?\n+", content)
    cues: list[dict[str, Any]] = []
    for block in blocks:
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if len(lines) < 2:
            continue
        tc_line = lines[1] if "-->" in lines[1] else lines[0]
        if "-->" not in tc_line:
            continue
        start_tc, end_tc = [p.strip() for p in tc_line.split("-->", 1)]
        text_lines = lines[2:] if "-->" in lines[1] else lines[1:]
        cues.append(
            {
                "start_sec": parse_timecode_to_sec(start_tc),
                "end_sec": parse_timecode_to_sec(end_tc),
                "text": " ".join(text_lines),
            }
        )
    return cues


def find_rvc_assets(workspace_root: Path) -> tuple[Path, Path, Path] | None:
    venv_py = workspace_root / ".venv" / "bin" / "python"
    rvc_script = workspace_root / "scripts" / "rvc_convert.py"
    nanami_dir = workspace_root / "sampleVoice" / "nanami"
    if not (venv_py.exists() and rvc_script.exists() and nanami_dir.exists()):
        return None
    pth = next(nanami_dir.glob("*.pth"), None)
    idx = next(nanami_dir.glob("*.index"), None)
    if not pth:
        return None
    return venv_py, pth, (idx or Path(""))


def synthesize_cue_edge_tts(
    edge_bin: Path,
    text: str,
    out_mp3: Path,
    neural_voice: str,
    wpm: int,
    pitch_shift: int,
) -> bool:
    rate_pct = max(-18, min(10, int(round((wpm - 156) * 0.6))))
    rate_str = f"{rate_pct:+d}%"
    pitch_hz = pitch_shift * 3
    pitch_str = f"{pitch_hz:+d}Hz"
    clean_text = text.replace(" — ", ", ").replace("—", ", ")
    for _ in range(2):
        try:
            proc = subprocess.run(
                [
                    str(edge_bin),
                    "--voice",
                    neural_voice,
                    f"--rate={rate_str}",
                    f"--pitch={pitch_str}",
                    "--text",
                    clean_text,
                    "--write-media",
                    str(out_mp3),
                ],
                capture_output=True,
                text=True,
                timeout=25,
                check=False,
            )
            if proc.returncode == 0 and out_mp3.exists() and out_mp3.stat().st_size > 0:
                return True
        except subprocess.TimeoutExpired:
            continue
    return False


def synthesize_vo_from_srt(
    cues: list[dict[str, Any]],
    vo_out: Path,
    voice: str,
    target_lufs: float,
    logger: Any,
    scene_wpm_list: list[int] | None = None,
    scene_pitch_list: list[int] | None = None,
    workspace_root: Path | None = None,
    use_rvc: bool = False,
    neural_voice: str = "id-ID-ArdiNeural",
) -> bool:
    edge_bin = (workspace_root / ".venv" / "bin" / "edge-tts") if workspace_root else None
    has_edge = bool(edge_bin and edge_bin.exists())
    has_say = bool(shutil.which("say"))
    if not has_edge and not has_say:
        logger.error("Neither edge-tts nor macOS `say` found; cannot synthesize local VO.")
        return False

    vo_out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        concat_list = tmp / "vo_concat.txt"
        lines: list[str] = []
        edge_used_count = 0
        for idx, cue in enumerate(cues, start=1):
            src_audio: Path | None = None
            wav_path = tmp / f"cue_{idx:03d}.wav"
            slot_dur = max(cue["end_sec"] - cue["start_sec"], 1.0)
            wpm = scene_wpm_list[idx - 1] if (scene_wpm_list and idx - 1 < len(scene_wpm_list)) else 152
            pbas = scene_pitch_list[idx - 1] if (scene_pitch_list and idx - 1 < len(scene_pitch_list)) else 0

            if has_edge and edge_bin:
                mp3_path = tmp / f"cue_{idx:03d}.mp3"
                if synthesize_cue_edge_tts(edge_bin, cue["text"], mp3_path, neural_voice, wpm, pbas):
                    src_audio = mp3_path
                    edge_used_count += 1

            if src_audio is None and has_say:
                aiff_path = tmp / f"cue_{idx:03d}.aiff"
                pbas_tag = f"[[pbas {pbas:+d}]] " if pbas != 0 else ""
                spoken_body = cue["text"].replace(" — ", " [[slnc 450]] ").replace("—", " [[slnc 450]] ")
                spoken_text = f"[[pmod 12]] {pbas_tag}{spoken_body}"
                subprocess.run(["say", "-v", voice, "-r", str(wpm), "-o", str(aiff_path), spoken_text], check=False)
                if aiff_path.exists():
                    src_audio = aiff_path

            if not src_audio:
                continue

            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-i",
                    str(src_audio),
                    "-af",
                    f"apad=whole_dur={slot_dur:.3f},atrim=0:{slot_dur:.3f}",
                    "-ar",
                    "48000",
                    "-ac",
                    "2",
                    str(wav_path),
                ],
                check=False,
            )
            if wav_path.exists():
                lines.append(f"file '{wav_path}'")

        if edge_used_count:
            logger.info("Synthesized %d/%d cues via Neural TTS (%s).", edge_used_count, len(cues), neural_voice)

        if not lines:
            return False

        concat_list.write_text("\n".join(lines) + "\n", encoding="utf-8")
        raw_vo = tmp / "raw_vo.wav"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_list),
                "-c",
                "copy",
                str(raw_vo),
            ],
            check=False,
        )
        rvc_input = raw_vo
        if use_rvc and workspace_root:
            rvc_info = find_rvc_assets(workspace_root)
            if rvc_info:
                venv_py, pth_path, idx_path = rvc_info
                rvc_out = tmp / "rvc_vo.wav"
                logger.info("Converting VO via RVC v2 (%s) with index_rate=0.40...", pth_path.name)
                rvc_cmd = [
                    str(venv_py),
                    str(workspace_root / "scripts" / "rvc_convert.py"),
                    "--input",
                    str(raw_vo),
                    "--output",
                    str(rvc_out),
                    "--model",
                    str(pth_path),
                    "--index",
                    str(idx_path) if str(idx_path) else "",
                    "--index-rate",
                    "0.40",
                ]
                rvc_proc = subprocess.run(rvc_cmd, capture_output=True, text=True, check=False)
                if rvc_proc.returncode == 0 and rvc_out.exists() and rvc_out.stat().st_size > 0:
                    rvc_input = rvc_out
                    logger.info("RVC voice conversion succeeded.")
                else:
                    logger.warning("RVC conversion failed (%s); keeping base TTS voice.", (rvc_proc.stderr or "").strip()[:180])

        # Warmth (+180Hz), crisp articulation (+2.4kHz), anti-sibilance de-esser (-4.5kHz/-6.8kHz), grounded compressor
        vo_eq = (
            "highpass=f=85,"
            "equalizer=f=180:t=q:w=1.2:g=2.5,"
            "equalizer=f=2400:t=q:w=1.2:g=1.2,"
            "equalizer=f=4500:t=q:w=1.4:g=-2.5,"
            "equalizer=f=6800:t=q:w=1.6:g=-3.5,"
            "acompressor=threshold=-24dB:ratio=3.0:attack=15:release=140,"
            "lowpass=f=11500"
        )
        proc = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                str(rvc_input),
                "-af",
                f"{vo_eq},loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=11",
                "-ar",
                "48000",
                "-ac",
                "2",
                str(vo_out),
            ],
            check=False,
        )
        return proc.returncode == 0 and vo_out.exists()


def build_ambient_bgm_and_mix(
    vo_path: Path,
    bgm_path: Path,
    mix_out: Path,
    duration_sec: float,
    target_lufs: float,
    logger: Any,
    chapter_times: list[float] | None = None,
) -> bool:
    """Build 4-layer sound design (Voice + Ambience + Sidechain-Ducked BGM + Transition Foley) at -18 LUFS."""
    amb_path = bgm_path.parent / "ambience.wav"
    if not amb_path.exists():
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                f"anoisesrc=color=pink:r=48000:a=0.06:d={duration_sec:.2f}",
                "-af",
                "lowpass=f=280,highpass=f=45,volume=0.35",
                "-ar",
                "48000",
                "-ac",
                "2",
                str(amb_path),
            ],
            check=False,
        )

    if not bgm_path.exists():
        bgm_path.parent.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                f"anoisesrc=color=brown:r=48000:a=0.18:d={duration_sec:.2f}",
                "-f",
                "lavfi",
                "-i",
                f"sine=frequency=55:sample_rate=48000:duration={duration_sec:.2f}",
                "-f",
                "lavfi",
                "-i",
                f"sine=frequency=82.4:sample_rate=48000:duration={duration_sec:.2f}",
                "-filter_complex",
                "[0:a]lowpass=f=220,volume=0.55[n];[1:a]lowpass=f=140,volume=0.18[s1];[2:a]lowpass=f=160,volume=0.12[s2];[n][s1][s2]amix=inputs=3:normalize=0,afade=t=in:st=0:d=1.5,afade=t=out:st="
                + f"{max(duration_sec - 2.0, 0.5):.2f}:d=2.0[bgm]",
                "-map",
                "[bgm]",
                "-ar",
                "48000",
                "-ac",
                "2",
                str(bgm_path),
            ],
            check=False,
        )
        if proc.returncode != 0:
            logger.warning("Failed to generate ambient BGM; skipping mix.")
            return False

    # Soft transition foley swells at chapter boundaries (max 6 transitions)
    foley_path = bgm_path.parent / "foley_transitions.wav"
    pts = [t for t in (chapter_times or []) if t > 0.5][:6]
    if pts and not foley_path.exists():
        enable_expr = "+".join(f"between(t,{max(t - 0.35, 0):.2f},{t + 0.35:.2f})" for t in pts)
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                f"anoisesrc=color=pink:r=48000:a=0.10:d={duration_sec:.2f}",
                "-af",
                f"bandpass=f=420:width_type=h:w=260,volume='if({enable_expr},0.22,0)':eval=frame",
                "-ar",
                "48000",
                "-ac",
                "2",
                str(foley_path),
            ],
            check=False,
        )

    # Sidechain ducking + Vocal-Pocket EQ so BGM never competes with voice frequencies
    inputs = ["-i", str(vo_path), "-i", str(bgm_path)]
    filter_parts = [
        "[0:a]asplit=2[vo_main][vo_sc]",
        "[1:a]equalizer=f=1200:t=q:w=1.2:g=-4.5,equalizer=f=2800:t=q:w=1.4:g=-4.0,volume=0.34[bgm_in]",
        "[bgm_in][vo_sc]sidechaincompress=threshold=0.02:ratio=6:attack=80:release=450[bgm_ducked]",
    ]
    mix_labels = ["[vo_main]", "[bgm_ducked]"]
    if amb_path.exists():
        inputs.extend(["-i", str(amb_path)])
        idx = len(inputs) // 2 - 1
        filter_parts.append(f"[{idx}:a]volume=0.20[amb]")
        mix_labels.append("[amb]")
    if foley_path.exists():
        inputs.extend(["-i", str(foley_path)])
        idx = len(inputs) // 2 - 1
        filter_parts.append(f"[{idx}:a]volume=0.35[foley]")
        mix_labels.append("[foley]")

    filter_parts.append(
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0,loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=11[mix]"
    )

    proc = subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            *inputs,
            "-filter_complex",
            ";".join(filter_parts),
            "-map",
            "[mix]",
            "-ar",
            "48000",
            "-ac",
            "2",
            str(mix_out),
        ],
        check=False,
    )
    return proc.returncode == 0 and mix_out.exists()


def main() -> int:
    parser = argparse.ArgumentParser(description="00c_generate_srt_and_vo for autonomous episodes")
    parser.add_argument("--episode", default="EP10COLDSEEPS", help="Episode ID")
    parser.add_argument("--auto-voice", action="store_true", help="Synthesize local macOS TTS VO if vomastered18lufs.wav is missing")
    parser.add_argument("--voice", default="auto", help="macOS say voice name (auto selects Damayanti for id, Daniel for en)")
    parser.add_argument("--use-rvc", action="store_true", help="Enable opt-in RVC v2 conversion (off by default)")
    args = parser.parse_args()

    logger = setup_logger("00c_srt_and_vo")
    paths = get_episode_paths(args.episode)
    spec = load_episode_spec(args.episode)
    target_lufs = float(spec.get("target_lufs", -18))

    srt_path = paths["srt_path"]
    if not srt_path.exists():
        srt_path.parent.mkdir(parents=True, exist_ok=True)
        srt_path.write_text(DEFAULT_SAMPLE_SRT, encoding="utf-8")
        logger.warning("narration.srt not found; created sample SRT at %s", srt_path)

    cues = parse_srt_cues(srt_path)
    logger.info("Validated narration.srt (%d cue blocks) at %s", len(cues), srt_path)
    total_dur = max((c["end_sec"] for c in cues), default=10.0) + 5.0

    scenario_path = paths["scripts_dir"] / "scenario.json"
    scenario_obj = read_json(scenario_path) if scenario_path.exists() else {}
    scenes_data = scenario_obj.get("scenes", [])
    lang = str(scenario_obj.get("language") or spec.get("language") or "en")
    selected_voice = ("Damayanti" if lang == "id" else "Daniel") if args.voice == "auto" else args.voice
    neural_voice = ("id-ID-ArdiNeural" if lang == "id" else "en-US-AndrewNeural") if args.voice == "auto" else args.voice
    scene_wpm_list = [int(s.get("vo_pacing_wpm", 152)) for s in scenes_data]
    scene_pitch_list = [int(s.get("pitch_shift", 0)) for s in scenes_data]

    vo_path = paths["vo_path"]
    if not vo_path.exists() and args.auto_voice and cues:
        logger.info("Synthesizing storyteller VO (lang=%s, neural=%s, fallback=%s) -> %s", lang, neural_voice, selected_voice, vo_path)
        if not synthesize_vo_from_srt(
            cues,
            vo_path,
            selected_voice,
            target_lufs,
            logger,
            scene_wpm_list=scene_wpm_list,
            scene_pitch_list=scene_pitch_list,
            workspace_root=paths["workspace_root"],
            use_rvc=args.use_rvc,
            neural_voice=neural_voice,
        ):
            logger.error("Failed to synthesize VO from %s", srt_path)
            return 1

    if vo_path.exists():
        measured = measure_lufs(str(vo_path))
        if measured is not None:
            logger.info("VO %s measured %.2f LUFS (target %.1f LUFS)", vo_path.name, measured, target_lufs)
        bgm_path = paths["audio_dir"] / "bgm.wav"
        mix_path = paths["audio_dir"] / "mix_18lufs.wav"
        if args.auto_voice and not mix_path.exists():
            chapter_times = [c["start_sec"] for c in cues[1:]]
            if build_ambient_bgm_and_mix(vo_path, bgm_path, mix_path, total_dur, target_lufs, logger, chapter_times=chapter_times):
                mix_lufs = measure_lufs(str(mix_path))
                logger.info("Built 4-layer VO+Ambience+DuckedBGM+Foley mix -> %s (%.2f LUFS)", mix_path, mix_lufs or target_lufs)
    else:
        logger.warning("VO master missing at %s; pipeline will run with safe silent/dry-run audio fallback.", vo_path)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
