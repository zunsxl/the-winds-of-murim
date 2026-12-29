"""Hair, beard and brow cards in place of the moulded shell. Runs in Blender.

apply(ctx)          stage 3 of build.py. Reads the solved groom of hair_groom.py.
reduce(ctx, level)  a lighter Hair mesh for LOD1 or LOD2, on the same rig.
follow(ctx)         copies the face shapes of the body to brows, beards and lashes of hair.
material()          M_SJ2_Hair for our own views. Engine builds the Unreal one from the same maps.

Each card vertex carries its root on the body: point attributes root_v0, root_v1
and root_v2 (body vertices), root_bary (weights), root_at (the place itself) and
root_t (0 at the root, 1 at the tip). Stages that cut the body make root_v stale;
follow() then finds the roots again. Dye.rgb is the dye. Dye.a is the share of grey strands: the material
turns a strand grey where its ID in T_SJ2_Hair_HRT.G is below that share.
"""
from pathlib import Path
import subprocess
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import numpy as np

import core

GROOM = core.WORK / 'hair' / 'groom'
PYTHON = Path.home() / 'AppData/Local/Programs/Python/Python312/python.exe'
LAYERS = ('base', 'lock', 'fly', 'hairline', 'brow')
GREY = (.60, .585, .55)
# Black hair reflects this share of what white hair does. More, and light from behind turns it grey.
SHINE = .08
TINT = (.9, .93, .97)     # Colour of that reflection. The first pass had a cool light on black hair.
ROUGH = (.38, .68)
# Detail levels: share of each layer kept, how much wider the rest grow, rows kept, rails kept.
LEVELS = {
    0: dict(keep=(1., 1., 1., 1., 1.), wide=1., rows=1, flat=False),
    1: dict(keep=(.8, .5, 0., .5, .6), wide=1.3, rows=2, flat=True),
    2: dict(keep=(.42, .1, 0., 0., .34), wide=1.75, rows=4, flat=True),
}
CHAIN = ('head', 'neck_02', 'neck_01', 'spine_05', 'spine_04')


def solved(i):
    path = GROOM / f'{i:02d}.npz'
    mine = core.CAST / f'{i:02d}' / 'hair.json'
    if not mine.is_file():
        return None
    made = path.stat().st_mtime if path.is_file() else 0.
    if made < max(f.stat().st_mtime for f in (mine, core.HERE / 'hair_groom.py', core.HERE / 'hair_atlas.py')):
        # hair_groom.py starts Blender for a missing mesh, and that one would wait for ever for the slot of the Blender it is called from.
        if not (core.WORK / 'hair' / 'mesh' / f'{i:02d}.npz').is_file():
            raise RuntimeError(f'hair/mesh/{i:02d}.npz is missing. Run hair_mesh.py --ids {i} first')
        subprocess.run([str(PYTHON), '-B', str(core.HERE / 'hair_groom.py'), '--ids', str(i)], check=True)
    with np.load(path) as data:
        return {k: data[k] for k in data.files}


def material():
    mat = bpy.data.materials.get('M_SJ2_Hair')
    if mat:
        return mat
    mat = bpy.data.materials.new('M_SJ2_Hair')
    mat.use_nodes = True
    mat.use_backface_culling = False
    tree = mat.node_tree
    shader = tree.nodes.get('Principled BSDF')
    link = tree.links.new

    def node(kind, x, y, **values):
        n = tree.nodes.new('ShaderNode' + kind)
        n.location = x, y
        for key, value in values.items():
            setattr(n, key, value)
        return n

    def image(tag, y):
        n = node('TexImage', -1100, y)
        n.image = bpy.data.images.load(str(core.MAPS / f'T_SJ2_Hair_{tag}.png'), check_existing=True)
        n.image.alpha_mode = 'CHANNEL_PACKED'
        if tag != 'DA':
            n.image.colorspace_settings.name = 'Non-Color'
        return n

    def ramp(value, low, high, a, b, x, y):
        n = node('MapRange', x, y, interpolation_type='SMOOTHSTEP')
        link(value, n.inputs['Value'])
        for key, v in zip(('From Min', 'From Max', 'To Min', 'To Max'), (low, high, a, b)):
            n.inputs[key].default_value = v
        return n.outputs['Result']

    def mix(kind, a, b, factor, x, y):
        n = node('Mix', x, y, data_type='RGBA', blend_type=kind)
        for socket, value in zip((n.inputs[0], n.inputs[6], n.inputs[7]), (factor, a, b)):
            if hasattr(value, 'links'):
                link(value, socket)
            else:
                socket.default_value = value
        return n.outputs[2]

    colour, hrt = image('DA', 400), image('HRT', 0)
    split = node('SeparateColor', -820, 0)
    link(hrt.outputs['Color'], split.inputs[0])
    root, strand, depth = split.outputs
    dye = node('VertexColor', -1100, -330, layer_name='Dye')
    # A strand is grey when its ID falls below the share in the dye's alpha.
    # The first few grey hairs are only part grey, or they would flash white on black.
    less = node('Math', -620, -260, operation='SUBTRACT')
    link(dye.outputs['Alpha'], less.inputs[0])
    link(strand, less.inputs[1])
    turn = node('Math', -440, -260, operation='MULTIPLY')
    link(ramp(less.outputs[0], 0., .04, 0., 1., -620, -420), turn.inputs[0])
    link(ramp(dye.outputs['Alpha'], 0., .5, .3, 1., -620, -560), turn.inputs[1])
    tone = mix('MIX', dye.outputs['Color'], (*GREY, 1.), turn.outputs[0], -240, -200)
    tone = mix('MULTIPLY', tone, colour.outputs['Color'], 1., -60, 100)
    shade = node('Math', -440, 60, operation='MULTIPLY')
    link(ramp(root, 0., .25, .68, 1., -640, 160), shade.inputs[0])
    link(ramp(depth, 0., .9, .62, 1., -640, 20), shade.inputs[1])
    # Pale hair passes light on to its neighbours, so it shades less at the root than black hair.
    pale = node('RGBToBW', -240, -340)
    link(dye.outputs['Color'], pale.inputs[0])
    grey = node('CombineColor', -260, 40)
    for socket in grey.inputs:
        link(shade.outputs[0], socket)
    link(mix('MULTIPLY', tone, grey.outputs[0], ramp(pale.outputs[0], .1, .9, 1., .35, -60, -340), 120, 100),
         shader.inputs['Base Color'])
    link(colour.outputs['Alpha'], shader.inputs['Alpha'])
    # The highlight stretches across the strands, along U.
    way = node('Tangent', 60, -420, direction_type='UV_MAP', uv_map='UVMap')
    link(way.outputs[0], shader.inputs['Tangent'])
    shader.inputs['Anisotropic'].default_value = .75
    link(ramp(strand, 0., 1., *ROUGH, 60, -160), shader.inputs['Roughness'])
    # Lower the level itself. A tint would leave the reflection at grazing angles white.
    level = node('Math', 240, -280, operation='MULTIPLY')
    link(ramp(depth, .1, 1., .05, .3, 60, -280), level.inputs[0])
    link(ramp(pale.outputs[0], .03, .4, SHINE, 1., 60, -520), level.inputs[1])
    link(level.outputs[0], shader.inputs['Specular IOR Level'])
    link(mix('MIX', (*TINT, 1.), (1., 1., 1., 1.), ramp(pale.outputs[0], .03, .4, 0., 1., 60, -700), 240, -700),
         shader.inputs['Specular Tint'])
    return mat


def settle(ctx, data):
    """Move the body's hair forms to their solved places. Face shapes keep their offsets.

    The face stage splits triangles, so a vertex is placed by where it lies on the
    pinned surface and not by its number. Returns how many vertices moved.
    """
    old, new = data['old']*.001 + data['nose'], data['new']*.001 + data['nose']
    step = new-old
    moved = np.linalg.norm(step, axis=1) > 2e-6
    tri = data['tri'][moved[data['tri']].any(1)]
    near = data['tri'][np.isin(data['tri'], tri).any(1)]
    tree = BVHTree.FromPolygons(old.tolist(), near.tolist())
    mesh, here = ctx.body.data, core.vertices(ctx.body)
    facing = np.empty(3*len(here), 'f')
    mesh.vertices.foreach_get('normal', facing)
    facing = facing.reshape(-1, 3)
    low, high = old[tri].min((0, 1))-.004, old[tri].max((0, 1))+.004
    shift = np.zeros_like(here)
    for j in np.flatnonzero(((here > low) & (here < high)).all(1)):
        # A lock may lie on a cheek: take the closest triangle that faces the same way.
        found = [(gap + (0. if normal.dot(Vector(facing[j])) > .2 else .0015), k, point)
                 for point, normal, k, gap in tree.find_nearest_range(Vector(here[j]), .0025)]
        if found:
            _, k, point = min(found, key=lambda q: q[0])
            shift[j] = share(old[near[k]], np.array(point)) @ step[near[k]]
    work = ctx.notes.get('face')
    if work and work.settings.get('settle_lips'):
        import face_keys
        import face_mouth
        lining = face_mouth.settle(shift, work.mouth, work.skin.kin)
        mouth = ctx.object('Mouth')
        points = core.vertices(mouth)
        if len(lining) != (work.parts['mouth']['kind'] == 0).sum():
            raise ValueError('Mouth lining rows changed since the beard fit')
        points[:len(lining)] += lining
        mouth.data.vertices.foreach_set('co', points.astype('f').ravel())
        face_keys.sync(mouth)
    if mesh.shape_keys:
        for block in mesh.shape_keys.key_blocks:
            block.data.foreach_set('co', (_co(block)+shift).astype('f').ravel())
    mesh.vertices.foreach_set('co', (here+shift).astype('f').ravel())
    mesh.update()
    if (data['weld'] >= 0).any():
        close_locks(mesh, new, data['weld'], shift.any(1))
    return int(shift.any(1).sum())


def _fans(lock, faces, by):
    """Faces with one point in a lock, as {face: (that point, its two sides)}, and the faces at every side. Around a skin vertex, faces
    that share an edge to the lock belong to the same pass of a line."""
    joined = {}

    def pass_of(key):
        while joined.setdefault(key, key) != key:
            key = joined[key]
        return key

    for e in by({e for v in lock for e in v.link_edges}):
        skin_side = [v for v in e.verts if v not in lock]
        if len(skin_side) == 1:
            for f in e.link_faces[1:]:
                joined[pass_of((skin_side[0], f))] = pass_of((skin_side[0], e.link_faces[0]))
    fans, meet = {}, {}
    for f in faces:
        inner = [loop for loop in f.loops if loop.vert in lock]
        if len(inner) == 1:
            sides = [pass_of((loop.vert, f)) for loop in (inner[0].link_loop_prev, inner[0].link_loop_next)]
            fans[f] = inner[0].vert, sides
            for side in sides:
                meet.setdefault(side, []).append(f)
    return fans, meet


def _shut(bm, fans, meet):
    """Close every loop round a centre of its own. Returns the new faces by their corners."""
    made = {}
    for part in simple_loops(fans, meet):
        centre = None
        for f in part:
            tip = fans[f][0]
            centre = centre or bm.verts.new(tip.co, tip)
            verts = [centre if v is tip else v for v in f.verts]
            made.setdefault(frozenset(verts), []).append((f, verts))
    for twins in made.values():
        # Two faces back to back on the same corners cancel out.
        for f, verts in twins[:len(twins) % 2]:
            for old, loop in zip(f.loops, bm.faces.new(verts, f).loops):
                loop.copy_from(old)
    return made


def close_locks(mesh, new, weld, moved):
    """Clay locks that shrank to a point: drop their collapsed faces and close the skin.

    A lock can touch the skin along several closed lines, and one line can pass through a
    point twice. Every simple loop gets its own centre, because one for all would leave
    edges with four faces.
    """
    import bmesh
    shut = np.flatnonzero(weld >= 0)
    ends = KDTree(len(shut))
    for k, co in enumerate(new[shut]):
        ends.insert(co, k)
    ends.balance()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    # Sets of Blender's things have another order in every run, for it follows their places in memory. So every walk goes by number.
    lock = {v for v in bm.verts if moved[v.index] and ends.find(v.co)[2] < 2e-5}
    by = lambda things: sorted(things, key=lambda q: q.index)
    faces = by({f for v in lock for f in v.link_faces})
    fans, meet = _fans(lock, faces, by)
    made = _shut(bm, fans, meet)
    rim = {v for key in made for v in key} | {v for f in faces for v in f.verts if v not in lock}
    bmesh.ops.delete(bm, geom=list(lock), context='VERTS')
    bmesh.ops.delete(bm, geom=list({e for v in rim for e in v.link_edges if not e.link_faces}), context='EDGES')
    bmesh.ops.delete(bm, geom=[v for v in rim if v.is_valid and not v.link_faces], context='VERTS')
    bm.verts.index_update()
    bm.faces.index_update()
    slivers(bm, by({f for v in rim if v.is_valid for f in v.link_faces}))
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def slivers(bm, faces):
    """Give area to triangles whose points lie in a row: move the middle one aside by .02 mm, in every face shape."""
    layers = bm.verts.layers.shape.values()
    for f in faces:
        if f.calc_area() > 1e-11:
            continue
        long = max(f.edges, key=lambda e: e.calc_length())
        middle = next(v for v in f.verts if v not in long.verts)
        along = (long.verts[1].co-long.verts[0].co).normalized()
        around = sum((e.other_vert(middle).co-middle.co for e in middle.link_edges if e not in f.edges), Vector())
        aside = around-along*around.dot(along)
        if aside.length > 1e-9:
            move = aside.normalized()*2e-5
            middle.co += move
            for layer in layers:
                middle[layer] += move


def simple_loops(fans, meet):
    """Walk each closed line of faces and cut it wherever it comes back to a point."""
    left = dict.fromkeys(fans)
    while left:
        f = next(iter(left))
        side, trail, points = fans[f][1][0], [], [fans[f][1][0][0]]
        while f in left:
            del left[f]
            a, b = fans[f][1]
            side = b if side == a else a
            trail.append(f)
            if side[0] in points:
                k = points.index(side[0])
                yield trail[k:]
                del trail[k:], points[k+1:]
            else:
                points.append(side[0])
            f = next((g for g in meet[side] if g in left), f)
        if trail:
            yield trail


def crowded(mesh):
    """Edges with more than two faces. The standard allows none on a body."""
    edge = np.empty(len(mesh.loops), 'i')
    mesh.loops.foreach_get('edge_index', edge)
    return int((np.bincount(edge, minlength=len(mesh.edges)) > 2).sum())


def share(corners, p):
    """Barycentric weights of a point on a triangle."""
    a, b, c = corners.astype('d')
    x, *_ = np.linalg.lstsq(np.stack([b-a, c-a], 1), p-a, rcond=None)
    w = np.clip([1.-x.sum(), *x], 0., 1.)
    return w/w.sum()


def retire(ctx):
    """Delete the first pass's hair. Straw, which is far yellower than any hair, belongs to clothing and stays."""
    obj = ctx.fibres
    if obj is None:
        return
    mesh = obj.data
    dye = np.empty(4*len(mesh.vertices), 'f')
    mesh.attributes['Dye'].data.foreach_get('color', dye)
    yellow = dye[::4]-dye[2::4]
    group = obj.vertex_groups.get('head')
    on_head = [any(group and g.group == group.index and g.weight > .2 for g in v.groups) for v in mesh.vertices]
    gone = np.flatnonzero((yellow < .1) | np.array(on_head, bool))
    if len(gone) == len(mesh.vertices):
        bpy.data.objects.remove(obj, do_unlink=True)
        ctx.fibres = None
        return
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[k] for k in gone], context='VERTS')
    bm.to_mesh(mesh)
    bm.free()


def ahead(data):
    """Wide grey cards that grow at the edge of the hair in front, beards too. The skin under them is painted
    in the dark dye and shows as a dark band at a distance when they are left out."""
    chosen = (data['layer'] == 0) & (data['dye'][:, 3] > .1)
    if 'region' not in data or not chosen.any():
        return np.zeros(len(chosen), bool)
    own, tri, root = data['region'] > 0, data['tri'], data['root']
    seam = np.unique(tri[own[tri].any(1) & ~own[tri].all(1)])
    edge = data['new'][seam[own[seam]]]
    chosen &= root[:, 1] < 110.
    chosen[chosen] = np.linalg.norm(root[chosen][:, None]-edge, axis=2).min(1) < 14.
    return chosen


def tops(data, count, each=3):
    """The three cards that reach furthest in every direction above the horizon, flying hairs apart. Without them a knot on the head
    gets lower: 03 lost 4 to 5 mm in LOD1. check.py takes three cards for the outline too."""
    size = data['size'][:, 0]*data['size'][:, 1]
    k = np.arange(count)+.5
    z, turn = k/count, np.pi*(1.+5.**.5)*k
    ways = np.stack((np.sqrt(1.-z*z)*np.cos(turn), np.sqrt(1.-z*z)*np.sin(turn), z))
    far = np.maximum.reduceat(data['p'].astype('d') @ ways, np.r_[0, np.cumsum(size)[:-1]], axis=0)
    far[data['layer'] == LAYERS.index('fly')] = -np.inf
    out = np.zeros(len(size), bool)
    out[np.unique(np.argsort(-far, axis=0)[:each])] = True
    return out


def thin(data, level):
    """Cards of one detail level as grids of points, normals and UVs."""
    plan = LEVELS[level]
    high = tops(data, (0, 400, 60)[level]) if level else np.zeros(len(data['size']), bool)
    front = ahead(data) if level == 2 else np.zeros(len(data['size']), bool)
    size = data['size']
    ends = np.cumsum(size[:, 0]*size[:, 1])
    for k, ((rows, rails), end) in enumerate(zip(size, ends)):
        layer = data['layer'][k]
        if data['rank'][k] >= plan['keep'][layer] and not front[k] and not high[k]:
            continue
        part = np.s_[end-rows*rails:end]
        p, n, uv = (data[key][part].reshape(rows, rails, -1).astype('d') for key in ('p', 'n', 'uv'))
        if plan['rows'] > 1 and not (high[k] and level == 1):
            use = np.unique(np.r_[np.arange(0, rows-1, plan['rows']), rows-1])
            if front[k] and rows > 3:
                use = np.union1d(use, 2)     # The head curves most here. A longer step would sink into it.
            p, n, uv = p[use], n[use], uv[use]
        if plan['flat'] and rails > 2:
            p, n, uv = p[:, [0, -1]], n[:, [0, -1]], uv[:, [0, -1]]
        if plan['wide'] != 1. and layer < 3:
            middle = p.mean(1, keepdims=True)
            p = middle+(p-middle)*plan['wide']
        yield k, p, n, uv


def mesh_of(ctx, data, level, name):
    points, normals, uvs, dyes, roots, along, hang, faces, start = [], [], [], [], [], [], [], [], 0
    for k, p, n, uv in thin(data, level):
        rows, rails = p.shape[:2]
        at = start+np.arange(rows*rails).reshape(rows, rails)
        faces.append(np.stack([at[:-1, :-1], at[:-1, 1:], at[1:, 1:], at[1:, :-1]], 2).reshape(-1, 4))
        start += rows*rails
        points.append(p.reshape(-1, 3)); normals.append(n.reshape(-1, 3)); uvs.append(uv.reshape(-1, 2))
        dyes.append(np.tile(data['dye'][k], (rows*rails, 1)))
        roots.append(np.tile(data['root'][k], (rows*rails, 1)))
        along.append(np.repeat(np.linspace(0, 1, rows), rails))
        hang.append(np.full(rows*rails, data['tag'][k]))
    points, normals, uvs, dyes, roots, along, hang, faces = (
        np.concatenate(x) for x in (points, normals, uvs, dyes, roots, along, hang, faces))
    points, roots = points*.001+data['nose'], roots*.001+data['nose']
    # Face each card the way its normals point, all four together. One bad normal must not turn it black.
    a, b, c = (points[faces[:, k]] for k in range(3))
    flip = (np.cross(b-a, c-a)*normals[faces].mean(1)).sum(1) < 0
    faces[flip] = faces[flip][:, ::-1]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points.tolist(), [], faces.tolist())
    mesh.materials.append(material())
    mesh.uv_layers.new(name='UVMap').uv.foreach_set('vector', uvs[faces.ravel()].astype('f').ravel())
    dye = mesh.color_attributes.new('Dye', 'FLOAT_COLOR', 'POINT')
    dye.data.foreach_set('color', dyes.astype('f').ravel())
    mesh.color_attributes.active_color = dye
    mesh.polygons.foreach_set('use_smooth', np.ones(len(faces), bool))
    mesh.normals_split_custom_set_from_vertices(normals.tolist())
    mesh.attributes.new('root_t', 'FLOAT', 'POINT').data.foreach_set('value', along.astype('f'))
    rooted(ctx, mesh, roots)
    obj = bpy.data.objects.new(name, mesh)
    skin(ctx, obj, points, hang)
    return obj


def rooted(ctx, mesh, roots):
    """The body triangle under each root, and where in it the root lies."""
    body = ctx.body.data
    body.calc_loop_triangles()
    tri = np.empty(3*len(body.loop_triangles), 'i')
    body.loop_triangles.foreach_get('vertices', tri)
    tri, v = tri.reshape(-1, 3), core.vertices(ctx.body)
    low, high = roots.min(0)-.05, roots.max(0)+.05
    near = np.flatnonzero(((v[tri] > low) & (v[tri] < high)).all(2).any(1))
    tree = BVHTree.FromPolygons(v.tolist(), tri[near].tolist())
    first = np.unique(roots, axis=0, return_index=True, return_inverse=True)
    faces, weights = np.empty((len(first[1]), 3), 'i'), np.empty((len(first[1]), 3), 'f')
    for k, p in enumerate(first[0]):
        q, _, j, _ = tree.find_nearest(Vector(p))
        faces[k] = tri[near[j]]
        weights[k] = share(v[faces[k]], np.array(q))
    back = first[2].ravel()

    def store(name, kind, field, values):
        layer = mesh.attributes.get(name) or mesh.attributes.new(name, kind, 'POINT')
        layer.data.foreach_set(field, values.ravel())

    for k in range(3):
        store(f'root_v{k}', 'INT', 'value', faces[back, k].astype('i'))
    store('root_bary', 'FLOAT_VECTOR', 'vector', weights[back].astype('f'))
    store('root_at', 'FLOAT_VECTOR', 'vector', roots.astype('f'))
    mesh['body_vertices'] = len(body.vertices)


def skin(ctx, obj, points, hang):
    """Hair close to the skin bends with it, so a nape stays rooted when the neck turns.

    Away from the skin a card is stiff on the bones of its root. hang tells the
    kinds apart: 0 lies on the head, 1 is a free lock that shares the head, neck and
    upper spine by height, 2 is a beard or moustache that only follows its root, 3 is a tail.
    """
    bones = [b for b in CHAIN if b in ctx.arm.data.bones]
    joint = np.array([ctx.arm.matrix_world @ ctx.arm.data.bones[b].head_local for b in bones])[:, 2]
    place = np.interp(-points[:, 2], -joint, np.arange(len(bones)))
    ladder = np.maximum(1.-np.abs(place[:, None]-np.arange(len(bones))), 0.)
    under, corners, part, gap = beneath(ctx, points, bones)
    ids, w = np.empty((3, len(points)), 'i'), np.empty(3*len(points), 'f')
    for k in range(3):
        obj.data.attributes[f'root_v{k}'].data.foreach_get('value', ids[k])
    obj.data.attributes['root_bary'].data.foreach_get('vector', w)
    root = np.einsum('knb,nk->nb', under[ids], w.reshape(-1, 3))
    here = np.einsum('nkb,nk->nb', under[corners], part)
    # Skin that also hangs on other bones, a collar say, does not count.
    part_of = here.sum(1)
    near = np.clip((.014-gap)/.008, 0., 1.)*(part_of > .9)*(hang == 0)
    # A tail follows its form all the way, also past the end and where a shoulder takes part. A limit would tear it.
    tail = hang == 3
    here[tail] /= np.maximum(part_of[tail], 1e-6)[:, None]
    near = np.where(tail, np.clip((part_of-.1)/.3, 0., 1.), near)
    weight = root+(here-root)*near[:, None]
    weight = np.where((hang == 1)[:, None], ladder, weight)
    weight[weight.sum(1) < .5] = np.eye(len(bones))[0]
    weight = np.where(weight > .004*weight.sum(1, keepdims=True), weight, 0.)
    weight /= weight.sum(1, keepdims=True)
    for k, bone in enumerate(bones):
        use = np.flatnonzero(weight[:, k])
        if len(use):
            group = obj.vertex_groups.new(name=bone)
            for j in use:
                group.add([int(j)], float(weight[j, k]), 'REPLACE')


def beneath(ctx, points, bones):
    """Weights of the body on the given bones, and the closest skin to each point."""
    body = ctx.body
    column = {body.vertex_groups[b].index: k for k, b in enumerate(bones) if b in body.vertex_groups}
    weight = np.zeros((len(body.data.vertices), len(bones)))
    for v in body.data.vertices:
        for g in v.groups:
            if g.group in column:
                weight[v.index, column[g.group]] = g.weight
    v = core.vertices(body)
    tri = np.empty(3*len(body.data.loop_triangles), 'i')
    body.data.loop_triangles.foreach_get('vertices', tri)
    tri = tri.reshape(-1, 3)
    low, high = points.min(0)-.03, points.max(0)+.03
    tri = tri[((v[tri] > low) & (v[tri] < high)).all(2).any(1)]
    tree = BVHTree.FromPolygons(v.tolist(), tri.tolist())
    corners, part, gap = np.empty((len(points), 3), 'i'), np.empty((len(points), 3)), np.empty(len(points))
    for j, p in enumerate(points):
        q, _, k, gap[j] = tree.find_nearest(Vector(p))
        corners[j] = tri[k]
        part[j] = share(v[tri[k]], np.array(q))
    return weight, corners, part, gap


def follow(ctx, obj=None):
    """Give the hair the body's face shapes. Each card moves with the skin at its root."""
    obj, keys = obj or ctx.object('Hair'), ctx.body.data.shape_keys
    if obj is None or keys is None:
        return 0
    mesh = obj.data
    count = len(mesh.vertices)
    if mesh['body_vertices'] != len(ctx.body.data.vertices):
        # A later stage cut the body, so the vertex numbers are stale. Find the roots again.
        at = np.empty(3*count, 'f')
        mesh.attributes['root_at'].data.foreach_get('vector', at)
        rooted(ctx, mesh, at.reshape(-1, 3).astype('d'))
    ids, w = np.empty((3, count), 'i'), np.empty(3*count, 'f')
    for k in range(3):
        mesh.attributes[f'root_v{k}'].data.foreach_get('value', ids[k])
    mesh.attributes['root_bary'].data.foreach_get('vector', w)
    w = w.reshape(-1, 3)
    rest, here = _co(keys.reference_key), core.vertices(obj)
    if mesh.shape_keys is None:
        obj.shape_key_add(name='Basis', from_mix=False)
    made = 0
    for block in keys.key_blocks:
        if block == keys.reference_key or block.name in mesh.shape_keys.key_blocks:
            continue
        shift = _co(block)-rest
        move = sum(shift[ids[k]]*w[:, k:k+1] for k in range(3))
        if np.abs(move).max() < 1e-5:
            continue
        key = obj.shape_key_add(name=block.name, from_mix=False)
        key.data.foreach_set('co', (here+move).astype('f').ravel())
        # A new key starts at full strength in Blender 5, so take the body's value.
        key.slider_min, key.slider_max, key.value = block.slider_min, block.slider_max, block.value
        made += 1
    return made


def _co(block):
    co = np.empty(3*len(block.data), 'f')
    block.data.foreach_get('co', co)
    return co.reshape(-1, 3).astype('d')


def apply(ctx):
    data = solved(ctx.p.i)
    if data is None:
        print(f'HAIR {ctx.p.i:02d} has no cast/{ctx.p.i:02d}/hair.json, first-pass hair stays', flush=True)
        return
    before = crowded(ctx.body.data)
    moved = settle(ctx, data)
    if core.settings(ctx.p.i, 'hair').get('fit_roots'):
        import hair_refit
        mesh = ctx.body.data
        mesh.calc_loop_triangles()
        tree = BVHTree.FromPolygons(core.vertices(ctx.body).tolist(),
                                    [t.vertices[:] for t in mesh.loop_triangles], all_triangles=True)
        nose = data['nose']

        def nearest(point):
            hit = tree.find_nearest(Vector(nose + point*.001))[0]
            return (np.array(hit) - nose)*1000.

        fitted = hair_refit.rewrite(GROOM / f'{ctx.p.i:02d}.npz', lambda d: hair_refit.seat(d, nearest))
        if fitted is not None:
            count = np.count_nonzero((fitted['root'] != data['root']).any(1))
            print(f'HAIR {ctx.p.i:02d} seated {count} roots on the shaped skin', flush=True)
            data = fitted
    retire(ctx)
    obj = mesh_of(ctx, data, 0, ctx.name('Hair'))
    ctx.link(obj)
    made = follow(ctx, obj)
    extra = ctx.hook('hair')
    if extra:
        extra.apply(ctx)
    ctx.notes['hair'] = {'triangles': 2*len(obj.data.polygons), 'cards': len(data['size']), 'face shapes': made,
                         'body vertices settled': moved, 'body edges with over two faces': [before, crowded(ctx.body.data)]}
    print('HAIR', ctx.p.i, ctx.notes['hair'], flush=True)


def reduce(ctx, level):
    """A new Hair object for LOD1 or LOD2. The caller links or exports it."""
    data = solved(ctx.p.i)
    if data is None:
        return None
    if ctx.arm.get('finished_groom'):
        import finish_levels
        data = finish_levels.packed(ctx.object('Hair'), data)
    obj = mesh_of(ctx, data, level, f"{ctx.name('Hair')}_LOD{level}")
    ctx.link(obj)
    follow(ctx, obj)
    return obj
