"""Keyed goals over time, and a finished clip."""
from dataclasses import dataclass, field, fields

import numpy as np

from body import Pose, Reach

SIDED = ('shrug', 'hands', 'feet', 'roll', 'free', 'knees', 'swing', 'ground')


def ease(s):
    """0 to 1 with no speed or force at either end."""
    s = np.clip(s, 0., 1.)
    return s * s * s * (10. - 15. * s + 6. * s * s)


def weights(times, passing, t, period=None):
    """How much each key counts at a time. A key is a stop unless it is one the movement passes through."""
    n = len(times)
    if n == 1:
        return [(0, 1.)]
    at = lambda k: times[k % n] + (period * (k // n) if period else 0.)
    if period:
        t = times[0] + (t - times[0]) % period
    elif t <= times[0]:
        return [(0, 1.)]
    elif t >= times[-1]:
        return [(n - 1, 1.)]
    k = max(j for j in range(n) if times[j] <= t + 1e-12)
    last = k + 1 >= n
    if last and not period:
        return [(k, 1.)]
    a, b = at(k), at(k + 1)
    h, s = b - a, (t - a) / (b - a)
    out = {}
    if not passing[k % n] and not passing[(k + 1) % n]:
        e = ease(s)
        out = {k: 1. - e, k + 1: e}
    else:
        h00, h10, h01, h11 = 2 * s**3 - 3 * s**2 + 1, s**3 - 2 * s**2 + s, -2 * s**3 + 3 * s**2, s**3 - s**2
        out = {k: h00, k + 1: h01}
        for j, basis in ((k, h10), (k + 1, h11)):
            if passing[j % n] and (period or 0 < j < n - 1):
                slope = basis * h / (at(j + 1) - at(j - 1))
                out[j + 1], out[j - 1] = out.get(j + 1, 0.) + slope, out.get(j - 1, 0.) - slope
    mixed = {}
    for j, w in out.items():
        mixed[j % n] = mixed.get(j % n, 0.) + w
    return [(j, w) for j, w in mixed.items() if abs(w) > 1e-9]


class Track:
    """Poses by keys: Track().at(0., hips=(0, 0, 0)).at(.5, hands_l=Reach(...), back=(20, 0, 0)).

    A key names only what it sets. Sided goals end in _l or _r. Several goals keep their own keys, so the hips can lead
    the hands. through=True marks a place that the movement passes without stopping.
    """

    def __init__(self, period=None):
        self.period, self.rows = period, {}

    def at(self, t, through=False, **goals):
        for name, value in goals.items():
            self.rows.setdefault(name, []).append((t, through, value))
        return self

    def pose(self, t):
        out = Pose()
        for name, rows in self.rows.items():
            rows = sorted(rows, key=lambda r: r[0])
            shares = weights([r[0] for r in rows], [r[1] for r in rows], t, self.period)
            values = [(w, rows[k][2]) for k, w in shares]
            stem, _, side = name.rpartition('_')
            if stem == 'hands':
                mixed = []
                for w, v in values:
                    mixed += [(w, v)] if isinstance(v, Reach) else [(w * k, r) for k, r in v]
                value = mixed
            elif stem == 'knees':
                value = tuple(np.sum([w * np.array(v, 'd') for w, v in values], axis=0))
            elif name == 'lay':
                value = (sum(w * v[0] for w, v in values), sum(w * v[1] for w, v in values),
                         tuple(np.sum([w * np.array(v[2], 'd') for w, v in values], axis=0)))
            elif stem in ('free', 'ground') or name == 'square':
                value = float(sum(w * v for w, v in values))
            else:
                value = tuple(np.sum([w * np.array(v, 'd') for w, v in values], axis=0))
            if stem in SIDED:
                getattr(out, stem)[side] = value
            else:
                setattr(out, name, value)
        return out


@dataclass
class Clip:
    """A finished move. pose(t) gives the goals at 0 <= t <= 1 of the clip."""
    name: str
    frames: int                 # intervals. A loop's last frame repeats the first
    pose: object
    loop: bool = False
    kind: str = 'Once'
    cycle: float = 0.           # metres of ground per loop of a gait
    plant: dict = field(default_factory=lambda: {'l': [(0., 1.)], 'r': [(0., 1.)]})
    aside: object = False       # own load and tools are off the body: True, or the share of the clip (from, to) in which they are
    carry: dict = field(default_factory=dict)       # spare joint: thing
    things: object = None       # things(body, t) -> {spare joint: (4, 4) motion or frame}
    after: object = None        # after(body, t) for a last correction on the solved rig

    def solve(self, body, k):
        t = k / self.frames
        if getattr(body, 'playing', None) != (id(self), k - 1):
            body.rolls = {}
        body.playing = id(self), k
        rig = body.solve(self.pose(t % 1. if self.loop else t))
        if self.after:
            self.after(body, t)
        for joint, m in (self.things(body, t) if self.things else {}).items():
            carried(rig, joint, m)
        return rig

    def off(self, t):
        """Whether own load and tools are off the body at a time."""
        return self.aside if isinstance(self.aside, bool) else self.aside[0] <= t <= self.aside[1]

    def count(self):
        return self.frames + 1


def carried(rig, joint, m):
    """Give a spare joint the motion m from the bind pose, whatever its parents do. ik_hand_gun goes before the hands below it."""
    i = rig.ids[joint]
    up = rig.world()[rig.parent[i]]
    local = np.linalg.inv(up) @ m
    rig.set(joint, local[:3, :3], local[:3, :3] @ rig.head[i] + local[:3, 3] - rig.head[i])


def frame_motion(rig, joint, r, at):
    """The motion that brings a thing with its own origin to a place: turned by r, its origin at `at`."""
    m = np.eye(4)
    m[:3, :3], m[:3, 3] = r, np.asarray(at, 'd') - r @ rig.at(joint)
    return m
