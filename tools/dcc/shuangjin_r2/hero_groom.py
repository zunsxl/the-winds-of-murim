"""Lay out Hua Yan's loose back hair as cards. Python 3.12.

    python -B hero_groom.py

Each large lock follows one moulded rope of the source. cast/25/locks.json holds its line and width as
traced on a level picture of the ropes: millimetres across and up, seen from `view` degrees round her
(180 is behind her). The depth comes from the ropes themselves. A lock is a tube of wide cards with fine
strands at its edges and ends, and thinner strands cross from lock to lock. Sheets of wide cards lie behind
them and close every gap. Writes Saved/ShuangjinR2/hero/groom.npz in the format of hair_groom.py,
millimetres from the nose, so hair.mesh_of builds every detail level.
"""
import json

import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.spatial import cKDTree

import core
import face_chart as fc
import face_mesh as fm
import hair_atlas
import hero_core as hc
import hero_marks as hm
import hero_part
import hero_roots

STEP = .001                                 # metres in a cell of the depth maps
X0, X1, Z0, Z1 = -.24, .24, .93, 1.56
BASE, LOCK, FLY = range(3)
ease = fc.step


class Depth:
    """How far back a surface reaches, seen from behind, as a smooth map over x and z."""
    def __init__(self, v, tri, soft, nearest=True):
        p = v[tri]
        shape = int((Z1 - Z0)/STEP), int((X1 - X0)/STEP)
        px = np.stack((p[..., 0] - X0, Z1 - p[..., 2]), -1)/STEP - .5
        self.map = np.full(shape, -1e9)
        for j, r, c, w in fc.raster(px, shape):
            np.maximum.at(self.map, (r, c), (p[j, :, 1]*w).sum(1))
        self.seen = self.map > -1e8
        near = distance_transform_edt(~self.seen, return_distances=False, return_indices=True)
        self.map = self.map[tuple(near)]
        self.map = gaussian_filter(self.map, soft)

    def __call__(self, x, z):
        return fc.sample(self.map, (x - X0)/STEP - .5, (Z1 - z)/STEP - .5)


class Side:
    """The moulded hair seen level from one angle: a traced line becomes a line on its surface."""
    def __init__(self, v, tri, angle):
        a = np.radians(angle - 180.)
        self.right, self.near = np.array((-np.cos(a), np.sin(a), 0.)), np.array((np.sin(a), np.cos(a), 0.))
        self.depth = Depth(np.column_stack((v@self.right, v@self.near, v[:, 2])), tri, 1.)

    def __call__(self, x, z, width, calm=6.):
        deep = np.median([self.depth(x + k*width, z) for k in (-.2, -.1, 0., .1, .2)], 0)
        deep = gaussian_filter(deep, calm, mode='nearest')
        return x[:, None]*self.right + deep[:, None]*self.near + z[:, None]*(0., 0., 1.)


def reach(row, thin=22):
    """Outer end of the last run of filled cells that is wider than `thin`."""
    ends = np.flatnonzero(np.diff(np.concatenate(([False], row, [False])).astype(int)))
    starts, ends = ends[::2], ends[1::2]
    wide = ends - starts > thin
    return ends[wide].max() if wide.any() else ends[0]


class Fall:
    """The room between the back and the outline of the moulded hair."""
    def __init__(self, d, part):
        v, tri = d['body_v'].astype('d'), d['body_tri'].astype('i8')
        keep = np.setdiff1d(np.flatnonzero(d['body_slot'] == 0), part)
        keep = keep[v[tri[keep]][..., 2].max(1) < 1.50]
        rope = v[tri[part]]
        self.sides = lambda angle: Side(v, tri[part], angle)
        self.out = Depth(v, tri[part], 9.)
        body = Depth(v, tri[keep], 2.)
        # The nape and upper back lie open under the ropes. Bridge them from the rim.
        rim = v[np.unique(np.concatenate(fm.outline(tri[part])))]
        grid = np.stack(np.meshgrid(np.arange(X0, X1, .004), np.arange(Z0, Z1, .004), indexing='ij'), -1).reshape(-1, 2)
        gap, k = cKDTree(rim[:, [0, 2]]).query(grid, k=12)
        w = 1./(gap + .004)**2
        bridge = ((rim[k, 1]*w).sum(1)/w.sum(1)).reshape(len(np.arange(X0, X1, .004)), -1).T
        bridge = np.repeat(np.repeat(bridge, 4, 0), 4, 1)[::-1][:body.map.shape[0], :body.map.shape[1]]
        inner = body.map
        nape = body.seen & (body.map > -.02)
        inner = np.where(nape, inner, np.maximum(inner, bridge))
        # Hair hangs free below the shoulder blades and does not follow the hollow of the back.
        for r in range(int((Z1 - 1.29)/STEP), len(inner)):
            inner[r] = np.maximum(inner[r], inner[r - 1] - .16*STEP)
        self.body = body
        body.map = gaussian_filter(inner, 5.)
        # Half width of the mass by height on her right and left, without the thin loops that stand off it.
        seen, mid = self.out.seen, int(-X0/STEP)
        self.z = Z1 - (np.arange(len(seen)) + .5)*STEP
        used = seen.sum(1) > 60
        self.half = [gaussian_filter(np.interp(-self.z, -self.z[used], [reach(row)*STEP for row in half[used]]), 10.)
                     for half in (seen[:, mid - 1::-1], seen[:, mid:])]
        self.tip = rope[..., 2].min()
        # The front of the mass beside the neck.
        self.fore = Depth(v*(1., -1., 1.), tri[part], 5.)

    def width(self, z, side):
        """Half width of the mass at height z, on her left for a positive side."""
        return np.interp(-z, -self.z, self.half[int(side > 0)])


def rim_line(d, part):
    """The upper rim under the bun, from her right ear round the back to her left, as points by u from -1 to 1."""
    v, tri = d['body_v'].astype('d'), d['body_tri'].astype('i8')
    p = v[max(fm.outline(tri[part]), key=len)]
    p = p[p[:, 2] > 1.462]
    a = np.arctan2(p[:, 0], p[:, 1] + .02)
    order = np.argsort(a)
    p, a = p[order], a[order]
    grid = np.linspace(a[0], a[-1], 61)
    line = np.stack([gaussian_filter(np.interp(grid, a, c), 1.6, mode='nearest') for c in p.T], 1)
    return np.linspace(-1., 1., 61), line


def dye(d, part):
    """The rose of the moulded hair, linear, and how much it varies."""
    rgb = hero_part.corners(d['body_uv'][part].astype('d'), hero_part.sheet('D'))
    luma = rgb@np.array((.3, .59, .11))
    use = (luma > np.percentile(luma, 35)) & (luma < np.percentile(luma, 90))
    c = np.median(rgb[use], 0)/255.
    return np.where(c > .04045, ((c + .055)/1.055)**2.4, c/12.92)


class Groom:
    def __init__(self, d, part, settings):
        self.s, self.rng, self.loose = settings, np.random.default_rng(2525), np.random.default_rng(77)
        self.fall = Fall(d, part)
        self.u, self.rim = rim_line(d, part)
        self.tint = dye(d, part)*np.array(settings.get('dye', (1., 1., 1.)))
        self.cards = []
        # The kept surface near the rim, to hide every root under it.
        keep = np.setdiff1d(np.flatnonzero(d['body_slot'] == 0), part)
        p = d['body_v'].astype('d')[d['body_tri'][keep]]
        p = p[(p[..., 2].mean(1) > 1.42) & (p[..., 2].mean(1) < 1.56)]
        self.near = cKDTree(p.mean(1))
        self.face = p.mean(1), np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        self.roof = p.reshape(-1, 3)

    def cover(self, p):
        """Depth of a point under the kept surface, in metres. Negative outside."""
        _, k = self.near.query(p, k=6)
        n = self.face[1][k]
        return float(np.median(((self.face[0][k] - p)*n).sum(1)/np.maximum(np.linalg.norm(n, axis=1), 1e-12)))

    def root(self, u, inside):
        p = np.array([np.interp(u, self.u, c) for c in self.rim.T])
        out = np.array((p[0], p[1] + .02, 0.))
        out /= np.linalg.norm(out)
        # Behind the ears the rim runs lower, so those roots start higher, under the gathered hair.
        lift = self.s.get('lift', .022) + .014*ease(.55, .85, abs(u))
        p = p - out*(inside - .001) + (0., 0., lift + .3*inside)
        for _ in range(int(20*ease(.45, .70, abs(u)))): # push in until the end cannot be seen; the bun hides the others
            if self.cover(p) > .003:
                break
            p = p - out*.0015
        return p

    def path(self, u, depth, end, phase, wave, inside, rows=45, long=.225, soon=1., close=.2):
        """One line of hair from under the bun to its tip at height `end`, and the way it faces.

        The mass is an arch over the back: u runs round it from her right side to her left, and
        depth goes from the core, 0, to the outline, 1. It gets there within `soon` of the usual way.
        `close` draws the rows together near the root, where a lock bends most.
        """
        s = np.linspace(0., 1., rows)
        s = (1. - close)*s + close*s*s
        root = self.root(u, inside)
        z = root[2] + (end - root[2])*s
        drop = root[2] - z
        spread = ease(-.02, .17*soon, drop)
        turned = u*np.radians(97.)
        shell = .58 + .42*np.clip(depth, 0., 1.3)
        reach = np.sign(turned)*abs(np.sin(turned))**.85*shell
        side = root[0] + (reach*self.fall.width(z, u) - root[0])*spread
        # The waves shorten a little towards the tip.
        turn = 2.*np.pi*(drop/long + .25*(drop/.45)**2)
        swing = wave*(.25 + .75*ease(.03, .34, drop))*ease(0., .07, drop)
        x = side + swing*np.sin(turn + phase) + .12*swing*np.sin(1.83*turn + 2.1*phase)
        low, high = self.fall.body(x, z) + .0045, self.fall.out(x, z)
        high = np.maximum(high, low + .006)
        middle = self.fall.out(np.zeros(rows), z)
        high = np.maximum(high, middle - .012)
        rise = np.maximum(np.cos(turned), 0.)**.62
        y = np.maximum(low + (high - low)*rise*shell, low)
        y = root[1] + (y - root[1])*ease(-.01, .10*soon, drop)
        for _ in range(9 if soon == 1. else 2):
            y[1:-1] = .5*y[1:-1] + .25*(y[:-2] + y[2:])
        y += .55*swing*np.sin(turn + phase + 1.3)
        y += ease(.5, .8, abs(u))*swing*np.sin(turn + phase)            # beside the neck one sees the swing from the side
        y[3:] += gaussian_filter(np.maximum(low[3:] - y[3:], 0.), 1.5, mode='nearest')
        return np.column_stack((x, y, z, np.full(rows, np.sin(turned)), np.full(rows, np.cos(turned))))

    def veil(self, count=19):
        """Hair beside the neck, seen from the front between throat and shoulder."""
        rng = self.rng
        for side in (-1., 1.):
            for k in range(count):
                t = (k + rng.uniform(.2, .8))/count
                root = self.root(side*(.66 + .36*t), .006 + .014*ease(.75, .45, t))     # behind the locks where one sees it from the back
                z = np.linspace(root[2], 1.292 + .012*rng.random(), 15)
                drop = root[2] - z
                x = root[0] + (side*(.026 + (.20 + .65*t)*self.fall.width(z, side)*.75) - root[0])*ease(-.01, .09, drop)
                x = x + side*.003*np.sin(38.*drop + rng.uniform(0., 6.28))
                y = -self.fall.fore(x, z) + .004 + .008*rng.random()
                y = np.minimum(y, self.fall.body(x, z) + .003)      # never out through the back
                y = np.where(z < 1.365, np.maximum(y, self.fall.body(x, z) + .004), y)
                y = root[1] + (y - root[1])*ease(-.01, .05, drop)
                for _ in range(4):
                    y[1:-1] = .5*y[1:-1] + .25*(y[:-2] + y[2:])
                line = np.column_stack((x, y, z, np.full(15, side*.45), np.full(15, -.9)))
                self.card(line, rng.uniform(.020, .027), 'base', BASE, .85 if t > .4 else None, rng.normal(0., .15), taper=.9, front=True)

    def mend(self):
        """Short cards along measured points, over a place under the bun that no lock covers. They run on along the lock
        below and sink into it one after the other, so that no row of ends shows."""
        for line in self.s.get('mend', []):
            q = np.array(line, 'd')*.001
            at = np.concatenate(([0.], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))))
            p = CubicSpline(at, q)(np.linspace(0., at[-1], max(12, round(at[-1]/.006))))
            away = p[:, :2]/np.linalg.norm(p[:, :2], axis=1, keepdims=True)
            self.card(np.column_stack((p, away)), .0125, 'base', BASE, self.loose.uniform(.94, 1.), taper=.45, placed=True)

    def baby(self, count=28):
        """Fine hairs that lie on the skin behind each ear and cover the line where the locks come out."""
        rng = self.rng
        for side in (-1., 1.):
            for k in range(count):
                u = side*(.72 + .33*(k + rng.uniform(.1, .9))/count)
                p = np.array([np.interp(u, self.u, c) for c in self.rim.T]) + (0., 0., rng.uniform(.002, .007))
                near = self.near.query(p, k=6)[1]
                n = self.face[1][near].sum(0)
                p = p + n/np.linalg.norm(n)*(self.cover(p) + .0012)
                line = self.path(u, rng.uniform(.88, 1.0), 1.33 + rng.uniform(0., .08), 4.*abs(u) + rng.normal(0., .25),
                                 .011, .005, 15, long=.19, soon=.45, close=.4)
                # From its own place on the skin it falls to the way of the locks, and never climbs back.
                z = p[2] + (line[-1, 2] - p[2])*np.linspace(0., 1., 15)**1.3
                own = np.stack([np.interp(-z, -line[:, 2], c) for c in line.T], 1)
                own[:, :3] += (p - own[0, :3])*(1. - ease(0., .06, p[2] - z))[:, None]
                line = own
                self.card(line, rng.uniform(.005, .009), 'fly' if k % 3 else 'lock', FLY, rng.uniform(.72, .86),
                          rng.normal(0., .2), taper=.35)

    def card(self, line, width, kind, layer, shade, twist=0., taper=.55, bow=.12, front=False, placed=False):
        """A ribbon along a line, curved like the head under it. Narrow kinds have two rails, wide ones three."""
        rows = len(line)
        s = np.linspace(0., 1., rows)
        line, facing = line[:, :3], line[:, 3:]
        along = np.gradient(line, axis=0)
        along /= np.linalg.norm(along, axis=1, keepdims=True)
        out = np.column_stack((facing[:, 0]*1.1, facing[:, 1].clip(-1. if front else .12), np.full(rows, .10)))
        out += np.stack((np.sin(twist + 2.2*s*np.sign(twist)), 0*s, 0*s), 1)*(abs(twist)*ease(.04, .25, s))[:, None]
        out -= (out*along).sum(1, keepdims=True)*along
        out /= np.linalg.norm(out, axis=1, keepdims=True)
        across = np.cross(out, along)
        half = width*.5*(ease(-.25, .10, s)*(1. - (1. - taper)*ease(.45, 1., s)))
        rail = np.linspace(-1., 1., 3 if kind == 'base' else 2)
        p = line[:, None] + across[:, None]*(half[:, None]*rail)[..., None] \
            - out[:, None]*(half[:, None]*abs(rail)*bow*2.)[..., None]
        self.lay(p, out[:, None] + across[:, None]*(rail*.3)[:, None], s, kind, layer, shade, front, placed)

    def tuck(self, p, hidden):
        """Push every row above the rim under the gathered hair, so that no root sticks out through it.

        Beside the bun the gathered hair is in plain view, so a `hidden` root stays under it down to the rim.
        """
        bearing = lambda q: np.arctan2(q[..., 0], q[..., 1] + .02)
        push, way = np.zeros(len(p)), np.zeros((len(p), 3))
        for k, row in enumerate(p[:len(p)//2].copy()):
            rim = np.interp(bearing(row), bearing(self.rim), self.rim[:, 2])
            at = abs(np.interp(bearing(row.mean(0)), bearing(self.rim), self.u))
            inward = -(row.mean(0) + (0., .02, 0.))*(1., 1., 0.)
            inward /= np.linalg.norm(inward)
            way[k] = inward
            free = -.002 if hidden and .30 < at < .80 else .008
            if (row[:, 2] < rim + free).all() or row[:, 1].min() < -.02:
                continue
            for _ in range(20):
                if min(self.cover(q) for q in row) > .001:
                    break
                row += inward*.0015
                push[k] += .0015
        # One row alone never leaves the line of its card.
        push[1:-1] = np.median((push[:-2], push[1:-1], push[2:]), 0)
        # The rows above and below follow and come out again slowly, or the card would step out square.
        for k in range(len(p)//2, 0, -1):
            gone = np.linalg.norm(p[k].mean(0) - p[k - 1].mean(0))
            follow = push[k]*(1. - gone/.03)
            if follow > push[k - 1]:
                push[k - 1], way[k - 1] = follow, way[k]
        for k in range(1, len(p)):
            gone = np.linalg.norm(p[k].mean(0) - p[k - 1].mean(0))
            follow = push[k - 1]*(1. - gone/.03)
            if follow > push[k]:
                push[k], way[k] = follow, way[k - 1]
        return p + (way*push[:, None])[:, None]

    def lay(self, p, n, s, kind, layer, shade, thin_root=False, placed=False):
        """Store a grid of points, rows by rails, with a random lane of the strand sheet on it.

        `thin_root` turns the lane round, for a card that leaves the skin in plain view: its strands start one by one.
        A `placed` card stays exactly where it is.
        """
        n = n/np.linalg.norm(n, axis=2, keepdims=True)
        p = p if placed else self.tuck(p, layer != FLY and not thin_root)
        n = outer(p, n, .4)
        lanes = hair_atlas.lanes(kind)
        left, right, top, low = lanes[self.rng.integers(len(lanes))]
        if thin_root:
            top, low = low, top + .12*(low - top)       # short of the lane's root, or a reader takes the tip for the root
        if self.rng.random() < .5:
            left, right = right, left
        rail = np.linspace(0., 1., p.shape[1])
        uv = np.stack(np.broadcast_arrays(left + (right - left)*rail[None], top + (low - top)*s[:, None]), -1)
        # The sheet next to the neck only shows from the front, in shadow, where the study was a warm red-brown.
        tone = self.tint*shade if shade else np.array(self.s.get('inner', (1., .6, .55)))
        tone = tone*np.exp(self.rng.normal(0., .03))
        tone = tone/max(1., tone.max())                 # vertex colours of the engine end at 1
        self.cards.append(dict(p=p, n=n, uv=uv, layer=layer, dye=np.append(tone, 0.), root=p[0].mean(0), placed=placed))

    def tube(self, trace):
        """Middle line of a traced lock from its hidden root to its tip, with the frame and half axes at every point."""
        q = np.array([(*k, 0.)[:4] for k in trace['line']], 'd')*.001
        at = np.concatenate(([0.], np.cumsum(np.linalg.norm(np.diff(q[:, :2], axis=0), axis=1))))
        t = np.linspace(0., at[-1], 160)
        x, z = CubicSpline(at, q[:, 0])(t), CubicSpline(at, q[:, 1])(t)
        width, sink = PchipInterpolator(at, q[:, 2])(t), PchipInterpolator(at, q[:, 3])(t)
        side = self.fall.sides(trace['view'])
        p = side(x, z, width, trace.get('calm', 6.))        # `calm` evens the depth out where other ropes cross
        drop = p[0, 2] - p[:, 2]
        # The hair leaves the bun as one broad sheet and parts into locks further down.
        half = .5*width*(trace.get('swell', 1.12) + trace.get('fan', .45)*ease(.13, .03, drop))
        thick = .5*width*(.95 - .27*ease(.012, .034, width))        # thin locks are round, broad ones a little flat
        thick = thick*(.5 + .5*ease(.05, .17, drop))
        p = p + side.near*(trace.get('proud', .003) - thick - gaussian_filter(sink, 6., mode='nearest'))[:, None]
        # Start under the gathered hair, at the nearest place on its rim.
        u = self.u[np.linalg.norm(self.rim - p[0], axis=1).argmin()]
        root = self.root(u, .010)
        first = int(np.argmax(p[:, 2] < min(p[0, 2], root[2] - .022) - .030))
        steps = np.linspace(0., 1., first + 1, endpoint=False)[:, None]
        bend = root + (0., 0., -.02) + (p[0] - root)*.3
        p[:first + 1] = (1. - steps)**2*root + 2.*steps*(1. - steps)*bend + steps**2*p[first + 1]
        p = np.stack([gaussian_filter(c, 2.5, mode='nearest') for c in p.T], 1)
        p[0] = root
        far = np.linalg.norm(np.diff(p, axis=0, prepend=p[:1]), axis=1).cumsum()        # even steps from here on
        even = np.linspace(0., far[-1], len(p))
        p = np.stack([gaussian_filter(np.interp(even, far, c), 3., mode='nearest') for c in p.T], 1)
        half, thick = np.interp(even, far, half), np.interp(even, far, thick)
        along = np.gradient(p, axis=0)
        along /= np.linalg.norm(along, axis=1, keepdims=True)
        out = side.near + 1.5*np.column_stack((p[:, 0], p[:, 1] + .03, 0.*even))/np.hypot(p[:, 0], p[:, 1] + .03)[:, None]
        out -= (out*along).sum(1, keepdims=True)*along
        out = np.stack([gaussian_filter(c, 5., mode='nearest') for c in out.T], 1)
        out /= np.linalg.norm(out, axis=1, keepdims=True)
        return dict(p=p, along=along, out=out, side=np.cross(out, along), a=half, b=thick, fall=even, u=u,
                    under=trace.get('under', 0.))                       # metres a lock starts behind its neighbours

    def bridge(self, first, second, high, low, end, width):
        """A flat strand that starts in one lock and crosses over to another between two heights."""
        z = np.linspace(first['p'][0, 2], end, 160)
        level = lambda lock, key: np.stack([np.interp(-z, np.maximum.accumulate(-lock['p'][:, 2]), c) for c in lock[key].T], 1)
        go = ease(high, low, z)[:, None]
        rise = ease(z[0], z[0] - .06, z)[:, None]           # on top of the locks, but under the bun at the root
        one, two = (level(k, 'p') + level(k, 'out')*np.interp(-z, np.maximum.accumulate(-k['p'][:, 2]), k['b'])[:, None]*rise
                    for k in (first, second))
        p = one + (two - one)*go
        p[:, 2] = z
        p = np.stack([gaussian_filter(c, 5., mode='nearest') for c in p.T], 1)
        along = np.gradient(p, axis=0)
        along /= np.linalg.norm(along, axis=1, keepdims=True)
        out = level(first, 'out')*(1. - go) + level(second, 'out')*go
        out -= (out*along).sum(1, keepdims=True)*along
        out /= np.linalg.norm(out, axis=1, keepdims=True)
        fall = np.linalg.norm(np.diff(p, axis=0, prepend=p[:1]), axis=1).cumsum()
        a = .5*width*(1. - .6*ease(.6, 1., np.linspace(0., 1., 160)))
        return dict(p=p, along=along, out=out, side=np.cross(out, along), a=a, b=.5*a, fall=fall, u=first['u'])

    def wrap(self, lock, phi, span, lift, rows, ends, kind, layer, shade):
        """One card on the tube: `phi` is its place round the lock at every point and `span` half its angle there."""
        # Rows lie closer where the lock bends.
        n = len(lock['p'])
        lo, hi = ends[0]*(n - 1), ends[1]*(n - 1)
        bend = np.linalg.norm(np.gradient(lock['along'], axis=0), axis=1)
        bend = gaussian_filter(bend, 3.)
        pace = bend + self.s.get('even', .3)*bend.mean()
        gone = np.interp(np.linspace(lo, hi, 200), np.arange(n), np.cumsum(pace))
        at = np.interp(np.linspace(gone[0], gone[-1], rows), gone, np.linspace(lo, hi, 200))
        take = lambda c: np.stack([np.interp(at, np.arange(n), k) for k in c.T], -1) if c.ndim == 2 else np.interp(at, np.arange(n), c)
        rail = np.linspace(-1., 1., 3 if kind == 'base' else 2)
        # A strand that starts in the open starts thin, but never as a point: a face without area turns its dark side out.
        point = .15 + .85*ease(0., .16, (at - lo)/(hi - lo)) if ends[0] > 0. else 1.
        angle = take(phi)[:, None] + (take(span)*point)[:, None]*rail
        a, b, grow = take(lock['a'])[:, None], take(lock['b'])[:, None], take(lift)[:, None]
        side, out = take(lock['side'])[:, None], take(lock['out'])[:, None]
        p = take(lock['p'])[:, None] + side*(a*np.sin(angle)*grow)[..., None] + out*(b*np.cos(angle)*grow)[..., None]
        normal = side*(np.sin(angle)*b)[..., None] + out*(np.cos(angle)*a)[..., None]
        normal /= np.linalg.norm(normal, axis=2, keepdims=True)
        # No root may show: push it in under the kept surface. The bun hides the others.
        if ends[0] == 0.:
            push, most = 0., .014*ease(.30, .45, abs(lock['u']))
            above = p[p[..., 2] > lock['p'][0, 2] - .016]
            while push < most and min(self.cover(q - out[0, 0]*push) for q in above) < .0015:
                push += .0015
            push += lock.get('under', 0.)
            p = p - out[0]*push*(1. - ease(.02, .06, take(lock['fall'])))[:, None, None]
        self.lay(p, normal + .35*out, (at - lo)/(hi - lo), kind, layer, shade)

    def bundle(self, trace):
        """A large lock: a core, wide cards round it, and fine strands at the edges and ends."""
        rng, n = self.rng, 160
        lock = self.tube(trace)
        s = np.linspace(0., 1., n)
        flat = np.ones(n)
        wide = lock['a'].max()
        tone = np.exp(rng.normal(0., .05))
        turn = np.radians(rng.choice((-1., 1.))*rng.uniform(15., 40.))
        arc = np.hypot(lock['a'], lock['b'])
        roam = lambda size: size*np.sin(6.28*(rng.uniform(.7, 1.5)*s + rng.random()))
        self.wrap(lock, 0.*s, 1.35*flat, .55*flat, 13, (.09, .80), 'base', BASE, .88*tone)       # from where its own cards cover it
        around = trace.get('around', 210.)                  # degrees of the lock that can be seen
        count = round(around/(36. if wide > .015 else 60.))
        for k in rng.permutation(count):
            last = 1. - 1.7*(1. - rng.uniform(.88, 1.))
            phi = np.radians(around*((k + .5)/count - .5)) + turn*(s - .35) + roam(.16)
            lift = 1. + rng.uniform(-.10, .08) + .40*abs(rng.normal())*ease(.55, 1., s)     # the lock opens towards its tip
            lift = lift*(1. - .2*ease(np.radians(95.), np.radians(125.), abs(phi)))     # or its dark inside shows past the edge
            self.wrap(lock, phi, np.radians(around/count*rng.uniform(.70, .88))*flat, lift, self.s.get('rows', 34),
                      (0., 1. if k == count//2 else last), 'base', BASE, tone*np.exp(rng.normal(0., .04)))
        for k in range(trace.get('fine', self.s.get('fine', 6))):
            edge = rng.choice((-1., 1.))*rng.uniform(.9, 1.9) if k % 3 else rng.uniform(-.8, .8)
            phi = edge + turn*(s - .35) + roam(.35)
            lift = 1.05 + rng.uniform(0., .12) + rng.uniform(.1, .9)*ease(.45, 1., s)
            start = 0. if k % 2 else rng.uniform(.28, .50)
            self.wrap(lock, phi, (rng.uniform(.0016, .0030)/arc).clip(0., .6), lift, 28, (start, rng.uniform(.88, 1.)),
                      'lock', LOCK, tone*rng.uniform(.95, 1.12))
        for _ in range(trace.get('fly', self.s.get('fly', 3))):
            phi = rng.uniform(-2., 2.) + roam(1.2)
            lift = 1.1 + rng.uniform(.2, .9)*ease(.1, .8, s)
            self.wrap(lock, phi, (.0025/arc).clip(0., .6), lift, 22, (rng.choice((0., rng.uniform(.3, .5))), 1.), 'fly', FLY, tone*1.1)
            self.cards[-1]['drop'] = trace.get('bare', False)       # no flying hair along the outline of this lock
        self.fray(lock, tone, trace.get('fray', self.s.get('fray', 6)))
        return lock

    def fray(self, lock, tone, count):
        """Fine strands that leave the edges of a lock on their own way and split its end."""
        usual, self.rng = self.rng, self.loose          # so that a change here leaves every other card in place
        rng, s = self.rng, np.linspace(0., 1., 160)
        arc = np.hypot(lock['a'], lock['b'])
        for k in range(count):
            side, tip = (-1.)**k, k % 3 == 2
            start = rng.uniform(.62, .78) if tip else rng.uniform(.12, .60)
            end = min(1., start + rng.uniform(.30, .45))
            go = ease(start, end, s)
            phi = side*(rng.uniform(.3, 1.) if tip else rng.uniform(1.1, 1.6)) + side*rng.uniform(.0, .5)*go
            away = rng.uniform(.004, .013)*go*(1. + .35*np.sin(6.28*(1.4*s + rng.random())))      # metres off the lock
            self.wrap(lock, phi, (rng.uniform(.0009, .0018)/arc).clip(0., .7)*(1. - .4*go), 1.04 + away/np.maximum(arc, .003),
                      13, (start, end), 'lock' if k % 2 else 'fly', LOCK if k % 2 else FLY, tone*rng.uniform(.98, 1.12))
        self.rng = usual

    def walls(self, count=4):
        """Cards that face sideways under the bun, where one would look in behind the middle locks from the side."""
        for side in (-1., 1.):
            for k in range(count):
                line = self.path(side*(.34 + .06*k), .8 - .25*k, 1.25, self.rng.uniform(0., 6.28), .004, .004 + .007*k, rows=11, soon=.45)
                line[:, 3:] = side, .15
                self.card(line, .030, 'base', BASE, 1., self.rng.normal(0., .1))

    def cross(self, locks):
        """Strands that leave one lock and join its neighbour, so that the locks lie in each other."""
        rng, s, flat = self.rng, np.linspace(0., 1., 160), np.ones(160)
        order = sorted(locks, key=lambda k: -np.interp(-1.42, -k['p'][:, 2], k['p'][:, 0]))
        for k in range(self.s.get('bridges', 12)):
            i = k % (len(order) - 1)
            pair = [order[i], order[i + 1]]
            if k % 2:
                pair.reverse()
            high = rng.uniform(1.33, 1.44)
            lock = self.bridge(*pair, high, high - rng.uniform(.07, .13), rng.uniform(1.06, 1.20), rng.uniform(.012, .020))
            tone = np.exp(rng.normal(0., .05))
            for j in (-1., 0., 1.):
                self.wrap(lock, 1.25*j + .15*np.sin(6.28*(s + rng.random())), rng.uniform(.65, .75)*flat,
                          1.05 + .15*rng.random()*flat, 28, (0., rng.uniform(.9, 1.)), 'base', BASE, tone)
            for side in (-1., 1.):
                self.wrap(lock, side*rng.uniform(1.1, 1.7) + .3*np.sin(6.28*(s + rng.random())), .3*flat,
                          1.1 + rng.uniform(.1, .7)*ease(.4, 1., s), 26, (0., 1.), 'lock', LOCK, tone)

    def grow(self):
        rng, tip = self.rng, self.fall.tip
        # Two sheets of wide cards against the back close every gap, and a third lies close under the locks.
        around = lambda n, most: most*(2.*(np.arange(n) + rng.uniform(.2, .8, n))/n - 1.)
        for depth, places, shade, inside in ((-.55, around(24, 1.05), None, .022), (.1, around(24, 1.05), .95, .018),
                                             (.75, around(20, .62), 1., .015)):
            for u in places:
                line = self.path(u, depth, tip + .075 + .04*abs(u) + 1.7*rng.uniform(0., .06), rng.uniform(0, 6.28), .0045, inside,
                                 rows=13, soon=.45 if depth > .5 else 1.)
                self.card(line, rng.uniform(.026, .034), 'base', BASE, shade, rng.normal(0., .12))
        # Seen from the front these cards are her hair behind the ear, so they swing together in broad waves.
        # The last ones leave the skin below the ear in plain view and start strand by strand.
        count = 13
        for side in (-1., 1.):
            for k in range(count):
                u = side*(.55 + .50*(k + rng.uniform(.3, .7))/count)
                line = self.path(u, .86 - .10*(k % 2), tip + .08 + rng.uniform(0., .08), 4.*abs(u), .011, .006 + .008*ease(.85, .72, abs(u)), rows=21, long=.19,
                                 soon=.45, close=.5)
                self.card(line, rng.uniform(.022, .028), 'base', BASE, rng.uniform(.76, .88), side*.12, front=abs(u) > .80)
        self.walls()
        locks = [(trace, self.bundle(trace)) for trace in core.settings(hm.I, 'locks')]
        self.cross([lock for trace, lock in locks if trace['view'] == 180 and 'loop' not in trace['name']])

    def over_shoulder(self, d):
        """Two flat strips on each side ran from the ear over the shoulder. Fine locks follow the same lines."""
        every = [line for line, _ in strips(d)]
        for side in (-1., 1.):
            ear = next(q for q in every if q[0, 0]*side > .06 and 1.48 < q[0, 2] < 1.50 and q[0, 1] < -.03)
            back = next(q for q in every if q[0, 0]*side > .06 and 1.43 < q[0, 2] < 1.45 and q[0, 1] < 0.)
            # Below the shoulder the strip by the ear turned into the skin, so it joins the one behind it.
            joined = np.vstack((ear[ear[:, 2] > 1.40], back[back[:, 2] < 1.335]))
            # The strip behind began in the open, on top of the moulded hair. Now it starts under the gathered hair.
            back = np.vstack((self.root(side*.88, .008), back[back[:, 2] < 1.425]))
            for line, count in ((resample(joined), 6), (resample(back, 25), 8)):
                for j in range(count):
                    s = np.linspace(0., 1., len(line))
                    own = np.column_stack((line, np.full(len(line), side*.85), np.full(len(line), .5)))
                    own[:, 1] += self.rng.normal(.002, .0045)*(1. - .4*s)
                    own[:, 0] += side*abs(self.rng.normal(0., .0022))*ease(0., .15, s)
                    own[:, 1] += .0035*np.sin(7.*s + self.rng.uniform(0, 6.28))*s
                    own[:, 2] += self.rng.uniform(-.012, .012)*s
                    fine = j >= count - 2
                    self.card(own, self.rng.uniform(.004, .006) if fine else self.rng.uniform(.007, .012),
                              'fly' if fine else 'lock', FLY if fine else LOCK, self.rng.uniform(.88, 1.12),
                              self.rng.normal(0., .35), taper=.5)

    def light(self, size, p, n, cell=.0015, near=.0015, far=.009):
        """How much of the sky over each point other cards leave open, 0 to 1. Dark between the locks, light on them.

        Every direction gets a depth map of all cards. A point is open where nothing lies more than `far` in front of it.
        """
        count = len(p)
        start = np.cumsum(size[:, 0]*size[:, 1]) - size[:, 0]*size[:, 1]
        at = [k + np.arange(a*b).reshape(a, b) for k, (a, b) in zip(start, size)]
        quads = np.concatenate([np.stack((i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]), -1).reshape(-1, 4) for i in at])
        tri = np.vstack((quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]))
        tri = np.vstack((tri, count + np.arange(len(self.roof)).reshape(-1, 3)))     # the gathered hair shades them too
        p = np.vstack((p, self.roof))
        k = np.arange(40) + .5                          # even directions over a ball
        up, turn = 1. - 2.*k/40, np.pi*(1. + 5**.5)*k
        ways = np.stack((np.cos(turn)*np.sqrt(1. - up*up), np.sin(turn)*np.sqrt(1. - up*up), up), 1)
        seen, total = np.zeros(count), np.full(count, 1e-6)
        for way in ways:
            right = np.cross(way, (0., 0., 1.))
            right /= np.linalg.norm(right)
            flat = np.stack((p@right, p@np.cross(right, way)), 1)
            flat = (flat - flat.min(0))/cell + 1.
            deep = p@way
            top = np.full(np.ceil(flat.max(0)).astype(int)[::-1] + 2, -1e9)
            for j, r, c, w in fc.raster(flat[tri], top.shape):
                np.maximum.at(top, (r, c), (deep[tri[j]]*w).sum(1))
            c, r = flat[:count].round().astype(int).T
            weight = np.maximum(n@way, 0.)
            seen += weight*(1. - ease(near, far, top[r, c] - deep[:count]))
            total += weight
        out = seen/total
        for i in at:                                    # calm along each card
            out[i] = gaussian_filter(out[i], (1.2, 0.), mode='nearest')
        return out

    def face_front(self):
        """Beside the neck one sees the cards edge-on or from inside. Their normals turn to the front there, as if the hair were one mass."""
        share = self.s.get('front', .7)
        for c in self.cards:
            p, n = c['p'], c['n']
            near = hc.beside_neck(p)
            if near.max() < .05:
                continue
            goal = np.stack((np.sign(p[..., 0])*.55, np.full(near.shape, -.82), np.full(near.shape, .15)), -1)
            with_it = (n*goal).sum(2)
            if near.mean() > .5 and (with_it*near).sum() < 0.:      # a card that shows its back there is turned round whole
                n, with_it = -n, -with_it
            # What faces the side is lit well from there and stays, except right at the ear.
            aside = np.maximum(ease(.75, .35, n[..., 0]*np.sign(p[..., 0])), ease(.05, .03, p[..., 1]))
            w = (share*near*aside*ease(-.5, 0., with_it))[..., None]
            n = n*(1. - w) + goal*w
            c['n'] = outer(p, n/np.linalg.norm(n, axis=2, keepdims=True), .15)

    def save(self):
        size = np.array([c['p'].shape[:2] for c in self.cards])
        flat = lambda key: np.concatenate([c[key].reshape(-1, c[key].shape[-1]) for c in self.cards])
        light = self.light(size, flat('p'), flat('n'))
        for c, own in zip(self.cards, np.split(light, np.cumsum(size.prod(1))[:-1])):
            c['light'] = own.reshape(*c['p'].shape[:2], 1)
        hidden = [c.get('drop', False) or c['light'].mean() < self.s.get('hidden', .06) for c in self.cards]
        self.cards = [c for c, gone in zip(self.cards, hidden) if not gone]
        size = np.array([c['p'].shape[:2] for c in self.cards])
        layer = np.array([c['layer'] for c in self.cards])
        # Detail levels drop cards by rank within a layer: first those of which least is seen. Placed ones close a hole and stay.
        shown = np.array([c['light'].mean()*np.linalg.norm(np.diff(c['p'][:, [0, -1]], axis=1), axis=2).sum()
                          *np.linalg.norm(np.diff(c['p'][:, 0], axis=0), axis=1).mean() for c in self.cards])
        shown[[c['placed'] for c in self.cards]] = np.inf
        rank = np.empty(len(size))
        for k in np.unique(layer):
            of = np.flatnonzero(layer == k)
            rank[of[np.argsort(-shown[of], kind='stable')]] = np.arange(len(of))/len(of)
        if hc.SURFACE.is_file():
            hero_roots.mend(self.cards, hero_roots.Surface.built())
        else:
            print('Groom: the roots wait for her body. Run hero_build.py and then this again')
        size = np.array([c['p'].shape[:2] for c in self.cards])
        np.savez(hc.GROOM, light=flat('light').astype('f'), p=((flat('p') - hm.NOSE)*1000.).astype('f'), n=flat('n').astype('f'), uv=flat('uv').astype('f'),
                 size=size, layer=layer, rank=rank,
                 dye=np.array([c['dye'] for c in self.cards]), nose=hm.NOSE,
                 root=((np.array([c['root'] for c in self.cards]) - hm.NOSE)*1000.), tag=np.ones(len(size), int))
        quads = ((size[:, 0] - 1)*(size[:, 1] - 1)).sum()
        print(f'Groom: {len(size)} cards, {2*quads} triangles, {sum(hidden)} hidden cards left out, dye {self.tint.round(3)}')


def outer(p, n, least):
    """Where a card is pressed together, keep every normal on the outer side of the faces beside it, or they turn black."""
    face = np.cross(p[1:, 1:] - p[:-1, :-1], p[1:, :-1] - p[:-1, 1:])
    face /= np.maximum(np.linalg.norm(face, axis=2, keepdims=True), 1e-12)
    face *= np.where((face*(n[1:, 1:] + n[:-1, :-1] + n[1:, :-1] + n[:-1, 1:])).sum(2, keepdims=True) < 0., -1., 1.)
    for _ in range(4):
        for row in (slice(1, None), slice(None, -1)):
            for rail in (slice(1, None), slice(None, -1)):
                n[row, rail] += face*np.maximum(least - (face*n[row, rail]).sum(2, keepdims=True), 0.)
    return n/np.linalg.norm(n, axis=2, keepdims=True)


def resample(points, rows=19):
    """A smooth line of even steps through a few points."""
    at = np.concatenate(([0.], np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))))
    line = np.stack([np.interp(np.linspace(0., at[-1], 80), at, c) for c in points.T], 1)
    line = np.stack([gaussian_filter(c, 4., mode='nearest') for c in line.T], 1)
    return line[np.linspace(0, 79, rows).round().astype(int)]


def strips(d, rows=17):
    """Middle line and mean width of each flat strip of the study, from its upper to its lower end."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    v, tri = d['body_v'].astype('d'), d['body_tri'][hc.source_slots(d) == hc.CARDS]
    n = len(v)
    label = connected_components(coo_matrix((np.ones(2*len(tri)), (np.r_[tri[:, 0], tri[:, 1]], np.r_[tri[:, 1], tri[:, 2]])),
                                            shape=(n, n)), directed=False)[1]
    for k in np.unique(label[tri]):
        p = v[np.unique(tri[label[tri[:, 0]] == k])]
        z = np.linspace(p[:, 2].max() - .004, p[:, 2].min() + .004, rows)
        near = np.exp(-((p[:, 2][None] - z[:, None])/.012)**2) + 1e-9
        line = (near/near.sum(1, keepdims=True))@p
        line[:, 2] = z
        yield line, 2.*np.sqrt((near*((p[:, 0][None] - line[:, :1])**2)).sum(1)/near.sum(1)).mean()*1.6


def main():
    d = hc.dump()
    part = np.load(hc.PART)['hair']
    groom = Groom(d, part, core.settings(hm.I, 'hair'))
    groom.grow()
    groom.over_shoulder(d)
    groom.veil()
    groom.baby()
    groom.mend()
    groom.face_front()
    groom.save()


if __name__ == '__main__':
    main()
