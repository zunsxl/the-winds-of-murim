"""Clean Hua Yan's skin and hair texels in surface space, after every other bake.

Colour bleeds, noise and tint boxes cross many atlas islands. Give each texel
its 3D position, then fill or tone the damaged ones from sound neighbours on
the body. Texels raised above the skin are jewelry or trim and are read only.
"""
import numpy as np
from scipy.ndimage import binary_dilation
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from finish import raster
from huayan_weights import diffuse, ease
import huayan_chains
import huayan_jaw
import huayan_seam
import huayan_temple

SIZE = 4096
SKIN_MSK = (209., 0., 0.)


def coords(uv):
    return uv*[4096., -4096.]+[-.5, 4095.5]


def relief(v, tri, low=.80):
    """Height of the surface in millimetres above its 6 mm smoothed form."""
    v = v.astype(float)
    share = np.c_[v+1., 10.-(v+1.).sum(1)]/10.
    base = diffuse(v, tri, share, np.where(v[:, 2] > low, .006, 0.))[:, :3]*10.-1.
    cross = np.cross(base[tri[:, 1]]-base[tri[:, 0]], base[tri[:, 2]]-base[tri[:, 0]])
    normal = np.zeros_like(base)
    for i in range(3):
        np.add.at(normal, tri[:, i], cross)
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1.e-12)
    return ((v-base)*normal).sum(1)*1000.


class Surface:
    """Texels of the opaque body maps with position, relief and source material."""

    def __init__(self, v, tri, uv, mat):
        fixed = huayan_temple.repair(v, tri, huayan_seam.repair(v, tri, uv, mat), mat)
        px = coords(huayan_jaw.neck_uv(v, tri, fixed, mat))
        use = np.flatnonzero((mat <= 3) & (np.ptp(px, axis=1).max(1) < 300.))
        height = relief(v, tri)
        rows = []
        for j, y, x, w in raster(px[use], SIZE):
            f = use[j]
            rows.append((y.astype('i8')*SIZE+x, np.einsum('ij,ijk->ik', w, v[tri[f]]*1000.),
                         (height[tri[f]]*w).sum(1), mat[f]))
        key, p, h, m = (np.concatenate(q) for q in zip(*rows))
        order = np.argsort(key, kind='stable')
        key, p, h, m = key[order], p[order], h[order], m[order]
        first = np.r_[True, key[1:] != key[:-1]]
        group = np.cumsum(first)-1
        # A texel shared by distant parts of the body cannot be repainted.
        far = np.linalg.norm(p-p[first][group], axis=1) > 5.
        self.shared = np.bincount(group, far) > 0
        self.key, self.p = key[first], p[first].astype('f')
        self.height, self.mat = h[first].astype('f'), m[first]
        self.row, self.col = np.divmod(self.key, SIZE)

    def part(self, low, high):
        """The texels inside a box, and their numbers."""
        ids = np.flatnonzero(((self.p > low) & (self.p < high)).all(1))
        out = object.__new__(Surface)
        for name in ('key', 'p', 'height', 'mat', 'shared', 'row', 'col'):
            setattr(out, name, getattr(self, name)[ids])
        return out, ids

    def spread(self, mask, texels):
        """Grow a texel selection across the sheet, staying on the surface."""
        sheet = np.zeros((SIZE, SIZE), dtype=bool)
        sheet[self.row[mask], self.col[mask]] = True
        sheet = binary_dilation(sheet, iterations=texels)
        return sheet[self.row, self.col]


def cells(points, size):
    """Group points into cubic cells. Return cell numbers and mean positions."""
    cell = np.floor(points/size).astype('i8')
    cell -= cell.min(0)
    key = (cell[:, 0]*65536+cell[:, 1])*65536+cell[:, 2]
    _, group = np.unique(key, return_inverse=True)
    n = np.bincount(group).astype(float)
    return group, n, np.stack([np.bincount(group, points[:, i])/n for i in range(3)], axis=1)


def fill(points, values, targets, sigma, voxel=.8, count=40):
    """Gaussian average of sound texels on the surface, via voxel means."""
    group, n, centre = cells(points, voxel)
    mean = np.stack([np.bincount(group, c)/n for c in values.T], axis=1)
    # The field is smooth, so solve it on a coarse set and interpolate.
    dense = len(targets) > 60000
    seats = cells(targets, sigma*.4)[2] if dense else targets
    dist, idx = cKDTree(centre).query(seats, k=min(count, len(centre)), workers=8)
    w = np.exp(-.5*(dist/sigma)**2)+1.e-6*np.exp(-dist/sigma/4.)
    w /= w.sum(1, keepdims=True)
    out, gap = np.einsum('ij,ijk->ik', w, mean[idx]), dist[:, 0]
    if dense:
        dist, idx = cKDTree(seats).query(targets, k=6, workers=8)
        w = np.exp(-.5*(dist/(sigma*.3))**2)+1.e-9
        w /= w.sum(1, keepdims=True)
        out, gap = np.einsum('ij,ijk->ik', w, out[idx]), (w*gap[idx]).sum(1)
    return out, gap


def near(points, seeds, limit):
    """Texels within a distance of any seed texel, in millimetres."""
    if not len(seeds):
        return np.zeros(len(points), dtype=bool)
    tree = cKDTree(cells(seeds, .25)[2])
    return np.isfinite(tree.query(points, distance_upper_bound=limit, workers=8)[0])


def polygon(y, z, points, feather):
    """Signed coverage of a closed outline in the side view, in millimetres."""
    points = np.asarray(points, dtype=float)
    inside = np.zeros(len(y), dtype=bool)
    gap = np.full(len(y), np.inf)
    for a, b in zip(points, np.roll(points, -1, axis=0)):
        crossing = (a[1] > z) != (b[1] > z)
        with np.errstate(divide='ignore', invalid='ignore'):
            inside ^= crossing & (y < (b[0]-a[0])*(z-a[1])/(b[1]-a[1])+a[0])
        d = b-a
        t = np.clip(((y-a[0])*d[0]+(z-a[1])*d[1])/(d@d), 0., 1.)
        gap = np.minimum(gap, np.hypot(y-a[0]-t*d[0], z-a[1]-t*d[1]))
    return ease(-feather*.5, feather*.5, np.where(inside, gap, -gap))


def grain(p):
    """Fine deterministic mottling so filled skin is not flat."""
    a, b, c = p.T
    return (np.sin(6.9*a+3.8*b+1.1*c)*np.sin(1.7*a-5.5*b+2.3*c)
            + .54*np.sin(3.5*a-2.4*b+4.7*c))


# The source sheet carries a rose tint inside this box. It was meant for hair
# and also covers the bare shoulders, the back and the rear of the neck.
def edges(p):
    """Millimetres inside (positive) or outside the tint box."""
    x, y, z = p.T
    lower = np.minimum.reduce([z-1229.9, 137.3-abs(x), y-13.5])
    lower = np.where(z < 1385.4, lower, -np.hypot(np.maximum(0., 13.5-y), z-1385.4)-.01)
    upper = np.minimum(z-1385.4, y+20.3)
    joined = np.where((z > 1370.) & (y > 14.), np.maximum(y-13.5, 0.), -99.)
    return np.maximum.reduce([lower, upper, np.where(abs(x) < 137.3, joined, -99.)])


def skinness(s, rgb):
    """Skin against hair. Rose hair has nearly equal green and blue."""
    use = ~s.shared & (s.height < 1.5) & (rgb.max(1) > 20.)
    gap = (rgb[:, 1]-rgb[:, 2])/rgb.max(1).clip(20.)*230.
    out = np.zeros(len(rgb))
    zone = (s.p[:, 2] > 960.) & (s.p[:, 2] < 1500.)
    out[zone] = fill(s.p[use & zone], gap[use & zone, None], s.p[zone], 2.2, voxel=1.6, count=24)[0][:, 0]
    out = ease(12., 17., out)
    # Shadowed neck in front of the hairline, and locks clear of the back.
    x, y, z = s.p.T
    neck = (z > 1386.) & (z < 1456.) & (abs(x) < 62.) & (y < -8.)
    behind = 62.+30.*ease(1120., 1185., z)
    lock = ((z < 1236.) & (y > behind)) | ((z > 1396.) & (y > -5.))
    return np.where(neck, 1., np.where(lock, 0., out))


def plain(s, maps):
    """Texels that hold no metal."""
    return (maps['ORM'][:, 2] < 13) & (maps['MSK'][:, 2] < 13)


def shoulders(s, rgb, skin):
    """Undo the tint box on skin, so that its edges meet the skin outside."""
    gap = edges(s.p)
    x, y, z = s.p.T
    flesh = (skin > .8) & (s.height < 1.4) & ~s.shared & (y < 75.) & (z > 1200.) & (z < 1460.)
    inner = np.flatnonzero(flesh & (gap > 2.6) & (gap < 7.))
    outer = flesh & (gap < -2.6) & (gap > -8.)
    beyond, far = fill(s.p[outer], rgb[outer], s.p[inner], 3., voxel=1.5)
    within = fill(s.p[inner], rgb[inner], s.p[inner], 3., voxel=1.5)[0]
    ok = far < 8.
    jump = np.log(beyond[ok].clip(8.)/within[ok].clip(8.)).clip(0., .42)
    ids = np.flatnonzero(~s.shared & (gap > -2.6) & (skin > 0.) & (y < 75.) & (z > 1224.) & (z < 1470.))
    # Carry the measured step inward from every edge.
    group, n, seat = cells(s.p[inner][ok], 3.)
    step = np.stack([np.bincount(group, c)/n for c in jump.T], axis=1)
    group, _, spot = cells(s.p[ids], 2.)
    dist, near = cKDTree(seat).query(spot, k=min(160, len(seat)), workers=8)
    w = 1./(dist**2+9.)**1.5
    gain = np.einsum('ij,ijk->ik', w/w.sum(1, keepdims=True), step[near])[group]
    gain = fill(s.p[ids], gain, s.p[ids], 2.5, voxel=2., count=24)[0]
    amount = (skin[ids]*ease(-1.6, 1.6, gap[ids])*(s.height[ids] < 1.4))[:, None]
    delta = np.zeros_like(rgb)
    delta[ids] = rgb[ids]*(np.exp(gain*amount)-1.)
    return delta


def seams(s, rgb, skin):
    """Diffuse what is left of the tint box edges on skin."""
    gap = abs(edges(s.p))
    x, y, z = s.p.T
    flesh = (skin > .7) & (s.height < 1.4) & ~s.shared & (y < 75.) & (z > 1200.) & (z < 1466.)
    ids = np.flatnonzero(flesh & (gap < 5.))
    near = flesh & (gap > 1.8) & (gap < 12.)
    soft = fill(s.p[near], rgb[near], s.p[ids], 2.6, voxel=1.)[0]
    delta = np.zeros_like(rgb)
    delta[ids] = (soft+grain(s.p[ids])[:, None]*[1., 1.1, .9]-rgb[ids])*(ease(5., 2.4, gap[ids])*skin[ids])[:, None]
    return delta


def locks(s, rgb, skin, metal):
    """Match salmon patches in the loose lengths to the rose dye around them."""
    x, y, z = s.p.T
    hair = (z > 985.) & (z < 1330.) & (abs(x) < 175.) & (skin < .9)
    # The rose cloth and the pearls round the back share the skin's slot.
    hair &= (y > 62.+30.*ease(1120., 1185., z)) | ((y > 40.) & (skin < .3) & (z > 1020.)) | ((s.mat == 2) & (y > 30.))
    hair &= ~near(s.p, s.p[metal & (y > 0.) & (z < 1330.)], 3.)
    hair &= ~s.shared & (rgb.max(1) > 20.) & (s.height < 3.)
    crown = (z > 1300.) & (z < 1450.) & (y > 80.) & ~s.shared
    luma = np.array([.30, .59, .11])
    dye = np.median(rgb[crown]/(rgb[crown]@luma)[:, None].clip(8.), axis=0)
    level = np.percentile(rgb[crown]@luma, 62.)
    ids = np.flatnonzero(hair)
    local = fill(s.p[ids], rgb[ids], s.p[ids], 4., voxel=2.)[0]
    light = local@luma
    own = local/light[:, None].clip(8.)
    # Red excess over the dye marks the salmon, and only that is changed.
    away = np.maximum(own[:, 0]-dye[0], (own[:, 0]-own[:, 1])-(dye[0]-dye[1]))
    amount = ease(.015, .085, away)*(1.-skin[ids])*ease(1330., 1290., z[ids])
    shifted = rgb[ids]*(dye/own)
    shifted *= ((rgb[ids]@luma)/(shifted@luma).clip(4.))[:, None]
    shifted *= ((level/light.clip(8.)).clip(.5, 1.)**.9)[:, None]
    delta = np.zeros_like(rgb)
    delta[ids] = (shifted-rgb[ids])*amount[:, None]
    return delta


CHEEK = [(-81, 1422), (-82, 1440), (-70, 1451), (-60, 1457), (-47, 1463), (-37, 1470),
         (-25, 1467), (-22, 1452), (-25, 1436), (-33, 1427), (-46, 1419), (-64, 1416)]
UNDER = {1: [(-41, 1464), (-36, 1468), (-24, 1466.5), (-14, 1467), (-2, 1466), (-2, 1452), (-24, 1450), (-34, 1452)],
         -1: [(-40, 1462), (-33, 1465.5), (-22, 1466), (-10, 1467), (-2, 1464), (-3, 1455), (-24, 1454), (-34, 1456)]}
LOBE = [(-37, 1494), (-36.5, 1468), (-30, 1464.5), (-20, 1465), (-8, 1465.5), (-2, 1471), (-1.5, 1479), (-4, 1494)]


def ears(s, maps):
    """Repaint both ears, the noise below them and the smear on the left jaw."""
    x, y, z = s.p.T
    head = (z > 1405.) & (z < 1496.) & (y < 12.) & (y > -92.) & ~s.shared
    rgb = maps['D'].astype(float)
    done = np.zeros(len(x))
    hide = skinness(s, rgb)
    for side in (1, -1):
        near = head & (x*side > 40.)
        under = polygon(y, z, UNDER[side], 3.)*near
        cheek = polygon(y, z, CHEEK, 5.)*near if side > 0 else np.zeros(len(x))
        lobe = polygon(y, z, LOBE, 2.6)*near*ease(54., 57., x*side)
        lobe *= ease(-39., -36., y)
        # The gathered hair passes over the ear. Keep to texels under it.
        lobe *= np.maximum(ease(1485.5, 1482.5, z), ease(69., 66.5, x*side)*ease(1493., 1489., z))
        bad = (cheek > .02) | (under > .02) | (lobe > .02)
        # Sound skin around the damage, clear of the front lock and the hair.
        sound = near & ~bad & (y < -20.) & (hide > .9) & (s.height < 1.) & (z < 1482.)
        sound &= ~((z > 1461.) & (y < -48.))
        lit = rgb@[.30, .59, .11]
        sound &= (lit > 105.) & (lit < 205.)
        ids = np.flatnonzero(bad)
        skin = fill(s.p[sound], rgb[sound], s.p[ids], 7., voxel=1.2, count=60)[0]
        # Hair below and behind the lobe falls into its own shadow.
        shade = ease(-25., -8., y[ids])[:, None]*ease(1470., 1462., z[ids])[:, None]
        dark = np.array([112., 72., 66.])
        base = skin+(dark-skin)*shade
        # One smooth ear: a warm rim, a shallow bowl and a paler lobe.
        tone = np.median(rgb[sound & (y > -52.)], axis=0)
        bowl = np.exp(-((y[ids]+23.)/6.)**2-((z[ids]-1477.)/8.5)**2)
        rim = np.exp(-((y[ids]+11.5)/4.)**2)
        pale = np.exp(-((y[ids]+17.)/8.)**2-((z[ids]-1469.)/4.5)**2)
        fold = np.exp(-((np.hypot((y[ids]+23.)/10., (z[ids]-1478.)/12.5)-1.)/.13)**2)
        ear = tone*(1.-.40*bowl-.12*fold+.05*rim)[:, None]
        ear += pale[:, None]*[5., -3., -3.]+bowl[:, None]*[6., -8., -8.]
        ear = ear+(skin-ear)*ease(-31., -38., y[ids])[:, None]
        w = lobe[ids, None]
        target = base+(ear-base)*w+grain(s.p[ids])[:, None]*[1.3, 1.4, 1.1]
        amount = np.maximum.reduce([cheek, under, lobe])[ids]
        rgb[ids] += (target-rgb[ids])*amount[:, None]
        done[ids] = np.maximum(done[ids], amount)
        normal = maps['N'][ids].astype(float)
        keep = 1.-.9*amount[:, None]
        maps['N'][ids] = np.rint(127.5+(normal-127.5)*[1., 1., 1.]*keep
                                 + (1.-keep)*[0., 0., 127.5])
        flesh = 1.-(shade[:, 0]*(1.-w[:, 0]))
        for tag, value in (('ORM', (232., 122., 0.)), ('MSK', SKIN_MSK)):
            old = maps[tag][ids, :3].astype(float)
            goal = np.array(value)*(flesh[:, None] if tag == 'MSK' else 1.)
            maps[tag][ids, :3] = np.rint(old+(goal-old)*amount[:, None])
    # The box edge ran down the neck behind each ear. Ease the last step.
    band = head & (abs(y+19.7) < 7.) & (z < 1462.) & (abs(x) < 66.) & (done < .5)
    ids = np.flatnonzero(band)
    around = head & (abs(y+19.7) < 16.) & (z < 1470.) & (abs(x) < 68.)
    soft = fill(s.p[around], rgb[around], s.p[ids], 3.2, voxel=1.)[0]
    rgb[ids] += (soft-rgb[ids])*(.85*ease(7., 3., abs(y[ids]+19.7)))[:, None]
    maps['D'][:] = np.rint(rgb.clip(0., 255.))


def costume(s, maps):
    """Worn texels round the waist: cloth, trim and links. Never painted.

    Chains stand proud of the skin or, where they are only painted, have dark
    settings. The stray gold beside them is flat, and no darker than skin.
    """
    rgb = maps['D'].astype(float)
    x, y, z = s.p.T
    luma = rgb@[.30, .59, .11]
    clean = (s.height < .35) & (abs(rgb[:, 0]-rgb[:, 1]-48.) < 26.) & (maps['ORM'][:, 2] < 13)
    clean &= (luma > 140.) & (rgb[:, 1]-rgb[:, 2] > 12.)
    around = fill(s.p[clean], luma[clean, None], s.p, 6., voxel=2.)[0][:, 0]
    dark = (luma < around-17.) & ((maps['ORM'][:, 2] > 12) | (rgb[:, 0] < 178.))
    pink = (rgb[:, 1]-rgb[:, 2] < 3.) & (rgb[:, 0]-rgb[:, 1] > 18.) & (z < 965.)
    worn = (s.mat == 3) | s.spread(s.height > .35, 1)
    worn |= near(s.p, s.p[dark], 1.1) | near(s.p, s.p[pink], 6.)
    # The lace and corded edge across the back.
    worn |= (y > 20.) & (abs(x) < 112.) & (z < 956.)
    return worn


def strands(s, maps, brow=False):
    """Trace the painted chains on the approved maps.

    Return their centre lines, every texel they own and the skin under them.
    """
    rgb = maps['D'].astype(float)
    r, g, b = rgb.T
    clean = plain(s, maps) & (r > 150.) & (r-g > 18.) & (g-b > 12.) & (g-b < 46.) & (s.height < .35)
    skin = fill(s.p[clean], rgb[clean], s.p, 6., voxel=1.5)[0]
    lines = huayan_chains.trace(s, maps, skin, brow)
    return lines, huayan_chains.beside(s, lines, brow) | huayan_chains.fitting(s, brow), skin


def detached(points, stray, gold, kept, clear=2.):
    """Stray texels whose whole patch holds gold and lies clear of every kept one."""
    ids = np.flatnonzero(stray)
    group, _, seat = cells(points[ids], .4)
    pair = cKDTree(seat).query_pairs(.9, output_type='ndarray')
    link = coo_matrix((np.ones(len(pair)), pair.T), shape=(len(seat), len(seat)))
    patch = connected_components(link, directed=False)[1][group]
    touching = np.zeros(patch.max(initial=-1)+1, dtype=bool)
    touching[patch[near(points[ids], points[kept], clear)]] = True
    # A pale smear without gold is part of the painted light, not a fleck.
    touching |= np.bincount(patch, gold[ids], len(touching)) == 0
    out = np.zeros(len(points), dtype=bool)
    out[ids] = ~touching[patch]
    return out


def flecks(s, maps):
    """Find gold flecks that lie alone on bare waist skin.

    Return the texels that may change and the clean skin. Gold that touches a
    strand, a fitting or cloth cannot be told from a link, so it stays.
    """
    x, y, z = s.p.T
    waist = (z > 850.) & (z < 1085.) & (abs(x) < 185.) & ~s.shared
    kept = costume(s, maps) | strands(s, maps)[1]
    flat = waist & ~kept
    rgb = maps['D'].astype(float)
    r, g, b = rgb.T
    metal = (maps['ORM'][:, 2] > 12) | (maps['MSK'][:, 2] > 12)
    warm = np.where(flat, g-b, 0.)
    clean = flat & ~metal & (r > 150.) & (r-g > 18.) & (g-b > 12.) & (g-b < 46.)
    ids = np.flatnonzero(flat)
    local, gap = fill(s.p[clean], np.c_[rgb[clean], warm[clean]], s.p[ids], 3.4)
    bad = np.zeros(len(x), dtype=bool)
    stray = metal[ids] | (warm[ids]-local[:, 3] > 11.) | (rgb[ids]@[.3, .59, .11]
                                                         - local[:, :3]@[.3, .59, .11] > 26.)
    # Cloth has no skin beside it, and its own flecks belong to the pattern.
    stray &= (gap < 3.) & (warm[ids] > 8.)
    bad[ids] = stray
    alone = detached(s.p, bad, maps['ORM'][:, 2] > 80, kept)
    allowed = s.spread(alone, 2) & flat & (g-b > 6.) & ~(bad & ~alone)
    return allowed, clean & ~s.spread(bad, 2)


def waist(s, maps, source):
    """Fill the lone gold flecks on the waist with the skin around them."""
    allowed, clean = flecks(s, source)
    ids = np.flatnonzero(allowed)
    rgb = maps['D'].astype(float)
    target, _ = fill(s.p[clean], rgb[clean], s.p[ids], 2.6)
    maps['D'][ids] = np.rint(target+grain(s.p[ids])[:, None]*[.9, 1., .8]).clip(0, 255)
    rough = fill(s.p[clean], maps['ORM'][clean].astype(float), s.p[ids], 2.6)[0]
    rough[:, 2] = 0.
    maps['ORM'][ids] = np.rint(rough)
    maps['MSK'][ids, :3] = SKIN_MSK


def forehead(s, maps, source):
    """Remove the line under the parting. The chain below it stays as painted."""
    x, y, z = s.p.T
    brow = (z > 1508.) & (z < 1558.) & (abs(x) < 46.) & (y < -86.) & ~s.shared
    line = brow & (abs(x-1.) < 5.) & (z > 1539.) & (z < 1556.) & ~strands(s, source, True)[1]
    rgb = maps['D'].astype(float)
    middle = np.median(rgb[brow & (abs(x) < 20.) & (z > 1530.) & (z < 1540.)], axis=0)
    sound = brow & (s.mat < 2) & (abs(rgb-middle).max(1) < 26.) & ~s.spread(line, 2)
    ids = np.flatnonzero(line)
    skin = fill(s.p[sound], rgb[sound], s.p[ids], 3.2)[0]
    amount = np.minimum(ease(1538., 1541., z[ids]), ease(5., 3., abs(x[ids]-1.)))[:, None]
    maps['D'][ids] = np.rint(rgb[ids]+(skin+grain(s.p[ids])[:, None]*[1., 1.1, .9]
                                      - rgb[ids])*amount).clip(0, 255)
    for tag, value in (('N', (127.5, 127.5, 255.)), ('ORM', (245., 123., 0.)), ('MSK', SKIN_MSK)):
        old = maps[tag][ids, :3].astype(float)
        maps[tag][ids, :3] = np.rint(old+(np.array(value)-old)*amount)


def gutter(s):
    """Unclaimed padding within two texels of a chart, and its nearest texel."""
    seat = np.full((SIZE+4, SIZE+4), -1, dtype='i4')
    seat[s.row+2, s.col+2] = np.arange(len(s.row), dtype='i4')
    out = np.full((SIZE, SIZE), -1, dtype='i4')
    steps = sorted((dy*dy+dx*dx, dy, dx) for dy in range(-2, 3) for dx in range(-2, 3))
    for _, dy, dx in steps[1:]:
        near = seat[2+dy:2+dy+SIZE, 2+dx:2+dx+SIZE]
        out = np.where(out < 0, near, out)
    out[s.row, s.col] = -1
    y, x = np.nonzero(out >= 0)
    return y, x, out[y, x]


def repair(v, tri, uv, mat, sheets, source, surface=None):
    """Edit the four staged body maps in place. source holds the approved maps."""
    s = surface or Surface(v, tri, uv, mat)
    maps = {tag: sheet[s.row, s.col].copy() for tag, sheet in sheets.items()}
    skin = skinness(s, maps['D'].astype(float))*plain(s, maps)
    metal = maps['ORM'][:, 2] > 60
    for step, more in ((shoulders, ()), (seams, ()), (locks, (metal,))):
        rgb = maps['D'].astype(float)
        maps['D'][:] = np.rint((rgb+step(s, rgb, skin, *more)).clip(0., 255.))
    for step, low, high in ((ears, (-120., -92., 1405.), (120., 12., 1496.)),
                            (waist, (-190., -190., 845.), (190., 190., 1090.)),
                            (forehead, (-50., -200., 1500.), (50., -80., 1565.))):
        part, ids = s.part(low, high)
        local = {tag: maps[tag][ids] for tag in maps}
        if step is ears:
            ears(part, local)
        else:
            step(part, local, {tag: source[tag][part.row, part.col] for tag in ('D', 'ORM', 'MSK')})
        for tag in maps:
            maps[tag][ids] = local[tag]
    # Painted jewelry must leave this stage exactly as it came in.
    for brow, low, high in ((False, (-190., -190., 845.), (190., 190., 1090.)),
                            (True, (-50., -200., 1500.), (50., -80., 1565.))):
        part, ids = s.part(low, high)
        owned = strands(part, {tag: source[tag][part.row, part.col] for tag in ('D', 'ORM', 'MSK')}, brow)[1]
        if any(np.any(maps[tag][ids[owned]] != sheets[tag][part.row, part.col][owned]) for tag in maps):
            raise ValueError('Repainted jewelry on the ' + ('forehead' if brow else 'waist'))
    y, x, near = gutter(s)
    for tag, sheet in sheets.items():
        changed = np.any(maps[tag] != sheet[s.row, s.col], axis=1)
        sheet[s.row, s.col] = maps[tag]
        take = changed[near]
        sheet[y[take], x[take]] = maps[tag][near[take]]
    return s
