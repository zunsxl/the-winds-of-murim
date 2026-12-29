"""Ordinary buildings of Shuangjin: one complete walk-in shell per lot. Pure Python, see make_houses.py for the driver.

Canonical frame while building: the entrance faces south (-y), x to the viewer's right, z 0 on the finished ground floor.
The finished shell is turned so the entrance meets lot["door"].
"""
from __future__ import annotations

import math
import random
from types import SimpleNamespace

import numpy as np

from tools.shuangjin.arch import joinery as jn
from tools.shuangjin.arch.carpentry import FRONTAGES, Carpentry
from tools.shuangjin.arch.geo import Fast, rz, sheet
from tools.shuangjin.arch.roofs import Roof, Skirt
from tools.shuangjin.arch.weather import finish

ROT = {"S": 0.0, "N": 180.0, "W": -90.0, "E": 90.0}
MAP = {"S": dict(S="S", E="E", N="N", W="W"), "N": dict(S="N", E="W", N="S", W="E"),
       "W": dict(S="W", E="S", N="E", W="N"), "E": dict(S="E", E="N", N="W", W="S")}   # canonical side -> lot side
YAW = {"E": 0.0, "S": 90.0, "W": 180.0, "N": -90.0}
INSET, HALF = .12, .115          # wall centre line inside the envelope, half a post
IN = INSET + HALF                # clear room edge inside the envelope
FLOOR = 4.0
ARC = 1.2                        # depth inside the front wall that an opening street door sweeps
GALLERY = 1.36                   # least depth of an upper gallery, wall line to rail: 1.12 m clear between the two
LANDING = .90                    # least clear way off the head of a flight, between its rail and the wall in front
ORNAMENT = .16                   # tile lips, verge boards and ridge ends may pass the surveyed eave by this much, never more
# Side by side the surveyed allowances leave half a metre between two eaves. Two corners escape that rule: the rear of D5-02
# reaches over the bend of ST-03a, which climbs past it at eave height, and D3-36 turns a corner toward D3-31.
TRIM = {"D5-02": {"N": .66, "E": .66}, "D3-36": {"N": .60, "W": .60}, "D3-31": {"E": .75}}
KITCHENS = ("Cookshop", "Dumpling", "Noodle", "Tea", "Cake", "Guesthouse", "lodg", "hostel", "home", "house", "cottage", "court")


class House:
    def __init__(self, lot: dict, canopy: dict | None = None, neighbours: dict | None = None):
        self.lot, self.fam, self.use = lot, lot["family"], lot["use"]
        self.rng = random.Random(f"house:{lot['id']}")
        self.m = Fast(f"SM_House_{lot['id'].replace('-', '_')}", 1)
        self.door_side = lot["door"]
        side = MAP[self.door_side]
        self.W, self.D = (lot["w"], lot["d"]) if self.door_side in "NS" else (lot["d"], lot["w"])
        self.craft = Carpentry(lot["id"], self.W) if lot["id"] in FRONTAGES else None
        self.eave = {c: min(float(lot["eaves"][s]), TRIM.get(lot["id"], {}).get(s, 9.0)) for c, s in side.items()}
        self.grade = {c: float(lot["grade"][s]) - lot["floor"] for c, s in side.items()}
        self.low = float(lot["gradeMin"]) - lot["floor"]
        self.joined = neighbours or {}
        for s in self.joined:
            self.eave[s] = 0.0
        self.canopy = canopy
        ridge = lot["roof"]["ridge"]
        self.axis = ("x" if ridge == "w" else "y") if self.door_side in "NS" else ("y" if ridge == "w" else "x")
        self.form, self.pitch = lot["roof"]["form"], float(lot["roof"]["pitch"])
        if self.form != "gable":
            self.axis = "x" if self.W > self.D else "y"
        self.fine = lot["upkeep"] == "FineUpkeep"
        self.canal = lot["upkeep"] == "CanalExposure"
        self.age = {"FineUpkeep": .28, "DailyTrade": .55, "CanalExposure": .85}[lot["upkeep"]] * self.rng.uniform(.8, 1.2)
        self.damp = {"FineUpkeep": .22, "DailyTrade": .38, "CanalExposure": .7}[lot["upkeep"]]
        self.front = lot["frontage"]
        self.posts, self.openings, self.rooms, self.covers, self.vols, self.keep = set(), [], [], [], [], []
        self.repairs = set()
        self.doors, self.counters, self.bays, self.hooks, self.hearths, self.smoke = [], [], [], [], [], []
        r = self.rng
        self.pattern = r.choice(["grid", "grid", "bars", "bars", "steps", "lantern", "ice", "diamond"] if not self.fine else ["steps", "steps", "lantern", "ice", "grid", "bars"])
        self.pattern2 = r.choice(["bars", "grid", "steps", "diamond"])
        self.rail = r.choice(["bars", "cross", "panel"])
        self.inn = r.choice(["plaster"] * 6 + ["planks"])
        lime = self.front == "LimeStone"
        self.smooth = True
        self.brace = r.choice(["curved", "curved", "stepped", "strut"])
        self.shut = r.choice(["Timber_Dark", "Timber_Dark", "Timber_Worn"])
        self.mside = r.choice(["plaster"] * 4 + ["planks"]) if lime else r.choice(["plaster"] * 6 + ["planks", "planks", "lap"])
        self.mfront = r.choice(["plaster", "plaster", "planks"]) if lime else r.choice(["planks", "planks", "lap", "worn"])
        if self.canal and self.mside == "plaster":
            self.mside = r.choice(["damp", "plaster", "planks"])
        self.dado = r.choice([.55, .8, .95, 1.1]) if (lime or self.canal) and r.random() < .75 else 0.0
        self.dadomat = r.choice(["Stone_Rubble", "Stone_Ashlar", "Brick_Grey"]) if not self.fine else r.choice(["Stone_Ashlar", "Brick_Grey"])
        self.x0, self.x1, self.y0, self.y1 = -self.W / 2 + INSET, self.W / 2 - INSET, -self.D / 2 + INSET, self.D / 2 - INSET

    def ground(self, x, y, sub=False):
        """Surveyed ground at canonical x, y, relative to the finished floor. sub: what the terrain mesh does under it."""
        from tools.shuangjin.common.frame import lot_to_plan
        from tools.shuangjin.survey import ground
        e, s = lot_to_plan(self.lot, *self.local(x, y))
        return float((ground.subgrade if sub else ground.height)(e, s)) - self.lot["floor"]

    def flight(self, x, y, w, out, going):
        """Entry flight from the wall line at y, outward along `out` (-1 front, 1 rear): foot level and a base below all of it."""
        run = .6
        for _ in range(4):
            foot = float(np.mean([self.ground(x + t * w, y + out * (run + .15)) for t in (-.3, 0, .3)]))
            run = going * (jn.stone_risers(-foot, .17) - 1)
        base = min(self.ground(x + t * w, y + out * (run + .05) * k, sub=True) for t in (-.55, -.25, 0, .25, .55) for k in (0, .5, 1))
        return foot, min(base, foot) - .08

    def front_flight(self, x, y, width):
        """Fit a level stair to the full width of a sloping apron."""
        from tools.shuangjin.common.frame import lot_to_plan
        from tools.shuangjin.survey import ground

        across = np.linspace(-.5, .5, 25)
        wear = np.interp(across, jn.TREAD_X, jn.TREAD_DIP) * jn.STONE_WEAR
        for going in (.31, .26):
            foot, base = self.flight(x, y, width, -1, going)
            count = jn.stone_risers(-foot, .17)
            run = going * (count - 1)
            if going == .31:
                reserved = run       # the remaining space stays clear for the approach
            if count == 1:
                return foot, base, going, reserved
            if run > reserved:
                raise ValueError(f"{self.lot['id']} exceeds its entrance reservation")
            xx, yy = np.meshgrid(x + across * width, y - run - np.linspace(0, .15, 4))
            local = rz(ROT[self.door_side])[:2, :2] @ np.array([xx.ravel(), yy.ravel()])
            e, s = lot_to_plan(self.lot, local[0], -local[1])
            grade = ground.height(e, s).reshape(xx.shape) - self.lot["floor"]
            low = float((grade + wear).min())
            if foot * (count - 1) / count - low <= jn.MAX_RISE:
                return foot, base, going, reserved
        # With the shorter run the stair is clear of the steep apron edge.
        # Lower the first stone as needed and redistribute to the same sill.
        foot = (low + jn.MAX_RISE - .002) * count / (count - 1)
        if jn.stone_risers(-foot, .17) != count or -foot / count + jn.STONE_WEAR > jn.MAX_RISE:
            raise ValueError(f"{self.lot['id']} needs a revised entrance landing")
        return foot, min(base, foot - .08), going, reserved

    # -- parts ------------------------------------------------------------------------------------------------
    def post(self, x, y, z0, z1, shoe=None, round_=False, s=.23, mat="Timber_Dark"):
        key = (round(x, 2), round(y, 2), round(z0, 1))
        if key in self.posts:
            return
        self.posts.add(key)
        shaft = self.craft.shaft if self.craft and not z0 and s >= .25 and abs(y - self.y0) < .01 else sheet
        if round_:
            jn.column(self.m, x, y, z0, z1, s * .62, shoe_kind="drum" if shoe is None else shoe, mat=mat, shaft=shaft)
        else:
            jn.post(self.m, x, y, z0, z1, s, 0, shoe_kind=shoe, mat=mat, shaft=shaft)

    def note(self, kind, c, width, nrm, sill, head, storey, paper=True):
        side = "S" if nrm[1] < -.5 else "N" if nrm[1] > .5 else "E" if nrm[0] > .5 else "W"
        self.openings.append(dict(kind=kind, c=(float(c[0]), float(c[1])), width=float(width), side=side, sill=float(sill), head=float(head), storey=storey, paper=paper))

    def run(self, p0, p1, bays, z0, zt, storey, out="plaster", inn=None, dado=0.0, beam_h=.26, ends=(1, 1), round_=False, shoe=None, dry=False, sill=True, s=.23, smooth=False, drip=True):
        """One wall line, outside on the right of p0 -> p1. bays: [(width or None, kind, options)]."""
        m, inn = self.m, inn or self.inn
        p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
        L = float(np.linalg.norm(p1 - p0))
        d = (p1 - p0) / L
        n, yaw = np.array([d[1], -d[0]]), math.degrees(math.atan2(d[1], d[0]))
        cuts = self._cuts(bays, L)
        smooth = smooth and out in ("plaster", "damp")     # posts buried in the lime, only the corners show
        top = zt - beam_h if not smooth else zt - .01
        skins, joint = self._skins(bays, out)
        if not smooth:
            jn.beam(m, (*(p0 - d * .02), zt - beam_h / 2), (*(p1 + d * .02), zt - beam_h / 2), .24, beam_h)
        self._wall_posts(p0, d, cuts, ends, joint if smooth else range(len(cuts)), z0, zt, shoe if storey == 0 else None, round_, s)
        self.joints = getattr(self, "joints", 0) + (len(joint) if smooth else 0)
        solid = []
        for i, (w, kind, *o) in enumerate(bays):
            o = dict(o[0]) if o else {}
            a, b = cuts[i] + (s / 2 if not smooth or i == 0 or i in joint else 0), cuts[i + 1] - (s / 2 if not smooth or i == len(bays) - 1 or i + 1 in joint else 0)
            o["smooth"], o["drip"] = smooth, drip
            if smooth and (skins[i] not in ("lime", "screen") or (out == "damp" and (storey == 0 and not (self.two and abs(zt - FLOOR) < .02)))):
                e0, e1 = cuts[i] - (.02 if i == 0 else 0), cuts[i + 1] + (.02 if i == len(bays) - 1 else 0)     # head beam where another skin starts above
                jn.beam(m, (*(p0 + d * e0), zt - beam_h / 2), (*(p0 + d * e1), zt - beam_h / 2), .24, beam_h)
                self.joints = max(1, getattr(self, "joints", 0))
            self._bay(p0, d, n, yaw, a, b, kind, o, z0, top, storey, o.get("out", out), o.get("inn", inn), dado, dry, sill, solid)
        self._wall_hulls(solid, p0, d, yaw)

    @staticmethod
    def _cuts(bays, L):
        """Bay ends along a wall of length L. Bays without a width share what the fixed ones leave."""
        fixed = sum(b[0] for b in bays if b[0])
        flex = sum(1 for b in bays if not b[0])
        k = (L - fixed) / flex if flex else 0
        widths = [b[0] or k for b in bays] if flex else [b[0] * L / fixed for b in bays]
        return np.concatenate([[0], np.cumsum(widths)])

    @staticmethod
    def _skins(bays, out):
        """What the weather sees of each bay: lime, a kind of boarding, or the open lattice of a screen. Also the seams where it changes."""
        skins = []
        for b in bays:
            skin = (dict(b[2]) if len(b) > 2 else {}).get("out", out)
            skins.append("screen" if b[1] == "screen" else "lime" if skin in ("plaster", "damp") else skin)
        return skins, {i for i in range(1, len(bays)) if skins[i] != skins[i - 1]}     # two infills never meet without a post over the seam

    def _wall_posts(self, p0, d, cuts, ends, shown, z0, zt, shoe, round_, s):
        """Posts at the two ends and at the inner cuts listed in `shown`."""
        last = len(cuts) - 1
        for i, c in enumerate(cuts):
            if (i == 0 and not ends[0]) or (i == last and not ends[1]) or (0 < i < last and i not in shown):
                continue
            q = p0 + d * c
            self.post(q[0], q[1], z0, zt - .01, shoe, round_, s)

    def _wall_hulls(self, solid, p0, d, yaw):
        """One hull to each stretch of wall that keeps its height."""
        merged = []
        for a, b, lo, hi in sorted(solid):
            if merged and abs(merged[-1][1] - a) < .3 and merged[-1][2:] == [lo, hi]:
                merged[-1][1] = b
            else:
                merged.append([a, b, lo, hi])
        for a, b, lo, hi in merged:
            c = p0 + d * (a + b) / 2
            self.m.hull_box((c[0], c[1], (lo + hi) / 2), (b - a + .1, .2, hi - lo), yaw)

    def bare(self, p, q, bays, z0, zt, storey):
        """Bring the posts of a long side wall without any opening out through the lime."""
        p, q = np.array(p, float), np.array(q, float)
        if self.smooth and np.linalg.norm(q - p) > 5 and all(b[1] == "solid" for b in bays):
            if self.craft and not storey and self.mside in ("plaster", "damp"):
                self.craft.header(p, q, len(bays), zt)
            for i in range(1, len(bays)):
                c = p + (q - p) * i / len(bays)
                self.post(c[0], c[1], z0, zt - .01, "square" if storey == 0 else None)

    def _infill(self, p, q, z0, z1, out, inn, dry=False, dado=0.0, drip=True):
        """Wall panel between two centre-line points with an optional masonry foot."""
        if z1 - z0 < .03 or np.linalg.norm(q - p) < .03:
            return
        sd = self.lot["id"]     # one noise field per building, so panels of a wall continue each other
        if dado and z0 < .05 and z1 > dado + .1 and not dry:
            jn.masonry(self.m, p, q, z0, dado, self.dadomat, .30 if self.dadomat == "Stone_Ashlar" else .20 if self.dadomat == "Stone_Rubble" else .085,
                       .6 if self.dadomat == "Stone_Ashlar" else .34 if self.dadomat == "Stone_Rubble" else .25, .10,
                       .008 if self.dadomat != "Stone_Rubble" else .022, .012 if self.dadomat != "Brick_Grey" else .005, .3 * self.damp + .1)
            e = (q - p) / np.linalg.norm(q - p)
            nn = np.array([e[1], -e[0]]) * .07
            self.m.beam((*(p + nn), dado + .02), (*(q + nn), dado + .02), .10, .055, "Stone_Ashlar" if self.dadomat != "Brick_Grey" else "Timber_Dark", .012, (.3, .25, .1, 0))
            jn.skin(self.m, p, q, dado + .02, z1, out, .085, sd + "o", thick=.08, drip=drip)
            jn.skin(self.m, q, p, z0, z1, inn, .085, sd + "i", dry=True, thick=.08)
            return
        jn.wall(self.m, p, q, z0, z1, out, inn, .17, sd, drip=drip) if not dry else (
            jn.skin(self.m, p, q, z0, z1, out, .085, sd + "o", dry=True, thick=.08), jn.skin(self.m, q, p, z0, z1, inn, .085, sd + "i", dry=True, thick=.08))

    def cover(self, p, q, z0, z1, out, edges, dry=False, **k):
        """Cover strips on a boarded panel, along the edges that have a post, beam or sill."""
        if out in ("planks", "worn", "lap", "pale") and not dry and z1 - z0 > .1:
            jn.cover(self.m, p, q, z0, z1, edges, **k)

    def _bay(self, p0, d, n, yaw, a, b, kind, o, z0, top, storey, out, inn, dado, dry, sill, solid):
        """One bay of a wall line from a to b along d. The builder of its kind gets the shared facts as `bay`."""
        m = self.m
        tone = jn.paper_tone(m)         # every light of one bay belongs to one room
        at = lambda t: p0 + d * t
        bar = lambda u, v, z, w=.13, h=.11: jn.beam(m, (*at(u), z), (*at(v), z), w, h)
        if kind != "open" and kind != "door" and sill:
            bar(a - .02, b + .02, z0 + .07, .22 if not dado else .15, .16)
        bay = SimpleNamespace(at=at, bar=bar, d=d, n=n, yaw=yaw, a=a, b=b, L=b - a, mid=(a + b) / 2, tone=tone, z0=z0, top=top, storey=storey, out=out, inn=inn, dado=dado,
                              dry=dry, sill=sill, solid=solid)
        build = {"solid": self._solid_bay, "door": self._door_bay, "open": self._open_bay, "counter": self._counter_bay, "shutters": self._shutter_bay, "screen": self._screen_bay}
        build.get(kind, self._window_bay)(bay, o)

    def _solid_bay(self, bay, o):
        """A stretch of wall, now and then with a stud, a rail or a repair."""
        m, rng = self.m, self.rng
        at, bar, yaw, a, b, L, mid, z0, top, out, inn, dado, dry, sill, solid = bay.at, bay.bar, bay.yaw, bay.a, bay.b, bay.L, bay.mid, bay.z0, bay.top, bay.out, bay.inn, bay.dado, bay.dry, bay.sill, bay.solid
        self._infill(at(a), at(b), z0, top, out, inn, dry, dado, o.get("drip", True))
        foot = max(z0 + (.15 if sill else 0), dado + .047 if dado and z0 < .05 else 0)
        self.cover(at(a), at(b), foot, top, out, "LRTB", dry)
        if L > 1.7 and not o.get("smooth") and rng.random() < (.18 if out in ("plaster", "damp") else .5):   # exposed intermediate stud or rail
            if rng.random() < .5 or out in ("plaster", "damp"):
                bar(a, b, z0 + rng.uniform(1.7, 2.3), .20, .12)
            elif not dry:
                q = at(mid)
                m.box((q[0], q[1], (max(z0, dado) + top) / 2 + .02), (.14, .20, top - max(z0, dado) - .04), "Timber_Dark", yaw, .01, (.2, .1, 0, 0))
        if not dry and L > 1.2 and out in ("planks", "worn", "lap") and rng.random() < .3 * self.age * 2:
            self._repair(bay)
        solid.append((a, b, z0, top))

    def _repair(self, bay):
        """New boards nailed over a failed patch."""
        m, rng = self.m, self.rng
        at, d, n, yaw, a, b, L, z0, dado = bay.at, bay.d, bay.n, bay.yaw, bay.a, bay.b, bay.L, bay.z0, bay.dado
        k, w = rng.randint(3, 6), rng.uniform(.8, min(1.9, L - .2))
        c, zz = at(rng.uniform(a + w / 2 + .05, b - w / 2 - .05)) + n * .108, max(z0, dado) + rng.uniform(.25, 1.3)
        face = (round(float(n[0])), round(float(n[1])))
        first = face not in self.repairs        # one repair to a frontage, or it reads as a pattern
        self.repairs.add(face)
        for i in range(k):
            size, mat = (w + rng.uniform(-.09, .06), .026, .172), "Timber_Pale" if rng.random() < .35 else "Timber_Worn"
            if first:
                m.box((c[0], c[1], zz + i * .185), size, mat, yaw, .005, (.25, .1, 0, 0))
        for e in (-.36, .36) if first else ():
            q = c + d * w * e + n * .02
            m.box((q[0], q[1], zz + (k - 1) * .0925), (.07, .02, k * .185 + .04), "Timber_Worn", yaw, .004, (.35, .1, 0, 0))

    def _door_bay(self, bay, o):
        """Door with jambs and sill, sidelights and a transom."""
        m = self.m
        at, bar, n, yaw, a, b, L, mid, tone, z0, top, storey, out, inn, dry, solid = bay.at, bay.bar, bay.n, bay.yaw, bay.a, bay.b, bay.L, bay.mid, bay.tone, bay.z0, bay.top, bay.storey, bay.out, bay.inn, bay.dry, bay.solid
        w, h = o.get("w", 1.7), 2.52
        c = o.get("at", mid)
        c = min(max(c, a + w / 2 + .10), b - w / 2 - .10)
        j0, j1 = c - w / 2, c + w / 2
        for e in (j0 - .055, j1 + .055):
            q = at(e)
            m.box((q[0], q[1], z0 + (h + .1) / 2), (.11, .19, h + .1), "Timber_Dark", yaw, .012, (.2, .4, 0, 0))
        bar(j0 - .11, j1 + .11, z0 + h + .075, .21, .15)
        if self.craft and not storey and n[1] < -.5:
            self.craft.jambs(at(c), w, h)
        q = at(c)
        m.box((q[0], q[1], z0 - .045), (w + .2, .30, .10), "Stone_Step" if storey == 0 else "Timber_Worn", yaw, .02, (.2, .8, 0, 0))
        self._sidelights(bay, o, j0, j1, h)
        zt = z0 + h + .15
        if top - zt > .42 and L < 3.4:
            k = max(1, round(L / 1.1))
            for i in range(k):
                jn.lattice(m, *at(a + L * (i + .5) / k), zt, L / k, top - zt, yaw, self.pattern2, o.get("paper", True), 0, sheet_tone=tone)
        else:
            self._infill(at(a), at(b), zt, top, out, inn, dry, 0, o.get("drip", True))
            self.cover(at(a), at(b), zt, top, out, "LRT", dry)
        solid.append((j0, j1, z0 + h + .05, top))
        self.note("door", at(c), w, n, 0, h, storey)
        if o.get("leaf"):
            self.doors.append(dict(c=at(c), w=w, n=n, z=z0, leaf=o["leaf"], id=o.get("id", "Door"), variant=o.get("variant")))

    def _sidelights(self, bay, o, j0, j1, h):
        """Lattice or wall between the jambs j0, j1 of a door and the ends of its bay."""
        m, rng = self.m, self.rng
        at, yaw, a, b, tone, z0, top, out, inn, dado, dry, solid = bay.at, bay.yaw, bay.a, bay.b, bay.tone, bay.z0, bay.top, bay.out, bay.inn, bay.dado, bay.dry, bay.solid
        for u, v in ((a, j0 - .11), (j1 + .11, b)):
            if v - u > .55 and o.get("lights", True) and v - u < 1.4:
                jn.lattice(m, *at((u + v) / 2), z0 + .02, v - u, h + .13, yaw, self.pattern, rng.random() < .6, .95, sheet_tone=tone)
                solid.append((u, v, z0, top))
            elif v - u > .02:
                self._infill(at(u), at(v), z0, z0 + h + .15, out, inn, dry, dado, False)
                self.cover(at(u), at(v), max(z0, dado + .047 if dado and z0 < .05 else 0), z0 + h + .15, out, "L" if u == a else "R", dry)
                solid.append((u, v, z0, top))

    def _open_bay(self, bay, o):
        """Open bay, with an optional head, braces and rail."""
        m = self.m
        at, bar, n, yaw, a, b, L, mid, tone, z0, top, storey, solid = bay.at, bay.bar, bay.n, bay.yaw, bay.a, bay.b, bay.L, bay.mid, bay.tone, bay.z0, bay.top, bay.storey, bay.solid
        h = o.get("head", 0)
        if h:
            bar(a, b, z0 + h + .1, .2, .2)
            if top - z0 - h > .45:
                k = max(1, round(L / 1.2))
                for i in range(k):
                    jn.lattice(m, *at(a + L * (i + .5) / k), z0 + h + .2, L / k, top - z0 - h - .2, yaw, self.pattern2, False, 0, sheet_tone=tone)
            solid.append((a, b, z0 + h, top))
        if o.get("brace"):
            for e, sg in ((a, 1), (b, -1)):
                q = at(e)
                jn.corbel(m, q[0], q[1], top, yaw + 90 * sg, min(.95, L * .3), .9, .11, style=self.brace)
        if o.get("rail"):
            jn.balustrade(m, (*at(a), z0), (*at(b), z0), .95, self.rail, ends=(False, False))
        self.note("open", at(mid), L, n, .95 if o.get("rail") else 0, h or top - z0, storey, False)

    def _counter_bay(self, bay, o):
        """Shop counter under a drop shutter or stacked boards."""
        m, rng = self.m, self.rng
        at, bar, n, yaw, a, b, L, mid, tone, z0, top, storey, solid = bay.at, bay.bar, bay.n, bay.yaw, bay.a, bay.b, bay.L, bay.mid, bay.tone, bay.z0, bay.top, bay.storey, bay.solid
        h = 2.55
        jn.counter(m, at(a) - n * .16, at(b) - n * .16, z0, .95, dressed=bool(self.craft))
        if self.craft and not storey and n[1] < -.5:
            self.craft.counter(at(mid), L)
        bar(a, b, z0 + h + .09, .2, .18)
        k = max(1, round(L / 1.05))
        for i in range(k):
            jn.lattice(m, *at(a + L * (i + .5) / k), z0 + h + .18, L / k, top - z0 - h - .18, yaw, self.pattern2, True, 0, sheet_tone=tone)
        style = rng.random()
        if style < .5:      # drop shutter raised on iron hooks
            q = at(mid) + n * .10
            jn.awning_sash(m, q[0], q[1], z0 + h - 1.0, L - .06, 1.0, yaw, rng.uniform(62, 80), "bars", False, sheet_tone=tone)
        elif style < .85:  # boards stacked at one end
            for i in range(rng.randint(3, 5)):
                q = at(a + .10 + i * .012) + n * (.06 + i * .036)
                m.box((q[0], q[1], z0 + .95 + .76), (.21, .028, 1.5), "Timber_Worn", rz(yaw + rng.uniform(-3, 3)), .005, (.3, .3, 0, 0))
        solid.append((a, b, z0 + h, top))
        self.note("counter", at(mid), L, n, .95, h, storey, False)
        self.counters.append((at(a) - n * .16, at(b) - n * .16, n))

    def _shutter_bay(self, bay, o):
        """Folding shutters from floor to head."""
        m, rng = self.m, self.rng
        at, bar, n, yaw, a, b, L, mid, tone, z0, top, storey, solid = bay.at, bay.bar, bay.n, bay.yaw, bay.a, bay.b, bay.L, bay.mid, bay.tone, bay.z0, bay.top, bay.storey, bay.solid
        h = 2.6
        k = max(2, round(L / .62))
        for i in range(k):
            c = at(a + L * (i + .5) / k) + n * .04
            sw = rng.uniform(55, 120) if rng.random() < o.get("ajar", .3) else 0
            jn.shutter(m, c[0], c[1], z0 + .16, L / k - .012, h - .16, yaw, sw, rng.choice("LR"), self.shut)
        bar(a, b, z0 + h + .06, .2, .14)
        k = max(1, round(L / 1.1))
        for i in range(k):
            jn.lattice(m, *at(a + L * (i + .5) / k), z0 + h + .13, L / k, top - z0 - h - .13, yaw, self.pattern2, False, 0, sheet_tone=tone)
        solid.append((a, b, z0, top))
        self.note("window", at(mid), L, n, 0, h, storey, False)

    def _screen_bay(self, bay, o):
        """Full-height lattice screens."""
        m, rng = self.m, self.rng
        at, bar, n, yaw, a, b, L, mid, tone, z0, top, storey, inn, dry, solid = bay.at, bay.bar, bay.n, bay.yaw, bay.a, bay.b, bay.L, bay.mid, bay.tone, bay.z0, bay.top, bay.storey, bay.inn, bay.dry, bay.solid
        h = 2.62
        k = max(2, round(L / .74))
        for i in range(k):
            c = at(a + L * (i + .5) / k)
            jn.lattice(m, c[0], c[1], z0 + .15, L / k - .006, h - .15, yaw, self.pattern, rng.random() > o.get("clear", .3), .9, sheet_tone=tone)
        bar(a, b, z0 + h + .06, .2, .13)
        self._infill(at(a), at(b), z0 + h + .12, top, "planks", inn, dry) if top - z0 - h < .55 else [
            jn.lattice(m, *at(a + L * (i + .5) / (k // 2 or 1)), z0 + h + .12, L / (k // 2 or 1), top - z0 - h - .12, yaw, self.pattern2, True, 0, sheet_tone=tone) for i in range(k // 2 or 1)]
        solid.append((a, b, z0, top))
        self.note("window", at(mid), L, n, .9, h, storey, False)

    def _window_bay(self, bay, o):
        """Window: sill panel, lights, head panel."""
        at, n, a, b, L, mid, z0, top, storey, dado, dry, solid = bay.at, bay.n, bay.a, bay.b, bay.L, bay.mid, bay.z0, bay.top, bay.storey, bay.dado, bay.dry, bay.solid
        zs, zh = z0 + o.get("sill", .95), z0 + o.get("head", 2.45)
        if dado and z0 < .05 and not dry:
            zs = max(zs, z0 + dado + .18)
        w = min(o.get("w", L), L)
        c = o.get("at", mid)
        u, v = max(a, c - w / 2), min(b, c + w / 2)
        if u - a < .25:
            u = a
        if b - v < .25:
            v = b
        self._window_panels(bay, o, zs, zh, u, v)
        if u > a:
            u += .045
        if v < b:
            v -= .045
        any_clear = self._window_lights(bay, o, zs, zh, u, v)
        if o.get("hood") and not dry:
            self._window_hood(bay, zs, zh, u, v)
        solid.append((a, b, z0, top))
        self.note("window", at((u + v) / 2), v - u, n, zs - z0, zh - z0, storey, not any_clear)

    def _window_panels(self, bay, o, zs, zh, u, v):
        """Wall, cover strips, rails and jambs round the lights u to v, sill zs to head zh."""
        m = self.m
        at, bar, yaw, a, b, z0, top, out, inn, dado, dry, sill = bay.at, bay.bar, bay.yaw, bay.a, bay.b, bay.z0, bay.top, bay.out, bay.inn, bay.dado, bay.dry, bay.sill
        self._infill(at(a), at(b), z0, zs - .06, out, inn, dry, dado if dado < zs - z0 - .1 else 0, (u - a, v - a))
        self._infill(at(a), at(b), zh + .06, top, out, inn, dry, 0, o.get("drip", True))
        for e, f in ((a, u), (v, b)):
            if f - e > .02:
                self._infill(at(e), at(f), zs - .06, zh + .06, out, inn, dry, 0, False)
        lo = u - (.12 if u > a else 0)
        hi = v + (.12 if v < b else 0)
        foot = max(z0 + (.15 if sill else 0), dado + .047 if dado and z0 < .05 else 0)
        self.cover(at(a), at(b), foot, zs - .06, out, "LRB" if u > a or v < b else "LRTB", dry)
        self.cover(at(a), at(b), zh + .06, top, out, "LRT" if u > a or v < b else "LRTB", dry)
        for e, f, post, jamb in ((a, u, "L", "R"), (v, b, "R", "L")):
            if f - e > .16:
                self.cover(at(e), at(f), zs - .06, zh + .06, out, post, dry)
                self.cover(at(e), at(f), zs - .06, zh + .06, out, jamb, dry, high=(.103,) * 3)
        if u > a or v < b:      # only below the sill and above the head, not across the whole panel
            self.cover(at(lo), at(hi), zs - .20, zs - .07, out, "T", dry)
            self.cover(at(lo), at(hi), zh + .085, zh + .22, out, "B", dry)
        bar(lo, hi, zs - .02, .25, .10)
        bar(lo, hi, zh + .03, .23, .11)
        for e, on in ((u, u > a), (v, v < b)):
            if on:
                q = at(e)
                m.box((q[0], q[1], (zs + zh) / 2), (.09, .21, zh - zs), "Timber_Dark", yaw, .01, (.2, .2, 0, 0))

    def _window_lights(self, bay, o, zs, zh, u, v):
        """Sashes and shutters. True when the room can be seen through one of them."""
        m, rng = self.m, self.rng
        at, n, yaw, a, b, tone, dry = bay.at, bay.n, bay.yaw, bay.a, bay.b, bay.tone, bay.dry
        pat, clear, hgt = o.get("pattern", self.pattern), o.get("clear", .5), zh - zs - .055
        k = max(1, round((v - u) / o.get("light", .78)))
        any_clear = False
        prop = o.get("prop") and not dry
        walk = o.get("walk")        # a gallery passes this window: no sash or shutter may stand out across it
        # Plan distance from a shut leaf to the surveyed eave limit. A wide leaf
        # without wall beside it to fold against stands out over the street.
        # Stop it inside the drip line and set the hinges in from the mullion,
        # clear of the next window's leaf.
        face = "S" if n[1] < -.5 else "N" if n[1] > .5 else "E" if n[0] > .5 else "W"
        stand = (self.D if face in "NS" else self.W) / 2 + self.eave[face] - float(at(u) @ n) - .17
        sash, held = None, False
        wide = o.get("shutters") and not dry and min(u - a, b - v) <= (v - u) * .4 and (v - u) / 2 > stand + ORNAMENT
        ip = rng.randrange(k)
        for i in range(k):
            c = at(u + (v - u) * (i + .5) / k)
            lw = (v - u) / k - .006
            if prop and i == ip:
                # Its foot stays inside the eave limit. The shutters decide below whether it can stand out at all.
                tilt = min(rng.uniform(24, 48), math.degrees(math.asin(max(0., min(1., (stand + .08) / hgt)))))
                foot = u + (v - u) * (i + .5) / k
                sash = (foot - lw / 2, foot + lw / 2, c, tilt)
                held = walk or tilt < 15
                any_clear = True
            else:
                cl = rng.random() < clear or (i == k - 1 and not any_clear and o.get("lit"))
                any_clear = any_clear or bool(cl)
                jn.lattice(m, c[0], c[1], zs + .03, lw, hgt, yaw, pat, not cl, 0, sheet_tone=tone)
        if o.get("shutters") and not dry:
            held = self._window_shutters(bay, zs, zh, u, v, stand, wide, walk, sash) or held
        if sash and held:       # sash lifted out for the day, an open lattice stays
            jn.lattice(m, *sash[2], zs + .03, lw, hgt, yaw, pat, False, 0, sheet_tone=tone)
        elif sash:
            q, slack = sash[2] + n * .03, .07 if o.get("shutters") else 0      # clear of the hinge edge of a folded leaf
            jn.awning_sash(m, q[0], q[1], zs + .03, lw - slack, hgt, yaw, sash[3], pat, True, sheet_tone=tone)
        return any_clear

    def _window_shutters(self, bay, zs, zh, u, v, stand, wide, walk, sash):
        """The pair of leaves. True when one of them stands across the propped sash."""
        m, rng = self.m, self.rng
        at, n, yaw, a, b = bay.at, bay.n, bay.yaw, bay.a, bay.b
        held = False
        room = min(u - a, b - v)
        sw = (v - u) / 2
        reveal = .035 if wide else 0.
        sw -= reveal
        for hinge, e in (("L", u + reveal), ("R", v - reveal)):
            ang = rng.uniform(150, 174) if room > sw * .8 else rng.uniform(88, 104)
            if rng.random() < .22:
                ang = rng.uniform(8, 40)
            if wide:
                ang = min(ang, math.degrees(math.asin(max(0., min(1., stand / sw)))))
            if walk:
                ang = 180 - math.degrees(math.asin(min(1., .02 / sw)))      # hooked back flat, the walk stays clear
            s = 1 if hinge == "L" else -1
            q = at(e + s * sw / 2) + n * .125
            jn.shutter(m, q[0], q[1], zs + .0, sw, zh - zs, yaw, ang, hinge, self.shut)
            tip = e + s * sw * math.cos(math.radians(ang))
            if sash and max(e, tip) + .06 > sash[0] and min(e, tip) - .06 < sash[1] and ang < 120:
                held = True         # a leaf stands across this light
        return held

    def _window_hood(self, bay, zs, zh, u, v):
        """Small tiled hood on two corbels."""
        m = self.m
        at, n, yaw, a, b, storey = bay.at, bay.n, bay.yaw, bay.a, bay.b, bay.storey
        q0, q1 = at(max(u - .2, a - .1)), at(min(v + .2, b + .1))       # never past the post into the next bay
        if self.craft and self.lot["id"] == "D5-33" and n[0] < -.5 and not storey:
            self.craft.orchard_hood(at(u - .05), at(v + .05), zs, zh)
        for q in (at(u - .05), at(v + .05)):
            jn.corbel(m, *(q + n * .08), zh + .22, yaw, .42, .34, .07, style=self.brace)
        lo_, hi_ = np.minimum(q0, q1), np.maximum(q0, q1)
        nx = "SENW"[[(-1 < 0 and n[1] < -.5), n[0] > .5, n[1] > .5, n[0] < -.5].index(True)]
        rect = (lo_[0], hi_[0], lo_[1] - .085, hi_[1] + .085) if nx in "NS" else (lo_[0] - .085, hi_[0] + .085, lo_[1], hi_[1])
        r0 = m.count
        Skirt(*rect, zh + .52, sides=nx, depth=.55, pitch=27, seed=f"{self.lot['id']}{u:.1f}", age=self.age, carry=False, ridge_h=.10, exposed=True).build(m, hulls=False)
        self.keep.append(range(r0, m.count))

    def close(self, p0, p1, zt, roof, out="planks", inn=None):
        """Fills the gap between a wall head and the rafters above it."""
        p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
        t = np.linspace(0, 1, max(2, int(np.linalg.norm(p1 - p0) / .6)))
        P = p0 + (p1 - p0) * t[:, None]
        hi = np.array([roof.top(x, y) for x, y in P]) - .025
        if (hi - zt).max() > .32:
            f = lambda x, y: max(zt + .005, roof.top(x, y) - .03)
            self._infill(p0, p1, zt - .01, f, out, inn or self.inn, False) if False else jn.wall(self.m, p0, p1, zt - .01, f, out, inn or self.inn, .17, self.lot["id"])
            return
        d = (p1 - p0) / np.linalg.norm(p1 - p0)
        n = np.array([d[1], -d[0]]) * .03
        for s, order in ((1, 1), (-1, -1)):
            Q = np.column_stack([P + n * s, np.zeros(len(P))])
            g = np.stack([Q + np.column_stack([np.zeros((len(P), 2)), np.full(len(P), zt - .02)]), Q + np.column_stack([np.zeros((len(P), 2)), np.maximum(hi, zt)])])
            sheet(self.m, g[:, ::order], "Timber_Dark", (.35, 0, 0, 1))

    def room(self, storey, x0, x1, y0, y1, purpose, floor=None, ceil=3.5):
        self.rooms.append(dict(storey=storey, rect=(x0, x1, y0, y1), purpose=purpose, floor=storey * FLOOR if floor is None else floor, ceiling=ceil))

    def has(self, *words):
        return any(w.lower() in self.use.lower() for w in words)

    # -- shell ------------------------------------------------------------------------------------------------
    def build(self):
        rng = self.rng
        two = self.lot["storeys"] > 1
        self.two = two
        fam = self.fam
        x0, x1, y0, y1 = self.x0, self.x1, self.y0, self.y1
        self.exposed = not two and (fam in ("shed", "gallery") or (fam in ("hillside", "watch") and rng.random() < .75) or rng.random() < .25)
        self.ax = ax = self._plan_annex(two)
        mx0, mx1, my0, my1 = x0, x1, y0, y1
        if ax:
            if ax[0] == "N":
                my1 = y1 - ax[1]
            elif ax[0] == "E":
                mx1 = x1 - ax[1]
            else:
                mx0 = x0 + ax[1]
            if self.form != "gable":
                self.axis = "x" if mx1 - mx0 > my1 - my0 else "y"
        self.M = (mx0, mx1, my0, my1)
        self.plate = {"shed": 5.25, "gallery": 4.35, "civic": 4.2}.get(fam, 3.8) + rng.uniform(0.05, .4) if not two else FLOOR + rng.uniform(3.58, 3.9) + (.15 if fam == "civic" else 0)
        # roof
        gable_ends = "EW" if self.axis == "x" else "NS"
        over = self._overhangs(gable_ends)
        self.over = over
        rect = (mx0 - HALF, mx1 + HALF, my0 - HALF, my1 + HALF)
        self._fit_roof(rect, over)
        r0 = self.m.count
        # Draw an upturned ridge end in along the ridge where its tip would pass the side allowance.
        limits = {s: self.eave[s] + INSET - HALF for s in gable_ends if s not in self.joined}
        limits = {s: v for s, v in limits.items() if self.roof.curl_tip(s) > v + ORNAMENT}
        self.roof.build(self.m, curl_limits=limits)
        self.keep.append(range(r0, self.m.count))
        el = np.vstack([self.roof.eave_line(s) for s in ("NS" if self.form == "gable" and self.axis == "x" else "EW" if self.form == "gable" else "NSEW")])
        self.covers.append((el[:, 0].min(), el[:, 0].max(), el[:, 1].min(), el[:, 1].max(), self.roof.eave_z))
        self.vols.append((mx0 + .09, mx1 - .09, my0 + .09, my1 - .09, 0 if not two else FLOOR, self.roof.ridge_z))
        {"shed": self.shed}.get(fam if not two else "", self.dwelling)()
        self.head()
        if ax:
            self.annex()
        self.base()
        self.flues()
        if self.craft:
            self.craft.finish(self.m)
        self.rooms_out = self.describe()
        grade = min(self.grade.values())
        finish(self.m, self.covers, self.vols, grade, self.damp, self.age, self.hearths, self.keep, self.lot["id"])
        out = Fast(self.m.name, 1)
        out.merge(self.m, rot=ROT[self.door_side])
        return out

    def _plan_annex(self, two):
        """Side and depth of a lower lean-to inside the envelope, or None."""
        rng = self.rng
        W, D, fam = self.W, self.D, self.fam
        ax = None
        if not self.joined:
            side_ok = W >= 12 and fam != "shed" and self.form == "gable" and self.axis == "x"
            if two and D >= 12 and rng.random() < .75:
                ax = ("N", rng.uniform(3.1, 3.4))
            elif side_ok or (two and W >= 12):
                if rng.random() < .8:
                    ax = (rng.choice("EW"), rng.uniform(3.0, 3.6))
        return ax

    def _overhangs(self, gable_ends):
        """How far the main roof passes the outside of the posts on each side."""
        rng = self.rng
        ax, two, (mx0, mx1, my0, my1) = self.ax, self.two, self.M
        over = {}
        plastered = self.front == "LimeStone" and rng.random() < .5
        for s in "NSEW":
            v = min(self.eave[s], rng.uniform(.86, 1.0))
            if self.form == "gable" and s in gable_ends:
                v = min(self.eave[s], .16 if plastered and s != "S" else rng.uniform(.5, .85))
            if ax and s == ax[0]:
                v = .75 if self.form != "gable" else .3 if not two else .6
            over[s] = v + (INSET - HALF)
        if self.form != "gable":
            v = min(over.values())
            over = {s: max(over[s], v) for s in over}
            self.axis = "x" if mx1 - mx0 + over["E"] + over["W"] >= my1 - my0 + over["N"] + over["S"] else "y"
        for s in self.joined:
            over[s] = -.004
        return over

    def _fit_roof(self, rect, over):
        """Lower the pitch and the plate until the ridge stays under its surveyed cap."""
        rng = self.rng
        fam = self.fam
        cap = self.lot["roof"].get("ridgeCap")
        self.roof = None
        pitch = self.pitch + rng.uniform(-1, 1)
        for _ in range(12):
            self.roof = Roof(*rect, self.plate, form=self.form, axis=self.axis, over=over, pitch=pitch, curve=rng.uniform(.28, .40),
                             lift={"gable": rng.uniform(.05, .14)}.get(self.form, rng.uniform(.20, .32)), sag=.02 + .07 * self.age * rng.random(), row=.325, course=.41,
                             age=self.age, moss=.25 + .55 * self.damp + .1 * rng.random(), exposed=self.exposed, tiers=2 if fam in ("civic", "gallery") else 1,
                             ridge_kind={"civic": rng.choice(["curl", "owl"]), "gallery": "curl"}.get(fam, rng.choice(["cap", "cap", "curl"])),
                             ridge_h=rng.uniform(.24, .32) + (.08 if fam == "civic" else 0), seed=self.lot["id"],
                             dressed_verges=self.lot["id"] in ("D5-33", "D6-30"))
            if not cap or self.lot["floor"] + self.roof.ridge_z + .3 <= cap:
                break
            pitch -= 1.5
            self.plate -= .05

    def head(self):
        """Wall heads, gables, ties and trusses under the main roof."""
        m, roof, (x0, x1, y0, y1) = self.m, self.roof, self.M
        edges = {"S": ((x0, y0), (x1, y0)), "E": ((x1, y0), (x1, y1)), "N": ((x1, y1), (x0, y1)), "W": ((x0, y1), (x0, y0))}
        ends = {g["side"] for g in roof.gables} if self.form == "gable" else set()
        for s, (p, q) in edges.items():
            if s not in ends:
                self.close(p, q, self.tops[s], roof)
        gm = self.mside if self.mside != "damp" else "plaster"
        self.gable_style = self.rng.choice(["vent", "vent", "vent", "vent", False, False, True])
        if self.fam == "shed":
            gm = "planks"
        elif gm in ("planks", "lap") and self.rng.random() < .3:
            gm = "plaster"
        for g in roof.gables:
            z0 = None
            if self.form == "gable":
                z0 = self.tops[g["side"]] - .01
                lo = HALF
                g = {**g, "a0": g["a0"] + .02, "a1": g["a1"] - .02, "at": g["at"] - (HALF - .085) * (1 if g["side"] in "EN" else -1)}
            if self.fam == "shed" and not self.two:
                self.open_gable(g, z0)
                continue
            frame = g["side"] not in self.joined and (True if gm != "plaster" else self.gable_style)
            jn.gable_infill(m, roof, g, z0, gm, self.inn if self.exposed else "planks", .17, frame, self.lot["id"])
        if self.form == "gable" and self.axis == "y" and not self.two and self.fam != "shed" and self.eave["S"] > .6:
            self._gable_hood()
        self._ties()

    def _gable_hood(self):
        """Rain hood across a street gable."""
        m = self.m
        x0, x1, y0, y1 = self.M
        r = (x0 - HALF, x1 + HALF, y0 - HALF, y1)
        P = min(self.eave["S"], self.rng.uniform(.88, 1.0))
        z = min(self.tops.values()) + P * .45 - .05
        ext = {q: min(self.eave[q], .12) for q in "EW"}
        sk = Skirt(*r, z, sides="S", depth=P, pitch=24, extend=ext, seed=self.lot["id"] + "h", age=self.age, moss=.3 + .4 * self.damp, row=.325, course=.40)
        r0 = m.count
        sk.build(m)
        self.keep.append(range(r0, m.count))
        self.covers.append((x0 - .2, x1 + .2, y0 - HALF - P, y0 + .3, sk.eave_z))
        zc = sk.under(0, y0 - HALF - P * .55) - .1
        for x in sorted({q[0] for q in self.posts if abs(q[1] - y0) < .02 and q[2] < 1}):
            jn.corbel(m, x, y0 - HALF + .01, zc, 0, P * .72, min(.7, P * .8), .10, style=self.brace)

    def _ties(self):
        """Tie beams and king posts, or the ceiling that hides them."""
        m, roof, (x0, x1, y0, y1) = self.m, self.roof, self.M
        along_x = self.axis == "x"
        a0, a1 = (x0, x1) if along_x else (y0, y1)
        b0, b1 = (y0, y1) if along_x else (x0, x1)
        n = max(1, round((a1 - a0) / 3.6))
        zt = min(self.tops.values())
        for i in range(1, n):
            a = a0 + (a1 - a0) * i / n
            pt = (lambda b, z: (a, b, z)) if along_x else (lambda b, z: (b, a, z))
            jn.beam(m, pt(b0, zt - .02), pt(b1, zt - .02), .19, .27)
            if self.exposed:
                c = (b0 + b1) / 2
                top = roof.under(*pt(c, 0)[:2])
                m.beam(pt(c, zt + .1), pt(c, top - .10), .17, .17, "Timber_Dark", .012, (.3, .05, 0, 1), up=(1, 0, 0) if along_x else (0, 1, 0))
                for t in (.25, .75):
                    b = b0 + (b1 - b0) * t
                    zz = roof.under(*pt(b, 0)[:2])
                    m.beam(pt(b, zt + .1), pt(b, zz - .08), .15, .15, "Timber_Dark", .012, (.3, .05, 0, 1), up=(1, 0, 0) if along_x else (0, 1, 0))
                q0, q1 = b0 + (b1 - b0) * .25, b0 + (b1 - b0) * .75
                zz = roof.under(*pt(q0, 0)[:2]) - .32
                if zz > zt + .5:
                    jn.beam(m, pt(q0 - .15, zz), pt(q1 + .15, zz), .14, .2)
        if not self.exposed:
            e = .10
            jn.ceiling(m, x0 + e, x1 - e, y0 + e, y1 - e, zt - .03, "y" if along_x else "x")

    def open_gable(self, g, z0):
        """Shed end: collar, struts and slatted peak, open to the air."""
        m, roof = self.m, self.roof
        c, a0, a1 = g["at"] - .08 * (1 if g["side"] in "EN" else -1), g["a0"], g["a1"]
        pt = (lambda a, z: (c, a, z)) if g["side"] in "EW" else (lambda a, z: (a, c, z))
        up = (1, 0, 0) if g["side"] in "EW" else (0, 1, 0)
        mid = (a0 + a1) / 2
        top = lambda a: roof.under(*pt(a, 0)[:2])
        m.beam(pt(mid, z0), pt(mid, top(mid) - .05), .22, .18, "Timber_Dark", .014, (.3, .1, 0, 0), up=up)
        for t in (.25, .75):
            a = a0 + (a1 - a0) * t
            m.beam(pt(a, z0), pt(a, top(a) - .05), .18, .16, "Timber_Dark", .012, (.3, .1, 0, 0), up=up)
        q0, q1 = a0 + (a1 - a0) * .22, a0 + (a1 - a0) * .78
        zc = top(q0) - .25
        jn.beam(m, pt(q0, zc), pt(q1, zc), .16, .22, .18)
        for a in np.linspace(q0 + .35, q1 - .35, int((q1 - q0) / .42)):
            if top(a) - zc > .4 and abs(a - mid) > .15:
                m.beam(pt(a, zc + .1), pt(a, top(a) - .02), .13, .028, "Timber_Worn", 0, (.4, .2, 0, 0), up=up)

    # -- plans ------------------------------------------------------------------------------------------------
    def shed(self):
        """Working shed: open bays under a high tie beam."""
        m, rng = self.m, self.rng
        x0, x1, y0, y1 = self.M
        t = self.roof.wall_top
        self.tops = tops = {s: t(s) for s in "NSEW"} if self.form != "gable" else {}
        lo = min(t(s) for s in ("NS" if self.axis == "x" else "EW"))
        for s in "NSEW":
            tops[s] = t(s) if (s in "NS") == (self.axis == "x") else lo
        nx, ny = max(2, round((x1 - x0) / 3.6)), max(2, round((y1 - y0) / 3.6))
        openb = lambda **k: (None, "open", dict(brace=True, **k))
        rear = [(None, rng.choice(["solid", "solid", "window"]), dict(sill=1.6, head=2.7, w=1.6, clear=1.0, pattern="bars")) for _ in range(nx)]
        if nx % 2 == 0 and nx > 2:
            front = [openb() for _ in range(nx)]
        else:
            front = [openb() for _ in range(nx | 1)]
        self.run((x0, y0), (x1, y0), front, 0, tops["S"], 0, "planks", s=.27, shoe="square", beam_h=.34)
        for s, p, q in (("E", (x1, y0), (x1, y1)), ("W", (x0, y1), (x0, y0))):
            full = self.lot["id"] in ("D1-02", "D1-03") or rng.random() < .5
            b = [openb() if full or (i == 0) == (s == "E") else (None, "solid", {}) for i in range(ny)]
            self.run(p, q, b, 0, tops[s], 0, "planks", "planks", s=.27, shoe="square", beam_h=.34, sill=False)
        self.run((x1, y1), (x0, y1), rear, 0, tops["N"], 0, "planks", "planks", s=.27, shoe="square", beam_h=.34, sill=False)
        zc = lo - .16
        if x1 - x0 > 6:   # interior posts down the long middle leave the ends clear
            pass
        self.room(0, x0 + .15, x1 - .15, y0 + .15, y1 - .15, "workshop", 0, zc - .2)
        self.bays.append((x0 + .5, x1 - .5, y0 + .3, y0 + min(4.0, (y1 - y0) * .5)))
        jn.floor_stone(m, x0 - .1, x1 + .1, y0 - .1, y1 + .1, 0, "Stone_Paver", (.8, .5), hull=False, dry=1.0)
        self.hooks.append(("lantern", (0, y0 - .05, lo - .45)))
        self.hooks.append(("sign", (-(x1 - x0) / nx * .5, y0 - .16, lo - .5)))

    def dwelling(self):
        """Everything with rooms: a recessed front, a stair strip when there is an upper floor, front and rear rooms.

        `g` carries the ground plan from step to step. All steps draw from one random stream, so their order is fixed."""
        two = self.two
        t = self.roof.wall_top
        lo = min(t(s) for s in ("NS" if self.axis == "x" else "EW"))
        self.tops = tops = {s: t(s) if self.form != "gable" or (s in "NS") == (self.axis == "x") else lo for s in "NSEW"}
        g = SimpleNamespace(lo=lo, walls={s: FLOOR for s in "NSEW"} if two else tops, free={s: s not in self.joined for s in "EW"},
                            strip=None, sx=None, split=None, bh=.30)
        if two:
            self._stair_strip(g)
        self._front_notch(g)
        self._street_door(g)
        self._front_wall(g)
        if g.deep:
            self._porch(g)
        self._ground_sides(g)
        self._ground_rear(g)
        self._ground_rooms(g)
        self._ground_floor(g)
        self._ground_fittings(g)
        if two:
            self.upper(g.strip, g.sx, g.split, g.yf, g.free)
            self.pent(g.free)

    def _stair_strip(self, g):
        """The side of the house that the stair runs along."""
        rng = self.rng
        x0, x1 = self.M[:2]
        side = rng.choice("EW")
        if self.ax and self.ax[0] in "EW":
            side = "W" if self.ax[0] == "E" else "E"
        elif self.joined:
            side = next(iter(self.joined)) if len(self.joined) == 1 else rng.choice("EW")
        strip = side
        sx = (x0 + HALF, x0 + HALF + 2.04) if side == "W" else (x1 - HALF - 2.04, x1 - HALF)
        split = sx[1] + .06 if side == "W" else sx[0] - .06
        g.strip, g.sx, g.split = strip, sx, split

    def _front_notch(self, g):
        """How far the front steps back, and between which ends."""
        rng, fam, two, strip, split = self.rng, self.fam, self.two, g.strip, g.split
        x0, x1, y0, y1 = self.M
        D = y1 - y0
        deep = {"merchant": rng.uniform(1.75, 2.05), "civic": rng.uniform(1.5, 1.9), "gallery": 2.15, "hillside": rng.choice([1.7, 2.0, 2.2]), "watch": rng.uniform(1.6, 2.0), "shed": 0.0}[fam]
        if D < 8.6 and two:
            deep = min(deep, 1.75)
        a, b = x0, x1
        if strip == "W":
            a = split
        elif strip == "E":
            b = split
        full = b - a
        flush = []        # extra flush bays
        if fam == "civic" and full > 7.5:
            e = (full - rng.uniform(4.6, 5.4)) / 2
            a, b = a + (e if a == x0 or full > 9 else 0), b - (e if b == x1 or full > 9 else 0)
        elif fam in ("hillside", "watch"):
            keep = max(4.2 if two else 4.6, full * rng.uniform(.5, .68))
            if full - keep > 2.0:
                if (rng.random() < .5 and strip != "W") or strip == "E":
                    b = a + keep if strip == "E" else b
                    a = a if strip == "E" else b - keep
                else:
                    b = a + keep
        elif fam == "merchant" and full > 8.2:
            if rng.random() < .5 and strip != "W":
                a += rng.uniform(2.4, 3.0)
            else:
                b -= rng.uniform(2.4, 3.0)
        self.notch = (a, b, y0 + deep)
        g.a, g.b, g.full, g.deep, g.yr = a, b, full, deep, y0 + deep

    def _street_door(self, g):
        """The street door, near the middle of the lot."""
        rng, fam, a, b = self.rng, self.fam, g.a, g.b
        x0, x1 = self.M[:2]
        bw = b - a
        dw = 1.8 if fam in ("civic", "gallery") else rng.choice([1.6, 1.6, 1.8, 1.8])
        door_leaf = rng.choice(["Plank", "Plank", "Lattice"]) if fam != "civic" else "Lattice"
        leaf = f"SM_Door_{door_leaf}_{int(round(dw * 50))}"
        dbw = dw + (.55 if bw < 5.6 else rng.choice([.55, 1.3]))
        off = rng.uniform(-.7, .7)
        pos = min(max(off - dbw / 2, a), b - dbw)
        if pos - a < 1.25:
            pos = a
        if b - pos - dbw < 1.25:
            pos = b - dbw
        self.door_x = pos + dbw / 2
        if dbw - dw < .60 and bw - dbw > 1.2 and (pos == a <= x0 + .05 or pos == b - dbw >= x1 - .05 - dbw):
            # Against a side wall an open leaf would strike it. Widen the bay
            # and hang the pair at its far end.
            dbw += .2
            if pos != a:
                pos = b - dbw
            self.door_x = a + dbw - .215 - dw / 2 if pos == a else pos + .215 + dw / 2
        left, right = pos - a, b - pos - dbw
        door = (dbw, "door", dict(w=dw, leaf=leaf, variant="DoubleHinged", at=self.door_x - a))
        g.door, g.pos, g.dbw, g.left, g.right = door, pos, dbw, left, right

    def _front_fill(self, w, near):
        """Bays for a stretch of the front beside the door."""
        rng, fam = self.rng, self.fam
        if w < .5:
            return []
        k = max(1, round(w / rng.uniform(2.1, 3.0)))
        out = []
        for i in range(k):
            if fam == "merchant":
                kind = "counter" if (i == 0) == near or self.front == "CanvasMarket" else rng.choice(["counter", "shutters", "window"])
            elif fam in ("civic", "gallery"):
                kind = "screen"
            elif fam == "shed":
                kind = "open"
            else:
                kind = rng.choice(["window", "window", "shutters", "window"])
            o = dict(prop=rng.random() < .4, lit=True, shutters=rng.random() < .35 and w / k > 2.0, sill=.85, head=2.5)
            if o["shutters"]:
                o.update(w=min(1.3, w / k * .5), prop=False)
            if kind == "open":
                o = dict(brace=True)
            out.append((w / k, kind, o))
        return out

    def _front_wall(self, g):
        """The wall with the street door."""
        rng, fam, two, a, b, bh = self.rng, self.fam, self.two, g.a, g.b, g.bh
        y0 = self.M[2]
        fr = self._front_fill(g.left, False) + [g.door] + self._front_fill(g.right, True)
        fr_mat = self.mfront if fam != "civic" else "planks"
        rnd = fam in ("civic", "gallery") or (fam == "merchant" and self.fine and rng.random() < .6)
        shoe = "drum" if rnd else "square"
        zS = g.walls["S"]
        if fam == "shed":    # loft over an open work floor
            nb = 3 if g.full > 5.9 else 2
            fr = [(None, "open", dict(brace=True)) for _ in range(nb)]
            g.yr = y0
        if g.deep:
            self.run((a, g.yr), (b, g.yr), fr, 0, zS if two else self.plate - .02, 0, fr_mat, dado=0, beam_h=bh, sill=True)
        else:
            self.run((a, y0), (b, y0), fr, 0, zS, 0, "planks", beam_h=bh, shoe="square", s=.26)
        g.rnd, g.shoe = rnd, shoe

    def _flush_wall(self, g, p, q):
        """A part of the front that stays in line with the eaves, beside the porch."""
        m, rng, fam, two, strip, bh = self.m, self.rng, self.fam, self.two, g.strip, g.bh
        x0, x1, y0 = self.M[:3]
        L = q - p
        isstrip = two and ((strip == "W" and p < x0 + .1) or (strip == "E" and q > x1 - .1))
        if isstrip:
            kind = (None, "window", dict(sill=1.75, head=2.35, w=min(1.1, L * .5), pattern="bars", paper=True, clear=0, light=1.2)) if rng.random() < .55 else (None, "solid", {})
        else:
            kind = (None, "screen" if fam == "civic" else "window", dict(w=min(L * .62, 1.9), prop=rng.random() < .3, lit=True, shutters=fam == "watch" or rng.random() < .3, hood=fam in ("hillside", "watch") and rng.random() < .5))
        nb = 2 if L > 4.4 else 1
        self.run((p, y0), (q, y0), [kind] * nb, 0, g.walls["S"], 0, self.mfront if fam != "watch" else self.mside, dado=self.dado, beam_h=bh, round_=False, shoe="square", smooth=self.smooth)
        if kind[1] == "solid":      # the stair behind has no window here: show the frame it is nailed to
            z, mid = 2.25, (p + q) / 2
            jn.beam(m, (p + .1, y0, z), (q - .1, y0, z), .22, .13)
            m.box((mid, y0, (max(self.dado, .16) + z - .06) / 2), (.15, .21, z - .06 - max(self.dado, .16)), "Timber_Dark", 0, .01, (.25, .15, .05, 0))

    def _porch(self, g):
        """The recess behind the front beam: its side walls, posts, ceiling and floor."""
        a, b = g.a, g.b
        x0, x1 = self.M[:2]
        if a > x0 + .3:
            self._flush_wall(g, x0, a)
        if b < x1 - .3:
            self._flush_wall(g, b, x1)
        self._porch_sides(g)
        xs = self._porch_posts(g)
        self._porch_fittings(g, xs)

    def _porch_sides(self, g):
        """The two ends of the recess: open, part of the outer wall, or a return."""
        m, fam, a, b, yr, bh, free, shoe, rnd = self.m, self.fam, g.a, g.b, g.yr, g.bh, g.free, g.shoe, g.rnd
        x0, x1, y0 = self.M[:3]
        ztr = g.walls["S"] if self.two else self.plate - .02
        for xa, p, q in ((a, (a, y0), (a, yr)), (b, (b, yr), (b, y0))):
            ext = abs(xa - x0) < .05 or abs(xa - x1) < .05
            side = "W" if abs(xa - x0) < .05 else "E"
            if ext and free[side] and fam in ("hillside", "watch", "gallery"):   # open porch side
                # an outer edge of the porch: rail only, drawn with the porch
                jn.balustrade(m, (xa, y0 + .15, 0), (xa, yr - .12, 0), .95, self.rail, ends=(False, False))
                jn.beam(m, (xa, y0, ztr - bh / 2), (xa, yr, ztr - bh / 2), .22, bh)
                self.post(xa, y0, 0, ztr - .01, shoe, rnd, .25)
                continue
            if ext:
                # the outer wall itself closes this side: built inside out as a return with a porch face
                e = ((xa, yr), (xa, y0)) if side == "W" else ((xa, y0), (xa, yr))
                self.run(*e, [(None, "solid", {})], 0, ztr, 0, self.mside, self.mfront, self.dado, bh, ends=(0, 0), shoe="square")
                self.post(xa, y0, 0, ztr - .01, shoe, rnd, .25)
                continue
            self.run(p, q, [(None, "solid", {})], 0, ztr, 0, self.mfront, beam_h=bh, ends=(1, 1), shoe="square")

    def _porch_posts(self, g):
        """Posts, brackets and beam along the street. Returns where the posts stand."""
        m, rng, fam, a, b, yr, shoe, rnd = self.m, self.rng, self.fam, g.a, g.b, g.yr, g.shoe, g.rnd
        y0, bw = self.M[2], b - a
        nb = max(1, round(bw / (4.0 if fam == "civic" else 2.7)))
        if fam in ("hillside", "watch"):
            nb = max(2, round(bw / 2.4))
        xs = [a + bw * i / nb for i in range(nb + 1)]
        if nb > 1 or bw > 4.6:
            dxs = self.door_x
            xs = [x if i in (0, nb) or abs(x - dxs) > 1.1 else x + (1.15 if x > dxs else -1.15) - (x - dxs) for i, x in enumerate(xs)]
        zb = g.walls["S"]
        jn.beam(m, (a - .1, y0, zb - .17), (b + .1, y0, zb - .17), .22, .34)
        for i, x in enumerate(xs):
            self.post(x, y0, 0, zb - .33, shoe, rnd, .25)
            if rng.random() < .9 or fam == "civic":
                for sg in (-1, 1):
                    if (i == 0 and sg < 0) or (i == nb and sg > 0):
                        continue
                    jn.corbel(m, x + sg * .08, y0, zb - .335, 90 * sg, .55, .42, .09, style=self.brace)
        jn.ceiling(m, a - .05, b + .05, y0, yr, zb - (.10 if self.two else .31), "x", soot=.2)
        if self.two:
            self.joists(a, b, y0, yr)
        return xs

    def _porch_fittings(self, g, xs):
        """Rails, a bench, the floor and what the porch offers to stand in."""
        m, fam, a, b, yr, zb = self.m, self.fam, g.a, g.b, g.yr, g.walls["S"]
        y0, nb = self.M[2], len(xs) - 1
        if fam in ("hillside", "watch"):
            for i in range(nb):
                if not xs[i] - .1 < self.door_x < xs[i + 1] + .1:
                    jn.balustrade(m, (xs[i] + .12, y0, 0), (xs[i + 1] - .12, y0, 0), .8 if fam == "watch" else .95, self.rail, ends=(False, False))
        if fam == "watch":   # stone bench and dry recess
            bx = a + .5 if self.door_x > (a + b) / 2 else b - 2.1
            bx = min(max(bx, a + .2), b - 1.8)
            m.box((bx + .8, yr - .36, .42), (1.6, .42, .11), "Stone_Ashlar", 0, .022, (.2, .6, .05, 1))
            for q in (bx + .2, bx + 1.4):
                m.box((q, yr - .34, .18), (.24, .34, .38), "Stone_Ashlar", 0, .022, (.3, .1, .1, 1))
            m.hull_box((bx + .8, yr - .36, .24), (1.6, .42, .48))
        self.room(0, a + .14, b - .14, y0 + .13, yr - .13, "porch", 0, zb - .36)
        self.vols.append((a + .1, b - .1, y0 + g.deep * .45, yr, 0, zb))
        jn.floor_stone(m, a - .1, b + .1, y0 - .1, yr + .02, 0, "Stone_Paver", (.7, .45), hull=False, dry=.8)
        if fam == "merchant":
            w0, w1 = (g.pos + g.dbw, b) if g.right > g.left else (a, g.pos)
            self.bays.append((w0 + .2, w1 - .2, y0 + .3, yr - .5))

    def _side_bays(self, L, open_side):
        """Ground-floor bays of an outer side wall. A blank side has no windows."""
        rng = self.rng
        k = max(2, round(L / 3.0))
        pick = [(None, "solid", {}) for _ in range(k)]
        if not open_side:
            return pick
        for i in range(k):
            if rng.random() < .42:
                pick[i] = (None, "window", dict(sill=1.55, head=2.35, w=rng.uniform(.8, 1.2), pattern="bars", light=1.2, clear=.6, hood=rng.random() < .3))
        return pick

    def _ground_sides(self, g):
        """The two outer side walls, one of them perhaps with the way into an annex."""
        a, b, yr = g.a, g.b, g.yr
        x0, x1, y0, y1 = self.M
        ys = {"E": yr if g.deep and abs(b - x1) < .05 else y0, "W": yr if g.deep and abs(a - x0) < .05 else y0}
        axs = self.ax[0] if self.ax else None
        for s in "EW":
            p, q = ((x1, ys["E"]), (x1, y1)) if s == "E" else ((x0, y1), (x0, ys["W"]))
            L = abs(q[1] - p[1])
            if axs == s:
                self._annex_side(g, s, p, q, L)
            else:
                self._plain_side(g, s, p, q, L, ys[s])

    def _annex_side(self, g, s, p, q, L):
        """A side wall with the opening into the annex."""
        rng, bh = self.rng, g.bh
        w = rng.choice([1.7, 2.2])
        bb = [(None, "solid", {}), (w + .25, "open", dict(head=2.6)), (None, "solid", {})]
        if L > 6.5:
            bb = bb[:2] + [(None, "solid", {}), (None, "solid", {})]
        if s == "W":
            bb = bb[::-1]
        self.run(p, q, bb, 0, g.walls[s], 0, self.inn, beam_h=bh, dry=False)

    def _plain_side(self, g, s, p, q, L, y):
        """A side wall of the ground floor. `y` is its street end."""
        fam, free, bh = self.fam, g.free, g.bh
        sb = self._side_bays(L, free[s] and g.strip != s)
        over = not self.two and self.form == "gable" and s in ("EW" if self.axis == "x" else "NS")
        if fam == "shed":
            # The bay nearest the street stays open. Rail it where the ground outside is a drop and no step serves it.
            out = p[0] + (.75 if s == "E" else -.75)
            drop = max(-self.ground(out, y + L / len(sb) * t) for t in (.15, .5, .85))
            sb = [(None, "solid", {}) if i else (None, "open", dict(brace=True, rail=drop > .40)) for i in range(len(sb))]
            sb = sb if s == "E" else sb[::-1]
        self.run(p, q, sb, 0, g.walls[s], 0, self.mside if fam != "shed" else "planks", dado=self.dado if free[s] else 0, beam_h=bh, shoe="square", smooth=self.smooth, drip=not over)
        if free[s]:
            self.bare(p, q, sb, 0, g.walls[s], 0)

    def _ground_rear(self, g):
        """The rear wall, perhaps with a back door or the way into an annex."""
        rng, fam, two, strip, split, bh = self.rng, self.fam, self.two, g.strip, g.split, g.bh
        x0, x1, y0, y1 = self.M
        W, axs = x1 - x0, self.ax[0] if self.ax else None
        k = max(2, round(W / 3.2))
        rear = []
        for i in range(k):
            q = rng.random()
            rear.append((None, "window", dict(sill=1.0, head=2.35, w=rng.uniform(1.1, 1.8), prop=rng.random() < .35, shutters=rng.random() < .4, lit=True, hood=rng.random() < .3))
                        if q < .6 or i == k // 2 else (None, "solid", dict(out=rng.choice([self.mside, self.mside, "worn"])) if self.mside != "worn" else {}))
        gapN = -self.grade["N"]
        self.back = None
        if not axs == "N" and gapN < .62 and rng.random() < .35 and fam != "shed":
            i = next((j for j in range(k) if not (two and ((strip == "E" and j == 0) or (strip == "W" and j == k - 1)))), 0)
            rear[i] = (None, "door", dict(w=1.6, leaf="SM_Door_Plank_80", id="BackDoor", variant="DoubleHinged", lights=False))
            self.back = i
        if axs == "N":
            w = rng.choice([1.8, 2.4])
            bb = [(2.17, "solid", {}), (None, "solid", {}), (w + .25, "open", dict(head=2.6)), (None, "solid", {})]
            if strip == "W":
                bb = bb[::-1]
            self.run((x1, y1), (x0, y1), bb, 0, g.walls["N"], 0, self.inn, beam_h=bh)
        else:
            self.run((x1, y1), (x0, y1), rear, 0, g.walls["N"], 0, self.mside if fam != "shed" else "planks", dado=self.dado, beam_h=bh, shoe="square", smooth=self.smooth, drip=two or self.form != "gable" or self.axis == "x")
        if self.back is not None:
            c = next(o for o in self.openings if o["kind"] == "door" and o["side"] == "N")["c"]
            self.back_x = c[0]

    def _ground_rooms(self, g):
        """Uses of the ground floor, with a partition where it is deep enough for two rooms."""
        rng, fam, two, strip, split, yr, lo = self.rng, self.fam, self.two, g.strip, g.split, g.yr, g.lo
        x0, x1, y0, y1 = self.M
        X0, X1, Y1 = x0 + HALF, x1 - HALF, y1 - HALF
        cx0, cx1 = X0, X1
        yf = yr + HALF
        depth = Y1 - yf
        ceil0 = 3.5 if two else (lo - .3 if not self.exposed else lo - .17)
        kitchen = self.has(*KITCHENS)
        front_use, rear_use = {"merchant": ("shop", "kitchen" if kitchen else rng.choice(["workshop", "store"])), "civic": ("office", rng.choice(["store", "office"])),
                               "gallery": ("hall", "store"), "hillside": ("living", "kitchen"), "watch": ("watch", "store"), "shed": ("workshop", "store")}[fam]
        if self.has("Guest", "lodg", "hostel"):
            front_use = "hall"
        split_y = None
        need = 6.6 if fam != "watch" else 8.2
        if depth > need and not (fam == "shed") and not (self.ax and self.ax[0] == "N"):
            split_y = yf + depth * rng.uniform(.52, .60) if fam != "gallery" else Y1 - 2.7
            if depth - (split_y - yf) < 2.6:
                split_y = Y1 - 2.6
        px0, px1 = (split, x1) if strip == "W" else (x0, split) if strip == "E" else (x0, x1)
        if split_y:
            self.partition(px0, px1, split_y, 0, FLOOR - .30 if two else (min(3.35, ceil0) if self.exposed else lo - .25), ceil0, attach=(strip != "W", strip != "E"))
            self.room(0, cx0, cx1, yf, split_y - .08, front_use, 0, ceil0)
            self.room(0, cx0, cx1, split_y + .08, Y1, rear_use, 0, ceil0)
        else:
            self.room(0, cx0, cx1, yf, Y1, front_use, 0, ceil0)
        g.yf, g.ceil, g.front_use, g.rear_use = yf, ceil0, front_use, rear_use

    def _ground_floor(self, g):
        """Boards or paving, and the alcoves behind the flush parts of the front."""
        m, rng, fam, two, strip = self.m, self.rng, self.fam, self.two, g.strip
        a, b, yr, deep, ceil0 = g.a, g.b, g.yr, g.deep, g.ceil
        x0, x1, y0, y1 = self.M
        if fam in ("merchant", "civic", "watch") or two:
            stone = rng.random() < (.75 if fam in ("merchant", "shed") else .35)
        else:
            stone = fam == "shed"
        fy0 = yr - .02 if deep else y0 - .1
        if stone or fam == "shed":
            mat, size = rng.choice([("Stone_Paver", (.62, .42)), ("Stone_Paver", (.52, .52)), ("Stone_Paver", (.8, .55))])
            jn.floor_stone(m, x0 - .02, x1 + .02, fy0, y1 + .02, 0, mat, size, hull=False)
        else:
            jn.floor_boards(m, x0 - .02, x1 + .02, fy0, y1 + .02, 0, rng.choice("xy"), hull=False)
        for p, q in ((x0, a), (b, x1)):     # floor behind flush parts
            if q - p > .3 and deep:
                jn.floor_stone(m, p, q, y0, yr, 0, "Stone_Paver", (.6, .4), hull=False)
                if not (two and ((strip == "W" and p == x0) or (strip == "E" and q == x1))) and fam != "shed":
                    self.room(0, p + HALF, q - HALF, y0 + HALF, yr + HALF, "alcove", 0, ceil0)
                    self.openings.append(dict(kind="open", c=((p + q) / 2, yr + HALF), width=q - p - 2 * HALF, side="N", sill=0.0, head=3.4, storey=0, paper=False))

    def _ground_fittings(self, g):
        """Clear volumes, hearths and hooks of the ground floor."""
        two, strip, a, b, yr, deep = self.two, g.strip, g.a, g.b, g.yr, g.deep
        pos, dbw, left, right = g.pos, g.dbw, g.left, g.right
        x0, x1, y0, y1 = self.M
        self.vols.append((x0 + .09, x1 - .09, yr + .09, y1 - .09, 0, FLOOR if two else 9))
        for p, q in ((x0, a), (b, x1)):
            if q - p > .3:
                self.vols.append((p + .09, q - .09, y0 + .09, yr + .1, 0, FLOOR if two else 9))
        if g.rear_use == "kitchen" or g.front_use in ("hall", "living", "watch"):
            hx = x1 - HALF - .7 if strip != "E" else x0 + HALF + .7
            if not (self.ax and self.ax[0] == "N"):
                self.hearths.append((hx, y1 - HALF - .4, 0))
        self.hooks.append(("lantern", (self.door_x + (1.15 if right > left else -1.15), y0 + .28, g.walls["S"] - .62)))
        self.hooks.append(("lantern", (self.door_x, yr - .3 if deep else y0 - .2, 2.95)))
        self.hooks.append(("sign", ((pos + dbw + b) / 2 if right > left else (a + pos) / 2, y0 - .16, g.walls["S"] - .55)))

    def partition(self, x0, x1, y, storey, zt, ceil, attach=(True, True)):
        """Light inner wall across the building with one wide opening."""
        rng, z0 = self.rng, storey * FLOOR
        L = x1 - x0
        w = 1.7 + rng.choice([0, 0, .5])
        rest = L - w - .3
        k = rng.uniform(.25, .75) if rest > 2.4 else rng.choice([.0, 1.0])
        l, r = rest * k, rest * (1 - k)
        if l < .6:
            l, r = 0, rest
        elif r < .6:
            l, r = rest, 0
        kind = lambda q: (q, rng.choice(["solid", "solid", "window"]), dict(sill=1.0, head=2.35, clear=.7)) if q < 3.6 else (q, "solid", {})
        bays = ([kind(l)] if l else []) + [(w + .3, "open", dict(head=2.55))] + ([kind(r)] if r else [])
        self.run((x0, y), (x1, y), bays, z0, zt, storey, self.inn, rng.choice([self.inn, "planks"]), beam_h=.2, dry=True, s=.16, ends=(attach[0] is False, attach[1] is False))

    def joists(self, x0, x1, y0, y1):
        n = max(1, round((x1 - x0) / .62))
        for i in range(n + 1):
            x = x0 + .05 + (x1 - x0 - .1) * i / n
            self.m.beam((x, y0, 3.83), (x, y1, 3.83), .10, .15, "Timber_Dark", 0, (.3, .05, 0, 1))

    def upper(self, strip, sx, split, yf, free):
        """The stair, the upper floor and the rooms on it. `u` carries its plan from step to step, in a fixed random order."""
        y0, y1 = self.M[2:]
        u = SimpleNamespace(strip=strip, sx=sx, split=split, yf=yf, free=free, gdeep=0.0, yfr=y0 + HALF, Ys={"W": y0, "E": y0})
        self._climb(u)
        self._well(u)
        self._upper_walls(u)
        if u.gdeep:
            self._gallery(u)
        else:
            self._upper_front(u)
        self._upper_sides(u)
        self._upper_rooms(u)

    def _gallery_plan(self, u):
        """An optional gallery over the street: its depth and its two ends."""
        rng, fam, strip, split = self.rng, self.fam, u.strip, u.split
        x0, x1 = self.M[:2]
        ga, gb, _ = self.notch
        gdeep = 0.0
        if rng.random() < {"merchant": .5, "civic": .35, "gallery": 1, "hillside": .6, "watch": .6, "shed": 0}[fam]:
            gdeep = max(GALLERY, rng.uniform(1.25, 1.5))
            if strip == "W":
                ga, gb = split, x1 if rng.random() < .7 or gb > x1 - .5 else gb
            else:
                ga, gb = x0 if rng.random() < .7 or ga < x0 + .5 else ga, split
        u.ga, u.gb, u.gdeep = ga, gb, gdeep

    def _climb(self, u):
        """The stair: foot at the rear, arriving at the front, unless the plan is deep enough to rise from the shop."""
        m, rng, strip, split, yf = self.m, self.rng, u.strip, u.split, u.yf
        Y0, Y1 = self.M[2] + HALF, self.M[3] - HALF
        rise_n = max(1, round(FLOOR / .175))
        run = .26 * (rise_n - 1)
        rear_foot = Y1 - Y0 < 5.72 + 1.7 + (yf - Y0) + 1.2 or rng.random() < .5
        cx = (u.sx[0] + u.sx[1]) / 2
        u.along = ["x" if rng.random() < .5 else "y" for _ in range(3)]       # floor boards of the three plates
        self._gallery_plan(u)
        gdeep = u.gdeep
        through = False         # the landing opens onto the gallery and reaches the rooms by its door
        if rear_foot:
            foot, yaw = min(Y1 - 1.35, Y0 + 1.45 + run), 180.0
            foot = max(foot, Y0 + 1.15 + run)
            if gdeep:
                # The return wall of the gallery stands beside the landing.
                # Arrive behind it, or open it where the plan is too shallow.
                back = min(Y1 - 1.35, Y0 + gdeep + 1.3 + run)
                if back - run - Y0 - gdeep >= LANDING + .05:
                    foot = max(foot, back)
                else:
                    through = True
            top = foot - run
            hole = (top - .02, foot - 1.3)
        else:
            foot, yaw = yf + 1.6, 0.0
            if self.doors and abs(split - self.door_x) - self.doors[0]["w"] / 2 < .9:       # leave a way past the open street door
                foot = max(foot, min(yf + 1.9, Y1 - 1.0 - run))
            top = foot + run
            hole = (foot + 1.3, top + .02)
        inner = "L" if (strip == "W") == (yaw == 180.0) else "R"
        jn.stair(m, cx, foot, 0, FLOOR, yaw, 2.0, rail=inner)
        self.stair = dict(x=(u.sx[0], u.sx[1]), foot=foot, top=top, dir=-1 if rear_foot else 1)
        u.through, u.rear_foot, u.hole = through, rear_foot, hole

    def _well(self, u):
        """Floor plates, ceilings, beams and rails around the stair well."""
        m, strip, split, sx, yf, hole, rear_foot = self.m, u.strip, u.split, u.sx, u.yf, u.hole, u.rear_foot
        x0, x1, y0, y1 = self.M
        plates = [(split if strip == "W" else x0 - .02, x1 + .02 if strip == "W" else split, y0 - .02, y1 + .02)]
        a, b = (x0 - .02, split) if strip == "W" else (split, x1 + .02)
        plates += [(a, b, y0 - .02, hole[0]), (a, b, hole[1], y1 + .02)]
        for p, lay in zip(plates, u.along):
            jn.floor_boards(m, *p, FLOOR, lay)
        jn.ceiling(m, *(plates[0][0], plates[0][1], self.notch[2] if self.notch[2] > y0 + .3 else y0, y1), 3.955, "x")
        for p in plates[1:]:
            jn.ceiling(m, *p, 3.955, "x")
        na, nb, ny = self.notch
        if ny > y0 + .3:        # flush bays beside the porch
            for p, q in ((plates[0][0], na), (nb, plates[0][1])):
                if q - p > .1:
                    jn.ceiling(m, p, q, y0, ny, 3.955, "x")
                    self.joists(p + .1, q - .1, y0, ny)
        self.joists(plates[0][0] + .1, plates[0][1] - .1, self.notch[2] if self.notch[2] > y0 + .3 else y0, y1)
        n = max(2, round((y1 - y0) / 3.0))
        for i in range(1, n):
            y = y0 + (y1 - y0) * i / n
            jn.beam(m, (plates[0][0], y, 3.64), (plates[0][1], y, 3.64), .20, .24)
        for y in hole:
            jn.beam(m, (a + .1, y, 3.86), (b, y, 3.86), .12, .26)
        jn.beam(m, (split, y0, 3.82), (split, y1, 3.82), .13, .34)
        at = hole[0] if rear_foot else hole[1]
        if self.doors and abs(abs(split - self.door_x) - self.doors[0]["w"] / 2) < .40:
            at = max(at, yf - HALF + ARC)       # behind the arc of the street door, still under the trimmer
        self.post(split, at, 0, 3.66, "square", s=.16)
        off = -.02 if strip == "W" else .02
        lo, hi = hole
        jn.balustrade(m, (split + off, lo + (.05 if not rear_foot else .04), FLOOR), (split + off, hi, FLOOR), .95, self.rail)
        ye = hi if rear_foot else lo
        jn.balustrade(m, (sx[0] + .03, ye, FLOOR), (sx[1], ye, FLOOR), .95, self.rail)

    def _lights(self, L):
        """Bays of the upper front, in the style of the house."""
        rng = self.rng
        k = max(1, round(L / rng.uniform(2.2, 3.1)))
        style = self.up_style
        out = []
        for _ in range(k):
            if style == "band":
                out.append((None, "window", dict(sill=.95, head=2.55, prop=rng.random() < .35, clear=.25, lit=True)))
            elif style == "screen":
                out.append((None, "screen", dict(clear=.35)))
            elif style == "punched":
                out.append((None, "window", dict(sill=.95, head=2.35, w=min(1.5, L / k * .5), shutters=True, lit=True)))
            else:
                out.append((None, rng.choice(["window", "window", "solid"]), dict(sill=.95, head=2.5, prop=rng.random() < .5, lit=True, clear=.3)))
        return out

    def _upper_walls(self, u):
        """What the upper walls are made of."""
        rng, fam = self.rng, self.fam
        self.up_style = rng.choice({"merchant": ["band", "band", "mixed", "punched"], "civic": ["screen", "band", "band"], "gallery": ["screen"],
                                    "hillside": ["punched", "mixed", "band"], "watch": ["punched"], "shed": ["punched"]}[fam])
        fmat = self.mfront if fam != "watch" else self.mside
        up = self.rng.choice([fmat, "planks", self.mside]) if self.mside != "damp" else fmat
        sm = self.mside if self.mside != "damp" else "plaster"
        u.up, u.sm = up, sm

    def _gallery(self, u):
        """An open gallery along the street in front of the upper rooms."""
        m, x0, x1, y0, y1 = self.m, *self.M
        u.yg, u.ztg, z0 = y0 + u.gdeep, self.tops["S"], FLOOR
        ga, gb, yg, ztg = u.ga, u.gb, u.yg, u.ztg
        self._gallery_wall(u)
        self._gallery_ends(u)
        self._gallery_posts(u)
        jn.beam(m, (ga, y0, z0 + .03), (gb, y0, z0 + .03), .24, .14)
        self.room(1, ga + .12, gb - .12, y0 + .12, yg - .12, "gallery", FLOOR, ztg - z0 - .3)
        self.hooks.append(("rail", (ga + (gb - ga) * .5, y0 + .15, z0 + 2.35)))
        jn.ceiling(m, ga, gb, y0, yg, ztg - .30, "x", soot=.15)
        u.Ys = {"W": yg if ga < x0 + .1 else y0, "E": yg if gb > x1 - .1 else y0}
        self.vols[:] = [v for v in self.vols if not (v[4] == FLOOR)]
        self.vols.append((x0 + .09, x1 - .09, yg + .09, y1 - .09, FLOOR, 30))
        u.yfr = yg + HALF

    def _gallery_wall(self, u):
        """The wall behind the gallery, with one door."""
        rng, ga, gb, yg, up = self.rng, u.ga, u.gb, u.yg, u.up
        z0, tops = FLOOR, self.tops
        bays = [(w, k, {**o, "walk": True}) for w, k, o in self._lights(gb - ga)]
        i = rng.randrange(len(bays)) if len(bays) > 1 else 0
        w = (gb - ga) / len(bays)
        bays[i] = (None, "door", dict(w=1.6, paper=True)) if w < 3.2 else (None, "door", dict(w=1.6, lights=True))
        self.run((ga, yg), (gb, yg), bays, z0, self.plate - .02 if self.form != "gable" or self.axis == "y" else tops["S"], 1, up, beam_h=.24)

    def _gallery_ends(self, u):
        """Where the gallery stops: a flush room beside it, a rail or a neighbour's wall."""
        m, rng, strip, free, up, through = self.m, self.rng, u.strip, u.free, u.up, u.through
        ga, gb, yg, ztg = u.ga, u.gb, u.yg, u.ztg
        x0, x1, y0, z0 = *self.M[:3], FLOOR
        side = [(None, "open", {})] if through else [(None, "solid", {})]
        if ga > x0 + .3:
            self.run((x0, y0), (ga, y0), [(None, "window", dict(sill=.95, head=2.4, w=1.2, lit=True, shutters=rng.random() < .5))], z0, ztg, 1, up)
            self.run((ga, y0), (ga, yg), side if strip == "W" else [(None, "solid", {})], z0, ztg, 1, up)
        if gb < x1 - .3:
            self.run((gb, y0), (x1, y0), [(None, "window", dict(sill=.95, head=2.4, w=1.2, lit=True, shutters=rng.random() < .5))], z0, ztg, 1, up)
            self.run((gb, yg), (gb, y0), side if strip == "E" else [(None, "solid", {})], z0, ztg, 1, up)
        for xa, s in ((ga, "W"), (gb, "E")):
            if (abs(xa - x0) < .05 or abs(xa - x1) < .05):
                if free[s]:
                    jn.balustrade(m, (xa, y0 + .1, z0), (xa, yg - .1, z0), 1.0, self.rail, ends=(False, False))
                    jn.beam(m, (xa, y0, ztg - .13), (xa, yg, ztg - .13), .22, .26)
                else:
                    e = ((xa, y0), (xa, yg)) if s == "E" else ((xa, yg), (xa, y0))
                    self.run(*e, [(None, "solid", {})], z0, ztg, 1, "plaster", up, ends=(0, 0))

    def _gallery_posts(self, u):
        """Posts, brackets, beam and rail along the street."""
        m, y0, z0 = self.m, self.M[2], FLOOR
        ga, gb, ztg = u.ga, u.gb, u.ztg
        nb = max(2, round((gb - ga) / 2.4))
        jn.beam(m, (ga - .1, y0, ztg - .14), (gb + .1, y0, ztg - .14), .22, .28)
        for i in range(nb + 1):
            x = ga + (gb - ga) * i / nb
            self.post(x, y0, z0, ztg - .27, None, s=.19)
            for sg in (-1, 1):
                if 0 < i + (sg > 0) * 1 <= nb and not (i == 0 and sg < 0):
                    jn.corbel(m, x + sg * .07, y0, ztg - .275, 90 * sg, .42, .32, .07, style=self.brace)
            if i < nb:
                jn.balustrade(m, (x + .1, y0, z0), (ga + (gb - ga) * (i + 1) / nb - .1, y0, z0), 1.0, self.rail, ends=(False, False))

    def _upper_front(self, u):
        """The upper front without a gallery. A shed has a loading door under a hoist."""
        m, fam, up, z0, tops = self.m, self.fam, u.up, FLOOR, self.tops
        x0, x1, y0 = self.M[:3]
        if fam == "shed":
            c = (x0 + x1) / 2
            bays = [(None, "solid", {}), (2.0, "open", dict(head=2.5, rail=True)), (None, "solid", {})]
            self.run((x0, y0), (x1, y0), bays, z0, tops["S"], 1, "planks")
            jn.beam(m, (c, y0 + 1.6, tops["S"] - .42), (c, y0 - .95, tops["S"] - .42), .17, .22, .0)
            self.hooks.append(("rail", (c, y0 - .85, tops["S"] - .55)))
        else:
            self.run((x0, y0), (x1, y0), self._lights(x1 - x0), z0, tops["S"], 1, up, smooth=self.smooth)

    def _upper_sides(self, u):
        """Side and rear walls of the upper floor."""
        rng, fam, free, sm, Ys = self.rng, self.fam, u.free, u.sm, u.Ys
        z0, tops = FLOOR, self.tops
        x0, x1, y0, y1 = self.M
        for s in "EW":
            p, q = ((x1, Ys["E"]), (x1, y1)) if s == "E" else ((x0, y1), (x0, Ys["W"]))
            k = max(2, round((y1 - Ys[s]) / 3.0))
            bb = []
            for i in range(k):
                bb.append((None, "window", dict(sill=.95 if not (self.ax and self.ax[0] == s) else 1.15, head=2.35, w=rng.uniform(.9, 1.5), prop=rng.random() < .3, shutters=rng.random() < .4, lit=True, light=.7))
                          if free[s] and rng.random() < .55 else (None, "solid", {}))
            self.run(p, q, bb, z0, tops[s], 1, sm if fam != "shed" else "lap", smooth=self.smooth, drip=self.form != "gable" or self.axis == "y")
            if free[s]:
                self.bare(p, q, bb, z0, tops[s], 1)
        k = max(2, round((x1 - x0) / 3.2))
        low = self.ax and self.ax[0] == "N"
        bb = [(None, "window", dict(sill=1.0 if not low else 1.15, head=2.4, w=rng.uniform(1.1, 2.0), prop=rng.random() < .4, shutters=rng.random() < .35, lit=True))
              if rng.random() < .7 or i == k // 2 else (None, "solid", {}) for i in range(k)]
        self.run((x1, y1), (x0, y1), bb, z0, tops["N"], 1, sm if fam != "shed" else "lap", smooth=self.smooth, drip=self.form != "gable" or self.axis == "x")

    def _upper_rooms(self, u):
        """One or two rooms, by the depth that is left."""
        rng, fam, strip, split, yfr = self.rng, self.fam, u.strip, u.split, u.yfr
        z0, tops = FLOOR, self.tops
        x0, x1 = self.M[:2]
        X0, X1, Y1 = x0 + HALF, x1 - HALF, self.M[3] - HALF
        ceil = min(tops.values()) - z0 - .30
        px0, px1 = (split, x1) if strip == "W" else (x0, split)
        depth = Y1 - yfr
        names = ("sleep", "sleep") if self.has("Guest", "lodg", "hostel") else {"merchant": ("living", "sleep"), "civic": ("office", "store"), "gallery": ("hall", "sleep"),
                                                                              "hillside": ("sleep", "store"), "watch": ("watch", "sleep"), "shed": ("store", "store")}[fam]
        if depth > 6.2 and fam != "shed":
            ys = yfr + depth * rng.uniform(.45, .58)
            self.partition(px0, px1, ys, 1, min(tops.values()) - .16, ceil, attach=(strip != "W", strip != "E"))
            self.room(1, X0, X1, yfr, ys - .08, names[0], FLOOR, ceil)
            self.room(1, X0, X1, ys + .08, Y1, names[1], FLOOR, ceil)
        else:
            self.room(1, X0, X1, yfr, Y1, names[0], FLOOR, ceil)

    def pent(self, free):
        """Pent roof between the storeys: a shared canopy on joined rows, otherwise by chance and family."""
        rng, fam = self.rng, self.fam
        x0, x1, y0, y1 = self.M
        lim = self.eave["S"]
        rect = (x0 - HALF, x1 + HALF, y0 - HALF, y1 + HALF)
        gal = any(r["purpose"] == "gallery" for r in self.rooms)
        z = 3.93 if gal else 4.28
        if self.canopy:
            z, depth = self.canopy["z"] - self.lot["floor"], min(self.canopy["depth"], lim)
            ext = {s: 0.0 for s in self.joined}
            sk = Skirt(*rect, z, sides="S", depth=depth, pitch=22, extend=ext, hip_ends=True, seed=self.lot["id"] + "p", age=self.age, moss=.3 + .4 * self.damp, row=.325, course=.40, wrap=1.0)
        else:
            if lim < .55 or rng.random() > {"merchant": .8, "civic": .85, "hillside": .5, "watch": .6, "gallery": 1, "shed": .7}[fam]:
                self._ledge()
                return
            sk = self._free_pent(rect, z, lim, free)
        r0 = self.m.count
        sk.build(self.m)
        self.keep.append(range(r0, self.m.count))
        self.sk = sk
        for f in sk.faces:
            P = f.p(np.array([f.u0, f.u1, f.u0, f.u1]), np.array([0, 0, f.run, f.run]))
            self.covers.append((P[:, 0].min(), P[:, 0].max(), P[:, 1].min(), P[:, 1].max(), sk.eave_z))
        self._pent_brackets(sk)

    def _ledge(self):
        """Without a pent the brackets carry a ledge that throws rain clear of the shopfront."""
        x0, x1, y0, _ = self.M
        for x in sorted({q[0] for q in self.posts if abs(q[1] - y0) < .02 and q[2] < 1}):
            jn.corbel(self.m, x, y0 - HALF, 3.7, 0, .26, .5, .12, style=self.brace)
        # The brackets carry a ledge that throws rain clear of the shopfront: a plate and one weathered board on it.
        y = y0 - HALF - .16
        jn.beam(self.m, (x0 - .1, y, 3.76), (x1 + .1, y, 3.76), .15, .12)
        self.m.beam((x0 - .13, y0 - HALF - .14, 3.85), (x1 + .13, y0 - HALF - .14, 3.85), .36, .035, "Timber_Worn", .006, (.3, .3, .15, .3), up=(0, -.22, 1))

    def _free_pent(self, rect, z, lim, free):
        """Pent of a house that shares no canopy: along the front, sometimes round the sides."""
        rng = self.rng
        fam = self.fam
        sides = "S"
        sidefree = [s for s in "EW" if free[s] and self.eave[s] > .7 and not (self.ax and self.ax[0] == s)]
        if (fam in ("civic", "watch") or self.form != "gable") and rng.random() < .7:
            sides += "".join(sidefree)
            if len(sidefree) == 2 and not (self.ax and self.ax[0] == "N") and self.eave["N"] > .7:
                sides += "N"
        depth = min([lim] + [self.eave[s] for s in sides]) * rng.uniform(.88, 1.0)
        ext = {s: rng.uniform(.0, .25) for s in "EW" if s not in sides}
        hip = sides == "S" and sidefree and rng.random() < .35 and len(sidefree) == 2
        if hip and depth > min(self.eave[s] for s in "EW"):
            # A turned end uses the front depth on the side wall as
            # well. Allow 120 mm there for the outer hip tiles.
            depth = min(depth, min(self.eave[s] for s in "EW") - .12)
        return Skirt(*rect, z, sides=sides, depth=depth, pitch=rng.uniform(21, 26), extend=None if hip else ext, hip_ends=bool(hip), seed=self.lot["id"] + "p", age=self.age,
                     moss=.3 + .4 * self.damp, row=.325, course=.40, tiers=2 if fam == "civic" else 1)

    def _pent_brackets(self, sk):
        """Corbels under the pent, on the posts in front and evenly along the sides."""
        fam, (x0, x1, y0, y1) = self.fam, self.M
        zc = sk.under(0, y0 - HALF - sk.P * .55) - .02
        xs = sorted({q[0] for q in self.posts if abs(q[1] - y0) < .02 and q[2] < 1})
        for x in xs:
            e = .0
            if fam == "civic":
                jn.bracket(self.m, x, y0 - HALF - .06, zc - .62, 0, 1, .8)
                self.m.box((x, y0 - HALF - .08, zc - .72), (.30, .26, .22), "Timber_Dark", 0, .03, (.2, .1, 0, .5))
            jn.corbel(self.m, x, y0 - HALF + .01, zc - .08, 0, sk.P * .72, min(.75, sk.P * .8), .10, style=self.brace)
        for s in sk.sides:
            if s in "EW":
                for y in np.linspace(y0, y1, 4):
                    jn.corbel(self.m, (x1 + HALF - .01) if s == "E" else (x0 - HALF + .01), y, zc - .08, 90 if s == "E" else -90, sk.P * .72, min(.75, sk.P * .8), .10, style=self.brace)
            elif s == "N":
                for x in np.linspace(x0, x1, 4):
                    jn.corbel(self.m, x, y1 + HALF - .01, zc - .08, 180, sk.P * .72, min(.75, sk.P * .8), .10, style=self.brace)

    def annex(self):
        """Lower lean-to wing or kitchen inside the envelope."""
        m, rng = self.m, self.rng
        s, w = self.ax
        x0, x1, y0, y1 = self.M
        lim = min(self.eave[s], .8)
        low = 3.34
        pitch = rng.uniform(15.5, 18) if s == "N" else rng.uniform(17, 21)
        if s == "N":
            ex = [min(self.eave[q], rng.uniform(.25, .5)) if q not in self.joined else 0 for q in "EW"]
            r = (x0 - HALF, x1 + HALF, y0, y1 + HALF)
            P = w + lim
            ext = {"E": ex[0], "W": ex[1]}
            ya = yb = None
        else:
            inset = rng.uniform(1.5, 2.2) if not self.two or rng.random() < .6 else 0.0
            back = rng.choice([0.0, 0.0, .9])
            ya, yb = y0 + inset, y1 - back
            r = (x0, x1 + HALF, ya - HALF, yb + HALF) if s == "E" else (x0 - HALF, x1, ya - HALF, yb + HALF)
            P = w + lim
            ext = {"S": min(.35, self.eave["S"]), "N": min(.35, self.eave["N"])}
        rise = P * math.tan(math.radians(pitch))
        sk = Skirt(*r, low + rise, sides=s, depth=P, pitch=pitch, curve=.12, extend=ext, seed=self.lot["id"] + "a", age=self.age, moss=.35 + .5 * self.damp, row=.325, course=.41,
                   carry=False, exposed=True, lift=.02)
        q = {"N": (0, y1 + w), "E": (x1 + w, 0), "W": (x0 - w, 0)}[s]
        dz = low + .06 - sk.under(*q)
        if self.two:
            dz = min(dz, 4.72 - (low + rise))
        sk.z0 += dz
        sk.eave_z += dz
        r0 = m.count
        sk.build(m)
        self.keep.append(range(r0, m.count))
        zt = sk.under(*q)
        self.A = A = self._annex_walls(ya, yb, zt, sk)
        ix = (A[0] + HALF, A[1] - HALF, A[2] + HALF, A[3] - HALF)
        kitchen = self.has(*KITCHENS) or self.fam in ("hillside", "watch")
        self.room(0, *ix, "kitchen" if kitchen else rng.choice(["store", "workshop"]), 0, zt - .05)
        jn.floor_stone(m, A[0] - .02, A[1] + .02, A[2] - .02, A[3] + .02, -.004, "Stone_Paver", rng.choice([(.5, .5), (.7, .42)]), hull=False)
        self.vols.append((A[0] - (.1 if s != "W" else -.09), A[1] + (.1 if s == "W" else -.09), A[2] - (.1 if s == "N" else -.09), A[3] - .09, 0, low + rise + .2))
        f = sk.faces[0]
        P4 = f.p(np.array([f.u0, f.u1, f.u0, f.u1]), np.array([0, 0, f.run, f.run]))
        self.covers.append((P4[:, 0].min(), P4[:, 0].max(), P4[:, 1].min(), P4[:, 1].max(), sk.eave_z))
        self.sk_annex = sk
        if kitchen:
            self.hearths.append((ix[1] - .6 if s != "W" else ix[0] + .6, ix[3] - .5, 0))

    def _annex_walls(self, ya, yb, zt, sk):
        """The three outer walls under the lean-to sk. Return its plan. ya, yb: ends of a side wing."""
        rng = self.rng
        (s, w), (x0, x1, _, y1) = self.ax, self.M
        kind = lambda L: [(None, "window", dict(sill=1.05, head=2.35, w=rng.uniform(1.0, 1.7), prop=rng.random() < .4, shutters=rng.random() < .4, lit=True)) if rng.random() < .6 or i == 0 else (None, "solid", {})
                          for i in range(max(1, round(L / 3.0)))]
        am = rng.choice([self.mside, "planks", "stone" if self.fam in ("watch", "hillside") else "planks"])
        am = am if am != "stone" else self.mside
        mk = lambda p, q_, b: (self.run(p, q_, b, 0, zt, 0, am, dado=self.dado, beam_h=.2, shoe="square", smooth=self.smooth, drip=am == "damp" or abs((p[1] - q_[1]) if s == "N" else (p[0] - q_[0])) < .1), self.close(p, q_, zt, sk, am if am != "damp" else "plaster"))
        if s == "N":
            A = (x0, x1, y1, y1 + w)
            mk((x1, y1), (x1, y1 + w), kind(w) if "E" not in self.joined else [(None, "solid", {})])
            mk((x1, y1 + w), (x0, y1 + w), kind(x1 - x0))
            mk((x0, y1 + w), (x0, y1), [(None, "solid", {})])
        elif s == "E":
            A = (x1, x1 + w, ya, yb)
            mk((x1, ya), (x1 + w, ya), kind(w))
            mk((x1 + w, ya), (x1 + w, yb), kind(yb - ya))
            mk((x1 + w, yb), (x1, yb), kind(w))
        else:
            A = (x0 - w, x0, ya, yb)
            mk((x0, yb), (x0 - w, yb), kind(w))
            mk((x0 - w, yb), (x0 - w, ya), kind(yb - ya))
            mk((x0 - w, ya), (x0, ya), kind(w))
        return A

    # -- base, flues ------------------------------------------------------------------------------------------
    def base(self):
        m, rng = self.m, self.rng
        X, Y = (-self.W / 2, self.W / 2), (-self.D / 2, self.D / 2)
        edge = [(X[0] + self.W * t, Y[k]) for t in np.linspace(0, 1, 7) for k in (0, 1)] + [(X[k], Y[0] + self.D * t) for t in np.linspace(0, 1, 7) for k in (0, 1)]
        z0 = min(self.low - .45, min(self.ground(*q, sub=True) for q in edge) - .10)
        mat = {"FineUpkeep": "Stone_Ashlar", "DailyTrade": rng.choice(["Stone_Ashlar", "Stone_Rubble"]), "CanalExposure": rng.choice(["Stone_Rubble", "Stone_Rubble", "Stone_Ashlar"])}[self.lot["upkeep"]]
        x0, x1, y0, y1 = (self.M[0] - INSET, self.M[1] + INSET, self.M[2] - INSET, self.M[3] + INSET)
        sides = "".join(s for s in "SENW" if s not in self.joined and not (self.ax and self.ax[0] == s == "N"))
        n = 3 if self.fam == "shed" and not self.two else 1
        w = {"civic": 2.6, "gallery": 3.0, "shed": 3.0}.get(self.fam, 2.0) + rng.uniform(0, .4)
        sx = 0.0 if self.fam == "shed" else self.door_x
        gaps = {}
        jn.plinth(m, x0, x1, y0, y1, -.012, z0, mat, True, sides, moss=.3 + .4 * self.damp, gaps=gaps, over=.045 if sides else 0)
        for s in self.joined:       # plain face toward the neighbour, whose floor may sit lower
            x = x0 + .004 if s == "W" else x1 - .004
            p, q = ((x, y1), (x, y0)) if s == "W" else ((x, y0), (x, y1))
            sheet(m, [[(*p, z0), (*q, z0)], [(*p, -.012), (*q, -.012)]], mat, (.4, 0, .1, 0))
        if self.ax:
            a = self.A
            k = {"N": (a[0] - INSET, a[1] + INSET, a[2] - .1, a[3] + INSET), "E": (a[0] - .1, a[1] + INSET, a[2] - INSET, a[3] + INSET), "W": (a[0] - INSET, a[1] + .1, a[2] - INSET, a[3] + INSET)}[self.ax[0]]
            jn.plinth(m, *k, -.016, z0, mat, True, {"N": "ENW", "E": "SEN", "W": "NWS"}[self.ax[0]], moss=.3 + .4 * self.damp, over=.045)
        g, gb, going, reserved = self.front_flight(sx, y0 - .05, w)
        if self.fam == "shed" and not self.two:
            self.bay_steps(sx, w)
        self.steps = None
        if g < -.17:
            jn.stone_steps(m, sx, y0 - .05, 0, g, w, 0, going, .17, cheeks=self.fam in ("civic", "gallery") or rng.random() < .35, z_base=gb)
            self.steps = ("S", (sx - w / 2 - .25, sx + w / 2 + .25, y0 - .05 - reserved - .3, y0))
        if self.back is not None if hasattr(self, "back") else False:
            g, gb = self.flight(self.back_x, y1 + .05, 1.8, 1, .29)
            if g < -.17:
                jn.stone_steps(m, self.back_x, y1 + .05, 0, g, 1.8, 180, .29, .17, cheeks=False, z_base=gb)

    def bay_steps(self, sx, w):
        """One loading step along each open bay of a shed whose floor stands too high to walk up to. The entry flight has its own."""
        for o in self.openings:
            out = {"S": (0, -1), "N": (0, 1), "E": (1, 0), "W": (-1, 0)}[o["side"]]
            if o["kind"] != "open" or (o["side"] == "S" and abs(o["c"][0] - sx) < (w + o["width"]) / 2 - .3):
                continue
            c, side = np.array(o["c"]) + np.array(out) * (INSET + .05), np.array([-out[1], out[0]])
            at = [c + np.array(out) * d + side * t * o["width"] for d in (.10, .35, .50) for t in (-.4, -.2, 0, .2, .4)]
            low = min(self.ground(*q) for q in at)
            if not .17 < -low <= .34:
                continue
            q, turn = c + np.array(out) * .17, 0 if o["side"] in "NS" else 90
            base = min(self.ground(*p, sub=True) for p in at) - .08
            self.m.box((q[0], q[1], (low / 2 + base) / 2), (o["width"] - .1, .34, low / 2 - base), "Stone_Ashlar", turn, .022, (.3, .6, .1, 0))
            self.m.hull_box((q[0], q[1], (low / 2 + base) / 2), (o["width"] - .1, .34, low / 2 - base), turn)

    def flues(self):
        """Smoke outlets where food is cooked or metal, dye and lacquer are heated."""
        m, rng = self.m, self.rng
        want = self.hearths and (self.has("Cook", "Dumpling", "Noodle", "Tea", "Cake", "Guest", "home", "Dye", "Silk", "Wick", "Lantern", "Sword f") or rng.random() < .5)
        if not want:
            return
        x0, x1, y0, y1 = self.M
        hx, hy, _ = self.hearths[-1]
        r0 = m.count
        if self.has("Cook", "Dumpling", "Noodle", "Dye", "Wick") and self.form == "gable" and x1 - x0 > 5:
            c = (x0 + x1) / 2, (y0 + y1) / 2
            L = (x1 - x0) if self.axis == "x" else (y1 - y0)
            k = L * rng.uniform(-.22, .22)
            p = jn.vent(m, self.roof, *((c[0] + k, self.roofc()) if self.axis == "x" else (self.roofc(), c[1] + k)), axis=self.axis, seed=self.lot["id"])
        else:
            if self.ax and self.A[0] < hx < self.A[1] and self.A[2] < hy < self.A[3]:
                p = jn.chimney(m, self.sk_annex, hx, hy - (.0 if self.ax[0] != "N" else .1), .46, 1.1)
            else:
                hx, hy = min(max(hx, x0 + 1.3), x1 - 1.3), min(max(hy, y0 + 1.6), y1 - 1.6)
                p = jn.chimney(m, self.roof, hx, hy, .5, rng.uniform(.9, 1.2))
        self.keep.append(range(r0, m.count))
        self.smoke.append(p)

    def roofc(self):
        r = self.roof
        return r.cy if self.axis == "x" else -r.cy

    # -- description for the dressers -------------------------------------------------------------------------
    def local(self, x, y):
        p = rz(ROT[self.door_side])[:2, :2] @ np.array([x, y], float)
        return [round(float(p[0]), 3), round(float(-p[1]), 3)]

    def rect(self, x0, x1, y0, y1):
        a, b = self.local(x0, y0), self.local(x1, y1)
        return [min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])]

    def _room_openings(self, r, side):
        """Openings in the walls of room r, and per side what they cut from it: (from, to, height left free)."""
        x0, x1, y0, y1 = r["rect"]
        ops, cuts = [], {s: [] for s in "NSEW"}
        for o in self.openings:
            if o["storey"] != r["storey"]:
                continue
            cx, cy = o["c"]
            horiz = o["side"] in "NS"
            if horiz:
                if not (x0 - .1 < cx < x1 + .1):
                    continue
                s = "S" if abs(cy - y0) < .32 else "N" if abs(cy - y1) < .32 else None
            else:
                if not (y0 - .1 < cy < y1 + .1):
                    continue
                s = "W" if abs(cx - x0) < .32 else "E" if abs(cx - x1) < .32 else None
            if not s:
                continue
            w = o["width"]
            reach = 1.15 if o["kind"] == "door" else 1.0 if o["kind"] in ("open", "counter") else .35
            d = {"S": (cx - w / 2, cx + w / 2, y0, y0 + reach), "N": (cx - w / 2, cx + w / 2, y1 - reach, y1), "W": (x0, x0 + reach, cy - w / 2, cy + w / 2), "E": (x1 - reach, x1, cy - w / 2, cy + w / 2)}[s]
            ops.append({"kind": o["kind"], "side": side[s], "at": self.local(cx, cy), "width": round(w, 2), "sill": round(o["sill"], 2), "head": round(o["head"], 2),
                        "keepout": self.rect(*d), "paper": bool(o["paper"])})
            c = cx if horiz else cy
            cuts[s].append((c - w / 2 - .12, c + w / 2 + .12, o["sill"] if o["kind"] == "window" else 0.0))
        return ops, cuts

    def _stair_opening(self, r, side, ops, cuts):
        """Add the flight to the openings of a room it enters."""
        x0, x1, y0, y1 = r["rect"]
        st = getattr(self, "stair", None)
        if st and r["purpose"] not in ("porch", "gallery"):
            lo, hi = sorted((st["foot"] - st["dir"] * (.95 if r["storey"] == 0 else -1.3), st["top"] + st["dir"] * (0 if r["storey"] == 0 else 1.1)))
            a, b = max(lo, y0), min(hi, y1)
            # The stair and its landing can run beside another room for
            # their whole length. Only cut the wall of a room they enter.
            if b - a > .2 and min(x1, st["x"][1]) > max(x0, st["x"][0]):
                k = (st["x"][0], st["x"][1], a, b)
                s = "W" if st["x"][0] < (x0 + x1) / 2 else "E"
                ops.append({"kind": "stair", "side": side[s], "at": self.local(sum(st["x"]) / 2, (a + b) / 2), "width": 2.0, "sill": 0, "head": 3.5, "keepout": self.rect(*k), "paper": False})
                cuts[s].append((a, b, 0.0))
                if b > y1 - .1:
                    cuts["N"].append((st["x"][0], st["x"][1], 0.0))
                if a < y0 + .1:
                    cuts["S"].append((st["x"][0], st["x"][1], 0.0))

    def _free_runs(self, r, side, cuts):
        """Stretches of wall left for furniture."""
        x0, x1, y0, y1 = r["rect"]
        runs = []
        for s in "NSEW":
            lo, hi = (x0, x1) if s in "NS" else (y0, y1)
            marks = sorted({lo, hi, *[min(max(v, lo), hi) for c in cuts[s] for v in c[:2]]})
            for a, b in zip(marks, marks[1:]):
                if b - a < .35:
                    continue
                f = min([c[2] for c in cuts[s] if c[0] < (a + b) / 2 < c[1]] + [min(3.2, r["ceiling"])])
                if f < .4 or (r["purpose"] in ("porch", "gallery") and s == "S"):
                    continue
                y = {"N": y1, "S": y0}.get(s)
                x = {"E": x1, "W": x0}.get(s)
                p, q = ((a, y), (b, y)) if s in "NS" else ((x, a), (x, b))
                runs.append({"side": side[s], "from": self.local(*p), "to": self.local(*q), "free": round(f, 2)})
        return runs

    def describe(self):
        side = MAP[self.door_side]
        rooms = []
        for i, r in enumerate(self.rooms):
            x0, x1, y0, y1 = r["rect"]
            ops, cuts = self._room_openings(r, side)
            self._stair_opening(r, side, ops, cuts)
            runs = self._free_runs(r, side, cuts)
            rooms.append({"id": f"{self.lot['id']}_R{i + 1}", "storey": r["storey"], "floor": round(r["floor"], 3), "ceiling": round(r["ceiling"], 2), "rect": self.rect(x0, x1, y0, y1),
                          "purpose": r["purpose"], "openings": ops, "runs": runs, "lit": any(o["kind"] in ("open", "counter") or (o["kind"] == "window" and not o["paper"]) for o in ops)})

        st = getattr(self, "stair", None)

        def find(x, y, storey=0):
            for r, q in zip(self.rooms, rooms):
                a = r["rect"]
                if r["storey"] == storey and a[0] - .3 <= x <= a[1] + .3 and a[2] - .3 <= y <= a[3] + .3 and r["purpose"] != "porch":
                    return q["id"]
            return None
        f = side["S"]
        out = {"lot": self.lot["id"], "family": self.fam, "trade": self.use, "upkeep": self.lot["upkeep"], "frontage": self.front, "floor": self.lot["floor"], "rooms": rooms,
               "counters": [{"room": find(*(p + q) / 2 - n * .4), "from": self.local(*p), "to": self.local(*q), "top": .95, "faces": f} for p, q, n in self.counters],
               "workbays": [{"room": find((b[0] + b[1]) / 2, (b[2] + b[3]) / 2), "rect": self.rect(*b), "faces": f} for b in self.bays if b[1] - b[0] > .8],
               "hooks": [{"kind": k, "at": self.local(p[0], p[1]) + [round(float(p[2]), 3)], "faces": f} for k, p in self.hooks] +
                        [{"kind": "smoke", "at": self.local(p[0], p[1]) + [round(float(p[2]), 3)], "faces": f} for p in self.smoke],
               "hearths": [self.local(h[0], h[1]) for h in self.hearths],
               "stairs": [{"width": 2.0, "foot": self.local(sum(st["x"]) / 2, st["foot"]), "top": self.local(sum(st["x"]) / 2, st["top"]), "from": 0.0, "to": FLOOR,
                           "well": self.rect(st["x"][0], st["x"][1], *sorted((st["foot"], st["top"])))}] if st else [],
               "steps": {"side": side[self.steps[0]], "rect": self.rect(*self.steps[1])} if self.steps else None}
        return out

    def door_rows(self, to_plan, ue):
        """Placement rows for the working leaves."""
        rows, count = [], {}
        for d in self.doors:
            count[d["id"]] = count.get(d["id"], 0) + 1
            n = d["n"]
            e, s = to_plan(self.lot, *self.local(*(np.asarray(d["c"]) - np.asarray(n)[:2] * .12)))      # hang on the inner face, clear of the jambs
            cs = "S" if n[1] < -.5 else "N" if n[1] > .5 else "E" if n[0] > .5 else "W"
            yaw = (YAW[MAP[self.door_side][cs]] + self.lot["yaw"] + 180) % 360 - 180
            rows.append({"id": f"{self.lot['id']}_{d['id']}_{count[d['id']]:02d}", "lot": self.lot["id"], "leaf": d["leaf"], "at": [round(v, 2) for v in ue(e, s, self.lot["floor"] + d["z"])],
                         "yaw": round(yaw, 3), "width": round(d["w"] * 100, 1), "variant": d["variant"] or "DoubleHinged"})
        return rows


def context(city: dict):
    """Per lot: (joined sides in the canonical frame, shared canopy)."""
    by = {q["id"]: q for q in city["lots"]}
    chains, out = {}, {}
    for q in city["lots"]:
        joined = {}
        for n in q["joined"].values():
            if not n:
                continue
            r = math.radians(-q["yaw"])
            de, ds = by[n]["e"] - q["e"], by[n]["s"] - q["s"]
            x, y = de * math.cos(r) - ds * math.sin(r), -(de * math.sin(r) + ds * math.cos(r))
            c = rz(-ROT[q["door"]])[:2, :2] @ np.array([x, y])
            joined["E" if c[0] > 0 else "W"] = n
        out[q["id"]] = joined
    seen = set()
    for k, j in out.items():
        if j and k not in seen:
            chain, todo = [], [k]
            while todo:
                c = todo.pop()
                if c not in chain:
                    chain.append(c)
                    todo += list(out[c].values())
            seen |= set(chain)
            top = max(by[c]["floor"] for c in chain) + 3.93
            dep = min(by[c]["eaves"][by[c]["door"]] for c in chain)
            for c in chain:
                chains[c] = {"z": top, "depth": max(dep, .6)}
    return {k: (out[k], chains.get(k)) for k in by}
