#!/usr/bin/env python3
"""4-Layer Audio Engine for Grounded 2D Animation (48kHz stereo, Ma pauses, SFX, Ambient, Silence Drop).

Layers:
1. Voice-Over / Multi-Voice Dialogue (speaker -> character voice_profile, Ear-First EQ, Ma breathing preserved)
2. Frame-Accurate Foley / SFX Cues (placed at exact absolute timeline positions)
3. Continuous Ambient Room Tone / Environment Bed (natural J-cut / L-cut bridge across shots)
4. Dynamic Grounded BGM with per-shot cues (normal / duck / swell / silence_drop / fade_out) + VO sidechain ducking

Outputs:
- audio/shot_XX.wav (per-shot VO for lip-sync RMS + 1-2 frame lead)
- audio/dialogue_master.wav, audio/sfx_master.wav, audio/ambient_bed.wav, audio/bgm_dynamic.wav
- audio/mix_final.wav (48kHz stereo ready for final video mux)
- narration.srt
- resolved_timeline.json (complete X-sheet digital timeline with frame indices & v2 acting metadata)
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from audio_synth_bank import synthesize_ambient_bed, synthesize_grounded_bgm, synthesize_sfx
from sb_common import (
    STUDIO_FPS_DEFAULT,
    WORKSPACE_ROOT,
    format_srt_time,
    get_project_paths,
    read_json,
    safe_sb_path,
    sec_to_frame,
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


def clean_and_normalize_speech(
    src_audio: Path,
    clean_wav: Path,
    target_lufs: float,
    tone_profile: str = "",
) -> float:
    """Trim dead head/tail silence, apply Ear-First intimate EQ (+ optional speaker timbre shift), and normalize."""
    extra_eq = ""
    if tone_profile == "friend_calm":
        # Distinct warmer, slightly deeper baritone timbre for second character (100% offline safe)
        extra_eq = "asetrate=48000*0.955,aresample=48000,atempo=1.047,equalizer=f=140:t=q:w=1.2:g=2.5,equalizer=f=3200:t=q:w=1.4:g=-1.5,"
    elif tone_profile == "friend_bright":
        # Distinct slightly brighter, warm conversational timbre for female/lighter counterpart
        extra_eq = "asetrate=48000*1.055,aresample=48000,atempo=0.948,equalizer=f=240:t=q:w=1.2:g=-1.2,equalizer=f=2800:t=q:w=1.4:g=1.6,"
    af = (
        "silenceremove=start_periods=1:start_duration=0.02:start_threshold=-42dB,"
        "areverse,"
        "silenceremove=start_periods=1:start_duration=0.02:start_threshold=-42dB,"
        "areverse,"
        f"{extra_eq}"
        "highpass=f=85,lowpass=f=11500,"
        "equalizer=f=180:t=q:w=1.2:g=1.8,"
        "equalizer=f=2400:t=q:w=1.4:g=1.2,"
        "equalizer=f=4400:t=q:w=1.6:g=-2.2,"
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


def place_speech_in_slot(clean_wav: Path, out_wav: Path, slot_duration: float, pre_pad: float = PRE_PAD_SEC) -> None:
    """Place speech cleanly in its shot slot, preserving trailing Ma pause without word cutoff."""
    pre_ms = int(round(pre_pad * 1000))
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
    import json
    import time
    import urllib.request

    if not profile_id:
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
            return False
        with urllib.request.urlopen(f"{base}/audio/{gen_id}", timeout=60) as aresp:
            raw_out.write_bytes(aresp.read())
        return True
    except Exception as exc:
        logger.warning("Voicebox failed (%s); falling back.", exc)
        return False


def synthesize_chatterbox_id_batch(jobs: list[dict[str, str]], ref_wav: Path, audio_dir: Path) -> bool:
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


def resolve_speaker_voice(shot: dict, data: dict, audio_cfg: dict) -> dict[str, str]:
    """Resolve per-shot voice config from speaker -> character.voice_profile -> audio.voice_profiles."""
    base = {
        "profile_name": "",
        "tts_engine": str(audio_cfg.get("tts_engine", "edge-tts")),
        "voice": str(audio_cfg.get("voice", "id-ID-ArdiNeural")),
        "pitch": str(audio_cfg.get("pitch", "")),
        "rate": str(audio_cfg.get("rate", "")),
        "chatterbox_ref_wav": str(audio_cfg.get("chatterbox_ref_wav", "")),
    }
    speaker = str(shot.get("speaker", "")).strip()
    if not speaker or speaker == "none":
        return base

    profiles = audio_cfg.get("voice_profiles", {}) or {}
    profile_key = ""
    for ch in data.get("characters", []):
        if ch.get("character_id") == speaker or ch.get("name", "").lower() == speaker.lower():
            profile_key = str(ch.get("voice_profile", ""))
            break
    if not profile_key and speaker in profiles:
        profile_key = speaker
    if profile_key and profile_key in profiles:
        base["profile_name"] = profile_key
        prof = profiles[profile_key]
        for k in ("tts_engine", "voice", "pitch", "rate", "chatterbox_ref_wav"):
            if prof.get(k):
                base[k] = str(prof[k])
    return base


def build_sfx_track(resolved_shots: list[dict], total_duration: float, audio_dir: Path) -> Path | None:
    """Render frame-accurate Foley/SFX track from per-shot sfx_cues."""
    events: list[tuple[float, str, float]] = []
    for rs in resolved_shots:
        t0 = float(rs["start_sec"])
        for cue in rs.get("sfx_cues", []) or []:
            sfx_name = str(cue.get("sfx", "")).strip()
            if not sfx_name:
                continue
            at_abs = max(0.0, min(total_duration - 0.05, t0 + float(cue.get("at_sec", 0.0))))
            gain_db = float(cue.get("gain_db", -8.0))
            events.append((at_abs, sfx_name, gain_db))

    if not events:
        return None

    sfx_cache_dir = audio_dir / "_sfx_cache"
    sfx_cache_dir.mkdir(parents=True, exist_ok=True)

    inputs = ["-f", "lavfi", "-t", f"{total_duration:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
    fc_parts = []
    mix_labels = ["[0:a]"]
    for idx, (at_abs, sfx_name, gain_db) in enumerate(events, start=1):
        wav_p = sfx_cache_dir / f"{sfx_name}.wav"
        if not wav_p.exists():
            synthesize_sfx(sfx_name, wav_p)
        inputs.extend(["-i", str(wav_p)])
        delay_ms = int(round(at_abs * 1000))
        lbl = f"[s{idx}]"
        fc_parts.append(f"[{idx}:a]volume={gain_db:.1f}dB,adelay={delay_ms}|{delay_ms}{lbl}")
        mix_labels.append(lbl)

    fc_parts.append(
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0,"
        f"alimiter=limit=0.92[sfx_out]"
    )
    sfx_master = audio_dir / "sfx_master.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", *inputs,
            "-filter_complex", ";".join(fc_parts),
            "-map", "[sfx_out]",
            "-t", f"{total_duration:.3f}",
            "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
            str(sfx_master),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    logger.info("Rendered %d frame-accurate SFX cues -> %s", len(events), sfx_master.name)
    return sfx_master


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate 4-layer audio, SRT, and resolved X-sheet timeline")
    parser.add_argument("--project", required=True, help="Storyboard project_id")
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
    fps = int(data.get("fps", STUDIO_FPS_DEFAULT))
    vb_url = str(audio_cfg.get("voicebox_url", "http://127.0.0.1:17493"))
    vb_profile = str(audio_cfg.get("voicebox_profile_id", ""))
    vb_engine = str(audio_cfg.get("voicebox_engine", "chatterbox"))
    vb_lang = str(audio_cfg.get("voicebox_language", "ms"))
    target_lufs = float(audio_cfg.get("target_lufs", -14))

    # Batch Chatterbox jobs grouped by reference wav
    cb_groups: dict[str, list[dict[str, str]]] = {}
    for s in data["shots"]:
        if s.get("audio_path") or not str(s.get("dialogue", "")).strip():
            continue
        vcfg = resolve_speaker_voice(s, data, audio_cfg)
        if vcfg["tts_engine"] == "chatterbox_id" and vcfg["chatterbox_ref_wav"]:
            cb_groups.setdefault(vcfg["chatterbox_ref_wav"], []).append({
                "text": str(s.get("dialogue", "")).strip(),
                "out_wav": str(audio_dir / f"{s['shot_id']}_raw.wav"),
            })
    for ref_rel, jobs in cb_groups.items():
        synthesize_chatterbox_id_batch(jobs, safe_sb_path(ref_rel), audio_dir)

    srt_lines: list[str] = []
    srt_idx = 1
    cursor = 0.0
    shot_wavs: list[Path] = []
    resolved_shots: list[dict] = []

    for shot in data["shots"]:
        sid = shot["shot_id"]
        base_dur = float(shot["duration"])
        ma_pause = float(shot.get("ma_pause_sec", 0.0))
        dialogue = str(shot.get("dialogue", "")).strip()
        vcfg = resolve_speaker_voice(shot, data, audio_cfg)
        engine = vcfg["tts_engine"]
        shot_wav = audio_dir / f"{sid}.wav"
        clean_wav = audio_dir / f"{sid}_clean.wav"

        effective_dur = max(base_dur, ma_pause if not dialogue else base_dur)
        speech_dur = 0.0
        has_speech = False
        pre_pad = 0.25 if shot.get("audio_cut") == "j_cut" else PRE_PAD_SEC

        custom_audio = shot.get("audio_path")
        tone_prof = vcfg.get("profile_name", "")
        if custom_audio:
            src = safe_sb_path(custom_audio)
            speech_dur = clean_and_normalize_speech(src, clean_wav, target_lufs, tone_profile=tone_prof)
            has_speech = True
        elif dialogue and engine != "none":
            raw_tts = audio_dir / f"{sid}_raw.wav" if engine in ("voicebox", "chatterbox_id") else audio_dir / f"{sid}_raw.mp3"
            instruct = str(shot.get("subtext") or shot.get("action") or "").strip()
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
                ok = synthesize_tts(dialogue, raw_tts, tts_engine, vcfg["voice"], pitch=vcfg["pitch"], rate=vcfg["rate"])
            if ok:
                speech_dur = clean_and_normalize_speech(raw_tts, clean_wav, target_lufs, tone_profile=tone_prof)
                raw_tts.unlink(missing_ok=True)
                has_speech = True
            else:
                logger.warning("TTS unavailable for %s; using silence.", sid)

        if has_speech:
            needed_dur = round(pre_pad + speech_dur + POST_PAD_SEC + ma_pause, 3)
            if needed_dur > effective_dur:
                logger.info(
                    "Auto-extended %s: %.2fs -> %.2fs (speech=%.2fs + ma=%.2fs)",
                    sid, effective_dur, needed_dur, speech_dur, ma_pause,
                )
                effective_dur = needed_dur
            place_speech_in_slot(clean_wav, shot_wav, effective_dur, pre_pad=pre_pad)
            clean_wav.unlink(missing_ok=True)
        else:
            make_silence(shot_wav, effective_dur)

        if dialogue:
            srt_lines.append(str(srt_idx))
            srt_end = cursor + min(effective_dur, pre_pad + speech_dur + POST_PAD_SEC) if has_speech else cursor + effective_dur
            srt_lines.append(f"{format_srt_time(cursor + pre_pad)} --> {format_srt_time(srt_end)}")
            srt_lines.append(dialogue)
            srt_lines.append("")
            srt_idx += 1

        start_f = sec_to_frame(cursor, fps)
        end_f = sec_to_frame(cursor + effective_dur, fps)
        rs_entry = {
            "shot_id": sid,
            "scene": shot.get("scene", ""),
            "beat_type": shot.get("beat_type"),
            "start_sec": round(cursor, 3),
            "end_sec": round(cursor + effective_dur, 3),
            "duration": round(effective_dur, 3),
            "start_frame": start_f,
            "end_frame": end_f,
            "duration_frames": max(1, end_f - start_f),
            "ma_pause_sec": ma_pause,
            "reaction_shot": bool(shot.get("reaction_shot", False)),
            "exposure": shot.get("exposure", "2s"),
            "shot_size": shot.get("shot_size", "MCU"),
            "camera_motion": shot.get("camera_motion", "static"),
            "zoom_intensity": float(shot.get("zoom_intensity", 1.08)),
            "speaker": shot.get("speaker", ""),
            "emotion": shot.get("emotion", "neutral"),
            "subtext": shot.get("subtext", ""),
            "status_shift": shot.get("status_shift", "neutral"),
            "atmosphere": shot.get("atmosphere"),
            "blocking": shot.get("blocking"),
            "visual_ui": shot.get("visual_ui"),
            "sfx_cues": shot.get("sfx_cues", []),
            "bgm_cue": shot.get("bgm_cue", "normal"),
            "audio_cut": shot.get("audio_cut", "hard"),
            "transition_out": shot.get("transition_out", "cut"),
            "dialogue": dialogue,
        }
        resolved_shots.append(rs_entry)
        shot_wavs.append(shot_wav)
        cursor += effective_dur

    total_duration = round(cursor, 3)
    timeline_path = paths["project_dir"] / "resolved_timeline.json"
    write_json(timeline_path, {
        "schema_version": data.get("schema_version", "2.0"),
        "project_id": data["project_id"],
        "title": data["title"],
        "fps": fps,
        "resolution": data["resolution"],
        "total_duration": total_duration,
        "total_frames": sec_to_frame(total_duration, fps),
        "characters": data.get("characters", []),
        "shots": resolved_shots,
    })
    logger.info("Wrote X-sheet timeline -> %s (%.2fs / %d frames @ %dfps)",
                timeline_path.name, total_duration, sec_to_frame(total_duration, fps), fps)

    paths["srt_path"].write_text("\n".join(srt_lines), encoding="utf-8")

    # Layer 1: Concatenate Dialogue Master
    concat_list = audio_dir / "concat_audio.txt"
    concat_list.write_text("\n".join(f"file '{w.resolve()}'" for w in shot_wavs) + "\n", encoding="utf-8")
    dialogue_master = audio_dir / "dialogue_master.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list),
            "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(dialogue_master),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    concat_list.unlink(missing_ok=True)

    # Layer 2: Frame-Accurate SFX Master
    sfx_master = build_sfx_track(resolved_shots, total_duration, audio_dir)

    # Layer 3: Continuous Ambient Bed
    ambient_type = str(audio_cfg.get("ambient_bed", "none"))
    ambient_gain_db = float(audio_cfg.get("ambient_gain_db", -26.0))
    ambient_wav: Path | None = None
    if ambient_type and ambient_type != "none":
        ambient_wav = synthesize_ambient_bed(ambient_type, total_duration, audio_dir / "ambient_bed.wav")
        logger.info("Synthesized ambient bed '%s' (%.1f dB)", ambient_type, ambient_gain_db)

    # Layer 4: Dynamic BGM (with Silence Drops & Swells)
    bgm_mood = str(audio_cfg.get("bgm_mood", "none"))
    bgm_rel = str(audio_cfg.get("bgm_path", ""))
    bgm_wav: Path | None = None
    if bgm_rel:
        cand = safe_sb_path(bgm_rel)
        if cand.exists():
            bgm_wav = cand
    elif bgm_mood and bgm_mood not in ("none", "magic"):
        bgm_wav = synthesize_grounded_bgm(bgm_mood, total_duration, audio_dir / "bgm_dynamic.wav", shot_cues=resolved_shots)
        logger.info("Synthesized dynamic grounded BGM '%s' with per-shot silence_drop cues", bgm_mood)

    # Mix all active layers into mix_final.wav
    mix_final = audio_dir / "mix_final.wav"
    cmd = ["ffmpeg", "-y", "-i", str(dialogue_master)]
    fc: list[str] = ["[0:a]aresample=48000[vo]"]
    mix_inputs = ["[vo]"]
    next_idx = 1

    if sfx_master and sfx_master.exists():
        cmd.extend(["-i", str(sfx_master)])
        fc.append(f"[{next_idx}:a]aresample=48000[sfx]")
        mix_inputs.append("[sfx]")
        next_idx += 1

    if ambient_wav and ambient_wav.exists():
        cmd.extend(["-i", str(ambient_wav)])
        fc.append(f"[{next_idx}:a]aresample=48000,volume={ambient_gain_db:.1f}dB[amb]")
        mix_inputs.append("[amb]")
        next_idx += 1

    if bgm_wav and bgm_wav.exists():
        cmd.extend(["-i", str(bgm_wav)])
        # Vocal-pocket EQ (-4dB @ 1.4kHz & 2.8kHz) so grounded VO stays crystal clear
        if audio_cfg.get("ducking", True):
            fc.append(
                f"[{next_idx}:a]aloop=loop=-1:size=2e+09,atrim=duration={total_duration:.3f},"
                "equalizer=f=1400:t=q:w=1.2:g=-4.0,equalizer=f=2800:t=q:w=1.4:g=-3.5,volume=0.38[bgm_eq];"
                "[bgm_eq][vo]sidechaincompress=threshold=0.025:ratio=4.5:attack=8:release=380[bgm_duck]"
            )
            mix_inputs.append("[bgm_duck]")
        else:
            fc.append(
                f"[{next_idx}:a]aloop=loop=-1:size=2e+09,atrim=duration={total_duration:.3f},volume=0.22[bgm_flat]"
            )
            mix_inputs.append("[bgm_flat]")
        next_idx += 1

    if len(mix_inputs) == 1:
        shutil.copy2(dialogue_master, mix_final)
    else:
        fc.append(
            f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:duration=first:normalize=0,"
            "alimiter=limit=0.92[final_mix]"
        )
        cmd.extend([
            "-filter_complex", ";".join(fc),
            "-map", "[final_mix]",
            "-t", f"{total_duration:.3f}",
            "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
            str(mix_final),
        ])
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        logger.info("Mixed %d audio layers -> %s", len(mix_inputs), mix_final.name)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
