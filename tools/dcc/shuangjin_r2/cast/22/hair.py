"""22: some of his long hair fits the neck and the back as the costume stage leaves them.

His robe is cut under the hair, and the old skin and cloth there go. Twelve locks at the ends of the long hair had their roots on it. They
then stood 2 to 19 mm off the skin that is left. The nape runs into the robe, and nine short hairs under the long ones had their roots up
to 10.2 mm deep, more than check_hair.py allows. The free roots go in onto the skin that stays, under the locks beside them. The deep rows
come up, out of sight.

A card is told by the place of its root and its number of rows, not by its own number. No card goes, and no other card changes. The mesh
and the groom file both change, because the detail levels and check.py read that file again. A new solve writes a file without the mark
'fitted', and the next build moves these rows again.
"""
import os

import numpy as np

# Root as the solver gives it, number of rows, and what each row moves by, counted from the root. Three numbers move the whole row, a group
# of threes its points one by one. In mm, X to the left, Y back, Z up, places from the tip of the nose.
MOVES = (
    ((51.68, 208, -107.94), 9, {0: (1.2, 2.8, 1.1), 1: (1, 1.3, 0.7), 2: (2.2, 1.2, 0.8), 3: (1.6, 0.9, 0.6)}),
    ((51.16, 207.7, -108.38), 8, {0: (1.4, 3.2, 1.2), 1: (1.9, 2.1, 1), 2: (3.2, 1.8, 1.1)}),
    ((51.56, 207.96, -108), 9, {0: (1.3, 3, 1.2), 1: (1.8, 2.4, 1.3), 2: (0.3, 0.2, 0.1), 3: (0.4, 0.1, 0.1)}),
    ((47.42, 208.46, -106.13), 8, {0: (1.2, 3, 1), 1: (2.6, 3.6, 1.6)}),
    ((51.06, 208.2, -107.68), 12, {0: (1.2, 2.9, 1.1), 1: (1.7, 2, 0.9), 2: (2, 2.4, 1.2), 3: (3.2, 1.8, 1.2), 4: (3, 1.7, 1.1)}),
    ((51.01, 208.15, -107.77), 12, {0: (1.3, 3, 1.2), 1: (1.6, 2.1, 1.1), 2: (1.6, 2.1, 1.1), 3: (2.1, 1.2, 0.7), 4: (1.8, 1, 0.6)}),
    ((51.07, 208.2, -107.67), 13, {0: (1.2, 2.9, 1.1), 1: (1.7, 2, 1), 2: (2.4, 2.7, 1.3), 3: (2.2, 2.4, 1.2)}),
    ((51.47, 208.11, -107.89), 11, {0: (1.2, 2.8, 1.1), 1: (1.6, 1.8, 0.9), 2: (2.5, 2.8, 1.3), 3: (3.6, 2, 1.3)}),
    ((50.56, 208.13, -107.75), 9, {0: (1.3, 3.1, 1.2), 1: (1.9, 2.9, 1.3), 2: (3.3, 3.7, 1.8)}),
    ((45.3, 234.52, -152.88), 5, {0: (-16.2, -10.4, 6), 1: (-5.4, -3.4, 2)}),
    ((33.59, 232.25, -139.85), 9, {0: (-4.3, -3.3, 1.7)}),
    ((30.36, 230.98, -141.53), 8, {0: (-1.2, -3.6, 1.1)}),
    ((27.07, 233.96, -143.65), 6, {0: (-3, -1.6, 0.2)}),
    ((0.75, 237.09, -148.82), 5, {0: (-3, -4, 1.4)}),
    ((-7.24, 239.21, -156.98), 9, {0: (-0.5, -4.9, 1.4)}),
    ((-15.49, 238.18, -153.63), 4, {0: (2.7, -4.3, 0.8)}),
    ((-20.92, 236.94, -153.84), 8, {0: (5.9, -3.4, 0.7)}),
    ((-27.35, 237.36, -150.79), 4, {0: (1.8, -8.5, 6.2), 1: (0.6, -2.8, 2.1)}),
    ((-29.06, 236.42, -143.54), 6, {0: (3, -4.5, 3.2)}),
    ((-47.95, 229.24, -133.37), 6, {0: (3.4, -2.7, 4.4)}),
    ((-48.21, 224.43, -135.36), 5, {0: (-0.1, -3.2, 3.6)}),
)
NEAR = .05


def fitted(data):
    """The groom with these rows moved, or None when that is done."""
    if 'fitted' in data:
        return None
    size = data['size']
    start = np.r_[0, np.cumsum(size.prod(1))]
    data = {**data, 'p': data['p'].copy(), 'n': data['n'].copy(), 'fitted': np.array(True)}
    for place, count, rows in MOVES:
        found = np.flatnonzero((np.linalg.norm(data['root']-np.array(place), axis=1) < NEAR) & (size[:, 0] == count))
        if len(found) != 1:
            raise ValueError(f'22: {len(found)} cards of {count} rows root at {place}, not one. The solve is another one, measure the moves again')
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
    print(f'HAIR 22 fitted to the dressed body, {len(MOVES)} cards', flush=True)
