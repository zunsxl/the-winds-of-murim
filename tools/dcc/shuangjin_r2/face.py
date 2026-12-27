"""Stage 1: real eyes, lids, lashes, mouth and face shapes on one person.

The skin keeps its texture coordinates and its front view. Per-person values
come from cast/<NN>/face.json, and cast/<NN>/face.py may offer adjust(ctx, work).
"""
from dataclasses import dataclass, field

import bpy
import numpy as np

import core
import face_chart as fc
import face_eyes
import face_materials
import face_mesh
import face_mouth
import face_shapes

SHADE = np.array((.10, .045, .032))         # what light is left under a lid
WATER = np.array((.80, .66, .61, .85))      # the tear line hardly darkens the lid and only glints softly


@dataclass
class Work:
    """What the later steps and the rig need to know about one head."""
    head: object
    skin: object
    settings: dict
    eyes: list = field(default_factory=list)
    lids: list = field(default_factory=list)       # vertex numbers of the rings around each eye
    mouth: object = None                            # and around the lips
    lining: object = None                           # rows behind the lips, chart units
    lips: object = None                             # relief of the closed lips
    face: object = None                             # the solved shapes, see face_shapes.Face
    parts: dict = field(default_factory=dict)


def read(ctx):
    mesh = ctx.body.data
    mesh.calc_loop_triangles()
    n = len(mesh.loop_triangles)
    tri, loops, mat = np.empty(3*n, 'i'), np.empty(3*n, 'i'), np.empty(n, 'i')
    mesh.loop_triangles.foreach_get('vertices', tri)
    mesh.loop_triangles.foreach_get('loops', loops)
    mesh.loop_triangles.foreach_get('material_index', mat)
    uv = np.empty(2*len(mesh.loops), 'f')
    mesh.uv_layers[0].data.foreach_get('uv', uv)
    weights = np.zeros((len(mesh.vertices), len(ctx.body.vertex_groups)))
    for v in mesh.vertices:
        for g in v.groups:
            weights[v.index, g.group] = g.weight
    v = core.vertices(ctx.body)
    skin = face_mesh.Skin(v, tri.reshape(-1, 3).astype('i8'), uv.reshape(-1, 2)[loops].reshape(-1, 3, 2).astype('d'),
                          mat.astype('i8'), weights)
    head = fc.Head(ctx.p, v.copy(), skin.tri, skin.uv, skin.mat == 1, fc.origin(ctx.p, v))
    return head, skin


def weigh(obj, weights, names):
    """At most four influences per vertex, normalised, written group by group."""
    order = np.argsort(-weights, 1)[:, :4]
    top = np.take_along_axis(weights, order, 1)
    top[top < 1e-3] = 0.
    top /= top.sum(1, keepdims=True)
    for g, name in enumerate(names):
        group = obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)
        rows, cols = np.nonzero((order == g) & (top > 0.))
        value = top[rows, cols]
        full = rows[value > .99999]
        if len(full):
            group.add(full.tolist(), 1., 'REPLACE')
        for v, w in zip(rows[value <= .99999].tolist(), value[value <= .99999].tolist()):
            group.add((v,), w, 'REPLACE')


def fill(mesh, v, tri, uv, mat, dye=None):
    mesh.clear_geometry()
    mesh.from_pydata(v.astype('f').tolist(), [], tri.tolist())
    mesh.polygons.foreach_set('use_smooth', np.ones(len(tri), bool))
    mesh.polygons.foreach_set('material_index', np.asarray(mat, 'i'))
    mesh.uv_layers.new(name='UVMap').data.foreach_set('uv', np.asarray(uv, 'f').ravel())
    if dye is not None:
        layer = mesh.color_attributes.new('Dye', 'FLOAT_COLOR', 'POINT')
        layer.data.foreach_set('color', np.asarray(dye, 'f').ravel())
        mesh.color_attributes.active_color = layer
    if mesh.validate(verbose=True, clean_customdata=False):
        raise ValueError('Unexpected topology on ' + mesh.name)
    mesh.update()


def piece(ctx, part, v, tri, uv, mat, slots, dye=None, weights=None):
    """Add a skinned object that rides on the head bone unless weights are given."""
    name = ctx.name(part)
    mesh = bpy.data.meshes.new(name)
    fill(mesh, v, tri, uv, mat, dye)
    for slot in slots:
        mesh.materials.append(face_materials.get(ctx.p, slot))
    obj = bpy.data.objects.new(name, mesh)
    ctx.link(obj)
    if weights is None:
        obj.vertex_groups.new(name='head').add(range(len(v)), 1., 'REPLACE')
    return obj


FLESH = (186., 122., 108.)                      # the corner patch of the eye atlas


def linear(srgb):
    c = np.asarray(srgb, 'd')/255.
    return np.where(c > .04045, ((c + .055)/1.055)**2.4, c/12.92)


def seat_eyes(ctx, work):
    """Build both eyeballs, their film, tear line and corners as one object."""
    head, s = work.head, work.settings
    points, tris, uvs, mats, dyes = [], [], [], [], []
    colour = linear(s.get('iris', (104., 64., 34.)))
    work.parts['eyes'] = []

    def add(q, faces, uv, slot, dye, kind, eye, **extra):
        first = sum(map(len, points))
        points.append(q)
        tris.append(faces + first)
        uvs.append(uv[faces])
        mats.append(np.full(len(faces), slot))
        dyes.append(np.broadcast_to(np.append(dye, 0.) if np.ndim(dye) == 1 else dye, (len(q), 4)))
        work.parts['eyes'].append(dict(kind=kind, eye=eye, ids=np.arange(first, first + len(q)), q=np.array(q), **extra))

    for eye, lid in zip(work.eyes, work.lids):
        rows = head.to_chart(work.skin.v[lid])
        q, faces, uv, flag = face_eyes.ball(eye, s.get('iris_tile', 0), s.get('sclera_tile', 0))
        dye = np.ones((len(q), 4))
        dye[:, 3] = 0.
        ring = np.flatnonzero(flag)
        iris = ring[ring < 8*32]
        # The lid shades the upper half of the iris and the cornea bends light onto the lower half.
        low = ((q[iris, 1] - eye.centre[1])/eye.iris).clip(-1., 1.)
        dye[iris, :3] = colour*(.72 + .55*low + .13*abs(low))[:, None]
        cover = eye.cover = cover_of(work, eye, rows[0])
        add(cover(q), faces, uv, 0, dye, 'ball', eye, whole=q)
        q, faces, uv, shade = face_eyes.film(eye, rows[0])
        add(cover(q), faces, uv, 1, np.column_stack((np.broadcast_to(SHADE, (len(q), 3)), shade)), 'film', eye)
        q, faces, uv, loop = face_eyes.tear(eye, rows[0], rows[1])
        add(q, turned(q, faces), uv, 1, np.tile(WATER, (len(q), 1)), 'tear', eye, loop=loop)
        q, faces, uv, upper, lower, blend = face_eyes.caruncle(eye, rows[0])
        dye = np.zeros((len(q), 4))
        tones = np.array(((126., 108., 98.), (122., 88., 78.), (108., 64., 55.)))
        for k in range(3):
            dye[:, k] = np.interp(blend[:, 0], (0., .5, 1.), linear(tones)[:, k])/linear(FLESH)[k]*blend[:, 1]
        add(q, turned(q, faces), uv, 0, dye, 'corner', eye, upper=upper, lower=lower)
    v = head.to_world(np.vstack(points))
    return piece(ctx, 'Eyes', v, np.vstack(tris), np.concatenate(uvs), np.concatenate(mats),
                 ('Eye', 'EyeWet'), np.vstack(dyes))


def cover_of(work, eye, edge):
    low, high = eye.centre - eye.radius - 6., eye.centre + eye.radius + 6.
    return face_eyes.Cover(face_mesh.Front(work.head, work.skin, (*low, *high), 4), edge[:, :2])


def turned(q, faces):
    """Turn an open strip towards the viewer. The chart mirrors the world, so front faces turn clockwise."""
    a, b, c = q[faces].transpose(1, 0, 2)
    area = (b[:, 0]-a[:, 0])*(c[:, 1]-a[:, 1]) - (b[:, 1]-a[:, 1])*(c[:, 0]-a[:, 0])
    return faces[:, ::-1] if area.sum() > 0 else faces


def grow_lashes(ctx, work):
    s = work.settings
    length, count, curl = s.get('lash', 4.6), s.get('lash_count', 30), s.get('lash_curl', .55)
    points, tris, uvs, roots = [], [], [], []
    for eye, lid in zip(work.eyes, work.lids):
        rows = work.head.to_chart(work.skin.v[lid])
        q, faces, uv, root = face_eyes.lashes(eye, rows[0], rows[1], 900 + 2*ctx.p.i + eye.side, length, count, curl)
        tris.append(faces + sum(map(len, points)))
        points.append(q)
        uvs.append(uv[faces])
        roots.append(np.column_stack((root, np.full(len(q), eye.side))))
    work.parts['lashes'] = np.vstack(points), np.vstack(roots)
    tri = np.vstack(tris)
    tint = s.get('lash_dye', (1., 1., 1.))
    dye = np.broadcast_to(np.append(tint, 0.), (sum(map(len, points)), 4))
    return piece(ctx, 'Lashes', work.head.to_world(np.vstack(points)), tri, np.concatenate(uvs),
                 np.zeros(len(tri)), ('Lash',), dye)


def prepare(ctx):
    """Mesh work on plain arrays. Nothing in the scene changes yet."""
    s = ctx.settings('face')
    head, skin = read(ctx)
    work = Work(head, skin, s)
    face_mesh.mend(head, skin, s.get('mend', ()))
    face_mesh.refine(skin, np.flatnonzero(skin.mat == 1))
    work.eyes = face_eyes.measure(ctx.p.i, s)
    if 'fine' in s:
        face_mesh.shorten(head, skin, [face_eyes.rim(eye) for eye in work.eyes], s['fine'])
    for eye in work.eyes:
        loop = face_eyes.rim(eye)
        eye.sheet = face_mesh.Front(head, skin, (*(loop.min(0) - 30.), *(loop.max(0) + 30.)))
        work.lids.append(face_eyes.cut(head, skin, eye, s))
    work.mouth, work.lining, work.lips = face_mouth.cut(head, skin, ctx.p.i, s)
    ids = skin.compact()
    work.mouth = ids[work.mouth]
    for eye, k in zip(work.eyes, range(2)):
        work.lids[k] = ids[work.lids[k]]
        eye.back_ids = ids[eye.back_ids]
        del eye.sheet
    return work


def fill_mouth(ctx, work):
    inner = work.parts['mouth'] = face_mouth.interior(ctx.p.i, work.lining, work.lips, work.settings)
    tri = inner['faces']
    dye = np.column_stack((inner['dye'], np.zeros(len(inner['q']))))
    return piece(ctx, 'Mouth', work.head.to_world(inner['q']), tri, inner['uv'][tri], np.zeros(len(tri)), ('Mouth',), dye)


def mask(ctx, skin, ids):
    """Red, green and blue of the MSK maps at body vertices: skin, eye and hair."""
    out = np.zeros((len(skin.v), 3))
    for facial in (False, True):
        image = face_materials.image(face_materials.map_file(ctx.p, 'MSK', facial), True)
        w, h = image.size
        pixels = np.empty(w*h*image.channels, 'f')
        image.pixels.foreach_get(pixels)
        pixels = pixels.reshape(h, w, -1)
        pick = skin.mat == int(facial)
        at = (skin.uv[pick].reshape(-1, 2)*(w, h)).astype(int)
        out[skin.tri[pick].ravel()] = pixels[at[:, 1].clip(0, h-1), at[:, 0].clip(0, w-1), :3]
    return out[ids]


def key(obj, unit, moves, ids=None):
    """Store chart displacements as relative shape keys."""
    base = core.vertices(obj)
    if obj.data.shape_keys is None:
        obj.shape_key_add(name='Basis', from_mix=False)
    for name, move in moves.items():
        co = base.copy()
        co[slice(None) if ids is None else ids] += np.stack((move[:, 0], move[:, 2], -move[:, 1]), 1)*unit
        block = obj.shape_key_add(name=name, from_mix=False)
        block.data.foreach_set('co', co.astype('f').ravel())
        block.slider_min, block.slider_max = 0., 1.
        block.value = 0.                    # Blender 5.2 switches a new key fully on


def express(ctx, work):
    """Build every face shape once on the skin and hand it on to the parts that touch it."""
    q = work.head.to_chart(work.skin.v)
    ids = face_shapes.moving(q)
    face = face_shapes.Face(ctx.p.i, q[ids], mask(ctx, work.skin, ids), work, ids)
    face.made = face.shapes()
    work.face = face
    unit = work.head.unit
    eyes, lashes, mouth = (ctx.object(part) for part in ('Eyes', 'Lashes', 'Mouth'))
    key(ctx.body, unit, face.made, ids)
    key(eyes, unit, face_shapes.eye_shapes(face, work.parts['eyes'], len(eyes.data.vertices)))
    key(lashes, unit, face_shapes.lash_shapes(face, *work.parts['lashes']))
    key(mouth, unit, face_shapes.mouth_shapes(face, work.parts['mouth']))
    return face


def apply(ctx):
    work = prepare(ctx)
    skin, names = work.skin, [g.name for g in ctx.body.vertex_groups]
    fill(ctx.body.data, skin.v, skin.tri, skin.uv, skin.mat)
    weigh(ctx.body, skin.w, names)
    face_materials.bind_body(ctx)
    seat_eyes(ctx, work)
    grow_lashes(ctx, work)
    fill_mouth(ctx, work)
    express(ctx, work)
    adjust = ctx.hook('face')
    if adjust:
        adjust.adjust(ctx, work)
    ctx.notes['face'] = work
