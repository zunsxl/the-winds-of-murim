"""Calmer dyes and wear for the new garments and props, as "finish" in surface.json says, and a closed end of the old ponytail."""
import numpy as np

import setin_dye

TAIL = (.049, .199, 1.350)          # end of the old sculpted ponytail in the bind pose, metres. Its torn part lies below this height


def close_tail(ctx, reach=.03):
    """Merge the torn end of the old sculpted ponytail into one point.

    Pressing the trunk under the cape drew it into a spur of folded triangles. It lies inside the new hair, and the tail next to it could
    not be told inside from outside. Only here, after dressing, does no garment lie differently for it.
    """
    import bmesh
    from mathutils import Vector
    mesh = ctx.body.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    end = [v for v in bm.verts if v.co.z < TAIL[2] and v.co.z > TAIL[2] - .03 and np.hypot(v.co.x - TAIL[0], v.co.y - TAIL[1]) < reach]
    if len(end) > 1:                                       # a second run finds one point
        inside = set(end)
        rim = np.array([v.co for v in {w for v in end for e in v.link_edges for w in e.verts} - inside])
        tip = Vector((*rim[:, :2].mean(axis=0), rim[:, 2].min() - .002))
        for v in end:
            move = tip - v.co
            for layer in bm.verts.layers.shape.values():
                v[layer] = v[layer] + move
            v.co = tip
        bmesh.ops.remove_doubles(bm, verts=end, dist=1e-5)
        bm.to_mesh(mesh)
        mesh.update()
        print(f'TAIL 02 end closed: {len(end)} points in one at {[round(x, 4) for x in tip]}', flush=True)
    bm.free()


def dress(ctx):
    close_tail(ctx)
    setin_dye.dress(ctx)
