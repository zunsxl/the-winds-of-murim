"""Materials for the body maps: each painter turns clean dye into cloth, hide or metal.

Every field is one value per covered texel. Lengths are millimetres unless a
name says otherwise. `u` runs along the weft and `v` along the warp.
"""
from dataclasses import dataclass, field

import numpy as np

import tiles
from tiles import smooth

# Roughness, spread, sheen of a rubbed place, weave weights in CLS (hemp, silk, hide, quilt).
KINDS = {
    'hemp': dict(rough=.885, rub=-.10, slub=.020, cls=(1., 0., 0., 0.), fold=1.),
    'linen': dict(rough=.80, rub=-.10, slub=.014, cls=(.62, 0., 0., 0.), fold=.9),
    'quilt': dict(rough=.84, rub=-.10, slub=.012, cls=(0., 0., 0., 1.), fold=.6),
    'silk': dict(rough=.64, rub=-.06, slub=.012, cls=(0., 1., 0., 0.), fold=.8),
    'leather': dict(rough=.60, rub=-.13, slub=0., depth=.62, cls=(0., 0., 1., 0.), fold=.8),
    'lacquer': dict(rough=.60, rub=-.19, slub=0., cls=(0., 0., .22, 0.), fold=.5),
    'timber': dict(rough=.60, rub=-.10, slub=0., cls=(0., 0., 0., 0.), fold=.5),
    'iron': dict(rough=.46, rub=-.08, slub=0., cls=(0., 0., 0., 0.), fold=.5, metal=1.),
    'bronze': dict(rough=.44, rub=-.08, slub=0., cls=(0., 0., 0., 0.), fold=.5, metal=1.),
}
CLOTH = ('hemp', 'linen', 'quilt', 'silk')
DUST = np.array([.150, .122, .088], 'f')
GRIME = np.array([.018, .014, .010], 'f')


def bolt(n):
    """Each garment is cut from its own bolt."""
    return (137. * n) % 640., (263. * n) % 640.


class Yarn:
    """Periodic fields in the plane of the cloth, sampled at any place in millimetres."""

    def __init__(self, seed, size=1024, span=640.):
        f = tiles.Field(f'yarn {seed}', size, span / 1000.)
        self.span, self.n = span, size
        def streak(along, across, bias):
            a = f.blur(f.white(), (across, along))
            a /= a.std()
            return np.sign(a) * np.maximum(abs(a) - bias, 0.)
        weft = .62 * streak(13., .55, .25) + .5 * streak(34., .9, .5)
        warp = np.rot90(.5 * streak(16., .55, .3) + .5 * streak(52., .8, .55))
        self.slub = self.norm(weft + .62 * warp)
        # Slubs in cloth are short and scattered. Long ones read as stripes.
        self.knot = self.norm(streak(4., .7, 1.1) + .7 * np.rot90(streak(3.2, .7, 1.2)) + .5 * streak(8., 1.6, .9))
        # Where a hide keeps folding: soft lines across its length, and a net of pores.
        self.fold = np.exp(-(self.norm(f.noise(5, 26, 2)) / .20)**2).astype('f')
        self.pore = smooth(.9, 2.4, -self.norm(f.blur(f.white(), .62)))
        self.scratch = self.scratches(f, size, span / size)
        self.cloud = self.norm(f.noise(9, 7, 3))
        self.drift = self.norm(f.noise(16, 5, 3))
        self.grit = self.norm(f.noise(110, 110, 3))
        self.speck = self.norm(f.noise(48, 48, 2))

    def scratches(self, f, n, step):
        """Thin scores that run every way, as a knife or a pot rim leaves them."""
        fx, fy = np.meshgrid(np.fft.rfftfreq(n, step), np.fft.fftfreq(n, step))
        out = np.zeros((n, n))
        for turn in (.35, 1.0, 1.75, 2.5):
            a, b = fx * np.cos(turn) + fy * np.sin(turn), fy * np.cos(turn) - fx * np.sin(turn)
            line = np.fft.irfft2(np.fft.rfft2(f.white()) * np.exp(-2. * np.pi**2 * ((a * 7.)**2 + (b * .40)**2)), (n, n))
            out = np.maximum(out, smooth(2.6, 4.2, line / line.std()))
        return out.astype('f')

    def woven(self, u, v, wide=108.):
        """The flower of the brocade tile, 0 ground to 1 figure, `wide` millimetres across."""
        if not hasattr(self, 'figure'):
            self.figure = np.asarray(tiles.medallions(tiles.Field('figure', self.n, .108)), 'f')
        return self.at('figure', u, v, wide / self.span)

    @staticmethod
    def norm(a):
        return ((a - a.mean()) / a.std()).astype('f')

    def at(self, name, u, v, scale=1.):
        a, n = getattr(self, name), self.n
        x, y = u * (n / self.span / scale), v * (n / self.span / scale)
        i, j = np.floor(x).astype('i'), np.floor(y).astype('i')
        p, q = (x - i).astype('f'), (y - j).astype('f')
        i0, j0 = i % n, j % n
        i1, j1 = (i0 + 1) % n, (j0 + 1) % n
        return ((a[j0, i0] * (1 - p) + a[j0, i1] * p) * (1 - q) + (a[j1, i0] * (1 - p) + a[j1, i1] * p) * q)


@dataclass
class Place:
    """What the painter may know about each texel of one garment."""
    P: np.ndarray          # metres on the bind mesh
    N: np.ndarray
    broad: np.ndarray      # the normal averaged over a hand's width, for sun and dust
    u: np.ndarray
    v: np.ndarray
    ao: np.ndarray         # 0 closed to 1 open
    ridge: np.ndarray      # -1 deep fold to 1 sharp convex edge, at about a centimetre
    over: np.ndarray       # distance to an edge where this garment lies on top
    under: np.ndarray      # distance to an edge where it goes beneath another
    drop: np.ndarray       # height above this garment's own lower edge, metres
    fine: np.ndarray       # small marks kept from the paint: seams, cords, cuts
    rub: np.ndarray        # hand-placed contact, 0 to 1


@dataclass
class Paint:
    colour: np.ndarray
    rough: np.ndarray
    metal: np.ndarray
    ao: np.ndarray
    height: np.ndarray
    notes: dict = field(default_factory=dict)


def hexed(text):
    c = np.array([int(text[k:k + 2], 16) for k in (0, 2, 4)], 'f') / 255.
    return np.where(c > .04045, ((c + .055) / 1.055)**2.4, c / 12.92).astype('f')


def mix(a, b, t):
    return a + (b - a) * t[:, None]


def dashes(distance, phase, gap=5.4, length=.62, half=.42):
    """Running stitches `distance` from their line, one every `gap` millimetres."""
    run = abs((phase / gap) % 1. - .5) * gap
    return smooth(half + .25, half - .2, abs(distance)) * smooth(length * gap / 2 + .3, length * gap / 2 - .3, run)


def street(t, dirt, cloud, grit):
    """Road dust on shoes: thick along the sole and in the seams, thin on top."""
    low = smooth(.125, .012, t.P[:, 2] + .014 * cloud) * (.62 + .38 * np.tanh(grit + .5 * cloud))
    return np.clip(dirt * low * (.55 + .5 * smooth(.0, -.6, t.ridge) + .35 * smooth(6., 1., np.minimum(t.under, t.over))), 0, .8)


def cloth(kind, dye, t, yarn, g):
    k = KINDS[kind]
    u, v = t.u, t.v
    slub, cloud = yarn.at('knot', u, v), yarn.at('cloud', u, v)
    drift, grit = yarn.at('drift', u, v, 1.7), yarn.at('grit', u, v)
    hue = float(dye.mean())
    faded = dye * .55 + (hue * .62 + .030) * np.array([1.02, 1., .97], 'f')
    up = smooth(-.15, .95, t.broad[:, 2]) * (.6 + .4 * smooth(.45, .9, t.ao))
    high = smooth(.5, 1.4, t.P[:, 2])
    sun = up * (.35 + .65 * high) * (.75 + .25 * np.tanh(cloud))
    # Threadbare along sharp folds and free edges, only where the cloth is exposed.
    crest = smooth(.18, .85, t.ridge) * smooth(.35, .8, t.ao)
    edge = smooth(2.6, .4, t.over) * (.55 + .45 * np.tanh(grit + .4))
    wear = np.clip(g.get('wear', .5) * (.8 * crest * (.55 + .45 * np.tanh(grit)) + .8 * edge) + .9 * t.rub, 0, 1)
    c = np.repeat(dye[None], len(u), 0)
    c = mix(c, faded, np.clip(g.get('fade', .5) * sun + .7 * wear, 0, .92))
    tone = 1. + k['slub'] * slub * (1. + .5 * wear) + .028 * cloud + .035 * drift + .012 * grit
    # True crevices only. The scene supplies every other shadow.
    crease = smooth(.55, .12, t.ao) * .30 + smooth(-.25, -1., t.ridge) * .12
    tuck = .55 * np.exp(-t.under / 3.2)
    tone = tone * (1. - np.clip(crease + tuck, 0, .72))
    keep = np.clip(t.fine, -.55, .30) * g.get('marks', .5)
    tone = tone * np.exp(keep)
    c = c * np.maximum(tone, .12)[:, None]
    # Street dust rises from the ground, thickest on folds that brush the road.
    dirt = g.get('dirt', .6)
    low = smooth(.52, .06, t.P[:, 2] + .035 * cloud) * (.55 + .45 * np.tanh(.7 * drift + .6 * grit))
    hem = smooth(.075, .0, t.drop + .010 * cloud) * smooth(.95, .5, t.P[:, 2])
    dust = np.clip(dirt * (.62 * low + .22 * hem * (.5 + .5 * np.tanh(grit))), 0, .75)
    c = mix(c, DUST * (.75 + .1 * cloud[:, None]), np.maximum(dust, street(t, dirt, cloud, grit)))
    damp = dirt * smooth(.034, .004, t.drop + .006 * cloud) * smooth(.60, .25, t.P[:, 2])
    c = c * (1. - .42 * damp)[:, None]
    # A hand-sewn hem: a sunk line of stitches, then the soft swell of the turned edge.
    line = g.get('hem', 7.)
    phase = np.where(abs(t.N[:, 2]) > .8, u, u + .7 * v)
    height = .75 * slub * k['slub'] + .9 * keep * .4
    if line:
        dash = dashes(t.over - line, phase) * smooth(60., 30., t.over)
        sunk = np.exp(-((t.over - line) / 1.3)**2)
        thread = np.clip(faded * 1.25 + .012, 0, 1)
        c = mix(c * (1. - .16 * sunk)[:, None], thread, .62 * dash)
        pucker = np.cos(phase / 5.4 * 2 * np.pi) * np.exp(-abs(t.over - line) / 3.5)
        height = height - .32 * sunk + .20 * dash + .09 * pucker
    height = height + .85 * (1. - np.exp(-t.over / 1.1))
    rough = k['rough'] + .018 * np.tanh(cloud) + .008 * slub + k['rub'] * wear + .05 * dust - .20 * damp - .03 * sun
    if kind == 'silk':
        rough = rough + .035 * np.tanh(drift) + .03 * smooth(-.1, -.8, t.ridge)
        if 'figure' in g:      # Woven figure: long floats catch light, the ground stays matt.
            f = yarn.woven(u, v, g['figure']) - .25
            c = c * (1. + .12 * f)[:, None]        # The pattern lives in the sheen
            rough = rough + .08 - .20 * f
            height = height + .10 * f
    ao = (1. - .55 * np.exp(-t.under / 4.)) * (1. - .5 * np.clip(-keep, 0, .5))
    return Paint(c, rough, np.zeros_like(u), ao, height)


def leather(kind, dye, t, yarn, g):
    k = KINDS[kind]
    u, v = t.u, t.v
    cloud, grit = yarn.at('cloud', u, v), yarn.at('grit', u, v)
    drift = yarn.at('drift', u, v, 1.3)
    # Creases gather where the hide bends. The tile supplies the grain itself.
    crease = smooth(-.10, -.75, t.ridge)
    crest = smooth(.10, .7, t.ridge) * smooth(.3, .75, t.ao)
    edge = smooth(4., .3, t.over)
    wear = np.clip(g.get('wear', .5) * (.9 * crest + .75 * edge * (.6 + .4 * np.tanh(grit))) + t.rub, 0, 1)
    burnt = dye * np.array([1.6, 1.42, 1.25], 'f') + .008
    c = np.repeat(dye[None], len(u), 0)
    c = mix(c, burnt, .55 * wear)
    tone = 1. + .055 * cloud + .05 * drift + .03 * grit - .18 * crease
    tone = tone * (1. - np.clip(.32 * smooth(.55, .12, t.ao) + .5 * np.exp(-t.under / 3.), 0, .7))
    keep = np.clip(t.fine, -.6, .22) * g.get('marks', .5)
    c = c * np.maximum(tone * np.exp(keep), .1)[:, None]
    c = mix(c, GRIME, .45 * smooth(-.15, -.9, t.ridge) * smooth(.8, .3, t.ao))
    dirt = g.get('dirt', .5)
    low = smooth(.34, .02, t.P[:, 2] + .03 * cloud) * (.5 + .5 * np.tanh(drift + .7 * grit))
    c = mix(c, DUST * .8, np.maximum(np.clip(dirt * .55 * low, 0, .7), street(t, dirt, cloud, grit)))
    height = .25 * keep + .03 * grit
    raw = g.get('raw', 0.)
    if raw:
        # Undressed hide: open pores, folds at the waist, a scuffed lap and dark hand marks.
        pore, line = yarn.at('pore', u, v), yarn.at('fold', u, v)
        z = t.P[:, 2]
        low_z, high_z = np.quantile(z, (.02, .98))
        place = (z - low_z) / max(high_z - low_z, 1e-3)
        speck, score = yarn.at('speck', u, v, .45), yarn.at('scratch', u, v)
        # Folds sit under the belt and fade out over the belly.
        waist = raw * smooth(.58, .90, place + .05 * cloud) * (.55 + .45 * np.tanh(1.5 * drift))
        lap = raw * smooth(.22, .48, place) * smooth(.95, .66, place) * smooth(.1, .7, -t.broad[:, 1])
        # Rubbed patches have no direction. Their shores break up in the grain.
        patchy = smooth(-.2, 1.9, .75 * yarn.at('cloud', u + 40., v, .55) + .5 * speck + .4 * grit)
        scuff = np.clip(lap * patchy + .5 * raw * patchy * smooth(.14, .0, place), 0, 1)
        score = score * np.clip(.35 * raw + .65 * lap, 0, 1)
        hand = raw * smooth(.35, 1.5, yarn.at('cloud', u + 151., v + 67., .62)) * smooth(.30, .55, place)
        c = c * (1. - .34 * waist * line - .34 * hand - .16 * raw * pore)[:, None]
        c = mix(c, c * .75 + np.array([.052, .042, .032], 'f'), .50 * scuff + .42 * score)
        height = height - 1.15 * waist * line - .13 * raw * pore - .06 * score + raw * (.05 * speck + .05 * grit)
    line = g.get('hem', 6.)
    if line:
        phase = u + .7 * v
        dash = dashes(t.over - line, phase, 6.5, .66, .55) * smooth(60., 30., t.over)
        sunk = np.exp(-((t.over - line) / 1.1)**2)
        c = mix(c * (1. - .25 * sunk)[:, None], np.array([.135, .105, .07], 'f'), .7 * dash)
        height = height - .38 * sunk + .30 * dash
    height = height + 1.1 * (1. - np.exp(-t.over / .9))
    rough = k['rough'] + .045 * np.tanh(cloud) + .10 * crease + k['rub'] * wear + .16 * dirt * low \
        + .10 * smooth(-.1, -.8, t.ridge) + .012 * grit
    if raw:
        rough = rough + raw * .15 + .10 * scuff - .13 * hand + .04 * raw * pore
    ao = (1. - .55 * np.exp(-t.under / 4.)) * (1. - .3 * crease)
    return Paint(c, rough, np.zeros_like(u), ao, height)


def lacquer(kind, dye, t, yarn, g):
    k = KINDS[kind]
    cloud, grit, drift = (yarn.at(n, t.u, t.v) for n in ('cloud', 'grit', 'drift'))
    crest = smooth(.12, .7, t.ridge)
    edge = smooth(2.5, .3, t.over)
    wear = np.clip(g.get('wear', .4) * np.maximum(crest, edge) * (.4 + .6 * np.tanh(grit + .5)) + t.rub, 0, 1)
    under = dye * .7 + np.array([.045, .020, .012], 'f')
    keep = np.clip(t.fine, -.5, .3) * g.get('marks', .5)
    c = mix(np.repeat(dye[None], len(t.u), 0), under, .7 * wear)
    c = c * ((1. + .04 * cloud + .02 * grit) * np.exp(keep)
             * (1. - .5 * np.exp(-t.under / 3.)) * (1. - .25 * smooth(.5, .1, t.ao)))[:, None]
    dust = .22 * smooth(-.1, -.8, t.ridge) + .10 * smooth(.6, 1., t.N[:, 2])
    c = mix(c, DUST * .7, dust * g.get('dirt', .5))
    # Old lacquer is dull. Hands and sleeves have rubbed the ribs and the rim to a soft shine.
    rough = k['rough'] + .04 * np.tanh(cloud) + k['rub'] * np.maximum(wear, .6 * np.maximum(crest, edge)) + .20 * dust + .012 * grit
    height = .5 * keep * .4 + .01 * drift + .7 * (1. - np.exp(-t.over / .9))
    return Paint(c, rough, np.zeros_like(rough), 1. - .5 * np.exp(-t.under / 4.), height)


def timber(kind, dye, t, yarn, g):
    k = KINDS[kind]
    fibre = yarn.at('slub', t.v, t.u, .8)
    cloud = yarn.at('cloud', t.u, t.v)
    keep = np.clip(t.fine, -.5, .3) * g.get('marks', .5)
    c = np.repeat(dye[None], len(t.u), 0)
    c = c * ((1. + .10 * fibre + .04 * cloud) * np.exp(keep) * (1. - .5 * np.exp(-t.under / 3.)))[:, None]
    rough = k['rough'] + .04 * fibre + k['rub'] * np.clip(smooth(.1, .7, t.ridge) + t.rub, 0, 1)
    return Paint(c, rough, np.zeros_like(rough), 1. - .5 * np.exp(-t.under / 4.), .05 * fibre + .2 * keep)


def metal(kind, dye, t, yarn, g):
    k = KINDS[kind]
    cloud, grit, drift, speck = (yarn.at(n, t.u, t.v, .7) for n in ('cloud', 'grit', 'drift', 'speck'))
    keep = np.clip(t.fine, -.7, .25) * g.get('marks', .45)
    hollow = np.clip(smooth(-.05, -.8, t.ridge) + .8 * smooth(.6, .2, t.ao) + np.clip(-keep, 0, .3), 0, 1)
    crest = np.clip(smooth(.08, .6, t.ridge) + t.rub + .7 * smooth(2., .2, t.over), 0, 1)
    tarnish = np.clip(.30 + .16 * drift + .10 * speck + .6 * hollow - .5 * crest, 0, 1)
    dark = np.array([.050, .038, .030], 'f') if kind == 'iron' else np.array([.040, .034, .020], 'f')
    c = mix(np.repeat(dye[None], len(t.u), 0), dark, np.clip((.72 if kind == 'iron' else 1.1) * tarnish, 0, 1))
    c = c * ((1. + .05 * cloud + .03 * grit + .20 * crest) * np.exp(.6 * keep) * (1. - .5 * np.exp(-t.under / 2.5)))[:, None]
    rough = k['rough'] + .20 * tarnish - .09 * crest + .03 * grit + .03 * np.tanh(cloud)
    height = .035 * drift + .02 * speck + .45 * keep + .5 * (1. - np.exp(-t.over / .8))
    return Paint(c, rough, 1. - .55 * smooth(.55, 1., tarnish), 1. - .5 * np.exp(-t.under / 3.) - .2 * hollow, height)


def lamellar(kind, dye, t, yarn, g):
    """Rows of laced iron leaves on the cloth grid. Each leaf is its own piece of metal."""
    wide, tall = g.get('leaf', (23., 41.))
    row = np.floor(t.v / tall)
    y = t.v - row * tall                          # 0 at the leaf's lower lip
    shift = t.u + (row % 2) * wide * .5
    col = np.floor(shift / wide)
    x = shift - (col + .5) * wide
    r = np.modf(abs(np.sin(row * 127.1 + col * 311.7) * 43758.5453))[0].astype('f')
    s = np.modf(abs(np.sin(row * 269.5 + col * 183.3) * 24634.6345))[0].astype('f')
    # Rounded lower corners, a bevelled lip and a gap to the next leaf.
    cx, cy = abs(x) - (wide * .5 - 5.), 5. - y
    corner = np.where((cx > 0) & (cy > 0), np.hypot(np.maximum(cx, 0), np.maximum(cy, 0)) - 5.,
                      np.maximum(abs(x) - wide * .5, -y))
    inner = -corner - .55
    lip = smooth(0., 1.5, inner)
    gap = smooth(.35, -.25, inner)
    # Two pairs of laces near the top of each leaf, and one low on the lip.
    lace, hole = np.zeros_like(t.u), np.zeros_like(t.u)
    for lx, y0, y1 in ((-4.6, tall - 17., tall - 6.), (4.6, tall - 17., tall - 6.)):
        inside = smooth(y0 - .6, y0 + .6, y) * smooth(y1 + .6, y1 - .6, y)
        lace = np.maximum(lace, smooth(1.35, .85, abs(x - lx)) * inside)
        for hy in (y0, y1):
            hole = np.maximum(hole, smooth(1.7, 1.1, np.hypot(x - lx, y - hy)))
    base = Place(**{**t.__dict__, 'u': t.u + 211. * r, 'v': t.v + 173. * s, 'over': np.full_like(t.u, 99.),
                    'fine': t.fine * .0, 'ridge': t.ridge * .5})
    out = metal(kind, dye * (1.), base, yarn, g)
    tone = .72 + .50 * r
    rust = smooth(.80, 1., s)[:, None] * np.array([.030, .008, -.004], 'f')
    c = out.colour * tone[:, None] + rust
    edge = smooth(2.6, .6, inner) * smooth(-.3, .4, inner)
    c = c * (1. + .55 * edge * (.6 + .4 * r))[:, None]
    shade = smooth(tall - 1., tall - 9., y)        # the row above casts a real step here
    c = c * (.45 + .55 * shade)[:, None]
    cord = hexed(g.get('lace', '381F1C'))
    twist = .75 + .35 * np.sin((y + x * 1.4) * 2.6)
    c = mix(c, cord, np.clip(lace, 0, 1)) * np.where(lace > .5, twist, 1.)[:, None]
    c = mix(c, np.array([.004, .0035, .003], 'f'), np.clip(gap + .85 * hole * (1. - lace), 0, 1))
    covered = np.clip(lace + gap, 0, 1)
    height = out.height + 1.15 * lip + .035 * (wide * .5 - abs(x)) - .55 * smooth(tall - 10., tall, y) \
        + .75 * lace - .5 * hole + (r - .5) * .05 * x + (s - .5) * .035 * (y - tall / 2)
    rough = out.rough + .10 * (s - .5) - .05 * edge
    return Paint(c, rough + (.88 - rough) * covered, out.metal * (1. - covered),
                 out.ao * (1. - .55 * gap) * (.55 + .45 * shade), height, {'covered': covered})


def band(kind, dye, t, yarn, g):
    """A narrow woven border: lozenges between two rails, in a second thread."""
    out = cloth(kind, dye, t, yarn, g)
    wide = g.get('leaf', 15.)
    a, b = abs((t.u / wide) % 1. - .5) * wide, abs((t.v / wide) % 1. - .5) * wide
    d = a + b
    lozenge = np.maximum(smooth(.95, .55, abs(d - wide * .34)), smooth(1.9, 1.4, d))
    lozenge = np.maximum(lozenge, smooth(1.5, 1.0, abs(d - wide)))
    rail = np.maximum(smooth(.95, .55, abs(t.over - 2.2)), smooth(.7, .4, abs(t.over - 4.4)))
    figure = np.maximum(lozenge * smooth(5.2, 6.2, t.over), rail)
    figure = figure * (.80 + .20 * np.tanh(yarn.at('grit', t.u, t.v) + 1.))
    thread = hexed(g['thread']) * (1. + .08 * yarn.at('slub', t.u, t.v))[:, None]
    shade = out.colour.mean(1) / max(float(dye.mean()), 1e-4)
    out.colour = mix(out.colour, thread * np.clip(shade, .3, 1.3)[:, None], .85 * figure)
    out.height = out.height + .22 * figure
    return out


def stud(paint, t, yarn, dye, at, radius, seed):
    """A domed rivet head over a sculpted bump, with grime pressed around its foot."""
    d = np.linalg.norm(t.P - at, axis=1) * 1000.
    k = np.flatnonzero(d < radius * 2.2)
    r = d[k] / radius
    on = smooth(1.04, .92, r)
    grit = yarn.at('grit', t.u[k] + 31. * seed, t.v[k])
    c = dye * (.75 + .45 * smooth(1., .2, r) + .10 * grit)[:, None]
    foot = np.exp(-((r - 1.06) / .16)**2)
    paint.colour[k] = mix(paint.colour[k], c, on) * (1. - .7 * foot)[:, None]
    paint.metal[k] = np.maximum(paint.metal[k] * (1. - on), on * smooth(-1.9, -1., grit))
    paint.rough[k] += (.44 + .05 * grit - paint.rough[k]) * on
    paint.height[k] = paint.height[k] * (1. - on) + on * .9 * np.sqrt(np.maximum(1. - r * r, 0.)) - .35 * foot
    paint.ao[k] *= 1. - .5 * foot
    paint.notes.setdefault('covered', np.zeros_like(t.u))[k] += on


PAINTERS = {'hemp': cloth, 'linen': cloth, 'quilt': cloth, 'silk': cloth, 'leather': leather,
            'lacquer': lacquer, 'timber': timber, 'iron': metal, 'bronze': metal}
PATTERNS = {'lamellar': lamellar, 'band': band}


def patch(paint, t, yarn, dye, box, seed):
    """Sew a mend on: `box` is centre u, v, width, height in millimetres and an angle."""
    u0, v0, w, h, angle = box
    a = np.radians(angle)
    du, dv = t.u - u0, t.v - v0
    x, y = du * np.cos(a) + dv * np.sin(a), dv * np.cos(a) - du * np.sin(a)
    wob = 1.1 * yarn.at('cloud', x + 97. * seed, y, .35)
    inside = np.minimum(w / 2 - abs(x), h / 2 - abs(y)) + wob
    on = smooth(-.3, .3, inside)
    slub, cloud = yarn.at('knot', x + 211. * seed, y - 87. * seed), yarn.at('cloud', x, y + 50. * seed)
    c = dye * (1. + .03 * slub + .05 * cloud)[:, None]
    # Whip stitches cross the edge at a slant.
    along = np.where(w / 2 - abs(x) < h / 2 - abs(y), y, x)
    run = ((along + .45 * inside) / 5.2) % 1. - .5
    whip = smooth(.13, .07, abs(run)) * smooth(-2.4, -1.7, inside) * smooth(3.6, 2.9, inside)
    lip = np.exp(-((inside + .3) / .7)**2)
    paint.colour[:] = mix(paint.colour, c, on) * (1. - .45 * lip)[:, None]
    paint.colour[:] = mix(paint.colour, dye * 2.1 + .035, .8 * whip)
    paint.height += .55 * on * (1. - np.exp(-np.maximum(inside, 0) / .8)) + .28 * whip \
        - .22 * np.exp(-((inside - 2.6) / 1.2)**2)
    paint.ao *= 1. - .35 * lip
    return on
