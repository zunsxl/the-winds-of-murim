"""Large forms for the shared cloth and hide: folds, creases and handling. Called by tiles.py.

A weave tile is 11 to 16 cm wide, so new garments would hang like painted wood.
These two tiles are wide enough to lie on a trouser leg or an apron without
repeating. The material adds them over the weave at the same Detail coordinates.
N is the slope of the folds. ORM holds masks: R open to the sky, 1, down to the
bottom of a fold, 0. G even tone at .5, handled dark below, bleached above.
B the ridge of a fold, where cloth rubs pale.
"""
import numpy as np
from scipy import ndimage as ndi

WIDTH = .72


def warp(f, a, x, y):
    """`a` read at tile coordinates 0 to 1, wrapped. y runs up."""
    return ndi.map_coordinates(a, ((1. - y) * f.n - .5, x * f.n - .5), order=1, mode='grid-wrap')


def pleats(f, nx, ny, shear, mm, valley):
    """Rounded folds with a tight valley between them, `mm` high. shear leans them by whole tiles."""
    n = f.noise(nx, ny)
    n = warp(f, n, f.x + shear * f.y + .035 * f.noise(4, 5, 2), f.y)
    return mm * (np.sqrt(n * n + valley**2) - valley)


def relief(f, height, mm):
    """Ridge and hollow of a height field at about `mm`, each 0 to 1.

    A hollow is as wide as the fold and has no edge. A thin even line reads as paint.
    """
    from tiles import smooth
    bend = f.blur(height, mm) - f.blur(height, mm * 2.6)
    deep = f.blur(height, mm * 1.6) - f.blur(height, mm * 9.)
    return smooth(.35, 2.3, bend / bend.std()), smooth(-.2, 2.8, -deep / deep.std())


def strokes(f, count, long, turn, spread, bow, mm):
    """Lines that swell and taper, `long` (low, high) millimetres, near the angle `turn` in radians. 0 to 1."""
    out = np.zeros((f.n, f.n), 'f')
    per = f.n / (f.width * 1000.)
    for _ in range(count):
        size, a = f.rng.uniform(*long) * per, turn + spread * f.rng.standard_normal()
        t = np.linspace(-1., 1., int(size * 2) + 2)
        side = bow * size * (f.rng.standard_normal() * t * t + .35 * f.rng.standard_normal() * np.sin(3. * t + f.rng.uniform(0, 6)))
        x = f.rng.random() * f.n + .5 * size * t * np.cos(a) - side * np.sin(a)
        y = f.rng.random() * f.n + .5 * size * t * np.sin(a) + side * np.cos(a)
        np.maximum.at(out, (y.astype('i') % f.n, x.astype('i') % f.n), (f.rng.uniform(.4, 1.) * (1. - t * t)).astype('f'))
    return np.clip(f.blur(out, mm) * mm * per * 2.4, 0., 1.)


def cloth(f):
    """Hanging folds along the warp, slanting pulls across them and a little crumple."""
    from tiles import smooth
    where = lambda a, b, n: smooth(a, b, n)
    hang = pleats(f, 10, 2, 0, 17., .08) * (.45 + .55 * where(-.9, .7, f.noise(3, 3)))
    pull = pleats(f, 8, 2, 1, 11., .07) * where(-.1, .9, f.noise(4, 4)) + pleats(f, 8, 2, -1, 11., .07) * where(-.1, .9, f.noise(4, 4))
    buckle = pleats(f, 6, 13, 0, 3., .10) * where(.2, 1.1, f.noise(4, 5))
    crumple = pleats(f, 26, 24, 0, 1.2, .15) * where(-.4, .9, f.noise(5, 5))
    # Books, boxes and other stiff things covered in cloth start at the origin. The cloth lies flat there.
    away = [abs((q - .05 / f.width + .5) % 1. - .5) * f.width for q in (f.x, f.y)]
    # A wide, uneven shore: folds run out in it and never stop at a line.
    stiff = smooth(.285, .155, (away[0]**4 + away[1]**4)**.25 + .030 * f.noise(6, 6, 2))
    height = (f.blur(hang + pull + buckle, 2.6) + f.blur(crumple, 1.2)) * (1. - .96 * stiff)
    ridge, hollow = relief(f, height, 3.4)
    tone = .5 + (.11 * f.noise(6, 6, 4) + .05 * f.noise(20, 18, 3)) * (1. - .6 * stiff)
    return height, ridge * (.7 + .3 * np.tanh(f.noise(60, 60, 2))), hollow, tone


def hide(f):
    """A worked apron or belt: slack waves, broken creases across the bend, scuffs and dark hand marks."""
    from tiles import smooth
    slack = f.blur(pleats(f, 4, 3, 0, 13., .25) + pleats(f, 5, 3, 1, 9., .22) * smooth(-.2, .8, f.noise(3, 3)), 6.)
    # Hide breaks in bundles of short lines where it keeps folding.
    crease = strokes(f, 210, (18., 95.), 0., .16, .05, .75) * (.45 + .55 * smooth(-.5, .6, f.noise(4, 7, 2)))
    crease = np.maximum(crease, .7 * strokes(f, 60, (15., 60.), .9, .5, .07, .7))
    height = slack - .85 * crease + .35 * f.noise(26, 26, 3)
    ridge, hollow = relief(f, slack, 6.)
    scuff = smooth(.25, 1.6, f.noise(8, 9, 2) + .55 * f.noise(60, 60, 3))
    score = strokes(f, 130, (10., 70.), .7, 1.4, .02, .30)
    hand = smooth(.15, 1.4, f.noise(6, 6, 2)) * (.75 + .25 * np.tanh(f.noise(40, 40, 2)))
    tone = .5 + .05 * f.noise(6, 6, 4) + .28 * scuff + .20 * score - .30 * hand - .14 * crease
    return height, np.maximum(ridge * .8, .7 * scuff), np.maximum(hollow * .7, crease), tone


def make(name, size):
    import core
    from tiles import Field, normal, write
    core.MAPS.mkdir(parents=True, exist_ok=True)
    f = Field(name, min(size, 1024), WIDTH)        # .7 mm a pixel is plenty for a fold
    height, ridge, hollow, tone = DRAPES[name][0](f)
    write(name, 'N', normal(height.astype('f'), WIDTH) * .5 + .5)
    write(name, 'ORM', np.stack((1. - hollow, tone, ridge), -1))
    return name, {'width_m': WIDTH, 'about': DRAPES[name][1], 'maps': ['N', 'ORM'],
                  'mean_ridge': round(float(ridge.mean()), 3), 'mean_hollow': round(float(hollow.mean()), 3)}


DRAPES = {'Drape': (cloth, 'folds for hemp, linen, silk and quilting'), 'Hide': (hide, 'waves, creases and scuffs for leather')}
