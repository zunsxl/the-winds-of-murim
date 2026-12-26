"""Clean the skin of each resident without flattening the face.

The painted light and shade give the faces their depth and stay. Two settings
hold the strength of the pass: STAIN pulls strong orange, red and magenta
patches towards the hue of the skin around them at the same lightness, and
RELIGHT lifts shade out of the colour. Smears are lifted by name in LOCAL.
Colour is measured on the welded surface, so both atlases and every UV island
receive the same correction.

Distances are thousandths of standing height from the nose, on the native mesh.
"""
import numpy as np
from PIL import Image, ImageFilter
from scipy.ndimage import gaussian_filter
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from brows import TRACES
from cornea import LANDMARKS, contours
from figure import step
from finish import raster
from mouth import LIPS
from nose_focus import _NARES
from whiskers import BEARD, MOUSTACHE


# Share of the painted shading to remove, 0 (the original face) to 1 (flat).
RELIGHT = 0.
# Share of the excess colour in a stain to remove.
STAIN = .65
# Less for faces whose ruddy colour is their own, or whose shade turns khaki.
RUDDY = {5: .42, 6: .25}
# Colour bled over the skin from beside it. Front ellipses, cleared in full.
BLEED = {7: ((33., 5., 11., 17.),)}
# Smears whose darkness is a fault. Front ellipses with their own share.
LOCAL = {1: ((-21., -17., 6.5, 6., .55),), 18: ((8., -9., 10., 7., .95),)}

LUMA = np.array([.30, .59, .11], dtype='f')
UNIT = 256. / 110.
# Lightness quantile of the lit cheeks and forehead that stands for the
# complexion. Faces below a deep brim have few lit samples.
LEVEL = {2: .74, 6: .93, 17: .70}
# Highlights lift the lit samples above the pigment. Log lightness.
SHEEN = .10
# More for faces in the shade of a brim, whose lit samples are few and hot.
WEATHER = {1: .04, 2: .12, 6: .17, 7: .05, 16: .04, 17: .08, 20: .06, 23: .05}
# Lowest exposed neck or chest skin before straw or cloth of a similar hue.
HEM = {2: -78., 3: -165., 6: -140., 8: -78., 14: -112., 16: -47., 19: -96.,
       21: -100., 23: -74.}
# Height below which the exposed neck lies between two sides, on x.
SPAN = {1: (-46., -36.5, 40.), 2: (-38., -36., 34.), 3: (-62., -40., 36.),
        8: (-40., -54., 36.),
        15: (-65., -28., 17.), 16: (-41., -30., 14.), 21: (-52., -32., 23.), 23: (-36., -34., 27.)}
# Skin that stays distinct from a beige or red headcloth.
WARMTH = {1: (.25, .33, .28), 20: (.15, .24, .45)}
# Depth and height below which a hanging beard covers the front.
BEARDED = {3: (40., -28.), 8: (40., -38.), 9: (40., -40.), 14: (41., -22.),
           19: (46., -34.), 22: (46., -32.), 24: (43., -36.)}
# Skin the colour key misses, bleached by the source's rim light, stained by
# the blue bounce or lost in black shade. Side (-1, 1) with depth and height,
# or 0 for the front with x and height, then radii. True covers black shade.
MISSED = {
    1: ((-1, 45, 10, 17, 20, 0), (-1, 33, 28, 9, 13, 0), (-1, 48, -38, 24, 16, 1),
        (1, 38, 20, 16, 12, 0), (0, -33, -66, 13, 26, 1), (0, -14, -55, 9, 7, 1),
        (0, -36, 35, 8, 14, 0), (0, -38, -2, 7, 20, 0), (0, -8, 26, 4, 4, 1), (0, 22, 43, 13, 6, 0),
        (0, 1, -9, 6, 3.5, 1), (-1, 64, -6, 9, 10, 0), (-1, 47, -48, 11, 5, 1),
        (0, -15, -48, 8, 8, 1), (-1, 76, -6, 9, 7, .8)),
    2: ((0, -28, -47, 10, 12, 1), (-1, 74, -14, 5, 8, 1), (-1, 78, -28, 6, 9, 1)),
    3: ((-1, 45, 17, 13, 11, 0), (1, 43, 17, 14, 13, 0)),
    4: ((0, 33, 34, 5, 3, 1), (0, -17, 48, 13, 16, 0), (-1, 33, 13, 10, 10, 0)),
    5: ((0, -33, 30, 11, 14, 0), (0, -12, -40, 8, 8, 1), (-1, 31, 14, 13, 13, 0), (0, 14, 46, 11, 14, 0),
        (-1, 46, 6, 16, 12, 0)),
    6: ((1, 52, -3, 20, 27, 0), (1, 100, -8, 16, 18, 0), (0, -6, 51, 40, 16, 1), (0, -32, 40, 13, 8, 0),
        (0, 31, 40, 10, 9, 0), (0, 38, 26, 8, 16, 0), (0, 28, -44, 8, 12, 0), (0, -41, -72, 8, 12, 1), (1, 92, -24, 13, 12, 0), (0, -34, 43, 14, 7, 1),
        (0, -17, -3, 5, 3, .8)),
    7: ((0, 12, 45, 11, 15, 0), (1, 68, -44, 13, 11, 0)),
    8: ((-1, 45, 12, 14, 16, 0), (-1, 52, -15, 13, 18, 0), (-1, 48, -55, 15, 10, 1),
        (1, 42, 17, 13, 12, 0), (0, -5, 47, 8, 8, 0), (0, -19, -64, 6, 6, 1), (0, -47, 3, 5, 16, 1), (-1, 60, -30, 10, 7, .8),
        (-1, 45, -13, 6, 13, .6)),
    11: ((1, 48, -12, 12, 14, 0), (1, 67, 17, 12, 17, 1)),
    12: ((1, 38, 14, 20, 19, 0),),
    13: ((0, 13, 47, 11, 15, 0),),
    14: ((0, 19, 46, 16, 9, 0),),
    15: ((-1, 48, 8, 14, 17, 0), (-1, 58, -12, 16, 19, 0), (-1, 78, -35, 18, 21, 0),
         (-1, 33, 32, 10, 10, 0), (0, 12, 52, 9, 8, 0), (-1, 62, -48, 7, 7, 1),
         (0, 13.5, -60, 6, 10, 0)),
    16: ((0, 8, 55, 15, 15, 0), (0, 5, 43, 13, 13, 0), (0, 17, 40, 10, 9, 0), (0, -4, -38, 12, 5, 1),
         (0, 0, -4.5, 6, 2.5, 1), (0, -30, -26, 9, 8, .7)),
    17: ((-1, 42, -2, 21, 17, 0), (-1, 53, -8, 13, 13, 0), (-1, 94, -32, 8, 10, 1)),
    18: ((0, -25, 52, 17, 19, 0), (1, 72, -28, 13, 12, 0), (-1, 38, 20, 7, 21, 0), (0, 24, 30.5, 8, 4, .6)),
    19: ((1, 45, -20, 15, 17, 0),),
    20: ((-1, 45, 15, 18, 21, 0), (-1, 52, -5, 17, 21, 0), (-1, 60, -45, 18, 22, 1),
         (-1, 95, -20, 20, 26, 0), (-1, 75, 12, 16, 19, 0), (1, 95, -20, 20, 26, 0),
         (1, 80, 12, 13, 23, 0), (0, -38, -45, 13, 24, 1), (0, -36, -70, 20, 18, 1),
         (0, -3, -53, 18, 15, 1), (0, -33, 32, 10, 14, 0), (0, 20, 39, 12, 6, 0),
         (-1, 70, -13, 9, 16, .9), (-1, 100, -42, 10, 8, 0),
         (0, -44, -68, 10, 14, 1), (0, -43, -39, 5, 11, .9)),
    22: ((-1, 54, -20, 12, 13, .85), (-1, 50, 0, 15, 22, 0), (-1, 42, 12, 10, 12, 0), (1, 55, -20, 13, 13, 0)),
    23: ((1, 41, 8, 8, 17, 0), (1, 45, -18, 11, 10, 0), (0, 18, -62, 9, 14, 1)),
    24: ((1, 40, 22, 16, 14, 0), (0, -17, 45, 13, 9, 0)),
}


# Hair of a skin-like brown, lying flat on the forehead. Front ellipses.
LOCKS = {7: ((-26., 46., 12., 17.),), 17: ((41.5, 47., 4.5, 14.),),
         14: ((33., -20., 7., 8.), (-42., -27., 9., 8.)),
         19: ((30., -30., 6., 10.), (-32., -30., 7., 10.))}
# A loose lock and the tie of a scarf, as lines over the face.
STRAPS = {2: ((-42, -5), (-24, -27), (-15, -37), (-4, -43), (0, -48), (0, -43), (13, -38),
              (27, -26), (37, -13), (50, 9)),
          16: ((-38, 21), (-34, 5), (-29, -11))}


def encode(rgb):
    """Log lightness and two log chroma ratios. A shadow is a plain offset."""
    p = np.log(np.maximum(rgb, 0.) + 4.)
    light = p @ LUMA
    return np.stack((light, p[..., 0]-p[..., 1], p[..., 1]-p[..., 2]), -1)


def decode(code):
    light, a, b = np.moveaxis(code, -1, 0)
    g = light - LUMA[0]*a + LUMA[2]*b
    return np.exp(np.stack((g+a, g, g-b), -1)) - 4.


def likeness(i, code):
    """Colour key for skin at any exposure, from highlight to deep shade."""
    light, a, b = np.moveaxis(code, -1, 0)
    lo, hi, ratio = WARMTH.get(i, (.13, .23, .10))
    key = step(lo, hi, a) * step(1.2, .98, a) * step(.0, .07, b-ratio*a)
    return key * step(.60+.6*a, .36+.6*a, b) * step(np.log(13.), np.log(27.), light)


def portrait(points):
    """Thousandths of height to the 256-unit frontal chart."""
    return 128. + points[:, 0]*UNIT, 128. - points[:, 2]*UNIT


def _inside(poly, x, y):
    result = np.zeros(x.shape, dtype=bool)
    for (ax, ay), (bx, by) in zip(poly, poly[1:]+poly[:1]):
        if ay != by:
            result ^= ((ay > y) != (by > y)) & (x < (bx-ax)*(y-ay)/(by-ay) + ax)
    return result


def nostrils(i, x, y):
    """The openings are dark at any exposure and take no correction."""
    result = np.zeros_like(x)
    for cx, cy, width, _ in _NARES[i-1]:
        r = np.hypot((x-cx)/(width*1.1+1.), (y-cy)/(2.6+.16*width))
        result = np.maximum(result, step(1.35, .75, r))
    return result


def features(i, x, y):
    """Coverage of eyes, lips, brows and facial hair in the frontal chart."""
    eyes, brow = np.zeros_like(x), np.zeros_like(x)
    for lx, ly, rx, ry in LANDMARKS[i][:2]:
        u = (x-(lx+rx)/2) / ((rx-lx)*.60)
        v = (y-(ly+ry)/2 - (ry-ly)*.5*u.clip(-1., 1.)) / 11.5
        eyes = np.maximum(eyes, step(1.35, .85, u*u+v*v))
    for start, end, radius, *arc in TRACES[i]:
        t = (x-start)/(end-start)
        line = np.interp(t, np.linspace(0., 1., 5), arc)
        brow = np.maximum(brow, step(radius+3.2, radius+.6, abs(y-line)) *
                          step(-.05, .02, t)*step(1.06, .98, t))
    a, b, seam, top, bottom, _ = LIPS[i]
    line = np.interp(x, np.linspace(a, b, 7), seam)
    # Leave the corners to the skin. They hold shade, not vermilion.
    full = np.sqrt(np.maximum(0., 1.-((x-(a+b)/2.)/((b-a)*.49))**2))
    lips = step(0., .3, full)*step(-top*full-3.5, -top*full, y-line)
    lips *= step(bottom*full+3.5, bottom*full, y-line)
    hair = np.zeros(x.shape, dtype='f')
    for poly in ([MOUSTACHE[i]] if i in MOUSTACHE else []) + BEARD.get(i, []):
        hair = np.maximum(hair, _inside(poly, x, y))
    if i in (1, 16):
        # Stubble on the chin. Half of its darkness is shade.
        r = np.hypot((x-129.)/40., (y-(227. if i == 1 else 197.))/17.)
        hair = np.maximum(hair, .55*step(1.25, .55, r))
    return eyes, lips, brow, hair.astype('f')


# A dot and a drawn contour left by the source, smoothed away on the chart.
SPOTS = {8: ((2.3, -17., 2.6, 2.3), (34.8, -21., 4.6, 9.))}


HAIRLINES = 5, 10, 13, 17, 18


def strands(i, x, z):
    """Hair and cloth lying over the skin, in thousandths of height."""
    result = np.zeros_like(x)
    for a, b, ra, rb in LOCKS.get(i, ()):
        result = np.maximum(result, step(1.1, .9, np.hypot((x-a)/ra, (z-b)/rb)))
    line = np.array(STRAPS.get(i, ()), dtype=float)
    for a, b in zip(line, line[1:]):
        t = np.clip(((x-a[0])*(b[0]-a[0]) + (z-a[1])*(b[1]-a[1]))/((b-a)**2).sum(), 0., 1.)
        away = np.hypot(x-a[0]-t*(b[0]-a[0]), z-a[1]-t*(b[1]-a[1]))
        result = np.maximum(result, step(4., 2.4, away))
    if i == 2:
        result = np.maximum(result, step(1.15, .85, np.hypot((x+3.)/8., (z+53.)/10.)))
    return result


def missed(i, q):
    """Weights on the traced patches, and on those in black shade."""
    plain, deep = np.zeros(len(q)), np.zeros(len(q))
    for side, a, b, ra, rb, dark in MISSED.get(i, ()):
        u = q[:, 1] if side else q[:, 0]
        r = np.hypot((u-a)/ra, (q[:, 2]-b)/rb)
        w = step(1., .72, r)*(side*q[:, 0] > 14. if side else q[:, 1] < 84.)
        plain = np.maximum(plain, w)
        deep = np.maximum(deep, w*dark)
    return plain, deep


def pixels(i, code, known, deep):
    """Skin key per texel. `known` marks skin the hue alone cannot identify."""
    key = likeness(i, code)
    lit = step(np.log(40.), np.log(80.), code[..., 0])
    return np.maximum(np.maximum(key, known*lit), deep)


def vertex_colour(i, data, image, near, known, deep):
    """Mean skin colour around each welded vertex and the share of skin."""
    if len(image) > 2048:
        image = image[::2, ::2]
    size, tri, count = len(image), data['tri'], len(near)
    ids = np.flatnonzero(near[tri].all(1))
    total, weight, area = np.zeros((count, 3)), np.zeros(count), np.zeros(count)
    for j, r, c, w in raster(data['uv'][ids]*[size, -size] + [-.5, size-.5], size):
        t = tri[ids[j]]
        code = encode(image[r, c, :3].astype('f'))
        key = pixels(i, code, (known[t]*w).sum(1), (deep[t]*w).sum(1)) + 1.e-4
        for k in range(3):
            area += np.bincount(t[:, k], w[:, k], count)
            share = w[:, k]*key
            weight += np.bincount(t[:, k], share, count)
            for channel in range(3):
                total[:, channel] += np.bincount(t[:, k], share*code[:, channel], count)
    return total/np.maximum(weight, 1.e-9)[:, None], weight/np.maximum(area, 1.e-6), ids


def vertex_normals(points, tri):
    a, b, c = points[tri].transpose(1, 0, 2)
    n = np.cross(b-a, c-a)
    total = np.zeros_like(points)
    for col in tri.T:
        for k in range(3):
            total[:, k] += np.bincount(col, n[:, k], len(points))
    return total/np.maximum(np.linalg.norm(total, axis=1, keepdims=True), 1.e-12)


class Skin:
    """Skin coverage and low-frequency colour on one resident's head."""

    def __init__(self, i, f, data, image):
        self.i, self.tri, self.uv = i, data['tri'], data['uv']
        q = self.q = (f.v - f.nose)*1000.
        x, y, z = q.T
        hem = HEM.get(i, -135.)
        near = (abs(x) < 72.) & (z > hem-12.) & (z < 72.) & (y < 108.)
        if i in SPAN:
            top, left, right = SPAN[i]
            near &= (z > top) | ((x > left) & (x < right))
        if i == 4:
            # The scarf stands in front of her neck at every height.
            near &= (z > -33.) | (y > 44.+.4*abs(x))
        if i == 17:
            # Grey locks hang over the top of her ear.
            near &= (x > -55.) | (z < -4.) | (y > 64.)
        near &= (z > -72.) | (abs(x) < 40.+.25*np.maximum(0., -z-72.))
        u, v = portrait(q)
        eyes, lips, brow, hair = features(i, u, v)
        front = y < 46.
        if i in BEARDED:
            depth, drop = BEARDED[i]
            chin = (abs(x) < 22.) & (z > -34.)
            if i == 19:
                chin |= (abs(x) > 10.) & (abs(x) < 27.) & (z > -41.)
            hair = np.maximum(hair*front, (y < depth) & (z < drop) & ~chin)
        hair = np.maximum(hair*front, strands(i, x, z)*front)
        if i == 11:
            # Half of his brows is a solid tone that would lift with the skin.
            hair = np.maximum(hair, brow*front)
        holes = nostrils(i, u, v)*(y < 30.)
        self.damp = 1.-front*np.maximum(.55*lips, .85*holes)
        # Bright, washed-out skin loses its hue. Inside the face only the
        # traced hair, eyes and dark pixels can still be something else.
        inner = step(39., 33., abs(x))*step(-46., -40., z)*step(31., 25., z)*front*(1.-hair)
        patch, self.deep = missed(i, q)
        self.deep *= 1.-brow*front*(i != 4)
        self.known = np.maximum(inner, patch)*(1.-hair)
        self.code, skin, self.faces = vertex_colour(i, data, image, near, self.known, self.deep)
        skin *= near*step(hem-10., hem, z)*(1.-hair*(y < 46.))
        self.member = self._connected(skin, near)
        self.clear = self.member*(1.-front*np.maximum.reduce((eyes, lips, brow, holes)))
        self.normal = vertex_normals(q, self.tri)
        self.near = near

    def _connected(self, skin, near):
        keep = skin > .35
        edges = np.concatenate([self.tri[:, [a, b]] for a, b in ((0, 1), (1, 2), (2, 0))])
        edges = edges[keep[edges].all(1)]
        graph = csr_matrix((np.ones(len(edges)), edges.T), shape=(len(skin),)*2)
        label = connected_components(graph, directed=False)[1]
        centre = np.flatnonzero(keep & (np.linalg.norm(self.q-[0., 8., -8.], axis=1) < 26.))
        face = np.bincount(label[centre]).argmax()
        inside = label == face
        # Ears often sit behind a lock or strap, apart from the cheek.
        side = keep & (abs(self.q[:, 0]) > 34.) & (abs(self.q[:, 2]) < 32.) & (self.q[:, 1] > 25.)
        count = np.bincount(label[side], minlength=label.max()+1)
        inside |= (count > 40)[label] & keep
        # So does the chin between a moustache and a beard.
        inside |= keep & (abs(self.q[:, 0]) < 27.) & (self.q[:, 1] < 40.) & (self.q[:, 2] < -13.)
        return skin*inside

    def smooth(self, values, weight, width):
        """Normalised blur over the surface, held apart across thin folds."""
        ids = np.flatnonzero(self.near)
        src = ids[weight[ids] > .02]
        tree, points = cKDTree(self.q[src]), self.q[ids]
        k = min(len(src), 160 if width < 5. else 420)
        dist, j = tree.query(points, k=k, distance_upper_bound=3.*width, workers=1)
        hit = j < len(src)
        j = np.where(hit, j, 0)
        facing = np.einsum('ij,ikj->ik', self.normal[ids], self.normal[src[j]])
        w = np.where(hit, np.exp(-.5*(np.where(hit, dist, 0.)/width)**2), 0.)
        w *= weight[src[j]]*step(-.35, .55, facing)
        total = w.sum(1)
        out = np.zeros((len(self.q),) + values.shape[1:])
        out[ids] = np.einsum('ij,ijk->ik', w, values[src[j]])/np.maximum(total, 1.e-9)[:, None]
        support = np.zeros(len(self.q))
        support[ids] = total
        return out, support


def complexion(skin):
    """One colour for the exposed cheeks and forehead, clear of highlights."""
    x, y, z = skin.q.T
    lit = (skin.clear > .8) & (abs(x) < 34.) & (y < 34.) & (z > -36.) & (z < 34.)
    code = skin.code[lit]
    level = np.quantile(code[:, 0], LEVEL.get(skin.i, .62))
    near = np.exp(-.5*((code[:, 0]-level)/.10)**2)
    tone = [level]
    for k in (1, 2):
        order = np.argsort(code[:, k])
        share = np.cumsum(near[order])
        tone.append(code[order[np.searchsorted(share, share[-1]*.5)], k])
    tone[0] -= SHEEN + WEATHER.get(skin.i, 0.)
    return np.array(tone)


def relight(i, x, z):
    """Share of the shade to lift at a point on the front of the face."""
    share = np.full_like(x, RELIGHT)
    for a, b, ra, rb, amount in LOCAL.get(i, ()):
        share = np.maximum(share, amount*step(1.15, .55, np.hypot((x-a)/ra, (z-b)/rb)))
    return share


def stain(i, code, tone, x, z):
    """Chroma beyond what skin takes on in shade, as an offset to remove."""
    share = RUDDY.get(i, STAIN)
    for a, b, ra, rb in BLEED.get(i, ()):
        share = share + (1.-share)*step(1.15, .6, np.hypot((x-a)/ra, (z-b)/rb))[..., None]
    shade = (tone[0]-code[..., 0]).clip(0., 1.4)
    out = np.zeros_like(code)
    out[..., 1] = (code[..., 1]-tone[1]-.05-.08*shade).clip(0.)
    out[..., 2] = (code[..., 2]-tone[2]-.05-.10*shade).clip(0.)
    # Red with too little yellow reads as magenta.
    out[..., 2] -= step(.03, .12, code[..., 1]-tone[1])*(tone[2]-.10-code[..., 2]).clip(0.)
    return -share*out


def temper(code, tone, flush=.08):
    """Hold back the orange of a shadow. Blood reddens, but never yellows."""
    code[..., 1] -= .8*np.maximum(0., code[..., 1]-tone[1]-flush)
    code[..., 2] -= .8*np.maximum(0., code[..., 2]-tone[2]-.03)


def unblue(code, amount):
    """The sky's blue bounce belongs neither to skin nor to grey hair."""
    code[..., 2] += .9*amount*np.maximum(0., .02-code[..., 2])


def _trend(skin):
    """Chroma that shade alone adds, as a line in log lightness."""
    good = skin.clear > .7
    light = skin.code[good, 0]
    rows = np.column_stack((np.ones_like(light), light))
    fits = []
    for k in (1, 2):
        value, w = skin.code[good, k], np.ones_like(light)
        for _ in range(6):
            fit = np.linalg.lstsq(rows*w[:, None], value*w, rcond=None)[0]
            w = 1./np.sqrt(1.+((value-rows@fit)/.06)**2)
        fits.append(min(0., fit[1]))
    return np.array(fits)


def roots(skin):
    """Share of the shade to leave where the hair overhangs the forehead.

    The strip under it is seen through short painted hairs. Lifted to full
    light it would read as a bright gap between the forehead and the hair.
    """
    if skin.i not in HAIRLINES:
        return 0.
    x, y, z = skin.q.T
    hair = skin.near & (skin.member < .3) & (skin.code[:, 0] < np.log(75.)) & (z > 24.)
    gap = cKDTree(skin.q[hair]).query(skin.q)[0]
    return .85*step(9., 2., gap)*step(24., 36., z + .35*abs(x))


def correction(skin, tone):
    """Per-vertex offset in log colour that carries the skin to `tone`."""
    fine, support = skin.smooth(skin.code, skin.clear, 3.1)
    wide, reach = skin.smooth(skin.code, skin.clear, 8.5)
    blend = step(.4, 3., support)[:, None]
    low = wide + blend*(fine-wide)
    flat = low - tone
    # What remains once shade is accounted for is blood and sun. Real flush
    # sits on both cheeks, so take the part that both sides agree on.
    slope = _trend(skin)
    pigment = flat[:, 1] - slope[0]*flat[:, 0]
    mirror = cKDTree(skin.q[skin.near]).query(skin.q*[-1., 1., 1.])[1]
    pigment = np.minimum(pigment, pigment[skin.near][mirror])
    x, y, z = skin.q.T
    flush = pigment.clip(0., .11)*step(44., 30., abs(x))*step(46., 30., y)
    flush *= step(-38., -22., z)*step(22., 8., z)
    keep = np.column_stack((.07*flat[:, 0].clip(-.6, .3), .8*flush, np.zeros_like(flush)))
    delta = keep - flat
    # The bowl of the ear is deep enough to stay dim under any light.
    ear = step(38., 44., abs(x))*step(40., 52., y)*step(-24., -14., z)
    delta[:, 0] = delta[:, 0].clip(-.42, 1.5)*(1.-.45*ear*(delta[:, 0] > 0.))
    delta[:, 1:] = delta[:, 1:].clip(-.8, .7)
    delta[:, 0] -= delta[:, 0].clip(0.)*roots(skin)
    share = relight(skin.i, x, z)*(y < 46.)
    delta = share[:, None]*delta + (1.-share[:, None])*stain(skin.i, low, tone, x, z)
    delta *= (skin.damp*step(.02, .4, reach))[:, None]
    member = skin.smooth(skin.member[:, None], skin.near.astype(float), 1.5)[0][:, 0]
    return delta, step(.12, .75, member)


def settle(i, f, data, image, tone=None, front=False):
    """Return the atlas with its skin on one tone, the skin mask and its texels.

    `front` limits the work to what the frontal chart can see.
    """
    size = len(image)
    skin = Skin(i, f, data, image)
    if tone is None:
        tone = complexion(skin)
    delta, member = correction(skin, tone)
    out = image[..., :3].astype('f')
    mask = np.zeros((size, size), dtype='f')
    ids = skin.faces[(member[skin.tri[skin.faces]] > 0.).any(1)]
    if front:
        mid = skin.q[skin.tri[ids]].mean(1)
        ids = ids[(abs(mid[:, 0]) < 60.) & (mid[:, 1] < 64.) & (abs(mid[:, 2]) < 60.)]
    # Read hue over a few texels. Compression noise in the darks is not hair.
    broad = Image.fromarray(np.rint(out).astype('uint8')).filter(
        ImageFilter.BoxBlur(size/2048.*1.6))
    broad = np.asarray(broad)
    points = skin.uv[ids]*[size, -size] + [-.5, size-.5]
    done = np.zeros((size, size), dtype=bool)
    for j, r, c, w in raster(points, size):
        t = skin.tri[ids[j]]
        code = encode(image[r, c, :3].astype('f'))
        amount = (member[t]*w).sum(1)
        inner = (skin.known[t]*w).sum(1)
        deep = (skin.deep[t]*w).sum(1)
        key = pixels(i, encode(broad[r, c].astype('f')), inner, deep)
        shift = np.einsum('ijk,ij->ik', delta[t], w)
        # Black shade holds more noise than pigment. Damp what it lifts.
        noise = key*step(np.log(46.), np.log(22.), code[:, 0])
        noise *= step(.2, .4, (skin.damp[t]*w).sum(1))
        # Hairs over skin sit in the same shade. Lift them part of the way.
        code += shift*(amount*(key + .3*inner*(1.-key)))[:, None]
        # A texel lit at a hard edge must not overshoot the complexion.
        top = np.maximum(tone[0]+.13, code[:, 0]-shift[:, 0].clip(0.)*amount*key)
        over = np.maximum(0., code[:, 0]-top)
        code[:, 0] -= RELIGHT*over*.85
        code += RELIGHT*(tone - code)*(np.maximum(.72*noise, .85*deep)*amount)[:, None]
        raw = code.copy()
        temper(raw, tone)
        unblue(code, amount)
        lip = step(.95, .6, (skin.damp[t]*w).sum(1))
        code += RELIGHT*(raw-code)*(amount*(1.-lip)*np.maximum(key, step(.10, .22, code[:, 1])))[:, None]
        out[r, c] = decode(code)
        mask[r, c] = amount*key
        done[r, c] = True
    _pad(out, mask, done, skin, ids, size)
    return out.clip(0., 255.), mask, done


def _pad(out, mask, done, skin, ids, size):
    """Carry the correction into the gutters used by bilinear filtering."""
    used = np.zeros((size, size), dtype=bool)
    far = np.ones(len(skin.tri), dtype=bool)
    far[ids] = False
    for _, r, c, _ in raster(skin.uv[far]*[size, -size] + [-.5, size-.5], size):
        used[r, c] = True
    sides = ((np.s_[:, 1:], np.s_[:, :-1], 0, -1), (np.s_[:, :-1], np.s_[:, 1:], 0, 1),
             (np.s_[1:], np.s_[:-1], -1, 0), (np.s_[:-1], np.s_[1:], 1, 0))
    for _ in range(max(2, size//1024)):
        reached = done.copy()
        for to, source, dr, dc in sides:
            fresh = np.zeros_like(done)
            fresh[to] = done[source] & ~reached[to] & ~used[to]
            r, c = np.nonzero(fresh)
            out[r, c], mask[r, c] = out[r+dr, c+dc], mask[r+dr, c+dc]
            reached |= fresh
        done |= reached


def even(i, rgb, amount, tone):
    """Compress the narrower shade that the surface pass cannot resolve.

    Work on the upright chart. Bands from 1 to 8 units hold the cast edges
    beside the nose. Finer pores, spots and furrows pass unchanged.
    """
    scale = len(rgb)/256.
    y, x = (np.indices(amount.shape, dtype='f')+.5)/scale
    eyes, lips, brow, hair = features(i, x, y)
    holes = nostrils(i, x, y)
    hair = np.maximum(hair, strands(i, (x-128.)/UNIT, (128.-y)/UNIT))
    aperture = np.zeros_like(x)
    for side in range(2):
        t, _, top, bottom, _, _ = contours(i, side, x.ravel(), y.ravel())
        inside = step(-4., -1., np.minimum(top, bottom))*step(-.12, .0, np.minimum(t, 1.-t))
        aperture = np.maximum(aperture, inside.reshape(x.shape))
    clear = amount*(1.-np.maximum.reduce((eyes, lips, brow, hair, holes)))
    code = encode(rgb)

    def blur(width):
        w = gaussian_filter(clear, width*scale, truncate=3.)
        field = np.stack([gaussian_filter(clear*code[..., k], width*scale, truncate=3.)
                          for k in range(3)], -1)
        return field/np.maximum(w, 1.e-4)[..., None], step(.02, .2, w)

    layers = [blur(w) for w in (.85, 2.1, 5., 11.)]
    shift = np.zeros_like(code)
    for (a, wa), (b, wb), k in zip(layers, layers[1:], (.38, .66, .80)):
        shift -= (a-b)*(wa*wb*k)[..., None]
    keep = np.maximum(aperture, .75*np.maximum.reduce((lips, brow, hair, holes)))
    share = relight(i, (x-128.)/UNIT, (128.-y)/UNIT)
    apply = amount*(1.-keep)*share
    code += shift*apply[..., None]
    # Narrow stains in the sockets and beside the nose, at their own depth.
    skinny = amount*(1.-np.maximum.reduce((aperture, lips, hair, .6*brow)))
    code += stain(i, layers[1][0], tone, (x-128.)/UNIT, (128.-y)/UNIT)*(skinny*layers[1][1])[..., None]
    # Lids and the skin among the brow hairs hold the deepest cast colour.
    raw = code.copy()
    temper(raw, tone, .05)
    code += RELIGHT*(raw-code)*(np.maximum.reduce((eyes, brow, holes))*(1.-aperture)*(1.-lips))[..., None]
    # Rim light and noise in black shade leave pale, grey or lilac flecks.
    around = step(.3, .6, gaussian_filter(amount, 2.*scale))*(1.-aperture)*(1.-lips)
    grey = hair if i not in (3, 8, 14, 19) else np.maximum(hair, brow)
    bright = step(-.6, -.25, code[..., 0]-tone[0])*around*(1.-grey)
    for k in (1, 2):
        code[..., k] += RELIGHT*.85*bright*np.maximum(0., tone[k]-.03-code[..., k])
    warm = step(.4, .8, code[..., 1]/tone[1])*around
    code[..., 0] -= RELIGHT*.8*warm*np.maximum(0., code[..., 0]-tone[0]-.09)
    for a, b, ra, rb in SPOTS.get(i, ()):
        r = np.hypot((x-128.-a*UNIT)/(ra*UNIT), (y-128.+b*UNIT)/(rb*UNIT))
        soft = gaussian_filter(code, (2.6*scale, 2.6*scale, 0.))
        code += step(1.1, .7, r)[..., None]*(soft-code)
    # The key light also leaves half of the mouth in shade.
    a, b = LIPS[i][:2]
    w = gaussian_filter(lips, 4.5*scale)
    low = gaussian_filter(lips*code[..., 0], 4.5*scale)/np.maximum(w, 1.e-4)
    at = np.rint((a+b-x[0])*scale-.5).astype(int).clip(0, len(rgb)-1)
    both = step(.02, .1, np.minimum(w, w[:, at]))*lips*(1.-hair)
    lift = RELIGHT*.5*both*np.maximum(0., low[:, at]-low)
    code += np.stack((lift, -.45*lift, -.7*lift), -1)
    code[..., 0] -= RELIGHT*.8*lips*step(.02, .1, w)*np.maximum(0., code[..., 0]-low-.16)
    # A lower lip under the key light has lost its blood.
    code[..., 1] += RELIGHT*.6*lips*(1.-hair)*np.maximum(0., tone[1]+.02-code[..., 1])
    code[..., 2] += RELIGHT*.7*lips*(1.-hair)*np.maximum(0., .12-code[..., 2])
    unblue(code, np.maximum.reduce((amount, eyes, brow, hair))*(1.-aperture))
    return decode(code).clip(0., 255.), shift[..., 0]*apply


def measure(i, f, data, folder):
    """Complexion from the clean body map, shared by both atlases."""
    with Image.open(folder / f.p.key / f'T_SJ_{f.p.key}_D.png') as source:
        return complexion(Skin(i, f, data, np.array(source.convert('RGB'))))


def mark(mask, done, maps):
    """Extend the skin response over ears and neck and across island edges."""
    size = len(maps['MSK'])
    ratio = max(1, len(mask)//size)
    shape = size, ratio, size, ratio
    cover = done.reshape(shape).any((1, 3))
    share = np.maximum(1, done.reshape(shape).sum((1, 3)))
    amount = ((mask*done).reshape(shape).sum((1, 3))/share)[cover]
    table = maps['MSK'][cover].astype('f')
    table[:, 0] = amount*(255.-table[:, 1])
    table[:, 2] *= 1.-amount
    maps['MSK'][cover] = np.rint(table)
    table = maps['ORM'][cover].astype('f')
    table[:, 1] += amount*(137.+.18*(table[:, 1]-137.)-table[:, 1])
    table[:, 2] *= 1.-amount
    maps['ORM'][cover] = np.rint(table)


def greying(i, f, data, image):
    """Take the blue bounce out of pale hair and the skin beside it."""
    if i not in (8, 14):
        return
    q = (f.v - f.nose)*1000.
    x, y, z = q.T
    near = (abs(x) < 74.) & (z > -34.) & (z < 26.) & (y < 96.)
    faces = near[data['tri']].all(1)
    size = len(image)
    height = z[data['tri'][faces]]
    for j, r, c, w in raster(data['uv'][faces]*[size, -size] + [-.5, size-.5], size):
        rgb = image[r, c, :3].astype('f')
        light = (rgb @ LUMA)[:, None]
        # Above the ear only a strong blue is a stain. The rest is grey hair.
        above = 12.*step(12., 17., (height[j]*w).sum(1))
        blue = step(above-6., above+6., rgb[:, 2]-rgb[:, 0])[:, None]
        image[r, c, :3] = np.rint(rgb + .9*blue*(light*[1.03, 1., .955]-rgb)).clip(0, 255)
