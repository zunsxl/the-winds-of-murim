"""Blender: dump the pinned Hua Yan study as arrays for the plain Python steps. Reads only.

  python tools/shuangjin/common/dcc.py blender tools/dcc/hero/character/read_source.py
"""
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
SOURCE = ROOT / 'ArtSource/Characters/Shuangjin/HuaYan/SK_HuaYan_Shuangjin.blend'
WORK = ROOT / 'Saved/HeroTeam/character/work'
MESHES = ('BodyClean', 'HuaYan_Lashes')


def column(items, field, width, kind):
    data = np.empty(len(items) * width, kind)
    items.foreach_get(field, data)
    return data.reshape(-1, width) if width > 1 else data


def arrays(obj):
    mesh = obj.data
    mesh.calc_loop_triangles()
    names = [g.name for g in obj.vertex_groups]
    weights = np.zeros((len(mesh.vertices), len(names)), 'f4')
    for vert in mesh.vertices:
        for entry in vert.groups:
            weights[vert.index, entry.group] = entry.weight
    tris = mesh.loop_triangles
    return dict(v=column(mesh.vertices, 'co', 3, 'f4'), t=column(tris, 'vertices', 3, 'i4'),
                l=column(tris, 'loops', 3, 'i4'), p=column(tris, 'polygon_index', 1, 'i4'),
                m=column(tris, 'material_index', 1, 'i4'), uv=column(mesh.uv_layers[0].data, 'uv', 2, 'f4'),
                loop_v=column(mesh.loops, 'vertex_index', 1, 'i4'),
                loop_n=column(mesh.corner_normals, 'vector', 3, 'f4'),
                w=weights, names=np.array(names), polys=len(mesh.polygons))


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
    for name in MESHES:
        np.savez(WORK / f'{name}.npz', **arrays(bpy.data.objects[name]))
    print('HERO source arrays written', flush=True)


if __name__ == '__main__':
    main()
