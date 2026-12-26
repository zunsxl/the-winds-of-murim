"""Shared bits for the infrastructure builders: frames, timber, rope, weathering, cache."""
from __future__ import annotations

import math
import time
from pathlib import Path

import numpy as np

from tools.shuangjin.common import cache_data, frame
from tools.shuangjin.common.meshkit import Mesh, rot_z
from tools.shuangjin.infra import stone as st

CACHE = frame.ROOT / "Saved/infra_cache"
TIDE = 0.75  # the ordinary high-water stain above datum


def P(e, s, h=0.0):
    return np.array(frame.world_bl(e, s, h), float)


class Axis:
    """Local frame along a plan line. x runs forward, y to the LEFT of travel, z up. Values in metres."""

    def __init__(self, e, s, de, ds, h=0.0):
        self.o = P(e, s, h)
        f = np.array([de, -ds, 0.0])
        self.f = f / np.linalg.norm(f)
        self.l = np.array([-self.f[1], self.f[0], 0.0])
        self.r = np.stack([self.f, self.l, st.UP], 1)

    def __call__(self, x, y, z):
        x, y, z = np.broadcast_arrays(np.asarray(x, float), y, z)
        return self.o + x[..., None] * self.f + y[..., None] * self.l + z[..., None] * st.UP

    def local(self, p):
        return (np.asarray(p) - self.o) @ self.r

    @property
    def yaw(self):
        """Unreal yaw of the forward direction."""
        return math.degrees(math.atan2(-self.f[1], self.f[0]))


def weather(tide=True, moss=0.35, seed=3, z_foot=None, grime=0.25):
    """Colour pass: tide band and algae near water, patchy damp above, optional splash-back from a floor line."""

    def fn(p, c):
        n = st.fbm(p, 0.55, seed)
        f = st.fbm(p, 2.6, seed + 5)
        c = c.copy()
        if tide:
            line = TIDE + 0.12 * n
            wet = 1 - st.smooth(line - 0.15, line + 0.35, p[:, 2])
            c[:, 0] += wet * (0.30 + 0.15 * f)
            weed = wet * st.smooth(-0.4, 0.35, p[:, 2])
            c[:, 2] += weed * (0.30 + 0.25 * f)
            c[:, 1] *= 1 - 0.7 * wet
            c[:, 0] += 0.22 * (1 - st.smooth(line, line + 1.6, p[:, 2])) * (0.6 + 0.6 * n)
        if z_foot is not None:
            splash = 1 - st.smooth(z_foot, z_foot + 0.55, p[:, 2])
            c[:, 0] += 0.4 * splash * (0.7 + 0.5 * f)
            c[:, 2] += 0.3 * splash * st.smooth(-0.1, 0.5, n)
        c[:, 2] += moss * st.smooth(0.12, 0.62, n + 0.35 * f)
        c[:, 0] += grime * st.smooth(0.0, 0.7, -n + 0.3 * f)
        run = st.fbm(p * np.array([2.3, 2.3, 0.22]), 1.0, seed + 9)  # rain streaks down any tall face
        c[:, 0] += 0.32 * st.smooth(0.12, 0.6, run)
        c[:, 1] += 0.12 * st.smooth(0.15, 0.6, -run)
        return c

    return fn


def post(m: Mesh, base, height, size=0.26, mat="Timber_Dark", shoe=True, rot=0.0, square=True, wear=0.3, shoe_h=0.24, shelter=0.0):
    """Timber post on a dressed stone shoe, with a polished hand band."""
    b = np.asarray(base, float)
    if shoe:
        m.lathe([(size * 1.02, -0.1), (size * 1.02, shoe_h * .45), (size * .93, shoe_h * .7), (size * .74, shoe_h), (0.001, shoe_h)],
                b, "Stone_Step", 14, (.35, .15, .3, shelter))
    z0 = shoe_h - 0.01 if shoe else -0.4
    start = m.count
    if square:
        m.box(b + (0, 0, (z0 + height) / 2), (size, size, height - z0), mat, rot, 0.014, (.12, .1, 0, shelter), (0, 0, 1))
    else:
        m.cylinder(b + (0, 0, z0), b + (0, 0, height), size / 2, size / 2 * .94, 14, mat, color=(.12, .1, 0, shelter), rings=4, bulge=.03)

    def fn(p, c):
        z = p[:, 2] - b[2]
        c = c.copy()
        c[:, 0] += .45 * (1 - st.smooth(shoe_h, .9, z)) if shoe else 0
        c[:, 1] += wear * np.exp(-((z - 1.15) / .35) ** 2)
        return c
    st.tint(m, start, fn)


def pile(m: Mesh, at, z0, z1, r=0.17, rng=None, lean=0.02, mat="Timber_Worn", cap=True, rope_at=None):
    """Harbour pile: tapered log, checked top, weed at the water, optional rope turns."""
    rng = rng or m.rng
    x, y = at[0], at[1]
    dx, dy = rng.uniform(-lean, lean) * (z1 - z0), rng.uniform(-lean, lean) * (z1 - z0)
    n, rings = 13, 9
    zs = np.linspace(z0, z1, rings)
    v = []
    s = rng.randrange(9999) if hasattr(rng, "randrange") else int(rng.integers(9999))
    for z in zs:
        t = (z - z0) / (z1 - z0)
        for q in range(n):
            a = 2 * math.pi * q / n
            rr = r * (1.04 - .1 * t) * (1 + .06 * float(st.noise(np.array([math.cos(a) * 1.4, math.sin(a) * 1.4, z * .5]), 1.0, s)))
            v.append((x + dx * t + rr * math.cos(a), y + dy * t + rr * math.sin(a), z))
    top = [((x + dx) + r * .78 * math.cos(2 * math.pi * q / n), (y + dy) + r * .78 * math.sin(2 * math.pi * q / n), z1 + .035) for q in range(n)]
    v += top + [(x + dx, y + dy, z1 + .045)]
    f, uv = [], []
    for k in range(rings):
        for q in range(n):
            w = (q + 1) % n
            f.append((k * n + q, k * n + w, (k + 1) * n + w, (k + 1) * n + q))
            h0, h1 = (zs[k], zs[k + 1]) if k < rings - 1 else (z1, z1 + .04)
            c = 2 * math.pi * r / n
            uv.append(np.array([[c * q, h0], [c * (q + 1), h0], [c * (q + 1), h1], [c * q, h1]]))
    for q in range(n):
        f.append((rings * n + q, rings * n + (q + 1) % n, (rings + 1) * n))
        uv.append(np.array([v[i][:2] for i in f[-1]]))
    start = m.count
    m.add(v, f, mat, uv, (.2, .15, .05, 0))
    st.tint(m, start, weather(True, .15, s))

    def topwear(p, c):
        c = c.copy()
        c[:, 1] += .5 * st.smooth(z1 - .12, z1, p[:, 2])
        return c
    st.tint(m, start, topwear)
    if rope_at:
        t = (rope_at - z0) / (z1 - z0)
        coil(m, (x + dx * t, y + dy * t, rope_at), r * 1.0, 4, .017)


def coil(m: Mesh, at, r, turns, thick, mat="Rope"):
    pts = []
    for i in range(turns * 14 + 1):
        a = 2 * math.pi * i / 14
        pts.append((at[0] + (r + thick * .8) * math.cos(a), at[1] + (r + thick * .8) * math.sin(a), at[2] + i / 14 * thick * 2.05))
    rope(m, pts, thick, mat=mat)


def rope(m: Mesh, path, r=0.018, mat="Rope", strands=0, lay=0.0, color=(.2, .1, 0, 0)):
    """Rope along a polyline. strands=3 models the lay for anything seen within two metres."""
    p = np.asarray(path, float)
    if not strands:
        ang = np.linspace(0, 2 * math.pi, 6, endpoint=False)
        m.sweep(np.stack([np.cos(ang), np.sin(ang)], 1) * r, p, mat, color=color)
        return
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    lay = lay or r * 7
    n = max(3, int(run[-1] / lay * 7))
    t = np.linspace(0, run[-1], n)
    q = np.stack([np.interp(t, run, p[:, a]) for a in range(3)], 1)
    d = np.gradient(q, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    ref = np.array([0, 0, 1.0]) if abs(d[:, 2]).mean() < .9 else np.array([1.0, 0, 0])
    a = np.cross(d, ref)
    a /= np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-6)
    b = np.cross(d, a)
    ang = np.linspace(0, 2 * math.pi, 6, endpoint=False)
    prof = np.stack([np.cos(ang), np.sin(ang)], 1) * r * .56
    for s in range(strands):
        ph = 2 * math.pi * (t / lay + s / strands)
        m.sweep(prof, q + (np.cos(ph)[:, None] * a + np.sin(ph)[:, None] * b) * r * .5, mat, color=color)


def sag(a, b, drop, n=14):
    a, b = np.asarray(a, float), np.asarray(b, float)
    t = np.linspace(0, 1, n)[:, None]
    return a + (b - a) * t - np.array([0, 0, 1.0]) * drop * 4 * t * (1 - t)


def planks(m: Mesh, ax: Axis, x0, x1, y0, y1, z, rng, width=(.2, .32), thick=.07, mat="Timber_Worn", across=True, gap=.012,
           wear=None, overhang=.05, color=(.18, .25, .06, 0)):
    """Boards laid over a run. z may be a callable of local x. across=True lays them over the walking line."""
    u, end = (x0, x1) if across else (y0, y1)
    while u < end - .06:
        w = min(rng.uniform(*width), end - u)
        c = u + w / 2
        lo, hi = (y0, y1) if across else (x0, x1)
        a, b = lo - rng.uniform(0, overhang), hi + rng.uniform(0, overhang)
        zc = z(c) if callable(z) else z
        dz = rng.uniform(-.006, .006)
        start = m.count
        if across:
            slope = ((z(c + .1) - z(c - .1)) / .2) if callable(z) else 0.0
            up = -ax.f * slope + st.UP
            m.beam(ax(c, a, zc - thick / 2 + dz), ax(c, b, zc - thick / 2 - dz), w - gap, thick * rng.uniform(.9, 1.05), mat, .008, color, up)
        else:
            m.beam(ax(a, c, zc - thick / 2 + dz), ax(b, c, zc - thick / 2 - dz), w - gap, thick * rng.uniform(.9, 1.05), mat, .008, color)
        shade = rng.uniform(-.1, .14)

        def fn(p, col):
            col = col.copy()
            q = ax.local(p)
            col[:, 0] += shade
            col[:, 2] += .35 * st.smooth(.3, .7, st.fbm(p, 1.1, 8)) * (1 - np.exp(-(((q[:, 1] - (y0 + y1) / 2) / max(.5, (y1 - y0) * .3)) ** 2)))
            if wear is not None:
                col[:, 1] += wear(q[:, 0], q[:, 1])
            return col
        st.tint(m, start, fn)
        u += w


def hang(m, ids, sway):
    """Record wind weight for cloth just added (B channel of Cloth_* is sway, 0 at the ties)."""
    w = np.asarray(sway, float).ravel()
    n = len(ids)
    m.__dict__.setdefault("sway", []).append((ids.start, np.resize(w, n)))


def _soft_goods(m):
    """On rope, straw and cloth B means sway, so clear any moss that weathering put there and restore the real weights."""
    soft = [i for i, s in enumerate(m.slots) if s.startswith("Cloth_") or s in ("Rope", "Straw")]
    if not soft:
        return
    ids = np.fromiter((v for f, k in zip(m.faces, m.fmat) if k in soft for v in f), dtype=np.int64)
    if len(ids):
        m.c[0][np.unique(ids), 2] = 0
    for start, w in m.__dict__.get("sway", []):
        m.c[0][start:start + len(w), 2] = w


def save(name, group, m: Mesh, **kw):
    CACHE.mkdir(parents=True, exist_ok=True)
    m.v, m.c = [np.vstack(m.v)], [np.vstack(m.c)]
    _soft_goods(m)
    m.fuv = [np.asarray(a) for a in m.fuv]
    part = CACHE / f"{group}__{name}.part"
    with open(part, "wb") as fh:
        cache_data.dump((group, m, kw), fh)
    for wait in range(120):  # Windows refuses the swap while an export or audit is reading the old file
        try:
            part.replace(CACHE / f"{group}__{name}.sjc")
            break
        except PermissionError:
            time.sleep(1)
    else:
        raise PermissionError(f"{name} stayed locked for two minutes")
    lo, hi = m.v[0].min(0), m.v[0].max(0)
    (CACHE / f"{group}__{name}.box").write_text(" ".join(f"{v:.2f}" for v in (*lo, *hi)))
    print(f"[infra] {group}/{name}: {m.triangles} tris, {len(m.hulls)} hulls", flush=True)


def sweep(group, names):
    """Forget cached meshes of this group that the latest build no longer makes."""
    for path in CACHE.glob(f"{group}__*"):
        if path.suffix in (".box", ".sjc") and path.stem.split("__", 1)[1] not in names:
            path.unlink()


def load(group, name):
    with open(CACHE / f"{group}__{name}.sjc", "rb") as fh:
        return cache_data.load(fh)


def table(name, rows):
    frame.write_json(frame.STAGE / "Placements" / f"{name}.json", {"schemaVersion": 1, "table": name, "rows": rows})


def row(mesh, e, s, h, yaw=0.0, **kw):
    return {"mesh": mesh, "at": [round(v, 1) for v in frame.ue(e, s, h)], "yaw": round(yaw % 360, 2), **kw}


def city_row(mesh, **kw):
    """In-place city mesh: vertices already hold plan positions about the envelope centre."""
    return {"mesh": mesh, "at": [0, 0, 0], "yaw": 0, **kw}


__all__ = ["P", "Axis", "Mesh", "rot_z", "weather", "post", "pile", "coil", "rope", "sag", "hang", "planks", "sweep", "save", "load", "table", "row",
           "city_row", "st", "np", "math", "frame", "CACHE", "TIDE"]
