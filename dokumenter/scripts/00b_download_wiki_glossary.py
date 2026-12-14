#!/usr/bin/env python3
"""00b_download_wiki_glossary: Validate and enrich abyssglossary.json with verified scientific metadata."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone

from ep_common import get_episode_paths, read_json, setup_logger, write_json

VALID_PRIORITY_TYPES = {"map_or_chart", "species", "ambient_deep_sea"}

VERIFIED_SCIENCE_NOTES: dict[str, dict[str, str]] = {
    "cold_seeps": {
        "scientific_context": "Seafloor hydrocarbon/hydrogen-sulfide seepage supporting chemosynthetic communities.",
        "source_ref": "local_structured_oceanography",
    },
    "bathymetry": {
        "scientific_context": "Submarine topography and depth measurement of ocean basins and continental slopes.",
        "source_ref": "local_structured_oceanography",
    },
    "lizardfish": {
        "scientific_context": "Bathysaurus (deep-sea lizardfish), benthic ambush predators inhabiting abyssal plains.",
        "source_ref": "local_structured_taxonomy",
    },
    "shrimp": {
        "scientific_context": "Alvinocaridid deep-sea shrimp adapted to chemosynthetic seep and vent habitats.",
        "source_ref": "local_structured_taxonomy",
    },
    "sunfish": {
        "scientific_context": "Mola mola (ocean sunfish), epipelagic-to-mesopelagic dives reaching deep cold layers.",
        "source_ref": "local_structured_taxonomy",
    },
}


def main() -> int:
    parser = argparse.ArgumentParser(description="00b_download_wiki_glossary for EP10COLDSEEPS")
    parser.add_argument("--episode", default="EP10COLDSEEPS", help="Episode ID")
    args = parser.parse_args()

    logger = setup_logger("00b_wiki_glossary")
    paths = get_episode_paths(args.episode)
    glossary_path = paths["glossary_path"]
    if not glossary_path.exists():
        logger.error("Missing glossary file: %s", glossary_path)
        return 1

    data = read_json(glossary_path)
    entries = data.get("entries", [])
    enriched_count = 0
    for entry in entries:
        ptype = entry.get("priority_type")
        if ptype not in VALID_PRIORITY_TYPES:
            logger.warning("Entry %s has invalid priority_type=%r; defaulting to ambient_deep_sea", entry.get("term_id"), ptype)
            entry["priority_type"] = "ambient_deep_sea"
        note = VERIFIED_SCIENCE_NOTES.get(entry.get("term_id", ""))
        if note and "scientific_context" not in entry:
            entry["scientific_context"] = note["scientific_context"]
            entry["source_ref"] = note["source_ref"]
            enriched_count += 1

    data["validated_at"] = datetime.now(timezone.utc).isoformat()
    write_json(glossary_path, data)
    logger.info("Validated %d glossary entries (%d enriched) in %s", len(entries), enriched_count, glossary_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
