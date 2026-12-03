--!strict
-- ForgeLayoutCheck: fails a HUD layout that overlaps, clips or sits under Roblox UI, on the CURRENT screen size.
-- Run it once per device size (Device Simulator / `rbx-device-simulator-lua`), with panels closed and each open.
-- An audit score alone misses these, so this is a pass/fail gate.
--
-- Usage (client, in Play; or through execute_luau on the client):
--   local Check = require(path.to.ForgeLayoutCheck)
--   local result = Check.run({ guis = { "HUD", "Rail" } })   -- ScreenGui names to check; nil = all enabled
--   print(game:GetService("HttpService"):JSONEncode(result))   -- { ok, viewport, failures = { ... } }
--
-- Which elements count: every direct child of a checked ScreenGui (a transparent full-screen holder frame is
-- looked through), or any GuiObject with the attribute
-- `LayoutItem = true` (use it for nested pieces). An element's box is the union of itself and its visible
-- descendants, so studs, drop shadows and badges that stick out count too.
-- Self-check: Check.selfTest() returns "ok".
-- Status: new; check its first real Studio run against a screenshot before trusting a pass.

local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local UserInputService = game:GetService("UserInputService")

export type Rect = { x0: number, y0: number, x1: number, y1: number }
export type Options = {
	guis: { string }?,
	minTap: number?, -- default 44 on touch screens
	overlapTolerance: number?, -- px, default 1
	ignoreNames: { string }?,
}

local Check = {}

local function rectOf(g: GuiObject): Rect
	local p, s = g.AbsolutePosition, g.AbsoluteSize
	return { x0 = p.X, y0 = p.Y, x1 = p.X + s.X, y1 = p.Y + s.Y }
end

local function union(a: Rect, b: Rect): Rect
	return { x0 = math.min(a.x0, b.x0), y0 = math.min(a.y0, b.y0), x1 = math.max(a.x1, b.x1), y1 = math.max(a.y1, b.y1) }
end

function Check.overlap(a: Rect, b: Rect, tol: number): boolean
	return a.x0 < b.x1 - tol and b.x0 < a.x1 - tol and a.y0 < b.y1 - tol and b.y0 < a.y1 - tol
end

local function visibleChain(g: GuiObject): boolean
	local node: Instance? = g
	while node and node:IsA("GuiObject") do
		if not (node :: GuiObject).Visible then
			return false
		end
		node = node.Parent
	end
	return true
end

-- Box of an element including visible descendants; also reports clipping by a ClipsDescendants ancestor.
local function fullRect(g: GuiObject): (Rect, string?)
	local r = rectOf(g)
	for _, d in g:GetDescendants() do
		if d:IsA("GuiObject") and d.Visible and visibleChain(d) and d.AbsoluteSize.X > 0 then
			r = union(r, rectOf(d))
		end
	end
	local node = g.Parent
	while node and node:IsA("GuiObject") do
		if (node :: GuiObject).ClipsDescendants then
			local c = rectOf(node :: GuiObject)
			if r.x0 < c.x0 or r.y0 < c.y0 or r.x1 > c.x1 or r.y1 > c.y1 then
				return r, "clipped by " .. node:GetFullName()
			end
		end
		node = node.Parent
	end
	return r, nil
end

-- Screen areas that belong to Roblox: the top bar row left of the first free slot, and touch controls.
local function reserved(playerGui: PlayerGui): { [string]: Rect }
	local out: { [string]: Rect } = {}
	local tb = GuiService.TopbarInset -- free area of the top bar; Roblox buttons sit left of it
	if tb.Height > 0 then
		out.RobloxTopbarButtons = { x0 = 0, y0 = 0, x1 = tb.Min.X, y1 = tb.Max.Y }
	end
	local touch = playerGui:FindFirstChild("TouchGui")
	if touch then
		for _, d in touch:GetDescendants() do
			if d:IsA("GuiObject") and d.Visible and visibleChain(d) and (d.Name == "JumpButton" or d.Name == "ThumbstickFrame" or d.Name == "DynamicThumbstickFrame") then
				out[d.Name] = rectOf(d)
			end
		end
	end
	return out
end

function Check.run(opts: Options?)
	local o: Options = opts or {}
	local tol = o.overlapTolerance or 1
	local touch = UserInputService.TouchEnabled
	local minTap = o.minTap or (if touch then 44 else 0)
	local ignore: { [string]: boolean } = {}
	for _, n in o.ignoreNames or {} do
		ignore[n] = true
	end
	local player = Players.LocalPlayer
	local playerGui = player:WaitForChild("PlayerGui") :: PlayerGui
	local cam = workspace.CurrentCamera
	local vp = cam and cam.ViewportSize or Vector2.new(0, 0)
	local screen: Rect = { x0 = 0, y0 = 0, x1 = vp.X, y1 = vp.Y }

	local wanted: { [string]: boolean }? = nil
	if o.guis then
		wanted = {}
		for _, n in o.guis do
			(wanted :: any)[n] = true
		end
	end

	local items: { { name: string, rect: Rect, gui: GuiObject } } = {}
	local failures: { string } = {}
	for _, sg in playerGui:GetChildren() do
		if sg:IsA("ScreenGui") and sg.Enabled and sg.Name ~= "TouchGui" and (wanted == nil or (wanted :: any)[sg.Name]) then
			local seen: { [Instance]: boolean } = {}
			local function add(g: GuiObject)
				if seen[g] or ignore[g.Name] or not visibleChain(g) or g.AbsoluteSize.X <= 0 then
					return
				end
				seen[g] = true
				local r, clip = fullRect(g)
				local name = sg.Name .. "." .. g:GetFullName():match("[^%.]+$")
				table.insert(items, { name = name, rect = r, gui = g })
				if clip then
					table.insert(failures, name .. " " .. clip)
				end
				if r.x0 < screen.x0 or r.y0 < screen.y0 or r.x1 > screen.x1 or r.y1 > screen.y1 then
					table.insert(failures, string.format("%s off screen (%d,%d)-(%d,%d)", name, r.x0, r.y0, r.x1, r.y1))
				end
				if minTap > 0 and (g:IsA("GuiButton") or g:GetAttribute("Tappable")) then
					local s = g.AbsoluteSize
					if s.X < minTap or s.Y < minTap then
						table.insert(failures, string.format("%s tap target %dx%d < %d", name, s.X, s.Y, minTap))
					end
				end
			end
			-- A transparent full-screen holder frame is not an element: check its children instead.
			local function addTop(c: Instance)
				if not c:IsA("GuiObject") then
					return
				end
				local s = c.AbsoluteSize
				local holder = c.BackgroundTransparency >= 1 and s.X >= vp.X * 0.9 and s.Y >= vp.Y * 0.9
					and not c:IsA("GuiButton")
				if holder then
					for _, cc in c:GetChildren() do
						addTop(cc)
					end
				else
					add(c)
				end
			end
			for _, c in sg:GetChildren() do
				addTop(c)
			end
			for _, d in sg:GetDescendants() do
				if d:IsA("GuiObject") and d:GetAttribute("LayoutItem") == true then
					add(d)
				end
			end
		end
	end

	for i = 1, #items do
		for j = i + 1, #items do
			local a, b = items[i], items[j]
			if not a.gui:IsDescendantOf(b.gui) and not b.gui:IsDescendantOf(a.gui) and Check.overlap(a.rect, b.rect, tol) then
				table.insert(failures, a.name .. " overlaps " .. b.name)
			end
		end
		for zone, zr in reserved(playerGui) do
			if Check.overlap(items[i].rect, zr, tol) then
				table.insert(failures, items[i].name .. " under Roblox " .. zone)
			end
		end
	end

	return { ok = #failures == 0, viewport = { vp.X, vp.Y }, checked = #items, failures = failures }
end

function Check.selfTest(): string
	local a = { x0 = 0, y0 = 0, x1 = 10, y1 = 10 }
	assert(Check.overlap(a, { x0 = 5, y0 = 5, x1 = 15, y1 = 15 }, 1), "overlap")
	assert(not Check.overlap(a, { x0 = 10, y0 = 0, x1 = 20, y1 = 10 }, 1), "touching edges are fine")
	assert(not Check.overlap(a, { x0 = 9.5, y0 = 0, x1 = 20, y1 = 10 }, 1), "within tolerance")
	return "ok"
end

return Check
