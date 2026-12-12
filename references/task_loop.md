# Task loop: one task at a time, first-try owner approval

The aim is that each task passes the owner's gate on the first try. Whole games don't come out in one shot,
because the owner's taste is a gate. Measure it: log "gate passed first try: yes/no" per task in the ledger.

## Files every game project keeps
| File | What it holds | Who writes it |
|---|---|---|
| Design spec | What the game is, numbers, rules. Owner-approved. | Controller, owner approves |
| Plan | Numbered tasks, each with an owner gate and "done means" | Controller |
| **Approved register** | Every creative pick: item, approved file path (mock, render, sound), date, notes | Controller, after each owner pick |
| **Ledger** (`progress.md`) | One line per step and per ruling ("Ruling (Task N): ..."), so later tasks never re-ask | Controller only |
| Handoff | Where we are, the resume point, gotchas | Controller only |
| Implementer contract | Rules every helper follows (below) | Controller |

## The loop
1. **Brief.** Copy the plan section verbatim into `task-N-brief.md`. Add the approved-register rows this task
   touches, with file paths, and the rulings that apply. A brief that points only at spec text gets spec-text
   results: name the approved files.
2. **Checkpoint before.** Save the place, extract sources (`scripts/rbxl_sources.py`, or git/Rojo when the project
   has them) and copy them to `snap-base-N/`.
3. **Implement** (helper on a mid-tier model). It saves and snapshots after each sub-step, so a stop loses little.
4. **Evidence** (the helper looks at every image itself before reporting):
   - Unit suite in Play.
   - The feature driven in Play like a player.
   - For UI or art: a **side-by-side of new vs approved reference**, and the device matrix (below).
   - Its static checks (`ui_placeholder_lint.py`, `ForgeLayoutCheck`).
5. **Review** (fresh helper) from a `diff -ruN snap-base-N snap-head-N` package, the brief, and the report.
   Fix loop until clean.
6. **Owner gate.** Show screenshots or a short video and say plainly what was not verified. Never say "it
   matches" without the side-by-side.
7. **Ledger line**, handoff update, register update with any new picks.

## Implementer contract (template)
- Work only in the named test place; never the live place.
- Follow the brief; anything unclear or conflicting: stop and ask the controller, don't guess.
- Never edit the handoff, ledger, AGENTS/CLAUDE files or the register: the controller owns them. A helper once
  wiped a handoff file.
- Save and snapshot after each sub-step.
- Report: what changed (files), evidence table (item | how checked | result), what was NOT verified.
- No placeholder data in shipped UI (fixed timers, counts, "!"): live data or hidden.

## Decide before you build (Phase 1b checklist)
Get these approved before code; each one we skipped cost a rejected round:
- **Approved register** filled for this milestone's look (UI mock, models, sounds).
- **Layout per device**, measured from real Roblox UI: `GuiService.TopbarInset` (Roblox buttons sit left of it,
  free space in the row is usable), `ScreenInsets = CoreUISafeInsets`, touch jump button and stick from
  `PlayerGui.TouchGui`. A mock gives style and motion, not layout.
- **Device matrix**: phones 667x375, 740x360, 800x360, 844x390, 896x414, 932x430 (notch on either side),
  tablets 1024x768, 1180x820, 1366x1024, desktop 1280x720 and 1920x1080, console 1280x720.
- **Interaction states**: every interactive element x (hover, focus, press, release, idle, attention, disabled) x
  (mouse, touch, gamepad). Selection highlights follow the whole silhouette (studs, tabs, badges).
- **Icon and image pipeline**: real icons rendered at high resolution with smooth edges, upload OK asked
  early. Emoji or live 3D stand-ins are placeholders on the replace list. On phones, prefer pre-rendered images
  plus a flipbook over many `ViewportFrame`s.
- **Economy table**: time to first upgrade, to a full base, to each tier, from the real formulas
  (`roblox-simulator-economy`). Show the owner before building.
- **Fair rules**: what a roll shows is what the player gets; refuse or refund before spending; the server decides.

## Studio and MCP gotchas
- Long calls drop: run a unit suite in `task.spawn`, write the result to a `workspace` attribute, then poll it.
- Right after Play starts the server may report "Target is not reachable": retry.
- Studio captures don't draw the Roblox top bar: judge top-bar layout from measured insets or the Device Simulator.
- `video_capture` mp4s carry an extra cover stream: read frames with `ffmpeg -map 0:v:0`.
- Edit-mode `require` can return stale modules after edits: check in Play, or rebuild in Edit from a fresh
  `:Clone()` of the module folder (require the clone, then destroy it). Tests that require shared modules
  can still fail falsely in Edit; trust the Play run.
- A `--` comment inside a one-line table (`{ a, b, -- note ... }`) swallows the rest of the line, the module
  fails to load and a generator stops half-way (it happened twice). Put comments on their own line, and
  keep a test that clones the build folder and `require`s every ModuleScript.
- `script_grep` / `script_read` may return nothing while Play runs: stop Play first. `screen_capture` with
  a camera position works in Edit mode too.
- Before switching to another AI or model, save the place and make a checkpoint folder (place file, handoff
  notes, ledger, code snapshot as text, README with restore steps), and note it in the handoff.
- Client scripts can't touch `MaterialService` variants ("lacking capability Plugin").
- A line starting with `(` right after a call or `{}` is "ambiguous syntax" and stops the whole script.
- Studio renders slowly when unfocused; captures time out if Studio is minimized.
