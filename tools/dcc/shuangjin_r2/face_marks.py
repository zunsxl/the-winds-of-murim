"""Repairs on the frontal chart, listed per person in cast/<NN>/face.json.

"marks" is a list. Each entry names what to do and an ellipse on the chart:
{"do": "heal", "at": [x, y, half width, half height], "turn": 0, "amount": 1}.
"view": 65 works on the head seen from 65 degrees to the person's left. "soft" is the width of the blend at the rim,
.3 of the ellipse as a rule. With "skin": true a repair neither changes hair and cloth nor takes colour from them.

heal   Carry the surrounding skin tone across the ellipse. Pores stay.
clean  The same, and drop the drawn detail inside for the pores of nearby skin.
tint   Keep the light and dark, but take the hue of "to": [r, g, b]. Acts on grey and purple only, not on skin.
       With "pale": true it also warms ashen skin.
mirror Draw the other side of the face here, set into the skin tone of this side.
dull   Lower only what is brighter than its surroundings, such as a painted light.
even   Bring a side of the face that is painted darker closer to the other one. Skin only. With "hue": 1 the
       lifted side also takes the colour of the other one, so that a deep orange shadow does not turn bright orange.
cover  Put skin over grey or green remains of old hair and cloth, such as at the rim of an ear under a hat. The tone
       comes only from the skin nearby, and what is skin already stays as it is, unless "all": true. "keep": how much of
       the old light and dark shows through, .5 as a rule. It takes an outline, "poly": [[x, y], ...], in place of "at".
skin   Mark the outline as skin in the mask map, for an ear that the first pass took for hair or cloth.
flat   Lower the relief of the normal map, not the colour. For lumps that the first pass took from painted light.
       It keeps to the skin of the mask. The mask fades below the ears, so there "skin": false is needed.
"""
import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter, grey_dilation
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

import face_chart as fc
from face_chart import step
from face_mesh import distance, inside

LUMA = np.array((.2126, .7152, .0722))


def ellipse(shape, scale, at, turn=0., edge=.3):
    """Soft mask, 1 inside, and the squared radius."""
    y, x = (np.indices(shape) + .5)/scale
    a = np.radians(turn)
    dx, dy = x - at[0], y - at[1]
    u, v = (dx*np.cos(a) + dy*np.sin(a))/at[2], (dy*np.cos(a) - dx*np.sin(a))/at[3]
    r = np.hypot(u, v)
    return step(1. + edge, 1. - edge, r), r


def area(shape, scale, mark, start=(0., 0.)):
    """Soft mask of the ellipse or the outline of a mark. `start` is the corner of the image on the chart."""
    if 'poly' not in mark:
        at = np.array(mark['at'], 'd')
        return ellipse(shape, scale, (*(at[:2] - start), *at[2:]), mark.get('turn', 0.), mark.get('soft', .3))[0]
    line = np.array(mark['poly'], 'd') - start
    y, x = (np.indices(shape) + .5)/scale
    xy, soft = np.stack((x.ravel(), y.ravel()), 1), mark.get('soft', 1.)
    out, near = np.zeros(len(xy)), ((xy > line.min(0) - soft) & (xy < line.max(0) + soft)).all(1)
    far = distance(line, xy[near])
    out[near] = step(-soft, soft, np.where(inside(line, xy[near]), far, -far))
    return out.reshape(shape)


def smooth(image, valid, width):
    weight = np.maximum(gaussian_filter(valid.astype('f'), width), 1e-4)
    return np.stack([gaussian_filter(image[..., k]*valid, width)/weight for k in range(3)], -1)


def membrane(base, hole, valid):
    """Stretch the colours at the rim of a hole across it."""
    ids = np.full(hole.shape, -1)
    inner = hole & valid
    ids[inner] = np.arange(inner.sum())
    rows, cols, rhs, count = [], [], np.zeros((inner.sum(), 3)), np.zeros(inner.sum())
    r, c = np.nonzero(inner)
    for dr, dc in ((0, 1), (1, 0), (0, -1), (-1, 0)):
        rr, cc = (r + dr).clip(0, hole.shape[0]-1), (c + dc).clip(0, hole.shape[1]-1)
        ok = valid[rr, cc]
        count += ok
        other = ids[rr, cc]
        link = ok & (other >= 0)
        rows.append(np.flatnonzero(link))
        cols.append(other[link])
        edge = ok & (other < 0)
        rhs[edge] += base[rr[edge], cc[edge]]
    n = len(r)
    rows, cols = np.concatenate(rows), np.concatenate(cols)
    system = coo_matrix((np.concatenate((-np.ones(len(rows)), count + 1e-6)),
                         (np.concatenate((rows, np.arange(n))), np.concatenate((cols, np.arange(n)))))).tocsr()
    out = base.copy()
    out[inner] = spsolve(system, rhs)
    return out


def heal(chart, valid, scale, mark, clean=False):
    at = np.array(mark['at'], 'd')
    pad = max(at[2], at[3])*(1.2 + mark.get('soft', .3)) + 10.
    lo = np.maximum(((at[:2] - pad)*scale).astype(int), 0)
    hi = np.minimum(((at[:2] + pad)*scale).astype(int), chart.shape[0])
    part = np.s_[lo[1]:hi[1], lo[0]:hi[0]]
    image, ok = chart[part], valid[part]
    soft = mark.get('soft', .3)
    weight, r = ellipse(image.shape[:2], scale, (*(at[:2] - lo/scale), *at[2:]), mark.get('turn', 0.), soft)
    weight = weight*mark.get('amount', 1.)
    # The tone beneath the pores, sampled where the mark cannot reach it.
    outside = ok & (r > (1.02 + soft))
    if mark.get('skin'):                # paint beside hair or cloth holds their shadow
        outside &= distance_transform_edt(np.pad(ok, 1, constant_values=True))[1:-1, 1:-1] > 3.*scale
        light = gaussian_filter(image@LUMA, .6*scale)
        outside &= light > .8*np.median(light[outside])
    base = smooth(image, outside, 1.2*scale)
    skip = 4
    small = membrane(base[::skip, ::skip], ~outside[::skip, ::skip], ok[::skip, ::skip])
    grid = np.indices(image.shape[:2]).reshape(2, -1)/skip
    tone = fc.sample(small, grid[1], grid[0]).reshape(image.shape)
    tone = smooth(tone, ok, .8*scale)
    own = smooth(image, ok, 1.6*scale)
    if clean:
        # Pores come from the skin beside the mark, thinned to what is really small.
        fine = image - smooth(image, ok, .7*scale)
        far = int(round((at[2] + 6.)*scale))*(1 if mark.get('from', 'right') == 'right' else -1)
        donor = np.roll(chart - 0., -far, 1)[part] - smooth(np.roll(chart, -far, 1)[part], ok, .7*scale)
        fine = np.where(np.roll(valid, -far, 1)[part][..., None], donor, fine).clip(-9., 6.)
        target = tone + fine
    else:
        target = image + tone - own
    out = chart.copy()
    out[part] = image + (target - image)*(weight*ok)[..., None]
    return out


def cover(chart, valid, scale, mark):
    corner = np.array(mark['poly'] if 'poly' in mark else [np.add(mark['at'][:2], k*max(mark['at'][2:])) for k in (-1.3, 1.3)], 'd')
    lo = np.maximum(((corner.min(0) - 24.)*scale).astype(int), 0)
    hi = np.minimum(((corner.max(0) + 24.)*scale).astype(int), chart.shape[0])
    part = np.s_[lo[1]:hi[1], lo[0]:hi[0]]
    image, ok = chart[part], valid[part]
    weight = area(image.shape[:2], scale, mark, lo/scale)*mark.get('amount', 1.)
    warm, light = image[..., 0] - image[..., 2], image@LUMA
    skin = ok & (warm > 38.)
    donor = skin & (light > .75*np.median(light[skin]))
    skip = 4
    base = smooth(image, donor, 1.2*scale)
    grid = np.indices(image.shape[:2]).reshape(2, -1)/skip
    known = donor[::skip, ::skip]
    tone = fc.sample(membrane(base[::skip, ::skip], ~known, ok[::skip, ::skip]), grid[1], grid[0]).reshape(image.shape)
    tone = smooth(tone, ok, .6*scale)
    shade = 1. + mark.get('keep', .5)*(np.clip(light/np.maximum(smooth(image, ok, 2.*scale)@LUMA, 1.), .8, 1.15) - 1.)
    if not mark.get('all'):             # only what is not skin, with its brown rim
        grey = grey_dilation(gaussian_filter(warm, .25*scale) < 34., size=int(1.5*scale) | 1)
        weight = weight*gaussian_filter(grey.astype('f'), .5*scale)
    out = chart.copy()
    out[part] = image + (tone*shade[..., None] - image)*(weight*ok)[..., None]
    return out


def tint(chart, valid, scale, mark):
    weight, _ = ellipse(chart.shape[:2], scale, mark['at'], mark.get('turn', 0.), mark.get('soft', .3))
    to = np.array(mark['to'], 'd')
    target = (chart@LUMA)[..., None]*to/(to@LUMA)
    weight = weight*mark.get('amount', 1.)
    cool = (chart[..., 2] + 4.)/(chart[..., 1] + 4.)             # skin stays near .8
    low, high = (.76, .84) if mark.get('pale') else (.88, .97)  # "pale" also takes in ashen skin
    weight = weight*step(low, high, gaussian_filter(cool, .4*scale))
    return chart + (target - chart)*(weight*valid)[..., None]


def mirror(chart, valid, scale, mark):
    """Mirror across the nose line "axis" and move by "down" units."""
    weight, r = ellipse(chart.shape[:2], scale, mark['at'], mark.get('turn', 0.))
    y, x = np.nonzero(r < 1.4)
    size = len(chart)
    col = (2.*mark['axis']*scale - 1. - x).clip(0, size - 2)
    row = (y - mark.get('down', 0.)*scale).clip(0, size - 2)
    other = chart.copy()
    other[y, x] = fc.sample(chart, col, row)
    skip = 4
    ground = []
    for image in (other, chart):
        hole = (r < 1.32) & valid
        base = smooth(image, valid & ~hole, 1.2*scale)
        small = membrane(base[::skip, ::skip], hole[::skip, ::skip], valid[::skip, ::skip])
        ground.append(fc.sample(small, x/skip, y/skip))
    out = chart.copy()
    target = other[y, x]*(np.maximum(ground[1], 4.)/np.maximum(ground[0], 4.))
    out[y, x] += (target - out[y, x])*(weight*valid)[y, x, None]
    return out


def dull(chart, valid, scale, mark):
    weight, _ = ellipse(chart.shape[:2], scale, mark['at'], mark.get('turn', 0.))
    level = smooth(chart, valid, mark.get('reach', 5.)*scale)
    over = np.maximum((chart - level)@LUMA - mark.get('above', 0.), 0.)
    ratio = 1. - over/np.maximum(chart@LUMA, 1.)*mark.get('amount', 1.)*weight*valid
    return chart*ratio[..., None]


def even(chart, valid, scale, mark):
    """Compare broad light on both sides of the nose line and lift the darker one part of the way."""
    skip = 8
    small, ok = chart[::skip, ::skip], valid[::skip, ::skip]
    k = scale/skip
    bright = (small@LUMA)
    skin = ok & (bright > 40.) & (small[..., 0] > small[..., 2]*1.12)
    level = smooth(np.repeat(bright[..., None], 3, -1), skin, 12.*k)[..., 0]
    sure = gaussian_filter(skin.astype('f'), 12.*k)
    x0 = mark.get('axis', 128.)
    cols = (2.*x0*k - 1. - np.arange(small.shape[1])).clip(0, small.shape[1] - 1).astype(int)
    ratio = level[:, cols]/np.maximum(level, 1.)
    trust = step(.25, .6, np.minimum(sure, sure[:, cols]))
    lift = (ratio.clip(1., 2.2) - 1.)*mark.get('amount', .4)*trust
    gain = gaussian_filter(1. + lift, 5.*k)
    y, x = (np.indices(chart.shape[:2]) + .5)/skip - .5
    full = fc.sample(gain, x.ravel(), y.ravel()).reshape(chart.shape[:2])
    if 'hue' in mark:
        # Broad colour of both sides at equal light. Follow the other side as far as this one is lifted.
        tone = smooth(small, skin, 12.*k)
        tone /= np.maximum(tone@LUMA, 1.)[..., None]
        share = (mark['hue']*np.minimum(lift/.12, 1.))[..., None]
        turn = 1. + (tone[:, cols]/np.maximum(tone, .05) - 1.)*share
        turn = gaussian_filter(turn, (5.*k, 5.*k, 0.))
        chart = chart*fc.sample(turn, x.ravel(), y.ravel()).reshape(chart.shape)
    red = step(1.04, 1.16, (chart[..., 0] + 6.)/(chart[..., 2] + 6.))       # hair and cloth keep their tone
    return chart*(1. + (full - 1.)*valid*red)[..., None]


DO = {'heal': heal, 'clean': lambda *a: heal(*a, clean=True), 'tint': tint, 'cover': cover, 'mirror': mirror, 'dull': dull, 'even': even}


def inner(depth, scale, jump=12., fade=7.):
    """1 well inside a surface and 0 at outlines, so that a broad change never ends in a line on the far side."""
    skip = 4
    d = depth[::skip, ::skip]
    edge = d > 1e8
    for axis in (0, 1):
        step_ = abs(np.diff(d, axis=axis)) > jump
        edge |= np.pad(step_, [(0, 1) if k == axis else (0, 0) for k in (0, 1)])
    gap = distance_transform_edt(~edge)*skip/scale
    y, x = (np.indices(depth.shape) + .5)/skip - .5
    return fc.sample(step(.5, fade, gap), x.ravel(), y.ravel()).reshape(depth.shape)


def border(shape, scale, width=14.):
    """Fades to 0 at the edges of the chart, because the skin beyond them stays as it is."""
    y, x = (np.indices(shape) + .5)/scale
    side = shape[0]/scale
    return step(1., width, np.minimum(np.minimum(x, side - x), np.minimum(y, side - y)))


def apply(chart, settings, depth, turn=0., skin=None):
    """`skin` is the share of skin on the chart. Broad changes keep to it and leave cloth alone."""
    out = chart
    for mark in settings.get('marks', ()):
        if mark.get('view', 0.) == turn and mark['do'] not in ('flat', 'skin'):
            valid, scale = depth < 1e8, len(chart)/fc.UNITS
            if mark.get('skin') and skin is not None:
                valid = valid & (skin > .5)
            new = DO[mark['do']](out, valid, scale, mark)
            if mark['do'] == 'even':
                keep = inner(depth, scale)*border(chart.shape[:2], scale)*(1. if skin is None else skin)
                new = out + (new - out)*keep[..., None]
            out = new
    return out


def flatten(chart, settings, turn=0., skin=1.):
    """The "flat" marks of one view, on the chart of the normal map."""
    for mark in settings.get('marks', ()):
        if mark.get('view', 0.) == turn and mark['do'] == 'flat':
            weight, _ = ellipse(chart.shape[:2], len(chart)/fc.UNITS, mark['at'], mark.get('turn', 0.), mark.get('soft', .3))
            weight = weight*mark.get('amount', 1.)*(skin if mark.get('skin', True) else 1.)
            chart = chart + ([127.5, 127.5, 255.] - chart)*weight[..., None]
    return chart


def masked(chart, settings, turn=0.):
    """The "skin" marks of one view, on the chart of the mask map: red is skin, green is eye, blue is hair."""
    for mark in settings.get('marks', ()):
        if mark.get('view', 0.) == turn and mark['do'] == 'skin':
            weight = area(chart.shape[:2], len(chart)/fc.UNITS, mark)
            chart = chart + ([255., 0., 0.] - chart)*weight[..., None]
    return chart
