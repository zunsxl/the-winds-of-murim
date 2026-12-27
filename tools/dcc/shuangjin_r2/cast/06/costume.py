"""Two steps only the fish seller needs: the wooden toggle on the creel rope, and a clean edge for the bands under the knees."""
import numpy as np

import garment as g


def toggle(w, name, on, at=.5, long=.058, radius=.0062, colour='5A3E26', slant=12., seed=31):
    """A whittled bar held across a rope by one turn of it. at: its place along the rope, 0 to 1."""
    path, normal, table, wide, _ = w.paths[on]
    k = int(round(at * (len(path) - 1)))
    way = g.unit(path[min(k + 2, len(path) - 1)] - path[max(k - 2, 0)])
    n = g.unit(normal[k] - way * g.dot(normal[k], way))
    side = np.cross(way, n)
    a = np.radians(slant)
    side = side * np.cos(a) + way * np.sin(a)
    c = path[k] + n * (wide * .5 + radius * .9)
    x = np.linspace(-.5, .5, 9)
    size = radius * (1. - .45 * np.abs(2. * x) ** 3)
    w.add(g.rigid(g.tube(name, 'Timber', c + x[:, None] * side * long, size, colour, 8, seed=seed, wear=.6, kind='cord'), table[k]))
    phi = np.linspace(0., 2. * np.pi, 16, endpoint=False)
    loop = c + np.cos(phi)[:, None] * way * radius * 1.35 + np.sin(phi)[:, None] * n * radius * 1.35
    w.add(g.rigid(g.tube(f'{name} loop', 'Rope', loop, .0022, '6E5C3C', 6, closed=True, seed=seed, kind='cord'), table[k]))


def under_band(w, band, leg, gap=.0085, rise=2.4):
    """Draw a trouser leg in under the band that ties it, so that the band shows its whole edge in one line.
    Only behind: in front the leg hangs over the band.

    gap: from the middle of the band to the cloth inside. rise: how fast the leg may swell out again above the edge, metres
    outward for a metre up.
    """
    tie, piece = (next(q for q in w.pieces if q.name == n) for n in (band, leg))
    rows, cols, _ = tie.notes['ring']
    ring = tie.near[:rows * cols].reshape(rows, cols, 3)
    ring = ring if ring[0, :, 2].mean() < ring[-1, :, 2].mean() else ring[::-1]             # from below
    c = (ring[..., :2].reshape(-1, 2).min(axis=0) + ring[..., :2].reshape(-1, 2).max(axis=0)) / 2.
    p = piece.near
    off = p[:, :2] - c
    r, turn = np.linalg.norm(off, axis=1), np.arctan2(off[:, 0], off[:, 1])
    near = np.flatnonzero((p[:, 2] > ring[..., 2].min() - .004) & (p[:, 2] < ring[..., 2].max() + .05) & (r < .16))
    far, high = np.empty((rows, len(near))), np.empty((rows, len(near)))
    for k, row in enumerate(ring):
        a = np.arctan2(row[:, 0] - c[0], row[:, 1] - c[1])
        order = np.argsort(a)
        far[k] = np.interp(turn[near], a[order], np.linalg.norm(row[:, :2] - c, axis=1)[order], period=2. * np.pi)
        high[k] = np.interp(turn[near], a[order], row[order, 2], period=2. * np.pi)
    z = p[near, 2]
    at = np.array([np.interp(z[j], high[:, j], far[:, j]) for j in range(len(near))])
    most = at - gap + np.maximum(z - high[-1], 0.) * rise
    pull = np.maximum(r[near] - most, 0.) * g.step(high[0] - .004, high[0] + .002, z) * g.step(-.55, -.05, np.cos(turn[near]))
    move = np.zeros_like(p)
    move[near, :2] = -off[near] / r[near, None] * pull[:, None]
    piece.v, piece.near = piece.v + move, p + move
    print(f'UNDER BAND {band}: {int((pull > .0003).sum())} points of {leg} drawn in by at most {1000. * pull.max():.0f} mm', flush=True)


OWN = {'toggle': toggle, 'under_band': under_band}
