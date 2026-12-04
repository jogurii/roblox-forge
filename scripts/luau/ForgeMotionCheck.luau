--!strict
-- ForgeMotionCheck: samples a moving thing every RenderStepped and reports smoothness. Game-neutral.
-- analyze(samples): pure; samples = one number per frame (use a getter that returns a number).
-- Report: max step, median step (of non-zero steps), hitches (step > 3x median), backwards jumps (against the main direction),
-- held frames (zero-step runs of 3+ frames while the motion is meant to be constant), frames.
local RunService = game:GetService("RunService")
local Check = {}

export type Report = { frames: number, maxStep: number, medianStep: number, hitches: number, backwards: number, held: number, moving: number }

function Check.analyze(samples: { number }, constant: boolean?): Report
	local steps, nz = {}, {}
	local net = 0
	for i = 2, #samples do
		local d = samples[i] - samples[i - 1]
		steps[#steps + 1] = d
		net += d
		if d ~= 0 then nz[#nz + 1] = math.abs(d) end
	end
	table.sort(nz)
	local med = nz[math.floor(#nz / 2) + 1] or 0
	local mx, hitches, back, held, run = 0, 0, 0, 0, 0
	local dir = if net >= 0 then 1 else -1
	for _, d in ipairs(steps) do
		local a = math.abs(d)
		if a > mx then mx = a end
		if med > 0 and a > 3 * med then hitches += 1 end
		if d ~= 0 and (d > 0) ~= (dir > 0) then back += 1 end
		if d == 0 then
			run += 1
			if constant and run == 3 then held += 1 end
		else
			run = 0
		end
	end
	return { frames = #samples, maxStep = mx, medianStep = med, hitches = hitches, backwards = back, held = held, moving = #nz }
end

-- Distinct values per second of a sampled series (flipbook real frame rate).
function Check.distinctPerSecond(samples: { number }, seconds: number): number
	local n, last = 0, nil
	for _, v in ipairs(samples) do
		if v ~= last then
			n += 1
			last = v
		end
	end
	return n / math.max(seconds, 1e-6)
end

-- Sample getter() each RenderStepped for `seconds` (yields). getter returns a number.
function Check.sample(getter: () -> number, seconds: number): { number }
	local out: { number } = {}
	local c = RunService.RenderStepped:Connect(function()
		local ok, v = pcall(getter)
		out[#out + 1] = if ok and type(v) == "number" then v else 0
	end)
	task.wait(seconds)
	c:Disconnect()
	return out
end

-- Convenience getters.
function Check.gui(obj: GuiObject, what: string): () -> number
	return function()
		if what == "x" then return obj.AbsolutePosition.X end
		if what == "y" then return obj.AbsolutePosition.Y end
		if what == "w" then return obj.AbsoluteSize.X end
		if what == "h" then return obj.AbsoluteSize.Y end
		return obj.AbsoluteRotation
	end
end
function Check.camera(what: string): () -> number
	return function()
		local cam = workspace.CurrentCamera
		if what == "fov" then return cam.FieldOfView end
		local p = cam.CFrame.Position
		return if what == "x" then p.X elseif what == "y" then p.Y else p.Z
	end
end
function Check.part(p: BasePart, axis: string): () -> number
	return function() return (p.Position :: any)[axis] end
end

function Check.format(name: string, r: Report): string
	return string.format("%s | frames %d | max %.3f | median %.3f | hitches %d | back %d | held %d", name, r.frames, r.maxStep, r.medianStep, r.hitches, r.backwards, r.held)
end

return Check
