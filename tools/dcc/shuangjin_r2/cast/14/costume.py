"""Steps of 14's own: clean edges where the old sculpted shirt and sleeve meet the new linen."""
import numpy as np

import costume_shell as shell
import garment as g


def trim_inside(w, name, under, reach=.014, only=None):
    """Cut what of a shell stands out beyond the inner border of the collar sewn on it, as small teeth.

    There the shell's own open edge lies farther from the collar than the cloth itself. Beyond the outer border it is the
    other way round, and nothing is touched. reach: how far from the edge a tooth may begin, metres. only: [x, y, z, radius],
    the one place where it works.
    """
    made, piece = w.shells[name], w.named(name)[0]
    edge = made['v'][np.unique(np.concatenate(made['loops']))]
    co, n, _, _ = shell._cover(w, under)['skin'].nearest(piece.v)
    aside = piece.v - co - n * g.dot(piece.v - co, n)[:, None]
    far = np.linalg.norm(aside, axis=1)
    out = np.zeros(len(piece.v), bool)
    here = np.linalg.norm(piece.v - only[:3], axis=1) < only[3] if only else True
    for k in np.flatnonzero(here & (far > .0004) & (np.linalg.norm(piece.v - co, axis=1) < reach)):
        way = edge - piece.v[k]
        size = np.linalg.norm(way, axis=1)
        j = size.argmin()
        out[k] = size[j] < reach and way[j] @ aside[k] >= -.2 * size[j] * far[k]
    ids = np.where(piece.faces < 0, piece.faces[:, :1], piece.faces)
    gone = out[ids].any(axis=1)
    piece.faces, piece.uv = piece.faces[~gone], piece.uv[~gone]
    print(f'TRIM INSIDE {name}: {gone.sum()} faces beyond {under} cut', flush=True)


def smooth_rim(w, at, reach, passes=60):
    """Take knobs off the sculpted rim of a sleeve. at: their middle in the bind pose. reach: metres, it fades out towards there."""
    b = w.body
    e = g.edges_of(b.tri)
    k = (g.step(reach, .55 * reach, np.linalg.norm(b.v - np.asarray(at), axis=1)) * ~b.head)[:, None]
    count = np.maximum(np.bincount(e.ravel(), minlength=len(b.v)), 1)[:, None]
    v = b.v.copy()
    for _ in range(passes):
        mean = np.stack([np.bincount(e[:, 0], v[e[:, 1], q], len(v)) + np.bincount(e[:, 1], v[e[:, 0], q], len(v)) for q in range(3)], axis=1) / count
        v += .5 * k * (mean - v)
    far = np.linalg.norm(v - b.v, axis=1)
    b.reshape(v)
    print(f'SMOOTH RIM: {(far > .0005).sum()} points, at most {1000. * far.max():.1f} mm', flush=True)


def lift_over(w, names, low, reach=.028, gap=.0015, pose='stance'):
    """Raise a band over what is left of the sculpted neck cloth. That belongs to the neck, so it may not move itself.

    low: only above this height, metres. reach: how far out the old cloth may stand. The band comes up softly around it.
    """
    b = w.body
    keep = ~b.gone
    skin = g.Skin(b.move(b.v, b.w, pose), b.tri[keep])
    for piece in w.named(names):
        rows, cols, ring = piece.notes['grid']
        size = rows * cols
        table = g.dense(piece.w)
        x = b.move(piece.v, table, pose)
        face, back = x[:size], x[size:2 * size]
        n = g.unit(face - back)
        hit, normal = skin.ray(back - n * .001, n, reach)
        high = np.where(np.isfinite(hit[:, 0]), np.linalg.norm(hit - face, axis=1) + gap, 0.) * (piece.v[:size, 2] > low)
        need = high.reshape(rows, cols)
        up = need.copy()
        for _ in range(3):                                     # its neighbours come along
            wide = np.pad(up, 1, 'edge')
            up = np.max([wide[1 + i:rows + 1 + i, 1 + j:cols + 1 + j] for i in (-1, 0, 1) for j in (-1, 0, 1)], axis=0)
        for _ in range(6):
            wide = np.pad(up, 1, 'edge')
            up = np.maximum(need, (wide[:-2, 1:-1] + wide[2:, 1:-1] + wide[1:-1, :-2] + wide[1:-1, 2:] + 2. * up) / 6.)
        up *= np.clip((np.arange(rows) - 2.) / 3., 0., 1.)[:, None]      # its first end lies hidden under the coat and stays there
        move = (n * up.reshape(-1, 1))[np.r_[np.arange(size), np.arange(size), ring]]
        piece.v = b.unpose(x + move, table, pose)
        print(f'LIFT OVER {piece.name}: {(need > 0.).sum()} points, at most {1000. * up.max():.1f} mm', flush=True)


def cut_slivers(w, name, places, radius=.012):
    """Cut the narrow folded slivers of a shell's edge that stand between its collar and the neck. places: [x, y, z] in the bind pose.

    They lie on the inner side of the collar, which covers whatever else goes there.
    """
    piece = w.named(name)[0]
    ids = np.where(piece.faces < 0, piece.faces[:, :1], piece.faces)
    middle = piece.v[ids].mean(axis=1)
    gone = np.min([np.linalg.norm(middle - np.asarray(q), axis=1) for q in places], axis=0) < radius
    piece.faces, piece.uv = piece.faces[~gone], piece.uv[~gone]
    print(f'CUT SLIVERS {name}: {gone.sum()} faces', flush=True)


def cut_cloth(w, on, places, radius, pose='stance'):
    """Take away old sculpted cloth that comes through a band in a pose. The skin below the band and the cloth above its upper edge stay.

    places: [x, y, z] in the bind pose. radius: metres round each of them.
    """
    b = w.body
    piece = w.named(on)[0]
    rows, cols, _ = piece.notes['grid']
    size = rows * cols
    x, body = b.move(piece.v, g.dense(piece.w), pose), b.move(b.v, b.w, pose)
    back = x[size:2 * size]
    out = g.unit(x[:size] - back)
    here = np.flatnonzero(np.min([np.linalg.norm(b.v[b.tri].mean(axis=1) - np.asarray(q), axis=1) for q in places], axis=0) < radius)
    corner = body[b.tri[here]].reshape(-1, 3)
    near = np.array([np.linalg.norm(back - q, axis=1).argmin() for q in corner], int)
    way = corner - back[near]
    high = g.dot(way, out[near])
    beside = np.linalg.norm(way - out[near] * high[:, None], axis=1)
    through = ((high > .0002) & (beside < .0075)).reshape(-1, 3).any(axis=1)
    b.gone[here[through]] = True
    print(f'CUT CLOTH over {on}: {int(through.sum())} of {len(here)} triangles there', flush=True)


def keep_here(w, places, radius):
    """Leave the body where one looks in beside an open collar. The build takes away what lies deep under a garment, and there the
    cut would be seen. places: [x, y, z] in the bind pose. radius: metres round each of them.
    """
    b, usual = w.body, w.body.conceal
    middle = b.v[b.tri].mean(axis=1)
    mine = np.min([np.linalg.norm(middle - np.asarray(q), axis=1) for q in places], axis=0) < radius

    def conceal(*a, **k):
        there = ~b.gone & mine
        usual(*a, **k)
        back = there & b.gone
        b.gone[back] = False
        print(f'KEEP HERE: {int(back.sum())} triangles stay', flush=True)

    b.conceal = conceal


def set_back(w, side, low, high, much, sharp=(-.15, .6)):
    """Set the front of a trouser leg back, where an apron hides it. Seen from the side and from behind the leg keeps its shape.

    low, high: heights between which this grows to `much` metres. sharp: from where to where round the leg, 1 is straight ahead.
    """
    piece = w.named('Trouser leg_' + side)[0]
    rows, cols, _ = piece.notes['ring']
    middle = piece.near[:rows * cols].reshape(rows, cols, 3).mean(axis=1)
    middle = middle[np.argsort(middle[:, 2])]

    def back(p):
        out = p[:, :2] - np.stack([np.interp(p[:, 2], middle[:, 2], middle[:, k]) for k in (0, 1)], axis=1)
        ahead = -out[:, 1] / np.maximum(np.linalg.norm(out, axis=1), 1e-6)              # -Y is the front
        return np.c_[np.zeros(len(p)), much * g.step(low, high, p[:, 2]) * g.step(*sharp, ahead), np.zeros(len(p))]

    move = back(piece.near)
    piece.v, piece.near = piece.v + move, piece.near + move
    print(f'SET BACK {piece.name}: by {1000. * np.linalg.norm(move, axis=1).max():.0f} mm in front', flush=True)


def sink(w, places, radius, deep):
    """Let the body lie a little deeper beside an open collar. The old sculpted clothing touches the lining there, and what comes
    through a garment is taken away later, which would leave a hole. places: [x, y, z] in the bind pose. deep: metres, fades out to `radius`.
    """
    b = w.body
    far = np.min([np.linalg.norm(b.v - np.asarray(q), axis=1) for q in places], axis=0)
    k = deep * g.step(radius, .6 * radius, far)
    b.reshape(b.v - b.n * k[:, None])
    print(f'SINK: {int((k > 0.).sum())} points by at most {1000. * k.max():.1f} mm', flush=True)


def own_sides(w, name, above, turn=60.):
    """Give the outer side, the rim and the inner side of a shell their own points along its upper edge. No point moves.

    Where both sides share a point, their normals cancel out, and in an exported file such a point is lit from the wrong side.
    above: height in metres. turn: faces that meet at a larger angle than this do not share a point any more.
    """
    piece = w.named(name)[0]
    ids = np.where(piece.faces < 0, piece.faces[:, :1], piece.faces)
    n = np.cross(piece.v[ids[:, 2]] - piece.v[ids[:, 0]], piece.v[ids[:, 3]] - piece.v[ids[:, 1]])
    flat = np.flatnonzero(piece.faces[:, 3] < 0)
    n[flat] = np.cross(piece.v[ids[flat, 1]] - piece.v[ids[flat, 0]], piece.v[ids[flat, 2]] - piece.v[ids[flat, 0]])
    size = np.linalg.norm(n, axis=1)
    n = n / np.maximum(size, 1e-15)[:, None]
    faces, of = piece.faces.copy(), list(range(len(piece.v)))
    at = {}
    for f in np.flatnonzero((piece.v[ids][..., 2] > above).any(axis=1)).tolist():
        for c in range(4):
            if faces[f, c] >= 0 and piece.v[faces[f, c], 2] > above:
                at.setdefault(int(faces[f, c]), []).append((f, c))
    for point, corners in at.items():
        groups = []
        for f, c in sorted(corners, key=lambda q: -size[q[0]]):              # the largest face of a side gives its direction
            mine = next((q for q in groups if n[q[0][0]] @ n[f] > np.cos(np.radians(turn))), None)
            if mine is None:
                groups.append([(f, c)])
            else:
                mine.append((f, c))
        for group in groups[1:]:
            of.append(point)
            for f, c in group:
                faces[f, c] = len(of) - 1
    piece.faces, piece.v, piece.dye, piece.w = faces, piece.v[of], piece.dye[of], g.dense(piece.w)[of]
    if piece.near is not None:
        piece.near = piece.near[of]
    print(f'OWN SIDES {name}: {len(of) - len(set(of))} points twice above {above:.3f}', flush=True)


OWN = {'own_sides': own_sides, 'sink': sink, 'set_back': set_back, 'keep_here': keep_here, 'cut_cloth': cut_cloth, 'trim_inside': trim_inside, 'cut_slivers': cut_slivers, 'smooth_rim': smooth_rim, 'lift_over': lift_over}
