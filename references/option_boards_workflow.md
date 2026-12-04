# Option boards and pick pages

The owner picks every creative detail from a visual, not from words. Use this for any look, motion, speed,
layout, background, button feel or sound choice, however small. Learned on a real project (2026-12-04).

## Steps
1. **Checklist first.** List every small decision in the topic: what it is, what the game does now, the
   options. Anything already changed without asking goes on the list as "confirm or undo".
2. **One board per topic, every option live.** An HTML page; each option is a card with a code (A1, A2...)
   drawn in the real context (same menu, same sample rows, real icons and creatures), at the real speed
   and the real frame step (e.g. drift = 1 px every 2 frames). Show "now in game" and the approved value
   next to the new ones. Always add "None of these" and a comment box.
3. **Split into layers, then mix.** Never one big combined option. One question per layer (A. how the
   creature peeks, B. Shop scene, C. Yard scene...). A live "Your mix so far" row at the top redraws every
   menu with all current picks, and each card is drawn with the other picks applied. If the owner asks for
   their own mix (e.g. "fence behind: fence - coins - creatures - grass"), add it as a new card and show it
   before building.
4. **Never ask twice.** Read the saved picks first. A picked value shows as "(your pick)", not as a question.
5. **Pick inside the page, with a fallback.** Buttons "Pick this one" / "None of these", comment boxes, and
   always a "My picks" box: the picks as one line of text, a **Copy** button (clipboard API, then
   `execCommand('copy')`, then select the text + "press Ctrl+C"), picks remembered in `localStorage`.
   The owner pastes the line in chat if the page's own save fails.
6. **Record, then build once.** Write each pick with the date in the project ledger. One build round with
   only picked values; anything unpicked is not built.
7. **Check before handing over.** Serve the page over http (`python -m http.server` through a
   `.claude/launch.json` preview), click every pick button by script, read console errors, look at a frozen
   still of each new option (pause the clock, set the time to a moment when the motion is visible).

## Gotchas
- A board listener that reacts to picks must listen in the **capture** phase: the pick button calls
  `stopPropagation()`.
- The in-app browser opens `file://` pages as a static snapshot without images: use the local server.
- A live claude.ai artifact can't be tested unless the browser pane is signed in to claude.ai. A newly added
  board's picks once never reached the saved state while older boards worked (cause unknown): the Copy box
  is why picks were not lost.
- Say speeds plainly (per axis or total, px/s and the frame step). Labelled A/B video clips confused the
  owner ("both fast"); live side-by-side cards at real speed did not.
- Background motifs stay faint so the rows on top are easy to read.

## Kit
`scripts/pick_page/`: `bridge.js` (inject into each board: adds pick buttons, sends picks to the page),
`template.html` (tabs, comment boxes, "My picks" drawer, save to the artifact db `picks/state`),
`example-mix-board.html` (layered mix board with the live mix row and the Copy box). Build: for each board,
insert `<script data-board="bN">` + bridge.js before `</body>`, list the boards in `TABS`, replace
`__CHECKLIST__` with the checklist JSON (`{"items":[]}` if none), publish the folder
with `publish_files`. Read saved picks with the artifact `db_get` tool, path `picks/state`, field `summary`.
