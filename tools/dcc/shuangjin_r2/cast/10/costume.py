"""Steps of 10's own: folds that start at the armpits and at the sash, and the skirt of the vest under the sash."""
from functools import partial

import numpy as np

import core
from costume_press import even_weave, order, pulled, smooth_rim
import garment as g


def press_limb(w, side, along, most=1.06, joints=('lowerarm', 'hand')):
    """Press what stands out of a sculpted sleeve, such as an old knot, down to the cloth round it. along: metres from the first joint."""
    b = w.body
    a, c = (b.joint(f'{j}_{side}') for j in joints)
    way = g.unit(c - a)
    first = g.unit(np.cross(way, [0., 0., 1.]))
    second = np.cross(way, first)
    d = b.v - a
    s, x, y = d @ way, d @ first, d @ second
    r, turn = np.hypot(x, y), np.arctan2(y, x)
    own = np.flatnonzero((s > along[0] - .03) & (s < along[1] + .03) & (r < .12) & (b.share('upperarm', 'lowerarm', tail='_' + side) > .5))
    limit = np.full(len(b.v), np.inf)
    for k in own:
        away = np.abs((turn[own] - turn[k] + np.pi) % (2. * np.pi) - np.pi)
        limit[k] = np.quantile(r[own][(away < 2.) & (np.abs(s[own] - s[k]) < .025)], .35) * most
    fade = g.step(along[0] - .012, along[0], s) * g.step(along[1] + .012, along[1], s)
    over = np.maximum(r - limit, 0.) * fade
    new = np.where(over > 0., r - .96 * over, r)
    move = (new / np.maximum(r, 1e-6) - 1.)[:, None] * (x[:, None] * first + y[:, None] * second)
    b.reshape(b.v + np.where((over > 0.)[:, None], move, 0.))
    print(f'PRESS LIMB {side}: {int((over > 5e-4).sum())} points, at most {1000. * over.max():.1f} mm', flush=True)


hang_free = core.hook(22, 'costume').hang_free      # the attendant's robe hangs the same way


def hang_pleats(w, names, much, out, offset):
    """Centre the deep back pleat between the moving calves, including the frayed edge.

    The fold hangs 18 mm to the left in bind space. Move only its lower end across,
    fading into the neighbouring pleats and leaving the waist and front in place.
    """
    hang_free(w, names, much=much, out=out)
    for piece in w.named(names):
        x, y, z = piece.v.T
        fall = g.step(.43, .245, z) * g.step(0., .07, y) * g.step(.155, .035, abs(x - .018))
        piece.v[:, 0] += offset * fall
        if piece.near is not None:
            piece.near = piece.v[:len(piece.near)].copy()


def seat_rim(w, band, side, over=.030, lift=.0010, joints=('lowerarm', 'hand')):
    """Lay the edge of a limb band that is nearer to the hand down on to the sleeve. It stood off it, and one looked into the band.

    What lies on the band goes along. over: metres from that edge in which the band narrows. lift: metres from its inner side to the sleeve.
    """
    b, pieces = w.body, [p for p in w.pieces if p.name.startswith(band)]
    a, c = (b.joint(f'{j}_{side}') for j in joints)
    way = g.unit(c - a)
    first = g.unit(np.cross(way, [0., 0., 1.]))
    second = np.cross(way, first)
    tri = b.tri[~b.gone]
    tri = tri[(np.linalg.norm(b.v[tri].mean(axis=1) - a, axis=1) < .4) & ((b.v[tri].mean(axis=1) - a) @ way > 0.)]
    skin = g.Skin(b.v, tri)
    one = next(p for p in pieces if p.name == band)
    turn = np.linspace(-np.pi, np.pi, 64, endpoint=False)
    out = first * np.cos(turn)[:, None] + second * np.sin(turn)[:, None]
    d = one.v - a
    where = np.arctan2(d @ second, d @ first)                     # the edge may run at a slant
    end = np.array([(d @ way)[abs((where - q + np.pi) % (2. * np.pi) - np.pi) < .2].max() for q in turn])
    end = (np.roll(end, 1) + end + np.roll(end, -1)) / 3.
    back = np.linspace(over, 0., 12)                              # metres behind the edge
    # How far the sleeve and the inner side of the band stand from the axis, along the edge and round it.
    face = np.asarray(one.faces)
    ring = g.Skin(one.v, np.concatenate((face[:, :3], face[face[:, 3] >= 0][:, [0, 2, 3]])))
    size = lambda s, t, start, sign: np.linalg.norm(s.ray(a + t[:, None] * way + out * start, out * sign, .12)[0] - a - t[:, None] * way, axis=1)
    sleeve = np.array([size(skin, end - q, .12, -1.) for q in back])
    inner = np.array([size(ring, end - max(q, .0015), .0, 1.) for q in back])
    room = np.where(np.isfinite(inner) & np.isfinite(sleeve), inner - sleeve - lift, 0.)
    near = lambda q: np.minimum.reduce([*(np.roll(q, k, 1) for k in range(-3, 4)), np.r_[q[1:], q[-1:]], np.r_[q[:1], q[:-1]]])      # it has few corners and runs straight between them
    down = np.clip(near(room), 0., None)
    for _ in range(2):
        down = np.minimum(np.clip(room, 0., None), .5 * down + .25 * (np.roll(down, 1, 1) + np.roll(down, -1, 1)))
    down *= g.step(over, .3 * over, back)[:, None]
    down = np.c_[down, down[:, :1]]
    for p in pieces:
        d = p.v - a
        t, x, y = d @ way, d @ first, d @ second
        k = np.clip((np.arctan2(y, x) + np.pi) / (2. * np.pi) * 64., 0., 63.999)
        k0 = k.astype(int)
        v = k - k0
        i = np.clip((over - ((1. - v) * end[k0] + v * np.roll(end, -1)[k0] - t)) / (back[0] - back[1]), 0., len(back) - 1.001)
        i0 = i.astype(int)
        u = i - i0
        less = (1. - u) * ((1. - v) * down[i0, k0] + v * down[i0, k0 + 1]) + u * ((1. - v) * down[i0 + 1, k0] + v * down[i0 + 1, k0 + 1])
        p.v = p.v - (first * x[:, None] + second * y[:, None]) / np.maximum(np.hypot(x, y), 1e-6)[:, None] * less[:, None]
        if p.near is not None:
            p.near = p.v[:len(p.near)].copy()
    print(f'SEAT RIM {band}: its edge goes down by {1000. * np.median(down[-2]):.0f} mm, at most {1000. * down.max():.0f}', flush=True)


def line_mouth(w, name, at, way, colour, back=.008, inset=.0006, bulge=.004, dark=.45, thick=.0012, columns=44, tile='Hemp'):
    """Close the mouth of a sculpted sleeve with a clean lining just behind its hem. The web of the old sculpt lay open there, with a hole.

    at: the middle of the mouth in the bind pose. way: the direction out of the sleeve, square to the mouth. back: metres into the sleeve at
    which its outline is taken. inset: metres the lining stays inside of that. bulge: metres it comes forward at the hand, so that the line between the two runs
    evenly. dark: share of the colour that is left at the hand.
    """
    b = w.body
    at, way = np.asarray(at, 'd'), g.unit(np.asarray(way, 'd'))
    first = g.unit(np.cross(way, [0., 0., 1.]))
    second = np.cross(way, first)
    turn = np.linspace(-np.pi, np.pi, columns, endpoint=False)
    out = first * np.cos(turn)[:, None] + second * np.sin(turn)[:, None]
    middle = b.v[b.tri].mean(axis=1)
    near = np.linalg.norm(middle - at, axis=1) < .10
    skin = g.Skin(b.v, b.tri[near & ~b.gone], b.w)
    hit = skin.ray(at - way * back + out * .075, -out, .075)[0]
    size = np.linalg.norm(hit - at + way * back, axis=1)
    seen = np.isfinite(size)
    size = np.interp(turn, turn[seen], size[seen], period=2. * np.pi)
    for _ in range(3):
        size = np.minimum(size, .5 * size + .25 * (np.roll(size, 1) + np.roll(size, -1)))
    share = np.array([1., .88, .76, .64, .52])
    p = at + (share[:, None] * (size - inset))[..., None] * out
    p = p + (bulge * g.step(1., .62, share))[:, None, None] * way
    dye = g.paint(p, colour, 5, mottle=.05).reshape(len(share), columns, 4)
    dye[..., :3] *= g.lerp(dark, 1., g.step(.55, 1., share))[:, None, None]
    piece = g.ring_sheet(name, tile, p, dye, thick, wear=0.)
    ties = skin.weigh(at - way * back + size[:, None] * out)
    w.add(g.spread_ring(piece, np.repeat(ties[None], len(share), axis=0)))
    print(f'LINE MOUTH {name}: {2000. * size.min():.0f} to {2000. * size.max():.0f} mm wide', flush=True)


OWN = {'hang_pleats': hang_pleats, 'seat_rim': seat_rim, 'line_mouth': line_mouth, 'press_limb': press_limb, 'smooth_rim': smooth_rim, 'even_weave': even_weave, 'pulled': partial(pulled, wide_soft=True), 'order': order}
