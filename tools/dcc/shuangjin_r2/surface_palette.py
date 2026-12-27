"""Shared slots, the lift that keeps dark cloth apart in shade, and quiet colours for first-pass equipment. NumPy only.

LIFT is one number for the clothes of the whole cast: 0 leaves every dye as written.
"lift" in cast/<NN>/surface.json replaces it for one person, and "rich" replaces RICH.
Both also work in one garment there, and "pieces" sets them for new garments by name.
"""
import re

import numpy as np

LIFT = .7
# How much of the gain in chroma a dye with a clear hue keeps, 0 to 1. Below 1 it gets lighter but not brighter.
RICH = 1.
# How much of the lift a material takes. Fray is the torn edge of cloth. Everything else keeps its dye.
TAKES = {'Hemp': 1., 'Linen': 1., 'Silk': 1., 'Quilt': 1., 'Brocade': 1., 'Damask': 1., 'Fray': 1., 'Leather': .5}
CERAMIC = 'porcelain|celadon|glaze|spout|pouring|domed cover|lid finial|bail lug|water leaf|clay foot|oxide lip|jade|seal stone|bead|guard inset|carved seal'
LACQUER = 'lacquer|inlaid|reckoning|nesting hoop|vent shade|incense case|hanging cap'
LINEN = 'manifest|paper|account|dispatch|cover|liner|folded top|grip cloth|hanging folds|binding|piping|signal|kerchief'
ROPE = 'warp|rope|toggle turns|braid|hoist|plait'
SILK = 'silk|tassel|sealing cord|yarn'
# Lightness and chroma ceilings. Metals keep their light, paper stays readable.
CEILING = {'Ceramic': (66., 16.), 'Linen': (58., 14.), 'Bronze': (52., 26.), 'Iron': (60., 5.), 'Timber': (42., 18.),
           'Leather': (32., 15.), 'Lacquer': (24., 20.), 'Silk': (36., 24.), 'Rope': (48., 15.), 'Hemp': (40., 16.)}
XYZ = np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]])
WHITE = np.array([.9505, 1., 1.089])


def linear(text):
    c = np.array([int(text[k:k + 2], 16) for k in (0, 2, 4)]) / 255.
    return np.where(c > .04045, ((c + .055) / 1.055)**2.4, c / 12.92)


def lab(rgb):
    t = np.maximum(np.asarray(rgb, 'd') @ XYZ.T / WHITE, 0.)
    f = np.where(t > .008856, np.cbrt(t), 7.787 * t + 16 / 116)
    return np.stack((116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])), -1)


def from_lab(c):
    y = (c[..., 0] + 16) / 116
    f = np.stack((y + c[..., 1] / 500, y, y - c[..., 2] / 200), -1)
    t = np.where(f > .2069, f**3, (f - 16 / 116) / 7.787)
    return np.clip((t * WHITE) @ np.linalg.inv(XYZ).T, 0., 1.)


def lift(rgb, amount=1., rich=1.):
    """Linear dyes, dark ones a little lighter and richer. Hue stays, and so do pale and neutral dyes.

    Lightness gains 7.5 up to L 20 and nothing from L 36. Chroma gains 45% up to L 30 and
    nothing from L 50. Chroma never passes 28, because strong reds and blues glare in the sun.
    `rich` is the share of that gain left to dyes of chroma 12 and above. Below 9 it has no say.
    """
    c = lab(rgb)
    light, chroma = c[..., 0], np.hypot(c[..., 1], c[..., 2])
    # Greys stay grey. A short ramp, so that a mottled dye does not split in two.
    colour = np.clip((chroma - 3.) / 1.5, 0., 1.)
    colour = colour * (1. - (1. - rich) * np.clip((chroma - 9.) / 3., 0., 1.))
    gain = 1. + amount * colour * np.minimum(.45, 7. / np.maximum(chroma, 1e-3)) * np.clip((50. - light) / 20., 0., 1.)
    gain = np.minimum(gain, np.maximum(28. / np.maximum(chroma, 1e-3), 1.))
    out = c * np.stack((np.ones_like(gain), gain, gain), -1)
    out[..., 0] = light + amount * 7.5 * np.clip((36. - light) / 16., 0., 1.)
    return from_lab(out)


def lifted(rgb, name, settings):
    """A dye as the material `name` shows it on one person. `settings` is that person's surface.json."""
    amount = settings.get('lift', LIFT) * TAKES.get(name.capitalize(), 0.)
    return lift(rgb, amount, settings.get('rich', RICH)).astype('f') if amount else np.asarray(rgb, 'f')


def own(settings, name):
    """The settings with the "lift" and "rich" of one new garment, found by the first words of its name."""
    found = [v for words, v in settings.get('pieces', {}).items() if name.startswith(words)]
    return {**settings, **found[-1]} if found else settings


def slot(old, name, colour):
    """The new slot of a first-pass piece, by its old material, name and colour."""
    kind, name = old.removeprefix('M_SJ_'), name.lower()
    has = lambda words: re.search(words, name) is not None
    if kind == 'Bronze':
        _, a, b = lab(colour)
        return 'Iron' if np.hypot(a, b) < 9. else 'Bronze'
    if kind == 'Hide':
        return 'Ceramic' if has(CERAMIC) else 'Lacquer' if has(LACQUER) else 'Leather'
    if kind == 'Ramie':
        return 'Rope' if has(ROPE) else 'Silk' if has(SILK) else 'Linen' if has(LINEN) else 'Hemp'
    return {'Damask': 'Silk', 'Timber': 'Timber'}.get(kind, 'Hemp')


def quiet(rgb, name, target=None, strength=1.):
    """Lower light and chroma towards the slot's ceiling, or move the piece to a new dye and keep its shading."""
    c = lab(rgb)
    middle = np.median(c, 0)
    if target is not None:
        return from_lab(lab(target) + (c - middle) * (.6, .3, .3)).astype('f')
    light, chroma = CEILING.get(name, (44., 18.))
    # The tile multiplies the dye by about .7, so half of the drop comes from there.
    soft = lambda x, top: top * np.tanh(np.maximum(x, 0.) / top)
    now = max(float(middle[0]), 1.)
    wide = max(float(np.hypot(*middle[1:])), 1e-3)
    out = c.copy()
    out[:, 0] *= 1. + (soft(now * .95, light) / now - 1.) * strength
    out[:, 1:] *= 1. + (soft(wide * .85, chroma) / wide - 1.) * strength
    return from_lab(out).astype('f')
