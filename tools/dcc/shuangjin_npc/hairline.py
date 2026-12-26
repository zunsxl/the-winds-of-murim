"""Fine, scalp-rooted hairs on the original Shuangjin body UVs.

The forehead lies mostly above the high-density portrait chart. Work in
its anatomical frame, with negative Y above the top of the portrait. Keep
the rest of the face, covered scalps, separate locks and headwear intact.
"""
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter, map_coordinates

from figure import step
from finish import raster
import mend
import temples


# First X, parting X, then heights every eight units from temple to temple.
# Only residents with an exposed frontal hairline have a measured border.
BORDERS = {
    4: (48, 126, (10, 0, -8, -10, -14, -14, -13, -15, -13, -14,
                  -11, -14, -14, -16, -14, -9, -4, 0, 8, 18)),
    5: (48, 152, (16, 3, -8, -16, -21, -24, -26, -26, -28, -29,
                  -29, -31, -34, -35, -32, -28, -23, -16, -12, -4, 13)),
    10: (64, 131, (26, 12, 0, -10, -17, -20, -22, -23, -22, -24,
                   -22, -19, -15, -12, -3, 8, 23)),
    12: (64, 134, (14, 6, 0, -6, -10, -14, -16, -16, -17, -19,
                   -17, -14, -12, -8, -2, 4, 14)),
    13: (64, 128, (28, 14, 2, -6, -8, -10, -10, -10, -9, -10,
                   -12, -10, -7, -2, 6, 14)),
    14: (48, 120, (-18, -21, -23, -25, -25, -26, -24, -23, -20,
                   -16, -22, -25, -28, -30, -31, -32, -32, -31, -26)),
    15: (56, 126, (8, -3, -12, -14, -16, -18, -18, -17, -16, -14,
                   -19, -20, -21, -22, -18, -14, -9, 0, 11)),
    16: (56, 128, (-18, -24, -28, -29, -28, -28, -27, -26, -22, -20,
                   -24, -29, -33, -34, -34, -34, -32, -28, -16)),
    18: (48, 119, (6, -9, -20, -27, -30, -33, -36, -37, -38, -40,
                   -38, -38, -36, -35, -32, -28, -22, -14, 8)),
    21: (56, 116, (2, -9, -18, -24, -30, -34, -38, -40, -39, -38,
                   -36, -34, -32, -28, -22, -15, -5, 8)),
    22: (56, 120, (4, -4, -8, -8, -9, -8, -7, -4, -1, -3,
                   -7, -10, -10, -10, -10, -9, -5, -1, 10)),
}


def _wisps(i):
    """Tease a few sister fibres away from each swept root."""
    start, part, levels = BORDERS[i]
    knots = start + np.arange(len(levels)) * 8
    curve = PchipInterpolator(knots, levels)
    rng = np.random.default_rng(70009 + 211*i)
    rand = rng.uniform
    # Arc length keeps density even along the steeper temples.
    xs = np.linspace(start, knots[-1], 640)
    distance = np.r_[0., np.hypot(np.diff(xs), np.diff(curve(xs))).cumsum()]
    ink = np.zeros((640, 1536), dtype='f')
    seeds = np.cumsum(rand(1.35, 4.65, 120))
    t = np.linspace(0., 1., 160)
    combed = i in (4, 14, 15, 16, 22)
    for s in seeds[seeds < distance[-1]]:
        root = np.interp(s, distance, xs)
        if i == 4 and 68. < root < 86.:
            continue  # The runner's corkscrew already covers this patch.
        slope = curve(root, 1)
        tangent = np.array([1., slope]) / np.hypot(1., slope)
        normal = np.array([-tangent[1], tangent[0]])
        # On swept-up heads the fine roots lean in towards the peak.
        # At hanging temples and centre parts the tufts fall outwards.
        offset = root - part
        direction = np.tanh(offset / 9.)
        if combed:
            direction *= 2.*step(32., 70., abs(offset))-1.
        reach = rand(3.8, 7.9)
        if i == 18:
            reach *= 1.45  # The weaver's large loose wave begins higher.
        elif i in (5, 10, 12):
            reach *= 1.29
        elif i in (13, 14, 15):
            reach *= 1.13
        sweep = rand(.74, 1.68) * direction + rand(-.38, .38)
        arc = rand(-.03, .35)
        for k in range(rng.integers(2, 6)):
            length = reach * (rand(1.02, 1.48) if k == 0 else rand(.56, 1.))
            pos = [root, curve(root)] + tangent*rand(-1.4, 1.4)
            depth = -1.78 + length*(t + (arc + rand(-.09, .09))*np.sin(np.pi*t))
            along = length*(sweep*t**1.32 + rand(-.37, .37)*t)
            x, y = (pos + depth[:, None]*normal + along[:, None]*tangent).T
            x, y = x*6., (y+64)*6.
            ds = np.hypot(np.gradient(x), np.gradient(y))
            weight = rand(1.44, 3.7)*ds*step(1., .39, t)*step(0., .18, t)
            for a in (0, 1):
                for b in (0, 1):
                    u, v = x.astype(int)+a, y.astype(int)+b
                    add = weight * (1.-abs(x-u)) * (1.-abs(y-v))
                    np.add.at(ink, (v.clip(0, len(ink)-1), u.clip(0, ink.shape[1]-1)), add)
    # Integrate subtexel fibres before sampling the body atlas.
    sigma = 2.65 if i == 18 else 1.58
    return 1. - np.exp(-gaussian_filter(ink, sigma))


def _relief(base, rows, cols, alpha):
    """Average subpixel coverage before lifting the roots in tangent space."""
    size = len(base['N'])
    ratio = len(base['D']) // size
    flat, inv = np.unique(rows//ratio*size + cols//ratio, return_inverse=True)
    y, x = np.divmod(flat, size)
    cover = np.bincount(inv.ravel(), weights=alpha) / ratio**2
    field = np.zeros((size+2, size+2), dtype='f')
    field[y+1, x+1] = cover
    # The image's positive Y points opposite the tangent frame's V.
    dx = field[y+1, x+2] - field[y+1, x]
    dy = field[y+2, x+1] - field[y, x+1]
    tangent = base['N'][y, x].astype('f') / 127.5 - 1.
    tangent[:, 0] -= .061*dx
    tangent[:, 1] += .061*dy
    tangent /= np.maximum(1.e-8, np.linalg.norm(tangent, axis=1, keepdims=True))
    base['N'][y, x] = np.rint(127.5*(tangent+1.)).clip(0, 255)
    old = base['ORM'][y, x, 1].astype('f')
    base['ORM'][y, x, 1] = np.rint(old - 13.*cover).clip(0, 255)


def _temple_lock(f, hands, base):
    """Restore the tea factor's skin-coloured strip under the swept lock."""
    v = (hands['v'] - f.nose) * 1000.
    x, y, z = v[hands['tri']].mean(axis=1).T
    local = (x < -31.) & (y > 16.) & (y < 92.) & (z > 5.) & (z < 61.)
    faces = v[hands['tri'][local]]
    uv = hands['uv'][local]
    for size in {len(im) for im in base.values()}:
        occupied = np.zeros((size, size), dtype=bool)
        rim = []
        pixels = uv * [size, -size] + [-.5, size-.5]
        for j, r, c, w in raster(pixels, size):
            occupied[r, c] = True
            x, y, z = np.einsum('ijk,ij->ik', faces[j], w).T
            # Lateral sections through the sculpt. The lock stands clear
            # of the cheek, then rejoins the main mass above the ear.
            edge = np.interp(y, [23, 30, 36, 45, 54, 66, 75, 84],
                             [35., 38., 40., 42., 44., 46., 48., 53.])
            band = step(.3, 2.6, -x-edge) * step(22., 27., y) * step(87., 79., y)
            band *= step(10., 12.5, z) * step(55., 46., z)
            rim.append((r[band > .85], c[band > .85]))
            for key, image in base.items():
                if len(image) != size:
                    continue
                src = image[r, c].astype('f')
                if key == 'D':
                    spill = step(2., 15., src[:, 0] - src[:, 2])
                    # Follow the upward bend into the temple and carry
                    # a restrained blue-grey glint around the underside.
                    flow = z - .021*np.maximum(0., 66.-y)**2 - .14*x
                    tone = 14. + .083*(src.mean(1) - 58.)
                    tone += 3.2*np.sin(2.2*flow) + 2.4*np.cos(4.84*flow + .14*y)
                    target = tone[:, None] + [0., 1., 4.]
                    amount = band*spill
                elif key == 'MSK':
                    target = [0., 0., 240.]
                    amount = band
                elif key == 'ORM':
                    target = src.copy()
                    target[:, 1:] = [146., 0.]
                    amount = band*.7
                else:
                    continue
                image[r, c] = np.rint(src + amount[:, None]*(target-src)).clip(0, 255)
        # Border samples still carry the old skin pigment at island splits.
        if rim:
            r, c = (np.concatenate(part) for part in zip(*rim))
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    rr, cc = (r+dr).clip(0, size-1), (c+dc).clip(0, size-1)
                    pad = ~occupied[rr, cc]
                    for tag in ('D', 'MSK', 'ORM'):
                        if len(base[tag]) == size:
                            base[tag][rr[pad], cc[pad]] = base[tag][r[pad], c[pad]]


def retouch(i, f, hands, base):
    """Finish the forehead and then both temples. Return whether either changed."""
    front = _forehead(i, f, hands, base)
    changed = temples.retouch(i, f, hands, base) or front
    mend.gutters(hands['uv'], base)
    return changed


def _forehead(i, f, hands, base):
    """Modify a small band on the visible forehead. Return whether it changed."""
    if i not in BORDERS:
        return False
    if i == 5:
        _temple_lock(f, hands, base)
    xyz = (hands['v'] - f.nose) * (256. / .11)
    xyz = xyz[:, [0, 2, 1]] * [1., -1., 1.] + [128., 128., 0.]
    x, y, depth = xyz[hands['tri']].mean(1).T
    active = (abs(x-128.) < 111.) & (y > -65.) & (y < 48.) & (depth < 144.)
    faces = xyz[hands['tri'][active]]
    # A separate depth test prevents a hanging lock or the back side of a
    # headdress from receiving the same fibres as skin beneath it.
    stencil = _wisps(i)
    front = np.full((512, 1024), 1024., dtype='f')
    for j, r, c, w in raster((faces[:, :, :2]+[0., 64.])*4.-.5, 1024):
        valid = r < len(front)
        d = (faces[j, :, 2]*w).sum(1)
        np.minimum.at(front, (r[valid], c[valid]), d[valid])
    image = base['D']
    size = len(image)
    uv = hands['uv'][active] * [size, -size] + [-.5, size-.5]
    dye = {15: (66., 61., 57.), 18: (58., 52., 50.),
           22: (78., 70., 65.)}.get(i, (33., 26., 23.))
    marks = []
    for j, r, c, w in raster(uv, size):
        x, y, depth = np.einsum('ijk,ij->ik', faces[j], w).T
        alpha = map_coordinates(stencil, ((y+64)*6., x*6.), order=1)
        visible = map_coordinates(front, ((y+64)*4.-.5, x*4.-.5), order=1)
        src = image[r, c].astype('f')
        alpha *= step(1.8, .37, abs(depth-visible))
        alpha *= step(6., 34., src[:, 0]-src[:, 2]) * step(31., 17., y)
        alpha *= .82 if i != 14 else .63
        painted = alpha > .002
        if painted.any():
            marks.append((r[painted]*size+c[painted], alpha[painted], x[painted]))
    if not marks:
        return False

    # Some collapsed edges hit one texel several times, especially on the
    # weaver's smaller map. Keep one strongest contribution per texel.
    pixel, alpha, x = (np.concatenate(field) for field in zip(*marks))
    order = np.argsort(-alpha)
    flat, first = np.unique(pixel[order], return_index=True)
    rows, cols = np.divmod(flat, size)
    alpha = alpha[order[first]]
    if i == 14:
        # His white hair is in deep shade at the left temple.
        dye = (99. + 79.*step(50., 168., x[order[first]]))[:, None] + [3., -3., -9.]
    src = image[rows, cols].astype('f')
    colour = np.rint(src + alpha[:, None]*(dye-src)).clip(0, 255).astype('uint8')
    changed = np.any(src != colour, axis=1)
    image[rows, cols] = colour
    _relief(base, rows[changed], cols[changed], alpha[changed])
    return bool(changed.any())
