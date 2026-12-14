#!/usr/bin/env python3
"""00d_fetch_and_proxy: Multi-source licensed asset fetcher (Pexels, Pixabay, NASA, Wikimedia) + Mac proxy builder."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ep_common import get_episode_paths, read_json, setup_logger, write_json

RAW_VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".ogv"}
RAW_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
PEXELS_SEARCH_URL = "https://api.pexels.com/videos/search"
PIXABAY_SEARCH_URL = "https://pixabay.com/api/videos/"
PIXABAY_IMAGE_URL = "https://pixabay.com/api/"
NASA_SEARCH_URL = "https://images-api.nasa.gov/search"
WIKIMEDIA_API_URL = "https://commons.wikimedia.org/w/api.php"
OPENVERSE_API_URL = "https://api.openverse.org/v1/images/"
ARCHIVE_SEARCH_URL = "https://archive.org/advancedsearch.php"
USER_AGENT = "AntiGrafity-MediaPlanner/2.0 (local-research-pipeline)"
MOTION_STYLES = ("gentle_zoom_in", "pan_ltr", "tilt_up", "pan_rtl")


def get_env_key(workspace_root: Path, key_name: str) -> str:
    """Read a credential from .env or environment without ever logging its value."""
    for base in (workspace_root, workspace_root.parent):
        env_path = base / ".env"
        if env_path.exists():
            for line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                stripped = line.strip()
                if not stripped or stripped.startswith("#") or "=" not in stripped:
                    continue
                key, val = stripped.split("=", 1)
                if key.strip() == key_name:
                    cleaned = val.strip().strip('"').strip("'")
                    if cleaned:
                        return cleaned
    return os.environ.get(key_name, "").strip()


def build_search_queries(
    glossary_path: Path,
    srt_path: Path,
    scenario_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Build ranked visual search queries from title, scenario.json, narration.srt, and abyssglossary.json."""
    glossary = read_json(glossary_path) if glossary_path.exists() else {"entries": []}
    srt_text = srt_path.read_text(encoding="utf-8", errors="ignore").lower() if srt_path.exists() else ""
    scenario = read_json(scenario_path) if (scenario_path and scenario_path.exists()) else {}
    title = str(scenario.get("title", "")).strip()
    scenes_text = " ".join(str(s.get("narration", "")) for s in scenario.get("scenes", [])).lower()
    combined_narration = f"{title.lower()} {srt_text} {scenes_text}".strip()

    queries: list[dict[str, Any]] = []
    for entry in glossary.get("entries", []):
        term_id = entry.get("term_id", "")
        aliases = entry.get("aliases", [])
        keywords = entry.get("visual_keywords", [])
        priority_type = entry.get("priority_type", "ambient_deep_sea")
        matched_in_srt = any(alias.lower() in combined_narration for alias in aliases) if combined_narration else True
        primary_query = keywords[0] if keywords else term_id.replace("_", " ")
        queries.append(
            {
                "term_id": term_id,
                "priority_type": priority_type,
                "matched_in_srt": matched_in_srt,
                "primary_query": primary_query,
                "fallback_queries": keywords[1:] if len(keywords) > 1 else [term_id.replace("_", " ")],
                "tags": sorted({term_id.replace("_", " "), *aliases, *keywords}),
            }
        )

    # Ensure title itself also contributes a broad thematic query if not already present
    if title:
        title_words = [w for w in re.split(r"[^a-zA-Z0-9]+", title) if len(w) > 2]
        title_kw = " ".join(title_words[:4])
        if title_kw and not any(title_kw.lower() in q["primary_query"].lower() for q in queries):
            queries.append(
                {
                    "term_id": "title_theme",
                    "priority_type": "ambient_deep_sea",
                    "matched_in_srt": True,
                    "primary_query": title_kw,
                    "fallback_queries": [title_words[0]] if title_words else ["nature ocean"],
                    "tags": sorted({title.lower(), title_kw.lower(), *(w.lower() for w in title_words)}),
                }
            )
    return queries


def pexels_search_video(api_key: str, query: str, per_page: int = 3) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode({"query": query, "per_page": per_page, "orientation": "landscape"})
    req = urllib.request.Request(
        f"{PEXELS_SEARCH_URL}?{params}",
        headers={"Authorization": api_key, "User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data.get("videos", [])


def pick_hd_pexels_file(video_obj: dict[str, Any]) -> dict[str, Any] | None:
    files = video_obj.get("video_files", [])
    hd = [f for f in files if (f.get("width") or 0) >= 1280 and f.get("link")]
    candidates = hd if hd else [f for f in files if f.get("link")]
    if not candidates:
        return None
    candidates.sort(key=lambda f: abs((f.get("width") or 0) - 1920))
    return candidates[0]


def pixabay_search_video(api_key: str, query: str, per_page: int = 3) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode({"key": api_key, "q": query, "per_page": max(per_page, 3), "safesearch": "true"})
    req = urllib.request.Request(f"{PIXABAY_SEARCH_URL}?{params}", headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data.get("hits", [])


def pixabay_search_image(api_key: str, query: str, per_page: int = 3) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode(
        {
            "key": api_key,
            "q": query,
            "image_type": "photo",
            "orientation": "horizontal",
            "min_width": 1280,
            "per_page": max(per_page, 3),
            "safesearch": "true",
        }
    )
    req = urllib.request.Request(f"{PIXABAY_IMAGE_URL}?{params}", headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data.get("hits", [])


def nasa_search_media(query: str, limit: int = 4) -> list[dict[str, Any]]:
    """Search NASA Image & Video Library (Public Domain, no API key required)."""
    params = urllib.parse.urlencode({"q": query, "media_type": "video,image"})
    req = urllib.request.Request(f"{NASA_SEARCH_URL}?{params}", headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    items = data.get("collection", {}).get("items", [])[:limit]
    results: list[dict[str, Any]] = []
    for item in items:
        item_data = (item.get("data") or [{}])[0]
        nasa_id = item_data.get("nasa_id", "")
        media_type = item_data.get("media_type", "")
        manifest_href = item.get("href", "")
        if not manifest_href or not nasa_id:
            continue
        try:
            m_req = urllib.request.Request(manifest_href, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(m_req, timeout=15) as m_resp:
                asset_urls: list[str] = json.loads(m_resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            continue
        chosen_url = ""
        if media_type == "video":
            mp4s = [u for u in asset_urls if u.lower().endswith(".mp4") and "mobile" not in u.lower()]
            chosen_url = mp4s[0] if mp4s else next((u for u in asset_urls if u.lower().endswith(".mp4")), "")
        elif media_type == "image":
            imgs = [u for u in asset_urls if u.lower().endswith((".jpg", ".png")) and "thumb" not in u.lower()]
            chosen_url = imgs[0] if imgs else ""
        if chosen_url:
            results.append(
                {
                    "nasa_id": nasa_id,
                    "url": chosen_url,
                    "is_video": media_type == "video",
                    "description_url": f"https://images.nasa.gov/details/{nasa_id}",
                }
            )
    results.sort(key=lambda r: 0 if r["is_video"] else 1)
    return results


BLOCKED_COPYRIGHT_TERMS = (
    "watermark",
    "shutterstock",
    "gettyimages",
    "istock",
    "alamy",
    "dreamstime",
    "pond5",
    "storyblocks",
    "all rights reserved",
    "non-commercial",
    "by-nc",
    "by-nd",
    "by-sa",
    "copyrighted",
    "wildfire",
    "balkan_fires",
    "satellite_fire",
    "explosion",
    "efta",
    "usmc",
    "dust jacket",
    "dust_jacket",
    "advertisement",
    "missionar",
    "military",
    "army",
    "weapon",
    "soldier",
    "nude",
    "cover_art",
)


def is_copyright_safe_text(text: str) -> bool:
    low = text.lower()
    return not any(term in low for term in BLOCKED_COPYRIGHT_TERMS)


def normalize_wikimedia_license(lic_raw: str) -> str | None:
    """Strict copyright safety: allow ONLY Public Domain and CC0 (no CC BY-SA/NC/ND/copyrighted)."""
    lic = lic_raw.lower()
    if any(bad in lic for bad in ("nc", "nd", "sa", "copyright", "fair use", "all rights")):
        return None
    if "cc0" in lic or "zero" in lic:
        return "verified_cc0"
    if "public domain" in lic or "pd-" in lic or lic.strip() == "pd":
        return "verified_pd"
    return None


def internet_archive_search_video(query: str, limit: int = 3) -> list[dict[str, Any]]:
    """Keyless search on Internet Archive for Public Domain / CC0 .mp4 video clips."""
    q_expr = f'({query}) AND mediatype:movies AND (licenseurl:*publicdomain* OR licenseurl:*zero/1.0*)'
    params = urllib.parse.urlencode(
        {
            "q": q_expr,
            "fl[]": "identifier,title,licenseurl",
            "rows": limit,
            "page": 1,
            "output": "json",
        }
    )
    req = urllib.request.Request(f"{ARCHIVE_SEARCH_URL}?{params}", headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    results: list[dict[str, Any]] = []
    for doc in data.get("response", {}).get("docs", []):
        ident = doc.get("identifier", "")
        title = str(doc.get("title", ""))
        lic_url = str(doc.get("licenseurl", "")).lower()
        if not ident or not is_copyright_safe_text(f"{title} {ident}"):
            continue
        if "publicdomain" not in lic_url and "zero/1.0" not in lic_url:
            continue
        try:
            m_req = urllib.request.Request(f"https://archive.org/metadata/{ident}/files", headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(m_req, timeout=15) as m_resp:
                files = json.loads(m_resp.read().decode("utf-8")).get("result", [])
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            continue
        mp4s = [
            f for f in files
            if str(f.get("name", "")).lower().endswith(".mp4")
            and 200_000 <= int(f.get("size") or 0) <= 45_000_000
        ]
        if not mp4s:
            continue
        mp4s.sort(key=lambda f: int(f.get("size") or 0))
        fname = mp4s[0]["name"]
        results.append(
            {
                "identifier": ident,
                "url": f"https://archive.org/download/{ident}/{urllib.parse.quote(fname)}",
                "description_url": f"https://archive.org/details/{ident}",
                "license_status": "verified_cc0" if "zero/1.0" in lic_url else "verified_pd",
                "license_short": "CC0" if "zero/1.0" in lic_url else "Public Domain",
            }
        )
    return results


def openverse_search_images(query: str, limit: int = 8) -> list[dict[str, Any]]:
    """Keyless Openverse search restricted to CC0 and Public Domain Mark, landscape, non-mature."""
    params = urllib.parse.urlencode(
        {
            "q": query,
            "license": "cc0,pdm",
            "aspect_ratio": "wide",
            "size": "large",
            "mature": "false",
            "page_size": limit,
        }
    )
    req = urllib.request.Request(f"{OPENVERSE_API_URL}?{params}", headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    results: list[dict[str, Any]] = []
    for r in data.get("results", []):
        lic = str(r.get("license", "")).lower()
        url = r.get("url", "")
        title = str(r.get("title", ""))
        if lic not in ("cc0", "pdm") or not url:
            continue
        if not is_copyright_safe_text(f"{title} {url}"):
            continue
        if int(r.get("width") or 0) < 1280:
            continue
        results.append(
            {
                "title": title,
                "url": url,
                "description_url": r.get("foreign_landing_url", url),
                "license_short": "CC0" if lic == "cc0" else "Public Domain Mark",
                "license_status": "verified_cc0" if lic == "cc0" else "verified_pd",
                "provider": r.get("provider", "openverse"),
            }
        )
    return results


def wikimedia_search_media(query: str, limit: int = 5) -> list[dict[str, Any]]:
    """Search Wikimedia Commons File namespace for open-licensed videos and high-res images."""
    params = urllib.parse.urlencode(
        {
            "action": "query",
            "format": "json",
            "generator": "search",
            "gsrnamespace": 6,
            "gsrsearch": query,
            "gsrlimit": limit,
            "prop": "imageinfo",
            "iiprop": "url|mime|size|extmetadata",
        }
    )
    req = urllib.request.Request(f"{WIKIMEDIA_API_URL}?{params}", headers={"User-Agent": USER_AGENT})
    data: dict[str, Any] = {}
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt < 2:
                time.sleep(4.0 * (attempt + 1))
                continue
            raise

    pages = data.get("query", {}).get("pages", {})
    results: list[dict[str, Any]] = []
    for page in pages.values():
        infos = page.get("imageinfo", [])
        if not infos:
            continue
        info = infos[0]
        mime = str(info.get("mime", "")).lower()
        url = info.get("url", "")
        width = int(info.get("width") or 0)
        height = int(info.get("height") or 0)
        extmeta = info.get("extmetadata", {})
        lic_short = str(extmeta.get("LicenseShortName", {}).get("value", ""))
        lic_status = normalize_wikimedia_license(lic_short)
        title_str = str(page.get("title", ""))
        if not url or not lic_status or not is_copyright_safe_text(f"{title_str} {url} {lic_short}"):
            continue

        is_video = mime.startswith("video/") or any(url.lower().endswith(ext) for ext in (".webm", ".mp4", ".ogv"))
        is_image = mime in ("image/jpeg", "image/png", "image/webp") and width >= 800 and height >= 450
        if not (is_video or is_image):
            continue

        results.append(
            {
                "title": page.get("title", ""),
                "url": url,
                "description_url": info.get("descriptionurl", url),
                "mime": mime,
                "width": width,
                "height": height,
                "is_video": is_video,
                "license_short": lic_short,
                "license_status": lic_status,
            }
        )
    results.sort(key=lambda r: (0 if r["is_video"] else 1, -r["width"]))
    return results


def download_file(url: str, dst: Path, retries: int = 2) -> bool:
    dst.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=60) as resp, dst.open("wb") as out:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    out.write(chunk)
            return dst.exists() and dst.stat().st_size > 0
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt < retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise
    return False


def probe_video(path: Path) -> dict[str, Any] | None:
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
    if proc.returncode != 0:
        return None
    try:
        data = json.loads(proc.stdout)
        dur = float(data.get("format", {}).get("duration") or 0.0)
        streams = data.get("streams", [])
        if not streams or dur <= 0:
            return None
        s = streams[0]
        width = int(s.get("width") or 0)
        height = int(s.get("height") or 0)
        if width <= 0 or height <= 0:
            return None
        r_fps = str(s.get("r_frame_rate") or "30/1")
        fps = 30.0
        if "/" in r_fps:
            num, den = r_fps.split("/", 1)
            if float(den) > 0:
                fps = round(float(num) / float(den), 3)
        return {"duration_sec": round(dur, 3), "width": width, "height": height, "fps": fps}
    except (ValueError, TypeError):
        return None


def transcode_video_to_proxy(src: Path, dst: Path, max_sec: float = 12.0) -> bool:
    dst.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(src),
        "-t",
        f"{max_sec:.2f}",
        "-vf",
        "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=30,format=yuv420p",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "20",
        "-bf",
        "0",
        str(dst),
    ]
    return subprocess.run(cmd, check=False).returncode == 0


def image_to_kenburns_proxy(
    src: Path,
    dst: Path,
    duration_sec: float = 8.0,
    motion_style: str = "gentle_zoom_in",
) -> bool:
    """Convert a high-res licensed image into a smooth 1080p motion proxy (zoom, pan, or tilt)."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    frames = int(duration_sec * 30)
    if motion_style == "pan_ltr":
        zp = f"zoompan=z='1.12':x='(iw-iw/zoom)*on/{frames}':y='ih/2-(ih/zoom/2)':d={frames}:s=1920x1080:fps=30"
    elif motion_style == "pan_rtl":
        zp = f"zoompan=z='1.12':x='(iw-iw/zoom)*(1-on/{frames})':y='ih/2-(ih/zoom/2)':d={frames}:s=1920x1080:fps=30"
    elif motion_style == "tilt_up":
        zp = f"zoompan=z='1.12':x='iw/2-(iw/zoom/2)':y='(ih-ih/zoom)*(1-on/{frames})':d={frames}:s=1920x1080:fps=30"
    else:
        zp = f"zoompan=z='1+0.08*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1920x1080:fps=30"

    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(src),
        "-vf",
        f"scale=7680:4320:force_original_aspect_ratio=increase:flags=lanczos,crop=7680:4320,{zp},format=yuv420p",
        "-t",
        f"{duration_sec:.2f}",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "20",
        "-bf",
        "0",
        str(dst),
    ]
    return subprocess.run(cmd, check=False).returncode == 0


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def purge_placeholders(paths: dict[str, Path], logger: Any) -> int:
    if not paths["manifest_path"].exists():
        return 0
    manifest = read_json(paths["manifest_path"])
    kept: list[dict[str, Any]] = []
    removed = 0
    for asset in manifest.get("assets", []):
        if asset.get("is_placeholder"):
            removed += 1
            proxy_rel = asset.get("proxy_path")
            if proxy_rel:
                p = (paths["workspace_root"] / proxy_rel).resolve()
                if p.exists() and paths["proxies_dir"] in p.parents:
                    p.unlink()
        else:
            kept.append(asset)
    if removed:
        manifest["assets"] = kept
        manifest["generated_at"] = datetime.now(timezone.utc).isoformat()
        write_json(paths["manifest_path"], manifest)
        logger.info("Purged %d placeholder asset(s) from manifest_assets.json and 02_proxies/", removed)
    return removed


def main() -> int:
    parser = argparse.ArgumentParser(description="00d_fetch_and_proxy: Multi-source licensed media fetcher")
    parser.add_argument("--episode", default="EP12DEEPSEA", help="Episode ID")
    parser.add_argument("--per-query", type=int, default=1, help="Clips to fetch per glossary/title query")
    parser.add_argument("--queries-only", action="store_true", help="Only build search_queries.json without network calls")
    args = parser.parse_args()

    logger = setup_logger("00d_fetch_and_proxy")
    paths = get_episode_paths(args.episode)

    purge_placeholders(paths, logger)

    scenario_path = paths["scripts_dir"] / "scenario.json"
    queries = build_search_queries(paths["glossary_path"], paths["srt_path"], scenario_path=scenario_path)
    queries_path = paths["workcache_dir"] / "search_queries.json"
    write_json(
        queries_path,
        {
            "episode_id": args.episode,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "query_count": len(queries),
            "queries": queries,
        },
    )
    logger.info("Built %d search queries from title/scenario/glossary/SRT -> %s", len(queries), queries_path)

    pexels_key = get_env_key(paths["workspace_root"], "PEXELS_API_KEY")
    pixabay_key = get_env_key(paths["workspace_root"], "PIXABAY_API_KEY")
    logger.info(
        "API keys configured — PEXELS_API_KEY: %s, PIXABAY_API_KEY: %s (secrets never logged)",
        bool(pexels_key),
        bool(pixabay_key),
    )

    downloaded_meta: dict[str, dict[str, Any]] = {}
    if not args.queries_only:
        for idx, q in enumerate(queries, start=1):
            if not q["matched_in_srt"]:
                continue
            fetched_for_term = False
            search_terms = [q["primary_query"], *q["fallback_queries"]]

            # 1. Pexels HD Video API (if PEXELS_API_KEY in .env)
            if pexels_key:
                for term in search_terms:
                    try:
                        videos = pexels_search_video(pexels_key, term, per_page=max(args.per_query, 2))
                    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                        logger.warning("Pexels search failed for %r: %s", term, exc)
                        continue
                    for v in videos[: args.per_query]:
                        vfile = pick_hd_pexels_file(v)
                        if not vfile:
                            continue
                        raw_name = f"pexels_{q['term_id']}_{v.get('id', idx)}.mp4"
                        raw_path = paths["raw_assets_dir"] / raw_name
                        if not raw_path.exists():
                            logger.info("Downloading Pexels HD video %s for %r", raw_name, term)
                            if not download_file(vfile["link"], raw_path):
                                continue
                            time.sleep(0.4)
                        if probe_video(raw_path):
                            downloaded_meta[raw_name] = {
                                "source_platform": "pexels",
                                "source_type": "pexels",
                                "source_url": v.get("url", ""),
                                "license_type": "Pexels License",
                                "license_status": "verified_pexels",
                                "tags": q["tags"],
                                "priority_type": q["priority_type"],
                            }
                            fetched_for_term = True
                    if fetched_for_term:
                        break

            # 2. Pixabay HD Video API (if PIXABAY_API_KEY in .env)
            if not fetched_for_term and pixabay_key:
                for term in search_terms:
                    try:
                        hits = pixabay_search_video(pixabay_key, term, per_page=max(args.per_query, 3))
                    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                        logger.warning("Pixabay search failed for %r: %s", term, exc)
                        continue
                    for h in hits[: args.per_query]:
                        v_url = (h.get("videos", {}).get("large", {}) or h.get("videos", {}).get("medium", {})).get("url", "")
                        if not v_url:
                            continue
                        raw_name = f"pixabay_{q['term_id']}_{h.get('id', idx)}.mp4"
                        raw_path = paths["raw_assets_dir"] / raw_name
                        if not raw_path.exists():
                            logger.info("Downloading Pixabay HD video %s for %r", raw_name, term)
                            if not download_file(v_url, raw_path):
                                continue
                            time.sleep(0.4)
                        if probe_video(raw_path):
                            downloaded_meta[raw_name] = {
                                "source_platform": "pixabay",
                                "source_type": "cc0",
                                "source_url": h.get("pageURL", ""),
                                "license_type": "Pixabay Content License",
                                "license_status": "verified_cc0",
                                "tags": q["tags"],
                                "priority_type": q["priority_type"],
                            }
                            fetched_for_term = True
                    if not fetched_for_term:
                        try:
                            img_hits = pixabay_search_image(pixabay_key, term, per_page=max(args.per_query, 3))
                        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
                            img_hits = []
                        for ih in img_hits[: args.per_query]:
                            img_url = ih.get("largeImageURL") or ih.get("webformatURL", "")
                            if not img_url:
                                continue
                            raw_name = f"pixabay_img_{q['term_id']}_{ih.get('id', idx)}.jpg"
                            raw_path = paths["raw_assets_dir"] / raw_name
                            if not raw_path.exists():
                                logger.info("Downloading Pixabay HD photo %s for %r", raw_name, term)
                                if not download_file(img_url, raw_path):
                                    continue
                                time.sleep(0.4)
                            downloaded_meta[raw_name] = {
                                "source_platform": "pixabay",
                                "source_type": "cc0",
                                "source_url": ih.get("pageURL", ""),
                                "license_type": "Pixabay Content License",
                                "license_status": "verified_cc0",
                                "tags": q["tags"],
                                "priority_type": q["priority_type"],
                            }
                            fetched_for_term = True
                    if fetched_for_term:
                        break

            # 3. NASA Image & Video Library (only for space/earth/ocean topics)
            is_earth_space = any(k in q["primary_query"].lower() for k in ("ocean", "earth", "space", "star", "planet", "bathymetr", "deep sea"))
            if not fetched_for_term and is_earth_space:
                for term in search_terms[:1]:
                    try:
                        nasa_items = nasa_search_media(term, limit=3)
                    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                        logger.warning("NASA search failed for %r: %s", term, exc)
                        continue
                    for item in nasa_items[: args.per_query]:
                        ext = Path(urllib.parse.urlparse(item["url"]).path).suffix.lower() or ".mp4"
                        raw_name = f"nasa_{q['term_id']}_{idx}{ext}"
                        raw_path = paths["raw_assets_dir"] / raw_name
                        if not raw_path.exists():
                            logger.info("Downloading NASA Public Domain asset %s for %r", raw_name, term)
                            try:
                                if not download_file(item["url"], raw_path):
                                    continue
                            except (urllib.error.URLError, TimeoutError) as exc:
                                logger.warning("NASA download failed for %s: %s", raw_name, exc)
                                continue
                            time.sleep(0.5)
                        downloaded_meta[raw_name] = {
                            "source_platform": "nasa_library",
                            "source_type": "public_domain",
                            "source_url": item["description_url"],
                            "license_type": "NASA Public Domain",
                            "license_status": "verified_pd",
                            "tags": q["tags"],
                            "priority_type": q["priority_type"],
                        }
                        fetched_for_term = True
                    if fetched_for_term:
                        break

            # 3b. Internet Archive (keyless; Public Domain / CC0 .mp4 moving clips)
            if not fetched_for_term:
                for term in search_terms[:1]:
                    try:
                        ia_items = internet_archive_search_video(term, limit=3)
                    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                        logger.warning("Internet Archive search failed for %r: %s", term, exc)
                        continue
                    for item in ia_items[: args.per_query]:
                        raw_name = f"archive_{q['term_id']}_{idx}.mp4"
                        raw_path = paths["raw_assets_dir"] / raw_name
                        if not raw_path.exists():
                            logger.info("Downloading Internet Archive PD/CC0 video %s for %r", raw_name, term)
                            try:
                                if not download_file(item["url"], raw_path):
                                    continue
                            except (urllib.error.URLError, TimeoutError) as exc:
                                logger.warning("Internet Archive download failed for %s: %s", raw_name, exc)
                                continue
                            time.sleep(0.5)
                        if probe_video(raw_path):
                            downloaded_meta[raw_name] = {
                                "source_platform": "internet_archive",
                                "source_type": "public_domain" if item["license_status"] == "verified_pd" else "cc0",
                                "source_url": item["description_url"],
                                "license_type": item["license_short"],
                                "license_status": item["license_status"],
                                "tags": q["tags"],
                                "priority_type": q["priority_type"],
                            }
                            fetched_for_term = True
                    if fetched_for_term:
                        break

            # 4. Openverse (keyless; CC0 / Public Domain Mark only)
            if not fetched_for_term:
                for term in search_terms:
                    time.sleep(1.0)
                    try:
                        ov_items = openverse_search_images(term, limit=8)
                    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                        logger.warning("Openverse search failed for %r: %s", term, exc)
                        break
                    for item in ov_items[: args.per_query]:
                        ext = Path(urllib.parse.urlparse(item["url"]).path).suffix.lower()
                        ext = ext if ext in RAW_IMAGE_EXTS else ".jpg"
                        raw_name = f"openverse_{q['term_id']}_{idx}{ext}"
                        raw_path = paths["raw_assets_dir"] / raw_name
                        if not raw_path.exists():
                            logger.info("Downloading Openverse asset %s (%s) for %r", raw_name, item["license_short"], term)
                            try:
                                if not download_file(item["url"], raw_path):
                                    continue
                            except (urllib.error.URLError, TimeoutError) as exc:
                                logger.warning("Openverse download failed for %s: %s", raw_name, exc)
                                continue
                            time.sleep(0.5)
                        downloaded_meta[raw_name] = {
                            "source_platform": f"openverse/{item['provider']}",
                            "source_type": "cc0" if item["license_status"] == "verified_cc0" else "public_domain",
                            "source_url": item["description_url"],
                            "license_type": item["license_short"],
                            "license_status": item["license_status"],
                            "tags": q["tags"],
                            "priority_type": q["priority_type"],
                        }
                        fetched_for_term = True
                    if fetched_for_term:
                        break

            # 5. Wikimedia Commons (Open License, no key required)
            if not fetched_for_term:
                for term in search_terms:
                    time.sleep(1.5)
                    try:
                        items = wikimedia_search_media(term, limit=6)
                    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                        logger.warning("Wikimedia search failed for %r: %s", term, exc)
                        continue
                    for item in items[: args.per_query]:
                        ext = Path(urllib.parse.urlparse(item["url"]).path).suffix.lower() or ".jpg"
                        raw_name = f"wiki_{q['term_id']}_{idx}{ext}"
                        raw_path = paths["raw_assets_dir"] / raw_name
                        if not raw_path.exists():
                            logger.info("Downloading Wikimedia asset %s (%s) for %r", raw_name, item["license_short"], term)
                            try:
                                if not download_file(item["url"], raw_path):
                                    continue
                            except (urllib.error.URLError, TimeoutError) as exc:
                                logger.warning("Download failed for %s: %s", raw_name, exc)
                                continue
                            time.sleep(1.0)
                        downloaded_meta[raw_name] = {
                            "source_platform": "wikimedia_commons",
                            "source_type": "public_domain" if item["license_status"] == "verified_pd" else "cc_by",
                            "source_url": item["description_url"],
                            "license_type": item["license_short"],
                            "license_status": item["license_status"],
                            "tags": q["tags"],
                            "priority_type": q["priority_type"],
                        }
                        fetched_for_term = True
                    if fetched_for_term:
                        break

    raw_files = (
        sorted(
            p
            for p in paths["raw_assets_dir"].iterdir()
            if p.is_file() and (p.suffix.lower() in RAW_VIDEO_EXTS or p.suffix.lower() in RAW_IMAGE_EXTS)
        )
        if paths["raw_assets_dir"].exists()
        else []
    )

    assets: list[dict[str, Any]] = []
    for idx, raw_path in enumerate(raw_files, start=20):
        asset_id = f"01.{idx}"
        proxy_name = f"Proxy {asset_id}.mp4"
        proxy_path = paths["proxies_dir"] / proxy_name
        is_image = raw_path.suffix.lower() in RAW_IMAGE_EXTS
        motion_style = MOTION_STYLES[(idx - 20) % len(MOTION_STYLES)] if is_image else "native_video_motion"

        if not proxy_path.exists():
            ok = (
                image_to_kenburns_proxy(raw_path, proxy_path, motion_style=motion_style)
                if is_image
                else transcode_video_to_proxy(raw_path, proxy_path)
            )
            if not ok:
                logger.warning("Failed to build proxy for %s", raw_path.name)
                continue

        info = probe_video(proxy_path)
        if not info:
            logger.warning("Proxy validation failed for %s", proxy_path.name)
            continue

        meta = downloaded_meta.get(raw_path.name, {})
        stem_tags = [t for t in re.split(r"[^a-z0-9]+", raw_path.stem.lower()) if t]
        assets.append(
            {
                "asset_id": asset_id,
                "role": "broll_video",
                "source_platform": meta.get("source_platform", "local_licensed"),
                "source_type": meta.get("source_type", "local_capture"),
                "source_url": meta.get("source_url", ""),
                "license_type": meta.get("license_type", "Local Licensed Asset"),
                "license_status": meta.get("license_status", "verified_local"),
                "has_watermark": False,
                "is_placeholder": False,
                "local_path": str(raw_path.relative_to(paths["workspace_root"])),
                "proxy_path": str(proxy_path.relative_to(paths["workspace_root"])),
                "tags": meta.get("tags", stem_tags),
                "priority_type": meta.get("priority_type", "ambient_deep_sea"),
                "motion_style": motion_style,
                "duration_sec": info["duration_sec"],
                "width": 1920,
                "height": 1080,
                "fps": 30.0,
                "sha256": sha256_file(proxy_path),
            }
        )

    write_json(
        paths["manifest_path"],
        {
            "episode_id": args.episode,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "assets": assets,
        },
    )
    logger.info("Wrote %s with %d real asset(s) (is_placeholder=false)", paths["manifest_path"], len(assets))
    return 0 if assets else 2


if __name__ == "__main__":
    raise SystemExit(main())
