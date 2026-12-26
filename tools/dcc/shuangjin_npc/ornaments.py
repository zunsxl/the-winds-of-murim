"""Small head ornaments modelled in place of the ones that had melted.

They join the Equipment mesh, use materials it already has, and follow
the head bone rigidly. Units are thousandths of fitted height from the nose.
"""
from math import cos, pi, sin

import numpy as np
from mathutils import Vector


def _place(fit, model, start):
    """Take everything added since `start` from nose units to the body."""
    origin = fit.f.nose * fit.h
    for part in model.parts[start:]:
        part.verts = [tuple(origin + np.array(v)*fit.h/1000.) for v in part.verts]


def _lobe(fit, at, side):
    """Outer skin of the lobe, found from the side."""
    unit = fit.h/1000.
    origin = Vector(fit.f.nose * fit.h)
    start = origin + Vector((side*90., at[1], at[2]))*unit
    hit = fit.tree.ray_cast(start, Vector((-side, 0., 0.)), 80.*unit)[0]
    if hit is None:
        return Vector(at)
    return (hit-origin)/unit


def stud_drop(model, p, side, metal, stone, drop):
    """A stud on the lobe with a short drop on a ring below it."""
    x, y, z = p.x + side*.7, p.y, p.z
    model.ellipsoid('Ear stud', metal, (x, y, z), (.9, 1.25, 1.25), 12, 8)
    model.ring('Ear ring', metal, (x+side*.5, y, z-2.0), 1.05, .26, 14, 6, (0., pi/2., 0.))
    top = z - 3.0
    rows = [(.12, 0.), (.5, -.35), (.8, -drop*.45), (1.15, -drop*.72), (.95, -drop*.92), (.15, -drop)]
    model.lathe('Ear drop', stone, (x+side*.5, y, top), rows[::-1], 14)


def hoop(model, p, side, metal, radius, wire):
    model.ring('Ear hoop', metal, (p.x + side*.3, p.y, p.z-radius+.7), radius, wire, 24, 8,
               (0., pi/2., 0.))


def comb(model):
    """The weaver's wooden comb: a half-moon back with its teeth in the hair."""
    wood = 'wood:D2A679'
    # It faces front and leans out over the right side, as in the sculpt.
    centre = np.array([-46.5, 111., 109.])
    along = np.array([.94, .06, .33])
    along /= np.linalg.norm(along)
    out = np.array([-.33, -.10, .94])
    out -= along*(out @ along)
    out /= np.linalg.norm(out)
    thick = np.cross(along, out)

    def at(u, h, t):
        return tuple(centre + along*u + out*h + thick*t)

    half, foot = 20., -21.
    rows = []
    for k in range(33):
        s = -1. + k/16.
        u = half*np.sin(s*pi/2.)
        # The inner edge follows the outer one, so the back is even in depth.
        arch = np.cos(s*pi/2.)
        high, low = 2.5 + 16.*arch**.9, -4.5 + 13.*arch**1.2
        w = 2.6 + .9*arch
        rows.append([at(u, low, -.8*w), at(u, low, .8*w), at(u, low+1., w), at(u, high-1.6, w), at(u, high-.5, .72*w),
                     at(u, high, .25*w), at(u, high, -.25*w), at(u, high-.5, -.72*w), at(u, high-1.6, -w), at(u, low+1., -w)])
    model.grid('Comb back', wood, rows, closed=True, caps=True)
    count = 13
    for k in range(count):
        s = -1. + 2.*k/(count-1)
        guard = k in (0, count-1)
        u = s*(half - 1.7)
        # Every tooth starts well inside the back.
        top = -2.5 + 13.*(1.-(u/half)**2)**.6
        r = 1.9 if guard else .88
        w = 2.6 if guard else 1.9
        rows = []
        for h, a, b in ((top, 1.1, 1.05), (.5*(top+foot), 1., .95), (foot+3., .85, .7), (foot, .35, .3)):
            x, y = r*a, w*b
            rows.append([at(u-x, h, -.6*y), at(u-.6*x, h, -y), at(u+.6*x, h, -y), at(u+x, h, -.6*y),
                         at(u+x, h, .6*y), at(u+.6*x, h, y), at(u-.6*x, h, y), at(u-x, h, .6*y)])
        model.grid('Comb tooth', wood, rows[::-1], closed=True, caps=True)


def pins(model):
    """The two plain wooden pins that hold the same knot."""
    wood = 'wood:B8926A'
    for path in ([(-14., 121., 95.), (12., 129.5, 97.5), (30., 134.5, 99.), (49., 137.5, 100.)],
                 [(-16., 116., 96.), (10., 113.5, 97.), (30., 112.5, 97.6), (50., 112., 98.)]):
        model.tube('Hair pin', wood, path, [.55, 1.1, 1.35, 1.6], 10)
        model.ellipsoid('Pin head', wood, path[-1], (1.9, 1.9, 1.9), 12, 8)


def tie(fit, model):
    """Three turns of cord round the neck of the water carrier's topknot."""
    import topknot
    centre, side, up, apex = topknot.frame(fit.i)
    unit = fit.h/1000.
    origin = Vector(fit.f.nose * fit.h)
    for turn, depth in enumerate((-24.6, -22.7, -20.9)):
        path = []
        for k in range(28):
            a = 2.*pi*k/28.
            way = side*cos(a) + up*sin(a)
            start = centre + apex*(depth + .5*sin(a + 2.*turn))
            hit = fit.tree.ray_cast(origin + Vector(start)*unit, Vector(way), 30.*unit)[0]
            if hit is None:
                raise ValueError(f'Open neck under the topknot of {fit.i}')
            path.append(np.array((hit-origin)/unit) + way*.45)
        path = [(path[k-1] + 2.*path[k] + path[(k+1) % 28])/4. for k in range(28)]
        model.tube('Topknot cord', 'cord:6E3B33', [tuple(p) for p in path], 1.05, 7, closed=True)


def build(fit, model):
    i = fit.i
    start = len(model.parts)
    model.anchor('head')
    if i == 12:
        stud_drop(model, _lobe(fit, (-44,66,-7), -1), -1, 'silver:C9CCCB', 'jade:DAD9CF', 8.)
    elif i == 13:
        stud_drop(model, _lobe(fit, (-45,69,1), -1), -1, 'silver:C3C6C2', 'jade:8FB3A0', 9.)
    elif i == 14:
        hoop(model, _lobe(fit, (-53,88,0), -1), -1, 'brass:9A7B45', 3.4, .42)
    elif i == 20:
        tie(fit, model)
    elif i == 18:
        comb(model)
        pins(model)
    _place(fit, model, start)
