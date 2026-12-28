"""Working door leaves. Origin at the hinge jamb on the floor, leaf along +x, same design on both faces (AMurimDoorActor turns
the second leaf of a pair by 180 degrees). Sliding leaves: origin at the bottom centre, nominal opening width in the name. They are
wider and taller than the opening, so a closed leaf laps both jambs and the lintel. A leaf that slides towards +x is the _L mesh."""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.arch import joinery as jn
from tools.shuangjin.arch.geo import Fast, plate

H = 2.50
SLIDE_H = 2.58      # laps lintels whose undersides stand at 2.52 to 2.54 m
LIT = (.4, 0.0)      # paper of a door: lived in, the same on both leaves and in every light
LAP = .035          # cover over a jamb on each side


def _backplate(m, x, z, depth, side, half_width, height, dry):
    """Wrought plate with clipped shoulders and two pinned ears, let into the stile."""
    edge = np.array([[.35, 1], [.72, .86], [.72, .67], [1, .5],
                     [1, -.42], [.67, -.62], [.67, -.84], [.30, -1]])
    outline = np.vstack((edge, edge[::-1] * [-1, 1])) * [half_width, height / 2]
    frame = [[-side, 0, 0], [0, 0, side], [0, 1, 0]]
    plate(m, outline, .008, frame, (x, side * (depth - .004), z),
          "Iron", .0018, (.47, .12, 0, dry))
    for end in (-1, 1):
        p = z + end * height * .385
        m.cylinder((x, side * (depth - .002), p), (x, side * (depth + .004), p),
                   .008, .005, 6, "Iron", color=(.18, .35, 0, dry))


def _ring(m, x, z, *, stile=False, gate=False):
    """A ring clears the meeting line even when the opposite leaf is turned through 180 degrees."""
    radius = .031 if stile else (.055 if gate else .047)
    depth = .031 if stile else .025
    width = .029 if stile else (.074 if gate else .060)
    t = np.linspace(0, 2 * math.pi, 17)
    wire = [(-.003, -.006), (.003, -.006), (.006, 0), (.003, .006), (-.003, .006), (-.006, 0)]
    for s in (-1, 1):
        _backplate(m, x, z - .035, depth, s, width, .204, .6)
        boss = min(.040, width * .68)
        m.cylinder((x, s * (depth - .002), z), (x, s * .036, z),
                   boss, boss * .88, 10, "Iron", color=(.32, .29, 0, .6))
        m.cylinder((x, s * .035, z), (x, s * .042, z),
                   boss * .73, boss * .56, 8, "Iron", color=(.23, .46, 0, .6))
        # The folded tongue grips the top of the ring. Only the lower bow is polished by the hand.
        m.box((x, s * .048, z), (.023, .019, .026), "Iron", 0, .004, (.26, .36, 0, .6))
        # The mitred ends meet inside the tongue.
        bow = np.stack([x + np.sin(t) * radius, np.full(len(t), s * .052), z - (1 - np.cos(t)) * .053], 1)
        m.sweep(wire, bow, "Iron", caps=False, color=(.1, .7, 0, .6), up=(0, 1, 0))
        m.c[-1][:, 1] = np.repeat(.22 + .57 * np.maximum(-np.cos(t), 0), len(wire))


def _board(m, a, b, mat, width):
    """Canted arrises and intermediate cuts so grime at the toe and wear at hand height stay local."""
    thickness = .042 + m.rng.uniform(-.003, .003)
    trim = m.rng.uniform(0, .003)
    tone = (.2 + .2 * m.rng.random(), .12 + .2 * m.rng.random(), 0, .6)
    # Only the planks around the ring need cuts for hand polish.
    hand = (.82, 1.08, 1.38) if b > width - .32 else ()
    stops = (.012 + trim, .20, .49, *hand, H - trim)
    # One UV offset per board, as on the original bevelled blank. Keep neighbouring planks unchanged.
    jn.upright(m, ((a + b) / 2, 0, 0), b - a - .0015, thickness, stops, mat, tone)
    x, _, z = m.v[-1].T
    rub = np.exp(-((x - width + .12) / .16) ** 2 - ((z - 1.07) / .24) ** 2)
    m.c[-1][:, 0] += .46 * np.exp(-z / .19) - .16 * rub
    m.c[-1][:, 1] += .58 * rub + .27 * np.exp(-((z - .22) / .14) ** 2) * (x > width * .4)


def _hinges(m, w):
    for z in (.32, H - .32):
        m.cylinder((.012, 0, z - .09), (.012, 0, z + .09), .02, n=8, mat="Iron", color=(.4, .3, 0, .6))


def _strap(m, w, n, gate):
    """Split-shouldered straps under the first two nail heads of the outer battens."""
    pitch = (w - .012) / n
    edge = [(0, .038), (.40, .038), (.49, .027), (1.03, .014),
            (1.26, .033), (1.48, .033), (1.68, .011)]
    path = np.array(edge + [(x, -z) for x, z in reversed(edge)])
    path *= [pitch, 1.18 if gate else .94]
    for s in (-1, 1):
        axes = [[0, 1, 0], [0, 0, s], [s, 0, 0]]
        for h in ((.28, H - .28) if gate else (.30, H - .30)):
            plate(m, path[:, ::-1] * [s, 1], .006, axes, (.035, s * .043, h), "Iron", .0018 if gate else 0, (.40, .16, 0, .6))


def plank(name, w, mat="Timber_Worn", gate=False):
    m = Fast(name)
    n = max(4, round(w / .17))
    m.box((w / 2, 0, .012 + (H - .012) / 2), (w - .024, .028, H - .03), jn.JOINT, 0, 0, (jn.SOOT, 0, 0, .6))      # no light passes between the planks
    for i in range(n):
        a, b = .006 + (w - .012) * i / n, .006 + (w - .012) * (i + 1) / n
        _board(m, a, b, mat, w)
    for z in ((.30, 1.18, H - .30) if not gate else (.28, .95, 1.62, H - .28)):
        for s in (-1, 1):
            m.box((w / 2, s * .030, z), (w - .05, .024, .115), "Timber_Dark", 0, .008, (.2, .25, 0, .6))
            for i in range(n):
                x = .006 + (w - .012) * (i + .5) / n
                r = .016 if gate else .010
                m.lathe([(r, 0), (r * .8, r * .5), (0.001, r * .8)], (0, 0, 0), "Iron", 6, (.2, .4, 0, .6))
                v = m.v[-1]
                m.v[-1] = np.stack([v[:, 0] + x, s * (.042 + v[:, 2]), -s * v[:, 1] + z], 1)
    _ring(m, w - .12, 1.19 if gate else 1.045, gate=gate)
    _hinges(m, w)
    _strap(m, w, n, gate)
    m.hull_box((w / 2, 0, H / 2), (w - .01, .07, H))
    return m


def latticed(name, w, pattern, skirt=.92):
    m = Fast(name)
    jn.lattice(m, w / 2, 0, .012, w - .012, H - .012, 0, pattern, True, skirt, frame=.075, thick=.055, color=(.18, .15, 0, .7), retainers=True, sheet_tone=LIT, grip=1)
    m.box((w / 2, 0, 1.12), (w - .16, .05, .06), "Timber_Dark", 0, .006, (.2, .3, 0, .7))
    _ring(m, w - .045, 1.05, stile=True)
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
    jn.lattice(m, 0, 0, .012, wide, SLIDE_H - .012, 0, pattern, True, .92, frame=.075, thick=.055, color=(.18, .15, 0, .7), retainers=True, sheet_tone=LIT, grip=pull)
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
        jn.lattice(m, 0, 0, z0, wide, z1 - z0, 0, pattern, True, skirt, frame=stile, thick=.055, color=tone, retainers=True, sheet_tone=LIT, grip=pull)
    m.box((0, 0, lock), (wide - 2 * stile + .02, .054, .05), "Timber_Dark", 0, .004, tone)      # tongue over the joint in the lock rail
    _handles(m, pull * (wide / 2 - stile / 2), lock)
    if pull > 0:       # on the outer face, beside the partner's handles and no deeper
        m.box((wide / 2, -.0310, SLIDE_H / 2 + .006), (.024, .0068, SLIDE_H - .024), "Timber_Dark", 0, .002, tone)
    return _handled(m, 0, wide, SLIDE_H)


def _handles(m, x, z=1.08):
    for s in (-1, 1):
        # Pressed grip with rolled edges. The 35 mm track limit also applies behind the meeting strip.
        _backplate(m, x, z, .030, s, .027, .238, .7)
        for edge in (-1, 1):
            m.box((x + edge * .018, s * .032, z), (.008, .006, .145),
                  "Iron", 0, .002, (.07, .65, 0, .7))


def leaves():
    out = [plank(f"SM_Door_Plank_{c}", c / 100) for c in (80, 90, 100, 160)]
    out += [plank(f"SM_Door_Shutter_{c}", c / 100, "Timber_Dark") for c in (80, 90, 100)]
    out += [plank(f"SM_Door_Gate_{c}", c / 100, "Timber_Dark", True) for c in (120, 150)]
    out += [latticed(f"SM_Door_Lattice_{c}", c / 100, p) for c, p in ((80, "grid"), (90, "steps"), (100, "steps"), (120, "steps"))]
    for tail, pull in (("", 1), ("_L", -1)):
        out += [meeting(f"SM_Door_Slide_120{tail}", 1.2, pull), sliding(f"SM_Door_Slide_160{tail}", 1.6, "grid", pull)]
    out.append(sliding("SM_Door_Slide_240", 2.4, "steps"))
    return out
