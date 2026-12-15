#!/usr/bin/env python3
"""Grounded Story & Storyboard v2 Generator for Teen–Adult 2D Animation (24fps).

Applies:
- Grounded Storytelling Mastery (But/Therefore, Kishotenketsu, Sympathetic Antagonism,
  Want/Need/Flaw 3D characters, Subtext, Ma pauses, Reaction Shots, 2+2 Rule, Bookending).
- Anti-childish / anti-over-fantasy / anti-preachy audit (writes story_audit.json).
- Outputs schema-v2 storyboard.json ready for modular 2D animation (animate_2d_modular.py).
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from sb_common import (
    STORYBOARD_ROOT,
    STUDIO_FPS_DEFAULT,
    audit_grounded_story,
    setup_logger,
    validate_storyboard_data,
    write_json,
)

logger = setup_logger("00_idea_to_storyboard")


DEFAULT_CHARACTERS = {
    "raka": {
        "character_id": "raka",
        "name": "Raka",
        "role": "protagonist",
        "description": "Mahasiswa/pekerja muda 21 tahun, jaket kanvas abu-olive, rambut hitam agak berantakan, tampak tenang di luar tapi sering gelisah.",
        "style_anchor": "grounded cel-shaded 2D teen-adult human, warm dark-navy outlines, clean silhouette",
        "want": "Terlihat baik-baik saja dan tidak merepotkan siapa pun.",
        "need": "Berani mengakui batas diri dan berhenti menyembunyikan rasa takut di balik gengsi.",
        "flaw": "Menutup luka dengan diam, menunda percakapan penting, dan sok cuek.",
        "contradiction": "Pelit membeli makan untuk diri sendiri tapi selalu siap menolong teman saat diminta.",
        "voice_profile": "narrator_intimate",
        "palette": {
            "skin": "#E6C1A3",
            "hair": "#212432",
            "top": "#4A5A54",
            "accent": "#C89D66",
            "outline": "#1C1F2B",
        },
    },
    "dimas": {
        "character_id": "dimas",
        "name": "Dimas",
        "role": "confidant_counterpart",
        "description": "Teman lama sebaya, kemeja flanel biru tua, bicara langsung dan praktis, kadang terlihat cuek tapi peka pada perubahan kecil.",
        "style_anchor": "grounded cel-shaded 2D teen-adult human, distinct hair silhouette and warm blue flannel",
        "want": "Menjaga pertemanan tetap jujur tanpa drama berkepanjangan.",
        "need": "Belajar memberi ruang bagi orang yang belum siap bercerita.",
        "flaw": "Terlalu cepat menyimpulkan ketika lawan bicaranya diam.",
        "contradiction": "Sering mengejek di permukaan tapi menyimpan perhatian besar lewat tindakan sepele.",
        "voice_profile": "friend_calm",
        "palette": {
            "skin": "#DBA989",
            "hair": "#2E2623",
            "top": "#354F6B",
            "accent": "#D4C2A8",
            "outline": "#1C1F2B",
        },
    },
}


GROUNDED_STORY_CATALOG: list[dict] = [
    {
        "project_id": "centang_dua_jam_satu",
        "title": "Centang Dua Jam 01.47",
        "narrative_architecture": "hybrid",
        "ambient_bed": "room_fan",
        "bgm_mood": "grounded_lofi",
        "atmosphere": "night_room",
        "story_bible": {
            "logline": "Di jam satu pagi yang hening, satu pesan yang cuma dibaca memaksa Raka menghadapi bahwa bukan temannya yang menjauh, melainkan gengsinya sendiri.",
            "premise_truth": "Keheningan digital sering kita isi dengan ketakutan sendiri sampai berubah jadi jarak nyata.",
            "theme_question": "Berapa lama kita rela menunggu orang lain mengetuk pintu yang sebenarnya kita kunci dari dalam?",
            "motif_object": "Layar HP dengan indikator 'sedang mengetik...' dan jam 01.47.",
            "bookend_visual": "Kamar kos remang dengan kipas angin berputar dan layar HP di sebelah bantal.",
            "ending_type": "bittersweet_growth",
        },
        "color_script": [
            {"act": "Ki / Hook", "mood": "isolated_cold", "bg_hex": "#1B2230", "accent_hex": "#6FA8DC", "shadow_hex": "#101520"},
            {"act": "But / Tension", "mood": "anxious_static", "bg_hex": "#222533", "accent_hex": "#D98E54", "shadow_hex": "#12131C"},
            {"act": "Ten / Silence Drop", "mood": "stark_truth", "bg_hex": "#181A20", "accent_hex": "#C8D0DC", "shadow_hex": "#0C0D12"},
            {"act": "Ketsu / Dawn", "mood": "grounded_clarity", "bg_hex": "#2B3242", "accent_hex": "#E3B882", "shadow_hex": "#171B26"},
        ],
        "characters": [DEFAULT_CHARACTERS["raka"], DEFAULT_CHARACTERS["dimas"]],
        "shots": [
            {
                "scene": "Act 1 - Kamar Kos 01.47",
                "beat_type": "hook",
                "value_shift": {"from": "calm_night", "to": "quiet_unease"},
                "duration": 4.2,
                "ma_pause_sec": 0.9,
                "exposure": "moving_hold",
                "shot_size": "MCU",
                "camera_motion": "push_in_tension",
                "atmosphere": "phone_glow",
                "speaker": "raka",
                "emotion": "guarded",
                "subtext": "Berpura-pura santai padahal sudah mengecek layar berkali-kali sejak jam sebelas.",
                "status_shift": "steady_low",
                "action": "Kipas angin di sudut kamar berputar lambat. Cahaya biru layar HP menerangi wajah Raka yang rebahan miring, ibu jarinya berhenti di atas riwayat chat yang sudah dibaca dua jam lalu.",
                "dialogue": "Lucunya, yang bikin nggak bisa tidur itu bukan pesannya nggak dibalas... tapi tulisan 'dibaca' yang muncul tiga detik setelah terkirim.",
                "bgm_cue": "normal",
                "audio_cut": "j_cut",
                "transition_out": "cut",
                "sfx_cues": [{"sfx": "clock_tick", "at_sec": 0.4, "gain_db": -16}],
                "blocking": {
                    "location": "kos_room_night",
                    "time_of_day": "night",
                    "proxemics": "intimate",
                    "foreground_barrier": False,
                    "actors": [
                        {"character_id": "raka", "x": 0.42, "y": 0.62, "scale": 1.15, "facing": "right", "pose": "hold_phone", "expression": "guarded", "slide_in": "none", "eye_dart_dir": "down"}
                    ],
                },
                "visual_ui": {
                    "phone_chat": {
                        "contact": "Dimas",
                        "timestamp": "01:47",
                        "messages": ["Bro, soal kemarin sori ya gue cabut duluan."],
                        "read_receipt": "Dibaca 23:42",
                        "typing_bubble": False,
                    }
                },
            },
            {
                "scene": "Act 1 - Kilas Balik Warung Kopi",
                "beat_type": "sho_develop",
                "value_shift": {"from": "casual_hangout", "to": "hidden_friction"},
                "duration": 4.8,
                "ma_pause_sec": 0.4,
                "exposure": "2s",
                "shot_size": "TWO_SHOT",
                "camera_motion": "pan_right",
                "atmosphere": "warung_rain" if False else "cafe_warm",
                "speaker": "raka",
                "emotion": "awkward",
                "subtext": "Malu mengakui isi dompet sedang tipis sehingga memilih tersinggung dan pergi.",
                "status_shift": "high_to_low",
                "action": "Di meja warung yang agak berjarak, Dimas menyodorkan nota patungan sambil bercanda santai. Raka hanya melipat struk kecil di tangan, bahunya menegang, lalu berdiri lebih cepat dari seharusnya.",
                "dialogue": "Kemarin dia cuma nyeletuk soal patungan yang belum lunas. Nada bicaranya biasa aja. Tapi entah kenapa di kepalaku bunyinya kayak sindiran.",
                "bgm_cue": "normal",
                "audio_cut": "hard",
                "transition_out": "cut",
                "sfx_cues": [{"sfx": "mug_set", "at_sec": 1.1, "gain_db": -12}],
                "blocking": {
                    "location": "cafe_window",
                    "time_of_day": "night",
                    "proxemics": "social",
                    "foreground_barrier": True,
                    "actors": [
                        {"character_id": "raka", "x": 0.30, "y": 0.64, "scale": 0.95, "facing": "right", "pose": "arms_crossed", "expression": "awkward", "slide_in": "none", "eye_dart_dir": "down"},
                        {"character_id": "dimas", "x": 0.72, "y": 0.64, "scale": 0.95, "facing": "left", "pose": "gesture_explain", "expression": "neutral", "slide_in": "right", "eye_dart_dir": "left"},
                    ],
                },
                "visual_ui": {},
            },
            {
                "scene": "Act 2 - Indikator Mengetik",
                "beat_type": "but_complication",
                "value_shift": {"from": "resigned", "to": "spiked_hope"},
                "duration": 4.2,
                "ma_pause_sec": 0.8,
                "exposure": "1s",
                "shot_size": "CU",
                "camera_motion": "zoom_in",
                "atmosphere": "phone_glow",
                "speaker": "raka",
                "emotion": "anxious",
                "subtext": "Menyusun skenario terburuk sambil berharap masih dimaafkan.",
                "status_shift": "steady_low",
                "action": "Tiba-tiba muncul tulisan 'sedang mengetik...' di layar HP. Mata Raka melebar tipis, tubuhnya langsung duduk tegak, jari sempat mengetik 'eh gapapa kok' lalu buru-buru dihapus lagi.",
                "dialogue": "Tiga titik itu muncul. Di kepala langsung muter lima kemungkinan kalimat paling menyakitkan yang mungkin lagi dia ketik.",
                "bgm_cue": "swell",
                "audio_cut": "hard",
                "transition_out": "cut",
                "sfx_cues": [{"sfx": "typing_click", "at_sec": 0.6, "gain_db": -10}],
                "blocking": {
                    "location": "kos_room_night",
                    "time_of_day": "night",
                    "proxemics": "intimate",
                    "foreground_barrier": False,
                    "actors": [
                        {"character_id": "raka", "x": 0.40, "y": 0.60, "scale": 1.25, "facing": "right", "pose": "lean_forward", "expression": "anxious", "slide_in": "none", "eye_dart_dir": "right"}
                    ],
                },
                "visual_ui": {
                    "phone_chat": {
                        "contact": "Dimas",
                        "timestamp": "01:49",
                        "messages": ["Bro, soal kemarin sori ya gue cabut duluan."],
                        "read_receipt": "sedang mengetik...",
                        "typing_bubble": True,
                    }
                },
            },
            {
                "scene": "Act 2 - Hening Setelah Titik Hilang",
                "beat_type": "sequel_reaction",
                "value_shift": {"from": "spiked_hope", "to": "hollow_drop"},
                "duration": 3.4,
                "ma_pause_sec": 1.8,
                "reaction_shot": True,
                "exposure": "moving_hold",
                "shot_size": "CU",
                "camera_motion": "static",
                "atmosphere": "night_room",
                "speaker": "none",
                "emotion": "hurt",
                "subtext": "Kalah oleh keheningan; tidak ada suara narasi, hanya napas dan layar redup.",
                "status_shift": "high_to_low",
                "action": "Indikator mengetik tiba-tiba hilang tanpa pesan masuk. Layar perlahan meredup. Raka tidak bergerak selama dua detik penuh, hanya bahunya turun pelan.",
                "dialogue": "",
                "bgm_cue": "silence_drop",
                "audio_cut": "hard",
                "transition_out": "hard_cut_contrast",
                "sfx_cues": [{"sfx": "sigh_breath", "at_sec": 1.4, "gain_db": -11}],
                "blocking": {
                    "location": "kos_room_night",
                    "time_of_day": "night",
                    "proxemics": "intimate",
                    "foreground_barrier": False,
                    "actors": [
                        {"character_id": "raka", "x": 0.50, "y": 0.62, "scale": 1.32, "facing": "front", "pose": "sit_slouch", "expression": "hurt", "slide_in": "none", "eye_dart_dir": "down"}
                    ],
                },
                "visual_ui": {"grayscale_contrast": True},
            },
            {
                "scene": "Act 3 - Pesan Masuk",
                "beat_type": "ten_shift",
                "value_shift": {"from": "self_defense", "to": "uncomfortable_truth"},
                "duration": 4.8,
                "ma_pause_sec": 0.6,
                "exposure": "2s",
                "shot_size": "MCU",
                "camera_motion": "zoom_out",
                "atmosphere": "phone_glow",
                "speaker": "dimas",
                "emotion": "shocked",
                "subtext": "Ternyata Dimas tidak marah soal uang — ia justru bingung kenapa Raka selalu menghilang tiap sedang susah.",
                "status_shift": "low_to_high",
                "action": "HP bergetar pelan sekali. Bukan omelan panjang. Cuma dua baris pendek dari Dimas yang membuat ekspresi defensif Raka langsung runtuh.",
                "dialogue": "Gue nggak pernah mikirin duit patungan itu, Rak. Gue cuma capek tiap lo lagi berat, lo selalu mutusin sendiri buat menghilang.",
                "bgm_cue": "duck",
                "audio_cut": "hard",
                "transition_out": "cut",
                "sfx_cues": [{"sfx": "phone_vibrate", "at_sec": 0.25, "gain_db": -7}],
                "blocking": {
                    "location": "kos_room_night",
                    "time_of_day": "night",
                    "proxemics": "personal",
                    "foreground_barrier": False,
                    "actors": [
                        {"character_id": "raka", "x": 0.36, "y": 0.62, "scale": 1.15, "facing": "right", "pose": "hold_phone", "expression": "shocked", "slide_in": "none", "eye_dart_dir": "right"}
                    ],
                },
                "visual_ui": {
                    "phone_chat": {
                        "contact": "Dimas",
                        "timestamp": "01:52",
                        "messages": [
                            "Gue ga mikirin duit itu, Rak.",
                            "Cuma capek tiap lo susah, lo selalu kabur duluan.",
                        ],
                        "read_receipt": "Baru saja",
                        "typing_bubble": False,
                    }
                },
            },
            {
                "scene": "Act 3 - Pilihan Tanpa Alasan",
                "beat_type": "therefore_consequence",
                "value_shift": {"from": "uncomfortable_truth", "to": "honest_decision"},
                "duration": 4.6,
                "ma_pause_sec": 0.7,
                "exposure": "2s",
                "shot_size": "MCU",
                "camera_motion": "static",
                "atmosphere": "night_room",
                "speaker": "raka",
                "emotion": "reflective",
                "subtext": "Berhenti mengarang alasan manis; untuk pertama kalinya mengetik kalimat yang jujur dan tidak sempurna.",
                "status_shift": "neutral",
                "action": "Raka menatap layar cukup lama. Jarinya menghapus draf alasan 'kemarin lagi sibuk', lalu mengetik satu kalimat pendek yang jauh lebih jujur.",
                "dialogue": "Dua menit gue mikir mau nyari alasan apa lagi. Akhirnya semua gue hapus... terus cuma ngetik: 'Iya, kemarin dompet gue lagi kosong banget. Maaf ya.'",
                "bgm_cue": "normal",
                "audio_cut": "l_cut",
                "transition_out": "cut",
                "sfx_cues": [{"sfx": "typing_click", "at_sec": 1.8, "gain_db": -12}],
                "blocking": {
                    "location": "kos_room_night",
                    "time_of_day": "night",
                    "proxemics": "intimate",
                    "foreground_barrier": False,
                    "actors": [
                        {"character_id": "raka", "x": 0.48, "y": 0.62, "scale": 1.18, "facing": "front", "pose": "hold_phone", "expression": "reflective", "slide_in": "none", "eye_dart_dir": "down"}
                    ],
                },
                "visual_ui": {"keyword_callout": "JUJUR AJA."},
            },
            {
                "scene": "Act 4 - Bookend Pagi Tipis",
                "beat_type": "bookend_close",
                "value_shift": {"from": "guarded_pride", "to": "quiet_relief"},
                "duration": 4.8,
                "ma_pause_sec": 1.4,
                "exposure": "moving_hold",
                "shot_size": "LS",
                "camera_motion": "zoom_out",
                "atmosphere": "overcast_dusk",
                "speaker": "raka",
                "emotion": "relieved",
                "subtext": "Masalah finansial belum tiba-tiba hilang, tapi dinding gengsi sudah terbuka.",
                "status_shift": "neutral",
                "action": "Cahaya subuh tipis masuk dari celah jendela kamar kos yang sama. HP tergeletak tenang dengan balasan singkat 'Besok ngopi, gue yang traktir, awas kabur'. Raka menarik napas lega.",
                "dialogue": "Besok pagi saldo rekening gue tetap sama. Tapi anehnya, kamar sempit ini nggak terasa sesesak dua jam yang lalu.",
                "bgm_cue": "fade_out",
                "audio_cut": "hard",
                "transition_out": "fade",
                "sfx_cues": [{"sfx": "phone_ping", "at_sec": 0.5, "gain_db": -11}],
                "blocking": {
                    "location": "kos_room_night",
                    "time_of_day": "morning",
                    "proxemics": "personal",
                    "foreground_barrier": False,
                    "actors": [
                        {"character_id": "raka", "x": 0.50, "y": 0.64, "scale": 0.92, "facing": "right", "pose": "idle_stand", "expression": "relieved", "slide_in": "none", "eye_dart_dir": "right"}
                    ],
                },
                "visual_ui": {},
            },
        ],
    },
    {
        "project_id": "kereta_sore_ke_timur",
        "title": "Kereta 17.15 ke Timur",
        "narrative_architecture": "kishotenketsu",
        "ambient_bed": "train_station",
        "bgm_mood": "melancholy_piano",
        "atmosphere": "overcast_dusk",
        "story_bible": {
            "logline": "Lima belas menit sebelum kereta perantauan berangkat, Raka dan kakaknya hanya bicara soal barang yang ketinggalan karena keduanya tidak pandai mengucap selamat tinggal.",
            "premise_truth": "Di banyak keluarga, rasa sayang sering keluar dalam bentuk omelan kecil soal hal teknis.",
            "theme_question": "Apa yang sebenarnya sedang diucapkan ketika seseorang sibuk mengurusi hal remeh sebelum perpisahan?",
            "motif_object": "Tali ransel yang longgar dan amplop kecil diselipkan diam-diam di kantong samping.",
            "bookend_visual": "Peron stasiun senja dengan jam digital 17:02 → 17:15.",
            "ending_type": "bittersweet_growth",
        },
        "color_script": [
            {"act": "Ki", "mood": "dusk_busy", "bg_hex": "#2E2A36", "accent_hex": "#E09A6C", "shadow_hex": "#18151F"},
            {"act": "Sho", "mood": "awkward_distance", "bg_hex": "#292E3A", "accent_hex": "#C8A97E", "shadow_hex": "#151822"},
            {"act": "Ten", "mood": "quiet_realization", "bg_hex": "#21242E", "accent_hex": "#F0C896", "shadow_hex": "#101218"},
            {"act": "Ketsu", "mood": "warm_departure", "bg_hex": "#342E3D", "accent_hex": "#E8B078", "shadow_hex": "#1A1722"},
        ],
        "characters": [DEFAULT_CHARACTERS["raka"], DEFAULT_CHARACTERS["dimas"]],
        "shots": [
            {
                "scene": "Ki - Peron 17.02",
                "beat_type": "ki_setup",
                "value_shift": {"from": "routine_wait", "to": "countdown_pressure"},
                "duration": 4.2,
                "ma_pause_sec": 0.7,
                "exposure": "2s",
                "shot_size": "LS",
                "camera_motion": "pan_right",
                "atmosphere": "overcast_dusk",
                "speaker": "raka",
                "emotion": "guarded",
                "subtext": "Menghitung menit agar cepat selesai dan tidak perlu canggung lebih lama.",
                "status_shift": "neutral",
                "action": "Peron stasiun sore ramai penumpang. Papan keberangkatan menunjukkan 17.15. Raka dan Dimas berdiri agak berjarak di samping tiang peron.",
                "dialogue": "Tinggal tiga belas menit lagi. Harusnya ada banyak hal penting yang diomongin sebelum pindah kota, tapi yang keluar malah soal colokan charger.",
                "bgm_cue": "normal",
                "audio_cut": "j_cut",
                "transition_out": "cut",
                "sfx_cues": [{"sfx": "train_bell", "at_sec": 0.5, "gain_db": -12}],
                "blocking": {
                    "location": "train_platform_dusk",
                    "time_of_day": "dusk",
                    "proxemics": "social",
                    "foreground_barrier": True,
                    "actors": [
                        {"character_id": "raka", "x": 0.32, "y": 0.64, "scale": 0.92, "facing": "right", "pose": "hand_pocket", "expression": "guarded", "slide_in": "none", "eye_dart_dir": "down"},
                        {"character_id": "dimas", "x": 0.68, "y": 0.64, "scale": 0.96, "facing": "left", "pose": "arms_crossed", "expression": "neutral", "slide_in": "none", "eye_dart_dir": "left"},
                    ],
                },
                "visual_ui": {},
            },
            {
                "scene": "Sho - Omelan Kecil",
                "beat_type": "sho_develop",
                "value_shift": {"from": "polite_distance", "to": "mild_irritation"},
                "duration": 4.4,
                "ma_pause_sec": 0.4,
                "exposure": "2s",
                "shot_size": "TWO_SHOT",
                "camera_motion": "static",
                "atmosphere": "overcast_dusk",
                "speaker": "dimas",
                "emotion": "awkward",
                "subtext": "Khawatir adiknya kelaparan di kota baru, tapi gengsi mengucapkannya lembut.",
                "status_shift": "steady_high",
                "action": "Dimas menarik tali ransel Raka yang melintir sambil mengomel pelan, matanya tidak menatap langsung.",
                "dialogue": "Jaket jangan ditaruh paling bawah, AC kereta malam dingin. Terus sampai sana langsung kabarin, jangan cuma ngilang tiga hari.",
                "bgm_cue": "normal",
                "audio_cut": "hard",
                "transition_out": "cut",
                "sfx_cues": [],
                "blocking": {
                    "location": "train_platform_dusk",
                    "time_of_day": "dusk",
                    "proxemics": "personal",
                    "foreground_barrier": False,
                    "actors": [
                        {"character_id": "raka", "x": 0.36, "y": 0.63, "scale": 1.0, "facing": "right", "pose": "look_away", "expression": "awkward", "slide_in": "none", "eye_dart_dir": "right"},
                        {"character_id": "dimas", "x": 0.60, "y": 0.63, "scale": 1.02, "facing": "left", "pose": "gesture_explain", "expression": "guarded", "slide_in": "none", "eye_dart_dir": "down"},
                    ],
                },
                "visual_ui": {},
            },
            {
                "scene": "Ten - Bel Keberangkatan & Kantong Samping",
                "beat_type": "ten_shift",
                "value_shift": {"from": "mild_irritation", "to": "sudden_warmth"},
                "duration": 4.6,
                "ma_pause_sec": 1.2,
                "exposure": "moving_hold",
                "shot_size": "CU",
                "camera_motion": "push_in_tension",
                "atmosphere": "subtle_grain",
                "speaker": "raka",
                "emotion": "shocked",
                "subtext": "Menyadari omelan tadi adalah satu-satunya bahasa sayang yang kakaknya kuasai.",
                "status_shift": "low_to_high",
                "action": "Di dalam gerbong, kereta mulai bergerak pelan. Tangan Raka meraba kantong samping ransel dan menemukan amplop tipis berisi uang pecahan kecil plus kertas tulisan tangan alamat warteg murah dekat kos barunya.",
                "dialogue": "Pas kereta jalan, baru kerasa ada kertas terlipat di kantong samping. Bukan nasihat panjang—cuma daftar tiga warteg paling murah di dekat kos baru.",
                "bgm_cue": "silence_drop",
                "audio_cut": "hard",
                "transition_out": "cut",
                "sfx_cues": [{"sfx": "train_bell", "at_sec": 0.2, "gain_db": -10}],
                "blocking": {
                    "location": "train_platform_dusk",
                    "time_of_day": "dusk",
                    "proxemics": "intimate",
                    "foreground_barrier": False,
                    "actors": [
                        {"character_id": "raka", "x": 0.48, "y": 0.62, "scale": 1.25, "facing": "front", "pose": "hold_phone", "expression": "shocked", "slide_in": "none", "eye_dart_dir": "down"}
                    ],
                },
                "visual_ui": {"keyword_callout": "17:15"},
            },
            {
                "scene": "Ketsu - Jendela yang Menjauh",
                "beat_type": "bookend_close",
                "value_shift": {"from": "sudden_warmth", "to": "bittersweet_acceptance"},
                "duration": 4.8,
                "ma_pause_sec": 1.6,
                "reaction_shot": True,
                "exposure": "moving_hold",
                "shot_size": "MCU",
                "camera_motion": "zoom_out",
                "atmosphere": "overcast_dusk",
                "speaker": "raka",
                "emotion": "relieved",
                "subtext": "Perpisahan tetap berat, tapi kini berangkat tanpa rasa dingin.",
                "status_shift": "neutral",
                "action": "Raka menoleh cepat ke jendela kaca. Di kejauhan peron yang mengecil, siluet Dimas masih berdiri sampai ujung gerbong benar-benar lewat. Raka tersenyum tipis.",
                "dialogue": "Ternyata dari dulu dia nggak pernah pelit sayang. Cuma caranya memang selalu terdengar kayak orang lagi ngomel.",
                "bgm_cue": "fade_out",
                "audio_cut": "l_cut",
                "transition_out": "fade",
                "sfx_cues": [{"sfx": "sigh_breath", "at_sec": 3.4, "gain_db": -13}],
                "blocking": {
                    "location": "train_platform_dusk",
                    "time_of_day": "dusk",
                    "proxemics": "distant",
                    "foreground_barrier": False,
                    "actors": [
                        {"character_id": "raka", "x": 0.46, "y": 0.63, "scale": 1.08, "facing": "left", "pose": "look_away", "expression": "relieved", "slide_in": "none", "eye_dart_dir": "left"}
                    ],
                },
                "visual_ui": {},
            },
        ],
    },
]


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return slug[:40] or "cerita_grounded"


def pick_unique_project_id(base_id: str) -> str:
    projects_dir = STORYBOARD_ROOT / "projects"
    if not (projects_dir / base_id).exists():
        return base_id
    n = 2
    while (projects_dir / f"{base_id}_v{n}").exists():
        n += 1
    return f"{base_id}_v{n}"


def build_topic_story(topic: str, project_id: str) -> dict:
    """Build a grounded Teen–Adult 6-shot narrative skeleton for any custom topic."""
    clean_topic = topic.strip()
    title = clean_topic.title()
    return {
        "project_id": project_id,
        "title": title,
        "narrative_architecture": "hybrid",
        "ambient_bed": "room_fan",
        "bgm_mood": "grounded_lofi",
        "atmosphere": "night_room",
        "story_bible": {
            "logline": f"Sebuah kejadian biasa soal {clean_topic} memaksa Raka melihat celah antara apa yang ia jaga di permukaan dan apa yang sebenarnya ia hindari.",
            "premise_truth": f"Sering kali yang paling berat dari {clean_topic} bukan peristiwanya, melainkan hal kecil yang tidak berani kita ucapkan.",
            "theme_question": f"Apa yang berubah ketika kita berhenti pura-pura biasa saja menghadapi {clean_topic}?",
            "motif_object": "Layar ponsel dan catatan kecil di meja.",
            "bookend_visual": "Ruang tenang dengan cahaya lampu sudut di awal dan akhir.",
            "ending_type": "bittersweet_growth",
        },
        "color_script": [
            {"act": "Hook", "mood": "grounded_cool", "bg_hex": "#1E2430", "accent_hex": "#7EA6CE", "shadow_hex": "#11151E"},
            {"act": "Friction", "mood": "tense_muted", "bg_hex": "#252632", "accent_hex": "#D4935E", "shadow_hex": "#14141C"},
            {"act": "Turn", "mood": "stark_silence", "bg_hex": "#191B22", "accent_hex": "#CFD6E0", "shadow_hex": "#0E1015"},
            {"act": "Close", "mood": "earned_clarity", "bg_hex": "#2C3240", "accent_hex": "#E3B882", "shadow_hex": "#171B24"},
        ],
        "characters": [DEFAULT_CHARACTERS["raka"], DEFAULT_CHARACTERS["dimas"]],
        "shots": [
            {
                "scene": "Act 1 - Pembuka Realistis",
                "beat_type": "hook",
                "value_shift": {"from": "routine", "to": "subtle_tension"},
                "duration": 4.2,
                "ma_pause_sec": 0.8,
                "exposure": "moving_hold",
                "shot_size": "MCU",
                "camera_motion": "push_in_tension",
                "atmosphere": "night_room",
                "speaker": "raka",
                "emotion": "guarded",
                "subtext": "Mencoba terlihat biasa saja meski pikiran sudah penuh.",
                "status_shift": "neutral",
                "action": "Di kamar yang tenang, Raka menatap benda kecil di atas meja sambil menahan helaan napas sebelum menggeser kursinya.",
                "dialogue": f"Awalnya kupikir soal {clean_topic} ini hal sepele yang besok pagi juga lupa sendiri. Ternyata nggak.",
                "bgm_cue": "normal",
                "audio_cut": "j_cut",
                "transition_out": "cut",
                "sfx_cues": [{"sfx": "clock_tick", "at_sec": 0.4, "gain_db": -16}],
                "blocking": {
                    "location": "kos_room_night",
                    "time_of_day": "night",
                    "proxemics": "intimate",
                    "foreground_barrier": False,
                    "actors": [
                        {"character_id": "raka", "x": 0.44, "y": 0.62, "scale": 1.15, "facing": "right", "pose": "sit_slouch", "expression": "guarded", "slide_in": "none", "eye_dart_dir": "down"}
                    ],
                },
                "visual_ui": {},
            },
            {
                "scene": "Act 1 - Gesekan Kecil",
                "beat_type": "but_complication",
                "value_shift": {"from": "subtle_tension", "to": "awkward_defensiveness"},
                "duration": 4.5,
                "ma_pause_sec": 0.4,
                "exposure": "2s",
                "shot_size": "TWO_SHOT",
                "camera_motion": "static",
                "atmosphere": "cafe_warm",
                "speaker": "dimas",
                "emotion": "awkward",
                "subtext": "Pertanyaan biasa yang tanpa sengaja menyentuh titik paling sensitif.",
                "status_shift": "high_to_low",
                "action": "Dimas meletakkan gelas di meja seberang dan bertanya santai, sementara tangan Raka refleks menarik lengan jaketnya.",
                "dialogue": f"Kamu yakin mau terus pura-pura santai soal {clean_topic}? Dari tadi bahumu aja kelihatan kaku gitu.",
                "bgm_cue": "normal",
                "audio_cut": "hard",
                "transition_out": "cut",
                "sfx_cues": [{"sfx": "mug_set", "at_sec": 0.8, "gain_db": -12}],
                "blocking": {
                    "location": "cafe_window",
                    "time_of_day": "dusk",
                    "proxemics": "social",
                    "foreground_barrier": True,
                    "actors": [
                        {"character_id": "raka", "x": 0.30, "y": 0.64, "scale": 0.96, "facing": "right", "pose": "arms_crossed", "expression": "awkward", "slide_in": "none", "eye_dart_dir": "down"},
                        {"character_id": "dimas", "x": 0.70, "y": 0.64, "scale": 0.96, "facing": "left", "pose": "gesture_explain", "expression": "neutral", "slide_in": "right", "eye_dart_dir": "left"},
                    ],
                },
                "visual_ui": {},
            },
            {
                "scene": "Act 2 - Jeda Hening (Ma)",
                "beat_type": "sequel_reaction",
                "value_shift": {"from": "awkward_defensiveness", "to": "silent_crack"},
                "duration": 3.2,
                "ma_pause_sec": 1.6,
                "reaction_shot": True,
                "exposure": "moving_hold",
                "shot_size": "CU",
                "camera_motion": "static",
                "atmosphere": "subtle_grain",
                "speaker": "none",
                "emotion": "hurt",
                "subtext": "Tidak ada pembelaan yang tersisa; hanya diam yang berbicara.",
                "status_shift": "steady_low",
                "action": "Kamera diam di wajah Raka. Matanya melirik sebentar ke meja, berkedip pelan, tanpa sepatah kata pun.",
                "dialogue": "",
                "bgm_cue": "silence_drop",
                "audio_cut": "hard",
                "transition_out": "hard_cut_contrast",
                "sfx_cues": [{"sfx": "sigh_breath", "at_sec": 1.3, "gain_db": -12}],
                "blocking": {
                    "location": "cafe_window",
                    "time_of_day": "dusk",
                    "proxemics": "intimate",
                    "foreground_barrier": False,
                    "actors": [
                        {"character_id": "raka", "x": 0.50, "y": 0.62, "scale": 1.30, "facing": "front", "pose": "look_away", "expression": "hurt", "slide_in": "none", "eye_dart_dir": "down"}
                    ],
                },
                "visual_ui": {"grayscale_contrast": True},
            },
            {
                "scene": "Act 3 - Pergeseran Sudut Pandang",
                "beat_type": "ten_shift",
                "value_shift": {"from": "silent_crack", "to": "honest_pivot"},
                "duration": 4.6,
                "ma_pause_sec": 0.6,
                "exposure": "2s",
                "shot_size": "MCU",
                "camera_motion": "zoom_out",
                "atmosphere": "overcast_dusk",
                "speaker": "raka",
                "emotion": "reflective",
                "subtext": "Berhenti menyalahkan keadaan dan mengakui ketakutannya sendiri.",
                "status_shift": "low_to_high",
                "action": "Raka akhirnya melepaskan lipatan tangannya, menatap lurus ke depan, lalu menarik napas pendek sebelum bicara jujur.",
                "dialogue": "Bukan aku nggak peduli. Aku cuma takut kalau jujur sekarang, semuanya malah jadi makin ribet dari sebelumnya.",
                "bgm_cue": "normal",
                "audio_cut": "hard",
                "transition_out": "cut",
                "sfx_cues": [],
                "blocking": {
                    "location": "cafe_window",
                    "time_of_day": "dusk",
                    "proxemics": "personal",
                    "foreground_barrier": False,
                    "actors": [
                        {"character_id": "raka", "x": 0.45, "y": 0.63, "scale": 1.12, "facing": "right", "pose": "lean_forward", "expression": "reflective", "slide_in": "none", "eye_dart_dir": "right"}
                    ],
                },
                "visual_ui": {},
            },
            {
                "scene": "Act 4 - Bookend Penutup",
                "beat_type": "bookend_close",
                "value_shift": {"from": "honest_pivot", "to": "grounded_relief"},
                "duration": 4.6,
                "ma_pause_sec": 1.4,
                "exposure": "moving_hold",
                "shot_size": "LS",
                "camera_motion": "zoom_out",
                "atmosphere": "overcast_dusk",
                "speaker": "raka",
                "emotion": "relieved",
                "subtext": "Masalah belum otomatis beres, tetapi beban menyembunyikannya sudah selesai.",
                "status_shift": "neutral",
                "action": "Kembali ke ruang yang sama dengan cahaya lebih hangat di jendela. Raka membereskan catatan di meja dengan gerak tenang.",
                "dialogue": "Besok urusannya tetap harus diberesin satu-satu. Bedanya, kali ini nggak perlu lagi pura-pura kuat sendirian.",
                "bgm_cue": "fade_out",
                "audio_cut": "l_cut",
                "transition_out": "fade",
                "sfx_cues": [],
                "blocking": {
                    "location": "kos_room_night",
                    "time_of_day": "morning",
                    "proxemics": "personal",
                    "foreground_barrier": False,
                    "actors": [
                        {"character_id": "raka", "x": 0.50, "y": 0.64, "scale": 0.94, "facing": "right", "pose": "idle_stand", "expression": "relieved", "slide_in": "none", "eye_dart_dir": "right"}
                    ],
                },
                "visual_ui": {},
            },
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Grounded Teen–Adult Storyboard v2 Generator")
    parser.add_argument("--project", default=None, help="Optional project_id")
    parser.add_argument("--topic", default=None, help="Optional story topic/title")
    parser.add_argument("--sheet", default=None, help="Optional relative path inside frame-to-frame/ to a composite sheet")
    parser.add_argument("--aspect", default="16:9", choices=["16:9", "9:16"], help="Output aspect ratio (default 16:9 HD)")
    parser.add_argument("--fps", type=int, default=STUDIO_FPS_DEFAULT, help="Target FPS (default 24 cinema standard)")
    parser.add_argument("--tts-engine", default=None, choices=["chatterbox_id", "edge-tts", "macos_say", "none"])
    args = parser.parse_args()

    if args.topic:
        base_id = args.project or slugify(args.topic)
        pid = args.project or pick_unique_project_id(base_id)
        story = build_topic_story(args.topic, pid)
    else:
        projects_dir = STORYBOARD_ROOT / "projects"
        chosen = next((s for s in GROUNDED_STORY_CATALOG if not (projects_dir / s["project_id"]).exists()), None)
        if chosen is None:
            chosen = GROUNDED_STORY_CATALOG[0]
        pid = args.project or pick_unique_project_id(chosen["project_id"])
        story = {**chosen, "project_id": pid}

    proj_dir = STORYBOARD_ROOT / "projects" / pid
    ref_wav = STORYBOARD_ROOT / "assets" / "audio" / "taro_ref.wav"
    engine = args.tts_engine or ("chatterbox_id" if ref_wav.exists() else "edge-tts")

    audio_cfg: dict = {
        "tts_engine": engine,
        "voice": "id-ID-ArdiNeural",
        "pitch": "-2Hz",
        "rate": "-4%",
        "voice_profiles": {
            "narrator_intimate": {"tts_engine": engine, "voice": "id-ID-ArdiNeural", "pitch": "-2Hz", "rate": "-4%"},
            "friend_calm": {"tts_engine": engine, "voice": "id-ID-ArdiNeural", "pitch": "+2Hz", "rate": "+2%"},
        },
        "ambient_bed": story.get("ambient_bed", "room_fan"),
        "ambient_gain_db": -26,
        "bgm_mood": story.get("bgm_mood", "grounded_lofi"),
        "ducking": True,
        "target_lufs": -14,
    }
    if engine == "chatterbox_id" and ref_wav.exists():
        audio_cfg["chatterbox_ref_wav"] = "assets/audio/taro_ref.wav"
        audio_cfg["voice_profiles"]["narrator_intimate"]["chatterbox_ref_wav"] = "assets/audio/taro_ref.wav"
        audio_cfg["voice_profiles"]["friend_calm"]["chatterbox_ref_wav"] = "assets/audio/taro_ref.wav"

    res = {"width": 1920, "height": 1080} if args.aspect == "16:9" else {"width": 1080, "height": 1920}

    shots_out = []
    cur_t = 0.0
    for idx, raw_s in enumerate(story["shots"], start=1):
        dur = float(raw_s["duration"])
        shot_entry = {
            "shot_id": f"shot_{idx:02d}",
            **raw_s,
            "start_sec": round(cur_t, 2),
            "end_sec": round(cur_t + dur, 2),
            "duration": dur,
            "zoom_intensity": float(raw_s.get("zoom_intensity", 1.08)),
        }
        if not args.sheet:
            shot_entry["image_path"] = f"projects/{pid}/panels/shot_{idx:02d}.png"
        shots_out.append(shot_entry)
        cur_t += dur

    sb_data = {
        "schema_version": "2.0",
        "project_id": pid,
        "title": story["title"],
        "audience": "teen_adult",
        "narrative_architecture": story.get("narrative_architecture", "hybrid"),
        "fps": args.fps,
        "aspect_ratio": args.aspect,
        "resolution": res,
        "export": {
            "overscan_pct": 0.12,
            "color_space": "bt709",
            "master_prores": False,
            "delivery_h264": True,
        },
        "story_bible": story["story_bible"],
        "color_script": story["color_script"],
        "atmosphere": story.get("atmosphere", "subtle_grain"),
        "transition": {"type": "none", "duration": 0.0},
        "audio": audio_cfg,
        "subtitles": {"enabled": True, "burn_in": False, "style": "keyword_callout"},
        "characters": story["characters"],
        "shots": shots_out,
    }
    if args.sheet:
        sb_data["source_sheet"] = args.sheet

    errors = validate_storyboard_data(sb_data)
    if errors:
        for err in errors:
            logger.error(err)
        return 1

    audit = audit_grounded_story(sb_data)
    write_json(proj_dir / "story_audit.json", audit)
    if not audit["passed"]:
        logger.error("Story audit FAILED (score=%d): %s", audit["score"], audit["issues"])
        return 1
    logger.info("Story audit PASSED (score=%d/100, warnings=%d)", audit["score"], len(audit["warnings"]))

    sb_path = proj_dir / "storyboard.json"
    write_json(sb_path, sb_data)
    logger.info("Created Grounded Storyboard v2 '%s' (%s, %dx%d @ %dfps) -> %s",
                story["title"], pid, res["width"], res["height"], args.fps, sb_path)

    print(pid)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
