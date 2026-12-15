# Storyboard-to-Video Pipeline (`storyboard/`)

Pondasi terstruktur untuk mengubah gambar storyboard (grid maupun panel terpisah) menjadi video **Animatic 2D / Motion Comic** menggunakan Python + FFmpeg.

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

## AI image-to-video (GPU Google Colab)

Model: Wan 2.2 TI2V-5B Turbo (GGUF Q8, 4 langkah). Bobot Wan dan konversi GGUF berlabel Apache-2.0; repo asal Turbo (`quanhaol/Wan2.2-TI2V-5B-Turbo`) tidak mencantumkan lisensi.
Isi `video_prompt` (bahasa Inggris) per shot; tanpa itu dipakai `action`.

### Otomatis (Colab CLI)

Pasang sekali (butuh Python 3.13+), lalu login sekali di Terminal (token disimpan di Keychain macOS):
```bash
python3 -m venv tools/colab-cli && tools/colab-cli/bin/pip install google-colab-cli
tools/colab-cli/bin/colab --config tools/colab-cli/sessions.json sessions
```
Jalankan (panel dan storyboard dikirim ke Google):
```bash
python3 storyboard/scripts/04_ai_video.py colab --project <id> --shots shot_01  # tes
python3 storyboard/scripts/04_ai_video.py colab --project <id>
python3 storyboard/scripts/03_render_animatic.py --project <id>
```
Klip yang sudah ada dilewati; hapus `projects/<id>/ai_clips/<shot_id>.mp4` untuk membuat ulang.

### Manual (browser)

1. Mac: `python3 storyboard/scripts/04_ai_video.py pack --project <id>`
2. Colab (**Runtime > Change runtime type > T4 GPU**), upload `<id>_colab.zip`, lalu jalankan:
```python
!unzip -o <id>_colab.zip -d storyboard
!pip install -q -U diffusers "transformers<5" accelerate gguf ftfy protobuf sentencepiece imageio imageio-ffmpeg
!python storyboard/scripts/04_ai_video.py gen --project <id> --shots shot_01  # tes satu shot dulu
!python storyboard/scripts/04_ai_video.py gen --project <id>
```
3. Unduh `storyboard/<id>_ai_clips.zip`, simpan di root workspace, lalu di Mac:
```bash
unzip -o <id>_ai_clips.zip -d storyboard
python3 storyboard/scripts/04_ai_video.py apply --project <id>
python3 storyboard/scripts/03_render_animatic.py --project <id>
```
Untuk membuat ulang satu klip, hapus file `ai_clips/<shot_id>.mp4` (di Mac sebelum `pack`, atau di Colab) lalu jalankan `gen` lagi.
