"""Working door leaves. Origin at the hinge jamb on the floor, leaf along +x, same design on both faces (AMurimDoorActor turns
the second leaf of a pair by 180 degrees). Sliding leaves: origin at the bottom centre."""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.arch import joinery as jn
from tools.shuangjin.arch.geo import Fast

H = 2.50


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
    for i in range(n):
        a, b = .006 + (w - .012) * i / n, .006 + (w - .012) * (i + 1) / n
        ids = m.box(((a + b) / 2, 0, .012 + (H - .012) / 2), (b - a - .004, .042 + m.rng.uniform(-.003, .003), H - .012 - m.rng.uniform(0, .006)), mat, 0, .006,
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


def latticed(name, w, pattern, slide=False, skirt=.92):
    m = Fast(name)
    x = 0.0 if slide else w / 2
    jn.lattice(m, x, 0, .012, w - .012, H - .012, 0, pattern, True, skirt, frame=.075, thick=.055,
               color=(.18, .15, 0, .7), retainers=name == "SM_Door_Slide_120")
    m.box((x, 0, 1.12), (w - .16, .05, .06), "Timber_Dark", 0, .006, (.2, .3, 0, .7))
    if slide:
        for s in (-1, 1):
            m.box((x + (w / 2 - .11), s * .029, 1.08), (.05, .012, .20), "Iron", 0, .004, (.1, .6, 0, .7))
    else:
        _ring(m, w - .045, 1.05)
        _hinges(m, w)
    m.paint(lambda p, c: c + np.stack([.35 * np.exp(-p[:, 2] / .22), .3 * np.exp(-((p[:, 2] - 1.05) / .3) ** 2), 0 * p[:, 0], 0 * p[:, 0]], 1))
    m.hull_box((x, 0, H / 2), (w - .01, .07, H))
    return m


def leaves():
    out = [plank(f"SM_Door_Plank_{c}", c / 100) for c in (80, 90, 100, 160)]
    out += [plank(f"SM_Door_Shutter_{c}", c / 100, "Timber_Dark") for c in (80, 90, 100)]
    out += [plank(f"SM_Door_Gate_{c}", c / 100, "Timber_Dark", True) for c in (120, 150)]
    out += [latticed(f"SM_Door_Lattice_{c}", c / 100, p) for c, p in ((80, "grid"), (90, "steps"), (100, "steps"), (120, "steps"))]
    out += [latticed(f"SM_Door_Slide_{c}", c / 100, p, True) for c, p in ((120, "steps"), (160, "grid"), (240, "steps"))]
    return out
