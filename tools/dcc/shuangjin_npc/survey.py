"""Extract measurements directly from the downloaded GLB in Blender 5.2."""
import argparse
import sys
from pathlib import Path
from math import radians

import bpy
import numpy as np
from mathutils import Matrix

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from roster import PEOPLE

ROOT = HERE.parents[2]
WORK = ROOT / 'Saved' / 'ShuangjinNPC'
RAW = WORK / 'tripo'


def key(i):
    return f'sj{i:02d}v{PEOPLE[i - 1].version}'


def positions(mesh):
    v = np.empty(len(mesh.vertices) * 3, dtype='f')
    mesh.vertices.foreach_get('co', v)
    return v.reshape(-1, 3)


def load(i):
    bpy.ops.object.select_all(action='DESELECT')
    path = RAW / (key(i) + '.glb')
    bpy.ops.import_scene.gltf(filepath=str(path), merge_vertices=True, import_shading='NORMALS')
    obj, = [o for o in bpy.context.selected_objects if o.type == 'MESH']
    mesh = obj.data
    mesh.transform(Matrix.Rotation(radians(-90), 4, 'Z') @ obj.matrix_world)
    obj.matrix_world = Matrix.Identity(4)
    v = positions(mesh)
    low, high = v.min(0), v.max(0)
    height = high[2] - low[2]
    mesh.transform(Matrix.Scale(1. / float(height), 4) @ Matrix.Translation((0., 0., -float(low[2]))))
    # Asymmetric gestures put the centre of the vendor bounds off the weight-bearing axis.
    v = positions(mesh)
    feet = v[v[:, 2] < .045]
    axis = float(np.mean(np.quantile(feet[:, 0], (.02, .98))))
    mesh.transform(Matrix.Translation((-axis, 0., 0.)))
    # Seat both soles on the ground. Fade the correction through the calf
    # so the leg keeps its original proportions at the knee.
    v = positions(mesh)
    for side in (-1., 1.):
        mask = v[:, 0] * side > 0.
        offset = max(0., float(np.min(v[mask, 2])))
        fade = np.clip((.242 - v[mask, 2]) / .178, 0., 1.)
        v[mask, 2] -= offset * fade * fade * (3. - 2. * fade)
    mesh.vertices.foreach_set('co', v.ravel())
    mesh.update()
    obj.parent = None
    obj.matrix_world = Matrix.Identity(4)
    return obj


def measure(obj, i):
    data = obj.data
    vertices = positions(data)
    x, y, z = vertices.T
    counts = np.empty(len(data.edges) * 2, dtype=np.int32)
    data.edges.foreach_get('vertices', counts)
    corners = np.empty(len(data.loops), dtype=np.int32)
    data.loops.foreach_get('vertex_index', corners)
    tex = np.empty(len(data.loops) * 2, dtype='f')
    data.uv_layers.active.uv.foreach_get('vector', tex)
    tris = corners.reshape(-1, 3)
    uv = tex.reshape(-1, 3, 2)
    np.savez(WORK / f'fit_{i:02d}.npz', v=vertices, tri=tris, uv=uv, e=counts.reshape(-1, 2))
    print(i, len(tris), 'height fractions')
    for title, mask in [('feet', z < .055), ('hips', (z > .48) & (z < .5)),
                        ('waist', (z > .565) & (z < .58) & (abs(x) < .14)),
                        ('chest', (z > .699) & (z < .711) & (abs(x) < .11)),
                        ('shoulders', (abs(x) > .106) & (abs(x) < .128) & (z > .67) & (z < .864)),
                        ('elbows', abs(abs(x) - .25) < .015), ('end', abs(x) > np.max(abs(x)) - .022)]:
        if mask.any():
            print(title, np.round(np.quantile(vertices[mask], (.025, .975), axis=0).flatten(), 3).tolist())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('ids', nargs='*', type=int)
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
    for i in args.ids or [p.i for p in PEOPLE]:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        obj = load(i)
        measure(obj, i)


if __name__ == '__main__':
    main()
