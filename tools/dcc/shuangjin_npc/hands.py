"""Rebuild independent, skinnable fingers while preserving the sculpted wrists and palms.

This pass runs in regular Python before the Blender reduction. It only consumes
the measured original model and its local material maps. All working distances
in the graft are millimetres, converted back to normalized coordinates at output.
"""
import argparse
from math import cos, sin, pi, tau

import numpy as np
from PIL import Image

from figure import Figure, unit, step, lerp
from hand_atlas import WORK, TEXTURES, allocate, files
from roster import PEOPLE


NAMES = ['thumb', 'index', 'middle', 'ring', 'pinky']


def sections(data, f, side):
    """Place a plane in the open interval between thenar web and finger webs."""
    wr, tip = f.arms[side][-2:]
    axis = unit(tip - wr)
    up = unit(np.cross((0., -1., 0.), axis)) * side
    across = unit(np.cross(axis, up)) * side
    frame = np.stack((axis, across, up), axis=1)
    distance = np.linalg.norm(tip - wr) * f.p.height * 1000
    q = (f.v - wr) @ frame * f.p.height * 1000
    x, y, z = q.T
    region = (np.abs(y) < .71*distance) & (np.abs(z) < .68*distance)
    if f.p.i in (12, 22):
        region &= f.z > .625
    xs = x[region] / distance
    limits = np.sort(np.r_[.342, xs[(xs > .342) & (xs < .348)], .348])
    k = np.argmax(np.diff(limits))
    x0 = .5 * (limits[k] + limits[k + 1]) * distance
    distal = region & (x > x0)
    tri = data['tri']
    flags = distal[tri]
    edge = flags.any(axis=1) & ~flags.all(axis=1)
    if not np.all(region[tri[edge]]):
        raise ValueError(f'Unexpected open cuff on {f.p.i} {side}')
    return edge, distal, wr, frame, distance, x0


class Refit:
    def __init__(self, data, f, patches, colour):
        self.f = f
        self.data = data
        self.vertices = f.v.tolist()
        self.patches = patches
        self.diffuse = colour
        self.kept = np.ones(len(data['tri']), dtype=bool)
        self.faces, self.uv = [], []
        self.joints, self.limits = {}, {}

    def clip(self, side):
        edge, distal, wr, frame, length, x0 = sections(self.data, self.f, side)
        self.kept &= ~distal[self.data['tri']].any(axis=1)
        self.side, self.base, self.frame, self.length = side, wr, frame, length
        self.origin = wr + frame[:, 0] * x0 / (self.f.p.height * 1000)
        self.chart = [self.patches[side, i] for i in range(6)]
        ts = self.data['tri'][edge]
        xy = self.data['uv'][edge]
        owners, rims, colour = {}, {}, {}
        u = (self.f.v - wr) @ frame[:, 0] * self.f.p.height * 1000 - x0
        for tri, uv in zip(ts.tolist(), xy):
            out, tex, shared = [], [], []
            for j, a in enumerate(tri):
                b = tri[(j+1) % 3]
                if not distal[a]:
                    out.append(a)
                    tex.append(uv[j])
                if distal[a] == distal[b]:
                    continue
                t = u[a] / (u[a] - u[b])
                key = (min(a,b), max(a,b))
                border = lerp(uv[j], uv[(j+1)%3], t)
                if key not in owners:
                    idx = len(self.vertices)
                    owners[key] = idx
                    self.vertices.append(lerp(self.f.v[a], self.f.v[b], t))
                    colour[idx] = border
                idx = owners[key]
                shared.append(len(out))
                out.append(idx)
                tex.append(border)
            if len(shared) != 2:
                raise ValueError('Non-manifold cut')
            i, j = shared
            if j != i + 1:
                i, j = j, i
            rims[out[i]] = out[j]
            for j in range(1, len(out) - 1):
                self.faces.append([out[0], out[j], out[j+1]])
                self.uv.append([tex[0], tex[j], tex[j+1]])

        cycles = []
        while rims:
            first = next(iter(rims))
            ring = [first]
            while (nxt := rims.pop(ring[-1])) != first:
                ring.append(nxt)
            cycles.append(np.array(ring))
        if len(cycles) != 2:
            raise ValueError(f'{self.f.p.i} {side} palm section has {len(cycles)} loops')
        rings = []
        for indices in cycles:
            pts = self.local(indices)[:, 1:]
            mid = (pts.min(axis=0) + pts.max(axis=0)) * .5
            r = pts - mid
            area2 = np.sum(r[:,0]*np.roll(r[:,1],-1)-r[:,1]*np.roll(r[:,0],-1))
            # The frame is left handed on the positive-X (left) arm.
            if np.sign(area2) != side:
                raise ValueError(f'{self.f.p.i} {side} reversed section {area2}')
            if area2 < 0:
                indices = indices[::-1]
                pts = pts[::-1]
            rgb = self.sample([colour[n] for n in indices])
            rings.append((indices, pts, rgb, abs(area2)))
        self.limits[side] = (self.origin,frame[:,0],length)
        return sorted(rings, key=lambda edge: -edge[-1]), length - x0

    def sample(self, uv):
        n = self.diffuse.shape[0]
        u, v = np.array(uv).T
        i, j = np.rint((1. - v) * (n - 1)).astype(int), np.rint(u * (n - 1)).astype(int)
        return self.diffuse[np.clip(i,0,n-1), np.clip(j,0,n-1), :3].astype('d')

    def world(self, points):
        return self.origin + np.asarray(points) @ self.frame.T / (1000 * self.f.p.height)

    def local(self, indices):
        v = np.array([self.vertices[i] for i in indices])
        return (v - self.origin) @ self.frame * (1000 * self.f.p.height)

    def insert(self, coords):
        start = len(self.vertices)
        self.vertices.extend(self.world(coords).tolist())
        return np.arange(start, len(self.vertices), dtype='i')

    def surface(self, tri, tex, chart):
        if self.side == 1:
            tri, tex = tri[::-1], tex[::-1]
        self.faces.append(tri)
        self.uv.append(chart.uv(tex))

    def join(self, a, b, ta, tb, chart, ua=None, ub=None):
        """Zip two positively oriented circles. Use a cut on the palmar side."""
        if ua is None:
            ua = np.arange(len(a)) / len(a)
        if ub is None:
            ub = np.arange(len(b)) / len(b)
        a, b = np.r_[a,a[0]], np.r_[b,b[0]]
        ua, ub = np.r_[ua,1.], np.r_[ub,1.]
        i = j = 0
        while i < len(a)-1 or j < len(b)-1:
            if j == len(b)-1 or (i < len(a)-1 and ua[i+1] <= ub[j+1]):
                self.surface([a[i],a[i+1],b[j]],
                             [(ua[i],ta),(ua[i+1],ta),(ub[j],tb)], chart)
                i += 1
            else:
                self.surface([a[i],b[j+1],b[j]],
                             [(ua[i],ta),(ub[j+1],tb),(ub[j],tb)], chart)
                j += 1

    def align(self, ring):
        # Start at the middle of the palm and advance through the thumb side.
        ids, points, colours, _ = ring
        local = (points @ self.axis) - self.center
        order = np.arange(len(points))
        mid = (local.min(axis=0) + local.max(axis=0)) * .5
        angle = np.arctan2(*(local - mid)[:, ::-1].T)
        index = np.argmin(abs(angle + pi/2))
        order = np.roll(order, -index)
        pts = local[order]
        edges = np.linalg.norm(pts - np.roll(pts, 1, axis=0), axis=1)
        u = np.r_[0., np.cumsum(edges[1:])] / edges.sum()
        return ids[order], pts, colours[order], u

    def hand_local(self, x, y, z):
        return np.column_stack((x, (np.column_stack((y,z)) + self.center) @ self.axis.T))

    def row(self, points):
        xyz = np.asarray(points)
        return self.insert(self.hand_local(*xyz.T))

    def place(self, finger, pts):
        self.joints[self.side, finger] = self.world(self.hand_local(*np.asarray(pts).T))

    def hand(self, side):
        (palm, thumb), length = self.clip(side)
        self.span = length
        pts = palm[1]
        # Measure the transverse roll of the palm. The thumb is intentionally
        # excluded from this fit, including when it projects over the palm.
        y = np.linspace(pts[:,0].min()+3, pts[:,0].max()-3, 14)
        midline = []
        for t in y:
            rows = pts[np.abs(pts[:,0]-t) < 5., 1]
            if len(rows):
                midline.append((t, .5*(rows.min()+rows.max())))
        tilt = np.arctan(np.polyfit(*np.array(midline).T, 1)[0])
        self.axis = np.array([[cos(tilt),-sin(tilt)], [sin(tilt),cos(tilt)]])
        q = pts @ self.axis
        self.center = (q.max(axis=0) + q.min(axis=0)) * .5
        width, depth = np.ptp(q, axis=0)
        self.width = np.clip(.77*width + .23*length*.854, .755*length, .961*length)
        self.depth = np.clip(depth, .36*self.width, .525*self.width)
        self.fall = np.clip(self.center[1], 5., .305*length)
        self.fan = np.clip(-self.center[0], -4., 11.) * .61
        palm, thumb = self.align(palm), self.align(thumb)
        # Root and tip values are extracted independently from each hand.
        # Keep all the hand maps in the original body material.
        tone = np.median(np.r_[palm[2],thumb[2]], axis=0)
        for c in self.chart:
            c.tone = tone
        self.chart[0].seam = palm[3], palm[2]
        self.chart[1].seam = thumb[3], thumb[2]
        fingers, outline = self.web()
        self.palm(palm, outline)
        for n, root in enumerate(fingers):
            self.digit(n, root)
        self.thumb(thumb)

    def bend(self, x):
        # Preserve the broad curvature observed in the original relaxed hand.
        t = x / self.span
        return -self.fall * (.374*t + .626*t*t) + .013*self.width*sin(t*pi)

    def web(self):
        w, l = self.width, self.span
        # Shared edges at the three webs give a single closed surface, while
        # allowing the knuckles and free fingers to rotate independently.
        boundary = np.array([.494, .237, -.028, -.283, -.497])
        arch = np.array([-.047, .021, .016, -.016, -.085])
        reach = np.array([.29, .342, .337, .294, .207])
        self.widths = w * (boundary[:-1]-boundary[1:])
        self.bases = w * (boundary[:-1]+boundary[1:]) * .5
        self.heights = w * np.array([.014, .029, .009, -.029])
        self.webs = l * np.array([.306,.323,.301,.238])
        fingers, outline = [], []
        for n in range(4):
            ring = []
            base = self.bases[n]
            for j in range(16):
                if n and j in (15,0,1):
                    ring.append(fingers[-1][(8-j)%16])
                    continue
                c, s = cos(j*tau/16), sin(j*tau/16)
                if j in (7,8,9) and n < 3:
                    u = n+1
                    x = reach[u]*l + (w*.012 if j == 8 else 0)
                    y = boundary[u]*w
                    z = w*(arch[u] + (8-j)*.065)
                else:
                    x = self.webs[n] + w * (.009*c*c - (.029 if s > 0 else .013)*abs(s))
                    y = base + .507*self.widths[n]*c
                    z = self.heights[n] + w*(.132 if s > 0 else .153)*s
                    if (n == 0 and c > 0) or (n == 3 and c < 0):
                        z -= w*.024*c*c
                    if n == 3:
                        x += w*.041*c
                    if j in (2,6,10,14):
                        z *= .884
                y += self.fan*x/l
                z += self.bend(x)
                ring.append(self.row([(x,y,z)])[0])
            fingers.append(np.array(ring))
        for n in range(4):
            outline.extend(fingers[n][(0 if n == 0 else 2):(8 if n < 3 else 9)])
        for n in reversed(range(4)):
            outline.extend(fingers[n][(9 if n == 3 else 10):])
        # Internal web vertices belong to the fingers alone.
        outline = np.array(list(dict.fromkeys(outline)))
        return fingers, outline

    def palm(self, palm, outline):
        start, border, _, u = palm
        chart = self.chart[0]
        last = self.local(outline)
        last[:,1:] = last[:,1:] @ self.axis - self.center
        seam = np.argmin(abs(np.arctan2(last[:,2]-self.bend(self.span*.31),last[:,1]) + pi/2))
        last, outline = np.roll(last, -seam, axis=0), np.roll(outline, -seam)
        d = np.linalg.norm(last[:,1:] - np.roll(last[:,1:],1,axis=0), axis=1)
        v = np.r_[0., np.cumsum(d[1:])] / d.sum()
        root = np.column_stack([np.interp(v, u, row, period=1.) for row in border.T])
        previous, before, old = start, 0., u
        for t in (.154, .349, .565, .755, .901, 1.):
            if t == 1.:
                ring = outline
            else:
                x = t * last[:,0]
                y = lerp(root[:,0], last[:,1], t)
                z = lerp(root[:,1], last[:,2], t)
                # The metacarpal heads break up the broad dorsal plane.
                dorsal = step(-.031, .052, z/self.width)
                knuckle = np.zeros_like(z)
                for base in self.bases:
                    knuckle += np.exp(-((y-base)/(.097*self.width))**2)
                z += .031*self.width * sin(t*pi) * dorsal * (knuckle-.147)
                z -= .017*self.width * sin(t*pi) * (1.-dorsal)
                # Soften the grooves at the proximal ends of the webs.
                z = lerp(z, (np.roll(z,1)+np.roll(z,-1))*.5, .452*sin(t*pi))
                y = lerp(y, (np.roll(y,1)+np.roll(y,-1))*.5, .347*sin(t*pi))
                ring = self.insert(self.hand_local(x,y,z))
            self.join(previous, ring, before, t, chart, old, v)
            previous, before, old = ring, t, v

    def close(self, ring, prev, cap, chart):
        point = self.row([cap])[0]
        for j, idx in enumerate(ring):
            self.surface([idx,ring[(j+1)%len(ring)],point],
                         [(j/len(ring),prev),((j+1)/len(ring),prev),((j+.5)/len(ring),1.)],chart)

    def digit(self, n, root):
        # The free part of a finger tapers through three phalanges. Cross
        # sections widen at each hinge and flatten gently under the nail.
        w, l = self.width, self.span
        start = self.webs[n]
        end = l*(.941,1.,.942,.803)[n]
        head = l*(.184,.205,.183,.128)[n]
        chart = self.chart[n+2]
        radius = self.widths[n]*.424
        def path(x):
            t = (x - start) / (end - start)
            y = self.bases[n] + self.fan*x/l + w*t*(.042,.012,-.017,-.045)[n]
            z = self.heights[n] + self.bend(x) - w*t*t*(.003,.011,.042,.062)[n]
            return np.array([x,y,z])
        hinges = [.0,.44,.738,1.]
        self.place(NAMES[n+1], [path(lerp(head,end,h)) for h in hinges])
        ripple = np.array([.00,.18,.294,.366,.46,.603,.692,.768,.86,.925,1.])
        girth = np.array([1.1,.949,.983,1.028,.963,.875,.926,.862,.838,.768,.0])
        angle = np.arange(16)*tau/16 - pi/2
        c, s = np.cos(angle), np.sin(angle)
        previous = np.roll(root, -12)
        before = 0.
        # Additional loops near PIP and DIP prevent a square knuckle under flexion.
        for t in (.088,.166,.243,.309,.359,.41,.486,.548,.608,.659,.697,.738,
                  .786,.84,.89,.932,.968,.991):
            x = lerp(start, end, t)
            _, y, z = path(x)
            r = radius * np.interp(t, ripple,girth)
            if t > .925:
                r = radius * (.705 if t < .94 else .502 if t < .977 else .269)
            pad = step(.64,.873,t)
            nail = step(.738,.81,t)*step(.983,.937,t)
            knuckle = .099*np.exp(-((t-.359)/.097)**2) + .079*np.exp(-((t-.69)/.073)**2)
            top = np.clip(s,0,1)
            lower = np.clip(-s,0,1)
            yv = y + r*c
            zv = z + r * (s*(.958-.097*pad) + knuckle*top - .162*pad*lower)
            zv += .027*w * np.exp(-((t-.11)/.17)**2) * top
            zv += r * nail * (.075*top - .119*top**7)
            zv += .303*nail*step(.723,.86,s)
            # A slight rotation along the outer fingers turns their pads inward.
            twist = t * (-.132,-.052,.076,.202)[n]
            yz, zz = yv - y, zv - z
            yv = y + cos(twist)*yz - sin(twist)*zz
            zv = z + sin(twist)*yz + cos(twist)*zz
            ring = self.insert(self.hand_local(np.full(16,x), yv, zv))
            self.join(previous, ring, before, t, chart)
            previous, before = ring, t
        self.close(previous, before, path(end), chart)

    def thumb(self, thumb):
        start, border, rgb, u = thumb
        chart = self.chart[1]
        mid = .5*(border.min(axis=0)+border.max(axis=0))
        w = self.width
        radius = np.clip(.229*np.ptp(border, axis=0).sum(), w*.10, w*.139)
        height = np.clip(.396*self.span + .68*(w*.664-mid[0]), w*.314, w*.515)
        out = np.clip((.829*w - mid[0])*.786, .084*w, .221*w)
        if self.f.p.i == 6 and self.side == 1:
            # The seller's low left thumb needs room for the index to close.
            out += .109*w
        drop = np.clip((-.362*w - mid[1])*.589, -.175*w, .076*w)
        def path(t):
            return np.array([height*t, mid[0] + out*t - .136*w*t*t,
                             mid[1]+drop*t - w*.031*t*t])
        base = np.array([-.292*self.span, .317*w, -.092*w])
        self.place('thumb',[base,path(.038),path(.482),path(1.)])
        n = 16
        v = np.arange(n) / n
        root = np.column_stack([np.interp(v, u, row, period=1.) for row in border.T])
        before, previous, old = 0., start, u
        for t in (.078,.163,.284,.377,.446,.517,.612,.686,.762,.833,.885,.94,.973,.993):
            x, y, z = path(t)
            r = radius * np.interp(t, [0,.279,.449,.609,.764,.854,.923,.973,.993],
                                   [1.,.913,.973,.882,.841,.813,.734,.497,.241])
            # The rotated nail faces out from the thumb, across the palm.
            angle = tau*v-pi/2
            side, up = np.cos(angle), np.sin(angle)
            bulge = step(.47,.76,t)
            yv = y + r*side*(1.-.142*bulge) + .249*step(.7,.858,side)*bulge
            zv = z + r*up*(.992+.081*bulge)
            target = np.column_stack((yv,zv))
            blend = step(-.075,.378,t)
            yz = lerp(root + (np.array([y,z])-mid),target,blend)
            ring = self.insert(self.hand_local(np.full(n,x), *yz.T))
            self.join(previous,ring,before,t,chart,old,v)
            before,previous,old = t,ring,v
        self.close(previous, before, path(1.), chart)

    def finalize(self):
        verts = np.array(self.vertices, dtype='f')
        tri = np.vstack((self.data['tri'][self.kept],np.array(self.faces,dtype='i')))
        uv = np.concatenate((self.data['uv'][self.kept],np.array(self.uv,dtype='f')))
        used = np.flatnonzero(np.bincount(tri.ravel(), minlength=len(verts)))
        index = np.full(len(verts), -1, dtype='i')
        index[used] = np.arange(len(used))
        tri = index[tri]
        verts = verts[used]
        # A short relaxation zone straddles the two cuts, especially on the
        # outside of the thumb where the old and new tangents can differ.
        for anchor, axis, length in self.limits.values():
            location = (verts-anchor) * (self.f.p.height*1000)
            u = location @ axis / length
            zone = (np.abs(u) < .146) & (np.linalg.norm(location,axis=1) < .684*length)
            idx = np.flatnonzero(zone)
            local = tri[zone[tri].any(axis=1)]
            a = local.ravel()
            b = np.roll(local,-1,axis=1).ravel()
            size = np.bincount(a,minlength=len(verts))[idx,None]
            fade = step(.143,.021,np.abs(u[idx]))[:,None]
            base = verts[idx].copy()
            for j in range(13):
                mean = np.stack([np.bincount(a, weights=row[b], minlength=len(verts))[idx]
                                 for row in verts.T], axis=1) / size
                verts[idx] += .466*fade*(mean - verts[idx]) + .024*(base-verts[idx])
        # Every new edge must have two incident faces with opposite winding.
        faces = tri[np.count_nonzero(self.kept):]
        original = self.data['tri'][self.kept]
        roots = np.unique(used[faces.ravel()])
        neighbors = np.isin(original, roots).any(axis=1)
        relevant = np.vstack((index[original[neighbors]], faces))
        first = relevant.ravel().astype('int64')
        last = np.roll(relevant,-1,axis=1).ravel().astype('int64')
        edges = (np.minimum(first,last)*len(verts)+np.maximum(first,last))
        ids, inv, incidence = np.unique(edges,return_inverse=True,return_counts=True)
        refit = (ids % len(verts)) >= np.count_nonzero(used<len(self.data['v']))
        if not np.all(incidence[refit] == 2):
            raise ValueError('Unsealed hand graft')
        if np.any(np.bincount(inv,weights=np.sign(last-first))[refit]):
            raise ValueError('Incorrect winding in hand graft')
        a,b,c = verts[faces].transpose(1,0,2).astype('d')
        if np.min(np.linalg.norm(np.cross(b-a,c-a),axis=1)) < 1.e-13:
            raise ValueError('Degenerate hand graft')
        guides = np.array([[self.joints[side,name] for name in NAMES] for side in (1,-1)])
        return dict(v=verts,tri=tri,uv=uv,original=used[used<len(self.data['v'])],guides=guides)


def graft(i, write_maps=True):
    p = PEOPLE[i-1]
    d = dict(np.load(WORK / f'fit_{i:02d}.npz'))
    f = Figure(p,d['v'])
    charts = allocate(d['uv'])
    base = files(p, WORK / 'base_maps')
    with Image.open(base['D']) as image:
        arrays = np.array(image)
    r = Refit(d,f,charts,arrays)
    for side in (1,-1):
        r.hand(side)
    mesh = r.finalize()
    np.savez(WORK / f'hands_{i:02d}.npz', **mesh)
    if write_maps:
        from hand_atlas import bake
        bake(f,d,base,charts,arrays)
        import costume
        costume.repair(i)
    print(p.stem, len(mesh['tri']), 'triangles before reduction', flush=True)


def mesh_only(i):
    graft(i, False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('ids', type=int, nargs='*', default=list(range(1,25)))
    ap.add_argument('--mesh-only', action='store_true')
    ap.add_argument('--workers', type=int, default=2)
    args = ap.parse_args()
    run = mesh_only if args.mesh_only else graft
    if args.workers == 1:
        for i in args.ids:
            run(i)
    else:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            list(pool.map(run,args.ids))


if __name__ == '__main__':
    main()
