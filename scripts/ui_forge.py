#!/usr/bin/env python3
"""
ui_forge.py — Cross-Platform Scale-Driven Roblox UI Module & Asset Manifest Generator.
Part of RobloxForge (Universal Viral Roblox Builder).

Generates:
  1. `ForgeUI.luau`: Scale + UIAspectRatioConstraint + UISizeConstraint (>=42px) UI builder
     following Roblox's CoreUISafeInsets / TopbarSafeInsets, GuiService.ViewportDisplaySize (10-ft TV),
     UserInputService.PreferredInput, TouchGui live measurements, and SelectionGroup Gamepad focus.
  2. `AssetManifest.luau`: Turns local uploaded Open Cloud registry assets into a single typed Luau manifest
     with automatic `InsertService:LoadAsset()` Decal -> Image resolution when `legacy-asset:manage` is absent.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List


def generate_forge_ui_luau() -> str:
    """Return a universal, Scale-first cross-platform Roblox UI toolkit Luau ModuleScript."""
    return '''--!strict
--[[
  ForgeUI.luau — Universal Cross-Platform UI Toolkit (Desktop / Mobile / Tablet / Console 10-ft)
  Built on Roblox Engine best practices:
    - Layered ScreenInsets (TopbarSafeInsets / CoreUISafeInsets / None for FX)
    - UDim2 Scale + UIAspectRatioConstraint + UISizeConstraint (no brittle raw pixel shrinkage)
    - UserInputService.PreferredInput + GuiService.ViewportDisplaySize (not deprecated IsTenFootInterface)
    - Live TouchGui jump/thumbstick measurement when available
    - SelectionGroup Gamepad focus boundaries + layered ButtonB Back stack
]]

local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local ForgeUI = {}

export type ScreenLayers = {
	Topbar: ScreenGui,
	HUD: ScreenGui,
	FX: ScreenGui,
}

export type DeviceInfo = {
	kind: "Phone" | "Tablet" | "Desktop" | "Console",
	touch: boolean,
	gamepad: boolean,
	largeTV: boolean,
	scaleMult: number,
	viewport: Vector2,
}

function ForgeUI.CreateScreenLayers(playerGui: BasePlayerGui, prefix: string?): ScreenLayers
	local tag = prefix or "Forge"
	local names = { tag .. "Topbar", tag .. "HUD", tag .. "FX" }
	for _, nm in ipairs(names) do
		local old = playerGui:FindFirstChild(nm)
		if old then
			old:Destroy()
		end
	end

	local topbar = Instance.new("ScreenGui")
	topbar.Name = tag .. "Topbar"
	topbar.ResetOnSpawn = false
	topbar.ScreenInsets = Enum.ScreenInsets.TopbarSafeInsets
	topbar.DisplayOrder = 10
	topbar.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	topbar.Parent = playerGui

	local hud = Instance.new("ScreenGui")
	hud.Name = tag .. "HUD"
	hud.ResetOnSpawn = false
	hud.IgnoreGuiInset = false
	hud.ScreenInsets = Enum.ScreenInsets.CoreUISafeInsets
	hud.DisplayOrder = 5
	hud.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	hud.Parent = playerGui

	local fx = Instance.new("ScreenGui")
	fx.Name = tag .. "FX"
	fx.ResetOnSpawn = false
	fx.IgnoreGuiInset = true
	fx.ScreenInsets = Enum.ScreenInsets.None
	fx.DisplayOrder = 50
	fx.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	fx.Parent = playerGui

	return { Topbar = topbar, HUD = hud, FX = fx }
end

function ForgeUI.GetDeviceInfo(): DeviceInfo
	local cam = Workspace.CurrentCamera
	local vp = cam and cam.ViewportSize or Vector2.new(1280, 720)

	local okPref, pref = pcall(function()
		return UserInputService.PreferredInput
	end)
	local isTouch = if okPref
		then (pref == Enum.PreferredInput.Touch or (UserInputService.TouchEnabled and vp.X < 1080))
		else UserInputService.TouchEnabled
	local isGamepad = if okPref
		then (pref == Enum.PreferredInput.Gamepad or UserInputService.GamepadEnabled)
		else UserInputService.GamepadEnabled

	local okDisp, disp = pcall(function()
		return (GuiService :: any).ViewportDisplaySize
	end)
	local largeTV = okDisp and disp == Enum.DisplaySize.Large

	local kind: "Phone" | "Tablet" | "Desktop" | "Console" = "Desktop"
	if isTouch then
		kind = if (vp.Y <= 480 or vp.X < 920) then "Phone" else "Tablet"
	elseif largeTV or (isGamepad and not UserInputService.MouseEnabled) then
		kind = "Console"
	end

	local scaleMult = if kind == "Console" then 1.15 elseif kind == "Phone" then 0.94 else 1.0
	return {
		kind = kind,
		touch = isTouch,
		gamepad = isGamepad,
		largeTV = largeTV,
		scaleMult = scaleMult,
		viewport = vp,
	}
end

function ForgeUI.MeasureTouchControls(playerGui: BasePlayerGui): { thumbRect: Rect?, jumpRect: Rect? }
	local tg = playerGui:FindFirstChild("TouchGui")
	if not tg then
		return { thumbRect = nil, jumpRect = nil }
	end
	local tcf = tg:FindFirstChild("TouchControlFrame")
	if not tcf then
		return { thumbRect = nil, jumpRect = nil }
	end
	local thumb = tcf:FindFirstChild("DynamicThumbstickFrame") or tcf:FindFirstChild("ThumbstickFrame")
	local jump = tcf:FindFirstChild("JumpButton")
	local tRect = if (thumb and thumb:IsA("GuiObject") and thumb.Visible)
		then Rect.new(thumb.AbsolutePosition, thumb.AbsolutePosition + thumb.AbsoluteSize)
		else nil
	local jRect = if (jump and jump:IsA("GuiObject") and jump.Visible)
		then Rect.new(jump.AbsolutePosition, jump.AbsolutePosition + jump.AbsoluteSize)
		else nil
	return { thumbRect = tRect, jumpRect = jRect }
end

function ForgeUI.ApplySquareTouchConstraint(guiObj: GuiObject, minPx: number?, maxPx: number?)
	local ar = Instance.new("UIAspectRatioConstraint")
	ar.AspectRatio = 1
	ar.DominantAxis = Enum.DominantAxis.Height
	ar.Parent = guiObj

	local sc = Instance.new("UISizeConstraint")
	local mn = minPx or 44
	local mx = maxPx or 92
	sc.MinSize = Vector2.new(mn, mn)
	sc.MaxSize = Vector2.new(mx, mx)
	sc.Parent = guiObj
end

function ForgeUI.GetTopbarButtonSize(topbarGui: ScreenGui): number
	local cam = Workspace.CurrentCamera
	local vpY = cam and cam.ViewportSize.Y or 720
	if vpY <= 480 then
		return 36
	end
	local h = topbarGui.AbsoluteSize.Y
	if h <= 4 then
		h = 58
	end
	return math.clamp(math.floor(h * 0.76 + 0.5), 36, 44)
end

-- Exact Roblox Unibar circle utility button (anchor parent container at AnchorPoint(0,1), Position(0, 8, 1, -2) inside TopbarSafeInsets!)
function ForgeUI.MakeCoreTopbarCircleButton(parent: Instance, name: string, sizePx: number, imageId: string): TextButton
	local btn = Instance.new("TextButton")
	btn.Name = name
	btn.Size = UDim2.fromOffset(sizePx, sizePx)
	btn.BackgroundColor3 = Color3.fromRGB(16, 17, 20)
	btn.BackgroundTransparency = 0.20
	btn.Text = ""
	btn.AutoButtonColor = true
	btn.Selectable = true
	btn.Parent = parent

	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(0.5, 0)
	corner.Parent = btn

	local glyph = Instance.new("ImageLabel")
	glyph.Name = "Glyph"
	glyph.AnchorPoint = Vector2.new(0.5, 0.5)
	glyph.Position = UDim2.fromScale(0.5, 0.5)
	glyph.Size = UDim2.fromScale(0.56, 0.56)
	glyph.BackgroundTransparency = 1
	glyph.Image = imageId
	glyph.ScaleType = Enum.ScaleType.Fit
	glyph.Parent = btn
	return btn
end

function ForgeUI.ApplyStatGradient(label: TextLabel, kind: "power" | "cash" | "gold")
	local existing = label:FindFirstChildOfClass("UIGradient")
	if existing then
		existing:Destroy()
	end
	local grad = Instance.new("UIGradient")
	grad.Rotation = 90
	if kind == "power" then
		grad.Color = ColorSequence.new(Color3.fromHex("#8CF4FF"), Color3.fromHex("#1498FF"))
	elseif kind == "cash" then
		grad.Color = ColorSequence.new(Color3.fromHex("#A6FF76"), Color3.fromHex("#2EE834"))
	else
		grad.Color = ColorSequence.new(Color3.fromHex("#FFE878"), Color3.fromHex("#FF9A18"))
	end
	grad.Parent = label
end

-- Rounded-corner-safe metallic sweep using matching UICorner + animated UIGradient.Offset (ZERO square ClipsDescendants bleed!)
function ForgeUI.PlayMetallicShine(btn: GuiObject, duration: number?)
	if not btn or not btn.Parent then
		return
	end
	local overlay = btn:FindFirstChild("_ForgeShineOverlay") :: Frame?
	if not overlay then
		overlay = Instance.new("Frame")
		overlay.Name = "_ForgeShineOverlay"
		overlay.Size = UDim2.fromScale(1, 1)
		overlay.BackgroundColor3 = Color3.new(1, 1, 1)
		overlay.BackgroundTransparency = 0.55
		overlay.BorderSizePixel = 0
		overlay.ZIndex = btn.ZIndex + 1
		overlay.Visible = false
		overlay.Parent = btn
		local pc = btn:FindFirstChildOfClass("UICorner")
		if pc then
			local cc = Instance.new("UICorner")
			cc.CornerRadius = pc.CornerRadius
			cc.Parent = overlay
		end
		local gr = Instance.new("UIGradient")
		gr.Name = "ShineGrad"
		gr.Rotation = 24
		gr.Offset = Vector2.new(-0.9, 0)
		gr.Transparency = NumberSequence.new({
			NumberSequenceKeypoint.new(0, 1),
			NumberSequenceKeypoint.new(0.36, 1),
			NumberSequenceKeypoint.new(0.46, 0.35),
			NumberSequenceKeypoint.new(0.50, 0.0),
			NumberSequenceKeypoint.new(0.54, 0.35),
			NumberSequenceKeypoint.new(0.64, 1),
			NumberSequenceKeypoint.new(1, 1),
		})
		gr.Parent = overlay
	end
	local gr = overlay:FindFirstChild("ShineGrad") :: UIGradient?
	if not gr then
		return
	end
	overlay.Visible = true
	gr.Offset = Vector2.new(-0.9, 0)
	local tw = TweenService:Create(gr, TweenInfo.new(duration or 0.48, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut), {
		Offset = Vector2.new(0.9, 0),
	})
	tw.Completed:Connect(function()
		if overlay.Parent then
			overlay.Visible = false
		end
	end)
	tw:Play()
end

-- Front-lit infinitely-looping ViewportFrame turntable (LightDirection +Z from camera avoids black shadows; never use __mode='k' weak tables for Instance keys!)
function ForgeUI.MakeTurntableShowcase(parent: Instance, size: UDim2, pos: UDim2, modelBuilder: () -> Model, spinSpeed: number?): ViewportFrame
	local vp = Instance.new("ViewportFrame")
	vp.Size = size
	vp.Position = pos
	vp.BackgroundTransparency = 1
	vp.Ambient = Color3.fromRGB(238, 242, 255)
	vp.LightColor = Color3.new(1, 1, 1)
	vp.LightDirection = Vector3.new(-0.35, -0.65, 1)
	vp.Parent = parent

	local ok, mdl = pcall(modelBuilder)
	if ok and mdl then
		mdl.Parent = vp
		local cf, sz = mdl:GetBoundingBox()
		local maxDim = math.max(sz.X, sz.Y, sz.Z, 1)
		local cam = Instance.new("Camera")
		cam.FieldOfView = 34
		cam.Parent = vp
		vp.CurrentCamera = cam
		local dist = maxDim * 1.75
		local elev = maxDim * 0.42
		local speed = spinSpeed or 0.95
		local conn: RBXScriptConnection
		conn = game:GetService("RunService").RenderStepped:Connect(function()
			if not vp:IsDescendantOf(game) then
				conn:Disconnect()
				return
			end
			if vp.Visible then
				local ang = (os.clock() * speed) % (math.pi * 2)
				local camPos = cf.Position + Vector3.new(math.sin(ang) * dist, elev, -math.cos(ang) * dist)
				cam.CFrame = CFrame.lookAt(camPos, cf.Position)
			end
		end)
	end
	return vp
end

function ForgeUI.MakeGlassButton(
	parent: Instance,
	name: string,
	scaleHeight: number,
	imageId: string,
	captionText: string,
	minPx: number?,
	maxPx: number?
): TextButton
	local btn = Instance.new("TextButton")
	btn.Name = name
	btn.Size = UDim2.fromScale(scaleHeight, scaleHeight)
	btn.BackgroundColor3 = Color3.fromRGB(14, 16, 20)
	btn.BackgroundTransparency = 0.35
	btn.Text = ""
	btn.AutoButtonColor = false
	btn.Selectable = true
	btn.Parent = parent
	ForgeUI.ApplySquareTouchConstraint(btn, minPx or 48, maxPx or 92)

	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(0.22, 0)
	corner.Parent = btn

	local outerStroke = Instance.new("UIStroke")
	outerStroke.Thickness = 2.4
	outerStroke.Color = Color3.new(0, 0, 0)
	outerStroke.ApplyStrokeMode = Enum.ApplyStrokeMode.Border
	outerStroke.Parent = btn

	local innerRim = Instance.new("Frame")
	innerRim.Name = "InnerRim"
	innerRim.Size = UDim2.new(1, -4, 1, -4)
	innerRim.Position = UDim2.fromOffset(2, 2)
	innerRim.BackgroundTransparency = 1
	innerRim.Parent = btn
	local ic = Instance.new("UICorner")
	ic.CornerRadius = UDim.new(0.20, 0)
	ic.Parent = innerRim
	local rimStroke = Instance.new("UIStroke")
	rimStroke.Thickness = 1.6
	rimStroke.Color = Color3.fromRGB(234, 240, 255)
	rimStroke.Transparency = 0.42
	rimStroke.ApplyStrokeMode = Enum.ApplyStrokeMode.Border
	rimStroke.Parent = innerRim

	local img = Instance.new("ImageLabel")
	img.Name = "Art"
	img.Size = UDim2.fromScale(0.92, 0.88)
	img.AnchorPoint = Vector2.new(0.5, 0.5)
	img.Position = UDim2.fromScale(0.5, 0.46)
	img.BackgroundTransparency = 1
	img.Image = imageId
	img.ScaleType = Enum.ScaleType.Fit
	img.ZIndex = 2
	img.Parent = btn

	local lbl = Instance.new("TextLabel")
	lbl.Name = "Caption"
	lbl.Size = UDim2.new(1.30, 0, 0.28, 0)
	lbl.AnchorPoint = Vector2.new(0.5, 1)
	lbl.Position = UDim2.fromScale(0.5, 1.04)
	lbl.BackgroundTransparency = 1
	lbl.Font = Enum.Font.FredokaOne
	lbl.Text = captionText
	lbl.TextColor3 = Color3.new(1, 1, 1)
	lbl.TextScaled = true
	lbl.ZIndex = 4
	lbl.Parent = btn

	local tc = Instance.new("UITextSizeConstraint")
	tc.MinTextSize = 11
	tc.MaxTextSize = 18
	tc.Parent = lbl

	local stroke = Instance.new("UIStroke")
	stroke.Thickness = 2.8
	stroke.Color = Color3.new(0, 0, 0)
	stroke.Parent = lbl

	-- Side glass cards use crisp hover bop + press squash ONLY (shine reserved for primary CTAs!)
	local sc = Instance.new("UIScale")
	sc.Scale = 1
	sc.Parent = btn
	btn.MouseEnter:Connect(function()
		if not GuiService.ReducedMotionEnabled then
			TweenService:Create(sc, TweenInfo.new(0.11, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { Scale = 1.06 }):Play()
		end
	end)
	btn.MouseLeave:Connect(function()
		TweenService:Create(sc, TweenInfo.new(0.11, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { Scale = 1 }):Play()
	end)
	btn.MouseButton1Down:Connect(function()
		TweenService:Create(sc, TweenInfo.new(0.06, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { Scale = 0.93 }):Play()
	end)
	btn.MouseButton1Up:Connect(function()
		TweenService:Create(sc, TweenInfo.new(0.18, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = 1.06 }):Play()
	end)

	return btn
end

function ForgeUI.MakeBorderlessCartoonButton(
	parent: Instance,
	name: string,
	scaleHeight: number,
	imageId: string,
	captionText: string,
	minPx: number?,
	maxPx: number?
): TextButton
	local btn = Instance.new("TextButton")
	btn.Name = name
	btn.Size = UDim2.fromScale(scaleHeight, scaleHeight)
	btn.BackgroundTransparency = 1
	btn.Text = ""
	btn.AutoButtonColor = false
	btn.Selectable = true
	btn.Parent = parent
	ForgeUI.ApplySquareTouchConstraint(btn, minPx or 44, maxPx or 88)

	local img = Instance.new("ImageLabel")
	img.Name = "Art"
	img.Size = UDim2.fromScale(1, 0.90)
	img.Position = UDim2.fromScale(0, -0.02)
	img.BackgroundTransparency = 1
	img.Image = imageId
	img.ScaleType = Enum.ScaleType.Fit
	img.ZIndex = 2
	img.Parent = btn

	local lbl = Instance.new("TextLabel")
	lbl.Name = "Caption"
	lbl.Size = UDim2.new(1.25, 0, 0.28, 0)
	lbl.AnchorPoint = Vector2.new(0.5, 1)
	lbl.Position = UDim2.fromScale(0.5, 1.02)
	lbl.BackgroundTransparency = 1
	lbl.Font = Enum.Font.FredokaOne
	lbl.Text = captionText
	lbl.TextColor3 = Color3.new(1, 1, 1)
	lbl.TextScaled = true
	lbl.ZIndex = 4
	lbl.Parent = btn

	local tc = Instance.new("UITextSizeConstraint")
	tc.MinTextSize = 10
	tc.MaxTextSize = 18
	tc.Parent = lbl

	local stroke = Instance.new("UIStroke")
	stroke.Thickness = 2.6
	stroke.Color = Color3.fromRGB(13, 16, 24)
	stroke.Parent = lbl

	local sc = Instance.new("UIScale")
	sc.Scale = 1
	sc.Parent = btn
	btn.MouseEnter:Connect(function()
		if not GuiService.ReducedMotionEnabled then
			TweenService:Create(sc, TweenInfo.new(0.11, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { Scale = 1.07 }):Play()
		end
	end)
	btn.MouseLeave:Connect(function()
		TweenService:Create(sc, TweenInfo.new(0.11, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { Scale = 1 }):Play()
	end)

	return btn
end

function ForgeUI.SetGamepadModalGroup(modalFrame: GuiObject, defaultSelection: GuiObject?)
	pcall(function()
		local mf: any = modalFrame
		mf.SelectionGroup = true
		mf.SelectionBehaviorUp = Enum.SelectionBehavior.Stop
		mf.SelectionBehaviorDown = Enum.SelectionBehavior.Stop
		mf.SelectionBehaviorLeft = Enum.SelectionBehavior.Stop
		mf.SelectionBehaviorRight = Enum.SelectionBehavior.Stop
	end)
	local dev = ForgeUI.GetDeviceInfo()
	if dev.gamepad and defaultSelection and defaultSelection.Visible then
		pcall(function()
			GuiService.SelectedObject = defaultSelection
		end)
	end
end

function ForgeUI.RestoreSelectionSafe(fallbackObj: GuiObject?)
	local cur = GuiService.SelectedObject
	if cur and not cur:IsDescendantOf(Players.LocalPlayer.PlayerGui) then
		GuiService.SelectedObject = nil
	end
	if fallbackObj and fallbackObj.Visible and ForgeUI.GetDeviceInfo().gamepad then
		pcall(function()
			GuiService.SelectedObject = fallbackObj
		end)
	else
		pcall(function()
			GuiService.SelectedObject = nil
		end)
	end
end

return ForgeUI
'''


def generate_asset_manifest_luau(registry: Dict[str, Any]) -> str:
    """Compile uploaded Open Cloud registry records into a typed AssetManifest.luau module."""
    assets = registry.get("assets", {})
    entries: List[Dict[str, str]] = []
    for _h, rec in sorted(assets.items(), key=lambda kv: kv[1].get("name", "")):
        name = str(rec.get("name", "Asset")).strip()
        atype = str(rec.get("asset_type", "Decal"))
        aid = str(rec.get("asset_id", ""))
        img_id = str(rec.get("image_rbxassetid") or "")
        entries.append({
            "key": "".join(ch if ch.isalnum() or ch == "_" else "_" for ch in name),
            "asset_type": atype,
            "rbxassetid": f"rbxassetid://{aid}" if aid else "",
            "image_id": img_id,
            "rbxthumb": f"rbxthumb://type=Asset&id={aid}&w=420&h=420" if (atype == "Decal" and aid) else "",
        })

    lines = [
        "--!strict",
        "-- Generated automatically by RobloxForge (`forge_cli.py asset-to-studio`)",
        "local InsertService = game:GetService(\"InsertService\")",
        "",
        "local AssetManifest = {}",
        "AssetManifest.Decals = {",
    ]
    for e in entries:
        if e["asset_type"] == "Image":
            lines.append(f'	{e["key"]} = {{ decal = "", image = "{e["rbxassetid"]}" }},')
        elif e["asset_type"] == "Decal":
            preferred = e["image_id"] or e["rbxthumb"] or e["rbxassetid"]
            lines.append(f'\t{e["key"]} = {{ decal = "{e["rbxassetid"]}", image = "{preferred}" }},')
    lines.append("}")
    lines.append("AssetManifest.Models = {")
    for e in entries:
        if e["asset_type"] == "Model":
            lines.append(f'\t{e["key"]} = "{e["rbxassetid"]}",')
    lines.append("}")
    lines.append("AssetManifest.Audio = {")
    for e in entries:
        if e["asset_type"] == "Audio":
            lines.append(f'\t{e["key"]} = "{e["rbxassetid"]}",')
    lines.append("}")
    lines.append("AssetManifest.Animations = {")
    for e in entries:
        if e["asset_type"] == "Animation":
            lines.append(f'\t{e["key"]} = "{e["rbxassetid"]}",')
    lines.extend([
        "}",
        "",
        "function AssetManifest.ResolveImage(entry: { decal: string, image: string }): string",
        "\tif entry.image and not string.find(entry.image, \"rbxthumb://\") then",
        "\t\treturn entry.image",
        "\tend",
        "\tlocal numericId = tonumber(string.match(entry.decal, \"(%d+)\"))",
        "\tif numericId then",
        "\t\tlocal ok, mdl = pcall(function() return InsertService:LoadAsset(numericId) end)",
        "\t\tif ok and mdl then",
        "\t\t\tlocal dec = mdl:FindFirstChildWhichIsA(\"Decal\", true)",
        "\t\t\tlocal tex = dec and dec.Texture or nil",
        "\t\t\tmdl:Destroy()",
        "\t\t\tif tex and tex ~= \"\" then",
        "\t\t\t\tentry.image = tex",
        "\t\t\t\treturn tex",
        "\t\t\tend",
        "\t\tend",
        "\tend",
        "\treturn entry.image ~= \"\" and entry.image or entry.decal",
        "end",
        "",
        "return AssetManifest",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="Export ForgeUI.luau or AssetManifest.luau")
    ap.add_argument("kind", choices=["ui-luau", "manifest"])
    ap.add_argument("--registry", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    if args.kind == "ui-luau":
        src = generate_forge_ui_luau()
    else:
        import open_cloud_uploader
        reg_path = Path(args.registry) if args.registry else open_cloud_uploader.REGISTRY_PATH
        reg = json.loads(reg_path.read_text(encoding="utf-8")) if reg_path.is_file() else {"assets": {}}
        src = generate_asset_manifest_luau(reg)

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
