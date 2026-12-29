"""Construction helpers for the Shuangjin props: joined timber, woven cane, laid rope, folded cloth, thrown clay.

Prop space is the Blender frame of meshkit: x right, y away from the viewer, z up, metres. The FRONT of every prop faces
-y (plan south at yaw 0). A prop that hangs on a wall has its back at y = 0. A prop that hangs from above has its origin
at the hanging point and extends down.
"""
from __future__ import annotations

import math
from typing import Callable

import numpy as np

from tools.shuangjin.common.meshkit import Mesh, _basis, rot_z

DARK, WORN, PALE, LACQ = "Timber_Dark", "Timber_Worn", "Timber_Pale", "Timber_Lacquer"
FLAX, INDIGO, OCHRE, SAIL = "Cloth_Flax", "Cloth_Indigo", "Cloth_Ochre", "Cloth_Sail"
CELADON, BROWN, IRON, BRONZE = "Ceramic_Celadon", "Ceramic_Brown", "Iron", "Bronze"
PLAIN, ROPE, CANE, BAMBOO, STRAW = "Paper_Plain", "Rope", "Wicker", "Bamboo", "Straw"
CINNABAR, INK = "Lacquer_Cinnabar", "Ink_Black"
IN = (.06, .12, 0, 1)      # kept indoors, handled
OUT = (.18, .2, .03, 0)    # stands in the weather
HAND = (.1, .55, 0, 1)     # polished by use
SOOT = (.75, .1, 0, 1)
REG: dict[str, dict] = {}


ROUND = {CELADON, BROWN, BRONZE, "Stone_Pale", LACQ, CINNABAR}


def sides(r, flat=.0004):
    """Sides of a turned vessel of this radius, so that no facet lies more than 0.4 mm inside the circle: a pixel at half a metre."""
    return 16 if r < .005 else int(math.ceil(math.pi / math.acos(max(0., 1 - flat / r))))


class Prop(Mesh):
    """A mesh with placement facts: resting surfaces (tops), how it mounts, and whether a person can walk over it."""

    def __init__(self, name: str):
        super().__init__(name)
        self.tops: list[list[float]] = []
        self.mount = "floor"
        self.sway: list = []                       # (first vertex, weights): how freely hung cloth moves in the wind
        self.flat = False
        self.tone = IN

    def add(self, verts, faces, mat, uvs=None, color=(0, 0, 0, 0), grain=None, jitter=True):
        """As meshkit, but a closed solid that was wound inside out is turned the right way round."""
        faces = [tuple(f) for f in faces]
        p = np.asarray(verts, float).reshape(-1, 3)
        edges = {(a, b) for f in faces for a, b in zip(f, f[1:] + f[:1])}
        if all((b, a) in edges for a, b in edges):
            o = p.mean(0)
            vol = sum(float((p[f[0]] - o) @ np.cross(p[f[i]] - o, p[f[i + 1]] - o)) for f in faces for i in range(1, len(f) - 1))
            if vol < 0:
                faces = [f[::-1] for f in faces]
                uvs = None if uvs is None else [np.asarray(u)[::-1] for u in uvs]
        return super().add(p, faces, mat, uvs, color, grain, jitter)

    def lathe(self, profile, centre, mat, n=16, color=(0, 0, 0, 0)):
        """As meshkit, with enough sides for clay and bronze to look round at arm's length."""
        return super().lathe(profile, centre, mat, max(n, sides(max(q[0] for q in profile))) if mat in ROUND else n, color)

    def merge(self, other, offset=(0, 0, 0), rot=0.0, hulls=True):
        self.sway += [(self.count + s, w) for s, w in getattr(other, "sway", [])]
        super().merge(other, offset, rot, hulls)

    def free_hem(self, ids, top, drop, most=.8):
        """Weight a cloth from 0 at its rod (height top) to `most` at the hem."""
        z = np.vstack(self.v)[ids.start:ids.stop, 2]
        self.sway.append((ids.start, np.clip((top - z) / max(drop, 1e-6), 0, 1) ** 1.5 * most))
        return ids

    def top(self, x0, y0, x1, y1, z):
        self.tops.append([round(float(v), 3) for v in (x0, y0, x1, y1, z)])


def prop(name: str, group: str, mount: str = "floor", tone=IN, flat: bool = False, hull=None, **meta):
    """Register a builder. hull: None, 'box' (one box from the bounds) or a list of (centre, size)."""
    def deco(fn):
        REG[name] = {"fn": fn, "group": group, "mount": mount, "tone": tone, "flat": flat, "hull": hull, "meta": meta}
        return fn
    return deco


def make(name: str) -> Prop:
    spec = REG[name]
    m = Prop(f"SM_{name}")
    m.mount, m.flat, m.tone = spec["mount"], spec["flat"], spec["tone"]
    spec["fn"](m)
    settle(m, bool(spec["meta"].get("drape")))
    age(m)
    lo, hi = np.vstack(m.v).min(0), np.vstack(m.v).max(0)
    if spec["hull"] == "box":
        m.hull_box((lo + hi) / 2, hi - lo)
    elif spec["hull"]:
        for c, s in spec["hull"]:
            m.hull_box(c, s)
    return m


def settle(m: Prop, drape: bool) -> None:
    """Bring a floor prop down (or up) onto zero and a wall prop's back onto its wall."""
    pos = np.vstack(m.v)
    off = np.zeros(3)
    if m.mount in ("floor", "lean") and not drape:
        off[2] = -pos[:, 2].min()
    if m.mount == "wall":
        off[1] = -max(0.0, pos[:, 1].max())
    if np.abs(off).max() > .07:
        raise ValueError(f"{m.name} is modelled {off} away from its support")
    m.v = [v + off for v in m.v]
    m.hulls = [h + off for h in m.hulls]
    m.tops = [[*t[:4], round(t[4] + float(off[2]), 4)] for t in m.tops]


def facts(spec: dict) -> dict:
    """Placement facts that travel with the manifest row."""
    return {k: list(v) if isinstance(v, tuple) else v for k, v in spec["meta"].items() if v is not None}


def age(m: Prop) -> None:
    """Foot grime, hand polish on upper faces and a little irregularity, on top of what the builder painted."""
    seedy = m.rng.random() * 9

    def fn(p, c):
        n = .5 + .5 * np.sin(p[:, 0] * 23 + seedy) * np.sin(p[:, 1] * 19 + p[:, 2] * 17 + seedy * 2)
        if m.mount == "floor":
            foot = np.clip(1 - p[:, 2] / .16, 0, 1)
            c[:, 0] += .4 * foot * (.5 + .5 * n)
            if c[:, 3].mean() < .5:
                c[:, 2] += .22 * foot * n
        c[:, 0] += .08 * n
        c[:, 1] += .1 * (1 - n)
        return c
    m.paint(fn)
    hung = [i for i, s in enumerate(m.slots) if s.startswith("Cloth_") or s in ("Rope", "Straw", "Bark")]
    ids = [f for f, k in zip(m.faces, m.fmat) if k in hung]
    if ids:                                        # on these slots blue is wind, not moss: still unless the builder hung it
        m.c[0][np.unique(np.concatenate([np.asarray(f) for f in ids])), 2] = 0
    for slot, blue in (("Paper_Window", 1), ("Paper_Lantern", 0), ("Paper_Lantern_Red", 0)):
        ids = [f for f, k in zip(m.faces, m.fmat) if m.slots[k] == slot]
        if ids:                                    # blue is the lamp switch here: screens and awnings never glow, lit lanterns always do
            m.c[0][np.unique(np.concatenate([np.asarray(f) for f in ids])), 2] = blue
    for start, w in m.sway:
        m.c[0][start:start + len(w), 2] = w


# -- timber ---------------------------------------------------------------------------------------------------------
def board(m, c, s, mat=WORN, rot=0.0, b=.006, col=None):
    return m.box(c, s, mat, rot, b, col or m.tone)


def leg(m, x, y, z0, z1, w=.055, d=None, splay=(0, 0), mat=WORN, foot=True, col=None):
    """Tapered square post. splay moves the foot outward by (dx, dy)."""
    d = d or w
    col = col or m.tone
    prof = [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]
    q = .16 * w
    ring = []
    for (ax, ay), (bx, by) in zip(prof, prof[1:] + prof[:1]):
        ln = math.hypot(bx - ax, by - ay)
        ux, uy = (bx - ax) / ln, (by - ay) / ln
        ring += [(ax + ux * q, ay + uy * q), (bx - ux * q, by - uy * q)]
    m.sweep(ring, [(x + splay[0], y + splay[1], z0), (x, y, z1)], mat, color=col, up=(0, 1, 0),
            scale=lambda t: .84 + .16 * t)


def four_legs(m, w, d, z0, z1, t=.055, inset=.04, splay=0.0, mat=WORN):
    for sx in (-1, 1):
        for sy in (-1, 1):
            leg(m, sx * (w / 2 - inset - t / 2), sy * (d / 2 - inset - t / 2), z0, z1, t, splay=(sx * splay, sy * splay), mat=mat)


def rails(m, w, d, z, t=.03, h=.045, inset=.04, leg_t=.055, mat=WORN, sides="xy"):
    ax, ay = w / 2 - inset - leg_t / 2, d / 2 - inset - leg_t / 2
    if "x" in sides:
        for sy in (-1, 1):
            m.beam((-ax, sy * ay, z), (ax, sy * ay, z), t, h, mat, .004, m.tone)
    if "y" in sides:
        for sx in (-1, 1):
            m.beam((sx * ax, -ay, z), (sx * ax, ay, z), t, h, mat, .004, m.tone)


def _handled_board(m, centre, size, mat, b, col):
    """Long boards worn round at the near edge. Keep the ends, underside and bearing plane true."""
    x, y, z = np.array(size) / 2
    b = min(b, .8 * z)
    # The polish is concentrated at the lip. Ends against the frame stay darker than the working span.
    positions = (-x, -x + b, -.81 * x, -.39 * x, .10 * x, .58 * x, .83 * x, x - b, x)
    vertices, colours, faces = [], [], []
    for i, u in enumerate(positions):
        end = b if i in (0, len(positions) - 1) else 0.
        a, h = y - end, z - end
        rub = (0., .02, .14, .79, 1., .69, .17, .06, 0.)[i]
        chamfer = min(h * .8, b)
        lip = min(1.32 * chamfer, chamfer * (.67 + .65 * rub))
        section = [(-a + chamfer, -h), (a - chamfer, -h), (a, -h + chamfer), (a, h - chamfer),
                   (a - chamfer, h), (-a + lip, h), (-a + .26 * lip, h - .34 * lip), (-a, h - lip), (-a, -h + chamfer)]
        k = len(section)
        for j, (v, w) in enumerate(section):
            vertices.append((u, v, w))
            hand = rub * (1. if j in (5, 6, 7) else .56 if j in (3, 4) else .04)
            colours.append((col[0] + .14 - .18 * hand, col[1] * .44 + .62 * hand, col[2], col[3]))
            if i:
                p = (i - 1) * k
                q, r = p + j, p + (j + 1) % k
                faces.append((q, r, r + k, q + k))
    faces += [tuple(reversed(range(k))), tuple(range(len(vertices) - k, len(vertices)))]
    m.add(np.array(vertices) + centre, faces, mat, color=colours, grain=(1, 0, 0))


def planks(m, c, size, n, axis="x", mat=WORN, gap=.004, b=.006, wobble=.0025, col=None, skip=(), mats=None, handled=False):
    """Edge-joined boards spanning `size`. axis is the grain direction. Boards differ in width, level and hue."""
    cx, cy, cz = c
    w, d, t = size
    cross = d if axis == "x" else w
    cut = np.array([1 + m.rng.uniform(-.22, .22) for _ in range(n)])
    cut = np.concatenate([[0], np.cumsum(cut / cut.sum())]) * cross - cross / 2
    for i in range(n):
        if i in skip:
            continue
        a, e = cut[i] + gap / 2, cut[i + 1] - gap / 2
        dz, dl = m.rng.uniform(-wobble, wobble), m.rng.uniform(0, wobble * 3)
        k = list(col or m.tone)
        k[0] = k[0] + m.rng.uniform(0, .14)
        k[1] = k[1] + m.rng.uniform(-.08, .16)
        mt = mats[i % len(mats)] if mats else mat
        if handled and axis == "x":
            _handled_board(m, (cx, cy + (a + e) / 2, cz + dz), (w - dl, e - a, t), mt, b, k)
        elif axis == "x":
            m.box((cx, cy + (a + e) / 2, cz + dz), (w - dl, e - a, t), mt, 0, b, k, (1, 0, 0))
        else:
            m.box((cx + (a + e) / 2, cy, cz + dz), (e - a, d - dl, t), mt, 0, b, k, (0, 1, 0))


def lattice(m, c, w, h, nx, nz, t=.014, depth=.018, mat=DARK, y=0.0):
    x0, z0 = c[0] - w / 2, c[1]
    for i in range(1, nx):
        x = x0 + w * i / nx
        m.beam((x, y, z0), (x, y, z0 + h), t, depth, mat, .002, m.tone, up=(0, 1, 0))
    for k in range(1, nz):
        z = z0 + h * k / nz
        m.beam((x0, y - .001, z), (x0 + w, y - .001, z), depth, t, mat, .002, m.tone)


def frame(m, c, w, h, t=.05, d=.04, mat=DARK, y=0.0):
    """Mitred rectangular frame in the x-z plane. c = (centre x, bottom z)."""
    x, z = c
    for sx in (-1, 1):
        m.beam((x + sx * (w / 2 - t / 2), y, z), (x + sx * (w / 2 - t / 2), y, z + h), t, d, mat, .005, m.tone, up=(0, 1, 0))
    for zz in (z + t / 2, z + h - t / 2):
        m.beam((x - w / 2 + t, y, zz), (x + w / 2 - t, y, zz), d * .94, t, mat, .005, m.tone)


def ring_pull(m, x, y, z, r=.022, plate=.03):
    """Bronze back plate, staple and a hanging ring on a face that looks to -y."""
    m.cylinder((x, y, z), (x, y - .004, z), plate, plate, 12, BRONZE, color=(.2, .4, 0, 1))
    torus(m, (x, y - .012, z - r * .8), r, .0035, BRONZE, axis="y", n=12, k=5)


def torus(m, c, R, r, mat, axis="z", n=20, k=6, arc=1.0, start=0.0, col=None):
    pts = []
    for i in range(n + 1):
        a = start + 2 * math.pi * arc * i / n
        x, y = R * math.cos(a), R * math.sin(a)
        pts.append({"z": (x, y, 0), "y": (x, 0, y), "x": (0, x, y)}[axis])
    prof = [(r * math.cos(2 * math.pi * i / k), r * math.sin(2 * math.pi * i / k)) for i in range(k)]
    up = {"z": (0, 0, 1), "y": (0, 1, 0), "x": (1, 0, 0)}[axis]
    m.sweep(prof, np.array(pts) + np.asarray(c, float), mat, caps=arc < 1, color=col or m.tone, up=up)


# -- curves ---------------------------------------------------------------------------------------------------------
def smooth(pts, n=8, closed=False):
    """Centripetal-free Catmull-Rom through points, n samples per span."""
    p = np.asarray(pts, float)
    q = np.vstack([p[-1], p, p[0], p[1]]) if closed else np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(q) - 2):
        a, b, c, d = q[i - 1], q[i], q[i + 1], q[i + 2]
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    if not closed:
        out.append(q[-2])
    return np.array(out)


def resample(pts, step):
    p = np.asarray(pts, float)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    t = np.linspace(0, s[-1], max(2, int(round(s[-1] / step)) + 1))
    return np.stack([np.interp(t, s, p[:, k]) for k in range(3)], 1)


def rope(m, pts, r=.012, mat=ROPE, pitch=None, per=4, lobes=3, k=6, col=None):
    """Laid rope: a lobed section turned along the path with parallel transport."""
    pitch = pitch or r * 9
    p = resample(pts, pitch / per)
    n = len(p)
    if n < 2:
        return None
    tan = np.gradient(p, axis=0)
    tan /= np.maximum(np.linalg.norm(tan, axis=1, keepdims=True), 1e-9)
    a = np.array([0, 0, 1.0]) if abs(tan[0, 2]) < .9 else np.array([1.0, 0, 0])
    u = np.cross(tan[0], a)
    u /= np.linalg.norm(u)
    v, uv, f = [], [], []
    ang = np.linspace(0, 2 * math.pi, k, endpoint=False)
    for i in range(n):
        if i:
            u = u - tan[i] * (u @ tan[i])
            u /= max(np.linalg.norm(u), 1e-9)
        w = np.cross(tan[i], u)
        tw = 2 * math.pi * i / (per * 1.0) / lobes
        for q in ang:
            rad = r * (.84 + .2 * math.cos(lobes * q))
            v.append(p[i] + (u * math.cos(q + tw) + w * math.sin(q + tw)) * rad)
    st, circ = pitch / per, 2 * math.pi * r
    for i in range(n - 1):
        for j in range(k):
            jj = (j + 1) % k
            f.append((i * k + j, i * k + jj, (i + 1) * k + jj, (i + 1) * k + j))
            uv.append(np.array([[circ * j / k, i * st], [circ * (j + 1) / k, i * st], [circ * (j + 1) / k, (i + 1) * st], [circ * j / k, (i + 1) * st]]))
    f += [tuple(reversed(range(k))), tuple((n - 1) * k + j for j in range(k))]
    cap = np.stack([np.cos(ang), np.sin(ang)], 1) * r
    uv += [cap[::-1], cap]
    return m.add(v, f, mat, uvs=uv, color=col or m.tone)


def cord(m, pts, r=.004, mat=ROPE, k=5, col=None):
    prof = [(r * math.cos(2 * math.pi * i / k), r * math.sin(2 * math.pi * i / k)) for i in range(k)]
    m.sweep(prof, pts, mat, color=col or m.tone)


def coil(c, R, r, turns, layers=1, seed=0.0):
    """Path of a coil resting on the floor, laid from the outside, with an escaping tail handled by the caller."""
    pts, total = [], turns * layers
    for i in range(int(total * 14) + 1):
        a = 2 * math.pi * i / 14
        lay = min(layers - 1, int(i / 14 / turns))
        k = i / 14 - lay * turns
        rad = R - (k if lay % 2 == 0 else turns - k) * 2 * r
        z = r + lay * 1.75 * r
        pts.append((c[0] + (rad + .3 * r * math.sin(a * 3 + seed)) * math.cos(a), c[1] + rad * math.sin(a), c[2] + z))
    return pts


# -- cane and straw --------------------------------------------------------------------------------------------------
def _weave_wall(m, ringpt, at, N, T, run, amp, thick, col):
    """The close wicker wall behind the bands, seen from both sides."""
    for off, turn in ((-amp - thick * .6, 1), (-amp - thick * .6 - .006, -1)):
        v = [ringpt(2 * math.pi * i / N, at(t)[0] + off, at(t)[1]) for t in T for i in range(N)]
        f, uv = [], []
        for k in range(len(T) - 1):
            for i in range(N):
                j = (i + 1) % N
                q = (k * N + i, k * N + j, (k + 1) * N + j, (k + 1) * N + i)
                u0, u1, w0, w1 = i * .05, (i + 1) * .05, T[k] * run, T[k + 1] * run
                w = np.array([[u0, w0], [u1, w0], [u1, w1], [u0, w1]])
                f.append(q if turn > 0 else q[::-1])
                uv.append(w if turn > 0 else w[::-1])
        m.add(v, f, CANE, uvs=uv, color=col + (.2, 0, 0, 0))


def weave(m, prof, stakes=22, rows=12, band=None, mat=BAMBOO, stake_mat=None, square=0.0, c=(0, 0, 0), col=None, amp=.0045, thick=.005,
          rim=.011, base=True, aspect=1.0, per=2):
    """Woven vessel, prof [(radius, z)] bottom to top. Split-cane bands ride over and under round stakes, close against a wicker
    wall, so nothing shows daylight and no end stands proud. Rim and foot are laid rope."""
    prof = np.asarray(prof, float)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))])
    c = np.asarray(c, float)
    col = np.asarray(col or m.tone, float)
    cane = col + (.22, 0, 0, 0)

    def at(t):
        return float(np.interp(t * s[-1], s, prof[:, 0])), float(np.interp(t * s[-1], s, prof[:, 1]))

    def ringpt(a, r, z):
        ca, sa = math.cos(a), math.sin(a)
        k = (abs(ca) ** 8 + abs(sa) ** 8) ** (-1 / 8)
        r = r * ((1 - square) + square * k)
        return c + np.array([r * ca, r * sa * aspect, z])
    stakes += stakes % 2
    N = max(16, stakes)
    T = np.linspace(0, 1, max(4, min(8, rows // 2 + 2)))
    _weave_wall(m, ringpt, at, N, T, s[-1], amp, thick, col)
    w = 2 * math.pi * float(prof[:, 0].max()) / stakes * .16
    for i in range(stakes):
        a = 2 * math.pi * i / stakes
        pts = [ringpt(a, at(t)[0], at(t)[1]) for t in np.linspace(.01, .985, 4 if rows < 8 else 5)]
        m.sweep([(-w, -.0015), (0, -.003), (w, -.0015), (0, .003)], pts, stake_mat or mat, color=cane, up=(math.cos(a), math.sin(a), .01), caps=False)
    h = band or s[-1] / rows * .96
    n = stakes * per
    for k in range(rows):
        t = (k + .5) / rows
        r, z = at(t)
        q0, q1 = at(max(0, t - .02)), at(min(1, t + .02))
        dr, dz = q1[0] - q0[0], q1[1] - q0[1]
        ln = math.hypot(dr, dz) or 1
        dr, dz = dr / ln, dz / ln
        hh = h * m.rng.uniform(.92, 1.0) / 2
        v, f, uv = [], [], []
        for i in range(n):
            a = 2 * math.pi * i / n
            o = amp * math.cos(math.pi * i / per + math.pi * k)
            for x, e in ((0, -hh), (thick * .75, 0), (0, hh)):
                v.append(ringpt(a, r + (o + x) * dz + e * dr, z + e * dz - (o + x) * dr))
        for i in range(n):
            j = (i + 1) % n
            for q in range(2):
                f.append((i * 3 + q, j * 3 + q, j * 3 + q + 1, i * 3 + q + 1))
                uv.append(np.array([[hh * q, .04 * i], [hh * q, .04 * (i + 1)], [hh * (q + 1), .04 * (i + 1)], [hh * (q + 1), .04 * i]]))
        cc = cane.copy()
        cc[0] = min(1, cc[0] + m.rng.uniform(-.08, .16))
        m.add(v, f, mat, uvs=uv, color=cc)
    if rim:
        r, z = at(1)
        rope(m, [ringpt(a, r - .001, z) for a in np.linspace(0, 2 * math.pi, 3 * stakes // 2 + 1)], rim, mat, pitch=rim * 6, per=3, k=5, col=tuple(cane))
    if base:
        r, z = at(0)
        M = 16
        m.add([c + (0, 0, z + .004)] + [ringpt(2 * math.pi * i / M, r, z + .004) for i in range(M)], [(0, i + 1, (i + 1) % M + 1) for i in range(M)], CANE, color=col)
        rope(m, [ringpt(a, r, z + max(rim, .006) * .8) for a in np.linspace(0, 2 * math.pi, stakes + 1)], max(rim, .006) * .8, mat, pitch=max(rim, .006) * 6, per=3, k=5, col=tuple(cane))


def blades(m, spots, length, mat=STRAW, w=.006, droop=.3, spread=.25, col=None):
    """Loose stems: spots = [(origin, direction)]. Two-segment folded strips."""
    for o, d in spots:
        o, d = np.asarray(o, float), np.asarray(d, float) / np.linalg.norm(d)
        d = d + np.array([m.rng.uniform(-spread, spread) for _ in range(3)])
        L = length * m.rng.uniform(.7, 1.1)
        p1 = o + d * L * .5
        p2 = o + d * L + np.array([0, 0, -droop * L])
        s = np.cross(d, [0, 0, 1.0]) if abs(d[2]) < .9 * np.linalg.norm(d) else np.cross(d, [0, 1.0, 0])
        s = s / (np.linalg.norm(s) + 1e-9) * w / 2
        n = np.cross(s, d) / np.linalg.norm(d) * .6
        m.add([o - s, o + n, o + s, p1 - s, p1 + n, p1 + s, p2], [(0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5), (3, 4, 6), (4, 5, 6), (5, 3, 6)], mat, color=col or m.tone)


# -- clay ------------------------------------------------------------------------------------------------------------
def pot(m, ctrl, c=(0, 0, 0), mat=BROWN, t=.008, n=18, per=4, foot=True, glaze=None, inner=None, col=None):
    """Thrown vessel from outside control points (radius, z), bottom to lip, with a real inside wall.
    glaze=(mat, fraction): the upper part takes a second glaze with an uneven edge at a ring."""
    o = smooth([(r, 0, z) for r, z in ctrl], per)[:, [0, 2]]
    o[:, 0] = np.maximum(o[:, 0], .001)
    out = [(.001, o[0, 1])] + [tuple(p) for p in o]
    if glaze:
        # Both materials meet on one ring. Two nearly coincident skins flicker when the jar recedes.
        k = max(1, int(len(out) * (1 - glaze[1])) - 1)
        n = max(n, sides(o[:, 0].max()))
        m.lathe(out[:k + 1], c, mat, n, col or m.tone)
        body = m.v[-1][-n:]
        m.lathe(out[k:], c, glaze[0], n, col or m.tone)
        band = m.v[-1][:n]
        a = np.arange(n) * (2 * math.pi / n)
        drip = .12 + .11 * np.sin(5 * a - .8) + .1 * np.cos(9 * a) + .06 * np.sin(16 * a + 2.2)
        body += drip[:, None] * (m.v[-2][-2 * n:-n] - body)
        band[:] = body
    else:
        m.lathe(out, c, mat, n, col or m.tone)
    ins = [(o[-1, 0], o[-1, 1]), (o[-1, 0] - t * .5, o[-1, 1] + t * .35)]
    ins += [(max(.001, r - t), max(z, o[0, 1] + t)) for r, z in o[::-1][1:]] + [(.001, o[0, 1] + t)]
    m.lathe(ins, c, inner or mat, n, col or m.tone)


def disc(m, c, r, mat, n=16, col=None, dome=0.0, rough=0.0):
    """Surface of a liquid or a heap inside a vessel."""
    c = np.asarray(c, float)
    n = n if rough else max(n, sides(r))           # a rough heap keeps its own ring, or every later draw of the dice would change
    v, f = [c + (0, 0, dome)], []
    for k, q in enumerate((.55, 1.0)):
        for i in range(n):
            a = 2 * math.pi * i / n
            z = dome * (1 - q * q) + (m.rng.uniform(-rough, rough) if q < 1 else 0)
            v.append(c + (r * q * math.cos(a), r * q * math.sin(a), z))
    for i in range(n):
        j = (i + 1) % n
        f += [(0, 1 + i, 1 + j), (1 + i, 1 + n + i, 1 + n + j, 1 + j)]
    m.add(v, f, mat, color=col or m.tone)


# -- cloth and paper ---------------------------------------------------------------------------------------------------
def hang(m, w, drop, mat=FLAX, z=0.0, y=0.0, folds=4, amp=.03, cols=None, rows=6, t=.004, x=0.0, sway=0.0, hem=.01, col=None, flare=0.0,
         sag=0.0, thick=True):
    """Cloth hanging from a rod along x at height z, front to -y. Folds deepen toward the hem."""
    cols, rows = cols or folds * 6 + 1, max(rows, 9)
    ph = m.rng.random() * 6
    g = np.zeros((rows, cols, 3))
    for r in range(rows):
        q = 1 - r / (rows - 1)                 # 1 at the hem
        for k in range(cols):
            s = k / (cols - 1)
            wob = math.sin(s * folds * 2 * math.pi + ph) + .35 * math.sin(s * folds * 3.7 * math.pi + 1.7 * ph)
            g[r, k] = (x + (s - .5) * w * (1 + flare * q) + sway * q * q, y - amp * wob * (.35 + .65 * q),
                       z - drop * q - sag * math.sin(math.pi * s) * (1 - q * .5) + hem * math.sin(s * 9 + ph) * q)
    return m.free_hem(m.grid(g, mat, col or m.tone, t if thick else 0), z, drop)


def folded(m, c, size, mats, layers=4, col=None):
    """A folded pile: each layer is a rounded slab whose fold faces the front."""
    w, d, h = size
    t = h / layers
    z = c[2]
    for i in range(layers):
        mat = mats[i % len(mats)] if isinstance(mats, (list, tuple)) else mats
        ww, dd = w * m.rng.uniform(.93, 1.0), d * m.rng.uniform(.92, 1.0)
        ox, oy = m.rng.uniform(-.008, .008), m.rng.uniform(-.008, .008)
        e = t * .5
        prof = []
        for k in range(5):                     # round fold toward -y
            a = math.pi / 2 + math.pi * k / 4
            prof.append((-dd / 2 + e + e * math.cos(a), e * math.sin(a)))
        prof += [(dd / 2, -e * .9), (dd / 2 - .004, 0), (dd / 2, e * .9)]
        x0, x1 = c[0] + ox - ww / 2, c[0] + ox + ww / 2
        yc, zc = c[1] + oy, z + e
        v = [(xx, yc + p, zc + q * (1 + .1 * math.sin(k * 2 + i))) for k, xx in enumerate((x0, (x0 + x1) / 2, x1)) for p, q in prof]
        n = len(prof)
        f, uv = [], []
        run = np.concatenate([[0], np.cumsum([math.dist(prof[j], prof[(j + 1) % n]) for j in range(n)])])
        for s in range(2):
            for j in range(n):
                jj = (j + 1) % n
                f.append((s * n + j, s * n + jj, (s + 1) * n + jj, (s + 1) * n + j))
                uv.append(np.array([[run[j], s * ww / 2], [run[j + 1], s * ww / 2], [run[j + 1], (s + 1) * ww / 2], [run[j], (s + 1) * ww / 2]]))
        f += [tuple(reversed(range(n))), tuple(range(2 * n, 3 * n))]
        uv += [np.array(prof)[::-1], np.array(prof)]
        m.add(_orient(v, f), f, mat, uvs=uv, color=col or m.tone)
        z += t * .97
    return z


def _orient(v, f):
    """Mirror-free check used by hand-built solids: flips face order in place when the solid is inside out."""
    p = np.asarray(v, float)
    vol = 0.0
    for q in f:
        for i in range(1, len(q) - 1):
            vol += float(np.dot(p[q[0]], np.cross(p[q[i]], p[q[i + 1]])))
    if vol < 0:
        for i, q in enumerate(f):
            f[i] = tuple(reversed(q))
    return p


def bolt(m, c, L, r, mat, core=True, tail=.06, axis="x", col=None):
    """Rolled cloth: a real spiral edge, a wooden core and a loose tail."""
    turns, n = 3.5, 42
    pts = []
    for i in range(n + 1):
        a = -2 * math.pi * turns * i / n
        q = i / n
        rr = r * (.28 + .72 * q)
        pts.append((rr * math.cos(a), rr * math.sin(a)))
    a = -2 * math.pi * turns
    pts += [(pts[-1][0] + tail * .5, pts[-1][1] - .002), (pts[-1][0] + tail, -r * .55)] if tail else []
    g = np.zeros((len(pts), 2, 3))
    for i, (p, q) in enumerate(pts):
        for k, s in enumerate((-L / 2, L / 2)):
            g[i, k] = (s, p, q) if axis == "x" else (p, s, q)
    g += np.asarray(c, float)
    if axis == "x":
        g = g[:, ::-1]
    m.grid(g, mat, col or m.tone, .006)
    if core:
        a, b = ((c[0] - L / 2 - .02, c[1], c[2]), (c[0] + L / 2 + .02, c[1], c[2])) if axis == "x" else \
            ((c[0], c[1] - L / 2 - .02, c[2]), (c[0], c[1] + L / 2 + .02, c[2]))
        m.cylinder(a, b, r * .2, r * .2, 8, PALE, color=m.tone)


def scroll(m, c, L, r, mat=PLAIN, yaw=0.0, knobs=True, tie=None):
    a = math.radians(yaw)
    d = np.array([math.cos(a), math.sin(a), 0]) * L / 2
    c = np.asarray(c, float)
    m.cylinder(c - d, c + d, r, r, 9, mat, color=m.tone)
    if knobs:
        for s in (-1, 1):
            m.cylinder(c + d * s, c + d * s * (1 + .05 / L * 1), r * .55, r * .65, 8, DARK, color=HAND)
    if tie:
        m.cylinder(c - d * .06, c + d * .06, r * 1.08, r * 1.08, 9, tie, caps=False, color=m.tone)


def leaves_of_paper(m, c, w, d, n, mat=PLAIN, yaw=0.0, t=.0025, fan=6.0):
    for i in range(n):
        m.box((c[0] + m.rng.uniform(-.004, .004), c[1] + m.rng.uniform(-.004, .004), c[2] + t * (i + .5)), (w, d, t * .9), mat,
              yaw + m.rng.uniform(-fan, fan), 0, m.tone)


def book(m, c, w=.17, d=.25, t=.022, cover=INDIGO, yaw=0.0):
    r = rot_z(yaw)
    c = np.asarray(c, float)
    m.box(c + (0, 0, t / 2), (w - .008, d - .008, t * .7), PLAIN, yaw, 0, m.tone)
    for z in (t * .09, t * .91):
        m.box(c + (0, 0, z), (w, d, t * .16), cover, yaw, 0, m.tone)
    m.box(c + r @ np.array([-w / 2 + .003, 0, t / 2]), (.005, d, t), cover, yaw, 0, m.tone)
    for k in (-.36, -.12, .12, .36):
        m.box(c + r @ np.array([-w / 2 + .012, d * k, t + .0008]), (.026, .003, .002), PLAIN, yaw, 0, m.tone)


def strip(m, a, b, w0, w1, z, t, mat, col=None, bow=0.0, seg=6):
    """A raised brush-like bar in the x-z plane of a sign face (front to -y). a, b = (x, z)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = (b - a) / max(np.linalg.norm(b - a), 1e-9)
    n = np.array([-d[1], d[0]])
    top, bot = [], []
    for i in range(seg + 1):
        q = i / seg
        p = a + (b - a) * q + n * bow * math.sin(math.pi * q)
        w = w0 + (w1 - w0) * q
        top.append(p + n * w / 2)
        bot.append(p - n * w / 2)
    relief(m, top, bot, z, t, mat, col)


def relief(m, upper, lower, y, t, mat, col=None):
    """Solid between two matching (x, z) curves, standing t proud of the plane y, front to -y, softened at the edge."""
    U, L = np.asarray(upper, float), np.asarray(lower, float)
    n = len(U)
    mid = (U + L) / 2
    k = .82
    v = [(p[0], y, p[1]) for p in L] + [(p[0], y, p[1]) for p in U]
    v += [(q[0], y - t, q[1]) for q in mid + (L - mid) * k] + [(q[0], y - t, q[1]) for q in mid + (U - mid) * k]
    f = []
    for i in range(n - 1):
        f += [(2 * n + i, 2 * n + i + 1, 3 * n + i + 1, 3 * n + i), (i, i + 1, 2 * n + i + 1, 2 * n + i), (3 * n + i, 3 * n + i + 1, n + i + 1, n + i),
              (n + i, n + i + 1, i + 1, i)]
    f += [(0, 2 * n, 3 * n, n), (n - 1, 2 * n - 1, 4 * n - 1, 3 * n - 1)]
    m.add(_orient(v, f), f, mat, color=col or m.tone)


def blob(m, c, r, mat, n=7, col=None, squash=1.0, jitter=.12):
    """Low-count rounded lump: dough, fruit, herbs, clay."""
    c = np.asarray(c, float)
    v = [c + (0, 0, -r * squash)]
    for z, q in ((-.6, .8), (.1, 1.0), (.7, .7)):
        for i in range(n):
            a = 2 * math.pi * (i + (.5 if z > 0 else 0)) / n
            e = 1 + m.rng.uniform(-jitter, jitter)
            v.append(c + (r * q * e * math.cos(a), r * q * e * math.sin(a), r * z * squash))
    v.append(c + (0, 0, r * squash * .95))
    f = [(0, 1 + (i + 1) % n, 1 + i) for i in range(n)]
    for k in range(2):
        a = 1 + k * n
        f += [(a + i, a + (i + 1) % n, a + n + (i + 1) % n, a + n + i) for i in range(n)]
    f += [(1 + 2 * n + i, 1 + 2 * n + (i + 1) % n, 1 + 3 * n) for i in range(n)]
    m.add(v, f, mat, color=col or m.tone)


def glyph(m, c, s=.016, flat=True, mat=INK):
    """A brushed mark that reads as writing at arm's length and is not any real character."""
    x, y, z = c
    v, f = [], []
    for k in range(m.rng.randint(2, 4)):
        h = m.rng.random() < .55
        a, b = m.rng.uniform(-.35, .35) * s, m.rng.uniform(-.4, .4) * s
        L, w = s * m.rng.uniform(.5, .95) / 2, s * .075
        q = [(a - L, b - w), (a + L, b - w * .5), (a + L, b + w), (a - L, b + w * .6)] if h else [(b - w, a - L), (b + w * .6, a - L), (b + w, a + L), (b - w, a + L)]
        n = len(v)
        v += [(x + p, y + r, z) if flat else (x + p, y, z + r) for p, r in q]
        f.append((n, n + 1, n + 2, n + 3))
    m.add(v, f, mat, color=m.tone)
