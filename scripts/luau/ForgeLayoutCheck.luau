--!strict
-- ForgeLayoutCheck (DEV ONLY): fails a HUD layout that overlaps, clips, crowds or sits under Roblox UI, on the CURRENT screen size.
-- Run it once per device size (Studio Device Simulator, in Play, Client), with panels closed and each open. A pass/fail gate.
--   local Check = require(path.to.ForgeLayoutCheck); Check.selfTest(); local r = Check.run({ guis = { "Hud", "TopRow" }, topbarGuis = { "TopRow" } })
-- Which elements count: every direct child of a checked ScreenGui (a transparent full-screen holder frame is looked through), or any
-- GuiObject with the attribute LayoutItem = true. An element's box is the union of itself and its visible descendants, so studs, drop
-- edges, badges and outlines that stick out count too.
-- Options: guis (ScreenGui names, nil = all), minTap (44 on touch), overlapTolerance (1 px), ignoreNames, minGap (px, default 4: two items
-- closer than that, touching included, FAIL as TOO_CLOSE; selection halos do not count), topbarGuis (ScreenGui names whose items must sit
-- inside GuiService.TopbarInset; default none).
-- Attributes on a GuiObject: LayoutItem = true (check it on its own, so every HUD button / chip is compared with the others; a group
-- frame is otherwise one item), BelowBar = true (exempt from the top-bar inset test), Hangs = true (skip the top-bar bottom edge),
-- Panel = true (one element even if it nearly fills a phone screen, not looked through).
-- Behaviour: a huge DynamicThumbstickFrame is not a reserved zone; the Roblox chat window is reserved only off touch / console;
-- ModalDim is ignored; descendants inside a clipping or scrolling frame count only where drawn; names SelSil, FocusSil, Tip are
-- treated as selection halos / hover tips (rename to match your UI kit if you use others).
-- Self-check: Check.selfTest() returns "ok".

local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local UserInputService = game:GetService("UserInputService")
local TextChatService = game:GetService("TextChatService")

export type Rect = { x0: number, y0: number, x1: number, y1: number }
export type Options = {
	guis: { string }?,
	minTap: number?, -- default 44 on touch screens
	overlapTolerance: number?, -- px, default 1
	ignoreNames: { string }?,
	topbarGuis: { string }?,
	minGap: number?, -- px, default 4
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
local function isHalo(d: Instance, root: Instance): boolean -- selection / focus outline (SelSil, FocusSil) or a hover tip
	local n: Instance? = d
	while n and n ~= root do
		if n.Name == "SelSil" or n.Name == "FocusSil" or n.Name == "Tip" then return true end
		n = n.Parent
	end
	return false
end

local function fullRect(g: GuiObject, skipHalo: boolean?): (Rect, string?)
	local r = rectOf(g)
	for _, d in g:GetDescendants() do
		if d:IsA("GuiObject") and d.Visible and visibleChain(d) and d.AbsoluteSize.X > 0 and not (skipHalo and isHalo(d, g)) then
			-- (local change: a descendant inside a scrolling / clipping frame only counts where it is actually drawn)
			local dr: Rect? = rectOf(d)
			local anc = d.Parent
			while dr and anc and anc ~= g.Parent and anc:IsA("GuiObject") do
				if (anc :: GuiObject).ClipsDescendants or anc:IsA("ScrollingFrame") then
					local c = rectOf(anc :: GuiObject)
					local x0, y0, x1, y1 = math.max(dr.x0, c.x0), math.max(dr.y0, c.y0), math.min(dr.x1, c.x1), math.min(dr.y1, c.y1)
					dr = if x0 < x1 and y0 < y1 then { x0 = x0, y0 = y0, x1 = x1, y1 = y1 } else nil
				end
				anc = anc.Parent
			end
			if dr then r = union(r, dr) end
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

-- Screen areas that belong to Roblox: the top bar row left of the first free slot, touch controls, the chat window.
local function reserved(playerGui: PlayerGui, vp: Vector2): { [string]: Rect }
	local out: { [string]: Rect } = {}
	-- GUI space starts below the top bar (screen = AbsolutePosition + GuiInset); TopbarInset is in screen pixels, so shift it into GUI space.
	local gi = GuiService:GetGuiInset()
	local tb = GuiService.TopbarInset -- free area of the top bar; Roblox buttons sit left of it
	if tb.Height > 0 then
		out.RobloxTopbarButtons = { x0 = -gi.X, y0 = -gi.Y, x1 = tb.Min.X - gi.X, y1 = tb.Max.Y - gi.Y }
	end
	local touch = playerGui:FindFirstChild("TouchGui")
	if touch then
		for _, d in touch:GetDescendants() do
			if d:IsA("GuiObject") and d.Visible and visibleChain(d) and (d.Name == "JumpButton" or d.Name == "ThumbstickFrame" or d.Name == "DynamicThumbstickFrame") then
				if d.AbsoluteSize.X < vp.X * 0.4 and d.AbsoluteSize.Y < vp.Y * 0.6 then
					out[d.Name] = rectOf(d)
				end
			end
		end
	end
	-- (round 5: on touch devices the chat window is a small fading bubble that every game overlaps, so it is only reserved with a mouse / pad)
	local ti = Players.LocalPlayer:GetAttribute("TestInput")
	local noChatWindow = UserInputService.PreferredInput ~= Enum.PreferredInput.KeyboardAndMouse or ti == "Touch" or ti == "Console" or ti == "Gamepad" -- (console / pad: no chat window drawn over the game)
	local okc, cfg = pcall(function() return TextChatService:FindFirstChildOfClass("ChatWindowConfiguration") end)
	if not noChatWindow and okc and cfg and (cfg :: any).Enabled == true and (cfg :: any).AbsoluteSize.X > 0 then
		local p, s = (cfg :: any).AbsolutePosition, (cfg :: any).AbsoluteSize
		out.RobloxChat = { x0 = p.X, y0 = p.Y, x1 = p.X + s.X, y1 = p.Y + s.Y }
	end
	return out
end

function Check.run(opts: Options?)
	local o: Options = opts or {}
	local tol = o.overlapTolerance or 1
	local minGap = if o.minGap ~= nil then o.minGap else 4
	local touch = UserInputService.PreferredInput == Enum.PreferredInput.Touch
	local minTap = o.minTap or (if touch then 44 else 0)
	local ignore: { [string]: boolean } = { ModalDim = true } -- (round 6) the dim behind a modal is not an element
	for _, n in o.ignoreNames or {} do
		ignore[n] = true
	end
	local topGuis: { [string]: boolean } = {}
	for _, n in o.topbarGuis or {} do
		topGuis[n] = true
	end
	local player = Players.LocalPlayer
	local playerGui = player:WaitForChild("PlayerGui") :: PlayerGui
	local cam = workspace.CurrentCamera
	local vp = cam and cam.ViewportSize or Vector2.new(0, 0)
	local gi = GuiService:GetGuiInset()
	local screen: Rect = { x0 = -gi.X, y0 = -gi.Y, x1 = vp.X - gi.X, y1 = vp.Y - gi.Y } -- the screen in GUI space
	local tbs = GuiService.TopbarInset
	local tb = { Min = tbs.Min - gi, Max = tbs.Max - gi, Height = tbs.Height }

	local wanted: { [string]: boolean }? = nil
	if o.guis then
		wanted = {}
		for _, n in o.guis do
			(wanted :: any)[n] = true
		end
	end

	local items: { { name: string, rect: Rect, core: Rect, gui: GuiObject } } = {}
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
				local core = fullRect(g, true) -- without selection halos: used for the minGap test
				local name = sg.Name .. "." .. g:GetFullName():match("[^%.]+$")
				table.insert(items, { name = name, rect = r, core = core, gui = g })
				if clip then
					table.insert(failures, name .. " " .. clip)
				end
				if r.x0 < screen.x0 or r.y0 < screen.y0 or r.x1 > screen.x1 or r.y1 > screen.y1 then
					table.insert(failures, string.format("%s off screen (%d,%d)-(%d,%d)", name, r.x0, r.y0, r.x1, r.y1))
				end
				if topGuis[sg.Name] and tb.Height > 0 and g:GetAttribute("BelowBar") ~= true then
					if r.x0 < tb.Min.X - tol or r.x1 > tb.Max.X + tol or r.y0 < tb.Min.Y - tol or (r.y1 > tb.Max.Y + 6 and g:GetAttribute("Hangs") ~= true) then
						table.insert(failures, string.format("%s outside the top bar inset (%d,%d)-(%d,%d)", name, r.x0, r.y0, r.x1, r.y1))
					end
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
				-- (local change: "full screen" is measured against the ScreenGui itself, which an inset gui makes smaller than the screen)
				local holder = c.BackgroundTransparency >= 1 and s.X >= sg.AbsoluteSize.X * 0.9 and s.Y >= sg.AbsoluteSize.Y * 0.9
					and not c:IsA("GuiButton") and c:GetAttribute("Panel") ~= true -- (round 6) a panel marked Panel=true is one element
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

	local zones = reserved(playerGui, vp)
	for i = 1, #items do
		for j = i + 1, #items do
			local a, b = items[i], items[j]
			if not a.gui:IsDescendantOf(b.gui) and not b.gui:IsDescendantOf(a.gui) and Check.overlap(a.rect, b.rect, tol) then
				table.insert(failures, a.name .. " overlaps " .. b.name)
			elseif minGap > 0 and not a.gui:IsDescendantOf(b.gui) and not b.gui:IsDescendantOf(a.gui) then
				local dx = math.max(a.core.x0 - b.core.x1, b.core.x0 - a.core.x1, 0)
				local dy = math.max(a.core.y0 - b.core.y1, b.core.y0 - a.core.y1, 0)
				if dx < minGap and dy < minGap then
					table.insert(failures, string.format("TOO_CLOSE %s and %s (gap %.1f,%.1f < %d)", a.name, b.name, dx, dy, minGap))
				end
			end
		end
		for zone, zr in zones do
			if Check.overlap(items[i].rect, zr, tol) then
				table.insert(failures, items[i].name .. " under Roblox " .. zone)
			end
		end
	end

	local names: { string } = {}
	for _, it in items do
		table.insert(names, it.name)
	end
	return { ok = #failures == 0, viewport = { vp.X, vp.Y }, checked = #items, items = names, failures = failures }
end

function Check.selfTest(): string
	local a = { x0 = 0, y0 = 0, x1 = 10, y1 = 10 }
	assert(Check.overlap(a, { x0 = 5, y0 = 5, x1 = 15, y1 = 15 }, 1), "overlap")
	assert(not Check.overlap(a, { x0 = 10, y0 = 0, x1 = 20, y1 = 10 }, 1), "touching edges are fine")
	assert(not Check.overlap(a, { x0 = 9.5, y0 = 0, x1 = 20, y1 = 10 }, 1), "within tolerance")
	return "ok"
end

return Check
