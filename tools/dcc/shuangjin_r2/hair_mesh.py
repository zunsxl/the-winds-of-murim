"""Write each pinned bind mesh to Saved/ShuangjinR2/hair/mesh for the hair solver.

    python -B slot.py blender hair_mesh.py -- --ids 10 19 24

hair_groom.py runs outside Blender because it needs SciPy. It asks for these
files itself when they are missing.
"""
import argparse
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import core

FOLDER = core.WORK / 'hair' / 'mesh'


def path(i):
    return FOLDER / f'{i:02d}.npz'


def load(i):
    """The bind mesh in millimetres from the tip of the nose, +X her left, +Y back, +Z up."""
    if not path(i).is_file():
        import subprocess
        subprocess.run([sys.executable, '-B', str(core.HERE / 'slot.py'), 'blender',
                        str(Path(__file__)), '--', '--ids', str(i)], check=True)
    with np.load(path(i)) as data:
        return {k: data[k] for k in data.files}


def arrays(mesh):
    mesh.calc_loop_triangles()
    count = len(mesh.loop_triangles)
    tri, loop, slot = np.empty(3*count, 'i'), np.empty(3*count, 'i'), np.empty(count, 'i')
    mesh.loop_triangles.foreach_get('vertices', tri)
    mesh.loop_triangles.foreach_get('loops', loop)
    mesh.loop_triangles.foreach_get('material_index', slot)
    uv = np.empty(2*len(mesh.loops), 'f')
    mesh.uv_layers['UVMap'].data.foreach_get('uv', uv)
    return tri.reshape(-1, 3), uv.reshape(-1, 2)[loop].reshape(-1, 3, 2), slot


def dump(i):
    ctx = core.open_person(i)
    nose = np.array(core.figure(ctx).nose, 'd') * ctx.p.height
    out = {'nose': nose, 'height': ctx.p.height}
    for key, obj in (('', ctx.body), ('gear_', ctx.gear), ('old_', ctx.fibres)):
        if obj is None:
            continue
        tri, uv, slot = arrays(obj.data)
        out[key + 'v'] = ((core.vertices(obj) - nose) * 1000.).astype('f')
        out[key + 'tri'], out[key + 'uv'], out[key + 'slot'] = tri, uv.astype('f'), slot.astype('b')
        dye = obj.data.attributes.get('Dye')
        if dye:
            rgb = np.empty(4*len(dye.data), 'f')
            dye.data.foreach_get('color', rgb)
            out[key + 'dye'] = rgb.reshape(-1, 4)
    FOLDER.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path(i), **out)
    print('MESH', i, len(out['v']), 'vertices', flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids', type=int, nargs='+', default=list(range(1, 25)))
    for number in ap.parse_args(sys.argv[sys.argv.index('--') + 1:]).ids:
        dump(number)
