"""Work out each person's hair cards from the bind mesh. Python 3.12 with SciPy.

    python -B hair_groom.py --ids 10 19 24

Reads cast/<NN>/hair.json and writes Saved/ShuangjinR2/hair/groom/<NN>.npz.
hair_maps.py paints from that file and hair.py places it in Blender.

All lengths are millimetres from the tip of the nose: X to the person's left,
Y back, Z up. hair_chart.py draws the same grid and hair_keys.py explains every
setting. Three things grow hair:

masses  Hair that lies on a sculpted form. A smooth field runs over the form
        from its hairline to its tie or tip, and the cards follow it.
sheets  Free locks between hand-placed guides, such as side locks and tails.
brows   Short hairs rooted along a line on the face.
"""
import argparse
import os
import time
from zlib import crc32

import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree

import core
import hair_atlas
import hair_chart
import hair_keys
import hair_mesh

FOLDER = core.WORK / 'hair' / 'groom'
LAYERS = ('base', 'lock', 'fly', 'hairline', 'brow')
# Which true axes a chart shows, and the one it looks along.
PLANE = {'left': (1, 2, 0), 'right': (1, 2, 0), 'front': (0, 2, 1), 'back': (0, 2, 1),
         'top': (0, 1, 2), 'under': (0, 1, 2)}
# Rows are about this far apart, and a card has this many rails.
PITCH = {'base': 8., 'lock': 8., 'fly': 6., 'wire': 7., 'beard': 7., 'lip': 5., 'baby': 5., 'brow': 4.}
RAILS = {'base': 3, 'beard': 3, 'lip': 3}
# How far a card may drift across the comb, so that some hairs cross others.
CROSS = {'base': 1., 'lock': 2.6, 'fly': 7., 'wire': 8., 'beard': 1.6, 'lip': .6}


def ease(x):
    x = np.clip(x, 0., 1.)
    return x*x*(3.-2.*x)


def unit(v):
    return v/np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def linear(text):
    c = np.array([int(text[k:k+2], 16) for k in (0, 2, 4)])/255.
    return np.where(c > .04045, ((c+.055)/1.055)**2.4, c/12.92)


def inside(points, polygon):
    x, y = points.T
    poly = np.asarray(polygon, 'd')
    hit = np.zeros(len(points), bool)
    for (x0, y0), (x1, y1) in zip(poly, np.roll(poly, -1, 0)):
        cross = (y0 > y) != (y1 > y)
        hit ^= cross & (x < (x1-x0)*(y-y0)/np.where(y1 == y0, 1e-9, y1-y0)+x0)
    return hit


def pick(v, items):
    """Union of outlines on a chart and balls."""
    out = np.zeros(len(v), bool)
    for item in items or ():
        if 'ball' in item:
            *centre, radius = item['ball']
            out |= np.linalg.norm(v-centre, axis=1) < radius
        else:
            a, b, c = PLANE[item['side']]
            low, high = item.get('depth', (-1e6, 1e6))
            out |= inside(v[:, [a, b]], item['poly']) & (v[:, c] > low) & (v[:, c] < high)
    return out


class Body:
    """The bind mesh with its colours and connections."""
    def __init__(self, i):
        self.i, self.p = i, core.person(i)
        self.mesh = hair_mesh.load(i)
        self.v, self.tri = self.mesh['v'].astype('d'), self.mesh['tri']
        self.nose, self.height = self.mesh['nose'], float(self.mesh['height'])
        n = len(self.v)
        a = np.concatenate([self.tri[:, [0, 1]], self.tri[:, [1, 2]], self.tri[:, [2, 0]]])
        both = np.concatenate([a, a[:, ::-1]])
        self.graph = coo_matrix((np.ones(len(both)), both.T), (n, n)).tocsr()
        self.graph.data[:] = 1.
        self.degree = np.asarray(self.graph.sum(1)).ravel()
        self.mean = diags(1./np.maximum(self.degree, 1.)) @ self.graph
        self.rgb = self.colours()
        self.normal = self.normals(self.v)

    def colours(self, pinned=True):
        maps = hair_chart.textures(self.p, 'D', pinned)
        corner = np.repeat(self.mesh['slot'], 3)
        # Sample a little inside each corner to stay clear of chart edges.
        uv = self.mesh['uv']
        uv = (.8*uv + .2*uv.mean(1, keepdims=True)).reshape(-1, 2)
        rgb = hair_chart.lookup(maps, corner, uv)
        out = np.stack([np.bincount(self.tri.ravel(), rgb[:, k], len(self.v)) for k in range(3)], 1)
        return out/np.maximum(np.bincount(self.tri.ravel(), minlength=len(self.v)), 1)[:, None]

    def normals(self, v):
        a, b, c = (v[self.tri[:, k]] for k in range(3))
        face = np.cross(b-a, c-a)
        return unit(np.stack([np.bincount(self.tri.ravel(), np.repeat(face[:, k], 3), len(v)) for k in range(3)], 1))

    def smooth(self, value, mask, rounds, hold=0.):
        """Average inside a mask without pulling in anything outside it."""
        inner = diags(mask.astype('d'))
        w = inner @ self.graph @ inner
        w = diags(1./np.maximum(np.asarray(w.sum(1)).ravel(), 1.)) @ w
        start, use = value.copy(), mask & (np.asarray(w.sum(1)).ravel() > 0)
        for _ in range(rounds):
            value = value.copy()
            value[use] = (1.-hold)*(.5*value[use] + .5*(w @ value)[use]) + hold*start[use]
        return value

    def tidy(self, mask, small=40, holes=220):
        """Drop crumbs and fill holes."""
        for want, small in ((True, small), (False, holes)):
            use = np.flatnonzero(mask == want)
            count, label = connected_components(self.graph[use][:, use], directed=False)
            tiny = np.bincount(label, minlength=count) < small
            mask = mask.copy()
            mask[use[tiny[label]]] = not want
        return mask

    def rings(self, mask, count):
        for _ in range(count):
            mask = mask | (self.graph @ mask.astype('d') > 0)
        return mask

    def away(self, v, sources, limit=60.):
        """Distance along the surface from a set of vertices."""
        g = self.graph.tocoo()
        w = np.linalg.norm(v[g.row]-v[g.col], axis=1)
        out = np.full(len(v), limit)
        ids = np.flatnonzero(sources)
        if len(ids):
            d = dijkstra(coo_matrix((w, (g.row, g.col)), g.shape).tocsr(), indices=ids, limit=limit, min_only=True)
            out = np.minimum(d, limit)
        return out


class Surface:
    """A cloud of points on a form, with fields to read at any position."""
    def __init__(self, v, tri, step=.9, **fields):
        ids, w = hair_chart.scatter(v, tri, step)
        mix = lambda f: np.einsum('ij...,ij->i...', f[tri[ids]], w)
        a, b, c = (v[tri[:, k]] for k in range(3))
        area = np.linalg.norm(np.cross(b-a, c-a), axis=1)*.5
        self.area = (area/np.bincount(ids, minlength=len(tri)))[ids]
        self.fields = {'p': mix(v), **{k: mix(f) for k, f in fields.items()}}
        self.fields['n'] = unit(self.fields['n'])
        self.tree = cKDTree(self.fields['p'])

    def read(self, p, facing=None, k=6):
        """Smoothly blended fields near p, the foot of p on the form and its height above it."""
        d, j = self.tree.query(p, k=k)
        w = 1./(d*d+.4)
        if facing is not None:
            w = w*np.clip((self.fields['n'][j]*facing[:, None]).sum(2)+.1, .001, 1.)
        w /= w.sum(1, keepdims=True)
        out = {key: np.einsum('ij...,ij->i...', f[j], w) for key, f in self.fields.items()}
        out['n'] = unit(out['n'])
        out['height'] = ((p-out['p'])*out['n']).sum(1)
        out['foot'] = p-out['n']*out['height'][:, None]
        out['gap'] = d[:, 0]
        return out


class Mass(Surface):
    """One sculpted form with a combing direction over it."""
    def __init__(self, body, spec, v, normal, own, root, goal, low):
        use = own[body.tri].all(1)
        a, b, c = (v[body.tri[:, k]] for k in range(3))
        use &= np.linalg.norm(np.cross(b-a, c-a), axis=1) > .01
        self.spec, tri = spec, body.tri[use]
        ids = np.flatnonzero(np.bincount(tri.ravel(), minlength=len(v)))
        at = np.full(len(v), -1)
        at[ids] = np.arange(len(ids))
        t, x = at[tri], v[ids]
        a, b, c = (x[t[:, k]] for k in range(3))
        face = np.cross(b-a, c-a)
        twice = np.maximum(np.linalg.norm(face, axis=1), 1e-6)
        face = face/twice[:, None]
        grad = np.stack([np.cross(face, e)/twice[:, None] for e in (c-b, a-c, b-a)], 1)
        n = len(ids)
        rows, cols, vals = [], [], []
        for r in range(3):
            for s in range(3):
                rows.append(t[:, r]); cols.append(t[:, s])
                vals.append((grad[:, r]*grad[:, s]).sum(1)*twice*.5)
        stiff = coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), (n, n)).tocsr()
        fixed = root[ids] | goal[ids]
        phi = np.where(goal[ids], 1., 0.)
        free = np.flatnonzero(~fixed)
        if not goal[ids].any() or not root[ids].any():
            raise ValueError(f"{spec['name']}: {root[ids].sum()} root and {goal[ids].sum()} goal points")
        system = stiff[free][:, free] + diags(np.full(len(free), 1e-7))
        phi[free] = splu(system.tocsc()).solve(-(stiff[free][:, np.flatnonzero(fixed)] @ phi[fixed]))
        slope = np.einsum('ijk,ij->ik', grad, phi[t])
        slope = unit(slope)
        count = np.maximum(np.bincount(t.ravel(), np.repeat(twice, 3), n), 1e-9)
        spread = lambda f: np.stack([np.bincount(t.ravel(), np.repeat(f[:, k]*twice, 3), n) for k in range(3)], 1)/count[:, None]
        d, nv = spread(slope), normal[ids]
        near = self.links(t, n)
        d = self.guide(d, x, nv, near, spec)
        # How fast neighbouring strands part or close in along the way.
        flat = d[t].mean(1)
        div = -np.bincount(t.ravel(), ((grad*flat[:, None]).sum(2)*twice[:, None]*.5).ravel(), n)/(count/6.)
        rim = np.bincount(t.ravel(), minlength=n) < np.asarray(near.sum(1)).ravel()
        div[rim | fixed] = 0.
        div = np.clip(div, -.06, .06)
        for _ in range(12):
            div = .5*div + .5*(near @ div)/np.maximum(np.asarray(near.sum(1)).ravel(), 1)
        self.ids, self.points, self.phi = ids, x, phi
        super().__init__(x, t, n=nv, d=d, phi=phi, div=div, low=low[ids])
        f = self.fields
        f['d'] = unit(f['d'])
        if spec.get('plant'):
            # A beard leaves the skin first and reaches the sculpted fullness further on.
            f['p'] = f['low'] + (f['p']-f['low'])*ease(f['phi']/spec['plant'])[:, None]
            self.tree = cKDTree(f['p'])
        self.cover = np.zeros(len(f['p']))
        self.rim = None     # airy: how far inside the edge of the form a place lies, 0 to 1
        self.levels, self.filled = np.full((len(self.cover), 12), 99.), np.zeros(len(self.cover), 'i')

    @staticmethod
    def links(t, n):
        e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
        e = np.concatenate([e, e[:, ::-1]])
        g = coo_matrix((np.ones(len(e)), e.T), (n, n)).tocsr()
        g.data[:] = 1.
        return g

    @staticmethod
    def guide(d, x, n, near, spec):
        """Blend in hand-drawn strokes, smooth, and turn the flow for wound hair."""
        d = unit(d)
        pull, weight = np.zeros_like(d), np.zeros(len(d))
        for stroke in spec.get('strokes', ()):
            line, reach = np.asarray(stroke['line'], 'd'), stroke.get('reach', 16.)
            dense = np.concatenate([np.linspace(a, b, 12) for a, b in zip(line[:-1], line[1:])])
            way = np.concatenate([np.tile(unit(b-a), (12, 1)) for a, b in zip(line[:-1], line[1:])])
            gap, j = cKDTree(dense).query(x)
            w = np.exp(-(gap/reach)**2)*stroke.get('pull', 3.)
            pull += w[:, None]*way[j]
            weight += w
        total = np.maximum(np.asarray(near.sum(1)).ravel(), 1)[:, None]
        for _ in range(spec.get('calm', 8)):
            d = unit(d + pull*.4 + 1.2*(near @ d)/total)
            d = unit(d - n*(d*n).sum(1, keepdims=True))
        turn = np.radians(spec.get('swirl', 0.))
        return unit(d*np.cos(turn) + np.cross(n, d)*np.sin(turn))

    def trace(self, start, step, reach, sign=1.):
        """Follow the comb from each start. Returns points, normals, widths and lengths."""
        here = self.read(start)
        p, n = here['foot'], here['n']
        alive = np.ones(len(p), bool)
        width, long = np.ones(len(p)), np.zeros(len(p))
        keep = [(p, n, width.copy())]
        for _ in range(int(reach/step)):
            half = self.read(p+.5*step*sign*here['d'], n)
            q = p+step*sign*half['d']
            there = self.read(q, n)
            ok = alive & (there['gap'] < 2.6) & ((there['d']*here['d']).sum(1) > .2)
            if abs(self.spec.get('swirl', 0.)) < 60.:
                ok &= (there['phi'] < .992) if sign > 0 else (there['phi'] > 1e-4)
            p, n = np.where(ok[:, None], there['foot'], p), np.where(ok[:, None], there['n'], n)
            width = np.where(ok, width*np.exp(sign*step*there['div']), width)
            long += step*ok
            here = {k: np.where(ok[:, None] if f.ndim > 1 else ok, f, here[k]) for k, f in there.items()}
            alive = ok
            keep.append((p, n, width.copy()))
            if not alive.any():
                break
        points, normals, widths = (np.stack(k, 1) for k in zip(*keep))
        return points, normals, widths, np.rint(long/step).astype('i')

    def lines(self, seeds, step=2., reach=260.):
        """Whole lines of comb through the seeds, from root to end, and where each seed lies."""
        fore, back = self.trace(seeds, step, reach), self.trace(seeds, step, reach, -1.)
        out = []
        for k in range(len(seeds)):
            a, b = back[3][k], fore[3][k]
            join = [np.concatenate([back[j][k, 1:a+1][::-1], fore[j][k, :b+1]]) for j in range(3)]
            out.append((*join, a))
        return out

    def level(self, path, half, low, high, rng):
        """A height no card below or above already has, so strands do not cut through each other."""
        near = np.unique(np.concatenate(self.tree.query_ball_point(path[::3], .8*half)).astype('i'))
        tries = low+(high-low)*(np.arange(9)+rng.random(9))/9.
        if not len(near):
            return tries[4]
        gap = np.abs(self.levels[near][:, :, None]-tries).min(1)
        best = tries[np.argmax(np.minimum(gap, .4).mean(0)+rng.random(9)*.02)]
        self.levels[near, self.filled[near] % 12] = best
        self.filled[near] += 1
        return best

    def part(self, root, rng):
        """Divide the root line into locks of uneven width, each with its own height and tone."""
        size, centres = self.spec.get('clump', 15.), []
        self.locks = None
        if size and abs(self.spec.get('swirl', 0.)) < 60.:
            for q in rng.permutation(root):
                if all(np.linalg.norm(q-c) > size*rng.uniform(.35, 1.5) for c in centres):
                    centres.append(q)
        if len(centres) > 1:
            n = len(centres)
            self.locks = (cKDTree(centres), rng.normal(0., .5, n), np.exp(rng.normal(0., self.spec.get('tone', .1), n)),
                          np.stack([rng.normal(0., 1., n), rng.uniform(0., 6.28, n)], 1))

    def lock(self, path, normal):
        """Height, tone, lean and highlight of a card, from its place in the lock it belongs to."""
        if self.locks is None:
            return 0., 1., 0., None
        tree, *looks = self.locks
        (near, far), (j, k) = tree.query(path[0], k=2)
        full = ease((far-near)/(far+near)/.7)
        # Halfway between two locks a card takes the mean of both, so cards that cross there match.
        tall, tone, sway = (look[j]*(.5+.5*full)+look[k]*(.5-.5*full) for look in looks)
        side = np.cross(path[min(3, len(path)-1)]-path[0], normal[0]) @ (tree.data[j]-path[0])
        return self.spec.get('parting', 1.6)*(full-.6+.6*tall), tone*(.84+.16*full), np.sign(side)*(1.-full), sway

    def drift(self, path, normal, size, rng):
        """Let a card wander across the comb while it stays on the form."""
        t = np.linspace(0., 1., len(path))
        wave = np.sin(6.28*(t*rng.uniform(.5, 1.2)+rng.random()))
        off = size*(rng.normal(0., 1.)*ease(t) + .4*rng.normal(0., 1.)*(wave-wave[0]))
        there = self.read(path+unit(np.cross(np.gradient(path, axis=0), normal))*off[:, None], normal)
        if there['gap'].max() > 2.6:
            return path, normal
        return there['foot'], there['n']

    def shade(self, points, half, amount):
        """Count what a card hides, so later cards go where hair is thin."""
        for p, r in zip(points[::2], half[::2]):
            near = self.tree.query_ball_point(p, r)
            self.cover[near] += amount
        # Neighbouring steps overlap: one pass of a card adds about its own amount.


class Groom:
    def __init__(self, i):
        self.spec = core.settings(i, 'hair')
        hair_keys.check(self.spec)
        self.body = Body(i)
        self.cards = []
        self.dye = linear(self.spec['dye'])
        self.grey = self.spec.get('grey', 0.)
        self.regions()
        self.forms()

    # The sculpted hair -----------------------------------------------------

    def regions(self):
        body, v = self.body, self.body.v
        light, chroma = body.rgb.mean(1), np.ptp(body.rgb, axis=1)
        self.own, self.any = {}, np.zeros(len(v), bool)
        for spec in self.spec.get('masses', []) + self.spec.get('lumps', []):
            gate = spec.get('gate', {})
            own = pick(v, spec['take']) & ~pick(v, spec.get('drop')) & ~self.any
            own &= (light < gate.get('light', 1e3)) & (light > gate.get('dark', -1.)) & (chroma < gate.get('chroma', 1e3))
            own |= pick(v, spec.get('also')) & ~self.any
            own = body.tidy(own, spec.get('small', 40), spec.get('holes', 220)) & ~self.any & ~pick(v, spec.get('drop'))
            if not own.any():
                raise ValueError(f"{spec['name']} finds no hair")
            self.own[spec['name']] = own
            self.any |= own

    def border(self, own):
        return own & (self.body.graph @ (~own).astype('d') > 0)

    def forms(self):
        """New vertex positions: hair forms shrink under the cards, lumps go back to the skin."""
        body = self.body
        specs = self.spec.get('masses', []) + self.spec.get('lumps', [])
        fair, new = body.v.copy(), body.v.copy()
        self.weld = np.full(len(new), -1)
        for spec in specs:
            own = self.own[spec['name']]
            fair = np.where(own[:, None], body.smooth(fair, own, spec.get('fair', 6), .02), fair)
        ramp = np.zeros(len(new), bool)
        for spec in specs:
            if 'ledge' in spec:
                # The clay stops in a step at the nape. Slope it down to the skin.
                ramp |= self.own[spec['name']] & (body.away(body.v, self.ends(spec)[0], 30.) < spec['ledge'])
            # Knobs of clay inside a form go the same way.
            ramp |= self.own[spec['name']] & pick(body.v, spec.get('press'))
        if ramp.any():
            fair = self.membrane(fair, ramp)
        pressed = self.weld >= 0
        self.fair = fair
        self.normal = body.normals(fair)
        skin = ~self.any
        for spec in specs:
            own = self.own[spec['name']]
            if 'keep' not in spec:
                depth = spec.get('sink', 2.4)*ease(body.away(body.v, skin & body.rings(own, 1), 30.)/spec.get('taper', 9.))
                new[own] = (fair - self.normal*depth[:, None])[own]
        lump = np.zeros(len(new), bool)
        for spec in specs:
            if 'keep' in spec:
                lump |= self.own[spec['name']]
        if lump.any():
            skinlike = self.membrane(new, body.rings(lump, 1))
            for spec in specs:
                if 'keep' in spec:
                    own = self.own[spec['name']]
                    keep = np.clip(spec['keep']*ease(body.away(body.v, skin & body.rings(own, 1), 30.)/6.), 0, 1)
                    new[own] = (skinlike + (fair-skinlike)*keep[:, None])[own]
            edge = body.rings(lump, 1) & ~lump
            new[edge] = skinlike[edge]
        # Only locks that vanish completely are welded. A shrunk beard keeps its form.
        gone = np.zeros(len(new), bool)
        for spec in specs:
            if spec.get('keep') == 0.:
                gone |= self.own[spec['name']]
        self.shut = (gone | pressed) & (self.weld >= 0)
        self.new = self.blunt(new, body.rings(self.any, 1))
        self.new_normal = body.normals(new)
        head = (new[body.tri][:, :, 2].min(1) > -230.)
        # Red over grey tells skin from cloth, so short hairs never root in a collar or hat.
        flesh = np.ptp(body.rgb, axis=1)/np.maximum(body.rgb.mean(1), 1.)
        self.skin = Surface(new, body.tri[head], 1.6, n=self.new_normal, flesh=np.where(self.any, 1., flesh))

    def blunt(self, v, use):
        """Pull the last sharp points of clay back to the surface around them."""
        body, use = self.body, use & (self.weld < 0)
        g = body.graph.tocoo()
        for _ in range(30):
            size = np.bincount(g.row, np.linalg.norm(v[g.row]-v[g.col], axis=1), len(v))/np.maximum(body.degree, 1)
            middle = body.mean @ v
            sharp = use & (np.linalg.norm(v-middle, axis=1) > .42*size)
            if not sharp.any():
                break
            v = np.where(sharp[:, None], .35*v+.65*middle, v)
        return v

    def membrane(self, v, free):
        """A thin plate through the skin around a lump, with no trace of the lump.

        A hanging lock is a long closed tube that shrinks to a point on its base.
        Its vertices are left out of the plate and marked to be welded together.
        """
        body = self.body
        lap = (diags(np.ones(len(v))) - body.mean).tocsr()
        flat = self.solve_plate(lap, v, free)
        g = body.graph.tocoo()
        edge = np.linalg.norm(flat[g.row]-flat[g.col], axis=1)
        size = np.bincount(g.row, edge, len(v))/np.maximum(body.degree, 1)
        shut = free & (size < .45)
        shut = free & (body.graph @ shut.astype('d') > .5*body.degree)
        keep = free & ~shut
        links = body.graph.multiply(~shut[None, :]).tocsr()
        mean = diags(1./np.maximum(np.asarray(links.sum(1)).ravel(), 1.)) @ links
        lap = (diags(np.ones(len(v))) - mean).tocsr()
        out = self.solve_plate((lap.T @ diags((~shut).astype('d')) @ lap).tocsr(), v, keep)
        ids = np.flatnonzero(shut)
        if len(ids):
            _, label = connected_components(body.graph[ids][:, ids], directed=False)
            for k in range(label.max()+1):
                part = ids[label == k]
                ring = np.flatnonzero((body.graph[part].sum(0).A1 if hasattr(body.graph[part].sum(0), 'A1')
                                       else np.asarray(body.graph[part].sum(0)).ravel()) > 0)
                ring = ring[~shut[ring]]
                out[part] = out[ring].mean(0)
                self.weld[part] = part[0]
        return out

    def solve_plate(self, matrix, v, free):
        near = np.flatnonzero(self.body.rings(free, 4))
        part = matrix[near][:, near]+1e-9*diags(np.ones(len(near)))
        at = np.full(len(v), -1)
        at[near] = np.arange(len(near))
        inner, held = at[np.flatnonzero(free)], near[~free[near]]
        rhs = -(part[inner][:, at[held]] @ v[held])
        solve, out = splu(part[inner][:, inner].tocsc()), v.copy()
        out[near[inner]] = np.stack([solve.solve(rhs[:, k]) for k in range(3)], 1)
        return out

    # Cards -------------------------------------------------------------------

    def colour(self, dye=None, grey=None, vary=.08):
        c = (self.dye if dye is None else dye)*np.exp(self.rng.normal(0., vary))
        c = c*np.exp(self.rng.normal(0., .03, 3)*[1., .4, -1.])
        share = self.grey if grey is None else grey
        return np.append(np.clip(c, 0, 1), np.clip(share*self.rng.uniform(.4, 1.6), 0, 1))

    def card(self, kind, layer, path, normal, width, lift, colour, v=(0., 1.), roll=0., crown=.1, tag=0, hug=None, glint=0., sway=None):
        """path and normal are points on the form. lift(t) raises the card. width is per point."""
        long = np.r_[0., np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
        if long[-1] < 3.:
            return
        rows = int(np.clip(round(long[-1]/PITCH[kind]), 3, 24))+1
        t = np.linspace(0., 1., rows)
        s = t*long[-1]
        at = lambda f: np.stack([np.interp(s, long, f[:, k]) for k in range(f.shape[1])], 1)
        p, n, w = at(path), unit(at(normal)), np.interp(s, long, width)
        along = unit(np.gradient(p, axis=0))
        side = unit(np.cross(along, n))
        n = unit(np.cross(side, along))
        h = np.asarray(lift(t))
        angle = np.radians(roll)
        tilt_side, tilt_n = side*np.cos(angle)+n*np.sin(angle), n*np.cos(angle)-side*np.sin(angle)
        rails = RAILS.get(kind, 2)
        across = np.linspace(-.5, .5, rails)
        # Lean the shading normal along the hair, so highlights break up from lock to lock.
        # Cards of one lock share most of it. Where they cross, a strong difference shows as a patch.
        turn, phase = (self.rng.normal(), self.rng.uniform(0., 6.28)) if sway is None else sway
        shift = np.radians(glint)*(turn + .3*self.rng.normal() + .7*np.sin(phase+s/14.))
        points, normals = [], []
        for a in across:
            q = p + tilt_side*(a*w)[:, None]
            if hug is not None:
                # Lay the sides of a wide card on the form as well.
                there = hug.read(q, n)
                near = there['gap'] < 6.
                q = np.where(near[:, None], there['foot'], q)
            q = q + tilt_n*(h + crown*w*(1.-4.*a*a))[:, None]
            points.append(q)
            normals.append(unit(tilt_n*.35 + n*.65 + tilt_side*a*.55 + along*shift[:, None]))
        # Whatever the form above did, the root row ends just under the settled skin.
        there = self.skin.read(np.stack([q[0] for q in points]))
        for q, up, down in zip(points, there['n'], there['height']):
            q[0] -= up*np.clip(down+.3, 0., 4.)
        rect = hair_atlas.lanes(kind)
        left, right, top, foot = rect[self.rng.integers(len(rect))]
        if self.rng.random() < .5:
            left, right = right, left
        u = left+(right-left)*(across+.5)
        along_lane = np.interp(t, *(v if len(v) == 2 and np.ndim(v[0]) else ((0., 1.), v)))
        for r in range(1, rows):
            # Two rows on one line of the map would leave triangles without area there.
            if abs(along_lane[r]-along_lane[r-1]) < .004:
                along_lane[r] = along_lane[r-1]+(.004 if along_lane[r-1] < .9 else -.004)
        tv = top+(foot-top)*along_lane
        uv = np.stack(np.broadcast_arrays(u[None], tv[:, None]), 2)
        self.cards.append(dict(p=np.stack(points, 1), n=np.stack(normals, 1), uv=uv, dye=colour, tag=tag,
                               layer=LAYERS.index(layer), root=np.mean([q[0] for q in points], 0), rank=self.rng.random(), rows=rows, rails=rails))

    def thinnest(self, mass, laid, count, mix, apart):
        """Up to count rows of the mass where cover is thinnest, no two closer than `apart`."""
        rng = self.rng
        score = mass.cover + laid + rng.random(len(laid))*mix
        order = np.argsort(score)[:max(200, len(laid)//8)]
        seeds, taken = [], []
        for j in rng.permutation(order):
            q = mass.fields['p'][j]
            if all(np.linalg.norm(q-o) > apart for o in taken):
                taken.append(q); seeds.append(j)
            if len(seeds) == count:
                break
        return seeds

    def span(self, mass, path, normal, seat, want, everywhere, plan):
        """The part of a line that a card covers, as (first row, last row, aside, amid).

        aside: it begins on a side edge that is neither root nor tie. amid: it begins between other cards.
        """
        rng = self.rng
        if everywhere:
            first = max(0, int(seat-rng.uniform(.0, .35)*want))
        else:
            # Start on the hairline when the card can reach the seed from there.
            first = 0 if seat < want*.85 else max(0, int(seat-rng.uniform(.3, .8)*want))
        if 'facing' in mass.spec:
            seen = normal @ np.asarray(mass.spec['facing'], 'd') > .1
            first = max(first, int(np.argmax(seen)))
        last = min(len(path)-1, int(first+want))
        # A line can also begin on a side edge that is neither root nor tie. Nothing there hides a root.
        aside = first == 0 and not everywhere and mass.read(path[:1])['phi'][0] > .04
        amid = (first > 0 or aside) and not everywhere
        if first == 0 and not aside and 'ragged' in plan:
            # Hair thins out towards the line instead of starting on it.
            first = min(int(.5*plan['ragged']*rng.random()**1.6), last-4)
        return first, last, aside, amid

    def comb(self, mass, name, plan):
        """Lay one layer of a mass where cover is thinnest."""
        spec, rng = mass.spec, self.rng
        kinds = plan['kind'] if isinstance(plan['kind'], list) else [plan['kind']]
        w0, w1 = plan['width']
        low, high = plan['lift']
        short, tall = plan.get('length', (90., 170.))
        free, everywhere = 'tip' in spec or spec.get('free'), spec.get('grow') == 'all'
        opacity = {'base': 1., 'lock': .5, 'beard': .7, 'lip': .6}.get(kinds[0], .15)
        dye = linear(plan['dye']) if 'dye' in plan else linear(spec['dye']) if 'dye' in spec else None
        grey = plan.get('grey', spec.get('grey'))
        left, laid = plan['count'], np.zeros(len(mass.cover))
        if mass.rim is not None:
            laid += plan.get('sparse', 1.2)*(1.-mass.rim)
        if 'facing' in spec:
            # The hidden back of a moustache grows nothing.
            laid[mass.fields['n'] @ np.asarray(spec['facing'], 'd') < .15] = 99.
        while left > 0:
            batch = min(left, 24)
            left -= batch
            seeds = self.thinnest(mass, laid, batch, plan.get('mix', .9), 1.4*w1)
            for path, normal, spread, seat in mass.lines(mass.fields['p'][seeds]):
                size, want = len(path), rng.uniform(short, tall)/2.
                inner = 1. if mass.rim is None else mass.rim[mass.tree.query(path[seat])[1]]
                want *= .45+.55*inner
                rise, tone, lean, sway = mass.lock(path, normal)
                first, last, aside, amid = self.span(mass, path, normal, seat, want, everywhere, plan)
                ends = last == size-1
                path, normal, spread = path[first:last+1], normal[first:last+1], spread[first:last+1]
                # A line that folds over a thin edge would stick out there as a flap.
                if len(path) < 4 or (normal[1:]*normal[:-1]).sum(1).min() < .4:
                    continue
                kind = rng.choice(kinds)
                path, normal = mass.drift(path, normal, plan.get('cross', CROSS.get(kind, 0.)), rng)
                width = rng.uniform(w0, w1)*(.5+.5*inner)
                # The seed's own width is 1 there. Keep a card inside sensible limits.
                scale = np.clip(spread/max(spread.max(), 1e-3), .3, 1.)*width
                if amid:
                    # A card that starts between others comes up narrow, and tips first where a tie hides its other end.
                    scale = scale*(.35+.65*ease(np.arange(len(path))/12.))
                # Only a line that reaches the point runs on past it. Others would cross the open air.
                if ends and 'tip' in spec and mass.read(path[-1:])['phi'][0] > .6:
                    path, normal, scale = self.tail(spec, path, normal, scale, plan)
                # Only a line that reaches the tie runs on under it. One that leaves by a side edge ends in tips.
                tucked = ends and not free and mass.read(path[-1:])['phi'][0] > .8
                if tucked:
                    # Run on under the tie, hat or next form.
                    more = np.arange(1, 7)[:, None]*plan.get('under', 11.)/6.
                    path = np.concatenate([path, path[-1]+unit(path[-1]-path[-3])*more])
                    normal = np.concatenate([normal, np.tile(normal[-1], (6, 1))])
                    scale = np.concatenate([scale, np.full(6, scale[-1])])
                self.lay(mass, kind, name, path, normal, scale, (low, high), tucked, opacity,
                         self.colour(dye, grey, plan.get('vary', .08))*[tone, tone, tone, 1.], plan, first == 0 and not aside, amid, 36. if amid else 7. if everywhere else 22. if first else 0., rise, lean, sway)

    def lay(self, mass, kind, layer, path, normal, width, lift, tucked, opacity, colour, plan, edge, amid, soft, rise, lean, sway):
        rng = self.rng
        top, sunk = mass.level(path, .5*width.mean(), *lift, rng)+rise, plan.get('root', -1.6)
        if edge:
            # Begin a little way behind the line, under the skin or the next lock.
            back = plan.get('behind', 5.)*rng.uniform(.4, 1.)
            way = unit(path[0]-path[min(3, len(path)-1)])
            path = np.concatenate([(path[0]+way*back-normal[0]*back*plan.get('dig', .4))[None], path])
            normal, width = np.concatenate([normal[:1], normal]), np.concatenate([width[:1], width])
        # The root sits just under the settled skin, however deep that is below the sculpted form.
        sunk = min(sunk, -.3-float(np.clip(self.skin.read(path[:1])['height'][0], 0., 9.)))
        wave, phase = plan.get('wave', .05), rng.uniform(0, 6.28)
        bow = rng.uniform(*plan['bow']) if 'bow' in plan else 0.

        long = np.linalg.norm(np.diff(path, axis=0), axis=1).sum()
        climb = plan.get('rise', 5. if edge else 16.)/max(long, 1.)

        def height(t):
            h = sunk+(top-sunk)*ease(t/climb)
            h = h+wave*np.sin(phase+t*6.28*1.3)*ease(t*4.) + bow*np.sin(np.pi*np.clip(t, 0, 1))
            if tucked:
                h = h+(plan.get('tuck', -2.2)-top)*ease((t-1.+14./max(long, 28.))*max(long, 28.)/14.)
            elif 'curl' in plan:
                h = h+rng.uniform(*plan['curl'])*t**2.5
            return h
        start = rng.uniform(0., .03)
        # Wide cards stay level, or they would cut through their neighbours in a zigzag.
        lean = 9.*lean if kind in ('lock', 'lip', 'beard') and width.mean() < 9.5 else 0.
        v = (start, .74 if tucked else 1.)
        if soft:
            # Fine tips come first, stretched over the part that climbs out of the hair around it.
            fine = min(soft/max(long, 1.), .4)
            v = ((0., fine, 1.), (.97-start, .6, .3)) if tucked else ((0., fine, .5, max(1.-fine, .7), 1.), (.97-start, .6, .45, .6, 1.))
        self.card(kind, layer, path, normal, width, height, colour, v=v,
                  roll=rng.normal(0., plan.get('roll', 3.))+lean, crown=plan.get('crown', .05), hug=mass,
                  tag=2 if 'plant' in mass.spec else 3 if 'tip' in mass.spec else 0, glint=plan.get('glint', 7.), sway=sway)
        mass.shade(path, .5*width, opacity*.5)

    def tail(self, spec, path, normal, width, plan):
        """Carry a beard or tail past the sculpted end into a fine point."""
        rng = self.rng
        end, way = path[-1], unit(path[-1]-path[max(0, len(path)-6)])
        tip = np.asarray(spec['tip'], 'd') + rng.normal(0., spec.get('loose', 3.), 3)
        # Keep part of the strand's own place, so the end is a brush and not a spike.
        tip[:2] += (end-tip)[:2]*spec.get('spread', .3)
        far = np.linalg.norm(tip-end)*rng.uniform(*spec.get('past', (.45, 1.05)))
        steps = max(2, int(far/2.))
        p, points = end.copy(), []
        for k in range(steps):
            way = unit(way + .16*unit(tip-p))
            p = p+2.*way
            points.append(p)
        points = np.array(points)
        fade = np.linspace(1., .55, steps)[:, None]
        return (np.concatenate([path, points]), np.concatenate([normal, np.tile(normal[-1], (steps, 1))]),
                np.concatenate([width, width[-1]*fade[:, 0]]))

    def hairline(self, mass, root, plan):
        """Fine short hairs across the line where hair meets skin."""
        body, rng = self.body, self.rng
        own = np.zeros(len(body.v), bool)
        own[mass.ids] = True
        edge = own[body.tri].sum(1)
        cross = body.tri[(edge > 0) & (edge < 3)]
        cross = cross[(root[cross] | ~own[cross]).all(1) & ~self.other(own)[cross].any(1)]
        keep = pick(self.new, plan['where'])[cross].any(1) if 'where' in plan else np.ones(len(cross), bool)
        cross = cross[keep]
        if not len(cross):
            return
        a, b, c = (self.new[cross[:, k]] for k in range(3))
        area = np.linalg.norm(np.cross(b-a, c-a), axis=1)
        for j in rng.choice(len(cross), plan['count'], p=area/area.sum()):
            w = rng.dirichlet([1., 1., 1.])
            q = w @ self.new[cross[j]]
            there = mass.read(q[None])
            down = np.asarray(plan.get('fall', (0., 0., 0.)), 'd')
            way = unit(there['d'][0]*rng.uniform(.6, 1.) + down + rng.normal(0., plan.get('stray', .16), 3))
            q = q + way*rng.uniform(*plan.get('shift', (-5., 3.)))
            if self.skin.read(q[None])['flesh'][0] < plan.get('flesh', .33):
                continue
            self.sprout(plan.get('kind', 'baby'), 'hairline', q, way, rng.uniform(*plan['length']),
                        rng.uniform(*plan.get('width', (4., 7.))), plan.get('up', (.2, 1.6)),
                        self.colour(linear(plan['dye']) if 'dye' in plan else None, vary=.2), plan.get('bend'))

    def other(self, own):
        """Hair of any other form."""
        return self.any & ~own

    def sprout(self, kind, layer, q, way, long, width, up, colour, bend=None):
        """A short card that grows from the skin at q and lies along it."""
        there = self.skin.read(q[None])
        p, n = there['foot'][0], there['n'][0]
        points, normals = [p], [n]
        steps = max(3, int(long/2.5))
        for _ in range(steps):
            if bend is not None:
                way = way + np.asarray(bend)/steps
            way = unit(way-n*(way @ n))
            there = self.skin.read((p+way*long/steps)[None], n[None])
            p, n = there['foot'][0], there['n'][0]
            points.append(p); normals.append(n)
        top = self.rng.uniform(*up)
        self.card(kind, layer, np.array(points), np.array(normals), np.full(steps+1, width),
                  lambda t: -.35+(top+.35)*np.clip(t, 0, 1)**.8, colour, roll=self.rng.normal(0, 14.), crown=.04)

    def sheet(self, spec):
        """Locks between guides. Each guide runs from root to tip."""
        rng, long = self.rng, 40
        guides = []
        for g in spec['guides']:
            g = np.asarray(g, 'd')
            s = np.r_[0., np.cumsum(np.linalg.norm(np.diff(g, axis=0), axis=1))]
            guides.append(np.stack([curve(s/s[-1], g[:, k], np.linspace(0, 1, long)) for k in range(3)], 1))
        guides = np.array(guides)
        where = np.linspace(0., 1., len(guides))
        t = np.linspace(0., 1., long)
        middle = guides.mean((0, 1))*0. + np.asarray(spec.get('inside', (0., 95., 60.)), 'd')
        clumps = np.sort(rng.uniform(.08, .92, spec.get('clumps', 3)))
        sways = np.stack([rng.normal(0., 1., len(clumps)), rng.uniform(0., 6.28, len(clumps))], 1)
        tones = np.exp(sways[:, 0]*spec.get('tone', self.spec.get('tone', 0.)))
        dye = linear(spec['dye']) if 'dye' in spec else None
        for plan in spec['layers']:
            kinds = plan['kind'] if isinstance(plan['kind'], list) else [plan['kind']]
            for k in range(plan['count']):
                s = np.clip((k+rng.uniform(0., 1.))/plan['count'], 0, 1)
                lock = np.argmin(abs(clumps-s))
                hold = clumps[lock]
                gather = spec.get('close', .6)*ease(t**1.3)*rng.uniform(.6, 1.)
                across = s+(hold-s)*gather
                pts = np.stack([[np.interp(a, where, guides[:, j, m]) for m in range(3)] for j, a in enumerate(across)])
                side = unit(guides[-1]-guides[0] + 1e-6)
                away = unit(pts-middle)
                along = unit(np.gradient(pts, axis=0))
                n = unit(np.cross(side, along))
                n = n*np.sign((n*away).sum(1, keepdims=True))
                n = unit(self.soften(n))
                scatter = plan.get('scatter', 1.5)
                drift = np.cumsum(rng.normal(0., 1., (long, 3)), 0)
                drift = np.stack([np.convolve(np.pad(drift[:, m], 6, 'edge'), np.ones(13)/13, 'valid') for m in range(3)], 1)
                pts = pts+drift/6.*scatter*ease(t*1.5)[:, None]
                start, end = rng.uniform(*plan.get('start', (0., .02))), rng.uniform(*plan.get('end', (.8, 1.05)))
                if spec.get('edge'):
                    # Begin just inside the scarf or hat, wherever its rim runs. Flattened clay counts as flesh 1.
                    size = np.linalg.norm(np.diff(pts, axis=0), axis=1).sum()
                    start = max(start, t[np.argmax(self.skin.read(pts)['flesh'] > .85)]-spec['edge']/size)
                span = np.linspace(start, end, long)
                far = np.maximum(span-1., 0.)*(long-1)
                # The root end comes down to the scalp.
                gap = self.skin.read(pts[:1])
                pts = pts-gap['n']*np.clip(gap['height'], 0., 14.)[:, None]*(1.-ease(t/spec.get('land', .16)))[:, None]
                pts = np.stack([np.interp(span, t, pts[:, m]) for m in range(3)], 1) + along[-1]*far[:, None]*np.linalg.norm(pts[-1]-pts[-2])
                top = rng.uniform(*plan['lift'])
                sunk = plan.get('root', -1.5) if start < .05 else -1.
                h = sunk+(top-sunk)*ease(np.linspace(0, 1, long)/plan.get('rise', .12))
                pts = pts+n*h[:, None]
                pts, n = self.clear(pts, n, spec.get('hug', .8)+max(0., top*.5))
                if spec.get('over'):
                    pts = self.climb(pts, away, spec['over'], .6+max(0., top*.5))
                w = rng.uniform(*plan['width'])*np.interp(t, [0., .15, .7, 1.], [.8, 1., 1., .7])
                self.card(rng.choice(kinds), plan.get('layer', kinds[0] if kinds[0] in LAYERS else 'lock'), pts, n, w, lambda t: 0.*t,
                          self.colour(dye, spec.get('grey'), plan.get('vary', .08))*[*[tones[lock]]*3, 1.],
                          roll=rng.normal(0., plan.get('roll', 10.)), crown=plan.get('crown', .1), tag=1,
                          glint=plan.get('glint', 7.), sway=sways[lock])

    @staticmethod
    def soften(n):
        pad = np.pad(n, ((4, 4), (0, 0)), 'edge')
        return np.stack([np.convolve(pad[:, m], np.ones(9)/9, 'valid') for m in range(3)], 1)

    def clear(self, pts, n, least):
        """Keep free hair outside the skin and turn it to lie along a surface it touches."""
        there = self.skin.read(pts)
        close = there['gap'] < 14.
        lack = np.where(close, np.maximum(least-there['height'], 0.), 0.)
        lack[0] = 0.
        push = np.convolve(np.pad(lack, 2, 'edge'), [.1, .2, .4, .2, .1], 'valid')
        push = np.maximum(push, lack)*ease(np.arange(len(pts))/4.)
        pts = pts+there['n']*push[:, None]
        lean = np.exp(-np.maximum(there['height'], 0.)/6.)*close
        return pts, unit(n*(1.-.7*lean)[:, None]+there['n']*(.7*lean)[:, None])

    def climb(self, pts, away, reach, least):
        """Lift free hair over skin or cloth that stands above it, up to reach. Folds hide it from clear()."""
        away = unit(self.soften(self.soften(away)))
        long = np.r_[0., np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
        lift = np.zeros(len(pts))
        for k, near in enumerate(self.skin.tree.query_ball_point(pts, reach+3.)):
            gap = self.skin.fields['p'][near]-pts[k]
            up = gap @ away[k]
            above = (up > -least) & (np.linalg.norm(gap-up[:, None]*away[k], axis=1) < 3.) & (self.skin.fields['n'][near] @ away[k] > .3)
            lift[k] = max(up[above].max()+least, 0.) if above.any() else 0.
        # A steady slope before and after the highest point, or the lock would kink.
        lift = (lift-.45*np.abs(long[:, None]-long)).max(1).clip(0.)
        lift = np.convolve(np.pad(lift, 4, 'edge'), np.ones(9)/9., 'valid')
        return pts+away*(lift*ease(np.arange(len(pts))/3.))[:, None]

    def brow(self, spec):
        """Hairs along a line on the face, given from the nose outward as X, Z, height."""
        rng = self.rng
        line = np.asarray(spec['line'], 'd')
        front = self.skin.fields['n'][:, 1] < -.05
        points = self.skin.fields['p'][front & (self.skin.fields['p'][:, 1] < 90.)]
        tree = cKDTree(points[:, [0, 2]])
        s = np.linspace(0, 1, len(line))
        lean0, lean1 = spec['lean']
        out = np.sign(line[-1, 0]-line[0, 0])
        dye = linear(spec['dye']) if 'dye' in spec else None
        for k in range(spec['count']):
            a = np.clip(((k+rng.random())/spec['count'])**spec.get('even', .9), 0, 1)
            x, z, tall = (np.interp(a, s, line[:, m]) for m in range(3))
            b = rng.beta(1.6, 1.6)
            where = np.array([x, z+(b-.5)*tall]) + rng.normal(0, .5, 2)
            _, near = tree.query(where, k=8)
            q = points[near][np.argmin(points[near][:, 1])]
            _, ridge = tree.query([x, z], k=8)
            if q[1]-points[ridge][:, 1].min() > 9.:
                continue            # It would grow on the forehead behind the ridge.
            # Inner hairs stand up, outer hairs lie along the line, and both edges comb to its middle.
            lean = np.radians(lean0+(lean1-lean0)*a**.8 - (b-.5)*spec.get('comb', 35.) + rng.normal(0, spec.get('stray', 7.)))
            way = np.array([out*np.cos(lean), 0., np.sin(lean)])
            size = rng.uniform(*spec['length'])*np.interp(a, [0, .15, .75, 1.], [.7, 1., 1., .75])
            self.sprout(spec.get('kind', 'brow'), 'brow', q, way, size, rng.uniform(*spec.get('width', (2.6, 4.2))),
                        spec.get('up', (.3, 1.3)), self.colour(dye, spec.get('grey'), .14),
                        spec.get('bend'))

    def ends(self, spec):
        """Vertices where a mass starts and where it is gathered."""
        body, own = self.body, self.own[spec['name']]
        rim = self.border(own)
        goal = rim & pick(body.v, spec.get('goal'))
        for name in spec.get('meets', []):
            goal |= rim & (body.graph @ self.own[name].astype('d') > 0)
        if 'point' in spec:
            goal |= own & pick(body.v, spec['point'])
        root = rim
        if 'root' in spec:
            root = pick(body.v, spec['root']) & (own if spec.get('grow') == 'all' else rim)
        return root & ~goal, goal

    # Everything ----------------------------------------------------------------

    def seed(self, name):
        """Every part has its own random numbers, so tuning one leaves the others as they were."""
        self.rng = np.random.default_rng([5021, self.body.i, crc32(name.encode())])

    def solve(self):
        body = self.body
        self.fields = {}
        for spec in self.spec.get('masses', []):
            spec = {**({'tone': self.spec['tone']} if 'tone' in self.spec else {}), **spec}
            own = self.own[spec['name']]
            root, goal = self.ends(spec)
            normal = body.smooth(self.normal, own, 5)
            mass = Mass(body, spec, self.fair, unit(normal), own, root, goal, self.new)
            if spec.get('airy'):
                far, _ = cKDTree(self.fair[self.border(own)]).query(mass.fields['p'])
                mass.rim = ease(far/spec['airy'])
            self.seed(spec['name']+' locks')
            mass.part(self.fair[root], self.rng)
            self.seed(spec['name'])
            self.fields[spec['name']] = mass, root
            for plan in spec['layers']:
                kind = plan['kind'][0] if isinstance(plan['kind'], list) else plan['kind']
                self.comb(mass, plan.get('layer', kind if kind in LAYERS else 'fly' if kind == 'wire' else 'lock'), plan)
            for k, plan in enumerate(spec.get('hairline', [])):
                self.seed(f"{spec['name']} hairline {k}")
                self.hairline(mass, root, plan)
        for spec in self.spec.get('sheets', []):
            self.seed(spec['name'])
            self.sheet(spec)
        for k, spec in enumerate(self.spec.get('brows', [])):
            self.seed(f'brow {k}')
            self.brow(spec)
        return self

    def shade_scalp(self):
        """How much of each vertex is hair, for the maps: 0 skin, 1 the dark mass under the cards."""
        body = self.body
        cover = np.zeros(len(body.v))
        bare = pick(self.new, self.spec.get('bare')) | pick(body.v, self.spec.get('bare_before'))
        for spec in self.spec.get('masses', []) + self.spec.get('lumps', []):
            own = self.own[spec['name']]
            edge = body.away(self.new, ~self.any & body.rings(own, 1), 30.)
            cover[own] = (spec.get('cover', 1.)*ease((edge+2.)/spec.get('fade', 9.)))[own]
        for spec in self.spec.get('masses', []) + self.spec.get('lumps', []):
            if spec.get('blend'):
                # The hair fades out on the skin, not on its own last millimetres.
                own = self.own[spec['name']]
                beyond = body.away(self.new, own, 30.)
                cover = np.where(own, np.maximum(cover, .8), np.where(self.any, cover, np.maximum(cover, .8*ease(1.-beyond/spec['blend']))))
        cover[bare] = 0.
        for _ in range(3):
            cover = .5*cover+.5*(body.mean @ cover)
        return cover

    @staticmethod
    def shorten(card, gap, deepest=5.5, least=3):
        """Cut the root end of a card where it runs deep under the skin. Nobody sees that part."""
        depth = -gap[np.arange(len(gap)), np.abs(gap).argmin(1)]
        first = int(np.argmax(depth <= deepest))
        if depth[0] > deepest and 0 < first <= len(depth)-least:
            share = (depth[first-1]-deepest)/(depth[first-1]-depth[first])
            for key in ('p', 'n', 'uv'):
                rows = card[key]
                start = rows[first-1]+(rows[first]-rows[first-1])*share
                card[key] = np.concatenate([start[None], rows[first+(share > .75):]])
            card['n'] = unit(card['n'])
            begin = gap[first-1]+(gap[first]-gap[first-1])*share
            gap = np.concatenate([begin[None], gap[first+(share > .75):]])
            card['rows'], card['root'] = len(card['p']), card['p'][0].mean(0)
        return card['p'], card['n'], gap

    @staticmethod
    def bridges(row):
        """Whether a card leaves the skin between two ends that lie on it. row: its least distance in every row."""
        return len(row) > 2 and max(row[0], row[-1]) < 4. and row[1:-1].max() > 12.

    @staticmethod
    def turned_over(p, n):
        """Whether a square of a card, or one half of it, faces against its own normals."""
        a, b, c, d = p[:-1, :-1], p[:-1, 1:], p[1:, 1:], p[1:, :-1]
        na, nb, nc, nd = n[:-1, :-1], n[:-1, 1:], n[1:, 1:], n[1:, :-1]
        # hair.py turns each square by the mean of its normals. No half of it may then face against its own,
        # whichever diagonal an exporter cuts along.
        way_up = np.sign((np.cross(b-a, c-a)*(na+nb+nc+nd)).sum(2))
        halves = ((a, b, c, na+nb+nc), (a, c, d, na+nc+nd), (a, b, d, na+nb+nd), (b, c, d, nb+nc+nd))
        return min(((np.cross(q-o, r-o)*m).sum(2)*way_up).min() for o, q, r, m in halves) <= 0.

    @classmethod
    def fault(cls, p, n, gap, fine, own):
        """The first rule of the standard that a card breaks, or None. fine: a hair of the hairline. own: the person sets how deep roots go."""
        root = gap[0]
        # Right at an edge the sign of a distance is a guess. A fine hair is never sunk on purpose, so there any distance counts.
        if np.abs(root).min() > .95 and (root.max() > 0. or fine):
            return 'off the skin'
        if own and np.abs(root).min() > 1.5:
            return 'too deep'
        if gap.max() < -.2 or (gap.max(1) < -10.).mean() > .4:
            return 'buried'
        if cls.bridges(gap.min(1)):
            return 'bridging'
        way = unit(np.diff(p.mean(1), axis=0))
        if (way[1:]*way[:-1]).sum(1).min(initial=1.) < -.5 or cls.turned_over(p, n):
            return 'folded'
        return None

    def sound(self):
        """Leave out cards that fail the standard: a root off the skin, a card under the skin, across a gap, or folded on itself."""
        exact = core.first_pass('hair_check').proximity
        points = np.concatenate([c['p'].reshape(-1, 3) for c in self.cards])
        corner = self.new[self.body.tri]
        corner = corner[((corner.max(1) > points.min(0)-50.) & (corner.min(1) < points.max(0)+50.)).all(1)]*.001
        gaps = np.split(exact(points*.001, corner), np.cumsum([c['rows']*c['rails'] for c in self.cards])[:-1])
        keep, lost = [], {'off the skin': 0, 'too deep': 0, 'buried': 0, 'bridging': 0, 'folded': 0}

        # Unless a person says otherwise, hidden root ends may stay up to 6 mm under the skin.
        own = 'deepest' in self.spec
        deepest, enough = (self.spec['deepest'], self.spec['deepest']+.1) if own else (5.5, 6.)

        for card, gap in zip(self.cards, gaps):
            p, n = card['p'], card['n']
            gap = gap.reshape(p.shape[:2])
            if card['tag'] and self.bridges(gap.min(1)) and gap[-1].min() > -2.:
                # The tip of a free lock, tail or beard hangs clear of the skin or cloth under it.
                away = self.skin.read(p[-1:].mean(1))['n'][None]
                p += away*((6.-gap[-1].min())*ease((np.linspace(0., 1., len(p))-.55)/.45))[:, None, None]
                gap = exact(p.reshape(-1, 3)*.001, corner).reshape(p.shape[:2])
            for _ in range(12 if own else 4):
                before = card['p']
                p, n, gap = self.shorten(card, gap, deepest, 2 if own else 3)
                if card['p'] is before:
                    break
                # The depth does not fall evenly between two rows, so a long first row can need another cut.
                root = exact(p[0]*.001, corner)
                if np.abs(root).min() <= enough:
                    break
                gap[0] = root
            fault = self.fault(p, n, gap, card['layer'] == LAYERS.index('hairline'), own)
            if fault:
                lost[fault] += 1
            else:
                keep.append(card)
        self.cards = keep
        return {k: v for k, v in lost.items() if v}

    def save(self):
        lost = self.sound()
        FOLDER.mkdir(parents=True, exist_ok=True)
        size = np.array([(c['rows'], c['rails']) for c in self.cards], 'i')
        region = np.zeros(len(self.body.v), 'b')
        for k, own in enumerate(self.own.values()):
            region[own] = k+1
        flat = lambda key: np.concatenate([c[key].reshape(-1, c[key].shape[-1]) for c in self.cards]).astype('f')
        part = FOLDER / f'{self.body.i:02d}.{os.getpid()}.part.npz'
        np.savez_compressed(
            part, nose=self.body.nose, height=self.body.height,
            tri=self.body.tri.astype('i'), old=self.body.v.astype('f'), new=self.new.astype('f'), region=region, cover=self.shade_scalp().astype('f'),
            names=np.array(list(self.own)), weld=np.where(self.shut, self.weld, -1), size=size, p=flat('p'), n=flat('n'), uv=flat('uv'),
            dye=np.array([c['dye'] for c in self.cards], 'f'), root=np.array([c['root'] for c in self.cards], 'f'),
            layer=np.array([c['layer'] for c in self.cards], 'b'), rank=np.array([c['rank'] for c in self.cards], 'f'),
            tag=np.array([c['tag'] for c in self.cards], 'b'))
        part.replace(path(self.body.i))     # Another build may be reading the old file.
        tri = 2*(size[:, 0]-1)*(size[:, 1]-1)
        layer = np.array([c['layer'] for c in self.cards])
        return {name: (int((layer == k).sum()), int(tri[layer == k].sum())) for k, name in enumerate(LAYERS)}, int(tri.sum()), lost


def curve(s, y, at):
    """Catmull-Rom through uneven knots."""
    m = np.gradient(y, s)
    j = np.clip(np.searchsorted(s, at, 'right')-1, 0, len(s)-2)
    h = s[j+1]-s[j]
    u = (at-s[j])/h
    return ((1+2*u)*(1-u)**2*y[j] + u*(1-u)**2*h*m[j] + u*u*(3-2*u)*y[j+1] + u*u*(u-1)*h*m[j+1])


def path(i):
    return FOLDER / f'{i:02d}.npz'


def solve(i):
    start = time.time()
    groom = Groom(i).solve()
    layers, total, lost = groom.save()
    print(f'GROOM {i:02d} {total} triangles, cards and triangles by layer {layers}, left out {lost or "none"}, {time.time()-start:.0f} s', flush=True)
    return groom


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids', type=int, nargs='+', required=True)
    for number in ap.parse_args().ids:
        solve(number)
