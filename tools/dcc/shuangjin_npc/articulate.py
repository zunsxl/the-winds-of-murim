"""Load the locally retopologized hands and pose their measured joints."""
from math import radians
import numpy as np

from figure import suffix, unit


# Total additional flexion (degrees) of the four fingers, from index to
# little finger, then a signed left/right bias. A rope or tool hand rests
# more closed than a hand used to part threads or hold a writing brush.
FLEX = {
    'Porter':       (38, 51, 57, 61,  5),
    'Pilot':        (36, 52, 65, 67, -7),
    'Shipwright':   (47, 58, 63, 60,  6),
    'Runner':       (27, 39, 47, 51, -5),
    'TeaFactor':    (22, 35, 44, 43,  4),
    'FishSeller':   (12, 23, 35, 41, -4),
    'Dyer':         (25, 42, 47, 55,  6),
    'Cook':         (36, 43, 54, 57, -5),
    'Inspector':    (22, 33, 43, 46,  4),
    'Scribe':       (15, 20, 35, 42, -3),
    'Constable':    (37, 49, 55, 54, -6),
    'Broker':       (27, 32, 41, 47,  4),
    'TeaHost':      (20, 31, 40, 48, -3),
    'LanternMaker': (24, 39, 51, 54,  6),
    'Instructor':   (25, 35, 39, 43, -4),
    'Escort':       (41, 56, 58, 64,  7),
    'Orchard':      (32, 44, 55, 64, -6),
    'Weaver':       (19, 33, 49, 52,  7),
    'Mender':       (29, 46, 58, 55, -7),
    'WaterCarrier': (16, 27, 38, 43,  4),
    'Florist':      (24, 34, 45, 52, -5),
    'Attendant':    (20, 31, 38, 41, -3),
    'SignalKeeper': (32, 44, 51, 56,  7),
    'Watchman':     (38, 52, 61, 63, -6),
}


def rotations(f, side, belt, welcome, formal):
    """Yield rest-space axes and angles. No changes to the wrist or bind pose."""
    wr, tip = f.arms[side][-2:]
    along = unit(tip - wr)
    dorsal = side * unit(np.cross((0., -1., 0.), along))
    flex = np.cross(along, -dorsal)
    *angles, bias = FLEX[f.p.key]
    load = side * bias
    ease = .57 if welcome else .67 if formal else .74 if belt else 1.
    if f.p.i==20 and belt:
        angles, ease = (32, 44, 51, 54), .915
    # Slight transverse cup on the mobile ulnar side of the palm. Keep
    # the index metacarpal fixed and leave the webs almost unsplayed.
    cup = ease * (angles[3] + load) / 65.
    for n, digit in enumerate(('index', 'middle', 'ring', 'pinky')):
        if n >= 2:
            yield digit + '_metacarpal', flex, (1.4 if n == 2 else 3.1) * cup
        total = ease * (angles[n] + load)
        # Break the straight knuckle line. Most movement comes from the PIP,
        # with less at the nail and a softer first knuckle on precision grips.
        mcp = (.24, .28, .30, .27)[n] + .002 * load
        dip = (.205, .22, .235, .25)[n]
        for j, share in enumerate((mcp, 1. - mcp - dip, dip), 1):
            yield f'{digit}_0{j}', flex, total * share
    # The thumb's nail faces across the palm. Fold its last two joints
    # towards the index while the saddle joint draws the pad palmward.
    thumb = ease * (angles[0] + load) / 45.
    yield 'thumb_01', flex, 3.8 * thumb
    yield 'thumb_02', side * dorsal, 4. * thumb
    yield 'thumb_03', side * dorsal, 8. * thumb


def relax(arm, f, side, rotate, belt, welcome, formal):
    from mathutils import Quaternion
    for name, axis, degrees in rotations(f, side, belt, welcome, formal):
        rotate(arm, name + suffix(side), Quaternion(tuple(axis), radians(degrees)))


def create(collection, figure, vertices):
    import bpy
    from survey import WORK
    import studio
    data = np.load(WORK / f'hands_{figure.p.i:02d}.npz')
    v = data['v']
    keep = data['original']
    # Only the hand transition rings may have moved during surface relaxation.
    changed = np.linalg.norm(v[:len(keep)] - figure.v[keep], axis=1) > .000001
    region = figure.v[keep[changed]]
    wrists = np.array([a[2] for a in figure.arms.values()])
    if np.any(np.linalg.norm(region[:, None] - wrists, axis=2).min(axis=1) > .114):
        raise ValueError('Hand fitting does not match the selected sculpt')
    v[:len(keep)] += vertices[keep] - figure.v[keep]
    tri, uv = data['tri'], data['uv']
    # Split only the UVs and the material. Skinning and contour vertices
    # remain shared with the rest of the head.
    face = np.load(WORK / f'face_{figure.p.i:02d}.npz')
    patches = face['indices']
    if not np.array_equal(uv[patches], face['original']):
        raise ValueError('Rebake the face after changing body UVs')
    uv[patches] = face['uv']
    mesh = bpy.data.meshes.new(figure.p.stem + '_Body')
    mesh.vertices.add(len(v))
    mesh.vertices.foreach_set('co', v.ravel())
    mesh.loops.add(3*len(tri))
    mesh.loops.foreach_set('vertex_index', tri.ravel())
    mesh.polygons.add(len(tri))
    mesh.polygons.foreach_set('loop_start', np.arange(0,3*len(tri),3,dtype='i'))
    mesh.polygons.foreach_set('use_smooth', np.ones(len(tri),dtype=bool))
    mesh.update(calc_edges=True)
    mesh.uv_layers.new(name='UVMap').uv.foreach_set('vector', uv.ravel())
    if mesh.validate(clean_customdata=False):
        raise ValueError('Unexpected correction in rebuilt skin')
    mesh.materials.append(studio.resident_material(figure.p))
    mesh.materials.append(studio.resident_material(figure.p, facial=True))
    slot = np.zeros(len(tri), dtype='i')
    slot[patches] = 1
    mesh.polygons.foreach_set('material_index', slot)
    obj = bpy.data.objects.new(mesh.name, mesh)
    collection.objects.link(obj)
    mesh.update()
    for row, side in zip(data['guides'], (1,-1)):
        for digit, guides in zip(('thumb','index','middle','ring','pinky'),row):
            figure.fingers[side,digit] = guides
            for i, (a,b) in enumerate(zip(guides,guides[1:]),1):
                name = f'{digit}_0{i}' + suffix(side)
                figure.bones[name] = (figure.bones[name][0],a,b)
            if digit != 'thumb':
                meta = digit + '_metacarpal' + suffix(side)
                figure.bones[meta] = (*figure.bones[meta][:2], guides[0])
    return obj
