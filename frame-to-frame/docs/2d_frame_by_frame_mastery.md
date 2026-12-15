# Panduan Lengkap Animasi 2D Frame-by-Frame (Dasar → Master / Studio Director) & Pipeline Standar Produksi Video

> **Referensi Memory Utama** — Ensiklopedia praktis standar industri animasi 2D Barat (Disney/UPA), Anime Jepang (Genga–Douga–Shiage–Satsuei), Indie Limited Animation, hingga Technical Pipeline & FFmpeg Mastering.
> **Terakhir diperbarui:** 2026-12-14 (Deep Research v2)

---

## 1. Level Dasar (Fundamentals): Mekanika Inti & 12 Prinsip Animasi

### A. Anatomi Urutan Frame (Pose-to-Pose Mechanics)
1. **Keyframes (Keys):** Pose jangkar utama yang menjelaskan cerita, siluet, dan titik ekstrem sebuah aksi. Melihat keyframes saja harus sudah membuat penonton paham adegannya.
2. **Breakdowns (Pass-throughs / Extremes):** Gambar di antara dua keyframe yang menentukan **bagaimana** karakter berpindah dari Key A ke Key B (lintasan busur/arc, perpindahan berat badan, dan overlapping action).
3. **In-betweens (Tweens):** Gambar pengisi di antara key dan breakdown untuk menghaluskan gerakan sesuai timing chart.
4. **Timing:** **Jumlah frame** yang diberikan pada suatu aksi. Lebih sedikit frame = cepat/ringan/snappy; lebih banyak frame = lambat/berat/dramatis.
5. **Spacing:** **Jarak fisik perpindahan gambar** dari satu frame ke frame berikutnya.
   - *Spacing rapat* = gerak lambat (ease-in / ease-out).
   - *Spacing renggang* = gerak cepat (akselerasi maksimum).

### B. 12 Prinsip Animasi (Frank Thomas & Ollie Johnston)
1. **Squash and Stretch:** Deformasi bentuk untuk memberi bobot, massa, dan kelenturan. **Aturan mutlak:** *volume harus tetap konstan* (saat memipih/squash, objek melebar proporsional).
2. **Anticipation:** Gerak ancang-ancang ke arah berlawanan sebelum aksi utama agar mata penonton siap membaca aksi.
3. **Staging:** Penataan kamera, komposisi, latar, dan siluet pose agar ide adegan terbaca jelas tanpa kebingungan dalam sepersekian detik.
4. **Straight Ahead vs. Pose-to-Pose:**
   - *Straight Ahead:* Menggambar berurutan Frame 1 → 2 → 3 → dst. Cocok untuk elemen cair/tak terduga (api, air, asap, rambut).
   - *Pose-to-Pose:* Menggambar Keyframes → Breakdowns → In-betweens. Cocok untuk akting karakter, timing presisi, dan menjaga proporsi/model.
5. **Follow Through & Overlapping Action:**
   - *Follow Through:* Bagian tubuh/pakaian/rambut tetap bergerak meski badan utama sudah berhenti.
   - *Overlapping Action:* Bagian tubuh bergerak dengan jeda waktu berbeda (pinggul → torso → bahu → lengan → jari).
6. **Slow In and Slow Out (Ease In / Ease Out):** Spacing rapat di awal dan akhir gerakan, renggang di tengah, agar gerak organik dan tidak mekanis.
7. **Arcs:** Gerakan makhluk hidup mengikuti lintasan lengkung (busur), bukan garis lurus kaku. Dipetakan di fase *breakdown*.
8. **Secondary Action:** Aksi pendukung kecil yang memperkuat emosi aksi utama tanpa mencuri fokus siluet utama.
9. **Timing:** Matematika jumlah frame untuk menjual bobot, kecepatan, dan ritme komedi/drama.
10. **Exaggeration:** Mendorong pose, ekspresi, atau squash-stretch melampaui realitas literal agar lebih hidup dan berdampak.
11. **Solid Drawing:** Menggambar objek 2D seolah punya volume 3D, berat, keseimbangan, dan perspektif menggunakan konstruksi geometris (bola, silinder, kubus) agar tidak *off-model*.
12. **Appeal:** Daya tarik visual/karisma desain karakter dan pose (asimetris, proporsi menarik, *Line of Action* jelas).

---

## 2. Level Menengah (Intermediate): Exposure, Body Mechanics & Lip-Sync

### A. Standar Frame Rate & Exposure (On 1s, 2s, 3s)
Standar sinema animasi 2D adalah **24 fps** (atau 23.976 fps untuk NTSC/broadcast; 30 fps kadang dipakai untuk motion graphics/web).
- **Animating on 1s (24 gambar/detik):** 1 gambar baru tiap frame. Untuk aksi sangat cepat, kamera pan cepat, ledakan, smear, putaran tajam.
- **Animating on 2s (12 gambar/detik):** 1 gambar ditahan 2 frame. **Standar industri** untuk dialog, berjalan, dan akting normal — hemat tenaga, menghindari *line boil* berlebih, terasa sinematik.
- **Animating on 3s (8 gambar/detik):** 1 gambar ditahan 3 frame. Untuk gerakan lambat/berat atau gaya ritmis anime (*limited animation*).
- **Moving Holds:** Hindari *dead frame* (diam total seperti patung) saat jeda aksi/dialog. Beri pergeseran mikro (napas dada, kedipan mata, goyangan rambut, pergeseran bobot 1–2 px) agar tetap hidup.

### B. Alat Perencanaan Frame: Timing Chart, X-Sheet & Onion Skinning
- **Timing Chart:** Garis panduan di samping keyframe yang menunjukkan jumlah in-between dan posisi spacing (rapat di ujung = ease, merata = linear, angka dilingkari = breakdown).
- **Exposure Sheet (X-Sheet / Dope Sheet):** Tabel vertikal 24 baris/detik yang memetakan frame absolut, dialog/fonem, dan layer gambar (Level A = karakter, Level B = efek, Level C = background).
- **Onion Skinning:** Menampilkan bayangan transparan frame sebelum (merah/biru) dan sesudah (hijau/oranye) untuk mengecek volume, spacing, dan arc.

### C. Body Mechanics: Walk, Run, Jump & Weight Lifting
1. **Walk Cycle Standar (24 frame / 2 langkah — selalu ada 1 kaki di tanah):**
   - **Contact (Heel Strike):** Kedua kaki menyentuh tanah pada rentang langkah terjauh.
   - **Down (Recoil):** Kaki depan menahan beban penuh, lutut menekuk, pinggul & kepala di titik **terendah**.
   - **Passing:** Kaki belakang mengayun melewati kaki tumpuan; pinggul bergeser lateral dan tubuh naik.
   - **Up (High Point):** Kaki tumpuan mendorong tanah (*toe-off*); tubuh di titik **tertinggi** sebelum jatuh ke Contact berikutnya.
2. **Run Cycle (8–16 frame / 2 langkah — memiliki Flight/Airborne Phase):**
   - Berbeda dari jalan, lari punya fase **melayang** (kedua kaki lepas dari tanah).
   - Tubuh condong tajam ke depan (*forward lean*), tendangan tumit belakang lebih tinggi, ayunan lengan agresif menyilang garis tengah tubuh.
3. **Jump Cycle (3 Fase Wajib):**
   - **Anticipation (Squash):** Lutut & tulang belakang terkompresi mengumpulkan energi.
   - **Flight Phase (Stretch):** Lepas landas memanjang (*stretch*) mengikuti busur parabola (*arc*); di puncak (*apex*) timing melambat (*hang-time*), rambut & tangan menyusul di belakang.
   - **Landing (Squash & Recovery):** Lutut menekuk dalam menyerap benturan, volume terdistribusi ulang sebelum kembali berdiri.
4. **Weight Lifting (Mengangkat Benda Berat):**
   - Menjual berat = **kompresi + durasi antisipasi lama + pergeseran titik keseimbangan (*counter-balance*)**.
   - Saat mengangkat benda berat di depan badan, torso harus condong jauh ke belakang untuk menyeimbangkan beban; gunakan spacing sangat rapat saat tarikan awal (*slow-out* berat) + detail getaran otot/lutut.

### D. Lip-Sync & Akting Dialog (Preston Blair Phonemes)
- Kelompok bentuk mulut standar **Preston Blair**: `A/I`, `E`, `O`, `U`, `C/D/G/K/N/R/S/T/Y/Z`, `F/V`, `L`, `M/B/P` (bibir menutup rapat), `W/Q`, `Rest`.
- **Aturan Expert Lip-Sync:**
  - Bentuk mulut **mendahului audio 1–2 frame** (*visual/audio lead*) agar otak penonton merasakan sinkronisasi natural.
  - Gerakkan rahang, pipi, alis, dan aksen kepala/bahu mengikuti penekanan suku kata; hindari *chattering* (mengganti mulut untuk setiap huruf kecil tak terdengar).

---

## 3. Level Expert: Akting Psikologis, Sakuga & 2D VFX

### A. Akting Karakter & Mikro-Aksi (Thought → Reaction → Action)
Urutan wajib setiap perubahan aksi karakter:
1. **The Thought (Pikiran):** **Eye Dart** (pupil mata selalu bergerak **lebih dulu** 2–4 frame sebelum kepala/tubuh menoleh) + pergeseran halus alis.
2. **The Blink (Tanda Baca Pikiran):**
   - *Standard Blink:* **8–10 frame** (menutup cepat 1–2f → tahan tertutup 1–2f → membuka lebih lambat 3–5f).
   - *Snap Blink (Kaget/Takut):* **2–4 frame**, tajam tanpa in-between halus.
   - *Thinking Blink:* Menutup mata tepat saat kepala mulai menoleh untuk menyamarkan transisi pose & menandai perubahan keputusan.
3. **Head Turn Mechanics:** Kepala tidak pernah menoleh dalam garis lurus horizontal — ia mengikuti **arc** (sedikit menunduk atau mendongak di tengah putaran). Hidung, dagu, telinga, dan rambut mengalami *drag* (*overlapping action*) mengikuti tengkorak.
4. **The Preparation & Main Action:** Antisipasi berat badan → gerak inti torso/pinggul → *follow-through* pakaian & anggota tubuh terakhir berhenti.

### B. Teknik Aksi Kecepatan Tinggi (Sakuga Craft)
- **Smear Frames:** Menggabungkan pose A ke B dalam 1–2 frame lewat tarikan bentuk (*stretched smear*), *multiple limbs* (banyak tangan/kaki), atau *drybrush smear* agar mata menangkap kecepatan ekstrem pada 24 fps.
- **Impact Frames:** 1–3 frame kontras ekstrem (hitam-putih pekat, inversi warna negatif, garis distorsi geometris) tepat di momen hantaman/ledakan untuk menjual energi kinetik.

### C. 2D FX Animation (Elemen Organik)
- **Fire (Api):** Lahir di dasar dengan akselerasi cepat, naik dalam busur (*arcs*), terpisah menjadi lidah api dan lenyap di puncak. Wajib *Straight Ahead*.
- **Smoke (Asap):** Padat & cepat saat terdorong panas, lalu melambat (*slow-in*), mengembang volumenya, berputar (*overlapping swirls*), dan memudar.
- **Water (Air):** Ikuti gravitasi, tegangan permukaan, dan busur balistik. Tetesan memanjang saat jatuh, memipih saat benturan, lalu pecah menjadi mahkota cipratan sekunder.
- **Cloth & Hair (Kain & Rambut):** Terapkan **Wave Principle** — pangkal bergerak dulu, tengah menyusul beberapa frame kemudian, ujung menyusul terakhir dan melampaui titik henti (*overshoot/follow-through*).

### D. Kesalahan Fatal Amatir vs. Expert
1. **Twinning (Simetri Kaku):** Tangan/kaki/bahu sejajar cermin. *Solusi:* Terapkan *contrapposto* (kemiringan bahu berlawanan dengan pinggul, berat bertumpu di satu kaki).
2. **Tangents (Garis Bertabrakan):** Garis tangan menempel tepat di garis pinggul atau horizon memotong leher sehingga kedalaman datar. *Solusi:* Pisahkan dengan ruang negatif jelas atau tumpuk (*overlap*) tegas.
3. **Floating (Melayang Tanpa Bobot):** Kaki selip di lantai saat berjalan. *Solusi:* Kunci *Center of Gravity (COG)* di pinggul; kaki menapak wajib punya perpindahan 0 pixel terhadap lantai.
4. **Weak Silhouette:** Pose tidak terbaca bila diisi hitam solid. *Solusi:* Uji siluet sejak tahap thumbnail/keyframe.
5. **Unintentional Line Boil:** Volume berubah liar antar frame karena rough ceroboh. *Solusi:* Kunci konstruksi volume di tahap *Tie-Down* (bedakan dengan *intentional stylized line boil* 2–3 frame terkendali).

---

## 4. Pipeline Anime Jepang (Genga–Satsuei) & Strategi Limited Animation Indie

### A. Tahapan Standar Studio Anime Jepang
1. **Layout (LO):** Menetapkan komposisi kamera, perspektif latar, dan posisi dasar karakter.
2. **Genga (原画 — Key Animation):** Dibagi menjadi **Ichigen (1原)** (pose kunci utama + timing) dan **Nigen (2原)** (perapian pose kunci sebelum masuk douga).
3. **Sakkan (作監 — Animation Director Correction):** Supervisi perbaikan gambar agar 100% sesuai *Settei* (Model Sheet) dan menjaga konsistensi lintas animator.
4. **Douga (動画 — In-between & Cleanup):** Menggambar frame penghubung + menarik garis akhir yang presisi & bersih.
5. **Shiage (仕上げ — Coloring / Finishing):** Pewarnaan berdasarkan *Iro-shitei* (Color Model) menggunakan panduan **False-Color Trace Lines** dari tahap Genga:
   - **Garis Hitam:** Outline utama.
   - **Garis Biru:** Batas area bayangan utama (*Shadow 1*).
   - **Garis Merah:** Batas highlight / pantulan cahaya / zona khusus.
   - **Garis Hijau / Kuning / Magenta:** Bayangan tingkat 2 (*Shadow 2*) atau zona isi hitam pekat.
   - **Iro-tore (色トレス — Color Trace / Color Hold):** Mengubah garis outline hitam di bagian dalam menjadi warna lebih gelap yang senada dengan warna isiannya (misal rambut oranye → garis cokelat hangat) agar menyatu halus dengan latar.
6. **Satsuei (撮影 — Compositing / Photography):** Menyatukan layer karakter, *haikei* (BG), kamera, bloom/diffusion, *rim light*, dan efek partikel.

### B. Notasi Japanese Timesheet (タイムシート)
- Format vertikal 24 baris = 1 detik; kolom **A, B, C** berurutan dari cel paling belakang (A) ke depan.
- **Angka dilingkari (`○`):** Keyframe (Genga).
- **Titik (`・`):** In-between (Douga).
- **Garis memanjang (`│` / `──`):** Hold (gambar ditahan beberapa frame).
- **`止メ` (Tome):** Freeze / berhenti total pada properti atau latar.
- **`×` (Empty Cel):** Layer kosong / karakter menghilang dari frame.

### C. Strategi Limited Animation & Efisiensi Produksi Indie (UPA + Anime + Storytime)
Agar kreator/tim kecil bisa memproduksi video 5–15 menit berkualitas tinggi tanpa kehabisan waktu/biaya:
1. **Layer Separation (Pemisahan Cel Modular):** Pisahkan `BG` (statis/pan) + `Body Hold` (torso diam dalam pose kuat) + `Expression/Mouth Layer` (mata/mulut berganti dinamis) + `Action/FX Layer`. Menghemat hingga 70–80% gambar pada adegan dialog.
2. **Modular Expression & Phoneme Bank:** Siapkan bank ekspresi & 5–8 bentuk mulut modular (*stepped/cut swap*, bukan tween kaku); gunakan siklus mulut 3–4 frame untuk karakter latar/jarak jauh.
3. **Budget Allocation (Kontras Energi):** Gunakan *limited animation* (on 2s/3s + body holds + camera pan/zoom) untuk narasi tenang, lalu alokasikan tenaga *full animation* (on 1s/2s, smear, impact frame) hanya pada momen klimaks/punchline di mana mata penonton tertuju.
4. **Reusability Bank:** Bangun pustaka siklus siap pakai (walk/run cycle, blink preset, hair sway loop, fire/smoke FX) dan desain karakter berbasis bentuk geometris bersih (*UPA design*) agar cepat di-cleanup.

---

## 5. Compositing, Lighting, Color Theory & Camera Grammar

### A. Hirarki Visual: Background vs. Karakter
- **Value Separation (Pemisahan Nilai Gelap-Terang):** Kunci utama agar karakter tidak "tenggelam" di latar ramai. Background memakai rentang kontras lebih sempit, tepi lebih lunak, dan saturasi lebih rendah (termasuk *atmospheric perspective*), sedangkan karakter memakai garis tegas, nilai kontras tinggi, dan warna fokus yang jelas.
- **Rim Light (Backlight):** Garis cahaya tipis di tepi siluet karakter yang memisahkan karakter dari latar gelap sekaligus menambah volume 3D.
- **Color Hold & Subtle Line Boil:** Hindari garis hitam pekat `#000000` yang terasa dingin jika latar bergaya lukis hangat; gunakan *tinted dark outlines* (cokelat tua / biru dongker). *Intentional Line Boil* (2–3 variasi gambar garis di-loop on 2s/4s) memberi tekstur buatan tangan yang hidup.
- **Multiplane Parallax:** Memisahkan Foreground (gerak cepat), Midground/Karakter (gerak sedang), dan Background (gerak lambat) saat kamera pan/truck untuk menciptakan ilusi ruang 3D nyata.

### B. Camera Grammar (Tata Bahasa Kamera)
- **180-Degree Rule:** Tarik garis imajiner (*line of action*) antara dua karakter yang berinteraksi. Kamera **wajib tetap di satu sisi garis** agar arah pandang & posisi kiri-kanan tidak tiba-tiba terbalik dan membingungkan penonton.
- **Shot Progression & Emotional Framing:** Gunakan variasi `ELS/LS` (orientasi ruang), `MS` (gestur & interaksi), `CU/ECU` (emosi wajah, *eye dart*, detail kritis).

---

## 6. Sound Design, Editorial Timing & Dailies QC Protocol

### A. Sound Design Khusus Animasi 2D
Karena animasi 2D **lahir 100% bisu** (tanpa mikrofon lokasi), setiap suara harus dirancang sengaja:
1. **Spotting Session:** Menonton animatic/animasi shot-by-shot untuk mencatat *timecode* persis setiap kebutuhan SFX, Foley, Ambience, dan Musik.
2. **Foley & Frame-Accurate Sync:** Langkah kaki, gesekan kain, ketukan meja, dan benturan harus terkunci presisi di frame yang tepat.
3. **Mickey-Mousing vs. Synchresis:** Hindari menyamakan setiap gerakan kecil dengan bunyi kartun berlebihan (*mickey-mousing*) kecuali untuk komedi *slapstick*; biarkan suara dan gambar bernapas alami (*synchresis*).
4. **Audio Lead/Lag & J-Cut / L-Cut:**
   - **J-Cut (Audio Lead):** Suara adegan berikutnya masuk beberapa frame *sebelum* gambar berpindah (membangun transisi mulus & antisipasi).
   - **L-Cut (Audio Lag):** Dialog/suara adegan lama tetap mengalir sebentar setelah gambar berpindah ke reaksi/adegan baru.
5. **Matematika Timing 24 fps:**
   - Konversi detik → frame: `frame = round(detik * 24)`
   - Konversi musik BPM → frame per ketukan: `frames_per_beat = (60 / BPM) * 24` (contoh 120 BPM = tepat 12 frame/beat).

### B. Protokol Review Studio (Dailies / Sweatbox Diagnostic Tests)
Sebelum sebuah shot masuk *Polish Pass* atau *Final Render*, wajib lulus 5 uji diagnostik:
1. **Audio-Off / Mute Test & Pantomime Test:** Matikan suara seluruhnya — apakah cerita, emosi, dan bobot gerakan tetap 100% terbaca lewat visual murni?
2. **Silhouette Test:** Ubah karakter jadi hitam solid di atas latar terang — apakah pose & aksi terbaca instan tanpa mengandalkan detail wajah/baju?
3. **Grayscale Value Test:** Ubah seluruh frame jadi hitam-putih — apakah karakter langsung menonjol (*pop*) dari background dan mata penonton langsung menuju titik fokus?
4. **Arc Tracking Test:** Tandai titik hidung, pergelangan tangan, dan pinggul (COG) lintas frame — pastikan lintasan berupa busur mulus tanpa patah mekanis, selip kaki, atau *pop* sendi.
5. **Polish Pass (10% Terakhir):** Dilakukan **hanya setelah** blocking & timing disetujui — tambahkan offset halus, *eye darts*, *micro-expressions*, *flesh/cloth settle*, dan bersihkan artefak teknis.

---

## 7. Arsitektur Produksi Studio, Teknis Kanvas & FFmpeg Mastering

### A. Struktur Folder & Penamaan File Standar Studio
```text
/PROJ_ProjectName/
├── _admin/                 # Jadwal, X-sheet, preset script FFmpeg
├── _editorial/             # Master animatic, VO/audio stems, conform
├── assets/
│   ├── chars/HERO_A/       # Model sheet, turnaround, expression sheet, palette
│   └── props/
└── sequences/
    └── SQ010/SH010/
        ├── 01_storyboard/
        ├── 02_layout/      # BG layout, camera field guide
        ├── 03_animation/   # Roughs, timing charts
        ├── 04_cleanup/     # Final line art (binary/clean)
        ├── 05_bg/          # Painted BG layers (FG/MG/BG)
        ├── 06_paint/       # Flat & shaded color passes
        ├── 07_comp/        # Compositing project
        └── render/         # Output PNG Sequence 32-bit RGBA
```
- **Format Penamaan Wajib:** `[SHOW]_[Sequence]_[Shot]_[Task]_[Version]_%04d.[ext]`
  - Contoh sequence frame: `PROJ_SQ010_SH010_COMP_v003_0001.png` (zero-padded 4 digit `0001`–`9999`).

### B. Spesifikasi Kanvas, Overscan & Binary Aliased Line Art
- **Final Delivery HD:** `1920×1080` (16:9, Square Pixels `1.0`, Progressive).
- **Studio Overscan (10–15% Margin Ekstra):** Gunakan kanvas **`2200×1238`** (1.15×) atau **`2048×1152`** (atau `3840×2160` untuk master 4K / ruang zoom 2×) agar gerak pan, zoom, dan *camera shake* di compositing tidak pernah memunculkan pinggiran hitam. *Action Safe* & *Title Safe* tetap dikunci di area dalam `1920×1080`.
- **Binary Aliased Line Art vs. Paint Bucket:** Di pipeline studio (Harmony, TVPaint, RETAS, OpenToonz, Clip Studio), garis *cleanup* sering digambar tanpa anti-aliasing (*1-bit binary* tegas) pada layer `LN` di atas layer `COL` agar *paint bucket* mengisi warna 100% bersih tanpa halo putih tipis di tepi garis; anti-aliasing/kehalusan diterapkan saat *compositing/downscaling*.
- **Format Pertukaran Antar Departemen:** **Selalu PNG Sequence (32-bit RGBA)** atau EXR/TGA tanpa kompresi *lossy* (jangan oper-oper file `.mp4` antar tahap agar tidak terjadi *generational loss*).

### C. Perintah FFmpeg Standar Produksi (Frame Sequence → Video Final)
- **Warna Wajib:** `Rec. 709` (`bt709` primaries, transfer, colorspace) dengan Gamma 2.4.
- **Audio Wajib:** `48.0 kHz`, `24-bit` (Master PCM) / `AAC 320 kbps` (Web), loudness **`-14 LUFS`** (Web/YouTube) atau **`-24 LUFS`** (Broadcast EBU R128 / ATSC A/85), True Peak **`<= -1.0 s/d -2.0 dBTP`**.

#### 1. Master / Archival Export (Apple ProRes 422 HQ — `.mov`)
*(Gunakan `-profile:v 4 -pix_fmt yuva444p10le` untuk ProRes 4444 jika butuh transparansi Alpha)*
```bash
ffmpeg -framerate 24 -start_number 1 -i render/PROJ_SQ010_SH010_COMP_v003_%04d.png \
  -i audio/PROJ_SQ010_SH010_mix_48k24b.wav \
  -c:v prores_ks -profile:v 3 -pix_fmt yuv422p10le \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
  -c:a pcm_s24le -ar 48000 \
  output/PROJ_SQ010_SH010_ProResHQ.mov
```

#### 2. Web / Streaming / Client Delivery (H.264 Rec.709 Faststart — `.mp4`)
```bash
ffmpeg -framerate 24 -start_number 1 -i render/PROJ_SQ010_SH010_COMP_v003_%04d.png \
  -i audio/PROJ_SQ010_SH010_mix_48k24b.wav \
  -c:v libx264 -preset slow -profile:v high -level 4.1 -crf 18 \
  -pix_fmt yuv420p \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
  -movflags +faststart \
  -c:a aac -b:a 320k -ar 48000 \
  output/PROJ_SQ010_SH010_H264.mp4
```

### D. Ekosistem Software 2D Frame-by-Frame
- **TVPaint:** Standar raster tradisional frame-by-frame (tekstur pensil/cat/kertas alami).
- **Toon Boom Harmony:** Standar studio TV/film (hybrid vector frame-by-frame + rig + compositing node).
- **Krita / OpenToonz / Tahoma2D:** Open-source lengkap untuk pipeline tradisional & X-sheet.
- **Blender Grease Pencil:** Hybrid 2D-dalam-3D (kamera multiplane & pencahayaan 3D langsung).
- **Clip Studio Paint EX / Procreate Dreams / RoughAnimator:** Pilihan cepat untuk kreator anime & indie.

---

## 8. Master Checklist End-to-End (Dari Nol → Video Final Terverifikasi)

$$\text{Script} \rightarrow \text{VO/Scratch} \rightarrow \text{Storyboard} \rightarrow \text{Animatic Lock} \rightarrow \text{Model/Color Script} \rightarrow \text{Layout/BG} \rightarrow \text{Rough/Genga} \rightarrow \text{Tie-Down/Sakkan} \rightarrow \text{Cleanup/Douga} \rightarrow \text{Ink \& Paint/Shiage} \rightarrow \text{2D FX} \rightarrow \text{Compositing/Satsuei} \rightarrow \text{Audio Mix} \rightarrow \text{Dual Export \& QC}$$

- [ ] **Pre-Production:** Logline, Script *visual-first*, VO/Scratch Track, Storyboard, **Animatic terkunci**, Model Sheet + Turnaround (Front/Profile/3-4/Back), Expression Sheet, Color Script & Palette, Layout + Overscan (`2200×1238` / `2048×1152`) + pemisahan layer BG/MG/FG.
- [ ] **Production:** Background Painting (value separation terjaga), Rough Animation + Timing Charts/X-Sheet, Tie-Down (kunci volume/model), Cleanup (garis tertutup rapat / binary line art), Ink & Paint (base + shadow + highlight + *iro-tore*/color hold), 2D FX Pass.
- [ ] **Dailies Review:** Lolos Audio-Off/Pantomime Test, Silhouette Test, Grayscale Value Test, Arc Tracking, dan Polish Pass.
- [ ] **Post-Production & Mastering:** Compositing (multiplane parallax, rim light, bloom/grain), Spotting & 4-layer Audio Mix (`48kHz/24-bit`, J/L-cut, target LUFS & True Peak), Dual Export (ProRes 422 HQ `.mov` + H.264 `bt709` `faststart` `.mp4`), dan Verifikasi Akhir (`ffprobe`, `volumedetect`, inspeksi visual frame transisi).
