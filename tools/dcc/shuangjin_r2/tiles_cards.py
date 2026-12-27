"""Masked card atlases for torn hems and straw. Called by tiles.py.

Fray: four strips stacked in V, each seamless in U. The cloth edge sits at the
top of its strip and the threads hang down, so a hem card maps U along the hem.
Straw: eight upright bundles side by side, roots at the top, tips at the bottom.
"""
import zlib

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

import core

FRAY_WIDTH, STRAW_WIDTH = .32, .24      # Fray holds exactly two hemp tiles.
FRAY = ('tidy fringe', 'worn edge', 'torn edge with holes', 'long loose threads')


def pack(name, tone, alpha, height, width, extra):
    """Bleed colour under the cut-out, then write DA and N."""
    solid = alpha > .35
    index = ndi.distance_transform_edt(~solid, return_distances=False, return_indices=True)
    tone = np.clip(tone, 0., 1.)[tuple(index)]
    height = ndi.gaussian_filter(height, .8)
    step = width * 1000. / alpha.shape[1]
    dy, dx = np.gradient(height, step)
    n = np.stack((-dx, dy, np.ones_like(dx)), -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    n[~solid] = (0., 0., 1.)
    rgba = np.stack((tone, tone, tone, np.clip(alpha, 0., 1.)), -1)
    core.MAPS.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.rint(rgba * 255).astype('uint8')).save(core.MAPS / f'T_SJ2_{name}_DA.png')
    Image.fromarray(np.rint((n * .5 + .5) * 255).astype('uint8')).save(core.MAPS / f'T_SJ2_{name}_N.png')
    return name, {'width_m': width, 'maps': ['DA', 'N'], **extra}


class Brush:
    """Lines at double size that wrap in U. Later lines lie on top."""

    def __init__(self, w, h, wrap=True):
        self.w, self.h, self.wrap = w, h, wrap
        self.tone = Image.new('F', (w * 2, h * 2), .5)
        self.mask = Image.new('L', (w * 2, h * 2), 0)
        self.high = Image.new('F', (w * 2, h * 2), 0.)
        self.layers = [ImageDraw.Draw(im) for im in (self.tone, self.mask, self.high)]

    def line(self, pts, thick, tone, lift):
        """Taper towards the end and shade across the round of the fibre."""
        pts = np.asarray(pts) * 2.
        shifts = (-2 * self.w, 0, 2 * self.w) if self.wrap else (0,)
        for shift in shifts:
            x = pts[:, 0] + shift
            if x.max() < -20 or x.min() > 2 * self.w + 20:
                continue
            for k in range(len(pts) - 1):
                t = k / max(1, len(pts) - 2)
                w = max(1., thick * 2. * (1. - .55 * t**2))
                seg = [(x[k], pts[k, 1]), (x[k + 1], pts[k + 1, 1])]
                for scale, shade, up in ((1., -.12, 0.), (.55, .05, .6), (.2, .11, 1.)):
                    s = max(1, round(w * scale))
                    self.layers[0].line(seg, fill=float(tone + shade), width=s)
                    self.layers[2].line(seg, fill=float(lift + up * thick * .06), width=s)
                self.layers[1].line(seg, fill=255, width=max(1, round(w)))

    def done(self):
        size = (self.w, self.h)
        return [np.asarray(im.resize(size, Image.BOX), 'f') for im in (self.tone, self.mask, self.high)]


def wander(rng, x, y, length, steps, sway, curl):
    """A thread that starts along the hem's normal and loses its way."""
    a = np.cumsum(rng.normal(0., curl, steps)) + rng.normal(0., sway)
    s = length / steps
    return np.stack((x + np.cumsum(np.sin(a)) * s, y + np.cumsum(np.cos(a)) * s), -1)


def fray(name, size):
    rng = np.random.default_rng(zlib.crc32(name.encode()))
    band = size // 4
    px = size / (FRAY_WIDTH * 1000.)      # texels per millimetre
    tone, alpha, height = (np.zeros((size, size), 'f') for _ in range(3))
    base = Image.open(core.MAPS / 'T_SJ2_Hemp_D.png').convert('L').resize((size // 2, size // 2), Image.LANCZOS)
    base = np.tile(np.asarray(base, 'f') / 255., (2, 2))
    for row, (edge, rough, density, reach, curl) in enumerate((
            (.30, 5., 1.9, 14., .05), (.36, 14., 1.3, 13., .12),
            (.46, 34., 1.1, 17., .14), (.22, 9., .55, 32., .11))):
        x = np.arange(size) / size
        # A periodic torn line, with sharper nicks on the ragged rows.
        line = np.zeros(size)
        for k in range(1, 60):
            line += rng.normal() / k**.9 * np.sin(2 * np.pi * (k * x + rng.random()))
        line = band * edge + line / line.std() * rough * px * .28
        line = np.clip(line, band * .10, band * .72)
        yy = np.arange(band)[:, None]
        cloth = (yy < line[None]).astype('f')
        strip = base[row * band:(row + 1) * band]
        if row in (1, 2):
            for _ in range(5 + 9 * (row == 2)):
                cx, cy = rng.random() * size, rng.uniform(.10, .40) * band
                rx, ry = rng.uniform(2., 8.) * px, rng.uniform(1.4, 4.2) * px
                dx = (np.arange(size) - cx + size / 2) % size - size / 2
                a = np.arctan2(yy - cy, dx[None])
                wob = 1. + .28 * np.sin(3 * a + rng.random() * 6) + .16 * np.sin(7 * a + rng.random() * 6)
                cloth[np.hypot(dx[None] / rx, (yy - cy) / ry) < wob] = 0.
        art = Brush(size, band)
        count = int(density * size / px)
        for x0 in np.sort(rng.random(count)) * size:
            y0 = line[int(x0) % size] - rng.uniform(1., 5.) * px
            length = min(reach * px * rng.lognormal(-.35, .45), band * .97 - y0)
            if length < 2 * px:
                continue
            pts = wander(rng, x0, y0, length, 16, .16 + curl, curl)
            pts[:, 1] = np.minimum(pts[:, 1], band - 3)
            art.line(pts, rng.uniform(.45, .95) * px, rng.uniform(.62, .90), .2)
        # Threads that still cross the holes and run along the tear.
        for _ in range(int(26 * (row == 2) + 10 * (row == 1))):
            x0 = rng.random() * size
            y0 = rng.uniform(.10, .5) * band
            k = np.linspace(0, 1, 12)
            span = rng.uniform(8., 22.) * px
            art.line(np.stack((x0 + k * span, y0 + np.cumsum(rng.normal(0, .35, 12)) * px), -1),
                     rng.uniform(.4, .8) * px, rng.uniform(.7, .92), .2)
        t, m, h = art.done()
        m /= 255.
        sl = slice(row * band, (row + 1) * band)
        fade = np.clip((line[None] - yy) / (4. * px), 0., 1.)
        body = strip * (.93 + .07 * fade)
        over = np.maximum(m, 0.)
        tone[sl] = np.where(over > .4, t, body)
        alpha[sl] = np.maximum(cloth, over)
        height[sl] = np.where(over > .4, .25 + h, cloth * .22 + (strip - .8) * .5)
        alpha[row * band + band - 2:(row + 1) * band] = 0.
    return pack(name, tone, alpha, height, FRAY_WIDTH, {
        'about': 'four hem strips, seamless in U, cloth at the top and threads hanging down',
        'strips_v_top_to_bottom': {FRAY[k]: [round(1 - k / 4, 3), round(1 - (k + 1) / 4, 3)] for k in range(4)}})


def straw(name, size):
    rng = np.random.default_rng(zlib.crc32(name.encode()))
    lanes, w = 8, size // 8
    px = size / (STRAW_WIDTH * 1000.)
    tone, alpha, height = (np.zeros((size, size), 'f') for _ in range(3))
    for lane in range(lanes):
        art = Brush(w, size, wrap=False)
        count = (34, 30, 26, 30, 20, 16, 12, 8)[lane]
        for n in range(count):
            root = w * .5 + rng.normal(0., .17) * w
            length = size * rng.uniform(.58, .97) * (1. if n % 4 else .72)
            steps = 22
            splay = (root / w - .5) * .16 + rng.normal(0., .02)
            a = splay + np.cumsum(rng.normal(0., .011, steps))
            if rng.random() < .16:
                a[rng.integers(8, steps):] += rng.normal(0., .5)      # a snapped stalk
            x = root + np.cumsum(np.sin(a)) * length / steps
            y = 4 + np.cumsum(np.cos(a)) * length / steps
            pts = np.stack((np.clip(x, 5, w - 5), np.minimum(y, size - 4)), -1)
            art.line(pts, rng.uniform(1.0, 2.5) * px, rng.uniform(.55, .95), .3 * n / count)
        t, m, h = art.done()
        sl = (slice(None), slice(lane * w, (lane + 1) * w))
        tone[sl], alpha[sl], height[sl] = t, m / 255., h
    along = ndi.gaussian_filter1d(rng.standard_normal((size, size)), 26., axis=0)
    tone = tone + .035 * along / along.std()
    down = np.linspace(0., 1., size)[:, None]
    tone *= .80 + .20 * np.clip(down / .16, 0., 1.) - .10 * np.clip((down - .8) / .2, 0., 1.)
    return pack(name, tone, alpha, height, STRAW_WIDTH, {
        'about': 'eight upright bundles, dense to thin, roots at the top',
        'lanes_u': [[k / lanes, (k + 1) / lanes] for k in range(lanes)]})


CARDS = {'Fray': (fray, FRAY_WIDTH), 'Straw': (straw, STRAW_WIDTH)}
