"""Cut lids and lips into a closed head without moving the likeness.

`Skin` holds the body as plain arrays. `refine` splits the coarse face
triangles on their own curved surface. `open_loop` replaces the skin around a
lid or lip line with clean rings. Every new point keeps the place, texture
coordinates and weights it had on the old surface when seen from the front.
"""
import numpy as np

import face_chart as fc
from face_chart import step


class Skin:
    def __init__(self, v, tri, uv, mat, weights):
        self.v, self.tri, self.uv, self.mat, self.w = v, tri, uv, mat, weights
        self.kin = np.zeros((0, 4))     # points added on an edge of a ring: number, both ends, share of the second

    def normals(self):
        a, b, c = self.v[self.tri].transpose(1, 0, 2)
        n = np.cross(b - a, c - a)
        out = np.zeros_like(self.v)
        for k in range(3):
            for ax in range(3):
                out[:, ax] += np.bincount(self.tri[:, k], n[:, ax], len(self.v))
        return out/np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-15)

    def add(self, v, weights):
        first = len(self.v)
        self.v = np.vstack((self.v, v))
        self.w = np.vstack((self.w, weights))
        return np.arange(first, first + len(v))

    def replace(self, drop, tri, uv, mat):
        keep = ~drop
        self.tri = np.vstack((self.tri[keep], tri))
        self.uv = np.concatenate((self.uv[keep], uv))
        self.mat = np.concatenate((self.mat[keep], mat))

    def compact(self):
        """Drop unused vertices. Returns the new index of each old vertex, or -1."""
        used = np.zeros(len(self.v), bool)
        used[self.tri] = True
        ids = np.where(used, np.cumsum(used) - 1, -1)
        self.v, self.w, self.tri = self.v[used], self.w[used], ids[self.tri]
        self.kin[:, :3] = ids[self.kin[:, :3].astype(int)]
        return ids


def refine(skin, picked, bulge=.6):
    """Split each picked triangle in four and lift the new points onto the smooth surface."""
    edges = np.stack((skin.tri, np.roll(skin.tri, -1, 1)), -1)          # corner k to k+1
    key = np.sort(edges, -1).reshape(-1, 2)
    pairs, ids = np.unique(key, axis=0, return_inverse=True)
    ids = ids.reshape(-1, 3)
    marked = np.zeros(len(pairs), bool)
    marked[ids[picked]] = True
    a, b = pairs[marked].T
    n = skin.normals()
    mid = (skin.v[a] + skin.v[b])*.5
    lift = sum(((skin.v[k] - mid)*n[k]).sum(1, keepdims=True)*n[k] for k in (a, b))*.5*bulge
    length = np.linalg.norm(skin.v[a] - skin.v[b], axis=1)
    lift *= (step(.1, .6, (n[a]*n[b]).sum(1))*np.minimum(1., .12*length/np.maximum(np.linalg.norm(lift, axis=1), 1e-12)))[:, None]
    place = np.full(len(pairs), -1)
    place[marked] = skin.add(mid + lift, (skin.w[a] + skin.w[b])*.5)
    m, hit = place[ids], marked[ids]
    rows, corners = divide(hit)
    corner = np.concatenate((skin.tri, m), 1)                           # 0 1 2 then the middles 3 4 5
    coords = np.concatenate((skin.uv, (skin.uv + np.roll(skin.uv, -1, 1))*.5), 1)
    skin.replace(hit.any(1), np.take_along_axis(corner[rows], corners, 1),
                 np.take_along_axis(coords[rows], corners[..., None], 1), skin.mat[rows])


def shorten(head, skin, places, limit):
    """Split long triangles beside the coming cuts, so that a cut does not tear a hole far beyond them.

    `places` are loops of chart points and `limit` the longest edge in units. The surface stays the same.
    """
    boxes = [(*(p.min(0) - 14.), *(p.max(0) + 14.)) for p in places]
    for _ in range(5):
        q = head.to_chart(skin.v)[skin.tri]
        low, high = q.min(1), q.max(1)
        near = np.zeros(len(q), bool)
        for x0, y0, x1, y1 in boxes:
            near |= (high[:, 0] > x0) & (low[:, 0] < x1) & (high[:, 1] > y0) & (low[:, 1] < y1) & (low[:, 2] < 90.)
        long = np.linalg.norm(q - np.roll(q, -1, 1), axis=2).max(1) > limit
        if not (near & long).any():
            break
        refine(skin, np.flatnonzero(near & long), 0.)


def divide(hit):
    """Cut triangles whose edges k to k+1 got a new point, 3 + k. Returns the old rows and the corners of the parts."""
    count = hit.sum(1)
    rows, out = [], []

    def emit(ids, *faces):
        for f in faces:
            rows.append(ids)
            out.append(np.broadcast_to(np.asarray(f), (len(ids), 3)))

    emit(np.flatnonzero(count == 3), (0, 3, 5), (3, 1, 4), (5, 4, 2), (3, 4, 5))
    one = np.flatnonzero(count == 1)
    k = hit[one].argmax(1)
    emit(one, np.stack((k, k + 3, (k + 2) % 3), 1), np.stack((k + 3, (k + 1) % 3, (k + 2) % 3), 1))
    two = np.flatnonzero(count == 2)
    k = (~hit[two]).argmax(1)                                           # the whole edge runs k to k+1
    p, q, r = k, (k + 1) % 3, (k + 2) % 3
    emit(two, np.stack((p, q, q + 3), 1), np.stack((p, q + 3, r + 3), 1), np.stack((r + 3, q + 3, r), 1))
    return np.concatenate(rows), np.vstack(out)


def seal(head, skin, spot):
    """Replace a narrow tunnel with two independent patches, e.g. at 02's jaw.

    Select the throat in 3D so a nearby lock or cord stays intact. Each rim
    keeps its winding, material and UV wedges. The two centres have separate
    normals and weights, even if a face shape pulls on one side only.
    """
    x, y, radius = spot['at']
    q = fc.turned(head.to_chart(skin.v), spot.get('turn', 0.))
    inside = np.linalg.norm(q - (x, y, spot['seal']), axis=1) < radius
    drop = inside[skin.tri].any(1)
    cut = np.flatnonzero(drop)
    rims = outline(skin.tri[cut])
    if len(rims) != 2 or len(np.unique(np.concatenate(rims))) != sum(map(len, rims)):
        raise ValueError('Expected two disjoint rims on the tunnel through the skin')
    edges = {(a, b): (j, k) for j in cut for k, (a, b) in enumerate(zip(skin.tri[j], np.roll(skin.tri[j], -1)))}
    tris, paint, slots = [], [], []
    for rim in rims:
        centre = skin.v[rim].mean(0)
        around = skin.v[rim] - centre
        faces = np.cross(around, np.roll(around, -1, 0))
        if np.any(faces @ faces.sum(0) <= 0.):
            raise ValueError('The rim would fold across its centre')
        top = skin.add(centre[None], skin.w[rim].mean(0, keepdims=True))[0]
        for a, b in zip(rim, np.roll(rim, -1)):
            j, k = edges[a, b]
            tris.append((a, b, top))
            paint.append(np.roll(skin.uv[j], -k, axis=0))
            slots.append(skin.mat[j])
    skin.replace(drop, np.asarray(tris), np.asarray(paint), np.asarray(slots))


def mend(head, skin, spots):
    """Close pits and smooth splinters. Each spot is a place on the chart, seen from its own angle.

    `purse` draws the rim of a pit or a tunnel to one point on the skin around it. Otherwise
    the vertices of the spot are smoothed for a number of `steps`. With `level` they only move along
    the line of sight, so that the paint keeps its place.
    """
    for spot in spots:
        if 'seal' in spot:
            seal(head, skin, spot)
    edges = np.unique(np.sort(np.stack((skin.tri, np.roll(skin.tri, -1, 1)), -1).reshape(-1, 2), 1), axis=0)
    a, b = np.vstack((edges, edges[:, ::-1])).T
    count = np.maximum(np.bincount(a, minlength=len(skin.v)), 1)[:, None]
    lead = np.arange(len(skin.v))
    for spot in spots:
        if 'seal' in spot:
            continue
        turn = spot.get('turn', 0.)
        q = fc.turned(head.to_chart(skin.v), turn)
        x, y, radius = spot['at']
        gap = np.linalg.norm(q[:, :2] - (x, y), axis=1)
        near = gap < radius
        near &= q[:, 2] < q[near, 2].min() + spot.get('depth', 2.*radius)
        if spot.get('purse'):
            ring = np.unique(b[near[a] & ~near[b]])
            ring = ring[q[ring, 2] < np.median(q[ring, 2]) + radius]
            q[near] = x, y, np.median(q[ring, 2])
            skin.v[near] = head.to_world(fc.turned(q[near], -turn))
            lead[near] = np.flatnonzero(near)[0]
            continue
        soft, pick = skin.v.copy(), near[a]
        for _ in range(spot.get('steps', 6)):
            mean = np.stack([np.bincount(a[pick], soft[b[pick], k], len(q)) for k in range(3)], 1)/count
            soft[near] = mean[near]
        move = (soft - skin.v)[near]
        if spot.get('level'):
            sight = np.subtract(*head.to_world(fc.turned(np.array(((0., 0., 1.), (0., 0., 0.))), -turn)))
            sight /= np.linalg.norm(sight)
            move = np.outer(move@sight, sight)
        skin.v[near] += move*step(1., .6, gap[near]/radius)[:, None]
    # A closed pit becomes one vertex. Its walls vanish, and so do faces that now lie back to back.
    tri = lead[skin.tri]
    keep = (tri != np.roll(tri, 1, 1)).all(1)
    _, twin, number = np.unique(np.sort(tri, 1), axis=0, return_inverse=True, return_counts=True)
    keep &= number[twin.reshape(-1)] == 1
    skin.tri, skin.uv, skin.mat = tri[keep], skin.uv[keep], skin.mat[keep]


class Front:
    """The skin as the chart sees it: one depth, one triangle and one texture point per place."""
    def __init__(self, head, skin, box, size=8, reach=150.):
        """`box` is x0, y0, x1, y1 in units and `size` the samples per unit."""
        # Keep the arrays of this moment. A later cut replaces them on the skin.
        self.tri, self.uv, self.mat, self.w = skin.tri, skin.uv, skin.mat, skin.w
        self.size, self.box = size, box
        self.q = head.to_chart(skin.v)
        x0, y0, x1, y1 = box
        pts = self.q[skin.tri]
        keep = np.flatnonzero((pts[..., 0].max(1) > x0) & (pts[..., 0].min(1) < x1) & (pts[..., 1].max(1) > y0)
                              & (pts[..., 1].min(1) < y1) & (pts[..., 2].mean(1) < reach))
        shape = int((y1 - y0)*size), int((x1 - x0)*size)
        self.depth, self.owner = np.full(shape, 1e9), np.full(shape, -1)
        self.cover = []                                                 # every layer, for removal
        local = (pts[keep][..., :2] - [x0, y0])*size - .5
        for j, r, c, w in fc.raster(local, shape):
            d = (pts[keep[j], :, 2]*w).sum(1)
            np.minimum.at(self.depth, (r, c), d)
            win = d <= self.depth[r, c] + 1e-9
            self.owner[r[win], c[win]] = keep[j[win]]
            self.cover.append((keep[j], r, c, d))
        n = skin.normals()
        self.n = np.stack((n[:, 0], -n[:, 2], n[:, 1]), 1)
        self.island = islands(skin, keep)
        self.shown = np.unique(self.owner[self.owner >= 0])
        self.places = {}

    def locate(self, xy):
        """Triangle and weights under each point, the best of the nine nearest samples."""
        xy = np.asarray(xy, 'd')
        at = (xy - self.box[:2])*self.size - .5
        c, r = np.rint(at[:, 0]).astype(int), np.rint(at[:, 1]).astype(int)
        h, w = self.owner.shape
        best, tri, bary = np.full(len(xy), -1e9), np.full(len(xy), -1), np.zeros((len(xy), 3))
        for dr, dc in sorted(((a, b) for a in (-1, 0, 1) for b in (-1, 0, 1)), key=lambda s: abs(s[0]) + abs(s[1])):
            t = self.owner[(r + dr).clip(0, h-1), (c + dc).clip(0, w-1)]
            weight = self.weights(t, xy)
            score = np.where(t >= 0, weight.min(1), -1e8)
            win = score > best + 1e-6
            best[win], tri[win], bary[win] = score[win], t[win], weight[win]
        if (tri < 0).any():
            raise ValueError('A new point lies off the face')
        return tri, bary

    def weights(self, t, xy):
        a, b, c = self.q[self.tri[t]][..., :2].transpose(1, 0, 2)
        u, v, p = b - a, c - a, xy - a
        det = u[:, 0]*v[:, 1] - u[:, 1]*v[:, 0]
        det = np.where(abs(det) < 1e-9, 1e-9, det)
        s, k = (p[:, 0]*v[:, 1] - p[:, 1]*v[:, 0])/det, (p[:, 1]*u[:, 0] - p[:, 0]*u[:, 1])/det
        return np.stack((1. - s - k, s, k), 1)

    def surface(self, xy, bulge=.6):
        """Depth on the curved surface that the old shading normals describe, and the weights."""
        t, bary = self.locate(xy)
        inside = bary.clip(0., 1.)
        inside /= inside.sum(1, keepdims=True)
        ids = self.tri[t]
        q, n = self.q[ids], self.n[ids]
        flat = (q[..., 2]*inside).sum(1)
        lean = np.minimum(n[..., 2], -.35)
        plane = q[..., 2] - ((xy[:, None] - q[..., :2])*n[..., :2]).sum(-1)/lean
        curved = (plane*inside).sum(1)
        return flat + bulge*(curved - flat).clip(-1.2, 1.2), (self.w[ids]*inside[..., None]).sum(1)

    def texture(self, xy, faces):
        """Texture coordinates of new faces, each kept on one island of the atlas."""
        home, _ = self.locate(xy[faces].mean(1))
        own, own_w = self.locate(xy)
        out = np.empty((len(faces), 3, 2))
        for k in range(3):
            t, w = own[faces[:, k]].copy(), own_w[faces[:, k]].copy()
            for f in np.flatnonzero(self.island[t] != self.island[home]):
                t[f], w[f] = self.nearest(self.island[home[f]], xy[faces[f, k]])
            w = w.clip(0., 1.)
            out[:, k] = (self.uv[t]*(w/w.sum(1, keepdims=True))[..., None]).sum(1)
        return widen(out), self.mat[home]

    def seams(self):
        """Vertices and edges where two visible triangles meet on different islands."""
        tri = self.tri[self.shown]
        edges = np.sort(np.stack((tri, np.roll(tri, -1, 1)), -1).reshape(-1, 2), 1)
        home = np.repeat(self.island[self.shown], 3)
        pairs, ids = np.unique(edges, axis=0, return_inverse=True)
        low, high = np.full(len(pairs), len(self.tri)), np.full(len(pairs), -1)
        np.minimum.at(low, ids.ravel(), home)
        np.maximum.at(high, ids.ravel(), home)
        pairs = pairs[low < high]
        return np.unique(pairs).tolist(), pairs

    def slip(self, xy, faces, uv):
        """How far the texture at the middle of each new edge lies from its old place, in chart units."""
        pairs = np.sort(np.stack((faces, np.roll(faces, -1, 1)), -1).reshape(-1, 2), 1)
        pairs, first = np.unique(pairs, axis=0, return_index=True)
        middle = xy[pairs].mean(1)
        t, w = self.locate(middle)
        w = w.clip(0., 1.)
        there = (self.uv[t]*(w/w.sum(1, keepdims=True))[..., None]).sum(1)
        here = ((uv + np.roll(uv, -1, 1))*.5).reshape(-1, 2)[first]
        own, _ = self.locate(xy[faces].mean(1))
        same = self.island[t] == self.island[own[first//3]]
        return middle, np.where(same, np.linalg.norm(there - here, axis=1)/self.density(), 0.)

    def density(self):
        """Texture coordinates per chart unit, from the areas of the old triangles."""
        cross = lambda p: abs((p[:, 1, 0]-p[:, 0, 0])*(p[:, 2, 1]-p[:, 0, 1]) - (p[:, 1, 1]-p[:, 0, 1])*(p[:, 2, 0]-p[:, 0, 0]))
        flat = np.maximum(cross(self.q[self.tri[self.shown]][..., :2]), 1e-6)
        return np.median(np.sqrt(cross(self.uv[self.shown])/flat))

    def drift(self, a, b):
        """How far the texture halfway between two points of one island lies from the mean of theirs, in chart units."""
        def at(xy):
            t, w = self.locate(xy)
            w = w.clip(0., 1.)
            return (self.uv[t]*(w/w.sum(1, keepdims=True))[..., None]).sum(1)
        return np.linalg.norm(at((a + b)*.5) - (at(a) + at(b))*.5, axis=1)/self.density()

    def split(self, xy, faces, rounds=8, clear=.2):
        """Cut new faces where the texture under them jumps or bends, so that each part lies on one island of the atlas.

        Edges with a single face stay whole, because the skin around them is not cut. Returns for every new
        point the two old points and the share of the second, and the faces.
        """
        born = []
        for _ in range(rounds):
            edges = np.stack((faces, np.roll(faces, -1, 1)), -1)
            pairs, ids, count = np.unique(np.sort(edges, -1).reshape(-1, 2), axis=0, return_inverse=True, return_counts=True)
            a, b = xy[pairs].transpose(1, 0, 2)
            length = np.linalg.norm(b - a, axis=1)
            steps = np.linspace(0., 1., 13)
            home = np.stack([self.island[self.locate(a + (b - a)*t)[0]] for t in steps], 1)
            at = np.full(len(pairs), -1.)
            for k in range(len(steps) - 1):
                todo = np.flatnonzero((home[:, k] != home[:, k + 1]) & (at < 0.))
                low, high = np.full(len(todo), steps[k]), np.full(len(todo), steps[k + 1])
                for _ in range(7):
                    mid = (low + high)*.5
                    same = self.island[self.locate(a[todo] + (b - a)[todo]*mid[:, None])[0]] == home[todo, k]
                    low, high = np.where(same, mid, low), np.where(same, high, mid)
                t = (low + high)*.5
                inner = np.minimum(t, 1. - t)*length[todo] > clear
                at[todo[inner]] = t[inner]
            whole = np.flatnonzero((home == home[:, :1]).all(1) & (length > 2.*clear))
            at[whole[self.drift(a[whole], b[whole]) > SLIP]] = .5
            cut = (at > 0.) & (count == 2)
            if not cut.any():
                break
            place = np.full(len(pairs), -1)
            place[cut] = np.arange(cut.sum()) + len(xy)
            born.append(np.column_stack((pairs[cut], at[cut])))
            xy = np.vstack((xy, (a + (b - a)*at[:, None])[cut]))
            new = place[ids].reshape(-1, 3)
            rows, corners = divide(new >= 0)
            corner = np.concatenate((faces, new), 1)
            faces = np.vstack((faces[(new < 0).all(1)], np.take_along_axis(corner[rows], corners, 1)))
        return xy, faces, np.vstack(born) if born else np.zeros((0, 3))

    def nearest(self, island, point):
        """Closest place where the chart really shows an island. A triangle at a fold can be half hidden."""
        if island not in self.places:
            r, c = np.nonzero((self.owner >= 0) & (self.island[self.owner] == island))
            self.places[island] = np.stack((c + .5, r + .5), 1)/self.size + self.box[:2], self.owner[r, c]
        at, owner = self.places[island]
        k = ((at - point)**2).sum(1).argmin()
        return owner[k], self.weights(owner[k:k + 1], at[k:k + 1])[0]


def widen(uv):
    """A sliver along a seam can end up with all corners on one line or point of the atlas. Give it a trace of width."""
    side, other = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
    thin = np.flatnonzero(abs(side[:, 0]*other[:, 1] - side[:, 1]*other[:, 0]) < 1e-10)
    edges = np.stack((side, other, other - side), 1)[thin]
    way = edges[np.arange(len(thin)), np.linalg.norm(edges, axis=2).argmax(1)]
    length = np.linalg.norm(way, axis=1, keepdims=True)
    aside = np.where(length > 1e-5, np.stack((-way[:, 1], way[:, 0]), 1)/np.maximum(length, 1e-9), (0., 1.))
    # The corner off the longest edge moves. On a single point two corners move.
    middle = np.array((2, 1, 0))[np.linalg.norm(edges, axis=2).argmax(1)]
    uv[thin, middle] += aside*1e-4
    point = thin[length[:, 0] <= 1e-5]
    uv[point] = uv[point].mean(1, keepdims=True) + np.array(((0., 0.), (1e-4, 0.), (0., 1e-4)))
    return uv


class Relief:
    """Depth of the skin in front of the mouth, small enough to keep after the cut."""
    def __init__(self, front, overhang=60.):
        """A moustache can hang free. The cheek behind it, up to `overhang` further back, counts instead."""
        self.box, self.size = np.array(front.box[:2]), front.size
        a, b, c = front.q[front.tri][..., :2].transpose(1, 0, 2)
        facing = (b[:, 0]-a[:, 0])*(c[:, 1]-a[:, 1]) - (b[:, 1]-a[:, 1])*(c[:, 0]-a[:, 0]) < 0.
        self.depth = np.full(front.depth.shape, -1e9)
        for j, r, c, d in front.cover:
            pick = facing[j] & (d < front.depth[r, c] + overhang)
            np.maximum.at(self.depth, (r[pick], c[pick]), d[pick])

    def deepest(self, xy, reach=1.5):
        """The skin that lies furthest back close to each point, so no edge between two points cuts through."""
        at = np.rint((xy - self.box)*self.size - .5).astype(int)
        h, w = self.depth.shape
        out = np.full(len(xy), -1e9)
        for dy in (-reach, 0., reach):
            for dx in (-reach, 0., reach):
                c, r = (at + np.rint((dx*self.size, dy*self.size)).astype(int)).T
                seen = (r >= 0) & (r < h) & (c >= 0) & (c < w)
                out[seen] = np.maximum(out[seen], self.depth[r[seen], c[seen]])
        return out


def islands(skin, ids):
    """Label triangles that share an edge with the same texture coordinates."""
    label = np.full(len(skin.tri), -1)
    key = np.column_stack((skin.tri[ids].ravel(), np.rint(skin.uv[ids].reshape(-1, 2)*1e5)))
    corner = np.unique(key, axis=0, return_inverse=True)[1].reshape(-1, 3)
    mark = np.arange(corner.max() + 1)
    while True:
        low = mark[corner].min(1)
        new = mark.copy()
        for k in range(3):
            np.minimum.at(new, corner[:, k], low)
        new = new[new]
        if (new == mark).all():
            break
        mark = new
    label[ids] = mark[corner[:, 0]]
    return label


def inside(poly, xy):
    x, y = np.asarray(xy).T
    out = np.zeros(len(x), bool)
    for (ax, ay), (bx, by) in zip(poly, np.roll(poly, -1, 0)):
        if ay != by:
            out ^= ((ay > y) != (by > y)) & (x < (bx - ax)*(y - ay)/(by - ay) + ax)
    return out


def distance(poly, xy, closed=True):
    """Distance from points to a polyline."""
    a = poly if closed else poly[:-1]
    b = np.roll(poly, -1, 0) if closed else poly[1:]
    best = np.full(len(xy), 1e9)
    for p, q in zip(a, b):
        d = q - p
        t = (((xy - p)@d)/max(d@d, 1e-12)).clip(0., 1.)
        best = np.minimum(best, np.linalg.norm(xy - p - t[:, None]*d, axis=1))
    return best


def outline(tri):
    """Boundary loops of a set of triangles, in their winding order."""
    edges = np.stack((tri, np.roll(tri, -1, 1)), -1).reshape(-1, 2)
    count = {}
    for a, b in edges:
        count[min(a, b), max(a, b)] = count.get((min(a, b), max(a, b)), 0) + 1
    follow = {}
    for a, b in edges:
        if count[min(a, b), max(a, b)] == 1:
            follow.setdefault(a, []).append(b)
    loops = []
    while follow:
        start = at = next(iter(follow))
        loop = []
        while at in follow:
            loop.append(at)
            onward = follow[at].pop()
            if not follow[at]:
                del follow[at]
            at = onward
            if at == start:
                break
        loops.append(np.array(loop))
    return loops


def crossings(poly, other=None):
    """Corners of a closed polygon whose edges meet another of its edges, or those of a second polygon."""
    a, b = poly, np.roll(poly, -1, 0)
    c, d = (a, b) if other is None else (other, np.roll(other, -1, 0))
    side = lambda p, q, r: (q[..., 0]-p[..., 0])*(r[..., 1]-p[..., 1]) - (q[..., 1]-p[..., 1])*(r[..., 0]-p[..., 0])
    A, B, C, D = a[:, None], b[:, None], c[None], d[None]
    hit = (side(A, B, C)*side(A, B, D) <= 0) & (side(C, D, A)*side(C, D, B) <= 0)
    n = len(poly)
    if other is None:
        k = np.arange(n)
        for shift in (-1, 0, 1):
            hit[k, (k + shift) % n] = False
    rows = np.flatnonzero(hit.any(1))
    return np.unique(np.concatenate((rows, (rows + 1) % n)))


def _meets(segment, poly):
    """Whether a segment crosses a closed polygon or touches it anywhere but at a shared corner."""
    a, b = segment
    c, d = poly, np.roll(poly, -1, 0)
    side = lambda p, q, r: (q[..., 0]-p[..., 0])*(r[..., 1]-p[..., 1]) - (q[..., 1]-p[..., 1])*(r[..., 0]-p[..., 0])
    hit = (side(a, b, c)*side(a, b, d) <= 0) & (side(c, d, a)*side(c, d, b) <= 0)
    shared = [(c == p).all(1) | (d == p).all(1) for p in (a, b)]
    return bool((hit & ~shared[0] & ~shared[1]).any())


def _clear(skin, front, poly, level, window):
    """Pick every layer of skin that lies inside the polygon near the given depth."""
    drop = np.zeros(len(skin.tri), bool)
    x0, y0 = front.box[:2]
    grid = np.stack(np.meshgrid(*((np.arange(n) + .5)/front.size for n in front.owner.shape[::-1])), -1) + [x0, y0]
    within = inside(poly, grid.reshape(-1, 2)).reshape(front.owner.shape)
    for j, r, c, d in front.cover:
        drop[j[within[r, c] & (d > level + window[0]) & (d < level + window[1])]] = True
    # Take in small pieces that the cut would leave hanging and close single bites.
    for _ in range(4):
        edges = np.sort(np.stack((skin.tri, np.roll(skin.tri, -1, 1)), -1), -1)
        key = edges[..., 0]*len(skin.v) + edges[..., 1]
        held = np.isin(key, key[drop]) & ~drop[:, None]
        more = held.sum(1) >= 2
        if not more.any():
            break
        drop |= more
    return drop


SLIP = 1.2                                      # texture drift a new face may have, in chart units


def _span(points, n, m, seams):
    """Triangles between a rim of n points and the ring of m points that follow it, through the points after both."""
    from mathutils.geometry import delaunay_2d_cdt
    loop = lambda first, size: [(first + k, first + (k+1) % size) for k in range(size)]
    out, _, faces, origin, _, _ = delaunay_2d_cdt([tuple(p) for p in points], loop(0, n) + loop(n, m) + seams, [], 0, 1e-7)
    if len(out) != len(points) or any(len(o) != 1 for o in origin):
        raise ValueError(f'The rim of the cut crosses itself: {len(out)} points from {len(points)}')
    faces = np.array([o[0] for o in origin])[np.array(faces)]
    middle = points[faces].mean(1)
    faces = faces[inside(points[:n], middle) & ~inside(points[n:n + m], middle)]
    # Chart coordinates run right and down, so front faces turn clockwise there.
    a, b, c = points[faces].transpose(1, 0, 2)
    turn = (b[:, 0]-a[:, 0])*(c[:, 1]-a[:, 1]) - (b[:, 1]-a[:, 1])*(c[:, 0]-a[:, 0])
    faces[turn > 0] = faces[turn > 0][:, ::-1]
    return faces


def open_loop(head, skin, rings, depth, box, window=(-14., 26.), level=None, pitch=3.4, clear=1.6, form=None):
    """Swap the skin around a slit for rings and stitch it to the old surface.

    rings: (rows, count, 2) chart points from the rim of the opening outwards.
    form: optional fitted positions on the same chart. The paint and weights still
    come from rings. The last row must stay fixed where it joins the old skin.
    depth(front, rings, base) returns the depth of every ring point.
    Returns the vertex numbers of the rings.
    """
    front = Front(head, skin, box)
    rows, count = rings.shape[:2]
    flat = rings.reshape(-1, 2)
    # The outermost ring meets the old flat triangles, so it takes no curvature of its own.
    bulge = np.repeat(np.where(np.arange(rows) < rows - 1, .6, .15), count)
    base, weights = front.surface(flat, bulge)
    outer = rings[-1]
    if level is None:
        level = np.median(base.reshape(rows, count)[-1])
    middle = outer.mean(0)
    grown = middle + (outer - middle)*(1. + clear/np.linalg.norm(outer - middle, axis=1, keepdims=True))
    drop = _clear(skin, front, grown, level, window)
    for _ in range(9):
        loops = sorted(outline(skin.tri[drop]), key=len, reverse=True)
        rim = loops[0]
        edge = front.q[rim, :2]
        knots = np.unique(np.concatenate((crossings(edge), crossings(edge, outer), np.flatnonzero(inside(outer, edge)))))
        if not len(knots) and len(loops) == 1:
            break
        # A fold or a narrow neck. Take in the triangles around it.
        spots = np.concatenate([rim[knots], *loops[1:]]).astype(int)
        drop |= np.isin(skin.tri, spots).any(1)
    else:
        raise ValueError(f'No clean rim: {len(loops)} loops, {len(knots)} crossings')
    low, high = edge.min(0), edge.max(0)
    fill = np.stack(np.meshgrid(np.arange(low[0], high[0], pitch), np.arange(low[1], high[1], pitch*.866)), -1)
    fill[1::2, :, 0] += pitch*.5
    fill = fill.reshape(-1, 2)
    fill = fill[inside(edge, fill) & ~inside(outer, fill)]
    fill = fill[(distance(edge, fill) > pitch*.62) & (distance(outer, fill) > pitch*.62)]
    # Texture seams of the old skin stay edges, so that every new face belongs to one island of the atlas.
    knots, seams = front.seams()
    known = {v: k for k, v in enumerate(rim.tolist())}
    free = [v for v in knots if v not in known]
    at = front.q[free, :2].reshape(-1, 2)
    keep = inside(edge, at) & ~inside(outer, at) & (distance(edge, at) > .25) & (distance(outer, at) > .25)
    if len(at):
        fill = fill[np.linalg.norm(fill[:, None] - at[None], axis=2).min(1) > .8]
    known.update({v: k for k, v in enumerate(np.asarray(free, int)[keep].tolist(), len(edge) + len(outer))})
    seams = [(known[a], known[b]) for a, b in seams.tolist() if a in known and b in known]
    fill = np.vstack((at[keep], fill))
    points = np.vstack((edge, outer, fill))
    seams = [s for s in seams if not any(_meets(points[list(s)], poly) for poly in (edge, outer))]
    # Add points where a plain face would drag the texture away from where the old skin had it.
    for last in (False, False, False, True):
        points = np.vstack((edge, outer, fill))
        faces = _span(points, len(edge), len(outer), seams)
        uv, mat = front.texture(points, faces)
        if last:
            break
        middle, slip = front.slip(points, faces, uv)
        extra = middle[slip > SLIP]
        extra = extra[(distance(edge, extra) > .5) & (distance(outer, extra) > .5)]
        if not len(extra):
            break
        fill = np.vstack((fill, extra))
    fill_depth, fill_w = front.surface(fill, .15) if len(fill) else (np.zeros(0), np.zeros((0, skin.w.shape[1])))
    if form is None:
        form = rings
    elif rings.shape != form.shape or not np.array_equal(rings[-1], form[-1]):
        raise ValueError('The fitted rings must keep the join to the surrounding skin')
    q = np.column_stack((form.reshape(-1, 2), depth(front, form, base.reshape(rows, count)).ravel()))
    ring_ids = skin.add(head.to_world(q), weights).reshape(rows, count)
    fill_ids = skin.add(head.to_world(np.column_stack((fill, fill_depth))), fill_w)
    strip = strips(rows, count)
    a, b, c = flat[strip].transpose(1, 0, 2)
    turn = ((b - a)[:, 0]*(c - a)[:, 1] - (b - a)[:, 1]*(c - a)[:, 0]).sum()
    if turn > 0:
        strip = strip[:, ::-1]
    # All new points in one list: the rings, the rim of the old skin and the fill between them.
    names = np.concatenate((ring_ids.ravel(), rim, fill_ids))
    points = np.vstack((flat, edge, fill))
    first = np.concatenate((np.arange(len(edge)) + len(flat), np.arange(count) + (rows - 1)*count,
                            np.arange(len(fill)) + len(flat) + len(edge)))
    whole = np.vstack((first[faces], strip))
    points, new, born = front.split(points, whole)
    # Points added on an edge follow the curve between the normals of its ends, or the light would show a facet.
    normal = Skin(skin.v, np.vstack((skin.tri[~drop], names[whole])), None, None, None).normals()
    for a, b, t in born:
        pair = names[[int(a), int(b)]]
        share = np.array((1. - t, t))
        flat_, n = share@skin.v[pair], normal[pair]
        lift = .6*(share[:, None]*((skin.v[pair] - flat_)*n).sum(1)[:, None]*n).sum(0)
        lift *= min(1., .1*np.linalg.norm(skin.v[pair[0]] - skin.v[pair[1]])/max(np.linalg.norm(lift), 1e-12))
        names = np.append(names, skin.add((flat_ + lift)[None], (share@skin.w[pair])[None]))
        n = share@n
        normal = np.vstack((normal, n/max(np.linalg.norm(n), 1e-9)))
        skin.kin = np.vstack((skin.kin, (names[-1], *pair, t)))
    uv, mat = front.texture(points, new)
    skin.replace(drop, names[new], uv, mat)
    return ring_ids


def strips(rows, count, closed=True):
    """Triangles of a grid of rings, cutting each quad the same way."""
    r, c = np.meshgrid(np.arange(rows - 1), np.arange(count if closed else count - 1), indexing='ij')
    r, c = r.ravel(), c.ravel()
    e = (c + 1) % count
    a, b, d, f = r*count + c, r*count + e, (r+1)*count + e, (r+1)*count + c
    return np.concatenate((np.stack((a, b, d), 1), np.stack((a, d, f), 1)))
