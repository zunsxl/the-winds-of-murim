"""Steps of 14's own: clean edges where the old sculpted shirt and sleeve meet the new linen."""
import numpy as np

import core
import costume_shell as shell
from costume_press import even_weave, order, place as _place, pulled, smooth_rim
import garment as g


def trim_inside(w, name, under, reach=.014, only=None):
    """Cut what of a shell stands out beyond the inner border of the collar sewn on it, as small teeth.

    There the shell's own open edge lies farther from the collar than the cloth itself. Beyond the outer border it is the
    other way round, and nothing is touched. reach: how far from the edge a tooth may begin, metres. only: [x, y, z, radius],
    the one place where it works.
    """
    made, piece = w.shells[name], w.named(name)[0]
    edge = made['v'][np.unique(np.concatenate(made['loops']))]
    co, n, _, _ = shell._cover(w, under)['skin'].nearest(piece.v)
    aside = piece.v - co - n * g.dot(piece.v - co, n)[:, None]
    far = np.linalg.norm(aside, axis=1)
    out = np.zeros(len(piece.v), bool)
    here = np.linalg.norm(piece.v - only[:3], axis=1) < only[3] if only else True
    for k in np.flatnonzero(here & (far > .0004) & (np.linalg.norm(piece.v - co, axis=1) < reach)):
        way = edge - piece.v[k]
        size = np.linalg.norm(way, axis=1)
        j = size.argmin()
        out[k] = size[j] < reach and way[j] @ aside[k] >= -.2 * size[j] * far[k]
    ids = np.where(piece.faces < 0, piece.faces[:, :1], piece.faces)
    gone = out[ids].any(axis=1)
    piece.faces, piece.uv = piece.faces[~gone], piece.uv[~gone]
    print(f'TRIM INSIDE {name}: {gone.sum()} faces beyond {under} cut', flush=True)


def lift_over(w, names, low, reach=.028, gap=.0015, pose='stance'):
    """Raise a band over what is left of the sculpted neck cloth. That belongs to the neck, so it may not move itself.

    low: only above this height, metres. reach: how far out the old cloth may stand. The band comes up softly around it.
    """
    b = w.body
    keep = ~b.gone
    skin = g.Skin(b.move(b.v, b.w, pose), b.tri[keep])
    for piece in w.named(names):
        rows, cols, ring = piece.notes['grid']
        size = rows * cols
        table = g.dense(piece.w)
        x = b.move(piece.v, table, pose)
        face, back = x[:size], x[size:2 * size]
        n = g.unit(face - back)
        hit, normal = skin.ray(back - n * .001, n, reach)
        high = np.where(np.isfinite(hit[:, 0]), np.linalg.norm(hit - face, axis=1) + gap, 0.) * (piece.v[:size, 2] > low)
        need = high.reshape(rows, cols)
        up = need.copy()
        for _ in range(3):                                     # its neighbours come along
            wide = np.pad(up, 1, 'edge')
            up = np.max([wide[1 + i:rows + 1 + i, 1 + j:cols + 1 + j] for i in (-1, 0, 1) for j in (-1, 0, 1)], axis=0)
        for _ in range(6):
            wide = np.pad(up, 1, 'edge')
            up = np.maximum(need, (wide[:-2, 1:-1] + wide[2:, 1:-1] + wide[1:-1, :-2] + wide[1:-1, 2:] + 2. * up) / 6.)
        up *= np.clip((np.arange(rows) - 2.) / 3., 0., 1.)[:, None]      # its first end lies hidden under the coat and stays there
        move = (n * up.reshape(-1, 1))[np.r_[np.arange(size), np.arange(size), ring]]
        piece.v = b.unpose(x + move, table, pose)
        print(f'LIFT OVER {piece.name}: {(need > 0.).sum()} points, at most {1000. * up.max():.1f} mm', flush=True)


def cut_slivers(w, name, places, radius=.012):
    """Cut the narrow folded slivers of a shell's edge that stand between its collar and the neck. places: [x, y, z] in the bind pose.

    They lie on the inner side of the collar, which covers whatever else goes there.
    """
    piece = w.named(name)[0]
    ids = np.where(piece.faces < 0, piece.faces[:, :1], piece.faces)
    middle = piece.v[ids].mean(axis=1)
    gone = np.min([np.linalg.norm(middle - np.asarray(q), axis=1) for q in places], axis=0) < radius
    piece.faces, piece.uv = piece.faces[~gone], piece.uv[~gone]
    print(f'CUT SLIVERS {name}: {gone.sum()} faces', flush=True)


def cut_cloth(w, on, places, radius, pose='stance'):
    """Take away old sculpted cloth that comes through a band in a pose. The skin below the band and the cloth above its upper edge stay.

    places: [x, y, z] in the bind pose. radius: metres round each of them.
    """
    b = w.body
    piece = w.named(on)[0]
    rows, cols, _ = piece.notes['grid']
    size = rows * cols
    x, body = b.move(piece.v, g.dense(piece.w), pose), b.move(b.v, b.w, pose)
    back = x[size:2 * size]
    out = g.unit(x[:size] - back)
    here = np.flatnonzero(np.min([np.linalg.norm(b.v[b.tri].mean(axis=1) - np.asarray(q), axis=1) for q in places], axis=0) < radius)
    corner = body[b.tri[here]].reshape(-1, 3)
    near = np.array([np.linalg.norm(back - q, axis=1).argmin() for q in corner], int)
    way = corner - back[near]
    high = g.dot(way, out[near])
    beside = np.linalg.norm(way - out[near] * high[:, None], axis=1)
    through = ((high > .0002) & (beside < .0075)).reshape(-1, 3).any(axis=1)
    b.gone[here[through]] = True
    print(f'CUT CLOTH over {on}: {int(through.sum())} of {len(here)} triangles there', flush=True)


def own_sides(w, name, above, turn=60.):
    """Give the outer side, the rim and the inner side of a shell their own points along its upper edge. No point moves.

    Where both sides share a point, their normals cancel out, and in an exported file such a point is lit from the wrong side.
    above: height in metres. turn: faces that meet at a larger angle than this do not share a point any more.
    """
    piece = w.named(name)[0]
    ids = np.where(piece.faces < 0, piece.faces[:, :1], piece.faces)
    n = np.cross(piece.v[ids[:, 2]] - piece.v[ids[:, 0]], piece.v[ids[:, 3]] - piece.v[ids[:, 1]])
    flat = np.flatnonzero(piece.faces[:, 3] < 0)
    n[flat] = np.cross(piece.v[ids[flat, 1]] - piece.v[ids[flat, 0]], piece.v[ids[flat, 2]] - piece.v[ids[flat, 0]])
    size = np.linalg.norm(n, axis=1)
    n = n / np.maximum(size, 1e-15)[:, None]
    faces, of = piece.faces.copy(), list(range(len(piece.v)))
    at = {}
    for f in np.flatnonzero((piece.v[ids][..., 2] > above).any(axis=1)).tolist():
        for c in range(4):
            if faces[f, c] >= 0 and piece.v[faces[f, c], 2] > above:
                at.setdefault(int(faces[f, c]), []).append((f, c))
    for point, corners in at.items():
        groups = []
        for f, c in sorted(corners, key=lambda q: -size[q[0]]):              # the largest face of a side gives its direction
            mine = next((q for q in groups if n[q[0][0]] @ n[f] > np.cos(np.radians(turn))), None)
            if mine is None:
                groups.append([(f, c)])
            else:
                mine.append((f, c))
        for group in groups[1:]:
            of.append(point)
            for f, c in group:
                faces[f, c] = len(of) - 1
    piece.faces, piece.v, piece.dye, piece.w = faces, piece.v[of], piece.dye[of], g.dense(piece.w)[of]
    if piece.near is not None:
        piece.near = piece.near[of]
    print(f'OWN SIDES {name}: {len(of) - len(set(of))} points twice above {above:.3f}', flush=True)


def even_band(w, name, passes=30, pose='stance', keep=.06, most=.004):
    """Take the steps out of a long sewn band: both borders become slow curves in the pose in which it is seen.

    passes: rounds of evening along its length. keep: metres at both ends that stay as they are.
    """
    b, piece = w.body, w.named(name)[0]
    rows, cols, ring = piece.notes['grid']
    size, table = rows * cols, g.dense(piece.w)
    x = b.move(piece.v, table, pose)
    face, back = x[:size].reshape(rows, cols, 3), x[size:2 * size].reshape(rows, cols, 3)
    along = 0 if rows > cols else 1
    m = np.moveaxis((face + back) / 2., along, 0)
    run = g.lengths(m[:, m.shape[1] // 2])
    k = (g.step(0., keep, run) * g.step(0., keep, run[-1] - run))[:, None, None]
    q = m.copy()
    for _ in range(passes):
        for size_ in (.5, -.53):                                # in and out again, so that the band does not shrink round the neck
            q[1:-1] += size_ * k[1:-1] * (.5 * (q[:-2] + q[2:]) - q[1:-1])
    far = np.linalg.norm(q - m, axis=2, keepdims=True)
    q = m + (q - m) * np.minimum(1., most / np.maximum(far, 1e-9))
    shift = np.moveaxis(q - m, 0, along).reshape(size, 3)
    _place(piece, b.unpose(x + shift[np.r_[np.arange(size), np.arange(size), ring]], table, pose))
    print(f'EVEN BAND {name}: at most {1000. * np.linalg.norm(shift, axis=1).max():.1f} mm', flush=True)


def clean_collar(w, name, under, reach=.030, low=1.25, hidden=.020):
    """Take away every bit of a shell that shows on the neck's side of the collar sewn on it, wherever the cut has left it.

    A point belongs to the neck's side when the nearest place of the collar lies on that collar's inner border. low: only above
    this height, metres. hidden: so far under that border the shell goes too, or it would come out when the collar bends.
    """
    piece, cover = w.named(name)[0], w.named(under)[0]
    rows, cols, ring = cover.notes['grid']
    face = cover.v[:rows * cols].reshape(rows, cols, 3)
    sides = [face[:, 0], face[:, -1]] if rows > cols else [face[0], face[-1]]
    axis = np.array([w.neck_axis(z) for z in (low, w.body.joint('head')[2])]).mean(axis=0)
    far = [np.linalg.norm((q - axis)[q[:, 2] > low][:, :2], axis=1).mean() for q in sides]
    inner, outer = sides[int(np.argmin(far))], sides[int(np.argmax(far))]
    look = np.flatnonzero(piece.v[:, 2] > low)
    p = piece.v[look]
    d_in, d_out = (np.min(np.linalg.norm(p[:, None] - g.lerp(q[:-1], q[1:], t)[None], axis=2), axis=1) if t is not None else None for q, t in ((inner, .5), (outer, .5)))
    co, n, _, _ = shell._cover(w, under)['skin'].nearest(p)
    beside = np.linalg.norm(p - co - n * g.dot(p - co, n)[:, None], axis=1)
    out = np.zeros(len(piece.v), bool)
    out[look] = (d_in < np.where(beside > .0004, reach, hidden)) & (d_in < d_out) & (np.linalg.norm(p - co, axis=1) < .035)
    ids = np.where(piece.faces < 0, piece.faces[:, :1], piece.faces)
    gone = out[ids].any(axis=1)
    piece.faces, piece.uv = piece.faces[~gone], piece.uv[~gone]
    print(f'CLEAN COLLAR {name}: {gone.sum()} faces on the inner side of {under} cut', flush=True)


def soft_weights(w, name, reach=.03, pose='stance', near=None, hold=True):
    """Let neighbours in a shell share their joints more evenly, over `reach` metres, without moving it in the pose.
    near: [x, y, z, metres] in the bind pose, only there, fading out from half of that distance.
    hold=False: the bind pose stays instead, and the pose gives way. For a raised arm, or the cloth crumples at rest, where wear is painted.

    A raised arm and the fit of the weights otherwise dent a sleeve in patches.
    """
    b, piece = w.body, w.named(name)[0]
    table, v = g.dense(piece.w).astype('d'), np.asarray(piece.v, 'd')
    x, out = b.move(v, table, pose), np.empty_like(table)
    order = np.argsort(v[:, 0], kind='stable')
    s = v[order]
    for part in np.array_split(np.arange(len(v)), len(v) // 300 + 1):
        a, c = np.searchsorted(s[:, 0], (s[part, 0].min() - 2.2 * reach, s[part, 0].max() + 2.2 * reach))
        far = np.linalg.norm(s[part, None] - s[None, a:c], axis=2)
        k = np.where(far < 2.2 * reach, np.exp(-(far / reach) ** 2), 0.)
        out[order[part]] = (k / k.sum(axis=1, keepdims=True)) @ table[order[a:c]]
    if near is not None:
        k = g.step(near[3], .5 * near[3], np.linalg.norm(v - near[:3], axis=1))[:, None]
        out = k * out + (1. - k) * table
    four = np.argsort(-out, axis=1)[:, :4]
    keep = np.zeros_like(out)
    np.put_along_axis(keep, four, np.take_along_axis(out, four, axis=1), axis=1)
    piece.w = (keep / keep.sum(axis=1, keepdims=True)).astype('f')
    if hold:
        _place(piece, b.unpose(x, piece.w, pose))
    if name in getattr(w, 'shells', {}):
        made = w.shells[name]
        count = len(made['v'])
        made['v'], made['w'] = piece.v[:count].copy(), piece.w[:count]
        made['skin'] = g.Skin(made['v'], made['tri'], made['w'])
    print(f'SOFT WEIGHTS {name}: over {1000. * reach:.0f} mm', flush=True)


def take_sculpt(w, places, radius=.006):
    """Take single scraps of the old sculpt away, triangle by triangle. places: [x, y, z] in the bind pose."""
    b = w.body
    middle = b.v[b.tri].mean(axis=1)
    gone = (np.min([np.linalg.norm(middle - np.asarray(q), axis=1) for q in places], axis=0) < radius) & ~b.head[b.tri].any(axis=1)
    b.gone[gone] = True
    print(f'TAKE SCULPT: {int(gone.sum())} triangles', flush=True)


def tuck_legs(w, legs, bands, high, gap=.003, pose='stance'):
    """Tuck the end of finished trouser legs into the wraps: below the wrap tops, and further down inside the sculpted wrap, where they
    came through in teeth. high: only below this height in the bind pose."""
    b = w.body
    own = b.leg[b.tri].min(axis=1) > .5
    low = b.tri[own & ~b.gone & (b.v[b.tri][..., 2].max(axis=1) < high)]
    covers = [g.Skin(b.move(b.v, b.w, pose), low)]
    for name in bands:
        band = w.named(name)[0]
        rows, cols, _ = band.notes['ring']
        q = g.grid_faces(rows, cols, closed=True)
        tri = np.concatenate((q[:, :3], q[:, [0, 2, 3]]))
        v = b.move(band.v[:rows * cols], g.dense(band.w)[:rows * cols], pose)
        if g.dot(b.vertex_normals(v, tri), v - v.mean(axis=0)).sum() < 0.:
            tri = tri[:, ::-1]
        covers.append(g.Skin(v, tri))
    for name in legs:
        leg = w.named(name)[0]
        table = g.dense(leg.w)
        p = b.move(leg.v, table, pose)
        old = p.copy()
        look = np.flatnonzero(leg.v[:, 2] < high + .03)
        middle = np.array([p[look[np.abs(p[look, 2] - z) < .015]].mean(axis=0) for z in p[look, 2]]) * [1., 1., 0.]
        flat = p[look] * [1., 1., 0.] - middle
        far = np.linalg.norm(flat, axis=1)
        way = flat / np.maximum(far, 1e-6)[:, None]
        for skin in covers:
            hit = skin.ray(p[look] + way * .06, -way, .12)[0]
            over = g.dot(p[look] - hit, way) + gap
            inwards = np.where(over > 0., over * g.step(.030, .020, over), 0.)      # what stands out further belongs to another part
            p[look] -= way * np.minimum(inwards, .8 * far)[:, None]
        leg.v = b.unpose(p, table, pose)
        if leg.near is not None and len(leg.near) == len(leg.v):
            leg.near = leg.near + b.unpose(p, table, pose) - b.unpose(old, table, pose)
        much = np.linalg.norm(p - old, axis=1)
        print(f'TUCK LEGS {name}: {int((much > 5e-4).sum())} points, at most {1000. * much.max():.0f} mm', flush=True)


def cuff_takes_in(w, name, coat, along, side, reach=.10, up=.085, gap=.0015, waves=3, pose='stance'):
    """Let a turned linen cuff take in the wide end of the coat sleeve all round. Where the sleeve hangs down one looked into the gap
    between the two, past the ragged edge of the cuff.

    along: what is sewn on the sleeve's end. reach: how far that may stand out. up: metres of the sleeve above the cuff that
    narrow towards it. waves: how round the cuff's edges get.
    """
    b, cuff = w.body, w.named(name)[0]
    rows, cols, _ = cuff.notes['ring']
    table = g.dense(cuff.w)
    p = b.move(cuff.v, table, pose).reshape(rows, cols, 3)
    middle = p.mean(axis=1)
    axis = g.unit(middle[-1] - middle[0])
    first = g.unit(np.cross(axis, (0., 0., 1.)))
    second = np.cross(axis, first)

    def frame(x):
        d = x - middle[0]
        t = d @ axis
        off = np.stack([np.interp(t, (middle - middle[0]) @ axis, (middle - middle[0]) @ k) for k in (first, second)], axis=-1)
        x_, y_ = d @ first - off[..., 0], d @ second - off[..., 1]
        return t, np.hypot(x_, y_), np.arctan2(y_, x_) % (2. * np.pi)

    turn = np.linspace(0., 2. * np.pi, 73)[:-1]
    t, r, a = frame(p)
    even = []
    for k in range(rows):
        order = np.argsort(a[k])
        ring = np.interp(turn, a[k][order], r[k][order], period=2. * np.pi)
        f = np.fft.rfft(ring)
        f[waves + 1:] = 0.
        even.append(np.fft.irfft(f, len(turn)))
    even = np.array(even)
    line = t.mean(axis=1)
    soft = np.stack([np.interp(a[k], turn, even[k], period=2. * np.pi) for k in range(rows)])
    ring = lambda q: .25 * np.roll(q, 1, axis=1) + .5 * q + .25 * np.roll(q, -1, axis=1)
    free = np.maximum(soft + .002, r + .0025)                    # never into the old linen, which it was laid round
    for _ in range(4):
        free = np.maximum(ring(free), free - .002)
        free = np.maximum(free, r + .0025)
    centre = p - (r[..., None] * (np.cos(a)[..., None] * first + np.sin(a)[..., None] * second))
    new = centre + free[..., None] * (np.cos(a)[..., None] * first + np.sin(a)[..., None] * second)
    k = np.clip((rows - .5 - np.arange(rows)) / 1.5, 0., 1.)[:, None, None]   # its end towards the hand stays nearly
    new = g.lerp(p, new + axis * ((line[:, None] - t) * .8)[..., None], k)
    cuff.v = b.unpose(new.reshape(-1, 3), table, pose)
    t, r, a = frame(new)
    wall = np.array([np.interp(turn, a[k][np.argsort(a[k])], r[k][np.argsort(a[k])], period=2. * np.pi) for k in range(rows)])
    line = t.mean(axis=1)
    sewn = [q for q in w.pieces if q.name in along]
    hem = np.concatenate([b.move(q.v, g.dense(q.w), pose) for q in sewn])
    short = np.maximum(line[0] + .012 - frame(hem)[0], 0.)                 # so far the hem has to slip on, to end inside the cuff
    for piece in [w.named(coat)[0], *sewn]:
        table = g.dense(piece.w)
        x = b.move(piece.v, table, pose)
        far = np.linalg.norm(x[:, None] - hem[None], axis=2) if len(x) < 2000 else np.concatenate([np.linalg.norm(q[:, None] - hem[None], axis=2) for q in np.array_split(x, 16)])
        x = x + axis * (short[far.argmin(axis=1)] * g.step(.055, .0, far.min(axis=1)))[:, None]
        t, r, a = frame(x)
        near = (t > line[0] - up) & (t < line[-1] + .02) & (r < .20) & ((table @ b.reach > .5) | (piece in sewn))
        row = np.interp(t, line, np.arange(rows))
        low = np.floor(row).astype(int).clip(0, rows - 2)
        col = a / (2. * np.pi) * len(turn)
        c = col.astype(int) % len(turn)
        at = lambda n: g.lerp(wall[n, c], wall[n, (c + 1) % len(turn)], col - np.floor(col))
        limit = g.lerp(at(low), at(low + 1), row - low) - .003 - gap
        out = np.where(near & (r - limit < reach), np.maximum(r - limit, 0.), 0.) * g.step(line[0] - up, line[0] + .002, t)
        way = g.unit(np.cos(a)[:, None] * first + np.sin(a)[:, None] * second)
        piece.v = b.unpose(x - way * out[:, None], table, pose)
        print(f'CUFF TAKES IN {piece.name}: {int((out > 5e-4).sum())} points, at most {1000. * out.max():.0f} mm', flush=True)


def lay_case(w, group, inward, tilt):
    """Lay the pouch that hangs from a belt tongue on the clothes: `inward` metres towards them at its mouth, and turned by `tilt` degrees
    about it, so that its lower end meets them too. The cords between tongue and pouch follow with the end that holds on to it.
    """
    import strip
    gear = w.ctx.gear
    pick = lambda *names: strip.pick(w.ctx, [f'{group}/{n}' for n in names])
    v = core.vertices(gear)
    sheath, mouth, tongue = pick('Tool sheath'), pick('Reinforced mouth'), pick('Belt tongue')
    case = sheath | mouth | pick('Scissor shank', 'Scissor bow', 'Burnisher handle', 'Haft wire', 'Welt')
    near = lambda p, q: np.linalg.norm(v[p][:, None] - v[q][None], axis=2).min(axis=1)
    stud = pick('Peened stud')
    stud[stud] = near(stud, case) < near(stud, tongue)           # the rivets of pouch and scissors, not the one of the tongue
    case |= stud
    link = pick('Ring lashing', 'Slack thong')
    box = v[sheath] - v[sheath].mean(axis=0)
    out = np.linalg.svd(box, full_matrices=False)[2][2] * [1., 1., 0.]                # its thin side
    out = g.unit(out * np.sign(out @ (v[sheath].mean(axis=0) - v[tongue].mean(axis=0))))
    d, a = v - v[mouth].mean(axis=0), np.radians(tilt)
    off, high = d @ out, d[:, 2]
    move = out * (off * np.cos(a) + high * np.sin(a) - off - inward)[:, None]
    move[:, 2] += high * np.cos(a) - off * np.sin(a) - high
    share = case.astype('d')
    to_case, to_belt = near(link, case), near(link, tongue | pick('Hanger'))
    share[link] = to_belt / np.maximum(to_case + to_belt, 1e-9)
    gear.data.vertices.foreach_set('co', (v + move * share[:, None]).astype('f').ravel())
    gear.data.update()
    print(f'LAY CASE {group}: {int(case.sum())} points, at most {1000. * np.linalg.norm(move[case], axis=1).max():.0f} mm', flush=True)


OWN = {'lay_case': lay_case, 'cuff_takes_in': cuff_takes_in, 'tuck_legs': tuck_legs, 'calm_hem': core.hook(16, 'costume').calm_hem, 'soft_weights': soft_weights, 'take_sculpt': take_sculpt, 'even_weave': even_weave, 'own_sides': own_sides, 'cut_cloth': cut_cloth, 'trim_inside': trim_inside, 'cut_slivers': cut_slivers, 'smooth_rim': smooth_rim, 'lift_over': lift_over,
       'pulled': pulled, 'even_band': even_band, 'clean_collar': clean_collar, 'order': order}
