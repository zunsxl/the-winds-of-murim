"""Dressing steps for armour: press the sculpted relief flat, then lay real plates over it."""
import numpy as np

import armour
import garment as g


def press(w, region='trunk', low=0., high=1., depth=.005, side='l', start='upperarm', end='lowerarm', angle=None,
          soft=.02, passes=40, fade=True):
    """Flatten sculpted plates or straps that a new piece will cover. Head and neck never move.

    fade=False leaves out the soft change below them, for people whose shape is settled.
    """
    b = w.body
    if region == 'trunk':
        at = b.v[:, 2]
        inside = np.where(b.arm < .5, 1., 0.) * g.step(.6, .3, b.arm)
        c = w.spine(at)
        turn = np.degrees(np.arctan2(b.v[:, 0] - c[:, 0], -(b.v[:, 1] - c[:, 1])))
    else:
        a, c = b.joint(f'{start}_{side}'), b.joint(f'{end}_{side}')
        way = g.unit(c - a)
        at = (b.v - a) @ way
        inside = (b.v[:, 0] * (1. if side == 'l' else -1.) > .06) * g.step(.03, .12, b.arm)
        turn = np.zeros(len(at))
    k = g.step(low, low + soft, at) * g.step(high, high - soft, at) * inside
    if angle:
        k = k * (np.minimum(turn - angle[0], angle[1] - turn) > 0.)
    b.press(k, depth, passes, fade)


def lamellar(w, name, surface='trunk', outline=(), length=None, off=.004, swell=6, spacing=.03, hang=False,
             backing='26231F', backing_tile='Leather', trims=('top', 'left', 'low', 'right'), trim='35291F', calm=.6,
             side='l', seed=1, tight=True, trim_size=(.010, .0042), smooth=4, lined=None, joints=('upperarm', 'lowerarm'), **plates):
    """One board of plates.

    outline rows are [height, from, to] in degrees for the trunk, or metres along
    the arm for surface "arm". The first row is the top. hang lets it fall straight
    from its widest point, for skirts.
    """
    b = w.body
    o = np.array(outline, 'd')
    order = np.argsort(o[:, 0])
    top, low = o[0, 0], o[-1, 0]
    if surface == 'trunk':
        chart = w.trunk(low - .01, top + .01, rows=40, smooth=smooth, swell=swell)
        rows = max(int(round((top - low) / spacing)), 3) + 1
        at = np.linspace(top, low, rows)
        t = chart.at(at)
    else:
        chart = w.limb(*joints, side, min(top, low) - .01, max(top, low) + .01, smooth=smooth, swell=swell)
        rows = max(int(round(abs(top - low) / spacing)), 3) + 1
        at = np.linspace(top, low, rows)
        t = (at - (min(top, low) - .01)) / (abs(top - low) + .02)
    a0, a1 = (np.radians(np.interp(at, o[order, 0], o[order, k])) for k in (1, 2))
    mean = chart.radius(np.linspace(a0.mean(), a1.mean(), 15), t.mean()).mean()
    cols = max(int(round(abs(a1 - a0).max() * mean / spacing)), 4) + 1
    x = np.linspace(0., 1., cols)
    turn = a0[:, None] + (a1 - a0)[:, None] * x
    p = chart.point(turn, t[:, None], off)
    if hang:
        c = chart.middle(t)[:, None]
        flat = np.linalg.norm((p - c)[..., :2], axis=-1)
        fall = np.maximum.accumulate(flat, axis=0)
        fall = np.maximum(g.Chart.blur(fall, 3), flat)
        p[..., :2] = c[..., :2] + (p - c)[..., :2] * (fall / flat)[..., None]
    if hang:
        weights = w.leg_weights(p).reshape(rows, cols, -1)
    else:
        weights = g.soften(w.skin_weights(p, 'trunk' if surface == 'trunk' else side, calm if surface == 'trunk' else 0.), 4)
    away = chart.middle(t)[:, None]
    bed = g.Bed(p, weights, away)
    u = bed.u - bed.u.min()
    v = np.tile(bed.v[:, None], (1, cols))
    dye = g.paint(p, backing, seed, mottle=.05)
    piece = g.sheet(name + ' backing', backing_tile, p, u, v, dye, .0024, .0, wear=.3, out=away.mean(axis=0)[0], kind='backing',
                    lined=not tight if lined is None else lined)
    g.spread(piece, weights)
    w.add(piece, *armour.rows_on(bed, name, seed=seed, **plates))
    if trims:
        w.add(*armour.binding(bed, name + ' edge', trim, wide=trim_size[0], high=trim_size[1], sides=trims, seed=seed + 7))
    # Later layers rest on the plates, not on the backing.
    g.wear_layer(b, p + bed.n * .0125, weights, tight)
    return bed


def splints(w, name, side='l', rows=3, start=.0, pitch=.066, tall=.084, angle=(88., 80.), lift=(.0035, .013), thick=.0034,
            colour='221F20', tile='Lacquer', rim=.0012, studs=True, stud_colour='5A4A31', seed=60, smooth=8, swell=12,
            spacing=.012, wear=.35, pose='idle'):
    """Broad curved plates down the upper arm, each hanging over the next like the lames of an official's armour.

    start: metres from the shoulder joint to the first plate. pitch and tall: distance between plates, and the depth
    of one. angle: half the width of the first and the last plate round the arm, in degrees. lift: how far the upper and
    the lower edge of a plate stand off the sleeve. Each plate keeps its shape: all of it moves with one mix of joints,
    so the plates are fitted in the pose they are mostly seen in, with the arms down.
    """
    import costume_ties
    b = w.body
    low, high = start - .02, start + pitch * (rows - 1) + tall + .02
    chart = w.limb('upperarm', 'lowerarm', side, low, high, smooth=smooth, swell=swell, pose=pose)
    before = len(w.pieces)
    y = np.linspace(0., 1., max(int(round(tall / spacing)), 4) + 1)
    floor = None
    for r in range(rows - 1, -1, -1):
        half = np.radians(g.lerp(*angle, r / max(rows - 1, 1)))
        s = start + r * pitch + y * tall
        t = (s - low) / (high - low)
        around = 2. * half * chart.radius(np.linspace(-half, half, 15), t.mean()).mean()
        turn = np.linspace(-half, half, max(int(round(around / spacing)), 8) + 1)
        raw = chart.radius(turn[None], t[:, None])
        # Beaten to one even curve, and never through the sleeve or the plate below.
        out = np.convolve(np.r_[[raw.mean(axis=0)[0]] * 3, raw.mean(axis=0), [raw.mean(axis=0)[-1]] * 3], np.ones(7) / 7., 'valid')
        # It leans as the arm does, and in at the top where the shoulder rounds off.
        lean = np.clip(np.polyfit(y, raw[:, abs(turn) < .62 * half].mean(axis=1), 1)[0], -.02, .024)
        out = out[None] + (y[:, None] - .5) * lean + g.lerp(*lift, y)[:, None]
        short = raw + lift[0] - out
        if floor is not None:
            under, at, wide = floor
            below = np.array([np.interp(turn, wide, line, left=0., right=0.) for line in under])
            deep = np.stack([np.interp(s, at, line, left=0.) for line in below.T], axis=1)
            short = np.maximum(short, np.where(deep > 0., deep + thick + .0022 - out, 0.) * g.step(0., .35, y)[:, None])
        # The ends of a plate may sink into the cloth towards chest and back. They must not push all of it off the arm.
        out = out + np.maximum(short, 0.)[:, abs(turn) < .62 * half].max() * g.lerp(.35, 1., y)[:, None]
        out = np.maximum(out, raw + lift[0])
        floor = out, s, turn
        away = chart.middle(t)[:, None]
        p = away + chart.direction(turn)[None] * out[..., None]
        u = np.tile(np.r_[0., np.cumsum(np.linalg.norm(np.diff(p[0], axis=0), axis=1))], (len(y), 1))
        v = np.tile((y * tall)[:, None], (1, len(turn)))
        dye = g.paint(p, colour, seed + r, mottle=.05)
        dye[:, :3] *= np.repeat(g.lerp(.45, 1., g.step(.02, .40, y)) if r else np.ones(len(y)), len(turn))[:, None]
        k = f'{name} {r + 1}'
        piece = g.sheet(k, tile, p, u, v, dye, thick, rim, .008, wear=wear, out=away.mean(axis=0)[0], kind='strap')
        table = chart.skin.weigh(p.reshape(-1, 3)).mean(axis=0)
        w.add(g.rigid(piece, table))
        if studs:
            n = g.normals(p)
            n = n if np.mean(g.dot(n, p - away)) > 0. else -n
            for i, j in ((-2, 1), (-2, -2), (1, 1), (1, -2)) if r == 0 else ((-2, 1), (-2, -2)):
                costume_ties._dome(w, f'{k} stud', p[i, j] + n[i, j] * thick * .5, n[i, j], .0042, .0026, stud_colour, seed)
                g.rigid(w.pieces[-1], table)
        flat = np.tile(table[None], (p.shape[0] * p.shape[1], 1))
        rest = b.unpose((p + n * thick if studs else p).reshape(-1, 3), flat, pose).reshape(p.shape)
        g.wear_layer(b, rest, flat, False)
    for piece in w.pieces[before:]:
        piece.v = b.unpose(piece.v, g.dense(piece.w), pose)


def clasp(w, name, at, size=(.056, .044), colour='6F5A38', field='2A2724', tile='Bronze', seed=70):
    """A cast rectangular clasp on the belt, with a sunk dark field."""
    c = w.spot(at)
    n = w.body.outer('trunk').nearest(c[None])[1][0]
    n = g.unit(n * [1., 1., .15])
    x = g.unit(np.cross((0., 0., 1.), n))
    table = w.skin_weights(c[None], 'trunk', 1.)[0]
    for k, (wide, tall, thick, dye, name_, slot) in enumerate(((*size, .0050, colour, name, tile),
                                                             (size[0] * .66, size[1] * .60, .0062, field, name + ' field', tile))):
        shape, faces = armour.plate(wide, tall, thick, 5., bevel=.0016, keel=.0)
        v = c + shape[:, :1] * x + shape[:, 1:2] * np.cross(n, x) + shape[:, 2:] * n
        uv = shape[:, :2] + k * .07
        w.add(g.rigid(g.Piece(name_, slot, v, faces, uv[np.where(faces < 0, 0, faces)], g.paint(v, dye, seed + k, wear=.35 - .2 * k),
                              kind='small', smooth=False), table))


def prune(w, name, under, margin=.035):
    """Drop the part of a fitted garment that always lies under rigid boards, to spend its triangles where they show.

    under: names of the boards. margin: how far inside their edges it stays.
    """
    piece = w.named(name)[0]
    hidden = np.zeros(len(piece.v), bool)
    for board in under:
        top = w.named(board + ' backing')[0]
        rows, cols, ring = top.notes['grid']
        v, f = top.v[:rows * cols], g.grid_faces(rows, cols)
        co, _, _, _ = (skin := g.Skin(v, np.concatenate((f[:, :3], f[:, [0, 2, 3]])))).nearest(piece.v)
        away = w.spine(piece.v[:, 2])
        inside = np.linalg.norm((piece.v - away)[:, :2], axis=1) < np.linalg.norm((co - away)[:, :2], axis=1)
        near = np.linalg.norm(co - piece.v, axis=1) < .05
        deep = np.flatnonzero(inside & near)
        rim = v[ring]
        far = np.array([np.linalg.norm(rim - co[k], axis=1).min() for k in deep]) if len(deep) else np.zeros(0)
        hidden[deep[far > margin]] = True
    ids = np.where(piece.faces < 0, piece.faces[:, :1], piece.faces)
    gone = hidden[ids].all(axis=1)
    piece.faces, piece.uv = piece.faces[~gone], piece.uv[~gone]
    print(f'PRUNE {name}: {gone.sum()} hidden faces', flush=True)
