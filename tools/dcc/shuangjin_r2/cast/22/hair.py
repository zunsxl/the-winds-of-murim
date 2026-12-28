"""22: the ends of his long hair lie against the back, and their roots fit the neck and the back as the costume stage leaves them.

On the untouched solve: lean() lays the ends on the robe, three single hairs that still stood out and nine
that grew upwards from the old clay go (GONE), rise() roots the
short locks above the collar, because sink() lays the old clay under the robe there, and the root rows
in MOVES go onto the skin that stays, .7 mm deep. The robe is cut under the hair, and the old skin and cloth there go, so some roots lost
their hold and others lay too deep. trim() then tapers the locks by his left ear and gives the long hair room over the collar.

A card is told by the place of its root after lean() and by its number of rows. The mesh and the groom file both change, because the detail
levels and check.py read that file again. A new solve writes a file without the mark 'fitted', and the next build does it all again.
"""
from zlib import crc32

import numpy as np

import hair_refit

# Root as the solver gives it, number of rows, and what each row moves by, counted from the root. Three numbers move the whole row, a group
# of threes its points one by one. In mm, X to the left, Y back, Z up, places from the tip of the nose.
MOVES = (
    ((27.04, 204.27, -34.64), 13, {0: (0.1, 0.4, 0.1)}),
    ((21.32, 162.89, 134.52), 25, {24: ((-3.8, 0.1, 8.5), (-3.8, -0.4, 8.4))}),
    ((37.54, 199.59, -32.23), 8, {0: (-0.9, -1.3, -0.2)}),
    ((24.59, 205.36, -37.19), 16, {0: (0.2, 0.5, 0.1)}),
    ((25.29, 205.04, -37.02), 8, {0: (0.2, 0.5, 0.1)}),
    ((-23.46, 207.33, -37.18), 16, {0: (-0.1, 0.3, 0.1)}),
    ((-26.95, 205.95, -37.19), 11, {0: (-0.1, 0.3, 0)}),
    ((26.85, 204.35, -33.5), 17, {0: (0.2, 0.4, 0.1), 1: (0, 0.2, 0)}),
    ((-24.66, 206.86, -35.43), 22, {0: (-0.1, 0.3, 0.1)}),
    ((-29.23, 205.05, -36.74), 20, {0: (-0.2, 0.4, 0.1)}),
    # Moustache over the fitted lip. Keep both rails close to the final skin.
    ((11.97, 21.53, -29.85), 13, {0: ((.30, -.44, .07), (.32, -.51, .14), (.24, -.56, .15))}),
    ((6.82, 18.82, -30.54), 4, {0: (.17, -.57, .16)}),
    ((11.96, 21.24, -31.58), 6, {0: (.44, -.68, .17)}),
    ((2.83, 17.68, -34.05), 4, {0: ((0., -.49, -.05), (-.10, .10, .56))}),
    ((1.39, 17.55, -32.27), 4, {0: (-.01, -.47, .10)}),
)
# lean(): below TOP the hair is at most WIDE (depth below the nose, half width) and moves forward by LEAN (rows by height, columns from right to left).
TOP, WIDE = -55.0, ((62.0, 100.0, 125.0, 150.0, 210.0), (120.0, 102.0, 84.0, 66.0, 56.0))
ROWS, COLUMNS = (-65, -80, -95, -110, -125, -140, -155, -170, -185, -200, -215), (-60.0, -40.0, -20.0, 0.0, 20.0, 40.0, 60.0)
LEAN = (
    (0, 0, 0, 0, 0, 0, 0),
    (-2.3, -0.5, 3.5, 3.5, 2.8, -0.9, -2.4),
    (-0.4, 5.1, 6.7, 6, 6.1, 3.7, -1.8),
    (6.2, 10.9, 11.2, 10.8, 12, 10.4, 1.8),
    (9.3, 14.6, 16.4, 16.5, 16.9, 15.2, 11),
    (13.5, 16.5, 18.5, 18.9, 18.3, 15.9, 13.8),
    (16.6, 18, 18.9, 19.8, 18.7, 16.4, 15.7),
    (17.3, 19.6, 19.8, 19.9, 18.7, 17.2, 18.1),
    (17.7, 21.6, 21.5, 20.6, 19, 18.3, 19.9),
    (17.8, 22.3, 23.3, 23.2, 20.2, 18.7, 20.2),
    (17.8, 22.3, 24.2, 26.7, 21.1, 18.7, 20.2),
)
GONE = ((-25.86, 213.63, -60.24), (60.38, 200.51, -77.99), (-45.86, 196.56, -37.58), (56.14, 206.27, -107.33), (54.36, 205.53, -106.73), (57.32, 204.32, -107.58), (49.12, 204.87, -102.1), (56.23, 205.94, -108.04), (56.67, 205.34, -108.07), (55.72, 206.14, -108.29), (54.67, 206.84, -107.73), (52.18, 206.82, -106.64))
CARD, POINT = ('size', 'dye', 'root', 'layer', 'rank', 'tag'), ('p', 'n', 'uv')      # one row per card, one row per point
# rise(): height of the new roots, and the depth of the hair next to the robe and the neck by height and side.
ROOT, HIGH = -38., (-38, -46, -54, -62, -70, -85, -100, -115, -130, -145, -160)
BACK = (
    (183.2, 201.8, 209.7, 210.9, 208.4, 199.5, 191.8),
    (188, 204, 211.2, 212, 209.8, 201.7, 190),
    (191.6, 206.1, 212.6, 212.9, 211.7, 205, 188.4),
    (193.1, 207.6, 213.7, 215.8, 213.7, 207.1, 192),
    (197.2, 207.9, 213.4, 214.9, 213, 207.4, 194.2),
    (203.1, 211.2, 215.2, 216.4, 214.9, 210.5, 201.9),
    (208.3, 214.4, 217.7, 218.6, 217.1, 207.6, 200.7),
    (206.8, 212, 215.4, 215.4, 212.1, 209.1, 203),
    (210.5, 213.5, 215.3, 215.8, 214.6, 212.2, 208.3),
    (215, 216.8, 218, 218.6, 217.4, 215.9, 213.5),
    (219.3, 220.1, 220.8, 220.8, 221.1, 219.8, 219),
)
# sunk(): depth of the robe behind, by height and side. The clay goes DEEP mm under it.
DEEP, DOWN, OVER = 5.5, (-55, -65, -75, -85, -95, -105, -115, -125, -135, -145, -155, -170), (-90.0, -75.0, -60.0, -45.0, -30.0, -15.0, 0.0, 15.0, 30.0, 45.0, 60.0, 75.0, 90.0)
ROBE = (
    (162.9, 174.9, 186.9, 200.1, 206.6, 210.4, 209.3, 211, 209.2, 203.7, 190.8, 178.8, 166.8),
    (169.1, 181.1, 193.1, 203.8, 210, 213.2, 214.4, 213.4, 209.6, 202.9, 191.1, 179.1, 167.1),
    (169.1, 181.1, 197.9, 205.9, 210.6, 213.2, 214.1, 213.2, 210.3, 205, 196.1, 172.1, 160.1),
    (179.3, 191.3, 202.1, 208.5, 212.4, 214.6, 215.4, 214.6, 212.2, 207.8, 200.9, 188.2, 176.2),
    (181.9, 197.5, 205.7, 211, 214.4, 216.3, 216.9, 216.2, 214, 210.1, 202.9, 194.8, 181.9),
    (184.7, 196, 203.4, 207.6, 211.1, 213.2, 213.9, 211.9, 210.9, 206.7, 200.6, 193.5, 182.6),
    (193, 200.2, 205.8, 209.1, 212.3, 214.1, 214.4, 212.1, 209.6, 207.2, 202, 202.2, 189.1),
    (199.3, 204.3, 211, 210.8, 212.9, 214.2, 214.3, 213.6, 211.6, 209.1, 205.5, 201.1, 196),
    (204.8, 208.4, 211.1, 213, 214.5, 215.3, 215.9, 214.9, 213.6, 211.8, 209, 205.6, 201.9),
    (210.1, 212.3, 214, 215.3, 216.5, 217, 217.6, 217, 215.7, 214.5, 212.5, 210, 207.4),
    (214.8, 216.2, 216.9, 217.7, 218.5, 218.8, 219.1, 219.4, 218.1, 217.2, 216, 214.4, 212.5),
    (220.7, 221.1, 221.2, 221.2, 221.6, 221.8, 221.8, 222, 221.8, 221.3, 221.3, 220.7, 219.6),
)
NEAR = .05
SEATED = crc32(repr((MOVES, LEAN, WIDE, GONE, ROOT, HIGH, BACK)).encode())
COLLAR = (70., -52., 13., 38., 2.5)   # outer edge, highest tip, variation, drop towards the back and clearance, in mm
# free(): depth and height of the tip under which a lock counts as long, and height of the root that parts the crown from the nape, in mm.
LOOSE = (150., -60., 30.)
MARK = crc32(repr((COLLAR, LOOSE)).encode(), SEATED)


def lean(p, n):
    """The ends of the long hair stood 16 to 38 mm off his back like a brush, and over the clay they bulged 17 mm above the robe. Below the
    collar they draw in towards the middle and lie on the robe, 2 to 6 mm over it, as measured in the stance and the steps of the walk.
    The light normals of the outer locks turn sideways, as on a round strand, so what is still seen from the front left is grey and not black."""
    p, n = p.astype('d'), n.astype('d')
    low = (p[:, 1] > 150.) & (p[:, 2] < TOP)
    q = p[low]
    wide = np.interp(-q[:, 2], *WIDE)
    x, soft = np.abs(q[:, 0]), .55*wide
    q[:, 0] = np.sign(q[:, 0])*np.where(x > soft, soft+(wide-soft)*np.tanh((x-soft)/(wide-soft)), x)
    r = np.clip((ROWS[0]-q[:, 2])/(ROWS[0]-ROWS[1]), 0., len(ROWS)-1.001)
    c = np.clip(np.interp(q[:, 0], COLUMNS, np.arange(len(COLUMNS))), 0., len(COLUMNS)-1.001)
    i, j = r.astype(int), c.astype(int)
    a, b, t = r-i, c-j, np.array(LEAN)
    q[:, 1] -= (t[i, j]*(1.-a)+t[i+1, j]*a)*(1.-b)+(t[i, j+1]*(1.-a)+t[i+1, j+1]*a)*b
    side = np.clip((np.abs(q[:, 0])-30.)/22., 0., 1.)*np.clip((-q[:, 2]-75.)/25., 0., 1.)
    m = n[low]+side[:, None]*np.stack([.6*np.sign(q[:, 0]), -.15*np.ones(len(q)), np.zeros(len(q))], 1)
    p[low], n[low] = q, m/np.linalg.norm(m, axis=1, keepdims=True)
    return p.astype('f'), n.astype('f')


def agrees(p, n):
    """Whether both halves of every square of a card face the way their light normals point."""
    a, b, c, d = p[:-1, :-1], p[:-1, 1:], p[1:, 1:], p[1:, :-1]
    na, nb, nc, nd = n[:-1, :-1], n[:-1, 1:], n[1:, 1:], n[1:, :-1]
    up = np.sign((np.cross(b-a, c-a)*(na+nb+nc+nd)).sum(2))
    halves = ((a, b, c, na+nb+nc), (a, c, d, na+nc+nd), (a, b, d, na+nb+nd), (b, c, d, nb+nc+nd))
    return min(((np.cross(q-o, r-o)*m).sum(2)*up).min() for o, q, r, m in halves) > 0.



def roots(data):
    """Middle of the first row of every card."""
    start = np.r_[0, np.cumsum(data['size'].prod(1))]
    return np.array([data['p'][a:a+rails].mean(0) for a, rails in zip(start, data['size'][:, 1])], 'f')


def rooted(p, n, rows, rails):
    """One lock with a new way from above the collar down to where it hung before. Its rows spread evenly over the new length."""
    p, n = p.reshape(rows, rails, 3), n.reshape(rows, rails, 3)
    middle, side = p.mean(1), p[:, -1]-p[:, 0]
    place, high = middle[0, 0], middle[0, 2]
    top = ROOT+(7.3*place-3.1*high) % 7.            # not all in one row
    z = np.linspace(top, high-6., max(3, int((top-high)/6.)+2))
    start = 50.*np.tanh(place/55.)
    x = start+(place-start)*(top-z)/(top-high+6.)
    r = np.clip(np.interp(-z, -np.array(HIGH), np.arange(len(HIGH))), 0., len(HIGH)-1.001)
    c = np.clip(np.interp(x, COLUMNS, np.arange(len(COLUMNS))), 0., len(COLUMNS)-1.001)
    i, j = r.astype(int), c.astype(int)
    a, b, t = r-i, c-j, np.array(BACK)
    y = (t[i, j]*(1.-a)+t[i+1, j]*a)*(1.-b)+(t[i, j+1]*(1.-a)+t[i+1, j+1]*a)*b
    y[0] -= 1.
    rest = np.flatnonzero(middle[:, 2] < high-12.)
    rest = rest if len(rest) else np.array([rows-1])
    line = np.concatenate([np.stack([x, y, z], 1), middle[rest]])
    up = np.concatenate([np.stack([.35*x/60., np.full(len(x), .93), np.full(len(x), .12)], 1), n.mean(1)[rest]])
    wide = np.linalg.norm(side, axis=1)
    wide = np.concatenate([np.full(len(x), np.median(wide)), wide[rest]])
    way = np.r_[0., np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    at = np.linspace(0., way[-1], rows)
    line, up = (np.stack([np.interp(at, way, v[:, k]) for k in range(3)], 1) for v in (line, up))
    up /= np.linalg.norm(up, axis=1, keepdims=True)
    across = np.cross(np.gradient(line, axis=0), up)
    across /= np.linalg.norm(across, axis=1, keepdims=True)
    across *= np.sign((across*np.median(side, axis=0)).sum())
    p = line[:, None]+across[:, None]*(np.interp(at, way, wide)[:, None]*np.linspace(-.5, .5, rails)[None])[..., None]
    return p.reshape(-1, 3), np.repeat(up, rails, 0)


def rise(data):
    """The locks that rooted on the clay below the collar get their root above it: the costume stage takes that clay away."""
    size, p, n, root = data['size'], data['p'].astype('d'), data['n'].astype('d'), roots(data)
    start = np.r_[0, np.cumsum(size.prod(1))]
    for k in np.flatnonzero((root[:, 1] > 150.) & (root[:, 2] < ROOT-4.) & (data['layer'] < 3) & (data['tag'] != 2)):
        part = np.s_[start[k]:start[k+1]]
        p[part], n[part] = rooted(p[part], n[part], *size[k])
    return {**data, 'p': p.astype('f'), 'n': n.astype('f')}


def leaned(data):
    """The groom after lean(), without the hairs in GONE. Every root is read again from the points."""
    gone = np.linalg.norm(data['root'][:, None]-np.array(GONE), axis=2).min(1) < NEAR
    if gone.sum() != len(GONE):
        raise ValueError(f'22: {gone.sum()} cards root at the places in GONE, not {len(GONE)}. The solve is another one, measure again')
    p, n = lean(data['p'], data['n'])
    start = np.r_[0, np.cumsum(data['size'].prod(1))]
    for k in np.unique(np.searchsorted(start, np.flatnonzero((n != data['n']).any(1)), 'right')-1):
        part, shape = np.s_[start[k]:start[k+1]], (*data['size'][k], 3)
        if not agrees(p[part].reshape(shape), n[part].reshape(shape)):
            n[part] = data['n'][part]       # a twisted lock keeps its light
    data = {**data, 'p': p, 'n': n}
    points = np.repeat(~gone, data['size'].prod(1))
    data = {k: v[~gone] if k in CARD else v[points] if k in POINT else v for k, v in data.items()}
    data['root'] = roots(data)
    data = rise(data)
    data['root'] = roots(data)
    return data


def trim(data):
    """The outside locks curved away from the left shoulder. Finish them at staggered heights above the collar.

    Keep the full map from root to tip on each shorter card. Behind the neck the longer locks cross the raised edge of the
    collar and settle back onto the robe. The scalp, beard and all first rows stay in place.
    """
    edge, top, variation, drop, room = COLLAR
    size, p, n = data['size'], data['p'].copy(), data['n'].copy()
    start = np.r_[0, np.cumsum(size.prod(1))]
    tips = np.array([p[end-rails:end].mean(0) for end, rails in zip(start[1:], size[:, 1])])
    outside = (tips[:, 0] > edge) & (tips[:, 1] > 153.) & (tips[:, 2] < -72.) & (data['tag'] == 0)
    for k in np.flatnonzero(outside):
        rows, rails = size[k]
        points, normals = (grid[start[k]:start[k+1]].reshape(rows, rails, 3) for grid in (p, n))
        z = points.mean(1)[:, 2]
        end = top - variation*data['rank'][k] - drop*np.clip((74.-tips[k, 0])/9., 0., 1.)
        lower = np.flatnonzero(z < end)
        if not len(lower) or lower[0] < 2:
            continue
        j = lower[0]
        last = j-1 + (z[j-1]-end)/(z[j-1]-z[j])
        along = np.linspace(0., last, rows)
        a = np.minimum(along.astype(int), rows-2)
        t = (along-a)[:, None, None]
        for grid in (points, normals):
            grid[:] = (1.-t)*grid[a] + t*grid[a+1]
        normals /= np.linalg.norm(normals, axis=2, keepdims=True)
        middle = points.mean(1, keepdims=True)
        points[:] = middle + (points-middle)*(1.-.58*_fade(.67, 1., along/last))[:, None, None]
    _, y, z = p.T
    y += room*_fade(180., 205., y)*_fade(-52., -86., z)*_fade(-154., -106., z)
    return {**data, 'p': p, 'n': n, 'fitted': np.array(MARK)}


def free(data):
    """The long hair bends over the collar with the neck and the robe beneath. A lock that lies on the head takes its hold from the skin next to it, or from its
    root where the skin is farther than 14 mm. These locks cross that distance at the collar, so each went from the neck back to the head there,
    and in his bowed stance that was a sharp step across the whole fall. From the crown they now share the bones by height, and from
    the nape they follow the form beneath all the way, so that their roots stay. See hair.skin()."""
    back, low, crown = LOOSE
    size, p, tags = data['size'], data['p'], data['tag'].copy()
    ends = np.cumsum(size.prod(1))
    tips = np.array([p[end-rails:end].mean(0) for end, rails in zip(ends, size[:, 1])])
    long = (data['root'][:, 1] > back) & (tips[:, 1] > back) & (tips[:, 2] < low) & (tags == 0)
    tags[long] = np.where(data['root'][long, 2] > crown, 1, 3)
    return {**data, 'tag': tags}


def _fade(start, end, value):
    t = np.clip((value-start)/(end-start), 0., 1.)
    return t*t*(3.-2.*t)


def fitted(data):
    """Fit a fresh solve, or trim the earlier groom once without moving its roots again."""
    if 'fitted' not in data:
        data = hair_refit.moved(leaned(data), MOVES, '22', SEATED)
    elif int(data['fitted']) == MARK:
        return None
    elif int(data['fitted']) != SEATED:
        raise ValueError('22: the groom file holds other moves than this table. Delete hair/groom/22.npz, the hair stage solves it again')
    return free(trim(data))


def sunk(v):
    """How far points of the clay (mm from the nose) move forward to lie DEEP under the robe. Above the collar nothing moves."""
    r = np.clip(np.interp(-v[:, 2], -np.array(DOWN, 'd'), np.arange(len(DOWN))), 0., len(DOWN)-1.001)
    c = np.clip(np.interp(v[:, 0], OVER, np.arange(len(OVER))), 0., len(OVER)-1.001)
    i, j = r.astype(int), c.astype(int)
    a, b, t = r-i, c-j, np.array(ROBE)
    y = (t[i, j]*(1.-a)+t[i+1, j]*a)*(1.-b)+(t[i, j+1]*(1.-a)+t[i+1, j+1]*a)*b
    soft = np.clip((-56.-v[:, 2])/16., 0., 1.)
    return np.where((v[:, 1] > 120.) & (v[:, 2] < -56.), -np.maximum(v[:, 1]-(y-DEEP), 0.)*soft*soft*(3.-2.*soft), 0.)


def tucked(v):
    """How far points of the clay (mm from the nose) move towards the neck so that they go down inside the collar. Behind his left ear they lay up to
    8 mm outside it, and their torn edge hung over the wine cloth below the short locks. It begins under the lowest root."""
    middle, much, turn = np.array([0., 165.]), 10.5, np.degrees(np.arctan2(v[:, 0], v[:, 1]-165.))      # degrees from straight behind to his left
    out = v[:, :2]-middle
    share = _fade(-42., -55., v[:, 2])*_fade(20., 38., turn)*_fade(106., 92., turn)
    return -out/np.maximum(np.linalg.norm(out, axis=1), 1.)[:, None]*(much*share)[:, None]


def sink(ctx, data):
    """The old clay of the long hair stood up to 19 mm over the robe and ended there with a torn edge. It goes under the robe, in every face shape."""
    from mathutils import Vector
    from mathutils.kdtree import KDTree
    import core
    names = data['names'].tolist()
    clay = data['new'][np.isin(data['region'], [names.index(n)+1 for n in ('fall', 'cap')])].astype('d')
    tree = KDTree(len(clay))
    for k, q in enumerate(clay):
        tree.insert(Vector(q), k)
    tree.balance()
    here = (core.vertices(ctx.body)-data['nose'])*1000.
    mine = np.flatnonzero((here[:, 2] < -42.) & (here[:, 1] > 120.))
    mine = mine[[tree.find(Vector(here[k]))[2] < .3 for k in mine]]
    shift = np.zeros_like(here)
    shift[mine, :2] = tucked(here[mine])*.001
    shift[mine, 1] += sunk(here[mine]+shift[mine]*1000.)*.001
    mesh = ctx.body.data
    if mesh.shape_keys:
        for block in mesh.shape_keys.key_blocks:
            co = np.empty(3*len(block.data), 'f')
            block.data.foreach_get('co', co)
            block.data.foreach_set('co', (co.reshape(-1, 3)+shift).astype('f').ravel())
    mesh.vertices.foreach_set('co', (core.vertices(ctx.body)+shift).astype('f').ravel())
    mesh.update()
    far = np.linalg.norm(shift, axis=1)*1000.
    print(f'HAIR 22 clay under the robe: {int((far > .1).sum())} of {len(mine)} points, {far.max():.1f} mm at most', flush=True)


def apply(ctx):
    import hair
    with np.load(hair.GROOM / f'{ctx.p.i:02d}.npz') as f:
        sink(ctx, {k: f[k] for k in ('names', 'new', 'region', 'nose')})
    if hair_refit.lay_again(ctx, fitted) is not None:
        print(f'HAIR 22 fitted to the dressed body, {len(MOVES)} cards', flush=True)
