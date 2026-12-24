# Audio workflow: a matching, original sound set

Goal: every sound in the game sounds like it came from one place, and the owner has heard and picked each one.
The failure this prevents: clips from a dozen store authors and an older build, each "fine", none belonging together.

## 1. Palette and key (before any sound is made)
Measure the owner's reference games first: `forge_cli.py sfx-reference clip.mp4 assets/sfx/reference/<game>` gives
length, brightness and low/high energy targets plus event snippets (gameplay audio has music/voice mixed in: rough numbers).
Write a short sound brief and get the owner's yes:
- **Material family** (e.g. toy-brick: hard plastic clicks/snaps/rattles; fantasy: wood, cloth, chimes).
- **Melodic instrument family** for anything with pitch (marimba, kalimba, glockenspiel, chiptune...) and **one key/scale**
  (e.g. C major pentatonic) so UI, rewards, jingles and music agree.
- **Signature motif** (3-5 notes) reused by the reward jingle, level-up and the start of each music track.
- **Creature voices**: per species one line (size, mood, syllable: "shy high mip", "two bright yips").
- **Audio API buses** (one `AudioFader` each: UI, Rewards, Creatures, Ambience, Music) and their starting volumes;
  wiring in `production_systems.md` §5. Not `SoundGroup`, which Roblox discourages for new work.

## 2. Sources, in order, licence recorded per file
| Source | Licence | Use |
|---|---|---|
| Owner's own recordings | owner's | best for a signature material (phone recording of real bricks, etc.) |
| Code synth (`sfx-batch` presets, tier 1) | ours | UI, pickups, anything that must sit in the key |
| CC0 packs: [Kenney audio](https://kenney.nl/assets?q=audio) (Interface Sounds, UI Audio, Impact Sounds), OpenGameArt CC0 (e.g. its LEGO brick sounds pack), Freesound with the CC0 filter | CC0 | raw material; layer/pitch it into the palette |
| Stable Audio 3 Medium (this PC, `--mode tier2`, `local-ai-forge` skill) | Stability AI Community Licence: commercial OK under USD 1M yearly revenue | AI takes and raw layers; stereo, 1 to 3 s per sound |
| MOSS-SoundEffect v2 (Colab GPU, `--mode colab`, `local-ai-forge` skill) | Apache 2.0, commercial OK | AI takes when the owner wants the stronger model; mono, about 29 s per sound; never runs locally |
| Sonniss GDC bundles (free, sonniss.com/gameaudiogdc) | royalty-free, commercial use in games, no attribution; no selling/redistributing the sounds as sounds (even edited), no AI training | pro-quality raw layers; upload only as private assets inside your own game, designed into your own sounds; ask Sonniss if unsure |
| Roblox Creator Store audio | per asset; may be moderated away | placeholder only unless the owner picks it |
Never: another game's sounds, recognisable franchise sounds or melodies, CC-BY-NC/ND material in a monetised game.
Keep `assets/sfx/credits.json` (file -> source, author, licence, URL).
Local libraries: unzip outside cloud-synced folders, then `sfx-library index <root>` and `sfx-library pick <root> <out> <words...>`
to hear candidates. **Check already-indexed local libraries first** (e.g. `<AI_DIR>/libraries` with single-word queries like `pop`, `wood`, `whoosh`, `ui`) and blend them with `sfx-layer` before running slow GPU AI SFX generation: studio library hits layered via `sfx-layer` are faster and cleaner for stylized/cartoon game sounds. Pass the parent folder that holds `_kinearc_sfx_index.json` as `<root>`. Note: a Sonniss GDC year is a *sampler* (2026: 347 files, 3-4 per supplier pack), so expect a handful of
sounds per style; older years (2015-2024) add more under their own licence version.

## 3. Make takes, clean them, let the owner listen
1. Write a jobs file: `[{"name": "ui_click", "kind": "ui", "prompt": "..."} , {"name": "coin", "kind": "pickup", "preset": "coin"}]`.
   `kind` (ui, hit, pickup, cry, whoosh, jingle, ambience, music, other) caps the cleaned length (a UI click must not be 1 s).
2. `python <skill-dir>/scripts/forge_cli.py sfx-batch jobs.json assets/sfx/audition-<date> --takes 3 --mode tier2`
   - The AI model loads once for the whole list (single `sfx` calls reload it every time). First ever use downloads the weights.
   - Every take is trimmed, faded and normalised to -1 dBFS peak; silent and clipped takes are flagged (AI models give a
     near-silent take now and then: AudioGen did about 1 in 9 in testing).
   - Writes `batch_report.json` and `index.html`: the owner plays each take, marks Keep / Maybe / No with notes, and copies
     the picks back. `sfx-audition <folder>` rebuilds the page for any folder of audio (e.g. downloaded CC0 packs).
3. Know each tool's character (from listening tests): raw AI takes from models trained on real-world recordings sound
   **realistic** even when asked for "cartoon"; the tier-1 presets are bare oscillators and sound **synthetic/"AI"**.
   Neither gives a cartoony, polished, satisfying game sound on its own. For that style, layer sounds (step 3b) and
   get a reference from the owner first.
   **3b. Layering (how polished cartoon SFX are built):** short transient (click/tap) + tonal body (pop, boing, pluck,
   in the project key) + sweetener (sparkle, chime, whoosh tail) + optional sub thump; tight envelopes, slight pitch-up,
   gentle saturation, no room tone. Source each layer from good recordings (CC0 or licensed packs), not raw AI output.
4. Prompt tips (AI takes): name the material and the mic ("hard plastic", "close microphone, dry, no room echo"), one event per
   prompt, short durations (1-1.5 s) for one-shots. AI SFX models are weak at melodic notes and music: use a synth or recorded instrument for those.
5. Iterate on what the owner marked Maybe; never move a take into the game the owner hasn't marked Keep.

## 3c. Sound board (choose one sound per game moment)
List the game's sound moments (button click, panel open/close, currency tick, throw, impact, success, rare reward, fail,
level up, creature cries, ambience). For each, gather 4-8 finalists from the takes and library picks the owner liked, add
1-2 blends (`sfx-layer` recipes: e.g. library boing + AI sparkle at +90 ms + synth thump at -9 dB), and run
`sfx-board board.json out_dir`. Everything on the board is loudness-matched, so the owner judges character, not volume.
Owners often keep several per moment: treat those as a **variation pool** (play a random member each time; ~3-5 per
frequent moment). Many keeps on one UI moment usually means roles: split them by character (short bright ticks for small
frequent taps, rounder pops for main buttons, a heavier snap for confirm, a double click for toggles) and confirm with the owner.
**Chain previews:** play linked moments in game order as one file with `sfx-layer` (layers with `offset_ms`, kind `ambience`),
e.g. throw 0 ms -> shake beats at 600/1200/1800 ms with pitch 1.0/1.06/1.12 -> success 2500 -> jingle 2900 -> cry 3500.
Save picks (file, source, recipe, licence) as `palette-vN.json`; it is the reference for every later sound.
Ultra-short clicks (< 50 ms) read lower on the 50 ms loudness window: that is expected, judge them by ear.

## 3d. Ambience and music
- Ambience beds: long field recordings from a library (e.g. Sonniss nature exteriors) or Stable Audio 3 takes (up to 120 s),
  cut to 20-30 s seamless loops with `sfx-loop src out --length 30 --xfade 2 --preview`; aim for `seam_jump` < ~3.
  One bed per area (hub, each route), plus a night variant if the game has day/night.
- Music: `forge_cli.py music jobs.json out` (ACE Music, instrumental, through the `local-ai-forge` skill; commercial use up to USD 500k yearly revenue, with an "ACE Music" link in the product).
  `--where pc` needs 8 GB VRAM, `--where colab` uses the full-precision model. If one fails, ask the owner before using the other.
  Caption = style, instruments, mood (+ bpm/key fields); never name another game, franchise or composer.
  - **The 2-3 Instrument Rule (critical for AI music):** Never cram 5-7 instruments into one prompt — the model layers them all at once and sounds cluttered/random. Pick **2-3 instruments with distinct roles** (1 lead melody + 1 steady chord/pluck bed + optional light pulse), match BPM strictly to gameplay pace (e.g. `75-90 BPM` for chill/cozy puzzle games, not `110+`), and explicitly exclude unwanted instruments (`no guitar, no ukulele, no busy percussion`) when targeting traditional or regional styles so the model does not drift into generic pop.
  - Always listen to generated takes yourself (and let the owner audition) before wiring into the game; check both musical fit and loop seam.
  - Skip the intro and loop on whole bars: `sfx-loop take.wav loop.wav --bpm 112 --bars 16 --start <4 bars> --preview`; `sfx-loop` searches for the real
    tempo and the best seam (an AI track drifted 136 -> 135.06 BPM in testing: a fixed cut stumbled). Still judge by ear.
- Music for long sessions: 30 s loops repeat ~100x an hour. Prefer 2-3 min tracks with A/B sections looped at 60-120 s,
  a music volume slider/mute in Settings, and calm vs energetic variants per area. Reuse the game's signature motif across tracks.
- Overworld feel (a common owner wish): music carries the mood; ambience is a quiet stylized layer (soft bed + sparse cute
  one-shot chirps scattered in code), not a dense realistic field recording.

## 3e. NPC voices
- In listening tests, realistic TTS voices did not fit a toy/cartoon game; aim for toony / animated-film voices, or babble only.
- Everyday chatter: `voice-babble` (vowel blips, one pitch per character). Cozy, never tiring, needs no translation.
- Story cutscenes: `voice-lines` with Chatterbox. Chatterbox alone sounds like a real adult; pitch-shifting afterwards
  sounds processed. What worked: make a toony reference clip once (`voice-toonify` on a Chatterbox take), then let
  Chatterbox re-perform every line in that reference voice (expressiveness ~0.9). Best of all: a consenting voice
  actor's 10-20 s cartoon-voice recording as the reference.
- Keep a `characters.json` per project (f0/speed for babble, voice_ref/exaggeration for lines) so voices stay consistent.
- Licences: Chatterbox MIT (outputs carry an inaudible Perth AI watermark, keep it). F5-TTS weights are non-commercial.
  Never clone a real person's voice without consent; avoid models trained on voice actors. Roblox's built-in
  AudioTextToSpeech (10 preset voices, 300 chars) is a free fallback with no uploads.

## 4. Into the game
Upload only picked files, after the owner OKs the upload (`forge_cli.py upload`), record ids in one registry
(e.g. a `Sfx` module), and keep the licence/credit line next to each id. Add +-5 % pitch variance and repeat throttles
in code (`roblox-audio`).
- **Layered one-shots on the Audio API:** for a click or catch, three `AudioPlayer` stems (transient, body, short
  tail) into one shared `AudioEqualizer` (cut muddy 300 to 500 Hz) and one `AudioPitchShifter` with a random
  0.96 to 1.04 per trigger, then an `AudioFader`. World sounds go out through an `AudioEmitter`; turn on
  `SoundService.AcousticSimulationEnabled` for occlusion, diffraction and reverb from the map. Keep UI and reward
  chimes in one key with tails of 250 ms or less.
- **Smooth BGM entry & 3-mode mix balance:** Never jump-start continuous `-15 LUFS` BGM at full volume mid-beat on first tap. Fade in over `1.5-2.0 s` (ideally with a low-pass sweep opening from `~400 Hz -> 18 kHz` bridged by a short welcome chime). Drop BGM roughly `-6 dB` when transitioning from Title/Main Menu into active Gameplay so short `150 ms` SFX (drop, bounce, merge, click) stay crisp in front, and mellow BGM further inside Pause/modal menus.

## Backlog (known gaps)
- AudioGen was removed: non-commercial weights, and its output sounds like real-world recordings.
- (done) `sfx-layer` / `sfx-board` for blends and per-moment boards.
- Synth "sound kits": toy-brick (modal plastic clack/snap), mallet instruments tuned to a key, motif/jingle renderer from notes,
  simple creature-voice (formant) synth from a personality line. Current tier-1 presets are generic arcade beeps.
- CC0 fetcher: download Kenney/OpenGameArt/Freesound-CC0 packs into an audition folder with credits.json filled in.
