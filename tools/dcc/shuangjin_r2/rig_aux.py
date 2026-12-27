"""Helper bones for things that hang: cord tails, tassels, sash ends, mantles, wide sleeves, long hair.

Names are aux_<what>_<nn>. Bone _01 starts a chain and is the child of a shared
joint, _02 is the child of _01, and so on. A sheet such as a mantle has several
chains side by side: aux_mantle_a_01, aux_mantle_b_01.

At rest a helper moves exactly with the shared joint it hangs from and takes
over only that joint's share of the weight. So the 89 joints alone still pose
the person correctly, and every measured pose holds with or without them. In
Unreal give each bone ending in _01 a spring, AnimDynamics or rigid-body chain
that runs to the last number. Bones point from the fixed end to the free end.

Hanging cords and sash tails are found by name. cast/<NN>/rig.json may add or
replace chains:

  "aux": [{"name": "mantle", "pieces": ["Weather mantle"], "chains": 3, "bones": 1, "from": 0.25, "parent": "spine_05"},
          {"name": "beard", "part": "Hair", "below": 1.38, "front": true, "bones": 2}],
  "no_aux": ["Belt tongue"]

Armour skirts and split coats get bones that work without a simulation. Each is a child of the pelvis with its head at
the belt, and takes a share of the thigh's own turn. In a crouch the panel then folds at the belt and lies on the lap,
where weights on the thigh would turn it about the hip joint and pile it up at the belly. The front share is a little
above 1, because a raised thigh stands higher than the belt:

  "skirts": [{"name": "tasset_l", "pieces": ["Left tasset"], "follow": "thigh_l", "share": [1.15, 0.8, 0.15]}]

One bone per share, from the front round the side to the back. "shin": true lets a long coat keep its hold on the
shins, so that it falls over the knee. "hinge": metres below the belt over which the panel comes free, .05 if not given. Give the coat under a plate skirt the same bones, or it rides up over the plates. The armature keeps the rule in its property `follow`,
and pose_rig.Rig applies it everywhere. In Unreal, Copy Bone does the same: rotation only, from the thigh, with the
share as alpha. A soft spring may sit on top.

A wide sleeve gets bones that keep it hanging. They sit on the line of the arm, are children of the forearm and turn so
that the cloth points to the ground, whatever the arm does. One more, "top", holds the upper edge. It stays along the arm
but does not roll with it, as a loose sleeve would not:

  "sleeves": [{"side": "l", "pieces": ["Left sleeve", "Left sleeve facing"], "at": [0.0, 1.0]}]

Name every layer of the sleeve, by its full name, and not the narrow sleeve inside. "at": one bone for each place, 0 at
the elbow and 1 at the wrist. Costume drapes a sleeve on the first-pass pose. pose.py keeps how the forearms were turned
then, which tells where the cloth hangs to at rest. "down" gives that direction for a sleeve made otherwise. The rule is
in the property `follow` too, with the two directions behind the share. In Unreal bake it into the clips, or give the
bones a chain with gravity.

A vertex has four influences at most. Give a wide sheet one bone per chain, and
a narrow one two or more.
"""
import json
import re

import bpy
import numpy as np

import rig_skin as skins
import rig_weights as weights
from pose_rig import unit
from rig_weights import TAIL

HINGE = .05                                 # metres below the belt over which a skirt panel comes free
SHORTEST, STEP, MOST = .07, .11, 3          # metres of a tail worth a bone, metres for each bone, bones in a chain


def slug(name):
    return re.sub(r'[^a-z0-9]+', '_', name.lower()).strip('_')


def clumps(v, edge, reach=.012):
    """Group points that touch, nearly touch or share an edge. Returns a group number for each point."""
    cell = np.floor(v / reach).astype(int)
    keys, where = np.unique(cell, axis=0, return_inverse=True)
    lookup = {tuple(k): i for i, k in enumerate(keys.tolist())}
    pairs = [(i, lookup[q]) for i, k in enumerate(keys.tolist())
             for dx in (0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1)
             if (q := (k[0] + dx, k[1] + dy, k[2] + dz)) in lookup]
    where = where.ravel()
    return weights.label(len(keys), np.concatenate((np.array(pairs, 'i').reshape(-1, 2), where[edge])))[where]


def tails(part, skip):
    """Every cord tail with its tassel, or sash end with its fray, as rows of points."""
    names = weights.names_of(part)
    rows = np.flatnonzero([bool(TAIL.search(n)) and not any(n.startswith(s) for s in skip) for n in names])
    if not len(rows):
        return
    place = np.full(len(part.v), -1)
    place[rows] = np.arange(len(rows))
    edge = place[skins.edges(part.tri)]
    group = clumps(part.v[rows], edge[(edge >= 0).all(axis=1)])
    found = []
    for g in range(group.max() + 1):
        mine = rows[group == g]
        size = np.ptp(part.v[mine][:, 2])
        if size >= SHORTEST:
            own, count = np.unique(names[mine], return_counts=True)
            what = slug(re.sub(TAIL, '', own[np.argmax(count)]).strip() or own[0])
            found.append((what, part.v[mine].mean(axis=0), mine, size))
    # A stable number: from the wearer's left to the right.
    found.sort(key=lambda f: (f[0], -round(f[1][0], 3), f[1][1]))
    seen = {}
    for what, _, mine, size in found:
        seen[what] = seen.get(what, 0) + 1
        yield f'{what}_{seen[what]}', mine, int(np.clip(round(size / STEP), 1, MOST))


def ramp(t, stops):
    """Smooth hat weights along a chain: column 0 stays with the parent, column k belongs to bone k."""
    out = np.zeros((len(t), len(stops) + 1))
    out[:, 0] = 1.
    for k, s in enumerate(stops):
        wide = .5 * (stops[k + 1] - s if k + 1 < len(stops) else 1. - s) if len(stops) > 1 else .5 * (1. - s)
        q = np.clip((t - s + .3 * wide) / max(1.3 * wide, 1e-6), 0., 1.)
        q = q * q * (3. - 2. * q)
        out[:, k + 1] = q
        out[:, k] -= q
    return np.clip(out, 0., 1.)


class Chains:
    """New bones and the weights they take, collected first and written once."""

    def __init__(self, rig):
        self.rig, self.bones, self.shares = rig, [], []

    def add(self, part, name, rows, count, start=.08, side=None, joint=None):
        """Hang a chain of bones through some points of a part. `side` weighs each row, 0 to 1."""
        v = part.v[rows]
        table = skins.dense(part.ids[rows], part.w[rows], len(self.rig.names))
        side = np.ones(len(rows)) if side is None else side
        top, low = np.quantile(v[:, 2], (.985, .0))
        t = np.clip((top - v[:, 2]) / max(top - low, 1e-6), 0., 1.)
        j = self.rig.ids[joint] if joint else int(np.argmax((table * side[:, None]).sum(axis=0)))
        stops = start + (1. - start) * np.arange(count) / count
        def middle(at):
            near = np.exp(-((t - at) / .07) ** 2) * (side + 1e-9)
            return (v * near[:, None]).sum(axis=0) / near.sum()
        heads = [middle(s) for s in stops] + [middle(1.)]
        first = len(self.bones)
        for k in range(count):
            self.bones.append((f'aux_{name}_{k + 1:02d}', self.rig.names[j] if k == 0 else f'aux_{name}_{k:02d}',
                               heads[k], heads[k + 1]))
        self.shares.append((part, rows, j, first, ramp(t, stops), side))

    def make(self, arm):
        """Add the bones as leaves, then move weight onto them."""
        if not self.bones:
            return
        clash = {b[0] for b in self.bones} & set(arm.data.bones.keys())
        if clash:
            raise ValueError(f'Helper bones exist already {sorted(clash)}')
        bpy.ops.object.select_all(action='DESELECT')
        bpy.context.view_layer.objects.active = arm
        arm.select_set(True)
        bpy.ops.object.mode_set(mode='EDIT')
        for name, parent, head, tail in self.bones:
            bone = arm.data.edit_bones.new(name)
            bone.head = head
            bone.tail = head + unit(tail - head) * max(np.linalg.norm(tail - head), .02)
            bone.parent = arm.data.edit_bones[parent]
            bone.use_connect, bone.use_deform = False, True
            bone.align_roll((0., -1., 0.))
        bpy.ops.object.mode_set(mode='OBJECT')
        arm.select_set(False)

    def weigh(self, names):
        """Give each part its helpers. `names` lists the joints after the bones were made."""
        ids = {n: k for k, n in enumerate(names)}
        for part in {id(s[0]): s[0] for s in self.shares}.values():
            part.ids = np.array([ids[n] for n in self.rig.names], 'i')[part.ids]
        # Neighbouring chains of a sheet share the weight that a joint had before any of them took some.
        before = {}
        for part, rows, j, first, hats, side in self.shares:
            j = ids[self.rig.names[j]]
            if (id(part), j) not in before:
                before[id(part), j] = ((part.ids == j) * part.w).sum(axis=1)
            full = skins.dense(part.ids[rows], part.w[rows], len(names))
            take = before[id(part), j][rows] * side
            for k in range(1, hats.shape[1]):
                full[:, ids[self.bones[first + k - 1][0]]] += take * hats[:, k]
                full[:, j] -= take * hats[:, k]
            part.ids[rows], part.w[rows] = skins.sparse(full)


def two_joints(rig, part, rows):
    """Bind a loose end to the two joints it follows most, so its helpers fit within four influences."""
    full = skins.dense(part.ids[rows], part.w[rows], len(rig.names))
    keep = np.argsort(-full.sum(axis=0))[:2]
    slim = np.zeros_like(full)
    slim[:, keep] = full[:, keep]
    slim[slim.sum(axis=1) < 1e-4, keep[0]] = 1.
    part.ids[rows], part.w[rows] = skins.sparse(slim / slim.sum(axis=1, keepdims=True))


def gathered(rig, part, rows, joint):
    """Hang a sheet from one trunk joint, the collar bones and the upper arms, so helpers fit within four influences."""
    full = skins.dense(part.ids[rows], part.w[rows], len(rig.names))
    for k, n in enumerate(rig.names):
        into = joint if n.startswith(('spine', 'neck', 'pelvis')) else re.sub(r'^(upper|lower)arm(_twist_\d+)?', 'upperarm', n)
        if into != n:
            full[:, rig.ids[into]] += full[:, k]
            full[:, k] = 0.
    part.ids[rows], part.w[rows] = skins.sparse(full)


def sheet(chains, part, name, rows, spec):
    """Side by side chains through a mantle, a cape or a hanging sleeve."""
    if 'parent' in spec and part.name == 'Garments':
        gathered(chains.rig, part, rows, spec['parent'])
    v, count = part.v[rows], spec.get('chains', 3)
    if spec.get('along') == 'x':
        u = v[:, 0]
    else:
        middle = v[v[:, 2] > np.quantile(v[:, 2], .8)].mean(axis=0) if 'centre' not in spec else np.array(spec['centre'])
        u = np.unwrap(np.arctan2(v[:, 0] - middle[0], -(v[:, 1] - middle[1])))
    low, high = np.quantile(u, (.02, .98))
    place = np.clip((u - low) / max(high - low, 1e-6), 0., 1.) * (count - 1) if count > 1 else np.zeros(len(u))
    for k in range(count):
        q = np.clip(1. - abs(place - k), 0., 1.)
        side = q * q * (3. - 2. * q)
        chains.add(part, name if count == 1 else f'{name}_{chr(97 + k)}', rows, spec.get('bones', 2),
                   spec.get('from', .25), side, spec.get('parent'))


def chosen(ctx, part, spec):
    """Rows of a part that a rule of rig.json means."""
    names = weights.names_of(part)
    take = np.ones(len(part.v), bool) if 'pieces' not in spec else \
        np.array([any(n == q or n.startswith(q + ' ') for q in spec['pieces']) for n in names])
    if 'below' in spec:
        take &= part.v[:, 2] < spec['below']
    if 'front' in spec:
        face = ctx.arm.data.bones['head'].head_local[1]
        take &= (part.v[:, 1] < face) == spec['front']
    if 'box' in spec:
        low, high = np.array(spec['box'], 'd')
        take &= ((part.v > low) & (part.v < high)).all(axis=1)
    return np.flatnonzero(take)


def skirts(rig, part, rules, before=0):
    """Bones for panels that hang from the belt and follow a thigh, and the weights they start with.

    Returns rows of (name, parent, head, tail, thigh, share). Joint numbers go on after those of the rig. Numbers only.
    """
    bones, names = [], weights.names_of(part)
    for spec in rules.get('skirts', []):
        rows = np.flatnonzero([any(n == q or n.startswith(q + ' ') for q in spec['pieces']) for n in names])
        if not len(rows):
            print(f'RIG no points for skirt {spec["name"]}')
            continue
        v, shares = part.v[rows], np.atleast_1d(spec.get('share', [1., .7, .2])).astype('d')
        parent, count = spec.get('parent', 'pelvis'), len(shares)
        side = 1. if spec['follow'].endswith('_l') else -1.
        middle = np.array([0., .5 * (v[:, 1].min() + v[:, 1].max())])
        # 0 in front, a half turn at the back.
        around = np.arctan2(side * (v[:, 0] - middle[0]), -(v[:, 1] - middle[1])) % (2. * np.pi)
        around = np.where(around > 1.75 * np.pi, around - 2. * np.pi, around)
        low, high = np.quantile(around, (.03, .97))
        place = np.clip((around - low) / max(high - low, 1e-6), 0., 1.) * (count - 1)
        first = len(rig.names) + before + len(bones)
        full = np.zeros((len(rows), first + count))
        full[:, :len(rig.names)] = skins.dense(part.ids[rows], part.w[rows], len(rig.names))
        hats = np.zeros((len(rows), count))
        for k in range(count):
            q = np.clip(1. - abs(place - k), 0., 1.) if count > 1 else np.ones(len(rows))
            hats[:, k] = q * q * (3. - 2. * q)
            near = hats[:, k] > .6
            z = v[near, 2]
            top, end = v[near][z > z.max() - .02].mean(axis=0), v[near][z < z.min() + .02].mean(axis=0)
            bones.append((f'aux_{spec["name"]}_{chr(97 + k)}_01', parent, top, end, spec['follow'], float(shares[k])))
        head = np.einsum('nk,kj->nj', hats / hats.sum(axis=1, keepdims=True), np.array([b[2] for b in bones[-count:]]))
        # The hinge itself stays with the belt. What the legs held goes to the new bones.
        free = np.clip((head[:, 2] - v[:, 2] + .01) / spec.get('hinge', HINGE), 0., 1.)
        free = (free * free * (3. - 2. * free))[:, None]
        root = rig.ids[parent]
        shin = [k for k, n in enumerate(rig.names) if n.startswith('calf')] if spec.get('shin') else []
        # A coat still falls over the knee in front, armour plates do not. Behind the leg nothing holds on to the shin.
        fall = full[:, shin] * np.clip(1.4 - 2. * place / max(count - 1, 1), 0., 1.)[:, None]
        full[:, :first] = 0.
        lap = 1. - fall.sum(axis=1, keepdims=True)
        full[:, root] = (lap * (1. - free))[:, 0]
        full[:, first:first + count] = lap * free * hats / hats.sum(axis=1, keepdims=True)
        full[:, shin] = fall
        ids, w = skins.sparse(full)
        part.ids[rows], part.w[rows] = 0, 0.            # A part may come with more columns than four.
        part.ids[rows[:, None], np.arange(4)], part.w[rows[:, None], np.arange(4)] = ids, w
    return bones


def smooth(a, b, x):
    q = np.clip((x - a) / (b - a), 0., 1.)
    return q * q * (3. - 2. * q)


def arm_line(rig, tail):
    """Points from the shoulder to a little past the wrist, their distance down the arm, and that of the elbow."""
    a, e, h = (rig.at(f'{n}_{tail}') for n in ('upperarm', 'lowerarm', 'hand'))
    one, two = np.linalg.norm(e - a), np.linalg.norm(h - e)
    s = np.linspace(0., one + two + .05, 240)
    past = h + unit(h - e) * .05
    return np.stack([np.interp(s, (0., one, one + two, one + two + .05), (a[k], e[k], h[k], past[k])) for k in range(3)],
                    axis=1), s, one, two


def drop(v, line, down):
    """For each point the place on the arm it hangs from, and how far below it lies."""
    off = v[:, None] - line
    deep = off @ down
    k = np.argmin(np.linalg.norm(off - deep[..., None] * down, axis=2), axis=1)
    return k, deep[np.arange(len(v)), k]


def sleeves(rig, part, rules, before=0, draped=None):
    """Bones that keep wide sleeves hanging down, and their weights. Rows as from skirts(), of which there were `before`.

    draped: the rotation each forearm had when the cloth was draped, see pose.drape_pose.
    """
    bones, names = [], weights.names_of(part)
    for spec in rules.get('sleeves', []):
        rows = np.flatnonzero(np.isin(names, spec['pieces']))
        if not len(rows):
            print(f'RIG no points for sleeve {spec["pieces"]}')
            continue
        tail, v = spec['side'], part.v[rows]
        joint = f'lowerarm_{tail}'
        line, s, one, two = arm_line(rig, tail)
        way = unit(rig.at(f'hand_{tail}') - rig.at(joint))
        if 'down' not in spec and joint not in (draped or {}):
            raise ValueError(f'Nobody knows how {spec["pieces"][0]} was draped. Run the pose stage again or set "down"')
        down = unit(np.array(spec['down'], 'd') if 'down' in spec else np.array(draped[joint]).T @ [0., 0., -1.])
        k, deep = drop(v, line, down)
        places = np.atleast_1d(spec.get('at', [0., 1.])).astype('d')
        heads = rig.at(joint) + np.outer(places * two, way)
        # The upper edge stays on the arm and the seam on the shirt. Below, the cloth is free.
        free = smooth(.04, .20, deep) * smooth(.155, .25, s[k])
        along = np.clip((s[k] - one) / two, places[0], places[-1])
        hats = np.stack([np.interp(along, places, row) for row in np.eye(len(places))], axis=1)
        first, count = len(rig.names) + before + len(bones), len(places)
        full = np.zeros((len(rows), first + count + 1))
        full[:, :len(rig.names)] = skins.dense(part.ids[rows], part.w[rows], len(rig.names)) * (1. - free[:, None])
        full[:, first:-1] = free[:, None] * hats
        # From the elbow on the upper edge slips round the arm.
        rolls = [k for k, n in enumerate(rig.names) if n.startswith('lowerarm') and n.endswith(f'_{tail}')]
        slip = smooth(one - .07, one + .13, s[k])[:, None] * full[:, rolls]
        full[:, rolls] -= slip
        full[:, -1] = slip.sum(axis=1)
        long = float(np.quantile(deep, .98))
        bones += [(f'aux_sleeve_{tail}_{chr(97 + n)}_01', joint, head, head + down * long, joint, float(spec.get('share', 1.)),
                   down.round(5).tolist(), way.round(5).tolist()) for n, head in enumerate(heads)]
        bones.append((f'aux_sleeve_{tail}_top_01', joint, rig.at(joint), rig.at(joint) + way * two * .5, joint, 0.,
                      down.round(5).tolist(), way.round(5).tolist()))
        ids, w = skins.sparse(full)
        part.ids[rows], part.w[rows] = 0, 0.
        part.ids[rows[:, None], np.arange(4)], part.w[rows[:, None], np.arange(4)] = ids, w
        print(f'RIG sleeve {tail}: hangs {100. * long:.0f} cm along {down.round(2).tolist()}, {np.mean(free > .5):.2f} of it free')
    return bones


def make_skirts(arm, bones):
    """Create the bones of skirts and sleeves and store what each one follows."""
    if not bones:
        return
    chains = Chains(None)
    chains.bones = [b[:4] for b in bones]
    chains.make(arm)
    arm['follow'] = json.dumps({b[0]: list(b[4:]) for b in bones})


def hang(ctx, rig, parts, rules):
    """Make every helper bone of a person. Returns the joints including the new ones."""
    chains = Chains(rig)
    lookup = {p.name: p for p in parts}
    specs = rules.get('aux', [])
    taken = [q for s in specs for q in s.get('pieces', [])] + rules.get('no_aux', [])
    if 'Garments' in lookup:
        for name, rows, count in tails(lookup['Garments'], taken):
            two_joints(rig, lookup['Garments'], rows)
            chains.add(lookup['Garments'], name, rows, count)
    for spec in specs:
        part = lookup.get(spec.get('part', 'Garments'))
        rows = chosen(ctx, part, spec) if part is not None else []
        if not len(rows):
            print(f'RIG {ctx.p.i:02d} no points for helper {spec["name"]}')
            continue
        sheet(chains, part, spec['name'], rows, {'chains': 1, **spec})
    chains.make(ctx.arm)
    names = [b.name for b in ctx.arm.data.bones]
    ids = np.array([names.index(n) for n in rig.names], 'i')
    if chains.bones and (ids != np.arange(len(ids))).any():
        for part in parts:
            if not any(s[0] is part for s in chains.shares):
                part.ids = ids[part.ids]
    chains.weigh(names)
    made = [*rig.follow, *(b[0] for b in chains.bones)]
    if made:
        ctx.arm['helpers'] = json.dumps(made)
    return names, made
