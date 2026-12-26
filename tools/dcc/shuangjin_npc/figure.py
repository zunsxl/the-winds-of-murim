"""Fit the project's 89-joint humanoid hierarchy to an individual Tripo sculpt.

Construction is based on the actual arm and foot sections in each rest pose.
All measurements and weights are evaluated before setting the final metre scale.
"""
import numpy as np

# Skirts sculpted as solid blocks, sealed by one flat cap that joins both
# legs just above the hem. Every other lower garment is already open.
SEALED = (5, 10, 12, 13, 18, 21, 22)
# Skirts whose boots fill the hem.
BOOTS = (12, 22)
# Hems with no width to spare. Drawing them over a trailing calf in a full
# stride would tear the cloth between the legs.
FITTED = (12, 15, 18, 22)
# Centre line between the instructor's trouser legs.
INSEAM = .001


def suffix(side):
    return '_l' if side > 0 else '_r'


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0., 1.)
    return t * t * (3. - 2. * t)


def lerp(a, b, t):
    return a + (b - a) * t


def unit(v):
    return v / max(np.linalg.norm(v), 1.e-8)


def fraction(vertices, start, end):
    d = end - start
    return np.einsum('ij,j->i', vertices - start, d) / np.dot(d, d)


def extent(points, axis, trim=.04):
    return np.quantile(points[:, axis], (trim, 1 - trim))


def center(points, trim=.04):
    return np.mean(np.quantile(points, (trim, 1 - trim), axis=0), axis=0)


def spread(v, edges, value, hold, region, reach):
    """Relax a scalar over the surface between held vertices.

    Solves a screened Laplace equation by conjugate gradients. Values away
    from the held vertices return to their own target within `reach`.
    """
    a, b = edges.T
    length = np.linalg.norm(v[a] - v[b], axis=1)
    degree = np.maximum(np.bincount(edges.ravel(), minlength=len(v)), 1)
    area = np.bincount(edges.ravel(), weights=np.repeat(length**2, 2),
                       minlength=len(v)) / degree * .87
    pull = area / reach**2 + 1e4 * np.where(region, hold**8, 1.)
    def apply(q):
        flow = q[a] - q[b]
        return pull * q + np.bincount(a, weights=flow, minlength=len(v)) \
            - np.bincount(b, weights=flow, minlength=len(v))
    target = np.asarray(value, dtype='d')
    out = target.copy()
    r = pull * target - apply(out)
    scale = 1. / (pull + degree)
    p = h = scale * r
    rate = r @ h
    for _ in range(400):
        if rate < 1e-9:
            break
        q = apply(p)
        t = rate / (p @ q)
        out += t * p
        r = r - t * q
        h = scale * r
        last, rate = rate, r @ h
        p = h + rate / last * p
    return np.clip(out, 0., 1.)


class Figure:
    def __init__(self, p, points):
        self.p = p
        self.v = np.asarray(points, dtype=np.float64)
        self.bones = {}
        self.arms, self.legs, self.fingers = {}, {}, {}
        self.x, self.y, self.z = self.v.T
        self.hips = center(self.v[(abs(self.z - .489) < .017) & (abs(self.x) < .144)], .1)
        self.chest = center(self.v[(abs(self.z - (p.shoulder - .087)) < .02)
                                   & (abs(self.x) < .106)], .08)
        self.head = center(self.v[(abs(self.z - (p.shoulder + .106)) < .018)
                                  & (abs(self.x) < .063)], .07)
        # The pivot of the skull belongs just behind the jaw. A tall cap
        # or a rain hat would otherwise skew the section around the brow.
        mask = ((abs(self.x - self.head[0]) < .014) & (self.z > p.shoulder + .06) &
                (self.z < p.shoulder + .15))
        self.nose = self.v[mask][np.argmin(self.y[mask])].copy()
        if p.i == 3:
            self.nose[2] -= 90. * .11 / 256.
        self.head[1] = np.clip(self.head[1], self.nose[1] + .051, self.nose[1] + .071)
        self.fit_joints()
        self.names = list(self.bones)
        self.ids = {k: i for i, k in enumerate(self.names)}

    def bone(self, name, parent, a, b):
        if name in self.bones or (parent and parent not in self.bones) or np.linalg.norm(b - a) < .0001:
            raise ValueError(f'Invalid joint {name}')
        self.bones[name] = (parent, a, b)

    def fit_joints(self):
        p, zero = self.p, np.zeros(3)
        self.bone('root', None, zero, np.array((0., 0., .07)))
        h, w = p.shoulder, p.waist
        pivot = max(h + .052, self.nose[2] - .018)
        self.spine = [
            ('pelvis', .51), ('spine_01', w - .012), ('spine_02', lerp(w, h, .175)),
            ('spine_03', lerp(w, h, .42)), ('spine_04', lerp(w, h, .663)),
            ('spine_05', h - .015), ('neck_01', lerp(h, pivot, .39)),
            ('neck_02', lerp(h, pivot, .674)), ('head', pivot), ('end', min(.991, pivot + .089)),
        ]
        def at(z):
            pt = lerp(self.hips, self.chest, step(.51, h, z))
            pt = lerp(pt, self.head, step(h - .013, h + .108, z))
            pt[2] = z
            return pt
        parent = 'root'
        for (key, z), (_, end) in zip(self.spine, self.spine[1:]):
            self.bone(key, parent, at(z), at(end))
            parent = key

        for side in (1, -1):
            label = suffix(side)
            start = at(h + .011) + [side * .019, -.009, 0.]
            sh, el, wr, tip = self.arm_line(side, start)
            self.arms[side] = sh, el, wr, tip
            self.bone('clavicle' + label, 'spine_05', start, sh)
            self.bone('upperarm' + label, 'clavicle' + label, sh, el)
            self.bone('lowerarm' + label, 'upperarm' + label, el, wr)
            self.bone('hand' + label, 'lowerarm' + label, wr, lerp(wr, tip, .49))
            self.digits(side, wr, tip)
            hip = at(.505) + [side * .054, .006, 0.]
            foot = self.v[(self.z < .063) & (self.x * side > .001)]
            ankle = center(foot)
            # The ankle sits between the heel and instep, behind the centre of the last.
            toe, heel = extent(foot, 1, .017)
            ankle[1], ankle[2] = lerp(toe, heel, .708), .052
            knee = lerp(ankle, hip, .477)
            knee[1] -= .018
            if p.skirt > .3:
                pts = self.v[(abs(self.z - knee[2]) < .025) & (self.x * side > .012)]
                knee[:2] = lerp(knee[:2], center(pts)[:2], .46)
            self.legs[side] = hip, knee, ankle
            ball = np.array([ankle[0] + .006 * side, lerp(toe, heel, .269), .022])
            self.bone('thigh' + label, 'pelvis', hip, knee)
            self.bone('calf' + label, 'thigh' + label, knee, ankle)
            self.bone('foot' + label, 'calf' + label, ankle, ball)
            self.bone('ball' + label, 'foot' + label, ball, np.array([ball[0], toe, .017]))
            for base in ('upperarm', 'lowerarm', 'thigh', 'calf'):
                _, a, b = self.bones[base + label]
                for j, t in enumerate((.33, .66), 1):
                    self.bone(f'{base}_twist_0{j}' + label, base + label,
                              lerp(a, b, t), lerp(a, b, t + .22))
        self.bone('ik_foot_root', 'root', zero, np.array([0., -.066, 0.]))
        self.bone('ik_hand_root', 'root', zero, np.array([0., .066, 0.]))
        self.bone('ik_hand_gun', 'ik_hand_root', *self.bones['hand_r'][1:])
        for side in (1, -1):
            for base, parent in (('foot', 'ik_foot_root'), ('hand', 'ik_hand_gun')):
                name = base + suffix(side)
                self.bone('ik_' + name, parent, *self.bones[name][1:])
        self.bone('interaction', 'root', zero, np.array([0., -.058, 0.]))
        self.bone('center_of_mass', 'root', zero, np.array([0., .056, 0.]))

    def arm_line(self, s, start):
        p = self.p
        sh = np.array([start[0] + s * (p.breadth - .019), self.chest[1] + .01, p.shoulder])
        distance = s * (self.x - sh[0])
        far = distance.max()
        tip = center(self.v[distance > far - .016])
        tip[0] = sh[0] + s * (far - .001)
        def joint(t):
            mask = (abs(distance - far * t) < .012) & (self.z > .464) & (self.z < p.shoulder + .075)
            subset = self.v[mask]
            if not len(subset):
                raise ValueError(f'Could not locate arm section for {p.stem}')
            a = center(subset)
            a[0] = sh[0] + s * far * t
            if np.ptp(subset[:, 2]) > .106:
                a[2] = np.quantile(subset[:, 2], .965) - .034
            return a
        el = joint(.45)
        el[2] = lerp(el[2], lerp(sh[2], tip[2], .45), .16)
        wrist_fraction = {6: .777}.get(p.i, .753)
        if p.i == 10 and s == 1:
            wrist_fraction = .826
        wr = joint(wrist_fraction)
        # Several hands hang well below the furthest point in X. Find their
        # distal arc from the wrist, excluding the bell sleeves.
        distal = self.v[((self.x - wr[0]) * s > 0.) & (self.z > .421)]
        radius = np.linalg.norm(distal - wr, axis=1)
        if p.i in (12, 22):
            radius[distal[:, 2] < .634] = 0.
        limit = np.quantile(radius, .993)
        fan = distal[radius > limit * .856]
        tip = wr + unit(center(fan, .06) - wr) * limit
        return sh, el, wr, tip

    def digits(self, s, wr, tip):
        side = suffix(s)
        axis = unit(tip - wr)
        dorsal = unit(np.cross((0., -1., 0.), axis)) * s
        front = unit(np.cross(axis, dorsal)) * s
        length = np.linalg.norm(tip - wr)
        # Fit the knuckles to cross-sections through the metacarpals and
        # fingertips. The thumb is on the leading edge of the palm and needs
        # its own oblique guide, not a fifth row across the knuckles.
        frame = np.stack([axis, front, dorsal], axis=1)
        q = (self.v - wr) @ frame / length
        u, v, w = q.T
        near = (u > 0.) & (u < 1.11) & (abs(v) < .706) & (abs(w) < .459)
        if self.p.i in (12, 22):
            near &= self.z > .629
        q = q[near]
        u, v, w = q.T
        mid = (u > .645) & (u < .794)
        lo, hi = np.quantile(v[mid], (.017, .983))
        width = np.clip(hi - lo, .359, .696)
        def world(t, across, up):
            return wr + (frame @ np.array([t, across, up])) * length
        def level(t, across, band):
            loc = ((abs(u - t) / .095) ** 2 + (abs(v - across) / band) ** 2)
            hits = np.flatnonzero(loc < 1.)
            if len(hits) < 8:
                hits = np.argsort(loc)[:12]
            return float(np.mean(np.quantile(w[hits], (.084, .916))))
        for finger, dx, reach in [('index', .877, .958), ('middle', .625, 1.),
                                  ('ring', .374, .935), ('pinky', .125, .831),
                                  ('thumb', 1., .59)]:
            parent = 'hand' + side
            if finger == 'thumb':
                area = (u > .135) & (u < .661)
                edge = float(np.quantile(v[area], .977))
                rim = area & (v > edge - .077)
                tip_u = np.clip(np.quantile(u[rim], .844), .35, .629)
                tip_v = max(edge - .038, hi + .041)
                pts = []
                for j, t in enumerate((0., .446, .738, 1.)):
                    along = lerp(.114, tip_u, t)
                    across = lerp(.3 * width, tip_v, t) + .059 * np.sin(t * np.pi)
                    up = level(along, across, .104)
                    pts.append(world(along, across, up))
            else:
                across = lo + dx * width
                cap = (abs(v - across) < width * .088) & (u > .66)
                if cap.sum() > 4:
                    reach = np.clip(.79 * np.quantile(u[cap], .907) + .21 * reach, .697, 1.01)
                if finger == 'pinky':
                    reach = min(reach, .854)
                pts = []
                for t in (0., .446, .749, 1.):
                    along = lerp(.453, reach, t)
                    at = across - .017 * (1. - t) * (dx - .5)
                    pts.append(world(along, at, level(along, at, width * .132)))
                meta_base = world(.052, across * .682, 0.)
            self.fingers[s, finger] = np.array(pts)
            if finger != 'thumb':
                meta = finger + '_metacarpal' + side
                self.bone(meta, parent, meta_base, pts[0])
                parent = meta
            for i, (a, b) in enumerate(zip(pts, pts[1:]), 1):
                name = f'{finger}_0{i}' + side
                self.bone(name, parent, a, b)
                parent = name

    def beard(self, v, edges):
        """Separate the chin lock from the jacket directly behind its tip."""
        x, depth, z = (v - self.nose).T
        region = (abs(x) < .028) & (z < -.035) & (z > -.115) & (depth < .046)
        a, b = edges[region[edges].all(axis=1)].T
        mask = region & (z > -.045) & (depth < .031)
        while True:
            count = mask.sum()
            mask[a[mask[b]]] = True
            mask[b[mask[a]]] = True
            if mask.sum() == count:
                return mask

    def leg_field(self, v, edges, triangles=None):
        """Separate the shins and boots from the skirt that joins them under the hem.

        The sculpts are single closed shells. A walk along the triangles from
        each sole climbs a shin almost vertically, but has to cross the whole
        underside of the hem before it reaches the skirt. The length of that
        detour tells the two surfaces apart where they nearly touch in space.
        Returns the left share, the ankle blend, the shin mask, the region that
        must not borrow from the other leg, and pairs of lining and cloth
        vertices that have to stay together.
        """
        x, y, z = v.T
        a, b = edges[(z[edges] < .36).all(axis=1)].T
        cost = np.linalg.norm(v[a] - v[b], axis=1)
        dist = []
        for s in (1, -1):
            d = np.full(len(v), .6, dtype='f')
            d[(z < .018) & (x * s > .013)] = 0.
            for _ in range(500):
                u, w = d[a] + cost, d[b] + cost
                if not ((u < d[b] - 1e-7).any() or (w < d[a] - 1e-7).any()):
                    break
                np.minimum.at(d, b, u)
                np.minimum.at(d, a, w)
            dist.append(d)
        tread = np.minimum(*dist)
        sole = step(-.043, .043, dist[1] - dist[0])
        left = (self.legs[1][2][0] + self.legs[-1][2][0]) * .5
        mid = lerp(left, self.hips[0], step(.05, .47, z))
        # The inspector's coat ends above his boots and the instructor's
        # trousers are sculpted as one closed piece down to the shins.
        hem = {9: .2, 15: .17}.get(self.p.i, self.p.skirt)
        solid = self.p.i in SEALED
        if hem < .19 or solid or self.p.i == 9:
            # A pace moves the feet apart by about .9 of their distance from
            # the hips. Spread that over enough cloth to stay under double
            # length, and no more, so the skirt still follows each leg. Three
            # narrow hems sit right behind the calf and have to move with it.
            pace = .36 if self.p.i in (9, 12, 22) else .3
            width = np.clip(pace * (.505 - z), .045, .2)
            t = (x - mid) / width
            panel = .5 + .5 * t / (1. + abs(t)**5)**.2
        else:
            width = .035 + .098 * step(hem - .157, hem + .012, z)
            panel = step(-width, width, x - mid)
        # Hold each leg up to the hem. The stub hidden above it may lean with
        # the cloth, which keeps its cut end inside the skirt.
        climb = max(hem + .01, .135)
        detour = tread - z
        shin = step(.034, .010, detour) * step(climb + .025, climb, z)
        # Two knees sculpted together under a coat still have to part.
        shin *= np.maximum(step(.01, .2, abs(dist[1] - dist[0])), step(.17, .14, z))
        guard = np.zeros_like(z)
        for s in (1, -1):
            _, knee, ankle = self.legs[s]
            t = fraction(v, ankle, knee)
            r = np.linalg.norm(v - ankle - t[:, None] * (knee - ankle), axis=1)
            # Cloth resting against a calf may trail it, but never follow
            # the other one.
            touch = .0615 / self.p.height
            guard = np.maximum(guard, step(touch + .03, touch, r) * step(.2, .135, z)
                               * (x * s > 0.))
        shin = np.where(shin > .97, 1., shin)
        side = np.where(tread < .5, sole, x > left)
        # Past the arch the lining belongs to the cloth. It stays with it.
        cloth = np.zeros_like(z)
        seams = np.empty((0, 2), dtype=edges.dtype)
        if solid:
            cloth = step(.06, .16, detour)
            if triangles is not None:
                # The lining faces the leg and the leg faces the lining.
                n = np.cross(v[triangles[:, 1]] - v[triangles[:, 0]],
                             v[triangles[:, 2]] - v[triangles[:, 0]])
                nx, ny = (np.bincount(triangles.ravel(), np.repeat(n[:, k], 3), len(v))
                          for k in (0, 1))
                size = np.maximum(np.hypot(nx, ny), 1e-12)
                nearest = np.where(sole > .5, 1, -1)
                axis = np.array([lerp(self.legs[s][2], self.legs[s][1], .3) for s in (-1, 1)])
                rx, ry = (v[:, :2] - axis[(nearest + 1) // 2, :2]).T
                facing = (nx * rx + ny * ry) / np.maximum(size * np.hypot(rx, ry), 1e-12)
                cloth = np.maximum(cloth, step(.1, -.3, facing) * step(.008, .025, detour))
                # Tack every point of the lining to the cloth it hangs from.
                away = (nx * (x - mid) + ny * (y - axis[:, 1].mean())) / size
                span = np.hypot(x - mid, y - axis[:, 1].mean())
                inner = np.flatnonzero((cloth > .5) & (away < -.2 * span) & (z < .32))
                outer = np.flatnonzero((detour > .03) & (away > .3 * span) & (z < .36)
                                       & (abs(x) < .2))
                for part in np.array_split(inner, 1 + len(inner) // 400):
                    gap = ((v[part, None] - v[outer]) ** 2).sum(axis=2)
                    best = gap.argmin(axis=1)
                    held = gap[np.arange(len(part)), best] < .035**2
                    seams = np.concatenate((seams, np.stack(
                        (part, outer[best]), axis=1)[held].astype(edges.dtype)))
        if self.p.i == 15:
            # Each trouser leg is held up to the tunic, apart from the inseam.
            leg = step(.305, .275, z) * step(.011, .017, abs(x - INSEAM)) * (z > .14)
            side = np.where(leg > shin, x > INSEAM, side)
            shin = np.maximum(shin, leg)
        share = spread(v, edges, lerp(panel, side, shin), np.maximum(shin, .55 * cloth),
                       z < .47, .05)
        return share, step(.106, .025, tread) * shin, shin, guard, seams

    def weights(self, v, edges, frames=None, face_vertices=None, triangles=None):
        """Generate continuous torso/limb fields, relax along sewn edges, then prune."""
        x, y, z = v.T
        table = np.zeros((len(self.bones), len(v)), dtype=np.float32)
        def paint(key, values):
            table[self.ids[key]] += values
        def roll(base, label, t, values, ease=1.):
            amount = values
            for j, peak in enumerate((.328, .685), 1):
                part = values * step(.45, .987, values) * .392 * step(.345, 0, np.abs(t - peak)) * ease
                paint(f'{base}_twist_0{j}' + label, part)
                amount = amount - part
            paint(base + label, amount)

        if self.p.i in (12, 22):
            # Flood the two loose bell sleeves below the armpit, following
            # triangle edges. In projection the robe panels overlap the skirt.
            a, b = edges.T
            keep = (z[a] < .663) & (z[b] < .663)
            a, b = a[keep], b[keep]
            drape = (np.abs(x) > .213) & (z < .663)
            while True:
                count = drape.sum()
                drape[a[drape[b]]] = True
                drape[b[drape[a]]] = True
                if drape.sum() == count:
                    break
        body = np.ones_like(z)
        for s in (1, -1):
            tail = suffix(s)
            shoulder, elbow, wrist, tip = self.arms[s]
            u = fraction(v, shoulder, elbow)
            w = fraction(v, elbow, wrist)
            # Loose cuffs below the arm must travel with the arm. The inside of
            # the armpit stays on the chest until it clears the side seam.
            side = s * (x - shoulder[0])
            top = step(self.p.shoulder - .126, self.p.shoulder + .026, z)
            armpit = side + .035 * (top - .49)
            margin = step(-.033, .117, side)
            arm = step(-.057, .02, armpit)
            shoulder_rise = .156 * margin + .181 * step(.084, .157, side)
            arm *= step(self.p.shoulder - .139, self.p.shoulder - .023, z + shoulder_rise)
            arm *= 1 - step(self.p.shoulder + .052, self.p.shoulder + .079, z)
            if self.p.i in (12, 22):
                # The broker's hanging sleeves run well below the belt, clear
                # of her narrower skirt. Keep the long cuff on the forearm.
                cloth = drape & (s * x > 0)
                seam = step(-.028, .059, side + .173 * (.652 - z))
                arm = np.where(cloth, lerp(seam, arm, step(.595, .663, z)), arm)
                arm = np.where((~cloth) & (z < .657), 0., arm)
                paint('spine_05', cloth * (1 - arm))
                body -= cloth * (1 - arm)
            el_mix = step(.79, 1.2, .5 * (u + w + 1.))
            wr_mix = step(.886, 1.078, w)
            if self.p.i in (12, 22):
                # Spread rotation along the forearm beneath each wide cuff.
                wr_mix = self.cuff(w) * step(.65, .69, z)
                hang = step(.041, .167, elbow[2] - z)
                seam = step(-.105, .047, s * (x - elbow[0]) + .145 * hang)
                el_mix = lerp(el_mix, seam, step(.024, .096, elbow[2] - z))
            cap = 1 - step(-.044, .037, side + .004 * top)
            if frames:
                from tailoring import sleeve
                full = self.p.i in (12, 22)
                new, el_mix = sleeve(frames, v, edges, tail, side, full, arm,
                                     el_mix, wr_mix, cap, self.p.shoulder)
                if full:
                    paint('spine_05', cloth * (arm - new))
                    body -= cloth * (arm - new)
                arm = new
            body -= arm
            paint('clavicle' + tail, arm * cap * (1. - el_mix))
            roll('upperarm', tail, u, arm * (1 - cap) * (1 - el_mix))
            roll('lowerarm', tail, w, arm * el_mix * (1 - wr_mix))
            self.hand_weights(table, s, v, arm * wr_mix)

        alpha = step(.549, .43, z)
        rest = body * (1 - alpha)
        previous = rest
        # A shoulder pad can be as high as the first neck vertebra. Only
        # the collar and the central throat should follow the neck pivot.
        h = self.p.shoulder
        shoulder = step(.047, .083, np.abs(x - self.chest[0])) * step(h + .101, h + .066, z)
        spine_z = lerp(z, np.minimum(z, h - .017), shoulder)
        if self.p.i in (3, 8, 9, 14, 19, 22, 24):
            lock = self.beard(v, edges)
            spine_z[lock] = self.nose[2] + .043
        for i, (key, _) in enumerate(self.spine[:-1]):
            if key == 'head':
                paint(key, previous)
                break
            next_z = self.spine[i + 1][1]
            radius = (.017 if i >= 6 else .023) if i >= 5 else .041
            zloc = spine_z
            if i >= 5:
                # A long beard and swept side locks turn with the face.
                zloc = spine_z + .032 * step(.028, .07, self.chest[1] - y) * step(.773, .858, z)
            part = rest * step(next_z - radius, next_z + radius, zloc)
            paint(key, np.maximum(previous - part, 0))
            previous = part

        fraction_l, ankle_mix, shin, guard, seams = self.leg_field(v, edges, triangles)
        # Beside a calf the pelvis stands in for an equal pull from both legs.
        # The cloth lags as before, without a hold on the opposite shin.
        both = np.minimum(fraction_l, 1. - fraction_l) * guard * (1. - shin)
        paint('pelvis', body * alpha * 2. * both)
        for s, portion in ((1, fraction_l), (-1, 1. - fraction_l)):
            hip, knee, ankle = self.legs[s]
            tail = suffix(s)
            t, u = fraction(v, hip, knee), fraction(v, knee, ankle)
            k = step(knee[2] + .063, knee[2] - .046, z)
            a = ankle_mix
            toe = self.bones['ball' + tail][1][1]
            b = step(toe + .019, toe - .022, y)
            weight = np.maximum(body * alpha * (portion - both), 0)
            # Cloth shared by both legs hangs from four joints already. It
            # has no use for the roll of a single thigh or calf.
            own = step(.8, .98, portion - both)
            roll('thigh', tail, t, weight * (1. - k), own)
            roll('calf', tail, u, weight * k * (1. - a), own)
            paint('foot' + tail, weight * a * (1. - b))
            paint('ball' + tail, weight * a * b)

        # Jacobi relaxation keeps coincident UV loops together. Fine hand
        # influences are only relaxed once to avoid blurring individual digits.
        a, b = edges.T
        degree = np.maximum(np.bincount(edges.ravel(), minlength=len(v)), 1)
        for j, row in enumerate(table):
            if not row.any():
                continue
            reps = 1 if self.names[j].startswith(('index', 'thumb', 'middle', 'ring', 'pinky')) else 4
            for _ in range(reps):
                mean = np.bincount(a, weights=row[b], minlength=len(v))
                mean += np.bincount(b, weights=row[a], minlength=len(v))
                row[:] = .45 * row + .55 * mean / degree
        # Retain a twist only when there is room for it alongside the main
        # joints. Folding a discarded twist back into its parent preserves
        # the total influence of each limb on a robe panel.
        # Consolidate the torso contribution near the underarm. Several
        # small spine weights competing with a clavicle can leave a bright
        # stretched seam where the armpit changes sides.
        cols = np.flatnonzero((body < .999) & (z > .492) & (body > .001))
        if len(cols):
            spinal = np.array([self.ids[name] for name, _ in self.spine[:-1]])
            slot = np.ix_(spinal, cols)
            sub = table[slot]
            active = np.argmax(sub, axis=0)
            total = sub.sum(axis=0)
            sub *= .367
            sub[active, np.arange(len(cols))] += total * .633
            table[slot] = sub
        if face_vertices is not None:
            # These rigs have no jaw or expression joints. The face should
            # move with the skull. A neck/clavicle mix here can pinch one
            # cheek as soon as the resident turns. Fall off over the actual
            # surface so a nearby collar or loose strand is not dragged.
            radius = .025 / self.p.height
            distance = np.full(len(v), radius)
            distance[face_vertices] = 0.
            local = edges[(z[edges] > self.nose[2] - .08).all(axis=1)]
            a, b = local.T
            lengths = np.linalg.norm(v[a] - v[b], axis=1)
            for _ in range(40):
                previous_a = distance[a]
                previous_b = distance[b]
                np.minimum.at(distance, a, previous_b + lengths)
                np.minimum.at(distance, b, previous_a + lengths)
                if (np.array_equal(distance[a], previous_a)
                        and np.array_equal(distance[b], previous_b)):
                    break
            support = step(radius, .001, distance)
            table *= (1. - support)[None,:]
            table[self.ids['head']] += support
        # The relaxation above bleeds across the top of each shin. A calf
        # must never borrow from the other leg.
        for s, own in ((1, fraction_l), (-1, 1. - fraction_l)):
            keep = 1. - np.maximum(guard * (own < .5), shin * step(.5, .02, own))
            for name in self.names:
                if name.endswith(suffix(s)) and name.startswith(('thigh', 'calf', 'foot', 'ball')):
                    table[self.ids['pelvis']] += table[self.ids[name]] * (1. - keep) * (1. - shin)
                    table[self.ids[name]] *= keep
        from tailoring import layers, limit, settle
        cover = None
        final = 0. if self.p.i in SEALED + (9,) else .3
        if triangles is not None and self.p.i not in FITTED:
            # Coats and skirts have to stay outside the legs they lie over.
            # Tie their lining to the outer cloth so that both move alike.
            legs = [k.startswith(('pelvis', 'thigh', 'calf', 'foot', 'ball')) for k in self.names]
            low = table[legs].sum(axis=0) > .6
            cover = layers(v, triangles, low)
            lining, cloth = layers(v, triangles, low, .02, .005, -1.)[:2]
            seams = np.concatenate((seams, np.stack((lining, cloth), axis=1).astype(edges.dtype)))
        ids, vals = limit(self, table, 7)
        bonds = np.concatenate((edges, seams))
        if frames:
            vals = settle(self, v, bonds, frames, ids, vals, face_vertices,
                          cover=cover)
        table[:] = 0.
        table[ids, np.arange(len(v))[:, None]] = vals
        ids, vals = limit(self, table, 4)
        if not np.isfinite(vals).all() or vals.sum(axis=1).min() < .1:
            raise ValueError('Unassigned or non-finite weight')
        if frames:
            vals = settle(self, v, bonds, frames, ids, vals, face_vertices, 20, cover=cover)
            vals = settle(self, v, bonds, frames, ids, vals, face_vertices, 400, 1.6,
                          cover if final else None, final)
            if triangles is not None and self.p.i in BOOTS:
                from tread import hem
                table[:] = 0.
                table[ids, np.arange(len(v))[:, None]] = vals
                ids, vals = limit(self, hem(self, v, triangles, table), 4)
                vals = settle(self, v, bonds, frames, ids, vals, face_vertices, 60, 1.6)
        ids, vals = ids.T, vals.T
        vals[vals < .002] = 0.
        vals /= vals.sum(axis=0)
        # Store exact multiples of 1/1024, with the residual on the largest influence.
        quantized = np.rint(vals * 1024.).astype('int32')
        quantized[np.argmax(vals, axis=0), np.arange(len(v))] += 1024 - quantized.sum(axis=0)
        return ids.T, quantized.T

    def cuff(self, w):
        return step(.804, 1.042, w)

    def hand_weights(self, table, side, v, weight):
        mask = np.flatnonzero(weight > 0)
        palm = v[mask]
        _, _, wrist, tip = self.arms[side]
        along = fraction(palm, wrist, tip)
        tail = suffix(side)
        digits = ('thumb', 'index', 'middle', 'ring', 'pinky')
        positions = [self.fingers[side, d] for d in digits]
        distance = [np.linalg.norm(palm - lerp(pts[0], pts[-1],
                    np.clip(fraction(palm, pts[0], pts[-1]), 0, 1)[:, None]), axis=1) for pts in positions]
        choices = np.argmin(distance, axis=0)
        hand = weight[mask] * step(.514, .148, along)
        table[self.ids['hand' + tail], mask] = hand
        for index, (digit, pts) in enumerate(zip(digits, positions)):
            member = choices == index
            load = (weight[mask] - hand) * member
            if digit != 'thumb':
                meta = load * step(.54, .339, along)
                table[self.ids[digit + '_metacarpal' + tail], mask] = meta
                load -= meta
            t = fraction(palm, pts[0], pts[-1])
            k, j = step(.29, .535, t), step(.613, .852, t)
            for n, values in enumerate((1. - k, k - j, j), 1):
                table[self.ids[f'{digit}_0{n}' + tail], mask] = load * values
