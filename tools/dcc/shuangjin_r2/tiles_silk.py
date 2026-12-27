"""Three silks for the shared tiles. Called by tiles.py.

Silk     plain, with uneven weft. The ribs turn the light, so a fold shows a broad broken sheen.
Brocade  small round medallions, for jackets and trims.
Damask   a large vine with curling tendrils, blossoms and leaves, for robes.
The figure is woven, not printed: smooth floats on a matt ground. It shows in the
sheen first and in the colour hardly at all. Every motif is drawn here.
"""
import numpy as np

TAU = 2. * np.pi


def stamp(f, lines):
    """Rounded strokes on the tile: each line has points (x, y) and a half width in millimetres. 0 outside to 1 inside."""
    per = f.n / (f.width * 1000.)
    near = np.full((f.n, f.n), 9., 'f')          # Distance to the edge of a stroke, negative inside
    for pts, half in lines:
        pts, half = np.asarray(pts, 'd'), np.broadcast_to(np.asarray(half, 'd'), len(pts))
        run = np.r_[0., np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
        at = np.linspace(0., run[-1], max(int(run[-1] / .35), 2))
        for x, y, w in zip(np.interp(at, run, pts[:, 0]), np.interp(at, run, pts[:, 1]), np.interp(at, run, half)):
            cx, cy, r = x * per, f.n - y * per, int((w + .8) * per) + 2
            i, j = np.arange(int(cx) - r, int(cx) + r + 1), np.arange(int(cy) - r, int(cy) + r + 1)
            d = np.hypot(i[None] + .5 - cx, j[:, None] + .5 - cy) / per - w
            box = np.ix_(j % f.n, i % f.n)
            near[box] = np.minimum(near[box], d)
    from tiles import smooth
    return smooth(.22, -.22, near).astype('f')


def curl(x, y, angle, size, turn, turns=1.55, wide=1.5):
    """A tendril that leaves (x, y) along `angle` and rolls up. `turn` is 1 or -1, `size` its reach in millimetres."""
    t = np.linspace(0., 1., 90)
    way = angle + turn * TAU * turns * t**1.35
    step = size * 2.6 * (1. - .86 * t) / len(t)
    pts = np.stack((x + np.cumsum(np.cos(way) * step), y + np.cumsum(np.sin(way) * step)), 1)
    half = wide * (.55 + .45 * np.sin(np.pi * np.clip(t * 1.1, 0, 1)))
    half[-12:] = np.linspace(half[-12], wide * 1.25, 12)         # A round bud at the heart
    return pts, half


def leaf(x, y, angle, size, bend):
    """A leaf like a comma, thick near the stem."""
    t = np.linspace(0., 1., 40)
    way = angle + bend * t
    pts = np.stack((x + np.cumsum(np.cos(way)) * size / 40., y + np.cumsum(np.sin(way)) * size / 40.), 1)
    return pts, size * .17 * np.sin(np.pi * t**.62)**.9 + .15


def blossom(x, y, size, petals=8, spin=0.):
    """A round flower: petals about a ring and a heart."""
    out = []
    for a in spin + TAU * np.arange(petals) / petals:
        way = np.array([np.cos(a), np.sin(a)])
        t = np.linspace(.42, .92, 12)[:, None]
        out.append(((x, y) + way * size * t, size * .175 * np.sin(np.pi * np.linspace(.2, .86, 12))**.8))
    ring = np.linspace(0., TAU, 60)
    out.append((np.stack((x + .27 * size * np.cos(ring), y + .27 * size * np.sin(ring)), 1), size * .045))
    out.append((np.array([(x, y), (x + .01, y)]), size * .10))
    return out


def medallions(f, across=3):
    """Closed roundels in half-drop rows, a seed between them. `across` in the width of the tile."""
    wide = f.width * 1000.
    step, lines = wide / across, []
    for row in range(2 * across):
        for col in range(across):
            x, y = (col + (.5 if row % 2 else 0.) + .25) * step, (row + .5) * step / 2.
            if row % 2:
                lines += blossom(x, y, step * .135, 6)
                continue
            size, ring = step * .335, np.linspace(0., TAU, 120)
            circle = lambda r: np.stack((x + r * np.cos(ring), y + r * np.sin(ring)), 1)
            lines += [(circle(size), .85), (circle(size * .80), .38)]
            lines += blossom(x, y, size * .68, 8, TAU / 16.)
    return stamp(f, lines)


def vine(f, stems=3, waves=2):
    """Rising vines, each bay filled by a rolled tendril with a blossom in its heart. Neighbours are half a wave apart."""
    wide = f.width * 1000.
    gap, wave = wide / stems, wide / waves
    lines = []
    for s in range(stems):
        # An even shift over the stems closes the pattern at the edge of the tile.
        x0, shift = (s + .5) * gap, s * wave / stems
        y = np.linspace(-.02 * wide, 1.02 * wide, 420)
        sway = lambda q: x0 + .24 * gap * np.sin(TAU * (q - shift) / wave)
        lines.append((np.stack((sway(y), y), 1), 1.5))
        for n in range(2 * waves):
            side = 1 if n % 2 else -1
            foot = shift + (n + .30) * wave / 2.
            x, up = sway(foot), np.pi / 2.
            lines.append(curl(x, foot, up - side * .50, gap * f.rng.uniform(1.0, 1.1), -side, 1.30, 2.3))
            # The blossom sits on the shoulder of the tendril, large and full.
            size, spin = gap * f.rng.uniform(.215, .235), f.rng.uniform(0., 1.)
            lines += blossom(x + side * .36 * gap, foot + .30 * gap, size, 8, spin)
            # A second tendril fills the outer side of the bend.
            h = foot + .17 * wave
            lines.append(curl(sway(h), h, up + side * .85, gap * .56, side, 1.25, 1.75))
            for k, (h, turn, long) in enumerate(((.05, 1.30, .36), (.12, .70, .30), (.30, 1.15, .34), (.37, .45, .36), (.44, 1.0, .30))):
                way = side if k % 2 else -side
                lines.append(leaf(sway(foot + h * wave), foot + h * wave, up - way * turn, gap * long, way * .9))
    return stamp(f, lines)


def slubbed(f, long, thick):
    """Uneven weft: thick places a finger wide at most. Longer ones read as brushed metal. Height, about -1 to 3."""
    a = f.blur(f.white(), (thick, long))
    b = f.blur(f.white(), (thick * 2.2, long * 1.3))
    a, b = a / a.std(), b / b.std()
    return np.sign(a) * np.maximum(abs(a) - .35, 0.) + .7 * b


def weave(f, figure=None):
    from tiles import twill, smooth, weave as threads
    count = int(round(f.width * 1630.)), int(round(f.width * 1480.))
    warps, wefts = count[0] // 8 * 8, count[1] // 8 * 8
    h, warp, shade, tone = threads(f, warps, wefts, twill, .3, slub=.12, wander=.07, gap=.02, pitch=.08)
    rib = slubbed(f, 4.2, .46)
    fine = f.blur(f.white(), (1.1, .07))
    fine /= fine.std()
    cloud = f.noise(5, 6, 3)
    d = .905 + .030 * (shade - .8) + .014 * tone + .008 * np.tanh(.6 * rib) + .010 * cloud
    d = np.where(warp, d + .010, d - .022)
    height = .034 * h + .019 * rib + .035 * f.noise(12, 16, 2)
    rough = .64 + np.where(warp, -.025, .040) - .012 * np.tanh(.7 * rib) + .025 * cloud
    if figure is None:
        return d, height, rough, 0., .86 + .14 * shade
    # Long warp floats lie flat and shine. Between them the ground is ribbed and dull.
    float_ = f.blur(figure, .12)
    edge = f.blur(figure, .55)
    height = .034 * h * (1. - .55 * float_) + .018 * rib * (1. - .7 * float_) + .012 * fine * float_ + .15 * edge + .03 * f.noise(12, 16, 2)
    rough = np.where(warp, -.02, .03) * (1. - float_) + .74 + .02 * cloud - .27 * float_ + .02 * fine * float_
    # Two or three parts in a hundred lighter, as threads that lie the other way look.
    d = d * (.955 + .055 * float_) - .035 * smooth(.25, .5, edge) * smooth(.75, .5, edge)
    return d, height, rough, 0., .86 + .14 * shade - .10 * smooth(.2, .5, edge) * smooth(.8, .5, edge)


def silk(f):
    return weave(f)


def brocade(f):
    return weave(f, medallions(f))


def damask(f):
    return weave(f, vine(f))
