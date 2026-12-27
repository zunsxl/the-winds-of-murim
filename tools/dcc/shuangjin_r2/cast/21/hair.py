"""21: the locks round the foot of the braid get a root on the skin that is left there after the costume stage.

Their roots lie on the sculpted braid. The costume stage takes that clay away where the braid rests on the new jacket, and 21 roots
then stood 1 to 5 mm off the skin. Three more locks ended beside the cut edge, where check_hair.py cannot tell above from below, so it
saw both ends on the skin and a gap between them. The root rows go onto skin that stays, a little inside its edge, under the locks
beside them. Three roots and the three tips draw back along their own line. One root row had left and right the wrong way round, as on
13, and is turned. Every root is .3 mm deep, so a small change of the clothes does not lift it out again.

A card is told by the place of its root and its number of rows, not by its own number. No card goes, and no other card changes. The mesh
and the groom file both change, because the detail levels and check.py read that file again. A new solve writes a file without the mark
'fitted', and the next build moves these rows again.
"""
import os
from zlib import crc32

import numpy as np

# Root as the solver gives it, number of rows, and what each row moves by, counted from the root. Three numbers move the whole row, a group
# of threes its points one by one. In mm, X to the left, Y back, Z up, places from the tip of the nose.
MOVES = (
    ((-91.62, 143.53, -101.37), 9, {0: ((-3.3, -15.3, 8.5), (-6.4, -12.2, 8)), 1: ((3, -11.7, 2.1), (0.9, -7.7, 1.7)), 2: ((1.4, -7.6, -0.8), (0.1, -5.2, -0.1))}),
    ((-92.81, 143.03, -105.24), 9, {0: ((-1.8, -15.9, 10.5), (-4.9, -14.9, 10.5)), 1: ((3.6, -15.4, 8), (1, -12.9, 8.3)), 2: ((1.9, -11.5, 3.3), (-0.1, -6.9, 3)), 3: ((-0.1, -5.5, -2.2), (-0.9, -3, -1.5))}),
    ((-83.49, 84.78, -121.75), 7, {0: (-2.6, 1.4, -1.3)}),
    ((-107.53, 60.54, -156.14), 5, {0: (1, -2.4, -0.7)}),
    ((-108.54, 59.91, -159.64), 5, {0: (2.4, -2.4, 1.1)}),
    ((-100.7, 81.89, -132.74), 8, {0: (-0.3, -0.2, 0.5)}),
    ((-105.42, 83.53, -134.76), 8, {0: (3, -1.7, 0.9)}),
    ((-106.04, 83.15, -135.38), 8, {0: (2.6, -1.6, 0.5)}),
    ((-106.96, 81.22, -138.55), 6, {0: (3.6, 0.9, 3.6)}),
    ((-106.29, 82.68, -135.96), 7, {0: (3.6, -0.7, 2.3)}),
    ((-106.49, 81.36, -137.51), 6, {0: (3.7, 0.8, 3.6)}),
    ((-106.77, 81.69, -140.13), 6, {0: (4.4, 0.8, 5.7)}),
    ((-100.36, 49.1, -159.91), 5, {0: (-0.2, -0, 0.6)}),
    ((-87.74, 108.29, -111.95), 9, {8: ((1.2, 1.7, 6), (1, 0.5, 6.3))}),
    ((-89.22, 108.38, -111.11), 9, {8: ((0.3, 0.7, 1.9), (0.2, 0.5, 1.9))}),
    ((-91.6, 109.08, -109.74), 10, {9: ((0.2, 0.3, 0.7), (0.2, 0.2, 0.7))}),
    ((-101.13, 110.37, -115.59), 9, {0: (1.7, -0.3, 0.1)}),
    ((-100.38, 110.2, -115.39), 9, {0: (2.2, -0.5, 0.2)}),
    ((-100.94, 110.13, -117.14), 8, {0: (1.9, -0.6, 0)}),
    ((-99.97, 110.42, -114.65), 8, {0: (1.7, -0, 0.2)}),
    ((-100.49, 109.53, -119.07), 8, {0: (3, 1, 2)}),
    ((-99.67, 109.87, -122.93), 7, {0: ((-0.4, -10.1, 1), (-1.4, -10.4, -0)), 1: ((0.3, -5.6, 0.3), (0.8, -6.1, 0.1))}),
    ((-88.58, 62.59, -143.31), 6, {'turn': True, 0: (-2.2, 2.6, -1.7)}),
    ((-90.95, 63.4, -141.6), 7, {0: (-0.9, 0.8, -0.4)}),
    ((-87.18, 62.52, -144.86), 6, {0: (-3.9, 3.2, 0.7)}),
    ((-90.37, 62.79, -142.25), 7, {0: (-1, 2.3, -1.5)}),
    ((-91.62, 63.87, -141.23), 7, {0: (-0.6, 1.4, -0.9)}),
    ((-91.83, 63.22, -141.99), 7, {0: (-0.5, 1.2, -0.4)}),
    ((-92.06, 63.08, -141.2), 7, {0: (-0.8, 1, -0.7)}),
)
NEAR = .05
MARK = crc32(repr(MOVES).encode())


def fitted(data):
    """The groom with these rows moved, or None when that is done."""
    if 'fitted' in data:
        if int(data['fitted']) != MARK:
            raise ValueError('21: the groom file holds other moves than this table. Delete hair/groom/21.npz, the hair stage solves it again')
        return None
    size = data['size']
    start = np.r_[0, np.cumsum(size.prod(1))]
    data = {**data, 'p': data['p'].copy(), 'n': data['n'].copy(), 'fitted': np.array(MARK)}
    for place, count, rows in MOVES:
        found = np.flatnonzero((np.linalg.norm(data['root']-np.array(place), axis=1) < NEAR) & (size[:, 0] == count))
        if len(found) != 1:
            raise ValueError(f'21: {len(found)} cards of {count} rows root at {place}, not one. The solve is another one, measure the moves again')
        k = found[0]
        p, n = (data[key][start[k]:start[k+1]].reshape(*size[k], 3) for key in ('p', 'n'))     # views into data
        if rows.get('turn'):
            p[0], n[0] = p[0, ::-1].copy(), n[1]
        for row, move in rows.items():
            if row != 'turn':
                p[row] += np.array(move, p.dtype)
    return data


def file(path):
    """Move the rows in the groom file. The new groom, or None when they were moved before."""
    with np.load(path) as f:
        data = fitted({k: f[k] for k in f.files})
    if data is None:
        return None
    part = path.with_name(f'{path.stem}.{os.getpid()}.part.npz')
    np.savez_compressed(part, **data)
    part.replace(path)      # Another build may be reading the old file.
    return data


def apply(ctx):
    import bpy
    import hair
    data = file(hair.GROOM / f'{ctx.p.i:02d}.npz')
    if data is None:
        return
    # Lay the hair again from the new list, on the same way as before.
    obj = ctx.object('Hair')
    old, new = obj.data, hair.mesh_of(ctx, data, 0, ctx.name('Hair')+'_new')
    obj.vertex_groups.clear()
    for group in new.vertex_groups:
        obj.vertex_groups.new(name=group.name)
    obj.data = new.data
    bpy.data.objects.remove(new, do_unlink=True)
    name = old.name
    bpy.data.meshes.remove(old)
    obj.data.name = name
    hair.follow(ctx, obj)
    print(f'HAIR 21 fitted to the dressed body, {len(MOVES)} cards', flush=True)
