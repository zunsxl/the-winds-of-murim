"""Tiled roofs for Shuangjin: gable, hip, half-hip and pent, with real tile courses, eaves carpentry and hulls.

A roof is a set of faces. Each face has u along its eave and d in plan from the eave line up the slope. Everything (tiles,
boarding, rafters, hulls) is laid out in (u, d) and lifted by one height function, so faces, walls and neighbours agree.
"""
from __future__ import annotations

import math
import random

import numpy as np

from tools.shuangjin.common.meshkit import Mesh
from tools.shuangjin.arch.geo import Fast, Noise, emit, plate, rz, sheet

BOARD, RAFTER = .035, .10          # boarding and rafter depth
CURL = .36                         # reach of the upturned ridge end from its seat, on a .34 m ridge
OUT = {"S": (0, -1), "N": (0, 1), "E": (1, 0), "W": (-1, 0)}
TURN = {"S": "E", "E": "N", "N": "W", "W": "S"}  # internal side -> world side when the ridge runs along y


def _arc(half: float, top: float, segs: int, drop: float = 0.0) -> np.ndarray:
    """Cover tile section: (u, height) from +side to -side, seen down the slope."""
    t = np.linspace(0.13 * math.pi, 0.87 * math.pi, segs + 1)
    return np.stack([-np.cos(t) * half / math.cos(.13 * math.pi), np.sin(t) * top - drop], 1)


class Face:
    """One slope. origin: eave line point at u = 0. up: unit plan vector up the slope. a: unit plan vector along the eave."""

    def __init__(self, side, origin, u0, u1, run, height, top, hip0=False, hip1=False, gin=None, verge0=None, verge1=None):
        self.side = side
        ox, oy = OUT[side]
        self.up, self.a = np.array([-ox, -oy], float), np.array([-oy, ox], float)
        self.o = np.asarray(origin, float)
        self.u0, self.u1, self.run = u0, u1, run
        self._z, self._top = height, top
        self.hip0, self.hip1, self.gin = hip0, hip1, gin
        self.verge0, self.verge1 = verge0, verge1

    def xy(self, u, d):
        u, d = np.broadcast_arrays(np.asarray(u, float), np.asarray(d, float))
        return self.o[0] + self.a[0] * u + self.up[0] * d, self.o[1] + self.a[1] * u + self.up[1] * d

    def z(self, u, d):
        x, y = self.xy(u, d)
        return self._z(x, y, d)

    def top(self, u):
        return np.minimum(self._top(np.asarray(u, float)), self.run)

    def lo(self, d):
        return self.u0 + (min(d, self.gin) if self.gin and not (self.hip0 and d <= self.gin) else d if self.hip0 else 0.0)

    def hi(self, d):
        return self.u1 - (min(d, self.gin) if self.gin and not (self.hip1 and d <= self.gin) else d if self.hip1 else 0.0)

    def p(self, u, d, n=0.0):
        """World points, n metres along the slope normal."""
        u, d, n = np.broadcast_arrays(np.asarray(u, float), np.asarray(d, float), np.asarray(n, float))
        z = self.z(u, d)
        s = (self.z(u, d + .05) - self.z(u, d - .05)) / .1
        k = 1 / np.sqrt(1 + s * s)
        x, y = self.xy(u, d - n * s * k)
        return np.stack([x, y, z + n * k], -1)


class _Base:
    dressed_verges = False

    def __init__(self, seed, row, course, age, moss, tiers, exposed):
        self.seed, self.row, self.course, self.age, self.moss = seed, row, course, age, moss
        self.tiers, self.exposed = tiers, exposed
        self.rng = random.Random(f"roof:{seed}")
        self.damp, self.wave = Noise(f"{seed}m", 1.6), Noise(f"{seed}w", 2.6, 3)
        self.faces: list[Face] = []

    # -- tiles ------------------------------------------------------------------------------------------------
    def _tone(self, x, y, d, run):
        """Per tile (grime, wear, moss)."""
        r = np.array([self.rng.random() for _ in range(np.size(x) * 3)]).reshape(3, -1)
        damp = self.damp(x, y).ravel() * .5 + .5
        low = 1 - np.clip(np.ravel(d) / max(run, .1), 0, 1)
        moss = np.clip((damp - .42) * 1.5 + low * .22, 0, 1) * self.moss * (.55 + .8 * r[0])
        grime = .16 + .45 * r[1] * r[1] + .2 * damp
        wear = .05 + .14 * r[2] ** 3
        new = r[2] > 1 - .035 * self.age * 2
        grime[new], wear[new], moss[new] = .04, .62, 0
        return np.stack([grime, wear, moss], 1)

    def _strip(self, m, f: Face, u, d_top, prof, lap, taper, slipping, mat="Tile_Roof", d0=0.0):
        """One tile row as stepped courses. prof (k, 2): offsets along u and off the slope."""
        run = d_top - d0
        if run < .06:
            return
        slope = math.sqrt(1 + (float(f.z(u, d0 + run)) - float(f.z(u, d0))) ** 2 / run ** 2)
        step = self.course / slope
        n = max(1, int(math.ceil(run / step - .15)))
        joint = d0 + np.arange(n + 1) * step
        joint[-1] = d_top
        slip = np.zeros(n + 1)
        for j in range(1, n):
            slip[j] = self.rng.uniform(-.008, .008)
            if slipping and self.rng.random() < .012 * self.age * 2:
                slip[j] -= self.rng.uniform(.05, .13)
        d = np.empty(2 * n)
        d[0::2], d[1::2] = joint[:-1] + slip[:-1], joint[1:] + slip[1:] * 0
        d[0] = d0
        h = np.empty(2 * n)
        h[0::2], h[1::2] = lap, 0.0
        if slipping:
            h[0] = .002      # the eave tile beds straight onto the pans
        wob = np.array([[self.rng.uniform(-.006, .006), self.rng.uniform(-.004, .006)] for _ in range(n)]).repeat(2, 0)
        wide = np.empty(2 * n)
        wide[0::2], wide[1::2] = 1.0, taper
        k = len(prof)
        U = u + prof[None, :, 0] * wide[:, None] + wob[:, :1]
        D = np.repeat(d[:, None], k, 1)
        if f.gin and f.u0 + f.gin < u < f.u1 - f.gin:      # cut rows flush with a half-hip's upper gable
            U = np.where(D > f.gin + .01, np.clip(U, f.u0 + f.gin, f.u1 - f.gin), U)
        P = f.p(U, D, prof[None, :, 1] + h[:, None] + wob[:, 1:])
        cx, cy = f.xy(np.full(n, u), (joint[:-1] + joint[1:]) / 2)
        tone = np.concatenate([self._tone(cx, cy, joint[:-1], f.run), np.zeros((n, 1))], 1)
        col = np.repeat(np.repeat(tone, 2, 0)[:, None, :], k, 1).copy()
        lipw = np.zeros(2 * n)
        lipw[0::2] = .16
        col[..., 1] = np.clip(col[..., 1] + lipw[:, None], 0, 1)
        su = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))])
        sv = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P[:, k // 2], axis=0), axis=1))])
        uv = np.stack(np.broadcast_arrays(su[None, :], sv[:, None]), -1)
        sheet(m, P, mat, col, uv)
        if self.dressed_verges and slipping:
            # At a grazing angle the barrel sides sit clear of the flat pans.
            # Turn the clay down to the bedding. Keep the courses and the entire
            # upper surface intact, using the same offset on each return.
            off = m.fuv[-1][2] - uv[-1, -1]
            # Each return belongs to a single tile. Bridging the lips here
            # would turn faces inside out wherever one course laps the next.
            sides = np.arange(4 * n).reshape(n, 4)[:, [0, 1, 3, 2]]
            for edge, sign in ((0, -1), (-1, 1)):
                pts = P[:, edge]
                flank = np.stack([pts - [0, 0, .051], pts], 1)
                tint = np.stack([col[:, edge] + [.15, -.06, 0, 0], col[:, edge]], 1)
                coords = np.stack([uv[:, edge] + [sign * .051, 0], uv[:, edge]], 1)
                quads = sides[:, ::-sign]
                emit(m, flank, quads, mat, coords.reshape(-1, 2)[quads] + off, tint)

    def _tiles(self, m, f: Face):
        L = f.u1 - f.u0
        n = max(2, round(L / self.row))
        p = L / n
        cover = _arc(p * .30, p * .30, 4, .012)
        pw = p * .5
        pan = np.array([[-pw * .90, .036], [0, .002], [pw * .90, .036]])
        verge = {0: f.verge0, n: f.verge1}
        for i in range(n):
            u = f.u0 + (i + .5) * p
            top = float(f.top(u))
            if f.hip0 or f.hip1:
                top = max(top, float(min(f.top(u - p * .4), f.top(u + p * .4)))) + .02
            self._strip(m, f, u, min(top, f.run - .02), pan, .026, 1.0, False, d0=-.022)
            if float(f.top(u)) > .18:
                self._drip(m, f, u, p)
        for i in range(n + 1):
            if (i == 0 and f.hip0) or (i == n and f.hip1):
                continue
            u = f.u0 + i * p
            if i in verge:
                u += p * .33 if i == 0 else -p * .33
            top = float(f.top(u))
            if top < .16:
                continue
            self._strip(m, f, u, min(top + .02, f.run - .02), cover + [0, .006], .024, .92, True, d0=-.02)
            self._disc(m, f, u, p)

    def _disc(self, m, f: Face, u, p):
        """Round end tile: raised rim, sunken field, central boss."""
        r, n = p * .30, 9
        c = f.p(u, -.02, .020)
        s = float(f.z(u, .06) - f.z(u, -.04)) / .1
        k = 1 / math.sqrt(1 + s * s)
        out = np.array([-f.up[0] * k, -f.up[1] * k, -s * k])
        nrm = np.array([-f.up[0] * s * k, -f.up[1] * s * k, k])
        a = np.array([f.a[0], f.a[1], 0.0])
        t = np.linspace(0, 2 * math.pi, n, endpoint=False)
        ring = np.cos(t)[:, None] * a + np.sin(t)[:, None] * nrm
        V = [c + ring * r * q + out * e for q, e in ((1, -.03), (1, .03), (.79, .03), (.70, .008))]
        V = np.vstack(V + [np.array([c + out * .028])])
        q = [(b * n + i, b * n + (i + 1) % n, (b + 1) * n + (i + 1) % n, (b + 1) * n + i) for b in range(3) for i in range(n)]
        uv = [np.stack([np.array([i, i + 1, i + 1, i]) * r * .63, np.array([b, b, b + 1, b + 1]) * .03], 1) for b in range(3) for i in range(n)]
        tone = (.32 + .3 * self.rng.random(), .25 + .2 * self.rng.random(), .25 * self.moss * self.rng.random(), 0)
        ids = emit(m, V, np.array(q), "Tile_Ridge", np.array(uv), tone)
        tri = [(ids.start + 3 * n + i, ids.start + 3 * n + (i + 1) % n, ids.stop - 1) for i in range(n)]
        m.faces += tri
        m.fuv += [np.array([[0, 0], [.03, 0], [.015, .03]])] * n
        m.fmat += [m.slot("Tile_Ridge")] * n
        m.faces.append(tuple(ids.start + i for i in reversed(range(n))))      # closed behind, seen from under the eave
        m.fuv.append(np.stack([np.cos(t), np.sin(t)], 1)[::-1] * r)
        m.fmat.append(m.slot("Tile_Ridge"))

    def _drip(self, m, f: Face, u, p):
        """Scalloped drip tile closing the pan."""
        w = p * .46
        us = np.linspace(-w, w, 5)
        hi, lo = np.array([.036, .012, .004, .012, .036]), np.array([-.005, -.062, -.094, -.062, -.005])
        d = np.array([-.022, -.034, -.014, -.002])
        z = np.stack([hi + .026, lo, lo + .012, hi + .020])
        rows = [f.p(u + us, d[k], z[k]) for k in range(4)]
        tone = (.35 + .25 * self.rng.random(), .16, .3 * self.moss * self.rng.random(), 0)
        sheet(m, np.stack(rows)[::-1], "Tile_Roof", tone)

    # -- carpentry --------------------------------------------------------------------------------------------
    def _board(self, m, f: Face):
        """Boarding: upper face, soffit and closed edges. A half-hip slope is laid in three panels."""
        if f.gin:
            spans = [(f.u0, f.u0 + f.gin, 0, 1), (f.u0 + f.gin, f.u1 - f.gin, 1, 1), (f.u1 - f.gin, f.u1, 1, 0)]
        else:
            spans = [(f.u0, f.u1, not f.hip0, not f.hip1)]
        for a, b, open0, open1 in spans:
            us = np.linspace(a, b, max(2, int((b - a) / .7)) + 1)
            if f.hip0 and not f.gin:
                us = np.unique(np.concatenate([us, [a + f.run, b - f.run]]).clip(a, b))
            us = np.concatenate([[a + 1e-3], us[1:-1], [b - 1e-3]])
            tops = np.maximum(f.top(us), .02)
            t = np.linspace(0, 1, max(4, int(f.run / .7) + 1))[:, None]
            D, U = t * tops[None, :], np.repeat(us[None, :], len(t), 0)
            top, bot = f.p(U, D, -.012 * np.clip(D / .3, 0, 1)), f.p(U, D, -BOARD)      # flat panels ride up to 4 mm above the curve, keep them under the pans
            sheet(m, top, "Timber_Dark", (.3, 0, 0, 1), np.stack([D, U], -1))
            sheet(m, bot[:, ::-1], "Timber_Dark", (.22, 0, 0, 1), np.stack([D, U], -1)[:, ::-1])
            sheet(m, np.stack([bot[0], top[0]]), "Timber_Dark", (.35, .1, .1, .2))
            if open0:
                sheet(m, np.stack([top[:, 0], bot[:, 0]]), "Timber_Dark", (.35, .1, .1, .2))
            if open1:
                sheet(m, np.stack([bot[:, -1], top[:, -1]]), "Timber_Dark", (.35, .1, .1, .2))

    def _sweep(self, m, f, u, d, n, w, h, mat, color, rounded=False):
        path = f.p(np.full(len(d), u) if np.size(u) == 1 else u, d, n)
        if rounded:
            t = np.linspace(0, 2 * math.pi, 8, endpoint=False)
            prof = np.stack([np.cos(t) * w / 2, np.sin(t) * h / 2], 1)
        else:
            c = min(w, h) * .14
            x, y = w / 2, h / 2
            prof = [(-x, -y + c), (-x + c, -y), (x - c, -y), (x, -y + c), (x, y), (-x, y)]
        m.sweep(prof, path, mat, color=color)

    def _packing(self, m, f, u, start, d, tone):
        """Strip 50 mm wide on the crown of a round rafter, let 5 mm into the boards and 8 mm onto the rafter.
        The flying rafter fills those 35 mm only over the eaves. Both flanks are all of it that shows."""
        held = m.rng.getstate()         # an added part leaves every tile as it was
        d = np.r_[start, d[d > start + .05]]
        for side in (-1, 1):
            low, high = (f.p(np.full(len(d), u + side * .025), d, -BOARD + n) for n in (-.043, .005))
            sheet(m, np.stack([low, high] if side > 0 else [high, low]), "Timber_Dark", tone, np.stack([np.stack([d, np.full(len(d), v)], 1) for v in (0, .048)]))
        m.rng.setstate(held)

    def _eaves(self, m, f: Face, wall_d):
        """Rafters, flying rafters, eave laths. wall_d: plan distance from the lip to the wall line on this face."""
        L, tone = f.u1 - f.u0, (.25, .05, 0, 1)
        gap = .34 if self.tiers == 1 else .30
        n = max(2, round((L - .3) / gap))
        for i in range(n + 1):
            u = f.u0 + .15 + (L - .3) * i / n + self.rng.uniform(-.012, .012)
            top = float(f.top(u))
            if top < .3:
                continue
            end = top if self.exposed else min(top, wall_d + .22)
            start = .10 if self.tiers == 1 else .10 + min(.42, wall_d * .42)
            if end - start < .12:
                continue
            k = max(2, int((end - start) / .8) + 1)
            d = np.linspace(start, end - .01, k)
            if self.tiers == 1:
                self._sweep(m, f, u, d, -BOARD - RAFTER / 2 + .004, .085, RAFTER, "Timber_Dark", tone)
            else:
                self._sweep(m, f, u, d, -BOARD - RAFTER / 2 - .035, .10, RAFTER, "Timber_Dark", tone, True)
                inner = min(top, wall_d * .9 + .1)
                self._sweep(m, f, u, np.linspace(.07, inner, 2), -BOARD - .032, .075, .07, "Timber_Dark", tone)
                if self.exposed and d[-1] - inner > .1:
                    self._packing(m, f, u, inner, d, tone)
        us = np.linspace(f.u0 + (.03 if f.hip0 else 0), f.u1 - (.03 if f.hip1 else 0), max(4, int(L / .8)))
        self._sweep(m, f, us, np.full(len(us), .045), -.022, .07, .085, "Timber_Dark", (.45, .12, .12, .35))
        if self.tiers == 2:
            self._sweep(m, f, us[1:-1], np.full(len(us) - 2, .10 + min(.42, wall_d * .42)), -BOARD - .045, .05, .07, "Timber_Dark", tone)

    def _barge(self, m, f: Face, end: int, kind: str, inset: float = 0.0, foot: float = -.02):
        """Verge finish on the free edge of a slope. inset and foot place it on a half-hip's upper gable."""
        u = f.u0 + inset if end == 0 else f.u1 - inset
        sgn = -1 if end == 0 else 1
        d = np.linspace(foot, f.run, max(5, int(f.run / .6) + 2))
        hi = .066 if not inset else .105      # lime bedding closes the tile ends: outer face, top, inner face
        for (ua, na), (ub, nb) in (((u, -.03), (u, hi)), ((u, hi), (u - sgn * .024, hi)), ((u - sgn * .024, hi), (u - sgn * .024, .0))):
            bed = np.stack([f.p(np.full(len(d), ua), d, na), f.p(np.full(len(d), ub), d, nb)], 1)
            sheet(m, bed if sgn < 0 else bed[:, ::-1], "Tile_Ridge", (.35, .1, .15, 0))
        if kind == "flush":
            return
        if kind == "board":
            deep = .30 + .02 * self.rng.random()
            a, b = f.p(np.full(len(d), u), d, .03), f.p(np.full(len(d), u), d, .03 - deep)
            taper = np.clip(np.linspace(.55, 1.3, len(d)), 0, 1)[:, None]
            b = a + (b - a) * taper
            out = np.array([f.a[0], f.a[1], 0.0]) * sgn
            ring = [a + out * .012, b + out * .012, b - out * .036, a - out * .036]
            col = (.4, .2, .18, .25)
            for r0, r1 in zip(ring, ring[1:] + ring[:1]):
                s = np.stack([r0, r1], 1)
                if self.dressed_verges and r0 is ring[0]:
                    # Cut a shallow quirk above a weathered bead, stopping both
                    # before the board ends. No point stands proud of the verge.
                    t = np.array([0, .12, .16, .22, .25, .74, .79, .85, .91, 1])
                    cut = np.array([0, 0, .011, .011, .004, .004, .014, .014, .001, 0])
                    stop = np.minimum(1, np.minimum(d - d[0], d[-1] - d) * 1.5)
                    s = r0[:, None] + (r1 - r0)[:, None] * t[None, :, None]
                    s -= out * (stop[:, None] * cut)[..., None]
                    c = np.tile(col, (len(d), len(t), 1))
                    c[..., 0] += .16 * np.exp(-d[:, None] / 1.1) + 9 * cut
                    c[..., 1] = [.05, .26, .14, .08, .25, .21, .05, .02, .51, .36]
                    sheet(m, s[:, ::sgn], "Timber_Dark", c[:, ::sgn])
                else:
                    sheet(m, s if sgn > 0 else s[:, ::-1], "Timber_Dark", col)
            cap = np.stack([ring[0][0], ring[1][0], ring[2][0], ring[3][0]])
            m.add(cap, [(0, 1, 2, 3) if sgn < 0 else (3, 2, 1, 0)], "Timber_Dark", color=col)
        else:  # corbelled plaster band under the verge
            for w, h, n in ((.13, .10, -.05), (.075, .09, -.135)):
                off = u - sgn * (.13 - w + w / 2 + .02)
                self._sweep(m, f, off, d, n, w, h, "Plaster_Lime", (.35, .25, .2, .35))

    # -- ridges -----------------------------------------------------------------------------------------------
    @staticmethod
    def _ridge_prof(h, w):
        """Stacked flat tiles under a round cap, counter-clockwise."""
        cap = w * .30
        lay = [(w * .50, -.10), (w * .46, .015), (w * .38, h * .22), (w * .48, h * .25), (w * .47, h * .34), (w * .33, h * .37), (w * .33, h * .62),
               (w * .44, h * .66), (w * .42, h * .75)] if h > .2 else [(w * .5, -.10), (w * .46, .02), (w * .36, h * .3), (w * .46, h * .4), (w * .44, h * .7)]
        t = np.linspace(.14, .86, 5) * math.pi
        arc = [(math.cos(a) * cap, h * .74 + math.sin(a) * (h * .26)) for a in t]
        right = lay + arc
        return [(x, y) for x, y in right] + [(-x, y) for x, y in reversed(lay)]

    def _ridge(self, m, path, h, w, shared=(False, False)):
        prof = self._ridge_prof(h, w)
        path = np.asarray(path)
        x, y = path[:, 0], path[:, 1]
        moss = np.clip(self.damp(x, y) * .5 + .3, 0, 1) * self.moss
        col = np.stack([np.full(len(path), .3), np.full(len(path), .15), moss, np.zeros(len(path))], 1).repeat(len(prof), 0)
        m.sweep(prof, path, "Tile_Ridge", color=col)
        # The sweep follows the pitch at its ends. Cut each shared end plumb
        # to the lime verge so the lower lip stays out of the next shop.
        if shared[0]:
            m.v[-1][:len(prof), 0] = path[0, 0]
        if shared[1]:
            m.v[-1][-len(prof):, 0] = path[-1, 0]
        # cap joints: thin collars so the ridge reads as separate tiles
        seg = np.linalg.norm(np.diff(path, axis=0), axis=1)
        run = np.concatenate([[0], np.cumsum(seg)])
        n = max(1, int(run[-1] / .42))
        t = np.linspace(.15, .85, 5) * math.pi
        for i in range(1, n):
            s = run[-1] * i / n
            q = np.array([np.interp(s + e, run, path[:, k]) for e in (-.022, .022) for k in range(3)]).reshape(2, 3)
            r = w * .30 + .012
            m.sweep([(math.cos(a) * r, h * .74 + math.sin(a) * (h * .26 + .012)) for a in t], q, "Tile_Ridge", caps=True,
                    color=(.4, .2, .2, 0))

    def _finial(self, m, pos, dirn, h, kind, w):
        """Ridge end. dirn: unit plan vector pointing off the roof."""
        d = np.array([dirn[0], dirn[1], 0.0])
        side = np.array([-d[1], d[0], 0.0])
        frame = np.stack([d, [0, 0, 1.0], np.cross(d, [0, 0, 1.0])], 1)
        s = h / .34
        col = (.35, .2, .3 * self.moss, 0)
        if kind == "cap":
            poly = [(-.16, -.12), (.05, -.12), (.07, .10), (.12, .20), (.11, .35), (.03, .42), (-.05, .37), (-.16, .34)]
        elif kind == "curl":
            poly = [(-.22, -.12), (.06, -.12), (.08, .12), (.17, .24), (.31, .40), (.36, .56), (.29, .60), (.21, .50), (.08, .41), (-.06, .37), (-.22, .345)]
        else:
            poly = [(-.34, -.12), (.10, -.12), (.13, .16), (.20, .30), (.17, .50), (.20, .74), (.10, .92), (-.06, .95), (-.14, .84), (-.03, .80),
                    (.00, .68), (-.08, .56), (-.20, .52), (-.24, .40), (-.34, .345)]
        poly = np.array(poly) * [s if kind != "cap" else 1.0, s]
        plate(m, poly, w * (.62 if kind != "owl" else .72), frame, np.asarray(pos), "Tile_Ridge", .016, col)
        for q in (-1, 1):  # face disc
            c = np.asarray(pos) + d * .0 + side * q * w * (.31 if kind != "owl" else .36) + np.array([0, 0, .2 * s])
            m.cylinder(c - side * q * .02, c + side * q * .018, .075 * s, .06 * s, 10, "Tile_Ridge", color=col)

    # -- hulls ------------------------------------------------------------------------------------------------
    def _hulls(self, m, f: Face, bands: int):
        cuts = list(np.linspace(0, f.run - .001, bands + 1))
        if f.gin and f.gin < f.run - .1:
            cuts = sorted(set([0, f.gin] + [c for c in cuts if abs(c - f.gin) > .5]))
        for da, db in zip(cuts, cuts[1:]):
            a0, a1 = f.lo(da if not f.gin or da < f.gin - 1e-6 else f.gin + .01), f.hi(da if not f.gin or da < f.gin - 1e-6 else f.gin + .01)
            b0, b1 = f.lo(db), f.hi(db)
            if b1 - b0 < .02:
                b0 = b1 = (b0 + b1) / 2
            for t0, t1 in ((0, .2), (.2, .8), (.8, 1)):
                pts = []
                for d, lo, hi in ((da, a0, a1), (db, b0, b1)):
                    for t in (t0, t1):
                        u = lo + (hi - lo) * t
                        pts += [f.p(u, d, .09), f.p(u, d, -.12)]
                m.hull_points(np.array(pts))


class Roof(_Base):
    def __init__(self, x0, x1, y0, y1, z, form="gable", axis="x", over=.9, pitch=30.0, curve=.34, lift=None, sag=.04,
                 gable_in=None, row=.32, course=.40, age=.5, moss=.45, exposed=False, tiers=1, ridge_kind="cap", ridge_h=.32,
                 verge=None, seed=0, *, dressed_verges=False):
        super().__init__(seed, row, course, age, moss, tiers, exposed)
        self.dressed_verges = dressed_verges
        o = {k: float(over if np.isscalar(over) else over.get(k, .9)) for k in "NSEW"}
        vg = dict(verge or {})
        self.axis, self.form = axis, form
        if axis == "y":  # internal frame has the ridge along X. world = (-Y, X)
            back = {v: k for k, v in TURN.items()}
            o, vg = {back[k]: v for k, v in o.items()}, {back[k]: v for k, v in vg.items()}
            x0, x1, y0, y1 = y0, y1, -x1, -x0
        self.rect, self.over = (x0, x1, y0, y1), o
        self.ex0, self.ex1, self.ey0, self.ey1 = x0 - o["W"], x1 + o["E"], y0 - o["S"], y1 + o["N"]
        self.R, self.half = (self.ey1 - self.ey0) / 2, (self.ex1 - self.ex0) / 2
        self.cx, self.cy = (self.ex0 + self.ex1) / 2, (self.ey0 + self.ey1) / 2
        if form != "gable" and self.half < self.R - 1e-6:
            raise ValueError("hip and halfhip need the ridge along the longer side")
        self.pitch, self.curve, self.sag = pitch, curve, sag
        self.lift = (.10 if form == "gable" else .26) if lift is None else lift
        self.reach = 3.2 if form == "gable" else 2.8
        self.G = None if form != "halfhip" else (gable_in or min(max(o["E"], o["W"]) + 1.1, self.R * .62, self.half - .8))
        self.depth = BOARD + RAFTER + (.04 if tiers == 2 else 0)
        self.rise = self.R * math.tan(math.radians(pitch))
        lines = [self._h(o["S"]), self._h(o["N"])] + ([self._h(o["E"]), self._h(o["W"])] if form != "gable" else [])
        self.base = z + self.depth - min(lines)
        self.ridge_kind, self.ridge_h = ridge_kind, ridge_h
        self.verge = {k: vg.get(k) or self._verge(o[k]) for k in "EW"}
        cx, cy, R, H = self.cx, self.cy, self.R, self.half
        hip, G = form != "gable", self.G
        span = self._span(form, R, G)
        ends = lambda s: None if form == "hip" else ("board" if form == "halfhip" else self.verge[s])
        self.faces = [Face("S", (self.ex0, self.ey0), 0, 2 * H, R, self._zf, span(2 * H), hip, hip, G, ends("W"), ends("E")),
                      Face("N", (self.ex1, self.ey1), 0, 2 * H, R, self._zf, span(2 * H), hip, hip, G, ends("E"), ends("W"))]
        if hip:
            top = R if form == "hip" else G + .36
            side = lambda u: np.minimum(np.minimum(u, 2 * R - u), top)
            self.faces += [Face("E", (self.ex1, self.ey0), 0, 2 * R, top, self._zf, side, True, True),
                           Face("W", (self.ex0, self.ey1), 0, 2 * R, top, self._zf, side, True, True)]
        self.eave_z = float(self._zf(cx, self.ey0, 0.0)) - .05
        self.ridge_z = float(self._zf(cx, cy, R)) + ridge_h + .05
        self.gables = self._gable_walls()

    @staticmethod
    def _verge(over):
        """Finish of a gable edge by how far the roof runs past the wall."""
        return "board" if over >= .3 else "plaster" if over >= .05 else "flush"

    @staticmethod
    def _span(form, R, G):
        """Run of a long face at u along an eave of length L, as span(L)(u)."""
        if form == "hip":
            return lambda L: (lambda u: np.minimum(np.minimum(u, L - u), R))
        if form == "halfhip":
            return lambda L: (lambda u: np.where(np.minimum(u, L - u) < G, np.minimum(u, L - u), R))
        return lambda L: (lambda u: np.full(np.shape(u), R))

    def _gable_walls(self):
        """The wall triangles a builder has to close, in the frame of the caller."""
        gables, G = [], self.G
        if self.form == "gable":
            gables = [{"side": s, "at": self.rect[i], "a0": self.rect[2], "a1": self.rect[3]} for s, i in (("W", 0), ("E", 1))]
        elif self.form == "halfhip":
            gables = [{"side": "W", "at": self.ex0 + G + .30, "a0": self.ey0 + G + .55, "a1": self.ey1 - G - .55, "z0": self.base + float(self._h(G + .3))},
                      {"side": "E", "at": self.ex1 - G - .30, "a0": self.ey0 + G + .55, "a1": self.ey1 - G - .55, "z0": self.base + float(self._h(G + .3))}]
        if self.axis == "y":
            gables = [{**g, "side": TURN[g["side"]], "a0": -g["a1"], "a1": -g["a0"]} for g in gables]
        return gables

    # -- surface ----------------------------------------------------------------------------------------------
    def _h(self, d):
        q = np.asarray(d, float) / self.R
        return self.rise * ((1 - self.curve) * q + self.curve * q * np.abs(q))

    def _zf(self, x, y, d):
        ax = np.minimum(x - self.ex0, self.ex1 - x)
        ay = np.minimum(y - self.ey0, self.ey1 - y)
        a = ax if self.form == "gable" else np.maximum(ax, ay)
        g = np.clip(1 - a / self.reach, 0, 1.2) ** 2
        q = np.clip(np.asarray(d, float) / self.R, 0, 1)
        t = np.clip((x - self.ex0) / (2 * self.half), 0, 1)
        return self.base + self._h(d) + self.lift * g - self.sag * np.sin(math.pi * t) * (.35 + .65 * q) + .018 * self.wave(x, y) * self.age * 1.6

    def _in(self, x, y):
        return (np.asarray(y, float), -np.asarray(x, float)) if self.axis == "y" else (np.asarray(x, float), np.asarray(y, float))

    def top(self, x, y):
        X, Y = self._in(x, y)
        dy = self.R - np.abs(Y - self.cy)
        dx = self.half - np.abs(X - self.cx)
        d = dy if self.form == "gable" else np.minimum(dx, dy) if self.form == "hip" else np.where(dx < self.G, np.minimum(dx, dy), dy)
        z = self._zf(X, Y, d)
        return float(z) if np.ndim(z) == 0 else z

    def under(self, x, y):
        X, Y = self._in(x, y)
        dy = self.R - np.abs(Y - self.cy)
        s = self.rise / self.R * (1 - self.curve + 2 * self.curve * np.clip(dy / self.R, 0, 1))
        return self.top(x, y) - self.depth * np.sqrt(1 + s * s)

    def _world(self, side):
        return {v: k for k, v in TURN.items()}[side] if self.axis == "y" else side

    def wall_top(self, side):
        s = self._world(side)
        x0, x1, y0, y1 = self.rect
        X, Y = {"S": (self.cx, y0), "N": (self.cx, y1), "E": (x1, self.cy), "W": (x0, self.cy)}[s]
        if self.form == "gable" and s in "EW":
            Y = y0
        x, y = (-Y, X) if self.axis == "y" else (X, Y)
        return self.under(x, y)

    def eave_line(self, side, n=12):
        s = self._world(side)
        f = next(q for q in self.faces if q.side == s)
        p = f.p(np.linspace(f.u0, f.u1, n), -.03, -.02)
        if self.axis == "y":
            p = np.stack([-p[:, 1], p[:, 0], p[:, 2]], 1)
        return p

    def curl_tip(self, side):
        """How far the upturned ridge end on a gable `side` reaches beyond the wall rectangle, 0 where there is none."""
        if self.form != "gable" or self.ridge_kind != "curl":
            return 0.0
        return self.over[self._world(side)] + .03 - .02 + CURL * self.ridge_h / .34

    # -- build ------------------------------------------------------------------------------------------------
    def build(self, m: Mesh, hulls: bool = True, tiles: bool = True, curl_limits=None) -> "Roof":
        """curl_limits: {side: metres beyond the wall rectangle} that an upturned ridge end must stay inside."""
        t = Fast(m.name + "_roof", 0)
        t.rng = self.rng
        x0, x1, y0, y1 = self.rect
        for f in self.faces:
            if tiles:
                self._tiles(t, f)
            self._board(t, f)
            self._eaves(t, f, self.over[f.side])
            if self.form == "gable" or f.side in "NS":
                for e, k in ((0, f.verge0), (1, f.verge1)):
                    if k and self.form == "gable":
                        self._barge(t, f, e, k)
                    elif k:
                        self._barge(t, f, e, k, self.G, self.G - .05)
            if hulls:
                self._hulls(t, f, 3 if f.run > 3 else 2)
        self._purlins(t)
        self._ridges(t, curl_limits)
        m.merge(t, rot=90.0 if self.axis == "y" else 0.0)
        return self

    def _purlins(self, m):
        x0, x1, y0, y1 = self.rect
        lo, hi = self.ex0 + (.05 if self.over["W"] >= .3 else self.over["W"] + .1), self.ex1 - (.05 if self.over["E"] >= .3 else self.over["E"] + .1)
        if self.form != "gable":
            lo, hi = self.ex0 + self.G + .05 if self.G else self.ex0 + self.R, self.ex1 - self.G - .05 if self.G else self.ex1 - self.R
        r = .085
        k = 1 if self.R < 3 else 2
        ys = [self.cy] + [self.cy + s * self.R * i / (k + 1) for i in range(1, k + 1) for s in (-1, 1)]
        for y in ys:
            d = self.R - abs(y - self.cy)
            if self.G and d < self.G:
                continue
            a, b = (lo, hi) if self.form != "hip" else (self.ex0 + d + .1, self.ex1 - d - .1)
            if b - a < .3:
                continue
            xs = np.linspace(a, b, 5)
            z = self._zf(xs, np.full(5, y), d) - self.depth * 1.12 - r
            t = np.linspace(0, 2 * math.pi, 10, endpoint=False)
            m.sweep(np.stack([np.cos(t) * r, np.sin(t) * r], 1), np.stack([xs, np.full(5, y), z], 1), "Timber_Dark", color=(.2, .05, 0, .9))
        if self.form != "gable":  # hip beams
            for sx, ex in ((1, self.ex0), (-1, self.ex1)):
                for sy, ey in ((1, self.ey0), (-1, self.ey1)):
                    top = self.R if self.form == "hip" else self.G
                    t = np.linspace(.16, top if self.exposed else min(top, max(self.over.values()) + .5), 5)
                    X, Y = ex + sx * t, ey + sy * t
                    m.sweep([(-.07, -.11), (.07, -.11), (.07, .09), (-.07, .09)],
                            np.stack([X, Y, self._zf(X, Y, t) - self.depth - .03], 1), "Timber_Dark", color=(.25, .1, 0, .9))

    def _ridges(self, m, curl_limits=None):
        h, w = self.ridge_h, .30 + .12 * self.ridge_h
        flush = {s: self.form == "gable" and self.over[s] < .05 for s in "EW"}
        a = self.ex0 + (self.R if self.form == "hip" else self.G if self.G else (.0 if flush["W"] else -.03))
        b = self.ex1 - (self.R if self.form == "hip" else self.G if self.G else (.0 if flush["E"] else -.03))
        if b - a > .2:
            xs = np.linspace(a, b, max(6, int((b - a) / .7)))
            q = np.abs((xs - (a + b) / 2) / ((b - a) / 2))
            z = self._zf(np.clip(xs, self.ex0, self.ex1), np.full(len(xs), self.cy), self.R) - .02 + .10 * (h / .32) * q ** 6
            path = np.stack([xs, np.full(len(xs), self.cy), z], 1)
            # The joined gable has a recessed verge. Seat the 120 mm cap
            # against its end plane instead of letting it overrun the seam.
            west, east = (flush[s] and self.over[s] < 0 for s in "WE")
            inset = [.12 if west else .02, .12 if east else .02]
            for world_side, allowed in (curl_limits or {}).items():
                if self.ridge_kind != "curl" or self.form != "gable":
                    continue
                side = self._world(world_side)
                i, sign = (0, -1) if side == "W" else (-1, 1)
                end = self.rect[0 if i == 0 else 1] + sign * allowed
                # Leave 20 mm for the swept lip and the full reach of the tip.
                path[i, 0] = sign * min(sign * path[i, 0], sign * end - .02)
                inset[i] = max(.02, CURL * h / .34 + sign * (path[i, 0] - end) + .005)
            self._ridge(m, path, h, w, shared=(west, east))
            self._finial(m, path[0] + [inset[0], 0, 0], (-1, 0), h, "cap" if flush["W"] else self.ridge_kind, w)
            self._finial(m, path[-1] - [inset[1], 0, 0], (1, 0), h, "cap" if flush["E"] else self.ridge_kind, w)
        else:
            c = np.array([self.cx, self.cy, float(self._zf(self.cx, self.cy, self.R))])
            m.lathe([(.30, -.12), (.30, .06), (.20, .10), (.22, .2), (.12, .26), (.16, .4), (.13, .5), (.04, .62), (0.001, .66)], c, "Tile_Ridge", 12, (.35, .2, .2, 0))
        if self.form != "gable":
            self._hip_ridges(m, h * .62, w * .74)

    def _hip_ridges(self, m, hh, hw):
        """Ridges down the four corners, and along the gable edges of a half hip."""
        for sx, ex in ((1, self.ex0), (-1, self.ex1)):
            for sy, ey in ((1, self.ey0), (-1, self.ey1)):
                top = self.R if self.form == "hip" else self.G
                t = np.linspace(top, .30, max(5, int(top / .5) + 2))
                X, Y = ex + sx * t, ey + sy * t
                z = self._zf(X, Y, t) + .02 + .07 * np.clip(1 - (t - .3) / 1.0, 0, 1) ** 2
                path = np.stack([X, Y, z], 1)
                self._ridge(m, path, hh, hw)
                k = 1 / math.sqrt(2)
                self._finial(m, path[-1], (-sx * k, -sy * k), hh * 1.1, "curl" if self.ridge_kind != "cap" else "cap", hw)
                t2 = np.linspace(.34, -.03, 3)
                X, Y = ex + sx * t2, ey + sy * t2
                ring = np.linspace(.12, .88, 6) * math.pi
                m.sweep([(-.125, -.09), (.125, -.09), (.125, .0), (.09, .02)] + [(math.cos(a) * .085, .02 + math.sin(a) * .08) for a in ring] + [(-.09, .02), (-.125, .0)],
                        np.stack([X, Y, self._zf(X, Y, t2) + .045], 1), "Tile_Roof", color=(.3, .25, .2, 0))
                if self.G:  # descending ridge along the gable edge
                    t = np.linspace(self.R - .12, self.G - .1, max(4, int((self.R - self.G) / .5) + 2))
                    X, Y = np.full(len(t), ex + sx * (self.G + .13)), ey + sy * t
                    self._ridge(m, np.stack([X, Y, self._zf(X, Y, t) + .02], 1), hh, hw)


class Skirt(_Base):
    def __init__(self, x0, x1, y0, y1, z, sides="S", depth=1.2, pitch=24.0, curve=.3, lift=None, row=.32, course=.38, age=.5, moss=.45,
                 extend=None, hip_ends=False, tiers=1, carry=True, ridge_h=.17, seed=0, exposed=True, wrap=.9):
        super().__init__(seed, row, course, age, moss, tiers, exposed)
        self.rect, self.P, self.curve, self.carry, self.ridge_h = (x0, x1, y0, y1), depth, curve, carry, ridge_h
        self.rise = depth * math.tan(math.radians(pitch))
        self.sides = "".join(sides)
        self.z0, self.depth = z - self.rise, BOARD + RAFTER + (.04 if tiers == 2 else 0)
        self.lift = (.12 if len(self.sides) > 1 or hip_ends else .03) if lift is None else lift
        ext = extend or {}
        seq = "SENW"  # counter-clockwise, u runs toward the next side
        self.short = {}
        spec = {s: None for s in self.sides}
        if hip_ends:
            for s in list(self.sides):
                for q, first in ((seq[(seq.index(s) + 1) % 4], True), (seq[seq.index(s) - 1], False)):
                    if q not in spec and ext.get(q, 0) is not None and q not in ext:
                        spec[q] = first  # stub that keeps only the end nearest its neighbour
        P = depth
        size = {"S": x1 - x0, "N": x1 - x0, "E": y1 - y0, "W": y1 - y0}
        org = {"S": (x0, y0 - P), "E": (x1 + P, y0), "N": (x1, y1 + P), "W": (x0 - P, y1)}
        self.corner = {s: org[s] for s in spec}
        for s, stub in spec.items():
            nxt, prv = seq[(seq.index(s) + 1) % 4], seq[seq.index(s) - 1]
            h0, h1 = prv in spec, nxt in spec
            L = size[s]
            u0 = -P if h0 else -ext.get(prv, 0.0)
            u1 = L + P if h1 else L + ext.get(nxt, 0.0)
            if stub is True:
                u1, h1 = wrap, False
            elif stub is False:
                u0, h0 = L - wrap, False
            fn = (lambda a, b, p, q: lambda u: np.minimum(np.minimum(u - a if p else P, b - u if q else P), P) * np.ones(np.shape(u)))(u0, u1, h0, h1)
            self.faces.append(Face(s, org[s], u0, u1, P, self._mk(s, u0, u1, h0, h1, org[s]), fn, h0, h1, None,
                                   None if h0 else "board" if stub is False else self._v(ext.get(prv, 0.0)),
                                   None if h1 else "board" if stub is True else self._v(ext.get(nxt, 0.0))))
        self.eave_z = self.z0 - .05

    @staticmethod
    def _v(e):
        return "flush" if e <= .02 else "board"

    def _h(self, d):
        q = np.asarray(d, float) / self.P
        return self.rise * ((1 - self.curve) * q + self.curve * q * np.abs(q))

    def _mk(self, s, u0, u1, h0, h1, org):
        ox, oy = OUT[s]
        a = np.array([-oy, ox], float)

        def z(x, y, d):
            u = (np.asarray(x, float) - org[0]) * a[0] + (np.asarray(y, float) - org[1]) * a[1]
            far = np.full(np.shape(u), 9.0)
            near = np.minimum(np.maximum(u - u0, d) if h0 else far, np.maximum(u1 - u, d) if h1 else far)
            g = np.clip(1 - near / 2.2, 0, 1.2) ** 2
            return self.z0 + self._h(d) + self.lift * g + .010 * self.wave(x, y) * self.age * 1.6 * np.clip(1.1 - np.asarray(d) / self.P, 0, 1)
        return z

    def _pick(self, x, y):
        x0, x1, y0, y1 = self.rect
        best = None
        for f in self.faces:
            d = (x - f.o[0]) * f.up[0] + (y - f.o[1]) * f.up[1]
            if best is None or d < best[1]:
                best = (f, d)
        return best

    def top(self, x, y):
        f, d = self._pick(float(x), float(y))
        return float(f._z(x, y, d))

    def under(self, x, y):
        return self.top(x, y) - self.depth * 1.1

    def eave_line(self, side, n=12):
        f = next(q for q in self.faces if q.side == side)
        return f.p(np.linspace(f.u0, f.u1, n), -.03, -.02)

    def build(self, m: Mesh, hulls: bool = True, tiles: bool = True) -> "Skirt":
        keep, m.rng = m.rng, self.rng
        for f in self.faces:
            if tiles:
                self._tiles(m, f)
            self._board(m, f)
            self._eaves(m, f, self.P)
            for e, k in ((0, f.verge0), (1, f.verge1)):
                if k:
                    self._barge(m, f, e, k)
            if hulls:
                self._hulls(m, f, 1 if f.run < 1.6 else 2)
            a, b = f.u0 + (self.P if f.hip0 else 0), f.u1 - (self.P if f.hip1 else 0)
            us = np.linspace(a, b, max(3, int((b - a) / .8)))
            self._ridge(m, f.p(us, np.full(len(us), self.P - .05), .0), self.ridge_h, .24)
            if self.carry:
                t = np.linspace(0, 2 * math.pi, 10, endpoint=False)
                d = np.full(len(us), self.P * .38)
                q = f.p(us, d) - [0, 0, self.depth * 1.1 + .06]
                m.sweep(np.stack([np.cos(t) * .065, np.sin(t) * .065], 1), q, "Timber_Dark", color=(.2, .05, 0, 1))
                q = f.p(us, np.full(len(us), self.P - .05)) - [0, 0, self.depth * 1.1 + .08]
                m.sweep([(-.05, -.09), (.05, -.09), (.05, .09), (-.05, .09)], q, "Timber_Dark", color=(.2, .05, 0, 1))
            if f.hip1:
                g = next(q for q in self.faces if q.side == {"S": "E", "E": "N", "N": "W", "W": "S"}[f.side])
                t = np.linspace(self.P, .26, 5)
                path = f.p(f.u1 - t, t, .02)
                path[:, 2] += .05 * np.clip(1 - (t - .26) / .8, 0, 1) ** 2
                self._ridge(m, path, self.ridge_h, .22)
                dr = (path[-1] - path[0])[:2]
                self._finial(m, path[-1], dr / np.linalg.norm(dr), self.ridge_h * 1.1, "curl", .22)
                t2 = np.linspace(.3, -.03, 3)
                ring = np.linspace(.12, .88, 6) * math.pi
                m.sweep([(-.125, -.09), (.125, -.09), (.125, .0), (.09, .02)] + [(math.cos(a) * .085, .02 + math.sin(a) * .08) for a in ring] + [(-.09, .02), (-.125, .0)],
                        f.p(f.u1 - t2, t2, .045), "Tile_Roof", color=(.3, .25, .2, 0))
                t3 = np.linspace(.16, self.P, 4)
                m.sweep([(-.06, -.09), (.06, -.09), (.06, .08), (-.06, .08)], f.p(f.u1 - t3, t3, -self.depth - .02), "Timber_Dark", color=(.25, .1, 0, .9))
        m.rng = keep
        return self
