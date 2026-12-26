"""Opaque hair relief on the fitted resident's original tangent charts.

Pass the current body maps after pigment fixes, before saving the portrait
bake. No UV edits or changes to cards, eyes, skin or garment materials.
"""
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates

from figure import step
from finish import raster


def _scalp(i, xyz):
    """Geometric support in thousandths of fitted height from the nose."""
    x, y, z = xyz.T
    # Exclude the facial cap even where dark brows, ear cavities and beard
    # register as hair. Keep the main skull and the swept-back masses.
    front = np.maximum(step(57., 69., z), step(44., 64., y))
    side = step(30., 45., abs(x)) * step(9., 29., y)
    cap = np.maximum(front, side) * step(80., 60., abs(x))
    cap *= step(-19., -6., z) * step(-9., 12., y) * step(221., 203., y)
    # Exposed nape under bands and hats. Values follow the slant of the
    # cloth or helmet edge from side to back.
    limits = {
        1: (23., -.13), 2: (38., -.18), 6: (24., -.14), 8: (29., -.10),
        9: (28., -.04), 11: (21., -.02), 17: (23., -.37), 19: (24., -.08),
        20: (17., .01), 23: (10., -.10), 24: (20., -.05),
    }
    if i in limits:
        top, slope = limits[i]
        cap *= step(top, top-7., z - slope*(y-84.)) * step(49., 69., y)
    if i == 1:
        cap *= step(124., 112., y)
    if i == 2:
        tail = step(119., 144., y)*step(-107., -94., z)*step(2., -8., z)
        cap = np.maximum(cap, tail*step(46., 34., abs(x)))
    if i == 3:
        cap *= np.maximum(step(36., 29., z), step(76., 83., z))
        cap *= step(45., 63., y)*step(10., 14., z)
        cap *= 1. - step(87., 96., z)*step(116., 108., z)
    if i == 7:
        # A wrapped blue scarf covers all but a knot and two side locks.
        cap *= np.maximum(step(115., 129., y)*step(74., 89., z),
                          step(28., 10., z)*side*step(61., 48., y))
    if i == 9:
        cap *= step(3., 10., z)
    if i == 20:
        cap = np.maximum(cap, step(128., 144., y)*step(56., 71., z)*step(58., 45., abs(x)))
    if i == 21:
        cap *= step(42., 22., y)*step(96., 79., z)
        braid = step(-24.,-35.,x)*step(-85.,-72.,x)*step(-90.,-78.,z)
        cap = np.maximum(cap, braid*step(4.,-16.,z))
    if i == 22:
        cap *= step(77., 67., z)
        tail = step(97., 109., y)*step(-69., -54., z)*step(7., -8., z)
        cap = np.maximum(cap, tail*step(31., 23., abs(x)))
    if i == 23:
        tail = step(77., 91., y)*step(-43., -35., z)*step(0., -10., z)
        cap = np.maximum(cap, tail*step(57., 45., abs(x)))
    # A few pins and ribbons are close to hair colour. Stop before reaching
    # the narrow ties at the base of each knot.
    if i in (4, 5, 10, 12, 13, 14, 15, 16, 18):
        band = step(72., 88., y)*step(69., 81., z)
        cap *= 1. - band
    if i not in (7, 21):
        cap *= np.maximum(step(40., 52., z), step(43., 56., y))
    ear = step(22., 29., abs(x))*step(38., 30., z)*step(-28., -17., z)
    ear *= step(39., 53., y)*step(108., 97., y)
    return cap*(1. - ear)


def _mask(i, xyz, rgb, msk):
    alpha = _scalp(i, xyz)
    colour = rgb.astype('f')
    level = colour.mean(axis=1)
    # Skin and iris channels are explicit vetoes. Silver hair on the upper
    # head has very little blue-mask coverage, so retain low-chroma greys.
    alpha *= step(24., 2., msk[:, :2].max(1).astype('f'))
    chroma = np.ptp(colour, axis=1)
    silver = i in (3, 12, 14, 15, 18, 19, 22)
    neutral = step(32., 14., chroma)
    if silver:
        alpha *= neutral * step(243., 202., level)
    else:
        alpha *= neutral * step(129., 80., level) * step(29., 116., msk[:, 2].astype('f'))
    # Extra separation of the navy scarf, pink headwrap and straw brims.
    if i in (2, 6, 7, 17, 21):
        alpha *= step(22., 10., chroma)
    if i == 3:
        alpha *= step(57., 96., level)
    return alpha


def _guides(i, points, pixels):
    """Low-contrast locks follow the local tangent towards the knot or crown."""
    centre = points.mean(axis=1)
    aim = [0., 109., 92.] - centre
    if i in (1, 2, 6, 8, 9, 11, 17, 19, 20, 21, 22, 23, 24):
        aim[centre[:, 2] < 33.] = [0., 0., 1.]
    a, b = points[:, 1] - points[:, 0], points[:, 2] - points[:, 0]
    n = np.cross(a, b)
    # Reciprocal basis, omitting the common determinant before normalizing.
    s = (aim * np.cross(b, n)).sum(axis=1)
    t = (aim * np.cross(n, a)).sum(axis=1)
    vec = (pixels[:, 1] - pixels[:, 0])*s[:, None] + (pixels[:, 2] - pixels[:, 0])*t[:, None]
    vec /= np.maximum(np.linalg.norm(vec, axis=1, keepdims=True), 1.e-10)
    return vec.astype('f')


def _selection(i, f, hands, base):
    v = (hands['v'] - f.nose)*1000.
    tri = hands['tri']
    eligible = _scalp(i, v)[tri].max(axis=1) > 0.
    size = len(base['D'])
    ratio = size // len(base['MSK'])
    points = v[tri[eligible]]
    pixels = hands['uv'][eligible] * [size, -size] + [-.5, size-.5]
    guides = _guides(i, points, pixels)
    parts = []
    for j, r, c, w in raster(pixels, size):
        xyz = np.einsum('ijk,ij->ik', points[j], w)
        a = _mask(i, xyz, base['D'][r, c], base['MSK'][r//ratio, c//ratio])
        keep = a > .015
        if keep.any():
            parts.append((r[keep], c[keep], a[keep].astype('f'), guides[j[keep]]))
    if not parts:
        return None
    return tuple(np.concatenate(t) for t in zip(*parts))


def _flow(luma, weight, guide, neighbours, blur):
    # A weighted structure tensor sees parallel highlight bands as one
    # direction, even when their individual gradient signs are opposite.
    left, right, above, below = neighbours
    dx = (luma[right]-luma[left]) * np.minimum(weight[right], weight[left])
    dy = (luma[below]-luma[above]) * np.minimum(weight[below], weight[above])
    xx, yy, xy = (blur(field) for field in (dx*dx, dy*dy, dx*dy))
    denom = xx + yy + 4.
    # Double-angle encoding permits an unoriented flow (no cancellation at
    # the parting). The perpendicular to the gradient follows the hair.
    x, y = (yy-xx)/denom, -2.*xy/denom
    certainty = np.hypot(x, y)
    fallback = .48 * (1.-certainty)**2
    u, v = guide.T
    angle = .5*np.arctan2(y + fallback*2.*u*v, x + fallback*(u*u-v*v))
    return np.cos(angle), np.sin(angle), certainty


def _comb(i, rows, cols, weights, guides, luma, size):
    # Sparse neighbourhood lookup: only a small fraction of the body sheet
    # represents hair. Index zero terminates a stroke at the chart boundary.
    table = np.zeros((size+2, size+2), dtype='i')
    y, x = rows+1, cols+1
    table[y, x] = np.arange(1, len(x)+1)
    neighbours = tuple(table[y+dy,x+dx] for dy,dx in ((0,-1),(0,1),(-1,0),(1,0)))
    # Gather only tiles containing hair, with filter overlap across tiles.
    tiles = size // 64
    ids, inv = np.unique((rows//64)*tiles + cols//64, return_inverse=True)
    yy, xx = np.mgrid[-8:72,-8:72]
    gather = table[(ids[:, None, None]//tiles*64 + yy+1).clip(0,size+1),
                   (ids[:, None, None]%tiles*64 + xx+1).clip(0,size+1)]
    inner = inv, rows%64+8, cols%64+8

    def blur(field):
        array = np.r_[np.float32(0), field][gather]
        return gaussian_filter(array, (0.,2.4,2.4), truncate=3.)[inner]

    def pad(field):
        return np.r_[np.float32(0), field]

    w = pad(weights)
    dx, dy, certainty = _flow(pad(luma), w, guides, neighbours, blur)
    vx, vy = pad(dx), pad(dy)
    rng = np.random.default_rng(30881*i)
    seed = rng.standard_normal(len(x), dtype='f')
    noise = pad(seed)
    field = seed.copy()
    energy = np.ones_like(seed)
    # Line-integral convolution. Advect in both directions, choosing the
    # local sign continuously to follow bends around the ear and bun.
    length = 11 if size == 4096 else 7
    for sign in (-1., 1.):
        tx, ty = sign*dx, sign*dy
        px, py = x.astype('f'), y.astype('f')
        for k in range(length):
            px += tx
            py += ty
            j = table[np.rint(py).astype('i'), np.rint(px).astype('i')]
            direction = np.sign(tx*vx[j] + ty*vy[j])
            tx, ty = vx[j]*direction, vy[j]*direction
            a = (1.-(k/(length+.5))**2)*w[j]
            field += a*noise[j]
            energy += a*a
    field /= np.sqrt(energy)
    # Filter in the direction of travel, to avoid a staircase appearance
    # when a thin filament is nearly parallel to a row of texels.
    across, along = np.sign(dx).astype('i'), np.sign(dy).astype('i')
    h, v = abs(dx), abs(dy)
    padded = pad(field)
    def trace(side):
        u, t = x + side*across, y + side*along
        return ((1-h)*(1-v)*field + h*(1-v)*padded[table[y, u]] +
                (1-h)*v*padded[table[t, x]] + h*v*padded[table[t, u]])
    field = .46*field + .27*(trace(1)+trace(-1))
    # Lift single threads above the slower tonal rhythm of whole locks.
    support = np.maximum(.18, blur(weights))
    bands = blur(field*weights) / support
    locks = (luma - blur(luma*weights)/support).clip(-22., 22.)
    detail = (field - .84*bands) * (.63 + .7*certainty)
    ridge = pad(detail)
    left, right, above, below = neighbours
    sx = (ridge[right] - ridge[left]) * np.minimum(w[right], w[left])
    sy = (ridge[below] - ridge[above]) * np.minimum(w[below], w[above])
    return detail, sx, sy, locks


def refine(i, f, hands, base):
    """Refine the D, N and ORM body arrays in place. Return edited D texels."""
    selection = _selection(i, f, hands, base)
    if selection is None:
        return 0
    r, c, alpha, guide = selection
    col = base['D'][r,c].astype('f')
    level = col.mean(axis=1)
    size = len(base['D'])
    detail, sx, sy, locks = _comb(i, r, c, alpha, guide, level, size)
    grey = step(53., 147., level)
    gain = (4.7 + 5.7*grey) * step(0., 16., level)
    tone = 1.65*np.tanh(.68*detail)
    lift = gain * (tone + .24*np.maximum(tone, 0.)) + .235*locks
    dyed = np.rint((col + (alpha*lift)[:,None]).clip(0,255)).astype('uint8')
    base['D'][r,c] = dyed
    ratio = size // len(base['N'])
    # Average slopes over the same UV footprint in the smaller PBR maps.
    flat, index = np.unique((r//ratio)*len(base['N']) + c//ratio, return_inverse=True)

    def mean(field):
        return np.bincount(index, weights=field*alpha) / (ratio*ratio)

    y,x = np.divmod(flat, len(base['N']))
    tangent = base['N'][y,x].astype('f')/127.5 - 1.
    tangent[:,0] -= .062*mean(sx)
    tangent[:,1] += .062*mean(sy)
    tangent /= np.maximum(1.e-8, np.linalg.norm(tangent, axis=1, keepdims=True))
    base['N'][y,x] = np.rint(127.5*(tangent+1.)).clip(0,255)
    old = base['ORM'][y,x,1].astype('f')
    base['ORM'][y,x,1] = np.rint(old - mean(6. + 8.*tone)).clip(0,255)
    return np.count_nonzero((col != dyed).any(axis=1))
