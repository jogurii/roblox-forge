# Audio workflow: a matching, original sound set and soundtrack

Goal: every sound and music track in the game shares one world, one key, and one signature motif, and the owner has heard and picked each one.
The failure this prevents: clips from a dozen store authors and mismatched AI takes, each "fine" alone, none belonging together.

## 1. Palette, key, and motif (before any sound is made)
Measure the owner's reference games first: `forge_cli.py sfx-reference clip.mp4 assets/sfx/reference/<game>` gives length, brightness, and low/high energy targets plus event snippets (gameplay audio has music/voice mixed in: rough numbers).
Write a short sound brief and get the owner's yes:
- **Material family** (e.g. toy-brick: hard plastic clicks/snaps/rattles; fantasy: wood, cloth, chimes).
- **Melodic instrument family** (marimba, kalimba, pluck, synth bell, chiptune) and **one key/scale** (e.g. C major pentatonic) so UI, rewards, jingles, and BGM agree.
- **Signature motif** (3-5 notes) reused by the reward jingle, level-up, and the start of each area's BGM.
- **Creature voices**: per species one line (size, mood, syllable: "shy high mip", "two bright yips").
- **Audio API buses** (one `AudioFader` each: `Music`, `SFX`, `UI`, `Ambience`, plus an `AudioEqualizer` on `Music` for real-time mid carving; wiring in `production_systems.md` §5).

## 2. Audio Sourcing Ladder (licence recorded per file)
Pick the rung that fits the sound role and record every file's source, author, licence, and URL in `assets/sfx/credits.json`:

| Rung / Source | Licence | Best used for |
|---|---|---|
| **1. VST3 (`Surge XT`) + `pedalboard` + audited dry one-shots** | Open-source VST3 + your own score (no commercial revenue cap or AI credit line) | **Primary for BGM, signature motifs, UI taps, pickups, combos, jingles, and level-ups.** Locks 100% to key/scale and exact BPM for clean loops, with optional multi-track `.mid` export to REAPER/Ableton/Logic. On Windows, point `pedalboard.load_plugin()` to the inner binary (`.../Surge XT.vst3/Contents/x86_64-win/Surge XT.vst3`). |
| **2. Owner recordings & licensed/CC0 libraries** (Sonniss GDC, Kenney, OpenGameArt CC0, Freesound CC0) | Owner's / CC0 / royalty-free (no redistributing raw files; upload private inside your game) | **Primary for physical foley and ambience** (wood, plastic bricks, cloth, water, footsteps, nature beds). Always check indexed local libraries (`sfx-library index <root>`, `sfx-library pick <root> <out> <words...>`) before running GPU AI generation. |
| **3. Local / Colab AI audio** (`local-ai-forge`: `Stable Audio 3 Medium` `--mode tier2`, `MOSS-SoundEffect v2` `--mode colab`, `ACE Music` `forge_cli.py music`) | Stability Community (< USD 1M/yr), Apache 2.0 (MOSS), ACE Music (< USD 500k/yr + credit) | Custom dry physical one-shots (`single, dry, close mic, no reverb`, 1-1.5 s) and fast BGM prototyping. Audit pitched AI one-shots for fundamental MIDI pitch and tonality clarity >= 0.8 before melodic use. Avoid AI laughs, sighs, or shrill chimes. |
| **4. Code synth presets (`sfx --preset`, Tier 1) & Creator Store** | Ours / per store asset (may be moderated) | Greybox placeholders, CPU fallback when VST3 is unavailable, or intentional retro arcade beeps. Never ship store/old-project assets unless the owner explicitly picked them. |

Never use another game's sounds, recognizable franchise melodies, or CC-BY-NC/ND material in a monetized game.

## 3. Build, shape, audition, and sound board
1. **Batch & clean:** Write a jobs file (`[{"name": "ui_click", "kind": "ui", "prompt": "..."}]` where `kind` caps length: `ui` <= 0.35 s, `hit` <= 0.8 s, `pickup` <= 0.9 s) and run `forge_cli.py sfx-batch jobs.json assets/sfx/audition-<date> --takes 3 --mode tier2`. Every take is trimmed, faded, peak-normalized to `-1.0 dBFS`, and flagged for silent/clipped/too-short takes.
2. **Layer and shape for game feel:** Raw AI takes sound realistic while bare oscillators sound synthetic. Polished game SFX combine a short transient (10-14 ms attack punch) + tonal body (in the project key, via VST3 or pitched library hit) + optional sweetener tail (`<= 250 ms` for UI), with muddy `300-500 Hz` gently trimmed and tight envelopes (`sfx-layer` + `pedalboard`).
3. **Sound board & variation pools:** Gather 4-8 finalists per game moment (including `sfx-layer` blends) and run `forge_cli.py sfx-board board.json out_dir` (loudness-matched so the owner judges character, not volume). Keep 3-5 approved takes per frequent action as a **variation pool**, test linked sequences as a **chain preview** (`sfx-layer` with `offset_ms`), and save approved picks to `palette-vN.json`.

## 4. Ambience, music, and NPC voices
- **Ambience beds:** Use Sonniss/CC0 field recordings or Stable Audio 3 takes cut into 20-30 s seamless loops with `sfx-loop src out --length 30 --xfade 2 --preview` (`seam_jump < ~3`). Keep overworld ambience as a quiet stylized bed + sparse code-scattered chirps so music carries the mood.
- **Music (BGM):**
  - **Preferred (custom motif & exact loop):** Render multi-stem BGM via `Surge XT` VST3 + audited dry one-shots + `pedalboard` mastering (`<120 Hz` mono, slow-attack glue compressor `25-32 ms`, `-1.0 dBFS` limiter, and a slightly open `1-3 kHz` mid pocket so gameplay SFX cut through cleanly). Because it is stem-based, creating calm vs intense variants or 2-3 minute A/B tracks that reuse the signature motif is straightforward, and bar-aligned loops have zero tempo drift.
  - **Fast prototyping (AI BGM):** `forge_cli.py music jobs.json out` (`--where pc` needs 8 GB VRAM, `--where colab` uses Colab; ask before switching). Follow the **2-3 Instrument Rule** (1 lead + 1 steady chord/pluck bed + optional light pulse, explicit exclusions like `no busy percussion`), match BPM to gameplay pace (`75-90 BPM` cozy, `110-130 BPM` energetic), and cut loops on true bar lines with `sfx-loop take.wav loop.wav --bpm <B> --bars 16 --start <bars> --preview`.
  - Always include a music volume slider/mute in Settings and avoid short 30 s loops in long-session hubs (target 60-120 s loops or 2-3 min A/B tracks).
- **NPC voices:**
  - Everyday chatter: `voice-babble` (vowel blips, one pitch per character; cozy, never tiring, no translation needed).
  - Story cutscenes: `voice-lines` with `Chatterbox` (MIT, keep inaudible Perth watermark) using a toony reference clip (`voice-toonify` or consenting voice actor's 10-20 s recording; expressiveness ~0.9). Never use F5-TTS (non-commercial) or unconsented voices. Roblox's built-in `AudioTextToSpeech` is a free zero-upload fallback. Store per-character settings in `characters.json`.

## 5. Into Roblox (Audio API & real-time mid carving)
Upload only owner-approved files (`forge_cli.py upload`), record IDs and licence credits in one `Sfx` registry module, and enforce repeat throttles + `+-4%` to `+-5%` pitch variance in code (`roblox-audio`).
- **Layered one-shots on the Audio API:** Wire transient, body, and tail `AudioPlayer` stems through a shared `AudioEqualizer` (trim muddy `300-500 Hz`) and `AudioPitchShifter` (random `0.96-1.04` per trigger) into the `SFX` or `UI` `AudioFader`. Route 3D world sounds through `AudioEmitter` with distance attenuation (`production_systems.md` §5) and enable `SoundService.AcousticSimulationEnabled`.
- **Real-time 3-band mid carving (instead of collapsing bass):** Place an `AudioEqualizer` on the `Music` bus before its `AudioFader`. When reward jingles, level-ups, cutscenes, or key UI moments fire, tween `MidGain` down (`-6` to `-10 dB`) while leaving `LowGain` at `0 dB` so the groove and sub-bass stay intact instead of pumping the whole mix.
- **Smooth BGM transitions:** Fade BGM in over `1.5-2.0 s` on entry (ideally opening a low-pass filter from `~400 Hz -> 18 kHz` bridged by a welcome chime). Drop the `Music` bus `AudioFader` roughly `-6 dB` when moving from Title/Menu into active Gameplay, and soften it further in Pause/modal menus.
