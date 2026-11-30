# Roblox Discovery Thumbnails & In-Game Icon Design Spec

Grounded in live visual audits of top-performing Roblox experiences (top steal, grow, survival and throw-and-collect simulators).

---

## 1. Discovery Packaging (Store Page & Feed CTR)

- **Game Icon (`512×512` PNG, renders down to `~150px` on mobile):**
  - **1 Focal Subject Only:** Oversized hero creature/item or expressive character inside the central **70% safe circle**.
  - **High-Contrast Separation:** Either bright vibrant saturated background (`Sky Blue`, `Sunny Yellow`, `Acid Green`) OR stark dark vignette (`99 Nights` style) — never busy mid-tone noise.
  - **Update Urgency Overlay (Optional):** Bold event countdown (`8 HOURS`) or 2-word hook (`GROWS OFFLINE`) at `>= 14%` icon height with heavy `4–6px` dark outline.
- **Gallery Thumbnails (`1920×1080` 16:9 PNG):**
  - **3-Layer Depth:** Background landmark/atmosphere + giant mid-ground threat or oversized flex asset + expressive foreground avatar (`OMG` / fleeing / flexing).
  - **Visual Curiosity Triggers:** Curved red arrow + `YOU!`, giant outlined `$/s` flex badge (`$89,121/s`), or stark Before/After split-frame contrast.
  - Run raw renders/art through `scripts/forge_cli.py thumbnail` for clean `1920×1080` crop & punchy color grading.

---

## 2. In-Game HUD Icons (`720p / 1080p` Normalized Rules)

Pick **one consistent HUD family** per game:

### Option A: Minimalist Square Icon Rail (Best for Tycoons / Steal / Collection Games)
- **Container Size:** `~54×54px` at `720p` (`~7.5%` viewport height, `1:1` `UIAspectRatioConstraint`, `UICorner ~20%` of height).
- **Background Build:**
  - Utility buttons (`Index`, `Settings`, `Rebirth`): translucent dark slate (`#252A34` @ `0.78` alpha) + crisp `1.5–2px` light/white `UIStroke`.
  - Monetization/Core CTA (`Shop`, `Eggs`, `Boost`): saturated flat/vertical gradient (`#9C3DFF`, `#FF544B`, `#59F22C`) + `2.5–3px` black outer `UIStroke`.
- **Inner Icon Build:** Pure flat white silhouette (`~58–62%` of container width) with `~18–20%` margin all around so edges never crowd the border.
- **Label & Badge:** Small crisp bottom label (`11–12px` bold white + `1.5px` black `UIStroke`), or zero label on right-side quick rails; red circular notification dot (`!`, count) anchored at `Position (1, -4, 0, 4)`.

### Option B: Wide Action Pill Stack (Best for Kid-Friendly Simulators & Action Loops)
- **Container Size:** `~10%` screen width × `~6.4%` screen height (`~125×46px` at `720p`), `UICorner ~10px`, `3px` black `UIStroke`, subtle darker bottom bevel shadow.
- **Build:** Crisp outlined vector icon anchored on left (`~65%` button height) generated via `forge_cli.py icon ... --padding 0.14 --outline 4`, bold title centered-right.

### Option D: Bright-simulator glass cards
A measured, genre-specific HUD look. It lives in [styles/bright-simulator-hud.md](styles/bright-simulator-hud.md);
use it only when the project picks that style.

---

## 3. Generating Clean In-Game Icons with `roblox-forge`

Source art first ([asset_sourcing.md](asset_sourcing.md) "2D art"), then cut it out with `forge_cli.py icon`:
- Art should be a **single chunky centered game icon on solid `#FFFFFF` white or `#FF00FF` magenta** (zero text, zero UI boxes). Never a dark background behind dark ink outlines: the cut-out eats the outline.
- Default cut-out: `--bg-mode auto --no-grabcut`. Add `--punch-holes` only for open shapes (rings, basket handles), never solid objects.
- For **minimalist Option A square HUD tiles**, use `--padding 0.18 --outline 4` (or pure white silhouette) so the dark/colored Roblox `Frame` provides the card backing cleanly.
- For **rich cartoon Option B icons**, use `--padding 0.12 --outline 6 --outline-color "#10121a" --shadow --punch-holes`.
- Always check `image_rbxassetid` vs `rbxthumb://type=Asset&id=...` before assigning to `ImageLabel.Image`!
