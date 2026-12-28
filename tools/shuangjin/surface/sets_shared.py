"""Shared masks for the master materials. Named T_SJ_*. All linear."""
from __future__ import annotations

import numpy as np
from PIL import Image

from tools.shuangjin.surface.lamps import lamps
from tools.shuangjin.surface.tex import OUT, Tile, norm01, sat, ss, to8


def flat(x):
    """Equalise to a uniform 0..1 distribution, so a threshold equals the share covered."""
    ref = np.sort(x[::3, ::3].ravel())
    return np.interp(x, ref, np.linspace(0, 1, ref.size)).astype(np.float32)


def write(name, *channels, mode=None):
    OUT.mkdir(parents=True, exist_ok=True)
    im = np.dstack([to8(c, i + 1) for i, c in enumerate(channels)])
    Image.fromarray(im[..., 0] if im.shape[2] == 1 else im, mode or {1: "L", 3: "RGB", 4: "RGBA"}[im.shape[2]]).save(
        OUT / f"T_SJ_{name}.png", compress_level=4)
    print(f"T_SJ_{name} {im.shape}", flush=True)


def macro():
    """R broad clouds, G independent clouds with detail, B speckled breakup, A soft large basins. Sampled in world space."""
    t = Tile("SJ_Macro", 1024, (1, 1))
    write("Macro", flat(t.noise(.5, .01, 1.0)), flat(t.noise(.33, .004, .8)), flat(t.noise(.08, .003, .5)), flat(t.noise(.40, .05, 2.0)))


def streaks():
    """Drips under edges. U runs along the wall, V down it, tile 2 x 4 m. R runs, G fine threads, B splash speckle."""
    t = Tile("SJ_Streaks", 1024, (2.0, 4.0))
    run = np.zeros((1024, 1024), np.float32)
    for _ in range(420):
        ln, w = t.rng.uniform(.25, 2.2), t.rng.uniform(.006, .045)
        cu, cv = t.rng.random(2) * t.size
        ix, x, y = t.window(cu, cv + ln / 2, w * 2.5 + .02, ln / 2 + .02)
        k = (y + ln / 2) / ln
        x = x - .010 * np.sin(k * 7 + cu * 30) * k
        wide = w * (.35 + .65 * np.sin(np.pi * np.clip(k, 0, 1) ** .6))
        body = np.exp(-(x / wide) ** 2) * ss(-.01, .04, k) * (1 - np.clip(k, 0, 1)) ** .7
        edge = .5 * np.exp(-((np.abs(x) - wide) / (.22 * w + .002)) ** 2) * ss(-.01, .04, k) * (1 - np.clip(k, 0, 1))
        run[ix] = np.maximum(run[ix], np.maximum(body * .85, edge) * t.rng.uniform(.4, 1))
    thread = t.noise(.030, .004, .6, stretch=26)
    speck = t.noise(.05, .006, .6)
    write("Streaks", flat(run + .10 * thread + .06 * t.noise(.4, .02, 1)), flat(thread), flat(speck))


def rain():
    """Raindrop impacts for standing water. R distance from the impact, GB outward direction, A start time. Tile 1 m."""
    t = Tile("SJ_Rain", 512, (1.0, 1.0))
    r, gx, gy, a = np.zeros((512, 512), np.float32), np.full((512, 512), .5, np.float32), np.full((512, 512), .5, np.float32), np.zeros((512, 512), np.float32)
    pts = []
    for _ in range(4000):
        p, rad = t.rng.random(2), t.rng.uniform(.045, .105)
        if all(np.hypot(*[min(abs(p[i] - q[i]), 1 - abs(p[i] - q[i])) for i in (0, 1)]) > rad + s for q, s in pts):
            pts.append((p, rad))
        if len(pts) > 46:
            break
    for p, rad in pts:
        ix, x, y = t.window(*p, rad, rad)
        d = np.hypot(x, y)
        m = d < rad
        r[ix] = np.where(m, 1 - d / rad, r[ix])
        gx[ix] = np.where(m, x / (d + 1e-6) * .5 + .5, gx[ix])
        gy[ix] = np.where(m, y / (d + 1e-6) * .5 + .5, gy[ix])
        a[ix] = np.where(m, t.rng.random(), a[ix])
    write("Rain", r, gx, gy, a)


def detail():
    """Fine mineral tooth seen inside about 3 m. RG normal, B roughness and albedo variation. Tile 0.35 m."""
    t = Tile("SJ_Detail", 512, (.35, .35))
    h = .00016 * t.noise(.012, .0014, .6) + .00012 * t.noise(.004, .0012, .3)
    n = t.normal(h, 1.0)
    write("Detail", n[..., 0] * .5 + .5, n[..., 1] * .5 + .5, flat(t.noise(.010, .0014, .6)))


def waves(name, size, parts, seed_px=1024):
    """Sum of wind trains around one heading plus chop. Returns heights whose crests are sharper than the troughs."""
    t = Tile(name, seed_px, (size, size))
    w = np.fft.rfft2(t.rng.standard_normal((seed_px, seed_px)))
    k = 2 * np.pi * np.hypot(t.fx, t.fy) + 1e-6
    th = np.arctan2(t.fy, t.fx)
    out = 0
    for lam, spread, gain, head in parts:                           # wavelength m, directional power, height, heading rad
        kp = 2 * np.pi / lam
        s = np.exp(-(np.log(k / kp) / .42) ** 2) * (.12 + np.abs(np.cos(th - head)) ** spread)
        x = np.fft.irfft2(w * s, s=(seed_px, seed_px)).astype(np.float32)
        x = (x - x.mean()) / x.std()
        out = out + gain * (np.exp(.34 * x) - 1.06) / .34
    return t, out.astype(np.float32)


def water_n():
    """Two wave scales in one map. RG = chop slopes on a 5 m tile, BA = broad swell slopes on the same UV at 29 m."""
    t, chop = waves("SJ_WaterChop", 5.0, ((.62, 2, .0085, 0), (.30, 1.2, .0042, .5), (.14, .8, .0016, -.6), (.07, .5, .0006, .2)))
    t2, swell = waves("SJ_WaterSwell", 29.0, ((4.2, 3, .045, .1), (2.1, 2, .020, -.5), (1.1, 1.2, .009, .7)))
    out = []
    for tt, h in ((t, chop), (t2, swell)):
        n = tt.normal(h)
        s = n[..., :2] / n[..., 2:]
        lim = np.percentile(np.abs(s), 99.7)
        print(f"  slope limit {lim:.3f}")
        out += [np.clip(s[..., i] / lim, -1, 1) * .5 + .5 for i in (0, 1)]
    write("Water", *out)


def foam():
    """R lace of drained foam, G bubbles, B drifting scum lines. Tile 2.4 m."""
    t = Tile("SJ_Foam", 1024, (2.4, 2.4))
    wu, wv = .04 * t.noise(.3, .02, 1.3), .04 * t.noise(.3, .02, 1.3)
    a = t.cells(.17, jitter=1, wu=wu, wv=wv)
    b = t.cells(.060, jitter=1, wu=wu, wv=wv)
    lace = np.maximum(np.exp(-a["e"] / .010), .75 * np.exp(-b["e"] / .0045)) * (.4 + .6 * norm01(t.noise(.5, .05, 1.2)))
    c = t.cells(.016, jitter=1)
    bub = np.exp(-(np.abs(c["d"] - .0052 * (.5 + c["rnd"][..., 1])) / .0010)) * (c["rnd"][..., 0] > .35)
    scum = ss(.10, 0, t.ridged(.6, .02, 1.6, stretch=2.5)) * norm01(t.noise(.4, .03, 1.2))
    write("Foam", sat(lace), sat(bub), sat(scum))


ALL = {"SJ_Macro": macro, "SJ_Streaks": streaks, "SJ_Rain": rain, "SJ_Detail": detail, "SJ_Water": water_n, "SJ_Foam": foam, "SJ_Lamps": lamps}
