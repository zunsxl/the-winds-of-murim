"""How deep the arms with their sleeves stand in the trunk and its clothes, and gear of the body in a sleeve. For check.py. Numbers only.

Trunk and arm count as round things: how far they reach from their own middle line, by height and direction. That also
judges open sheets of cloth, where nobody can say what is inside. The hand solver looks at fingers only, so an elbow in
the waist went unseen until 27 December 2026.

Clothes that lie over the arms, such as a cape, are no trunk. cast/<NN>/rig.json names them: "over_arms": ["Straw cape"].
"""
import numpy as np

import rig_gear
import rig_weights as weights

WAYS, STEP = 60, .012
TOUCH = .006                                # metres of cloth on cloth that never count
NEAR_BONE = .1                          # metres from the bones of an arm within which skin belongs to it
FINGERS = ('hand', 'thumb', 'index', 'middle', 'ring', 'pinky')
TRUNK = ('pelvis', 'spine', 'thigh', 'aux_tasset', 'aux_skirt', 'aux_coat')


class Round:
    """The outline of points round a line of joints."""

    def __init__(self, points, line):
        self.line, self.seg = line, np.diff(line, axis=0)
        self.long = np.linalg.norm(self.seg, axis=1)
        self.run = np.r_[0., np.cumsum(self.long)]
        way = self.seg.sum(axis=0) / np.linalg.norm(self.seg.sum(axis=0))
        a = np.cross(way, (0., 0., 1.) if abs(way[2]) < .9 else (0., 1., 0.))
        self.a = a / np.linalg.norm(a)
        self.b = np.cross(way, self.a)
        r, s, w = self.place(points)
        on = np.flatnonzero((s >= 0.) & (s <= self.run[-1]))
        on = on[np.argsort(r[on])]
        shape = int(self.run[-1] / STEP) + 1, WAYS
        self.reach, self.who = np.zeros(shape), np.full(shape, -1)
        at = np.floor(s[on] / STEP).astype(int), w[on]
        self.reach[at], self.who[at] = r[on], on

    def place(self, p):
        """Distance from the line, metres along it, and direction as a number."""
        r, s, q = np.full(len(p), np.inf), np.zeros(len(p)), np.zeros((len(p), 3))
        for k, (seg, long) in enumerate(zip(self.seg, self.long)):
            t = np.clip((p - self.line[k]) @ seg / long ** 2, -9. if k == 0 else 0., 9. if k == len(self.seg) - 1 else 1.)
            d = p - self.line[k] - t[:, None] * seg
            far = np.linalg.norm(d, axis=1)
            near = far < r
            r[near], s[near], q[near] = far[near], self.run[k] + t[near] * long, d[near]
        return r, s, (np.arctan2(q @ self.b, q @ self.a) / (2. * np.pi) * WAYS).astype(int) % WAYS

    def depth(self, p):
        """How deep points stand in the outline (outside is negative), whose point reaches out there, and the share of the way."""
        r, s, w = self.place(p)
        k = np.clip(np.floor(s / STEP).astype(int), 0, len(self.reach) - 1)
        return np.where((s > 0.) & (s < self.run[-1]), self.reach[k, w] - r, -1.), self.who[k, w], s / self.run[-1]


def near_bones(dots, line):
    """The dots within NEAR_BONE of a line of joints."""
    if not len(dots):
        return dots
    far = [np.linalg.norm(dots - a - np.clip((dots - a) @ (b - a) / ((b - a) @ (b - a)), 0., 1.)[:, None] * (b - a), axis=1)
           for a, b in zip(line, line[1:])]
    return dots[np.min(far, axis=0) < NEAR_BONE]


def deepest(deep, who, label, rows):
    """Share in percent, deepest place in mm and the name of the cloth there, for some rows of an arm."""
    k = np.flatnonzero(rows)[np.argmax(deep[rows])]
    return {'percent': round(100. * float((deep[rows] > TOUCH).mean()), 1), 'mm': round(1000. * max(0., float(deep[k])), 1),
            'in': str(label[who[k]]) if deep[k] > TOUCH else ''}


def in_sleeve(x, gear, sections):
    """How many mm gear stands in the sleeve, or None. sections: rows of the arm x with the two joints they lie between."""
    most = -99.
    for rows, line in sections:
        if rows.sum() > 50:
            d, _, u = Round(x[rows], np.array(line)).depth(gear)
            near = (u > .03) & (u < .97)
            most = max(most, float(d[near].max()) if near.any() else -99.)
    return round(1000. * most, 1) if most > -.5 else None


def measure(rig, parts, m, over=()):
    """{"l": {...}, "r": {...}} for one pose m: share in percent and deepest place in mm for elbow, forearm and hand, with the
    name of the cloth there, and mm of gear in the sleeve. Negative gear_mm is the way that is left between them."""
    names = np.array(rig.names)
    at = lambda n: m[rig.ids[n]][:3, :3] @ rig.at(n) + m[rig.ids[n]][:3, 3]
    of = lambda part, take: np.where(take[part.ids], part.w, 0.).sum(axis=1)
    core = np.array([n.startswith(TRUNK) for n in names])
    limb = {t: np.array([n.startswith(('upperarm', 'lowerarm', *FINGERS)) and n.endswith('_' + t) or n.startswith('aux_') and 'sleeve' in n and f'_{t}' in n
                         for n in names]) for t in 'lr'}
    trunk, label, arms = [], [], {'l': [], 'r': []}
    for part in parts:
        if part.name not in ('Body', 'Garments'):
            continue
        dots, own = rig_gear.cover(part.posed(m), part.tri, .008)
        piece = weights.names_of(part)
        mine = (of(part, core) > .8) & ~np.isin(piece, over)
        trunk.append(dots[mine[own]])
        label.append(piece[own][mine[own]])
        for t in 'lr':
            its = dots[((of(part, limb[t]) > .8) & ~np.isin(piece, over))[own]]
            if part.name == 'Body':
                # The old sculpt has wide sleeves that hang away from the arm, hidden under the new clothes. Only the arm itself counts.
                its = near_bones(its, [at(n + t) for n in ('upperarm_', 'lowerarm_', 'hand_', 'middle_01_', 'middle_03_')])
            arms[t].append(its)
    trunk, label = np.concatenate(trunk), np.concatenate(label)
    spine = np.array([at(n) for n in ('pelvis', 'spine_01', 'spine_02', 'spine_03', 'spine_04')])
    body = Round(trunk, np.r_[[spine[0] - (0., 0., .35)], spine])
    gear = next((p for p in parts if p.name == 'Equipment' and len(p.v)), None)
    if gear is not None:
        dots, own = rig_gear.cover(gear.posed(m), gear.tri, .005)
        # What a hand holds or a forearm carries, such as a basket, is not gear of the body.
        gear = dots[(of(gear, np.array([n.startswith((*FINGERS, 'lowerarm', 'upperarm')) for n in names])) < .5)[own]]
    out = {}
    for t in 'lr':
        x = np.concatenate(arms[t])
        s, e, h = (at(n + t) for n in ('upperarm_', 'lowerarm_', 'hand_'))
        up, low = (x - s) @ (e - s) / ((e - s) @ (e - s)), (x - e) @ (h - e) / ((h - e) @ (h - e))
        away = lambda p, a, b, k: np.linalg.norm(p - a - np.clip(k, 0., 1.)[:, None] * (b - a), axis=1)
        fore = away(x, e, h, low) < away(x, s, e, up)
        deep, who, _ = body.depth(x)
        row = out[t] = {}
        for name, rows in (('elbow', ~fore & (up > .55)), ('forearm', fore & (low <= 1.)), ('hand', fore & (low > 1.))):
            if rows.any():
                row[name] = deepest(deep, who, label, rows)
        if gear is not None and len(gear):
            row['gear_mm'] = in_sleeve(x, gear, ((~fore, (s, e)), (fore & (low <= 1.), (e, h))))
    return out
