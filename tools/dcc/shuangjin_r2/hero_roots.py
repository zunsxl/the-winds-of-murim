"""Where Hua Yan's hair cards start: called by hero_groom.py once her cards are laid.

Her hair is one gathered mass whose strands part from each other on the way down, so not every card can start on the
scalp. The coordinator set the rule on 26 December 2026, and check_hair.py measures it on the delivered GLB:

    a card starts on her skin or on the moulded hair, less than OFF mm above it and at most UNDER mm deep, or its root
    lies within NEAR mm of another card that leads there, directly or through others. No step along a card is longer
    than STEP mm.

`mend` brings the cards there without changing what can be seen. It cuts what lies hidden, puts rows into long steps, leads
starts beside the ears into the skin, and moves the other free starts by a few millimetres onto the next card.
"""
import numpy as np
from scipy.interpolate import Akima1DInterpolator

import core
import face_chart as fc
import hero_core as hc

UNDER, OFF, NEAR, STEP = 6., 1., 3., 40.
NECK = 1.43                                 # metres. Nothing below grows out of her skin
first = core.first_pass('hair_check')
closest, ease = hc.closest, fc.step


class Surface:
    """Her body without the separate jewellery and strips, which are open sheets: how far a point lies off it in mm, negative inside.

    Close to it the side comes from the nearest triangle. Further off that guesses wrong inside the head, so the winding
    number decides, the share of the view from a point that the body fills.
    """
    def __init__(self, faces):
        self.faces = faces
        mid, area = faces.mean(1), .5*np.cross(faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0])
        cell = np.unique(np.floor(mid/np.where(mid[:, 2:] > 1.38, .004, .02)).astype(int)*2 + (mid[:, 2:] > 1.38), axis=0, return_inverse=True)[1].ravel()
        sum_of = lambda w: np.stack([np.bincount(cell, k) for k in w.T], 1)
        size = np.linalg.norm(area, axis=1)
        self.mid, self.area = sum_of(mid*size[:, None])/np.maximum(np.bincount(cell, size), 1e-30)[:, None], sum_of(area)

    def __call__(self, points):
        flat = points.reshape(-1, 3)
        low, high = flat.min(0) - .11, flat.max(0) + .11
        near = ((self.faces.max(1) > low) & (self.faces.min(1) < high)).all(1)
        gap = first.proximity(flat, self.faces[near])
        for part in np.array_split(np.flatnonzero(abs(gap) > 4.), max(1, len(flat)//1500)):
            r = self.mid[None].astype('f') - flat[part, None].astype('f')
            turns = (np.einsum('ijk,jk->ij', r, self.area.astype('f'))/np.maximum((r*r).sum(2), 1e-9)**1.5).sum(1)/(4.*np.pi)
            gap[part] = np.where(turns > .5, -1., 1.)*abs(gap[part])
        return gap.reshape(points.shape[:-1])

    @classmethod
    def built(cls):
        with np.load(hc.SURFACE) as d:
            return cls(d['v'].astype('d')[d['tri'][~np.isin(d['slot'], (hc.JEWELRY, hc.CARDS))]])


def triangles(p):
    at = np.arange(p.shape[0]*p.shape[1]).reshape(p.shape[:2])
    q = np.stack((at[:-1, :-1], at[:-1, 1:], at[1:, 1:], at[1:, :-1]), -1).reshape(-1, 4)
    return p.reshape(-1, 3)[np.concatenate((q[:, [0, 1, 2]], q[:, [0, 2, 3]]))]


class Cards:
    """The triangles of all cards, to ask how near each card is to a point."""
    def __init__(self, points):
        self.tri = np.concatenate([triangles(p) for p in points])
        self.ball()
        self.end = np.cumsum([2*(p.shape[0] - 1)*(p.shape[1] - 1) for p in points])
        self.start = np.r_[0, self.end[:-1]]

    def ball(self):
        self.mid = self.tri.mean(1)
        self.size = np.linalg.norm(self.tri - self.mid[:, None], axis=2).max(1)

    def near(self, p, own, within=.015):
        """Distance in mm to every card that comes `within` metres, and the nearest point on each. The card itself does not count."""
        some = np.flatnonzero(np.linalg.norm(self.mid - p, axis=1) - self.size < within)
        q, far = np.full((len(self.tri), 3), np.nan), np.full(len(self.tri), np.inf)
        q[some] = closest(p, self.tri[some])
        far[some] = np.linalg.norm(q[some] - p, axis=1)*1000.
        least = np.minimum.reduceat(far, self.start)
        least[own] = np.inf
        return least, lambda k: q[self.start[k] + far[self.start[k]:self.end[k]].argmin()]

    def move(self, k, p):
        self.tri[self.start[k]:self.end[k]] = triangles(p)
        self.ball()


def seat(points, surface):
    """How far the nearest point of each root row lies off the surface."""
    size = np.cumsum([p.shape[1] for p in points])[:-1]
    return np.array([g[abs(g).argmin()] for g in np.split(surface(np.concatenate([p[0] for p in points])), size)])


def held(gap, z):
    """Cards that start on the skin or the moulded hair of her head."""
    return (gap >= -UNDER) & (gap < OFF) & (z > NECK)


def along(card, at):
    """A card at rows `at`, which may lie between its own rows."""
    k = np.minimum(np.floor(at).astype(int), len(card['p']) - 2)
    t = (at - k)[:, None, None]
    out = {key: card[key][k]*(1. - t) + card[key][k + 1]*t for key in ('p', 'n', 'uv', 'light')}
    out['n'] /= np.linalg.norm(out['n'], axis=2, keepdims=True)
    return out


def cut(card, at, top, deep=3., lip=.6):
    """Drop what lies more than `deep` mm under the surface before a card comes out, `top` being its highest rail at rows `at`.

    The strands of the map start at the new end, and are the old ones again from the row `lip` mm under the surface on.
    """
    out = int(np.argmax(top >= 0.)) if (top >= 0.).any() else 0
    if not out or top[:out].min() > -UNDER:
        return False
    cross = lambda level, k: at[k] + (at[k + 1] - at[k])*np.clip((level - top[k])/(top[k + 1] - top[k]), 0., 1.)
    begin = cross(-deep, int(np.flatnonzero(top[:out] <= -deep).max()))
    mouth = cross(-lip, int(np.flatnonzero(top[:out] <= -lip).max()))
    rows = np.arange(len(card['p']), dtype='d')
    between = rows[(rows > begin + .02) & (rows < mouth - .1)]
    new = along(card, np.r_[begin, between, mouth, rows[rows > mouth + .02]])
    last, foot = len(between) + 1, card['uv'][0, 0, 1]
    old = new['uv'][:last + 1, :, 1]
    new['uv'][:last + 1, :, 1] = foot + (old[-1] - foot)*((old - old[0])/(old[-1] - old[0]))
    card.update(new)
    return True


def split(card, most):
    """Put rows into steps longer than `most` mm, on a smooth curve through the rows that are there."""
    line = card['p'].mean(1)
    step = np.linalg.norm(np.diff(line, axis=0), axis=1)*1000.
    parts = np.ceil(step/most).astype(int).clip(1)
    if (parts == 1).all():
        return 0
    at = np.concatenate([k + np.arange(n)/n for k, n in enumerate(parts)] + [[len(step)]])
    new = along(card, at)
    far = np.r_[0., step.cumsum()]
    new['p'] = Akima1DInterpolator(far, card['p'])(np.interp(at, np.arange(len(far)), far))
    card.update(new)
    return int((parts - 1).sum())


def shift(card, way):
    """Move the start of a card and let the rest follow less and less."""
    line = card['p'].mean(1)
    far = np.r_[0., np.linalg.norm(np.diff(line, axis=0), axis=1).cumsum()]
    reach = min(max(.05, 10.*np.linalg.norm(way)), .7*far[-1])
    card['p'] = card['p'] + (way*(1. - ease(0., reach, far))[:, None])[:, None]


def lead(card, surface, up=.006):
    """Two more rows bring a card that starts in the open out of the skin, a little above its old start. The rest stays."""
    p = card['p']
    start = p[0].mean(0)
    along = p[1].mean(0) - start
    along /= np.linalg.norm(along)
    q = closest(start - along*up, surface.faces)
    j = np.linalg.norm(q - start + along*up, axis=1).argmin()
    a, b, c = surface.faces[j]
    out = np.cross(b - a, c - a)
    out /= np.linalg.norm(out)
    way = q[j] - start
    for _ in range(3):                                  # until both edges lie under the skin
        way = way - out*(surface(p[0] + way).max() + .4).clip(0.)*.001
    far = np.linalg.norm(way)
    if way@along > -.3*far:                             # the skin does not lie behind the start, so the card itself has to go there
        shift(card, way)
        return far*1000.
    between = .5*way + .125*(-way - along*far)          # it comes in along the old direction
    card['p'] = np.concatenate((p[:1] + way, p[:1] + between, p))
    for key in ('n', 'light'):
        card[key] = np.concatenate((card[key][:1], card[key][:1], card[key]))
    uv = np.concatenate((card['uv'][:1], card['uv'][:1], card['uv']))
    share = far/(far + np.linalg.norm(p[1].mean(0) - start))
    for row, part in ((1, .5*share), (2, share)):
        uv[row, :, 1] = uv[0, :, 1] + (uv[3, :, 1] - uv[0, :, 1])*part
    card['uv'] = uv
    return far*1000.


def dense(card, last, pace=.002):
    """Places every 2 mm along a card down to row `last`, as fractions of rows."""
    line = card['p'][:last + 1].mean(1)
    far = np.r_[0., np.linalg.norm(np.diff(line, axis=0), axis=1).cumsum()]
    return np.unique(np.r_[np.interp(np.arange(0., far[-1], pace), far, np.arange(len(far))), np.arange(len(far))])


def mend(cards, surface):
    """Bring every card to the rule. The cards are those of hero_groom.py, with their light."""
    def tops(points):
        """The highest rail of every row."""
        flat = surface(np.concatenate([p.reshape(-1, 3) for p in points]))
        return [g.reshape(p.shape[:2]).max(1) for g, p in zip(np.split(flat, np.cumsum([p.shape[0]*p.shape[1] for p in points])[:-1]), points)]

    deep = np.flatnonzero([top.max() < -UNDER for top in tops([c['p'][:1] for c in cards])])
    outside = [int(np.argmax(top > 0.)) or len(top) - 1 for top in tops([cards[k]['p'][:12] for k in deep])]
    places = [dense(cards[k], last) for k, last in zip(deep, outside)]
    trimmed = sum(cut(cards[k], at, top) for k, at, top in zip(deep, places, tops([along(cards[k], at)['p'] for k, at in zip(deep, places)])))
    rows = sum(split(c, STEP - 2.) for c in cards)

    root = np.array([c['p'][0].mean(0) for c in cards])
    gap, all_cards, moved = seat([c['p'] for c in cards], surface), Cards([c['p'] for c in cards]), []
    ok = held(gap, root[:, 2])
    for k in np.flatnonzero(~ok & (gap >= OFF) & (gap < 8.) & (root[:, 2] > NECK)):       # beside the ears the skin itself is near
        moved.append((k, 'skin', lead(cards[k], surface)))
        ok[k] = True
    all_cards = Cards([c['p'] for c in cards])
    ask = {k: all_cards.near(root[k], k) for k in np.flatnonzero(~ok)}
    while ask:
        # The nearest one first, so that a card never waits for one that waits for it.
        k = min(ask, key=lambda j: ask[j][0][ok].min())
        far, point = ask.pop(k)
        on = np.flatnonzero(ok)[far[ok].argmin()]
        if far[on] > NEAR - .6:
            way = point(on) - root[k]
            shift(cards[k], way*(1. - .0005/np.linalg.norm(way)))
            all_cards.move(k, cards[k]['p'])
            moved.append((k, 'card', far[on]))
        ok[k] = True
    for c in cards:
        c['root'] = c['p'][0].mean(0)
    print(f'Roots: {trimmed} hidden ends cut, {rows} rows added to long steps, brought', *(
        f"{sum(m[1] == n for m in moved)} to the {n} by up to {max([m[2] for m in moved if m[1] == n], default=0.):.1f} mm" for n in ('skin', 'card')), flush=True)
    return moved
