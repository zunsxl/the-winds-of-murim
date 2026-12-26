"""Seamless texture authoring in physical units. numpy, scipy and Pillow only.

Everything works on a periodic tile. Heights are metres, albedo is linear light, image row 0 is the top (Blender +V, up
a wall). Normals follow the DirectX convention that Unreal expects: +Y points down the image.
"""
from __future__ import annotations

import zlib
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import fft as sfft
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "Staging/Crossings/Textures"
F = np.float32


def sat(x):
    return np.clip(x, 0, 1)


def ss(a, b, x):
    t = sat((x - a) / (b - a))
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    if np.ndim(a) == 3 or np.ndim(b) == 3 or np.size(a) == 3 or np.size(b) == 3:
        t = t[..., None] if np.ndim(t) == 2 else t
        a, b = np.asarray(a, F), np.asarray(b, F)
    return a + (b - a) * t


def rgb(*c):
    return np.array(c, F)


def norm01(x, lo=1.0, hi=99.0):
    a, b = np.percentile(x[::7, ::7], (lo, hi))
    return sat((x - a) / (b - a)).astype(F)


class Tile:
    """A periodic patch of surface: px wide and high, size = (metres across U, metres along V)."""

    def __init__(self, name: str, px: int, size: tuple[float, float]):
        self.name, self.px, self.size = name, px, size
        self.rng = np.random.default_rng(zlib.crc32(name.encode()))
        a = (np.arange(px, dtype=F) + .5) / px
        self.u, self.v = np.meshgrid(a * size[0], a * size[1])  # metres, v grows DOWN the image
        self.dx, self.dy = size[0] / px, size[1] / px
        self.fx = (sfft.rfftfreq(px) * px / size[0]).astype(F)[None, :]
        self.fy = (sfft.fftfreq(px) * px / size[1]).astype(F)[:, None]

    # -- noise ------------------------------------------------------------------------------------------------
    def noise(self, coarse, fine=0.0, slope=1.0, stretch=1.0, angle=0.0):
        """Band-limited Gaussian field, zero mean, unit deviation. coarse and fine are wavelengths in metres.

        slope is the spectral fall-off (0 white, 1 natural, 2 soft). stretch > 1 elongates features along V."""
        w = sfft.rfft2(self.rng.standard_normal((self.px, self.px), dtype=F), workers=2)
        c, s = np.cos(angle), np.sin(angle)
        fx, fy = self.fx * c + self.fy * s, (self.fy * c - self.fx * s) * stretch
        f = np.sqrt(fx * fx + fy * fy)
        f0 = 1 / coarse
        amp = np.where(f > 0, 1 / np.maximum(f, f0) ** (slope + 1), 0) * (1 - np.exp(-(f / f0) ** 4 * 1.5))
        if fine > 0:
            amp = amp * np.exp(-(f * fine) ** 2 * 1.2)
        out = sfft.irfft2(w * amp, s=(self.px, self.px), workers=2).astype(F)
        return (out - out.mean()) / (out.std() + 1e-9)

    def ridged(self, coarse, fine=0.0, slope=1.2, **k):
        """0 on thin connected lines, rising to about 1 away from them."""
        return np.minimum(np.abs(self.noise(coarse, fine, slope, **k)), 2) / 2

    def blur(self, x, sx, sy=None):
        sy = sx if sy is None else sy
        g = np.exp(-2 * np.pi ** 2 * ((self.fx * sx) ** 2 + (self.fy * sy) ** 2))
        return sfft.irfft2(sfft.rfft2(x.astype(F), workers=2) * g, s=x.shape, workers=2).astype(F)

    def warp(self, x, du, dv, order=1):
        """Sample x at (u + du, v + dv), metres, wrapped."""
        if x.ndim == 3:
            return np.stack([self.warp(x[..., i], du, dv, order) for i in range(x.shape[2])], -1)
        r = (self.v + dv) / self.dy - .5
        c = (self.u + du) / self.dx - .5
        return ndi.map_coordinates(x, [r, c], order=order, mode="grid-wrap", prefilter=order > 1).astype(F)

    # -- cells ------------------------------------------------------------------------------------------------
    def cells(self, cw, ch=None, jitter=.85, stagger=False, wu=0.0, wv=0.0, metric=2.0, weight=0.0, edge=True):
        """Periodic Voronoi. Returns dict: d (distance to site), e (distance to nearest edge), id, rnd (per-site
        0..1, 4 channels), lu/lv (offset from the site). Units are metres."""
        ch = ch or cw
        nx, ny = max(1, round(self.size[0] / cw)), max(1, round(self.size[1] / ch))
        if stagger and ny % 2:
            ny += 1
        cw, ch = self.size[0] / nx, self.size[1] / ny
        jit = (self.rng.random((ny, nx, 2)) - .5) * jitter
        rnd = self.rng.random((ny, nx, 4)).astype(F)
        gu, gv = (self.u + wu) / cw, (self.v + wv) / ch
        best = np.full((self.px, self.px), 1e9, F)
        near = np.zeros((self.px, self.px), np.int32)
        offs = {}
        iu, iv = np.floor(gu).astype(int), np.floor(gv).astype(int)
        cand = []
        for oy in (-1, 0, 1):
            for ox in ((-2, -1, 0, 1, 2) if stagger else (-1, 0, 1)):
                cy, cx = iv + oy, iu + ox
                ky, kx = cy % ny, cx % nx
                sh = (cy % 2) * .5 if stagger else 0
                pu = (cx + .5 + sh + jit[ky, kx, 0]) * cw - (self.u + wu)
                pv = (cy + .5 + jit[ky, kx, 1]) * ch - (self.v + wv)
                if metric == 2.0:
                    d = pu * pu + pv * pv
                else:
                    d = (np.abs(pu) ** metric + np.abs(pv) ** metric) ** (2 / metric)
                d = (d - weight * rnd[ky, kx, 0] * cw * ch).astype(F)
                cand.append((pu.astype(F), pv.astype(F), d, (ky * nx + kx).astype(np.int32)))
        lu, lv = np.zeros_like(best), np.zeros_like(best)
        for pu, pv, d, k in cand:
            m = d < best
            best = np.where(m, d, best)
            near = np.where(m, k, near)
            lu, lv = np.where(m, pu, lu), np.where(m, pv, lv)
        e = np.full_like(best, 1e9)
        if edge:
            for pu, pv, d, k in cand:
                du, dv = pu - lu, pv - lv
                ln = np.sqrt(du * du + dv * dv)
                q = np.where(ln > 1e-6, (d - best) / (2 * np.maximum(ln, 1e-6)), 1e9)
                e = np.minimum(e, q)
        flat = rnd.reshape(-1, 4)
        # lu and lv leave the warp out, so a plane or a chisel stroke drawn in them stays straight inside a ragged cell
        return dict(d=np.sqrt(np.maximum(best, 0)), e=e.astype(F), id=near, rnd=flat[near], lu=-lu - wu, lv=-lv - wv, n=nx * ny,
                    cw=cw, ch=ch)

    # -- stamping ---------------------------------------------------------------------------------------------
    def window(self, cu, cv, ru, rv):
        """Wrapped index grid and local metre offsets around a centre."""
        c0, c1 = int(np.floor((cu - ru) / self.dx)), int(np.ceil((cu + ru) / self.dx))
        r0, r1 = int(np.floor((cv - rv) / self.dy)), int(np.ceil((cv + rv) / self.dy))
        c1, r1 = min(c1, c0 + self.px), min(r1, r0 + self.px)
        cs, rs = np.arange(c0, c1), np.arange(r0, r1)
        lu = ((cs + .5) * self.dx - cu).astype(F)[None, :]
        lv = ((rs + .5) * self.dy - cv).astype(F)[:, None]
        return np.ix_(rs % self.px, cs % self.px), lu, lv

    def cracks(self, count, length, width, along=True, wander=.004, seed_pts=None):
        """Tapered splits that follow V (or U). Returns 0..1 darkness, 1 in the core."""
        out = np.zeros((self.px, self.px), F)
        for i in range(count):
            ln = self.rng.uniform(*length)
            w = self.rng.uniform(*width) * (ln / length[1]) ** .4
            cu, cv = (self.rng.random(2) * self.size) if seed_pts is None else seed_pts[i]
            f1, f2, p1, p2 = *self.rng.uniform(1.2, 3.8, 2), *self.rng.random(2) * 6.28
            a = wander * self.rng.uniform(.4, 1.3)
            ru, rv = (w * 3 + 2 * a, ln / 2) if along else (ln / 2, w * 3 + 2 * a)
            ix, lu, lv = self.window(cu, cv, ru, rv)
            t = (lv if along else lu) / (ln / 2)
            x = (lu if along else lv) - a * (np.sin(t * f1 * 2 + p1) + .5 * np.sin(t * f2 * 4 + p2))
            half = w * .5 * np.sqrt(np.maximum(1 - t * t, 0)) * (.75 + .25 * np.sin(t * 9 * f2 + p1))
            px = self.dx if along else self.dy
            out[ix] = np.maximum(out[ix], sat((half - np.abs(x)) / px + .5) * sat(half / px * 1.6))
        return out

    # -- surface analysis -------------------------------------------------------------------------------------
    def normal(self, h, strength=1.0):
        gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * self.dx) * strength
        gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * self.dy) * strength
        n = np.stack([-gx, -gy, np.ones_like(gx)], -1)
        return n / np.linalg.norm(n, axis=-1, keepdims=True)

    def ao(self, h, scales=(.004, .015, .05), k=1.0):
        out = np.ones_like(h)
        for s in scales:
            out *= 1 - sat(k * (self.blur(h, s) - h) / s * 1.4) * .75
        return out.astype(F)

    def cavity(self, h, s):
        """Positive in hollows, negative on crests, in units of the local deviation."""
        d = self.blur(h, s) - h
        return d / (d.std() + 1e-9)


# -- output -----------------------------------------------------------------------------------------------------
def srgb(x):
    x = sat(x)
    return np.where(x <= .0031308, x * 12.92, 1.055 * np.power(np.maximum(x, 1e-6), 1 / 2.4) - .055)


def unsrgb(x):
    return np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)


def lum(c):
    return c[..., 0] * .2126 + c[..., 1] * .7152 + c[..., 2] * .0722


def to8(x, seed=1):
    d = np.random.default_rng(seed).random(x.shape, dtype=F) - .5
    return np.clip(np.floor(x * 255 + .5 + d * .8), 0, 255).astype(np.uint8)


def save(tile: Tile, albedo, height, rough, ao=None, metal=None, alpha=None, nstrength=1.0, normal=None, hrange=None):
    """Write T_<Slot>_{D,N,ORM}. D alpha carries the blend height (or the cutout). ORM = occlusion, roughness, B."""
    OUT.mkdir(parents=True, exist_ok=True)
    # Unreal repaints the colour of PNG pixels whose alpha is exactly 0, so a height never reaches it.
    a = np.maximum(norm01(height, .5, 99.5), .012) if alpha is None else alpha
    ao = tile.ao(height) if ao is None else ao
    n = tile.normal(height, nstrength) if normal is None else normal
    z = np.zeros_like(rough) if metal is None else metal
    name = tile.name
    Image.fromarray(np.dstack([to8(srgb(albedo)), to8(a)]), "RGBA").save(OUT / f"T_{name}_D.png", compress_level=4)
    Image.fromarray(to8(n * .5 + .5), "RGB").save(OUT / f"T_{name}_N.png", compress_level=4)
    Image.fromarray(np.dstack([to8(ao), to8(rough), to8(z)]), "RGB").save(OUT / f"T_{name}_ORM.png", compress_level=4)
    m = albedo.reshape(-1, 3)[::17]
    lo, hi = np.percentile(lum(m), (3, 97))
    print(f"{name:18s} {tile.px}px {tile.size[0]:g}x{tile.size[1]:g} m  lin mean {m.mean(0).round(3).tolist()}  "
          f"Y3-97 {lo:.3f}-{hi:.3f}  rough {rough.mean():.2f} [{np.percentile(rough,3):.2f},{np.percentile(rough,97):.2f}]  "
          f"slope {np.degrees(np.arccos(np.clip(n[...,2],-1,1))).mean():.1f} deg", flush=True)
