"""Set-in after a bake: calmer dyes and wear with a cause, in the live colour map and in the new garments alike.

    python -B setin_dye.py 20 [--base FOLDER] [--out FOLDER]

A plain bake brings old paint back at the repaired places, so this step never
bakes. It regrades the finished maps garment by garment and keeps their folds,
grain and wear. Skin, hair, face and metal keep every bit. `dress(ctx)` does the
same to the `Dye` of garments and equipment at build time, so front and back
match: cast/<NN>/surface.py calls it.

--base holds the maps before this step (Saved/ShuangjinR2/surface/cured). Always
start from them, because a second pass over its own result would shift twice.

"finish" in cast/<NN>/surface.json, colours as they show after the lift:
  "dyes"    {old: new}. A garment of the body map takes the row of its own lifted dye, a new garment the row
            nearest to its middle colour. What is near no row keeps its dye, and so do metal, wood and glaze.
  "body"    {garment: [old, new]} and
  "pieces"  {first words of a name: [old, new]} overrule that by name. The longest match wins. [] keeps a dye.
  "mute"    {first words of a name: [lightness, chroma]} factors, for props of many colours.
  "wear"    a list of marks, laid down in this order. Each has "kind", "much" 0 to 1 and may have
            "on", names of garments and pieces, or "not". Places are metres in the bind pose:
            "at" [x, y, z] or a line [x, y, z, x, y, z], "r" its radius, "dye" the colour of the mark.
    ground  dust or mud that climbs from the road to "top"
    hem     the lowest "high" metres of a piece, trodden: dirt in it and threads worn pale
    sun     bleached where cloth faces the sky, above "low"
    stain   soaked in, with a darker rim. "wet" darkens in place of a colour
    run     a stain that ran down "long" metres
    grease  polish under a hand or a rope: darker, and smoother on the body map
    rub     threads worn pale
NumPy only down to `labels`, because Blender's Python has no SciPy.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

import numpy as np

import core
import surface_palette as palette

DUST = np.array([.150, .122, .088])
RIGID = ('Iron', 'Bronze', 'Ceramic', 'Lacquer', 'Timber', 'Straw')     # Slots that take no soaked stains


def ease(a, b, x):
    t = np.clip((np.asarray(x, 'd') - a) / (b - a), 0., 1.)
    return t * t * (3. - 2. * t)


def noise(P, size, seed=0):
    """Smooth noise in space, about -1 to 1, with features of `size` metres. Two octaves."""
    out = 0.
    for octave, share in ((1., .68), (2.3, .32)):
        q = np.asarray(P, 'd') * octave / size + 57.31 * (seed + octave)
        i = np.floor(q).astype('q')
        f = q - i
        f = f * f * (3. - 2. * f)
        total = 0.
        for corner in range(8):
            d = np.array([corner & 1, corner >> 1 & 1, corner >> 2])
            h = (i + d) @ np.array([73856093, 19349663, 83492791]) + 7919 * seed
            h = (h ^ (h >> 13)) * 1274126177 & 0xffffffff
            h = ((h ^ (h >> 16)) & 0xffff) / 32767.5 - 1.
            total = total + h * np.prod(np.where(d, f, 1. - f), 1)
        out = out + share * total
    return np.clip(out * 1.7, -1., 1.)


def regrade(rgb, old, new):
    """Move linear colours from one dye to another. What is not that dye, such as dust or a pale thread, stays."""
    c, a, b = palette.lab(rgb), palette.lab(old), palette.lab(new)
    wide = np.hypot(a[1], a[2])
    tone = c[..., 0] / max(a[0], 1.)
    if wide > 5.:       # How much of the old hue is in here, against how much its lightness leads us to expect.
        hue = np.clip((c[..., 1:] @ a[1:]) / wide**2, 0., 1.6)
        share = ease(.04, .40, hue / np.maximum(tone, .35))
    else:               # A grey dye: everything near its lightness that has no colour of its own.
        hue = share = ease(16., 8., np.hypot(c[..., 1] - a[1], c[..., 2] - a[2]))
    out = c.copy()
    out[..., 0] = c[..., 0] * (1. + share * (b[0] / max(a[0], 1.) - 1.))
    out[..., 1:] += (hue * np.maximum(share, .0))[..., None] * (b[1:] - a[1:])
    return palette.from_lab(out)


def reach(P, rule, seed):
    """Distance from the middle or the line of a mark in units of its radius, with an uneven shore."""
    at = np.array(rule['at'], 'd')
    q = P - at[:3]
    if len(at) == 6:
        u = at[3:] - at[:3]
        q = q - np.clip(q @ u / (u @ u), 0., 1.)[:, None] * u
    return np.linalg.norm(q, axis=1) / rule['r'] + rule.get('ragged', .28) * noise(P, rule['r'] * .7, seed)


FOOT = re.compile('shoe|sole|strap|boot|sandal', re.I)       # The bake has soiled these already


def drop(P):
    """Height over the lower edge of the same piece in the same direction, in metres."""
    middle = (P.min(0) + P.max(0)) / 2.
    way = ((np.arctan2(P[:, 1] - middle[1], P[:, 0] - middle[0]) / (2. * np.pi) + .5) * 72).astype('i') % 72
    low = np.full(72, np.inf)
    np.minimum.at(low, way, P[:, 2])
    low = np.minimum(low, np.minimum(np.roll(low, 1), np.roll(low, -1)))
    bottom, top = P[:, 2].min(), P[:, 2].max()      # the side edge of a panel is no hem
    low = np.where(low > bottom + .4 * (top - bottom), bottom, low)
    return P[:, 2] - low[way]


def nearest(rows, colour, most):
    """The row of "dyes" that a colour belongs to. Hue counts double, because dust and sun change lightness."""
    if not rows:
        return None
    c = palette.lab(colour)
    far = {old: float(np.linalg.norm((palette.lab(palette.linear(old)) - c) * (.6, 1.3, 1.3))) for old in rows}
    old = min(far, key=far.get)
    return [old, rows[old]] if far[old] < most else None


def chosen(rules, name):
    """The marks for one garment. Road dust lies thinner on shoes, which carry it from the bake."""
    return [{**r, 'much': .4 * r.get('much', .5)} if r['kind'] == 'ground' and FOOT.search(name) else r for r in rules if meant(r, name)]


def spacing(P):
    """Distance between neighbouring points of a garment, in metres."""
    some = P[np.linspace(0, len(P) - 1, min(len(P), 60)).astype('i')]
    far = np.sort(np.linalg.norm(P[None] - some[:, None], axis=2), 1)
    far = np.where(far > 1e-5, far, np.inf)          # both faces and seams repeat a point
    return float(np.median(np.sort(far, 1)[:, min(3, len(P) - 1)]))


def meant(rule, name):
    hit = lambda words: any(name.startswith(w) for w in words)
    return (hit(rule['on']) if 'on' in rule else True) and not hit(rule.get('not', ()))


def near(P, N, rule):
    """The points a mark can reach at all, so that a small stain does not cost a whole coat."""
    kind = rule['kind']
    if kind == 'ground':
        return np.flatnonzero(P[:, 2] < rule['top'] + .11)
    if kind == 'sun':
        return np.flatnonzero((N[:, 2] > -.05) & (P[:, 2] > rule.get('low', .9)))
    if kind == 'hem':
        return np.arange(len(P))
    at = np.array(rule['at'], 'd').reshape(-1, 3)
    wide = 1.45 * rule['r']
    low, high = at.min(0) - wide, at.max(0) + wide
    low[2] -= rule.get('long', 0.)
    return np.flatnonzero(((P > low) & (P < high)).all(1))


def wear(P, N, rgb, rules, dye, below=None, step=0.):
    """Lay the marks on linear colours. Returns the colours, added wear 0 to 1 and a change of roughness.

    `step` is the distance of the points. A shore is never sharper than that, or it would turn into stairs."""
    c, worn, rough = np.asarray(rgb, 'd').copy(), np.zeros(len(P)), np.zeros(len(P))
    for seed, rule in enumerate(rules):
        if rule['kind'] == 'hem' and below is None:
            continue
        k = near(P, N, rule)
        if len(k):
            c[k], more, dull = mark(P[k], N[k], c[k], rule, seed, dye, None if below is None else below[k], step)
            worn[k] += more
            rough[k] += dull
    return np.clip(c, 0., 1.), worn, rough


def mark(P, N, c, rule, seed, dye, below, step=0.):
    """One mark on the points it can reach."""
    much, kind, light = rule.get('much', .5), rule['kind'], np.array([.2126, .7152, .0722])
    worn, rough = np.zeros(len(P)), np.zeros(len(P))
    grey = (c @ light)[:, None]
    # Folds and thread stay visible through every mark.
    tone = np.clip(grey / max(float(dye @ light), .004), .45, 1.5)
    paint = palette.linear(rule['dye']) if 'dye' in rule else DUST
    if kind == 'ground':
        shore = P[:, 2] + .09 * noise(P * [1., 1., .35], .11, seed) + .02 * noise(P, .03, seed + 50)
        w = ease(rule['top'], rule.get('low', .05), shore)**1.5 * (.62 + .30 * noise(P, .045, seed + 90) + .16 * noise(P, .014, seed + 91))
    elif kind == 'hem':
        high = rule.get('high', .05)
        w = ease(high, high * .15, below + high * .45 * noise(P, .035, seed))
        worn = .7 * much * ease(.012, .002, below) * (.6 + .4 * noise(P, .015, seed + 7))
    elif kind == 'sun':
        w = ease(-.05, .85, N[:, 2]) * ease(rule.get('low', .9), rule.get('low', .9) + .25, P[:, 2]) * (.8 + .2 * noise(P, .06, seed))
    else:
        q = P
        if kind == 'run':       # A run is a stain whose lower half is drawn out into tongues.
            top = rule['at'][2]
            deep = np.maximum(top - P[:, 2], 0.) / rule['long']
            tongue = np.clip(.62 + .55 * noise(P * [1., 1., .08], rule.get('wide', .022), seed + 3), .05, 1.)
            q = P.copy()
            q[:, 2] = np.where(P[:, 2] < top, top - deep / tongue * rule['r'], P[:, 2])
        d = reach(q, rule, seed)
        if kind in ('stain', 'run'):
            soft = min(step / rule['r'], 1.)
            rim = .28 * max(0., 1. - 2.5 * soft)            # the tide line needs points to sit on
            w = ease(1.08 + .5 * soft, .72 - .55 * soft, d) * (1. - rim + .16 * noise(P, .03, seed + 20))
            w += rim * np.exp(-((d - .92) / .10)**2)
            w *= 1. - .45 * ease(.35, 1., soft)
        else:
            w = ease(1.1, .25, d) * (.85 + .15 * noise(P, .02, seed + 20))
    w = np.clip(much * w, 0., 1.)
    if kind == 'grease':
        c, rough, worn = c * (1. - .42 * w)[:, None], -.20 * w, -.8 * w
    elif kind == 'rub':
        c, worn = c + (np.clip(.60 * c + .55 * grey + .016, 0., 1.) - c) * w[:, None], .5 * w
    elif kind == 'sun':
        c = c + (.62 * c + .62 * grey + .010 - c) * w[:, None]
    elif rule.get('wet'):
        c, rough = c * (1. - .66 * w)[:, None], -.16 * w
    else:
        c, rough = c + (paint * tone - c) * w[:, None], .05 * w
    return c, worn, rough


# ---------------------------------------------------------------- new garments, at build time

def longest(table, name):
    found = [k for k in table if name.startswith(k)]
    return table[max(found, key=len)] if found else None


def redye(name, slot, P, N, dye, rule, say=None):
    """The `Dye` of one piece after the regrade and the wear. Offline trials call this too."""
    pair = longest(rule.get('pieces', {}), name)
    out = np.asarray(dye, 'd').copy()
    if pair is None and slot not in RIGID:
        pair = nearest(rule.get('dyes'), np.median(out[:, :3], 0), 8.)
    if pair:
        out[:, :3] = regrade(out[:, :3], palette.linear(pair[0]), palette.linear(pair[1]))
    others = [] if longest(rule.get('pieces', {}), name) is not None or slot in RIGID else rule.get('dyes', {}).items()
    first = palette.lab(np.asarray(dye, 'd')[:, :3])
    for old, new in others:         # A lining or a facing in another colour has no name of its own.
        row, main = palette.lab(palette.linear(old)), palette.lab(palette.linear(pair[0])) if pair else np.median(first, 0)
        if pair and old == pair[0] or np.linalg.norm(row[1:] - main[1:]) < 9.:
            continue
        off, far = np.linalg.norm(first[:, 1:] - row[1:], axis=1), np.linalg.norm(first[:, 1:] - main[1:], axis=1)
        at = np.flatnonzero((np.linalg.norm((first - row) * (.5, 1., 1.), axis=1) < 10.) & (off < .8 * far))
        if len(at) > .04 * len(P):      # fewer points are a stain, not a lining
            out[at, :3] = regrade(np.asarray(dye, 'd')[at, :3], palette.linear(old), palette.linear(new))
    calm = longest(rule.get('mute', {}), name)
    if calm:
        out[:, :3] = palette.from_lab(palette.lab(out[:, :3]) * (calm[0], calm[1], calm[1]))
    if say is not None:
        say.append((name, slot, pair))
    marks = chosen(rule.get('wear', ()), name)
    if slot in RIGID:       # Hard things are dyed by name only, and marked when a rule names them.
        marks = [m for m in marks if 'on' in m]
    if marks:
        base = palette.linear(pair[1]) if pair else np.median(out[:, :3], 0)
        out[:, :3], worn, _ = wear(P, N, out[:, :3], marks, base, drop(P), spacing(P))
        out[:, 3] = np.clip(out[:, 3] + worn, 0., 1.)
    return out


def lay_legs(ctx, legs):
    """Move trouser legs to a quiet place of the fold tile. Goes before dress(), which marks the garments as finished.

    legs: {name: (U of its seam, scale along U, slant of V, lowest V)}, in tens of centimetres. A hollow of the tile used to
    end at the seam and looked like a dark patch with a hard edge.
    """
    from surface import pieces
    obj = ctx.object('Garments')
    if 'finish' in obj.data:
        return
    mesh = obj.data
    names, piece = pieces(obj)
    corner = np.empty(len(mesh.loops), 'i')
    mesh.loops.foreach_get('vertex_index', corner)
    at = np.empty(2 * len(mesh.loops), 'f')
    layer = mesh.uv_layers['Detail'].uv
    layer.foreach_get('vector', at)
    at = at.reshape(-1, 2)
    for name, (u, scale, slant, v) in legs.items():
        k = np.flatnonzero(piece[corner] == names.index(name))
        run, low = at[k, 0] - at[k, 0].min(), at[k, 1].min()
        at[k] = np.stack((u + run * scale, v + at[k, 1] - low + run * slant), 1)
    layer.foreach_set('vector', at.ravel())


def dress(ctx):
    """For cast/<NN>/surface.py: regrade and wear every new garment and prop, after the lift and the road dust."""
    from surface import loops, pieces
    rule = ctx.settings('surface').get('finish', {})
    for part in ('Garments', 'Equipment'):
        obj = ctx.object(part)
        if obj is None or 'finish' in obj.data or 'Dye' not in obj.data.color_attributes:
            continue
        mesh = obj.data
        names, piece = pieces(obj)
        dye, N = np.empty(4 * len(mesh.vertices), 'f'), np.empty(3 * len(mesh.vertices), 'f')
        mesh.color_attributes['Dye'].data.foreach_get('color', dye)
        mesh.vertices.foreach_get('normal', N)
        dye, N, P = dye.reshape(-1, 4), N.reshape(-1, 3), core.vertices(obj)
        _, _, count, index = loops(mesh)
        corner = np.empty(len(mesh.loops), 'i')
        mesh.loops.foreach_get('vertex_index', corner)
        slot = np.zeros(len(P), 'i')
        slot[corner] = np.repeat(index, count)
        mats = [m.name.removeprefix('M_SJ2_').split('.')[0] if m else '' for m in mesh.materials]
        for k in np.unique(piece):
            at = np.flatnonzero(piece == k)
            dye[at] = redye(names[k], mats[np.bincount(slot[at]).argmax()], P[at], N[at], dye[at], rule)
        mesh.color_attributes['Dye'].data.foreach_set('color', dye.ravel())
        mesh['finish'] = 1


# ---------------------------------------------------------------- the maps, offline

def labels(i, size):
    """Which garment every texel of the body map and of the face map belongs to, as the bake decides it. Kept for the next call."""
    import surface_maps
    import surface_parts as parts
    import surface_rim as rim
    from surface_atlas import Atlas
    conf = {k: v for k, v in core.settings(i, 'surface').items() if k in ('garments', 'reserved')}
    sign = hashlib.sha256(json.dumps(conf, sort_keys=True).encode()).hexdigest()[:12]
    path = core.WORK / 'surface' / 'labels' / f'{i:02d}_{size}_{sign}.npz'
    if not path.is_file():
        mesh, coarse, conf, names, label = parts.parts(i, surface_maps.LABELS)
        full = Atlas(mesh, size)
        face, at_face = rim.strip(mesh, coarse, label, names, conf)
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, names=np.array(names), label=surface_maps.refine(coarse, label, full, len(names)), texel=full.texel,
                            P=full.P, N=full.N, face_label=at_face, face_texel=face.texel, face_size=face.size)
    with np.load(path) as data:
        return {k: data[k] for k in data.files}


def own_pair(rule, name, old):
    return rule['body'][name] if name in rule.get('body', {}) else nearest(rule.get('dyes'), old, 4.)


def padded(values, texel, size, fill=0):
    """A flat field as an image, carried on into the gutter between the islands."""
    from scipy import ndimage as ndi
    out = np.full(size * size, fill, values.dtype)
    out[texel] = values
    empty = np.ones(size * size, bool)
    empty[texel] = False
    near = ndi.distance_transform_edt(empty.reshape(size, size), return_distances=False, return_indices=True)
    return out.reshape(size, size)[tuple(near)]


def claim_slivers(names, garments, info, label, mask, colour):
    """Give slivers of cloth that the labels count as skin back to the garment beside them. Changes `label`."""
    # Cures by hand gave some slivers to the cloth beside them, which the labels do not know. The mask alone does not
    # tell them from skin, because it is empty on some chests: their paint must not look like skin either.
    bare = np.isin(label, [n for n, name in enumerate(names) if name not in garments])
    tint = palette.lab(colour)
    wide = np.hypot(tint[:, 1], tint[:, 2])
    fleshy = (tint[:, 1] > 3.5) & (tint[:, 2] > .55 * tint[:, 1]) & (wide > np.clip(.38 * tint[:, 0], 7., 17.))
    lost = np.flatnonzero(bare & (mask < 12) & ~fleshy & (tint[:, 0] > 16.) & (label != names.index('hair') if 'hair' in names else True))
    if len(lost):
        from scipy.spatial import cKDTree
        known = np.flatnonzero(~bare)[::3]
        far, k = cKDTree(info['P'][known]).query(info['P'][lost], distance_upper_bound=.006, workers=2)
        label[lost[np.isfinite(far)]] = label[known[k[np.isfinite(far)]]]


def old_dye(g, conf):
    """The dye of a garment of the body map as the bake shows it, after the lift."""
    return palette.lifted(palette.linear(g['dye']), g['material'], {**conf, **g})


def dye_body(names, conf, info, label, free, colour):
    """Regrade and wear every garment of the body map on its free texels. Returns the linear colours and the change of roughness."""
    rule, garments = conf.get('finish', {}), conf['garments']
    new, dull = colour.copy(), np.zeros(len(colour))
    for n, name in enumerate(names):
        if name not in garments or garments[name]['material'] in ('iron', 'bronze'):
            continue
        at = np.flatnonzero((label == n) & free)
        if not len(at):
            continue
        g = garments[name]
        deep = DEPTH.get(g['material'], .72)
        old = now = old_dye(g, conf)
        pair = own_pair(rule, name, old)
        if pair:
            old, now = map(palette.linear, pair)
            new[at] = regrade(new[at] / deep, old, now) * deep
        marks = [m for m in chosen(rule.get('wear', ()), name) if m['kind'] != 'hem' and ('on' in m or g['material'] != 'timber')]
        if marks:
            done, worn, rough = wear(info['P'][at], info['N'][at], new[at] / deep, marks, now)
            new[at], dull[at] = done * deep, rough + .10 * np.maximum(worn, 0.)
    return new, dull


def dye_brow(names, conf, info, F, skin):
    """Regrade the brow of a hat or scarf that lies in the face map. Returns the texels in a row and how many of them are cloth."""
    from PIL import Image
    rule, garments = conf.get('finish', {}), conf['garments']
    wide = F.shape[0]
    where = padded(info['face_label'], info['face_texel'], int(info['face_size']))
    where = np.asarray(Image.fromarray(where.astype('i4'), 'I').resize((wide, wide), Image.NEAREST)).ravel()
    red = np.asarray(skin.convert('RGB').resize((wide, wide), Image.BILINEAR)).reshape(-1, 3)
    line, many = F.reshape(-1, 3).copy(), 0
    for name in names:
        at = np.flatnonzero((where == names.index(name)) & (red.max(1) < 6)) if name in garments else ()
        if len(at):
            g = garments[name]
            deep = DEPTH.get(g['material'], .72)
            pair = own_pair(rule, name, old_dye(g, conf))
            if not pair or g['material'] in ('iron', 'bronze', 'timber'):
                continue
            old, now = map(palette.linear, pair)
            line[at] = np.rint(palette_srgb(regrade(palette_linear(line[at]) / deep, old, now) * deep) * 255.)
            many += len(at)
    return line, many


def maps(i, base, out):
    from PIL import Image
    p, conf = core.person(i), core.settings(i, 'surface')
    garments = conf['garments']
    read = lambda tag, face=False: Image.open(base / core.map_path(p, tag, face).name)
    first, orm = read('D'), read('ORM')
    size = first.width
    D, O = np.asarray(first.convert('RGB')), np.asarray(orm.convert('RGB'))
    info = labels(i, size)
    names, label, texel = [str(n) for n in info['names']], info['label'].astype('i'), info['texel']
    mask = np.asarray(read('MSK').convert('RGB').resize((size, size), Image.BILINEAR)).reshape(-1, 3)[texel].max(1)
    sure = np.asarray(read('MSK').convert('RGB').resize((size, size), Image.NEAREST)).reshape(-1, 3)[texel].max(1)
    metal = O.reshape(-1, 3)[texel, 2]
    colour = palette_linear(D.reshape(-1, 3)[texel])
    claim_slivers(names, garments, info, label, mask, colour)
    free = (np.maximum(mask, sure) < 128) & (metal < 90)
    new, dull = dye_body(names, conf, info, label, free, colour)
    out.mkdir(parents=True, exist_ok=True)
    moved = np.zeros(len(texel), bool)
    moved[(np.abs(new - colour).max(1) > 1e-6)] = True
    # Soft shore where cloth meets skin inside one texel of the smaller mask.
    share = np.clip(1. - mask / 128., 0., 1.)[:, None]
    done = np.rint(palette_srgb(colour + (new - colour) * share) * 255.).astype('u1')
    done = np.where(moved[:, None], done, D.reshape(-1, 3)[texel])
    put(first, D, done, moved, texel, size, out / core.map_path(p, 'D').name)
    level = O.reshape(-1, 3)[texel].copy()
    polished = np.abs(dull) > .004
    level[polished, 1] = np.clip(level[polished, 1] + dull[polished] * 255., 40, 248).astype('u1')
    put(orm, O, level, polished, texel, size, out / core.map_path(p, 'ORM').name)
    report = [f'{i:02d} D: {moved.sum() / len(texel):.1%} of the body moved, ORM {polished.sum() / len(texel):.1%}']
    face = read('D', True)
    F = np.asarray(face.convert('RGB'))
    line, many = dye_brow(names, conf, info, F, read('MSK', True))
    keep = np.asarray(face).copy()
    keep[..., :3] = line.reshape(F.shape)
    Image.fromarray(keep, face.mode).save(out / core.map_path(p, 'D', True).name, compress_level=3) if many else \
        (out / core.map_path(p, 'D', True).name).write_bytes((base / core.map_path(p, 'D', True).name).read_bytes())
    for f in sorted(base.glob('*.png')):
        if not f.stem.endswith('_D') and not (f.stem.endswith('_ORM') and '_Face_' not in f.stem):
            (out / f.name).write_bytes(f.read_bytes())
    report.append(f'face map: {many} texels of cloth')
    # Proof: nothing outside the cloth has changed.
    after = np.asarray(Image.open(out / core.map_path(p, 'D').name).convert('RGB')).reshape(-1, 3)[texel]
    held = ~free | np.isin(label, [n for n, name in enumerate(names) if name not in garments])
    assert np.array_equal(after[held], D.reshape(-1, 3)[texel][held]), 'skin, hair, face or metal changed'
    print(' | '.join(report), flush=True)


DEPTH = {'leather': .62}        # As in surface_paint.KINDS


def palette_linear(c):
    c = np.asarray(c, 'd') / 255.
    return np.where(c > .04045, ((c + .055) / 1.055)**2.4, c / 12.92)


def palette_srgb(c):
    c = np.clip(c, 0., 1.)
    return np.where(c > .0031308, 1.055 * c**(1 / 2.4) - .055, c * 12.92)


def put(image, whole, values, moved, texel, size, path):
    """Write changed texels and the gutter beside them, and keep all others as they were."""
    from PIL import Image
    full = padded(values, texel, size) if values.ndim == 1 else np.stack([padded(values[:, k], texel, size) for k in range(3)], -1)
    on = padded(moved, texel, size)
    keep = np.asarray(image).copy()
    keep[..., :3][on] = full[on]
    Image.fromarray(keep, image.mode).save(path, compress_level=3)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('ids', type=int, nargs='+')
    ap.add_argument('--base', type=Path, default=core.WORK / 'surface' / 'cured')
    ap.add_argument('--out', type=Path, default=core.MAPS)
    args = ap.parse_args()
    for i in args.ids:
        key = core.person(i).key
        maps(i, args.base / key, args.out / key)


if __name__ == '__main__':
    main()
