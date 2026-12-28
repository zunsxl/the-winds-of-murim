"""Final weights for every part of a dressed person. Stage 8 of build.py.

The 89 joints stay as they are. Hanging cloth begins with a wide, even change
between the joints, rig_fit.py then corrects it against the working poses and a
real walk, and plates, knots and buckles ride stiffly on the cloth under them.

cast/<NN>/rig.json, all optional:

  "lifts": ["l", "r"]   arms this person raises at work. Their shoulders are repaired for it
  "keep": ["Mantle knot"]       garment pieces whose weights stay exactly as Costume made them
  "strands": ["Straw cape"]     pieces of single strands. check.py leaves them out of "through a layer" and says so in the report
  "ease": {"Weather mantle": 0.2, "Hide apron": 0.35}   pieces that Costume bound on purpose. The fit may change them by
                        this share only. Name every cape and mantle here, about 0.2: Costume drapes them over a posed
                        body, and free weights undo the drape. An apron that lies on the lap takes about 0.35
                        {"Pleated skirt": {"front": 0.2, "back": 0}} gives the two halves of a piece different shares
  "aux": [...]          hanging things with their own helper bones, see rig_aux.py
  "skirts": [...]       armour skirts and split coats that follow the thighs from the belt, see rig_aux.py
  "sleeves": [...]      wide sleeves that keep hanging down, see rig_aux.py. Their other weights stay as Costume made them
"""
import json
import time

import numpy as np

import core
import face_keys
import rig_fit as fitting
import rig_gear
import rig_skin as skins
import rig_weights as weights
from pose_rig import DIGITS, Rig
from rig_aux import hang, make_skirts, skirts, sleeves

FACE = ('Hair', 'Eyes', 'Mouth', 'Lashes')
LOOKS = 26000           # points that look for the layer next to them
SHIN = .35              # share of the shin's pull that cloth behind the leg begins with
TIED = .015, .12        # metres below its upper edge where hanging cloth is still tied, and over which it comes free
EVEN = .3               # metres over which a hanging panel changes from one joint to the next to begin with


SHIFT = 60.                                 # mm


def raised(ctx, rig, tails, high=112.):
    """Arms lifted as far as work asks, collar bones helping."""
    from pose_rig import turn
    work = rig.twin()
    for tail in tails:
        s = 1. if tail == 'l' else -1.
        arm = rig.at('lowerarm_' + tail) - rig.at('upperarm_' + tail)
        now = np.degrees(np.arctan2(s * arm[0], -arm[2]))
        work.set('clavicle_' + tail, turn((0., 1., 0.), -s * 16.))
        work.set('upperarm_' + tail, turn((0., 1., 0.), -s * max(0., high - now - 16.)))
    return work.world().copy()


STEPS = 6
COVER = 1.


def paces(ctx, count=STEPS):
    """Moments of a real walk from the delivered stance. Knees push coats harder there than in the still poses."""
    from pose_clips import Stand, walk
    stand, asked = Stand(ctx), ctx.settings('pose').get('clips', {}).get('walk', {})
    return {f'step_{k + 1}': walk(stand, k / count, **asked).world().copy() for k in range(count)}


def trunk(rig):
    """The nearest point on the line from the knees up the spine."""
    line = np.array([.5 * (rig.at('calf_l') + rig.at('calf_r')), .5 * (rig.at('thigh_l') + rig.at('thigh_r')),
                     rig.at('spine_03'), rig.at('neck_01')])
    def middle(points):
        z = points[:, 2]
        order = np.argsort(line[:, 2])
        x, y = (np.interp(z, line[order, 2], line[order, k]) for k in (0, 1))
        return np.stack((x, y, z), axis=1)
    return middle


def sleeve_of_leg(rig, v, pull):
    """Whether a piece goes round one leg only, as a trouser leg or a shin wrap does."""
    some = pull.sum(axis=1) > .3
    if some.sum() < 30 or pull[some].sum(axis=0).max() < .85 * pull[some].sum():
        return False
    tail = 'lr'[int(np.argmax(pull.sum(axis=0)))]
    line = np.array([rig.at(k + '_' + tail) for k in ('foot', 'calf', 'thigh')])
    q = v[some & (v[:, 2] < line[2, 2] - .08)]
    x, y = (np.interp(q[:, 2], line[:, 2], line[:, k]) for k in (0, 1))
    around = np.floor((np.arctan2(q[:, 0] - x, q[:, 1] - y) / (2. * np.pi) + .5) * 24.).clip(0, 23)
    return len(np.unique(around)) > 20


def as_one(solid):
    """The parts joined: where each begins, all points, all triangles."""
    base = np.cumsum([0] + [len(p.v) for p in solid])
    return base, np.concatenate([p.v for p in solid]), np.concatenate([p.tri + b for p, b in zip(solid, base)])


def leg_pull(rig, joints, table):
    """How much each leg holds of every point, left and right."""
    legs = [np.array([rig.names[j].startswith(('thigh', 'calf')) and rig.names[j].endswith(t) for j in joints]) for t in ('_l', '_r')]
    return np.stack([table[:, k].sum(axis=1) for k in legs], axis=1)


def free_share(rig, v, full, names, rules):
    """How far every point may change, 0 to 1. Fingers, face and toes are finished work, and rig.json names pieces to keep or to ease."""
    fixed = np.array([n.startswith((*DIGITS, 'hand', 'head', 'ball', 'foot')) for n in rig.names])
    hold = np.clip(1. - 1.6 * full[:, fixed].sum(axis=1), 0., 1.)
    hold[np.isin(names, rules.get('keep', []) + [q for s in rules.get('sleeves', []) for q in s['pieces']])] = 0.
    for name, much in rules.get('ease', {}).items():
        mine = np.flatnonzero(names == name)
        if isinstance(much, dict) and len(mine):
            y = v[mine, 1]                                  # -Y is the front. The change runs over 6 cm at the sides
            ahead = np.clip((.5 * (y.min() + y.max()) - y) / .06 + .5, 0., 1.)
            much = much.get('back', 1.) + (much.get('front', 1.) - much.get('back', 1.)) * ahead
        hold[mine] *= much
    return hold


def tasks(poses, steps, lifted, rules):
    """The poses that the weights have to serve: [(joints, how much it counts, what a layer that comes through costs)]."""
    # "stress" in rig.json: {pose: how much it counts}, with "steps" for the walk. For cloth that stretches in one pose only.
    stress = rules.get('stress', {})
    scale = {'overhead': .3, 'crouch': 1.5, 'rest': 0., 'flexed': 0., **stress}
    # "cover" in rig.json: how much more it costs when a lower layer comes through. In all poses: with a higher price in the walk
    # alone the long strides teach a hem to give way, and the walk gets worse (24). Cloth that has to cover more also stretches more.
    cover = rules.get('cover', COVER)
    work = [(m, scale.get(k, 1.), cover) for k, m in poses.items() if scale.get(k, 1.) > 0.]
    work += [(m, stress.get('steps', .7), cover) for m in steps.values()]
    if rules.get('lifts'):
        work.append((lifted, 1., cover))
    return work


def firm_points(rig, v, piece, skin, pull):
    """Skin and trouser legs take on no joint they did not have, so one leg never drags the other."""
    firm = skin.copy()
    for n in np.unique(piece[~skin]):
        mine = np.flatnonzero(piece == n)
        firm[mine] = sleeve_of_leg(rig, v[mine], pull[mine])
    return firm


def tie(z, piece, skirt):
    """Whatever hangs is tied or tucked in along its upper edge. There it stays with the waist: (rows, share that stays free)."""
    for n in np.unique(piece[skirt]):
        mine = skirt[piece[skirt] == n]
        u = np.clip((np.quantile(z[mine], .99) - z[mine] - TIED[0]) / TIED[1], 0., 1.)
        yield mine, u * u * (3. - 2. * u)


def off_the_shin(rig, v, table, joints, much):
    """In front cloth falls over the shin. Behind a bent knee it hangs from the thigh, or the shin would fold it up. Changes table."""
    for tail in ('_l', '_r'):
        thigh, calf = (np.flatnonzero(joints == rig.ids[n + tail]) for n in ('thigh', 'calf'))
        if len(thigh) and len(calf):
            behind = np.clip((v[:, 1:2] - rig.at('calf' + tail)[1]) / .12 + .5, 0., 1.)
            lift = (1. - SHIN) * behind * much[0][:, None] * much[1][:, None] * table[:, calf]
            table[:, thigh] += lift
            table[:, calf] -= lift


def hand_back(solid, base, ids, w, riders, before, stance):
    """Give every part its own rows of the new weights."""
    for part, a, b in zip(solid, base, base[1:]):
        part.ids, part.w = ids[a:b].astype('i'), w[a:b]
        if riders.on_gear[a:b].any():
            # In the stance a cord stays where Costume has tied it, whatever carries it now.
            kept = {k: part.notes.pop(k, None) for k in ('fast', 'stance')}
            part.notes.update(fast=riders.on_gear[a:b], stance=before[a:b])
            rig_gear.back_to_bind(part, stance)
            del part.notes['fast'], part.notes['stance']
            part.notes.update({k: q for k, q in kept.items() if q is not None}, moved=True)


def settle(rig, parts, poses, steps, lifted, rules, say=None):
    """Repair the weights of body, garments and equipment together. Numbers only, so it also runs without Blender."""
    solid = [p for p in parts if p.name in skins.SOLID]
    base, v, tri = as_one(solid)
    before = np.concatenate([p.posed(poses['stance']) for p in solid]) if 'stance' in poses else v
    full = skins.dense(np.concatenate([p.ids for p in solid]), np.concatenate([p.w for p in solid]), len(rig.names)).astype('f')
    kinds, names = (np.concatenate([of(p) for p in solid]) for of in (weights.kinds_of, weights.names_of))
    hold = free_share(rig, v, full, names, rules)
    work = tasks(poses, steps, lifted, rules)
    # Gear that is fixed together has its weights already (rig_gear.py).
    hold[np.concatenate([p.notes.get('fast', np.zeros(len(p.v), bool)) for p in solid])] = 0.
    # Loose bits of first-pass gear ride on the cloth too. Its long pieces were bound with care and stay,
    # and a held prop stays with its hand.
    riders = weights.Riders(v, skins.edges(tri), kinds, names, hold > 0., tri, rules.get('tails'), before)
    hold[kinds == 'gear'] = 0.
    cloth = ~riders.mine & (kinds != 'gear')
    riders.host(cloth)
    # The net holds only what carries itself.
    keep = cloth[tri].all(axis=1)
    used, small = np.unique(tri[keep], return_inverse=True)
    graph = weights.Graph(v[used], small.reshape(-1, 3))
    skin, few = kinds[used] == 'skin', Few(rig)
    joints, table = few.close(full[used])
    has = lambda *starts: np.array([rig.names[j].startswith(starts) for j in joints])
    hung = [n for n, rule in rig.follow.items() if len(rule) > 2]
    arms, low = has('clavicle', 'upperarm', 'lowerarm', *hung), has('pelvis', 'thigh', 'calf', *(set(rig.follow) - set(hung)))
    firm = firm_points(rig, v[used], names[used], skin, leg_pull(rig, joints, table))
    # The skin of the legs is sound, so the cloth does the giving way.
    hold[used] *= 1. - .85 * skin * np.clip(table[:, has('thigh', 'calf')].sum(axis=1), 0., 1.)
    skirt = np.flatnonzero((table[:, low].sum(axis=1) > .6) & ~firm & (hold[used] > 0.))
    for mine, u in tie(graph.v[:, 2], names[used], skirt):
        hold[used[mine]] *= u
    pairs = [(k, twin[0]) for k, j in enumerate(joints) if low[k] and rig.names[j].endswith('_l')
             and len(twin := np.flatnonzero(joints == rig.ids[rig.names[j][:-1] + 'r']))]
    piece = np.unique(names[used], return_inverse=True)[1]
    # Hanging cloth arrives bound to the nearest leg, with sharp lines between the joints. Begin with a wide, even change.
    hangs = np.zeros(len(used))
    hangs[skirt] = 1.
    table = fitting.widen(graph.v, piece, table, np.ones(len(used), 'f'), (hangs * hold[used]).astype('f'), EVEN, 1.)
    off_the_shin(rig, graph.v, table, joints, (hangs, hold[used]))
    weights.round_skirt(graph, table, skirt, pairs, trunk(rig), hold[used])
    for rows in weights.trunk_only(table, names[used], kinds[used], arms):
        hold[used[rows]] = 0.
    near = np.flatnonzero(hold[used] > 0.)
    over = fitting.layers(graph.v, graph.tri, piece, near[::max(1, len(near) // LOOKS)])
    table = fitting.fit(graph.v, graph.tri, table, [(m[joints], k, c) for m, k, c in work], hold[used], piece, graph.sewn(), over,
                        np.where(firm, 0., 1.), hangs, say=say)
    # Armpits and legs stay out of it: there the nearest cloth belongs to the other side of the fold, or to both legs.
    body = np.clip(1. - 4. * table[:, arms | has('thigh', 'calf')].sum(axis=1), 0., 1.)
    table = weights.tuck(graph, table, skin, hold[used] * body)
    free = hold[used] > 0.
    full[used[free]] = few.open(table)[free]
    full = riders.seat(full)
    belts = [rows + b for p, b in zip(solid, base) for rows in p.notes.get('belts', [])]
    rig_gear.on_belts(v, full, cloth & (kinds != 'skin'), belts, np.array([n.startswith(rig_gear.LEGS) or n in rig.follow for n in rig.names]),
                      np.isin(rig.names, ('pelvis', 'spine_01', 'spine_02')))
    ids, w = skins.sparse(full)
    hand_back(solid, base, ids, w, riders, before, poses.get('stance'))


class Few:
    """The joints that matter to cloth. Fingers count as the hand, toes as the foot and leg twists as the leg."""

    def __init__(self, rig):
        self.into = np.arange(len(rig.names))
        for k, n in enumerate(rig.names):
            tail = n[-2:]
            to = 'hand' + tail if n.startswith(DIGITS) else 'foot' + tail if n.startswith('ball') else \
                n.split('_')[0] + tail if n.startswith(('thigh_twist', 'calf_twist')) else n
            self.into[k] = rig.ids[to]

    def close(self, full):
        """The joints in use and the table over them."""
        self.full, table = full, np.zeros_like(full)
        for k, j in enumerate(self.into):
            table[:, j] += full[:, k]
        self.joints, self.table = np.flatnonzero(table.any(axis=0)), table
        return self.joints, table[:, self.joints].copy()

    def open(self, table):
        """Give each joint back the share it had within its group."""
        new = np.zeros_like(self.full)
        new[:, self.joints] = table
        had = self.table > 1e-6
        out = np.where(had, 0., new)
        for k, j in enumerate(self.into):
            out[:, k] += np.where(had[:, j], new[:, j] * self.full[:, k] / np.maximum(self.table[:, j], 1e-6), 0.)
        return out


def bury(ctx, rig, parts, poses):
    """Delete old sculpted clothing that comes through the new garments while the person works, or press it in near a hem."""
    over = next((p for p in parts if p.name == 'Garments'), None)
    if over is None:
        return 0
    import bmesh
    k = next(k for k, p in enumerate(parts) if p.name == 'Body')
    body = parts[k]
    # A look into a wide sleeve reaches far up the arm, so arms stay whole.
    whole = np.array([n.startswith((*DIGITS, 'hand', 'head', 'neck', 'clavicle', 'upperarm', 'lowerarm', 'ball', 'foot'))
                      for n in rig.names])
    hold = np.clip(1. - 5. * np.where(whole[body.ids], body.w, 0.).sum(axis=1), 0., 1.)
    moves = [poses[n] for n in ('stride_l', 'stride_r', 'crouch', 'reach', 'stance')] + list(paces(ctx, STEPS).values())
    calm = np.arange(len(moves)) >= len(moves) - STEPS - 1          # the stance and the walk, seen every day
    body.v = body.v + weights.tuck_rims(body, over, hold)
    gone, push = weights.bury(rig, body, over, moves, hold, trunk(rig), calm)
    body.v = body.v + push
    body.obj.data.vertices.foreach_set('co', body.v.astype('f').ravel())
    body.obj.data.update()
    face_keys.sync(body.obj)
    if not len(gone):
        return 0
    mesh = body.obj.data
    owner = np.empty(len(mesh.loop_triangles), 'i')
    mesh.loop_triangles.foreach_get('polygon_index', owner)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[k] for k in np.unique(owner[gone])], context='FACES_ONLY')
    kept = np.array([bool(v.link_faces) for v in bm.verts])
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    parts[k] = skins.Part('Body', body.obj, body.v[kept], skins.triangles(body.obj), body.ids[kept], body.w[kept])
    return len(gone)


def share_twists(ctx, rig, part, idle=()):
    """Pass the pull of a limb on close cloth on to its twist joints, in the shares the closed skin has there.

    Only points that follow one or two joints take part. The others have no room for more. `idle` names twist joints that
    nothing follows after that, because Costume has cut the skin there. Each then gets the points that have room for one.
    """
    from mathutils.kdtree import KDTree
    import pose
    v, ids, w, _ = pose.closed_body(ctx, rig)
    skin, full = skins.dense(ids, w, len(rig.names)), skins.dense(part.ids, part.w, len(rig.names))
    for name in ('thigh_l', 'thigh_r', 'calf_l', 'calf_r'):
        stem, tail = name.split('_')
        family = [rig.ids[n] for n in (name, f'{stem}_twist_01_{tail}', f'{stem}_twist_02_{tail}')]
        late = [k for k in (1, 2) if rig.names[family[k]] in idle]
        if idle and not late:
            continue
        among = np.flatnonzero(skin[:, family].sum(axis=1) > .5)
        amount = np.clip((full[:, family[0]] - (.4 if idle else .6)) / .35, 0., 1.)
        taken = full[:, [family[late[0]]] if idle else family[1:]].sum(axis=1)      # an idle joint may join points that follow its brother
        rows = np.flatnonzero((amount > 0.) & (taken == 0.) & ((full > 0.).sum(axis=1) <= (3 if idle else 2)))
        if not len(among) or not len(rows):
            continue
        tree = KDTree(len(among))
        for k, p in enumerate(v[among].tolist()):
            tree.insert(p, k)
        tree.balance()
        near = np.array([[(among[k], d) for _, k, d in tree.find_n(p, 4)] for p in part.v[rows].tolist()])
        pull = 1. / (near[:, :, 1] + .004)
        share = np.einsum('nk,nkj->nj', pull / pull.sum(axis=1, keepdims=True), skin[near[:, :, 0].astype(int)][:, :, family])
        share = share[:, 1:] / np.maximum(share.sum(axis=1, keepdims=True), 1e-9)
        if idle:
            share[:, [k - 1 for k in (1, 2) if k not in late[:1]]] = 0.      # one more joint at most
        give = full[rows, family[0]][:, None] * amount[rows, None] * share
        full[np.ix_(rows, family[1:])] += give
        full[rows, family[0]] -= give.sum(axis=1)
    part.ids, part.w = skins.sparse(full)


def tidy(ctx, rig, part):
    """One to four joints per point, in steps of 1/1024, that add up to one."""
    full = skins.dense(part.ids, part.w, len(rig.names))
    part.ids, part.w = skins.sparse(full)


def on_edge(part, count, /, point, ends, near=.0015, **_):
    """Give a point the weights of the edge it lies on, so that the sliver between them stays flat when the skin bends.

    point and ends are places in the bind pose, because Costume's cuts give the points new numbers.
    """
    where = []
    for place in (point, *ends):
        far = np.linalg.norm(part.v - np.asarray(place), axis=1)
        where.append(int(np.argmin(far)))
        if far[where[-1]] > near:
            raise ValueError(f'{part.name}: no point within {1000. * near:g} mm of {place}, the nearest is {1000. * far[where[-1]]:.1f} mm away')
    middle, a, b = where
    along = part.v[b] - part.v[a]
    share = float(np.clip((part.v[middle] - part.v[a]) @ along / (along @ along), 0., 1.))
    full = skins.dense(part.ids[where], part.w[where], count)
    ids, w = skins.sparse(((1. - share) * full[1] + share * full[2])[None])
    part.ids[middle], part.w[middle] = 0, 0.
    part.ids[middle, :ids.shape[1]], part.w[middle, :w.shape[1]] = ids[0], w[0]
    print('EDGE', part.name, middle, f'takes the weights of its edge, {share:.2f} of the way')


def turn_out(obj):
    """Turn closed pieces of gear whose faces look inward, such as the 14 hair ornaments of 18 from the first pass. Returns how many."""
    import bmesh
    mesh = obj.data
    v, tri = core.vertices(obj), skins.triangles(obj)
    if not len(tri):
        return 0
    island, _, bad = skins.inward(v, tri)
    if not bad.any():
        return 0
    owner = np.empty(len(mesh.loop_triangles), 'i')
    mesh.loop_triangles.foreach_get('polygon_index', owner)
    polygons = np.unique(owner[bad[island]])
    custom = mesh.has_custom_normals
    face, vertex, normal = core.corners(mesh)
    normal = normal.copy()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    bmesh.ops.reverse_faces(bm, faces=[bm.faces[k] for k in polygons.tolist()])
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    if custom:
        # A turned face runs through its corners the other way round, and its light comes from the other side.
        turned = set(polygons.tolist())
        old = {(f, p): n.copy() for f, p, n in zip(face.tolist(), vertex.tolist(), normal) if f in turned}
        face, vertex, _ = core.corners(mesh)
        for k in np.flatnonzero(np.isin(face, polygons)).tolist():
            normal[k] = -old[face[k], vertex[k]]
        mesh.normals_split_custom_set(normal.tolist())
    print('TURNED OUT', obj.name, int(bad.sum()), 'closed pieces,', len(polygons), 'faces', flush=True)
    return int(bad.sum())


def place(part):
    """Write the points of a part into its mesh."""
    part.obj.data.vertices.foreach_set('co', part.v.astype('f').ravel())
    part.obj.data.update()


def with_panels(ctx, rig, parts, panels):
    """The rig with a bone for every panel. The parts keep their joints under the new numbers."""
    turns, moves, names = rig.turns, rig.moves, rig.names
    make_skirts(ctx.arm, panels)
    rig = Rig.of(ctx.arm)
    old, new = [rig.ids[n] for n in names], [rig.ids[b[0]] for b in panels]
    rig.turns[old], rig.moves[old] = turns, moves
    for part in parts:
        part.ids = np.array(old + new, 'i')[part.ids]
    rig.write(ctx.arm)
    return rig


def report_shift(ctx, parts, was, stance):
    """Costume has seen the clothes in the stance as they were. What the weights push far from there is wrong, such as a loose strand."""
    for part in parts:
        if part.name in was:
            far, piece = 1000. * np.linalg.norm(part.posed(stance) - was[part.name], axis=1), weights.names_of(part)
            most = {str(n): round(float(far[piece == n].max())) for n in np.unique(piece[far > SHIFT])}
            print('SHIFT', f'{ctx.p.i:02d}', f'moved more than {SHIFT:.0f} mm in the stance:', most or 'nothing')


def finish_twists(ctx, rig, parts):
    """Spread clothes over the twist joints and tidy what is not solid. Twist joints of the legs that nothing uses get a share too."""
    for part in parts:
        if part.name == 'Garments':
            share_twists(ctx, rig, part)
        elif part.name not in skins.SOLID:
            tidy(ctx, rig, part)
    idle = [n for k, n in enumerate(rig.names) if '_twist_' in n and n.startswith(('thigh', 'calf')) and
            not any((part.w[part.ids == k] > 0.).any() for part in parts)]
    for part in parts:
        if idle and part.name == 'Garments':
            share_twists(ctx, rig, part, idle)


def apply(ctx):
    start = time.time()
    if ctx.object('Equipment') is not None:
        turn_out(ctx.object('Equipment'))
    rules = ctx.settings('rig')
    rig = Rig.of(ctx.arm).read(ctx.arm)
    hook = ctx.hook('rig')
    parts = skins.gather(ctx, rig.names)
    draped = json.loads(ctx.arm.get('draped', '{}'))
    stance = rig.world().copy()
    panels = rig_gear.assemble(rig, parts, stance, rules)
    rig_gear.stiffen(rig, parts, stance, rules)
    panels += [b for part in parts if part.name == 'Garments' for b in skirts(rig, part, rules, len(panels))]
    panels += [b for part in parts if part.name == 'Garments' for b in sleeves(rig, part, rules, len(panels), draped)]
    if panels:
        rig = with_panels(ctx, rig, parts, panels)
    stance = rig.world().copy()
    for part in parts:
        if 'fast' in part.notes and rig_gear.back_to_bind(part, stance):
            place(part)
    poses = skins.exercises(ctx, rig, stance)
    was = {part.name: part.posed(stance) for part in parts if part.name == 'Garments'}
    settle(rig, parts, poses, paces(ctx), raised(ctx, rig, rules.get('lifts', '')), rules)
    for part in parts:
        if part.notes.pop('moved', False):
            place(part)
    report_shift(ctx, parts, was, stance)
    buried = bury(ctx, rig, parts, poses)
    finish_twists(ctx, rig, parts)
    for row in rules.get('on_edge', []):
        on_edge(next(p for p in parts if p.name == row.get('part', 'Body')), len(rig.names), **row)
    if hook is not None and hasattr(hook, 'weigh'):
        hook.weigh(ctx, rig, parts)
    names, helpers = hang(ctx, rig, parts, rules)
    for part in parts:
        skins.write(part, names)
        if part.obj.parent is not ctx.arm:
            part.obj.parent = ctx.arm
    import pose
    pose.seat_again(ctx)
    if 'clips' in ctx.settings('pose'):
        import pose_clips
        pose_clips.make(ctx)
    ctx.notes['weights'] = {'seconds': round(time.time() - start, 1), 'helpers': len(helpers), 'buried': buried}
    import bpy
    bpy.context.view_layer.update()
    print('RIG', f'{ctx.p.i:02d}', ctx.notes['weights'])
