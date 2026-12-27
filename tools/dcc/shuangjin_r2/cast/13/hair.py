"""13: one lock of the right wing edge is unfolded at its root.

Its first row of points had left and right the wrong way round, so the card made half a turn before the second row. Its root edge
then ran along the face normal, where Blender cannot keep a custom normal: the file got empty ones, and check_hair.py found a fold.

The two root points change places and take the normals of the second row. No point of any hair is anywhere else than before, and the
number of cards stays. The card is told by the place of its root and by the half turn, not by number. The mesh and the groom file
both change, because the detail levels and check.py read that file again. A new solve brings the fold back into the file, and the next
build takes it out again.
"""
import os

import numpy as np

PLACE, NEAR = (-57.1, 42.7, 55.7), 3.     # mm from the nose
LOCK, FREE = 1, 1                         # layer and tag


def unfolded(data):
    """The groom with that card unfolded, or None when no card there is folded."""
    size = data['size']
    start = np.r_[0, np.cumsum(size.prod(1))]
    near = (data['layer'] == LOCK) & (data['tag'] == FREE) & (np.linalg.norm(data['root']-np.array(PLACE), axis=1) < NEAR)
    folded = []
    for k in np.flatnonzero(near).tolist():
        rails = size[k, 1]
        first, second = data['p'][start[k]:start[k]+2*rails].reshape(2, rails, 3)
        if (first[-1]-first[0]) @ (second[-1]-second[0]) < 0.:
            folded.append((start[k], rails))
    if not folded:
        return None
    if len(folded) > 1:
        raise ValueError(f'13: {len(folded)} cards are folded at this root, not one. Look at them before any is changed')
    at, rails = folded[0]
    data = {**data, 'p': data['p'].copy(), 'n': data['n'].copy()}
    data['p'][at:at+rails] = data['p'][at:at+rails][::-1].copy()
    data['n'][at:at+rails] = data['n'][at+rails:at+2*rails]
    return data


def file(path):
    """Unfold the card in the groom file. The new groom, or None when nothing was folded."""
    with np.load(path) as f:
        data = unfolded({k: f[k] for k in f.files})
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
    print('HAIR 13 one lock of the wing edge unfolded', flush=True)
