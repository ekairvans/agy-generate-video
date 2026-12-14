# Storyboard-to-Video Pipeline (`storyboard/`)

Pondasi terstruktur untuk mengubah gambar storyboard (grid maupun panel terpisah) menjadi video **Animatic 2D / Motion Comic** menggunakan Python + FFmpeg, terpisah dari pipeline `dokumenter/`.

## Arsitektur & Best Practices
1. **JSON Schema Contract (`schemas/storyboard.schema.json`)**:
   - Mengunci spesifikasi proyek (`fps`, `resolution`, `aspect_ratio`, `transition`, `audio`, `subtitles`), `characters` (consistency anchor), dan daftar `shots` (*one clear action per shot*, `camera_motion`, `duration`, `dialogue`, `crop_box`).
2. **Panel Extraction (`scripts/01_crop_panels.py`)**:
   - Memotong otomatis panel dari lembar storyboard grid (`source_sheet` + `crop_box`) atau menyalin gambar panel terpisah (`image_path`) ke `projects/<id>/panels/`.
3. **Audio-Driven Timing & Subtitle Pipeline (`scripts/02_generate_audio.py`)**:
   - **Prinsip Utama (Timing Mengikuti Voice):** Durasi shot otomatis menyesuaikan panjang suara dialog (`pre-roll 0.15s + ucapan + napas 0.25s`) agar tidak ada kata yang terpotong, lalu disimpan ke `projects/<id>/resolved_timeline.json`.
   - Memangkas jeda hening TTS, menormalkan volume per kalimat (`-18 LUFS`), membuat `narration.srt`, dan mencampur BGM dengan *audio ducking* (`sidechaincompress`).
4. **2D Animatic Renderer (`scripts/03_render_animatic.py`)**:
   - Menggunakan FFmpeg `zoompan` dengan **oversampling 2x** dan ekspresi `min`/`max` agar gerakan kamera (`zoom_in`, `zoom_out`, `pan_left`, `pan_right`, `tilt_up`, `tilt_down`, `static`) halus tanpa jitter.
   - Otomatis menyesuaikan rasio aspek dengan *blurred backdrop* bila rasio panel berbeda dengan rasio video target.
   - Menggabungkan klip dengan `xfade` dan membakar subtitle `.srt` ke `output/<project_id>_animatic.mp4`.

## Cara Menjalankan

```bash
# 1. Cek kesiapan environment & validasi storyboard.json
python3 storyboard/scripts/preflight_storyboard.py --project elio_hutan_ajaib

# 2. Crop 10 panel dari gambar storyboard grid
python3 storyboard/scripts/01_crop_panels.py --project elio_hutan_ajaib

# 3. Generate audio dialog + SRT (pakai .venv jika menggunakan edge-tts)
.venv/bin/python storyboard/scripts/02_generate_audio.py --project elio_hutan_ajaib

# 4. Render video animatic 2D final
python3 storyboard/scripts/03_render_animatic.py --project elio_hutan_ajaib
```
