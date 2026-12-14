#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

EPISODE="EP10COLDSEEPS"
MODE="${1:-all}"

run_preflight() {
  echo ">>> [TAHAP 1] Preflight Mac <<<"
  python3 scripts/preflight_mac.py --episode "$EPISODE"
}

run_prep() {
  echo ">>> [TAHAP 3] Riset Glossary, SRT/VO, Fetch & Proxy <<<"
  python3 scripts/00b_download_wiki_glossary.py --episode "$EPISODE"
  python3 scripts/00c_generate_srt_and_vo.py --episode "$EPISODE"
  python3 scripts/00d_fetch_and_proxy.py --episode "$EPISODE"
}

run_brain() {
  echo ">>> [TAHAP 4] Otak Visual Planning (01visualplanner -> 00evisionshotfilter -> 01smartvisualplanner) <<<"
  python3 scripts/01_visual_planner.py --episode "$EPISODE"
  python3 scripts/00e_vision_shot_filter.py --episode "$EPISODE"
  python3 scripts/01_smart_visual_planner.py --episode "$EPISODE"
}

run_guard() {
  echo ">>> [TAHAP 5] Safety / Human Guard Trimmer <<<"
  python3 scripts/00e_human_guard_trimmer.py --episode "$EPISODE"
}

run_concat() {
  echo ">>> [TAHAP 6] End Credits & Concat Assembly <<<"
  python3 scripts/02d_render_end_credits.py --episode "$EPISODE"
  python3 scripts/03_assemble_concat.py --episode "$EPISODE"
}

case "$MODE" in
  preflight)
    run_preflight
    ;;
  prep)
    run_prep
    ;;
  brain)
    run_brain
    ;;
  guard)
    run_guard
    ;;
  concat)
    run_concat
    ;;
  all)
    run_preflight
    run_prep
    run_brain
    run_guard
    run_concat
    ;;
  *)
    echo "Usage: $0 {all|preflight|prep|brain|guard|concat}"
    exit 1
    ;;
esac
