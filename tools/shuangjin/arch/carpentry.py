"""Street carpentry on Shuangjin's port, market and residential approaches."""
from __future__ import annotations

import random

import numpy as np

from tools.shuangjin.arch.geo import Fast, plate, sheet
from tools.shuangjin.arch.joinery import DARK, WORN


# Work at the surveyed street fronts and their returns. All coordinates use the
# house builder's south-facing frame, before placement on the street.
FRONTAGES = frozenset("""
D1-02 D1-03 D1-05 D1-08 D1-09
D2-03 D2-04 D2-05 D2-06 D2-09 D2-10 D2-11 D2-12 D2-21
D3-13 D3-21 D3-35 D3-46 D3-47 D3-48
D4-10 D4-19 D4-24 D4-29 D4-39 D4-45 D4-47 D4-48
D5-02 D5-05 D5-10 D5-24 D5-33
D6-07 D6-08 D6-10 D6-28 D6-29 D6-30 D6-31
""".split())

# One water-damaged foot was cut away at each of these posts. Positions in
# metres distinguish the affected bay from its neighbours, even off the grid.
SPLICES = {
    "D1-02": -1.78, "D1-03": 5.63, "D1-05": 0, "D1-08": -1.11,
    "D2-03": -1.11, "D2-05": 1.60, "D2-10": 1.11, "D2-12": 1.11,
    "D3-35": -2.58, "D4-24": -.95, "D4-48": -1.11,
    "D5-05": -2.29, "D5-10": -2.40, "D6-28": 1.70, "D6-30": 3.62,
}
SCARF = 1.5     # rise of the cut over its run across the face


def _cut(p, heights):
    """Sample new rings along the existing shaft, keeping its lean and entasis."""
    levels = p[:, 0, 2]
    h = np.broadcast_to(np.asarray(heights, float).reshape(-1, 1), (len(heights), p.shape[1]))
    i = np.clip(np.searchsorted(levels, h) - 1, 0, len(levels) - 2)
    a = np.arange(p.shape[1])
    t = (h - levels[i]) / (levels[i + 1] - levels[i])
    return p[i, a] + (p[i + 1, a] - p[i, a]) * t[..., None]


def _shaft(m, p, mat, col, cut=(0., 0.)):
    # Keep grain vertical across a sloping shoulder. A new piece comes from another part of the log.
    u = np.cumsum(np.linalg.norm(np.diff(p, axis=1), axis=2), axis=1)
    uv = np.stack([np.column_stack([np.zeros(len(p)), u]), p[..., 2]], -1) + cut
    sheet(m, p, mat, col, uv)


class Carpentry:
    def __init__(self, site, width):
        self.site = site
        self.width = width
        # Separate fittings use their own random stream. The shutter positions,
        # roof, window repairs and opening records still follow the house stream.
        self.fittings = Fast(f"{site} street carpentry")
        self.runoff = []

    def shaft(self, m, p, mat, col):
        """One ground-floor porch or freight post. The cart side takes most wear."""
        x, y, base = p[0, :-1].mean(0)
        zt = p[-1, 0, 2]
        r = random.Random(f"{self.site} {x:.3f}")
        square = p.shape[1] == 9
        if square:
            # Split broad faces so that lateral wear can die out before the far edge.
            a, b = p[:, :-1:2], p[:, 1::2]
            sides = np.stack([a, (a + b) * .5, b], axis=2)
            p = np.concatenate((sides.reshape(len(p), -1, 3), p[:, :1]), axis=1)
        levels = np.unique([*p[:, 0, 2], base + .066, .53, .77, .98, 1.14, 1.42, 1.55, 2.1, zt - .20])
        p = _cut(p, levels)
        side = -1 if x > 0 else 1
        hand = r.uniform(1.04, 1.29)
        cart = r.uniform(.66, .85)
        load = .78 if self.site.startswith(("D1-", "D2-")) else r.uniform(.23, .52)
        patina = r.uniform(.07, .32)

        def finish(points, fresh=False):
            dx, dy, z = (points - [x, y, 0]).transpose(2, 0, 1)
            toward = np.clip((.72 * side * dx - .76 * dy) / np.hypot(dx, dy), 0, 1)
            rub = .64 * np.exp(-((z - hand + dx * .55) / .21) ** 2)
            rub += load * np.exp(-((z - cart + dx * .29) / .085) ** 2)
            rub += .31 * np.exp(-((z - base - .19) / .13) ** 2)
            wear = np.clip((.17 if fresh else .05) + toward * rub + .06 * np.sin(z * 3.5 + dy * 12), 0, .92)
            dirt = (.26 if fresh else patina) + .52 * np.exp(-(z - base) / .13) - .20 * wear
            dirt += .32 * np.exp(-((z - zt) / .31) ** 2)
            return np.stack([dirt, wear, 0 * z, 0 * z], -1)

        if square and abs(SPLICES.get(self.site, np.inf) - x) < .04:
            # The new foot is the same timber as the post, a little paler. A long
            # scarf with a dark, open V says repair. A paler wood behind a bare
            # edge reads as a break in the texture. The V is recessed into the
            # post, leaving the original bearing on the stone intact.
            h = r.uniform(.80, .97)
            seam = _cut(p, [h])[0]
            rise = (seam[:, 0] - x) * side * SCARF
            seam[:, 2] += rise
            bevel, lip = np.array([0, 0, .008]), np.array([0, 0, .022])
            groove = seam.copy()
            groove[:, :2] += ([x, y] - groove[:, :2]) * .075
            clear = np.abs(rise).max() + .03
            foot = np.vstack((p[levels < h - clear], [seam - lip, seam - bevel, groove]))
            p = np.vstack(([groove, seam + bevel, seam + lip], p[levels > h + clear]))
            old, new = finish(p), finish(foot, True)
            old[:2, :, :2] = new[-2:, :, :2] = .95, 0
            _shaft(self.fittings, foot, mat, new, (.41, .87))
            _shaft(m, p, mat, old)
            self._key(foot[-2], h)
        else:
            _shaft(m, p, mat, finish(p))
        if abs(x) < self.width / 2 - .45 and zt > 3.5:
            self._bearing(p[-1, :-1].mean(0), square)

    def _key(self, seam, h):
        """Drawbore pins either side of the scarf. Seat them on the actual post face."""
        front = seam[1]
        for u in (-.063, .063):
            x, y = front[0] + u, front[1]
            z = h + .17 * np.sign(u)
            self.fittings.box((x, y, z), (.043, .036, .043), DARK, 0, .004, (.35, .32, 0, 0))

    def _bearing(self, top, square):
        """Fit a shouldered cheek to the street face of a porch post."""
        x, y, z = top
        m = self.fittings
        if self.site.startswith(("D1-", "D5-", "D6-")):
            side = [(-.192, .156), (-.111, .156), (-.036, .268), (0, .268)]
        else:
            side = [(-.192, .154), (-.149, .154), (-.095, .21), (-.095, .255), (-.036, .324), (0, .324)]
        shape = np.array(side + [(a, -b) for a, b in reversed(side)])
        axes = [[0, 1, 0], [0, 0, 1], [1, 0, 0]]
        # The tie bears on the full shaft. Keep its centre and inner face
        # clear for the blind rods and split curtains, even on leaning posts.
        front = y - (.145 if square else .164)
        back = y - .045
        plate(m, shape, back - front, axes, (x, (front + back) / 2, z + .023), DARK, .012, (.25, .14, 0, 0))
        m.box((x, front, z - .086), (.119, .057, .094), WORN, 0, .008, (.39, .2, 0, 0))
        m.box((x - .024, front - .026, z - .086), (.018, .02, .114), DARK, 0, .003, (.26, .09, 0, 0))

    def header(self, p, q, bays, top):
        """Carry the exposed posts of an unbroken plaster return into the corner beam."""
        m = self.fittings
        d = (q - p) / np.linalg.norm(q - p)
        n = np.array([d[1], -d[0]])
        a, b = p + n * .107, q + n * .107
        # The courier house faces north. Its west header is shallower to
        # leave the shade's bamboo spreader and bridle clear of the wood.
        trim = .06 if self.site == "D3-35" and n[0] > .5 else 0
        z = top - .122 + trim / 2
        m.beam((*a, z), (*b, z), .077, .229 - trim, DARK, .012, (.31, .16, 0, 0))
        for j in range(bays + 1):
            centre = a + (b - a) * j / bays + n * .041
            m.box((*centre, top - .142 + trim / 2), (.046, .127, .119), DARK, 0, .009, (.13, .31, 0, 0))
            m.box((*(centre + n * .021), top - .135 + trim / 2), (.021, .031, .144), WORN, 0, .005, (.38, .11, 0, 0))
            self.runoff.append((centre - n * .06, top - .234 + trim, n))

    def jambs(self, centre, opening, height):
        """Drawbored lintel and toe protection attached to the outer faces of the jambs."""
        m = self.fittings
        for s in (-1, 1):
            x, y = centre + [s * (opening / 2 + .055), 0]
            m.box((x, y - .10, height + .083), (.081, .046, .087), WORN, 0, .007, (.34, .2, 0, 0))
            m.cylinder((x, y - .12, height + .083), (x, y - .137, height + .083), .015, .013, 8, DARK, color=(.19, .21, 0, 0))
            h = m.rng.uniform(.29, .38)
            m.box((x, y - .098, .012 + h / 2), (.094, .035, h), DARK, 0, .006, (.34, .47, 0, 0))
            for z in (.068, h - .039):
                m.cylinder((x, y - .112, z), (x, y - .123, z), .012, .009, 8, WORN, color=(.46, .14, 0, 0))

    def counter(self, centre, length):
        """A worn apron below the customer's edge, wedged over the case uprights."""
        m = self.fittings
        x, y = centre
        m.box((x, y - .093, .814), (length + .024, .047, .126), DARK, 0, .009, (.22, .26, 0, 1))
        m.box((x, y - .109, .873), (length + .018, .037, .03), WORN, 0, .005, (.29, .48, 0, 1))
        count = max(1, round(length / .75))
        for j in range(count + 1):
            q = x + (length - .089) * (j / count - .5)
            m.box((q, y - .113, .807), (.07, .035, .044), WORN, 0, .005, (.26 + m.rng.random() * .22, .13, 0, 1))

    def orchard_hood(self, a, b, sill, head):
        """Posts of the west window carry a small drip rail under the tile ends."""
        m = self.fittings
        x = a[0]
        n = np.array([-1, 0])
        m.beam((x - .398, a[1] + .1, head + .18), (x - .398, b[1] - .1, head + .18),
               .096, .116, DARK, .009, (.23, .18, 0, 0))
        for edge in (a, b):
            y = edge[1]
            m.box((x - .421, y, head + .18), (.139, .083, .079), WORN, 0, .007, (.28, .24, 0, 0))
            m.box((x - .118, y, sill - .025), (.085, .11, .088), DARK, 0, .008, (.19, .32, 0, 0))
            self.runoff.append((edge + n * .085, sill - .062, n))

    def finish(self, m):
        """Fit the street hardware and stain the lime beneath projecting ends."""
        if self.site == "D4-10":
            tea_balance(self.fittings)
        m.merge(self.fittings)
        if not self.runoff:
            return
        lime = {i for i, slot in enumerate(m.slots) if slot in ("Plaster_Lime", "Plaster_Damp")}
        ids = np.unique([v for face, slot in zip(m.faces, m.fmat) if slot in lime for v in face])
        if not len(ids):
            return
        p, c = np.vstack(m.v), np.vstack(m.c)
        for xy, z, n in self.runoff:
            across = p[ids, :2] - xy
            dz = z - p[ids, 2]
            near = (np.abs(across @ n) < .045) & (dz > -.035) & (dz < 1.8)
            d = across[near, 1]
            fall = dz[near]
            drift = d + .055 * np.sin(fall * 4.1 + xy[1])
            mark = np.exp(-fall * 1.58 - (drift / (.235 + .056 * fall)) ** 2)
            c[ids[near], 0] += .46 * mark
            c[ids[near], 2] += .13 * mark
        m.v, m.c = [p], [c]


def tea_balance(m):
    """The tea seller's empty tare box hangs on the porch balance opposite the iron measure."""
    iron = "Iron"
    hand, old, edge = (.12, .56, 0, 0), (.32, .13, 0, 0), (.08, .67, 0, 0)
    centre = np.array([-2.470, -5.165, 1.901])
    arm = np.array([.260, -.063, -.033])
    pin = np.array([.2355, .9719, 0])
    up = np.array([0., 0., 1.])

    # The shoe bears on the post. A short diagonal takes the thrust back to the same shoe.
    m.box((-2.175, -5.011, 1.989), (.134, .050, .294), DARK, 0, .006, old)
    m.beam((-2.175, -5.012, 2.074), (-2.528, -5.195, 2.074), .064, .071, WORN, .005, hand)
    m.beam((-2.175, -5.023, 1.890), (-2.392, -5.125, 2.053), .037, .048, DARK, .005, old)
    for z in (1.864, 2.115):
        m.cylinder((-2.175, -5.031, z), (-2.175, -5.044, z), .011, .009, 7, iron, color=hand)
    # Twin iron cheeks, one through-pin and a balance arm just off level.
    for sign in (-1, 1):
        o = centre + sign * .022 * pin
        m.beam(o - .027 * up, o + .155 * up, .012, .026, iron, color=hand, up=arm)
    m.cylinder(centre - pin * .038, centre + pin * .038, .011, n=8, mat=iron, color=edge)
    m.beam(centre - arm * 1.09, centre + arm * 1.09, .031, .036, WORN, .004, hand)
    for sign in (-1, 1):
        joint = centre + sign * arm
        # A closed, shallow pan with a rolled lip. Three wires land in the rim.
        c = joint - .38 * up
        m.cylinder(joint - pin * .023, joint + pin * .023, .012, n=8, mat=iron, color=edge)
        n = 12
        angles = np.arange(n) * (2 * np.pi / n)
        ring = np.column_stack((np.cos(angles), np.sin(angles), np.zeros(n)))
        profile = [(.063, 0), (.096, .018), (.10, .028), (.091, .028), (.061, .007)]
        p = np.vstack([c + r * ring + z * up for r, z in profile])
        last = len(p) - n
        faces = [(k + i, k + j, k + j + n, k + i + n) for k in range(0, last, n)
                 for i in range(n) for j in ((i + 1) % n,)]
        faces.extend((tuple(reversed(range(n))), tuple(range(last, last + n))))
        m.add(p, faces, WORN, color=edge)
        for v in ring[::4]:
            m.cylinder(joint - .01 * up, c + .095 * v + .024 * up, .005, .004, 5, iron, color=edge)
        if sign > 0:
            # Bound wooden tare box. Only the reusable measuring tools stay out after close.
            m.box(c + .052 * up, (.086, .080, .090), WORN, -9, .006, edge)
            m.box(c + .102 * up, (.09, .082, .014), WORN, -9, color=hand)
            m.box(c + .060 * up, (.011, .086, .104), DARK, -9, color=old)
        else:
            m.cylinder(c + .007 * up, c + .036 * up, .042, .013, 10, iron, color=hand)
            m.cylinder(c + .031 * up, c + .068 * up, .012, .017, 8, iron, color=edge)
