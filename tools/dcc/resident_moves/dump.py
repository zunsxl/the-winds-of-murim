"""Read the packed residents once and keep what the movement tools need, so that they can work without Blender.

    python -B tools/dcc/shuangjin_r2/slot.py blender tools/dcc/resident_moves/dump.py -- --ids 1 2 3

Writes Saved/ResidentMoves/people/NN.npz: joints, rest matrices, the delivered stance, and every mesh with its
weights, triangles, piece names, held props and a colour per point for previews. The packed files stay untouched.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tools/dcc/shuangjin_r2'))
import core  # noqa: E402
import pose  # noqa: E402
from pose_rig import Rig  # noqa: E402

OUT = ROOT / 'Saved/ResidentMoves/people'


def picture(material, cache):
    """The colour map of a material as (height, width, rgb) in display values."""
    if material is None or not material.use_nodes:
        return None
    images = [n.image for n in material.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image]
    found = [i for i in images if '_D.' in i.name or i.name.endswith('_D') or '_DA' in i.name]
    if not found:
        return None
    image = found[0]
    if image.name not in cache:
        wide, high = image.size
        flat = np.empty(wide * high * image.channels, 'f')
        image.pixels.foreach_get(flat)
        cache[image.name] = flat.reshape(high, wide, image.channels)[::4, ::4, :3].copy()
    return cache[image.name]


def colours(obj, cache):
    """One display colour per point: the map at its place, times the dye where the slot is a dyed tile."""
    mesh = obj.data
    count = len(mesh.vertices)
    corner = np.empty(len(mesh.loops), 'i')
    mesh.loops.foreach_get('vertex_index', corner)
    out = np.full((count, 3), .45, 'f')
    uv = np.zeros((len(mesh.loops), 2), 'f')
    if 'UVMap' in mesh.uv_layers:
        mesh.uv_layers['UVMap'].data.foreach_get('uv', uv.ravel())
        flat = np.empty(2 * len(mesh.loops), 'f')
        mesh.uv_layers['UVMap'].data.foreach_get('uv', flat)
        uv = flat.reshape(-1, 2)
    dye = None
    if 'Dye' in mesh.color_attributes:
        flat = np.empty(4 * count, 'f')
        layer = mesh.color_attributes['Dye']
        if layer.domain == 'POINT':
            layer.data.foreach_get('color', flat)
            dye = flat.reshape(-1, 4)[:, :3]
    slot = np.empty(len(mesh.polygons), 'i')
    size = np.empty(len(mesh.polygons), 'i')
    mesh.polygons.foreach_get('material_index', slot)
    mesh.polygons.foreach_get('loop_total', size)
    of = np.repeat(slot, size)
    for k, material in enumerate(mesh.materials):
        mine = of == k
        if not mine.any():
            continue
        points = corner[mine]
        own = material is not None and material.name.split('.')[0].endswith((core_key, core_key + '_Face'))
        shot = picture(material, cache)
        if shot is not None and own:
            high, wide = shot.shape[:2]
            x = np.clip((uv[mine, 0] % 1. * wide).astype(int), 0, wide - 1)
            y = np.clip((uv[mine, 1] % 1. * high).astype(int), 0, high - 1)
            out[points] = shot[y, x]
        elif dye is not None:
            tint = np.clip(dye[points], 0., 1.) ** (1. / 2.2)
            out[points] = tint
    return out


def one(i):
    global core_key
    ctx = core.open_person(i, core.ART / 'rig' / f'{core.stem(core.person(i))}.blend')
    core_key = ctx.p.key
    arm = ctx.arm
    rig = Rig.of(arm).read(arm)
    data = dict(joints=np.array(rig.names), parents=np.array(rig.parent), rest=rig.rest, follow=json.dumps(rig.follow),
                turns=rig.turns, moves=rig.moves, id=i, key=ctx.p.key, stem=core.stem(ctx.p))
    names, cache = [], {}
    for obj in arm.children:
        if obj.type != 'MESH':
            continue
        mesh = obj.data
        part = obj.name.rsplit('_', 1)[-1]
        names.append(part)
        mesh.calc_loop_triangles()
        ids, w = pose.influences(obj, rig)
        tri = np.empty(3 * len(mesh.loop_triangles), 'i')
        mesh.loop_triangles.foreach_get('vertices', tri)
        slot = np.empty(len(mesh.loop_triangles), 'i')
        mesh.loop_triangles.foreach_get('material_index', slot)
        held = np.zeros(len(mesh.vertices), 'i')
        if 'Held' in mesh.attributes:
            mesh.attributes['Held'].data.foreach_get('value', held)
        piece, called = np.full(len(mesh.vertices), -1, 'i'), []
        if 'Piece' in mesh.attributes and 'pieces' in obj:
            mesh.attributes['Piece'].data.foreach_get('value', piece)
            called = json.loads(obj['pieces'])
        data.update({f'{part}_v': core.vertices(obj).astype('f'), f'{part}_tri': tri.reshape(-1, 3), f'{part}_slot': slot.astype('i2'),
                     f'{part}_ids': ids.astype('i2'), f'{part}_w': w.astype('f'), f'{part}_held': held.astype('i1'),
                     f'{part}_piece': piece.astype('i2'), f'{part}_pieces': np.array(called, dtype='<U60'),
                     f'{part}_mats': np.array([m.name if m else '' for m in mesh.materials]),
                     f'{part}_rgb': (255. * np.clip(colours(obj, cache), 0., 1.)).astype('u1')})
    data['parts'] = np.array(names)
    source = core.ART / 'rig' / f'{core.stem(ctx.p)}.blend'
    data['sha256'] = hashlib.sha256(source.read_bytes()).hexdigest()
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT / f'{i:02d}.npz', **data)
    print('DUMPED', i, ctx.p.key, {n: len(data[f'{n}_v']) for n in names}, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--ids', type=int, nargs='+', default=list(range(1, 25)))
    for number in parser.parse_args(sys.argv[sys.argv.index('--') + 1:]).ids:
        one(number)
