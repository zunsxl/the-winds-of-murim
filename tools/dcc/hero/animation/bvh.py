"""Read a BVH file as untrusted text and return global joint positions and rotations, using NumPy alone.

The result is in centimetres in the character's own frame: +X forward, +Y left, +Z up. BVH files here are Y up.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

MAX_BYTES = 8_000_000
MAX_JOINTS = 200
# BVH is Y up with +Z towards the viewer. Forward is found per clip, so this only stands the figure up.
STAND = np.array([[0., 0., 1.], [1., 0., 0.], [0., 1., 0.]])


@dataclass
class Joint:
    name: str
    parent: int
    offset: np.ndarray
    channels: list[str]


@dataclass
class Motion:
    names: list[str]
    parents: list[int]
    offsets: np.ndarray  # joints x 3, in the parent's frame
    fps: float
    position: np.ndarray  # frames x joints x 3
    rotation: np.ndarray  # frames x joints x 3 x 3, global

    def index(self, name: str) -> int:
        return self.names.index(name)

    def at(self, name: str) -> np.ndarray:
        return self.position[:, self.index(name)]


def axis_rotation(axis: str, degrees: np.ndarray) -> np.ndarray:
    a = np.radians(degrees)
    c, s, o, i = np.cos(a), np.sin(a), np.zeros_like(a), np.ones_like(a)
    rows = {"X": [i, o, o, o, c, -s, o, s, c],
            "Y": [c, o, s, o, i, o, -s, o, c],
            "Z": [c, -s, o, s, c, o, o, o, i]}[axis]
    return np.stack(rows, -1).reshape(*a.shape, 3, 3)


def hierarchy(tokens: list[str], at: int) -> tuple[list[Joint], int]:
    joints: list[Joint] = []
    stack: list[int] = []
    pending: tuple[str, bool] | None = None
    ends = 0
    while tokens[at] != "MOTION":
        word = tokens[at]
        if word in ("ROOT", "JOINT"):
            pending = (tokens[at + 1], True)
            at += 2
        elif word == "End":
            ends += 1
            pending = (f"end_{ends}", False)
            at += 2
        elif word == "{":
            if pending is None or len(joints) >= MAX_JOINTS:
                raise ValueError("Unexpected BVH block")
            joints.append(Joint(pending[0], stack[-1] if stack else -1, np.zeros(3), []))
            stack.append(len(joints) - 1)
            pending = None
            at += 1
        elif word == "}":
            stack.pop()
            at += 1
        elif word == "OFFSET":
            joints[stack[-1]].offset = np.array([float(k) for k in tokens[at + 1:at + 4]])
            at += 4
        elif word == "CHANNELS":
            n = int(tokens[at + 1])
            joints[stack[-1]].channels = tokens[at + 2:at + 2 + n]
            at += 2 + n
        else:
            raise ValueError(f"Unexpected BVH word {word[:40]!r}")
    return joints, at


def load(path: Path) -> Motion:
    if path.stat().st_size > MAX_BYTES:
        raise ValueError(f"{path.name} is larger than expected")
    tokens = path.read_text(encoding="ascii").split()
    joints, at = hierarchy(tokens, tokens.index("HIERARCHY") + 1)
    frames = int(tokens[at + 2])
    step = float(tokens[at + 5])
    data = np.array(tokens[at + 6:], dtype=float).reshape(frames, -1)
    if data.shape[1] != sum(len(j.channels) for j in joints) or not np.isfinite(data).all():
        raise ValueError(f"{path.name} has a broken motion block")
    position = np.zeros((frames, len(joints), 3))
    rotation = np.zeros((frames, len(joints), 3, 3))
    column = 0
    for i, joint in enumerate(joints):
        local = np.broadcast_to(np.eye(3), (frames, 3, 3)).copy()
        shift = np.broadcast_to(joint.offset, (frames, 3)).copy()
        for channel in joint.channels:
            value = data[:, column]
            column += 1
            if channel.endswith("position"):
                shift[:, "XYZ".index(channel[0])] = value
            else:
                local = local @ axis_rotation(channel[0], value)
        if joint.parent < 0:
            position[:, i], rotation[:, i] = shift, local
        else:
            above = rotation[:, joint.parent]
            position[:, i] = position[:, joint.parent] + np.einsum("fij,fj->fi", above, shift)
            rotation[:, i] = above @ local
    turn = STAND
    return Motion([j.name for j in joints], [j.parent for j in joints], np.array([j.offset for j in joints]) @ turn.T,
                  1. / step, position @ turn.T, turn @ rotation @ turn.T)
