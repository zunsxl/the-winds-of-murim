"""A step of 17's own: the rim of the sculpted right sleeve bends into the cuff, where it shows beside the thumb."""
import numpy as np

import garment as g


def sleeve_rim(w, side='r', along=(.092, .140), at=(-.463, -.070, 1.061), wide=40., under=.0025):
    """Lay the inward bent rim of a sleeve against the outer cloth. Points move outward, no face goes.

    along: metres from the elbow. at: a place on the rim, in the bind pose. wide: degrees round the arm to both sides of it.
    """
    b = w.body
    elbow, wrist = b.joint('lowerarm_' + side), b.joint('hand_' + side)
    axis = g.unit(wrist - elbow)
    first = np.array(at) - elbow
    first = g.unit(first - axis * (first @ axis))
    second = np.cross(axis, first)
    d = b.v - elbow
    far, x, y = d @ axis, d @ first, d @ second
    radius, angle = np.hypot(x, y), np.degrees(np.arctan2(y, x))
    sleeve = (b.arm > .5) & (b.share('hand', 'thumb', 'index') < .5) & (radius < .11) & (radius > .045)
    mine = np.flatnonzero(sleeve & (far > along[0]) & (far < along[1]) & (abs(angle) < wide))
    out = np.zeros(len(b.v))
    for k in mine:
        beside = sleeve & (abs(angle - angle[k]) < 7.) & (abs(far - far[k]) < .012)
        out[k] = max(radius[beside].max() - under - radius[k], 0.) * g.step(wide, .6 * wide, abs(angle[k]))
    v = b.v + ((x[:, None] * first + y[:, None] * second) / np.maximum(radius, 1e-6)[:, None]) * out[:, None]
    b.reshape(v)
    print(f'SLEEVE RIM {side}: {(out > 1e-4).sum()} points, at most {1000. * out.max():.1f} mm outward', flush=True)


OWN = {'sleeve_rim': sleeve_rim}
