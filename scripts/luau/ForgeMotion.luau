--!strict
-- ForgeMotion: game-neutral UI motion kit (roblox-forge runtime). No game names in here.
-- One shared RenderStepped ticker, one tween owner per (object, property), everything off when hidden or when reduced is on.
-- Pure helpers (ease, driftOffset, lerpRate, flipFrame, odometerValue, coinPoint, squashScale) are unit tested.
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")

local ForgeMotion = {}

-- ---- reduced effects: set a predicate once; every preset reads it ----
local reducedFn: () -> boolean = function() return false end
function ForgeMotion.setReducedProvider(fn: () -> boolean) reducedFn = fn end
function ForgeMotion.reduced(): boolean return reducedFn() end

-- ---- pure helpers ----
function ForgeMotion.ease(kind: string, a: number): number
	a = math.clamp(a, 0, 1)
	if kind == "Quint" then return 1 - (1 - a) ^ 5 end
	if kind == "Sine" then return math.sin(a * math.pi / 2) end
	if kind == "Cubic" then return 1 - (1 - a) ^ 3 end
	if kind == "Back" then
		local c1, c3 = 1.70158, 2.70158
		return 1 + c3 * (a - 1) ^ 3 + c1 * (a - 1) ^ 2
	end
	return a
end

-- Drift: offset in [0, tile) after t seconds at speed px/s.
function ForgeMotion.driftOffset(t: number, speed: number, tile: number): number
	if tile <= 0 then return 0 end
	return (t * speed) % tile
end

-- Exponential approach of a rate to a target; never jumps (tau = seconds for ~63 %).
function ForgeMotion.lerpRate(cur: number, target: number, dt: number, tau: number): number
	if tau <= 0 then return target end
	return cur + (target - cur) * (1 - math.exp(-dt / tau))
end

-- Frame of a flipbook at clock time `clock` (already speed-integrated), fps, frame count and a per-label phase.
function ForgeMotion.flipFrame(clock: number, fps: number, frames: number, phase: number?): number
	return (math.floor(clock * fps) + (phase or 0)) % frames
end

-- Sheet rectangle offset of frame f for a grid sheet.
function ForgeMotion.sheetOffset(f: number, cols: number, px: number): Vector2
	return Vector2.new((f % cols) * px, math.floor(f / cols) * px)
end

-- Odometer: integer shown at time t of a count from a to b over dur seconds (ease-out).
function ForgeMotion.odometerValue(a: number, b: number, t: number, dur: number, kind: string?): number
	if dur <= 0 or t >= dur then return b end
	return math.floor(a + (b - a) * ForgeMotion.ease(kind or "Quint", t / dur) + 0.5)
end

-- Coin path: quadratic curve p0 -> p1 with a lift, a in [0,1].
function ForgeMotion.coinPoint(p0: Vector2, p1: Vector2, a: number, lift: number): Vector2
	local mid = (p0 + p1) / 2 + Vector2.new(0, -lift)
	local u = 1 - a
	return p0 * (u * u) + mid * (2 * u * a) + p1 * (a * a)
end

-- Squash and stretch scale pair at a in [0,1]: (x, y), area kept roughly constant, back to 1.
function ForgeMotion.squashScale(a: number, amount: number): (number, number)
	local k = math.sin(math.clamp(a, 0, 1) * math.pi) * amount
	return 1 + k, 1 - k
end

-- unique key per instance (tostring(instance) is its Name, which many objects share)
local uids: { [Instance]: number } = setmetatable({}, { __mode = "k" }) :: any
local uidN = 0
function ForgeMotion.uid(obj: Instance): string
	local u = uids[obj]
	if not u then
		uidN += 1
		u = uidN
		uids[obj] = u
	end
	return tostring(u)
end

-- ---- shared ticker ----
ForgeMotion.prof = { on = false, n = 0, sum = 0, worst = 0 }
do -- test hook: Player attribute ForgeProf = true starts timing the shared ticker, = false stops and writes ForgeProfOut
	local Players = game:GetService("Players")
	local lp = Players.LocalPlayer
	if lp then
		lp:GetAttributeChangedSignal("ForgeProf"):Connect(function()
			local p = ForgeMotion.prof
			if lp:GetAttribute("ForgeProf") == true then
				p.n, p.sum, p.worst, p.on = 0, 0, 0, true
			else
				p.on = false
				lp:SetAttribute("ForgeProfOut", string.format("n=%d avg=%.4f worst=%.3f", p.n, p.sum / math.max(1, p.n) * 1000, p.worst * 1000))
			end
		end)
	end
end
local tickers: { [string]: (number, number) -> () } = {}
local tickConn: RBXScriptConnection? = nil
function ForgeMotion.ticker(name: string, fn: (number, number) -> ())
	tickers[name] = fn
	if tickConn then return end
	tickConn = RunService.RenderStepped:Connect(function(dt: number)
		local t = os.clock()
		for _, f in pairs(tickers) do f(dt, t) end
		if ForgeMotion.prof.on then -- CPU cost of the whole shared ticker per frame (seconds); read with ForgeMotion.prof
			local c = os.clock() - t
			local p = ForgeMotion.prof
			p.n += 1
			p.sum += c
			if c > p.worst then p.worst = c end
		end
	end)
end
function ForgeMotion.untick(name: string)
	tickers[name] = nil
	if tickConn and next(tickers) == nil then
		tickConn:Disconnect()
		tickConn = nil
	end
end
function ForgeMotion.tickerCount(): number
	local n = 0
	for _ in pairs(tickers) do n += 1 end
	return n
end

-- ---- tween owner: one live tween per (object, property key); a new one cancels the old ----
local owners: { [Instance]: { [string]: Tween } } = {}
function ForgeMotion.tween(obj: Instance, props: { [string]: any }, seconds: number, style: Enum.EasingStyle?, dir: Enum.EasingDirection?): Tween
	local mine = owners[obj]
	if not mine then
		mine = {}
		owners[obj] = mine
		obj.Destroying:Once(function() owners[obj] = nil end)
	end
	local m = mine :: { [string]: Tween }
	for k in pairs(props) do
		local old = m[k]
		if old then old:Cancel() end
	end
	local tw = TweenService:Create(obj, TweenInfo.new(seconds, style or Enum.EasingStyle.Quint, dir or Enum.EasingDirection.Out), props)
	for k in pairs(props) do m[k] = tw end
	tw:Play()
	return tw
end

local function visible(o: GuiObject): boolean
	if not o:IsDescendantOf(game) then return false end
	local x: Instance? = o
	while x and not x:IsA("LayerCollector") do
		if x:IsA("GuiObject") and not x.Visible then return false end
		x = x.Parent
	end
	return not (x and x:IsA("LayerCollector") and not (x :: any).Enabled)
end
ForgeMotion.isVisible = visible

-- ---- presets ----
local function scaleOf(obj: GuiObject): UIScale
	local s = obj:FindFirstChild("MotionScale") :: UIScale?
	if not s then
		local made = Instance.new("UIScale")
		made.Name = "MotionScale"
		made.Parent = obj
		s = made
	end
	return s :: UIScale
end

-- pop: scale from `from` to 1 with a Back-out (no-op when reduced).
function ForgeMotion.pop(obj: GuiObject, from: number?, seconds: number?)
	if reducedFn() or not visible(obj) then return end
	local s = scaleOf(obj)
	s.Scale = from or 1.18
	ForgeMotion.tween(s, { Scale = 1 }, seconds or 0.28, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
end

-- squash: one squash hop by tweening a UIScale down and back.
function ForgeMotion.squash(obj: GuiObject, amount: number?)
	if reducedFn() or not visible(obj) then return end
	local s = scaleOf(obj)
	ForgeMotion.tween(s, { Scale = 1 - (amount or 0.1) }, 0.09, Enum.EasingStyle.Sine, Enum.EasingDirection.Out).Completed:Once(function()
		ForgeMotion.tween(s, { Scale = 1 }, 0.22, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
	end)
end

-- brickBuild: rows slide up from below their rest position in a stagger (rows must keep a fixed Position).
function ForgeMotion.brickBuild(rows: { GuiObject }, stagger: number?, seconds: number?)
	if reducedFn() then return end
	for i, r in ipairs(rows) do
		if r.Parent and visible(r) then
			local rest = r.Position
			r.Position = rest + UDim2.fromOffset(0, 28)
			task.delay((i - 1) * (stagger or 0.04), function()
				if r.Parent then ForgeMotion.tween(r, { Position = rest }, seconds or 0.22, Enum.EasingStyle.Back, Enum.EasingDirection.Out) end
			end)
		end
	end
end

-- odometer: per-frame count a -> b on a label (ticker owned by the label, removed when done or hidden).
function ForgeMotion.odometer(label: TextLabel, a: number, b: number, seconds: number, format: ((number) -> string)?, kind: string?)
	local fmt = format or tostring
	if reducedFn() or seconds <= 0 or not visible(label) then
		label.Text = fmt(b)
		return
	end
	local key = "odo_" .. ForgeMotion.uid(label)
	local t0 = os.clock()
	ForgeMotion.ticker(key, function()
		if not label.Parent then ForgeMotion.untick(key) return end
		local t = os.clock() - t0
		label.Text = fmt(ForgeMotion.odometerValue(a, b, t, seconds, kind))
		if t >= seconds then ForgeMotion.untick(key) end
	end)
end

-- drift: a holder's child frame slides at `speed` px/s, wrapping each `tile`; runs only while visible.
function ForgeMotion.drift(target: GuiObject, speed: number, tile: number, key: string)
	ForgeMotion.ticker(key, function(_, t)
		if reducedFn() or not visible(target) then return end
		local o = ForgeMotion.driftOffset(t, speed, tile)
		target.Position = UDim2.fromOffset(o - tile, o - tile)
	end)
end

-- coinFly: pooled Frames flying from p0 to the target's centre (per-frame). Pool is reused, never destroyed per coin.
local pool: { Frame } = {}
local function newCoin(make: (() -> Frame)?): Frame
	if make then return make() end
	local f = Instance.new("Frame")
	f.Size = UDim2.fromOffset(14, 14)
	f.AnchorPoint = Vector2.new(0.5, 0.5)
	f.BackgroundColor3 = Color3.fromRGB(255, 214, 80)
	local c = Instance.new("UICorner")
	c.CornerRadius = UDim.new(1, 0)
	c.Parent = f
	return f
end
function ForgeMotion.coinFly(parent: Instance, p0: Vector2, target: GuiObject, n: number, make: (() -> Frame)?, onLand: (() -> ())?, dur: number?)
	if reducedFn() then
		if onLand then onLand() end
		return
	end
	local flying = {}
	for i = 1, n do
		local c = table.remove(pool) or newCoin(make)
		table.insert(flying, { f = c, delay = (i - 1) * 0.05, lift = 40 + (i % 3) * 14, sway = (math.random() * 2 - 1) * 26 })
		c.Visible = false
		c.Parent = parent
	end
	local key = "coin_" .. tostring(os.clock())
	local t0, landed = os.clock(), false
	ForgeMotion.ticker(key, function()
		local now, alive = os.clock() - t0, 0
		local p1 = target.AbsolutePosition + target.AbsoluteSize / 2
		for _, c in ipairs(flying) do
			local a = (now - c.delay) / (dur or 0.5)
			if a < 1 then
				alive += 1
				if a >= 0 then
					c.f.Visible = true
					local p = ForgeMotion.coinPoint(p0, p1, ForgeMotion.ease("Sine", a), c.lift)
					c.f.Position = UDim2.fromOffset(p.X + c.sway * math.sin(math.pi * a), p.Y) -- random sideways sway of the arc (approved clip look)
				end
			elseif c.f.Visible then
				c.f.Visible = false
				c.f.Parent = nil
				table.insert(pool, c.f)
			end
		end
		if alive == 0 then
			ForgeMotion.untick(key)
			if not landed and onLand then
				landed = true
				onLand()
			end
		end
	end)
end
function ForgeMotion.poolSize(): number return #pool end

-- easedFlipbook: shared-ticker flipbook; setRate() eases the speed over ~0.3 s; max `maxFps` distinct frames per second.
function ForgeMotion.easedFlipbook(label: ImageLabel, cfg: { frames: number, cols: number, px: number, fps: number, maxFps: number?, phase: number? })
	local rate, target, clock = 1, 1, 0
	local key = "flip_" .. ForgeMotion.uid(label)
	local last = -1
	local away = 0 -- seconds the label has been outside the DataModel (it may be built before it is parented; stop after 5 s)
	local ctl = {}
	function ctl.setRate(r: number) target = r end
	function ctl.stop() ForgeMotion.untick(key) end
	ForgeMotion.ticker(key, function(dt)
		if not label:IsDescendantOf(game) then
			away += dt
			if away > 5 then ForgeMotion.untick(key) end
			return
		end
		away = 0
		if not visible(label) then return end
		rate = ForgeMotion.lerpRate(rate, target, dt, 0.1)
		clock += dt * math.min(rate, (cfg.maxFps or 20) / cfg.fps)
		local f = if reducedFn() then 0 else ForgeMotion.flipFrame(clock, cfg.fps, cfg.frames, cfg.phase)
		if f ~= last then
			last = f
			label.ImageRectOffset = ForgeMotion.sheetOffset(f, cfg.cols, cfg.px)
		end
	end)
	return ctl
end

return ForgeMotion
