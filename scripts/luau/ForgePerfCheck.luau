--!strict
-- ForgePerfCheck: client frame time, ViewportFrame / instance counts and memory. Game-neutral.
local RunService = game:GetService("RunService")
local Stats = game:GetService("Stats")
local Players = game:GetService("Players")
local Perf = {}

export type Snap = { avgMs: number, worstMs: number, frames: number, viewports: number, guiInstances: number, memMB: number }

function Perf.summarize(dts: { number }): (number, number)
	local sum, worst = 0, 0
	for _, d in ipairs(dts) do
		sum += d
		if d > worst then worst = d end
	end
	return (if #dts > 0 then sum / #dts else 0) * 1000, worst * 1000
end

function Perf.counts(): (number, number)
	local lp = Players.LocalPlayer
	local pg = if lp then lp:FindFirstChildOfClass("PlayerGui") else nil
	if not pg then return 0, 0 end
	local v, n = 0, 0
	for _, d in ipairs(pg:GetDescendants()) do
		n += 1
		if d:IsA("ViewportFrame") then v += 1 end
	end
	return v, n
end

-- Yields `seconds`; returns a Snap.
function Perf.measure(seconds: number): Snap
	local dts: { number } = {}
	local c = RunService.RenderStepped:Connect(function(dt: number) dts[#dts + 1] = dt end)
	task.wait(seconds)
	c:Disconnect()
	local avg, worst = Perf.summarize(dts)
	local v, n = Perf.counts()
	local mem = 0
	pcall(function() mem = Stats:GetTotalMemoryUsageMb() end)
	return { avgMs = avg, worstMs = worst, frames = #dts, viewports = v, guiInstances = n, memMB = mem }
end

-- before/after row: positive delta = worse.
function Perf.compare(before: Snap, after: Snap): string
	return string.format("avg %.1f -> %.1f ms (%+.1f) | worst %.1f -> %.1f ms | viewports %d -> %d | gui instances %d -> %d | mem %.0f -> %.0f MB",
		before.avgMs, after.avgMs, after.avgMs - before.avgMs, before.worstMs, after.worstMs, before.viewports, after.viewports, before.guiInstances, after.guiInstances, before.memMB, after.memMB)
end

-- True when the frame rate is in the focused range (~60 fps); unfocused Studio draws ~15 fps and makes every number meaningless.
function Perf.focused(s: { avgMs: number }): boolean return s.avgMs < 25 end

return Perf
