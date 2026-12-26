"""Ivy grown in place on the real exported masonry and rock. Runs inside Blender:

  python tools/shuangjin/common/dcc.py blender tools/shuangjin/nature/creeper_bl.py [part/parts] [e,s,radius ...]

For a repair, give a cell centre and a small radius, e.g. 0/1 237,191,1 for SM_Ivy_50_53.
Local regrowth keeps staged cell origins and leaves unselected cache files alone.

Each plant starts at a root in visible soil, either at the wall foot (climbs) or behind the coping (spills over). Its stems
step 5 cm at a time and every step, leaf and petiole is ray cast against the staged FBX of Infrastructure, Survey and the
cliff faces. A stem ends where the wall ends. A leaf with nothing close behind it is dropped, so nothing can float.
Rerun after the walls, paving or terrain change, then export_bl.py and placement.py.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

from tools.shuangjin.common.frame import CENTRE, STAGE, load_city  # noqa: E402
from tools.shuangjin.nature.geo import CACHE, Flora, fbm3, save, seed_of, unit  # noqa: E402
from tools.shuangjin.nature.planting import LEDGES  # noqa: E402
from tools.shuangjin.survey import ground  # noqa: E402

CELL, STEP = 24.0, .05
WATER, OPEN, PAD, STREET, STAIR, COURT, BUILT = range(7)
SOIL = (OPEN, PAD)
UP = np.array([0, 0, 1.0])
# single leaves inside the ivy cell of Leaf_Broad, in 900ths of the cell, y down: box and the corner holding the petiole
LEAVES = [((424, 50, 545, 166), "l"), ((430, 252, 563, 346), "l"), ((430, 428, 567, 530), "l"), ((428, 532, 551, 632), "l"),
          ((308, 104, 428, 204), "r"), ((250, 642, 428, 784), "r")]


def uv(px, py):
    return (px / 900 * .25, .25 * (1 - py / 900))


def leaf_uvs():
    """Per leaf: petiole corner, one side, tip corner, other side, and the leaf's width over length."""
    out = []
    for (x0, y0, x1, y1), c in LEAVES:
        q = [(x0, y1), (x1, y1), (x1, y0), (x0, y0)] if c == "l" else [(x1, y1), (x1, y0), (x0, y0), (x0, y1)]
        w, h = x1 - x0, y1 - y0
        out.append((np.array([uv(*p) for p in q]), w / math.hypot(w, h), h / math.hypot(w, h)))
    return out


UVS = leaf_uvs()
STEM_UV = np.array([uv(436, 800), uv(446, 800), uv(446, 860), uv(436, 860)])


class World:
    """Ray casts against the staged meshes near one cell."""

    def __init__(self):
        self.rows = []
        for g in ("Walls", "Quays", "Rocks", "Terrain"):
            f = STAGE / f"Manifest/{g}.json"
            for r in json.loads(f.read_text(encoding="utf-8"))["meshes"]:
                if g != "Rocks" or r.get("inPlace"):
                    if g == "Quays" and not r["name"].startswith(("SM_BankFooting", "SM_Quay")):
                        continue
                    self.rows.append((g, r))
        self.have = {}

    def near(self, lo, hi):
        keep = {}
        for g, r in self.rows:
            if all(r["min"][k] - .5 < hi[k] and r["max"][k] + .5 > lo[k] for k in (0, 1)):
                keep[r["name"]] = self.have.get(r["name"]) or self.fetch(g, r)
        self.have = keep
        self.solid = [v for v in keep.values() if v[3] != "Terrain"]
        self.soil = [v for v in keep.values() if v[3] == "Terrain"]

    @staticmethod
    def fetch(group, r):
        before = set(bpy.data.objects)
        bpy.ops.wm.fbx_import(filepath=str(STAGE / r["file"]))
        new = [o for o in bpy.data.objects if o not in before]
        ob = next(o for o in new if o.type == "MESH" and not o.name.startswith("UCX"))
        bpy.context.view_layer.update()
        me = ob.data
        me.transform(ob.matrix_world)
        co = np.zeros(len(me.vertices) * 3, "f4")
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        lo, hi = co.min(0), co.max(0)
        if np.abs(lo - r["min"]).max() > .02 or np.abs(hi - r["max"]).max() > .02:
            raise RuntimeError(f"{r['name']} imported at {lo} {hi}, manifest says {r['min']} {r['max']}")
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        tree = BVHTree.FromBMesh(bm)
        bm.free()
        for o in new:
            d = o.data
            bpy.data.objects.remove(o)
            if d and d.users == 0 and isinstance(d, bpy.types.Mesh):
                bpy.data.meshes.remove(d)
        return tree, lo - .02, hi + .02, group

    @staticmethod
    def cast(sets, o, d, reach):
        best = None
        ends = np.minimum(o, o + d * reach), np.maximum(o, o + d * reach)
        for tree, lo, hi, _ in sets:
            if (ends[1] < lo).any() or (ends[0] > hi).any():
                continue
            p, n, _, t = tree.ray_cast(Vector(o), Vector(d), reach if best is None else best[2])
            if p is not None:
                best = (np.array(p), np.array(n), t)
        return best

    def wall(self, p, n, front=.32, back=.30):
        """Masonry behind a point, seen square on."""
        return self.cast(self.solid, p + n * front, -n, front + back)

    def down(self, p, reach=1.6):
        """(z, is soil) of whatever lies uppermost below a point."""
        a, b = self.cast(self.solid, p, -UP, reach), self.cast(self.soil, p, -UP, reach)
        if a is None and b is None:
            return None
        if a is None or (b is not None and b[0][2] > a[0][2] - .004):
            return b[0][2], True
        return a[0][2], False


def bl(e, s, h=0.0):
    return np.array([e - CENTRE[0], CENTRE[1] - s, h])


def zone_at(p):
    return int(ground.zone(np.array([p[0] + CENTRE[0]]), np.array([CENTRE[1] - p[1]]))[0])


class Plant:
    def __init__(self, w: World, m: Flora, rng, n, origin):
        self.w, self.m, self.rng, self.n, self.o = w, m, rng, n, origin
        self.t = np.array([-n[1], n[0], 0.0])
        self.stems = []          # (points, radii, kind)

    # -- climbing ---------------------------------------------------------------------------------------------------
    def climb(self, foot, height):
        w, n, rng = self.w, self.n, self.rng
        hit = w.wall(foot + UP * .22, n)
        if hit is None:
            return False
        at = hit[0] + n * .07
        z = w.down(np.array([at[0], at[1], foot[2] + .7]))
        if z is None or not z[1] or abs(z[0] - foot[2]) > .5:
            return False
        root = np.array([at[0], at[1], z[0] - .03])
        todo = []
        many = int(rng.integers(4, 8))
        for k in range(many):
            a = (k / (many - 1) - .5) * rng.uniform(1.3, 2.5) + rng.normal() * .2
            todo.append((root + self.t * rng.normal() * .05, a, height * rng.uniform(.55, 1.05), .0095, 0))
        grown = 0
        while todo and len(self.stems) < 46:
            p, a, left, r, level = todo.pop(0)
            pts, prev = [p.copy()], None
            if level == 0:      # from the soil onto the face
                h0 = w.wall(np.array([p[0], p[1], root[2] + .12]), n)
                if h0 is None:
                    continue
                pts.append(h0[0] + n * .008)
            cur = pts[-1]
            fork = rng.uniform(.18, .4)
            run = 0.0
            while left > 0:
                a = a * .93 + rng.normal() * .17
                step = None
                for turn in (0, .55, -.55, 1.15, -1.15):
                    q = cur + (self.t * math.sin(a + turn) + UP * math.cos(a + turn)) * STEP
                    h = w.wall(q, n)
                    if h is not None and abs((h[0] - cur) @ n) < .13:
                        step, a = h[0] + n * .008, a + turn
                        break
                if step is None:
                    break
                cur = step
                pts.append(cur)
                left -= STEP
                run += STEP
                fork -= STEP
                if fork < 0 and left > .25 and level < 3:
                    todo.append((cur.copy(), a + rng.choice([-1, 1]) * rng.uniform(.5, 1.15), left * rng.uniform(.4, .85), r * .68, level + 1))
                    fork = rng.uniform(.2, .42)
            if len(pts) > 4:
                self.stems.append((np.array(pts), np.linspace(r, .0022, len(pts)), level))
                grown += len(pts) * STEP
        return grown > .9

    # -- spilling ---------------------------------------------------------------------------------------------------
    def spill(self, start, width, length, inland=1.15, fine=.06, need_zone=True, bed=None):
        """start is on or in front of the edge, at crest height."""
        w, n, rng = self.w, self.n, self.rng
        count = max(3, int(width / .13))
        grown = 0
        for k in range(count):
            u = (k + .5) / count - .5
            s = start + self.t * (u * width + rng.normal() * .04)
            path, soil = [], None
            for x in np.arange(0, inland, fine):
                p = s - n * x
                z = w.down(np.array([p[0], p[1], start[2] + 1.0]), 2.4)
                if z is None:
                    continue
                planted = bed is not None and abs(z[0] - bed) < .08      # soil modelled inside a masonry ledge
                if (z[1] or planted) and z[0] > start[2] - .5 and (not need_zone or zone_at(p) in SOIL):
                    soil = np.array([p[0], p[1], z[0] - .025])
                    break
                if z[0] > start[2] - .6:
                    path.append(np.array([p[0], p[1], z[0] + .010]))
            if soil is None:
                continue
            pts = [soil]
            for p in path[::-1]:        # out over the coping
                if abs(p[2] - pts[-1][2]) > .30:
                    break
                pts.append(p)
            # walk on outward to the true edge
            cur = pts[-1]
            for _ in range(30):
                q = cur + n * .03
                z = w.down(np.array([q[0], q[1], cur[2] + .3]), .5)
                if z is None or z[0] < cur[2] - .14:
                    break
                cur = np.array([q[0], q[1], z[0] + .010])
                pts.append(cur)
            over = len(pts)
            cur = cur + n * .022 - UP * .015
            pts.append(cur)
            left = length * (1 - 1.1 * abs(u) ** 1.6) * rng.uniform(.4, 1.1)
            sway, miss = 0.0, 0
            while left > 0:
                sway = sway * .8 + rng.normal() * .012
                q = cur - UP * STEP + self.t * sway
                h = w.wall(q, n, .30, .34)
                if h is None:
                    miss += 1
                    if miss > 3:
                        break
                    cur = q
                else:
                    miss = 0
                    want = (h[0] - q) @ n + .012
                    if want > .2:
                        break
                    cur = q + n * max(want, -.028)
                g = w.down(cur + UP * .02, .25)
                if g is not None and cur[2] - g[0] < .10:
                    break
                pts.append(cur)
                left -= STEP
            if len(pts) - over < 5:
                continue
            pts = np.array(pts[:len(pts) - miss] if miss else pts)
            self.stems.append((pts, np.linspace(.0075, .002, len(pts)), 0))
            grown += (len(pts) - over) * STEP
            for _ in range(int(rng.integers(0, 3))):   # short shoots leaving the strand
                i = int(rng.integers(over, len(pts)))
                a, c = rng.choice([-1, 1]) * rng.uniform(.5, 1.2), pts[i]
                sub = [c]
                for _ in range(int(rng.integers(4, 9))):
                    q = sub[-1] + (self.t * math.sin(a) - UP * math.cos(a)) * STEP
                    a *= .9
                    h = w.wall(q, n, .30, .34)
                    if h is None:
                        break
                    q = q + n * max((h[0] - q) @ n + .014, -.02)
                    if np.linalg.norm(q - sub[-1]) > .16:
                        break
                    sub.append(q)
                if len(sub) > 3:
                    self.stems.append((np.array(sub), np.linspace(.004, .0018, len(sub)), 2))
        return grown > .8

    # -- skin -------------------------------------------------------------------------------------------------------
    def skin(self, hang):
        rng, m, n, w = self.rng, self.m, self.n, self.w
        if not self.stems:
            return 0, 0
        P = np.vstack([s[0] for s in self.stems])
        near = np.array([(np.linalg.norm(P - p, axis=1) < .17).sum() for p in P], float)
        dens = np.clip(near / np.percentile(near, 85), 0, 1)
        lo, hi = P[:, 2].min(), P[:, 2].max()
        tint = rng.uniform(.1, .5)
        k = 0
        V, F, U, C, N = [], [], [], [], []
        kept = dropped = 0
        for pts, rad, level in self.stems:
            L = len(pts)
            path = pts if L < 8 else pts[np.unique(np.r_[0, np.arange(1, L, 2), L - 1])]
            r = np.interp(np.linspace(0, 1, len(path)), np.linspace(0, 1, L), rad)
            free = np.clip((hi - path[:, 2]) / max(hi - lo, .1), 0, 1) * .30 if hang else np.linspace(0, .06, len(path))
            m.tube(path - self.o, r, 5 if rad[0] > .007 else 4 if rad[0] > .004 else 3, "Bark",
                   np.stack([free, .2 + 0 * free, .25 + 0 * free, 0 * free], 1), cap=False)
            for i in range(1, L):
                if not hang and level == 0 and i < 5:
                    continue        # bare wood just above the root
                d = dens[k + i]
                tip = i / L
                mean = (.55 + 1.75 * d) * (1.0 if tip < .85 else .8)
                td = unit(pts[i] - pts[i - 1])
                for _ in range(rng.poisson(mean)):
                    side = rng.choice([-1, 1])
                    across = np.cross(n, td) * side
                    away = rng.uniform(.012, .035 + .05 * d)
                    depth = .014 + (.018 + .088 * d) * rng.random() ** 1.25          # 2 to 12 cm off the wall
                    base = pts[i] + across * away + UP * rng.normal() * .02 + n * depth
                    # what is really behind this leaf
                    flat = n
                    h = self.w.wall(base, n, .30, .30)
                    if h is None:
                        g = w.down(base + UP * .02, .16)      # lying on the coping
                        if g is None:
                            dropped += 1
                            continue
                        flat = UP
                        base = np.array([base[0], base[1], g[0] + depth * .6])
                    else:
                        gap = (base - h[0]) @ n
                        if gap < .012:
                            base = base + n * (.014 - gap)
                        elif gap > .135:
                            if gap > .2:
                                dropped += 1
                                continue
                            base = base - n * (gap - .125 * rng.random() ** .5 - .01)
                    size = rng.uniform(.058, .105) * (1 - .4 * max(0, tip - .6)) * (.85 + .25 * d)
                    if flat is n:
                        ax = unit(across * rng.uniform(.2, .9) - UP * rng.uniform(.25, 1.0) + n * rng.uniform(.02, .5) + rng.normal(size=3) * .18)
                        fc = n * .85 + UP * rng.uniform(.15, .75) + rng.normal(size=3) * .22
                    else:
                        ax = unit(across + n * rng.uniform(0, .8) + rng.normal(size=3) * .25 + UP * .12)
                        fc = UP + rng.normal(size=3) * .25
                    fc = unit(fc - ax * (fc @ ax))
                    sd = np.cross(fc, ax)
                    uvq, a1, a2 = UVS[int(rng.integers(len(UVS)))]
                    # box corners about the petiole-to-tip diagonal, the two halves folded up along the midrib
                    q1 = ax * (a1 * a1) - sd * (a1 * a2)
                    q3 = ax * (a2 * a2) + sd * (a1 * a2)
                    fold = fc * rng.uniform(.03, .13)
                    q = np.array([base, base + (q1 + fold) * size, base + ax * size - fc * size * rng.uniform(0, .16) - UP * size * .05, base + (q3 + fold) * size])
                    outer = float(np.clip((depth - .012) / .09, 0, 1))
                    age = float(np.clip(tint + .25 * rng.random() + (.4 if rng.random() < .06 else 0), 0, 1))
                    sw = (.05 + .3 * np.clip((hi - base[2]) / max(hi - lo, .1), 0, 1)) if hang else .05 + .08 * outer
                    b = len(V)
                    V += list(q)
                    c = [sw, age, .75 * (1 - outer), 0]
                    C += [c, [min(1, sw + .1), *c[1:]], [min(1, sw + .16), *c[1:]], [min(1, sw + .1), *c[1:]]]
                    N += [unit(fc * .7 + flat * .5 + UP * .15)] * 4
                    F.append((b, b + 1, b + 2, b + 3))
                    U.append(uvq)
                    if depth > .035 or away > .045:      # petiole back to the stem
                        b = len(V)
                        o = pts[i]
                        x = sd * .0016
                        V += [o - x, o + x, base + x, base - x]
                        C += [[sw * .8, age, .8, 0]] * 4
                        N += [unit(n + UP * .3)] * 4
                        F.append((b, b + 1, b + 2, b + 3))
                        U.append(STEM_UV)
                    kept += 1
            k += L
        if F:
            m.raw(np.array(V) - self.o, np.array(F), "Leaf_Broad", np.array(U), np.array(C), np.array(N))
        return kept, dropped


def seeds(city):
    """Where a creeper would take hold: (mode, plan point on the line, outward plan normal, crest, foot, ...)."""
    out = []
    rng = np.random.default_rng(seed_of("creeper-seeds"))
    doors = []
    for l in city["lots"]:
        a = l.get("approach", {}).get("to")
        if a:
            doors.append((l["te"], l["ts"]))
            doors.append(tuple(a[:2]))
    doors = np.array(doors, float)
    lines = [(r["line"], .62, 0.0) for r in city["retaining"] if r.get("kind") in ("retaining", "garden") and r.get("length", 9) > 1.4]
    lines += [(w["line"], .35, .24) for w in city["walls"] if w["id"] in ("Bank wall", "Sling lane")]
    for L, share, thick in lines:
        p = np.array(L, float)
        run = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))])
        d = rng.uniform(.4, 1.4)
        while d < run[-1] - .35:
            q = [np.interp(d, run, p[:, k]) for k in range(4)]
            i = max(0, min(len(p) - 2, int(np.searchsorted(run, d)) - 1))
            t = p[i + 1, :2] - p[i, :2]
            t = t / max(np.hypot(*t), 1e-6)
            o = np.array([t[1], -t[0]])
            tall = q[2] - q[3]
            clump = float(fbm3(np.array([[q[0] / 12, q[1] / 12, 3.0]]), 2, 9)[0])
            roll, gap = rng.random(), rng.uniform(1.3, 2.9)
            d += gap
            if tall < .8 or clump < .02 or roll > share:
                continue
            c = np.array(q[:2]) + o * thick
            if len(doors) and np.hypot(*(doors - c).T).min() < 1.7:
                continue
            f = ground.zone(np.array([c[0] + o[0] * .4, c[0] + o[0] * 1.2, c[0] - o[0] * (thick * 2 + .7)]),
                            np.array([c[1] + o[1] * .4, c[1] + o[1] * 1.2, c[1] - o[1] * (thick * 2 + .7)]))
            if STAIR in f[:2] or f[0] == BUILT:
                continue
            up_ok, hang_ok = f[0] in SOIL, f[2] in SOIL and not thick
            if not (up_ok or hang_ok):
                continue
            mode = "climb" if up_ok and (not hang_ok or rng.random() < .55) else "spill"
            out.append((mode, c, o, q[2], q[3], float(rng.uniform(.6, 1.5)), 1.15))
    along, face = np.array([.555, -.832]), np.array([-.832, -.555])
    for e, s, z in LEDGES:
        for a in np.arange(-2.9, 3.0, 1.3):
            if rng.random() < .62:
                c = np.array([e, s]) + along * (a + rng.normal() * .2) + face * .5
                out.append(("ledge", c, face, z + .1, z - 2.5, float(rng.uniform(.5, 1.1)), .9))
    for b in city["banks"]:
        if b["kind"] != "cliff":
            continue
        p = np.array(b["line"], float)
        run = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))])
        for d in np.arange(2, run[-1] - 2, 4.6):
            d += rng.uniform(-1.4, 1.4)
            q = [np.interp(d, run, p[:, k]) for k in range(4)]
            i = max(0, min(len(p) - 2, int(np.searchsorted(run, d)) - 1))
            t = p[i + 1, :2] - p[i, :2]
            t = t / max(np.hypot(*t), 1e-6)
            if rng.random() < .55 and q[2] > 3:
                out.append(("cliff", np.array(q[:2]), np.array([t[1], -t[0]]), q[2], q[3], float(rng.uniform(.9, 1.9)), 11.0))
    return out


def crest(w, c, n, top):
    """Walk inland over the rock until soil shows on a gentle top. Returns the last rock point before it."""
    last = None
    for x in np.arange(0, 12, .25):
        p = c - n * x
        z = w.down(np.array([p[0], p[1], top + 3]), top + 6)
        if z is None:
            continue
        here = np.array([p[0], p[1], z[0]])
        if z[1] and z[0] > .55 * top and last is not None and here[2] - last[2] < .3 and zone_at(p) in SOIL:
            return last if last[2] > here[2] - .4 else None
        last = here
    return None


def main(argv):
    part, parts = (int(v) for v in (argv[0] if argv else "0/1").split("/"))
    t0 = time.time()
    city = load_city()
    cells = {}
    for i, s in enumerate(seeds(city)):
        p = bl(*s[1])
        cells.setdefault((int(p[0] // CELL), int(p[1] // CELL)), []).append((i, s))
    keys = sorted(cells)
    origins = {}
    if len(argv) > 1:                     # trial run round given plan points only
        spots = [tuple(float(v) for v in a.split(",")) for a in argv[1:]]
        keys = [k for k in keys if any(math.hypot((k[0] + .5) * CELL + CENTRE[0] - e, CENTRE[1] - (k[1] + .5) * CELL - s) < r for e, s, r in spots)]
        plants = STAGE / "Manifest/Plants.json"
        if plants.is_file():
            origins = {r["name"]: r["at"] for r in json.loads(plants.read_text(encoding="utf-8"))["meshes"] if "at" in r}
    keys = keys[part::parts]
    if part == 0 and len(argv) <= 1:
        live = {name(k) for k in cells}
        for f in CACHE.glob("SM_Ivy_*.sjc"):
            if f.stem not in live:
                f.unlink()
        for f in CACHE.glob("SM_Creeper_*.sjc"):
            f.unlink()
    w = World()
    total = {"climb": [0, 0], "spill": [0, 0], "ledge": [0, 0], "cliff": [0, 0]}
    kept = dropped = tris = 0
    for key in keys:
        c0 = np.array([(key[0] + .5) * CELL, (key[1] + .5) * CELL, 0.0])
        zs = [s[3] for _, s in cells[key]]
        c0[2] = round(float(np.mean(zs)), 1)
        if name(key) in origins:
            c0 = np.array(origins[name(key)], float)
        w.near(c0 - (CELL / 2 + 13, CELL / 2 + 13, 0), c0 + (CELL / 2 + 13, CELL / 2 + 13, 0))
        m = Flora(name(key))
        for i, (mode, c, o, top, foot, size, reach) in cells[key]:
            rng = np.random.default_rng(seed_of(f"ivy-{i}-{c[0]:.2f}-{c[1]:.2f}"))
            n = np.array([o[0], -o[1], 0.0])
            plant = Plant(w, m, rng, n, c0)
            total[mode][1] += 1
            if mode == "climb":
                ok = plant.climb(bl(*c, foot), min(top - foot - .03, 3.6) * rng.uniform(.6, 1.15))
            else:
                start, need = bl(*c, top), True
                if mode == "cliff":
                    start = crest(w, bl(*c), n, top)
                    if start is None:
                        continue
                    ok = plant.spill(start + n * .3, size * 1.3, rng.uniform(1.1, 2.6), 1.6, .12)
                else:
                    long = min(top - foot - .12, 1.7) * rng.uniform(.45, 1.0)
                    if mode == "ledge":
                        long, need = rng.uniform(.4, 1.1), False
                    ok = plant.spill(start + n * .02, size, long, reach, .06, need, top - .1 if mode == "ledge" else None)
            if not ok:
                continue
            a, b = plant.skin(mode != "climb")
            kept, dropped = kept + a, dropped + b
            total[mode][0] += 1
        f = CACHE / f"{m.name}.sjc"
        if not m.v:
            if m.name in origins:
                raise RuntimeError(f"Local regrowth produced no geometry for {m.name}. Keeping its existing cache.")
            f.unlink(missing_ok=True)
            continue
        tris += m.triangles
        save(m, "Plants", inPlace=True, at=[round(float(v), 3) for v in c0], collision="none")
        print(f"[ivy] {m.name} {m.triangles} tris {time.time() - t0:.0f}s", flush=True)
    print(f"[ivy] part {part}/{parts}: grown/tried {total}, leaves {kept}, unsupported {dropped}, {tris} tris, {time.time() - t0:.0f}s", flush=True)


def name(key):
    return f"SM_Ivy_{key[0] + 50:02d}_{key[1] + 50:02d}"


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:])
