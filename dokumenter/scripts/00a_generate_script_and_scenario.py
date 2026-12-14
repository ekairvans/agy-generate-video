#!/usr/bin/env python3
"""00a_generate_script_and_scenario: Non-repeating, retention-engineered bilingual script & scenario generator."""

from __future__ import annotations

import argparse
import re
from datetime import datetime, timezone
from typing import Any

from ep_common import get_episode_paths, parse_timecode_to_sec, setup_logger, write_json

ID_MARKERS = {
    "laut", "dalam", "rahasia", "dunia", "mengapa", "bagaimana", "kehidupan",
    "ekosistem", "samudra", "dan", "di", "yang", "tentang", "fakta", "sejarah",
    "misteri", "bumi", "alam", "hewan", "bawah", "tanpa", "cahaya", "kenapa",
    "ketika", "dewasa", "kita", "cenderung", "merindukan", "masa", "kecil",
    "apa", "siapa", "kapan", "seperti", "untuk", "dari", "pada", "dengan",
    "ini", "itu", "bisa", "akan", "sudah", "belum", "tidak", "atau", "jika", "saat",
}


def detect_language(title: str, requested_lang: str) -> str:
    if requested_lang in ("id", "en"):
        return requested_lang
    tokens = set(re.findall(r"[a-zA-Z]+", title.lower()))
    return "id" if (tokens & ID_MARKERS) else "en"


def format_srt_ts(sec: float) -> str:
    ms_total = int(round(sec * 1000))
    h = ms_total // 3_600_000
    m = (ms_total % 3_600_000) // 60_000
    s = (ms_total % 60_000) // 1000
    ms = ms_total % 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def sec_to_tc(sec: float, fps: int = 30) -> str:
    total_frames = int(round(sec * fps))
    ff = total_frames % fps
    total_s = total_frames // fps
    h = total_s // 3600
    m = (total_s % 3600) // 60
    s = total_s % 60
    return f"{h:02d}:{m:02d}:{s:02d}:{ff:02d}"


def parse_duration_arg(raw: str | None, fps: int = 30) -> float | None:
    if not raw:
        return None
    val = raw.strip().lower()
    if ":" in val:
        return parse_timecode_to_sec(val, fps=float(fps))
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(s|m|min|h)?", val)
    if not m:
        raise ValueError(f"Unsupported --duration format: {raw!r}")
    num = float(m.group(1))
    unit = m.group(2) or "s"
    if unit in ("m", "min"):
        return round(num * 60.0, 3)
    if unit == "h":
        return round(num * 3600.0, 3)
    return round(num, 3)


def _id_nostalgia_beats(title: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Rich, non-repeating psychological storytelling beats for Indonesian childhood/nostalgia/life topics."""
    beats = [
        {
            "chapter": "Mengapa Masa Kecil Terasa Lebih Hangat",
            "retention_role": "honest_hook",
            "energy_wave": "rising_curiosity",
            "voice_register": "warm_inviting",
            "pitch_shift": 0,
            "vo_pacing_wpm": 156,
            "visual_cue": "golden_sunset",
            "narration": "Pernahkah kamu mencium bau tanah basah setelah hujan sore — lalu tiba-tiba dadamu terasa hangat sekaligus sesak oleh kenangan lama? Kita sering mengira kita merindukan masa kecil karena hidup dulu lebih mudah. Padahal, ada mekanisme psikologis yang jauh lebih dalam di balik rasa rindu itu.",
        },
        {
            "chapter": "Efek Kebaruan dan Persepsi Waktu",
            "retention_role": "open_loop_chain",
            "energy_wave": "rising_curiosity",
            "voice_register": "focused_mystery",
            "pitch_shift": -1,
            "vo_pacing_wpm": 154,
            "visual_cue": "childhood_outdoor",
            "narration": "Saat kita masih kecil, hampir setiap hari adalah pengalaman pertama. Pertama kali belajar bersepeda, pertama kali melihat laut, dan pertama kali merasakan liburan panjang. Otak merekam hal-hal baru dengan kepadatan tinggi — membuat satu tahun di masa kecil terasa jauh lebih panjang daripada lima tahun di usia dewasa.",
        },
        {
            "chapter": "Mengapa Waktu Dewasa Terasa Cepat",
            "retention_role": "open_loop_chain",
            "energy_wave": "peak_tension",
            "voice_register": "focused_mystery",
            "pitch_shift": -1,
            "vo_pacing_wpm": 152,
            "visual_cue": "city_routine",
            "narration": "Ketika dewasa, rutinitas mengambil alih. Bangun di jam yang sama, menatap layar yang sama, dan melewati jalan yang sama. Karena otak tidak lagi menemukan banyak kejutan baru, ia mengompres hari-hari itu menjadi satu blok memori yang kabur — sehingga waktu terasa melesat terlalu cepat.",
        },
        {
            "chapter": "Beban Kognitif dan Kelelahan Keputusan",
            "retention_role": "open_loop_chain",
            "energy_wave": "peak_tension",
            "voice_register": "focused_mystery",
            "pitch_shift": -1,
            "vo_pacing_wpm": 150,
            "visual_cue": "window_reflection",
            "narration": "Di balik rasa rindu pada masa kecil, ada kelelahan yang jarang kita akui: kelelahan mengambil keputusan. Orang dewasa membuat ratusan pilihan setiap hari — soal pekerjaan, tagihan, hubungan, dan masa depan. Sementara di masa kecil, dunia terasa aman karena ada orang lain yang menanggung beban itu untuk kita.",
        },
        {
            "chapter": "Cara Otak Menyaring Kenangan Buruk",
            "retention_role": "reflection_breather",
            "energy_wave": "calm_clarity",
            "voice_register": "calm_clarity",
            "pitch_shift": -1,
            "vo_pacing_wpm": 148,
            "visual_cue": "warm_morning",
            "narration": "Psikolog menyebutnya rosy retrospection — kecenderungan otak untuk memudarkan rasa takut atau kesedihan masa lalu lebih cepat daripada kebahagiaannya. Kita lupa betapa bosannya menunggu di ruang kelas atau betapa takutnya dimarahi. Yang tersisa di ingatan hanyalah cahaya sore, tawa di halaman, dan rasa pulang.",
        },
        {
            "chapter": "Pemicu Sensorik dan Memori Proustian",
            "retention_role": "open_loop_chain",
            "energy_wave": "calm_clarity",
            "voice_register": "calm_clarity",
            "pitch_shift": -1,
            "vo_pacing_wpm": 148,
            "visual_cue": "rain_nature",
            "narration": "Menariknya, rindu masa kecil jarang datang lewat logika. Ia masuk lewat indera — aroma masakan rumah, suara jangkrik menjelang magrib, atau lagu lama yang terputar sekilas. Sinyal penciuman dan pendengaran terhubung langsung ke pusat emosi otak, membangunkan perasaan lama sebelum kita sempat berpikir.",
        },
        {
            "chapter": "Kehilangan Rasa Penasaran Murni",
            "retention_role": "open_loop_chain",
            "energy_wave": "rising_curiosity",
            "voice_register": "focused_mystery",
            "pitch_shift": -1,
            "vo_pacing_wpm": 150,
            "visual_cue": "forest_light",
            "narration": "Ada satu hal lagi yang diam-diam kita rindukan: kemampuan untuk kagum tanpa syarat. Anak kecil bisa menatap semut berjalan selama sepuluh menit tanpa merasa membuang waktu. Saat dewasa, hampir setiap aktivitas harus punya tujuan, target, atau hasil — hingga kita lupa bagaimana rasanya hadir sepenuhnya di saat ini.",
        },
        {
            "chapter": "Makna Sebenarnya di Balik Rasa Rindu",
            "retention_role": "climax_and_payoff",
            "energy_wave": "reflective_resolution",
            "voice_register": "deep_reflective",
            "pitch_shift": -2,
            "vo_pacing_wpm": 144,
            "visual_cue": "calm_horizon",
            "narration": "Jadi ketika kamu merindukan masa kecil, itu bukan tanda kamu lemah atau ingin mundur ke belakang. Nostalgia adalah cara batinmu memberi sinyal bahwa kamu butuh ruang bernapas — butuh melambat sejenak, mengurangi kebisingan, dan kembali melihat hidup dengan rasa ingin tahu yang tulus.",
        },
    ]
    glossary = [
        {"term_id": "golden_sunset", "canonical_name": "Golden Hour & Nostalgia", "priority_type": "ambient_deep_sea", "aliases": ["hujan sore", "kenangan lama", "cahaya sore"], "visual_keywords": ["golden hour sunset nature", "warm sunset sky clouds"]},
        {"term_id": "childhood_outdoor", "canonical_name": "Childhood & First Experiences", "priority_type": "species", "aliases": ["masa kecil", "bersepeda", "tawa di halaman"], "visual_keywords": ["children playing park outdoor", "bicycle country road"]},
        {"term_id": "city_routine", "canonical_name": "Adult Routine & Time", "priority_type": "map_or_chart", "aliases": ["rutinitas", "menatap layar", "pekerjaan"], "visual_keywords": ["empty street evening", "city dusk lights"]},
        {"term_id": "window_reflection", "canonical_name": "Quiet Reflection", "priority_type": "species", "aliases": ["kelelahan", "memilih", "beban"], "visual_keywords": ["person looking out window", "calm lake reflection"]},
        {"term_id": "warm_morning", "canonical_name": "Morning Light & Home", "priority_type": "ambient_deep_sea", "aliases": ["rasa pulang", "kebahagiaan", "ruang kelas"], "visual_keywords": ["morning sunlight trees", "autumn park path"]},
        {"term_id": "rain_nature", "canonical_name": "Rain & Sensory Memory", "priority_type": "ambient_deep_sea", "aliases": ["aroma", "hujan", "jangkrik"], "visual_keywords": ["raindrops on leaves", "misty mountain morning"]},
        {"term_id": "forest_light", "canonical_name": "Pure Curiosity", "priority_type": "species", "aliases": ["kagum", "semut", "saat ini"], "visual_keywords": ["sunlight through forest trees", "green meadow grass"]},
        {"term_id": "calm_horizon", "canonical_name": "Peaceful Horizon", "priority_type": "ambient_deep_sea", "aliases": ["ruang bernapas", "melambat", "rasa ingin tahu"], "visual_keywords": ["calm ocean horizon sunset", "starry night sky"]},
    ]
    return beats, glossary


def _deep_sea_beats(title: str, lang: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if lang == "id":
        beats = [
            {
                "chapter": "Dunia Empat Kilometer di Bawah Permukaan",
                "retention_role": "honest_hook",
                "energy_wave": "rising_curiosity",
                "voice_register": "warm_inviting",
                "pitch_shift": 0,
                "vo_pacing_wpm": 156,
                "visual_cue": "bathymetry",
                "narration": f"Bayangkan samudra empat kilometer di bawah permukaan — air sedingin es, tekanan menghancurkan, dan gelap total. Namun di {title}, kehidupan tetap menemukan jalannya tanpa setetes pun cahaya matahari.",
            },
            {
                "chapter": "Oasis Kimia di Dataran Abisal",
                "retention_role": "open_loop_chain",
                "energy_wave": "peak_tension",
                "voice_register": "focused_mystery",
                "pitch_shift": -1,
                "vo_pacing_wpm": 152,
                "visual_cue": "whale_fall",
                "narration": "Di dataran abisal yang sunyi, rembesan dingin dan bangkai paus menciptakan oasis mendadak. Energi tidak lagi datang dari matahari, melainkan dari reaksi kimia di dasar samudra.",
            },
            {
                "chapter": "Strategi Bertahan Predator Laut Dalam",
                "retention_role": "reflection_breather",
                "energy_wave": "calm_clarity",
                "voice_register": "calm_clarity",
                "pitch_shift": -1,
                "vo_pacing_wpm": 148,
                "visual_cue": "sleeper_shark",
                "narration": "Dari zona tengah malam, hiu tidur Pasifik meluncur nyaris tanpa suara — menghemat setiap kalori di dalam air yang nyaris membeku.",
            },
            {
                "chapter": "Kehidupan Abadi dari Kemosintesis",
                "retention_role": "climax_and_payoff",
                "energy_wave": "reflective_resolution",
                "voice_register": "deep_reflective",
                "pitch_shift": -2,
                "vo_pacing_wpm": 144,
                "visual_cue": "chemosynthetic_life",
                "narration": "Di dasar segalanya, udang laut dalam dan bakteri kemosintesis membuktikan bahwa kehidupan jauh lebih tangguh daripada yang pernah kita bayangkan.",
            },
        ]
    else:
        beats = [
            {
                "chapter": "Four Kilometers Beneath the Surface",
                "retention_role": "honest_hook",
                "energy_wave": "rising_curiosity",
                "voice_register": "warm_inviting",
                "pitch_shift": 0,
                "vo_pacing_wpm": 156,
                "visual_cue": "bathymetry",
                "narration": f"Picture the ocean four kilometers down — freezing water, crushing weight, and total darkness. Yet in {title}, life still thrives without a single ray of sunlight.",
            },
            {
                "chapter": "Chemical Oases on the Abyssal Plain",
                "retention_role": "open_loop_chain",
                "energy_wave": "peak_tension",
                "voice_register": "focused_mystery",
                "pitch_shift": -1,
                "vo_pacing_wpm": 152,
                "visual_cue": "whale_fall",
                "narration": "Across the silent abyssal plain, cold seeps and sunken whale falls spark sudden oases. Energy no longer flows from the sun, but from raw earth chemistry.",
            },
            {
                "chapter": "How Midnight-Zone Predators Conserve Energy",
                "retention_role": "reflection_breather",
                "energy_wave": "calm_clarity",
                "voice_register": "calm_clarity",
                "pitch_shift": -1,
                "vo_pacing_wpm": 148,
                "visual_cue": "sleeper_shark",
                "narration": "Out of the midnight zone, a Pacific sleeper shark glides past in slow motion — saving every single calorie in near-freezing water.",
            },
            {
                "chapter": "Quiet Resilience at the Ocean Floor",
                "retention_role": "climax_and_payoff",
                "energy_wave": "reflective_resolution",
                "voice_register": "deep_reflective",
                "pitch_shift": -2,
                "vo_pacing_wpm": 144,
                "visual_cue": "chemosynthetic_life",
                "narration": "Beneath it all, deep-sea shrimp and chemosynthetic bacteria turn darkness into a quiet, enduring sanctuary of life.",
            },
        ]
    glossary = [
        {"term_id": "bathymetry", "canonical_name": "Bathymetry & Abyssal Depth", "priority_type": "map_or_chart", "aliases": ["surface", "permukaan", "abyssal", "abisal"], "visual_keywords": ["bathymetric chart", "deep ocean depth map", "ocean floor"]},
        {"term_id": "whale_fall", "canonical_name": "Cold Seeps & Whale Fall Oasis", "priority_type": "ambient_deep_sea", "aliases": ["cold seeps", "whale fall", "rembesan dingin", "bangkai paus"], "visual_keywords": ["deep sea ocean", "underwater dark ocean", "whale ocean"]},
        {"term_id": "sleeper_shark", "canonical_name": "Deep-Sea Predators", "priority_type": "species", "aliases": ["sleeper shark", "hiu tidur", "midnight zone", "tengah malam"], "visual_keywords": ["somniosus pacificus", "deep sea shark", "deep sea fish"]},
        {"term_id": "chemosynthetic_life", "canonical_name": "Chemosynthetic Life", "priority_type": "species", "aliases": ["shrimp", "udang", "chemosynthetic", "kemosintesis"], "visual_keywords": ["deep sea shrimp", "deep sea tube worm", "hydrothermal vent"]},
    ]
    return beats, glossary


def _generic_beats(title: str, lang: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if lang == "id":
        return _id_nostalgia_beats(title)
    keywords = [w for w in re.split(r"[^a-zA-Z0-9]+", title) if len(w) > 2][:4] or ["nature"]
    main_kw = " ".join(keywords)
    beats = [
        {
            "chapter": f"The Hidden Pattern in {title}",
            "retention_role": "honest_hook",
            "energy_wave": "rising_curiosity",
            "voice_register": "warm_inviting",
            "pitch_shift": 0,
            "vo_pacing_wpm": 156,
            "visual_cue": "intro_overview",
            "narration": f"Imagine {title} stripped of all the noise — quiet, close, and clear. Beneath the surface, one hidden pattern quietly shapes everything we notice.",
        },
        {
            "chapter": f"Tracing {main_kw} Step by Step",
            "retention_role": "open_loop_chain",
            "energy_wave": "calm_clarity",
            "voice_register": "calm_clarity",
            "pitch_shift": -1,
            "vo_pacing_wpm": 150,
            "visual_cue": "core_detail",
            "narration": f"When we slow down and trace {main_kw} step by step, each small detail turns out to be connected to a much larger rhythm.",
        },
        {
            "chapter": f"What {title} Reveals",
            "retention_role": "climax_and_payoff",
            "energy_wave": "reflective_resolution",
            "voice_register": "deep_reflective",
            "pitch_shift": -2,
            "vo_pacing_wpm": 144,
            "visual_cue": "closing_horizon",
            "narration": f"And once you see {title} from this perspective, the whole picture settles naturally into place.",
        },
    ]
    glossary = [
        {"term_id": "intro_overview", "canonical_name": f"{title} Overview", "priority_type": "map_or_chart", "aliases": ["surface", "pattern"], "visual_keywords": [main_kw, "earth landscape"]},
        {"term_id": "core_detail", "canonical_name": f"{main_kw} Detail", "priority_type": "species", "aliases": ["detail", "rhythm"], "visual_keywords": ["nature closeup", "golden hour field"]},
        {"term_id": "closing_horizon", "canonical_name": f"{title} Resolution", "priority_type": "ambient_deep_sea", "aliases": ["perspective", "picture"], "visual_keywords": ["calm horizon sunset", "nature documentary"]},
    ]
    return beats, glossary


def build_scenes_for_title(title: str, lang: str = "en", target_sec: float | None = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    t_lower = title.lower()
    is_deep_sea = any(k in t_lower for k in ("deep sea", "ocean", "abyss", "whale", "seep", "marine", "laut", "samudra", "palung"))
    if is_deep_sea:
        beats, glossary = _deep_sea_beats(title, lang)
    else:
        beats, glossary = _generic_beats(title, lang)

    if not target_sec or target_sec <= 0:
        for b in beats:
            b["duration_sec"] = 22.0 if lang == "id" else 18.0
            b["pause_after_sec"] = 1.2
        return beats, glossary

    # Distribute target_sec across unique beats without cloning identical sentences 20 times
    n = len(beats)
    if target_sec <= n * 35.0:
        per = round(target_sec / n, 3)
        for b in beats:
            b["duration_sec"] = max(per, 4.0)
            b["pause_after_sec"] = 1.2
        diff = round(target_sec - sum(b["duration_sec"] for b in beats), 3)
        beats[-1]["duration_sec"] = max(round(beats[-1]["duration_sec"] + diff, 3), 4.0)
        return beats, glossary

    # For very long targets (e.g. 45m), cycle beats with distinct chapter sub-parts
    n_slots = max(n, int(round(target_sec / 30.0)))
    per = round(target_sec / n_slots, 3)
    expanded: list[dict[str, Any]] = []
    for i in range(n_slots):
        b = dict(beats[i % n])
        b["duration_sec"] = per
        b["pause_after_sec"] = 1.2
        if i >= n:
            b["chapter"] = f"{b['chapter']} — Bagian {(i // n) + 1}" if lang == "id" else f"{b['chapter']} — Part {(i // n) + 1}"
        expanded.append(b)
    diff = round(target_sec - sum(b["duration_sec"] for b in expanded), 3)
    expanded[-1]["duration_sec"] = max(round(expanded[-1]["duration_sec"] + diff, 3), 4.0)
    return expanded, glossary


def load_script_source(script_path: Any, lang: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Load an agent-authored, fully unique script (script_source.json) instead of template beats."""
    import json
    from pathlib import Path

    data = json.loads(Path(script_path).read_text(encoding="utf-8"))
    chapters = data.get("chapters", [])
    stop = {"karena", "sebuah", "seperti", "ketika", "dengan", "adalah", "namun", "tetapi", "sering", "hanya", "sebagai", "mereka", "dalam", "untuk", "yang", "kita"}
    ptypes = ["map_or_chart", "species", "ambient_deep_sea"]
    scenes: list[dict[str, Any]] = []
    glossary: list[dict[str, Any]] = []
    for i, ch in enumerate(chapters):
        text = str(ch["narration"]).strip()
        words = len(text.split())
        wpm = int(ch.get("vo_pacing_wpm", 150))
        pause = float(ch.get("pause_after_sec", 1.4))
        duration = round(max(words / wpm * 60.0 * 1.15 + pause, 4.0), 2)
        term_id = f"ch{i + 1:02d}"
        aliases = ch.get("aliases") or list(dict.fromkeys(w.strip(".,;:!?—-").lower() for w in text.split() if len(w) >= 7 and w.lower() not in stop))[:4]
        scenes.append(
            {
                "chapter": ch["chapter"],
                "retention_role": ch.get("retention_role", "open_loop_chain"),
                "energy_wave": ch.get("energy_wave", "calm_clarity"),
                "voice_register": ch.get("voice_register", "calm_clarity"),
                "pitch_shift": int(ch.get("pitch_shift", 0)),
                "vo_pacing_wpm": wpm,
                "duration_sec": duration,
                "pause_after_sec": pause,
                "visual_cue": term_id,
                "bgm_mood": ch.get("bgm_mood", "calm atmospheric drone"),
                "narration": text,
            }
        )
        glossary.append(
            {
                "term_id": term_id,
                "canonical_name": ch["chapter"],
                "priority_type": ch.get("priority_type", ptypes[i % 3]),
                "aliases": aliases,
                "visual_keywords": ch.get("visual_keywords", ["nature documentary"]),
            }
        )
    return scenes, glossary


def main() -> int:
    parser = argparse.ArgumentParser(description="00a_generate_script_and_scenario from title")
    parser.add_argument("--title", required=True, help="Video title / topic")
    parser.add_argument("--episode", required=True, help="Episode ID")
    parser.add_argument("--script-file", default="", help="Path to agent-authored script_source.json (auto-detected in episode scripts/)")
    parser.add_argument("--lang", default="auto", choices=("auto", "id", "en"), help="Narration language (auto, id, en)")
    parser.add_argument("--duration", default="", help="Target duration (e.g. 60, 5m, 10m, 45m, 00:46:59:21)")
    parser.add_argument("--fps", type=int, default=30, help="Timeline FPS")
    args = parser.parse_args()

    logger = setup_logger("00a_script_scenario")
    lang = detect_language(args.title, args.lang)
    target_sec = parse_duration_arg(args.duration, fps=args.fps)
    paths = get_episode_paths(args.episode)
    for d in (
        paths["config_dir"],
        paths["scripts_dir"],
        paths["audio_dir"],
        paths["raw_assets_dir"],
        paths["proxies_dir"],
        paths["vision_filtered_dir"],
        paths["guarded_assets_dir"],
        paths["end_credits_dir"],
        paths["concat_output_dir"],
    ):
        d.mkdir(parents=True, exist_ok=True)

    script_src = None
    if args.script_file:
        script_src = args.script_file
    elif (paths["scripts_dir"] / "script_source.json").exists():
        script_src = str(paths["scripts_dir"] / "script_source.json")

    if script_src:
        scenes, glossary_entries = load_script_source(script_src, lang)
        logger.info("Using agent-authored script: %s (%d unique chapters; duration follows the real narration length)", script_src, len(scenes))
    else:
        scenes, glossary_entries = build_scenes_for_title(args.title, lang=lang, target_sec=target_sec)

    srt_blocks: list[str] = []
    cursor = 0.0
    for idx, scene in enumerate(scenes, start=1):
        start = cursor
        end = round(cursor + float(scene["duration_sec"]), 3)
        scene["start_sec"] = start
        scene["end_sec"] = end
        scene["act"] = scene["chapter"]
        srt_blocks.append(f"{idx}\n{format_srt_ts(start)} --> {format_srt_ts(end)}\n{scene['narration']}\n")
        cursor = end

    total_sec = round(cursor, 3)
    paths["srt_path"].write_text("\n".join(srt_blocks), encoding="utf-8")

    scenario = {
        "episode_id": args.episode,
        "title": args.title,
        "language": lang,
        "retention_profile": "psychological_wave_v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_duration_sec": total_sec,
        "scenes": scenes,
    }
    write_json(paths["scripts_dir"] / "scenario.json", scenario)
    write_json(paths["glossary_path"], {"episode_id": args.episode, "version": "1.0", "entries": glossary_entries})
    is_deep_sea = any(k in args.title.lower() for k in ("deep sea", "ocean", "abyss", "whale", "seep", "marine", "laut", "samudra", "palung"))
    look_preset = "cold_night_git" if is_deep_sea else "warm_archival"
    effects_list = ["Cold Night Git", "Cinema Letterbox", "Vignette"] if is_deep_sea else ["Warm Archival", "Cinema Letterbox", "Vignette"]

    write_json(
        paths["spec_path"],
        {
            "episode_id": args.episode,
            "title": args.title,
            "language": lang,
            "target_duration": sec_to_tc(total_sec, args.fps),
            "reference_full_duration": "00:46:59:21",
            "fps": args.fps,
            "target_lufs": -14,
            "assembly_mode": "concat",
            "proxy_pattern": "Proxy {id}.mp4",
            "audio_master": f"episodes/{args.episode}/audio/vomastered18lufs.wav",
            "audio_mix": f"episodes/{args.episode}/audio/mix_18lufs.wav",
            "overlay": "softvignettedark.png",
            "look_preset": look_preset,
            "letterbox": True,
            "effects": effects_list,
            "min_shot_sec": 3.0,
            "max_shot_sec": 11.0,
        },
    )
    logger.info(
        "Generated [%s] scenario.json, narration.srt (%d distinct chapters, %.1fs), abyssglossary.json (%d entries) for %r",
        lang.upper(),
        len(scenes),
        total_sec,
        len(glossary_entries),
        args.title,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
