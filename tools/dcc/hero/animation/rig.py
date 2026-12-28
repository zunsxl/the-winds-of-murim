"""Hua Yan's 89 joints as NumPy arrays, in centimetres with +X forward, +Y left and +Z up.

A pose is `turn`, the rotation of every joint away from its bind pose in character space, plus the pelvis position.
Bind offsets never change, so a pose cannot stretch a bone.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

# Blender armature space faces -Y with the left hand on +X.
FROM_BLENDER = np.array([[0., -1., 0.], [1., 0., 0.], [0., 0., 1.]])
SIDES = {"l": 1., "r": -1.}
FLIP = np.diag([1., -1., 1.])


def unit(v: np.ndarray) -> np.ndarray:
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def about(axis, degrees) -> np.ndarray:
    """Rotation matrices about a fixed or per-frame axis. Angles may be an array."""
    a = np.radians(np.asarray(degrees, float))
    k = unit(np.broadcast_to(np.asarray(axis, float), (*a.shape, 3)))
    x, y, z = k[..., 0], k[..., 1], k[..., 2]
    o = np.zeros_like(x)
    cross = np.stack([o, -z, y, z, o, -x, -y, x, o], -1).reshape(*x.shape, 3, 3)
    s, c = np.sin(a)[..., None, None], np.cos(a)[..., None, None]
    return np.eye(3) + s * cross + (1. - c) * (cross @ cross)


def between(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Smallest rotation taking direction a to direction b."""
    a, b = np.broadcast_arrays(unit(np.asarray(a, float)), unit(np.asarray(b, float)))
    axis = np.cross(a, b)
    s = np.linalg.norm(axis, axis=-1)
    angle = np.degrees(np.arctan2(s, (a * b).sum(-1)))
    safe = np.where(s[..., None] > 1e-9, axis, np.array([0., 0., 1.]))
    return about(safe, angle)


def log(r: np.ndarray) -> np.ndarray:
    """Rotation vectors in radians."""
    w = np.stack([r[..., 2, 1] - r[..., 1, 2], r[..., 0, 2] - r[..., 2, 0], r[..., 1, 0] - r[..., 0, 1]], -1)
    s = np.linalg.norm(w, axis=-1) / 2.
    c = (np.trace(r, axis1=-2, axis2=-1) - 1.) / 2.
    a = np.arctan2(s, c)
    return w * np.where(s > 1e-7, a / np.maximum(2. * s, 1e-12), .5)[..., None]


def exp(v: np.ndarray) -> np.ndarray:
    a = np.linalg.norm(v, axis=-1)
    axis = np.where(a[..., None] > 1e-12, v, np.array([0., 0., 1.]))
    return about(axis, np.degrees(a))


def blend(a: np.ndarray, b: np.ndarray, t) -> np.ndarray:
    """Rotate from a towards b along the shortest arc."""
    t = np.asarray(t, float)
    return a @ exp(log(np.swapaxes(a, -1, -2) @ b) * t[..., None])


def twist(r: np.ndarray, axis: np.ndarray) -> np.ndarray:
    """Signed rotation in degrees about a unit axis, taken from the swing-twist split."""
    v = log(r)
    a = np.linalg.norm(v, axis=-1)
    half = np.where(a > 1e-9, np.sin(a / 2.) / np.maximum(a, 1e-9), .5)
    return np.degrees(2. * np.arctan2((v * axis).sum(-1) * half, np.cos(a / 2.)))


class Rig:
    def __init__(self, path: Path):
        rows = json.loads(Path(path).read_text(encoding="utf8"))
        self.names = [k["name"] for k in rows]
        self.index = {k: i for i, k in enumerate(self.names)}
        self.parents = [self.index[k["parent"]] if k["parent"] else -1 for k in rows]
        bind = np.array([k["m"] for k in rows])
        self.head = bind[:, :3, 3] @ FROM_BLENDER.T * 100.
        self.rest = FROM_BLENDER @ bind[:, :3, :3]
        self.leg = {s: (self.span(f"thigh_{s}", f"calf_{s}"), self.span(f"calf_{s}", f"foot_{s}")) for s in SIDES}

    def span(self, a: str, b: str) -> float:
        return float(np.linalg.norm(self.head[self.index[a]] - self.head[self.index[b]]))

    def offset(self, a: str, b: str) -> np.ndarray:
        """Bind vector from joint a to joint b."""
        return self.head[self.index[b]] - self.head[self.index[a]]

    def forward(self, turn: np.ndarray, pelvis: np.ndarray) -> np.ndarray:
        """Joint positions, frames x joints x 3. Joints under the root stay at bind except the pelvis."""
        at = np.empty((*turn.shape[:2], 3))
        for j, p in enumerate(self.parents):
            if self.names[j] == "pelvis":
                at[:, j] = pelvis
            elif p < 0:
                at[:, j] = self.head[j]
            else:
                at[:, j] = at[:, p] + np.einsum("fij,j->fi", turn[:, p], self.head[j] - self.head[p])
        return at

    def mirrored(self, turn: np.ndarray) -> np.ndarray:
        """The same pose with left and right exchanged."""
        if not hasattr(self, "_swap"):
            other = {"_l": "_r", "_r": "_l"}
            self._swap = [self.index[n[:-2] + other[n[-2:]]] if n[-2:] in other else i for i, n in enumerate(self.names)]
        return FLIP @ turn[:, self._swap] @ FLIP

    def follow(self, turn: np.ndarray, *children: str) -> None:
        """Give each listed joint and everything under it its parent's rotation. Parents come first in the list."""
        chosen = {self.index[c] for c in children}
        for j, p in enumerate(self.parents):
            if j in chosen or p in chosen:
                turn[:, j] = turn[:, p]
                chosen.add(j)
