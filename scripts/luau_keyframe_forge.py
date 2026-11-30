#!/usr/bin/env python3
"""
luau_keyframe_forge.py — Zero-Upload Roblox KeyframeSequence & Automated Playtest Bot Generator.
Part of RobloxForge (local zero-credit toolkit).

Why this beats paying credits:
  1. Generates a drop-in Luau ModuleScript (`ForgeAnimations`) that constructs REAL Roblox
     `KeyframeSequence` -> `Keyframe` -> `Pose` hierarchies (with Cubic/Bounce/Elastic easing)
     and registers them locally via `KeyframeSequenceProvider:RegisterKeyframeSequence(ks)`.
     That plays real blended `AnimationTrack`s in Studio Playtest for FREE with ZERO upload!
     And because the real `KeyframeSequence` instances live in ReplicatedStorage, you can
     right-click -> "Save to Roblox" whenever you want permanent cloud Animation IDs.
  2. Generates `ForgePlaytestBot` Luau snippets for automated playtesting (walking/pivoting,
     firing UI buttons by name, verifying HUD/PopperCam/console state).
"""

from __future__ import annotations

import argparse
import html
import json
import math
from pathlib import Path
from typing import Any, Dict, List

R15_PARENTS: Dict[str, str] = {
    "LowerTorso": "HumanoidRootPart",
    "UpperTorso": "LowerTorso",
    "Head": "UpperTorso",
    "LeftUpperArm": "UpperTorso",
    "LeftLowerArm": "LeftUpperArm",
    "LeftHand": "LeftLowerArm",
    "RightUpperArm": "UpperTorso",
    "RightLowerArm": "RightUpperArm",
    "RightHand": "RightLowerArm",
    "LeftUpperLeg": "LowerTorso",
    "LeftLowerLeg": "LeftUpperLeg",
    "LeftFoot": "LeftLowerLeg",
    "RightUpperLeg": "LowerTorso",
    "RightLowerLeg": "RightUpperLeg",
    "RightFoot": "RightLowerLeg",
}

PRIORITY_ENUM = {"Idle": 0, "Movement": 1, "Action": 2, "Action2": 3, "Action3": 4, "Action4": 5, "Core": 1000}
EASING_STYLE_ENUM = {"Linear": 0, "Constant": 1, "Elastic": 2, "Cubic": 5, "Bounce": 4, "CubicV2": 5}
EASING_DIR_ENUM = {"In": 0, "Out": 1, "InOut": 2}

# Python copy of built-in R15 presets so .rbxmx XML files can be exported directly for Open Cloud Animation upload
PY_ANIM_PRESETS: Dict[str, Dict[str, Any]] = {
    "ThrowWindup": {
        "loop": True,
        "priority": "Action",
        "frames": [
            {"time": 0.00, "poses": {"LowerTorso": {"ry": -16}, "UpperTorso": {"ry": -18, "rx": -6}, "RightUpperArm": {"rx": 132, "rz": -18}, "RightLowerArm": {"rx": 34}, "LeftUpperArm": {"rx": 36, "rz": 16}}},
            {"time": 0.45, "poses": {"LowerTorso": {"ry": -18, "ty": 0.06}, "UpperTorso": {"ry": -22, "rx": -9}, "RightUpperArm": {"rx": 140, "rz": -22}, "RightLowerArm": {"rx": 40}, "LeftUpperArm": {"rx": 42, "rz": 20}}},
            {"time": 0.90, "poses": {"LowerTorso": {"ry": -16}, "UpperTorso": {"ry": -18, "rx": -6}, "RightUpperArm": {"rx": 132, "rz": -18}, "RightLowerArm": {"rx": 34}, "LeftUpperArm": {"rx": 36, "rz": 16}}},
        ],
    },
    "ThrowPitch": {
        "loop": False,
        "priority": "Action2",
        "frames": [
            {"time": 0.00, "name": "WindupPeak", "poses": {"LowerTorso": {"ry": -24}, "UpperTorso": {"ry": -28, "rx": -12}, "RightUpperArm": {"rx": 148, "rz": -24}, "RightLowerArm": {"rx": 42}, "LeftUpperArm": {"rx": 44, "rz": 18}}},
            {"time": 0.16, "name": "Release", "poses": {"LowerTorso": {"ry": 22}, "UpperTorso": {"ry": 32, "rx": 16}, "RightUpperArm": {"rx": -48, "rz": 14, "style": "CubicV2", "dir": "Out"}, "RightLowerArm": {"rx": 8}, "LeftUpperArm": {"rx": -32, "rz": 24}}},
            {"time": 0.40, "name": "FollowThrough", "poses": {"LowerTorso": {"ry": 0}, "UpperTorso": {"ry": 0, "rx": 0}, "RightUpperArm": {"rx": 0, "rz": 0}, "RightLowerArm": {"rx": 0}, "LeftUpperArm": {"rx": 0, "rz": 0}}},
        ],
    },
    "VictoryBounce": {
        "loop": True,
        "priority": "Action",
        "frames": [
            {"time": 0.00, "poses": {"LowerTorso": {"ty": 0}, "LeftUpperArm": {"rx": 25, "rz": 16}, "RightUpperArm": {"rx": 25, "rz": -16}}},
            {"time": 0.22, "poses": {"LowerTorso": {"ty": 0.75, "style": "CubicV2", "dir": "Out"}, "UpperTorso": {"rx": -8}, "Head": {"rx": -10}, "LeftUpperArm": {"rx": 152, "rz": 24}, "RightUpperArm": {"rx": 152, "rz": -24}, "LeftUpperLeg": {"rx": -24}, "RightUpperLeg": {"rx": -24}}},
            {"time": 0.45, "poses": {"LowerTorso": {"ty": 0, "style": "Bounce", "dir": "Out"}, "UpperTorso": {"rx": 4}, "LeftUpperArm": {"rx": 35, "rz": 18}, "RightUpperArm": {"rx": 35, "rz": -18}}},
        ],
    },
    "AttackSlam": {
        "loop": False,
        "priority": "Action2",
        "frames": [
            {"time": 0.00, "poses": {"UpperTorso": {"rx": -18}, "LeftUpperArm": {"rx": 148, "rz": 14}, "RightUpperArm": {"rx": 148, "rz": -14}}},
            {"time": 0.20, "name": "Impact", "poses": {"LowerTorso": {"ty": -0.35}, "UpperTorso": {"rx": 34, "style": "CubicV2", "dir": "In"}, "LeftUpperArm": {"rx": -42, "rz": 8}, "RightUpperArm": {"rx": -42, "rz": -8}}},
            {"time": 0.52, "poses": {"LowerTorso": {"ty": 0}, "UpperTorso": {"rx": 0}, "LeftUpperArm": {"rx": 0, "rz": 0}, "RightUpperArm": {"rx": 0, "rz": 0}}},
        ],
    },
    "CarryHold": {
        "loop": True,
        "priority": "Action",
        "frames": [
            {"time": 0.00, "poses": {"RightUpperArm": {"rx": 82, "rz": -8}, "RightLowerArm": {"rx": 16}}},
            {"time": 0.55, "poses": {"RightUpperArm": {"rx": 88, "rz": -6}, "RightLowerArm": {"rx": 20}}},
            {"time": 1.10, "poses": {"RightUpperArm": {"rx": 82, "rz": -8}, "RightLowerArm": {"rx": 16}}},
        ],
    },
}


def _euler_xyz_matrix(rx_deg: float, ry_deg: float, rz_deg: float) -> List[float]:
    """Return 3x3 row-major matrix matching Roblox CFrame.Angles(rx, ry, rz) = Rx * Ry * Rz."""
    ax, ay, az = math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)
    cx, sx = math.cos(ax), math.sin(ax)
    cy, sy = math.cos(ay), math.sin(ay)
    cz, sz = math.cos(az), math.sin(az)
    return [
        cy * cz, -cy * sz, sy,
        cx * sz + sx * sy * cz, cx * cz - sx * sy * sz, -sx * cy,
        sx * sz - cx * sy * cz, sx * cz + cx * sy * sz, cx * cy,
    ]


def spec_to_rbxmx_xml(anim_name: str, spec: Dict[str, Any]) -> str:
    """Serialize any KeyframeSequence pose spec into valid Roblox XML (.rbxmx) for Open Cloud or Studio."""
    ref_counter = 0

    def next_ref() -> str:
        nonlocal ref_counter
        ref_counter += 1
        return f"RBX{ref_counter}"

    priority_val = PRIORITY_ENUM.get(str(spec.get("priority", "Action")), 2)
    loop_str = "true" if spec.get("loop", False) else "false"
    lines = [
        '<roblox xmlns:xmime="http://www.w3.org/2005/05/xmlmime" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="http://www.roblox.com/roblox.xsd" version="4">',
        f'  <Item class="KeyframeSequence" referent="{next_ref()}">',
        "    <Properties>",
        f"      <bool name=\"Loop\">{loop_str}</bool>",
        f"      <string name=\"Name\">{html.escape(anim_name)}</string>",
        f"      <token name=\"Priority\">{priority_val}</token>",
        "    </Properties>",
    ]

    for fr in spec.get("frames", []):
        kf_name = fr.get("name") or f"KF_{int(round(float(fr.get('time', 0.0)) * 1000))}"
        lines.append(f'    <Item class="Keyframe" referent="{next_ref()}">')
        lines.append("      <Properties>")
        lines.append(f"        <string name=\"Name\">{html.escape(kf_name)}</string>")
        lines.append(f"        <float name=\"Time\">{float(fr.get('time', 0.0))}</float>")
        lines.append("      </Properties>")

        poses: Dict[str, Dict[str, Any]] = dict(fr.get("poses", {}))
        # Ensure ancestor joints exist cleanly for R15 pose hierarchy
        children_map: Dict[str, List[str]] = {}
        all_nodes = set(poses.keys())
        queue = list(poses.keys())
        while queue:
            j = queue.pop()
            pj = R15_PARENTS.get(j)
            if pj:
                if pj not in all_nodes:
                    all_nodes.add(pj)
                    queue.append(pj)
                children_map.setdefault(pj, [])
                if j not in children_map[pj]:
                    children_map[pj].append(j)
            else:
                children_map.setdefault("__ROOT__", [])
                if j not in children_map["__ROOT__"]:
                    children_map["__ROOT__"].append(j)

        def write_pose(jname: str, indent: int) -> None:
            pad = " " * indent
            p = poses.get(jname, {})
            mat = _euler_xyz_matrix(float(p.get("rx", 0.0)), float(p.get("ry", 0.0)), float(p.get("rz", 0.0)))
            es = EASING_STYLE_ENUM.get(str(p.get("style", "CubicV2")), 5)
            ed = EASING_DIR_ENUM.get(str(p.get("dir", "InOut")), 2)
            lines.append(f'{pad}<Item class="Pose" referent="{next_ref()}">')
            lines.append(f"{pad}  <Properties>")
            lines.append(f"{pad}    <string name=\"Name\">{html.escape(jname)}</string>")
            lines.append(f"{pad}    <token name=\"EasingDirection\">{ed}</token>")
            lines.append(f"{pad}    <token name=\"EasingStyle\">{es}</token>")
            lines.append(f"{pad}    <float name=\"Weight\">1</float>")
            lines.append(f"{pad}    <CoordinateFrame name=\"CFrame\">")
            lines.append(f"{pad}      <X>{float(p.get('tx', 0.0))}</X><Y>{float(p.get('ty', 0.0))}</Y><Z>{float(p.get('tz', 0.0))}</Z>")
            lines.append(
                f"{pad}      <R00>{mat[0]:.6f}</R00><R01>{mat[1]:.6f}</R01><R02>{mat[2]:.6f}</R02>"
                f"<R10>{mat[3]:.6f}</R10><R11>{mat[4]:.6f}</R11><R12>{mat[5]:.6f}</R12>"
                f"<R20>{mat[6]:.6f}</R20><R21>{mat[7]:.6f}</R21><R22>{mat[8]:.6f}</R22>"
            )
            lines.append(f"{pad}    </CoordinateFrame>")
            lines.append(f"{pad}  </Properties>")
            for ch in children_map.get(jname, []):
                write_pose(ch, indent + 2)
            lines.append(f"{pad}</Item>")

        for root_joint in children_map.get("__ROOT__", []):
            write_pose(root_joint, 6)

        lines.append("    </Item>")

    lines.append("  </Item>")
    lines.append("</roblox>")
    return "\n".join(lines) + "\n"


def export_preset_to_rbxmx(anim_name: str, output_path: str) -> Dict[str, Any]:
    """Export one of the built-in animation presets as a .rbxmx XML KeyframeSequence file."""
    if anim_name not in PY_ANIM_PRESETS:
        raise ValueError(f"Unknown preset {anim_name!r}. Choose from {list(PY_ANIM_PRESETS.keys())}")
    xml_text = spec_to_rbxmx_xml(anim_name, PY_ANIM_PRESETS[anim_name])
    out = Path(output_path).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(xml_text, encoding="utf-8")
    return {"anim_name": anim_name, "rbxmx_path": str(out), "bytes": len(xml_text)}


def generate_forge_animations_luau() -> str:
    """Return a complete, production-ready Roblox Luau ModuleScript (`ForgeAnimations`)."""
    return '''-- ForgeAnimations (Generated by RobloxForge — Zero-Credit Local KeyframeSequence Engine)
-- Builds real Roblox KeyframeSequence instances + registers them locally via KeyframeSequenceProvider
-- so Animator:LoadAnimation() plays smooth blended AnimationTracks in Studio with ZERO upload cost!

local KeyframeSequenceProvider = game:GetService("KeyframeSequenceProvider")

local ForgeAnimations = {}
local registeredIds: { [string]: string } = {}
local sequenceCache: { [string]: KeyframeSequence } = {}

type PoseSpec = {
	rx: number?,
	ry: number?,
	rz: number?,
	tx: number?,
	ty: number?,
	tz: number?,
	style: Enum.PoseEasingStyle?,
	dir: Enum.PoseEasingDirection?,
}

type FrameSpec = {
	time: number,
	name: string?,
	poses: { [string]: PoseSpec },
}

type AnimSpec = {
	loop: boolean,
	priority: Enum.AnimationPriority,
	frames: { FrameSpec },
}

-- R15 Joint Parent Hierarchy (required so Roblox Pose trees match R15 Motor6D chains!)
local R15_PARENTS: { [string]: string } = {
	LowerTorso = "HumanoidRootPart",
	UpperTorso = "LowerTorso",
	Head = "UpperTorso",
	LeftUpperArm = "UpperTorso",
	LeftLowerArm = "LeftUpperArm",
	LeftHand = "LeftLowerArm",
	RightUpperArm = "UpperTorso",
	RightLowerArm = "RightUpperArm",
	RightHand = "RightLowerArm",
	LeftUpperLeg = "LowerTorso",
	LeftLowerLeg = "LeftUpperLeg",
	LeftFoot = "LeftLowerLeg",
	RightUpperLeg = "LowerTorso",
	RightLowerLeg = "RightUpperLeg",
	RightFoot = "RightLowerLeg",
}

local function makePoseCF(spec: PoseSpec): CFrame
	local tx, ty, tz = spec.tx or 0, spec.ty or 0, spec.tz or 0
	local rx, ry, rz = math.rad(spec.rx or 0), math.rad(spec.ry or 0), math.rad(spec.rz or 0)
	return CFrame.new(tx, ty, tz) * CFrame.Angles(rx, ry, rz)
end

-- Build a real Roblox KeyframeSequence instance from declarative pose specs
function ForgeAnimations.CreateKeyframeSequence(animName: string, spec: AnimSpec): KeyframeSequence
	local ks = Instance.new("KeyframeSequence")
	ks.Name = animName
	ks.Loop = spec.loop
	ks.Priority = spec.priority

	for _, fr in ipairs(spec.frames) do
		local kf = Instance.new("Keyframe")
		kf.Time = fr.time
		kf.Name = fr.name or ("KF_" .. tostring(math.floor(fr.time * 1000)))
		kf.Parent = ks

		local poseNodes: { [string]: Pose } = {}
		local function ensureNode(jointName: string): Pose
			if poseNodes[jointName] then
				return poseNodes[jointName]
			end
			local p = Instance.new("Pose")
			p.Name = jointName
			p.Weight = 1
			p.CFrame = CFrame.identity
			poseNodes[jointName] = p
			local parentJoint = R15_PARENTS[jointName]
			if parentJoint then
				p.Parent = ensureNode(parentJoint)
			else
				p.Parent = kf
			end
			return p
		end

		for jointName, pSpec in pairs(fr.poses) do
			local node = ensureNode(jointName)
			node.CFrame = makePoseCF(pSpec)
			node.EasingStyle = pSpec.style or Enum.PoseEasingStyle.Cubic
			node.EasingDirection = pSpec.dir or Enum.PoseEasingDirection.InOut
		end
	end

	return ks
end

-- Built-in 60fps-grade R15 Animation Presets
ForgeAnimations.Presets = {
	ThrowWindup = {
		loop = true,
		priority = Enum.AnimationPriority.Action,
		frames = {
			{
				time = 0.00,
				poses = {
					LowerTorso = { ry = -16 },
					UpperTorso = { ry = -18, rx = -6 },
					RightUpperArm = { rx = 132, rz = -18 },
					RightLowerArm = { rx = 34 },
					LeftUpperArm = { rx = 36, rz = 16 },
				},
			},
			{
				time = 0.45,
				poses = {
					LowerTorso = { ry = -18, ty = 0.06 },
					UpperTorso = { ry = -22, rx = -9 },
					RightUpperArm = { rx = 140, rz = -22 },
					RightLowerArm = { rx = 40 },
					LeftUpperArm = { rx = 42, rz = 20 },
				},
			},
			{
				time = 0.90,
				poses = {
					LowerTorso = { ry = -16 },
					UpperTorso = { ry = -18, rx = -6 },
					RightUpperArm = { rx = 132, rz = -18 },
					RightLowerArm = { rx = 34 },
					LeftUpperArm = { rx = 36, rz = 16 },
				},
			},
		},
	},

	ThrowPitch = {
		loop = false,
		priority = Enum.AnimationPriority.Action2,
		frames = {
			{
				time = 0.00,
				name = "WindupPeak",
				poses = {
					LowerTorso = { ry = -24 },
					UpperTorso = { ry = -28, rx = -12 },
					RightUpperArm = { rx = 148, rz = -24 },
					RightLowerArm = { rx = 42 },
					LeftUpperArm = { rx = 44, rz = 18 },
				},
			},
			{
				time = 0.16,
				name = "Release",
				poses = {
					LowerTorso = { ry = 22 },
					UpperTorso = { ry = 32, rx = 16 },
					RightUpperArm = { rx = -48, rz = 14, style = Enum.PoseEasingStyle.Cubic, dir = Enum.PoseEasingDirection.Out },
					RightLowerArm = { rx = 8 },
					LeftUpperArm = { rx = -32, rz = 24 },
				},
			},
			{
				time = 0.40,
				name = "FollowThrough",
				poses = {
					LowerTorso = { ry = 0 },
					UpperTorso = { ry = 0, rx = 0 },
					RightUpperArm = { rx = 0, rz = 0 },
					RightLowerArm = { rx = 0 },
					LeftUpperArm = { rx = 0, rz = 0 },
				},
			},
		},
	},

	VictoryBounce = {
		loop = true,
		priority = Enum.AnimationPriority.Action,
		frames = {
			{
				time = 0.00,
				poses = {
					LowerTorso = { ty = 0 },
					LeftUpperArm = { rx = 25, rz = 16 },
					RightUpperArm = { rx = 25, rz = -16 },
				},
			},
			{
				time = 0.22,
				poses = {
					LowerTorso = { ty = 0.75, style = Enum.PoseEasingStyle.Cubic, dir = Enum.PoseEasingDirection.Out },
					UpperTorso = { rx = -8 },
					Head = { rx = -10 },
					LeftUpperArm = { rx = 152, rz = 24 },
					RightUpperArm = { rx = 152, rz = -24 },
					LeftUpperLeg = { rx = -24 },
					RightUpperLeg = { rx = -24 },
				},
			},
			{
				time = 0.45,
				poses = {
					LowerTorso = { ty = 0, style = Enum.PoseEasingStyle.Bounce, dir = Enum.PoseEasingDirection.Out },
					UpperTorso = { rx = 4 },
					LeftUpperArm = { rx = 35, rz = 18 },
					RightUpperArm = { rx = 35, rz = -18 },
				},
			},
		},
	},

	AttackSlam = {
		loop = false,
		priority = Enum.AnimationPriority.Action2,
		frames = {
			{
				time = 0.00,
				poses = {
					UpperTorso = { rx = -18 },
					LeftUpperArm = { rx = 148, rz = 14 },
					RightUpperArm = { rx = 148, rz = -14 },
				},
			},
			{
				time = 0.20,
				name = "Impact",
				poses = {
					LowerTorso = { ty = -0.35 },
					UpperTorso = { rx = 34, style = Enum.PoseEasingStyle.Cubic, dir = Enum.PoseEasingDirection.In },
					LeftUpperArm = { rx = -42, rz = 8 },
					RightUpperArm = { rx = -42, rz = -8 },
				},
			},
			{
				time = 0.52,
				poses = {
					LowerTorso = { ty = 0 },
					UpperTorso = { rx = 0 },
					LeftUpperArm = { rx = 0, rz = 0 },
					RightUpperArm = { rx = 0, rz = 0 },
				},
			},
		},
	},

	CarryHold = {
		loop = true,
		priority = Enum.AnimationPriority.Action,
		frames = {
			{
				time = 0.00,
				poses = {
					RightUpperArm = { rx = 82, rz = -8 },
					RightLowerArm = { rx = 16 },
				},
			},
			{
				time = 0.55,
				poses = {
					RightUpperArm = { rx = 88, rz = -6 },
					RightLowerArm = { rx = 20 },
				},
			},
			{
				time = 1.10,
				poses = {
					RightUpperArm = { rx = 82, rz = -8 },
					RightLowerArm = { rx = 16 },
				},
			},
		},
	},
}

-- Build all preset KeyframeSequences into storageFolder (optional) and register locally for instant Studio playback
function ForgeAnimations.BuildAndRegisterAll(storageFolder: Instance?): { [string]: string }
	for name, spec in pairs(ForgeAnimations.Presets) do
		local ks = sequenceCache[name]
		if not ks or not ks.Parent then
			if storageFolder then
				local existing = storageFolder:FindFirstChild(name)
				if existing and existing:IsA("KeyframeSequence") then
					existing:Destroy()
				end
			end
			ks = ForgeAnimations.CreateKeyframeSequence(name, spec)
			if storageFolder then
				ks.Parent = storageFolder
			end
			sequenceCache[name] = ks
		end
		if not registeredIds[name] then
			local ok, assetId = pcall(function()
				return KeyframeSequenceProvider:RegisterKeyframeSequence(ks)
			end)
			if ok and assetId then
				registeredIds[name] = assetId
			end
		end
	end
	return registeredIds
end

-- Play a registered Forge animation on any R15 Humanoid / Animator
function ForgeAnimations.Play(humanoid: Humanoid, animName: string, fadeTime: number?, speed: number?): AnimationTrack?
	if not registeredIds[animName] then
		ForgeAnimations.BuildAndRegisterAll(nil)
	end
	local assetId = registeredIds[animName]
	if not assetId then
		return nil
	end
	local animator = humanoid:FindFirstChildOfClass("Animator")
	if not animator then
		animator = Instance.new("Animator")
		animator.Parent = humanoid
	end
	local anim = Instance.new("Animation")
	anim.Name = "ForgeAnim_" .. animName
	anim.AnimationId = assetId
	local track = animator:LoadAnimation(anim)
	track:Play(fadeTime or 0.12, 1, speed or 1)
	anim:Destroy()
	return track
end

return ForgeAnimations
'''


def generate_playtest_bot_luau(steps_json: str | None = None) -> str:
    """Return a Client-side Playtest Automation harness for Roblox_Studio MCP `execute_luau`."""
    return '''-- ForgePlaytestBot — Local Automated Playtest & Telemetry Runner (no paid credits)
-- Run inside Roblox_Studio MCP `execute_luau` (datamodel_type = "Client") during Play mode!
local Players = game:GetService("Players")
local VirtualInputManager = game:GetService("VirtualInputManager")

local player = Players.LocalPlayer
local pg = player:WaitForChild("PlayerGui")

local Bot = {}

function Bot.GetState()
	local char = player.Character
	local hrp = char and char:FindFirstChild("HumanoidRootPart")
	local visibleGuis = {}
	for _, sg in ipairs(pg:GetChildren()) do
		if sg:IsA("ScreenGui") and sg.Enabled then
			for _, f in ipairs(sg:GetChildren()) do
				if f:IsA("GuiObject") and f.Visible then
					table.insert(visibleGuis, sg.Name .. "." .. f.Name)
				end
			end
		end
	end
	return {
		pos = hrp and { math.round(hrp.Position.X*10)/10, math.round(hrp.Position.Y*10)/10, math.round(hrp.Position.Z*10)/10 } or nil,
		cameraZoom = player.CameraMaxZoomDistance,
		visibleTopFrames = visibleGuis,
	}
end

function Bot.ClickButtonByName(btnName)
	local target = pg:FindFirstChild(btnName, true)
	if not (target and target:IsA("GuiButton")) then
		return false, "Button not found: " .. tostring(btnName)
	end
	local GuiService = game:GetService("GuiService")
	local tl = GuiService:GetGuiInset()
	local absPos = target.AbsolutePosition
	local absSize = target.AbsoluteSize
	local cx = absPos.X + absSize.X * 0.5 + tl.X
	local cy = absPos.Y + absSize.Y * 0.5 + tl.Y
	local ok = pcall(function()
		VirtualInputManager:SendMouseButtonEvent(cx, cy, 0, true, game, 1)
		task.wait(0.06)
		VirtualInputManager:SendMouseButtonEvent(cx, cy, 0, false, game, 1)
	end)
	if ok then
		return true, string.format("Clicked %s at (%.0f, %.0f)", btnName, cx, cy)
	end
	return false, string.format("USE_MCP_USER_MOUSE_INPUT at (%.0f, %.0f) — VIM restricted in execute_luau", cx, cy)
end

function Bot.GetButtonTargets(buttonNames)
	local GuiService = game:GetService("GuiService")
	local tl = GuiService:GetGuiInset()
	local targets = {}
	for _, btnName in ipairs(buttonNames or {}) do
		local target = pg:FindFirstChild(btnName, true)
		if target and target:IsA("GuiButton") then
			table.insert(targets, {
				name = btnName,
				visible = target.Visible,
				x = math.round(target.AbsolutePosition.X + target.AbsoluteSize.X * 0.5 + tl.X),
				y = math.round(target.AbsolutePosition.Y + target.AbsoluteSize.Y * 0.5 + tl.Y),
			})
		end
	end
	return targets
end

function Bot.MoveTo(x, y, z)
	local char = player.Character
	local hrp = char and char:FindFirstChild("HumanoidRootPart")
	if not hrp then return false, "No HumanoidRootPart" end
	hrp.CFrame = CFrame.new(x, y, z)
	return true, string.format("Moved to (%.1f, %.1f, %.1f)", x, y, z)
end

function Bot.RaycastGround()
	local char = player.Character
	local hrp = char and char:FindFirstChild("HumanoidRootPart")
	if not hrp then return "No HRP" end
	local rp = RaycastParams.new()
	rp.FilterType = Enum.RaycastFilterType.Exclude
	rp.FilterDescendantsInstances = { char }
	local hit = workspace:Raycast(hrp.Position, Vector3.new(0, -25, 0), rp)
	if not hit then return "GROUND_MISS" end
	return string.format("%s(CanCollide=%s, Tr=%.2f)", hit.Instance.Name, tostring(hit.Instance.CanCollide), hit.Instance.Transparency)
end

return Bot
'''


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate Roblox KeyframeSequence, .rbxmx & Playtest Bot Luau modules")
    ap.add_argument("kind", choices=["animations", "playtest-bot", "rbxmx"])
    ap.add_argument("--preset", choices=list(PY_ANIM_PRESETS.keys()), default="ThrowPitch", help="Preset name for kind=rbxmx")
    ap.add_argument("--out", default=None, help="Optional output file path (.luau or .rbxmx)")
    args = ap.parse_args()

    if args.kind == "rbxmx":
        out_path = args.out or f"assets/anims/{args.preset}.rbxmx"
        print(json.dumps(export_preset_to_rbxmx(args.preset, out_path), indent=2))
        return 0

    src = generate_forge_animations_luau() if args.kind == "animations" else generate_playtest_bot_luau()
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
