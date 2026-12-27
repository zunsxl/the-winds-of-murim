"""Hands that differ in build and age, and sleeves that end in a turned hem. Stage 6 of build.py.

The sculpt is one skin, so a sleeve met the wrist in a torn line of paint. Each
cuff gets a real hem: cloth outside, a rolled lip, a lining and a shadowed gap
that the arm runs up into. The hem follows the old line, smoothed, and is wide
enough to cover its ragged part. It joins the Garments.

cast/<NN>/hands.json, metres and degrees, all optional:

  "build": {"girth": 1.05, "knuckle": .6, "tendon": .4, "palm": 1.02}
           thickness of the fingers, swell of the joints and relief of the tendons (0 to 1), width of the palm
  "cuffs": {"l": {...}, "r": {...}, "both": {...}}
     "at"       distance of the sleeve's edge from the wrist, up the arm. Needed for a hem
     "garment"  a name in surface.json that gives tile and dye, or set "tile" and "dye"
     "width", "thick", "depth"   of the hem, its cloth and the gap inside
     "close"    true for a wrap or bracer that lies on the skin
     "under"    true for a close under-sleeve inside a wide one. It covers the wrist from at to "to"
"""
import json

import numpy as np

import core
import face_keys
import garment
import strip
from pose_rig import DIGITS, SIDES, Hand, Rig, unit

COLUMNS = 56
STEP = .0015
WINDOW = .036


# ------------------------------------------------------------------ build and age

def proportions(ctx, rig, row):
    """Give one pair of hands its own fingers, joints and tendons. The joints of the rig stay."""
    girth, knuckle = row.get('girth', 1.), row.get('knuckle', 0.)
    tendon, palm = row.get('tendon', 0.), row.get('palm', 1.)
    v = core.vertices(ctx.body)
    names = [g.name for g in ctx.body.vertex_groups]
    owner, sure = np.full(len(v), -1), np.zeros(len(v))
    for vertex in ctx.body.data.vertices:
        if vertex.groups:
            g = max(vertex.groups, key=lambda g: g.weight)
            owner[vertex.index], sure[vertex.index] = g.group, g.weight
    owner = np.array(names + ['none'])[owner]
    move = np.zeros_like(v)
    for tail in SIDES:
        hand = Hand(rig, tail)
        size = hand.length
        for digit in DIGITS:
            chain, pts = hand.joints[digit]
            mine = np.flatnonzero(np.isin(owner, chain))
            if not len(mine):
                continue
            start = 1 if digit == 'thumb' else 0
            p, best, middle, at = v[mine], np.full(len(mine), np.inf), np.zeros((len(mine), 3)), np.zeros(len(mine))
            for k in range(3):
                a, b = pts[k], pts[k + 1]
                t = np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0., 1.)
                q = a + t[:, None] * (b - a)
                d = np.linalg.norm(p - q, axis=1)
                near = d < best
                best[near], middle[near], at[near] = d[near], q[near], (k + t)[near]
            # Fade in from the web of the hand, so the palm keeps its shape.
            fade = garment.step(start + .02, start + .45, at)
            swell = sum(np.exp(-((at - j) / .17) ** 2) for j in (1, 2)) - .35
            back = np.clip(unit(p - middle) @ -hand.palm, 0., 1.) if digit != 'thumb' else .6
            grow = (girth - 1.) + knuckle * .085 * swell * (.45 + .55 * back)
            move[mine] += (p - middle) * (grow * fade)[:, None]
        # Tendons run from the wrist to each knuckle under the skin of the back.
        mine = np.flatnonzero(np.char.startswith(owner.astype(str), 'hand_' + tail)
                              | (np.char.find(owner.astype(str), 'metacarpal_' + tail) >= 0))
        p = v[mine]
        if tendon:
            relief = np.zeros(len(mine))
            for digit in DIGITS[1:]:
                knuckle_at = hand.joints[digit][1][0]
                start = hand.wrist + (knuckle_at - hand.wrist) * .28 - hand.palm * .0
                way = unit(knuckle_at - start)
                t = (p - start) @ way / np.linalg.norm(knuckle_at - start)
                side = unit(np.cross(way, hand.palm))
                off = (p - start) @ side
                line = np.exp(-(off / (.030 * size)) ** 2) - .5 * np.exp(-(off / (.075 * size)) ** 2)
                relief += line * garment.step(-.05, .3, t) * garment.step(1.12, .82, t)
            facing = garment.step(.1, .5, (p - hand.wrist) @ -hand.palm / (.2 * size))
            move[mine] += -hand.palm * (relief * facing * tendon * .020 * size)[:, None]
        if palm != 1.:
            across = (p - hand.wrist) @ hand.side
            t = garment.step(0., .55, (p - hand.wrist) @ hand.along / size) * garment.step(1.25, .95, (p - hand.wrist) @ hand.along / size)
            move[mine] += hand.side * (across * (palm - 1.) * t)[:, None]
    ctx.body.data.vertices.foreach_set('co', (v + move).astype('f').ravel())
    ctx.body.data.update()
    return float(np.abs(move).max())


# ------------------------------------------------------------------ the edge of a sleeve

class Flesh(garment.Wearer):
    """The body mesh as it stands now, with its weights. Costume may have cut hidden faces away."""

    def __init__(self, ctx):
        self.ctx = ctx
        self.v, self.tri = core.vertices(ctx.body), strip.triangles(ctx.body.data)
        self.names = [b.name for b in ctx.arm.data.bones]
        self.col = {n: k for k, n in enumerate(self.names)}
        self.w = self.table(ctx.body)
        self.gone, self.trees = np.zeros(len(self.tri), bool), {}


class Arm:
    """One arm of the bind mesh around a straight line through a sleeve's edge."""

    def __init__(self, wearer, rig, tail, at):
        starts = ('hand', 'lowerarm', 'upperarm', *DIGITS)
        share = wearer.share(*starts, tail='_' + tail)
        faces = np.flatnonzero((share[wearer.tri] > .4).all(axis=1))
        self.faces, self.wearer = faces, wearer
        self.skin = garment.Skin(wearer.v, wearer.tri[faces], wearer.w)
        hand, elbow, shoulder = (rig.at(n + '_' + tail) for n in ('hand', 'lowerarm', 'upperarm'))
        length = np.linalg.norm(elbow - hand)
        low, high = unit(elbow - hand), unit(shoulder - elbow)
        self.up = unit(garment.lerp(low, high, float(garment.step(length - .07, length + .07, at))))
        self.middle = hand + low * at if at < length else elbow + high * (at - length)
        # The bones run off centre in some sculpts. Take the middle of the sleeve itself.
        thumb = wearer.share('thumb', 'index', tail='_' + tail)
        tube = wearer.v[np.unique(wearer.tri[faces[(thumb[wearer.tri[faces]] < .2).all(axis=1)]])]
        for _ in range(3):
            ends = []
            for s in (.004, .044):
                centre = self.middle + self.up * s
                q = tube - centre
                near = q[(abs(q @ self.up) < .008) & (np.linalg.norm(q, axis=1) < .13)]
                a, b = garment.unit(np.cross(self.up, (0., 1., 0.))), None
                b = np.cross(self.up, a)
                ends.append(centre + sum(k * .5 * (np.percentile(near @ k, 2) + np.percentile(near @ k, 98)) for k in (a, b)))
            self.up = unit(ends[1] - ends[0])
            self.middle = ends[0] - .004 * self.up
        self.aim(self.middle, self.up)

    def aim(self, middle, up):
        self.middle, self.up = np.asarray(middle), unit(up)
        x = unit(np.array((0., -1., 0.)) + self.up * self.up[1])
        a = np.arange(COLUMNS) * 2. * np.pi / COLUMNS
        self.way = np.cos(a)[:, None] * x + np.sin(a)[:, None] * np.cross(self.up, x)

    def square_up(self, image, close=False, rounds=5):
        """Tilt the line until it stands square on the sleeve's edge, as rolled sleeves slant."""
        for k in range(rounds):
            reach = garment.lerp(.055, WINDOW, min(1., k / 3.))
            heights = np.arange(-reach, reach + STEP * .5, STEP)
            r, uv = self.scan(heights)
            line, raw, sure = edge_line(heights, r, look(image, uv), close)
            at = np.clip(((line - heights[0]) / STEP).astype(int), 0, len(heights) - 1)
            table = np.stack([fill(q) if np.isfinite(q).any() else np.full(COLUMNS, np.nanmedian(r)) for q in r])
            p = self.point(raw, ring_blur(table[at, np.arange(COLUMNS)], 6))
            w = np.where(sure, 1. / np.maximum(abs(raw - line), .003), 1e-3)
            for _ in range(6):
                centre = (p * w[:, None]).sum(axis=0) / w.sum()
                _, _, axes = np.linalg.svd((p - centre) * np.sqrt(w)[:, None], full_matrices=False)
                n = axes[2] * np.sign(axes[2] @ self.up)
                w = np.where(sure, 1. / np.maximum(abs((p - centre) @ n), .002), 1e-3)
            n = unit(garment.lerp(self.up, n, .8))
            # The ring's own middle, not the mean of unevenly seen points.
            ring = self.point(line, table[at, np.arange(COLUMNS)])
            self.aim(ring.mean(axis=0) + n * ((centre - ring.mean(axis=0)) @ n), n)

    def point(self, s, r):
        """Points at a height along the line and a radius, one per column."""
        return self.middle + np.asarray(s)[..., None] * self.up + np.asarray(r)[..., None] * self.way

    def scan(self, heights, inside=False):
        """Radius and texture place of the first surface at each height and angle."""
        rows = len(heights)
        r, uv = np.full((rows, COLUMNS), np.nan), np.full((rows, COLUMNS, 2), np.nan)
        for j, s in enumerate(heights):
            centre = self.middle + s * self.up
            for c, way in enumerate(self.way):
                start, go = (centre, way) if inside else (centre + way * .2, -way)
                hit, _, face, _ = self.skin.bvh.ray_cast(start.tolist(), go.tolist(), .2)
                if hit is None:
                    continue
                r[j, c] = np.linalg.norm(np.array(hit) - centre)
                uv[j, c] = self.wearer.texture(self.faces[face], np.array(hit))
        return r, uv


def texture_of(ctx, wearer):
    """A function from a body triangle and a point on it to UVMap."""
    mesh = ctx.body.data
    loops = np.empty(3 * len(mesh.loop_triangles), 'i')
    mesh.loop_triangles.foreach_get('loops', loops)
    uv = np.empty(2 * len(mesh.loops), 'f')
    mesh.uv_layers['UVMap'].uv.foreach_get('vector', uv)
    uv = uv.reshape(-1, 2)[loops.reshape(-1, 3)]

    def at(face, p):
        a, b, c = wearer.v[wearer.tri[face]]
        n = np.cross(b - a, c - a)
        k = max(n @ n, 1e-26)
        u, v = np.cross(p - a, c - a) @ n / k, np.cross(b - a, p - a) @ n / k
        return (1. - u - v) * uv[face, 0] + u * uv[face, 1] + v * uv[face, 2]
    return at


def paint_map(p):
    """The pinned colour map as linear pixels. The old paint shows best where skin stopped."""
    import bpy
    path = core.PINNED_STAGE / 'Textures' / p.key / f'T_SJ_{p.key}_D.png'
    image = bpy.data.images.load(str(path), check_existing=False)
    image.scale(1024, 1024)
    out = np.empty(1024 * 1024 * 4, 'f')
    image.pixels.foreach_get(out)
    bpy.data.images.remove(image)
    return out.reshape(1024, 1024, 4)[:, :, :3]


def look(image, uv):
    n = len(image)
    k = np.clip((np.nan_to_num(uv) * n).astype(int), 0, n - 1)
    return image[k[..., 1], k[..., 0]]


def ring_blur(a, wide):
    """Smooth around the arm, keeping only the slow waves."""
    f = np.fft.rfft(a)
    f[wide + 1:] = 0.
    f[wide] *= .5
    return np.fft.irfft(f, len(a))


def fill(a):
    """Close holes in a ring of numbers."""
    good = np.flatnonzero(np.isfinite(a))
    if not len(good):
        raise ValueError('Nothing was hit around the arm')
    return np.interp(np.arange(len(a)), good, a[good], period=len(a))


def tint(rgb):
    """CIELAB with lightness turned down, so shaded skin still counts as skin."""
    m = np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]])
    t = rgb @ m.T / np.array([.9505, 1., 1.089])
    f = np.where(t > .008856, np.cbrt(np.maximum(t, 1e-8)), 7.787 * t + 16 / 116)
    return np.stack((.38 * (116 * f[..., 1] - 16), 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])), axis=-1)


def tones(samples, count):
    """The main colours of some texels, by a few rounds of k-means from an even start."""
    order = samples[np.argsort(samples[:, 0], kind='stable')]
    k = order[np.linspace(0, len(order) - 1, 2 * count + 1).astype(int)[1::2]]
    for _ in range(12):
        near = np.linalg.norm(samples[:, None] - k, axis=2).argmin(axis=1)
        k = np.stack([samples[near == j].mean(axis=0) if (near == j).any() else k[j] for j in range(count)])
    return k


def typical(a):
    """Median of every column. A column where no look met the arm stays open, and fill() bridges it."""
    seen, out = np.isfinite(a).any(axis=0), np.full(a.shape[1], np.nan)
    out[seen] = np.nanmedian(a[:, seen], axis=0)
    return out


def edge_line(heights, r, colour, close=False):
    """Height of the sleeve's edge in every column, and how far the raw line strays below it."""
    ok, lab = np.isfinite(r), tint(colour)
    seen = np.flatnonzero(ok.mean(axis=1) > .1)
    low, high = heights < heights[seen[0]] + .012, heights > heights[seen[-1]] - .020
    skin = tones(lab[low][ok[low]], 3)
    middle = np.median(lab[low][ok[low]], axis=0)
    skin = skin[np.linalg.norm(skin - middle, axis=1) < 12.]
    skin = np.concatenate((skin, middle[None]))
    cloth = tones(lab[high][ok[high]], 5)
    far = np.linalg.norm(cloth[:, None] - skin, axis=2).min(axis=1)
    cloth = cloth[far > min(9., .6 * far.max())]
    # Judge a texel by paint and by the step in radius that a sleeve makes.
    a, b = (np.linalg.norm(lab[:, :, None] - k, axis=3).min(axis=2) for k in (skin, cloth))
    paint = np.where(ok, np.clip((a - b) / 8., -1., 1.), 0.)
    thick, thin = fill(typical(r[high])), fill(typical(r[low]))
    step = np.where(ok, np.clip((r - .5 * (thick + thin)) / np.maximum(.5 * (thick - thin), .0015), -1., 1.), 0.)
    vote = paint + .3 * step * garment.step(.001, .004, thick - thin)
    below = np.concatenate((np.zeros((1, COLUMNS)), np.cumsum(vote, axis=0)))
    cost = below - (below[-1:] - below)        # cloth found below the cut, skin found above it
    cost += (np.arange(len(cost))[:, None] - len(cost) / 2) ** 2 * .0006
    pick = np.argmin(cost, axis=0)
    raw = heights[0] + (pick - .5) * STEP
    # Where the cloth stands well off the arm, that step is a better witness than the paint.
    jump = np.nan_to_num(r[2:] - r[:-2]) - .10 * abs(heights[1:-1])[:, None]
    stands = (jump.max(axis=0) > .007) & (thick - thin > .008) & (not close)
    raw = np.where(stands, heights[1:-1][jump.argmax(axis=0)], raw)
    pick = np.where(stands, len(cost) // 2, pick)
    # A tailor's edge is a slow curve. Fit one that ignores the tears.
    t = np.arange(COLUMNS) * 2. * np.pi / COLUMNS
    basis = np.stack([np.ones(COLUMNS), *(f(k * t) for k in (1, 2, 3) for f in (np.cos, np.sin))], axis=1)
    sure = np.where((pick < 2) | (pick > len(cost) - 3), .02, 1.)
    weight = sure
    for _ in range(14):
        k = np.linalg.solve((basis * weight[:, None]).T @ basis + np.diag((0., .3, .3, 1.5, 1.5, 6., 6.)),
                            (basis * weight[:, None]).T @ raw)
        line = basis @ k
        weight = sure / np.maximum(abs(raw - line), .0012)
        weight /= weight.mean()
    return line, np.where(sure < 1., line, raw), sure == 1.


def hem(arm, name, row, image, tile, dye, seed):
    """The turned end of a sleeve as one closed sheet: outside, lip, lining and the way down to the skin."""
    wide, thick, depth = row.get('width', .015), row.get('thick', .0021), row.get('depth', .008)
    heights = np.arange(-WINDOW, WINDOW + STEP * .5, STEP)
    if row.get('under'):
        r, _ = arm.scan(heights, inside=True)
        limit = 1.35 * np.nanmedian(r)
        r[r > limit], unseen = np.nan, 0
        body = ring_blur(fill(typical(r)), 3)
        line, stray = np.full(COLUMNS, row['to'] - row['at']), 0.
        outer = lambda s: body + thick * .6
        inner = body
        wide = abs(row['to'] - row['at'])
        line = line * 0. - wide * .5
    else:
        r, uv = arm.scan(heights)
        ends = np.isfinite(r[:len(r) // 3]).any(axis=0) & np.isfinite(r[-len(r) // 3:]).any(axis=0)
        unseen = int((~ends).sum())         # columns with no arm or no sleeve in sight, bridged from their neighbours
        line, raw, _ = edge_line(heights, r, look(image, uv), row.get('close', False))
        stray = float(np.clip(np.percentile(line - raw, 92), 0., .008))
        table = np.stack([fill(q) if np.isfinite(q).any() else np.full(COLUMNS, np.nanmedian(r)) for q in r])

        def outer(s):
            at = np.clip((np.broadcast_to(s, COLUMNS) - heights[0]) / STEP, 0., len(heights) - 1.001)
            k = at.astype(int)
            c = np.arange(COLUMNS)
            return garment.lerp(table[k, c], table[k + 1, c], at - k)
        inner = ring_blur(np.minimum(outer(line - stray - .005), outer(line - stray - .009)), 5)
    edge = line - stray - .0015
    cloth = ring_blur(np.maximum(outer(line + .005), outer(line + .009)), 6)
    # The lip never sinks under the skin it passes over.
    lip = np.maximum(cloth, ring_blur(outer(edge), 6) + .0005)
    gap = np.maximum(lip - inner, .0006)
    deep = np.minimum(depth, .003 + 1.6 * gap)
    lining = np.maximum(lip - .8 * thick, inner + .0004)
    top = line + wide
    rows = [(top + .0012, outer(top + .0012) - .0010), (top, ring_blur(outer(top), 14) + .55 * thick)]
    for t in (.72, .46, .22):
        s = garment.lerp(edge, top, t)
        flat = garment.lerp(lip, ring_blur(outer(s), 14), garment.step(.15, .8, t))
        rows.append((s, np.maximum(flat, outer(s) + .0002) + thick))
    rows += [(edge + .8 * thick, lip + thick), (edge + .18 * thick, lip + .82 * thick), (edge - .12 * thick, lip + .3 * thick),
             (edge + .10 * thick, lip - .35 * thick), (edge + .9 * thick, lining), (edge + deep * .55, lining),
             (edge + deep, garment.lerp(lining, inner, .35)), (edge + deep + .001, inner - .0016)]
    p = np.stack([arm.point(s, q) for s, q in rows])
    n = len(rows)
    around = np.linalg.norm(np.roll(p[4], -1, axis=0) - p[4], axis=1)
    u = np.r_[0., np.cumsum(around)]
    v = garment.lengths(p).mean(axis=1)
    colour = garment.paint(p, dye, seed, mottle=.07).reshape(n, COLUMNS, 4)
    shade = np.array([1., 1., 1., 1., 1., 1., 1., .92, .7, .46, .3, .2, .2])
    colour[..., :3] *= shade[:, None, None]
    wear = np.array([0, .02, .02, .03, .06, .22, .42, .40, .15, 0, 0, 0, 0])
    colour[..., 3] = np.clip(wear[:, None] * (1. + .9 * garment.noise(p, .02, seed + 3)), 0., 1.)
    j, c = np.divmod(np.arange((n - 1) * COLUMNS), COLUMNS)
    faces = garment.grid_faces(n, COLUMNS, 0, True)
    uvs = np.stack((np.stack((u[c], u[c + 1], u[c + 1], u[c]), axis=1),
                    np.stack((v[j], v[j], v[j + 1], v[j + 1]), axis=1)), axis=-1)
    # Outward faces: the first rows look away from the arm.
    a, b, d = p.reshape(-1, 3)[faces[2 * COLUMNS, [0, 1, 3]]]
    if np.cross(b - a, d - a) @ (a - arm.middle - arm.up * ((a - arm.middle) @ arm.up)) < 0.:
        faces, uvs = faces[:, [0, 3, 2, 1]], uvs[:, [0, 3, 2, 1]]
    piece = garment.Piece(name, tile, p.reshape(-1, 3), faces, uvs, colour.reshape(-1, 4), kind='hem')
    # Cloth, lip and lining move with the sleeve. The hidden end stays with the skin.
    w = np.stack([arm.skin.weigh(q) for q in p])
    hold = arm.skin.weigh(arm.point(garment.lerp(edge, top, .6), outer(garment.lerp(edge, top, .6))))
    for j in range(4, n - 1):
        w[j] = hold
    piece.w = w.reshape(-1, w.shape[-1])
    return piece, {'at': round(float(row['at'] + line.mean()), 3) if not row.get('under') else None, 'edge_mm': [round(1000. * float(k), 1) for k in (line.min(), line.max())],
                   'stray_mm': round(1000. * stray, 1), 'gap_mm': round(1000. * float(np.median(gap)), 1), 'unseen': unseen}


def tile_and_dye(ctx, row, arm, image):
    """From hands.json, else from the garment Surface painted there, else from the old paint."""
    known = ctx.settings('surface').get('garments', {}).get(row.get('garment'), {})
    tile = row.get('tile') or known.get('material', 'linen').capitalize()
    dye = row.get('dye') or known.get('dye')
    if dye is None:
        _, uv = arm.scan(np.arange(.012, .030, .004))
        c = np.median(look(image, uv).reshape(-1, 3), axis=0)
        s = np.where(c > .0031308, 1.055 * np.maximum(c, 1e-6) ** (1 / 2.4) - .055, 12.92 * c)
        dye = ''.join(f'{int(np.clip(k, 0, 1) * 255):02X}' for k in s)
    if tile not in garment.TILES:
        tile = 'Linen'
    return tile, dye


def merge(ctx, wearer, pieces):
    """Add pieces to the Garments, keeping the numbers of the ones already there."""
    import bpy
    old = ctx.object('Garments')
    if old is not None:
        old.name = old.data.name = ctx.name('GarmentsOld')
    new = garment.assemble(ctx, wearer, pieces)
    if old is None:
        return new
    names, kinds = json.loads(old.get('pieces', '[]')), json.loads(old.get('kinds', '[]'))
    owner = np.empty(len(new.data.vertices), 'i')
    new.data.attributes['Piece'].data.foreach_get('value', owner)
    new.data.attributes['Piece'].data.foreach_set('value', owner + len(names))
    more = names + json.loads(new['pieces']), kinds + json.loads(new['kinds'])
    with bpy.context.temp_override(active_object=old, object=old, selected_objects=[old, new],
                                   selected_editable_objects=[old, new]):
        bpy.ops.object.join()
    old.name = old.data.name = ctx.name('Garments')
    old['pieces'], old['kinds'] = (json.dumps(k) for k in more)
    return old


def apply(ctx):
    rules = ctx.settings('hands')
    rig = Rig.of(ctx.arm)
    note = {}
    if rules.get('build'):
        note['build_mm'] = round(1000. * proportions(ctx, rig, rules['build']), 2)
        face_keys.sync(ctx.body)
    cuffs = rules.get('cuffs', {})
    if cuffs:
        wearer = Flesh(ctx)
        wearer.texture = texture_of(ctx, wearer)
        image, pieces = paint_map(ctx.p), []
        for k, tail in enumerate(SIDES):
            if tail not in cuffs and 'both' not in cuffs:
                continue
            row = {**cuffs.get('both', {}), **cuffs.get(tail, {})}
            if 'at' not in row:
                continue
            arm = Arm(wearer, rig, tail, row['at'] if not row.get('under') else .5 * (row['at'] + row['to']))
            if not row.get('under'):
                arm.square_up(image, row.get('close', False))
            tile, dye = tile_and_dye(ctx, row, arm, image)
            piece, note[tail] = hem(arm, f'cuff hem {tail}', row, image, tile, dye, ctx.p.i * 10 + k)
            pieces.append(piece)
        if pieces:
            merge(ctx, wearer, pieces)
    ctx.notes['hands'] = note
    print('HANDS', f'{ctx.p.i:02d}', note)
