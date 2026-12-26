"""Fine skin and lip detail on Hua Yan's upright portrait chart, in memory."""
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates


def _fade(a, b, x):
    t = np.clip((x - a) / (b - a), 0., 1.)
    return t*t*(3. - 2.*t)


def _lip_folds(x, y, grain):
    """Follow the two rolls independently so furrows stop at lip contact."""
    dx = x - 514.
    edge = abs(dx) / 160.
    seam = 641. - 5.*edge**3 - 3.*np.exp(-((x-470.)/28.)**2)
    seam += 1.23*np.sin((x-480.)*.057)
    s = y - seam
    # Bow and taper measured on the original pigment. Let colour continue
    # into the corners while reducing the relief of the compressed lips.
    upper = 47. - 8.*np.exp(-(dx/23.)**2) - 44.*_fade(.28, .88, edge)
    lower = 58. - 53.*_fade(.19, .94, edge)
    margin = np.minimum(upper+s, lower-s)
    lip = _fade(.98, .77, edge) * _fade(-3., 10., margin)
    # Sweep toward the middle as the tissue stretches down from the seam.
    # A warped, anisotropic field breaks up the regular grooves of the bake.
    coord = x + .0035*dx*s + 24.*gaussian_filter(grain, 6.)
    row = y - y[0, 0]
    field = 6.*gaussian_filter(grain, (8., 1.35))
    streak = map_coordinates(field, [row, coord-x[0, 0]], order=1, mode='nearest')
    furrow = _fade(.12, .95, streak) * _fade(0., 8., abs(s))
    folds = lip * (.29*streak - 1.24*furrow)
    contact = _fade(1., .78, edge) * np.exp(-(s / 2.35)**2)
    # A softer, less rough centre to the lower lip and dry creases.
    roll = lip * np.exp(-((s-22.)/13.)**2) * _fade(.86, .42, edge)
    return lip, folds, contact, roll


def refine(maps):
    """Apply after retouch, before the original face and island protection.

    All inputs are floating point in 0..255. The chart is turned 90 degrees
    counterclockwise. The eyes, makeup and MSK channels stay untouched.
    """
    area = np.s_[333:835, 150:875]
    d, n, orm = (maps[tag][area] for tag in ('D', 'N', 'ORM'))
    y, x = np.mgrid[area].astype('f')
    dx = x - 514.
    reach = _fade(1., .86, np.hypot(dx/357., (y-418.)/408.))
    reach *= _fade(333., 385., y)
    grain = np.random.default_rng(74903).standard_normal(x.shape, dtype='f')
    lip, folds, contact, roll = _lip_folds(x, y, grain)

    # A diagonal strip of pale paint crosses the left nostril. Follow its
    # own slant and recover the surrounding shadow inside this tiny opening.
    u = x - 472.
    v = y - 489. - .38*u
    opening = _fade(1.45, .58, np.hypot(u/16., v/8.))
    shade = _fade(1.68, .38, np.hypot((u+1.)/11., (v-.44)/5.7))
    # Match the hue in the other nostril without mirroring the silhouette.
    shadow = maps['D'][491:495, 558:564].mean(axis=(0, 1))
    colour = gaussian_filter(d, (2., 2., 0.))
    colour += (.79*shade)[..., None]*(shadow-colour)
    opposite = _fade(1.35, .75, np.hypot((x-560.)/16., (y-493.)/12.))
    d += (.49*opposite)[..., None]*(colour - d)
    d += opening[..., None]*(colour - d)

    # Retain the scale of the original blush. Use broader colour variation
    # on the cheek and finer relief where the side of the nose meets it.
    skin = reach * (1.-lip) * _fade(132., 186., d[..., 0])
    cheek = np.exp(-(((abs(dx)-210.)/104.)**2 + ((y-411.)/109.)**2))
    nose = np.exp(-((dx/134.)**2 + ((y-454.)/93.)**2))
    tone = 22.*(gaussian_filter(grain, 5.) - gaussian_filter(grain, 19.))
    fine = gaussian_filter(grain, .93) - gaussian_filter(grain, 2.3)
    pore = _fade(-.26, -.67, fine) * (.44 + .48*cheek + .61*nose)
    d += (skin * tone * (.46 + cheek))[..., None] * [.44, 1.9, 1.42]
    d += (skin * (4.8*fine - 10.*pore))[..., None] * [1., .94, .84]
    orm[..., 1] += skin * (2.3*tone + 13.*pore - 6.*nose)
    height = skin * (.09*fine - .132*pore)

    # Faint columns rise from the peaks of the bow, merging under the nose.
    ridge = np.exp(-((abs(dx)-(.24*(y-525.)+15.))/10.)**2)
    philtrum = (ridge - .58*np.exp(-(dx/12.)**2)) * np.exp(-((y-562.)/33.)**2)
    height += .68*philtrum - .76*shade
    d += philtrum[..., None]*[2.7, 3.6, 3.2]

    # Soften the earlier periodic comb in the normal map only. Keep the
    # large-scale roundness of the lips and add irregular tapered furrows.
    bow = _fade(1., .65, np.hypot(dx/149., (y-607.)/28.))
    # Increase contrast across the bow without sharpening pore-sized marks.
    soft = gaussian_filter(d, (1.6, 1.2, 0.))
    d += (.44*bow)[..., None]*(soft - gaussian_filter(d, (5., 5., 0.)))
    d += (.54*lip)[..., None]*(gaussian_filter(d, (1.65, .67, 0.)) - d)
    d += (10.*folds - 13.*contact + 3.*roll)[..., None]*[1., .42, .42]
    orm[..., 1] -= 12.*folds + 13.*roll - 11.*contact
    height += .30*folds - .25*contact
    gy, gx = np.gradient(gaussian_filter(height, .65))
    normal = n / 127.5 - 1.
    normal += (.49*lip)[..., None]*(gaussian_filter(normal, (1., 3., 0.)) - normal)
    normal[..., 0] += gy
    normal[..., 1] += gx
    normal /= np.maximum(1.e-5, np.linalg.norm(normal, axis=-1, keepdims=True))
    use = reach > 0.
    n[use] = (normal[use] + 1.)*127.5
