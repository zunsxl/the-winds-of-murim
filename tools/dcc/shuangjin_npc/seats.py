"""Support a carried load against the actual shaped back and the sash."""
from math import pi, sin
import numpy as np
from mathutils import Vector


# The tip of a long staff or glaive must stay clear of the leg. The shorter
# tools can lean a little lower into the small of the back.
RAKE = {3: .137, 9: .094, 16: .045, 23: .104}
BEARINGS = {'Hide bolster', 'Saddle', 'Harness saddle', 'Bail hook', 'Rack crosspiece'}
RAILS = {'Quilted bearing pad', 'Padded pack rail', 'Coopered load pad',
         'Bamboo carrier stile', 'Yoke sling'}


def lean(f, parts):
    """Rotate the rigid load about its top fixing. Preserve all tool proportions."""
    from mathutils import Matrix
    if f.i not in RAKE:
        return
    top = max(float(np.mean(np.array(p.verts)[:, 2])) for p in parts if p.name in BEARINGS)
    pivot = Vector((0., min(v[1] for p in parts for v in p.verts), top))
    angle = Matrix.Rotation(-RAKE[f.i], 3, 'X')
    for part in parts:
        part.verts = [tuple(pivot + angle @ (Vector(v) - pivot)) for v in part.verts]


def centres(f, parts):
    for p in parts:
        if p.name not in BEARINGS | RAILS | {'Bridle loop', 'Sailcloth seizing'}:
            continue
        v = np.array(p.verts)
        low, high = v.min(axis=0), v.max(axis=0)
        x, y, z = (low + high) * .5
        width = min((high[0] - low[0]) * .69, .038)
        if p.name == 'Rack crosspiece':
            for sign in (-1, 1):
                yield x+sign*.055, low[1], z, .028
        elif p.name in BEARINGS:
            yield x, low[1], z, width
        elif p.name in RAILS:
            height = np.clip(f.sash + .016, low[2] + .021, high[2] - .021)
            yield x, low[1], height, width
        elif p.name == 'Bridle loop':
            yield tuple(v[np.argmin(v[:, 1])]) + (.023,)
        elif p.name == 'Sailcloth seizing' and abs(x - f.c.x) < .009:
            yield x, low[1], z, .017


def fit(f, model, parts):
    """Build doubled keepers from each support pad to the cloth beneath it."""
    tree = f.tree if f.i == 2 else f.shoulders
    model.anchor('back')
    mat = 'hemp:5A4430' if f.i == 1 else 'leather:573929'
    for x, y, z, width in centres(f, parts):
        # Sample where the rear folds actually sit in working posture. Anchor
        # the ends in the fabric, leaving a small allowance for rotation.
        hits = [tree.ray_cast((x + dx*width, .51, z+dz), (0., -1., 0.), .55)[0]
                for dx in (-.35, .0, .35) for dz in (-.006, .0, .006)]
        if any(v is None for v in hits):
            raise ValueError(f'Missing mounting surface for {f.p.stem}')
        low = float(np.median([v.y for v in hits]))
        if y - low <= .002:
            continue
        if y - low > .095:
            raise ValueError(f'Unexpected pack offset for {f.p.stem}')
        start, end = low - .009, y + .008
        print('SEAT', f.p.stem, 'depth mm', round((y-low)*1000, 1))
        # Two leather leaves fold back on each other at the saddle. Their
        # taper, rolled edges and gap are most apparent in side profile.
        for side in (-1, 1):
            rows = []
            for t in (0., .18, .55, .86, 1.):
                r = (.5 - .065*sin(pi*t))*width
                yy = start + (end-start)*t
                zz = z + side*(.015 - .009*t) - .0019*sin(pi*t)
                rows.append([(x+a*r, yy, zz+b*.0034) for a,b in
                             ((-1,.42), (-.85,1), (.85,1), (1,.42),
                              (1,-.42), (.85,-1), (-.85,-1), (-1,-.42))])
            model.grid('Folded saddle tie', mat, rows, closed=True, caps=True)
        # A fitted pad distributes the pressure over the underlying belt.
        model.box('Sash bearing', mat, (x, low-.002, z), (width+.012, .015, .052), .0038)
        for side in (-1, 1):
            model.tube('Bound seat', 'cord:8A6742',
                       [(x+side*(width*.50+.002), low+.0053, z+h) for h in (-.020, .020)],
                       .00125, 5)
