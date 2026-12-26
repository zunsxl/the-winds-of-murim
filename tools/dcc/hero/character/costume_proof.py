"""Blender: prove that the game rig still wears exactly the pinned costume. Fails on any difference.

  python tools/shuangjin/common/dcc.py blender tools/dcc/hero/character/costume_proof.py

Compares ArtSource/Characters/HuaYanHero/SK_HuaYan.blend and the exported FBX with the pinned study: positions, corner
UVs, normals, vertex dye, faces, material slots, packed and staged texture bytes, the 89 joints and every skin weight.
Weights may differ in two places only: the loose hair, and the sandals with the ankle, where the owner allowed the foot
to take over weight from calf_twist_01 on 26 December 2026. Both places are judged here from the source alone, by
position and hair colour, not from the lists the rig was built with.
"""
import hashlib
import json
import sys
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from read_source import MESHES, SOURCE, arrays, column  # noqa: E402

RIG = ROOT / 'ArtSource/Characters/HuaYanHero/SK_HuaYan.blend'
FBX = ROOT / 'Staging/Characters/HuaYan/SK_HuaYan.fbx'
REPORT = ROOT / 'ArtSource/Characters/HuaYanHero/costume_proof.json'
PINS = ROOT / 'ArtSource/Characters/Shuangjin/files.sha256'
STAGED = ROOT / 'Staging/Characters/Shuangjin'
SPLIT = {'M_SJ_HuaYan_Eye': 'M_SJ_HuaYan_Body',
         'M_SJ_HuaYan_Hair': 'M_SJ_HuaYan_Body', 'M_SJ_HuaYan_Strands': 'M_SJ_Damask'}
LIMIT_MM = .01


def sha(data):
    return hashlib.sha256(data).hexdigest()


def snapshot(path):
    bpy.ops.wm.open_mainfile(filepath=str(path))
    arm = bpy.data.objects['Armature']
    out = dict(joints=[(b.name, b.parent.name if b.parent else '', np.array(b.matrix_local), b.length)
                       for b in arm.data.bones], meshes={}, images={})
    for name in MESHES:
        obj = bpy.data.objects[name]
        data = arrays(obj)
        mesh = obj.data
        data['slots'] = [m.name for m in mesh.materials]
        data['poly_slot'] = column(mesh.polygons, 'material_index', 1, 'i4')
        data['poly_start'] = column(mesh.polygons, 'loop_start', 1, 'i4')
        dye = mesh.color_attributes.get('Dye')
        data['dye'] = column(dye.data, 'color', 4, 'f4') if dye else np.zeros(0)
        data['matrix'] = np.array(obj.matrix_world)
        data['mauve'] = hair_colour(data) if name == 'BodyClean' else np.zeros(0, bool)
        out['meshes'][name] = data
    for image in bpy.data.images:
        if image.packed_file:
            key = Path(image.filepath.replace('\\', '/')).name or image.name
            out['images'][key] = sha(image.packed_file.data)
    return out


def hair_colour(data):
    """Vertices on mauve hair rather than peach skin, gold or cloth, read from the approved colour map."""
    image, = [i for i in bpy.data.images if i.name.startswith('T_HuaYan_Body_D')]
    wide, high = image.size
    pixels = np.empty(wide * high * 4, 'f4')
    image.pixels.foreach_get(pixels)
    pixels = pixels.reshape(high, wide, 4)
    main = data['m'] == 0
    uv = data['uv'][data['l'][main]].mean(1) % 1.
    colour = pixels[np.minimum((uv[:, 1] * high).astype(int), high - 1),
                    np.minimum((uv[:, 0] * wide).astype(int), wide - 1)]
    ratio = colour[:, 2] / np.maximum(colour[:, 1], .004)
    total, count = np.zeros(len(data['v'])), np.zeros(len(data['v']))
    np.add.at(total, data['t'][main], ratio[:, None])
    np.add.at(count, data['t'][main], 1.)
    return total / np.maximum(count, 1.) > .89


def loose_hair(name, data, hue):
    """Vertices that may take new weights, from the source only."""
    v = data['v']
    low = (v[:, 2] > .98) & (v[:, 2] < 1.56)
    if name == 'HuaYan_Lashes':
        return low & (v[:, 2] < 1.49) & (np.abs(v[:, 0]) > .06)
    card = np.zeros(len(v), bool)
    card[np.unique(data['t'][data['m'] == 2])] = True
    worn = np.zeros(len(v), bool)
    worn[np.unique(data['t'][data['m'] == 1])] = True
    # Hangs free behind the back and its straps. Skin and straps end at 60 mm here and at 63 mm up to 1.26 m.
    clear = (v[:, 2] < 1.17) & (v[:, 1] > .0615) | (v[:, 2] < 1.26) & (v[:, 1] > .075)
    fall = low & (v[:, 2] < 1.52) & (v[:, 1] > -.03) & (np.abs(v[:, 0]) < .20) & (hue | clear)
    return (card & low | fall) & ~worn


def sandals(data, names, before, after):
    """Vertices of the sandals and ankles whose only change is weight handed from the shin to the foot of the same leg."""
    v, out = data['v'], np.zeros(len(data['v']), bool)
    for side, sign in (('l', 1.), ('r', -1.)):
        shin, foot = (names.index(f'{joint}_{side}') for joint in ('calf_twist_01', 'foot'))
        others = np.delete(np.abs(after - before), (shin, foot), axis=1).max(1) < 1e-6
        handed = (after[:, shin] <= before[:, shin] + 1e-6) & (np.abs((after - before)[:, [shin, foot]].sum(1)) < 1e-5)
        out |= (v[:, 0] * sign > 0.) & (v[:, 2] < .151) & others & handed
    return out


def by_name(data, names):
    table = {str(n): i for i, n in enumerate(data['names'])}
    out = np.zeros((len(data['v']), len(names)), 'f4')
    for i, name in enumerate(names):
        if name in table:
            out[:, i] = data['w'][:, table[name]]
    return out


def compare_mesh(name, old, new, names, errors):
    def check(ok, text):
        if not ok:
            errors.append(f'{name}: {text}')
        return ok

    if not check(len(old['v']) == len(new['v']) and len(old['loop_v']) == len(new['loop_v']), 'topology changed'):
        return {}
    delta = float(np.abs(old['v'] - new['v']).max() * 1000.)
    check(delta <= LIMIT_MM, f'vertex moved {delta:.4f} mm')
    check(np.array_equal(old['loop_v'], new['loop_v']) and np.array_equal(old['poly_start'], new['poly_start']),
          'faces changed')
    uv = int((old['uv'] != new['uv']).any(1).sum())
    check(uv == 0, f'{uv} UV corners changed')
    normal = float(np.abs(old['loop_n'] - new['loop_n']).max())
    check(normal < 1e-4, f'normals changed by {normal}')
    check(np.array_equal(old['dye'], new['dye']), 'vertex dye changed')
    check(np.array_equal(old['matrix'], new['matrix']), 'object transform changed')
    before = np.array(old['slots'])[old['poly_slot']]
    after = np.array([SPLIT.get(s, s) for s in new['slots']])[new['poly_slot']]
    slots = int((before != after).sum())
    check(slots == 0, f'{slots} faces changed material')
    a, b = by_name(old, names), by_name(new, names)
    moved = np.abs(a - b).max(1) > 1e-6
    allowed = loose_hair(name, old, old['mauve'])
    feet = sandals(old, names, a, b) & ~allowed if name == 'BodyClean' else np.zeros(len(a), bool)
    stray = moved & ~allowed & ~feet
    outside = int(stray.sum())
    check(outside == 0, f'{outside} vertices outside the loose hair and the sandals changed weight, first at '
          + str(old['v'][stray][:3].round(3).tolist()))
    count, total = (b > 0).sum(1), b.sum(1)
    check(count.min() >= 1 and count.max() <= 4, f'{count.min()} to {count.max()} influences')
    check(np.abs(total - 1.).max() < 1e-4, 'weights do not add up to one')
    hair = np.array([n.startswith('hair_') for n in names])
    check(not (b[~allowed][:, hair] > 0).any(), 'hair joints pull something other than hair')
    return dict(vertices=len(a), corners=len(old['uv']), maxPositionDeltaMm=round(delta, 6), changedUvCorners=uv,
                changedSlots=slots, maxNormalDelta=normal, looseHairVertices=int(allowed.sum()),
                changedWeights=dict(total=int(moved.sum()), looseHair=int((moved & allowed).sum()),
                                    sandalsAndAnkles=int((moved & feet).sum()), anywhereElse=outside),
                influences=[int(count.min()), int(count.max())])


def compare_joints(old, new, errors):
    kept = [row for row in new if not row[0].startswith('hair_')]
    if [r[:2] for r in kept] != [r[:2] for r in old]:
        errors.append('the 89 joints changed name, order or parent')
        return {}
    move = max(float(np.linalg.norm(a[2][:3, 3] - b[2][:3, 3])) for a, b in zip(old, kept)) * 1000.
    turn = max(float(np.degrees(np.linalg.norm(a[2][:3, :3] - b[2][:3, :3]) / np.sqrt(2.))) for a, b in zip(old, kept))
    if move > .001 or turn > .001:  # Blender rebuilds the rest axes in single precision when joints are added
        errors.append(f'rest pose moved by {move} mm and {turn} degrees')
    added = [row[0] for row in new if row[0].startswith('hair_')]
    roots = [row for row in new if row[0].endswith('_01') and row[0].startswith('hair_')]
    if any(row[1] != 'head' for row in roots):
        errors.append('a hair chain does not start at the head')
    return dict(kept=len(kept), maxRestDeltaMm=round(move, 7), maxRestTurnDegrees=round(turn, 7), added=added)


def textures(old, new, errors):
    pins = {line[66:].strip(): line[:64] for line in PINS.read_text(encoding='utf8').splitlines() if line.strip()}
    rows = {}
    for key, digest in old.items():
        if new.get(key) != digest:
            errors.append('packed texture changed: ' + key)
    for path in sorted([*(STAGED / 'HuaYan/Textures').glob('*.png'), *(STAGED / 'Textures').glob('T_SJ_Damask_*.png')]):
        digest = sha(path.read_bytes())
        rows[path.relative_to(ROOT).as_posix()] = digest
        if pins.get(path.relative_to(ROOT).as_posix()) != digest:
            errors.append('staged texture differs from its pin: ' + path.name)
    return dict(packedCompared=len(old), staged=rows)


def uv_points(vertices, uv):
    """Every distinct pair of vertex and UV, exact to the bit."""
    rows = np.empty((len(vertices), 3), 'i4')
    rows[:, 0], rows[:, 1:] = vertices, (uv + 0.).view('i4')
    return set(map(bytes, np.unique(rows, axis=0)))


def fbx_mesh(old, errors):
    """The exported file must hold the same surface, in centimetres."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(FBX), use_custom_normals=True, ignore_leaf_bones=False)
    out = {}
    for name, source in old.items():
        mesh = bpy.data.objects[name].data
        v = column(mesh.vertices, 'co', 3, 'f4')
        world = np.array(bpy.data.objects[name].matrix_world)
        v = v @ world[:3, :3].T + world[:3, 3]
        if len(v) != len(source['v']):
            errors.append(f'FBX {name}: vertex count')
            continue
        delta = float(np.linalg.norm(v - source['v'], axis=1).max() * 1000.)
        if delta > LIMIT_MM:
            errors.append(f'FBX {name}: vertex off by {delta:.4f} mm')
        slots = [m.name.partition('.')[0] for m in mesh.materials]
        used = np.array(slots)[column(mesh.polygons, 'material_index', 1, 'i4')]
        original = np.array([SPLIT.get(slot, slot) for slot in used])
        if not np.array_equal(original, np.array(source['slots'])[source['m']]):
            errors.append(f'FBX {name}: a triangle left its material family')
        # Quads may be cut and ordered differently in the export, so compare which UVs every vertex carries.
        exported = uv_points(column(mesh.loops, 'vertex_index', 1, 'i4'), column(mesh.uv_layers[0].data, 'uv', 2, 'f4'))
        approved = uv_points(source['loop_v'], source['uv'])
        stray = len(exported ^ approved)
        if len(mesh.uv_layers) != 1 or stray:
            errors.append(f'FBX {name}: {stray} vertex UVs differ')
        out[name] = dict(maxPositionDeltaMm=round(delta, 6), triangles=len(mesh.polygons), changedVertexUvs=stray,
                         sections={slot: int((used == slot).sum()) for slot in sorted(set(used))})
    return out


def main():
    errors = []
    old, new = snapshot(SOURCE), snapshot(RIG)
    names = [row[0] for row in new['joints']]
    meshes = {name: compare_mesh(name, old['meshes'][name], new['meshes'][name], names, errors) for name in MESHES}
    report = dict(schemaVersion=1, source=SOURCE.relative_to(ROOT).as_posix(), rig=RIG.relative_to(ROOT).as_posix(),
                  sha256={p.name: sha(p.read_bytes()) for p in (SOURCE, RIG, FBX)}, meshes=meshes,
                  joints=compare_joints(old['joints'], new['joints'], errors),
                  textures=textures(old['images'], new['images'], errors), fbx=fbx_mesh(old['meshes'], errors),
                  limitMm=LIMIT_MM, errors=errors, passed=not errors)
    REPORT.write_text(json.dumps(report, indent=2) + '\n', encoding='utf8')
    print('HERO costume proof', 'PASSED' if not errors else 'FAILED', json.dumps(dict(meshes=meshes, errors=errors)))
    if errors:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
