"""Draw the strand atlas every hair card uses. Python 3.12.

    python -B hair_atlas.py

Writes T_SJ2_Hair_DA (near-white strands and their alpha), T_SJ2_Hair_HRT
(R root to tip, G strand ID, B depth) and T_SJ2_Hair_FLOW (R across, G along,
as a direction in UV) to Saved/ShuangjinR2/maps. Every strand is a generated
curve. In each lane the root is at the top of the image, so V falls towards
the tip.
"""
import json
import sys

import numpy as np
from PIL import Image

import core

SIZE = 4096
# Kind: lanes, x of the first, y, width, height. Widths are for cards of about
# 12 mm (base), 8 mm (lock), 4 mm (fly, wire) and 8 to 10 mm for the short kinds.
LAYOUT = {
    'base': (5, 0, 0, 304, 4096), 'lock': (5, 1520, 0, 208, 4096),
    'fly': (4, 2560, 0, 96, 4096), 'wire': (2, 2944, 0, 80, 4096),
    'beard': (4, 3104, 0, 248, 2048), 'lip': (4, 3104, 2048, 248, 1024),
    'baby': (4, 3104, 3072, 248, 512), 'brow': (4, 3104, 3584, 248, 512),
}
TAU = 2.*np.pi


def lanes(kind):
    """UV rectangles as (left, right, root V, tip V), inside a small gutter."""
    n, x, y, w, h = LAYOUT[kind]
    return [((x+k*w+2)/SIZE, (x+(k+1)*w-2)/SIZE, 1.-(y+2)/SIZE, 1.-(y+h-2)/SIZE) for k in range(n)]


def ease(x):
    x = np.clip(x, 0., 1.)
    return x*x*(3.-2.*x)


class Lane:
    def __init__(self, kind, k):
        _, _, _, self.w, self.h = LAYOUT[kind]
        self.rng = np.random.default_rng([7319, sorted(LAYOUT).index(kind), k])
        self.t = (np.arange(self.h)+.5)/self.h
        self.strands = []
        getattr(self, kind)(k)

    def wander(self, size, waves):
        """A slow random curve that starts at zero."""
        u, t = self.rng.uniform, self.t
        curve = sum(u(.4, 1.)*np.sin(TAU*f*u(.7, 1.3)*t + u(0, TAU))/f for f in np.arange(1, waves+1))
        return size*(curve-curve[0])

    def add(self, x, start, end, radius, depth, tip=.3, root=.03):
        """x in pixels along the lane. The strand lives from start to end."""
        s = (self.t-start)/(end-start)
        # Strays bend back before they reach the side of the lane.
        side, room = x-.5*self.w, .5*self.w-9.
        over = np.maximum(np.abs(side)-.8*room, 0.)
        x = .5*self.w + np.sign(side)*(np.minimum(np.abs(side), .8*room) + .2*room*np.tanh(over/(.2*room)))
        taper = ease(s/root)*np.clip((1.-s)/tip, 0., 1.)**.75
        self.strands.append((x, radius*taper*(1.08-.2*np.clip(s, 0, 1)), np.clip(s, 0., 1.), depth))

    def clump(self, centre, spread, count, close, radius, ends, tip=.3, curl=0., waves=2, depth=(0., 1.), stray=.06):
        u, t = self.rng.uniform, self.t
        for _ in range(count):
            offset = np.clip(self.rng.normal(0., .5), -1.15, 1.15)*spread
            free = u() < stray
            hold = 1.-close*ease(t*1.05)*(0. if free else u(.75, 1.))
            x = centre + offset*hold + self.wander(spread*(.5 if free else .13)*(1.+curl), waves)
            x += curl*spread*.18*np.sin(TAU*u(1.4, 2.8)*t + u(0, TAU))*ease(t/.2)
            end = u(*ends)
            self.add(x, .08*u()**1.2, end, radius*np.exp(self.rng.normal(0., .25))*(.62 if free else 1.), u(*depth), tip*u(.8, 1.25))

    def base(self, k):
        # Overlapping sub-clumps of unequal weight cover the middle. The sides fray.
        w, u, count = self.w, self.rng.uniform, 6+k % 3
        for c in np.linspace(.15, .85, count) + self.rng.normal(0., .035, count):
            centre = c*w + self.wander(.035*w, 2)
            size = u(.09, .17)*w
            self.clump(centre, size*1.15, 8, u(.0, .3), 4.9, (.86, 1.), .34, depth=(0., .45))
            self.clump(centre, size, round(size/w*125), u(.25, .6), 3.7, (.74, 1.), .4, depth=(.3, 1.))

    def lock(self, k):
        w, u, count = self.w, self.rng.uniform, 2+k % 3
        gather = .5*w
        for c in np.linspace(.27, .73, count) + self.rng.normal(0., .03, count):
            centre = c*w + (gather-c*w)*.45*ease(self.t) + self.wander(.045*w, 2)
            self.clump(centre, .2*w*u(.8, 1.2), round(42/count), u(.72, .94), 3.8, (.7, 1.), .5, depth=(.1, 1.), stray=.12)

    def fly(self, k):
        for c in np.linspace(.3, .7, 2+k % 3):
            self.add(c*self.w + self.wander(.09*self.w, 3), self.rng.uniform(0, .1), self.rng.uniform(.62, 1.),
                     self.rng.uniform(3.1, 4.4), self.rng.uniform(.4, 1.), .6)

    def wire(self, k):
        for c in np.linspace(.25, .75, 4+2*k):
            x = c*self.w + self.wander(.07*self.w, 5) + 1.6*np.sin(TAU*9*self.t + self.rng.uniform(0, TAU))
            self.add(x, self.rng.uniform(0, .08), self.rng.uniform(.6, 1.), self.rng.uniform(4., 5.6),
                     self.rng.uniform(.3, 1.), .35)

    def beard(self, k):
        w, u, count = self.w, self.rng.uniform, 3+k % 2
        for c in np.linspace(.22, .78, count):
            centre = c*w + self.wander(.05*w, 2)
            self.clump(centre, .21*w, 25, u(.45, .8), 3.5, (.58, 1.), .55, curl=.5, waves=3, stray=.14)

    def lip(self, k):
        w, count = self.w, 3
        for c in np.linspace(.2, .8, count):
            self.clump(c*w + self.wander(.04*w, 1), .2*w, 15, .45, 4.6, (.5, 1.), .55, curl=.14, waves=2, stray=.12)

    def baby(self, k):
        u = self.rng.uniform
        for c in np.linspace(.1, .9, 11) + self.rng.normal(0, .04, 11):
            bow = u(-.09, .09)*self.w*self.t**1.6
            self.add(c*self.w + bow + self.wander(2.4, 2), u(0, .2), u(.4, 1.), u(2.2, 3.7), u(.2, 1.), .8, .05)

    def brow(self, k):
        u = self.rng.uniform
        for c in np.linspace(.14, .8, 11) + self.rng.normal(0, .02, 11):
            bow = u(-.02, .14)*self.w*self.t**1.5
            self.add(c*self.w + bow + self.wander(1.6, 1), u(0, .08), u(.5, 1.), u(4.6, 6.6), u(.1, 1.), .7, .04)

    def draw(self):
        """Composite from back to front in premultiplied space."""
        shape = self.h, self.w
        out = {k: np.zeros(shape, 'f') for k in ('a', 'd', 'root', 'id', 'depth', 'lean')}
        rows = np.arange(self.h)[:, None]
        for x, radius, s, depth in sorted(self.strands, key=lambda q: q[3]):
            reach = int(np.ceil(radius.max()))+3
            live = np.flatnonzero(radius > .02)
            r = rows[live]
            c = np.floor(x[live]).astype('i')[:, None] + np.arange(-reach, reach+1)
            d = c+.5-x[live, None]
            half = radius[live, None]
            # Exact cover of a soft strand inside each texel, narrower than one texel at the tip.
            cover = np.clip(d+half+.75, 0, 1.5)/1.5 - np.clip(d-half+.75, 0, 1.5)/1.5
            inside = (c > 2) & (c < self.w-3)
            cover = np.where(inside, cover, 0.)
            c = np.clip(c, 0, self.w-1)
            tone = self.rng.uniform(.74, 1.)*(.6+.4*depth)
            round_ = 1.-.34*np.clip(np.abs(d+.25*half)/np.maximum(half, .6), 0, 1)**2
            lean = np.gradient(x)[live, None]
            keep = 1.-cover
            for key, value in (('a', 1.), ('d', tone*round_), ('root', s[live, None]),
                               ('id', self.rng.uniform()), ('depth', depth), ('lean', lean)):
                layer = out[key][r, c]
                out[key][r, c] = layer*keep + value*cover
        a = out.pop('a')
        fill = {'d': .8, 'root': None, 'id': .5, 'depth': .3, 'lean': 0.}
        solid = np.maximum(a, 1e-4)
        for key, value in fill.items():
            back = self.t[:, None] if value is None else value
            out[key] = np.where(a > .004, out[key]/solid, back)
        return a, out


def draw():
    da = np.zeros((SIZE, SIZE, 4), 'uint8')
    hrt = np.zeros((SIZE, SIZE, 3), 'uint8')
    flow = np.zeros((SIZE, SIZE, 3), 'uint8')
    da[..., :3], flow[...] = 204, (128, 255, 128)
    cover = {}
    for kind, (n, x, y, w, h) in LAYOUT.items():
        for k in range(n):
            a, out = Lane(kind, k).draw()
            at = np.s_[y:y+h, x+k*w:x+(k+1)*w]
            byte = lambda v: np.rint(np.clip(v, 0, 1)*255).astype('uint8')
            da[at] = np.dstack([byte(out['d'])]*3 + [byte(a)])
            hrt[at] = np.dstack([byte(out['root']), byte(out['id']), byte(out['depth'])])
            long = np.sqrt(1.+out['lean']**2)
            flow[at] = np.dstack([byte(.5+.5*out['lean']/long), byte(.5+.5/long), np.full((h, w), 128, 'uint8')])
            cover.setdefault(kind, []).append(round(float(a.mean()), 3))
    return da, hrt, flow, cover


def main():
    core.MAPS.mkdir(parents=True, exist_ok=True)
    da, hrt, flow, cover = draw()
    for tag, image in (('DA', da), ('HRT', hrt), ('FLOW', flow)):
        Image.fromarray(image).save(core.MAPS / f'T_SJ2_Hair_{tag}.png')
    (core.MAPS / 'hair_lanes.json').write_text(json.dumps({'size': SIZE, 'lanes': {k: lanes(k) for k in LAYOUT}}, indent=1))
    print('mean cover', cover)


if __name__ == '__main__':
    main()
