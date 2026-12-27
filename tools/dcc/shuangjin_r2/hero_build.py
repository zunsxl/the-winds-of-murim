"""Assemble Hua Yan from the pinned study. Run in Blender 5.2.

    python -B slot.py blender hero_dump.py       the pinned mesh as arrays, once
    python -B hero_part.py                       which triangles are the moulded back hair, once
    python -B hero_maps.py                       her atlas
    python -B hero_groom.py                      her hair cards
    python -B slot.py blender hero_build.py -- --views portrait face --folder hero --lock
    python -B hero_lock.py                       proof for the textures

Writes Saved/ShuangjinR2/hero/stage/25.blend.
"""
import argparse
from pathlib import Path
import sys
import time

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import core
import face
import hero_check
import hero_core as hc
import hero_face
import hero_marks as hm

SLOT_OF = np.array((0, 0, 0, 0, 1, 2))      # material of each approved slot


def open_hero():
    """The pinned scene under the names of this pass, with every image taken from the working maps."""
    bpy.ops.wm.open_mainfile(filepath=str(hc.SOURCE), load_ui=False, use_scripts=False)
    arm = bpy.data.objects['Armature']
    body = bpy.data.objects['BodyClean']
    body.name = body.data.name = hc.STEM + '_Body'
    ctx = core.Context(hm.PERSON, bpy.context.scene, body.users_collection[0], arm, body, None,
                       bpy.data.objects['HuaYan_Lashes'])
    for image in bpy.data.images:
        path = hc.MAPS / (image.name.split('.')[0] + '.png')
        if path.is_file():
            image.unpack(method='REMOVE') if image.packed_file else None
            image.filepath = str(path)
            image.reload()
    return ctx


def pixels(name):
    """An image of her set as rows from the bottom, 0 to 1."""
    image = next(i for i in bpy.data.images if i.name.split('.')[0] == name)
    out = np.empty(len(image.pixels), 'f')
    image.pixels.foreach_get(out)
    return out.reshape(image.size[1], image.size[0], -1)


def tones(skin, slots):
    """Mask colour under every body vertex: red skin, green eye, blue hair."""
    mask = pixels('T_HuaYan_Body_MSK')
    h, w = mask.shape[:2]
    out = np.zeros((len(skin.v), 3))
    body = slots[skin.mat] < hc.JEWELRY
    at = (skin.uv[body].reshape(-1, 2)*(w, h)).astype(int)
    out[skin.tri[body].ravel()] = mask[at[:, 1].clip(0, h-1), at[:, 0].clip(0, w-1), :3]
    return out


def settle_normals(mesh, want, own, enough=.02):
    """Bring the corners `own` to the normals `want` where Blender's way of storing them loses more than `enough` degrees.

    A custom normal is kept as two short numbers, a bearing and a tilt from the plain normal of its fan. Blender drops
    a tilt under .8 degrees when it stores one, though it reads such values well. So the numbers are searched here.
    Returns the corners that still miss.
    """
    n = len(want)
    unit = lambda a: a/np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-12)
    want = unit(want.astype('d'))
    vertex, now, code = np.empty(n, 'i'), np.empty(3*n, 'f'), np.empty(2*n, 'i')
    mesh.loops.foreach_get('vertex_index', vertex)

    def error():
        mesh.corner_normals.foreach_get('vector', now)
        gap = np.linalg.norm(unit(now.reshape(-1, 3).astype('d')) - want, axis=1)
        return np.degrees(2.*np.arcsin((gap*.5).clip(0., 1.)))

    off = error()
    poor = np.flatnonzero(own & (off > enough))
    if not len(poor):
        return poor
    store = mesh.attributes['custom_normal'].data
    store.foreach_get('value', code)
    code = code.reshape(-1, 2)
    # Corners of one fan share their numbers and their normal, and move together.
    shown = now.reshape(-1, 3).copy()
    fans = []
    for k in poor:
        fan = np.flatnonzero((vertex == vertex[k]) & (code == code[k]).all(1) & (abs(shown - shown[k]).max(1) < 1e-5))
        if not any(fan[0] == f[0] for f in fans):
            fans.append(fan)
    best = np.array([code[f[0]] for f in fans])
    judge = lambda e: np.array([e[f][own[f]].max() for f in fans])
    least = judge(off)
    before = least.max()

    def attempt(value):
        nonlocal best, least
        value = value.clip(-32767, 32767)
        value[value[:, 0] == 0, 0] = 1                      # a bearing of 0 means no custom normal
        for f, x in zip(fans, value):
            code[f] = x
        store.foreach_set('value', code.ravel())
        mesh.update()
        e = judge(error())
        better = e < least
        best, least = np.where(better[:, None], value, best), np.where(better, e, least)

    for tilt in (8, 16, 32, 64, 128, 256, 512):
        for bearing in range(-32000, 32001, 4000):
            attempt(np.tile((bearing or 1, tilt), (len(fans), 1)))
    for step in (2048, 1024, 512, 256, 128, 64, 32, 16, 8, 4, 2, 1):
        for move in ((step, 0), (-step, 0), (0, max(step//32, 1)), (0, -max(step//32, 1))):
            attempt(best + move)
    least[:] = np.inf
    attempt(best.copy())
    print(f'HERO normals: {len(fans)} fans set by hand, worst {before:.4f} degrees before and {least.max():.4f} after', flush=True)
    return np.flatnonzero(own & (error() > enough))


def part_corners(mesh, corners):
    """Sharpen both edges at each corner of a triangle, so that it no longer shares a fan with its neighbours.

    Blender ignores a custom normal where the plain normal of the fan runs along one of its edges. A corner alone
    has the normal of its face, which never does.
    """
    for k in corners.tolist():
        for loop in (k, k - k % 3 + (k % 3 + 2) % 3):
            mesh.edges[mesh.loops[loop].edge_index].use_edge_sharp = True


def write_body(ctx, skin, slots, normals, d):
    """Fill the body object. What no cut touched gets its pinned corner normals and weights to the last bit."""
    mesh = ctx.body.data
    names = [g.name for g in ctx.body.vertex_groups]
    kind = slots[skin.mat]
    face.fill(mesh, skin.v, skin.tri, skin.uv, SLOT_OF[kind])
    for name, value in (('source_slot', kind), ('source_triangle', skin.mat)):
        layer = mesh.attributes.get(name) or mesh.attributes.new(name, 'INT', 'FACE')
        layer.data.foreach_set('value', value.astype('i'))
    corner = normals[skin.tri]
    same = (skin.v[skin.tri] == d['body_v'][d['body_tri'][skin.mat]]).all((1, 2))
    same &= ((corner*d['body_normal'][skin.mat]).sum(2) > np.cos(np.radians(.3))).all(1)
    corner[same] = d['body_normal'][skin.mat[same]]
    corner = corner.reshape(-1, 3)
    own = np.repeat(same, 3)
    for _ in range(3):
        mesh.normals_split_custom_set(corner.tolist())
        missed = settle_normals(mesh, corner, own)
        if not len(missed):
            break
        print('HERO normals: parted corners', missed.tolist(), flush=True)
        part_corners(mesh, missed)
    weights = skin.w[:, :len(names)].copy()
    many = np.flatnonzero((weights > 0.).sum(1) > 4)        # new points between two old ones
    top = np.sort(weights[many], 1)[:, -4][:, None]
    weights[many] *= weights[many] >= top
    weights[many] /= weights[many].sum(1, keepdims=True)
    groups = ctx.body.vertex_groups
    for name in names:                                      # clearing the mesh may have dropped them
        groups.get(name) or groups.new(name=name)
    for g, name in enumerate(names):
        rows = np.flatnonzero(weights[:, g] > 0.)
        for k, value in zip(rows.tolist(), weights[rows, g].tolist()):
            groups[name].add((k,), value, 'REPLACE')


def ease(ctx):
    """Put the eased weights of hero_ease.py on bare skin. Every place has to be found again, or the file belongs to another body."""
    with np.load(hc.EASE) as data:
        p, joint, weight = data['p'], data['joint'].tolist(), data['w'].astype('d').tolist()
    mesh, groups = ctx.body.data, ctx.body.vertex_groups
    v = np.empty(3*len(mesh.vertices), 'f')
    mesh.vertices.foreach_get('co', v)
    key = lambda q: list(map(tuple, np.rint(np.asarray(q, 'd').reshape(-1, 3)*1e6).astype('i8').tolist()))
    row = {k: i for i, k in enumerate(key(p))}
    found = [(n, row[k]) for n, k in enumerate(key(v)) if k in row]
    if len({i for _, i in found}) != len(p):
        raise ValueError(f'ease.npz fits another body: {len({i for _, i in found})} of {len(p)} places found. Run hero_ease.py again')
    for n, i in found:
        for g in [g.group for g in mesh.vertices[n].groups]:
            groups[g].remove((n,))
        for name, value in zip(joint[i], weight[i]):
            if value > 0.:
                groups[name].add((n,), value, 'REPLACE')
    print(f'HERO eased the weights of {len(found)} points of bare skin', flush=True)


def trim_lashes(ctx, d):
    """Take the first pass's lash tubes out of the strand object and leave its loose hair."""
    lash = np.isclose(d['lash_dye'][:, :3], (.03189, .01228, .01161), atol=5e-5).all(1)
    obj = ctx.fibres
    if len(obj.data.vertices) != len(lash):
        raise ValueError('The strand object is not the pinned one')
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[k] for k in np.flatnonzero(lash)], context='VERTS')
    bm.to_mesh(obj.data)
    bm.free()
    obj.name = obj.data.name = hc.STEM + '_Strands'


def build(hair=True, eased=True):
    start = time.time()
    d = hc.dump()
    slots = hc.source_slots(d)
    ctx = open_hero()
    skin, head = hero_face.load(d)
    if hair and core.owns('hero_hair'):
        import hero_hair
        hero_hair.clear(skin, slots, d)
    locked = hc.locked(d)
    work = hero_face.prepare(ctx, skin, head, slots, locked)
    print(f'HERO mesh {time.time() - start:.1f} s, eyes at depth', [round(e.back, 1) for e in work.eyes], flush=True)
    write_body(ctx, skin, slots, hero_face.shade(work), d)
    np.savez(hc.SURFACE, v=skin.v, tri=skin.tri, slot=slots[skin.mat])
    hero_check.dump(ctx)
    if eased and hc.EASE.is_file():
        ease(ctx)
    face.seat_eyes(ctx, work)
    hero_face.look(ctx, work)
    hero_face.waterline(ctx, work)
    face.grow_lashes(ctx, work)
    face.fill_mouth(ctx, work)
    hero_face.ride(ctx, work)
    still = np.zeros(len(skin.v), bool)
    still[skin.tri[locked[skin.mat] | (slots[skin.mat] == hc.CARDS)]] = True
    hero_face.express(ctx, work, tones(skin, slots), still)
    trim_lashes(ctx, d)
    if hair and core.owns('hero_hair'):
        hero_hair.grow(ctx)
    print(f'HERO built {time.time() - start:.1f} s, body triangles {len(skin.tri)}', flush=True)
    return ctx


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--no-hair', action='store_true', help='Leave the moulded back hair as it is')
    ap.add_argument('--pinned-weights', action='store_true', help='Keep the pinned weights of her bare skin, without hero_ease.py')
    ap.add_argument('--views', nargs='*', default=[])
    ap.add_argument('--pose', nargs='*', default=[], help='Poses as in hero_views.py, shot after the views')
    ap.add_argument('--pose-views', nargs='*', default=['turn0', 'turn45'])
    ap.add_argument('--lock', action='store_true', help='Prove at the end that the costume is the pinned one')
    ap.add_argument('--role', default='unknown', help='What this computer is in the team. Deliveries come from the "render station"')
    ap.add_argument('--folder', default='hero')
    ap.add_argument('--samples', type=int, default=48)
    ap.add_argument('--pixels', type=int, default=1440)
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    import hero_views
    import studio
    studio.setup()
    ctx = build(not args.no_hair, not args.pinned_weights)
    ctx.scene['built_with'], ctx.scene['built_role'] = bpy.app.version_string, args.role      # hero_deliver.py reads them back
    ctx.scene['built_weights'] = hc.stamp(not args.pinned_weights)
    core.save(ctx, hc.HERE / 'stage' / '25.blend')
    if args.views:
        hero_views.device()
        hero_views.shoot(args.views, args.folder, args.samples, args.pixels)
    if args.pose:
        hero_views.device()
        hero_views.act(args.pose, args.pose_views, args.folder)
    if args.lock:
        import hero_lock
        hero_lock.mesh()


if __name__ == '__main__':
    main()
