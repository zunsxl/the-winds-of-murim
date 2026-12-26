"""Take melted lumps off the fitted sculpts without changing their topology.

The source meshes run earrings, chin cords and loose locks into one closed
skin. A volume traced around each lump picks its vertices, and the opening
it leaves is spanned with a smooth cap that carries the same triangles.
Coordinates are thousandths of fitted height relative to each nose.
"""
import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter
from scipy.optimize import minimize
from scipy.sparse import csr_matrix, diags
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree

import headwrap
import coils
import mend_marks
import topknot
import upsweep
from figure import step
from finish import WORK, raster


def links(tri, count):
    a, b = np.r_[tri.ravel()], np.roll(tri, -1, axis=1).ravel()
    graph = csr_matrix((np.ones(len(a)), (a, b)), shape=(count, count))
    graph = graph + graph.T
    graph.data[:] = 1.
    return graph


def swept(v, path):
    """Signed clearance to a chain of (x, depth, height, radius) balls."""
    path = np.atleast_2d(np.asarray(path, dtype=float))
    best = np.full(len(v), np.inf)
    for a, b in zip(path, path[1:] if len(path) > 1 else path):
        d = b[:3] - a[:3]
        t = np.clip((v - a[:3]) @ d / max(1.e-9, d @ d), 0., 1.)
        gap = np.linalg.norm(v - a[:3] - t[:, None]*d, axis=1) - (a[3] + t*(b[3]-a[3]))
        best = np.minimum(best, gap)
    return best


def pick(v, tri, graph, path):
    """Connected vertices within the volume, with any islands filled in."""
    inside = swept(v, path) < 0.
    ids = np.flatnonzero(inside)
    if not len(ids):
        return ids
    _, label = connected_components(graph[ids][:, ids], directed=False)
    start = np.argmin(((v[ids] - np.asarray(path, float)[0, :3])**2).sum(1))
    keep = np.zeros(len(v), bool)
    keep[ids[label == label[start]]] = True
    rest = np.flatnonzero(~keep)
    _, label = connected_components(graph[rest][:, rest], directed=False)
    size = np.bincount(label)
    # Anything cut off from the body by the selection belongs to the lump.
    # Loose islands of the source mesh do not touch it and stay as they are.
    near = np.zeros(len(v), bool)
    near[(graph @ keep.astype(float)) > 0.] = True
    touch = np.zeros(len(size), bool)
    touch[label[near[rest]]] = True
    keep[rest[touch[label] & (size[label] < .2*len(v)) & (size[label] < size.max())]] = True
    return np.flatnonzero(keep)


def rims(tri, ids, count):
    """Ordered boundary loops of the patch around a set of vertices."""
    keep = np.zeros(count, bool)
    keep[ids] = True
    faces = tri[keep[tri].any(axis=1)]
    edge = np.stack((faces.ravel(), np.roll(faces, -1, axis=1).ravel()), 1)
    code = edge[:, 0]*count + edge[:, 1]
    back = edge[:, 1]*count + edge[:, 0]
    onward = {}
    for a, b in edge[~np.isin(code, back)]:
        onward.setdefault(int(a), []).append(int(b))
    loops = []
    while onward:
        start = next(iter(onward))
        loop, at = [], start
        while at in onward:
            loop.append(at)
            step = onward[at].pop()
            if not onward[at]:
                del onward[at]
            at = step
        loops.append(loop)
    points = np.unique(faces)
    euler = len(points) - (len(np.unique(np.sort(edge, axis=1), axis=0))) + len(faces)
    return faces, loops, euler


def tidy(tri, ids, count):
    """Grow the patch until every rim visits each of its vertices once."""
    keep = np.zeros(count, bool)
    keep[ids] = True
    for _ in range(40):
        faces, loops, euler = rims(tri, np.flatnonzero(keep), count)
        seen, times = np.unique(np.concatenate([np.array(l) for l in loops]), return_counts=True)
        double = seen[times > 1]
        if not len(double):
            break
        keep[double] = True
    return np.flatnonzero(keep), faces, loops, euler


def _harmonic(loop):
    """Fourier fit of a closed curve, by arc length, about its own frame."""
    edge = np.linalg.norm(np.roll(loop, -1, axis=0) - loop, axis=1)
    angle = 2.*np.pi * np.r_[0., edge[:-1].cumsum()] / edge.sum()
    return angle, edge.sum()


def _spectrum(angle, values, terms):
    even = np.arange(256) * 2.*np.pi/256
    grid = np.column_stack([np.interp(even, np.r_[angle, 2.*np.pi], np.r_[c, c[0]]) for c in values.T])
    return np.fft.rfft(grid, axis=0)[:terms] / 256


def _evaluate(coef, rho, theta):
    n = np.arange(len(coef))
    wave = np.exp(1j*theta[:, None]*n) * rho[:, None]**n * np.where(n > 0, 2., 1.)
    return (wave @ coef).real


def _spread(x, face, inner, folded=False, share=1.):
    """Even out the triangles of a flat patch without turning any over.

    With `folded`, some may start face down. A floor under each area, which
    drops towards zero, then lets them come round.
    """
    a, b, c = x[face].transpose(1, 0, 2)
    signed = .5*((b-a)[:, 0]*(c-a)[:, 1] - (b-a)[:, 1]*(c-a)[:, 0])
    turn = 1. if folded or np.median(signed) > 0. else -1.
    target = abs(signed.sum()) / len(face) * share
    moving = np.flatnonzero(inner)
    floor = 0.

    def cost(flat):
        y = x.copy()
        y[moving] = flat.reshape(-1, 2)
        a, b, c = y[face].transpose(1, 0, 2)
        raw = .5*turn*((b-a)[:, 0]*(c-a)[:, 1] - (b-a)[:, 1]*(c-a)[:, 0])
        if not folded and raw.min() <= 0.:
            return 1.e12, np.zeros(flat.size)
        root = np.sqrt(raw*raw + floor*floor)
        area = np.where(raw > 0., .5*(raw + root), .5*floor*floor/np.maximum(1.e-300, root-raw))
        edges = np.stack((c-b, a-c, b-a), 1)
        length = (edges**2).sum((1, 2))
        # One for an equilateral triangle, more for a sliver or an odd size.
        shape = length / (4.*np.sqrt(3.)*area)
        size = np.log(area/target)
        # Each area gradient is the opposite edge turned by a right angle.
        side = .5*turn*np.stack((-edges[..., 1], edges[..., 0]), -1)
        slope = (.6*size - shape) / root
        spread = np.stack((a-c - (b-a), b-a - (c-b), c-b - (a-c)), 1)
        grad = slope[:, None, None]*side + (2./(4.*np.sqrt(3.)*area))[:, None, None]*spread
        total = np.column_stack([np.bincount(face.ravel(), grad[..., k].ravel(), minlength=len(y))
                                 for k in (0, 1)])
        return (shape + .3*size**2).sum(), total[moving].ravel()

    x = x.copy()
    for level in ((1., .5, .2, .08, .03, .01, .003, .001) if folded else (0.,)):
        floor = level*target
        best = minimize(cost, x[moving].ravel(), jac=True, method='L-BFGS-B',
                        options={'maxiter': 150 if folded else 3000, 'maxfun': 6000,
                                 'maxcor': 30, 'ftol': 1.e-9})
        x[moving] = best.x.reshape(-1, 2)
        a, b, c = x[face].transpose(1, 0, 2)
        area = .5*turn*((b-a)[:, 0]*(c-a)[:, 1] - (b-a)[:, 1]*(c-a)[:, 0])
        if (area > .03*target).all():
            break
    return x


def _disk(faces, loop, points):
    """Map a patch onto the unit disk with its vertices evenly spread."""
    ids = np.unique(faces)
    loop = np.asarray(loop)
    face = np.searchsorted(ids, faces)
    rim = np.searchsorted(ids, loop)
    angle, _ = _harmonic(points[loop])
    face, count = _fill(face, rim, len(ids))
    x = np.zeros((count, 2))
    x[rim] = np.column_stack((np.cos(angle), np.sin(angle)))
    inner = np.ones(count, bool)
    inner[rim] = False
    # Inside a circle, no mean of neighbours with positive weights can turn
    # a triangle over. Weights drift towards roomy neighbours, since plain
    # ones crowd the far end of a long lump into a point.
    graph = links(face, count).tocsr()
    row = np.repeat(np.arange(count), np.diff(graph.indptr))
    best, start = -1., x
    for _ in range(24 if inner.any() else 0):
        lap = (diags(np.asarray(graph.sum(1)).ravel()) - graph).tocsr()
        x = x.copy()
        x[inner] = spsolve(lap[inner][:, inner].tocsc(), -lap[inner][:, ~inner] @ x[~inner]).reshape(-1, 2)
        a, b, c = x[face].transpose(1, 0, 2)
        area = (b-a)[:, 0]*(c-a)[:, 1] - (b-a)[:, 1]*(c-a)[:, 0]
        area *= np.sign(np.median(area))
        if area.min() > best:
            best, start = area.min(), x
        room = np.maximum(1.e-14, np.bincount(face.ravel(), np.repeat(area, 3), minlength=count))
        room /= np.exp(np.log(room).mean())
        graph.data *= room[graph.indices].clip(.02, 50.)**.35
        graph.data /= (np.bincount(row, graph.data, minlength=count)/np.diff(graph.indptr))[row]
    # The mouth of a severed handle closes to a pinhole.
    share = np.where(face.max(1) < len(ids), 1., .004)
    x = _spread(start, face, inner, share=share) if inner.any() else start
    x, inner = x[:len(ids)], inner[:len(ids)]
    return ids, inner, np.hypot(*x.T), np.arctan2(x[:, 1], x[:, 0]), angle


def _fill(face, rim, count):
    """Close the holes of a flat patch with a fan around one extra vertex."""
    a, b = face.ravel(), np.roll(face, -1, axis=1).ravel()
    paired = np.isin(a*count + b, b*count + a)
    follow = {j: k for j, k in zip(b[~paired], a[~paired])}
    for j in rim:
        follow.pop(j, None)
    extra = []
    while follow:
        j, k = follow.popitem()
        while True:
            extra.append((j, k, count))
            if k not in follow:
                break
            j, k = k, follow.pop(k)
        count += 1
    return (np.vstack((face, extra)) if extra else face), count


def _cap(points, faces, loop, graph, own, crown, sink):
    """Lay one patch over its opening. Returns the moved points and its inside."""
    patch, inner, rho, theta, angle = _disk(faces, loop, points)
    rim = points[loop]
    terms = max(4, min(14, len(loop)//3))
    ring = _spectrum(angle, rim, terms)
    # Outward slope of the untouched surface, smoothed around the rim.
    slope = np.zeros_like(rim)
    for k, j in enumerate(loop):
        near = graph.indices[graph.indptr[j]:graph.indptr[j+1]]
        near = near[~own[near]]
        if len(near):
            slope[k] = points[near].mean(0) - points[j]
    along = np.roll(rim, -1, axis=0) - np.roll(rim, 1, axis=0)
    along /= np.maximum(1.e-9, np.linalg.norm(along, axis=1, keepdims=True))
    slope -= (slope*along).sum(1, keepdims=True)*along
    slope /= np.maximum(1.e-9, np.linalg.norm(slope, axis=1, keepdims=True))
    size = np.linalg.norm(rim - rim.mean(0), axis=1).mean()
    n = np.arange(terms)
    wanted = _spectrum(angle, slope*size, terms)
    bend = (ring*n[:, None] - wanted) * crown * np.exp(-(n/5.)**2)[:, None]
    r, a = rho[inner], theta[inner]
    place = _evaluate(ring, r, a) + (.5*(1.-r*r))[:, None]*_evaluate(bend, r, a)
    # The few waves used above cut the corners of a ragged rim. Let what they
    # missed fade out over the next rows, so no triangle there folds over.
    face = np.searchsorted(patch, faces)
    web = links(face, len(patch))
    lap = (diags(1.02*np.asarray(web.sum(1)).ravel()) - web).tocsr()
    missed = np.zeros((len(patch), 3))
    missed[np.searchsorted(patch, loop)] = rim - _evaluate(ring, np.ones(len(rim)), angle)
    place += spsolve(lap[inner][:, inner].tocsc(), -lap[inner][:, ~inner] @ missed[~inner]).reshape(-1, 3)
    # The rim runs with its faces, so its area vector points out of the skin.
    inward = -np.cross(rim, np.roll(rim, -1, axis=0)).sum(0)
    inward /= max(1.e-9, np.linalg.norm(inward))
    place += (sink*(1.-r*r)**2)[:, None] * inward
    return patch, inner, place, inward


def sever(points, faces, graph, own, edge, cut):
    """Take a section out of each handle, leaving two small rims apiece."""
    sections = []
    for ball in cut:
        near = np.flatnonzero(own & (swept(points, [ball]) < 0.))
        near = np.setdiff1d(near, edge)
        _, label = connected_components(graph[near][:, near], directed=False)
        near = near[label == label[np.argmin(((points[near]-ball[:3])**2).sum(1))]]
        ends = rims(faces, near, len(points))[1]
        if len(ends) != 2:
            raise ValueError(f'Section at {ball} has {len(ends)} ends')
        faces = faces[~np.isin(faces, near).any(1)]
        # A vertex whose every triangle went with the section goes along too.
        beside = np.setdiff1d(graph[near].indices, np.r_[near, edge])
        near = np.r_[near, beside[own[beside] & ~np.isin(beside, faces)]]
        sections.append((near, ends))
    return faces, sections


def absorb(points, tri, graph, ids, crown=.5, sink=0., cut=(), grow=0, via=()):
    """Span the opening left by a lump. `crown` carries on the outer slope.

    A strand that bridges the skin is a handle. Each `cut` ball takes a
    section through one, which ends up as a hair-thin tube under the cap.
    """
    count = len(points)
    for _ in range(grow):
        ids = np.unique(np.r_[ids, graph[ids].indices])
    ids, faces, loops, _ = tidy(tri, ids, count)
    own = np.zeros(count, bool)
    own[ids] = True
    for loop in loops:
        own[loop] = True
    edge = np.concatenate([np.array(l) for l in loops])
    faces, sections = sever(points, faces, graph, own, edge, cut)
    used, face = np.unique(faces, return_inverse=True)
    face = face.reshape(-1, 3)
    _, label = connected_components(links(face, len(used)), directed=False)
    result = points.copy()
    inward = np.zeros_like(points)
    patch = [near for near, _ in sections]
    for part in np.unique(label):
        mine = faces[label[face[:, 0]] == part]
        verts = np.unique(mine)
        rim = [l for l in loops if l[0] in verts]
        holes = sum(end[0] in verts for _, ends in sections for end in ends)
        lines = np.unique(np.sort(np.concatenate([mine[:, [0, 1]], mine[:, [1, 2]], mine[:, [2, 0]]]), axis=1), axis=0)
        euler = len(verts) - len(lines) + len(mine)
        if len(rim) != 1 or euler != 1-holes:
            raise ValueError(f'{points[verts].mean(0).round()}: {len(rim)} openings, {(1-holes-euler)//2} handles left')
        verts, inner, place, into = _cap(points, mine, np.array(rim[0]), graph, own, crown, sink)
        result[verts[inner]] = place
        inward[verts] = into
        patch.append(verts)
    for near, ends in sections:
        _tuck(result, graph, near, ends, [inward[e[0]] for e in ends], via)
    tube = np.concatenate([near for near, _ in sections]) if sections else np.zeros(0, int)
    return result, np.unique(np.concatenate(patch)), tube


def _tuck(points, graph, near, ends, inward, via=()):
    """Run the leftover middle of a handle just beneath the new surface."""
    middle = [points[e].mean(0) for e in ends]
    for e, m in zip(ends, middle):
        size = np.linalg.norm(points[e]-m, axis=1).mean()
        points[e] = m + (points[e]-m)*min(1., .05/max(.05, size))
    # Fraction of the way along the tube, from one mouth to the other.
    span = np.r_[near, ends[0], ends[1]]
    level = np.r_[np.full(len(near), .5), np.zeros(len(ends[0])), np.ones(len(ends[1]))]
    web = graph[near][:, span]
    degree = np.asarray(web.sum(1)).ravel()
    old = points[near].copy()
    for _ in range(400):
        level[:len(near)] = web @ level / degree
    t = level[:len(near), None]
    dive = max(2.2, .6*np.linalg.norm(middle[1]-middle[0]))
    a, d = middle
    b, c = a + dive*inward[0], d + dive*inward[1]
    axis = (1-t)**3*a + 3*t*(1-t)**2*b + 3*t*t*(1-t)*c + t**3*d
    if len(via):
        # Between two separate surfaces the tube has to go through the head.
        via = np.asarray(via, float)
        if np.linalg.norm(via[0]-a) > np.linalg.norm(via[0]-d):
            via = via[::-1]
        line = np.vstack((a, via, d))
        s = np.r_[0., np.linalg.norm(np.diff(line, axis=0), axis=1).cumsum()]
        axis = np.column_stack([np.interp(t[:, 0]*s[-1], s, c) for c in line.T])
    skew = old - old.mean(0)
    skew *= .05 / np.maximum(1.e-9, np.linalg.norm(skew, axis=1, keepdims=True))
    points[near] = axis + skew


def squash(points, path, at, along, keep, soft=2.):
    """Press whatever hangs beyond a plane back towards it."""
    along = np.asarray(along, float) / np.linalg.norm(along)
    beyond = np.maximum(0., (points - np.asarray(at, float)) @ along)
    # Ease through the plane so the join does not become a crease.
    short = beyond*keep + (1.-keep)*soft*(1.-np.exp(-beyond/soft))
    weight = step(0., -1.5, swept(points, path))
    return points + (weight*(short-beyond))[:, None]*along


def taper(points, path, amount, power=1.4):
    """Narrow a lock towards its end, about the traced centre line."""
    path = np.asarray(path, float)
    length = np.r_[0., np.linalg.norm(np.diff(path[:, :3], axis=0), axis=1).cumsum()]
    best = np.full(len(points), np.inf)
    move = np.zeros_like(points)
    for k, (a, b) in enumerate(zip(path, path[1:])):
        d = b[:3] - a[:3]
        t = (points - a[:3]) @ d / (d @ d)
        t = np.clip(t, 0., None if k == len(path)-2 else 1.)
        s = np.minimum(1., (length[k] + t*(length[k+1]-length[k])) / length[-1])
        gap = points - a[:3] - t[:, None]*d
        far = np.linalg.norm(gap, axis=1)
        reach = a[3] + np.minimum(t, 1.)*(b[3]-a[3])
        use = (far < best) & (far < reach) & (t < 1.6)
        best[use] = far[use]
        fade = step(1., .75, far/np.maximum(.1, reach))
        move[use] = (-gap * (amount*s**power*fade)[:, None])[use]
    return points + move


def smooth(points, tri, graph, weight, rounds, slide=0.):
    """Fair a weighted area along its normals. `slide` also lets it shrink."""
    ids = np.flatnonzero(weight > 0.)
    row = graph[ids]
    degree = np.asarray(row.sum(1)).ravel()[:, None]
    near = tri[np.isin(tri, ids).any(1)]
    points = points.copy()
    for k in range(rounds):
        a, b, c = points[near].transpose(1, 0, 2)
        n = np.zeros_like(points)
        for col in near.T:
            np.add.at(n, col, np.cross(b-a, c-a))
        # One small folded triangle must not send its corners sideways.
        n = n[ids] + graph[ids] @ (n + graph @ n)
        n /= np.maximum(1.e-12, np.linalg.norm(n, axis=1, keepdims=True))
        delta = row @ points / degree - points[ids]
        lift = (delta*n).sum(1, keepdims=True)
        points[ids] += weight[ids, None]*(.55*lift*n + slide*(delta-lift*n))
    return points


def unfold(points, tri, graph, buried, moved):
    """Turn back the few triangles a repair has flipped, which shade as cuts."""
    points = points.copy()
    web = graph + diags(np.ones(len(points)))
    ok = ~buried[tri].any(1)
    # The pinhole where a tube goes under stays shut.
    buried = buried | (graph @ buried.astype(float) > 0.)
    ours = ok & moved[tri].any(1)

    def turned(place, faces, out):
        a, b, c = place[faces].transpose(1, 0, 2)
        area = np.cross(b-a, c-a)
        return (area*out).sum(1) < .15*np.linalg.norm(area, axis=1)

    for rings in (1, 2, 2, 3, 4, 6, 2):
        a, b, c = points[tri].transpose(1, 0, 2)
        area = np.cross(b-a, c-a)
        broad = np.zeros_like(points)
        for col in tri[ok].T:
            np.add.at(broad, col, area[ok])
        for _ in range(3):
            broad = web @ broad
        out = broad[tri].sum(1)
        out /= np.maximum(1.e-12, np.linalg.norm(out, axis=1, keepdims=True))
        bad = ours & turned(points, tri, out)
        if not bad.any():
            break
        flipped = np.zeros(len(points), bool)
        flipped[tri[bad]] = True
        reach = flipped & ~buried
        for _ in range(rings):
            reach = (web @ reach.astype(float) > 0.) & ~buried
        ids = np.flatnonzero(reach)
        _, label = connected_components(graph[ids][:, ids], directed=False)
        for part in range(label.max()+1):
            own = np.zeros(len(points), bool)
            own[ids[label == part]] = True
            local = ok & own[tri].any(1)
            normal = out[local & bad].sum(0)
            normal /= max(1.e-9, np.linalg.norm(normal))
            # Work flat, so hold whatever faces well away from this side.
            own[tri[local & (out @ normal < .25)]] = False
            local = ok & own[tri].any(1)
            if not (local & bad).any():
                continue
            verts, face = np.unique(tri[local], return_inverse=True)
            face = face.reshape(-1, 3)
            side = np.cross(normal, np.eye(3)[np.argmin(abs(normal))])
            side /= np.linalg.norm(side)
            frame = np.stack((side, np.cross(normal, side)), 1)
            flat, high = points[verts] @ frame, points[verts] @ normal
            new = _spread(flat, face, own[verts], folded=True)
            if not np.isfinite(new).all():
                continue
            a, b, c = flat[face].transpose(1, 0, 2)
            pitch = np.median(np.linalg.norm(np.concatenate((b-a, c-b)), axis=1))
            # Stay on the old surface, averaged where it lay in folds.
            far, near = cKDTree(flat).query(new, k=min(9, len(flat)))
            w = np.exp(-(far/(.9*pitch))**2) + 1.e-9
            level = (high[near]*w).sum(1) / w.sum(1)
            trial = points.copy()
            free = own[verts]
            trial[verts[free]] = (new @ frame.T + level[:, None]*normal)[free]
            if turned(trial, tri[local], out[local]).sum() < (local & bad).sum():
                points = trial
    return points


def pinch(points, path, axis, reach):
    """Draw the sides of a small window through the hair together."""
    path = np.asarray(path, float)
    axis = np.asarray(axis, float) / np.linalg.norm(axis)
    best = np.full(len(points), np.inf)
    move = np.zeros_like(points)
    for a, b in zip(path, path[1:]):
        d = b[:3] - a[:3]
        t = np.clip((points - a[:3]) @ d / (d @ d), 0., 1.)
        gap = points - a[:3] - t[:, None]*d
        deep = gap @ axis
        gap -= deep[:, None]*axis
        far = np.linalg.norm(gap, axis=1)
        half = a[3] + t*(b[3]-a[3])
        left = np.clip((far-half)/np.maximum(.1, reach-half), .02, 1.)*reach
        new = gap*((left/np.maximum(far, 1.e-6)).clip(0., 1.) - 1.)[:, None]
        fade = np.clip(2.-np.abs(deep)/reach, 0., 1.)
        use = (far < best) & (far < reach)
        best[use] = far[use]
        move[use] = (new*fade[:, None])[use]
    return points + move


def shape(f, tri, vertices, patches=None):
    """Apply one resident's repairs to the fitted vertices, in their order."""
    steps = mend_marks.SHAPE.get(f.p.i, ())
    if not steps and f.p.i not in upsweep.NAPE and f.p.i not in topknot.KNOTS:
        return vertices
    points = (vertices - f.nose) * 1000.
    graph = links(tri, len(points))
    first, buried = points, np.zeros(len(points), bool)
    drawn = np.zeros(len(points), bool)
    for op, path, *rest in steps:
        rest = rest[0] if rest else {}
        if op == 'absorb':
            ids = pick(points, tri, graph, path)
            how = {k: rest[k] for k in ('crown', 'sink', 'cut', 'grow', 'via') if k in rest}
            points, patch, tube = absorb(points, tri, graph, ids, **how)
            buried[tube] = True
            if patches is not None:
                patches.append((patch, path, {'fill': 'skin', **rest}))
        elif op == 'smooth':
            weight = step(0., -rest.get('soft', 3.), swept(points, path))
            if not rest.get('slide'):
                weight[buried | (graph @ buried.astype(float) > 0.)] = 0.
            points = smooth(points, tri, graph, weight, rest.get('rounds', 12), rest.get('slide', 0.))
        elif op == 'pinch':
            points = pinch(points, path, **rest)
        elif op == 'taper':
            narrow = taper(points, path, **rest)
            drawn |= abs(narrow-points).max(1) > 1.e-4
            points = narrow
        elif op == 'squash':
            points = squash(points, path, **rest)
        elif op == 'move':
            weight = step(0., -rest.get('soft', 4.), swept(points, path))
            points = points + weight[:, None] * np.asarray(rest['by'], float)
    points = topknot.shape(points, tri, graph, f.p.i, patches, buried)
    if f.p.i in coils.BANDS:
        drawn |= topknot.wound(f.p.i, points)
    # Neither the point of a lock nor the crease between two coils is a fold.
    moved = (abs(points-first).max(1) > 1.e-4) & ~drawn
    if moved.any():
        points = unfold(points, tri, graph, buried, moved)
    points = upsweep.relief(f.p.i, points)
    return f.nose + points/1000.


def _noise(points, seed, scale):
    """Smooth random field in 3D, continuous over every UV split."""
    rng = np.random.default_rng(seed)
    total = np.zeros(len(points))
    for _ in range(9):
        wave = rng.normal(size=3)
        wave *= rng.uniform(.6, 1.7) / np.linalg.norm(wave) / scale
        total += np.sin(points @ wave * 2.*np.pi + rng.uniform(0., 2.*np.pi))
    return total / 2.12


def fibres(points, flow, seed, pitch=1.):
    """Strand tone: fine across the flow, drawn out along it."""
    flow = np.asarray(flow, float)
    flow = flow / np.maximum(1.e-9, np.linalg.norm(flow, axis=-1, keepdims=True))
    along = (points*flow).sum(-1, keepdims=True) * flow
    lean = points - .965*along
    return (.55*_noise(lean, seed, 1.1*pitch) + .35*_noise(lean, seed+1, .55*pitch)
            + .5*_noise(lean, seed+2, 3.2*pitch))


def _around(points, colours, level):
    """Weighted mean of nearby clean samples, ignoring stray darks."""
    tree = cKDTree(points)
    middle = np.median(level)
    trust = np.exp(-((level-middle) / 55.)**2) + .002

    def at(query):
        far, idx = tree.query(query, k=min(28, len(points)))
        w = trust[idx] / (far + .8)**3
        return (colours[idx]*w[..., None]).sum(1) / w.sum(1, keepdims=True)
    return at


class Brush:
    """One repaint: a soft mask in space and the material that fills it."""

    def __init__(self, i, n, v, base, uv_at, kind, path, opts, patch=None):
        self.kind, self.path, self.opts, self.patch = kind, path, opts, patch
        self.seed = 7919*i + 31*n
        self.mask = self.cover(v) if patch is None else patch
        if 'dye' not in opts:
            reach = opts.get('reach', 16.)
            bound = opts.get('like', path)
            gap = swept(v, bound)
            if patch is not None and 'like' not in opts:
                gap = cKDTree(v[patch > 0.]).query(v)[0]
            # Pigment bleeds a little way past the lump itself.
            far = cKDTree(v[self.mask > .02]).query(v)[0] > 1.6 if (self.mask > .02).any() else True
            rgb, msk = uv_at('D'), uv_at('MSK')
            level = rgb.mean(1)
            clean = (gap < reach if 'like' not in opts else gap < 0.) & (self.mask < .02) & far
            if kind == 'skin':
                clean &= (rgb[:, 0]-rgb[:, 2] > 18) & (rgb[:, 0] > 1.1*rgb[:, 1]) & (level > opts.get('floor', 52.))
            elif kind == 'near':
                clean &= np.ptp(rgb, axis=1) > opts.get('chroma', 0.)
            elif kind == 'hair':
                clean &= np.ptp(rgb, axis=1) < 34
            if clean.sum() < 6:
                raise ValueError(f'No clean {kind} next to {path}')
            self.tone = _around(v[clean], rgb[clean], level[clean])
            # Ears are outside the painted skin mask, so take the local value.
            self.mark = _around(v[clean], np.c_[msk, uv_at('ORM')][clean], level[clean])
        else:
            dye = np.array([int(opts['dye'][k:k+2], 16) for k in (0, 2, 4)], float)
            self.tone = lambda q: np.broadcast_to(dye, (len(q), 3))

    def cover(self, q):
        gap = swept(q, self.path)
        fray = self.opts.get('fray', 0.)
        if fray:
            gap = gap + fray*fibres(q, self.opts.get('flow', (0, 1, -.4)), self.seed+5)
        return step(0., -self.opts.get('soft', 1.6), gap) * self.opts.get('amount', 1.)

    def blend(self, tag, rgb, q, alpha):
        kind = self.kind
        if tag == 'D':
            target = self.tone(q)
            if kind == 'hair':
                grain = fibres(q, self.opts.get('flow', (0, 1, -.4)), self.seed, self.opts.get('pitch', 1.))
                target = target * (1. + self.opts.get('grain', .24)*grain)[:, None] + self.opts.get('lift', 0.)
            elif kind == 'near':
                target = target * (1. + .05*_noise(q, self.seed, 3.) + .05*_noise(q, self.seed+1, .8))[:, None]
            elif kind == 'skin':
                target = target * (1. + .009*_noise(q, self.seed, .7) + .010*_noise(q, self.seed+1, 2.6))[:, None]
                target = target + self.opts.get('lift', 0.)
        elif kind in ('skin', 'near') and tag in ('MSK', 'ORM') and 'dye' not in self.opts:
            target = self.mark(q)[:, :3] if tag == 'MSK' else self.mark(q)[:, 3:]
        elif tag == 'MSK':
            target = {'skin': [255., 0., 0.], 'hair': [0., 0., 240.]}.get(kind, [0., 0., 0.])
        elif tag == 'ORM':
            target = rgb.copy()
            target[:, 1:] = {'skin': [140., 0.], 'hair': [150., 0.]}.get(kind, [205., 0.])
            target[:, 0] = np.maximum(target[:, 0], 215.)
        else:
            target = np.array([128., 128., 255.])
            alpha = alpha * (self.opts.get('level', 1. if self.patch is not None or kind == 'skin' else .45))
        return rgb + (target-rgb)*alpha[:, None]


def unveil(f, tri, rgb, skin, depth):
    """Fill the frontal projection where a lump used to cover the skin."""
    i = f.p.i
    if i not in mend_marks.SHAPE:
        return rgb, skin, depth
    patches = []
    v = (shape(f, tri, f.v, patches) - f.nose)*1000.
    size = len(rgb)
    veil = np.zeros(len(v))
    for ids, _, rest in patches:
        if rest['fill'] == 'skin' and np.median(v[ids, 1]) < 55.:
            veil[ids] = 1.
    extra = mend_marks.VEIL.get(i, [])
    if not veil.any() and not extra:
        return rgb, skin, depth
    row, col = np.mgrid[:size, :size]
    q = np.stack(((col+.5)/size*110.-55., depth*1000., 55.-(row+.5)/size*110.), -1)
    near = np.zeros(size*size, bool)
    if veil.any():
        near |= cKDTree(v[veil > 0.]).query(q.reshape(-1, 3), distance_upper_bound=6.)[0] < 2.3
    for path in extra:
        flat = np.asarray(path, float)*[1., 0., 1., 1.]
        near |= swept(q.reshape(-1, 3)*[1., 0., 1.], flat) < 0.
    hole = distance_transform_edt(~near.reshape(size, size)) < 11.
    cover = gaussian_filter((distance_transform_edt(hole) > 5.).astype('f'), 2.4)
    fill = np.zeros_like(rgb)
    done = np.zeros((size, size))
    # Hairs next to the gap must not smear into the skin that fills it.
    # Compare with the skin nearby, since one cheek is often painted in shade.
    level = rgb.mean(-1)
    bare = (~hole & (skin > .8)).astype('f')
    usual = gaussian_filter(level*bare, 34.) / np.maximum(1.e-3, gaussian_filter(bare, 34.))
    warm = rgb[..., 0] - rgb[..., 2]
    blush = gaussian_filter(warm*bare, 34.) / np.maximum(1.e-3, gaussian_filter(bare, 34.))
    keep = ~hole & (level > .74*usual) & (skin > .45)
    if any(rest.get('warm') for *_, rest in patches):
        # Shaded skin stays as red for its level, grey hair does not.
        keep = ~hole & (skin > .3) & (level > .45*usual) & (warm*usual > .8*blush*level)
    keep = keep.astype('f')
    # Wider and wider averages reach across the gap, nearest ones first.
    for sigma in (3., 6., 12., 24., 48., 96.):
        w = gaussian_filter(keep, sigma)
        value = np.dstack([gaussian_filter(rgb[..., k]*keep, sigma) for k in range(3)])
        trust = np.clip(w/.12, 0., 1.)*(1.-done)
        fill += trust[..., None]*value/np.maximum(w, 1.e-6)[..., None]
        done += trust
    fill /= np.maximum(done, 1.e-6)[..., None]
    fill = np.dstack([gaussian_filter(np.where(hole, fill[..., k], rgb[..., k]), 3.) for k in range(3)])
    # Borrow pores from the skin beside it.
    pores = rgb - np.dstack([gaussian_filter(rgb[..., k], 4.) for k in range(3)])
    side = 72 if q[hole][:, 0].mean() < 0. else -72
    fill += np.roll(pores*keep[..., None], side, axis=1).clip(-4., 4.)
    for path in mend_marks.MIRROR.get(i, []):
        # The other brow, as a tint over the filled skin.
        tone = np.dstack([gaussian_filter(rgb[..., k]*keep, 40.) for k in range(3)])
        tone /= np.maximum(gaussian_filter(keep, 40.), 1.e-3)[..., None]
        tint = (rgb/np.maximum(tone, 1.))[:, ::-1].clip(0., 1.)
        flat = np.asarray(path, float)*[1., 0., 1., 1.]
        band = step(0., -1.2, swept(q.reshape(-1, 3)*[1., 0., 1.], flat)).reshape(size, size)
        fill *= 1. + band[..., None]*(tint-1.)
    cover = cover[..., None]
    rgb = (rgb + (fill-rgb)*cover).astype('f')
    return rgb, np.maximum(skin, cover[..., 0]).astype('f'), depth


def record(f, data):
    """Save the repaired vertices for Blender, which has no SciPy."""
    import cornea
    import faceform
    import refine_form
    before = cornea.refine(f, data['e'])
    before = faceform.refine(f, data['e'], before)
    before = refine_form.ridges(f, data['tri'], before)
    np.savez(WORK / f'mend_{f.p.i:02d}.npz', before=before, after=shape(f, data['tri'], before))


def retouch(f, hands, base):
    """Repaint the body maps on the repaired surface.

    Returns per-vertex cover for the parts the portrait must not repaint.
    """
    i = f.p.i
    data = np.load(WORK / f'fit_{i:02d}.npz')
    record(f, data)
    jobs = mend_marks.PAINT.get(i, [])
    if i not in mend_marks.SHAPE and not jobs and i not in upsweep.NAPE and i not in topknot.KNOTS:
        return None
    patches = []
    moved = shape(f, data['tri'], f.v, patches)
    keep = hands['original']
    v = hands['v'].copy()
    v[:len(keep)] += moved[keep] - f.v[keep]
    v = (v - f.nose)*1000.
    tri, uv = hands['tri'], hands['uv']
    if i == 23:
        headwrap.even(v, tri, uv, base)
    corner = np.zeros(len(v), int)
    corner[tri.ravel()] = np.arange(tri.size)
    where = uv.reshape(-1, 2)[corner]

    def uv_at(tag):
        image = base[tag]
        size = len(image)
        x = (where[:, 0]*size - .5).round().astype(int).clip(0, size-1)
        y = ((1.-where[:, 1])*size - .5).round().astype(int).clip(0, size-1)
        total = 0.
        for dx in (-3, 0, 3):
            for dy in (-3, 0, 3):
                total = total + image[(y+dy).clip(0, size-1), (x+dx).clip(0, size-1), :3].astype(float)
        return total / 9.

    web = links(data['tri'], len(f.v))
    degree = np.maximum(1., np.asarray(web.sum(1)).ravel())
    brushes = []
    for n, (ids, path, rest) in enumerate(patches):
        cover = np.zeros(len(f.v))
        cover[ids] = 1.
        # Feather over the first ring, then hold the patch itself at full.
        cover = np.maximum(cover, .7*(web @ cover) / degree)
        cover = np.r_[cover[keep], np.zeros(len(v)-len(keep))]
        brushes.append(Brush(i, 90+n, v, base, uv_at, rest['fill'], path, rest, cover))
    for n, (kind, path, *rest) in enumerate(jobs):
        brushes.append(Brush(i, n, v, base, uv_at, kind, path, rest[0] if rest else {}))
    if i in upsweep.NAPE:
        rgb = uv_at('D')
        level = rgb.mean(1)
        x, y, z = v.T
        # Neck skin just under the hair, away from collar and ears.
        clean = (y > 70.) & (abs(x) < 56.) & (z < upsweep.line(i, x)-2.) & (z > -60.)
        clean &= (rgb[:, 0] > 1.22*rgb[:, 1]) & (rgb[:, 0]-rgb[:, 2] > 24.) & (level > 52.)
        tone = _around(v[clean], rgb[clean], level[clean]) if clean.sum() > 9 else None
        upsweep.retouch(i, v, tri, uv, base, tone or (lambda q: np.full((len(q), 3), 96.)))
    protect = np.zeros(len(v))
    for brush in brushes:
        own = brush.opts.get('face', 0. if brush.kind == 'skin' else 1.)
        protect = np.maximum(protect, brush.mask*own)
        # A mask can be narrower than a triangle, so allow for its size.
        near = (brush.mask[tri] > 0.).any(1)
        if brush.patch is None:
            near |= swept(v[tri].mean(1), brush.path) < 3.
        faces, chart = tri[near], uv[near]
        for size in {len(im) for im in base.values()}:
            for j, r, c, w in raster(chart*[size, -size] + [-.5, size-.5], size):
                q = np.einsum('ijk,ij->ik', v[faces[j]], w)
                alpha = ((brush.patch[faces[j]]*w).sum(1) if brush.patch is not None else brush.cover(q))
                on = alpha > .004
                r, c, q, alpha = r[on], c[on], q[on], alpha[on]
                for tag, image in base.items():
                    if len(image) == size:
                        old = image[r, c, :3].astype(float)
                        image[r, c, :3] = np.rint(brush.blend(tag, old, q, alpha)).clip(0, 255)
        if brush.kind == 'near' and i in topknot.KNOTS:
            topknot.retouch(i, v, tri, uv, base, brush.patch)
    return protect


def gutters(uv, base, reach=10.):
    """Carry chart edges into the empty texels, over any old colour there.

    Reduced meshes and distant mips read a little outside each chart.
    """
    for size in {len(im) for im in base.values()}:
        empty = np.ones((size, size), bool)
        for _, r, c, _ in raster(uv*[size, -size] + [-.5, size-.5], size):
            empty[r, c] = False
        far, (row, col) = distance_transform_edt(empty, return_indices=True)
        r, c = np.nonzero(empty & (far < reach*size/4096. + 1.))
        for image in base.values():
            if len(image) == size:
                image[r, c] = image[row[r, c], col[r, c]]
