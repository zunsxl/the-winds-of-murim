"""Repair the garment areas of the body atlases. Runs between the hand and face bakes.

Every edit is confined by a mask measured on the resident's own surface: position
on the figure, sampled colour and the skin and hair mask. The clean bake under
base_maps is never written, so hands.py followed by this pass gives the same file
each time. Colour work is done in Oklab to hold the hue and the painted folds.
"""
import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.spatial import cKDTree

from finish import TEXTURES, WORK, bytes_rgb, raster
from figure import step
from press import KNOBS
from roster import PEOPLE


SIZE = 2048
FORMAL = {5: .62, 9: .14, 10: .30, 11: .66, 12: .34, 13: .66, 22: .30}
# Dirt gathers where each trade kneels, sits or wades.
WORKERS = {1: 1., 2: .8, 3: 1.1, 4: .5, 6: 1., 7: .8, 8: .7, 14: .8, 15: .4, 16: .6,
           17: 1., 18: .5, 19: 1.1, 20: 1., 21: .6, 23: .8, 24: .5}

# (hue centre, half width, low z, high z, chroma gain, chroma limit, lightness shift)
# Hues are degrees in Oklab. Skin lies near 45 to 65 and is always masked out.
MUTED = {
    5: [(165, 42, .04, .84, .76, .080, .002), (345, 42, .33, .84, .80, .074, .002)],
    6: [(205, 48, .50, .86, .76, .070, -.006), (278, 34, .10, .60, .84, .066, .0)],
    18: [(335, 46, .40, .84, .76, .094, -.002), (255, 42, .04, .56, .76, .084, -.002)],
}
# Sash dyes: source hue, half width, z range, half width in x, then the new
# hue, chroma, lightness gain and how strongly the folds have faded.
SASHES = {
    1: ((20, 30), (.385, .61), .135, (56., .052, 1.02, .35)),     # tannin brown
    2: ((15, 26), (.40, .64), .135, (24., .082, 1.10, .60)),      # madder, bleached by salt
    7: ((10, 32), (.385, .66), .135, (78., .074, 1.26, .30)),       # gardenia ochre
    8: ((14, 32), (.34, .60), .20, (262., .030, .98, .25)),       # old indigo
    14: ((25, 30), (.36, .60), .16, (34., .088, 1.08, .30)),      # persimmon red
    15: ((18, 32), (.24, .66), .135, (12., .066, .90, .15)),      # dark lac
    16: ((345, 78), (.40, .66), .16, (66., .034, .96, .25)),       # walnut hull
}


def lab(rgb):
    c = np.asarray(rgb, dtype='f') / 255.
    c = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
    m = np.array([[.4122214708, .5363325363, .0514459929], [.2119034982, .6806995451, .1073969566],
                  [.0883024619, .2817188376, .6299787005]], 'f')
    n = np.array([[.2104542553, .7936177850, -.0040720468], [1.9779984951, -2.4285922050, .4505937099],
                  [.0259040371, .7827717662, -.8086757660]], 'f')
    return np.cbrt(c @ m.T) @ n.T


def rgb(values):
    n = np.array([[1., .3963377774, .2158037573], [1., -.1055613458, -.0638541728],
                  [1., -.0894841775, -1.2914855480]], 'f')
    m = np.array([[4.0767416621, -3.3077115913, .2309699292], [-1.2684380046, 2.6097574011, -.3413193965],
                  [-.0041960863, -.7034186147, 1.7076147010]], 'f')
    c = np.clip((values @ n.T) ** 3 @ m.T, 0., 1.)
    return 255. * np.where(c <= .0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - .055)


def resize(a, n, shape=None):
    h, w = shape or (n, n)
    if a.shape[:2] == (h, w):
        return a
    if a.ndim == 2:
        return np.asarray(Image.fromarray(a.astype('f')).resize((w, h), Image.Resampling.BILINEAR))
    return np.stack([resize(c, n, shape) for c in np.moveaxis(a, -1, 0)], axis=-1)


def reduce(a, k):
    h, w = a.shape[0] // k, a.shape[1] // k
    return a[:h * k, :w * k].reshape(h, k, w, k).mean(axis=(1, 3))


def broad(a, sigma):
    """A wide Gaussian on a reduced grid. The result has no detail to lose."""
    k = 8 if sigma >= 32 else 4 if sigma >= 12 else 2 if sigma >= 6 else 1
    if k == 1 or min(a.shape) < 8 * k:
        return nd.gaussian_filter(a, sigma)
    h, w = (-(-n // k) * k for n in a.shape)
    pad = np.pad(a, ((0, h - a.shape[0]), (0, w - a.shape[1])), mode='edge')
    small = nd.gaussian_filter(reduce(pad.astype('f'), k), sigma / k)
    big = Image.fromarray(small).resize((w, h), Image.Resampling.BILINEAR)
    return np.asarray(big)[:a.shape[0], :a.shape[1]]


def window(mask, margin):
    """Slices around a mask, so local repairs do not filter the whole sheet."""
    out = []
    for axis in (1, 0):
        hit = np.flatnonzero(mask.any(axis=axis))
        out.append(slice(max(0, hit[0] - margin), min(mask.shape[1 - axis], hit[-1] + margin + 1)))
    return tuple(out)


def blur(a, weight, sigma):
    """Gaussian mean of the weighted texels only, so islands do not bleed together."""
    weight = weight.astype('f')
    w = broad(weight, sigma) + 1e-5
    if a.ndim == 2:
        return broad(a * weight, sigma) / w
    return np.stack([broad(c * weight, sigma) / w for c in np.moveaxis(a, -1, 0)], -1)


class Volume:
    """Average texel values in space, so both sides of an atlas seam agree."""

    def __init__(self, points, cell, weight):
        self.low = points[weight > 0].min(axis=0) - 5. * cell
        self.cell = cell
        self.shape = tuple(np.ceil((points[weight > 0].max(axis=0) - self.low) / cell).astype(int) + 6)
        self.weight = weight

    def cells(self, points):
        return (points - self.low) / self.cell

    def spread(self, points, values, sigma):
        """Splat, blur and return a sampler together with the local support."""
        use = self.weight > 0
        u = np.rint(self.cells(points[use])).astype(np.int64)
        index = np.ravel_multi_index(tuple(u.T), self.shape)
        w = self.weight[use].astype('d')
        count = int(np.prod(self.shape))
        def field(v):
            grid = np.bincount(index, weights=v, minlength=count).reshape(self.shape)
            return nd.gaussian_filter(grid.astype('f'), sigma)
        total = field(w)
        sums = [field(w * v[use]) for v in np.atleast_2d(np.moveaxis(values, -1, 0) if values.ndim > 1 else values)]
        def sample(at):
            c = np.clip(self.cells(at), 0., np.array(self.shape) - 1.).T
            t = nd.map_coordinates(total, c, order=1)
            return np.stack([nd.map_coordinates(a, c, order=1) for a in sums], -1) / (t[:, None] + 1e-9), t
        return sample


def near(hue, centre, half):
    d = np.abs((hue - centre + 180.) % 360. - 180.)
    return step(half, half * .62, d)


class Sheet:
    def __init__(self, i, folder):
        self.i, self.p = i, PEOPLE[i - 1]
        self.path = {k: folder / f'T_SJ_{self.p.key}_{k}.png' for k in ('D', 'N', 'ORM', 'MSK')}
        self.raw = {k: np.array(Image.open(v).convert('RGB')) for k, v in self.path.items()}
        data = np.load(WORK / f'fit_{i:02d}.npz')
        self.at = np.zeros((SIZE, SIZE, 3), 'f')
        self.cover = np.zeros((SIZE, SIZE), bool)
        points = data['v'][data['tri']]
        uv = data['uv'] * [SIZE, -SIZE] + [-.5, SIZE - .5]
        for j, r, c, w in raster(uv, SIZE):
            self.at[r, c] = np.einsum('ijk,ij->ik', points[j], w)
            self.cover[r, c] = True
        # Extend positions through the gutter so that padding is edited as well.
        d, index = nd.distance_transform_edt(~self.cover, return_indices=True)
        self.at = self.at[tuple(index)]
        self.pad = d < 7
        self.inset = nd.distance_transform_edt(self.cover)
        self.colour = lab(self.raw['D'])
        self.small = resize(self.colour, SIZE)
        self.x, self.y, self.z = np.moveaxis(self.at, -1, 0)
        a, b = self.small[..., 1], self.small[..., 2]
        self.chroma = np.hypot(a, b)
        self.hue = np.degrees(np.arctan2(b, a)) % 360.
        mask = self.raw['MSK'].astype('f') / 255.
        body = np.clip(mask.sum(axis=2), 0., 1.)
        # The skin mask stops at the wrists and jaw. Bare shins, forearms, necks
        # and the source sculpt's flesh tones are caught by colour.
        flesh = near(self.hue, 48., 25.) * step(.040, .062, self.chroma) * step(.40, .52, self.small[..., 0])
        self.flesh = nd.gaussian_filter(flesh, 1.5)
        head = step(self.p.shoulder + .062, self.p.shoulder + .074, self.z)
        self.cloth = self.pad * (1. - body) * (1. - head)

    def spread(self, delta, seams=False):
        if seams:
            # Agree on one value across every UV cut through the same cloth.
            rim = self.pad & (self.inset < 22)
            flat = self.at.reshape(-1, 3)
            weight = (self.cover & (self.inset < 30) & (self.cloth > .3)).astype('f').ravel()
            sample = Volume(flat, .0034, weight).spread(flat, delta.reshape(-1, 3), 1.)
            shared, support = sample(self.at[rim])
            t = (step(20., 5., self.inset[rim]) * (support > .02))[:, None]
            delta = delta.copy()
            delta[rim] += t * (shared - delta[rim])
        self.colour += resize(delta.astype('f'), len(self.colour))
        self.small = self.small + delta

    def save(self):
        self.raw['D'] = np.rint(np.clip(rgb(self.colour), 0, 255)).astype('uint8')
        for k in ('D', 'N', 'ORM'):
            Image.fromarray(self.raw[k]).save(self.path[k], compress_level=3)


def patch(image, holes, valid, seed, scale=1):
    """Close small holes with the surrounding tone and thread from beside them."""
    if not holes.any():
        return image.astype('f')
    whole, crop = image.astype('f'), window(holes, 130 * scale)
    a, holes, valid = whole[crop], holes[crop], valid[crop]
    keep = (valid & ~holes).astype('f')
    tone = np.zeros_like(a)
    done = np.zeros(a.shape[:2], bool)
    for sigma in (3., 7., 16., 34.):
        near_ = broad(keep, sigma * scale) > .16
        take = holes & near_ & ~done
        if take.any():
            tone[take] = blur(a, keep, sigma * scale)[take]
            done |= take
    fine = a - blur(a, keep, 7. * scale)
    thread = np.zeros_like(a)
    found = np.zeros(a.shape[:2], bool)
    rng = np.random.default_rng(seed)
    yy, xx = np.nonzero(holes)
    h, n = a.shape[:2]
    for _ in range(160):
        todo = ~found[yy, xx]
        if not todo.any():
            break
        angle, far = rng.uniform(0., 2. * np.pi), rng.uniform(22., 120.) * scale
        r = (yy[todo] + round(far * np.sin(angle))) % h
        c = (xx[todo] + round(far * np.cos(angle))) % n
        good = keep[r, c] > 0
        thread[yy[todo][good], xx[todo][good]] = fine[r[good], c[good]]
        found[yy[todo][good], xx[todo][good]] = True
    done &= holes
    soft = np.clip(nd.gaussian_filter(done.astype('f'), 1.1 * scale) * 1.7, 0., 1.)
    full = np.where(done[..., None], tone + thread, a)
    whole[crop] = a + soft[..., None] * (full - a)
    return whole


def studs(s):
    if s.i not in (1, 10, 20):
        return
    for finer in ((False, True) if s.i == 20 else (False,)):
        clear_marks(s, finer)


def clear_marks(s, finer):
    """Raised brass dots and lime spatter that the sculpt left on two pairs of trousers."""
    L = s.small[..., 0]
    low, high = {1: (.150, .374), 10: (.085, .27), 20: (.17, .420)}[s.i]
    valid = (s.z < high) & (s.z > low) & (s.cloth > .5) & (np.abs(s.x) < .17) & s.cover
    if s.i == 20:
        valid &= ~((s.x > .012) & (s.x < np.where(s.z > .365, .105, .078)) & (s.z > .320) & (s.y < -.02))   # sash tails
        valid &= (s.z < .402) | ((s.y < -.02) & (np.abs(s.x) < .10))    # shirt hem
    blue = near(s.hue, 252., 40.) * step(.030, .040, s.chroma) > .4
    brass = near(s.hue, 80., 34.) * step(.034, .046, s.chroma) > .4
    if s.i == 1:
        plain = valid & (L < .43) & ~blue & (s.chroma < .045)
    elif s.i == 20:
        plain = valid & (L < .60) & ~blue & (s.chroma < .042)
    else:
        plain = valid & (L > .24) & (L < .56) & (s.chroma < .035)
    mid = blur(L, plain, 26.)
    if s.i == 1:
        marks, peak = valid & ((brass & (L > .30)) | (L > mid + .11)), .17
    elif s.i == 20:
        marks, peak = valid & (L > mid + .075), .125
        if finer:
            # Specks on a lit fold only show against their own ground.
            hat = L - nd.gaussian_filter(nd.grey_opening(L, 17), 3.)
            marks, peak, mid = valid & (hat > .085), .115, L - hat
    else:
        # Soot-black scabs near the hem. Pleat shadows are long and never as dark.
        pit = nd.grey_closing(L, 41) - L
        marks, peak, mid = valid & (L < .22) & (pit > .09), .11, L + pit
    # Coat hems, wraps, shirt and sash ends are large pieces of another cloth.
    # A mark is a small island of high contrast that lies clear of all of them.
    other = valid & (blue | (L > mid + .10)) & ((s.i == 1) & (s.z < .20))
    label, count = nd.label(nd.binary_opening(other, iterations=3))
    size = np.bincount(label.ravel(), minlength=count + 1)
    size[0] = 0
    other = (size > 2500)[label]
    tree = cKDTree(s.at[other][::5]) if other.any() else None
    label, count = nd.label(nd.binary_dilation(marks & ~other, iterations=1))
    size = np.bincount(label.ravel(), minlength=count + 1)
    keep = np.zeros(count + 1, bool)
    for k, box in enumerate(nd.find_objects(label), 1):
        if size[k] > (2600 if s.i == 10 else 5200) or size[k] < 9:
            continue
        box = tuple(slice(max(0, q.start - 11), q.stop + 11) for q in box)
        spot = label[box] == k
        # A broad pale area is a lit fold unless it is close to white.
        if np.percentile(np.abs(L - mid)[box][spot], 92) < (peak if size[k] < 900 else .34 if s.i == 1 else .24 if s.i == 20 else peak):
            continue
        if s.i == 10:
            tall, broad_ = (np.ptp(q) + 1 for q in np.nonzero(spot))
            if max(tall, broad_) > 3.2 * min(tall, broad_) and max(tall, broad_) > 30:
                continue
        gilt = s.i == 1 and brass[box][spot].mean() > .35 and s.chroma[box][spot].max() > .075
        ring = nd.binary_dilation(spot, iterations=9) & ~nd.binary_dilation(spot, iterations=3)
        ring &= s.cover[box] & (label[box] == 0)
        if s.i == 1 and (ring.sum() < 20 or plain[box][ring].mean() < (.45 if gilt else .60)):
            continue
        clear = tree is None or tree.query(s.at[box][spot].mean(axis=0))[0] > .008
        keep[k] = clear or (gilt and s.at[box][spot][:, 2].mean() < .20)
    marks = nd.binary_dilation(keep[label], iterations=3 if s.i == 1 else 2) & s.pad & ~other
    if s.i == 1:
        for *centre, radius in KNOBS:
            marks |= s.pad & (np.linalg.norm(s.at - np.array(centre, 'f'), axis=2) < .72 * radius)
    valid = plain
    print('  marks', s.i, int(keep.sum()), int(marks.sum()), flush=True)
    big = np.asarray(Image.fromarray(marks).resize((len(s.colour),) * 2, Image.Resampling.NEAREST))
    wide = np.asarray(Image.fromarray(valid).resize(big.shape, Image.Resampling.NEAREST))
    s.colour = patch(s.colour, big, wide, 90 + s.i, len(s.colour) // SIZE)
    s.small = resize(s.colour, SIZE)
    normal = patch(s.raw['N'].astype('f') / 127.5 - 1., marks, valid, 120 + s.i)
    normal /= np.maximum(np.linalg.norm(normal, axis=-1, keepdims=True), 1e-4)
    s.raw['N'] = np.asarray(bytes_rgb((normal + 1.) * 127.5)).copy()
    orm = patch(s.raw['ORM'], marks, valid, 150 + s.i)
    orm[..., 2] = np.where(marks, 0., orm[..., 2])
    s.raw['ORM'] = np.asarray(bytes_rgb(orm)).copy()


def collar(s):
    """Redraw the ragged line where the white under-collar meets the neck."""
    if s.i not in (9, 11):
        return
    # Unroll the outer surface of the neck, so the seam is one line in one image.
    data = np.load(WORK / f'fit_{s.i:02d}.npz')
    v, tri = data['v'], data['tri']
    base = s.p.shoulder - .045
    around = (v[:, 2] > base) & (v[:, 2] < base + .13) & (np.abs(v[:, 0]) < .075)
    axis = np.median(v[around & (v[:, 2] > s.p.shoulder + .02), 1])
    n, cell, wide = 1024, .00034, .054

    def unroll(p):
        x, y = p[..., 0], p[..., 1] - axis
        return np.arctan2(x, -y) * wide / cell + .5 * n, (p[..., 2] - base) / cell, np.hypot(x, y)

    u, w, r = unroll(v)
    use = around[tri].all(axis=1) & (np.ptp(u[tri], axis=1) < n / 4)
    faces, uv = tri[use], data['uv'][use]
    far = np.full((n, n), -1.)
    where = np.zeros((n, n, 2))
    for j, row, c, q in raster(np.stack((u, w), -1)[faces], n):
        out = (r[faces[j]] * q).sum(axis=1)
        np.maximum.at(far, (row, c), out)
        top = out >= far[row, c] - 1e-9
        where[row[top], c[top]] = np.einsum('ijk,ij->ik', uv[j[top]], q[top])
    big = len(s.colour)
    row = np.clip(((1. - where[..., 1]) * big).astype(int), 0, big - 1)
    col = np.clip((where[..., 0] * big).astype(int), 0, big - 1)
    c = s.colour[row, col]
    seen = far > 0
    # The beard and coat stand clear of the neck. Keep away from their outline.
    step_out = nd.maximum_filter(far, 9) - nd.minimum_filter(np.where(seen, far, 9.), 9)
    chroma = np.hypot(c[..., 1], c[..., 2])
    hue = np.degrees(np.arctan2(c[..., 2], c[..., 1])) % 360.
    skin = seen & (chroma > .046) & (near(hue, 52., 34.) > .4) & (c[..., 0] > .20)
    skin = nd.binary_opening(skin, iterations=3)
    white = seen & (c[..., 0] > .46) & (chroma < .045)
    white &= nd.uniform_filter1d(np.cumsum(skin, axis=0).astype('f'), 5, axis=1) < 6.    # pale cheeks lie above skin
    white = nd.binary_opening(white, iterations=3)
    # One smooth height per column. Flecks and notches cannot survive that.
    rows = np.arange(n)[:, None]
    top = np.where(white, rows, -1).max(axis=0)
    first = np.where(skin, rows, 9 * n).min(axis=0)
    good = (top > 0) & (np.abs(first - top) < 16)
    good &= np.abs(top - nd.median_filter(top, 31)) < 8
    x = np.flatnonzero(good)
    line = np.interp(np.arange(n), x, .5 * (top + first)[x])
    line = nd.gaussian_filter1d(line, 5.)
    trust = nd.gaussian_filter1d(nd.binary_closing(good, iterations=9).astype('f'), 3.)
    slope = np.gradient(line)
    d = (rows - line) / np.sqrt(1. + slope ** 2)    # texels above the seam
    band = step(12., 7., np.abs(d)) * step(.55, .95, trust) * step(.016, .012, step_out) * seen
    side = step(1.6, -1.6, d)
    tone_w = blur(c, nd.binary_erosion(white, iterations=4) & (d < -3.), 6.)
    tone_s = blur(c, nd.binary_erosion(skin, iterations=4) & (d > 3.), 6.)
    t = side[..., None]
    paint = tone_s * (1. - t) + tone_w * t
    # A thin contact shadow falls on the skin beneath the folded edge.
    paint[..., 0] -= .060 * np.exp(-((d - 2.2) / 1.8) ** 2)

    crop = window((np.abs(s.z - base - .065) < .065) & (np.abs(s.x) < .075) & s.pad, 8)
    k = big // SIZE
    fine = tuple(slice(q.start * k, q.stop * k) for q in crop)
    at = resize(s.at[crop], None, s.colour[fine].shape[:2])
    a, b, out = unroll(at)
    place = np.stack((b, a))
    def read(m):
        return nd.map_coordinates(m, place, order=1, mode='constant')
    amount = read(band) * step(.0030, .0016, np.abs(read(far) - out))
    amount *= step(2.25, 2.05, np.abs(a - .5 * n) * cell / wide)    # the nape is clean
    if s.i == 9:
        amount *= step(.017, .022, np.abs(at[..., 0]))    # behind the beard
    amount = amount[..., None]
    print('  collar', s.i, int(white.sum()), int(skin.sum()), int((amount > .5).sum()), flush=True)
    target = np.stack([read(paint[..., q]) for q in range(3)], axis=-1)
    s.colour[fine] += amount * (target - s.colour[fine])
    s.small = resize(s.colour, SIZE)
    part = reduce(amount[..., 0], k)[..., None]
    normal = s.raw['N'][crop].astype('f') / 127.5 - 1.
    calm = blur(normal, s.cover[crop], 3.)
    normal += .75 * part * (calm - normal)
    normal /= np.maximum(np.linalg.norm(normal, axis=-1, keepdims=True), 1e-4)
    s.raw['N'][crop] = np.asarray(bytes_rgb((normal + 1.) * 127.5)).copy()


def mute(s):
    """Calm three market dyes without draining them."""
    for centre, half, low, high, gain, limit, shift in MUTED.get(s.i, ()):
        m = near(s.hue, centre, half) * step(.014, .030, s.chroma) * s.cloth
        m = m * step(low - .012, low, s.z) * step(high + .012, high, s.z)
        m = nd.gaussian_filter(nd.maximum_filter(m, 3), 1.2)
        new = s.chroma * gain
        new = np.where(new > limit, limit + (new - limit) * .35, new)
        ratio = new / np.maximum(s.chroma, 1e-4)
        delta = np.zeros_like(s.small)
        delta[..., 1:] = s.small[..., 1:] * ((ratio - 1.) * m)[..., None]
        delta[..., 0] = shift * m
        s.spread(delta)


def sash(s):
    if s.i not in SASHES:
        return
    (centre, half), (low, high), wide, (hue, chroma, light, fade) = SASHES[s.i]
    sat = step(.07, .115, s.chroma / np.maximum(s.small[..., 0], .12)) * s.cloth
    # Folds in shadow keep their hue but little chroma, so judge it by lightness.
    m = near(s.hue, centre, half) * sat
    m = m * step(low - .01, low, s.z) * step(high + .008, high, s.z)
    m = m * step(wide + .01, wide, np.abs(s.x))
    belt = np.zeros_like(m)
    if s.i == 8:    # the bake lost the dye on his right side, but the belt runs level there
        side = step(.03, .01, s.x) * step(-.045, -.030, s.y) * (s.cloth > .5)
        belt = side * step(.5325, .5345, s.z) * step(.5690, .5670, s.z)
        m = np.maximum(m, belt)
    # Take whole folds. Isolated red flecks in a coat do not belong to the sash.
    solid = nd.gaussian_filter(m, 5.) > .42
    label, _ = nd.label(solid)
    size = np.bincount(label.ravel())
    size[0] = 0
    region = nd.binary_dilation((size > 900)[label], iterations=4) | (belt > .3)
    m = nd.gaussian_filter(np.maximum(m, nd.grey_closing(m, 9)) * region, 1.1)
    L = s.small[..., 0]
    mean = float(np.average(L, weights=m + 1e-9))
    raised = step(-.05, .09, L - blur(L, np.maximum(m, 1e-4), 22.))
    c = chroma * (.55 + .45 * np.clip(L / mean, .3, 1.5)) * (1. - fade * .45 * raised)
    target = np.stack((L * light + .028 * fade * raised,
                       c * np.cos(np.radians(hue)), c * np.sin(np.radians(hue))), axis=-1)
    delta = (target - s.small) * m[..., None]
    print('  sash', s.i, int((m > .5).sum()), round(mean, 3), flush=True)
    s.spread(delta)


def exposure(s):
    """Hems, cuffs, knees and seat against the sheltered collar and chest."""
    f = s.p
    ax = np.abs(s.x)
    hem = step(.30, .06, s.z)
    knee = np.exp(-((s.z - .275) / .045) ** 2) * step(.02, -.03, s.y)
    seat = np.exp(-((s.z - .475) / .05) ** 2) * step(.02, .06, s.y) * step(.19, .15, ax)
    cuff = step(.20, .30, ax) * step(f.shoulder - .20, f.shoulder - .12, s.z)
    dirty = np.clip(np.maximum.reduce([hem, .85 * knee, .75 * seat, .8 * cuff]), 0., 1.)
    clean = step(f.waist + .03, f.waist + .12, s.z) * step(.20, .13, ax)
    return dirty, clean


def soil(s):
    """Thin the uniform blotches. Keep what follows a fold, the weave and any pattern."""
    cloth = s.cloth * (1. - np.clip(1.3 * s.flesh, 0., 1.))
    w = np.maximum(cloth * s.cover, 1e-4)
    high, low = blur(s.small, w, 3.2), blur(s.small, w, 30.)
    mid = high - low
    normal = s.raw['N'].astype('f') / 127.5 - 1.
    gy, gx = np.gradient(normal[..., 1])[0], np.gradient(normal[..., 0])[1]
    curve = gx - gy
    feature = []
    for a in (curve, s.raw['ORM'][..., 0] / 255., normal[..., 0], normal[..., 1]):
        feature.append(blur(a, w, 3.2) - blur(a, w, 30.))
    feature.append(blur(curve, w, 9.) - blur(curve, w, 30.))
    X = np.stack(feature, axis=-1)
    pick = (cloth > .8) & s.cover & (np.abs(mid[..., 0]) < .12)
    A = X[pick]
    scale = A.std(axis=0) + 1e-6
    A = A / scale
    fit = np.linalg.solve(A.T @ A + .002 * len(A) * np.eye(A.shape[1]), A.T @ mid[..., 0][pick])
    fold = (X / scale) @ fit
    # The inspector's damask carries its blotches in the relief as well.
    rest = mid[..., 0] - (.45 if s.i == 9 else 1.) * fold
    dirty, clean = exposure(s)
    if s.i in FORMAL:
        k = np.full(rest.shape, FORMAL[s.i], 'f') + .30 * dirty * (1. - FORMAL[s.i])
        grime = .20 * dirty
    else:
        amount = WORKERS[s.i]
        k = .74 - .34 * clean + .34 * amount * dirty
        grime = amount * dirty
    # Strong marks are seams, trim, embroidery or a deep pleat, not dust.
    dust = np.exp(-(rest / (.13 if s.i == 9 else .075)) ** 2) * cloth
    stain = np.exp(-(np.hypot(mid[..., 1], mid[..., 2]) / .035) ** 2) * cloth
    delta = np.zeros_like(s.small)
    delta[..., 0] = (k - 1.) * rest * dust
    delta[..., 1:] = ((np.minimum(k, 1.) - 1.) * stain)[..., None] * mid[..., 1:]
    # Silt settles in uneven tide marks rather than as an even tint.
    rng = np.random.default_rng(6101 + s.i)
    cells = [nd.map_coordinates(rng.standard_normal((q, q, q)).astype('f'),
                                np.stack([(s.at[..., a] * r + .5 * q) % (q - 1) for a in range(3)]), order=1)
             for q, r in ((24, 21.), (40, 58.))]
    tide = step(-.5, 1.1, cells[0] + .55 * cells[1])
    g = grime * cloth * tide
    delta[..., 0] += g * (.040 * (.50 - low[..., 0]) - .016)
    delta[..., 1] += g * .25 * (.012 - low[..., 1])
    delta[..., 2] += g * .30 * (.034 - low[..., 2])
    s.spread(delta, seams=True)
    rough = s.raw['ORM'].astype('f')
    rough[..., 1] += 255. * (.035 * g - .012 * clean * cloth * (s.i in FORMAL))
    s.raw['ORM'] = np.asarray(bytes_rgb(rough)).copy()


def repair(i, folder=None):
    s = Sheet(i, folder or TEXTURES / PEOPLE[i - 1].key)
    studs(s)
    collar(s)
    mute(s)
    sash(s)
    soil(s)
    s.save()
    print('COSTUME', s.p.stem, len(s.colour), flush=True)


if __name__ == '__main__':
    import argparse
    from concurrent.futures import ProcessPoolExecutor
    from shutil import copy2
    ap = argparse.ArgumentParser(description='Preview the garment pass on copies of the clean bake.')
    ap.add_argument('ids', type=int, nargs='*', default=list(range(1, 25)))
    ap.add_argument('--workers', type=int, default=2)
    args = ap.parse_args()
    out = WORK / 'costume'
    jobs = []
    for n in args.ids:
        key = PEOPLE[n - 1].key
        (out / key).mkdir(parents=True, exist_ok=True)
        for q in (WORK / 'base_maps' / key).glob('*.png'):
            copy2(q, out / key / q.name)
        jobs.append(out / key)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(repair, args.ids, jobs))
