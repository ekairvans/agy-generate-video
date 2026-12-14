# EP10COLDSEEPS — Mac FFmpeg `concat` Workflow Foundation

## 1. Scope & Constraints
- **Episode:** `EP10COLDSEEPS`
- **Target Duration:** 20–45 min (concat-compatible up to ~47 min / 2820s)
- **Master VO:** `vomastered18lufs.wav` (-18 LUFS)
- **Overlay & Look:** `softvignettedark.png` + `Cold Night Git` + `Vignette`
- **Method:** FFmpeg `concat` demuxer + `filter_complex` (no CapCut project)
- **Licensing:** Only verified clear-licensed assets (`pexels`, `local_overlay`, `local_capture`, `public_domain`, `cc0`, `cc_by`). No bulk random YouTube auto-downloads.

## 2. Why Two-Stage `concat` on macOS (~47 min)
Passing 100+ raw clips of mixed codecs/resolutions into a single `filter_complex` graph causes high RAM usage and timestamp drift over 47 minutes. Instead:
1. **Normalize / Trim Stage (`00ehumanguardtrimmer` -> Proxy/Intermediate):**
   Each approved segment is trimmed (`-ss`, `-to`) and normalized to identical stream parameters:
   - `1920x1080`, `30 fps` (`fps=30`), `yuv420p`, no audio (`-an`), `h264_videotoolbox` (or `libx264`).
   - Optionally bake `Cold Night Git` color look per clip during normalization to keep the final concat pass lightweight.
2. **Concat + Overlay + Master VO Stage:**
   - `concat_list.txt` lists normalized intermediate clips:
     ```text
     file 'intermediates/seg_0001.mp4'
     file 'intermediates/seg_0002.mp4'
     ```
   - Final assembly command pattern:
     ```bash
     ffmpeg -y \
       -f concat -safe 0 -i concat_list.txt \
       -loop 1 -i softvignettedark.png \
       -i vomastered18lufs.wav \
       -filter_complex "[0:v][1:v]overlay=0:0:shortest=1,vignette=angle=PI/5[vout]" \
       -map "[vout]" -map 2:a \
       -c:v h264_videotoolbox -b:v 8M -pix_fmt yuv420p \
       -c:a aac_at -b:a 192k -shortest \
       EP10COLDSEEPS_final.mp4
     ```
   - Note: `Cold Night Git` color tuning (`eq` / `colorbalance` / `curves` / `.cube` LUT) is applied either in Stage 1 or chained before `overlay` in `[0:v]`.
