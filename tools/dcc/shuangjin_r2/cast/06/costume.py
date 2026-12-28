"""Steps only the fish seller needs: the wooden toggle on the creel rope, a clean edge for the bands under the knees, and a tidy neck,
armholes and left sleeve."""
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


def fair_line(line, passes=24):
    """Even out a closed line of points. Every second pass pushes back out, so that the ring keeps its size."""
    for k in range(2 * passes):
        line = line + (.5 if k % 2 == 0 else -.53) * (.5 * (np.roll(line, 1, axis=0) + np.roll(line, -1, axis=0)) - line)
    return line


def fair_seam(w, shell, lift=.0011):
    """Lay the armhole stitches in one calm line on the cloth. The seam runs along the edges of the mesh, which can zigzag on top of the shoulder."""
    skin = w.shells[shell]['skin']
    for piece in [q for q in w.pieces if q.name == f'{shell} seam stitches']:
        quads = piece.v.reshape(-1, 4, 3)
        middle = quads.mean(axis=1)
        hub = middle.mean(axis=0)
        order = np.argsort(np.arctan2(*(middle - hub)[:, [2, 1]].T))
        line = middle[order]
        smooth = fair_line(line)
        # The stitches spread evenly again.
        ring = np.r_[smooth, smooth[:1]]
        run = g.lengths(ring)
        place = np.linspace(0., run[-1], len(line), endpoint=False)
        smooth = np.stack([np.interp(place, run, ring[:, k]) for k in range(3)], axis=1)
        on, n, _, _ = skin.nearest(smooth)
        way = g.unit(np.roll(on, -1, axis=0) - np.roll(on, 1, axis=0))
        side = g.unit(np.cross(way, n)) * .0006
        long = np.linalg.norm(quads[order, 2] - quads[order, 1], axis=1)[:, None] * .5
        c = on + n * lift
        moved = np.stack((c - way * long - side, c - way * long + side, c + way * long + side, c + way * long - side), axis=1)
        flip = g.dot(np.cross(quads[order, 1] - quads[order, 0], quads[order, 3] - quads[order, 0]), np.cross(moved[:, 1] - moved[:, 0], moved[:, 3] - moved[:, 0])) < 0.
        moved[flip] = moved[flip][:, [1, 0, 3, 2]]
        out = np.empty_like(quads)
        out[order] = moved
        table = np.empty((len(quads), piece.w.shape[1]))
        table[order] = skin.weigh(on)
        piece.v, piece.w, piece.near = out.reshape(-1, 3), np.repeat(table, 4, axis=0), None
        print(f'FAIR SEAM {shell}: stitches moved by at most {1000. * np.linalg.norm(smooth - line, axis=1).max():.0f} mm', flush=True)


def tuck_edge(w, name, at, radius, top):
    """Fold a bunched raw edge down behind the collar. What stands above `top` near `at` goes under it."""
    for piece in w.named(name):
        high = (np.linalg.norm(piece.v - at, axis=1) < radius) & (piece.v[:, 2] > top)
        move = np.zeros_like(piece.v)
        move[high, 2] = -.9 * (piece.v[high, 2] - top)
        piece.v = piece.v + move
        if piece.near is not None:
            piece.near = piece.near + move
        print(f'TUCK EDGE {name}: {int(high.sum())} points down by at most {-1000. * move.min():.0f} mm', flush=True)


def let_down(w, name, side, at, reach, much, start):
    """Let the edge of a sleeve run further down the arm in one place. In the bent elbow it stood off the cuff there, and one saw into the hollow.

    at, reach: the middle and the half axes of the place. much: metres towards the hand. start: metres from the shoulder where it begins.
    """
    b = w.body
    shoulder = b.joint('upperarm_' + side)
    way = g.unit(b.joint('hand_' + side) - shoulder)
    for piece in w.named(name):
        near = g.step(1., .35, np.linalg.norm((piece.v - at) / reach, axis=1)) * g.step(start, start + .06, (piece.v - shoulder) @ way)
        move = near[:, None] * way * much
        piece.v = piece.v + move
        if piece.near is not None:
            piece.near = piece.near + move
        print(f'LET DOWN {name}: {int((near > .05).sum())} points', flush=True)


def cord_round(w, band, on, side, radius=.0016, over=.0032, points=84):
    """Bring the cords of a sleeve band out of the cloth, so that both strands run all the way round the sleeve.

    limb_band() keeps them within 1.25 times the middle distance from the arm. Behind and below, this sleeve hangs further out.
    Where a strand already lies on the cloth it stays. Elsewhere it goes to the outside of the sleeve, `over` metres above it.
    """
    b = w.body
    tri = lambda q: np.concatenate((q.faces[:, :3], q.faces[q.faces[:, 3] >= 0][:, [0, 2, 3]]))
    cloth = w.named(on)[0]
    skin = g.Skin(cloth.v, tri(cloth), g.dense(cloth.w))
    root = b.joint('upperarm_' + side)
    way = g.unit(b.joint('lowerarm_' + side) - root)
    one = g.unit(np.cross(way, [0., -1., 0.]))
    two = np.cross(one, way)
    new = []
    for piece in [q for q in w.pieces if q.name == f'{band} cord']:
        sides = 5
        for strand in range(len(piece.v) // (28 * sides)):
            pick = slice(strand * 28 * sides, (strand + 1) * 28 * sides)
            old = piece.v[pick].reshape(28, sides, 3).mean(axis=1) - root
            along = (old @ way).mean()
            angle, far = np.arctan2(old @ one, old @ two), np.linalg.norm(old - (old @ way)[:, None] * way, axis=1)
            order = np.argsort(angle)
            turn = np.linspace(-np.pi, np.pi, points, endpoint=False)
            was = np.interp(turn, angle[order], far[order], period=2. * np.pi)
            out = np.sin(turn)[:, None] * one + np.cos(turn)[:, None] * two
            start = root + along * way
            hit, _ = skin.ray(np.repeat(start[None], points, axis=0), out, .22)
            reach = np.linalg.norm(hit - start, axis=1)
            sunk = np.isfinite(reach) & (was < reach + radius)
            r = np.where(sunk, reach + over, was)
            for _ in range(4):                  # a taut cord spans the small hollows
                r = np.maximum(r, .5 * (np.roll(r, 1) + np.roll(r, -1)))
            r = np.maximum(.25 * np.roll(r, 1) + .5 * r + .25 * np.roll(r, -1), np.where(np.isfinite(reach), reach + .6 * over, 0.))
            path = start + r[:, None] * out
            made = g.tube(piece.name, 'Rope', path, radius, '7A6A48', sides, closed=True, seed=41 + strand, kind='cord')
            table = skin.weigh(path)
            for _ in range(3):
                table = .5 * table + .25 * (np.roll(table, 1, axis=0) + np.roll(table, -1, axis=0))
            made.w = np.repeat(table, sides, axis=0)
            new.append(made)
            print(f'CORD ROUND {band}: {int(sunk.sum())} of {points} points brought out, by at most {1000. * (r - was).max():.0f} mm', flush=True)
        w.pieces.remove(piece)
    for made in new:
        w.add(made)


OWN = {'cord_round': cord_round, 'let_down': let_down, 'toggle': toggle, 'under_band': under_band, 'fair_seam': fair_seam, 'tuck_edge': tuck_edge}
