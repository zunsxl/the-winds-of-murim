"""Lit previews of the texture sets, without Blender or Unreal.

  python tools/shuangjin/surface/look.py Slot [Slot ...]      writes Saved/Previews/surface/<Slot>.png

Left: the tile repeated 3 x 3 under a raking sun. Right: a crop at one texel per pixel, raking sun above, wet below.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.shuangjin.surface.tex import OUT, ROOT, sat, srgb, unsrgb  # noqa: E402

DEST = ROOT / "Saved/Previews/surface"


def load(slot, px=None):
    out = []
    for s in ("D", "N", "ORM"):
        im = Image.open(OUT / f"T_{slot}_{s}.png")
        if px and im.width != px:
            im = im.resize((px, px), Image.BOX)
        out.append(np.asarray(im, np.float32) / 255)
    d, n, orm = out
    n = n * 2 - 1
    return unsrgb(d[..., :3]), n / np.linalg.norm(n, axis=-1, keepdims=True), orm


def shade(alb, n, orm, sun=(-.55, -.6, .58), view=(0, .45, .9), exposure=1.35, wet=0.0, metal=False):
    l, v = np.array(sun, np.float32), np.array(view, np.float32)
    l, v = l / np.linalg.norm(l), v / np.linalg.norm(v)
    h = (l + v) / np.linalg.norm(l + v)
    r = np.clip(orm[..., 1] * (1 - .7 * wet), .06, 1)
    alb = alb * (1 - .45 * wet)
    a2 = r ** 4
    nl, nh, nv = sat(n @ l), sat(n @ h), sat(n @ v)
    d = a2 / (np.pi * (nh * nh * (a2 - 1) + 1) ** 2)
    k = (r + 1) ** 2 / 8
    g = 1 / ((nl * (1 - k) + k) * (nv * (1 - k) + k) * 4 + 1e-4)
    m = orm[..., 2:3] if metal else np.zeros_like(orm[..., 2:3])
    f0 = .04 * (1 - m) + alb * m
    spec = (d * g)[..., None] * f0
    up = -n[..., 1]
    sky = (np.array([.62, .72, .86]) * (.6 + .25 * up[..., None] + .15 * n[..., 2:3])) * orm[..., :1]
    fres = (f0 + (1 - f0) * (1 - nv[..., None]) ** 5) * (1 - r[..., None]) ** 1.5 * .8
    out = alb * (1 - m) * (np.array([1.0, .93, .82]) * nl[..., None] * 1.9 + sky * .75) + spec * 2.2 * nl[..., None] + sky * fres
    x = out * exposure * .62
    x = x * (2.51 * x + .03) / (x * (2.43 * x + .59) + .14)
    return sat(srgb(x))


def sheet(slot, metal=False):
    from tools.shuangjin.surface.build_textures import SIZES
    ratio = SIZES.get(slot, 1.0)                       # height / width of one tile in metres
    n = 420
    big = [np.asarray(x) for x in load(slot)]
    px = big[0].shape[0]

    def fit(x, w, h):                                  # box filter by averaging, enough for a preview
        im = [Image.fromarray(x[..., i]).resize((w, h), Image.BOX if w < x.shape[1] else Image.BILINEAR) for i in range(3)]
        return np.dstack([np.asarray(i) for i in im])

    rows = int(np.ceil(3 / ratio))
    left = shade(*[np.tile(fit(x, n, int(n * ratio)), (rows, 3, 1))[:1024, :1024] for x in big], metal=metal)
    left = np.pad(left, ((0, 1024 - left.shape[0]), (0, 0), (0, 0)))
    w = 1024 if px > 1024 else 512
    h = int(round(w / 2 / ratio))
    y, x = px // 5, px // 4
    crop = [np.roll(f, (-y, -x), (0, 1)) for f in big]
    part = [shade(*[fit(c[k * h:(k + 1) * h, :w], w, w // 2) for c in crop], wet=k, metal=metal) for k in (0, 1)]
    right = np.vstack(part)
    if w == 512:
        right = right.repeat(2, 0).repeat(2, 1)
    im = np.hstack([left, right])
    DEST.mkdir(parents=True, exist_ok=True)
    Image.fromarray((im * 255 + .5).astype(np.uint8)).save(DEST / f"{slot}.png")


def atlas(slot):
    """The cutout over neutral sky grey, with cell lines."""
    full = load(slot, 1024)
    a = np.asarray(Image.open(OUT / f"T_{slot}_D.png").resize((1024, 1024), Image.BOX), np.float32)[..., 3:] / 255
    im = shade(*full, sun=(-.4, -.5, .8), exposure=2.2) * a + np.array([.55, .58, .60]) * (1 - a)
    im[::256] = im[:, ::256] = .3
    DEST.mkdir(parents=True, exist_ok=True)
    Image.fromarray((sat(im) * 255 + .5).astype(np.uint8)).save(DEST / f"{slot}.png")


def contact(slots, out="contact"):
    """One grid of small flat-lit tiles, 2 x 2 repeats each, for value comparison between slots."""
    cells = []
    for s in slots:
        t = shade(*[np.tile(x, (2, 2, 1)) for x in load(s, 160)], metal=s in ("Iron", "Bronze"))
        cells.append(t)
    while len(cells) % 7:
        cells.append(np.zeros_like(cells[0]))
    rows = [np.hstack(cells[i:i + 7]) for i in range(0, len(cells), 7)]
    Image.fromarray((np.vstack(rows) * 255).astype(np.uint8)).save(DEST / f"{out}.png")


if __name__ == "__main__":
    for s in sys.argv[1:]:
        sheet(s, s in ("Iron", "Bronze"))
