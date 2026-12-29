"""Compare two packed resident builds in Blender, ignoring file metadata.

    python -B tools/dcc/shuangjin_r2/slot.py blender check_rebuild.py -- --id 24 --build Saved/ShuangjinR2/refine

Both inputs must have completed the same export steps. The metre/centimetre
round trip in FBX export can change the last bit of a coordinate. The normal
reimport and appearance checks are still required for both builds.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import core


def measurements(ctx):
    """Fingerprint the geometry, weights, stance and key coordinates in the packed rig."""
    import bpy
    import deliver

    found = {}

    def add(name, array):
        if name in found:
            raise ValueError(f'Duplicate measurement: {name}')
        found[name] = hashlib.sha256(np.ascontiguousarray(array)).hexdigest()

    def read(name, values, field='co', size=3, dtype='f'):
        array = np.empty(size * len(values), dtype=dtype)
        values.foreach_get(field, array)
        add(name, array)

    for obj in deliver.parts(ctx):
        mesh = obj.data
        read(obj.name, mesh.vertices)
        read(obj.name + ' topology', mesh.loops, 'vertex_index', 1, 'i')
        if mesh.shape_keys:
            for block in mesh.shape_keys.key_blocks:
                read(f'{obj.name} {block.name}', block.data)
        for uv in mesh.uv_layers:
            read(f'{obj.name} uv {uv.name}', uv.uv, 'vector', 2)
        if 'Dye' in mesh.color_attributes:
            read(obj.name + ' dye', mesh.color_attributes['Dye'].data, 'color', 4)
        weights = [(v.index, g.group, g.weight) for v in mesh.vertices for g in v.groups]
        add(obj.name + ' weights', np.asarray(weights, dtype='f'))
    for bone in ctx.arm.pose.bones:
        add('stance ' + bone.name, np.asarray(bone.matrix_basis, dtype='f'))
    for action in bpy.data.actions:
        if not action.name.startswith(f'A_{core.stem(ctx.p)}_') or not deliver.body_slot(action):
            continue
        for layer in action.layers:
            for strip in layer.strips:
                for slot in action.slots:
                    bag = strip.channelbag(slot)
                    if bag is None:
                        continue
                    for curve in bag.fcurves:
                        name = f'{action.name} {slot.identifier} {curve.data_path} {curve.array_index}'
                        read(name, curve.keyframe_points, size=2)
    return found


def compare(i, reference, candidate):
    name = core.stem(core.person(i))
    before = measurements(core.open_person(i, reference / f'{name}.blend'))
    after = measurements(core.open_person(i, candidate / f'{name}.blend'))
    changed = sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))
    if changed:
        raise ValueError(f'{name}: {len(changed)} differing arrays, first five {changed[:5]}')
    digest = hashlib.sha256(json.dumps(after, sort_keys=True).encode()).hexdigest()
    print(f'{name} {len(after)} matching arrays {digest}', flush=True)
    return {'arrays': len(after), 'sha256': digest}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--id', nargs='+', type=int, required=True)
    ap.add_argument('--build', type=Path, required=True)
    ap.add_argument('--reference', type=Path, default=core.ART / 'rig')
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
    for i in args.id:
        compare(i, args.reference.resolve(), args.build.resolve() / f'{i:02d}' / 'art' / 'rig')


if __name__ == '__main__':
    main()
