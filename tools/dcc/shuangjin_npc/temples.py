"""Feather the line where solid hair meets the skin at the temples.

The sculpts change from hair to skin across one hard, often jagged step with
a bright or red rim. Fit a smooth seam to the pigment along a traced path,
clean both sides of it, and paint uneven roots across it. The seam is saved
for the loose cards added in Blender.
Points are thousandths of fitted height from the nose.
"""
from math import pi

import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates

from figure import step

# From the forehead or the edge of the headwear down to the sideburn, for the
# right and the left temple. Locks that hang clear of the face are left out.
PATHS = {
    1: ([(-38,41,34), (-41,49,29), (-43,55,22), (-44,61,15)],
        [(41,49,33), (43,55,27), (45,60,21), (45,66,15)]),
    3: ([(-35,33,35), (-43,45,28), (-43,56,21), (-39,58,10), (-37,57,2), (-35,54,-8), (-30,45,-18)],
        [(41,41,35), (43,50,27), (40,56,14), (40,60,3), (38,54,-8), (34,48,-15)]),
    4: ([(-30,27,53), (-36,34,48), (-40,41,41), (-41,44,33), (-41,45,24)],
        [(24,19,58), (32,25,49), (37,32,39), (38,40,28), (41,45,20)]),
    5: ([], [(20,20,63), (26,25,56), (36,31,44), (39,33,34), (41,41,26), (44,47,17), (43,55,12)]),
    6: ([(-45,51,32), (-47,55,26), (-47,58,19)],
        [(43,50,32), (41,52,27), (42,57,22), (45,63,18)]),
    8: ([(-51,45,41), (-52,50,32), (-54,55,22), (-56,59,14), (-57,62,8)],
        [(42,48,43), (44,54,35), (44,58,26), (45,61,20), (45,60,11)]),
    9: ([(-46,55,29), (-45,56,19), (-44,58,7), (-41,61,-4)],
        [(36,59,32), (35,61,25), (34,62,14), (32,62,5), (29,64,-9)]),
    11: ([(-38,42,33), (-37,47,26), (-38,50,20), (-37,56,11)],
         [(38,41,33), (35,44,28), (36,46,20), (34,52,11)]),
    12: ([(-25,20,57), (-32,26,48), (-38,33,36), (-44,42,24), (-45,51,15)],
         [(24,22,55), (38,28,43), (41,36,33), (41,41,22), (43,52,13)]),
    14: ([(-39,52,66), (-43,51,58), (-45,53,46), (-45,54,36), (-48,57,23), (-46,59,11), (-42,64,1)],
         [(32,53,66), (36,53,57), (36,52,46), (40,55,36), (38,57,23), (38,62,11), (36,63,0)]),
    15: ([(-34,37,58), (-33,36,51), (-36,38,39), (-41,41,31), (-43,46,24), (-43,53,16), (-41,57,8)],
         [(28,33,62), (31,34,55), (35,38,45), (37,39,35), (41,43,26), (40,50,16), (41,55,8)]),
    16: ([(-34,37,63), (-34,38,52), (-37,42,40), (-39,47,31)],
         [(31,33,66), (33,35,53), (36,41,39), (37,43,28), (37,49,19), (36,53,7)]),
    17: ([], [(43,38,33), (46,42,27), (49,45,21), (52,53,12)]),
    18: ([(-47,41,34), (-48,47,27), (-49,53,20), (-49,57,13)], []),
    19: ([(-40,45,46), (-42,50,39), (-43,53,31), (-46,57,22), (-45,59,11)],
         [(39,46,44), (40,52,37), (40,55,31), (42,57,22), (44,60,13), (43,63,7)]),
    20: ([(-42,47,31), (-42,51,25), (-43,56,20), (-44,60,16), (-44,63,8)],
         [(40,50,31), (41,55,23), (41,59,14), (40,63,7)]),
    22: ([(-30,38,60), (-36,40,54), (-39,45,48), (-39,48,36), (-40,48,30), (-41,52,20), (-39,57,11)],
         [(24,34,57), (34,44,54), (37,45,45), (35,46,36), (38,49,26), (40,54,17), (38,57,8)]),
    23: ([], [(37,40,27), (36,42,19), (36,46,8), (34,47,-3), (33,49,-13)]),
    24: ([(-40,47,41), (-43,50,36), (-43,56,28), (-44,60,19), (-44,63,11)],
         [(38,47,41), (39,51,36), (42,56,30), (43,61,20), (42,63,11)]),
}
# Combed back to a knot. The others fall in front of the ear.
SWEPT = (4, 5, 12, 14, 15, 16, 22)
REACH = 8.
FINE = 12


def _unit(a):
    return a / np.maximum(1.e-9, np.linalg.norm(a, axis=-1, keepdims=True))


def _smooth(values, sigma):
    """Gaussian average along a path sampled at single units."""
    k = np.arange(len(values))
    w = np.exp(-.5*((k[:, None]-k)/sigma)**2)
    return (w @ values) / (w.sum(1)[:, None] if values.ndim > 1 else w.sum(1))


class Seam:
    """One temple, straightened: distance along it and distance into the hair."""

    def __init__(self, i, path, q, rgb):
        path = np.asarray(path, float)
        reach = np.r_[0., np.linalg.norm(np.diff(path, axis=0), axis=1).cumsum()]
        count = int(reach[-1]) + 1
        along = np.linspace(0., reach[-1], count)
        self.line = np.column_stack([np.interp(along, reach, c) for c in path.T])
        self.line = np.vstack((path[:1], _smooth(self.line, 1.6)[1:-1], path[-1:]))
        run = _unit(np.gradient(self.line, axis=0))
        back = np.array([0., 1., .35])
        self.run = run
        self.into = _unit(back - run*(run @ back)[:, None])
        self.i, self.count, self.shift = i, count, np.zeros(count)
        k, depth, off = self.locate(q)
        near = (abs(depth) < REACH) & (off < 6.)
        self.ok = near.sum() > 200
        if not self.ok:
            return
        k, depth, rgb = k[near], depth[near], rgb[near].astype(float)
        self.hair = self._colour(k, rgb, depth > 3.)
        self.skin = self._colour(k, rgb, depth < -3.)
        for _ in range(2):
            axis = self.hair - self.skin
            share = ((rgb-self.skin[k])*axis[k]).sum(1) / np.maximum(60., (axis[k]**2).sum(1))
            # The cut that leaves the least of either colour on the wrong side.
            cuts = np.arange(-5., 5.1, .5)
            cost = np.array([np.bincount(k, np.where(depth > c, 1.-share, share).clip(0., 1.),
                                         count) for c in cuts])
            cost = np.apply_along_axis(_smooth, 1, cost, 1.4)
            self.shift = _smooth(cuts[cost.argmin(0)], 2.2)
            side = depth - self.shift[k]
            within = (side > 1.4) & (share > .5), (side < -2.4) & (share < .4)
            self.hair, self.skin = (self._colour(k, rgb, use) for use in within)
        # Give up where both sides look the same or the hair overhangs.
        fill = np.minimum(*(np.bincount(k[use], minlength=count) for use in within))
        solid = _smooth((fill > max(1., .15*np.median(fill))).astype(float), 1.5) > .5
        contrast = np.linalg.norm(self.hair-self.skin, axis=1) > 16.
        ends = np.minimum(np.arange(count), np.arange(count)[::-1])
        self.trust = _smooth((solid & contrast).astype(float), 1.2) * step(-1., 3., ends)

    def _colour(self, k, rgb, use):
        total = np.column_stack([np.bincount(k[use], rgb[use, c], self.count) for c in range(3)])
        weight = np.bincount(k[use], minlength=self.count).astype(float)
        return _smooth(total, 2.6) / np.maximum(1.e-6, _smooth(weight, 2.6))[:, None]

    def locate(self, q):
        """Nearest step along the seam, depth into the hair, height off it."""
        k = np.empty(len(q), int)
        for a in range(0, len(q), 20000):
            part = q[a:a+20000]
            k[a:a+20000] = ((part[:, None]-self.line)**2).sum(-1).argmin(1)
        away = q - self.line[k]
        depth = (away*self.into[k]).sum(1)
        off = np.linalg.norm(away - depth[:, None]*self.into[k], axis=1)
        return k, depth - self.shift[k], off

    def points(self):
        return self.line + self.into*self.shift[:, None]

    def flow(self, q):
        """Way the fine hairs run, from root to tip."""
        k, _, _ = self.locate(q)
        fall = np.tile([0., .5, -.86], (len(q), 1))
        if self.i in SWEPT:
            aim = _unit(np.array([0., 109., 92.]) - q)
            low = step(20., 6., q[:, 2])[:, None]
            aim = aim*(1.-low) + fall*low
        else:
            aim = fall
        return _unit(aim + .5*self.into[k])

    def strokes(self):
        """Draw fine roots over the straightened seam, 12 pixels to a unit."""
        rng = np.random.default_rng(8821 + 53*self.i + int(self.line[0, 0] > 0.))
        rand = rng.uniform
        ink = np.zeros((int((2.*REACH)*FINE), (self.count+4)*FINE))
        flow = self.flow(self.points())
        lean = (flow*self.run).sum(1) / np.maximum(.35, (flow*self.into).sum(1))
        t = np.linspace(0., 1., 90)
        for at in np.arange(0., self.count, .07):
            at += rand(-.3, .3)
            k = int(np.clip(at, 0, self.count-1))
            # Most roots stay close to the hair and a few stand further out.
            out = .2 + 3.9*rand()**2.8
            slope = lean[k] + rand(-.8, .8)
            depth = -out + (out + rand(1., 2.6))*t
            along = at + slope*(depth-depth.mean()) + rand(-.8, .8)*np.sin(pi*t)
            weight = rand(.25, .8)*step(0., .8, t)*step(1., .85, t)
            x, y = (along+2.)*FINE, (depth+REACH)*FINE
            weight = weight*np.hypot(np.gradient(x), np.gradient(y))
            ok = (x >= 0.) & (x < ink.shape[1]-1) & (y >= 0.) & (y < len(ink)-1)
            x, y, weight = x[ok], y[ok], weight[ok]
            c, r = x.astype(int), y.astype(int)
            for dr in (0, 1):
                for dc in (0, 1):
                    np.add.at(ink, (r+dr, c+dc), weight*(1.-abs(x-c-dc))*(1.-abs(y-r-dr)))
        return 1. - np.exp(-2.3*gaussian_filter(ink, 1.3))

    def paint(self, q, rgb):
        """New colour at each point and the cover of hair pigment."""
        k, depth, off = self.locate(q)
        out, cover = rgb.astype(float).copy(), np.zeros(len(q))
        use = (abs(depth) < REACH) & (off < 6.) & (self.trust[k] > .01)
        k, depth, off, p = k[use], depth[use], off[use], q[use]
        old = out[use]
        hold = self.trust[k] * step(6., 4., off)
        hair, skin = self.hair[k], self.skin[k]
        axis = hair - skin
        share = ((old-skin)*axis).sum(1) / (axis**2).sum(1)
        # The rim differs from the skin a little further out in level or red.
        level = abs(old.mean(1)-skin.mean(1)) / np.maximum(20., skin.mean(1))
        red = (old[:, 0]-old[:, 1]) - (skin[:, 0]-skin[:, 1])
        odd = np.maximum(step(.06, .25, level), step(4., 14., red))
        clean = hold * step(-5.5, -2.5, depth) * step(.6, -.4, depth) * odd
        old += (skin-old) * clean[:, None]
        # A soft shadow of the scalp below the roots, then the roots.
        at = k + ((p-self.line[k])*self.run[k]).sum(1)
        hairs = map_coordinates(self.strokes(), ((depth+REACH)*FINE, (at+2.)*FINE), order=1)
        shade = .5*step(-3.4, .3, depth)**1.5
        full = step(-.6, .7, depth)
        fill = 1. - (1.-.85*hairs*step(-6., -3.5, depth))*(1.-shade)*(1.-full)
        # Deeper in, only what is still skin coloured changes.
        ruddy = (old[:, 0]-old[:, 2]) - (hair[:, 0]-hair[:, 2])
        bare = np.maximum(step(.95, .7, share), step(5., 14., ruddy))
        fill *= hold * np.maximum(bare, step(1., -.4, depth)) * step(7.5, 5.5, depth)
        # Skin shows through single hairs. Pure grey over it would look blue.
        tint = hair + .25*step(1.5, -1., depth)[:, None]*(skin-hair)
        old += (tint-old) * fill[:, None]
        out[use], cover[use] = old, fill
        return out, cover


def seams(i, q, rgb):
    found = [Seam(i, path, q, rgb) for path in PATHS.get(i, ()) if len(path)]
    return [seam for seam in found if seam.ok]


def retouch(i, f, hands, base):
    """Paint the body maps and save the seams that the loose cards start from."""
    from finish import WORK, raster
    path = WORK / f'seam_{i:02d}.npz'
    v = (hands['v'] - f.nose)*1000.
    tri, uv = hands['tri'], hands['uv']
    x, y, z = v[tri].mean(1).T
    near = (y < 80.) & (y > 4.) & (z > -32.) & (z < 80.) & (abs(x) > 14.) & (abs(x) < 70.)
    faces, chart = v[tri[near]], uv[near]
    clouds = {}
    for size in {len(image) for image in base.values()}:
        parts = [(r, c, np.einsum('ijk,ij->ik', faces[j], w))
                 for j, r, c, w in raster(chart*[size, -size] + [-.5, size-.5], size)]
        clouds[size] = [np.concatenate(part) for part in zip(*parts)]
    r, c, q = clouds[len(base['D'])]
    found = seams(i, q, base['D'][r, c, :3])
    rows = []
    for seam in found:
        for tag, image in base.items():
            r, c, q = clouds[len(image)]
            old = image[r, c, :3].astype(float)
            if tag == 'N':
                # Ease the carved step, which catches the light as a bright rim.
                k, depth, off = seam.locate(q)
                ease = .8 * seam.trust[k] * step(4., 1.5, abs(depth)) * step(6., 4., off)
                new = old + ([128., 128., 255.]-old)*ease[:, None]
                image[r, c, :3] = np.rint(new).clip(0, 255)
                continue
            new, cover = seam.paint(q, old)
            if tag == 'MSK':
                new = old + ([0., 0., 240.]-old)*cover[:, None]
            elif tag == 'ORM':
                new = old + (np.column_stack((old[:, 0], np.full(len(old), 148.), old[:, 2]*0.))
                             - old)*cover[:, None]
            image[r, c, :3] = np.rint(new).clip(0, 255)
        points = seam.points()
        rows.append(np.column_stack((points, seam.into, seam.flow(points), seam.hair,
                                     seam.trust)))
    np.savez(path, seams=np.vstack(rows) if rows else np.zeros((0, 13)),
             ends=np.cumsum([len(row) for row in rows]).astype(int))
    return bool(found)


def guard(i, v):
    """Per-vertex cover of the seams, which the portrait must leave alone."""
    cover = np.zeros(len(v))
    for path in PATHS.get(i, ()):
        for a, b in zip(path[:-1], path[1:]):
            a, b = np.asarray(a, float), np.asarray(b, float)
            t = ((v-a) @ (b-a) / ((b-a) @ (b-a))).clip(0., 1.)
            gap = np.linalg.norm(v - a - t[:, None]*(b-a), axis=1)
            cover = np.maximum(cover, step(12., 7., gap))
    return cover
