"""Replace the moulded back hair of Hua Yan with cards. Runs in Blender inside hero_build.py.

    clear(skin, slots, d)   takes the ropes and flat strips off the body and closes the nape
    grow(ctx)               builds the cards that hero_groom.py laid out
"""
import bpy
import numpy as np

import core
import face_chart as fc
import face_mesh as fm
import hair
import hero_core as hc


# Detail levels as in hair.LEVELS. Her locks are round, so LOD1 keeps the middle rail of the wide cards. `rows` is 1
# because `bends` has thinned the rows before: one of ROWS stays, and those are the ones that carry the bends.
LEVELS = {1: dict(keep=(.88, .5, 0., 0., 0.), wide=1.06, rows=1, flat=False),
          2: dict(keep=(.5, 0., 0., 0., 0.), wide=1.45, rows=1, flat=True)}
ROWS = {0: 1, 1: 2, 2: 3}
NEAR = {1: 2.2, 2: 4.5}                 # millimetres that a wide card may leave its full shape. Past that it keeps more rows


def back_strips(d):
    """Strips that hang behind the ears. Those at the temples and over the bun stay."""
    slots = hc.source_slots(d)
    ids = np.flatnonzero(slots == hc.CARDS)
    y = d['body_v'][d['body_tri'][ids]][..., 1].mean(1)
    tri = d['body_tri'][ids]
    mark = np.arange(tri.max() + 1)
    while True:
        low = mark[tri].min(1)
        new = mark.copy()
        for k in range(3):
            np.minimum.at(new, tri[:, k], low)
        new = new[new]
        if (new == mark).all():
            break
        mark = new
    label = mark[tri[:, 0]]
    middle = np.bincount(label, y)/np.maximum(np.bincount(label), 1)
    return ids[middle[label] > -.01]


def clear(skin, slots, d):
    part = np.load(hc.PART)['hair']
    gone = np.zeros(len(slots), bool)
    gone[part] = True
    gone[back_strips(d)] = True
    rims = fm.outline(skin.tri[np.isin(skin.mat, part)])
    # A dark, even place of the removed hair colours the patch.
    luma = hero_dark(d, part)
    seat = part[luma]
    drop = gone[skin.mat]
    keep = skin.uv[skin.mat == seat][0]
    skin.replace(drop, np.zeros((0, 3), int), np.zeros((0, 3, 2)), np.zeros(0, int))
    for rim in rims:
        close(skin, rim, keep, seat)


def hero_dark(d, part):
    image = next(i for i in bpy.data.images if i.name.split('.')[0] == 'T_HuaYan_Body_D')
    px = np.empty(len(image.pixels), 'f')
    image.pixels.foreach_get(px)
    px = px.reshape(image.size[1], image.size[0], -1)
    uv = d['body_uv'][part]
    size = image.size[0]
    tone = np.stack([px[(p[:, 1]*size).astype(int), (p[:, 0]*size).astype(int), :3]
                     for p in (uv.mean(1), *(uv.transpose(1, 0, 2)*.5 + uv.mean(1)*.5))])
    mean, spread = tone.mean(0), tone.std(0).sum(1)
    aim = np.array((.52, .33, .31))             # sRGB, the rose in shadow
    return int((abs(mean - aim).sum(1) + 2.*spread).argmin())


def close(skin, rim, uv, seat, pitch=.0085):
    """Span a smooth sheet over an open rim, seen round the axis of the neck."""
    from mathutils.geometry import delaunay_2d_cdt
    p = skin.v[rim]
    axis = -.055
    flat = lambda q: np.stack((np.arctan2(q[:, 0], q[:, 1] - axis)*.09, q[:, 2]), 1)
    edge = flat(p)
    low, high = edge.min(0), edge.max(0)
    fill = np.stack(np.meshgrid(np.arange(low[0], high[0], pitch), np.arange(low[1], high[1], pitch*.866)), -1)
    fill[1::2, :, 0] += pitch*.5
    fill = fill.reshape(-1, 2)
    fill = fill[fm.inside(edge, fill)]
    if len(fill):
        fill = fill[fm.distance(edge, fill) > pitch*.6]
    pts = np.vstack((edge, fill))
    n = len(edge)
    out, _, faces, origin, _, _ = delaunay_2d_cdt([tuple(q) for q in pts], [(k, (k + 1) % n) for k in range(n)], [], 0, 1e-9)
    if len(out) != len(pts):
        print(f'NAPE rim of {n} crosses itself, {len(out) - len(pts)} extra points', flush=True)
    place = np.array([tuple(q) for q in out])
    first = np.array([o[0] if o else -1 for o in origin])
    faces = np.array(faces)
    faces = faces[fm.inside(edge, place[faces].mean(1))]
    # A membrane: radius and skin weights relax between the rim's own values.
    radius = np.hypot(p[:, 0], p[:, 1] - axis)
    held = (first >= 0) & (first < n)
    gap = np.linalg.norm(place[:, None] - edge[None], axis=2)
    w = 1./(gap + 1e-5)**2
    w /= w.sum(1, keepdims=True)
    r, weight = w@radius, w@skin.w[rim]
    pairs = np.unique(np.sort(np.stack((faces, np.roll(faces, -1, 1)), -1).reshape(-1, 2), 1), axis=0)
    a, b = np.vstack((pairs, pairs[:, ::-1])).T
    count = np.maximum(np.bincount(a, minlength=len(place)), 1)
    r[held], weight[held] = radius[first[held]], skin.w[rim][first[held]]
    for _ in range(400):
        r = np.where(held, r, np.bincount(a, r[b], len(place))/count)
    angle = place[:, 0]/.09
    q = np.stack((np.sin(angle)*r, axis + np.cos(angle)*r, place[:, 1]), 1)
    ids = np.empty(len(place), int)
    ids[held] = rim[first[held]]
    ids[~held] = skin.add(q[~held], weight[~held])
    faces = ids[faces]
    # Face outwards, away from the neck.
    x, y, z = skin.v[faces].transpose(1, 0, 2)
    normal = np.cross(y - x, z - x)
    away = (x + y + z)/3. - (0., axis, 0.)
    flip = (normal[:, :2]*away[:, :2]).sum(1) < 0
    faces[flip] = faces[flip][:, ::-1]
    small = uv.mean(0) + (uv - uv.mean(0))*.4
    fresh = np.setdiff1d(np.arange(len(place)), np.flatnonzero(held))
    skin.replace(np.zeros(len(skin.tri), bool), faces, np.broadcast_to(small, (len(faces), 3, 2)).copy(),
                 np.full(len(faces), seat))
    skin.w[ids[fresh], -3:] = skin.normals()[ids[fresh]]


def silk(settings):
    """The shared hair surface with a softer sheen and less shade inside a card, close to her gathered hair."""
    name = 'M_SJ2_HuaYan_Hair'
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = hair.material().copy()
    mat.name = name
    shader = mat.node_tree.nodes['Principled BSDF']
    source = lambda socket: shader.inputs[socket].links[0].from_node
    shader.inputs['Anisotropic'].default_value = settings.get('anisotropic', .3)
    rough = source('Roughness')
    rough.inputs['To Min'].default_value, rough.inputs['To Max'].default_value = settings.get('rough', (.46, .62))
    # The colour is multiplied by the shade of strand depth and root last. `inside` is the share that stays.
    mix = source('Base Color')
    keep = mix.inputs[0].links[0].from_node
    keep.inputs['To Min'].default_value = keep.inputs['To Max'].default_value = settings.get('inside', .3)
    # `soft` pulls the drawn strands towards their mean tone, so that a lock reads as one soft shape.
    tree = mat.node_tree
    strands = next(n for n in tree.nodes if n.type == 'TEX_IMAGE' and '_DA' in n.image.name).outputs['Color']
    calm = tree.nodes.new('ShaderNodeMix')
    calm.data_type = 'RGBA'
    calm.inputs[0].default_value = settings.get('soft', .5)
    calm.inputs[7].default_value = (.42, .42, .42, 1.)
    for link in list(strands.links):
        tree.links.new(calm.outputs[2], link.to_socket)
    tree.links.new(strands, calm.inputs[6])
    return mat


def shadow(mesh, data, level, settings):
    """Paint the light between the locks into the vertex colour: `deep` is the share of the colour left in half shade.

    In the deepest `reach` of the shade the real shadow is dark enough, so the colour turns to `valley` there, the
    red-brown of her study. Without it the gaps go black.
    """
    light = np.concatenate([part.reshape(-1) for _, _, part, _ in hair.thin(dict(data, n=data['light']), level)])
    low, high = settings.get('light', (.25, .75))
    light = np.clip((light - low)/(high - low), 0., 1.)[:, None]
    deep = np.array(settings.get('deep', (.55, .42, .40)))
    dye = np.empty(4*len(mesh.vertices), 'f')
    layer = mesh.color_attributes['Dye'].data
    layer.foreach_get('color', dye)
    dye = dye.reshape(-1, 4)
    dye[:, :3] *= deep + (1. - deep)*light
    # Beside the neck she is seen from the front, where the study was redder and lighter still: `throat`.
    v = np.empty(3*len(mesh.vertices), 'f')
    mesh.vertices.foreach_get('co', v)
    front = hc.beside_neck(v.reshape(-1, 3))[:, None]
    full = np.clip(1. - light/(settings.get('reach', .4) + .5*front), 0., 1.)
    colour = np.array(settings.get('valley', (1., .56, .5)))*(1. - front) + np.array(settings.get('throat', (1., .4, .32)))*front
    dye[:, :3] += (colour - dye[:, :3])*full*full*(3. - 2.*full)
    layer.foreach_set('color', dye.ravel())


def bends(level):
    """The cards of hero_groom.py with the rows of a level. The row furthest from the shape so far comes next."""
    with np.load(hc.GROOM) as data:
        data = {k: data[k] for k in data.files}
    step, size = ROWS[level], data['size']
    if step == 1:
        return data
    use, start = [], 0
    for rows, rails in size:
        p = data['p'][start:start + rows*rails].reshape(rows, rails, 3)
        kept = [0, rows - 1]
        while True:
            off = np.zeros(rows)
            for a, b in zip(kept, kept[1:]):
                way = p[b] - p[a]
                t = ((p[a:b] - p[a])*way).sum(2)/np.maximum((way*way).sum(1), 1e-9)
                off[a:b] = np.linalg.norm(p[a:b] - p[a] - np.clip(t, 0., 1.)[..., None]*way, axis=2).max(1)
            if off.max() <= (0. if len(kept) < len(range(0, rows - 1, step)) + 1 else NEAR[level] if rails > 2 else np.inf):
                break
            kept = sorted(kept + [int(off.argmax())])
        use.append((start + np.array(kept)[:, None]*rails + np.arange(rails)).ravel())
        start += rows*rails
    data['size'] = np.stack(([len(u)//rails for u, rails in zip(use, size[:, 1])], size[:, 1]), 1)
    data.update({key: data[key][np.concatenate(use)] for key in ('p', 'n', 'uv', 'light')})
    return data


def outer(data, level, cell=.002):
    """Give the wide cards that hold the outline the first ranks of a level, so that others are dropped for them."""
    def shapes(cards):
        out = np.zeros((len(cards), 4, 420, 260), bool)
        for k, p in enumerate(cards):
            at = np.arange(p.shape[0]*p.shape[1]).reshape(p.shape[:2])
            quads = np.stack((at[:-1, :-1], at[:-1, 1:], at[1:, 1:], at[1:, :-1]), -1).reshape(-1, 4)
            p = p.reshape(-1, 3)*.001 + data['nose']
            for j, turn in enumerate(np.radians((0., 45., 90., 135.))):
                flat = np.stack((p@(np.cos(turn), np.sin(turn), 0.) + .26, p[:, 2] - .8), 1)/cell
                for _, r, c, _ in fc.raster(flat[np.vstack((quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]))], out.shape[2:]):
                    out[k, j, r, c] = True
        return out

    def grown(shape):
        for _ in range(level):                          # a cell of 2 mm for LOD1, two for LOD2
            for axis in (1, 2):
                shape = shape | np.roll(shape, 1, axis) | np.roll(shape, -1, axis)
        return shape

    shared, whole = dict(hair.LEVELS), bends(0)
    wide = np.flatnonzero(data['layer'] == 0)
    hair.LEVELS.update({level: dict(LEVELS[level], keep=(2.,)*5)})
    try:
        mine = shapes([p for k, p, _, _ in hair.thin(data, level) if data['layer'][k] == 0])
        aim = shapes([p for k, p, _, _ in hair.thin(whole, 0) if whole['layer'][k] == 0]).any(0)
    finally:
        hair.LEVELS.update(shared)
    rank = data['rank'][wide].copy()
    for _ in wide:
        stay = rank < LEVELS[level]['keep'][0]
        lost = aim & ~grown(mine[stay].any(0))
        gain = np.where(stay, 0, (mine & lost).sum((1, 2, 3)))
        if not gain.any():
            break
        rank[gain.argmax()] = -1.
        rank[np.argsort(rank, kind='stable')] = np.arange(len(rank))/len(rank)
    data['rank'][wide] = rank
    return data


def level_data(level):
    return outer(bends(level), level) if level else bends(0)


def locks(level):
    """Points and triangles of the wide cards alone at a level, and how many narrow ones it leaves out."""
    data, shared, v, tri, start, narrow = level_data(level), dict(hair.LEVELS), [], [], 0, 0
    hair.LEVELS.update(LEVELS)
    try:
        for k, p, _, _ in hair.thin(data, level):
            if data['layer'][k]:
                narrow += 1
                continue
            at = start + np.arange(p.shape[0]*p.shape[1]).reshape(p.shape[:2])
            quads = np.stack((at[:-1, :-1], at[:-1, 1:], at[1:, 1:], at[1:, :-1]), -1).reshape(-1, 4)
            v.append(p.reshape(-1, 3)*.001 + data['nose'])
            tri += [quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]]
            start += at.size
    finally:
        hair.LEVELS.update(shared)
    return np.concatenate(v), np.concatenate(tri), int((data['layer'] > 0).sum()) - narrow


def cards(ctx, level, name):
    data, settings, shared = level_data(level), core.settings(ctx.p.i, 'hair'), dict(hair.LEVELS)
    hair.LEVELS.update(LEVELS)
    try:
        obj = hair.mesh_of(ctx, data, level, name)
        shadow(obj.data, data, level, settings)
    finally:
        hair.LEVELS.update(shared)
    obj.data.materials[0] = silk(settings)
    ctx.link(obj)
    return obj, len(data['size'])


def grow(ctx):
    obj, count = cards(ctx, 0, ctx.name('Hair'))
    print(f"HERO hair {count} cards, {2*len(obj.data.polygons)} triangles", flush=True)
    return obj


def reduce(ctx, level):
    """The Hair mesh of a lower detail level on the same rig."""
    return cards(ctx, level, f"{ctx.name('Hair')}_LOD{level}")[0]
