"""Skin the real mesh with NumPy and draw it without Blender, for quick frame-by-frame checks between exports."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from rig import FROM_BLENDER, Rig

VIEWS = {"side": 0., "front": -90., "rear": 90., "quarter": -45., "far": 180.}


class Body:
    """Mesh arrays written by dump_rig.py, sampled densely enough to fill every pixel."""

    def __init__(self, path: Path, rig: Rig, spacing_cm: float = .42):
        data = np.load(path)
        if [str(k) for k in data["names"][:89]] != rig.names:
            raise ValueError("Mesh and rig differ")
        self.rig = rig
        self.v = data["BodyClean|v"] @ FROM_BLENDER.T * 100.
        self.tri = data["BodyClean|t"]
        self.joint, self.weight = data["BodyClean|J"], data["BodyClean|W"]
        self.colour, self.material = data["BodyClean|c"], data["BodyClean|m"]
        a, b, c = (self.v[self.tri[:, k]] for k in range(3))
        size = np.maximum.reduce([np.linalg.norm(a - b, axis=1), np.linalg.norm(b - c, axis=1), np.linalg.norm(c - a, axis=1)])
        n = np.clip(np.ceil(size / spacing_cm).astype(int), 1, 14)
        faces, bary = [], []
        for k in np.unique(n):
            i, j = np.meshgrid(np.arange(k), np.arange(k), indexing="ij")
            keep = i + j < k
            u, w = (i[keep] + 1 / 3) / k, (j[keep] + 1 / 3) / k
            rows = np.flatnonzero(n == k)
            faces.append(np.repeat(rows, len(u)))
            bary.append(np.tile(np.stack([1 - u - w, u, w], 1), (len(rows), 1)))
        self.face, self.bary = np.concatenate(faces), np.concatenate(bary)[..., None]
        self.sample_colour = (self.colour[self.tri[self.face]] * self.bary).sum(1)

    def pose(self, turn: np.ndarray, at: np.ndarray) -> np.ndarray:
        """Skinned vertices for one frame."""
        shift = at - (turn @ self.rig.head[..., None])[..., 0]
        out = np.zeros_like(self.v)
        for k in range(self.joint.shape[1]):
            j = self.joint[:, k]
            out += self.weight[:, k:k + 1] * ((turn[j] @ self.v[..., None])[..., 0] + shift[j])
        return out

    def draw(self, v: np.ndarray, angle: float, scale: float = 1.9, size=(230, 380), centre=(0., 0.), floor=True,
             ground=None, base: int = 24) -> Image.Image:
        """Orthographic view. Angle 0 looks from her left side, -90 from the front. Scale is pixels per centimetre."""
        a = np.radians(angle)
        right = np.array([-np.cos(a), -np.sin(a), 0.])
        view = np.array([np.sin(a), -np.cos(a), 0.])  # into the picture
        w, h = size
        corner = v[self.tri]
        n = np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0])
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        light = .38 + .62 * np.abs(n @ np.array([.35, .3, .89]) * .6 - (n @ view) * .4).clip(0, 1)
        p = (corner[self.face] * self.bary).sum(1)
        x = ((p - [centre[0], centre[1], 0.]) @ right * scale + w / 2).astype(int)
        y = (h - base - p[:, 2] * scale).astype(int)
        ok = (x >= 0) & (x < w) & (y >= 0) & (y < h)
        order = np.flatnonzero(ok)[np.argsort(-(p[ok] @ view), kind="stable")]
        image = np.full((h, w, 3), .80)
        if floor:
            image[h - base:] = .68
            image[h - base] = .3
        if ground is not None:
            for x0, x1, z in ground:  # stair treads seen side on, in centimetres along travel
                sx = sorted((np.array([x0, x1]) - centre[0]) * right[0] * scale + w / 2)
                if abs(right[0]) > .7:
                    top = int(h - base - z * scale)
                    image[max(top, 0):, max(int(sx[0]), 0):max(int(sx[1]), 0)] = .62
                    image[max(min(top, h - 1), 0), max(int(sx[0]), 0):max(int(sx[1]), 0)] = .25
        image[y[order], x[order]] = np.clip(self.sample_colour[order], 0, 1) * light[self.face[order], None] * 1.15
        return Image.fromarray((image.clip(0, 1) * 255).astype(np.uint8))


def sheet(rows: list[list[Image.Image]], labels: list[list[str]], path: Path) -> None:
    w, h = rows[0][0].size
    out = Image.new("RGB", (w * max(map(len, rows)), h * len(rows)), "white")
    pen = ImageDraw.Draw(out)
    for r, (images, text) in enumerate(zip(rows, labels)):
        for c, (image, label) in enumerate(zip(images, text)):
            out.paste(image, (c * w, r * h))
            pen.text((c * w + 5, r * h + 4), label, fill=(10, 10, 10))
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path)
