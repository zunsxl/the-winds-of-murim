"""New garments, armour, ties and props for one resident, from cast/<NN>/costume.json.

"garments" is a list of steps that run in dressing order. Each has a "kind", the
name of a function in costume_cloth, costume_robe, costume_shell, costume_ties or
costume_armour, and its measurements. Heights are metres on this person, angles are degrees from the
front and grow towards the wearer's left. cast/<NN>/costume.py may add steps of its own in a table OWN = {"kind": function},
and work that comes last with dress(wardrobe). reduce(ctx, level) makes the garments of a crowd level.
"""
import json

import bmesh
import bpy
import numpy as np

import armour
import core
import costume_quilt
import garment as g
import strip


class Wardrobe:
    """One person being dressed: their body, their settings and the finished pieces."""

    def __init__(self, ctx):
        self.ctx = ctx
        self.p = ctx.p
        self.rules = ctx.settings('costume')
        self.body = g.Wearer(ctx)
        self.pieces = []
        self.dusted = False         # a step has painted the road dust itself

    # ---- measuring

    def landmarks(self):
        b = self.body
        return {'waist': self.p.waist * b.h, 'hip': b.joint('thigh_l')[2], 'knee': b.joint('calf_l')[2],
                'ankle': b.joint('foot_l')[2], 'shoulder': self.p.shoulder * b.h}

    def spine(self, z):
        """Middle of the trunk at a height."""
        b = self.body
        joints = np.array([b.joint(n) for n in ('pelvis', 'spine_01', 'spine_02', 'spine_03', 'spine_04', 'spine_05')])
        return np.stack([np.interp(z, joints[:, 2], joints[:, k]) for k in (0, 1)] + [np.asarray(z, 'd')], axis=-1)

    def trunk(self, low, high, rows=48, smooth=2, swell=0):
        """Chart of the trunk and all it wears between two heights."""
        z = np.linspace(low, high, rows)
        centre = self.spine(z)
        a = centre[0]
        chart = g.Chart(self.body.outer('trunk'), (a[0], a[1], low), (a[0], a[1], high), (0., -1., 0.), rows, 120,
                        smooth=smooth, centre=centre)
        return chart.swell(swell) if swell else chart

    def limb(self, start, end, side, low, high, front=(0., 0., 1.), rows=32, smooth=2, swell=0, reach=.3, pose='bind'):
        """Chart round an arm. low and high are metres from the first joint along the bone. Angle 0 is the top.

        With a pose, the arm is measured in it and the front turns with the bone. The surface is kept as chart.skin.
        """
        b = self.body
        a, c, f = b.joint(f'{start}_{side}'), b.joint(f'{end}_{side}'), np.asarray(front, 'd')
        skin = b.outer(side)
        if pose != 'bind':
            one = np.eye(len(b.names))[[b.col[f'{start}_{side}']] * 3]
            a, c, f = b.move(np.array([a, c, a + f]), one, pose)
            f = f - a
            skin = g.Skin(b.move(skin.v, skin.w, pose), skin.tri, skin.w)
        way = g.unit(c - a)
        chart = g.Chart(skin, a + way * low, a + way * high, f, rows, 72, reach=reach, smooth=smooth)
        chart = chart.swell(swell) if swell else chart
        chart.skin = skin
        return chart

    def neck_axis(self, z):
        a, c = self.body.joint('neck_01'), self.body.joint('head')
        return a + (c - a) * (z - a[2]) / (c[2] - a[2])

    def spot(self, row, skin=None):
        """A way point from JSON: [direction, a, b] is looked up on the outermost surface, or on the given one."""
        where, a, b = row[:3]
        off = row[3] if len(row) > 3 else 0.
        if where in ('polar', 'neck'):
            # neck: degrees round the neck's own axis, and a height.
            c = self.spine(b) if where == 'polar' else self.neck_axis(b)
            way = np.array([np.sin(np.radians(a)), -np.cos(np.radians(a)), 0.])
            origin, way = c + way * .8, -way
        else:
            origin, way = {'front': ((a, -1., b), (0, 1, 0)), 'back': ((a, 1., b), (0, -1, 0)),
                           'left': ((1., a, b), (-1, 0, 0)), 'right': ((-1., a, b), (1, 0, 0)),
                           'top': ((a, b, self.body.h), (0, 0, -1))}[where]
        skin = skin or self.body.outer({'top': 'all', 'neck': 'neck'}.get(where, 'trunk'))
        hit, n = skin.ray([origin], [way], 2.)
        if not np.isfinite(hit).all():
            # The ray passed the body. Take the surface closest to it at that height.
            line = np.asarray(origin, 'd') + np.linspace(0., 2., 101)[:, None] * np.asarray(way, 'd')
            co, _, _, d = skin.nearest(line)
            k = int(np.argmin(np.abs(d)))
            if abs(d[k]) > .04:
                raise ValueError(f'Nothing under the way point {row}')
            print(f'WAYPOINT {row} missed by {abs(d[k]) * 1000:.0f} mm, moved to the surface', flush=True)
            return co[k] - np.asarray(way, 'd') * off
        return hit[0] - np.asarray(way, 'd') * off

    def leg_weights(self, points, hold=1., crease=None):
        """Weights for cloth that hangs over the legs.

        crease: [from, to] in metres above the hip joint, where the front of a short skirt folds on to the thighs. By
        default it changes over slowly from the waist, which sinks into wide trousers when the person squats.
        """
        b, m = self.body, self.landmarks()
        p = np.asarray(points).reshape(-1, 3)
        x, y, z = p.T
        w = np.zeros((len(p), len(b.names)), 'f')
        mid = (b.joint('thigh_l')[0] + b.joint('thigh_r')[0]) / 2
        left = g.step(-.055, .055, x - mid)
        thigh = g.step(m['waist'] - .05, m['hip'] - .16, z) * hold
        if crease:
            front = g.step(.02, -.08, y - b.joint('thigh_l')[1])
            thigh = g.lerp(thigh, g.step(m['hip'] + crease[0], m['hip'] + crease[1], z) * hold, front)
        calf = g.step(m['knee'] + .07, m['knee'] - .11, z) * hold
        w[:, b.col['pelvis']] = 1. - thigh
        for tail, k in (('_l', left), ('_r', 1. - left)):
            w[:, b.col['thigh' + tail]] = k * thigh * (1. - calf)
            w[:, b.col['calf' + tail]] = k * thigh * calf
        return w

    def skin_weights(self, points, zone='all', calm=0.):
        """Weights of whatever lies underneath. calm moves arm influence back to the clavicle and spine."""
        b = self.body
        shape = np.shape(points)[:-1]
        w = b.outer(zone).weigh(np.asarray(points).reshape(-1, 3))
        if calm:
            arms = b.reach == 1.
            took = w[:, arms].sum(axis=1) * calm
            w[:, arms] *= 1. - calm
            w[:, b.col['spine_04']] += took
        return w.reshape(*shape, -1)

    def named(self, name):
        """The finished pieces of this name, or of a list of names. The beginning of a name will do if it fits one name only."""
        out = []
        for one in [name] if isinstance(name, str) else name:
            fits = [one] if any(p.name == one for p in self.pieces) else sorted({p.name for p in self.pieces if p.name.startswith(one)})
            if len(fits) != 1:
                raise ValueError(f'"{one}" fits more than one piece: {fits}. Write the full name, or a list of names' if fits else
                                 f'No piece is called "{one}". There are: {sorted({p.name for p in self.pieces})}')
            out += [p for p in self.pieces if p.name == fits[0]]
        return out

    # ---- finishing

    def add(self, *pieces):
        self.pieces += pieces

    def finish(self, label, tile, q, u, v, colour, seed=0, thick=.0022, hem=.0008, lining=None, fade=None, dirt=None,
               torn=0., notches=(), weigh=None, fray=None, wear=.5, kind='cloth', bump=None, tight=False, away=None,
               keep=True, fade_top=.35, dirt_high=.20, broken=1., cut=None, quilt=None, holes=(), border=None,
               marks=()):
        """Tear, hem, dye, bind and store one draped grid. Returns the grid as worn.

        broken: how unevenly the dust climbs from the hem, 0 for a level band. marks: burns and stains [across 0-1, down 0-1,
        radius m, colour] with ragged edges. cut: colour of the bare edge of hide. quilt: settings of costume_quilt for padded cloth.
        holes: worn through places [across 0-1, down 0-1, half width m, half height m]. border: a woven band sewn on above
        the hem, {"high": m, "gap": m above the hem, "tile", "colour"}.
        """
        if torn or notches:
            q, u, v = tear(q, u, v, torn, notches, seed)
        r, c = g.hems(u, v)
        if quilt is not None:
            rules = {**costume_quilt.PLAIN, **quilt, 'seed': quilt.get('seed', 5) + seed}
            width = u[0]
            seams = np.r_[width.min(), costume_quilt.lines(width.min(), width.max(), rules['gap'], rules['seed'], .012), width.max()]
            at = np.r_[seams[1:-1], (seams[1:] + seams[:-1]) / 2., width.min() + .004, width.max() - .004]
            c = np.unique(np.interp(np.r_[at, width.min(), width.max()], width, np.arange(len(width))))
        p, u, v = (g.resample(a if a.ndim == 3 else a[..., None], r, c) for a in (q, u, v))
        u, v = u[..., 0], v[..., 0]
        rows, cols = p.shape[:2]
        if bump is not None:
            bump = bump(u, v)
        if quilt is not None:
            height = np.tile(costume_quilt.loft(u[0], seams)[0], (rows, 1))
            # The padding thins out at the top edge, which a sash or a belt holds.
            left = costume_quilt.worn(self, p.reshape(-1, 3), rules['flat']).reshape(rows, cols) * g.step(.05, .13, v)
            bump = costume_quilt.relief(p, height, left, rules)
        end = v.max(axis=0, keepdims=True) - v
        climb = .8 * g.fbm(p.reshape(-1, 3), .13, seed + 21) + .5 * g.noise(p.reshape(-1, 3) * [1., 1., .3], .05, seed + 22)
        climb = dirt_high * np.clip(1. + broken * climb, .15, 1.9).reshape(rows, cols)
        dye = g.paint(p, colour, seed, fade=fade, fade_at=np.ravel(fade_top * g.step(.3, 0., v)) if fade else 0.,
                      dirt=dirt, dirt_at=np.ravel(.55 * g.step(0., 1., 1. - end / climb)))
        for across, down, wide, tint in marks:
            far = np.hypot(u - g.lerp(u.min(axis=1), u.max(axis=1), across)[:, None], v - down * v.max()).ravel() / wide
            far = far * (1. + .45 * g.fbm(p.reshape(-1, 3), .05, seed + 31))
            dye[:, :3] = g.lerp(dye[:, :3], g.linear(tint)[None], (.92 * g.step(1.05, .45, far))[:, None])
        if quilt is not None:
            dye = costume_quilt.shade(dye, height.ravel(), left.ravel())
        under = None if lining is None else g.paint(p, lining, seed + 50)
        middle = self.spine(p[..., 2].mean()) if away is None else np.asarray(away)
        piece = g.sheet(label, tile, p, u, v, dye, thick, hem, lining=under, wear=wear, out=middle, kind=kind, bump=bump)
        if cut:
            piece.dye[-len(piece.notes['grid'][2]):, :3] = g.linear(cut)
        w = np.asarray((weigh or self.leg_weights)(p)).reshape(rows, cols, -1)
        g.spread(piece, w)
        if holes:
            wear_through(piece, u, v, holes, seed)
        self.add(piece)
        if border:
            self.add(hem_band(label + ' border', p, u, v, w, middle, thick, seed, **border))
        if quilt is not None:
            piece.notes['padded'] = rows * cols
            face, n = piece.v[:rows * cols].reshape(rows, cols, 3), g.normals(p)
            n = n * np.sign(np.mean(g.dot(n, piece.v[:rows * cols].reshape(p.shape) - p)) or 1.)
            sewn = np.flatnonzero(height[0] < .1)[1:-1]
            self.add(costume_quilt.stitches(label, *(a[:, sewn].reshape(-1, a.shape[-1]) for a in (face[:-1], face[1:], n[:-1])),
                                            v[:-1][:, sewn].ravel(), v[1:][:, sewn].ravel(), w[:-1][:, sewn].reshape(-1, w.shape[-1]), rules))
        if keep:
            g.wear_layer(self.body, p if quilt is None else costume_quilt.cover(p + n * thick * .5, n, left, rules), w, tight)
        if fray:
            self.add(fringe(label + ' fray', p, u, dye.reshape(rows, cols, 4), w, middle, seed, thick, *fray))
        return p, u, v, w

    def check(self, obj):
        """Turn every piece to face away from the body, and name any that still does not.

        Also names padded pieces whose seams are too steep for their points. An engine draws one side only.
        """
        mesh = obj.data
        turned = g.turn_out(mesh, self.body)
        own, piece = g.pieces_of(mesh)
        if turned.any():
            print(f'TURNED OUT {self.p.i:02d}', ', '.join(
                f'{self.pieces[k].name} {turned[own == k].mean():.0%}' for k in np.unique(own[turned])), flush=True)
        score, _, _, area = g.facing(mesh, self.body)
        wrong = np.bincount(own, area * (score < 0.), len(self.pieces)) / np.maximum(np.bincount(own, area, len(self.pieces)), 1e-12)
        for k in np.flatnonzero(wrong > .02):
            print(f'CHECK {self.p.i:02d} INSIDE OUT {self.pieces[k].name} {wrong[k]:.0%}', flush=True)
        # A fray is a two-sided card, whichever way it faces. A stitch is closed, so its volume has settled it above.
        back = g.back_seen(mesh, self.body, self.spine) * [p.kind not in ('fray', 'lace') for p in self.pieces]
        for k in np.flatnonzero(back > .4):
            print(f'CHECK {self.p.i:02d} INSIDE OUT {self.pieces[k].name}: {back[k]:.0%} of the rays from outside meet its back', flush=True)
        print(f'RAYS {self.p.i:02d} {len(self.pieces)} pieces, most back faces seen from outside: {back.max():.0%} on {self.pieces[back.argmax()].name}', flush=True)
        g.even_normals(mesh, np.isin(piece, [k for k, p in enumerate(self.pieces) if p.kind in SOFT]))
        self.check_shadows(mesh, own)
        for k, p in enumerate(self.pieces):
            if p.notes.get('padded'):
                # The face comes first in a piece. Its folded hem may turn as it likes.
                most, share = sharpest(mesh, np.flatnonzero(piece == k)[:p.notes['padded']])
                print(f'CHECK {self.p.i:02d} padded {p.name}: normals turn up to {most:.0f} degrees, {share:.2%} above 60', flush=True)

    def check_shadows(self, mesh, own, most=.003):
        """Name soft cloth whose triangles are too large for its folds.

        A smooth normal pretends to a round surface that stands above the flat triangle. Where that gap reaches some
        three millimetres, an engine draws hard dark shards in sunlight. most: the gap in metres.
        """
        flat = g.face_normals(mesh)
        smooth = np.empty(3 * len(mesh.loops), 'f')
        mesh.corner_normals.foreach_get('vector', smooth)
        smooth = smooth.reshape(-1, 3)
        count = np.empty(len(mesh.polygons), 'i')
        mesh.polygons.foreach_get('loop_total', count)
        area = np.empty(len(mesh.polygons), 'f')
        mesh.polygons.foreach_get('area', area)
        face = np.repeat(np.arange(len(count)), count)
        lean = np.zeros(len(count))
        np.maximum.at(lean, face, np.degrees(np.arccos(np.clip(g.dot(flat[face], smooth), -1., 1.))))
        gap = .25 * np.sqrt(area * np.where(count == 4, 1., 2.)) * np.radians(lean)      # a quarter of edge times lean, as on a circle
        bad = np.bincount(own, area * (gap > most), len(self.pieces)) / np.maximum(np.bincount(own, area, len(self.pieces)), 1e-12)
        worst = [(bad[k], p.name) for k, p in enumerate(self.pieces) if p.kind in ('cloth', 'shell') and bad[k] > .02]
        for share, name in sorted(worst, reverse=True)[:12]:
            print(f'CHECK {self.p.i:02d} SHARDS {name}: {share:.1%} of its area is too coarse for its folds', flush=True)

    def finish_all(self):
        b = self.body
        b.conceal()
        if b.gone.any():
            drop_faces(self.ctx.body, b.gone)
        obj = g.assemble(self.ctx, b, self.pieces)
        if self.dusted:
            obj.data['street'] = 0.     # tells surface.street to leave this mesh alone
        self.check(obj)
        size = {}
        for p in self.pieces:
            size[p.kind] = size.get(p.kind, 0) + int((p.faces[:, 3] >= 0).sum() * 2 + (p.faces[:, 3] < 0).sum())
        print(f'COSTUME {self.p.i:02d} {len(self.pieces)} pieces, {sum(size.values())} triangles {size}, '
              f'{int(b.gone.sum())} body triangles removed', flush=True)
        self.ctx.notes['garments'] = {'triangles': sum(size.values()), 'removed': int(b.gone.sum()), 'kinds': size}
        return obj


def sharpest(mesh, points):
    """The largest turn in degrees between the smooth normals of neighbouring points, and the share above 60."""
    ends = np.empty(2 * len(mesh.edges), 'i')
    mesh.edges.foreach_get('vertices', ends)
    ends = ends.reshape(-1, 2)
    ends = ends[np.isin(ends, points).all(axis=1)]
    n = np.empty(3 * len(mesh.vertices), 'f')
    mesh.vertex_normals.foreach_get('vector', n)
    n = n.reshape(-1, 3)
    turn = np.degrees(np.arccos(np.clip(g.dot(n[ends[:, 0]], n[ends[:, 1]]), -1., 1.)))
    return turn.max(initial=0.), (turn > 60.).mean() if len(turn) else 0.


STRIPS = {'tidy': 0, 'worn': 1, 'torn': 2, 'long': 3}


def tear(q, u, v, ragged, notches, seed):
    """Shorten the hem unevenly. notches: [place across 0-1, depth m, width m]."""
    rows, cols = q.shape[:2]
    across = u.mean(axis=0)
    line = np.c_[across, np.full(cols, seed * .37)]
    cut = ragged * (.5 + .5 * g.noise(line, .045, seed)) + .6 * ragged * np.clip(g.noise(line, .016, seed + 1), 0., 1.)
    for place, depth, width in notches:
        cut += depth * np.clip(1. - abs(across - g.lerp(across[0], across[-1], place)) / (width / 2), 0., 1.) ** .8
    long = v[-1] - v[0]
    share = 1. - np.minimum(cut / np.maximum(long, 1e-6), .8)
    at = np.linspace(0., 1., rows)
    out = [np.empty_like(a) for a in (q, u, v)]
    for c in range(cols):
        # The shortening is taken from the lower half so that the folds above stay put.
        t = at * (1. - (1. - share[c]) * g.step(.45, 1., at)) * (rows - 1)
        i = np.clip(t.astype(int), 0, rows - 2)
        f = t - i
        for a, o in zip((q, u, v), out):
            k = f.reshape(-1, *(1,) * (a.ndim - 2))
            o[:, c] = a[i, c] * (1. - k) + a[i + 1, c] * k
    return out


def wear_through(piece, u, v, holes, seed):
    """Open real holes in a sheet() piece, with ragged and rubbed rims."""
    rows, cols = u.shape
    mid = lambda a: (a[:-1, :-1] + a[1:, :-1] + a[:-1, 1:] + a[1:, 1:]) / 4.
    across, down = u - u.min(), v - v.min()
    wide, long = across.max(), down.max()
    ragged = 1. + .45 * g.noise(np.stack((across, down), axis=-1), .012, seed + 31)
    far = np.min([np.hypot((across - x * wide) / rx, (down - y * long) / ry) * ragged for x, y, rx, ry in holes], axis=0)
    size = rows * cols
    rub = np.ravel(g.step(2.1, 1., far) * .8)
    piece.dye[:size, 3] = np.maximum(piece.dye[:size, 3], rub)
    open_ = np.ravel(mid(far) < 1.)
    count = (rows - 1) * (cols - 1)
    gone = np.r_[open_, open_, np.zeros(len(piece.faces) - 2 * count, bool)] if 'inside' in piece.notes \
        else np.r_[open_, np.zeros(len(piece.faces) - count, bool)]
    piece.faces, piece.uv = piece.faces[~gone], piece.uv[~gone]


def hem_band(label, p, u, v, w, middle, under, seed, high=.08, gap=.012, tile='Brocade', colour='26272B', thick=.0014, rows=5):
    """A woven band laid on the cloth above its hem. It bends and moves with that cloth."""
    end = v[-1].mean() - gap
    at = np.interp(np.linspace(end - high, end, rows), v.mean(axis=1), np.arange(len(v)))
    cols = np.arange(p.shape[1])
    take = lambda a: g.resample(a if a.ndim == 3 else a[..., None], at, cols)
    q, n = take(p), g.normals(p)
    n = n * (1. if np.mean(g.dot(n, p - middle)) > 0. else -1.)
    q = q + g.unit(take(n)) * (under * .5 + thick * .5 + .0022)
    uu, vv = take(u)[..., 0], take(v)[..., 0]
    band = g.sheet(label, tile, q, uu, vv - vv.min(), g.paint(q, colour, seed + 3, mottle=.05), thick, .0, wear=.3, out=middle,
                   kind='trim', lined=False)
    return g.spread(band, np.clip(take(np.asarray(w, 'd')), 0., None))


def fringe(label, p, u, dye, w, middle, seed, thick, style='worn', long=.055, edge='low', skip=1):
    """A masked card over one edge: woven cloth above, loose threads below. Same weave and dye."""
    rows, cols = p.shape[:2]
    line = {'low': (-1, -2), 'top': (0, 1)}[edge]
    pick = np.unique(np.r_[np.arange(0, cols, skip), cols - 1])
    last, before = p[line[0]][pick], p[line[1]][pick]
    n = g.normals(p)
    if np.mean(g.dot(n, p - middle)) < 0.:
        n = -n
    n = n[line[0]][pick]
    down = g.unit(last - before)
    strip = STRIPS[style]
    # The cloth part of the strip lies on the hem. Threads start where the hem ends.
    lap = (.40, .46, .42, .30)[strip] * long
    # Most of the woven part is left out, or its upper edge would show as a ribbon.
    held = .35
    a = np.stack((last - down * lap * held + n * (thick * .5 + .0008), last + n * thick * .5, last + down * (long - lap)))
    sway = g.noise(np.c_[u[line[0]][pick], np.full(len(pick), seed)], .03, seed + 4)
    a[2] += n * (.16 * long * sway)[:, None]
    across = (u[line[0]][pick] - u.min()) / .32 + seed * .29
    down_at = 1. - .25 * strip - .25 * np.array([max(.012, lap / long * (1. - held)), lap / long, .985])
    uv = np.stack((np.tile(across, (3, 1)), np.tile(down_at[:, None], (1, len(pick)))), axis=-1).reshape(-1, 2)
    f = g.grid_faces(3, len(pick))
    tone = np.tile(dye[line[0]][pick], (3, 1))
    tone[:, 3] *= .5
    piece = g.Piece(label, 'Fray', a.reshape(-1, 3), f, uv[f], tone, kind='fray')
    piece.w = np.tile(w[line[0]][pick], (3, 1))
    return piece


def drop_faces(obj, triangles):
    """Delete the marked body triangles and the points nothing uses any more."""
    mesh = obj.data
    mesh.calc_loop_triangles()
    owner = np.empty(len(mesh.loop_triangles), 'i')
    mesh.loop_triangles.foreach_get('polygon_index', owner)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[k] for k in np.unique(owner[triangles])], context='FACES')
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context='VERTS')
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def kinds():
    """Every dressing step by name."""
    import costume_armour
    import costume_cloth
    import costume_layers
    import costume_robe
    import costume_shell
    import costume_ties
    out = {}
    for module in (costume_cloth, costume_layers, costume_robe, costume_shell, costume_ties, costume_armour):
        out.update({k: f for k, f in vars(module).items()
                    if callable(f) and getattr(f, '__module__', '') == module.__name__ and not k.startswith('_')})
    return out


def remember_head(ctx):
    """The face, head and neck as they are before anybody is dressed."""
    b, mesh = g.Wearer(ctx), ctx.body.data
    if not b.face.any():
        raise ValueError(f'{ctx.p.i:02d} has no face material, so the costume cannot leave the face alone')
    mark = mesh.attributes.new('before_costume', 'INT', 'POINT')
    mark.data.foreach_set('value', np.arange(1, len(b.v) + 1, dtype='i'))
    return b.v, b.head | (b.neck > .6), int(b.face.sum())


def same_head(ctx, before, most=.0001):
    """Stop the build when a garment has moved the head or taken a part of the face. It may cover them, never change them."""
    v, head, faces = before
    mesh = ctx.body.data
    mark = np.empty(len(mesh.vertices), 'i')
    mesh.attributes['before_costume'].data.foreach_get('value', mark)
    mesh.attributes.remove(mesh.attributes['before_costume'])
    now, kept = core.vertices(ctx.body), mark > 0
    if mesh.shape_keys:
        drawn = np.empty(3 * len(now), 'f')
        mesh.shape_keys.key_blocks[0].data.foreach_get('co', drawn)
        apart = np.linalg.norm(drawn.reshape(-1, 3) - now, axis=1)
        if apart.max() > most:
            raise ValueError(f'{ctx.p.i:02d} {ctx.p.key}: {int((apart > most).sum())} points of the body are not where the costume put '
                             f'them, by up to {apart.max() * 1000.:.1f} mm. The shape keys still hold the old places')
    move = np.linalg.norm(now[kept] - v[mark[kept] - 1], axis=1) * head[mark[kept] - 1]
    left = int(g.face_triangles(ctx.body).sum())
    if move.max(initial=0.) > most or left != faces:
        raise ValueError(f'{ctx.p.i:02d} {ctx.p.key}: the costume changed the face. {int((move > most).sum())} points of the head '
                         f'moved, by up to {move.max(initial=0.) * 1000.:.1f} mm, and {faces - left} of {faces} face triangles are gone')
    print(f'HEAD {ctx.p.i:02d} untouched: {int(head.sum())} points, {faces} face triangles', flush=True)


def apply(ctx):
    rules = ctx.settings('costume')
    hook = ctx.hook('costume')
    if not rules.get('garments') and not hasattr(hook, 'dress'):      # steps of one's own alone make no clothes
        return
    if ctx.gear is not None:                                # gear that Rig hangs in a new place is tied to there
        import pose_props
        pose_props.hang(ctx)
    before = remember_head(ctx)
    wardrobe, steps = Wardrobe(ctx), {**kinds(), **getattr(hook, 'OWN', {})}      # a person may bring steps of their own
    b, guard = wardrobe.body, bool(rules.get('neck_guard'))          # looks for a hole in the neck, only where the settings ask for it
    first = (b.v.copy(), b.w.copy()) if guard else None
    for row in rules.get('garments', ()):
        row = dict(row)
        steps[row.pop('kind')](wardrobe, **row)
    if hook and hasattr(hook, 'dress'):
        hook.dress(wardrobe)
    if guard:
        import costume_neck
        mask = costume_neck.painted(ctx, len(b.v))
    obj = wardrobe.finish_all()
    same_head(ctx, before)
    if guard:
        costume_neck.same_neck(ctx, b, obj, mask, first)


SOFT = 'cloth', 'shell', 'trim', 'backing'              # kinds whose smooth normals follow the large faces
# Share of the triangles that each kind keeps in the two crowd levels. None drops it.
SHARES = {'plate': (1., 1.), 'hole': (None, None), 'lace': (None, None), 'cloth': (.46, .18), 'shell': (.5, .2),
          'backing': (.25, .10), 'trim': (.42, .18), 'strap': (.45, .2), 'fray': (1., .5), 'straw': (.6, .3)}
OTHER = .4, .15


def reduce(ctx, level):
    """Turn the finished garments into detail level 1 or 2, in place.

    Plates keep their outline and lose bevels and sides. Cords and stitches go.
    Everything else is thinned by edge collapse, and weights go back to four joints.
    """
    obj = ctx.object('Garments')
    if obj is None:
        return
    mesh = obj.data
    kinds_of = json.loads(obj['kinds'])
    piece = np.empty(len(mesh.vertices), 'i')
    mesh.attributes['Piece'].data.foreach_get('value', piece)
    role = np.empty(len(mesh.vertices), 'i')
    mesh.attributes['Role'].data.foreach_get('value', role)
    groups = {}
    for k, kind in enumerate(kinds_of):
        share = SHARES.get(kind, OTHER)[level - 1]
        if share is not None:
            groups.setdefault((kind == 'plate', kind in ('shell', 'trim'), share), []).append(k)
    before = sum(len(p.vertices) - 2 for p in mesh.polygons)
    if 'custom_normal' in mesh.attributes:                  # an edge collapse would carry the old normals to new places
        mesh.attributes.remove(mesh.attributes['custom_normal'])
    whole = bmesh.new()
    still = ctx.notes.get('outline', {}).get('Garments', ())        # points that make the outline of the figure, see levels_r2.outermost
    for (plates, fitted, share), own in groups.items():
        part = _part(obj, np.isin(piece, own))
        if plates:
            _thin_plates(part.data, role[np.isin(piece, own)], level)
        elif share < 1.:
            # The two sides of cloth are thinned apart. More room keeps the lining from coming through.
            for v, r in zip(part.data.vertices, role[np.isin(piece, own)]):
                if r == -2:
                    v.co += v.normal * (.0015, .006)[level - 1]
                elif fitted:
                    # Longer triangles cut corners, so the body below would show through.
                    v.co += v.normal * (.0012, .0028)[level - 1]
            mod = part.modifiers.new('Thin', 'DECIMATE')
            mod.ratio, mod.use_collapse_triangulate = share, True
            keep = np.flatnonzero(np.isin(np.flatnonzero(np.isin(piece, own)), still))
            if len(keep):
                free = part.vertex_groups.new(name='Free')
                free.add(np.setdiff1d(np.arange(len(part.data.vertices)), keep).tolist(), 1., 'REPLACE')
                free.add(keep.tolist(), 0., 'REPLACE')
                mod.vertex_group, mod.vertex_group_factor = free.name, .35
        whole.from_mesh(part.evaluated_get(bpy.context.evaluated_depsgraph_get()).data)
        old = part.data
        bpy.data.objects.remove(part)
        bpy.data.meshes.remove(old)
    if len(still):
        layer = whole.verts.layers.deform.active
        for v in whole.verts:                               # the parts brought the values of their group "Free" along
            for k in [k for k in v[layer].keys() if k >= len(obj.vertex_groups)]:
                del v[layer][k]
        print(f'OUTLINE {obj.name} {len(still)} points stay', flush=True)
    whole.to_mesh(mesh)
    whole.free()
    mesh.update()
    piece = np.empty(len(mesh.vertices), 'i')
    mesh.attributes['Piece'].data.foreach_get('value', piece)
    g.even_normals(mesh, np.isin(piece, [k for k, kind in enumerate(kinds_of) if kind in SOFT]))
    names = [b.name for b in ctx.arm.data.bones]
    g.write_weights(obj, names, g.weights_of(obj, names))
    after = sum(len(p.vertices) - 2 for p in mesh.polygons)
    print(f'COSTUME {ctx.p.i:02d} LOD{level} {before} to {after} triangles', flush=True)


def _part(obj, keep):
    """A loose copy of some points of a mesh, with every layer."""
    mesh = obj.data.copy()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[k] for k in np.flatnonzero(~keep)], context='VERTS')
    bm.to_mesh(mesh)
    bm.free()
    part = bpy.data.objects.new('Part', mesh)
    for q in obj.vertex_groups:
        part.vertex_groups.new(name=q.name)
    bpy.context.scene.collection.objects.link(part)
    return part


def _thin_plates(mesh, role, level):
    """Weld the points of every plate that a level can do without."""
    label = strip.islands(len(mesh.vertices), strip.triangles(mesh))
    at = {key: k for k, key in enumerate((label * armour.PLATE + role).tolist())}
    goal = [at[q] for q in (label * armour.PLATE + armour.thin(level)[role]).tolist()]
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bmesh.ops.weld_verts(bm, targetmap={bm.verts[k]: bm.verts[q] for k, q in enumerate(goal) if k != q})
    bm.to_mesh(mesh)
    bm.free()
