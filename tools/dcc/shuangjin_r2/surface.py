"""Detail coordinates, slots and materials for the body, equipment and garments.

    python -B slot.py blender build.py -- --ids 24 --views torso torso_back legs

The body keeps its own maps and takes thread, grain and quilting from the shared
tiles by the CLS map. Everything else wears a shared tile in the colour of its
`Dye`. `Detail` counts tens of centimetres of cloth, U along the weft.

cast/<NN>/surface.json may correct first-pass equipment by piece name:
  "equipment": {"Sealing cord": {"slot": "Silk", "dye": "4F1F22"}, "belt_r/*": {"quiet": 0.8}}
and say how much road dust the lower garments carry, 0 to 1:
  "street": 0.5
and which new garments take large folds, if the code decides wrongly:
  "folds": {"Padded jacket": false}
"pieces" lifts new garments one by one (surface_palette.py):
  "pieces": {"Under coat body": {"lift": 1.6}}
cast/<NN>/surface.py may add its own work with dress(ctx).
"""
import json
import re

import bpy
import numpy as np

import core
import costume_seams
import surface_palette as palette

TILES = ('Hemp', 'Linen', 'Silk', 'Brocade', 'Damask', 'Quilt', 'Leather', 'Lacquer', 'Iron', 'Bronze', 'Timber', 'Rope',
         'Ceramic')
METAL = ('Iron', 'Bronze')
SILKS = ('Silk', 'Brocade', 'Damask')
CARDS = ('Fray', 'Straw')
WEAVES = ('Hemp', 'Silk', 'Leather', 'Quilt')       # R, G, B, A of CLS
OLD_METRES = {'Ramie': .17, 'Damask': .152, 'Timber': .192, 'Hide': .111, 'Bronze': .144}
# Large folds laid over the weave of new garments: tile, slope, ridges rubbed pale, hollows, uneven tone.
# Hemp hangs and creases. Linen is pressed, so pleats and collars in it stay clean. Silk folds softly: strong
# folds under its sheen read as wet leather.
FOLDS = {'Hemp': ('Drape', 2.8, .8, .24, 1.), 'Linen': ('Drape', .8, .5, .10, .9), 'Quilt': ('Drape', 1.1, .5, .14, 1.),
         'Silk': ('Drape', .55, .05, .10, .4), 'Brocade': ('Drape', .4, .05, .08, .35), 'Damask': ('Drape', .4, .05, .08, .35),
         'Leather': ('Hide', 1.1, .6, .30, 1.4)}
# Tangent of the tilt up to which a fold stays as it is, 35 degrees, and what it may still gain, up to 50. Steeper cloth
# would face the ground and turn black in the sun. The same numbers and formula as in Unreal (surface/ENGINE.md).
STEEP, GAIN = .700, .492
OWN = 14.8                                          # Degrees of relief from which a garment needs no added folds
DUST = (.150, .122, .088)
SHADE, RELIEF = .8, 1.                              # How much of the tile's colour and slope the body takes


def tiles():
    return json.loads((core.MAPS / 'tiles.json').read_text(encoding='utf-8'))


class Tree:
    """Short names for the few nodes used here."""

    def __init__(self, mat):
        mat.use_nodes = True
        self.tree = mat.node_tree
        self.tree.nodes.clear()
        self.out = self.node('OutputMaterial')
        self.shader = self.node('BsdfPrincipled')
        self.link(self.shader.outputs[0], self.out.inputs['Surface'])

    def node(self, kind, **values):
        n = self.tree.nodes.new('ShaderNode' + kind)
        n.location = (-220 * (len(self.tree.nodes) % 9), -260 * (len(self.tree.nodes) // 9))
        for k, v in values.items():
            setattr(n, k, v)
        return n

    def link(self, a, b):
        self.tree.links.new(a, b)

    def set(self, name, value):
        socket = self.shader.inputs[name]
        if hasattr(value, 'links'):
            self.link(value, socket)
        else:
            socket.default_value = value

    def math(self, how, *values, clamp=False):
        n = self.node('Math', operation=how, use_clamp=clamp)
        for socket, v in zip(n.inputs, values):
            self.link(v, socket) if hasattr(v, 'links') else setattr(socket, 'default_value', v)
        return n.outputs[0]

    def vector(self, how, a, b):
        n = self.node('VectorMath', operation=how)
        for k, v in enumerate((a, b)):
            if hasattr(v, 'links'):
                self.link(v, n.inputs['Scale'] if how == 'SCALE' and k else n.inputs[k])
            elif how == 'SCALE' and k:
                n.inputs['Scale'].default_value = v
            else:
                n.inputs[k].default_value = v
        return n.outputs['Value' if how == 'DOT_PRODUCT' else 'Vector']

    def uv(self, layer, scale=1.):
        out = self.node('UVMap', uv_map=layer).outputs['UV']
        return out if scale == 1. else self.vector('SCALE', out, scale)

    def image(self, path, uv, data=True):
        n = self.node('TexImage')
        n.image = bpy.data.images.load(str(path), check_existing=True)
        n.image.reload()
        n.image.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
        n.image.alpha_mode = 'STRAIGHT' if path.stem.endswith('_DA') else 'CHANNEL_PACKED'
        n.label = path.stem.rsplit('_', 1)[-1]
        self.link(uv, n.inputs['Vector'])
        return n

    def split(self, colour):
        n = self.node('SeparateColor')
        self.link(colour, n.inputs[0])
        return n.outputs

    def bump(self, colour, layer, strength=1.):
        n = self.node('NormalMap', uv_map=layer)
        self.link(colour, n.inputs['Color'])
        n.inputs['Strength'].default_value = strength
        return n.outputs[0]


# ---------------------------------------------------------------- the body

def body(p, mat):
    """The person's maps, with the thread of the shared tiles laid over cloth and hide."""
    t = Tree(mat)
    main = t.uv('UVMap')
    maps = {tag: t.image(core.map_path(p, tag), main, tag != 'D') for tag in ('D', 'N', 'ORM', 'MSK', 'CLS')}
    skin, eye, hair = t.split(maps['MSK'].outputs[0])[:3]
    _, rough, metal = t.split(maps['ORM'].outputs[0])[:3]
    share = [*t.split(maps['CLS'].outputs[0])[:3], t.math('SUBTRACT', maps['CLS'].outputs['Alpha'], 1 / 255, clamp=True)]
    info = tiles()
    shade = slope = None
    for name, w in zip(WEAVES, share):
        row = info[name]
        at = t.uv('Detail', .1 / row['width_m'])
        get = lambda tag: t.image(core.MAPS / f'T_SJ2_{name}_{tag}.png', at, tag != 'D').outputs[0]
        # Colour, roughness and slope all as departures from the tile's own mean.
        value = t.math('MULTIPLY', w, t.math('MULTIPLY_ADD', t.split(get('D'))[1], SHADE / row['mean_linear'][1], -SHADE))
        shade = value if shade is None else t.math('ADD', shade, value)
        rough = t.math('ADD', rough, t.math('MULTIPLY', w, t.math('SUBTRACT', t.split(get('ORM'))[1], row['mean_rough'])))
        tilt = t.vector('SCALE', t.vector('SUBTRACT', get('N'), (.5, .5, 1.)), w)
        slope = tilt if slope is None else t.vector('ADD', slope, tilt)
    t.set('Base Color', t.vector('SCALE', maps['D'].outputs[0], t.math('ADD', 1., shade)))
    t.set('Roughness', t.math('MAXIMUM', rough, .08))
    t.set('Metallic', metal)
    form = t.bump(maps['N'].outputs[0], 'UVMap')
    thread = t.bump(t.vector('ADD', slope, (.5, .5, 1.)), 'Detail', RELIEF)
    flat = t.node('NewGeometry').outputs['Normal']
    t.set('Normal', t.vector('NORMALIZE', t.vector('ADD', form, t.vector('SUBTRACT', thread, flat)), (0., 0., 0.)))
    sheen(t, t.math('MULTIPLY_ADD', share[0], .06, t.math('MULTIPLY', share[3], .08)))
    t.set('Anisotropic', t.math('MULTIPLY', share[1], .45))
    t.link(t.node('Tangent', direction_type='UV_MAP', uv_map='Detail').outputs[0], t.shader.inputs['Tangent'])
    # Skin, painted eyes and hair as in the first pass.
    t.set('Subsurface Weight', t.math('MULTIPLY', skin, .156))
    t.set('Subsurface Scale', .00142)
    t.set('Subsurface Radius', (1., .39, .23))
    t.set('Coat Weight', t.math('MULTIPLY', eye, .13))
    t.set('Coat Roughness', .232)
    # Loose fibre shades itself, so matte cloth reflects about half of what hide does.
    t.set('Specular IOR Level', t.math('SUBTRACT', t.math('MULTIPLY_ADD', share[1], .06, .34),
                                       t.math('MULTIPLY', t.math('ADD', share[0], share[3]), .16)))


def sheen(t, weight):
    """Loose fibre that catches light at the edge of a fold."""
    t.set('Sheen Weight', weight)
    t.set('Sheen Roughness', .55)
    t.set('Sheen Tint', (.62, .58, .52, 1.))


# ---------------------------------------------------------------- shared slots

def folded(t, weave, folds, strength):
    """Colour of the normal map of a weave that lies on folds `strength` times as steep. Steep folds bend softly to a limit."""
    def slope(colour, k):
        # Sideways part and height of the unpacked normal, with only its tilt made k times as strong.
        tilt = t.vector('SCALE', t.vector('SUBTRACT', colour, (.5, .5, 1.)), t.math('MULTIPLY', k, 2.))
        up = t.node('SeparateXYZ')
        t.link(tilt, up.inputs[0])
        return t.vector('MULTIPLY', tilt, (1., 1., 0.)), t.math('MAXIMUM', t.math('ADD', up.outputs[2], 1.), .2)
    side, up = slope(folds, strength)
    size = t.node('VectorMath', operation='LENGTH')
    t.link(side, size.inputs[0])
    tilt = t.math('DIVIDE', size.outputs['Value'], up)
    over = t.math('MAXIMUM', t.math('SUBTRACT', tilt, STEEP), 0.)
    bent = t.math('MULTIPLY', t.math('SUBTRACT', 1., t.math('EXPONENT', t.math('DIVIDE', over, -GAIN))), GAIN)
    bent = t.math('DIVIDE', t.math('ADD', t.math('MINIMUM', tilt, STEEP), bent), t.math('MAXIMUM', tilt, 1e-5))
    fold = t.vector('SCALE', side, t.math('DIVIDE', bent, up))
    side, up = slope(weave, 1.)
    both = t.vector('ADD', t.vector('SCALE', side, t.math('DIVIDE', 1., up)), fold)
    return t.vector('ADD', t.vector('SCALE', both, .5), (.5, .5, 1.))



def shared(name):
    """The material of one shared slot, built from its tile. Any stand-in under the name is rebuilt."""
    label = f'M_SJ2_{name}'
    mat = bpy.data.materials.get(label) or bpy.data.materials.new(label)
    if mat.get('tile') == name:
        return mat
    if 'stand_in' in mat:
        del mat['stand_in']
    t = Tree(mat)
    dye = t.node('VertexColor', layer_name='Dye')
    get = lambda tag, at, data=True: t.image(core.MAPS / f'T_SJ2_{name}_{tag}.png', at, data)
    if name in CARDS:
        at = t.uv('UVMap')
        image = get('DA', at, False)
        colour, worn = image.outputs[0], None
        t.set('Alpha', image.outputs['Alpha'])
        t.set('Roughness', .86)
        normal = t.bump(get('N', at).outputs[0], 'UVMap')
        # Threads look the same from behind.
        t.set('Subsurface Weight', 0.)
    else:
        at = t.uv('Detail', .1 / tiles()[name]['width_m'])
        colour, worn = get('D', at, False).outputs[0], dye.outputs['Alpha']
        _, rough, metal = t.split(get('ORM', at).outputs[0])[:3]
        relief = get('N', at).outputs[0]
        if name in FOLDS:
            large, slope, rub, deep, uneven = FOLDS[name]
            wide = t.uv('Detail', .1 / tiles()[large]['width_m'])
            find = lambda tag: t.image(core.MAPS / f'T_SJ2_{large}_{tag}.png', wide).outputs[0]
            open_, tone, ridge = t.split(find('ORM'))[:3]
            if large == 'Drape':        # Negative U marks a garment with relief of its own. See cut().
                sign = t.node('SeparateXYZ')
                t.link(t.uv('Detail'), sign.inputs[0])
                on = t.math('GREATER_THAN', sign.outputs[0], 0.)
                slope, rub, deep = (t.math('MULTIPLY', on, k) for k in (slope, rub, deep))
            relief = folded(t, relief, find('N'), slope)
            colour = t.vector('SCALE', colour, t.math('MULTIPLY', t.math('SUBTRACT', 1., t.math('MULTIPLY', t.math('SUBTRACT', 1., open_), deep)),
                                                      t.math('MULTIPLY_ADD', tone, uneven, 1. - .5 * uneven)))
            worn = t.math('MULTIPLY_ADD', ridge, rub, worn, clamp=True)
        # Wear roughs up cloth and hide, and polishes metal.
        t.set('Roughness', t.math('MULTIPLY_ADD', worn, -.14 if name in METAL else .06, rough))
        t.set('Metallic', metal)
        normal = t.bump(relief, 'Detail')
    mixed = t.node('Mix', data_type='RGBA', blend_type='MULTIPLY')
    mixed.inputs['Factor'].default_value = 1.
    t.link(colour, mixed.inputs[6])
    t.link(dye.outputs['Color'], mixed.inputs[7])
    colour = mixed.outputs[2]
    if worn is not None and name in METAL:
        bright = t.math('MULTIPLY_ADD', t.math('MULTIPLY', worn, worn), 3.2 if name == 'Iron' else 1.2, 1.)
        colour = t.vector('SCALE', colour, bright)
    elif worn is not None:
        # Worn places go pale and lose colour.
        grey = t.node('Mix', data_type='RGBA')
        t.link(t.math('MULTIPLY', worn, .4), grey.inputs['Factor'])
        t.link(colour, grey.inputs[6])
        pale = t.node('HueSaturation')
        pale.inputs['Saturation'].default_value, pale.inputs['Value'].default_value = .6, 1.5
        t.link(colour, pale.inputs['Color'])
        t.link(pale.outputs[0], grey.inputs[7])
        colour = grey.outputs[2]
    t.set('Base Color', colour)
    t.set('Normal', normal)
    t.set('Specular IOR Level', .5 if name in ('Lacquer', 'Ceramic') else .34 if name in ('Leather', 'Timber') else
          .40 if name in SILKS else .20 if name not in ('Iron', 'Bronze') else .5)
    if name in ('Hemp', 'Linen', 'Quilt', 'Rope'):
        sheen(t, .06)
    if name in SILKS:
        t.set('Anisotropic', .45)
        t.link(t.node('Tangent', direction_type='UV_MAP', uv_map='Detail').outputs[0], t.shader.inputs['Tangent'])
    if name in ('Lacquer', 'Ceramic'):
        t.set('Coat Weight', .25)
        t.set('Coat Roughness', .22)
    mat['tile'] = name
    return mat


# ---------------------------------------------------------------- coordinates

def loops(mesh):
    """Corner UVs, first corner and corner count of each polygon, and its slot."""
    uv = np.empty(2 * len(mesh.loops), 'f')
    mesh.uv_layers['UVMap'].uv.foreach_get('vector', uv)
    start, count, slot = (np.empty(len(mesh.polygons), 'i') for _ in range(3))
    mesh.polygons.foreach_get('loop_start', start)
    mesh.polygons.foreach_get('loop_total', count)
    mesh.polygons.foreach_get('material_index', slot)
    return uv.reshape(-1, 2).astype('d'), start, count, slot


def set_detail(mesh, values):
    layer = mesh.uv_layers.get('Detail') or mesh.uv_layers.new(name='Detail')
    layer.uv.foreach_set('vector', np.asarray(values, 'f').ravel())
    mesh.uv_layers.active = mesh.uv_layers['UVMap']
    mesh.uv_layers['UVMap'].active_render = True


def isotropic(obj):
    """Tens of centimetres per UV unit in each polygon's island, for meshes with no measured cloth."""
    mesh = obj.data
    uv, start, count, _ = loops(mesh)
    v = core.vertices(obj)
    corner = np.empty(len(mesh.loops), 'i')
    mesh.loops.foreach_get('vertex_index', corner)
    a, b, c = v[corner[start]], v[corner[start + 1]], v[corner[start + 2]]
    s, t = uv[start + 1] - uv[start], uv[start + 2] - uv[start]
    real = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    flat = abs(s[:, 0] * t[:, 1] - s[:, 1] * t[:, 0])
    return uv * np.sqrt(real.sum() / max(flat.sum(), 1e-12)) * 10.


def body_detail(ctx):
    """Carry the measured grain of each garment onto today's body by its place in the atlas."""
    from mathutils.bvhtree import BVHTree
    path = core.WORK / 'surface' / 'grain' / f'{ctx.p.i:02d}.npz'
    mesh = ctx.body.data
    uv, start, count, slot = loops(mesh)
    out = uv * 20.
    if path.is_file():
        data = np.load(path)
        old, detail = data['uv'].astype('d'), data['detail'].astype('d')
        flat = np.concatenate((old.reshape(-1, 2), np.zeros((3 * len(old), 1))), 1)
        tree = BVHTree.FromPolygons(flat.tolist(), np.arange(3 * len(old)).reshape(-1, 3).tolist(), all_triangles=True)
        owner = np.repeat(np.arange(len(start)), count)
        centre = np.stack([np.bincount(owner, uv[:, k], len(start)) for k in (0, 1)], 1) / count[:, None]
        # The pinned triangle under the middle of each polygon.
        tri = np.full(len(start), -1)
        for k in np.flatnonzero(slot == 0):
            hit = tree.find_nearest((centre[k, 0], centre[k, 1], 0.))[2]
            tri[k] = -1 if hit is None else hit
        cross = lambda s, t: s[..., 0] * t[..., 1] - s[..., 1] * t[..., 0]
        k = np.flatnonzero(tri[owner] >= 0)
        a, b, c = np.moveaxis(old[tri[owner[k]]], 1, 0)
        area = cross(b - a, c - a)
        area = np.where(abs(area) < 1e-14, 1e-14, area)
        w = np.stack((cross(b - uv[k], c - uv[k]), cross(c - uv[k], a - uv[k]), cross(a - uv[k], b - uv[k])), 1) / area[:, None]
        out[k] = np.einsum('ij,ijk->ik', np.clip(w, -4., 5.), detail[tri[owner[k]]])
    set_detail(mesh, out)


# ---------------------------------------------------------------- equipment

def equipment(ctx):
    """First-pass props: real slots, measured detail and the quieter palette."""
    obj, mesh = ctx.gear, ctx.gear.data
    old = [m.name.split('.')[0] if m else '' for m in mesh.materials]
    if not any(name.startswith('M_SJ_') for name in old):
        return
    uv, start, count, slot = loops(mesh)
    if 'Detail' not in mesh.uv_layers:
        scale = np.array([OLD_METRES.get(n.removeprefix('M_SJ_'), .1) * 10. for n in old])
        set_detail(mesh, uv * np.repeat(scale[slot], count)[:, None])
    names, piece = pieces(obj)
    dye = np.empty(4 * len(mesh.vertices), 'f')
    mesh.color_attributes['Dye'].data.foreach_get('color', dye)
    dye = dye.reshape(-1, 4)
    corner = np.empty(len(mesh.loops), 'i')
    mesh.loops.foreach_get('vertex_index', corner)
    of = piece[corner[start]]
    rules = ctx.settings('surface').get('equipment', {})
    slots, index = [], np.zeros(len(start), 'i')
    for n in np.unique(of):
        full = names[n]
        rule = {}
        for wanted, value in rules.items():
            if wanted in (full, full.split('/')[-1]) or wanted.endswith('/*') and full.startswith(wanted[:-1]):
                rule |= value
        mine = piece == n
        polys = np.flatnonzero(of == n)
        for m in np.unique(slot[polys]):
            part = polys[slot[polys] == m]
            points = np.unique(np.concatenate([corner[s:s + c] for s, c in zip(start[part], count[part])]))
            colour = dye[points, :3]
            new = rule.get('slot') or palette.slot(old[m], full.split('/')[-1], np.median(colour, 0))
            if new not in slots:
                slots.append(new)
            index[part] = slots.index(new)
            target = palette.linear(rule['dye']) if 'dye' in rule else None
            dye[points, :3] = palette.quiet(colour, new, target, rule.get('quiet', 1.))
        # The first pass left alpha at one. It is wear here.
        dye[mine, 3] = rule.get('wear', .25)
    mesh.color_attributes['Dye'].data.foreach_set('color', dye.ravel())
    mesh.materials.clear()
    for name in slots:
        mesh.materials.append(shared(name))
    mesh.polygons.foreach_set('material_index', index)
    mesh.update()


def pieces(obj):
    """Names of the pieces and the piece of every vertex."""
    mesh = obj.data
    if 'Piece' in mesh.attributes and 'pieces' in obj:
        piece = np.empty(len(mesh.vertices), 'i')
        mesh.attributes['Piece'].data.foreach_get('value', piece)
        return json.loads(obj['pieces']), piece
    return ['part'], np.zeros(len(mesh.vertices), 'i')


def islands(mesh):
    """A number for the connected part that each vertex belongs to."""
    edge = np.empty(2 * len(mesh.edges), 'i')
    mesh.edges.foreach_get('vertices', edge)
    a, b = edge.reshape(-1, 2).T
    label = np.arange(len(mesh.vertices))
    while True:
        low = np.minimum(label[a], label[b])
        after = label.copy()
        np.minimum.at(after, a, low)
        np.minimum.at(after, b, low)
        after = after[after]
        if np.array_equal(after, label):
            return label
        label = after


def own_relief(mesh, part):
    """How far the faces of each part turn from their surroundings of 5 cm, in degrees. Quilting and pleats reach 15 and more."""
    from mathutils.kdtree import KDTree
    n = len(mesh.polygons)
    centre, normal, area, first = np.empty(3 * n, 'f'), np.empty(3 * n, 'f'), np.empty(n, 'f'), np.empty(n, 'i')
    mesh.polygons.foreach_get('center', centre)
    mesh.polygons.foreach_get('normal', normal)
    mesh.polygons.foreach_get('area', area)
    mesh.polygons.foreach_get('loop_start', first)
    corner = np.empty(len(mesh.loops), 'i')
    mesh.loops.foreach_get('vertex_index', corner)
    centre, normal, of = centre.reshape(-1, 3), normal.reshape(-1, 3), part[corner[first]]
    out, size = {}, {}
    for k in np.unique(of):
        ids = np.flatnonzero((of == k) & (area > 1e-9))
        size[k] = float(area[ids].sum())
        if size[k] < .02:
            continue
        tree = KDTree(len(ids))
        for m, q in enumerate(centre[ids]):
            tree.insert(q, m)
        tree.balance()
        some = np.random.default_rng(5).choice(len(ids), min(160, len(ids)), False)
        turn = []
        for m in some:
            near = ids[[hit[1] for hit in tree.find_range(centre[ids[m]], .05)]]
            near = near[normal[near] @ normal[ids[m]] > .2]
            mean = (normal[near] * area[near, None]).sum(0)
            turn.append(np.degrees(np.arccos(np.clip(normal[ids[m]] @ mean / max(np.linalg.norm(mean), 1e-9), -1., 1.))))
        out[k] = float(np.average(turn, weights=area[ids[some]] + 1e-12))
    return out, size


def cut(obj, rules):
    """Cut each piece from its own place on the bolt, so that two legs do not fold alike.

    A garment that is quilted, pleated or gathered has relief of its own. It gets
    negative U, and there the Drape tile lays no folds. `rules` may overrule this
    by the first words of a name: {"Padded jacket": false}.
    """
    mesh = obj.data
    if 'cut' in mesh:
        return
    corner = np.empty(len(mesh.loops), 'i')
    mesh.loops.foreach_get('vertex_index', corner)
    at = np.empty(2 * len(mesh.loops), 'f')
    layer = mesh.uv_layers['Detail'].uv
    layer.foreach_get('vector', at)
    at = at.reshape(-1, 2)
    names, part = pieces(obj) if 'Piece' in mesh.attributes else ([], islands(mesh))
    relief, size = own_relief(mesh, part)
    # The panels of one coat go together.
    title = {k: re.sub(r'( (left|right|front|back|body)|_[lr])+$', '', names[k]) if k < len(names) else str(k) for k in size}
    mine = part[corner]
    rng = np.random.default_rng(24)
    for k in size:
        group = [q for q in relief if title[q] == title[k]]
        folds = sum(relief[q] * size[q] for q in group) / max(sum(size[q] for q in group), 1e-9) < OWN if group else True
        folds = next((v for word, v in rules.items() if title[k].startswith(word)), folds)
        ids = np.flatnonzero(mine == k)
        low, high = at[ids].min(0), at[ids].max(0)
        at[ids] += rng.uniform(.1, 7.2, 2) - low if folds else [-.1 - high[0], -low[1]]
    layer.foreach_set('vector', at.astype('f').ravel())
    mesh['cut'] = 1


def lift(obj, rules):
    """Lighten the dark dyes of new cloth, before any road dust. Each point by itself, so dirt, fading and shade survive."""
    mesh = obj.data
    if 'lift' in mesh or 'Dye' not in mesh.color_attributes:
        return
    _, start, count, slot = loops(mesh)
    corner = np.empty(len(mesh.loops), 'i')
    mesh.loops.foreach_get('vertex_index', corner)
    dye = np.empty(4 * len(mesh.vertices), 'f')
    layer = mesh.color_attributes['Dye'].data
    layer.foreach_get('color', dye)
    dye = dye.reshape(-1, 4)
    of = np.repeat(slot, count)
    names, part = pieces(obj)
    rule = [palette.own(rules, name) for name in names]
    for k, mat in enumerate(mesh.materials):
        points = np.unique(corner[of == k])
        for n in np.unique(part[points]) if mat else ():
            mine = points[part[points] == n]
            dye[mine, :3] = palette.lifted(dye[mine, :3], mat.name.removeprefix('M_SJ2_').split('.')[0], rule[n])
    layer.foreach_set('color', dye.ravel())
    mesh['lift'] = float(rules.get('lift', palette.LIFT))


def street(obj, amount):
    """Road dust in the dye of cloth and hide, from the ground up to the knee."""
    mesh = obj.data
    if not amount or 'street' in mesh or 'Dye' not in mesh.color_attributes:
        return
    _, start, count, slot = loops(mesh)
    names = [m.name.removeprefix('M_SJ2_').split('.')[0] if m else '' for m in mesh.materials]
    corner = np.empty(len(mesh.loops), 'i')
    mesh.loops.foreach_get('vertex_index', corner)
    soft = np.zeros(len(mesh.vertices), bool)
    soft[corner[np.isin(np.repeat(slot, count), [k for k, n in enumerate(names) if n in FOLDS])]] = True
    v = core.vertices(obj)
    dye = np.empty(4 * len(v), 'f')
    layer = mesh.color_attributes['Dye'].data
    layer.foreach_get('color', dye)
    dye = dye.reshape(-1, 4)
    # Uneven shores: a few slow waves are enough at the spacing of these points.
    wave = sum(np.sin(v @ np.array(k) + p) for k, p in (((23, 9, 14), 0.), ((-17, 31, 8), 2.), ((41, -26, 33), 4.), ((9, 52, -47), 1.))) / 4.
    height = v[:, 2] + .05 * wave
    dust = amount * soft * (.52 * np.clip((.50 - height) / .42, 0., 1.)**1.4 + .25 * np.clip((.12 - height) / .10, 0., 1.)) * (.8 + .4 * wave)
    dust = np.clip(dust, 0., .8)[:, None]
    dye[:, :3] += (np.array(DUST) * 1.35 - dye[:, :3]) * dust
    layer.foreach_set('color', dye.ravel())
    mesh['street'] = float(amount)


def redress(obj):
    """Give every shared slot of a new mesh its finished tile."""
    for mat in list(obj.data.materials):
        name = mat.name.removeprefix('M_SJ2_').split('.')[0] if mat else ''
        if name in TILES + CARDS:
            shared(name)


def apply(ctx):
    p = ctx.p
    body_detail(ctx)
    main = ctx.body.data.materials[0]
    if core.map_path(p, 'CLS').is_file():
        main.name = f'M_SJ2_{p.key}'
        body(p, main)
    else:
        print(f'SURFACE {p.i:02d} has no CLS map yet. The body keeps its first cloth.')
    if ctx.gear:
        equipment(ctx)
    for obj in ctx.arm.children:
        if obj.type == 'MESH' and obj is not ctx.body and obj.name.startswith(core.stem(p)):
            if obj.data.uv_layers.get('UVMap') and any(
                    m and m.name.removeprefix('M_SJ2_').split('.')[0] in TILES + CARDS for m in obj.data.materials):
                if 'Detail' not in obj.data.uv_layers:
                    set_detail(obj.data, isotropic(obj))
                if obj is not ctx.gear:         # Equipment stays on the flat corner of the Drape tile.
                    cut(obj, ctx.settings('surface').get('folds', {}))
                    if obj is ctx.object('Garments'):
                        # After cut(), which gives each piece its place on the bolt. No folds jump at the seams of a jacket.
                        costume_seams.hush(obj, (FOLDS, STEEP, GAIN))
                        lift(obj, ctx.settings('surface'))
                    street(obj, ctx.settings('surface').get('street', .5))
                redress(obj)
    hook = ctx.hook('surface')
    if hook and hasattr(hook, 'dress'):
        hook.dress(ctx)
