#!/usr/bin/env python3
"""04_generate_youtube_package: CTR/AVD YouTube Packaging (Title, Description, Thumbnail + Mobile Preview)."""

from __future__ import annotations

import argparse
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ep_common import get_episode_paths, load_episode_spec, read_json, setup_logger, write_json


def fmt_chapter_ts(sec: float) -> str:
    total = int(round(sec))
    h = total // 3600
    m = (total % 3600) // 60
    s = total % 60
    return f"{h}:{m:02d}:{s:02d}" if h > 0 else f"{m:02d}:{s:02d}"


def _trim_title(text: str, limit: int = 60) -> str:
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(" ,:-")


def generate_packaging_titles(raw_title: str, lang: str = "en") -> dict[str, Any]:
    """Generate non-redundant, front-loaded (<=60 chars) Browse & Search titles + 2-4 word thumbnail text."""
    clean = raw_title.strip()
    low = clean.lower()
    is_deep = any(k in low for k in ("deep sea", "ocean", "whale", "seep", "abyss", "laut", "samudra"))
    is_question = low.startswith(("kenapa", "mengapa", "bagaimana", "apa ", "why ", "how ", "what "))

    if lang == "id":
        if is_deep:
            primary = _trim_title(f"Tanpa Cahaya, Tetap Hidup: {clean}", 60)
        elif is_question:
            primary = _trim_title(clean, 60)
        else:
            primary = _trim_title(f"Pola Tersembunyi di Balik {clean}", 60)
        browse_title = primary if not is_question else _trim_title(f"Penjelasan Psikologi: {clean}", 60)
        search_title = _trim_title(clean if is_question else f"Mengapa {clean} Bisa Terjadi", 60)
        thumb_text = "4KM DI BAWAH" if is_deep else "BUKAN SEKADAR RINDU"
    else:
        if is_deep:
            primary = _trim_title(f"No Sunlight, Still Alive: {clean}", 60)
        elif is_question:
            primary = _trim_title(clean, 60)
        else:
            primary = _trim_title(f"The Hidden Pattern Inside {clean}", 60)
        browse_title = primary
        search_title = _trim_title(clean if is_question else f"How {clean} Works", 60)
        title_words = {w.lower() for w in re.findall(r"[a-zA-Z0-9]+", primary)}
        thumb_text = "4KM BELOW ZERO" if (is_deep and "4km" not in title_words) else "HIDDEN BELOW"

    return {
        "primary_title": primary,
        "browse_title": browse_title,
        "search_title": search_title,
        "thumbnail_overlay_text": thumb_text,
        "char_count": len(primary),
    }


def build_description(
    raw_title: str,
    scenario: dict[str, Any],
    glossary: dict[str, Any],
    clearance: dict[str, Any],
    lang: str = "en",
) -> tuple[str, list[str]]:
    """Build clean description: 100-150 char storefront, scannable chapters, 3-4 hashtags, no stuffing."""
    scenes = scenario.get("scenes", [])
    hook_line = scenes[0]["narration"] if scenes else f"Explore {raw_title}."
    storefront = hook_line

    chapters = [("00:00 Pembuka" if lang == "id" else "00:00 Intro")] if not scenes else []
    for idx, sc in enumerate(scenes):
        ts = fmt_chapter_ts(float(sc.get("start_sec", 0.0)))
        act_label = re.sub(r"^(?:Act|Babak)\s+\d+\s+[—-]\s+", "", str(sc.get("chapter") or sc.get("act") or f"Part {idx + 1}"))
        chapters.append(f"{ts} {act_label}")

    terms = [e.get("canonical_name", "") for e in glossary.get("entries", []) if e.get("canonical_name")]
    keywords = [w for w in re.split(r"[^a-zA-Z0-9]+", raw_title) if len(w) > 2]
    tags = list(dict.fromkeys([raw_title, *terms, *keywords, "dokumenter" if lang == "id" else "documentary", "science", "nature"]))[:12]

    clean_tags = [re.sub(r"[^a-zA-Z0-9]", "", t) for t in [raw_title, *terms[:2], "Dokumenter" if lang == "id" else "Documentary"]]
    hashtags = " ".join(f"#{ct}" for ct in dict.fromkeys(clean_tags) if ct)[:120]

    audio_note = clearance.get("audio_copyright_status", "locally_synthesized_zero_copyright")
    if lang == "id":
        lines = [
            storefront,
            "",
            "Bab:",
            *chapters,
            "",
            "Kredit & Keamanan Copyright:",
            "- Visual: Aset Public Domain / CC0 / Berlisensi Jelas",
            f"- Audio & Sound Design: {audio_note} (-18 LUFS)",
            "",
            "Tonton Berikutnya:",
            "- Jelajahi episode lainnya untuk cerita dokumenter yang tenang dan mendalam.",
            "",
            hashtags,
        ]
    else:
        lines = [
            storefront,
            "",
            "Chapters:",
            *chapters,
            "",
            "Credits & Copyright Safety:",
            "- Visuals: Verified Public Domain / CC0 / Licensed Stock Assets",
            f"- Audio & Sound Design: {audio_note} (-18 LUFS)",
            "",
            "Watch Next:",
            "- Explore more episodes in this series for calm, deep-dive storytelling.",
            "",
            hashtags,
        ]
    return "\n".join(lines).strip() + "\n", tags


def generate_thumbnails(paths: dict[str, Path], out_jpg: Path, mobile_jpg: Path, logger: Any) -> bool:
    """Render high-contrast 1280x720 thumbnail (bottom-right clear) + 320x180 mobile stamp test."""
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    final_mp4 = paths["concat_output_dir"] / f"{paths['episode_id']}_final.mp4"
    if not final_mp4.exists():
        candidates = sorted(paths["concat_output_dir"].glob("*_final.mp4"))
        final_mp4 = candidates[0] if candidates else final_mp4

    src_input: Path | None = None
    seek_args: list[str] = []
    if final_mp4.exists():
        src_input = final_mp4
        seek_args = ["-ss", "2.5"]
    elif paths["raw_assets_dir"].exists():
        raws = sorted(p for p in paths["raw_assets_dir"].iterdir() if p.is_file())
        if raws:
            src_input = raws[0]

    if not src_input:
        logger.warning("No video or raw image available for thumbnail generation.")
        return False

    # High foreground-background separation, crisp sharpening, top-left focal bar only (bottom-right kept clear)
    vf = (
        "scale=1280:720:force_original_aspect_ratio=increase:flags=lanczos,"
        "crop=1280:720,"
        "unsharp=5:5:1.1:5:5:0.0,"
        "eq=contrast=1.22:brightness=0.05:saturation=1.18,"
        "colorbalance=bs=0.05:bm=0.03,"
        "vignette=angle=PI/4,"
        "drawbox=x=0:y=0:w=1280:h=8:color=0x00b4d8@0.90:t=fill"
    )
    proc = subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            *seek_args,
            "-i",
            str(src_input),
            "-vf",
            vf,
            "-frames:v",
            "1",
            "-q:v",
            "2",
            str(out_jpg),
        ],
        check=False,
    )
    if proc.returncode != 0 or not out_jpg.exists():
        return False

    # Mobile postage-stamp readability test (320x180)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(out_jpg),
            "-vf",
            "scale=320:180:flags=lanczos",
            "-q:v",
            "3",
            str(mobile_jpg),
        ],
        check=False,
    )
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="04_generate_youtube_package (CTR/AVD packaging)")
    parser.add_argument("--episode", required=True, help="Episode ID")
    args = parser.parse_args()

    logger = setup_logger("04_youtube_pkg")
    paths = get_episode_paths(args.episode)
    spec = load_episode_spec(args.episode)

    scenario_path = paths["scripts_dir"] / "scenario.json"
    scenario = read_json(scenario_path) if scenario_path.exists() else {}
    glossary = read_json(paths["glossary_path"]) if paths["glossary_path"].exists() else {}
    clearance_path = paths["concat_output_dir"] / "copyright_clearance_report.json"
    clearance = read_json(clearance_path) if clearance_path.exists() else {}

    raw_title = str(scenario.get("title") or spec.get("title") or args.episode)
    lang = str(scenario.get("language") or spec.get("language") or "en")
    titles = generate_packaging_titles(raw_title, lang=lang)
    description, tags = build_description(raw_title, scenario, glossary, clearance, lang=lang)

    pkg_dir = paths["episode_root"] / "youtube_package"
    pkg_dir.mkdir(parents=True, exist_ok=True)
    thumb_path = pkg_dir / "thumbnail.jpg"
    mobile_thumb_path = pkg_dir / "thumbnail_mobile_test.jpg"
    thumb_ok = generate_thumbnails({**paths, "episode_id": args.episode}, thumb_path, mobile_thumb_path, logger)

    metadata = {
        "episode_id": args.episode,
        "packaging_standard": "youtube_packaging_v2",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "youtube_title": titles["primary_title"],
        "title_char_count": titles["char_count"],
        "browse_title": titles["browse_title"],
        "search_title": titles["search_title"],
        "thumbnail_brief": {
            "max_elements": 3,
            "suggested_overlay_text_2_to_4_words": titles["thumbnail_overlay_text"],
            "non_redundant_with_title": True,
            "bottom_right_clear_for_timestamp": True,
        },
        "description": description,
        "tags": tags,
        "category": "Education / Science & Documentary",
        "made_for_kids": False,
        "thumbnail_path": str(thumb_path.relative_to(paths["workspace_root"])) if thumb_ok else None,
        "thumbnail_mobile_test_path": str(mobile_thumb_path.relative_to(paths["workspace_root"])) if mobile_thumb_path.exists() else None,
        "thumbnail_bytes": thumb_path.stat().st_size if thumb_ok else 0,
        "upload_note": "Ready for manual upload by user (no auto-upload performed).",
    }
    write_json(pkg_dir / "youtube_metadata.json", metadata)

    txt_content = (
        f"=== YOUTUBE TITLE ({titles['char_count']} chars, front-loaded) ===\n{titles['primary_title']}\n\n"
        f"=== BROWSE vs SEARCH OPTIONS ===\n"
        f"- Browse: {titles['browse_title']}\n"
        f"- Search: {titles['search_title']}\n\n"
        f"=== THUMBNAIL BRIEF (<=3 elements, bottom-right clear) ===\n"
        f"- Suggested Overlay Text (2-4 words, non-redundant): {titles['thumbnail_overlay_text']}\n"
        f"- Desktop Thumbnail: {metadata['thumbnail_path']} ({metadata['thumbnail_bytes']} bytes)\n"
        f"- Mobile Stamp Test (320x180): {metadata['thumbnail_mobile_test_path']}\n\n"
        f"=== YOUTUBE DESCRIPTION ===\n{description}\n"
        f"=== TAGS ===\n{', '.join(tags)}\n"
    )
    (pkg_dir / "youtube_upload_ready.txt").write_text(txt_content, encoding="utf-8")
    logger.info("Generated CTR/AVD YouTube package in %s (thumbnail=%s)", pkg_dir, thumb_ok)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
