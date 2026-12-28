"""Stance, balance, and props held in the hands. Stage 7 of build.py.

Each person's stance is cast/<NN>/pose.json. The units are metres and degrees in
armature space: the person faces -Y, their left is +X. Every key is optional.

  weight  {"leg": "r", "share": .8, "bend": 6}  how much of the body the leg carries, and its knee
  load    [{"kg": 9, "bone": "spine_04", "at": [x, y, z]}]  what else pulls on the balance
  hips    {"turn", "list", "pitch", "shift": [x, y]}  list raises the hip of the loaded leg
  spine   {"pitch", "lean", "turn"}  lean and turn are positive to the left, pitch forward
  curve   shares of the five spine joints, from the waist up
  head    {"turn", "nod", "tilt"}  where the face points, whatever the body does
  feet    {"l": {"out": 9, "at": [x, y]}}  at moves the sole from its place in the bind pose
  arms    {"l": {...}}  see `reach_arm`
  props   {"glaive": {...}}  see pose_props.py
"""
from math import cos, pi, radians, sin
import copy
import json
import zlib

import numpy as np

import core
import face_keys
import pose_hand as hands
import pose_props as props
from pose_rig import SIDES, SPINE, Hand, Rig, arm, frame, leg, turn, unit

CURVE = (.12, .2, .24, .24, .2)
NECK = (.24, .52, 1.)
LEFT, BACK, UP = np.eye(3)


def body_turn(row):
    """Pitch, then lean, then turn."""
    return (turn(UP, row.get('turn', 0.)) @ turn(BACK, row.get('lean', 0.))
            @ turn(LEFT, row.get('pitch', 0.)))


def influences(obj, rig):
    """Joint ids and weights of every vertex as rows of four."""
    count = len(obj.data.vertices)
    ids, w = np.zeros((count, 4), dtype='i'), np.zeros((count, 4))
    table = np.array([rig.ids.get(g.name, -1) for g in obj.vertex_groups])
    for vertex in obj.data.vertices:
        rows = sorted(((g.weight, table[g.group]) for g in vertex.groups
                       if g.weight > 0. and table[g.group] >= 0), reverse=True)[:4]
        for j, (weight, joint) in enumerate(rows):
            ids[vertex.index, j], w[vertex.index, j] = joint, weight
    return ids, w / np.maximum(w.sum(axis=1), 1e-9)[:, None]


def triangles(obj):
    out = np.empty(3 * len(obj.data.loop_triangles), dtype='i')
    obj.data.loop_triangles.foreach_get('vertices', out)
    return out.reshape(-1, 3)


def closed_body(ctx, rig):
    """The pinned skin, which is closed, so that it has a volume. Costume cuts the working one open.

    The cache numbers the joints as they stand without helper bones. Blender lists a new bone right behind the other children of its parent,
    so one on the spine or on an arm moves the number of every joint behind it, the legs above all. Until 27 December 2026 09:20 that was
    overlooked: 12 had no weight on its thigh twists, and a hand laid down after the weights met a body bent by the wrong joints.
    """
    own = np.array([k for k, n in enumerate(rig.names) if not n.startswith('aux_')])
    cache = core.WORK / 'rig' / 'islands' / f'{ctx.p.i:02d}_body.npz'
    if not cache.is_file():
        for obj in props.pinned(ctx.p, 'Body'):
            ids, weights = influences(obj, rig)
            back = np.zeros(len(rig.names), 'i')
            back[own] = np.arange(len(own))
            np.savez(cache, v=core.vertices(obj), ids=back[ids], weights=weights, tri=triangles(obj))
    data = np.load(cache)
    return data['v'], own[data['ids']].astype('i'), data['weights'], data['tri']


class Body:
    """The body mesh with the numbers a pose has to answer to."""

    def __init__(self, ctx, rig, gone=()):
        """`gone` lists vertices of the Equipment that leave their place: props taken in hand and pieces to delete."""
        self.rig = rig
        self.points = core.vertices(ctx.body)
        self.ids, self.weights = influences(ctx.body, rig)
        self.triangles = triangles(ctx.body)
        self.gear, self.objects, self.pulled = [], [], set()
        for part in ('Equipment', 'Garments'):
            obj = ctx.object(part)
            if obj is not None and len(obj.data.vertices):
                tri = triangles(obj)
                if part == 'Equipment' and len(gone):
                    tri = tri[~np.isin(tri, gone).any(axis=1)]
                self.gear.append((core.vertices(obj), *influences(obj, rig), tri, self.labels(ctx, obj, part)))
                self.objects.append(obj)
        self.softened = False
        self.closed = closed_body(ctx, rig)
        self.skins = {tail: hands.Skin(rig, tail, self.points, self.ids, self.weights, self.triangles)
                      for tail in SIDES}

    @staticmethod
    def labels(ctx, obj, part):
        """What each point belongs to: a garment piece by name, or a pinned island by number."""
        out = np.full(len(obj.data.vertices), '', dtype='<U40')
        if part == 'Equipment':
            for k, rows in props.find(ctx, range(len(props.pinned_table(ctx.p)[0]))).items():
                out[rows] = str(k)
        elif 'pieces' in obj:
            owner = np.empty(len(out), 'i')
            obj.data.attributes['Piece'].data.foreach_get('value', owner)
            out = np.array(json.loads(obj['pieces']), dtype='<U40')[np.clip(owner, 0, None)]
        return out

    @staticmethod
    def named(label, wanted):
        """Mask of the points whose piece has one of these names, or a name that starts with it."""
        return np.isin(label, [n for n in np.unique(label) if any(n == str(q) or n.startswith(f'{q} ') for q in wanted)])

    def surface(self, wanted):
        """The posed pieces with these names as something to touch."""
        found = [(self.rig.skin(points, ids, weights), tri[self.named(label, wanted)[tri[:, 0]]])
                 for points, ids, weights, tri, label in self.gear]
        return hands.Union([hands.Surface(x, tri, .09, .02) for x, tri in found if len(tri)])

    def pull(self, wanted, middle, way, reach=.16):
        """Lift pieces off the cloth around a place in the pose, as a hand does to get its fingers behind a rope."""
        for k, (points, ids, weights, tri, label) in enumerate(self.gear):
            rows = np.flatnonzero(self.named(label, wanted))
            if len(rows):
                far = np.linalg.norm(self.rig.skin(points[rows], ids[rows], weights[rows]) - middle, axis=1)
                move = (np.cos(.5 * pi * np.clip(far / reach, 0., 1.)) ** 2)[:, None] * way
                turned = np.einsum('nkij,nk->nij', self.rig.world()[ids[rows]][:, :, :3, :3], weights[rows])
                points[rows] += np.linalg.solve(turned, move[:, :, None])[:, :, 0]
                self.pulled.add(k)

    def piece(self, wanted, spacing=.004):
        """Points spread evenly over the posed pieces with these names, or name starts, or island numbers."""
        found = []
        for points, ids, weights, tri, label in self.gear:
            tri = tri[self.named(label, wanted)[tri[:, 0]]]
            if not len(tri):
                continue
            a, b, c = self.rig.skin(points, ids, weights)[tri].transpose(1, 0, 2)
            sides = np.stack([np.linalg.norm(q, axis=1) for q in (b - a, c - b, a - c)]).max(axis=0)
            for n in np.unique(np.ceil(sides / spacing).clip(1, 200).astype(int)):
                some = np.ceil(sides / spacing).clip(1, 200).astype(int) == n
                u, w = np.array([(i, k) for i in range(n) for k in range(n - i)]).T[:, :, None, None] / n + 1. / (3. * n)
                found.append((a[some] + u * (b - a)[some] + w * (c - a)[some]).reshape(-1, 3))
        return np.concatenate(found) if found else None

    def cloth(self):
        """The rows of the garments, without the gear."""
        return [(row[0], row[1], row[2]) for k, row in enumerate(self.gear) if k < len(self.objects) and 'Garments' in self.objects[k].name]

    def centre(self):
        """Centre of mass of the closed skin at even density."""
        points, ids, weights, tri = self.closed
        a, b, c = self.rig.skin(points, ids, weights)[tri].transpose(1, 0, 2)
        volume = np.einsum('ij,ij->i', a, np.cross(b, c)) / 6.
        return ((a + b + c) * .25 * volume[:, None]).sum(axis=0) / volume.sum(), float(volume.sum())

    def obstacle(self, tail, gear=True, reach=.34):
        """Everything one hand can rest on, posed. Its own arm is left out, and so is what lies out of reach."""
        names = np.array(self.rig.names)
        own = np.array([n.endswith('_' + tail) and n.startswith(
            ('hand', 'lowerarm', 'upperarm', *hands.DIGITS)) for n in names])
        rows = [(self.points, self.ids, self.weights, self.triangles)] + (self.gear if gear else [])
        fields = []
        for points, ids, weights, tri, *_ in rows:
            # Sleeves and cuffs of this arm move with it, so they are no obstacle either.
            share = np.where(own[ids], weights, 0.).sum(axis=1)
            tri = tri[(share[tri] < .25).all(axis=1)]
            x = self.rig.skin(points, ids, weights)
            tri = tri[np.linalg.norm(x[tri[:, 0]] - self.rig.posed('middle_01_' + tail), axis=1) < reach]
            if len(tri):
                fields.append(hands.Surface(x, tri, .09, .02))        # Hidden skin is cut away, so only shallow points are surely inside.
        return hands.Union(fields)


def stand(rig, spec, shift, drop):
    """Hips, spine, head and both legs. Returns how far each foot falls short."""
    weight = spec.get('weight', {})
    loaded = weight.get('leg', 'r')
    hips = spec.get('hips', {})
    base = body_turn({'turn': hips.get('turn', 0.), 'pitch': hips.get('pitch', 0.),
                      'lean': -SIDES[loaded] * hips.get('list', 0.)})
    rig.set('pelvis', base, (shift[0], shift[1], -drop))
    spine = spec.get('spine', {})
    for name, share in zip(SPINE, spec.get('curve', CURVE)):
        # Turns add up from the hips, so a share of each angle goes to every joint.
        rig.set(name, body_turn({k: v * share for k, v in spine.items()}))
    neck = rig.rotation('spine_05')
    face = body_turn({'turn': spec.get('head', {}).get('turn', 0.),
                      'pitch': spec.get('head', {}).get('nod', 0.),
                      'lean': spec.get('head', {}).get('tilt', 0.)})
    for name, share in zip(('neck_01', 'neck_02', 'head'), NECK):
        rig.aim(name, blend(neck, face, share))
    short = {}
    for tail in SIDES:
        foot = spec.get('feet', {}).get(tail, {})
        short[tail] = leg(rig, tail, foot.get('at', (0., 0.)), foot.get('out', 8.), foot.get('knee', 0.))
    return short


def blend(a, b, t):
    from pose_rig import quaternion
    p, q = quaternion(a), quaternion(b)
    if p @ q < 0.:
        q = -q
    m = p * (1. - t) + q * t
    w, x, y, z = m / np.linalg.norm(m)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def knee(rig, tail):
    a, b, c = (rig.posed(k + '_' + tail) for k in ('thigh', 'calf', 'foot'))
    return float(np.degrees(np.arccos(np.clip(unit(b - a) @ unit(c - b), -1., 1.))))


def balance(rig, body, spec, loads, place_arms, rounds=7):
    """Shift the hips until the feet carry the body in the wanted shares, and lower them to bend the knee."""
    weight = spec.get('weight', {})
    leg_, share, bend = weight.get('leg', 'r'), weight.get('share', .5), weight.get('bend', 6.)
    other = 'l' if leg_ == 'r' else 'r'
    shift = np.array([*spec.get('hips', {}).get('shift', (0., 0.))], dtype='d')
    aimed = 'shift' not in spec.get('hips', {})
    drop = weight.get('drop', .004)
    for _ in range(rounds):
        short = max(stand(rig, spec, shift, drop).values())
        place_arms()
        centre, volume = body.centre()
        mass = 985. * volume * .62       # Clothes hold air, so count a good half of the shell.
        total, middle = mass, centre * mass
        for load in loads:
            at = load['at']() if callable(load['at']) else np.asarray(load['at'])
            total, middle = total + load['kg'], middle + load['kg'] * at
        middle /= total
        near, far = (rig.posed('foot_' + t) for t in (leg_, other))
        toe = {t: rig.posed('ball_' + t) for t in (leg_, other)}
        near, far = (.42 * a + .58 * toe[t] for a, t in ((near, leg_), (far, other)))
        goal = share * near + (1. - share) * far
        if aimed:
            shift += .92 * (goal - middle)[:2]
        # A bent knee shortens the leg by about l * (1 - cos(bend / 2)).
        length = np.linalg.norm(rig.at('thigh_' + leg_) - rig.at('foot_' + leg_))
        now = knee(rig, leg_)
        drop += length * .5 * (radians(bend) ** 2 - radians(now) ** 2) * .25
        rig.note = {'mass_kg': round(total, 1), 'centre': np.round(middle, 3).tolist(),
                    'share': round(float(((middle - far)[:2] @ (near - far)[:2])
                                         / max((near - far)[:2] @ (near - far)[:2], 1e-9)), 3),
                    'knee': {t: round(knee(rig, t), 1) for t in SIDES},
                    'hips': [round(float(k), 4) for k in (*shift, -drop)]}
    # Both soles must reach the ground, even where that bends the knees a little more.
    for _ in range(12):
        if short < 5e-5:
            break
        drop += 1.3 * short
        short = max(stand(rig, spec, shift, drop).values())
    place_arms()
    rig.note['short_mm'] = round(1000. * short, 3)


def grip_frame(skin, spec, local):
    """Where a held thing sits in the bind hand: a matrix from its own space to bind space.

    A thing's own space has its origin at the grip and its long axis on +Z. +X looks away from the palm.
    """
    hand, rule = skin.hand, {**hands.GRIPS[spec['grip']], **spec.get('fit', {})}
    if rule.get('across'):
        shape = {k: v for k, v in {**rule['first'], **rule.get('free', {}), **spec.get('free', {})}.items() if k != 'thumb'}
        m = hands.across(skin, rule['across'], shape, local)
        if spec.get('roll'):
            m[:3, :3] = turn(m[:3, 2], spec['roll']) @ m[:3, :3]
        return m
    z = hand.direction(*rule['axis'])
    x = hand.direction(*rule.get('front', (0., 0., 1.) if abs(rule['axis'][2]) < .8 else (1., 0., 0.)))
    m = np.eye(4)
    m[:3, 2] = z
    m[:3, 0] = unit(x - z * (x @ z))
    m[:3, 1] = np.cross(m[:3, 2], m[:3, 0])
    if spec.get('roll'):
        m[:3, :3] = turn(z, spec['roll']) @ m[:3, :3]
    m[:3, 3] = hand.point(*rule['at'])
    if rule['seat'] is not None:
        way = hand.direction(*rule['seat'])
        parts = rule.get('against', ('hand', 'index_m', 'middle_m', 'ring_m', 'pinky_m',
                                     'index_01', 'middle_01', 'ring_01', 'pinky_01'))
        for digit in hands.DIGITS[1:]:
            hands.bend(skin, digit, (*hands.OPEN, 0.))
        m[:3, 3] -= way * .1
        m[:3, 3] += hands.seat(skin, local.moved(m), parts, way, far=.2)
    return m


class Trunk:
    """How far the trunk with its clothes reaches round its own middle, by height and direction. Quick to ask."""
    STEP, WAYS = .015, 72

    def __init__(self, rig, body):
        names = np.array(rig.names)
        core_ = np.array([n.startswith(('pelvis', 'spine', 'thigh')) for n in names])
        x = []
        for points, ids, weights, *label in [(body.points, body.ids, body.weights), *body.cloth()]:
            on = np.where(core_[ids], weights, 0.).sum(axis=1) > .9
            x.append(rig.skin(points[on], ids[on], weights[on]))
        x = np.concatenate(x)
        line = np.array([rig.posed(n) for n in ('pelvis', 'spine_01', 'spine_02', 'spine_03', 'spine_04', 'spine_05', 'neck_01')])
        self.low, self.line = x[:, 2].min(), line
        r, z, a = self.place(x)
        self.reach = np.zeros((z.max() + 1, self.WAYS))
        np.maximum.at(self.reach, (z, a), r)
        for _ in range(2):                              # close small gaps between the points
            self.reach = np.maximum(self.reach, .97 * np.maximum(np.roll(self.reach, 1, 1), np.roll(self.reach, -1, 1)))

    def place(self, x):
        middle = np.stack([np.interp(x[:, 2], self.line[:, 2], self.line[:, k]) for k in (0, 1)], axis=1)
        d = x[:, :2] - middle
        a = (np.arctan2(d[:, 1], d[:, 0]) / (2. * np.pi) * self.WAYS).astype(int) % self.WAYS
        return np.linalg.norm(d, axis=1), np.maximum((x[:, 2] - self.low) / self.STEP, 0.).astype(int), a

    def depth(self, x, thick):
        """How far round things of this thickness stand in the trunk, metres."""
        r, z, a = self.place(x)
        inside = z < len(self.reach)
        return np.where(inside, self.reach[np.minimum(z, len(self.reach) - 1), a] + thick - r, 0.)


def easy_elbow(rig, tail, goal, wrist, wish=None, trunk=None):
    """The direction of the elbow that asks least of the wrist. A wish pulls it one way, the trunk pushes it out."""
    s, start = SIDES[tail], rig.posed('upperarm_' + tail)
    way = unit(np.asarray(wrist) - start)
    side = unit(np.cross(way, UP) if abs(way[2]) < .95 else LEFT)
    up = np.cross(side, way)
    if wish is not None:
        wish = np.asarray(wish, dtype='d')
        wish = unit(wish - way * (wish @ way))
    best = None
    for a in np.arange(0., 360., 8.):
        hint = cos(radians(a)) * side + sin(radians(a)) * up
        row = arm(rig, tail, goal, wrist, hint)
        elbow = np.array(row['elbow']) - start
        cost = ((row['wrist_flex'] / 45.) ** 2 + (row['wrist_side'] / 18.) ** 2 + (row['forearm_roll'] / 75.) ** 2
                + 30. * max(0., elbow[2] + .06) + 24. * max(0., -s * elbow[0] - .01) + 9. * max(0., s * elbow[0] - .17))
        if wish is not None:
            cost += 1.6 * (1. - hint @ wish)
        if trunk is not None:
            tip = np.array(row['elbow'])
            limb = np.concatenate([start + (tip - start) * np.linspace(.5, 1., 5)[:, None], tip + (np.asarray(wrist) - tip) * np.linspace(.15, .8, 5)[:, None]])
            cost += (max(0., trunk.depth(limb, np.r_[np.linspace(.048, .042, 5), np.linspace(.042, .032, 5)]).max() - .015) / .015) ** 2
        if best is None or cost < best[0]:
            best = cost, hint
    return best[1]


def facing(hand, spec, prop):
    """The turn of the hand that points its fingers, or the thing it holds, the wanted way."""
    if 'fingers' in spec:
        return frame(spec['fingers'], spec['palm']) @ frame(hand.along, hand.palm).T
    m = prop['frame']
    if 'front' in spec:
        return frame(spec['axis'], spec['front']) @ frame(m[:3, 2], m[:3, 0]).T
    return frame(spec['axis'], spec['face']) @ frame(m[:3, 2], hand.palm).T


def reach_arm(rig, body, tail, spec, prop=None):
    """Bring one arm to its place.

      shoulder  [raise, forward] in degrees for the collar bone
      hang      {"out", "forward", "bend", "in", "turn"}  an arm left to its own weight
      at        the wrist of an empty hand, or the grip point of a held thing
      fingers, palm   directions of the hand
      axis, face      direction of the held thing's long axis, and where the palm looks,
      axis, front     or where the thing's own +X points, for a book or tray
      over      [36] or ["Rope"]: `at` follows from the piece under the palm, `ahead` is its distance from the wrist
      press     slide the open hand this way until it lies on cloth or metal
      touch     true: each finger then closes until it touches too. Or a dict with changes to the grip `flat`
      hold      {"pieces": ["Chest rope"], "grip": "power", "along": [0, 0, 1], "length": .11}  close the hand on a piece
                that stays on the body, near `at`. `islands` names pinned pieces. `face` says where the palm looks.
                {"prop": ...} holds a cord of the other hand's prop, see `take_prop`
      elbow     a wish for the direction the elbow points to. The wrist decides the rest
      clear     true: the elbow also keeps out of the trunk and its clothes
      worn      true: the thing under this hand stays on the body when the arm goes out, such as a sword at the belt
      meet      {"prop", "aim": [x, y, z], "gap"}  the lower end points at this place of the prop in the other
                hand, in that prop's own space, and stops at its surface. at is then only a guess
    """
    s, hand = SIDES[tail], Hand(rig, tail)
    up, ahead = spec.get('shoulder', (0., 0.))
    chest = rig.rotation('spine_05')
    rig.aim('clavicle_' + tail, chest @ turn(UP, -s * ahead) @ turn(BACK, -s * up))
    if 'hang' in spec:
        row = spec['hang']
        start = rig.posed('upperarm_' + tail)
        a = np.linalg.norm(rig.at('lowerarm_' + tail) - rig.at('upperarm_' + tail))
        b = np.linalg.norm(rig.at('hand_' + tail) - rig.at('lowerarm_' + tail))
        yaw = turn(UP, row.get('yaw', 0.))
        out, fore = radians(row.get('out', 9.)), radians(row.get('forward', 0.))
        upper = yaw @ unit((s * sin(out), -sin(fore), -cos(out) * cos(fore)))
        bend, inward = radians(row.get('bend', 14.)), radians(row.get('in', 6.))
        lower = yaw @ unit((s * sin(out - inward), -sin(fore + bend), -cos(fore + bend)))
        wrist = start + a * upper + b * lower
        flex, twist = row.get('flex', 6.), row.get('turn', 25.)
        # Palm to the thigh, then rolled so that the back of the hand looks partly forward.
        palm = turn(UP, s * twist) @ np.array((-s, 0., 0.))
        across = np.cross(lower, palm)
        fingers = turn(across, flex) @ lower
        goal = frame(fingers, palm) @ frame(hand.along, hand.palm).T
        hint = upper * a - (wrist - start) * .5
        result = arm(rig, tail, goal, wrist, hint, spec.get('share', .5))
    else:
        goal, wrist = facing(hand, spec, prop), np.asarray(spec['at'], dtype='d')
        if prop is not None:
            wrist = wrist + goal @ (hand.wrist - prop['frame'][:3, 3])
        hint = easy_elbow(rig, tail, goal, wrist, spec.get('elbow'), Trunk(rig, body) if spec.get('clear') else None)
        result = arm(rig, tail, goal, wrist, hint, spec.get('share', .5))
        if 'press' in spec:
            # Slide the open hand towards the body until the skin touches cloth or metal.
            skin, field = body.skins[tail], body.obstacle(tail)
            for digit, angles in hands.SHAPES[spec.get('open', 'rest')].items():
                hands.bend(skin, digit, angles)
            way = unit(spec['press'])
            pts, travel = skin.posed(), 0.
            steps = np.linspace(-.14, .09, 116)
            near = np.array([field.distance(pts[::2] + way * step).min() < hands.SKIN for step in steps])
            # Start from the last clear place outside, not from inside the cloth.
            travel = steps[max(int(np.argmax(near)) - 1, 0)] if near.any() else 0.
            wrist = wrist + way * travel
            result = arm(rig, tail, goal, wrist, hint, spec.get('share', .5))
            result['pressed_mm'] = round(1000. * float(travel), 1)
    return result


def lay_over(body, row):
    """Where the wrist goes so that the palm comes down on a piece: `over` names pinned islands or garment pieces."""
    if 'over' not in row:
        return row
    points = body.piece(row['over'])
    if points is None:
        raise ValueError(f'Nothing to rest on: {row["over"]}')
    middle = (points.min(axis=0) + points.max(axis=0)) / 2.
    ahead, down = unit(row['fingers']), unit(row['palm'])
    return {**row, 'at': middle - ahead * row.get('ahead', .085) - down * .06}


def take_hold(rig, body, tail, row, rng=None, again=False):
    """Bring a hand to a scabbard, rope or strap that stays on the body, and close it on the real surface.

    "pull": .026 first lifts a rope that lies on the cloth by this much, so that a fist fits round it. Only once.
    """
    rule = row['hold']
    wanted = [*rule.get('pieces', ()), *rule.get('islands', ())]
    points = body.piece(wanted)
    if points is None:
        # Costume has not made it yet. Keep the place and a half closed hand.
        print(f'HOLD nothing there yet for hand {tail}: {rule}')
        out = reach_arm(rig, body, tail, {k: v for k, v in row.items() if k != 'face'} | {
            'fingers': row.get('fingers', (0., -.6, .5)), 'palm': row.get('palm', row['face'])})
        hands.shape(body.skins[tail], 'hooked', rng or np.random.default_rng(1), 1., 0.)
        return {**out, 'grip': {'gap_mm': {}, 'empty': True}}
    # The piece around the wanted place, as a short rod. Its thickness counts on the side the palm lies on.
    near = points[np.argmin(np.linalg.norm(points - np.asarray(row['at'], 'd'), axis=1))]
    if rule.get('pull') and not again:
        body.pull(wanted, near, -unit(row['face']) * rule['pull'])
        points = body.piece(wanted)
        near = near - unit(row['face']) * rule['pull']
    some = points[np.linalg.norm(points - near, axis=1) < rule.get('length', .11) * .5]
    middle = some.mean(axis=0)
    way = unit(np.linalg.svd(some - middle, full_matrices=False)[2][0])
    way = way if way @ np.asarray(rule.get('along', (0., 0., 1.)), 'd') >= 0. else -way
    look = np.asarray(row['face'], 'd')
    thick = float(np.quantile(abs((some - middle) @ unit(look - way * (way @ look))), .98))
    prop = {'grip': 'power', 'hand': tail, **rule, 'field': hands.Lathe((0., 0., 0.), (0., 0., 1.), [(-.1, thick), (.1, thick)])}
    open_hand = copy.copy(body.skins[tail])         # Frames are measured on the hand at rest.
    open_hand.rig = rig.twin()
    prop['frame'] = grip_frame(open_hand, prop, prop['field'])
    skin, others = body.skins[tail], body.obstacle(tail)
    field = body.surface(wanted) if rule.get('pull') else others
    row = {**row, 'at': middle, 'axis': way}
    reach_arm(rig, body, tail, row, prop)
    # The rod is only a guess at the shape. Slide the palm in along its own look until the real piece stops it.
    look = unit(look)
    palm = skin.posed(skin.part('hand', *(d + end for d in hands.DIGITS[1:] for end in ('_m', '_01'))))
    steps = np.linspace(-.03, .02, 101)
    near = np.array([field.distance(palm + look * step).min() < hands.SKIN for step in steps])
    travel = float(steps[max(int(np.argmax(near)) - 1, 0)]) if near.any() else 0.
    out = reach_arm(rig, body, tail, {**row, 'at': middle + look * travel}, prop)
    out['pressed_mm'] = round(1000. * travel, 1)
    out['grip'] = grasp(body.skins[tail], field, prop, rng)
    out['grip']['rod_mm'] = round(1000. * thick, 1)
    out['grip']['in_cloth_mm'] = round(-1000. * min(0., float(others.distance(skin.posed()).min())), 1)
    soften(body, body.skins[tail], field, out['grip'])
    return out


def space(row):
    """A matrix from {"at", "axis", "front"}: +Z along the axis, +X to the front."""
    m = np.eye(4)
    m[:3, 2] = unit(row.get('axis', (0., 0., 1.)))
    m[:3, 0] = unit(np.asarray(row.get('front', (1., 0., 0.)), 'd') - m[:3, 2] * (m[:3, 2] @ np.asarray(row.get('front', (1., 0., 0.)), 'd')))
    m[:3, 1] = np.cross(m[:3, 2], m[:3, 0])
    m[:3, 3] = row['at']
    return m


def take_prop(rig, body, tail, row, held, rng=None):
    """Bring a hand to the thing in the other hand. All places are in that thing's own space.

      {"prop": "steelyard", "rod": [from, to], "thick": .0024}      a cord or rod of it
      {"prop": "tray", "grip": "flat", "at": [x, y, z], "axis", "front"}   another place on its surface
    """
    rule = row['hold']
    other = held[rule['prop']]
    m = rig.world()[rig.ids['hand_' + other['hand']]] @ other['frame']
    if 'rod' in rule:
        a, b = np.asarray(rule['rod'], dtype='d') @ m[:3, :3].T + m[:3, 3]
        size, way = np.linalg.norm(b - a) / 2., unit(b - a)
        row = {**row, 'at': (a + b) / 2., 'axis': way}
        field = hands.Lathe((0., 0., 0.), (0., 0., 1.), [(-size, rule['thick']), (size, rule['thick'])])
    else:
        place = space(rule)
        goal = m @ place
        row = {**row, 'at': goal[:3, 3], 'axis': goal[:3, 2], 'front': goal[:3, 0]}
        field = other['field'].moved(np.linalg.inv(place))
    prop = {'grip': 'pinch', **rule, 'field': field}
    open_hand = copy.copy(body.skins[tail])
    open_hand.rig = rig.twin()
    prop['frame'] = grip_frame(open_hand, prop, prop['field'])
    out = reach_arm(rig, body, tail, row, prop)
    # The other wrist carries the tray. A supporting arm that falls short cannot move it.
    contact = other['field'].moved(m) if prop['grip'] == 'tray' else field.moved(rig.world()[rig.ids['hand_' + tail]] @ prop['frame'])
    out['grip'] = grasp(body.skins[tail], contact, prop, rng)
    return out


def rest_on(body, tail, row, rng=None):
    """Lay every finger of a pressed hand on what lies under it."""
    skin, field = body.skins[tail], body.obstacle(tail)
    rule = {**hands.GRIPS['flat'], **row['touch']} if isinstance(row['touch'], dict) else hands.GRIPS['flat']
    out = grasp(skin, field, {'grip': 'flat', 'fit': rule}, rng)
    soften(body, skin, field, out)
    return out


def seat_again(ctx):
    """Lay resting hands down once more after the clothes under them got their final weights. rig.py calls it."""
    rows = {tail: row for tail, row in ctx.settings('pose').get('arms', {}).items() if 'touch' in row or 'hold' in row and 'prop' not in row['hold']}
    # What an arm carries moves with it, so the hand still lies on it as it did.
    mine = {row['carry'][-1] for row in ctx.settings('pose').get('hung', {}).values() if row.get('carry')}
    rows = {tail: row for tail, row in rows.items() if tail not in mine}
    if not rows:
        return
    rig = Rig.of(ctx.arm).read(ctx.arm)
    body = Body(ctx, rig)
    for tail, row in rows.items():
        if 'hold' in row:
            grip = take_hold(rig, body, tail, row, again=True)['grip']
        else:
            reach_arm(rig, body, tail, lay_over(body, row))
            grip = rest_on(body, tail, row)
        print('SEAT', f'{ctx.p.i:02d}', tail, grip['gap_mm'])
    if body.softened:
        ctx.body.data.vertices.foreach_set('co', body.points.astype('f').ravel())
        ctx.body.data.update()
        face_keys.sync(ctx.body)
    rig.write(ctx.arm)


def solve(rig, body, held, spec, key, after=None):
    """Pose the rig and close the hands. Works on numbers alone, so it also runs without Blender."""
    for name, prop in held.items():
        if 'on' not in prop:
            if prop['grip'] == 'tray':
                prop['field'] = hands.tray_field(prop['parts'])
            prop['frame'] = grip_frame(body.skins[prop['hand']], prop, prop['field'])
    for name, prop in held.items():
        if 'on' in prop:
            under = held[prop['on']['prop']]
            prop['hand'], prop['frame'] = under['hand'], under['frame'] @ space(prop['on'])
    loads = [{'kg': row['kg'], 'at': lambda row=row: rig.skin(
        np.array([row.get('at') or rig.at(row['bone'])], dtype='d'),
        np.array([[rig.ids[row['bone']]] * 4]), np.array([[1., 0., 0., 0.]]))[0]}
        for row in spec.get('load', ())]
    arms, by_hand = spec.get('arms', {}), {}
    for name, prop in held.items():
        if 'on' not in prop:
            by_hand.setdefault(prop['hand'], prop)
        loads.append({'kg': prop.get('kg', .3) * (1. - prop.get('grounded', 0.)),
                      'at': lambda t=prop['hand']: rig.posed('middle_01_' + t)})
    record = {}

    def place_arms():
        for tail in SIDES:
            row = {k: v for k, v in lay_over(body, arms.get(tail, {'hang': {}})).items() if k != 'press'}
            if 'hold' in row:                       # Good enough for the balance. The real hold comes after it.
                row = {k: v for k, v in row.items() if k not in ('hold', 'face')} | {'fingers': (0., -.6, -.5), 'palm': (0., .6, -.5)}
            record[tail] = reach_arm(rig, body, tail, row, by_hand.get(tail))

    balance(rig, body, spec, loads, place_arms)
    rng = np.random.default_rng(zlib.crc32(key.encode()))
    for tail in sorted(SIDES, key=lambda t: arms.get(t, {}).get('order', 0)):
        row = lay_over(body, arms.get(tail, {'hang': {}}))
        if 'meet' in row:
            row = {**row, 'at': meet(rig, held, row, by_hand[tail])}
        if 'press' in row or 'meet' in row:
            record[tail] = reach_arm(rig, body, tail, row, by_hand.get(tail))
        prop, skin = by_hand.get(tail), body.skins[tail]
        if prop is not None:
            m = rig.world()[rig.ids['hand_' + tail]] @ prop['frame']
            field = prop['field'].moved(m)
            record[tail]['grip'] = grasp(skin, field, prop, rng)
            soften(body, skin, field, record[tail]['grip'])
        elif 'hold' in row:
            record[tail] = (take_prop(rig, body, tail, row, held, rng) if 'prop' in row['hold']
                            else take_hold(rig, body, tail, row, rng))
        elif 'touch' in row:
            record[tail]['grip'] = rest_on(body, tail, row, rng)
        else:
            hands.shape(skin, row.get('shape', 'relaxed'), rng, row.get('curl', 1.), row.get('noise', 5.))
    if after:
        after()
    return record, by_hand


def drape_pose(ctx):
    """Keep how the forearms were turned while Costume draped the clothes. It tells rig_aux.sleeves which way is down."""
    first = Rig.of(ctx.arm).read(ctx.arm)
    ctx.arm['draped'] = json.dumps({n: first.rotation(n).round(6).tolist() for n in ('lowerarm_l', 'lowerarm_r')})


def apply(ctx):
    spec = ctx.settings('pose')
    drape_pose(ctx)
    rig = Rig.of(ctx.arm)
    extra = ctx.hook('pose')
    ctx.notes['rig'] = rig
    if not spec and extra is None:
        print(f'POSE {ctx.p.i:02d} has no pose.json and keeps the first-pass stance')
        return
    if extra is not None and hasattr(extra, 'before'):
        extra.before(ctx, spec)
    held = props.collect(ctx, rig, spec)
    gone = [p['index'] for p in held.values() if p.get('object') is not None and p['object'] is ctx.gear]
    body = Body(ctx, rig, np.concatenate([*gone, np.array(ctx.notes.get('clear', []), int)]))
    after = getattr(extra, 'after', None)
    record, by_hand = solve(rig, body, held, spec, ctx.p.key, after and (lambda: after(ctx, rig, body, spec)))
    if body.softened:
        ctx.body.data.vertices.foreach_set('co', body.points.astype('f').ravel())
        ctx.body.data.update()
        face_keys.sync(ctx.body)
    for k in body.pulled:
        body.objects[k].data.vertices.foreach_set('co', body.gear[k][0].astype('f').ravel())
        body.objects[k].data.update()
    props.place(ctx, rig, held)
    props.carry(ctx, rig, spec)
    rig.write(ctx.arm)
    import bpy
    ctx.arm.data.pose_position = 'POSE'
    bpy.context.view_layer.update()
    ctx.notes['pose'] = {'balance': rig.note, 'arms': record}
    ctx.notes['held'] = held
    # check.py measures these again on the delivered files.
    ctx.arm['grips'] = json.dumps({tail: {'grip': prop['grip'], 'free': sorted({**hands.GRIPS[prop['grip']].get('free', {}),
                                                                               **prop.get('fit', {}).get('free', {}), **prop.get('free', {})})}
                                   for tail, prop in by_hand.items()})
    ctx.arm['rests'] = json.dumps([tail for tail, row in spec.get('arms', {}).items() if ('touch' in row or 'hold' in row and 'prop' not in row['hold']) and tail not in by_hand])
    print('POSE', f'{ctx.p.i:02d}', rig.note)
    for tail, row in record.items():
        print('   ', tail, row)


def meet(rig, held, row, prop):
    """The grip point at which the lower end of a tool just touches the prop in the other hand."""
    rule = row['meet']
    other = held[rule['prop']]
    m = rig.world()[rig.ids['hand_' + other['hand']]] @ other['frame']
    way = facing(Hand(rig, prop['hand']), row, prop) @ prop['frame'][:3, 2]
    # Start inside the other prop, then draw back to its surface.
    inside = m[:3, 3] + m[:3, :3] @ np.asarray(rule.get('aim', (0., 0., 0.))) - way * prop['low']
    travel = np.linspace(0., .2, 801)
    gaps = other['field'].moved(m).distance(inside + way * (prop['low'] + travel[:, None]))
    return inside + way * travel[int(np.argmax(gaps > rule.get('gap', .0002)))]


def soften(body, skin, field, record):
    """Skin that still sinks into the prop after the grip gives way by up to 3 mm."""
    move, deepest = hands.press(skin, field)
    if move is not None:
        body.points[skin.index] += move
        skin.points = body.points[skin.index]
        body.softened = True
        record['pressed_skin_mm'] = round(1000. * deepest, 2)
        record.update({k: v for k, v in hands.report(skin, field).items()})


def grasp(skin, field, prop, rng=None):
    """Close the hand on a field in posed space and report the contact."""
    base, fit = hands.GRIPS[prop['grip']], prop.get('fit', {})
    first, last = ({**base.get(k, {}), **fit.get(k, {})} for k in ('first', 'last'))
    pads = fit.get('pads', base.get('pads', ()))
    wrap = {**base.get('wrap', {}), **fit.get('wrap', {})}
    spot = field.origin if fit.get('across', base.get('across')) else None
    free = {**base.get('free', {}), **fit.get('free', {}), **prop.get('free', {})}
    angles = {}
    order = ('middle', 'ring', 'pinky', 'index', 'thumb') if spot is None else ('index', 'middle', 'ring', 'pinky', 'thumb')
    for digit in order:
        if digit in free:
            a = np.array(free[digit], dtype='d')
            if rng is not None:
                a[:3] += rng.normal(0., 2.5, 3)
            hands.bend(skin, digit, a)
            angles[digit] = a
            continue
        if digit in wrap:
            angles[digit], _ = hands.close(skin, digit, field, *wrap[digit])
            continue
        a = np.array(first[digit], dtype='d')
        if rng is not None and spot is None:
            a[:3] += rng.normal(0., 1.5, 3)
        if digit in pads:
            target = field
            beside = ('index', 'middle', 'ring') if digit == 'thumb' else ('index',) if digit == 'middle' and spot is not None else ()
            if beside:
                target = hands.Union([field, *(hands.Soft(skin.field(d + '_02', d + '_03')) for d in beside)])
            if spot is None:
                angles[digit] = hands.lay(skin, digit, target, a, on=field if beside else None)
                if beside and field.distance(skin.posed(skin.part(digit))).min() > .0008:
                    angles[digit] = hands.lay(skin, digit, target, a)       # the fingers hide a thin rope. Then the thumb closes over them
            else:
                lead = digit in fit.get('across', base.get('across'))
                angles[digit] = hands.lay(skin, digit, target, a, at=hands.FORE if lead else .55, spot=None if lead else spot)
        else:
            angles[digit], _ = hands.close(skin, digit, field, a, np.array(last[digit], dtype='d'))
    out = hands.report(skin, field)
    if prop['grip'] == 'tray':
        out['tray_support_mm'] = hands.tray_support(skin, field)
    out['angles'] = {k: np.round(v, 0).astype(int).tolist() for k, v in angles.items()}
    return out


def hold(ctx, piece, hand, grip, **options):
    """Put a piece in a hand from code, as a cast hook does it. Call it in `before`.

    piece is a name in pose_props.MAKERS or ctx.notes['pieces'], a list of island ids
    of the first-pass Equipment, or an object. See pose_props.py for the options.
    """
    spec = {'hand': hand, 'grip': grip, **options}
    if isinstance(piece, str):
        spec['piece'] = piece
    elif isinstance(piece, (list, tuple)):
        spec['islands'] = list(piece)
    else:
        spec['object'] = piece
    ctx.notes.setdefault('hold', {})[options.get('name', f'held_{hand}')] = spec
    return spec
