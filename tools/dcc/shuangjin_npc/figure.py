"""Fit the project's 89-joint humanoid hierarchy to an individual Tripo sculpt.

Construction is based on the actual arm and foot sections in each rest pose.
All measurements and weights are evaluated before setting the final metre scale.
"""
import numpy as np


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

    def leg_field(self, v, edges):
        """Follow the shoes up the inside of the hems before blending a shared skirt.

        Two vertices on opposite surfaces of a robe can be millimetres apart in
        space and a handspan apart along the cloth. A walk along the triangles
        keeps the near ankle independent, even on the two floor-length robes.
        """
        x, y, z = v.T
        a, b = edges.T
        keep = (z[a] < .207) & (z[b] < .207)
        a, b = a[keep], b[keep]
        cost = np.linalg.norm(v[a] - v[b], axis=1)
        dist = []
        for s in (1, -1):
            d = np.full(len(v), .215, dtype='f')
            d[(z < .018) & (x * s > .013)] = 0.
            for _ in range(96):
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
        hem = self.p.skirt
        width = .035 + .098 * step(hem - .157, hem + .012, z)
        if hem < .208:
            width = .147 + .035 * step(.25, .079, z)
        panel = step(-width, width, x - mid)
        # Fade out the foot field before reaching an intact panel. The
        # inspector, scribe and other long skirts can hang over the ankles.
        limit = min(.188, max(.139, hem * 1.24))
        foot = step(limit, .047, tread)
        return lerp(panel, sole, foot), step(.106, .025, tread)

    def weights(self, v, edges, frames=None, face_vertices=None):
        """Generate continuous torso/limb fields, relax along sewn edges, then prune."""
        x, y, z = v.T
        table = np.zeros((len(self.bones), len(v)), dtype=np.float32)
        def paint(key, values):
            table[self.ids[key]] += values
        def roll(base, label, t, values):
            amount = values
            for j, peak in enumerate((.328, .685), 1):
                part = values * step(.45, .987, values) * .392 * step(.345, 0, np.abs(t - peak))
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

        fraction_l, ankle_mix = self.leg_field(v, edges)
        for s, portion in ((1, fraction_l), (-1, 1. - fraction_l)):
            hip, knee, ankle = self.legs[s]
            tail = suffix(s)
            t, u = fraction(v, hip, knee), fraction(v, knee, ankle)
            k = step(knee[2] + .063, knee[2] - .046, z)
            a = ankle_mix
            toe = self.bones['ball' + tail][1][1]
            b = step(toe + .019, toe - .022, y)
            weight = np.maximum(body * alpha * portion, 0)
            roll('thigh', tail, t, weight * (1. - k))
            roll('calf', tail, u, weight * k * (1. - a))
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
        indices = np.argpartition(table, -4, axis=0)[-4:]
        minimum = np.min(np.take_along_axis(table, indices, axis=0), axis=0)
        for key, (parent, _, _) in self.bones.items():
            if '_twist_' in key:
                i = self.ids[key]
                fold = np.where(table[i] <= minimum + .009, table[i], 0.)
                table[self.ids[parent]] += fold
                table[i] -= fold
        ids = np.argpartition(table, -4, axis=0)[-4:]
        vals = np.take_along_axis(table, ids, axis=0)
        if not np.isfinite(vals).all() or vals.sum(axis=0).min() < .1:
            raise ValueError('Unassigned or non-finite weight')
        vals[vals < .002] = 0.
        vals /= vals.sum(axis=0)
        if frames:
            from tailoring import redistribute
            redistribute(self, v, edges, frames, ids.T, vals.T)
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
