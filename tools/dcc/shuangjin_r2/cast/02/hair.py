"""02: eleven cards of the tail that root under the straw cape are left out, and one lock across the front corner.

Garments sets the back in there for the straw cape, after the roots are placed (`press` in costume.json). Four short cards at
the very end then stood 10 to 14 mm off the skin and seven further up 1.2 to 5.5 mm, between the cape's base and the straw.
Without them at most 4 pixels of 1 mm change in 15 views from behind. Decided by the coordinator on 27 December 2026.
The lock at the front corner on her right lay on the skin with both ends and stood off it in the middle, which check_hair.py calls a gap.

They are told by the place of their root, not by number. They leave the mesh and the groom file, because the detail levels and
check.py read that file again. A new solve brings them back into the file, and the next build takes them out again.
"""
import os

import numpy as np

# Place of a root and how far around it, mm from the nose. The first takes the four at the end, where the next root is 55 mm away.
PLACES = ((31., 294., -173.6, 10.), (57.3, 271.6, -117.8, 1.), (57.1, 274.1, -123., 1.), (57.2, 277.2, -128.4, 1.),
          (12.4, 292.3, -113.2, 1.), (33.8, 255.1, -117.4, 1.), (43.6, 254.5, -112.8, 1.), (21.4, 256.4, -110.5, 1.))
CORNER = (-88.4, 41.7, 56.6)        # not of the tail
CARD = ('size', 'dye', 'root', 'layer', 'rank', 'tag')      # one row per card
POINT = ('p', 'n', 'uv')                                    # one row per point


def without(data):
    """The groom without the twelve, or None when they are not in it."""
    places = np.array(PLACES)
    gone = (data['tag'] == 3) & (np.linalg.norm(data['root'][:, None]-places[:, :3], axis=2) < places[:, 3]).any(1)
    gone |= (data['tag'] != 3) & (np.linalg.norm(data['root']-np.array(CORNER), axis=1) < .8)
    if not gone.any():
        return None
    if gone.sum() > 12:
        raise ValueError(f'02: {gone.sum()} cards root there, not twelve. Look at them before any is left out')
    stays = np.repeat(~gone, data['size'].prod(1))
    return {k: v[~gone] if k in CARD else v[stays] if k in POINT else v for k, v in data.items()}


def file(path):
    """Take the twelve out of the groom file. The shorter groom, or None when it held none of them."""
    with np.load(path) as f:
        data = without({k: f[k] for k in f.files})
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
    # Lay the hair again from the shorter list, on the same way as before, so nothing is left over from the twelve.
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
    print(f"HAIR 02 twelve cards left out, {len(data['size'])} cards", flush=True)
