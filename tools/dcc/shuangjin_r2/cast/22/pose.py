"""22's bell cord ends in a full tassel.

The seven thin threads that pose_props puts on the knot stood out over the hand like the legs of a spider. Here twelve thicker ones lie
side by side, come up out of the knot and fall close round it. The plaited cord, its loop and the grip stay as they are.
"""
from math import cos, sin, tau

import pose_props

# Radius from the middle of the cord, height above the grip and half the thickness along one thread, in metres.
FALL = ((.0020, .0390, .0012), (.0048, .0452, .0018), (.0084, .0462, .0022), (.0110, .0418, .0024), (.0118, .0350, .0024), (.0114, .0285, .0020), (.0108, .0245, .0009))
THREADS = 12


def before(ctx, spec):
    make = pose_props.MAKERS['bellcord']
    if getattr(make, 'full', False):
        return

    def cord(size=1.):
        parts, rod = make(size)
        m = pose_props._model()
        for k in range(THREADS):
            a, short = tau * k / THREADS, .0016 * (k * 5 % 3)
            m.tube(f'Tassel {k}', 'cord:4E2529', [(r * cos(a), r * sin(a), z + (short if n > 4 else 0.)) for n, (r, z, _) in enumerate(FALL)],
                   [half for _, _, half in FALL], 5)
        return [q for q in parts if not q.name.startswith('Tassel')] + list(m.parts), rod

    cord.full = True
    pose_props.MAKERS['bellcord'] = cord
