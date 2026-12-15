# Storytime Animation Blueprint (Forensic Study of `storyboard/referensi/`)

Derived from frame-by-frame, cut-rhythm, and audio analysis of `Game Dinosaurus.mp4` (`23m42s`, `30fps`) and `Script_naskah.txt`.

## 1. Cut Rhythm & Pacing
- **Average scene length:** `~4.4s` (41 major cuts in first 180s).
- **Punchline / reaction cuts:** `0.8s – 1.7s` (hard cuts on comedic beats or sudden reveals).
- **Storytelling holds:** `6s – 9s`, broken up internally every `1.0s – 1.8s` by pose toggles, translucent visual metaphors, or camera shifts so the screen is never static.
- **Audio loudness:** `mean_volume ≈ -18 dB`, `max_volume ≈ -0.3 dB` (conversational, expressive intonation, comedic pauses).

## 2. Character Design & Limited Animation Craft
- **Simple, iconic cel-shaded mascot:** Clean geometric silhouette + thick dark outlines (`3–5px`) + distinct signature accessory (e.g., purple wizard hat) for instant readability.
- **Expression Bank over high-FPS morphing:** Instead of 30fps realistic lip-sync, use **bold, unmistakable expression swaps** (`normal`, `smug/evil >_<`, `exhausted/veined eyes`, `angry/veins + clenched fist`, `scribble-eye confusion`, `happy`).
- **Fast Pose-to-Pose Toggles:** 2–3 crisp hand/body poses (*typing/idle*, *pointing*, *holding prop/lantern*, *clenched fist*) snapping sharply on vocal emphasis (`~0.25s`).

## 3. Cinematic Tricks That Make 2D Feel Alive
1. **Color-Grade & Framing Contrast (Comedy/Drama):**
   - Drain saturation to grayscale + add diagonal rain + slow zoom-in on a deadpan close-up → **hard cut** back to bright saturated wide shot with an exaggerated reaction face.
2. **Translucent Visual Metaphor Overlays:**
   - Fade calendars, maps, icons, or memory silhouettes at `30–55%` opacity over the character while narrating time passing or plans.
3. **Elemental FX Overlays:**
   - Composite animated fire, smoke, embers, rain streaks, or speedlines directly over 2D scenes during climaxes and tragic beats.
4. **Hybrid Mixed-Media & Tactical Maps:**
   - Mix clean cel-shaded 2D backgrounds, top-down 2D tactical/story maps with moving icons, and crisp cutout props/cards.
5. **Typography Discipline:**
   - **No bulky dark subtitle box** covering the bottom 20% of the frame. Use **bold white-with-thick-outline keyword callouts** only on key titles/punchlines.

## 4. Deep Quantitative & Staging Specs (Round 2 Forensic Study)
- **Narration Speed & Audio Bed:** `169.7 WPM` (`4,022 words` / `23.71 min`) with **zero dead air (`0` silences `> 0.35s` in first 3 min)** — continuous subtle BGM + SFX bridges every breath pause.
- **Multi-Character Differentiation System:**
  - Reuse one simple, high-appeal rounded mascot body for all cast members; differentiate instantly via **one signature color + hair/hat silhouette** (e.g., purple wizard hat vs green hair vs cyan spiky hair).
  - Animate group shots with minimal, high-charm micro-motions: simple face swaps (`^w^` / `•o•` / `•w•`), floating emotion icons (`♥`, anger veins, sweat drops), subtle breathing bob, and flickering background props (e.g., wall torch).
- **Color Palette & Background Style:**
  - Use **bright, airy, pastel-vibrant cel-shaded backgrounds** (soft teal water, warm wood, clean sky, colored shadows) with crisp dark outlines — avoid muddy dark/black backgrounds unless intentionally contrasting for drama.
- **Slide-In Character Blocking & Visual Shorthand:**
  - Slide characters in from screen edges (`right -> center`) to react to the foreground subject rather than popping in abruptly.
  - Use **visual shorthand UI** instead of long subtitles: speech bubbles with icons (`[bullet] = 0`), red directional arrows (`←`), dashed range circles, HP bars, and translucent Wikipedia/fact cards (`1.5–2s` fade) when introducing a concept.
