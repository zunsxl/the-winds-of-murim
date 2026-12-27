"""Helpers for everyone who touches a mesh after the face got its shapes.

    face_keys.sync(ctx.body)            after moving vertices: the shapes keep their offsets
    roots = face_keys.roots(ctx, points)
    face_keys.carry(ctx, obj, roots)    shapes for cards or cords that hang on the skin

Blender shows the Basis key and not the mesh vertices once shape keys exist, so
a stage that only writes vertices would lose its work without sync().
"""
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

import core


def read(block):
    co = np.empty(3*len(block.data), 'f')
    block.data.foreach_get('co', co)
    return co.reshape(-1, 3).astype('d')


def write(block, co):
    block.data.foreach_set('co', np.asarray(co, 'f').ravel())


def sync(obj):
    """Shift every key so that the Basis equals the mesh vertices. Returns the largest shift in metres."""
    keys = obj.data.shape_keys
    if keys is None:
        return 0.
    shift = core.vertices(obj) - read(keys.reference_key)
    most = float(np.linalg.norm(shift, axis=1).max())
    if most > 1e-7:
        for block in keys.key_blocks:
            write(block, read(block) + shift)
        obj.data.update()
    return most


def rest(obj):
    """Switch every shape off. Blender 5.2 creates keys with value 1."""
    keys = obj.data.shape_keys
    for block in keys.key_blocks[1:] if keys else ():
        block.slider_min, block.slider_max = 0., 1.
        block.value = 0.


def roots(ctx, points, reach=.02):
    """The skin under bind-pose points: three body vertices and their shares for each. No hold beyond `reach` metres."""
    v = core.vertices(ctx.body)
    mesh = ctx.body.data
    mesh.calc_loop_triangles()
    tri = np.empty(3*len(mesh.loop_triangles), 'i')
    mesh.loop_triangles.foreach_get('vertices', tri)
    tri = tri.reshape(-1, 3)
    tree = BVHTree.FromPolygons(v.tolist(), tri.tolist(), all_triangles=True)
    ids, share = np.zeros((len(points), 3), int), np.zeros((len(points), 3))
    for k, p in enumerate(np.asarray(points, 'd')):
        hit, _, face, _ = tree.find_nearest(Vector(p), reach)
        if face is None:
            continue
        a, b, c = v[tri[face]]
        n = np.cross(b - a, c - a)
        area, hit = max(n@n, 1e-20), np.array(hit)
        ids[k] = tri[face]
        share[k] = np.cross(c - b, hit - b)@n/area, np.cross(a - c, hit - c)@n/area, np.cross(b - a, hit - a)@n/area
    return ids, share


def carry(ctx, obj, held, amount=None, names=None):
    """Copy the body's shapes to an object that hangs on the skin.

    `held` comes from roots(), one row per vertex of the object. Give all vertices
    of one card the root of that card, so that it swings as one piece. `amount`
    fades the pull per vertex. Hair cards have hair.follow for the same work.
    """
    keys, (ids, share) = ctx.body.data.shape_keys, held
    amount = np.ones(len(ids)) if amount is None else np.asarray(amount, 'd')
    base, here = read(keys.reference_key), core.vertices(obj)
    if obj.data.shape_keys is None:
        obj.shape_key_add(name='Basis', from_mix=False)
    made = []
    for block in keys.key_blocks[1:]:
        if (names and block.name not in names) or block.name in obj.data.shape_keys.key_blocks:
            continue
        move = ((read(block) - base)[ids]*share[..., None]).sum(1)*amount[:, None]
        if np.abs(move).max() < 1e-5:
            continue
        write(obj.shape_key_add(name=block.name, from_mix=False), here + move)
        made.append(block.name)
    rest(obj)
    return made


def wearers(ctx):
    """Every object of the person that has face shapes."""
    return [o for o in ctx.arm.children if o.type == 'MESH' and o.data.shape_keys]


def pose(ctx, values):
    """Set shapes by name on every part at once. Names left out go to 0."""
    for obj in wearers(ctx):
        for block in obj.data.shape_keys.key_blocks[1:]:
            block.value = values.get(block.name, 0.)
    bpy.context.view_layer.update()
