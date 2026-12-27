"""Dressing steps for cut and draped cloth. Every public function is a "kind" in costume.json."""
import numpy as np

import garment as g
import strip


def remove(w, low, high, cut=None, even=False):
    """Drop the sculpted skirt between two heights, with its lining, and keep the legs below it.

    The kept legs end in a straight line at the cut. even: every point goes up to the line along its steepest edge. Without
    it a nearly level edge may pull a point far out sideways, which shows as a thorn at the top of a boot.
    """
    b = w.body
    z = b.v[:, 2]
    cut = low if cut is None else cut
    trunk = b.arm < .32
    gone = trunk & (z > cut) & (z < high)
    # Pieces that hang below the cut and never reach the shoes belong to the skirt.
    rest = b.tri[~gone[b.tri].any(axis=1)]
    label = strip.islands(len(b.v), rest)
    floor = np.full(label.max() + 1, 9.)
    np.minimum.at(floor, label, z)
    gone |= trunk & (floor[label] > .2) & (z < high)
    b.gone |= gone[b.tri].any(axis=1)
    e = g.edges_of(b.tri)
    e = np.concatenate((e, e[:, ::-1]))
    e = e[~gone[e[:, 0]] & trunk[e[:, 0]] & gone[e[:, 1]] & (z[e[:, 0]] < cut) & (z[e[:, 1]] > cut)]
    if even:
        steep = (z[e[:, 1]] - z[e[:, 0]]) / np.maximum(np.linalg.norm(b.v[e[:, 1]] - b.v[e[:, 0]], axis=1), 1e-9)
        e = e[np.argsort(steep)]                           # the last edge of a point counts
        e = e[np.sort(steep) > .35]
    v = b.v.copy()
    t = (cut - z[e[:, 0]]) / (z[e[:, 1]] - z[e[:, 0]])
    v[e[:, 0]] += (b.v[e[:, 1]] - b.v[e[:, 0]]) * t[:, None]
    b.reshape(v)


def trousers(w, cut, top, colour, tile='Hemp', wide=1., seed=3, over=.002, lap=.02, follow=None, removed=False,
             tuck=.0045, hips=0., rows=.045, step=.022, cols=28, soft=.16, room=None, inner=True):
    """Legs and seat under a coat, down to a cut in the sculpted legs.

    Up to the height `follow` they keep the outline of the old legs. Above that
    they widen into a plain cut. over: how far outside the old legs they lie, and
    lap: how far they run on below the cut. Below the cut only what remove() left counts, so an old
    skirt hem at that height does not make the legs wide. removed=True counts it, as people do whose shape is settled.
    hips: 1 draws the seat in to the waist, as a tied waistband does. A coat over it can then start narrow at the belt.
    rows: distance of the rings in the seat. Long triangles there stretch in a crouch.
    tuck: how far the end lies inside the old leg, so that the join reads as a fold. Two legs of one width would show a
    ragged edge.
    step and cols: distance of the rings below `follow`, and points round a leg. Fine ones keep the sculpted folds.
    soft: how far below the hip joint the pelvis still holds the cloth. A long way stretches the seat less in a crouch.
    room: [low, high, metres], how much the legs draw in from one height to the other below a short coat, which moves
    against them in a stride. inner=False leaves the lining out, for whole trousers whose two ends nobody sees.
    """
    b, m = w.body, w.landmarks()
    size = b.h / 1.88 * wide
    follow = cut if follow is None else follow
    there = ~b.gone | (b.v[b.tri][..., 2].min(axis=1) > cut) | removed
    left_over = np.zeros(len(b.v), bool)
    left_over[b.tri[~b.gone]] = True
    left = b.share('thigh', 'calf', 'foot', 'ball', tail='_l') > b.share('thigh', 'calf', 'foot', 'ball', tail='_r')
    phi = np.linspace(-np.pi, np.pi, cols, endpoint=False)
    high = np.unique(np.r_[np.linspace(cut - lap, follow, max(int((follow - cut + lap) / step), 2) + 1),
                           np.linspace(follow, top, int((top - follow) / rows) + 2)])
    if hips:
        belt = w.trunk(m['waist'] - .02, m['waist'] + .03, rows=4, smooth=3)
        side, front, back = (belt.radius(np.radians(q), .5).mean() + .006 for q in ([-90., 90.], [-8., 8.], [172., 188.]))
        belt_x, belt_y = belt.middle(.5)[0], belt.middle(.5)[1] + (back - front) / 2.
    for s, tail in ((1, '_l'), (-1, '_r')):
        mine = left if s > 0 else ~left
        own = b.faces(mine & (b.v[:, 2] < follow + .03) & (b.arm < .3)) & there
        hip = b.joint('thigh' + tail)
        centre = []
        for z in high[high <= follow + 1e-6]:
            # Some old legs have few points. Look further up and down until there are enough to find the middle.
            for reach in (.012, .018, .027, .04, .06):
                near = b.v[(abs(b.v[:, 2] - z) < reach) & mine & (b.arm < .3) & (left_over | (z > cut + 1e-6) | removed)]
                if len(near) >= 8:
                    break
            centre.append(np.r_[(near[:, :2].min(axis=0) + near[:, :2].max(axis=0)) / 2, z])
        centre = np.array(centre)
        for _ in range(2):
            centre[1:-1] = .25 * centre[:-2] + .5 * centre[1:-1] + .25 * centre[2:]
        chart = g.Chart(b.tree(own), centre[0], centre[0] + (0, 0, np.ptp(centre[:, 2])), (0., -1., 0.), len(centre), cols, reach=.22,
                        centre=centre)
        end = np.array([hip[0] * .97, hip[1] - .004, top])
        p = np.empty((len(high), cols, 3))
        for k, z in enumerate(high):
            a = max(z - follow, 0.) / (top - follow)
            c, wide_x, wide_y = centre[k] if k < len(centre) else g.lerp(centre[-1], end, a), .092 * size, .118 * size
            if hips:
                up = hips * g.step(m['hip'] - .03, top + .03, z)
                edge = g.lerp(abs(c[0] - belt_x) + wide_x, side, up)
                wide_x = max(g.lerp(wide_x, .074 * size, up), edge / 2. + .003)      # both halves meet in the middle
                wide_y = g.lerp(wide_y, min(wide_y, (front + back) / 2.), up)
                c = g.lerp(c, np.array([belt_x + s * (edge - wide_x), belt_y, z]), g.step(0., .15, up))
            oval = 1. / np.sqrt((np.sin(phi) / wide_x) ** 2 + (np.cos(phi) / wide_y) ** 2)
            gap = over if removed else g.lerp(-tuck, over, g.step(cut, cut + .035, z))
            r = g.lerp(chart.r[min(k, len(centre) - 1)] + gap, oval, g.step(0., .75, a)) \
                * (1. + .05 * np.sin(np.pi * a) * np.sin(5 * phi + s))
            if room:                    # not between the legs, where both halves meet
                r = r - room[2] * g.step(room[0], room[1], z) * (1. - np.clip(-s * np.sin(phi), 0., 1.))
            p[k] = c + r[:, None] * (np.cos(phi)[:, None] * chart.front + np.sin(phi)[:, None] * chart.side)
        piece = g.ring_sheet(f'Trouser leg{tail}', tile, p, g.paint(p, colour, seed + s), thick=.0022, inner=inner)
        z = p.reshape(-1, 3)[:, 2]
        plain = np.zeros((len(z), len(b.names)))
        k = g.step(m['hip'] + .03, m['hip'] - soft, z)
        knee = g.step(m['knee'] + .10, m['knee'] - .12, z) * k
        plain[:, b.col['pelvis']], plain[:, b.col['thigh' + tail]], plain[:, b.col['calf' + tail]] = 1. - k, k - knee, knee
        t = g.lerp(b.tree(own).weigh(p.reshape(-1, 3)), plain, g.step(follow - .02, follow + .08, z)[:, None])
        g.spread_ring(piece, t)
        w.add(piece)
        g.wear_layer(b, p, t, closed=True)


def slim_legs(w, low, high, much, body=False, inner=0., front=1., sides='lr'):
    """Draw finished trouser legs in under clothes that were draped over them at full width, so that a leg in a stride has room.

    low, high: heights between which this grows to `much` metres. inner: how much of it also between the legs, where both halves meet. front: how much of it
    in front, where a shorter panel may show the leg. sides: 'l' or 'r' for one leg, where the hems differ. body: the
    sculpted legs above `low` go along, where the trousers end higher than the coat.
    """
    b, skin = w.body, w.body.v.copy()
    for side in sides:
        tail, sign = '_' + side, 1. if side == 'l' else -1.
        piece = w.named('Trouser leg' + tail)[0]
        rows, cols, _ = piece.notes['ring']
        middle = piece.near[:rows * cols].reshape(rows, cols, 3).mean(axis=1)
        middle = middle[np.argsort(middle[:, 2])]
        leg = (b.share('thigh', 'calf', tail=tail) > .5) & (b.v[:, 2] > low - .02) & (b.v[:, 2] < middle[0, 2] - .01)
        if body and leg.any():              # below the trousers the leg has a middle of its own
            at = np.arange(b.v[leg, 2].min() + .01, middle[0, 2] - .01, .02)
            own = [b.v[leg & (abs(b.v[:, 2] - z) < .014)] for z in at]
            own = [(q.min(axis=0) + q.max(axis=0)) / 2. for q in own if len(q) > 5]
            middle = np.concatenate([own, middle]) if own else middle

        def inward(p):
            out = p[:, :2] - np.stack([np.interp(p[:, 2], middle[:, 2], middle[:, k]) for k in (0, 1)], axis=1)
            far = np.maximum(np.linalg.norm(out, axis=1), 1e-6)
            out = out / far[:, None]
            move = much * g.step(low, high, p[:, 2]) * (1. - (1. - inner) * np.clip(-sign * out[:, 0], 0., 1.)) * g.lerp(front, 1., g.step(-.3, .3, out[:, 1]))
            return np.c_[-out * np.minimum(move, .6 * far)[:, None], np.zeros(len(p))]

        move = inward(piece.near)
        piece.v, piece.near = piece.v + move, piece.near + move
        if body:
            mine = np.flatnonzero((b.share('thigh', 'calf', tail=tail) > .5) & (b.v[:, 2] > low) & (b.v[:, 2] < middle[-1, 2]))
            skin[mine] += inward(b.v[mine])
    if body:
        b.reshape(skin)
    print(f'SLIM LEGS by {1000. * much:.0f} mm above {high:.2f}', flush=True)


def own_leg(w, sides, shift=.155, rise=None):
    """Let each half of an open coat follow its own leg. The slit opens in a stride, and no leg comes through beside it.

    sides: {panel: 'l' or 'r'}. Borders and frays of a panel go along. shift: how far past the middle of the body the own
    leg reaches, metres. How the cloth bends at the knee stays as it is. rise: [top, bottom], heights between which the belt
    gives the cloth over to the leg. Over the seat it has to grow longer in a squat, and over a short height it stretches.
    """
    b = w.body
    mid = (b.joint('thigh_l')[0] + b.joint('thigh_r')[0]) / 2.
    for name, side in sides.items():
        w.named(name)
        for piece in w.pieces:
            if not piece.name.startswith(name):
                continue
            t = g.dense(piece.w)
            own = g.step(-.055 - shift, .055 - shift, (piece.v[:, 0] - mid) * (1. if side == 'l' else -1.))
            for part in ('thigh_', 'calf_'):
                both = t[:, b.col[part + 'l']] + t[:, b.col[part + 'r']]
                for tail in 'lr':
                    t[:, b.col[part + tail]] = both * (own if tail == side else 1. - own)
            if rise:
                legs = [b.col[part + tail] for part in ('thigh_', 'calf_') for tail in 'lr']
                has = t[:, legs].sum(axis=1)
                keep = np.minimum(1., g.step(rise[0], rise[1], piece.v[:, 2]) / np.maximum(has, 1e-6))
                t[:, legs] *= keep[:, None]
                t[:, b.col['pelvis']] += has * (1. - keep)
            piece.w = t
        print(f'OWN LEG {name}: {side}', flush=True)


def open_slit(w, pairs, high=.98, low=.88, gap=.002):
    """Give two overlapping halves one straight slit: edge to edge below the seat, overlapped at the belt.

    Further down each half follows its own leg, and what overlaps there would have to change its order with every step.
    pairs: [upper half, lower half] by name. The edge of the upper one is seen from the belt to the hem and becomes one plumb line.
    The lower one covers the gap at the belt and draws back to that line between the heights high and low, metres.
    gap: what stays open between the edges.
    """
    for upper, lower in pairs:
        line = None
        for name in (upper, lower) * 3:                          # folds make the way along the cloth longer than it looks
            piece = w.named(name)[0]
            rows, cols, ring = piece.notes['grid']
            size = rows * cols
            p = ((piece.v[:size] + piece.v[size:2 * size]) / 2.).reshape(rows, cols, 3)
            # The edge at the slit is the column that comes nearest to the middle of the body.
            end = 0 if abs(p[:, 0, 0]).mean() < abs(p[:, -1, 0]).mean() else -1
            mine = p[:, end]
            if line is None:
                line = np.median(mine[mine[:, 2] > high, 0])
            side = np.sign(p[:, cols // 2, 0].mean())                  # 1 for the left half
            soft = g.step(high + .06, high, mine[:, 2]) if name == upper else g.step(high, low, mine[:, 2])
            back = ((line + side * gap / 2. - mine[:, 0]) * side) * soft
            run = np.concatenate((np.zeros((rows, 1)), np.cumsum(np.linalg.norm(np.diff(p, axis=1), axis=2), axis=1)), axis=1)
            share = np.clip(back / run[:, -1], 0., .3)[:, None]
            x = run / run[:, -1:]
            to = x * (1. - share) + (share if end == 0 else 0.)
            face = np.r_[np.arange(size), np.arange(size), ring]

            def drawn(a):
                """A row of points or weights, taken at the new places along it."""
                a = a.reshape(rows, cols, -1)
                return np.stack([np.stack([np.interp(to[r], x[r], a[r, :, q]) for q in range(a.shape[2])], axis=1) for r in range(rows)])

            # Both faces are drawn along on their own. With the old thickness on the new place they would change sides in a fold.
            both = [piece.v[k * size:(k + 1) * size] for k in (0, 1)]
            move = np.concatenate([(drawn(q) - q.reshape(rows, cols, 3)).reshape(-1, 3) for q in both] + [(drawn(p) - p).reshape(-1, 3)[ring]])
            table = g.dense(piece.w)
            piece.w = drawn(table[:size]).reshape(size, -1)[face]
            piece.v = piece.v + move
            if piece.near is not None:
                piece.near = piece.near + move
            print(f'OPEN SLIT {name}: its edge goes back by at most {1000. * back.max():.0f} mm to x {line:.3f}', flush=True)


def open_slit_torn(w, pairs, **rules):
    """open_slit(), and then every fringe of these panels moves with the last row of its panel, point by point."""
    names = [n for pair in pairs for n in pair]

    def hem(name):
        piece = w.named(name)[0]
        rows, cols, _ = piece.notes['grid']
        last = np.arange((rows - 1) * cols, rows * cols)
        return piece.v[last].copy(), g.dense(piece.w)[last]

    before = {n: hem(n)[0] for n in names}
    open_slit(w, pairs, **rules)
    for piece in w.pieces:
        name = piece.name[:-5]
        if not piece.name.endswith(' fray') or name not in before:
            continue
        now, table = hem(name)
        cols, own = len(now), len(piece.v) // 3
        pick = np.unique(np.r_[np.arange(0, cols, round((cols - 1) / (own - 1))), cols - 1])
        move = np.tile((now - before[name])[pick], (3, 1))
        piece.v, piece.w = piece.v + move, np.tile(table[pick], (3, 1))
        if piece.near is not None:
            piece.near = piece.near + move
        print(f'OPEN SLIT TORN {piece.name}: its threads go by at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)


def vent(w, name, high=.88, low=.74, gap=.007, aside=0., behind=None, fold=None, near=.12, soft=None, pose='stance'):
    """Open a panel that is one piece along a thread in its middle, from the seat to the hem, so that each half can follow its leg.

    The cloth hangs as it was draped, only the slit is new, with closed edges. Borders of the panel are opened along the same
    thread. high: where the slit begins. Between there and low each half goes over to its own leg, metres. gap: between the edges,
    wide enough that a border belongs to its own half. aside: how far the slit lies beside the middle, towards the left, so that one
    does not look through the slits in front and behind at once.

    behind: True or False for a skirt that goes all round, which side is opened. fold: [depth at the hem, and the metres below `high`
    where it starts and has its full depth] of a fold of the same cloth between the edges, turned inwards. One sees no leg through it,
    and nothing is tied to the wrong half, because the change from leg to leg runs evenly through the fold and `near` metres of
    cloth on both sides of it. In this pose the slit is closed. Of two layers the inner one needs the deeper fold. Rig's chain has to
    leave these weights alone ("ease": 0 for that side). soft: metres above and below the knee over which cloth behind it changes from
    the thigh to the shin. It hangs far from the joint and tears in a squat if that way is short.
    """
    b = w.body
    rows, cols, _ = w.named(name)[0].notes['grid']
    grid = w.named(name)[0].v[:rows * cols].reshape(rows, cols, 3)
    centre = (b.joint('thigh_l')[0] + b.joint('thigh_r')[0]) / 2.
    under = grid[:, :, 2].mean(axis=1) < high
    far = np.abs(grid[under][:, 2:cols - 2, 0].mean(axis=0) - centre - aside)
    if behind is not None:
        y = grid[under][:, 2:cols - 2, 1].mean(axis=0)
        far = np.where((y > y.mean()) == behind, far, np.inf)
    m = 2 + int(far.argmin())
    line = grid[np.argsort(grid[:, m, 2])]                               # its rows from the hem up, to measure from the thread
    mid_y = line[..., 1].mean(axis=1) if behind is not None else w.spine(line[:, m, 2])[:, 1]
    for piece in w.pieces:
        if not piece.name.startswith(name) or piece.notes.get('grid', (0, 0))[1] != cols:
            continue
        deep, _, ring = piece.notes['grid']
        size, count = deep * cols, len(piece.v)
        of = np.r_[np.arange(size), np.arange(size), ring]
        row, col = of // cols, of % cols
        top = max(int(np.argmax(piece.v[:size].reshape(deep, cols, 3)[:, m, 2] < high)) - 1, 0)
        start = top if piece.v[m, 2] >= high else -1                     # a border below the seat is opened all through
        twin = np.flatnonzero((col == m) & (row > start))
        copy = np.arange(count)
        copy[twin] = count + np.arange(len(twin))
        faces = np.asarray(piece.faces).copy()
        known = np.where(faces < 0, faces[:, :1], faces)
        after = (col[known] >= m).all(axis=1) & (col[known] > m).any(axis=1)
        point = np.zeros((count, 2))
        point[known.ravel()] = np.asarray(piece.uv).reshape(-1, 2)
        faces[after] = np.where(faces[after] < 0, -1, copy[known[after]])
        more = [np.r_[a, a[twin]] for a in (piece.v, piece.dye, g.dense(piece.w), point, col)]
        v, dye, table, point, col = more
        half = np.zeros(len(v), int)                                     # 0 before the thread, 1 after it
        half[:count] = col[:count] > m
        half[count:] = 1
        folded = fold is not None and piece.name == name
        if 'inside' in piece.notes and not folded:                       # the two new edges are closed
            r = np.arange(max(start, 0), deep - 1)
            a, c = r * cols + m, (r + 1) * cols + m
            for k, take in enumerate((np.arange(count), copy)):
                strip = np.stack((take[a], take[c], take[size + c], take[size + a]), axis=1)
                q = v[strip]
                out = np.cross(q[:, 1] - q[:, 0], q[:, 3] - q[:, 0])
                way = grid[:, m + 1].mean(axis=0) - grid[:, m - 1].mean(axis=0)
                wrong = g.dot(out, np.broadcast_to(way * (1. if k == 0 else -1.), out.shape)) < 0.
                strip[wrong] = strip[wrong][:, ::-1]
                faces = np.concatenate((faces, strip))
        left = v[half == 0, 0].mean() > v[half == 1, 0].mean()
        own = np.where((half == 0) == left, 0, 1)                        # 0 the left leg, 1 the right one
        before = table.copy()
        if fold is not None:
            _through_fold(b, w, table, v, own, line[:, m], line[:, m, 2], mid_y, high, behind, fold, near, soft)
        share = g.step(high, low, v[:, 2])
        for part in ('thigh_', 'calf_') if fold is None else ():
            legs = [b.col[part + tail] for tail in 'lr']
            over = table[np.arange(len(v)), np.asarray(legs)[1 - own]] * share
            table[np.arange(len(v)), np.asarray(legs)[1 - own]] -= over
            table[np.arange(len(v)), np.asarray(legs)[own]] += over
        edge = np.r_[twin, np.arange(count, len(v))]
        shift = np.zeros((len(v), 3))
        shift[edge, 0] = np.where(own[edge] == 0, 1., -1.) * gap / 2. * g.step(high, high - .04, v[edge, 2])
        if fold is not None:                                             # in the pose it hangs as before, with its new weights
            shift = b.unpose(b.move(v, before, pose) + shift, table, pose) - v
        if piece.near is not None:
            piece.near = np.r_[piece.near, piece.near[twin]] + shift
        piece.v, piece.faces, piece.dye, piece.w = v + shift, faces, dye, table
        known = np.where(faces < 0, faces[:, :1], faces)
        piece.uv = point[known]
        if folded:
            _fold(b, w, piece, m, copy, start, point, high, fold, gap, pose)
        print(f'VENT {piece.name}: thread {m} of {cols}, row {start + 1} to {deep}, {len(twin)} points twice', flush=True)


def _through_fold(b, w, table, v, own, thread, up, mid_y, high, behind, fold, near, soft):
    """The weights of vent() with a fold: from leg to leg evenly along the cloth. Changes `table`. own: 0 for the left half."""
    z = v[:, 2]
    back = v[:, 1] - np.interp(z, up, mid_y)
    if soft is not None:
        knee = w.landmarks()['knee']
        shin = g.step(knee + soft[0], knee - soft[1], z)
        much = g.step(-.03, .10, back)
        for tail in '_l', '_r':
            one, two = b.col['thigh' + tail], b.col['calf' + tail]
            both = table[:, one] + table[:, two]
            now = table[:, two] / np.maximum(both, 1e-9)
            now = g.lerp(now, shin, much)
            table[:, one], table[:, two] = both * (1. - now), both * now
    deep = fold[0] * g.step(fold[1], fold[2], high - z)
    far = np.abs(v[:, 0] - np.interp(z, up, thread[:, 0]))
    mine = .5 + .5 * np.clip((deep + far) / (near + deep), 0., 1.)
    here = g.step(high + .06, high, z) * (1. if behind is None else (back > 0.) == behind) * (far < near)
    rows = np.arange(len(v))
    for part in ('thigh_', 'calf_'):
        legs = np.asarray([b.col[part + tail] for tail in 'lr'])
        a, c = table[rows, legs[own]], table[rows, legs[1 - own]]
        both = a + c
        table[rows, legs[own]], table[rows, legs[1 - own]] = g.lerp(a, both * mine, here), g.lerp(c, both * (1. - mine), here)


def _fold(b, w, piece, m, copy, start, point, high, fold, gap, pose, count=6, thin=.0006):
    """The cloth between the two edges of a slit, turned inwards. More columns of the same piece, so nothing can come apart.

    Its two sides lie almost on each other: which one is the outer depends on the leg in front. With the thickness of the cloth they
    would change places in every other step, and one would see through along the edge.
    """
    rows, cols, _ = piece.notes['grid']
    size, first = rows * cols, max(start, 0)
    r = np.arange(first, rows)
    one = r * cols + m
    two = copy[one]
    x = b.move(piece.v, piece.w, pose)
    middle = lambda k: (x[k] + x[k + size]) / 2.
    other = np.where(two < size, two + size, copy[one + size])
    seam = (middle(one) + (x[two] + x[other]) / 2.) / 2.
    along = g.unit(middle(one + 1) - middle(one - 1))
    inward = g.unit((w.spine(seam[:, 2]) - seam) * [1., 1., 0.])
    deep = np.maximum(fold[0] * g.step(fold[1], fold[2], high - piece.v[one, 2]), .004)[:, None]
    way = np.linspace(0., 1., count + 1)[1:] * deep                      # metres from the edge into the fold
    way = np.concatenate((np.minimum(.004, way[:, :1] / 2.), way), axis=1)
    count, side = count + 1, np.repeat((-1., 1.), count + 1)
    d = np.concatenate((way, way[:, ::-1]), axis=1)
    long = 2. * deep + gap                                               # the turn at the bottom is as wide as the slit
    run = np.concatenate((way, long - way[:, ::-1]), axis=1) / long      # 0 at the one edge, 1 at the other
    p = seam[:, None] + along[:, None] * (side * gap / 2.)[None, :, None] + inward[:, None] * d[..., None]
    base, table = len(piece.v), g.lerp(piece.w[one][:, None], piece.w[two][:, None], run[..., None]).reshape(-1, piece.w.shape[1])
    shade = 1. - .08 * np.r_[1., 1., 1., 0.] * (d / deep)[..., None]
    dye = ((piece.dye[one] + piece.dye[two]) / 2.)[:, None] * shade
    out = along[:, None] * side[None, :, None] * thin / 2.
    outer, inner = (b.unpose((p + q).reshape(-1, 3), table, pose) for q in (-out, out))
    k, many = np.arange(len(r) * 2 * count).reshape(len(r), -1), len(r) * 2 * count
    face = np.concatenate((one[:, None], base + k, two[:, None]), axis=1)
    back = np.concatenate((one[:, None] + size, base + many + k, other[:, None]), axis=1)
    quads = lambda q: np.stack((q[:-1, :-1], q[:-1, 1:], q[1:, 1:], q[1:, :-1]), axis=-1).reshape(-1, 4)
    turned = piece.faces[0, 1] != 1                                      # the way round of the sheet's own faces
    weft = g.unit(point[one] - point[one - 1])
    at = np.pad(run, ((0, 0), (1, 1)), constant_values=(0., 1.))[..., None] * long[..., None] * weft[:, None] + point[one][:, None]
    corner = at.reshape(-1, 2)
    grid = np.arange(at.shape[0] * at.shape[1]).reshape(at.shape[:2])
    turn = lambda q, yes: q[:, [0, 3, 2, 1]] if yes else q
    piece.faces = np.concatenate((piece.faces, turn(quads(face), turned), turn(quads(back), not turned)))
    piece.uv = np.concatenate((piece.uv, corner[turn(quads(grid), turned)], corner[turn(quads(grid), not turned)]))
    piece.v, piece.w = np.concatenate((piece.v, outer, inner)), np.concatenate((piece.w, table, table))
    piece.dye = np.concatenate((piece.dye, dye.reshape(-1, 4), dye.reshape(-1, 4)))
    if piece.near is not None:
        piece.near = np.concatenate((piece.near, outer, inner))
    print(f'FOLD {piece.name}: {1000. * fold[0]:.0f} mm deep behind the slit, {2 * many} points', flush=True)


def soft_knee(w, names, wide=.40):
    """Let long panels go over from thigh to shin slowly, or they stretch behind the knee in a squat. wide: over how many metres."""
    b = w.body
    knee = (b.joint('calf_l')[2] + b.joint('calf_r')[2]) / 2.
    for piece in w.pieces:
        if not piece.name.startswith(tuple(names)):
            continue
        t = g.dense(piece.w)
        share = g.step(knee + .4 * wide, knee - .6 * wide, piece.v[:, 2])
        for tail in 'lr':
            thigh, calf = b.col['thigh_' + tail], b.col['calf_' + tail]
            both = t[:, thigh] + t[:, calf]
            t[:, thigh], t[:, calf] = both * (1. - share), both * share
        piece.w = t
        print(f'SOFT KNEE {piece.name}: over {100. * wide:.0f} cm round z {knee:.2f}', flush=True)


def set_back(w, side, low, high, much, sharp=(-.15, .6)):
    """Set the front of a trouser leg back, where an apron hides it. Seen from the side and from behind the leg keeps its shape.

    low, high: heights between which this grows to `much` metres. sharp: from where to where round the leg, 1 is straight ahead.
    """
    piece = w.named('Trouser leg_' + side)[0]
    rows, cols, _ = piece.notes['ring']
    middle = piece.near[:rows * cols].reshape(rows, cols, 3).mean(axis=1)
    middle = middle[np.argsort(middle[:, 2])]

    def back(p):
        out = p[:, :2] - np.stack([np.interp(p[:, 2], middle[:, 2], middle[:, k]) for k in (0, 1)], axis=1)
        ahead = -out[:, 1] / np.maximum(np.linalg.norm(out, axis=1), 1e-6)              # -Y is the front
        return np.c_[np.zeros(len(p)), much * g.step(low, high, p[:, 2]) * g.step(*sharp, ahead), np.zeros(len(p))]

    move = back(piece.near)
    piece.v, piece.near = piece.v + move, piece.near + move
    print(f'SET BACK {piece.name}: by {1000. * np.linalg.norm(move, axis=1).max():.0f} mm in front', flush=True)


def keep_here(w, places, radius):
    """Leave the body where one looks in beside an open collar. The build takes away what lies deep under a garment, and there the
    cut would be seen. places: [x, y, z] in the bind pose. radius: metres round each of them.
    """
    b, usual = w.body, w.body.conceal
    middle = b.v[b.tri].mean(axis=1)
    mine = np.min([np.linalg.norm(middle - np.asarray(q), axis=1) for q in places], axis=0) < radius

    def conceal(*a, **k):
        there = ~b.gone & mine
        usual(*a, **k)
        back = there & b.gone
        b.gone[back] = False
        print(f'KEEP HERE: {int(back.sum())} triangles stay', flush=True)

    b.conceal = conceal


def sink(w, places, radius, deep):
    """Let the body lie a little deeper beside an open collar. The old sculpted clothing touches the lining there, and what comes
    through a garment is taken away later, which would leave a hole. places: [x, y, z] in the bind pose. deep: metres, fades out to `radius`.
    """
    b = w.body
    far = np.min([np.linalg.norm(b.v - np.asarray(q), axis=1) for q in places], axis=0)
    k = deep * g.step(radius, .6 * radius, far)
    b.reshape(b.v - b.n * k[:, None])
    print(f'SINK: {int((k > 0.).sum())} points by at most {1000. * k.max():.1f} mm', flush=True)


def clear_neck(w, low, high, radius=.075, turn=(0., 360.), bare=True):
    """Take away an old collar, hood or scarf that stands off the neck and would show behind a new one.

    low and high: heights between which it goes. radius: how far from the neck's own axis it must stand. turn: only between
    these angles, in degrees from the front. Face and head stay as they are, and so does all that the skin mask calls skin.
    bare=False: that goes, too. Only for pale tips of cloth that stand farther out than any neck.
    """
    import costume_neck
    b = w.body
    c = b.joint('neck_01')
    axis = g.unit(b.joint('head') - c)
    d = b.v - c
    off = np.linalg.norm(d - (d @ axis)[:, None] * axis, axis=1)
    angle = np.degrees(np.arctan2(d[:, 0], -d[:, 1])) % 360.
    out = (off > radius) & (b.v[:, 2] > low) & (b.v[:, 2] < high) & (b.arm < .3) & ~b.head & (angle >= turn[0]) & (angle <= turn[1])
    gone = out[b.tri].all(axis=1) & ~b.face & ~b.gone
    skin = bare & (costume_neck.bare_points(w.ctx, len(b.v))[b.tri] > .5).all(axis=1)
    b.gone |= gone & ~skin
    print(f'CLEAR NECK {(gone & ~skin).sum()} triangles, {(gone & skin).sum()} of bare skin stay', flush=True)


def gore(w, name, side, low, high, colour, turn=(52., 124.), tile='Hemp', under=.0015, spacing=.013, seed=99, **look):
    """A piece of an under coat below the armpit, where a fitted coat leaves a gap that shows when the arm goes out.

    It lies on the body, a little below the coat, so it is seen only through the gap. Nothing else is fitted over it, and
    no other piece changes. low and high: its heights. turn: from where to where it runs, in degrees from the front.
    """
    b, sign = w.body, 1. if side == 'l' else -1.
    whole = b.tree(b.faces(b.arm < .6))
    z = np.linspace(low - .02, high + .02, 24)
    centre = w.spine(z)
    # The rays start close to the flank, inside the arm that hangs beside it.
    chart = g.Chart(whole, (*centre[0, :2], z[0]), (*centre[0, :2], z[-1]), (0., -1., 0.), len(z), 120, reach=.25, smooth=3, centre=centre)
    rows = max(int(round((high - low) / spacing)), 4) + 1
    at = np.linspace(high, low, rows)
    mean = chart.radius(np.radians(np.linspace(*turn, 9)) * sign, chart.at((low + high) / 2.)).mean()
    ang = np.radians(np.linspace(*turn, max(int(round(np.radians(turn[1] - turn[0]) * mean / spacing)), 4) + 1)) * sign
    p = chart.point(ang[None], chart.at(at)[:, None], under)
    u = np.tile(g.lengths(np.swapaxes(p, 0, 1)).mean(axis=1), (rows, 1))
    v = np.tile((high - at)[:, None], (1, len(ang)))
    arms = b.reach > 0.

    def weigh(q):
        # In front it moves like the coat. From the flank to the back it stays with the trunk, as the armour there does.
        t = g.soften(whole.weigh(q.reshape(-1, 3)).reshape(*q.shape[:2], -1), 2)
        d = q - w.spine(q[..., 2].ravel()).reshape(q.shape)
        hold = g.step(75., 112., abs(np.degrees(np.arctan2(d[..., 0], -d[..., 1]))))[..., None]
        t[..., b.col['spine_04']] += (t[..., arms] * hold).sum(axis=-1)
        t[..., arms] *= 1. - hold
        return t

    w.finish(name, tile, p, u, v, colour, seed, thick=.0016, hem=.0, weigh=weigh, away=w.spine((low + high) / 2.), keep=False, **look)


def crop(w, name, above):
    """Take out the upper part of a piece that a longer garment hides in every pose, such as thighs in a closed skirt.

    A leg swings further than cloth that two legs share, and would come through it in a long stride. Put this after the
    garment that hides it, so that the garment is still cut over the whole leg. The open rim that stays is on purpose.
    name: the piece, or a list of pieces. above: height in metres from which it goes.
    """
    for piece in w.named(name):
        ids = np.where(piece.faces < 0, piece.faces[:, :1], piece.faces)
        gone = (piece.v[:, 2] > above)[ids].any(axis=1)
        piece.faces, piece.uv = piece.faces[~gone], piece.uv[~gone]
        print(f'CROP {piece.name}: {gone.sum()} hidden faces', flush=True)


def _form(w, low, high):
    """A dress form round the hips and legs with all they wear. Cloth hangs from it as from a stand."""
    return w.trunk(low, high, rows=36, smooth=2).skirt()


def _lean(form, ang, top, long, r0, margin=.006):
    """Least outward lean that carries a panel over the form."""
    z = np.linspace(top - .08, top - long, 14)
    need = np.max([np.arctan2(form.radius(ang, form.at(h)) + margin - r0, top - h) for h in z], axis=0)
    need = np.maximum(need, 0.)
    for _ in range(3):
        need = np.maximum(need, np.convolve(np.r_[need[:1], need, need[-1:]], (.25, .5, .25), 'valid'))
    return need


def _long_folds(x, y, count, seed):
    """Folds that begin at the belt and open to the hem: 0 in the beds, about 1 on the ridges. x across, y down, 0 to 1."""
    count = max(int(round(count)), 1)
    drift = .10 * g.noise(np.c_[x * count * .5, np.full(len(x), 3.)], 1., seed)
    phase = 2. * np.pi * (count * (x[None] + drift[None]) + .22 * y[:, None] ** 2 * np.sin(5. * x + seed)[None]) + 1.9 * seed
    height = .75 + .25 * g.noise(np.c_[x * count * .7, np.full(len(x), 7.)], 1., seed + 1)
    ridge = (.5 + .5 * np.sin(phase)) ** 1.25
    return ridge * height[None] * (.22 + .78 * g.step(0., .85, y))[:, None] * g.step(0., .05, y)[:, None]


def _column(middle, form, ang, out, r0, top, s, lean, margin=.008, most=.7):
    """A panel that lies on the hips and falls straight from the widest place. s: metres along the cloth."""
    r, z = [r0], np.full(len(ang), float(top))
    for step in np.diff(s):
        near = form.radius(ang, form.at(z - step)) + margin
        go = np.clip(np.maximum(near - r[-1], lean * step), -.3 * step, most * step)
        r.append(r[-1] + go)
        z = z - np.sqrt(step ** 2 - go ** 2)
    r = np.array(r)
    for _ in range(3):
        r[1:-1] = np.maximum(r[1:-1], .25 * r[:-2] + .5 * r[1:-1] + .25 * r[2:])
    fall = np.r_[np.zeros((1, len(ang))), np.cumsum(np.sqrt(np.maximum(np.diff(s)[:, None] ** 2 - np.diff(r, axis=0) ** 2, 1e-8)), axis=0)]
    p = middle + out[None] * r[..., None]
    p[..., 2] = top - fall
    return p


def coat(w, panels, top, colour, length, tile='Hemp', spacing=.026, seed=11, flare=1., over=.004, frames=70, bend=.7,
         mass=.34, folds=.075, step_out=.005, start=0., wave=.018, tucks=0., hold=1., crease=None, hang=0., fall=None, split=None, **look):
    """Split coat panels that hang from the belt. panels: [from, to, length factor, name] in degrees.
    A fifth value is the layer, 0 lies below 1.

    flare: more or less width towards the hem, one value or one for each panel. Neighbours may overlap: every second panel lies over the ones beside it.
    start leaves out the first metres below the belt where another layer covers them.
    tucks: depth of the folds that the belt presses into the cloth. They open below it. hold: how fully the panel follows
    the thighs. A little less than 1 lets a stiff apron sink onto the lap in a crouch. crease: see leg_weights().
    hang: 0 cuts a panel as a straight cone that clears the hips, 1 lets it follow the hips and then drop straight, as
    stiff quilting does. fall: soft cloth that hangs by its weight, narrow at the belt and widest at the hem, in a few
    long folds. The value is how much it widens per metre below the hips. folds and wave are then the distance and
    the depth of the folds at the hem. Wants trousers with hips=1 beneath. split: [degrees, metres below the belt]
    cuts the edges at the wearer's sides back from there on, so that the coat opens to the hip.
    """
    b = w.body
    chart = w.trunk(top - .03, top + .03, rows=6, smooth=3)
    at = chart.at(top)
    deep = top - length * max(q[2] for q in panels) - .10
    level = [p[4] if len(p) > 4 else n % 2 for n, p in enumerate(panels)]
    for n in sorted(range(len(panels)), key=lambda k: level[k]):
        a0, a1, scale, *name = panels[n]
        wide = flare[n] if isinstance(flare, (list, tuple)) else flare
        long = length * scale
        a0, a1 = np.radians(a0), np.radians(a1)
        rows = int(round(long / spacing)) + 1
        s = np.linspace(0., long, rows)
        r_top = chart.radius(np.linspace(a0, a1, 9), at).mean()
        hem = r_top + (long * (.12 + .10 * wide) if fall is None else .06 + long * fall)
        cols = int(round((a1 - a0) * (.45 * r_top + .55 * hem) / spacing)) + 1
        x = np.linspace(0., 1., cols)
        ang = g.lerp(a0, a1, x)
        r0 = chart.radius(ang, at) + over + step_out * level[n]
        out = chart.direction(ang)
        base = np.c_[(chart.middle(at) + out * r0[:, None])[:, :2], np.full(cols, top)]
        form = _form(w, deep, top + .02)
        lean = _lean(form, ang, top, long, r0) + .05 * wide
        d = out * np.sin(lean)[:, None] - np.array([0., 0., 1.]) * np.cos(lean)[:, None]
        p = base[None] + s[:, None, None] * d[None]
        if hang:
            p = g.lerp(p, _column(chart.middle(at), form, ang, out, r0, top, s, .05 * wide), hang)
        if fall is not None:
            p = _column(chart.middle(at), form, ang, out, r0, top, s, fall, .006, .55)
            p += out[None] * wave * _long_folds(x, s / long, (a1 - a0) * hem / folds, seed + n)[..., None]
        # Extra width falls into folds: a wave that opens towards the hem.
        waves = max(2, round((a1 - a0) * r_top / folds))
        swing = np.sin(2 * np.pi * waves * x + 1.7 * n + 1.3 * g.noise(np.c_[x * 5., np.full(cols, n)], 1., seed))
        # They only go outwards, so a panel never starts inside the one it lies on.
        if fall is None:
            p += out[None] * wave * (g.step(0., .55 * long, s)[:, None] * (1. + swing[None]))[..., None]
        if split:
            # Only an edge near the side opens. Those in front and behind stay closed.
            cut = [split[0] / np.degrees(a1 - a0) * (abs(abs(np.sin(a)) - 1.) < .25) for a in (a0, a1)]
            open_ = g.step(split[1], split[1] + .25, s)[:, None]
            at_x = x[None] * (1. - open_ * (cut[0] + cut[1])) + open_ * cut[0]
            p = np.stack([np.stack([np.interp(q, x, row[:, k]) for k in range(3)], axis=1) for q, row in zip(at_x, p)])
        if tucks:
            ridge = _gathers(x, max(3, round((a1 - a0) * r_top / .045)), seed + n)
            open_ = g.lerp(.18, 1., g.step(.03, .085, s)) * g.lerp(1., .3, g.step(.10, .36, s))
            p += out[None] * (tucks * open_[:, None] * ridge[None])[..., None]
        pins = np.zeros((rows, cols))
        pins[0] = 1.
        q = g.drape(p, pins, [form.mesh()], f'{w.p.i:02d}_coat{seed}_{n}', frames=frames, bend=bend, mass=mass)
        # Nothing below comes through. Under the belt the panel keeps its line, or a ledge would show there.
        q = g.lerp(q, _over(q, b.outer('trunk'), .004, 4), g.step(.0, .07, s)[:, None, None])
        u = np.tile(g.lengths(np.swapaxes(p, 0, 1)).mean(axis=1), (rows, 1))
        v = np.tile(s[:, None], (1, cols))
        # What the layer above always covers need not be built.
        k = min(int(start / spacing), rows - 4)
        w.finish(name[0] if name else f'Coat panel {n + 1}', tile, q[k:], u[k:], v[k:], colour, seed + n,
                 weigh=lambda points: w.leg_weights(points, hold, crease), **look)


def _dummy(w, pose, gap=.03, ease=.004, voxel=.011):
    """A closed form of the person with all they wear, in a pose. Cloth can lie on it anywhere."""
    worn = w.body.outer()
    return g.closing(w.body.move(worn.v, worn.w, pose), worn.tri, gap, ease, voxel)


def _no_shelf(p, way, steep=.12):
    """Let cloth fall on from its widest place. Below a ridge it may not turn in again: it would face the ground, and at noon
    such a place looks like a hole. way: the level direction in which each thread runs down. steep: metres outwards per metre down.
    """
    n = _soft(g.normals(p), 12)
    n = n * np.where(np.mean(g.dot(n, np.broadcast_to(way, p.shape))) < 0., -1., 1.) * [1., 1., 0.]
    out = g.unit(n + .5 * way)
    for _ in range(3):
        step = np.diff(p, axis=0)
        short = steep * np.maximum(-step[..., 2], 0.) - g.dot(step, out[1:])
        push = np.zeros(p.shape[:2])
        for k in range(1, len(p)):
            push[k] = np.maximum(push[k - 1] + short[k - 1], 0.)
        # Neighbours give way together, so that no new crease appears beside the place.
        even = np.pad(push, ((0, 0), (3, 3)), 'edge')
        for _ in range(3):
            even[:, 1:-1] = np.maximum(even[:, 1:-1], .25 * even[:, :-2] + .5 * even[:, 1:-1] + .25 * even[:, 2:])
        p = p + out * even[:, 3:-3, None]
    return p


def _soft(p, passes, hold=1):
    """Even out a grid. The first `hold` rows and the borders keep their place."""
    for _ in range(passes):
        q = p.copy()
        q[hold:-1] = .25 * p[hold - 1:-2] + .5 * p[hold:-1] + .25 * p[hold + 1:]
        q[hold:, 1:-1] = .25 * q[hold:, :-2] + .5 * q[hold:, 1:-1] + .25 * q[hold:, 2:]
        p = q
    return p


def _over(p, skin, lift, passes=8, spread=3, reach=.03):
    """Lift a grid over what lies under it. A corner below raises a soft dome, not a tent."""
    for _ in range(passes):
        d = g.lie(p, skin, lift, 1, reach) - p
        for _ in range(spread):
            q = np.pad(d, ((1, 1), (1, 1), (0, 0)), 'edge')
            q = .25 * q[:-2] + .5 * q[1:-1] + .25 * q[2:]
            d = .25 * q[:, :-2] + .5 * q[:, 1:-1] + .25 * q[:, 2:]
        p = p + d
    return p


def _iron(p, form, passes=30):
    """Smooth the places where a grid folds back over itself."""
    p = p.copy()
    rows, cols = p.shape[:2]
    face = form.nearest(p.reshape(-1, 3))[1].reshape(p.shape)
    for _ in range(passes):
        a, b = p[:-1, 1:] - p[:-1, :-1], p[1:, :-1] - p[:-1, :-1]
        flat = g.dot(g.unit(np.cross(b, a)), face[:-1, :-1])
        flat = flat * np.sign(flat.mean())
        bad = np.zeros((rows, cols))
        for i in (0, 1):
            for j in (0, 1):
                bad[i:rows - 1 + i, j:cols - 1 + j] = np.maximum(bad[i:rows - 1 + i, j:cols - 1 + j], flat < .2)
        if not bad.any():
            break
        pad = np.pad(bad, 2)
        near = np.max([pad[2 + i:rows + 2 + i, 2 + j:cols + 2 + j] for i in (-1, 0, 1) for j in (-1, 0, 1)], axis=0)
        near[0] = 0.
        p += near[..., None] * (_soft(p, 1) - p)
    return p


def _from_shoulders(b, table):
    """Weights of cloth that hangs from the shoulders. Its lowest part touches forearms and hips, but does not move with them."""
    table = np.array(table, 'd')
    for k, name in enumerate(b.names):
        side = name[-2:]
        if side in ('_l', '_r') and not name.startswith(('clavicle', 'upperarm', 'thigh', 'calf', 'foot', 'ball')):
            goal = 'upperarm' + side
        elif name.startswith(('pelvis', 'thigh', 'calf', 'foot', 'ball')):
            goal = 'spine_01'
        else:
            continue
        table[:, b.col[goal]] += table[:, k]
        table[:, k] = 0.
    return table


def _settled(w, name, tile, q, u, v, colour, seed, skin, soften, pose, away, tight=False, extra=None, loose=False, **look):
    """Finish a grid that was draped in a pose, then carry it back to the bind pose with its own weights."""
    b = w.body
    store = {}

    def weigh(points):
        shape = points.shape[:2]
        table = skin.weigh(points.reshape(-1, 3))
        table = _from_shoulders(b, table) if loose else table
        store['w'] = g.dense(g.soften(table.reshape(*shape, -1), soften).reshape(
            shape[0] * shape[1], -1))
        return store['w']

    before = len(w.pieces)
    p, _, _, t = w.finish(name, tile, q, u, v, colour, seed, weigh=weigh, away=away, keep=False, **look)
    if extra:
        extra(t, p)
    for piece in w.pieces[before:]:
        table = g.dense(piece.w)
        piece.v = b.unpose(piece.v, table, pose)
        if piece.near is not None and len(piece.near) == len(piece.v):      # slip() and settle() measure the cloth by it
            piece.near = b.unpose(piece.near, table, pose)
    rest = b.unpose(p.reshape(-1, 3), store['w'], pose).reshape(p.shape)
    g.wear_layer(b, rest, store['w'], tight)
    return rest


def _gathers(x, turns, seed):
    """Soft uneven folds along an edge: 0 in the valleys, 1 on the ridges."""
    phase = 2 * np.pi * turns * x + 1.6 * g.noise(np.c_[x * turns * .45, np.zeros(len(x))], 1., seed)
    size = .72 + .28 * g.noise(np.c_[x * turns * .6, np.ones(len(x))], 1., seed + 1)
    return (.5 + .5 * np.sin(phase)) * size


def mantle(w, name, top, lengths, fan, colour, tile='Hemp', spacing=.022, seed=31, frames=70, bend=.18, mass=.55,
           soften=30, off=.006, pose='idle', gathers=11, full=(.016, .055), roll=.013, roll_colour=None, ties=(.10, .08),
           bunch=0., calm=.6, creases=0., fall=False, **look):
    """A short cape cut in one piece, gathered on a line over the shoulder and draped with the arms down.

    top: way points of the held edge from front to back. lengths: hang at even steps
    along that edge. fan: directions of its two ends in degrees from the front.
    gathers and full: number of folds, and their depth at the held edge and at the hem.
    bunch: 0 spreads the cloth evenly along the held edge, 1 packs most of it at the front end, where it is
    knotted. calm: 0 keeps every fold of the drape, 1 irons the small ones. creases: depth of the sharp folds that
    run out from the held edge.
    roll: radius of the rolled edge, 0 for none. ties: lengths of the two lace ends that
    knot each end of the roll. loose=True: it follows shoulders and upper arms only. A long mantle needs that, because its
    corners touch the hands. pose: where it is draped, 'stance' for the final one. fall=True: see _no_shelf().
    """
    b = w.body
    worn = b.outer()
    line = g.taut([w.spot(q) for q in top], worn, off, spacing * .55, 60)
    line = b.move(line, g.dense(worn.weigh(line)), pose)
    # The cloth spans the hollow between arm and chest, so it lies on a form that bridges it.
    body, tri = _dummy(w, pose, .08)
    form = g.Skin(body, tri)
    line = _soft(g.clear(line, form, off, .1, 4)[None], 0)[0]
    if bunch:
        run = g.lengths(line)
        at = np.linspace(0., 1., int(len(line) * (1. + .5 * bunch))) ** (1. + bunch)
        line = np.stack([np.interp(at * run[-1], run, line[:, k]) for k in range(3)], axis=1)
    cols = len(line)
    x = np.linspace(0., 1., cols)
    long = np.interp(x, np.linspace(0., 1., len(lengths)), lengths)
    turn = np.radians(g.lerp(fan[0], fan[1], x))
    way = np.stack((np.sin(turn), -np.cos(turn), np.zeros(cols)), axis=1)
    rows = int(round(long.max() / spacing)) + 1
    # Cut the cloth on the form itself: every thread runs on over it and turns down where it can.
    p, d = [line], way
    for _ in range(rows - 1):
        near = form.nearest(p[-1])[1]
        lead = way * .25 + d * .6 - np.array([0., 0., .35])
        d = g.unit(lead - near * np.minimum(g.dot(lead, near), 0.)[:, None])
        p.append(g.clear(p[-1] + d * (long / (rows - 1))[:, None], form, off, .08, 2))
    p = np.array(p)
    for _ in range(4):
        p[1:] = g.clear(_soft(p, 3)[1:].reshape(-1, 3), form, off, .08, 1).reshape(rows - 1, cols, 3)
    out = _soft(g.normals(p), 6)
    out *= np.where(np.mean(g.dot(out, form.nearest(p.reshape(-1, 3))[1].reshape(p.shape))) < 0., -1., 1.)
    y = np.linspace(0., 1., rows)[:, None]
    ridge = _gathers(x, gathers, seed)
    p = p + g.unit(out) * (g.lerp(full[0], full[1], g.step(0., .8, y)) * ridge)[..., None]
    pins = np.zeros((rows, cols))
    pins[0] = 1.
    q = g.drape(p, pins, [(body, tri)], f'{w.p.i:02d}_mantle{seed}', frames=frames, bend=bend, mass=mass, self_gap=.003,
                friction=8., gap=.003)
    q = _iron(g.lerp(q, _soft(q, 1), calm), form)
    if creases:
        # Pulled cloth folds sharply near the knot. The folds run together and die out towards the hem.
        n = g.normals(q)
        n = n * np.where(np.mean(g.dot(n, form.nearest(q.reshape(-1, 3))[1].reshape(q.shape))) < 0., -1., 1.)
        drift = x + .035 * y * np.sin(9. * x + seed)
        fold = np.array([_gathers(row, gathers * 1.7, seed + 7) for row in np.broadcast_to(drift, (rows, cols))])
        deep = g.step(0., .10, y) * g.lerp(1., .35, g.step(.35, 1., y)) * (.55 + .45 * g.noise(np.c_[x * 5., x * 0.], 1., seed + 8))[None]
        q = q + n * (creases * deep * (fold ** 1.6 - .25))[..., None]
    # The held edge tucks in under the roll. Nothing worn below comes through.
    for k, a in enumerate((1., .6, .25)):
        co, n, _, _ = form.nearest(q[k])
        q[k] = g.lerp(q[k], co + n * (.002 + .5 * full[0] * ridge * min(k, 1))[:, None], a)
    skin = g.Skin(b.move(worn.v, worn.w, pose), worn.tri, worn.w)
    # A corner of the armour below lifts the cloth softly and does not pitch a tent.
    q = _iron(_over(g.lerp(q, _soft(q, 1), min(1., calm * 1.67)), skin, .007), form)
    q = _no_shelf(q, way) if fall else q
    q = g.lie(q, skin, .003, 1, .03)
    u = np.tile(g.lengths(np.swapaxes(p, 0, 1))[:, rows // 2], (rows, 1))
    edge = (lambda t, grid: _rolled_edge(w, name, tile, q[0], form, t[0], g.lengths(grid[0]), roll, roll_colour or colour, seed, ties)) if roll else None
    return _settled(w, name, tile, q, u, y * long[None], colour, seed, skin, soften, pose, line.mean(axis=0) - (0., 0., .12),
                    extra=edge, **look)


def _rolled_edge(w, name, tile, edge, under, table, at_table, radius, colour, seed, ties):
    """The thick rolled and twisted edge that a cape hangs from, laced shut at both ends."""
    import costume_ties
    run = g.lengths(edge)
    m = int(run[-1] / .014)
    at = np.linspace(0., run[-1], m)
    take = lambda a, s: np.stack([np.interp(at, s, a[:, k]) for k in range(a.shape[1])], axis=1)
    path, t = take(edge, run), take(np.asarray(table), at_table)
    for _ in range(12):
        path[1:-1] = .25 * path[:-2] + .5 * path[1:-1] + .25 * path[2:]
    path = g.clear(path, under, radius * .95, .06, 3)
    for _ in range(2):
        path[1:-1] = .25 * path[:-2] + .5 * path[1:-1] + .25 * path[2:]
    end = np.minimum(np.arange(m), np.arange(m)[::-1]) * .014
    size = radius * g.lerp(.62, 1., g.step(.0, .05, end)) * (1. + .10 * g.noise(np.c_[at, at * 0.], .05, seed))
    creased = lambda a: 1. + .13 * np.cos(3. * a) + .05 * np.cos(5. * a + 1.)
    piece = g.tube(f'{name} rolled edge', tile, path, size, colour, 12, seed=seed, wear=.3, kind='cloth', profile=creased, twist=16.)
    piece.w = np.concatenate((np.repeat(t, 12, axis=0), t[:1], t[-1:]))
    w.add(piece)
    for k, inner in ((0, 2), (-1, -3)):
        if not ties:
            break
        way = g.unit(path[k] - path[inner])
        n = under.nearest(path[k][None])[1][0]
        n = g.unit(n - way * g.dot(n, way))
        costume_ties.thong(w, f'{name} tie', path[inner] + n * radius * .7, n, way, t[k], '2A2019', .0030, .012, ties, seed + inner)


def _fan(w, skin, name, drop, base, open_at, shape, lift, spacing, wide, inner=None, pose='bind'):
    """Rays that run out over the shoulders from the foot of the neck. Returns their points and length factors.

    inner: radius of the neck hole when the surface has one.
    """
    b = w.body
    c = b.joint('neck_01')
    if pose != 'bind':
        c = b.move(c[None], np.eye(len(b.names))[[b.col['neck_01']]], pose)[0]
    c = c + (0., 0., base)
    a0, a1 = np.radians(open_at)
    cols = int(round((a1 - a0) * (.09 + .7 * drop) / wide)) + 1
    ang = np.linspace(a0, a1, cols)
    way = np.stack((np.sin(ang), -np.cos(ang), np.zeros(cols)), axis=1)
    hit, n = skin.ray(np.repeat(c[None], cols, axis=0), way, .3) if inner is None else skin.nearest(c + way * inner)[:2]
    lost = np.isnan(hit).any(axis=1)
    if lost.mean() > .5:
        raise ValueError(f'{name} finds no neck at {c[2]:.3f} m')
    if lost.any():
        # A ray may slip out between the neck and a collar. Take the surface as far out as its neighbours.
        far = np.interp(ang[lost], ang[~lost], np.linalg.norm(hit[~lost] - c, axis=1))
        hit[lost], n[lost] = skin.nearest(c + way[lost] * far[:, None])[:2]
    n *= np.where(g.dot(n, way) < 0., -1., 1.)[:, None]
    rows = int(round(drop / spacing)) + 1
    far = np.interp(np.degrees(ang), *np.array(shape).T) if len(shape) else np.ones(cols)
    p = [hit + n * lift]
    d = way.copy()
    for _ in range(rows - 1):
        near = skin.nearest(p[-1])[1]
        lead = way * .35 + d * .65 - np.array([0., 0., .25])
        d = g.unit(lead - near * g.dot(lead, near)[:, None])
        q = p[-1] + d * (spacing * far)[:, None]
        p.append(g.clear(q, skin, lift, .06, 2))
    p = np.array(p)
    for _ in range(6):
        q = p.copy()
        q[1:-1] = .25 * p[:-2] + .5 * p[1:-1] + .25 * p[2:]
        q[:, 1:-1] = .25 * q[:, :-2] + .5 * q[:, 1:-1] + .25 * q[:, 2:]
        p = g.clear(q.reshape(-1, 3), skin, lift, .06, 1).reshape(p.shape)
    return p, far


def yoke(w, name, drop=.12, base=0., open_at=(35., 325.), colour='35291F', tile='Leather', lift=.004, shape=(),
         seed=51, spacing=.018, wide=.022, zone='all', sag=40, stiff=3., inner=None, pose='idle', **look):
    """A collar piece of heavy hide that runs out over the shoulders from the foot of the neck.

    base: height of its inner edge above the neck joint. open_at: where it starts and
    ends, in degrees from the front. shape: [degrees, depth factor] rows. sag: frames
    in which the hide settles with the arms down, stiff: its resistance to bending. Without sag it is
    fitted flat, also with the arms down. inner: starts this far from the neck's axis, for a pad on one shoulder.
    """
    b = w.body
    skin = b.outer(zone)
    away = b.joint('neck_01') + (0., 0., base - .15)
    # The hide is laid over the shoulders with the arms down, and then sinks a little. The wide span closes the neck,
    # or the inner edge would slide down into it.
    body, tri = _dummy(w, pose, .09, lift * .5)
    form = g.Skin(body, tri)
    skin = g.Skin(b.move(skin.v, skin.w, pose), skin.tri, skin.w)
    p, _ = _fan(w, form, name, drop, base, open_at, shape, .005 if sag else lift, spacing, wide, inner, pose)
    if sag:
        pins = np.zeros(p.shape[:2])
        pins[:2] = 1.
        p = g.drape(p, pins, [(body, tri)], f'{w.p.i:02d}_yoke{seed}', frames=sag, bend=stiff, mass=1.2, friction=25., gap=.002)
        p = _iron(_soft(p, 2), form)
        # Finer than the solver needs, because this edge stands in the outline of the shoulders.
        r, c = (np.linspace(0., k - 1., round(1.6 * k)) for k in p.shape[:2])
        p = g.resample(p, r, c)
    p = _iron(g.lie(_soft(_over(p, skin, lift), 1 if sag else 3), skin, lift * .6, 1, .03), form)
    rows, cols = p.shape[:2]
    u = np.tile(g.lengths(np.swapaxes(p, 0, 1)).mean(axis=1), (rows, 1))
    v = np.tile(np.linspace(0., drop, rows)[:, None], (1, cols))
    return _settled(w, name, tile, p, u, v, colour, seed, skin, 26, pose, away, **look)


def straw_cape(w, name, on, drop=.42, base=0., open_at=(14., 346.), shape=(), layers=3, colour='8A7448', dark='4A3E28',
               long=.20, wide=.085, lift=.006, puff=.026, inner=.085, seed=121, bind='6A5836', span=.07, pose='idle'):
    """A rain cape of real fibres: rows of straw bundles that hang from under a bound neck, each over the one below.

    on: the name of a plain shell beneath, which hides the body and closes the gaps.
    drop: how far the lowest tips reach from the neck, changed by shape [degrees, factor].
    layers: number of rows. Each row starts in the shade of the one above and stands off at its tips, so the rows show.
    long and wide: one bundle in metres. puff: how far the tips stand off. inner: radius of the bound neck.
    span: half the width of a hollow the straw bridges. It is laid in the pose, with the arms down, as it hangs when worn.
    """
    # The straw flows over the shell and on over the clothes below it.
    w.body.conceal()
    w.body.trees.clear()
    b = w.body
    before = len(w.pieces)
    skin = b.outer()
    skin = g.Skin(b.move(skin.v, skin.w, pose), skin.tri, skin.w)
    form = g.Skin(*_dummy(w, pose, span, .002, .010))
    p, far = _fan(w, form, name, drop, base, open_at, shape, lift, .02, .02, inner, pose)
    rows, cols = p.shape[:2]
    n = g.normals(p)
    if np.mean(g.dot(n, p - (b.joint('neck_01') - (0., 0., .15)))) < 0.:
        n = -n
    table = skin.weigh(p.reshape(-1, 3))
    table = _from_shoulders(b, table)
    table = g.soften(table.reshape(rows, cols, -1), 24)
    across = np.linalg.norm(np.diff(p, axis=1), axis=2)
    rng = np.random.default_rng(seed)

    def take(grid, r, c):
        r, c = np.clip(r, 0., rows - 1.001), np.clip(c, 0., cols - 1.001)
        i, j = r.astype(int), c.astype(int)
        x, y = (r - i)[:, None], (c - j)[:, None]
        return (grid[i, j] * (1 - y) + grid[i, j + 1] * y) * (1 - x) + (grid[i + 1, j] * (1 - y) + grid[i + 1, j + 1] * y) * x

    verts, faces, uvs, dyes, weights = [], [], [], [], []
    m, k = 5, 3                                              # points down and across one bundle
    f = g.grid_faces(m, k)
    starts = np.linspace(max(drop - long, .02), .0, layers)     # the lowest row first, the neck row on top
    for layer, start in enumerate(starts):
        row = start / drop * (rows - 1)
        run = np.r_[0., np.cumsum(across[int(row)])]
        for turn in range(2):                                 # two sheets, the lower one darker and set between
            count = max(int(round(run[-1] / (wide * .52))), 4)
            middle = (np.arange(count) + .5 * turn + .25 + rng.uniform(-.18, .18, count)) / count * run[-1]
            for at in middle:
                size, length = wide * rng.uniform(.85, 1.2), long * rng.uniform(.82, 1.12)
                y = np.linspace(0., 1., m)
                r = row + y * length / drop * (rows - 1) / 1. + rng.uniform(-.4, .4)
                slant = rng.uniform(-.10, .10) * length
                x = np.linspace(-.5, .5, k)
                q = np.empty((m, k, 3))
                t = np.empty((m, k, table.shape[2]))
                for j in range(k):
                    c = np.interp(at + slant * y, run, np.arange(cols))
                    scale = np.interp(c, np.arange(cols - 1) + .5, across[int(row)])
                    here = np.array([across[min(int(a), rows - 1), min(int(b), cols - 2)] for a, b in zip(r, c)])
                    # One width for the whole bundle. Where the rays run together it would spread over all of them.
                    c = c + x[j] * size / max(here.mean(), .5 * scale.mean())
                    over = np.maximum(r - (rows - 1), 0.) * drop / (rows - 1)      # tips past the last row fall free
                    normal = g.unit(take(n, r, c))
                    lay = lift * .5 + .0035 * layer + .003 * (1 - turn) + puff * y ** 1.6 * (.6 + .5 * rng.random())
                    q[:, j] = take(p, r, c) + normal * lay[:, None]
                    fall = g.unit(p[-1] - p[-2])[np.clip(c.astype(int), 0, cols - 1)]
                    q[:, j] += fall * over[:, None]
                    t[:, j] = take(table, r, c)
                base_at = sum(len(a) for a in verts)
                verts.append(q.reshape(-1, 3))
                faces.append(f + base_at)
                lane = rng.integers(0, 8 if turn == 0 else 5) * .125
                mirror = rng.random() < .5
                u = np.tile(lane + .125 * (np.linspace(1., 0., k) if mirror else np.linspace(0., 1., k)), (m, 1))
                uvs.append(np.stack((u, np.tile((1. - .985 * y)[:, None], (1, k))), axis=-1).reshape(-1, 2)[f])
                tone = g.lerp(g.linear(dark), g.linear(colour), np.clip(rng.normal(.75 - .4 * turn, .16), .1, 1.1))
                shade = g.lerp(.30 if layer < layers - 1 else .75, 1.12, g.step(.15, .8, np.repeat(y, k)))[:, None]
                dyes.append(np.c_[tone[None] * shade, np.zeros(m * k)])
                weights.append(np.repeat(t.mean(axis=1), k, axis=0))
    piece = g.Piece(name, 'Straw', np.concatenate(verts), np.concatenate(faces), np.concatenate(uvs), np.concatenate(dyes),
                    np.concatenate(weights), kind='straw')
    w.add(piece)
    # Twisted straw rope that binds the roots at the neck.
    import costume_ties
    ring = take(p, np.full(cols, .3), np.arange(cols, dtype='d')) + n[0] * .014
    for a, r in ((0., .0085), (.017, .0065)):
        path = ring + g.unit(p[1] - p[0]) * a
        rope = g.tube(f'{name} binding', 'Rope', path, r, bind, 7, seed=seed, kind='cord')
        rope.w = np.concatenate((np.repeat(table[0], 7, axis=0), table[0][:1], table[0][-1:]))
        w.add(rope)
    front = (ring[0] + ring[-1]) / 2.
    costume_ties.thong(w, f'{name} tie', front + (0., -.006, -.004), np.array([0., -1., 0.]), np.array([0., 0., 1.]),
                       (table[0][0] + table[0][-1]) / 2., bind, .0038, .015, (.13, .10), seed, 'Rope')
    for piece in w.pieces[before:]:
        piece.v = b.unpose(piece.v, g.dense(piece.w), pose)
    # What the hair stage left of the first pass's fibres is the straw of the old cape.
    if w.ctx.fibres is not None:
        import bpy
        print(f'OLD STRAW {len(w.ctx.fibres.data.polygons)} faces of the first pass taken off', flush=True)
        bpy.data.objects.remove(w.ctx.fibres, do_unlink=True)
        w.ctx.fibres = None
    # What is put on later lies on the straw, which gives way by half.
    top, flat = p + n * (lift + .5 * puff), g.dense(table.reshape(rows * cols, -1))
    g.wear_layer(b, b.unpose(top.reshape(-1, 3), flat, pose).reshape(p.shape), flat)


def trim_straw(w, name, pose='stance', gap=.003, rows=5, cols=3):
    """Shorten the straw bundles that would run through a forearm or a hand in a pose. They keep their tips and end before it."""
    b, piece = w.body, w.named(name)[0]
    table = g.dense(piece.w)
    p, t = b.move(piece.v, table, pose).reshape(-1, rows, cols, 3), table.reshape(-1, rows, cols, table.shape[1])
    arm = b.share('lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky') > .5
    skin = b.tree(b.faces(arm) & ~b.gone, pose)
    at = np.linspace(0., rows - 1., 4 * rows + 1)
    low = np.minimum(at.astype(int), rows - 2)
    k = (at - low)[None, :, None, None]
    d = skin.nearest((p[:, low] * (1. - k) + p[:, low + 1] * k).reshape(-1, 3))[3].reshape(len(p), len(at), cols).min(axis=2)
    hit = (d < gap) & (d > -.06)
    end = np.where(hit.any(axis=1), at[hit.argmax(axis=1)] - .25, rows - 1.)
    short = np.flatnonzero(end < rows - 1.)
    for i in short:
        to = np.linspace(0., max(end[i], .02), rows)
        a = np.minimum(to.astype(int), rows - 2)
        x = (to - a)[:, None, None]
        p[i], t[i] = p[i, a] * (1. - x) + p[i, a + 1] * x, t[i, a] * (1. - x) + t[i, a + 1] * x
    flat = t.reshape(len(piece.v), -1)
    move = np.repeat(np.isin(np.arange(len(p)), short), rows * cols)
    piece.v[move], piece.w[move] = b.unpose(p.reshape(-1, 3), flat, pose)[move], flat[move]
    bare = np.isin(piece.faces[:, 0] // (rows * cols), np.flatnonzero(end < .5))
    piece.faces, piece.uv = piece.faces[~bare], piece.uv[~bare]
    print(f'TRIM STRAW {name}: {len(short)} of {len(p)} bundles shortened before the arm, {(end < .5).sum()} of them taken out', flush=True)


# One knife pleat at the waist: across the pleat (1 is the next one) and out from its bed, along the cloth.
KNIFE = np.array([(.02, 1.), (.27, .97), (.62, .80), (1.04, .34), (.88, .06), (.70, .0), (.92, .70)])


def _gusset(b, p, dye, table, deep, near, pose='stance', count=6, gap=.0015, begin=.04, full=.70):
    """Give a closed skirt room for a long stride: a slit in the middle of front and back, with a fold of cloth behind it.

    The fold points inwards between the legs, so at rest only a fine line shows. In a stride it opens. Without it, cloth
    that follows one leg on the left and the other on the right either tears in the middle or lets a leg through.
    deep: depth of the fold at the hem. near: on both sides of the middle, the metres of cloth over which the change
    from one leg to the other is spread, evenly along the cloth and through the fold. begin and full: metres below the
    belt where the fold starts and has its full depth. The slit is closed in the given pose, where the skirt looks as it
    would without it.
    """
    rows, cols = p.shape[:2]
    dye, table = dye.reshape(rows, cols, 4), np.asarray(table, 'd').reshape(rows, cols, -1)
    carry = lambda way, points, weights: way(points.reshape(-1, 3), weights.reshape(-1, weights.shape[-1]), pose).reshape(points.shape)
    rest = p
    p = carry(b.move, p, table)
    axis = p.mean(axis=1)
    x, y = rest[..., 0].mean(axis=0), (rest - rest.mean(axis=1)[:, None])[..., 1].mean(axis=0)
    middle = (b.joint('thigh_l')[0] + b.joint('thigh_r')[0]) / 2.
    cuts = [next(k for k in range(cols) if (y[k] < 0.) == front and (x[k] - middle) * (x[(k + 1) % cols] - middle) <= 0.
                 and abs(x[k] - middle) < .03) for front in (True, False)]
    depth = np.r_[np.linspace(0., 1., count), np.linspace(1., 0., count)]
    side = np.repeat((-1., 1.), count)
    out, place, flat = [[], [], []], {}, []
    for k in range(cols):
        for a, q in zip(out, (p, dye, table)):
            a.append(q[:, k])
        flat.append(rest[:, k, 0])
        if k in cuts:
            place[k] = len(out[0])
            j = (k + 1) % cols
            seam = (p[:, k] + p[:, j]) / 2.
            along, inward = g.unit(p[:, j] - p[:, k]), g.unit((axis - seam) * [1., 1., 0.])
            size = deep * g.step(begin, full, rest[0, k, 2] - rest[:, k, 2])
            for d, s in zip(depth, side):
                out[0].append(seam + along * (s * gap / 2.) + inward * (d * size)[:, None])
                out[1].append((dye[:, k] + dye[:, j]) / 2. * [*(g.lerp(1., .92, d),) * 3, 1.])
                out[2].append((table[:, k] + table[:, j]) / 2.)
                flat.append((rest[:, k, 0] + rest[:, j, 0]) / 2. + s * gap / 2.)
    p, dye, table = (np.stack(a, axis=1) for a in out)
    flat = np.stack(flat, axis=1)                          # where a point lies between the legs, at rest
    pairs = [(b.col[n + '_l'], b.col[n + '_r']) for n in ('thigh', 'calf')]
    for start in place.values():
        pick = np.arange(start - 15, start + 2 * count + 15) % p.shape[1]
        run = g.lengths(np.swapaxes(p[:, pick], 0, 1)).T
        for r in range(rows):
            across = flat[r, pick] - middle
            inside = np.flatnonzero(abs(across) <= near)
            share = np.clip((run[r] - run[r, inside[0]]) / (run[r, inside[-1]] - run[r, inside[0]]), 0., 1.)
            share = share if across[-1] > across[0] else 1. - share
            for a, c in pairs:
                both = table[r, pick, a] + table[r, pick, c]
                table[r, pick, a], table[r, pick, c] = both * share, both * (1. - share)
    return carry(b.unpose, p, table), dye.reshape(-1, 4), table.reshape(-1, table.shape[2])


def pleats(w, name, top, length, colour, tile='Linen', count=26, flat=(-17., 17.), back=(163., 197.), depth=.016,
           flare=.10, rows=28, seed=81, thick=.0018, over=.004, lining=None, sway=(.012, .018), wear=.45, dirt=None,
           fade=None, hold=1., tight=False, opens=(.12, .80), folds=(9, .018), hem=.012, soil=.16, fray=None, gusset=None):
    """A wrapped skirt with knife pleats down the sides and a plain panel in front and at the back.

    The pleats lie flat at the waist, open on the way down and end in soft uneven folds.
    opens: where a pleat starts to open and where it is open, as shares of the length.
    folds: how many large folds run round the hem, and their depth. sway: how far the
    hem swings to the wearer's left and back. hem: how uneven its length is. soil: the
    height that dust reaches. fray: settings of fringe() for a worn edge. gusset: see _gusset(), room for a long stride.
    """
    b = w.body
    chart = w.trunk(top - .03, top + .03, rows=6, smooth=3)
    form = _form(w, top - length - .05, top + .02)
    # One line round the waist: plain panels, and seven stations for every pleat.
    turn, out, plain, place = [], [], [], []
    rng = np.random.default_rng(seed)
    sides = [(flat[1], back[0], 1), (back[1], 360. + flat[0], -1)]
    knife = np.clip(KNIFE, 0., None)
    along = np.r_[0., np.cumsum(np.hypot(np.diff(knife[:, 0]) * .034, np.diff(knife[:, 1]) * depth))]
    along = along / (along[-1] + np.hypot(1.02 - knife[-1, 0], .3) * .034)
    for k, (a, c, way) in enumerate(sides):
        start = flat[0] if k == 0 else back[0]
        turn += [*np.linspace(start, a, 8)[:-1]]
        place += [*np.linspace(start, a, 8)[:-1]]
        out += [.55] * 7
        plain += [1.] * 7
        n = count // 2
        size = 1. + rng.uniform(-.16, .16, n)
        edge = a + (c - a) * np.r_[0., np.cumsum(size) / size.sum()]
        for x, gap in zip(edge, np.diff(edge)):
            shape, at = (knife, along) if way > 0 else (np.c_[1. - knife[::-1, 0], knife[::-1, 1]], 1. - along[::-1])
            turn += [*(x + shape[:, 0] * gap)]
            place += [*(x + at * gap)]
            out += [*shape[:, 1]]
            plain += [0.] * len(shape)
    ang, open_ang, out, plain = np.radians(turn), np.radians(place), np.array(out), np.array(plain)
    cols = len(ang)
    # Rows stand closer towards the hem, where dust, splashes and wear need points to sit on.
    s = np.r_[np.linspace(0., length - .34, rows - 18, endpoint=False), np.linspace(length - .34, length - .10, 11, endpoint=False),
              np.linspace(length - .10, length, 7)]
    r0 = chart.radius(ang, chart.at(top)) + over
    ring = np.stack((np.cos(open_ang), np.sin(open_ang)), axis=1)
    # Large folds: round backs and narrow valleys, whose width and depth wander round the hem.
    phase = folds[0] * open_ang + 1.5 * g.noise(ring * 1.3, 1., seed + 2)
    big = np.abs(np.sin(phase / 2.)) ** .75 * (.72 + .42 * g.noise(ring * 1.7, 1., seed + 3))
    own = .5 + .5 * np.sin(2.5 * phase + 2. * g.noise(ring * 3., 1., seed + 4))
    late = .10 * g.noise(ring * 2.4, 1., seed + 5)
    drop = 1. + hem / length * (1.4 * g.noise(ring * 2., 1., seed + 6) + .6 * g.noise(ring * 9., 1., seed + 7))
    p = np.empty((rows, cols, 3))
    c0 = chart.middle(chart.at(top))
    # It follows hips and legs, not a straight cone from the widest place.
    for k, a in enumerate(s):
        t = a / length
        loose = g.step(opens[0], opens[1], t + late)
        turned = g.lerp(ang, open_ang, loose)
        z = top - a * g.lerp(1., drop, g.step(.5, 1., t))
        near = form.radius(turned, form.at(z)) + .004 if a > .03 else 0.
        r = np.maximum(r0 + a * flare * (.35 + .65 * t), near)
        pressed = depth * g.lerp(.45, 1., g.step(0., .25, t)) * out
        soft = folds[1] * t ** 1.2 * (big - .35) + .30 * depth * own * (1. - .6 * plain)
        way = chart.direction(turned)
        swing = np.array([sway[0], sway[1]]) * t ** 1.7
        p[k] = np.c_[c0[:2] + way[:, :2] * (r + g.lerp(pressed, soft, loose))[:, None] + swing, z]
    noisy = g.noise(ring * 3.4, 1., seed + 8)
    # Road dust: broken, highest at the back, thickest on the ridges, with a few splashes above it.
    level = np.maximum(soil * (.60 + .55 * noisy - .30 * ring[:, 0]), .028)
    up = length - s[:, None]
    ragged = .055 * g.fbm(p, .050, seed + 9, 3)
    # Dust brushes off in the valleys. What stays runs down the ridges in uneven streaks.
    ridge = np.clip(big, 0., 1.)[None] ** 1.6
    round_hem = g.lengths(p[-1])
    streak = lambda wide, tall, k: g.noise(np.stack(np.broadcast_arrays(round_hem[None] / wide, s[:, None] / tall), axis=-1), 1., seed + k)
    stain = g.step(level[None], level[None] * .5, up + ragged) * np.clip(.50 + .55 * streak(.024, .060, 10), .05, 1.) * g.lerp(.25, 1., ridge)
    splash = .42 * g.step(.05, .75, streak(.017, .045, 13)) * g.step(3. * soil, .5 * soil, up + ragged) * ridge
    stain = np.maximum(stain, splash)
    dye = g.paint(p, colour, seed, dirt=dirt, dirt_at=np.ravel(.85 * stain) if dirt else 0., fade=fade,
                  fade_at=np.ravel(.5 * g.step(.1, .9, s / length)[:, None] * np.clip(.4 + big, 0., 1.)))
    # The ridges are rubbed thin where the hem brushes steps and stones.
    dye[:, 3] = np.ravel(.45 * g.step(-.1, .7, streak(.020, .035, 12)) * g.step(soil * .5, .0, up + ragged) * ridge)
    # Cloth between two pressed folds lies in shadow until the pleat opens.
    loose = g.step(opens[0], opens[1], s / length)[:, None]
    dye[:, :3] *= np.ravel(g.lerp(g.lerp(.45, 1., np.clip(out * 1.4, 0., 1.))[None], g.lerp(.58, 1.06, np.clip(big, 0., 1.))[None], loose))[:, None]
    t = w.leg_weights(p, hold)
    g.wear_layer(b, p, t, tight, closed=True)
    worn = p
    if gusset:
        p, dye, t = _gusset(b, p, dye, t, *gusset)
        cols = p.shape[1]
    # ring_sheet measures the cloth itself, so the weave runs into the folds.
    piece = g.ring_sheet(name, tile, p, dye, thick, wear=wear, hem=.0009,
                         lining=None if lining is None else g.paint(p, lining, seed + 1))
    w.add(g.spread_ring(piece, t))
    w.dusted = w.dusted or bool(dirt)
    if fray:
        import costume
        wrap = np.r_[np.arange(cols), 0]
        q = p[:, wrap]
        table = np.asarray(t).reshape(rows, cols, -1)[:, wrap]
        u = np.tile(g.lengths(np.swapaxes(q, 0, 1))[:, -1], (rows, 1))
        w.add(costume.fringe(name + ' fray', q, u, dye.reshape(rows, cols, 4)[:, wrap], table, p.mean(axis=(0, 1)), seed, thick, *fray))
    return worn


def patch(w, name, at, size=(.07, .08), turn=0., colour='45423D', tile='Hemp', thread='8E8470', zone='all', seed=91,
          lift=.0028, thick=.0016, stitch=.011, cell=.0095, straight=True, on=None):
    """A mend: a cut piece of other cloth with uneven edges, sewn on with visible stitches.

    cell: size of its squares. straight: it is laid straight down on the cloth and follows the folds. Otherwise each
    point goes to the nearest place, which only suits flat cloth. on: the name of the panel it is sewn to. Then it takes
    every fold and movement of that panel.
    """
    b = w.body
    skin = b.outer(zone)
    c = w.spot(at)
    n = skin.nearest(c[None])[1][0]
    up = g.unit(np.array([0., 0., 1.]) - n * n[2]) if abs(n[2]) < .9 else g.unit(np.array([0., 1., 0.]) - n * n[1])
    s = np.cross(up, n)
    a = np.radians(turn)
    x, y = s * np.cos(a) + up * np.sin(a), up * np.cos(a) - s * np.sin(a)
    m, k = max(int(size[1] / cell), 3) + 1, max(int(size[0] / cell), 3) + 1
    i, j = np.meshgrid(np.linspace(-.5, .5, k), np.linspace(.5, -.5, m))
    rough = .05 * g.noise(np.stack((i, j), axis=-1) * 3., 1., seed)
    p = c + ((i * (1. + rough)) * size[0])[..., None] * x + ((j * (1. + rough)) * size[1])[..., None] * y
    co, near, _, _ = skin.nearest(p.reshape(-1, 3))
    if straight and not on:
        hit, face = skin.ray(p.reshape(-1, 3) + n * .06, np.tile(-n, (m * k, 1)), .12)
        good = np.isfinite(hit).all(axis=1) & (np.nan_to_num(face) @ n > .15)
        co[good], near[good] = hit[good], face[good]
    p = g.lie((co + near * (lift + thick / 2.)).reshape(p.shape), skin, lift + thick / 2.)
    u, v = (i + .5) * size[0], (.5 - j) * size[1]
    t = skin.weigh(p.reshape(-1, 3))
    if on:
        made = w.named(on)[0]
        shape = made.notes['grid'][:2]
        face = made.v[:shape[0] * shape[1]].reshape(*shape, 3)
        cloth = g.Bed(face, g.dense(made.w[:shape[0] * shape[1]]).reshape(*shape, -1), c - n * .1)
        r, q = np.unravel_index(np.argmin(np.linalg.norm(face - c, axis=2)), shape)
        across, along = (i * (1. + rough) * size[0]).ravel(), (j * (1. + rough) * size[1]).ravel()
        uu = cloth.u[r, q] + across * np.cos(a) - along * np.sin(a)
        # The depth is measured down the column under the patch. A torn or slanted hem makes the others shorter.
        run = g.lengths(face[:, q])
        down = run[r] - across * np.sin(a) - along * np.cos(a)
        vv = np.interp(np.minimum(down, run[-1] - .004), run, cloth.v)
        p = cloth.at(uu, vv, lift + thick / 2.)[0].reshape(p.shape)
        t = cloth.take(cloth.w, uu, vv)
    piece = g.sheet(name, tile, p, u, v, g.paint(p, colour, seed, mottle=.14), thick, wear=.6, out=c - n * .1, kind='trim', lined=False)
    w.add(g.spread(piece, t))
    # Whip stitches over the edge, as thin raised slips of thread.
    bed = g.Bed(p, t.reshape(m, k, -1), c - n * .1)
    edge = [(q, 0) for q in np.arange(-.5, .5, stitch / size[0])] + [(q, 1) for q in np.arange(-.5, .5, stitch / size[1])]
    pts, f, tw = [], [], []
    for q, way in edge:
        for sign in (-1., 1.):
            q = q + .12 * stitch / size[way] * np.sin(37. * q + 5. * sign + seed)
            uu, vv = (q * size[0], (.5 + .47 * sign) * size[1]) if way == 0 else (.47 * sign * size[0], (q + .5) * size[1])
            o, normal = bed.at([uu], [vv], thick * .5 + .0006)
            along = g.unit((y if way == 0 else x) * sign * (-1. if way == 0 else 1.) + (x if way == 0 else y) * .35 * np.sin(23. * q + sign))
            side = np.cross(normal[0], along) * .0009
            o = o[0]
            base = len(pts) * 6
            pts.append([o - along * .005 - side, o - along * .005 + side, o - side + normal[0] * .0007, o + side + normal[0] * .0007,
                        o + along * .004 - side - normal[0] * .0006, o + along * .004 + side - normal[0] * .0006])
            f += [(base, base + 1, base + 3, base + 2), (base + 2, base + 3, base + 5, base + 4)]
            tw.append(np.repeat(bed.take(bed.w, [uu], [vv]), 6, axis=0))
    pts, f = np.array(pts).reshape(-1, 3), np.array(f)
    q = pts[f[0]]
    if g.dot(np.cross(q[1] - q[0], q[3] - q[0]), n) < 0.:
        f = f[:, [0, 3, 2, 1]]
    w.add(g.Piece(name + ' stitches', 'Rope', pts, f, np.tile([[0., 0.], [.002, 0.], [.002, .005], [0., .005]], (len(f), 1, 1)),
                  g.paint(pts, thread, seed), np.concatenate(tw), kind='lace'))


def _seat(skin, c, ang, radius, thick, sink, near=.07, far=.165):
    """The line on which a thick roll lies round the neck: on the crest of collar and cape, in front at `radius`.

    Points that are pushed off a narrow edge one by one go to both of its sides and tear the roll. So its middle line is laid
    first, smooth in distance and height, and the roll sinks a little into what it lies on.
    """
    way = np.stack((np.sin(ang), -np.cos(ang), np.zeros(len(ang))), axis=1)
    soft = lambda q, passes: q if not passes else soft(.5 * q + .25 * (np.roll(q, 1) + np.roll(q, -1)), passes - 1)
    r = np.arange(near, far, .005)
    start = c + way[:, None] * r[None, :, None] + (0., 0., .14)
    high = skin.ray(start.reshape(-1, 3), np.tile((0., 0., -1.), (start.shape[0] * start.shape[1], 1)), .6)[0][:, 2]
    high = np.nan_to_num(high, nan=c[2] - .4).reshape(len(ang), -1)
    out = soft(g.lerp(radius, r[high.argmax(axis=1)], g.step(np.radians(30.), np.radians(80.), abs(ang))), 14)
    z = np.full(len(ang), -9.)
    for x in np.linspace(-.9, .9, 7):
        z = np.maximum(z, [np.interp(q + x * thick, r, h) for q, h in zip(out, high)] + .75 * thick * np.sqrt(1. - x * x))
    z = soft(np.maximum(z, np.maximum(np.roll(z, 1), np.roll(z, -1))), 10) - sink
    return np.c_[c[:2] + way[:, :2] * out[:, None], z]


def scarf(w, name, colour, tile='Hemp', radius=.10, thick=.020, height=0., drop=.05, seed=95, knot=None, fade=None, folds=5,
          columns=44, sides=16, shift=0., deep=.20, hood=None, pose=None):
    """A cloth wound loosely round the neck: gathered folds that sit on the collar and hang lower in front.

    hood: [length, depth, half width in degrees] turns it into a lowered hood, whose pouch hangs down the back.
    pose: where it is wound, such as 'stance'. Over a mantle it needs that: a mantle is draped with the arms down, and in the
    bind pose its collar is no smooth thing to lie on. It then lies on the crest of all that stands round the neck, see _seat();
    radius counts in front only, and height and drop are not used.
    """
    b = w.body
    c = b.joint('neck_01')
    c = (c if pose is None else b.move(c[None], np.eye(len(b.names))[[b.col['neck_01']]], pose)[0]) + (0., shift, height)
    ang = np.linspace(-np.pi, np.pi, columns, endpoint=False)
    path = c + np.stack((np.sin(ang) * radius, -np.cos(ang) * radius * .95, -drop * (.5 + .5 * np.cos(ang)) ** 1.5), axis=1)
    path[:, 2] += .006 * np.sin(2 * ang + seed)
    skin = b.outer('all')
    skin = skin if pose is None else g.Skin(b.move(skin.v, skin.w, pose), skin.tri, skin.w)
    if pose is None:
        path = g.clear(path, skin, thick * .7, .08, 3)
    else:
        path = _seat(skin, c, ang, radius, thick, .004)
    for _ in range(4):
        path = .5 * path + .25 * (np.roll(path, 1, 0) + np.roll(path, -1, 0))
    phi = np.linspace(0., 2 * np.pi, sides, endpoint=False)
    way = np.stack((np.sin(ang), -np.cos(ang), np.zeros(columns)), axis=1)
    twist = .9 * np.sin(ang + seed)[:, None]
    ridge = 1. + deep * np.sin(folds * (phi[None] + twist) + 1.5 * g.noise(np.c_[np.cos(ang), np.sin(ang)] * 2., 1., seed)[:, None])
    r = thick * ridge * (1. + .18 * np.sin(2. * ang + 1.)[:, None])
    tall = np.sin(phi) * np.where((np.sin(phi) < 0.) & (pose is not None), .75, 1.35)      # flat where it lies on something
    p = path[:, None] + (np.cos(phi)[None, :, None] * way[:, None] + tall[None, :, None] * np.array([0., 0., 1.])) * r[..., None]
    if hood:
        # The outer wall of the roll sinks behind, most of all in the middle, and stands off the back as a soft fold.
        behind = np.clip(1. - (np.pi - abs(ang)) / np.radians(hood[2]), 0., 1.)
        behind = g.step(0., 1., behind)[:, None]
        low = (.5 - .5 * np.sin(phi + .5))[None] ** 1.3
        fold = 1. + .10 * np.sin(3. * ang + seed)[:, None]
        p[..., 2] -= hood[0] * behind * low * fold
        p += way[:, None] * (hood[1] * behind * np.sin(np.pi * low) ** .8 * (.35 + .65 * np.clip(np.cos(phi), 0., 1.))[None])[..., None]
    # It lies on the collar and does not run through it.
    for _ in range(3 if pose is None else 0):
        p = g.clear(p.reshape(-1, 3), skin, .003, .08 if hood else thick * 1.5, 2).reshape(p.shape)
        p = .5 * p + .25 * (np.roll(p, 1, 0) + np.roll(p, -1, 0))
    p = np.swapaxes(p, 0, 1)                      # rows round the roll, columns round the neck
    grid = np.concatenate((p, p[:1]), axis=0)
    dye = g.paint(grid, colour, seed, fade=fade, fade_at=.4)
    dye[:, :3] *= np.clip(.35 + .65 * (np.concatenate((ridge.T, ridge.T[:1])) - 1. + deep) / (2. * deep), .4, 1.1).reshape(-1, 1)
    piece = g.ring_sheet(name, tile, grid, dye, thick=0., inner=False, wear=.2)
    t = skin.weigh(path)
    t = (t + np.roll(t, 1, 0) + np.roll(t, -1, 0) + np.roll(t, 2, 0) + np.roll(t, -2, 0)) / 5.
    piece = g.spread_ring(piece, np.tile(t[None], (sides + 1, 1, 1)))
    if pose is not None:
        piece.v = b.unpose(piece.v, g.dense(piece.w), pose)
        grid = b.unpose(grid.reshape(-1, 3), g.dense(np.tile(t[None], (sides + 1, 1, 1)).reshape(-1, t.shape[1])), pose).reshape(grid.shape)
    w.add(piece)
    g.wear_layer(b, grid, np.tile(t[None], (sides + 1, 1, 1)), closed=True)
