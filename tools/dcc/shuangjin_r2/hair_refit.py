"""Small corrections to a solved groom that one person needs. For cast/<NN>/hair.py.

lay_again(ctx, change)      corrects the groom file and lays the hair again from it. Runs in Blender.
lay(ctx, data)              only lays the hair again, from a groom that is in the file already. Runs in Blender.
rewrite(path, change)       only the file.
moved(data, moves, ...)     moves single rows of cards, told by the place of their root and their number of rows.

change(data) returns the new groom, or None when there is nothing left to do. The mesh and the groom file both change, because the
detail levels and check.py read that file again.
"""
import os

import numpy as np

NEAR = .05          # mm between the place of a root in the table and in the groom


def seat(data, nearest):
    """Bring the first row of a short, misseated card to the settled face.

    The solver works on the earlier clay. A new lip or cheek can move the
    nearest skin triangle. Move the row rigidly, leaving its width, UVs and
    all later rows intact. Refit large gaps and folds by hand.
    """
    points, roots = data['p'].copy(), data['root'].copy()
    moved = 0
    start = 0
    for k, (rows, rails) in enumerate(data['size']):
        edge = points[start:start+rails]
        start += rows*rails
        picks = [nearest(v) - v for v in edge]
        delta = min(picks, key=np.linalg.norm)
        gap = np.linalg.norm(delta)
        if gap <= .90 or gap > 2.:
            continue
        move = delta * (1. - .55/gap)
        edge += move
        roots[k] += move
        moved += 1
    return {**data, 'p': points, 'root': roots} if moved else None


def rewrite(path, change):
    """Correct the groom file. The new groom, or None when it needed nothing."""
    with np.load(path) as f:
        data = change({k: f[k] for k in f.files})
    if data is None:
        return None
    part = path.with_name(f'{path.stem}.{os.getpid()}.part.npz')
    np.savez_compressed(part, **data)
    part.replace(path)      # Another build may be reading the old file.
    return data


def lay(ctx, data):
    """Lay the hair again from a changed groom, on the same way as hair.apply, so nothing of the old list is left over."""
    import bpy
    import hair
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


def lay_again(ctx, change):
    """Correct the groom file and lay the hair again from it. The new groom, or None when it needed nothing."""
    import hair
    data = rewrite(hair.GROOM / f'{ctx.p.i:02d}.npz', change)
    if data is not None:
        lay(ctx, data)
    return data


def moved(data, moves, who, mark):
    """The groom with these rows moved, and `mark` left in it as 'fitted'.

    moves: root as the solver gives it, number of rows, and what each row moves by, counted from the root. Three numbers move the
    whole row, a group of threes its points one by one. 'turn' changes left and right of the root row. In mm, X to the left, Y back,
    Z up, places from the tip of the nose.
    """
    size = data['size']
    start = np.r_[0, np.cumsum(size.prod(1))]
    data = {**data, 'p': data['p'].copy(), 'n': data['n'].copy(), 'fitted': np.array(mark)}
    for place, count, rows in moves:
        found = np.flatnonzero((np.linalg.norm(data['root']-np.array(place), axis=1) < NEAR) & (size[:, 0] == count))
        if len(found) != 1:
            raise ValueError(f'{who}: {len(found)} cards of {count} rows root at {place}, not one. The solve is another one, measure the moves again')
        k = found[0]
        p, n = (data[key][start[k]:start[k+1]].reshape(*size[k], 3) for key in ('p', 'n'))     # views into data
        if rows.get('turn'):
            p[0], n[0] = p[0, ::-1].copy(), n[1]
        for row, move in rows.items():
            if row != 'turn':
                p[row] += np.array(move, p.dtype)
    return data
