"""Working door leaves. Origin at the hinge jamb on the floor, leaf along +x, same design on both faces (AMurimDoorActor turns
the second leaf of a pair by 180 degrees). Sliding leaves: origin at the bottom centre, nominal opening width in the name. They are
wider and taller than the opening, so a closed leaf laps both jambs and the lintel. A leaf that slides towards +x is the _L mesh."""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.arch import joinery as jn
from tools.shuangjin.arch.geo import Fast

H = 2.50
SLIDE_H = 2.58      # laps lintels whose undersides stand at 2.52 to 2.54 m
LIT = (.4, 0.0)      # paper of a door: lived in, the same on both leaves and in every light
LAP = .035          # cover over a jamb on each side


def _ring(m, x, z):
    for s in (-1, 1):
        m.cylinder((x, s * .030, z), (x, s * .044, z), .045, .040, 10, "Iron", color=(.2, .5, 0, .6))
        t = np.linspace(0, 2 * math.pi, 13)
        m.sweep([(-.006, -.006), (.006, -.006), (.006, .006), (-.006, .006)], np.stack([x + np.sin(t) * .048, np.full(13, s * .052), z - .045 - np.cos(t) * .048 + .0], 1),
                "Iron", caps=False, color=(.1, .8, 0, .6), up=(0, 1, 0))


def _hinges(m, w):
    for z in (.32, H - .32):
        m.cylinder((.012, 0, z - .09), (.012, 0, z + .09), .02, n=8, mat="Iron", color=(.4, .3, 0, .6))


def plank(name, w, mat="Timber_Worn", gate=False):
    m = Fast(name)
    n = max(4, round(w / .17))
    m.box((w / 2, 0, .012 + (H - .012) / 2), (w - .024, .028, H - .03), jn.JOINT, 0, 0, (jn.SOOT, 0, 0, .6))      # no light passes between the planks
    for i in range(n):
        a, b = .006 + (w - .012) * i / n, .006 + (w - .012) * (i + 1) / n
        ids = m.box(((a + b) / 2, 0, .012 + (H - .012) / 2), (b - a - .0015, .042 + m.rng.uniform(-.003, .003), H - .012 - m.rng.uniform(0, .006)), mat, 0, .003,
                    (.2 + .2 * m.rng.random(), .12 + .2 * m.rng.random(), 0, .6))
    for z in ((.30, 1.18, H - .30) if not gate else (.28, .95, 1.62, H - .28)):
        for s in (-1, 1):
            m.box((w / 2, s * .030, z), (w - .05, .024, .115), "Timber_Dark", 0, .008, (.2, .25, 0, .6))
            for i in range(n):
                x = .006 + (w - .012) * (i + .5) / n
                r = .016 if gate else .010
                m.lathe([(r, 0), (r * .8, r * .5), (0.001, r * .8)], (0, 0, 0), "Iron", 6, (.2, .4, 0, .6))
                v = m.v[-1]
                m.v[-1] = np.stack([v[:, 0] + x, s * (.042 + v[:, 2]), -s * v[:, 1] + z], 1)
    _ring(m, w - .12, 1.12)
    _hinges(m, w)
    m.paint(lambda p, c: c + np.stack([.35 * np.exp(-p[:, 2] / .25), .35 * np.exp(-((p[:, 2] - 1.1) / .3) ** 2) * (p[:, 0] > w * .6), 0 * p[:, 0], 0 * p[:, 0]], 1))
    m.hull_box((w / 2, 0, H / 2), (w - .01, .07, H))
    return m


def latticed(name, w, pattern, skirt=.92):
    m = Fast(name)
    jn.lattice(m, w / 2, 0, .012, w - .012, H - .012, 0, pattern, True, skirt, frame=.075, thick=.055, color=(.18, .15, 0, .7), retainers=True, sheet_tone=LIT)
    m.box((w / 2, 0, 1.12), (w - .16, .05, .06), "Timber_Dark", 0, .006, (.2, .3, 0, .7))
    _ring(m, w - .045, 1.05)
    _hinges(m, w)
    return _handled(m, w / 2, w - .01, H)


def _handled(m, x, w, h):
    """Hand and foot wear shared by the papered leaves, and the collision slab."""
    m.paint(lambda p, c: c + np.stack([.35 * np.exp(-p[:, 2] / .22), .3 * np.exp(-((p[:, 2] - 1.05) / .3) ** 2), 0 * p[:, 0], 0 * p[:, 0]], 1))
    m.hull_box((x, 0, h / 2), (w, .07, h))
    return m


def sliding(name, w, pattern, pull=1):
    """A single sliding leaf over an opening w wide. pull: the stile that carries the handles, +1 or -1 along x. It is always the edge
    that leads when the leaf closes."""
    m = Fast(name)
    wide = w + 2 * LAP
    jn.lattice(m, 0, 0, .012, wide, SLIDE_H - .012, 0, pattern, True, .92, frame=.075, thick=.055, color=(.18, .15, 0, .7), retainers=True, sheet_tone=LIT)
    m.box((0, 0, 1.12), (wide - .148, .05, .06), "Timber_Dark", 0, .006, (.2, .3, 0, .7))
    _handles(m, pull * (wide / 2 - .0375))
    return _handled(m, 0, wide, SLIDE_H)


def meeting(name, w, pull=1, kick=.38, lock=1.10, stile=.093):
    """One of two leaves that meet in the middle of an opening 2w wide. Only the outer stile laps a jamb. The +1 leaf carries the cover
    strip over the meeting line. The kickboard is low, so that paper stands behind the legs of someone leaving the Martial Hall."""
    m = Fast(name)
    wide, tone = w + LAP - .001, (.18, .15, 0, .7)
    # Two lights with a deep lock rail between them. The stiles are as wide as the stepped pattern needs for its rungs to close.
    for z0, z1, pattern, skirt in ((.012, lock, "grid", kick), (lock, SLIDE_H, "steps", 0)):
        jn.lattice(m, 0, 0, z0, wide, z1 - z0, 0, pattern, True, skirt, frame=stile, thick=.055, color=tone, retainers=True, sheet_tone=LIT)
    m.box((0, 0, lock), (wide - 2 * stile + .02, .054, .05), "Timber_Dark", 0, .004, tone)      # tongue over the joint in the lock rail
    _handles(m, pull * (wide / 2 - stile / 2), lock)
    if pull > 0:       # on the outer face, beside the partner's handles and no deeper
        m.box((wide / 2, -.0310, SLIDE_H / 2 + .006), (.024, .0068, SLIDE_H - .024), "Timber_Dark", 0, .002, tone)
    return _handled(m, 0, wide, SLIDE_H)


def _handles(m, x, z=1.08):
    for s in (-1, 1):
        m.box((x, s * .029, z), (.05, .012, .20), "Iron", 0, .004, (.1, .6, 0, .7))


def leaves():
    out = [plank(f"SM_Door_Plank_{c}", c / 100) for c in (80, 90, 100, 160)]
    out += [plank(f"SM_Door_Shutter_{c}", c / 100, "Timber_Dark") for c in (80, 90, 100)]
    out += [plank(f"SM_Door_Gate_{c}", c / 100, "Timber_Dark", True) for c in (120, 150)]
    out += [latticed(f"SM_Door_Lattice_{c}", c / 100, p) for c, p in ((80, "grid"), (90, "steps"), (100, "steps"), (120, "steps"))]
    for tail, pull in (("", 1), ("_L", -1)):
        out += [meeting(f"SM_Door_Slide_120{tail}", 1.2, pull), sliding(f"SM_Door_Slide_160{tail}", 1.6, "grid", pull)]
    out.append(sliding("SM_Door_Slide_240", 2.4, "steps"))
    return out
