#!/usr/bin/env python3
"""Generate per-shot TTS/custom audio with silence trimming, per-line loudness norm,
audio-driven shot timing (no mid-word cutoffs), SRT subtitles, and ducked BGM mix."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from sb_common import (
    WORKSPACE_ROOT,
    format_srt_time,
    get_project_paths,
    read_json,
    safe_sb_path,
    setup_logger,
    validate_storyboard_data,
    write_json,
)

logger = setup_logger("02_generate_audio")

PRE_PAD_SEC = 0.15
POST_PAD_SEC = 0.25


def resolve_edge_tts() -> str | None:
    venv_bin = WORKSPACE_ROOT / ".venv" / "bin" / "edge-tts"
    if venv_bin.exists():
        return str(venv_bin)
    return shutil.which("edge-tts")


def ffprobe_duration(path: Path) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        text=True,
    ).strip()
    return float(out)


def make_silence(out_wav: Path, duration: float) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "lavfi",
            "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
            "-t", f"{duration:.3f}",
            "-c:a", "pcm_s16le", str(out_wav),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def clean_and_normalize_speech(src_audio: Path, clean_wav: Path, target_lufs: float) -> float:
    """Trim leading/trailing silence and normalize each spoken line uniformly."""
    af = (
        "silenceremove=start_periods=1:start_duration=0.02:start_threshold=-42dB,"
        "areverse,"
        "silenceremove=start_periods=1:start_duration=0.02:start_threshold=-42dB,"
        "areverse,"
        f"loudnorm=I={target_lufs}:TP=-1.5:LRA=7"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(src_audio),
            "-af", af,
            "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
            str(clean_wav),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    return ffprobe_duration(clean_wav)


def place_speech_in_slot(clean_wav: Path, out_wav: Path, slot_duration: float) -> None:
    """Place speech with clean pre-roll and trailing breath without ever truncating words."""
    pre_ms = int(round(PRE_PAD_SEC * 1000))
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(clean_wav),
            "-af", f"adelay={pre_ms}|{pre_ms},apad=whole_dur={slot_duration:.3f}",
            "-t", f"{slot_duration:.3f}",
            "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
            str(out_wav),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def synthesize_voicebox(
    text: str,
    raw_out: Path,
    base_url: str,
    profile_id: str,
    vb_engine: str = "chatterbox",
    language: str = "ms",
    instruct: str = "",
) -> bool:
    """Synthesize speech via local Voicebox server (/generate + /audio/{generation_id})."""
    import json
    import time
    import urllib.request

    if not profile_id:
        logger.warning("voicebox_profile_id is empty; cannot call Voicebox.")
        return False
    payload: dict[str, object] = {
        "profile_id": profile_id,
        "text": text,
        "language": language,
        "engine": vb_engine,
        "normalize": True,
        "require_downloaded": True,
    }
    if instruct:
        payload["instruct"] = instruct[:500]

    base = base_url.rstrip("/")
    req = urllib.request.Request(
        f"{base}/generate",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            gen = json.loads(resp.read().decode("utf-8"))
        gen_id = gen["id"]
        status = gen.get("status", "")
        deadline = time.monotonic() + 180.0
        while status not in ("completed", "failed", "cancelled") and time.monotonic() < deadline:
            time.sleep(0.5)
            with urllib.request.urlopen(f"{base}/history/{gen_id}", timeout=30) as hresp:
                hist = json.loads(hresp.read().decode("utf-8"))
            status = hist.get("status", "")
        if status != "completed":
            logger.warning("Voicebox generation %s ended with status=%s; falling back.", gen_id, status)
            return False
        audio_url = f"{base}/audio/{gen_id}"
        with urllib.request.urlopen(audio_url, timeout=60) as aresp:
            raw_out.write_bytes(aresp.read())
        return True
    except Exception as exc:
        logger.warning("Voicebox generation failed (%s); falling back.", exc)
        return False


def synthesize_chatterbox_id_batch(
    jobs: list[dict[str, str]],
    ref_wav: Path,
    audio_dir: Path,
) -> bool:
    """Batch-synthesize Indonesian speech via isolated tools/chatterbox_id (Apache-2.0)."""
    import json

    if not jobs:
        return True
    root_dir = Path(__file__).resolve().parents[2]
    cb_python = root_dir / "tools" / "chatterbox_id" / ".venv" / "bin" / "python"
    cb_script = root_dir / "tools" / "chatterbox_id" / "synth_batch.py"
    if not cb_python.exists() or not cb_script.exists() or not ref_wav.exists():
        logger.warning("chatterbox_id environment or ref_wav missing; falling back.")
        return False

    jobs_file = audio_dir / "_chatterbox_id_jobs.json"
    jobs_file.write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        subprocess.run(
            [str(cb_python), str(cb_script), "--jobs", str(jobs_file), "--ref-wav", str(ref_wav)],
            check=True,
        )
        return True
    except subprocess.CalledProcessError as exc:
        logger.warning("chatterbox_id batch failed (%s); falling back.", exc)
        return False
    finally:
        jobs_file.unlink(missing_ok=True)


def synthesize_tts(text: str, raw_out: Path, engine: str, voice: str, pitch: str = "", rate: str = "") -> bool:
    if engine == "edge-tts":
        bin_path = resolve_edge_tts()
        if bin_path:
            cmd = [bin_path, "--voice", voice, "--text", text, "--write-media", str(raw_out)]
            if pitch:
                cmd.extend(["--pitch", pitch])
            if rate:
                cmd.extend(["--rate", rate])
            try:
                subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return True
            except subprocess.CalledProcessError:
                logger.warning("edge-tts failed (possibly offline); falling back to macOS say.")
    if shutil.which("say"):
        aiff_out = raw_out.with_suffix(".aiff")
        cmd = ["say", "-o", str(aiff_out)]
        if engine == "macos_say" and voice:
            cmd.extend(["-v", voice])
        cmd.append(text)
        try:
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            shutil.move(str(aiff_out), str(raw_out))
            return True
        except subprocess.CalledProcessError:
            return False
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate audio, SRT, and resolved timeline")
    parser.add_argument("--project", default="elio_hutan_ajaib", help="Storyboard project_id")
    args = parser.parse_args()

    paths = get_project_paths(args.project)
    data = read_json(paths["storyboard_json"])
    errors = validate_storyboard_data(data)
    if errors:
        for err in errors:
            logger.error(err)
        return 1

    audio_dir = paths["audio_dir"]
    audio_dir.mkdir(parents=True, exist_ok=True)
    audio_cfg = data.get("audio", {})
    engine = audio_cfg.get("tts_engine", "edge-tts")
    voice = audio_cfg.get("voice", "id-ID-ArdiNeural")
    pitch = str(audio_cfg.get("pitch", ""))
    rate = str(audio_cfg.get("rate", ""))
    vb_url = str(audio_cfg.get("voicebox_url", "http://127.0.0.1:17493"))
    vb_profile = str(audio_cfg.get("voicebox_profile_id", ""))
    vb_engine = str(audio_cfg.get("voicebox_engine", "chatterbox"))
    vb_lang = str(audio_cfg.get("voicebox_language", "ms"))
    cb_ref_rel = str(audio_cfg.get("chatterbox_ref_wav", ""))
    target_lufs = float(audio_cfg.get("target_lufs", -18))

    if engine == "chatterbox_id" and cb_ref_rel:
        cb_jobs = [
            {
                "text": str(s.get("dialogue", "")).strip(),
                "out_wav": str(audio_dir / f"{s['shot_id']}_raw.wav"),
            }
            for s in data["shots"]
            if not s.get("audio_path") and str(s.get("dialogue", "")).strip()
        ]
        synthesize_chatterbox_id_batch(cb_jobs, safe_sb_path(cb_ref_rel), audio_dir)

    srt_lines: list[str] = []
    srt_idx = 1
    cursor = 0.0
    shot_wavs: list[Path] = []
    resolved_shots: list[dict] = []

    for shot in data["shots"]:
        sid = shot["shot_id"]
        base_dur = float(shot["duration"])
        dialogue = str(shot.get("dialogue", "")).strip()
        shot_wav = audio_dir / f"{sid}.wav"
        clean_wav = audio_dir / f"{sid}_clean.wav"

        effective_dur = base_dur
        speech_dur = 0.0
        has_speech = False

        custom_audio = shot.get("audio_path")
        if custom_audio:
            src = safe_sb_path(custom_audio)
            speech_dur = clean_and_normalize_speech(src, clean_wav, target_lufs)
            has_speech = True
        elif dialogue and engine != "none":
            raw_tts = audio_dir / f"{sid}_raw.wav" if engine in ("voicebox", "chatterbox_id") else audio_dir / f"{sid}_raw.mp3"
            instruct = str(shot.get("action", "")).strip()
            ok = False
            if engine == "chatterbox_id" and raw_tts.exists():
                ok = True
            elif engine == "voicebox":
                ok = synthesize_voicebox(
                    dialogue, raw_tts, vb_url, vb_profile,
                    vb_engine=vb_engine, language=vb_lang, instruct=instruct,
                )
            if not ok:
                tts_engine = "edge-tts" if engine in ("voicebox", "chatterbox_id") else engine
                ok = synthesize_tts(dialogue, raw_tts, tts_engine, voice, pitch=pitch, rate=rate)
            if ok:
                speech_dur = clean_and_normalize_speech(raw_tts, clean_wav, target_lufs)
                raw_tts.unlink(missing_ok=True)
                has_speech = True
            else:
                logger.warning("TTS unavailable for %s; using silence.", sid)

        if has_speech:
            needed_dur = round(PRE_PAD_SEC + speech_dur + POST_PAD_SEC, 2)
            if needed_dur > base_dur:
                logger.info(
                    "Auto-extended %s: %.2fs -> %.2fs (speech=%.2fs) to prevent cutoff",
                    sid, base_dur, needed_dur, speech_dur,
                )
                effective_dur = needed_dur
            else:
                logger.info(
                    "Fitted %s cleanly: %.2fs slot (speech=%.2fs)",
                    sid, effective_dur, speech_dur,
                )
            place_speech_in_slot(clean_wav, shot_wav, effective_dur)
            clean_wav.unlink(missing_ok=True)
        else:
            make_silence(shot_wav, effective_dur)

        if dialogue:
            srt_lines.append(str(srt_idx))
            srt_lines.append(f"{format_srt_time(cursor + PRE_PAD_SEC)} --> {format_srt_time(cursor + effective_dur)}")
            srt_lines.append(dialogue)
            srt_lines.append("")
            srt_idx += 1

        resolved_shots.append({
            "shot_id": sid,
            "scene": shot.get("scene", ""),
            "start_sec": round(cursor, 3),
            "end_sec": round(cursor + effective_dur, 3),
            "duration": round(effective_dur, 3),
            "camera_motion": shot.get("camera_motion", "zoom_in"),
            "zoom_intensity": float(shot.get("zoom_intensity", 1.15)),
            "dialogue": dialogue,
        })
        shot_wavs.append(shot_wav)
        cursor += effective_dur

    total_duration = round(cursor, 3)
    timeline_path = paths["project_dir"] / "resolved_timeline.json"
    write_json(timeline_path, {
        "project_id": data["project_id"],
        "title": data["title"],
        "fps": int(data.get("fps", 30)),
        "resolution": data["resolution"],
        "total_duration": total_duration,
        "shots": resolved_shots,
    })
    logger.info("Wrote audio-driven timeline -> %s (total=%.2fs)", timeline_path.name, total_duration)

    paths["srt_path"].write_text("\n".join(srt_lines), encoding="utf-8")
    logger.info("Wrote SRT subtitles -> %s", paths["srt_path"].name)

    concat_list = audio_dir / "concat_audio.txt"
    concat_list.write_text(
        "\n".join(f"file '{w.resolve()}'" for w in shot_wavs) + "\n",
        encoding="utf-8",
    )
    dialogue_master = audio_dir / "dialogue_master.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list),
            "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(dialogue_master),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    concat_list.unlink(missing_ok=True)

    mix_final = audio_dir / "mix_final.wav"
    bgm_rel = audio_cfg.get("bgm_path", "")
    bgm_path = safe_sb_path(bgm_rel) if bgm_rel else None
    if bgm_path and bgm_path.exists():
        if audio_cfg.get("ducking", True):
            fc = (
                f"[1:a]aloop=loop=-1:size=2e+09,atrim=duration={total_duration:.3f},volume=0.35[bgm];"
                "[bgm][0:a]sidechaincompress=threshold=0.03:ratio=5:attack=5:release=350[ducked];"
                "[0:a][ducked]amix=inputs=2:duration=first:weights='1 0.65'[out]"
            )
        else:
            fc = (
                f"[1:a]aloop=loop=-1:size=2e+09,atrim=duration={total_duration:.3f},volume=0.22[bgm];"
                "[0:a][bgm]amix=inputs=2:duration=first:weights='1 0.5'[out]"
            )
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(dialogue_master), "-i", str(bgm_path),
                "-filter_complex", fc, "-map", "[out]",
                "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(mix_final),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        logger.info("Mixed dialogue + ducked BGM -> %s", mix_final.name)
    else:
        shutil.copy2(dialogue_master, mix_final)
        logger.info("No BGM configured; copied dialogue master -> %s", mix_final.name)

    return 0


if __name__ == "__main__":
    sys.exit(main())
