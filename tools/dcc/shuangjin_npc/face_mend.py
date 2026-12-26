"""Named repairs of smears that the source left on single faces.

Each works on the upright chart in its 256 units. A patch is refilled from
the skin around it, with pores borrowed from beside it, so the light across
the face carries through. Nothing outside the patches changes.
"""
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import spsolve

from figure import step
from skin_tone import _inside


# Outline of the patch, softness of its edge and offset to the donor pores.
# 18: a brown smear beside the nostril, then two cracks along an island edge.
# 4: a dab past the end of her brow. 6: two cracks on the cheek and the hard
# side of his chin beard. 7: brown hair shade smeared on the temple. 11: a spot
# beside the mouth. 12, 20: thin lines down the side of the nose, and a crack
# under his eye. 21: a smudge past the outer lid. 23: a pale sliver.
PATCHES = {
    4: ((((202., 46.), (204.5, 45.4), (206.4, 46.4), (207., 50.), (206.4, 53.4), (204., 54.),
          (202., 52.5), (201., 49.)), 2., None),),
    6: ((((171.6, 79.8), (174.6, 79.8), (174.6, 88.2), (171., 88.2)), .7, (9., 12.)),
        (((163., 92.3), (175.4, 92.9), (175.4, 95.8), (163., 95.)), .7, (0., 9.)),
        (((115.5, 199.), (120.5, 199.), (120.8, 218.), (121., 234.), (115., 232.), (115., 216.)),
         1.4, None)),
    7: ((((199.6, 80.5), (202., 80.), (205., 84.), (208.6, 90.), (209., 100.), (208., 112.), (206., 127.),
          (202., 127.), (203., 112.), (202., 98.), (199.4, 86.)), 1.2, (-14., 14.)),),
    11: ((((81., 157.), (84.5, 155.3), (88., 157.), (89., 160.5), (87.4, 164.), (84., 165.4),
           (80.8, 163.2), (80., 160.)), 1., (-9., 6.)),),
    12: ((((142.3, 112.), (145.2, 112.), (150., 119.5), (153.6, 125.), (156., 131.), (156.4, 138.),
           (152.6, 138.), (152., 132.), (149.6, 127.), (145.6, 121.), (142.4, 116.)), .8, (11., 0.)),),
    20: ((((168.2, 87.4), (170., 87.4), (172., 93.8), (170.2, 94.4)), .6, None),
         (((167., 94.2), (169.8, 93.8), (170.4, 97.), (167.6, 98.2)), .6, None),
         (((138.6, 64.), (141.4, 64.), (145.2, 74.), (148., 84.), (150.6, 97.), (147.6, 97.),
           (144., 85.), (141., 74.)), .9, (10., 34.))),
    21: ((((193.5, 58.5), (196.5, 54.6), (200., 54.), (201., 57.5), (197.6, 62.), (194.6, 62.4)),
          1.1, (0., 24.)),),
    23: ((((139.8, 80.6), (142.6, 80.6), (144.6, 84.), (145.2, 90.), (142., 91.), (140.4, 86.)),
          .8, (0., 14.)),
         (((141.4, 90.), (145., 90.), (149., 108.), (149.6, 119.), (146., 119.), (143.4, 104.)),
          1.1, (11., 0.))),
    18: ((((139.6, 133.4), (142.6, 132.8), (145.6, 136.), (146.2, 141.), (143.6, 146.5),
           (139.6, 148.), (135.8, 146.5), (133.2, 142.6), (135.4, 138.2), (137.9, 135.6)),
          1.1, (13., 3.)),
         (((131.5, 144.5), (135.5, 145.5), (138.5, 150.5), (142.8, 155.), (142., 157.2),
           (138.6, 156.4), (135., 151.8), (131.6, 149.6)), .9, (15., 1.)),
         (((147.2, 161.7), (153., 157.4), (155.2, 158.4), (151.2, 162.), (153.6, 165.),
           (151.6, 165.6)), .7, (6., -9.))),
}

# Her smile. Lower edge of the teeth, closing on the upper lip at both ends.
_BITE = ((107.5, 172.1), (111., 174.6), (115., 176.2), (120., 177.3), (124., 177.4),
         (130., 176.8), (137., 175.8), (143., 174.7), (150., 174.2), (156., 174.2),
         (160.5, 173.2), (164.5, 171.1), (168., 168.4), (171.5, 165.9))


def _edge(x, points):
    """Smooth curve through the points."""
    from scipy.interpolate import PchipInterpolator
    a, b = np.array(points).T
    return PchipInterpolator(a, b)(x.clip(a[0], a[-1]))


def _cover(shape, scale, points, soft):
    """Soft coverage of a polygon, one inside."""
    y, x = (np.indices(shape)+.5)/scale
    return gaussian_filter(_inside(points, x, y).astype('f'), soft*scale*.5)


def _fill(image, hole):
    """Continue the colours at the rim of the hole smoothly across it."""
    r, c = np.nonzero(hole)
    order = np.full(hole.shape, -1)
    order[r, c] = np.arange(len(r))
    rows, cols, vals = [np.arange(len(r))], [np.arange(len(r))], [np.full(len(r), 4.)]
    known = np.zeros((len(r), image.shape[2]))
    rim = gaussian_filter(image, (1.2, 1.2, 0.))
    for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        j = order[r+dr, c+dc]
        free = j >= 0
        rows.append(np.flatnonzero(free))
        cols.append(j[free])
        vals.append(np.full(free.sum(), -1.))
        known[~free] += rim[r+dr, c+dc][~free]
    matrix = csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))))
    out = image.copy()
    for k in range(image.shape[2]):
        out[r, c, k] = spsolve(matrix, known[:, k])
    return out


def _patch(rgb, points, soft, donor):
    scale = len(rgb)/256.
    cover = _cover(rgb.shape[:2], scale, points, soft)
    fresh = _fill(rgb, cover > .02)
    if donor:
        pores = rgb - gaussian_filter(rgb, (1.1*scale, 1.1*scale, 0.))
        dx, dy = (int(round(v*scale)) for v in donor)
        fresh += np.roll(pores, (-dy, -dx), (0, 1)).clip(-14., 14.)*(cover > .02)[..., None]
    rgb += (fresh-rgb)*step(.02, .6, cover)[..., None]
    return cover


def _smile(rgb):
    """Close the teeth on both corners and clear the lip smeared over them."""
    from mouth import LIPS, contact
    scale = len(rgb)/256.
    y, x = (np.indices(rgb.shape[:2], dtype='f')+.5)/scale
    left, right, heights = LIPS[17][:3]
    # A pale sliver cuts her right corner fold in two.
    _patch(rgb, ((179.4, 161.8), (182.4, 156.2), (185.4, 154.6), (185.8, 157.4),
                 (183.4, 162.6), (180.4, 165.4), (176.8, 166.4), (176.4, 164.)), .8, None)
    # Streaks of enamel in the lip at the near end, and of lip in the teeth.
    _patch(rgb, ((101., 173.8), (107., 173.4), (111.5, 175.6), (115.5, 177.2), (115., 179.),
                 (109., 179.4), (102., 178.6)), .9, None)
    _patch(rgb, ((160.6, 170.8), (165., 169.), (169.4, 168.2), (173., 167.2), (172.4, 170.4),
                 (169.8, 174.4), (166., 178.2), (161.8, 178.)), .9, None)
    top = contact(heights, (x-left)/(right-left))
    low = _edge(x, _BITE)
    span = step(106.5, 110., x)*step(172., 168., x)
    # Lower lip, thinning out towards the far corner.
    width = np.interp(x, (158., 166., 173., 180.), (3.8, 2.7, 1.5, .5))
    under = np.maximum(low, top+.7)
    lip = step(158., 163., x)*step(181., 174., x)
    lip *= step(-.4, .5, y-under)*step(width+.9, width-.7, y-under)
    rgb += (np.array([133., 62., 52.])-rgb)*(.62*lip)[..., None]
    # Teeth recede into the shade of the cheeks at either end.
    inside = span*step(-.35, .55, y-top)*step(.35, -.45, y-low)
    ends = np.maximum(step(119., 109.5, x), step(158.5, 167., x))
    enamel = np.array([168., 133., 106.])
    shade = np.array([58., 25., 19.])
    teeth = enamel + (shade-enamel)*ends[..., None]
    rgb += (teeth-rgb)*(inside*np.maximum(step(120., 114., x), step(157., 162., x)))[..., None]
    # One line of shadow along the biting edge.
    line = span*np.exp(-((y-low)/.55)**2)
    rgb += (np.array([74., 34., 27.])-rgb)*(.34*line)[..., None]


def apply(i, rgb):
    for points, soft, donor in PATCHES.get(i, ()):
        _patch(rgb, points, soft, donor)
    if i == 17:
        _smile(rgb)


# Repairs at the rim of the facial atlas, where the body map shows through.
CARRIED = 4, 7
# Marks that are also cut into the source's normal map.
ETCHED = 7, 20, 23


def covered(i, x, y, group):
    """Coverage of the repairs on the residents of a group."""
    result = np.zeros(x.shape, dtype='f')
    if i in group:
        grid = np.max([_cover((512, 512), 2., p, soft) for p, soft, _ in PATCHES[i]], 0)
        at = [(2.*v-.5).clip(0., 511.) for v in (y, x)]
        result = step(.02, .6, map_coordinates(grid, at, order=1))
    return result
