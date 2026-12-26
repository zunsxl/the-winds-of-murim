"""Deterministic value noise, numpy only."""
from __future__ import annotations

import numpy as np

_A = np.random.default_rng(20261225).random((256, 256)) * 2 * np.pi
_GX, _GY = np.cos(_A), np.sin(_A)


def value(e, s, scale: float, seed: int = 0) -> np.ndarray:
    """Gradient noise in about -1..1. Each seed turns the lattice, so creases never line up with the plan axes."""
    c, k = np.cos(0.61 + seed * 1.37), np.sin(0.61 + seed * 1.37)
    e, s = np.asarray(e, float) / scale, np.asarray(s, float) / scale
    x, y = e * c - s * k + seed * 17.31, e * k + s * c + seed * 9.77
    i, j = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    u, v = x - i, y - j
    fu, fv = u * u * u * (u * (u * 6 - 15) + 10), v * v * v * (v * (v * 6 - 15) + 10)

    def g(a, b):
        q = ((i + a + seed * 37) & 255, (j + b + seed * 71) & 255)
        return _GX[q] * (u - a) + _GY[q] * (v - b)
    return 1.55 * ((g(0, 0) * (1 - fu) + g(1, 0) * fu) * (1 - fv) + (g(0, 1) * (1 - fu) + g(1, 1) * fu) * fv)


def fbm(e, s, scale: float, octaves: int = 4, seed: int = 0, gain: float = 0.5) -> np.ndarray:
    out, amp, tot = 0.0, 1.0, 0.0
    for k in range(octaves):
        out = out + amp * value(e, s, scale / 2 ** k, seed + k)
        tot += amp
        amp *= gain
    return out / tot


def ridged(e, s, scale: float, octaves: int = 3, seed: int = 0) -> np.ndarray:
    """0..1, creases near 1."""
    w = 0.22 * scale
    e, s = e + w * value(e, s, scale * .9, seed + 90), s + w * value(e, s, scale * .9, seed + 91)
    out, amp, tot = 0.0, 1.0, 0.0
    for k in range(octaves):
        out = out + amp * (1 - np.abs(value(e, s, scale / 2 ** k, seed + k)) * 1.9)
        tot += amp
        amp *= 0.5
    return np.clip(out / tot, 0, 1)
