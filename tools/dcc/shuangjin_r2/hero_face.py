"""Real eyes, lids, lashes, mouth and face shapes on Hua Yan, with the tools of the residents.

Two things differ from face.py. Her body has one atlas, so the face is a zone of the
frontal chart and not a material. And her shading normals come from a denser sculpt,
so they travel through every cut like skin weights. A triangle that nothing touches
keeps its corners, texture coordinates and normals to the last bit.
"""
import numpy as np

import core
import face
import face_chart as fc
import face_eyes
import face_mesh
import face_mouth
import face_shapes
import hero_core as hc
import hero_marks as hm

ZONE = (44., 54., 212., 236., 92.)          # x and y of the face on the chart, and its greatest depth


def load(d):
    """The pinned body as arrays. `mat` holds the number of the pinned triangle, `w` skin weights and normal."""
    v, tri = d['body_v'].astype('d'), d['body_tri'].astype('i8')
    normal = np.zeros_like(v)
    for k in range(3):
        np.add.at(normal, tri[:, k], d['body_normal'][:, k].astype('d'))
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-12)
    skin = face_mesh.Skin(v, tri, d['body_uv'].astype('d'), np.arange(len(tri)), np.hstack((d['body_w'], normal)))
    return skin, hm.head_of(v, tri, skin.uv, d['body_slot'] != 0)


def zone(head, skin, slots):
    """Skin triangles of the face proper, without the chain, strips and jewellery."""
    q = head.to_chart(skin.v)[skin.tri]
    x0, y0, x1, y1, deep = ZONE
    mid = q.mean(1)
    return ((mid[:, 0] > x0) & (mid[:, 0] < x1) & (mid[:, 1] > y0) & (mid[:, 1] < y1) & (mid[:, 2] < deep)
            & np.isin(slots[skin.mat], (hc.SKIN, hc.FACE)))


def temple(share):
    """Shorten the lid rows towards the temple, where a lock is moulded onto her skin 12 units from the eye."""
    usual = getattr(face_eyes.rows, 'usual', face_eyes.rows)

    def rows(eye, reach=1.):
        off = usual(eye, reach)
        return off*(1. - (1. - share)*fc.step(.22, 0., face_eyes.T)) if eye.i == hm.I else off
    rows.usual = usual
    face_eyes.rows = rows


def sweep(nose, temple_, lower=1.):
    """Lashes grow from short at the nose to long at the temple, as on her source. `lower` scales those of the lower lid."""
    usual = getattr(face_eyes.lashes, 'usual', face_eyes.lashes)

    def lashes(eye, *args, **more):
        q, faces, uv, root = usual(eye, *args, **more)
        if eye.i != hm.I:
            return q, faces, uv, root
        steps = int((root[:, 1] == 0.).sum()//2)            # cards; each has two rails
        rail = q.reshape(2*steps, -1, 3)
        pos = root[:, 0].reshape(2*steps, -1)[:, 0]
        t = np.interp(np.where(pos > face_eyes.SPAN, face_eyes.COUNT - pos, pos), np.arange(face_eyes.SPAN + 1.),
                      face_eyes.T[:face_eyes.SPAN + 1])
        size = temple_ + (nose - temple_)*fc.step(.25, .95, t)
        size = np.where(pos > face_eyes.SPAN, size*lower, size)
        foot = rail[:, :1]
        middle = (foot[0::2] + foot[1::2])*.5
        middle = np.repeat(middle, 2, 0)
        along = (rail[0::2] + rail[1::2])*.5
        along = np.repeat(along, 2, 0) - middle             # the midrib gets longer, the width stays
        q = (rail + along*(size - 1.)[:, None, None]).reshape(-1, 3)
        return q, faces, uv, root
    lashes.usual = usual
    face_eyes.lashes = lashes


def prepare(ctx, skin, head, slots, locked):
    """The mesh work of face.prepare on her zone."""
    s = ctx.settings('face')
    hm.register(head)
    temple(s.get('temple', 1.))
    sweep(*s.get('lash_sweep', (1., 1.)))
    work = face.Work(head, skin, s)
    # A triangle that shares an edge with the costume stays whole, so that no costume triangle is split.
    fixed = locked[skin.mat]
    edges = np.sort(np.stack((skin.tri, np.roll(skin.tri, -1, 1)), -1), -1)@(len(skin.v), 1)
    beside = np.isin(edges, edges[fixed]).any(1)
    face_mesh.refine(skin, np.flatnonzero(zone(head, skin, slots) & ~beside))
    work.eyes = face_eyes.measure(hm.I, s)
    for eye, shift in zip(work.eyes, s.get('iris_shift', ((0., 0.), (0., 0.)))):
        eye.centre = eye.centre + shift                     # her painted eyes look a little to her right
    if 'fine' in s:
        face_mesh.shorten(head, skin, [face_eyes.rim(eye) for eye in work.eyes], s['fine'])
    for eye in work.eyes:
        loop = face_eyes.rim(eye)
        eye.sheet = face_mesh.Front(head, skin, (*(loop.min(0) - 30.), *(loop.max(0) + 30.)))
        work.lids.append(face_eyes.cut(head, skin, eye, s))
    work.mouth, work.lining, work.lips = face_mouth.cut(head, skin, hm.I, s)
    ids = skin.compact()
    work.mouth = ids[work.mouth]
    for k, eye in enumerate(work.eyes):
        work.lids[k] = ids[work.lids[k]]
        eye.back_ids = ids[eye.back_ids]
        del eye.sheet
    return work


def shade(work):
    """Shading normals: the sculpt's own, and those of the new surface where lids and lips were cut."""
    skin = work.skin
    own, new = skin.w[:, -3:], skin.normals()
    fresh = np.zeros(len(skin.v))
    for lid, eye in zip(work.lids, work.eyes):
        share = np.array((1., 1., 1., 1., .9, .7, .45, .2, 0.))[:, None]*np.ones(lid.shape[1])
        fresh[lid] = share
        fresh[eye.back_ids] = 1.
    fresh[work.mouth] = np.array((1., 1., .6, .3, .1, 0., 0., 0.))[:, None]
    # Points that a cut added between two rings take the share of their ends.
    for v, a, b, t in skin.kin:
        if min(v, a, b) >= 0:
            fresh[int(v)] = fresh[int(a)]*(1. - t) + fresh[int(b)]*t
    out = own + (new - own)*fresh[:, None]
    flat = np.linalg.norm(out, axis=1) < 1e-6
    out[flat] = new[flat]
    return out/np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)


WHITE = (.45, .75)      # a clear part of the first white in the eye texture
COVER = .8              # how far down the rim of the lower lid the strip lies


def linear_at(material, uv):
    """Linear colours of a material's colour map at the given places, smoothed over 5 x 5 texels."""
    image = next(n.image for n in material.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image.colorspace_settings.name == 'sRGB')
    w, h = image.size
    texel = np.empty(w*h*image.channels, 'f')
    image.pixels.foreach_get(texel)
    texel = texel.reshape(h, w, -1)[..., :3]
    x, y = (np.asarray(uv)*(w, h)).astype(int).T
    near = np.stack([texel[(y + j).clip(0, h - 1), (x + i).clip(0, w - 1)] for i in range(-2, 3) for j in range(-2, 3)])
    return np.where(near <= .04045, near/12.92, ((near + .055)/1.055)**2.4).mean(0)


def painted(ctx, work, a, b, t):
    """Paint of the skin between the points `a` and `b`, evened out along the row."""
    corner, uv = work.skin.tri.ravel(), work.skin.uv.reshape(-1, 2)
    at = {int(k): uv[np.flatnonzero(corner == k)[0]] for k in np.union1d(a, b)}
    place = np.array([at[int(i)]*(1. - s) + at[int(j)]*s for i, j, s in zip(a, b, t)])
    colour = linear_at(ctx.body.material_slots[0].material, place)
    wide = np.pad(colour, ((2, 2), (0, 0)), 'edge')
    return sum(k*wide[i:i + len(colour)] for i, k in enumerate((.1, .2, .4, .2, .1)))


def waterline(ctx, work):
    """Flesh between the lower lid and the globe, where the eye lies deeper than her lid and a black slit showed.

    Her lids follow the neck a little, so `ride` hangs each eye on the mean weights of its own lids. What is left is
    how the weights differ along a lid, .1 mm in her stance. So every row of the strips that lies on the lid takes the
    weights and the face moves of the lid under it (`rests`), and only the last row stays with the globe. When eyes
    and strips hung on the head bone alone, a strip sank under the lid and left a slit with a ragged edge.
    """
    mesh = ctx.object('Eyes').data
    v = core.vertices(ctx.object('Eyes'))
    tri, mat = np.empty(3*len(mesh.polygons), 'i'), np.empty(len(mesh.polygons), 'i')
    uv, dye = np.empty(2*len(tri), 'f'), np.empty(4*len(v), 'f')
    mesh.polygons.foreach_get('vertices', tri)
    mesh.polygons.foreach_get('material_index', mat)
    mesh.uv_layers['UVMap'].data.foreach_get('uv', uv)
    mesh.color_attributes['Dye'].data.foreach_get('color', dye)
    v, tri, uv, mat, dye = [v], [tri.reshape(-1, 3)], [uv.reshape(-1, 3, 2)], [mat], [dye.reshape(-1, 4)]
    loop = np.arange(face_eyes.SPAN, face_eyes.COUNT + 1) % face_eyes.COUNT          # from corner to corner
    white = linear_at(ctx.object('Eyes').material_slots[0].material, (WHITE,))[0]
    for eye, lid in zip(work.eyes, work.lids):
        edge, under = lid[0][loop], lid[1][loop]
        e, o = (work.head.to_chart(work.skin.v[k]) for k in (edge, under))
        n = (o - e)*(1., 1., 0.)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        side = (e[:, 0] - e[:, 0].min())/np.ptp(e[:, 0])
        nose = side if eye.side == 0 else 1. - side
        far = np.r_[0., np.cumsum(np.linalg.norm(np.diff(e[:, :2], axis=0), axis=1))]          # from the inner corner
        point = face_eyes.step(0., 1.5, np.minimum(far, far[-1] - far))
        # A thin wet rim that starts on the rim of the lid, bridges its edge and ends on the globe. The rim turns into
        # the eye and shades dark, so the strip covers it as far as that shows. It is wider towards both corners and
        # runs out to a point in them. The inner one stays dark as in the source.
        wide = (.35 + .5*face_eyes.step(.70, .90, nose) + .4*face_eyes.step(.25, .05, nose))*point
        down = COVER*face_eyes.step(0., 3., far)*face_eyes.step(0., 3., far[-1] - far)
        # The strip lies close on the lid at its lower end and rises towards the edge, clear of the globe and of the
        # plain tear line.
        def on(t, lift):
            row = e + (o - e)*t[:, None]
            row[:, 2] = np.minimum(row[:, 2] - lift, eye.front(row[:, :2]) - .07 - 1.2*lift)
            return row

        inner = np.stack((on(.5*down, .24), e - .1*n*point[:, None], e - wide[:, None]*n))
        inner[1:, :, 2] = np.minimum(inner[1:, :, 2], [eye.front(row[:, :2]) - .07 for row in inner[1:]])
        inner[1, :, 2] -= .4*point
        # Two strips of three rows, because face_shapes.eye_shapes moves a tear line as three rows.
        outer = np.stack((on(down, .03), on(.75*down, .13), on(.5*down, .24)))
        # They wear the paint of the lid under them.
        paint = lambda t: painted(ctx, work, edge, under, t)/white
        red = paint(0.*down)
        rows = ((outer, (paint(down), paint(.75*down), paint(.5*down)), (down, .75*down, .5*down)),
                (inner, (paint(.5*down), red, .85*red), (.5*down, 0.*down, None)))
        for q, colours, share in rows:
            colours = np.concatenate([np.c_[c, np.zeros(len(c))] for c in colours])
            rest = [None if t is None else (edge, under, t) for t in share]
            q = q.reshape(-1, 3)
            first = sum(map(len, v))
            faces = face.turned(q, face_eyes.strips(3, len(loop), closed=False))
            work.parts['eyes'].append(dict(kind='tear', eye=eye, ids=np.arange(first, first + len(q)), q=q, loop=loop, rests=rest))
            v.append(work.head.to_world(q))
            tri.append(faces + first)
            uv.append(np.broadcast_to(WHITE, (len(faces), 3, 2)))
            mat.append(np.zeros(len(faces), 'i'))
            dye.append(colours)
    while mesh.uv_layers:
        mesh.uv_layers.remove(mesh.uv_layers[0])
    mesh.color_attributes.remove(mesh.color_attributes['Dye'])
    face.fill(mesh, *map(np.concatenate, (v, tri, uv, mat, dye)))


def ride(ctx, work):
    """Bone weights of eyes, strips, lashes and mouth.

    The pinned skin of her lids carries about 4 % of the neck. On the head bone alone the eyes slid .5 mm against the
    lids in her stance and 2.3 mm in the twist, where a globe came through the skin. Each eye takes one set of weights,
    the mean of its own lids, so that the ball stays round and turns as one. The lashes of a lid take one set as well.
    Her lips carry about 16 % of neck_02. On the head alone the teeth came 7 mm out through her lower lip in the twist, so
    the mouth takes one set, the mean of the rim behind her lips.
    """
    eyes, lashes, mouth = (ctx.object(part) for part in ('Eyes', 'Lashes', 'Mouth'))
    held = weights_of(ctx.body)
    mean = lambda ids: mixed(*((held(k), 1.) for k in np.unique(ids)))
    for part in work.parts['eyes']:
        hang(eyes, part['ids'], mean(work.lids[part['eye'].side][:2]))
    hang(mouth, range(len(mouth.data.vertices)), mean(work.mouth[face_mouth.ROLL]))
    for ids, a, b, t in resting(work):
        for k, i, j, share in zip(ids.tolist(), a, b, t):
            hang(eyes, (k,), mixed((held(i), 1. - share), (held(j), share)))
    upper, side = work.parts['lashes'][1][:, 2:].T
    span = face_eyes.SPAN
    for eye in work.eyes:
        for up, columns in ((1, slice(1, span)), (0, slice(span + 1, None))):
            hang(lashes, np.flatnonzero((side == eye.side) & (upper == up)), mean(work.lids[eye.side][:2, columns]))


def weights_of(obj):
    names, points = [g.name for g in obj.vertex_groups], obj.data.vertices
    return lambda k: {names[g.group]: g.weight for g in points[int(k)].groups if g.weight > 0.}


def mixed(*parts):
    """Weighted mean of several sets of bone weights, cut to the four strongest."""
    out = {}
    for held, share in parts:
        for name, value in held.items():
            out[name] = out.get(name, 0.) + share*value
    most = sorted(out.items(), key=lambda x: -x[1])[:4]
    return {name: value/sum(x for _, x in most) for name, value in most if value > 0.}


def hang(obj, ids, held):
    """Give all these points the same bone weights."""
    ids = [int(k) for k in ids]
    for group in obj.vertex_groups:
        group.remove(ids)
    for name, value in held.items():
        (obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)).add(ids, value, 'REPLACE')


def resting(work):
    """Rows of the strips that lie on a lid: their points, the two body points under each and the share of the second."""
    for part in work.parts['eyes']:
        for ids, rest in zip(part['ids'].reshape(3, -1), part['rests']) if 'rests' in part else ():
            if rest:
                yield (ids, *rest)


# Height on the iris in radii, up to down, and how much of its colour shows there. Read off the source:
# lid and lashes keep the upper half dark and the light gathers below the pupil.
SHADED = (-1., -.35, -.10, .10, .28, .50, .75, 1.), (.02, .03, .07, .20, .55, 1., 1.25, 1.35)
# Rings of the iris mesh in radii, and the place in the texture each one shows. The pupil gets wider,
# its edge longer and the dark outer ring thinner than on the shared texture.
RINGS = (0., .17, .33, .42, .55, .70, .84, .95, 1.), (0., .13, .27, .345, .43, .54, .65, .74, .85)


def look(ctx, work):
    """Her own iris and whites: light in the lower half, a wide soft pupil, clear whites under the liner."""
    s = work.settings
    share, tear = s.get('shade', 1.), s.get('tear', 1.)
    mesh = ctx.object('Eyes').data
    layer, sheet = mesh.color_attributes['Dye'], mesh.uv_layers['UVMap'].uv
    dye, uv = np.empty(len(layer.data)*4, 'f'), np.empty(len(sheet)*2, 'f')
    corner = np.empty(len(mesh.loops), 'i')
    layer.data.foreach_get('color', dye)
    sheet.foreach_get('vector', uv)
    mesh.loops.foreach_get('vertex_index', corner)
    dye, uv = dye.reshape(-1, 4), uv.reshape(-1, 2)
    colour = face.linear(s['iris'])
    rows = len(RINGS[0])
    for part in work.parts['eyes']:
        ids, eye = part['ids'], part['eye']
        if part['kind'] == 'film':
            dye[ids, 3] *= share
        elif part['kind'] == 'tear':
            dye[ids, :3] = 1. - (1. - dye[ids, :3])*tear
        elif part['kind'] == 'ball':
            iris = ids[:rows*32]
            q = part['whole'][:rows*32]
            tone = np.interp((q[:, 1] - eye.centre[1])/eye.iris, *SHADED)
            ring = np.repeat(np.arange(rows), 32)
            tone *= np.array((1., 1., .5, .45, .85, 1., 1., 1., 1.))[ring]          # soft edge of the pupil
            dye[iris, :3] = (colour*tone[:, None]).clip(0., 1.)
            for kind, number, first, place in (('iris', s.get('iris_tile', 0), 0, .47*np.array(RINGS[1])),
                                               ('sclera', s.get('sclera_tile', 0), rows, None)):
                low, size = face_eyes.tile(kind, number)
                at = np.isin(corner, ids[first*32:(first + rows)*32])
                k = (corner[at] - ids[0])//32 - first
                off = (uv[at] - low)/size - .5
                far = np.linalg.norm(off, axis=1)
                # The texture darkens the white beside the iris. Her source does not, so that zone is left out.
                new = place[k] if place is not None else .226 + (far - far.min())*(.36 - .226)/np.ptp(far)
                uv[at] = low + size*(.5 + off*(new/np.maximum(far, 1e-6))[:, None])
    layer.data.foreach_set('color', dye.ravel())
    sheet.foreach_set('vector', uv.ravel())


def express(ctx, work, tone, still):
    """All face shapes. `tone` is the mask colour of every body vertex, `still` marks costume and hair."""
    q = work.head.to_chart(work.skin.v)
    ids = face_shapes.moving(q)
    tone = tone.copy()
    tone[still] = 0.
    f = face_shapes.Face(hm.I, q[ids], tone[ids], work, ids)
    f.made = f.shapes()
    for move in f.made.values():
        move[still[ids]] = 0.
    work.face = f
    unit = work.head.unit
    eyes, lashes, mouth = (ctx.object(part) for part in ('Eyes', 'Lashes', 'Mouth'))
    face.key(ctx.body, unit, f.made, ids)
    moves = face_shapes.eye_shapes(f, work.parts['eyes'], len(eyes.data.vertices))
    place = np.full(len(q), -1)
    place[ids] = np.arange(len(ids))
    for key, move in f.made.items():
        for k, a, b, t in resting(work):
            new = move[place[a]]*(1. - t)[:, None] + move[place[b]]*t[:, None]
            if key in moves or abs(new).max() > 1e-5:
                moves.setdefault(key, np.zeros((len(eyes.data.vertices), 3)))[k] = new
    face.key(eyes, unit, moves)
    face.key(lashes, unit, face_shapes.lash_shapes(f, *work.parts['lashes']))
    face.key(mouth, unit, face_shapes.mouth_shapes(f, work.parts['mouth']))
    return f
