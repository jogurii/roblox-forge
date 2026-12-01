# Audio workflow: a matching, original sound set

Goal: every sound in the game sounds like it came from one place, and the owner has heard and picked each one.
The failure this prevents: clips from a dozen store authors and an older build, each "fine", none belonging together.

## 1. Palette and key (before any sound is made)
Write a short sound brief and get the owner's yes:
- **Material family** (e.g. toy-brick: hard plastic clicks/snaps/rattles; fantasy: wood, cloth, chimes).
- **Melodic instrument family** for anything with pitch (marimba, kalimba, glockenspiel, chiptune...) and **one key/scale**
  (e.g. C major pentatonic) so UI, rewards, jingles and music agree.
- **Signature motif** (3-5 notes) reused by the reward jingle, level-up and the start of each music track.
- **Creature voices**: per species one line (size, mood, syllable: "shy high mip", "two bright yips").
- **SoundGroups** and starting volumes (UI, Rewards, Creatures, Ambience, Music).

## 2. Sources, in order, licence recorded per file
| Source | Licence | Use |
|---|---|---|
| Owner's own recordings | owner's | best for a signature material (phone recording of real bricks, etc.) |
| Code synth (`sfx-batch` presets, tier 1) | ours | UI, pickups, anything that must sit in the key |
| CC0 packs: [Kenney audio](https://kenney.nl/assets?q=audio) (Interface Sounds, UI Audio, Impact Sounds), OpenGameArt CC0 (e.g. its LEGO brick sounds pack), Freesound with the CC0 filter | CC0 | raw material; layer/pitch it into the palette |
| Stable Audio Open (local, `--mode tier2`) | Stability AI Community Licence: commercial OK under USD 1M yearly revenue; gated download, owner accepts the terms | AI takes and raw layers (trained largely on Freesound, so closer to game SFX than AudioGen) |
| Sonniss GDC bundles (free, sonniss.com/gameaudiogdc) | royalty-free, commercial use in games, no attribution; no selling/redistributing the sounds as sounds (even edited), no AI training | pro-quality raw layers; upload only as private assets inside your own game, designed into your own sounds; ask Sonniss if unsure |
| Roblox Creator Store audio | per asset; may be moderated away | placeholder only unless the owner picks it |
Never: another game's sounds, recognisable franchise sounds or melodies, CC-BY-NC/ND material in a monetised game.
Keep `assets/sfx/credits.json` (file -> source, author, licence, URL).

## 3. Make takes, clean them, let the owner listen
1. Write a jobs file: `[{"name": "ui_click", "kind": "ui", "prompt": "..."} , {"name": "coin", "kind": "pickup", "preset": "coin"}]`.
   `kind` (ui, hit, pickup, cry, whoosh, jingle, ambience, music, other) caps the cleaned length (a UI click must not be 1 s).
2. `python <skill-dir>/scripts/forge_cli.py sfx-batch jobs.json assets/sfx/audition-<date> --takes 3 --mode tier2`
   - The AI model loads once for the whole list (single `sfx` calls reload it every time). First ever use downloads the weights.
   - Every take is trimmed, faded and normalised to -1 dBFS peak; silent and clipped takes are flagged (AI models give a
     near-silent take now and then: AudioGen did about 1 in 9 in testing).
   - Writes `batch_report.json` and `index.html`: the owner plays each take, marks Keep / Maybe / No with notes, and copies
     the picks back. `sfx-audition <folder>` rebuilds the page for any folder of audio (e.g. downloaded CC0 packs).
3. Know each tool's character (owner listening test, 2026-12-01): AudioGen is trained on real-world recordings and
   sounds **realistic** even when asked for "cartoon"; the tier-1 presets are bare oscillators and sound **synthetic/"AI"**.
   Neither gives a cartoony, polished, satisfying game sound on its own. For that style, layer sounds (step 3b) and
   get a reference from the owner first.
   **3b. Layering (how polished cartoon SFX are built):** short transient (click/tap) + tonal body (pop, boing, pluck,
   in the project key) + sweetener (sparkle, chime, whoosh tail) + optional sub thump; tight envelopes, slight pitch-up,
   gentle saturation, no room tone. Source each layer from good recordings (CC0 or licensed packs), not raw AI output.
4. Prompt tips (AI takes): name the material and the mic ("hard plastic", "close microphone, dry, no room echo"), one event per
   prompt, short durations (1-1.5 s) for one-shots. AI SFX models are weak at melodic notes and music: use a synth or recorded instrument for those.
5. Iterate on what the owner marked Maybe; never move a take into the game the owner hasn't marked Keep.

## 4. Into the game
Upload only picked files, after the owner OKs the upload (`forge_cli.py upload`), record ids in one registry
(e.g. a `Sfx` module), and keep the licence/credit line next to each id. Add +-5 % pitch variance and repeat throttles
in code (`roblox-audio`).

## Backlog (known gaps, 2026-12-01)
- AudioGen was removed (2026-12-01): non-commercial weights and a realistic sound the owner rejected.
- Synth "sound kits": toy-brick (modal plastic clack/snap), mallet instruments tuned to a key, motif/jingle renderer from notes,
  simple creature-voice (formant) synth from a personality line. Current tier-1 presets are generic arcade beeps.
- CC0 fetcher: download Kenney/OpenGameArt/Freesound-CC0 packs into an audition folder with credits.json filled in.
- Music: no local music model yet; options are a synth loop from the motif, a licensed music service, or a composer.
