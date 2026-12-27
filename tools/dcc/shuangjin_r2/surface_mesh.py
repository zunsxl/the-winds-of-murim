"""Export the pinned bind meshes for the surface maps. Run in Blender 5.2.

    python -B slot.py blender surface_mesh.py -- --ids 24

Writes Saved/ShuangjinR2/surface/mesh/<NN>.npz with the body and the joints.
surface_maps.py calls it when a file is missing.
"""
import argparse
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import core

FOLDER = core.WORK / 'surface' / 'mesh'


def dump(i):
    ctx = core.open_person(i)
    mesh = ctx.body.data
    mesh.calc_loop_triangles()
    count = len(mesh.loop_triangles)
    loops = np.empty(count * 3, 'i')
    mesh.loop_triangles.foreach_get('loops', loops)
    tri = np.empty(count * 3, 'i')
    mesh.loop_triangles.foreach_get('vertices', tri)
    slot = np.empty(count, 'i')
    mesh.loop_triangles.foreach_get('material_index', slot)
    uv = np.empty(len(mesh.loops) * 2, 'f')
    mesh.uv_layers['UVMap'].uv.foreach_get('vector', uv)
    normal = np.empty(len(mesh.loops) * 3, 'f')
    mesh.corner_normals.foreach_get('vector', normal)
    bones = ctx.arm.data.bones
    names = [g.name for g in ctx.body.vertex_groups]
    top = np.full(len(mesh.vertices), -1, 'i')
    for v in mesh.vertices:
        if v.groups:
            top[v.index] = max(v.groups, key=lambda g: g.weight).group
    FOLDER.mkdir(parents=True, exist_ok=True)
    np.savez(FOLDER / f'{i:02d}.npz', v=core.vertices(ctx.body), tri=tri.reshape(-1, 3), slot=slot,
             uv=uv.reshape(-1, 2)[loops].reshape(-1, 3, 2),
             normal=normal.reshape(-1, 3)[loops].reshape(-1, 3, 3),
             bones=np.array([b.name for b in bones]),
             head=np.array([b.head_local for b in bones]), tail=np.array([b.tail_local for b in bones]),
             groups=np.array(names), top=top)
    print('MESH', i, count, len(mesh.vertices), [m.name for m in mesh.materials], flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids', type=int, nargs='+', default=list(range(1, 25)))
    for number in ap.parse_args(sys.argv[sys.argv.index('--') + 1:]).ids:
        dump(number)
