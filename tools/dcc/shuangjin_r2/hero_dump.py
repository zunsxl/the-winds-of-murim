"""Read Hua Yan's pinned mesh, her loose strands and the slots of the approved body into plain arrays. Blender.

    python -B slot.py blender hero_dump.py                  writes Saved/ShuangjinR2/hero/source.npz
    python -B slot.py blender hero_dump.py -- --check       compares with the file that is there
"""
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hero_core as hc


def column(items, field, size, kind='f'):
    out = np.empty(size, kind)
    items.foreach_get(field, out)
    return out


def read(obj):
    m = obj.data
    if any(len(p.vertices) != 3 for p in m.polygons):
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(m)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.to_mesh(m)
        bm.free()
    n = len(m.polygons)
    names = [g.name for g in obj.vertex_groups]
    w = np.zeros((len(m.vertices), len(names)), 'f')
    for v in m.vertices:
        for g in v.groups:
            w[v.index, g.group] = g.weight
    return dict(v=column(m.vertices, 'co', 3*len(m.vertices)).reshape(-1, 3),
                tri=column(m.loops, 'vertex_index', 3*n, 'i').reshape(-1, 3),
                uv=column(m.uv_layers[0].uv, 'vector', 6*n).reshape(-1, 3, 2),
                normal=column(m.corner_normals, 'vector', 9*n).reshape(-1, 3, 3),
                slot=column(m.polygons, 'material_index', n, 'i'), w=w, names=np.array(names))


def main():
    bpy.ops.wm.open_mainfile(filepath=str(hc.SOURCE), load_ui=False, use_scripts=False)
    out = {'body_' + k: x for k, x in read(bpy.data.objects['BodyClean']).items()}
    strands = bpy.data.objects['HuaYan_Lashes']
    out |= {'lash_' + k: x for k, x in read(strands).items()}
    out['lash_dye'] = column(strands.data.color_attributes['Dye'].data, 'color', 4*len(strands.data.vertices)).reshape(-1, 4)
    arm = bpy.data.objects['Armature']
    out['bones'] = np.array([b.name for b in arm.data.bones])
    out['heads'] = np.array([b.head_local for b in arm.data.bones])
    out['pose'] = np.array([np.array(arm.pose.bones[b.name].matrix @ b.matrix_local.inverted()) for b in arm.data.bones])
    with bpy.data.libraries.load(str(hc.APPROVED), link=False) as (_, wanted):
        wanted.objects = ['BodyClean']
    m = wanted.objects[0].data
    out['old_slot'] = column(m.polygons, 'material_index', len(m.polygons), 'i')
    out['old_tri'] = column(m.loops, 'vertex_index', 3*len(m.polygons), 'i').reshape(-1, 3)
    out['old_v'] = column(m.vertices, 'co', 3*len(m.vertices)).reshape(-1, 3)*.01       # the approved body is in centimetres
    if '--check' in sys.argv:
        old = hc.dump()
        bad = [k for k in out if k not in old or old[k].shape != out[k].shape or (old[k] != out[k]).any()]
        print('DUMP differs in', bad or 'nothing', flush=True)
        return
    hc.HERE.mkdir(parents=True, exist_ok=True)
    np.savez(hc.DUMP, **out)
    print('DUMP', hc.DUMP, flush=True)


if __name__ == '__main__':
    main()
