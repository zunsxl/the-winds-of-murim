"""Expressions from landmarks. Names follow ARKit, left and right are the person's own.

Every shape is a displacement on the frontal chart, x to the viewer's right,
y down and depth away, in the units of face_chart.py. The same functions run
on any head whose lids, brows and lips are measured.
"""
import numpy as np

import face_chart as fc
import face_eyes as fe
import face_mouth as fm
from face_chart import step
from face_mesh import distance, inside

OPEN_ANGLE = 21.             # degrees of jaw at full jawOpen
GLIDE = 4.                   # units the joint slides forward with it
LOOK = {'Up': 24., 'Down': 27., 'In': 30., 'Out': 30.}
RETRACT = 1.6                # units the eye sinks while the lids pass over the cornea


def track(loop, xy, closed=True):
    """Nearest place on a polyline: running index and distance."""
    a = loop if closed else loop[:-1]
    b = np.roll(loop, -1, 0) if closed else loop[1:]
    best, pos = np.full(len(xy), 1e9), np.zeros(len(xy))
    for k, (p, q) in enumerate(zip(a, b)):
        d = q - p
        t = (((xy - p)@d)/max(d@d, 1e-12)).clip(0., 1.)
        gap = np.linalg.norm(xy - p - t[:, None]*d, axis=1)
        win = gap < best
        best[win], pos[win] = gap[win], k + t[win]
    return pos, best


def pick(table, pos):
    """Interpolate rows of a closed loop table at running positions."""
    j = np.floor(pos).astype(int)
    w = (pos - j)[:, None]
    n = len(table)
    return table[j % n]*(1. - w) + table[(j + 1) % n]*w


def moving(q):
    """Body vertices that a face shape may touch."""
    return np.flatnonzero((q[:, 1] > -40.) & (q[:, 1] < 330.) & (abs(q[:, 0] - 128.) < 150.) & (q[:, 2] < 260.))


class Face:
    """Rest positions and masks of the moving skin of one head."""
    def __init__(self, i, q, tone, work, ids):
        """q: chart points of the skin, tone: their MSK colour, ids: their vertex numbers in the body."""
        self.i, self.q, self.tone, self.ids, self.work = i, q, tone, ids, work
        self.eyes = work.eyes
        self.k = fm.scale(i)
        place = np.full(ids.max() + 1, -1)
        place[ids] = np.arange(len(ids))
        self.lids = [place[r] for r in work.lids]
        self.backs = [place[e.back_ids] for e in work.eyes]
        self.lips = place[work.mouth]
        tri = place[work.skin.tri[(work.skin.tri < len(place)).all(1)]]
        tri = tri[(tri >= 0).all(1)]
        self.edges = np.unique(np.sort(np.concatenate((tri[:, :2], tri[:, 1:], tri[:, ::2])), 1), axis=0)
        x, y, d = q.T
        # Distance to what must stay: caps and hair above the brows, collars under the chin.
        arcs = np.array([np.interp(x, *order(np.linspace(t[0], t[1], 5), t[3:])) - t[2] for t in fc.TRACES[i]])
        top = np.where(x < 128., arcs[0], arcs[1])
        self.cap = near(q, q[(tone[:, 0] < .30) & (y < top - 7.)], 26.)
        self.space = []
        for eye, lid in zip(self.eyes, self.lids):
            edge = q[lid[fe.EDGE]]
            pos, gap = track(edge[:, :2], q[:, :2])
            level = pick(edge, pos)[:, 2]
            gap = np.where(abs(d - level) < 24., gap, 99.)
            back = self.backs[eye.side]
            pos[back], gap[back] = np.arange(fe.COUNT), 0.
            for r in (fe.EDGE, fe.LIP):
                pos[lid[r]], gap[lid[r]] = np.arange(fe.COUNT), 0. if r == fe.EDGE else .3
            self.space.append((edge, pos, gap))
        line = fm.line(i, work.settings)
        seam = line[:fm.SPAN + 1]
        self.centre = np.array(((seam[0, 0] + seam[-1, 0])*.5, np.interp(.5, fm.T[:fm.SPAN + 1], seam[:, 1])))
        self.half = (seam[-1, 0] - seam[0, 0])*.5
        middle = np.interp((.32, .68), fm.T[:fm.SPAN + 1], seam[:, 1]).mean()
        self.droop = seam[0, 1] - middle, seam[-1, 1] - middle
        pos, gap = track(seam, q[:, :2], closed=False)
        self.u = np.interp(pos, np.arange(fm.SPAN + 1), (seam[:, 0] - self.centre[0])/self.half)
        on = np.stack([np.interp(pos, np.arange(fm.SPAN + 1), c) for c in seam.T], 1)
        lean = (y - on[:, 1])/np.maximum(gap, 1e-6)
        self.below = lean.clip(-1., 1.)                         # -1 over the lips, +1 under them
        self.gap = gap
        for row in self.lips:
            self.u[row] = (q[row, 0] - self.centre[0])/self.half
            self.below[row] = np.where(np.arange(fm.COUNT) <= fm.SPAN, -1., 1.)
            self.below[row[[0, fm.SPAN]]] = 0.
        self.gap[self.lips[0]] = 0.
        # Points added on an edge follow its ends: number, both ends and the share of the second.
        kin = work.skin.kin
        kin = kin[(kin[:, :3] >= 0).all(1) & (kin[:, :3] < len(place)).all(1)]
        self.kin = [(*place[row[:3].astype(int)], row[3]) for row in kin]
        self.kin = [row for row in self.kin if min(row[:3]) >= 0]
        for value in (self.u, self.below, self.gap):
            self.inherit(value)
        lip_depth = q[self.lips[2], 2].mean()
        # Skin far behind the lips, such as the side of a cheek, takes less and less part.
        self.gap = np.where(d < lip_depth + 60., self.gap + 2.5*np.maximum(d - lip_depth - 36., 0.), 200.)
        eye_y = np.mean([e.centre[1] for e in self.eyes])
        eye_d = np.mean([e.back - e.radius for e in self.eyes])
        self.eye_y = eye_y
        s = work.settings
        self.hinge = np.array((eye_y + .40*(self.centre[1] - eye_y), eye_d + s.get('hinge', 62.)*self.k))
        self.chin = np.array((s.get('chin', self.chin_height()), lip_depth + 4.))
        # Locks beside the face stay put. The hair mask also covers the lash line, and that is lid.
        lidded = np.minimum(self.space[0][2], self.space[1][2]) < 12.
        loose = (tone[:, 2] > .5) & (tone[:, 0] < .35) & (abs(x - self.centre[0]) > 40.*self.k) & (i not in fc.BEARD) & ~lidded
        self.skinned = self.relax(1. - loose, 3)
        # A beard hangs in front of the chin, as wide and as far down as it was traced. The traces end at 253.
        trace = np.array([point for part in fc.BEARD.get(i, ()) for point in part] or [(self.centre[0], 0.)], 'd')
        wide = max(40.*self.k, abs(trace[:, 0] - self.centre[0]).max() + 8.)
        end = trace[:, 1].max() + 8. if trace[:, 1].max() < 250. else 1e3
        beard = (abs(x - self.centre[0]) < wide) & (d < self.chin[1] + work.settings.get('beard_deep', 26.)*self.k) & (y < end)
        # Right under the chin a weak mask is skin in shade. Further down it is cloth.
        dark = (tone[:, 0] < np.interp(y - self.chin[0], (14.*self.k, 32.*self.k), (.10, .30))) & (tone[:, 2] < .30)
        # Without a beard, whatever lies below and before the chin is worn and not grown.
        dark |= ~beard & (y > self.chin[0] + 26.*self.k) & (d < self.chin[1] + 2.)
        self.cloth = near(q, q[dark & ~beard & (y > self.chin[0] + 10.*self.k)], 26.)
        self.jaw_w = self.jaw_weight()

    def inherit(self, value):
        """Give every added point the mean of its two ends."""
        for v, a, b, t in self.kin:
            value[v] = value[a]*(1. - t) + value[b]*t

    def chin_height(self):
        """Where the front of the chin turns under, or a usual distance when a beard hides it."""
        x, y, d = self.q.T
        first = self.centre[1] + 26.*self.k
        line = []
        for h in np.arange(first, self.centre[1] + 66.*self.k, 1.5):
            near_ = (abs(x - self.centre[0]) < 5.) & (abs(y - h) < 3.)
            line.append((h, d[near_].min() if near_.any() else 1e3))
        for (h, a), (_, b) in zip(line, line[2:]):
            if b - a > 7. and h < self.centre[1] + 50.*self.k:
                return h
        return self.centre[1] + 38.*self.k

    def jaw_weight(self):
        x, y, d = self.q.T
        corner = .42
        full = np.maximum(0., 1. - abs(self.u)**2.6)**.62        # an oval opening
        far = step(0., 13.*self.k, self.gap)*step(0., .85, abs(self.below))
        reach = np.maximum(full, far)
        w = np.where(self.below > 0, corner + (1. - corner)*reach, corner*(1. - reach))
        # On the cheek the line between moving and still skin climbs to the hinge.
        mouth_d = self.q[self.lips[2], 2].mean()
        t = ((d - mouth_d)/(self.hinge[1] - mouth_d)).clip(0., 1.)
        rise = self.centre[1] + (self.hinge[0] - self.centre[1])*t
        cheek = step(-20.*self.k, 20.*self.k, y - rise)
        side = step(10., 34.*self.k, self.gap)
        w = w + (cheek - w)*side
        # The throat follows less and less. A beard in front of it goes with the chin.
        angle = self.hinge[0] + .66*(self.chin[0] - self.hinge[0])
        line = np.interp(d, (self.chin[1], self.hinge[1] - 14., self.hinge[1] + 12.), (self.chin[0], angle, self.hinge[0]))
        under = step(40.*self.k, 4., y - line)
        front = step(56., 34., d - self.chin[1])*step(62.*self.k, 44.*self.k, abs(x - self.centre[0]))
        w = w*np.maximum(under, front)
        w *= step(self.hinge[1] + 10., self.hinge[1] - 24., d)
        low = y > self.centre[1] + 10.
        w = np.where(low, w*step(0., 15., self.cloth), w)*step(0., 5., self.cap)
        w = self.relax(w, 14)
        return np.where(low, w*step(0., 7., self.cloth), w)         # a scarf under the chin stays where it is

    def relax(self, value, passes):
        """Smooth a weight along the skin. The parted lips are separate edges, so they stay apart."""
        a, b = self.edges.T
        count = np.maximum(np.bincount(a, minlength=len(value)) + np.bincount(b, minlength=len(value)), 1)
        held = np.zeros(len(value), bool)
        held[self.lips[:3].ravel()] = True
        out = value.copy()
        for _ in range(passes):
            mean = (np.bincount(a, out[b], len(value)) + np.bincount(b, out[a], len(value)))/count
            out = np.where(held, value, .4*out + .6*mean)
        return out

    def swing(self, q, share=1.):
        """Full displacement of points fixed to the jaw at a share of its opening."""
        a = np.radians(OPEN_ANGLE*share)
        # A beard below the chin hangs from it and does not swing into the throat.
        y, d = np.minimum(q[:, 1], self.chin[0] + 6.) - self.hinge[0], q[:, 2] - self.hinge[1]
        return np.stack((np.zeros(len(q)), y*(np.cos(a) - 1.) - d*np.sin(a), d*(np.cos(a) - 1.) + y*np.sin(a) - GLIDE*share), 1)

    # Lids ------------------------------------------------------------------------------------

    def lid(self, side, margin, look=(0., 0.), swell=0., reach=(13., 9.)):
        """Move the skin around one eye with its rim. margin: displacement of the rim points on the chart."""
        eye, (edge, pos, gap) = self.eyes[side], self.space[side]
        out = np.zeros_like(self.q)
        upper = np.interp(pos, np.arange(fe.COUNT + 1), np.append(fe.UP, fe.UP[0]))
        far = reach[0]*upper + reach[1]*(1. - upper)
        ids = np.flatnonzero(gap < far)
        fall = (1. - (gap[ids]/far[ids]))
        fall = fall*(1.25 - .25*fall)
        move = pick(margin, pos[ids])*fall[:, None]
        old = self.q[ids, :2]
        ride = step(.95, .25, gap[ids]/far[ids])
        depth = (eye.front(old + move, look) - eye.front(old))*ride - swell*fall
        out[ids] = np.column_stack((move, depth))
        out[ids] *= step(0., 4., self.cap[ids])[:, None]
        return out

    def rim_gap(self, side):
        """Upper and lower rim points at the same lid parameter and their distance."""
        edge = self.space[side][0][:, :2]
        partner = (fe.COUNT - np.arange(fe.COUNT)) % fe.COUNT
        return edge, partner, edge[partner] - edge

    def blink(self, side):
        edge, partner, across = self.rim_gap(side)
        upper = np.arange(fe.COUNT) <= fe.SPAN
        meet = self.work.settings.get('blink_corner', 0.)*step(.26, .025, fe.T)
        margin = across*(np.where(upper, .89, .13) + meet)[:, None]
        out = self.lid(side, margin, swell=.45)
        # Near the temple the skin lies deeper than the globe. A closed lid has to pass over it.
        eye, (rim, _, gap) = self.eyes[side], self.space[side]
        ids = np.flatnonzero(gap < 9.)
        ids = ids[~np.isin(ids, self.backs[side])]
        now = self.q[ids] + out[ids]
        over = inside(rim[:, :2], now[:, :2])
        reach = np.where(over, 0., distance(rim[:, :2], now[:, :2]))
        room = eye.globe(now[:, :2]) + RETRACT - step(0., .6, gap[ids])*.35 - .15 - now[:, 2]
        out[ids, 2] += np.minimum(room, 0.)*step(3., 0., reach)
        return out

    def squint(self, side):
        _, _, across = self.rim_gap(side)
        upper = np.arange(fe.COUNT) <= fe.SPAN
        return self.lid(side, across*np.where(upper, .15, .30)[:, None], reach=(11., 14.)) + .45*self.cheek(side)

    def wide(self, side):
        _, _, across = self.rim_gap(side)
        upper = np.arange(fe.COUNT) <= fe.SPAN
        return self.lid(side, -across*np.where(upper, .26, .06)[:, None])

    def gaze(self, side, way):
        """Chart shift of the iris at full look."""
        eye = self.eyes[side]
        r = eye.radius*np.sin(np.radians(LOOK[way]))
        inner = eye.sign
        return np.array({'Up': (0., -r), 'Down': (0., r), 'In': (inner*r, 0.), 'Out': (-inner*r, 0.)}[way])

    def look(self, side, way):
        shift = self.gaze(side, way)
        arch = np.sqrt(4.*fe.T*(1. - fe.T))
        upper = np.arange(fe.COUNT) <= fe.SPAN
        share = {'Up': (.50, .18), 'Down': (.80, .24)}.get(way, (0., 0.))
        margin = np.outer(arch*np.where(upper, *share), shift)
        if way == 'Down':
            # The lid follows the iris down, but a narrow eye keeps a slit open.
            _, partner, across = self.rim_gap(side)
            most = margin[partner, 1] + .68*np.maximum(across[:, 1], 0.)
            margin[:, 1] = np.where(upper, np.minimum(margin[:, 1], most), margin[:, 1])
        return self.lid(side, margin, look=shift)

    # Brows and cheeks -------------------------------------------------------------------------

    def brow(self, side):
        """Place along one brow, 0 at the bridge and 1 at the temple, and the share that moves with it."""
        x, y, d = self.q.T
        start, end, radius, *arc = fc.TRACES[self.i][side]
        u = (x - start)/(end - start)
        line = np.interp(u, np.linspace(0., 1., 5), arc)
        rim = self.space[side][0]
        top = np.interp(x, *rim[:fe.SPAN + 1][np.argsort(rim[:fe.SPAN + 1, 0])][:, :2].T) - 1.
        over = np.exp(-(np.maximum(0., line - radius - y)/(13.*self.k))**2)
        under = step(1., .0, (y - line - radius*.6)/np.maximum(top - line - radius*.6, 3.))
        along = np.where(u < 0., np.exp(-(u/.30)**2), np.where(u > 1., np.exp(-((u - 1.)/.34)**2), 1.))
        level = np.median([e.back - e.radius for e in self.eyes])
        return u, np.where(y < line, over, under)*along*step(0., 9., self.cap)*step(45., 25., d - level)

    def brow_down(self, side):
        u, w = self.brow(side)
        inner = step(1., .1, u)
        toward = self.eyes[side].sign
        return np.stack((toward*2.2*inner, 2.2 + 2.0*inner, -.7*inner), 1)*(w*self.k/1.4)[:, None]

    def brow_inner(self):
        # A face sculpted with a scowl needs more than 1 here before it looks open.
        reach = self.work.settings.get('brow_reach', 1.)
        out = np.zeros_like(self.q)
        total = np.zeros(len(self.q))
        for side in range(2):
            u, w = self.brow(side)
            w = w*step(.70, .05, u)
            apart = .7 - 3.*(reach - 1.)
            out += np.stack((self.eyes[side].sign*apart*w, -5.2*reach*w, -.3*w), 1)
            total += w
        return out/np.maximum(total, 1.)[:, None]*self.k/1.4

    def brow_outer(self, side):
        u, w = self.brow(side)
        w = w*step(.18, .72, u)
        return np.outer(w, (0., -5.2, .4))*self.k/1.4

    def cheek(self, side):
        eye = self.eyes[side]
        lateral = -eye.sign
        x, y, d = self.q.T
        cx = eye.centre[0] + 2.*lateral
        cy = self.eye_y + .40*(self.centre[1] - self.eye_y)
        r2 = ((x - cx)/(23.*self.k))**2 + ((y - cy)/(17.*self.k))**2
        rim = step(1.5, 9., self.space[side][2])            # leave the rim itself to the lids
        w = np.exp(-r2*1.3)*step(60., 40., d - eye.back + eye.radius)*rim*step(0., 6., self.cap)
        # Lean cheeks need more than 1 here before a smile shows in them.
        reach = self.work.settings.get('cheek_reach', 1.)
        return np.stack((lateral*.5*w, -3.4*w, -1.7*w), 1)*self.k/1.4*reach

    def sneer(self, side):
        lateral = -self.eyes[side].sign
        x, y, d = self.q.T
        w = np.exp(-((x - 128. - lateral*17.)/11.)**2 - ((y - 122.)/15.)**2)*step(60., 40., d)
        return np.stack((lateral*.6*w, -3.2*w, -.6*w), 1)*self.k/1.4

    # Mouth --------------------------------------------------------------------------------------

    def hold(self, reach):
        """Share that follows the lips, fading over the given distance in millimetres."""
        return np.exp(-(self.gap/(reach*self.k))**2)*np.maximum(step(0., 9., self.cloth), step(self.chin[0], self.centre[1], self.q[:, 1]))

    def corner(self, side, reach=17., power=1.7):
        lateral = -self.eyes[side].sign
        a = ((lateral*self.u + .06)/1.06).clip(0., 1.)
        return a**power*self.hold(reach), lateral

    def smile(self, side):
        w, lateral = self.corner(side, 20.)
        # A mouth that droops at rest has further to go before it smiles.
        rise = 6.4 + 1.25*max(0., self.droop[side])*1.4/self.k
        out = np.stack((lateral*6.2*w, -rise*w, 3.2*w), 1)
        # A fold from the side of the nose past the corner, with the cheek full above it.
        x, y, d = self.q.T
        foot = np.array((128. + lateral*21., 126.))
        end = np.array((self.centre[0] + lateral*(self.half + 11.), self.centre[1] + 4.))
        run = end - foot
        t = (((self.q[:, :2] - foot)@run)/(run@run)).clip(0., 1.)
        at = self.q[:, :2] - foot - t[:, None]*run
        across = lateral*(at[:, 0]*run[1] - at[:, 1]*run[0])/np.linalg.norm(run)     # towards the ear
        line = np.hypot(*at.T)
        fade = step(60., 40., d)*step(0., .25, t)
        # Smooth skin folds softly and weathered skin along a line.
        rough = min(self.work.settings.get('pores', 1.), 1.)
        crease = np.exp(-(line/(6.4 - 3.*rough))**2)*(.4 + .6*rough)*fade
        full = np.exp(-((across - 8.)/6.)**2)*np.exp(-(line/13.)**2)*fade
        out[:, 2] += 1.1*crease - 1.5*full
        return out*self.k/1.4 + .75*self.cheek(side)

    def frown(self, side):
        w, lateral = self.corner(side, 14.)
        return np.stack((lateral*1.0*w, 4.4*w, .5*w), 1)*self.k/1.4

    def stretch(self, side):
        w, lateral = self.corner(side, 16., 1.3)
        return np.stack((lateral*5.6*w, 1.2*w, 2.2*w), 1)*self.k/1.4

    def dimple(self, side):
        w, lateral = self.corner(side, 9., 3.)
        return np.stack((lateral*2.*w, -.4*w, 2.6*w), 1)*self.k/1.4

    def press(self, side):
        lateral = -self.eyes[side].sign
        half = step(-.45, .45, lateral*self.u)
        w = self.hold(6.5)*half
        y = self.q[:, 1] - self.on_line()
        lift = -.30*y*np.exp(-(self.gap/(8.*self.k))**2)
        return np.stack((lateral*.6*w*abs(self.u), lift*half, 1.3*w), 1)

    def on_line(self):
        a = ((self.u + 1.)*.5).clip(0., 1.)
        return fm.contact(self.i, self.work.settings, a)[1]

    def pucker(self):
        w = self.hold(12.)
        dome = 1. - .62*self.u**2
        x = self.q[:, 0] - self.centre[0]
        y = self.q[:, 1] - self.on_line()
        return np.stack((-.40*x*w, .10*y*w, -5.*dome*w), 1)*1.

    def funnel(self):
        w = self.hold(10.)
        dome = np.maximum(0., 1. - self.u**2)
        x = self.q[:, 0] - self.centre[0]
        part = np.where(self.below < 0, -2.9, 3.4)*dome**.6*abs(self.below)**.5
        return np.stack((-.24*x*w, part*w, -3.8*(1. - .5*self.u**2)*w), 1)

    def upper_up(self, side):
        lateral = -self.eyes[side].sign
        w = np.exp(-((lateral*self.u - .42)/.46)**2)*self.hold(11.)*step(.15, -.35, self.below)
        w *= step(1.05, .8, abs(self.u))
        return np.stack((lateral*.5*w, -4.2*w, .3*w), 1)*self.k/1.4 + .35*self.sneer(side)

    def lower_down(self, side):
        lateral = -self.eyes[side].sign
        w = np.exp(-((lateral*self.u - .38)/.46)**2)*self.hold(9.)*step(-.15, .35, self.below)
        w *= step(1.05, .8, abs(self.u))
        return np.stack((lateral*.6*w, 4.2*w, .4*w), 1)*self.k/1.4

    def roll(self, upper):
        mine = step(.1, -.3, self.below) if upper else step(-.1, .3, self.below)
        w = self.hold(4.6)*mine*step(1.08, .75, abs(self.u))
        return np.stack((0.*w, (1.3 if upper else -1.6)*w, 2.7*w), 1)*self.k/1.4

    def shrug(self, upper):
        mine = step(.1, -.3, self.below) if upper else step(-.1, .3, self.below)
        w = self.hold(9. if upper else 19.)*mine
        return np.stack((0.*w, (-1.8 if upper else -2.8)*w, -1.0*w), 1)*self.k/1.4

    def close(self):
        """Keeps the lips together while the jaw stands open. ARKit's mouthClose."""
        w = np.exp(-(self.gap/(9.*self.k))**2)*step(1.02, .9, abs(self.u))
        seam = self.q.copy()
        seam[:, 1] = self.on_line()
        drop = self.swing(seam)
        meet = .45
        share = np.where(self.below < 0, meet, meet - 1.)*w
        share = share*np.maximum(0., 1. - abs(self.u)**2.6)**.62
        return drop*share[:, None]

    def shift(self, way):
        w = self.hold(20.)
        return np.outer(w, (way*4., 0., 0.))*self.k/1.4

    def puff(self):
        x, y, d = self.q.T
        out = np.zeros_like(self.q)
        for lateral in (-1., 1.):
            cx = self.centre[0] + lateral*(self.half + 13.)
            w = np.exp(-((x - cx)/(15.*self.k))**2 - ((y - self.centre[1] + 4.)/(16.*self.k))**2)*step(80., 50., d)
            w *= step(0., 6.*self.k, self.gap)*step(0., 8., self.cloth)
            out += np.stack((lateral*2.6*w, 0.*w, -4.2*w), 1)
        return out*self.k/1.4

    def shapes(self):
        """Every skin shape in a fixed order."""
        jaw = self.swing(self.q)*self.jaw_w[:, None]
        out = {'jawOpen': jaw,
               'jawForward': np.outer(self.jaw_w, (0., 0., -4.)), 'jawLeft': np.outer(self.jaw_w, (4., 0., 0.)),
               'jawRight': np.outer(self.jaw_w, (-4., 0., 0.)), 'mouthClose': self.close(),
               'mouthFunnel': self.funnel(), 'mouthPucker': self.pucker(),
               'mouthRollLower': self.roll(False), 'mouthRollUpper': self.roll(True),
               'mouthShrugLower': self.shrug(False), 'mouthShrugUpper': self.shrug(True),
               'mouthLeft': self.shift(1.), 'mouthRight': self.shift(-1.), 'cheekPuff': self.puff(),
               'browInnerUp': self.brow_inner()}
        for side, name in enumerate(fc.SIDES):
            out[f'eyeBlink{name}'] = self.blink(side)
            for way in LOOK:
                out[f'eyeLook{way}{name}'] = self.look(side, way)
            for key, make in (('eyeSquint', self.squint), ('eyeWide', self.wide), ('browDown', self.brow_down),
                              ('browOuterUp', self.brow_outer), ('cheekSquint', self.cheek), ('noseSneer', self.sneer),
                              ('mouthSmile', self.smile), ('mouthFrown', self.frown), ('mouthStretch', self.stretch),
                              ('mouthDimple', self.dimple), ('mouthPress', self.press), ('mouthUpperUp', self.upper_up),
                              ('mouthLowerDown', self.lower_down)):
                out[key + name] = make(side)
        # Fade every shape out at the scalp line and behind the ears. Loose locks belong to the head.
        keep = step(self.hinge[1] + 30., self.hinge[1] - 6., self.q[:, 2])*self.skinned
        out = {name: move*keep[:, None] for name, move in out.items()}
        for name in out:
            if name.startswith('mouth') and name != 'mouthClose':
                self.clear_teeth(out[name])
            self.inherit(out[name])
        return out

    def clear_teeth(self, move):
        """Cheeks and lips slide over the teeth and never through them."""
        arch = self.work.parts['mouth']['arch']
        k = arch.k
        now = self.q + move
        y = (now[:, 1] - arch.centre[1])/k
        zone = step(-17., -11., y)*step(17., 11., y)*step(30., 27., abs(now[:, 0] - arch.centre[0])/k)
        mine = (zone > 0.) & (self.gap < 45.*k) & (abs(move).max(1) > .01)
        room = arch.cover(now[mine, 0]) - now[mine, 2]
        # What already lies deeper at rest, such as the inside of the lips, keeps its distance.
        rest = (arch.cover(self.q[mine, 0]) - self.q[mine, 2]).clip(None, 0.)
        move[mine, 2] += np.minimum(room - rest, 0.)*zone[mine]


def order(x, y):
    k = np.argsort(x)
    return np.asarray(x)[k], np.asarray(y)[k]


def near(q, still, limit):
    """Distance from each point to the nearest still point, up to a limit."""
    out = np.full(len(q), limit)
    if not len(still):
        return out
    cell = np.floor(still/limit).astype(int)
    order = {}
    for k, c in enumerate(map(tuple, cell)):
        order.setdefault(c, []).append(k)
    mine = np.floor(q/limit).astype(int)
    keys, back = np.unique(mine, axis=0, return_inverse=True)
    back = back.reshape(-1)
    for n, c in enumerate(keys):
        ids = [k for a in (-1, 0, 1) for b in (-1, 0, 1) for e in (-1, 0, 1)
               for k in order.get((c[0] + a, c[1] + b, c[2] + e), ())]
        if not ids:
            continue
        rows = np.flatnonzero(back == n)
        gap = np.linalg.norm(q[rows, None] - still[ids][None], axis=2).min(1)
        out[rows] = np.minimum(gap, limit)
    return out


def eye_shapes(face, parts, count):
    """The same shapes for the eyeball, film, tear line and corner."""
    moves = {}
    skin = face.made
    for part in parts:
        eye, ids, q, kind = part['eye'], part['ids'], part['q'], part['kind']       # q lies under the skin
        name = eye.name
        lid = face.lids[eye.side][fe.EDGE]

        def put(key, move):
            if abs(move).max() > 1e-5:
                moves.setdefault(key, np.zeros((count, 3)))[ids] += move

        if kind in ('ball', 'film'):
            put(f'eyeBlink{name}', np.broadcast_to((0., 0., RETRACT), q.shape))
            put(f'eyeSquint{name}', np.broadcast_to((0., 0., .25*RETRACT), q.shape))
            for way in LOOK:
                shift = face.gaze(eye.side, way)
                if kind == 'ball':
                    put(f'eyeLook{way}{name}', eye.cover(turn(part['whole'], eye, shift)) - q)
                else:
                    # Under the lids the film sinks with the old bulge but does not rise with the new one.
                    rim = (face.q[lid] + skin[f'eyeLook{way}{name}'][lid])[:, :2]
                    hidden = np.where(inside(rim, q[:, :2]), 0., distance(rim, q[:, :2]))
                    lift = eye.bulge(q[:, :2]) - eye.bulge(q[:, :2], shift)
                    lift = np.where(lift < 0., lift*step(2.2, .4, hidden), lift)
                    put(f'eyeLook{way}{name}', np.outer(lift, (0., 0., 1.)))
            continue
        for key, move in skin.items():
            rim = move[lid]
            if kind == 'tear':
                put(key, np.tile(rim[part['loop']], (len(ids)//len(part['loop']), 1)))
            else:
                across = np.linspace(0., 1., len(ids)//len(part['upper']))[:, None, None]
                put(key, (rim[part['upper']][None]*(1. - across) + rim[part['lower']][None]*across).reshape(-1, 3))
    return moves


def turn(q, eye, shift):
    """Rotate points about the centre of the globe so that the iris moves by the given chart shift."""
    centre = np.array((*eye.centre, eye.back))
    size = np.linalg.norm(shift)
    a = np.arcsin(min(size/eye.radius, .99))
    axis = np.array((shift[1], -shift[0], 0.))/size
    r = q - centre
    # The iris looks along -depth. Rotate that direction towards the shift.
    return centre + r*np.cos(a) - np.cross(axis, r)*-np.sin(a) + np.outer(r@axis, axis)*(1. - np.cos(a))


def lash_shapes(face, q, roots):
    """Lashes ride on the lid edge and tip with it as it slides over the globe."""
    moves = {}
    pos, along, upper, side = roots.T
    for s, eye in enumerate(face.eyes):
        mine = np.flatnonzero(side == s)
        lid = face.lids[s][fe.LIP]
        rest = face.q[lid]
        foot = pick(rest, pos[mine])
        rel = q[mine] - foot
        for key, move in face.made.items():
            ride = pick(move[lid], pos[mine])
            if abs(ride).max() < 1e-5:
                continue
            a = ride[:, 1]/eye.radius
            a = a + np.where((upper[mine] > 0) & (key.startswith('eyeBlink')), .30, 0.)
            y, d = rel[:, 1], rel[:, 2]
            tip = np.stack((rel[:, 0], y*np.cos(a) - d*np.sin(a), d*np.cos(a) + y*np.sin(a)), 1) - rel
            moves.setdefault(key, np.zeros_like(q))[mine] += ride + tip
    return moves


def in_front(skin, q, count=4):
    """The nearest skin points on the chart that lie before each point, and their shares."""
    ids, share = np.empty((len(q), count), int), np.empty((len(q), count))
    for k, p in enumerate(q):
        gap = np.linalg.norm(skin[:, :2] - p[:2], axis=1) + 40.*(skin[:, 2] > p[2] + .5)
        ids[k] = np.argpartition(gap, count)[:count]
        near_ = 1./(gap[ids[k]] + .3)
        share[k] = near_/near_.sum()
    return ids, share


def mouth_shapes(face, inner):
    """The lining keeps to the lips, the lower teeth and tongue go with the jaw as one piece."""
    q, kind, follow, jaw = inner['q'], inner['kind'], inner['follow'], inner['jaw']
    rows = (kind == 0).sum()//fm.COUNT
    lip = face.lips[fm.ROLL]
    solid = np.flatnonzero(jaw == 1.)
    ahead, share = in_front(face.q, q[:rows*fm.COUNT])
    moves = {}
    for key, move in face.made.items():
        out = np.zeros_like(q)
        rim = move[lip]
        # The lining goes with the skin before it, so that it can never come through.
        near_rim = np.repeat(np.array((1., .8, .25) + (0.,)*rows)[:rows], fm.COUNT)[:, None]
        skin = (move[ahead]*share[..., None]).sum(1)
        out[:rows*fm.COUNT] = (skin + (np.tile(rim, (rows, 1)) - skin)*near_rim)*follow[:rows*fm.COUNT, None]
        if key.startswith('jaw'):
            whole = face.swing(q) if key == 'jawOpen' else np.broadcast_to(
                {'jawForward': (0., 0., -4.), 'jawLeft': (4., 0., 0.), 'jawRight': (-4., 0., 0.)}[key], q.shape)
            sharp = np.where(np.arange(fm.COUNT) <= fm.SPAN, 0., 1.)
            sharp[[0, fm.SPAN]] = .42
            w = np.outer(np.array((0., 0., 0., .15, .60, .75, .5, .4))[:rows], sharp).ravel()
            out[:rows*fm.COUNT] += whole[:rows*fm.COUNT]*w[:, None]*(1. - follow[:rows*fm.COUNT, None])
            out[solid] = whole[solid]
        if abs(out).max() > 1e-5:
            moves[key] = out
    return moves
