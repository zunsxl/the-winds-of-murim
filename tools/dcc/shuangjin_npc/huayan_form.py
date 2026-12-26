"""Clean shapes on Hua Yan's ears, hair part and hair cards, in Blender metres.

Move skin and hair only. Jewelry keeps every vertex, and the ear flowers and
forehead chain keep their seats. Run after the jaw and temple corrections.
"""
import numpy as np

from huayan_weights import diffuse, ease

EAR = dict(low=(.054, -.036, 1.462), high=(.100, -.002, 1.490))
CARD_STEPS = 3      # segments per source row on a hair card
CARD_SHIFT = .009   # most a card vertex may move while removing kinks


def part(points, tri, mat):
    """Flatten the leftover vertical bead below the parting into the brow."""
    v = points.astype(float)*1000.
    x, y, z = v.T
    near = (abs(x-1.) < 14.) & (z > 1536.) & (z < 1558.) & (y < -100.)
    near[tri[mat > 2]] = False
    amount = ease(5.2, 3.2, abs(x-1.))*ease(1537.5, 1542., z)*ease(1559., 1554., z)*near
    ids = np.flatnonzero(amount > 0.)
    # Fit the flanking skin. Leave out the ridge and the two chain strands.
    chain = z < 1547.-.32*(14.-abs(x-1.))
    flank = np.flatnonzero(near & (abs(x-1.) > 4.6) & ~chain & (z < 1556.))
    if not 8 <= len(ids) <= 30 or len(flank) < 8:
        raise ValueError('Unexpected forehead ridge')
    a, b = (x-1.)/10., (z-1547.)/10.
    basis = np.stack([np.ones_like(a), a, b, a*a, b*b], axis=1)
    fit = np.linalg.lstsq(basis[flank], y[flank], rcond=None)[0]
    move = np.clip(basis[ids]@fit-y[ids], 0., 6.)*amount[ids]
    result = points.copy()
    result[ids, 1] += move*.001
    return result


def ears(points, tri, mat, main):
    """Open the pinched bowl of each ear and round its lobe."""
    v = points.astype(float)
    low, high = EAR['low'], EAR['high']
    x = abs(v[:, 0])
    edge = np.minimum.reduce([x-low[0], high[0]-x, v[:, 1]-low[1], high[1]-v[:, 1],
                              v[:, 2]-low[2], high[2]-v[:, 2]])
    length = .0042*ease(0., .005, edge)*main
    # Diffuse the coordinates as shares of one, as for the skin weights.
    share = np.c_[v+1., 10.-(v+1.).sum(1)]/10.
    smooth = diffuse(v, tri, share, length, steps=1)[:, :3]*10.-1.
    move = smooth-v
    size = np.linalg.norm(move, axis=1, keepdims=True)
    result = v+move*np.minimum(1., .0032/np.maximum(size, 1.e-9))
    result[length == 0.] = v[length == 0.]
    return result.astype(points.dtype)


def clearance(p, corners, normals, centres):
    """Signed distance and outward normal at the nearest of nearby triangles."""
    gap, face = np.empty(len(p)), np.empty(len(p), dtype=int)
    for i, q in enumerate(p):
        near = np.argpartition(((centres-q)**2).sum(1), 24)[:24]
        a, b, c = corners[near].transpose(1, 0, 2)
        n = normals[near]
        height = ((q-a)*n).sum(1)
        foot = q-height[:, None]*n
        best = np.full(len(near), np.inf)
        side = np.ones(len(near), dtype=bool)
        for u, v in ((a, b), (b, c), (c, a)):
            side &= (np.cross(v-u, foot-u)*n).sum(1) >= 0.
            t = np.clip(((q-u)*(v-u)).sum(1)/np.maximum(((v-u)**2).sum(1), 1.e-16), 0., 1.)
            best = np.minimum(best, np.linalg.norm(u+t[:, None]*(v-u)-q, axis=1))
        best = np.where(side, abs(height), best)
        k = best.argmin()
        gap[i], face[i] = best[k]*(1. if height[k] >= 0. else -1.), near[k]
    return gap, normals[face]


def grid(faces, uv, points):
    """Order the vertices of one card into rows from root to tip."""
    ids, first = np.unique(faces.ravel(), return_index=True)
    coord = uv.reshape(-1, 2)[first]
    level = np.round(coord[:, 1]*2000.)
    rows = [np.flatnonzero(level == q) for q in np.unique(level)[::-1]]
    wide = len(rows[0])
    if any(len(r) != wide for r in rows) or len(faces) != 2*(wide-1)*(len(rows)-1):
        raise ValueError('Irregular hair card')
    return np.array([ids[r[np.argsort(coord[r, 0])]] for r in rows])


def cards(points, tri, uv, normal, mat, weights, label):
    """Smooth the bends of the translucent locks and turn them all outwards."""
    points = points.astype(float)
    result = points.copy()
    new_v, new_w, count = [], [], len(points)
    tri, uv, normal = tri.copy(), uv.copy(), normal.copy()
    extra, flipped = [[], [], []], []
    corners = points[tri[(mat <= 3) & (points[tri, 2].min(1) > .95)]]
    normals = np.cross(corners[:, 1]-corners[:, 0], corners[:, 2]-corners[:, 0])
    keep = np.linalg.norm(normals, axis=1) > 1.e-10
    corners, normals = corners[keep], normals[keep]
    normals /= np.linalg.norm(normals, axis=1, keepdims=True)
    centres = corners.mean(1)
    owner = np.where(mat == 5, label[tri[:, 0]], -1)
    for island in np.unique(owner[mat == 5]):
        own = np.flatnonzero(owner == island)
        rows = grid(tri[own], uv[own], points)
        tall, wide = rows.shape
        look = np.zeros((tall, wide, 2))
        for f, coords in zip(tri[own], uv[own]):
            for i, q in zip(f, coords):
                look[rows == i] = q
        path = points[rows]
        smooth = path.copy()
        for _ in range(4):
            smooth[1:-1] += .25*(smooth[:-2]-2.*smooth[1:-1]+smooth[2:])
            # Keep the length of the fall while the corners relax.
            smooth[1:-1] += .5*(path[1:-1]-smooth[1:-1])*.12
        move = smooth-path
        size = np.linalg.norm(move, axis=2, keepdims=True)
        before = clearance(path.reshape(-1, 3), corners, normals, centres)[0]
        path = path+move*np.minimum(1., CARD_SHIFT/np.maximum(size, 1.e-9))
        # A lock that lay over the shoulder must still pass outside it.
        for _ in range(3):
            gap, up = clearance(path.reshape(-1, 3), corners, normals, centres)
            need = np.where(before > 0., np.minimum(before, .004), -1.)
            lift = (np.maximum(need-gap, 0.)*(before > 0.))[:, None]*up
            lift = lift.reshape(path.shape)
            path = path+lift
        result[rows] = path
        # Catmull-Rom sections between the original rows.
        pad = np.concatenate([2.*path[:1]-path[1:2], path, 2.*path[-1:]-path[-2:-1]])
        lines, coords, skin = [], [], []
        for i in range(tall):
            lines.append((path[i], rows[i]))
            coords.append(look[i])
            if i == tall-1:
                break
            p0, p1, p2, p3 = pad[i:i+4]
            for k in range(1, CARD_STEPS):
                t = k/CARD_STEPS
                q = .5*(2.*p1+(p2-p0)*t+(2.*p0-5.*p1+4.*p2-p3)*t*t+(3.*p1-p0-3.*p2+p3)*t**3)
                lines.append((q, np.arange(count, count+wide)))
                count += wide
                new_v.append(q)
                new_w.append((1.-t)*weights[rows[i]]+t*weights[rows[i+1]])
                coords.append((1.-t)*look[i]+t*look[i+1])
        p = np.array([q for q, _ in lines])
        index = np.array([q for _, q in lines])
        coords = np.array(coords)
        across, along = np.gradient(p, axis=1), np.gradient(p, axis=0)
        n = np.cross(across, along)
        n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1.e-12)
        # Orient by the signed volume swept from the origin on the ground.
        size = np.linalg.norm(across, axis=2, keepdims=True)*np.linalg.norm(along, axis=2, keepdims=True)
        turn = (n*size*p).sum() < 0.
        a, b, c = points[tri[own]].transpose(1, 0, 2)
        if (a*np.cross(b, c)).sum() < 0.:
            flipped.append(int(island))
        if turn:
            n = -n
        faces = []
        for i in range(len(p)-1):
            for j in range(wide-1):
                a, b, c, d = (i, j), (i, j+1), (i+1, j+1), (i+1, j)
                for f in ((a, b, c), (a, c, d)):
                    faces.append(f[::-1] if turn else f)
        for k, f in enumerate(faces):
            row = ([index[q] for q in f], [coords[q] for q in f], [n[q] for q in f])
            if k < len(own):
                tri[own[k]], uv[own[k]], normal[own[k]] = row
            else:
                for store, value in zip(extra, row):
                    store.append(value)
    if len(flipped) != 4:
        raise ValueError(f'Expected four reversed cards, found {flipped}')
    points = np.concatenate([result, *new_v])
    weights = np.concatenate([weights, *new_w])
    more = len(extra[0])
    return (points, np.concatenate([tri, extra[0]]).astype(tri.dtype), np.concatenate([uv, extra[1]]),
            np.concatenate([normal, extra[2]]), np.concatenate([mat, np.full(more, 5, mat.dtype)]),
            weights, np.r_[label, np.full(len(points)-len(label), -1)])
