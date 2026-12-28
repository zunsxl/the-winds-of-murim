"""A tea chest on the tackle of the North sling shed (D1-02), built into that one shell.

Coordinates are those of the house builder: the open front faces -y, the paving is 0. The load hangs in the line of the front
beam, where daylight still reaches it, and its underside stays above the reach of anyone walking below.
"""
from __future__ import annotations

import numpy as np

from tools.shuangjin.arch.joinery import DARK, WORN

PALE, IRON, ROPE = "Timber_Pale", "Iron", "Rope"
CLEAR = 2.42  # underside of the load
CHEST = np.array([.84, .56, .54])
TURN = np.radians(24)  # a hanging load never hangs square
DRY, SCUFFED, OLD, METAL, LINE = (.06, .34, 0, 1), (.12, .62, 0, 1), (.30, .16, 0, 1), (.12, .5, 0, 1), (.16, .2, 0, 1)


def _line(m, points, r=.013, n=6):
    for a, b in zip(points, points[1:]):
        m.cylinder(a, b, r, r, n, ROPE, color=LINE)


def _block(m, at, up):
    """A pulley block: two cheeks, the sheave between them and a strop to its bearing."""
    x, y, z = at
    for s in (-1, 1):
        m.box((x, y + s * .036, z), (.120, .020, .180), WORN, 0, .007, SCUFFED)
    m.cylinder((x, y - .022, z), (x, y + .022, z), .066, .066, 14, DARK, color=OLD)
    m.cylinder((x, y - .054, z), (x, y + .054, z), .014, .014, 8, IRON, color=METAL)
    m.cylinder((x, y, z + up * .07), (x, y, z + up * .17), .012, .012, 7, IRON, color=METAL)


def build(m, x, y, beam, post):
    """x along the front, y on the beam line, beam: its underside, post: the x of the post that takes the fall."""
    c, s = np.cos(TURN), np.sin(TURN)
    turned = np.degrees(TURN)
    at = lambda u, v, z: (x + c * u - s * v, y + s * u + c * v, z)
    w, d, h = CHEST
    mid, top = CLEAR + h / 2, CLEAR + h
    m.box((x, y, mid), (w - .03, d - .03, h - .02), PALE, turned, .004, DRY)
    for z in (CLEAR + .035, top - .035):  # battens nailed round head and foot
        for v in (-1, 1):
            m.box(at(0, v * (d / 2 - .009), z), (w, .022, .068), PALE, turned, .004, SCUFFED)
            m.box(at(v * (w / 2 - .009), 0, z), (.022, d - .04, .068), PALE, turned, .004, SCUFFED)
    for u in (-1, 1):
        for v in (-1, 1):
            m.box(at(u * (w / 2 - .036), v * (d / 2 - .004), mid), (.062, .022, h - .13), PALE, turned, .004, DRY)
    hook = np.array([x, y, top + .46])
    for u in (-.235, .235):  # two turns of the sling, drawn together at the hook
        e = .014
        ring = [at(u, -d / 2 - e, top + .004), at(u, -d / 2 - e, CLEAR - e), at(u, d / 2 + e, CLEAR - e), at(u, d / 2 + e, top + .004)]
        _line(m, [tuple(hook), *ring, tuple(hook)], .016)
    m.cylinder(tuple(hook + (0, 0, -.045)), tuple(hook + (0, 0, .055)), .034, .026, 8, ROPE, color=LINE)
    a = np.linspace(-.6 * np.pi, .75 * np.pi, 8)
    bend = [(x + .045 * np.cos(t), y, hook[2] + .055 + .045 * np.sin(t)) for t in a]
    for p, q in zip(bend, bend[1:]):
        m.cylinder(p, q, .012, .012, 7, IRON, color=METAL)
    low, high = hook[2] + .27, beam - .24
    _block(m, (x, y, low), -1)
    _block(m, (x, y, high), 1)
    m.box((x, y, beam + .02), (.11, .37, .034), IRON, 0, .004, METAL)  # strap under the beam
    for k, (u, v) in enumerate(((-.062, 0), (.062, 0), (.0, .012))):
        _line(m, [(x + u, y + v, low), (x + u * .9, y + v, high)], .011)
    side = 1 if x > post else -1
    cleat = np.array([post + side * .165, y, 1.32])
    _line(m, [(x - side * .064, y, high), tuple(cleat + (side * .035, 0, .05))], .012)
    m.box(tuple(cleat - (side * .012, 0, 0)), (.05, .05, .09), WORN, 0, .006, SCUFFED)
    m.box(tuple(cleat + (side * .028, 0, 0)), (.034, .042, .27), WORN, 0, .010, SCUFFED)
    for z in (-.055, -.02, .02, .055):  # made fast, with the spare rope hung on it
        m.box(tuple(cleat + (side * .028, 0, z)), (.066, .074, .022), ROPE, 0, .006, LINE)
    t = np.linspace(0, 2 * np.pi, 15)
    for k in range(3):
        coil = [(cleat[0] + side * (.052 + .012 * k), y + (.085 + .010 * k) * np.sin(q), cleat[2] - .20 - .02 * k + (.225 + .02 * k) * np.cos(q)) for q in t]
        _line(m, coil, .010, 5)
