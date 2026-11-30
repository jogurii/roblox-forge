#!/usr/bin/env python3
"""
compat_forge.py — Automated Cross-Platform Compatibility Calculator for Desktop, Mobile & Console.
Part of RobloxForge (Zero-Credit Production Audit Toolkit).

Generates `ForgeCompatAudit.luau` to execute directly in Roblox Studio (`Client` or `Edit` via `execute_luau`)
and compute exact quantitative scores & issue diagnostics across:
  - Engine & Mobile GPU Budget (Parts, MeshParts, PreciseConvex colliders, small CastShadow parts, Highlights<=255, Particle rates<=100, StreamingEnabled, SoundGroups)
  - Live UI Geometry & Safe Zones (HUD overlaps, >=44px touch buttons, Topbar clearance, Virtual Thumbstick & Jump zone collisions, Center 65% clear)
  - Console / Gamepad Readiness (Selectable=true ratio, SelectedObject focus management, TV overscan clearance)
  - Responsive UDim2 Simulation across Phone (667x375 & 844x390), Tablet (1024x768), Console TV (1280x720), Desktop (1920x1080)
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def generate_compat_audit_luau() -> str:
    """Return a standalone Luau cross-platform audit script outputting a structured JSON compatibility report."""
    return '''--!strict
--[[
  ForgeCompatAudit.luau — Cross-Platform Compatibility Calculator (Desktop / Mobile / Console)
  Run via Studio `execute_luau` (Client during Play mode gives full live UI + Workspace audit; Edit mode runs Workspace + StarterGui audit).
]]

local GuiService = game:GetService("GuiService")
local HttpService = game:GetService("HttpService")
local Lighting = game:GetService("Lighting")
local Players = game:GetService("Players")
local SoundService = game:GetService("SoundService")
local StarterGui = game:GetService("StarterGui")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local issues: { { platform: string, severity: string, code: string, target: string, detail: string } } = {}
local function addIssue(platform: string, severity: string, code: string, target: string, detail: string)
	table.insert(issues, {
		platform = platform,
		severity = severity,
		code = code,
		target = target,
		detail = detail,
	})
end

------------------------------------------------------------------------
-- 1. ENGINE, MEMORY & MOBILE GPU BUDGET AUDIT (Workspace + SoundService)
------------------------------------------------------------------------
local baseParts, meshParts, preciseMeshes, smallShadowParts, highlights, highRateEmitters = 0, 0, 0, 0, 0, 0
local ungroupedSounds, farSounds = 0, 0

local function isCharacterDefaultSound(s: Sound): boolean
	local cur: Instance? = s.Parent
	while cur and cur ~= Workspace do
		if cur:IsA("Model") and Players:GetPlayerFromCharacter(cur) ~= nil then
			return true
		end
		cur = cur.Parent
	end
	return false
end

for _, inst in ipairs(Workspace:GetDescendants()) do
	if inst:IsA("BasePart") then
		baseParts += 1
		if inst:IsA("MeshPart") then
			meshParts += 1
			if inst.CollisionFidelity == Enum.CollisionFidelity.PreciseConvexDecomposition then
				preciseMeshes += 1
			end
		end
		if inst.CastShadow and inst.Size.Magnitude <= 6.0 and inst.Transparency < 1 then
			smallShadowParts += 1
		end
	elseif inst:IsA("Highlight") then
		highlights += 1
	elseif inst:IsA("ParticleEmitter") then
		if inst.Rate > 100 then
			highRateEmitters += 1
		end
	elseif inst:IsA("Sound") then
		if not isCharacterDefaultSound(inst) then
			if not inst.SoundGroup then
				ungroupedSounds += 1
			end
			if inst.Parent and inst.Parent:IsA("BasePart") and inst.RollOffMaxDistance > 85 then
				farSounds += 1
			end
		end
	end
end

for _, s in ipairs(SoundService:GetDescendants()) do
	if s:IsA("Sound") and not s.SoundGroup then
		ungroupedSounds += 1
	end
end

if highlights > 200 then
	addIssue("All", highlights > 255 and "FAIL" or "WARN", "HIGHLIGHT_CAP", "Workspace", string.format("%d Highlights (Roblox client cap = 255)", highlights))
end
if smallShadowParts > 180 then
	addIssue("Mobile", "WARN", "SMALL_CAST_SHADOWS", "Workspace", string.format("%d small parts (<=6 studs) have CastShadow=true (hurts mobile GPU)", smallShadowParts))
end
if preciseMeshes > 0 then
	addIssue("Mobile", "WARN", "PRECISE_COLLISION_MESH", "Workspace", string.format("%d MeshParts use PreciseConvexDecomposition (prefer Box/Hull)", preciseMeshes))
end
if highRateEmitters > 0 then
	addIssue("Mobile", "WARN", "HIGH_PARTICLE_RATE", "Workspace", string.format("%d ParticleEmitters exceed Rate=100 mobile soft cap", highRateEmitters))
end
if baseParts > 800 and not Workspace.StreamingEnabled then
	addIssue("Mobile", "FAIL", "STREAMING_DISABLED", "Workspace", string.format("%d BaseParts with StreamingEnabled=false", baseParts))
end
if ungroupedSounds > 0 then
	addIssue("All", "WARN", "MISSING_SOUNDGROUP", "SoundService", string.format("%d Sounds not routed to Master/Music/SFX SoundGroups", ungroupedSounds))
end
if Workspace.FallenPartsDestroyHeight > -100 then
	addIssue("All", "WARN", "FALLEN_HEIGHT_HIGH", "Workspace", string.format("FallenPartsDestroyHeight=%.0f (risk of premature void death)", Workspace.FallenPartsDestroyHeight))
end

------------------------------------------------------------------------
-- 2. LIVE UI GEOMETRY, MOBILE TOUCH TARGETS, CONSOLE GAMEPAD & PROFILES
------------------------------------------------------------------------
local cam = Workspace.CurrentCamera
local vp = cam and cam.ViewportSize or Vector2.new(1280, 720)
local guiRoot: Instance = StarterGui
local lp = Players.LocalPlayer
if lp and lp:FindFirstChild("PlayerGui") then
	guiRoot = lp.PlayerGui
end

local BUILTIN_GUIS = {
	_ForgeScreenVeil = true,
	Freecam = true,
	TouchGui = true,
	Chat = true,
	BubbleChat = true,
	RobloxGui = true,
}

local function isOverlayCover(f: GuiObject): boolean
	if f.Size.X.Scale >= 0.95 and f.Size.Y.Scale >= 0.95 then
		return true
	end
	local nm = string.lower(f.Name)
	return string.find(nm, "veil") ~= nil
		or string.find(nm, "wipe") ~= nil
		or string.find(nm, "flash") ~= nil
		or string.find(nm, "vignette") ~= nil
		or string.find(nm, "overlay") ~= nil
		or string.find(nm, "toast") ~= nil
end

local function rectsOverlap(aPos: Vector2, aSz: Vector2, bPos: Vector2, bSz: Vector2): boolean
	return aPos.X < (bPos.X + bSz.X - 2) and (aPos.X + aSz.X - 2) > bPos.X
		and aPos.Y < (bPos.Y + bSz.Y - 2) and (aPos.Y + aSz.Y - 2) > bPos.Y
end

-- Check static UDim2 panel resolution on standard target devices mathematically (even from Desktop Studio!)
local PROFILES = {
	{ name = "PhoneSE_667x375", w = 667, h = 375, touch = true, console = false, notchL = 16, notchR = 16, topH = 44, unibarW = 225 },
	{ name = "PhoneModern_844x390", w = 844, h = 390, touch = true, console = false, notchL = 54, notchR = 24, topH = 44, unibarW = 268 },
	{ name = "Tablet_1024x768", w = 1024, h = 768, touch = true, console = false, notchL = 0, notchR = 0, topH = 56, unibarW = 236 },
	{ name = "ConsoleTV_1280x720", w = 1280, h = 720, touch = false, console = true, notchL = 0, notchR = 0, topH = 56, unibarW = 220 },
	{ name = "Desktop_1920x1080", w = 1920, h = 1080, touch = false, console = false, notchL = 0, notchR = 0, topH = 58, unibarW = 236 },
}

local TRANSIENT_HUD_NAMES = {
	BossFightHud = true,
	ThrowTimingFrame = true,
	TrainProgressFrame = true,
	CarryBanner = true,
	RevealCard = true,
	ShakeHud = true,
	ModalBackdrop = true,
	ChampionsDrawer = true,
	ThrowDialPanel = true,
}

local function getScreenGuiSafeBox(sg: ScreenGui, prof: any): (Vector2, Vector2, string)
	local okSI, si = pcall(function() return (sg :: any).ScreenInsets end)
	local siName = okSI and tostring(si) or ""
	if string.find(siName, "TopbarSafeInsets") then
		local lx = prof.unibarW
		local rw = math.max(120, prof.w - lx - prof.notchR - 54)
		return Vector2.new(lx, 0), Vector2.new(rw, prof.topH), "Topbar"
	elseif string.find(siName, "CoreUISafeInsets") or (siName == "" and not sg.IgnoreGuiInset) then
		local lx = prof.notchL
		local rw = math.max(200, prof.w - prof.notchL - prof.notchR)
		local rh = math.max(200, prof.h - prof.topH)
		return Vector2.new(lx, prof.topH), Vector2.new(rw, rh), "CoreUI"
	elseif string.find(siName, "DeviceSafeInsets") then
		local lx = prof.notchL
		local rw = math.max(200, prof.w - prof.notchL - prof.notchR)
		return Vector2.new(lx, 0), Vector2.new(rw, prof.h), "DeviceSafe"
	else
		return Vector2.new(0, 0), Vector2.new(prof.w, prof.h), "None"
	end
end

local function evalUDim2RectInBox(g: GuiObject, boxPos: Vector2, boxSz: Vector2): (Vector2, Vector2)
	local sw = g.Size.X.Scale * boxSz.X + g.Size.X.Offset
	local sh = g.Size.Y.Scale * boxSz.Y + g.Size.Y.Offset
	local sc = g:FindFirstChildOfClass("UISizeConstraint")
	if sc then
		sw = math.clamp(sw, sc.MinSize.X, sc.MaxSize.X)
		sh = math.clamp(sh, sc.MinSize.Y, sc.MaxSize.Y)
	end
	local px = boxPos.X + g.Position.X.Scale * boxSz.X + g.Position.X.Offset - g.AnchorPoint.X * sw
	local py = boxPos.Y + g.Position.Y.Scale * boxSz.Y + g.Position.Y.Offset - g.AnchorPoint.Y * sh
	return Vector2.new(px, py), Vector2.new(sw, sh)
end

local liveHudBoxes: { { name: string, pos: Vector2, sz: Vector2, mode: string } } = {}
local smallButtons, unselectableButtons, totalButtons = 0, 0, 0
local nonCoreScreenGuis = 0
local gameScreenGuis: { ScreenGui } = {}
local guiInsetTL = GuiService:GetGuiInset()

for _, sg in ipairs(guiRoot:GetChildren()) do
	if sg:IsA("ScreenGui") and sg.Enabled and not BUILTIN_GUIS[sg.Name] then
		nonCoreScreenGuis += 1
		table.insert(gameScreenGuis, sg)
		local _, _, mode = getScreenGuiSafeBox(sg, PROFILES[5])

		local hasInteractiveBtns = false
		for _, desc in ipairs(sg:GetDescendants()) do
			if desc:IsA("GuiButton") and desc.Visible then
				hasInteractiveBtns = true
				totalButtons += 1
				local minTapReq = if mode == "Topbar" then 32 else 42
				if desc.AbsoluteSize.X > 0 and math.min(desc.AbsoluteSize.X, desc.AbsoluteSize.Y) < minTapReq then
					smallButtons += 1
					addIssue("Mobile", "WARN", "SMALL_TAP_TARGET", desc:GetFullName(), string.format("%.0fx%.0fpx (<%dpx touch target)", desc.AbsoluteSize.X, desc.AbsoluteSize.Y, minTapReq))
				end
				if not desc.Selectable then
					unselectableButtons += 1
				end
			end
			if desc:IsA("ViewportFrame") and desc.Visible then
				local vcam = desc.CurrentCamera
				local backlit = if vcam then (desc.LightDirection:Dot(vcam.CFrame.LookVector) <= 0.15) else (desc.LightDirection.Z < 0)
				if backlit or desc.Ambient.R < 0.55 then
					addIssue("All", "WARN", "VIEWPORT_BACKLIT_OR_DARK", desc:GetFullName(), string.format("ViewportFrame LightDirection=(%.2f,%.2f,%.2f) Ambient=%.2f makes 3D showcases appear dim/shadowed (front-light along camera look vector & set Ambient >= 0.85)", desc.LightDirection.X, desc.LightDirection.Y, desc.LightDirection.Z, desc.Ambient.R))
				end
			end
			if desc:IsA("Frame") and desc.Name == "_ForgeShineClip" then
				addIssue("All", "FAIL", "SHINE_CLIP_SQUARE_BLEED", desc:GetFullName(), "ClipsDescendants ignores UICorner on metallic shine (use UIGradient.Offset inside matching UICorner overlay)")
			end
			if (desc:IsA("UIListLayout") or desc:IsA("UIGridLayout")) and desc.SortOrder == Enum.SortOrder.Name and desc.Parent then
				local hasNumericSuffix = false
				for _, sib in ipairs(desc.Parent:GetChildren()) do
					if sib:IsA("GuiObject") and string.match(sib.Name, "%d+$") then
						hasNumericSuffix = true
						break
					end
				end
				if hasNumericSuffix then
					addIssue("All", "WARN", "SORT_ORDER_NAME_LEXICOGRAPHIC", desc.Parent:GetFullName(), "SortOrder.Name causes x1, x10, x3 ordering bug — use Enum.SortOrder.LayoutOrder")
				end
			end
			if (desc:IsA("TextLabel") or desc:IsA("TextButton")) and desc.Visible and desc.Text ~= "" and not desc.TextScaled then
				if desc.AbsoluteSize.X > 12 and not desc.TextFits then
					addIssue("All", "WARN", "TEXT_OVERFLOW_CLIPPED", desc:GetFullName(), string.format("Text '%s' overflows bounds (TextFits=false)", string.sub(desc.Text, 1, 24)))
				end
			end
		end

		if hasInteractiveBtns and mode == "None" then
			addIssue("All", "FAIL", "IGNORE_GUI_INSET_HUD", sg.Name, "Interactive HUD uses IgnoreGuiInset/None (clips Dynamic Island & Roblox Voice Unibar — use CoreUISafeInsets / DeviceSafeInsets)")
		end

		for _, child in ipairs(sg:GetChildren()) do
			if child:IsA("GuiObject") and child.Visible and not isOverlayCover(child) and child.AbsoluteSize.X > 1 and child.AbsoluteSize.Y > 1 then
				if not (child.BackgroundTransparency >= 0.99 and #child:GetChildren() == 0) then
					-- Convert Roblox GuiInset-relative coordinates to true physical screen pixels
					local physPos = child.AbsolutePosition + if sg.IgnoreGuiInset and mode == "None" then Vector2.zero else guiInsetTL
					table.insert(liveHudBoxes, { name = child.Name, pos = physPos, sz = child.AbsoluteSize, mode = mode })
				end
			end
		end
	end
end

-- Measure real TouchGui controls when running in touch simulator/device
local touchGui = guiRoot:FindFirstChild("TouchGui")
local liveJumpBtn = touchGui and touchGui:FindFirstChild("JumpButton", true)
if liveJumpBtn and liveJumpBtn:IsA("GuiObject") and liveJumpBtn.Visible then
	for _, box in ipairs(liveHudBoxes) do
		if box.mode ~= "Topbar" and rectsOverlap(box.pos, box.sz, liveJumpBtn.AbsolutePosition + guiInsetTL, liveJumpBtn.AbsoluteSize) then
			addIssue("LiveViewport", "FAIL", "LIVE_TOUCH_JUMP_COLLISION", box.name, "Overlaps live TouchGui JumpButton")
		end
	end
end

-- Check live Topbar Voice-Chat / Unibar clearance
local okTopRect, topRectVal = pcall(function() return GuiService.TopbarInset end)
local liveUnibarRight = (okTopRect and topRectVal and topRectVal.Min.X > 0) and math.max(topRectVal.Min.X, 212) or 228
for _, box in ipairs(liveHudBoxes) do
	if box.mode ~= "Topbar" and box.pos.Y < 56 and box.pos.X < liveUnibarRight then
		addIssue("LiveViewport", "FAIL", "TOPBAR_COREGUI_COLLISION", box.name, string.format("Overlaps Roblox CoreGui Unibar/Voice at X=%.0f..%.0f (<%.0f)", box.pos.X, box.pos.X + box.sz.X, liveUnibarRight))
	end
end

local function invokeAllSim(w: number?, h: number?, touch: boolean?, console: boolean?, insetsMode: string?)
	for _, sg in ipairs(gameScreenGuis) do
		local simBindInst = sg:FindFirstChild("_ForgeSimViewport")
		if simBindInst and simBindInst:IsA("BindableFunction") then
			pcall(function() simBindInst:Invoke(w, h, touch, console, insetsMode) end)
		end
	end
	local simHook = (type((_G :: any)._ForgeSimulateViewport) == "function") and (_G :: any)._ForgeSimulateViewport or nil
	if simHook then
		pcall(simHook, w, h, touch, console, insetsMode)
	end
end

-- Cross-ScreenGui simulated resolution + safe-zone + center-playfield audit
for _, prof in ipairs(PROFILES) do
	invokeAllSim(prof.w, prof.h, prof.touch, prof.console, "CoreUI")
	local simBoxes: { { name: string, pos: Vector2, sz: Vector2, mode: string } } = {}
	for _, sg in ipairs(gameScreenGuis) do
		local boxPos, boxSz, mode = getScreenGuiSafeBox(sg, prof)
		for _, child in ipairs(sg:GetChildren()) do
			if child:IsA("GuiObject") and child.Visible and not isOverlayCover(child) and not (child.BackgroundTransparency >= 0.99 and #child:GetChildren() == 0) then
				local p, s = evalUDim2RectInBox(child, boxPos, boxSz)
				if s.X > 4 and s.Y > 4 then
					if p.X < -2 or p.Y < -2 or (p.X + s.X) > prof.w + 2 or (p.Y + s.Y) > prof.h + 2 then
						addIssue(prof.name, "FAIL", "CLIPPED_OFFSCREEN", child.Name, string.format("rect (%.0f,%.0f %.0fx%.0f) exceeds %.0fx%.0f", p.X, p.Y, s.X, s.Y, prof.w, prof.h))
					end
					if mode == "None" and prof.notchL > 0 and (p.X < prof.notchL or (p.X + s.X) > (prof.w - prof.notchR)) then
						addIssue(prof.name, "FAIL", "NOTCH_UNSAFE_MARGIN", child.Name, string.format("HUD inside Dynamic Island/notch cutout at %.0f,%.0f", p.X, p.Y))
					end
					if mode ~= "Topbar" and rectsOverlap(p, s, Vector2.new(0, 0), Vector2.new(prof.unibarW, prof.topH)) then
						addIssue(prof.name, "FAIL", "TOPBAR_COREGUI_COLLISION", child.Name, string.format("Overlaps Roblox CoreGui Unibar/Voice (0..%d, 0..%d) at %.0f,%.0f", prof.unibarW, prof.topH, p.X, p.Y))
					end
					if prof.touch then
						local hasButtonsInside = (child:FindFirstChildWhichIsA("GuiButton", true) ~= nil)
						local isReadOnlyCornerStats = (not hasButtonsInside) and s.Y <= 68 and p.Y >= (prof.h - 74)
						if not isReadOnlyCornerStats and rectsOverlap(p, s, Vector2.new(0, prof.h - 165), Vector2.new(170 + prof.notchL, 165)) then
							addIssue(prof.name, "WARN", "THUMBSTICK_ZONE_CONFLICT", child.Name, string.format("Interactive HUD overlaps mobile thumbstick zone at %.0f,%.0f", p.X, p.Y))
						end
						if rectsOverlap(p, s, Vector2.new(prof.w - 155 - prof.notchR, prof.h - 155), Vector2.new(155 + prof.notchR, 155)) then
							addIssue(prof.name, "WARN", "JUMP_BUTTON_CONFLICT", child.Name, string.format("HUD overlaps mobile jump zone at %.0f,%.0f", p.X, p.Y))
						end
						-- Center gameplay viewport preservation check on Phones (keep avatar & stands unobstructed)
						if not TRANSIENT_HUD_NAMES[child.Name] and mode ~= "Topbar" then
							local cx0, cy0 = prof.w * 0.28, prof.h * 0.18
							local cw, ch = prof.w * 0.44, prof.h * 0.56
							if rectsOverlap(p, s, Vector2.new(cx0, cy0), Vector2.new(cw, ch)) then
								addIssue(prof.name, "FAIL", "CENTER_PLAYFIELD_OBSTRUCTED", child.Name, string.format("Persistent HUD covers center playfield at (%.0f,%.0f %.0fx%.0f)", p.X, p.Y, s.X, s.Y))
							end
						end
					end
					if prof.console then
						local mX, mY = prof.w * 0.035, prof.h * 0.04
						if p.X < mX or p.Y < mY or (p.X + s.X) > (prof.w - mX) or (p.Y + s.Y) > (prof.h - mY) then
							if p.Y > prof.topH + 2 then
								addIssue("Console", "WARN", "TV_OVERSCAN_EDGE", child.Name, string.format("Near TV edge (%.0f,%.0f) on 1280x720", p.X, p.Y))
							end
						end
					end
					table.insert(simBoxes, { name = child.Name, pos = p, sz = s, mode = mode })
				end
			end
		end
	end
	for i = 1, #simBoxes do
		for j = i + 1, #simBoxes do
			if rectsOverlap(simBoxes[i].pos, simBoxes[i].sz, simBoxes[j].pos, simBoxes[j].sz) then
				addIssue(prof.name, "FAIL", "HUD_OVERLAP", simBoxes[i].name .. " vs " .. simBoxes[j].name, string.format("Overlaps at simulated %s", prof.name))
			end
		end
	end
end
invokeAllSim(nil)

-- Live current-viewport HUD collision check
for i = 1, #liveHudBoxes do
	for j = i + 1, #liveHudBoxes do
		if rectsOverlap(liveHudBoxes[i].pos, liveHudBoxes[i].sz, liveHudBoxes[j].pos, liveHudBoxes[j].sz) then
			addIssue("LiveViewport", "FAIL", "LIVE_HUD_OVERLAP", liveHudBoxes[i].name .. " vs " .. liveHudBoxes[j].name, "Live viewport overlap detected")
		end
	end
end

if nonCoreScreenGuis == 0 then
	addIssue("All", "FAIL", "NO_GAME_SCREENGUIS", "PlayerGui", "0 enabled game ScreenGuis found (client UI may have failed to compile or load)")
end
if unselectableButtons > 0 then
	addIssue("Console", "WARN", "UNSELECTABLE_BUTTONS", "PlayerGui", string.format("%d visible GuiButtons have Selectable=false", unselectableButtons))
end

local desktopFails, mobileFails, consoleFails = 0, 0, 0
for _, iss in ipairs(issues) do
	if iss.severity == "FAIL" then
		if string.find(iss.platform, "Desktop") or iss.platform == "LiveViewport" or iss.platform == "All" then desktopFails += 1 end
		if string.find(iss.platform, "Phone") or string.find(iss.platform, "Tablet") or iss.platform == "Mobile" or iss.platform == "All" then mobileFails += 1 end
		if iss.platform == "Console" or iss.platform == "ConsoleTV_1280x720" or iss.platform == "All" then consoleFails += 1 end
	end
end

local penalty = 0
for _, iss in ipairs(issues) do
	penalty += (iss.severity == "FAIL") and 12 or 4
end

local okTech, techVal = pcall(function() return tostring((Lighting :: any).Technology) end)
local lightingTech = okTech and techVal or "RestrictedInPlay"

local report = {
	viewport_live = string.format("%.0fx%.0f", vp.X, vp.Y),
	score = math.max(0, 100 - penalty),
	status = {
		desktop = (desktopFails == 0) and "PASS" or "FAIL",
		mobile = (mobileFails == 0) and "PASS" or "FAIL",
		console = (consoleFails == 0) and "PASS" or "FAIL",
	},
	engine_budget = {
		base_parts = baseParts,
		mesh_parts = meshParts,
		precise_collision_meshes = preciseMeshes,
		small_cast_shadow_parts = smallShadowParts,
		highlights = highlights,
		high_rate_emitters = highRateEmitters,
		streaming_enabled = Workspace.StreamingEnabled,
		ungrouped_sounds = ungroupedSounds,
		far_world_sounds = farSounds,
		lighting_tech = lightingTech,
		fallen_parts_y = Workspace.FallenPartsDestroyHeight,
	},
	ui_metrics = {
		screen_guis_checked = nonCoreScreenGuis,
		visible_buttons = totalButtons,
		small_buttons_lt42px = smallButtons,
		unselectable_buttons = unselectableButtons,
	},
	issues = issues,
}

return HttpService:JSONEncode(report)
'''


def main() -> int:
    ap = argparse.ArgumentParser(description="Export ForgeCompatAudit.luau Cross-Platform Compatibility Calculator")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    src = generate_compat_audit_luau()
    if args.out:
        p = Path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(src, encoding="utf-8")
        print(json.dumps({"written": str(p.resolve()), "bytes": len(src)}, indent=2))
    else:
        print(src)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
