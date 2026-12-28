"""Gear that is fixed together moves together. Numbers only; rig.py calls it before the weights are settled.

The first pass bound every bit of gear to the cloth nearest to it. The end cap of a scabbard then went with the skirt
while the scabbard went with the belt. Here bits that touch in the stance become one stiff thing with one weight:

  the weight of its longest stiff bit, if that was bound to the trunk or an arm,
  otherwise the weight of the strap or cloth at its upper end, without the legs.

A thing that hangs from the belt in front of a leg gets a bone at its upper end that takes a share of the thigh's turn,
as large as that of the cloth behind it. So it lies on the cloth and never leaves the belt. Straps bend and stay as they
are, and a held prop stays with its hand. Single bits that touch no other gear ride on the cloth as before (Riders).
The stance does not change: the points are moved in the bind pose instead.

cast/<NN>/rig.json may say "gear": {"touch": .004, "loose": [12, 13], "share": {"thigh_l": .8}}: metres that count as touching,
gear pieces by number to leave alone, another share for the things on one side. "stiff": ["Straw cape"] names clothes made of
clumps that do not bend, see stiffen().
"""
import json
import re

import numpy as np

import rig_skin as skins
import rig_weights as weights

TOUCH = .004                                # metres
STRAIGHT = .03                              # a piece whose points differ more than this in weight can bend
BELOW = .05                                 # metres that a thing must reach below its upper end to need a bone
CORD = re.compile(r'(rope|sling|cord|strap|thong|hitch)', re.I)
TIE, TOWEL = .16, .35                   # metres. A longer strap may lead from one thing to another. What hangs from a ring may be longer
LEGS = ('thigh', 'calf', 'foot', 'ball')
RING = re.compile(r'(^|/)(Hanger|Sling ring)$')         # what hangs from a belt turns about its ring
TONGUE = re.compile(r'(^|/)(Belt tongue|Turned leather|Keeper|Tongue return|Belt keeper|Turned tab|Turned belt loop|Ring lashing|Hanger|Sling ring)$')      # stays on the belt


def piece_names(part):
    """The name that Costume's strip.py gives every point of the gear, or empty strings."""
    if 'pieces' in part.notes:
        return np.asarray(part.notes['pieces'])
    if part.obj is None or 'pieces' not in part.obj or 'Piece' not in part.obj.data.attributes:
        return np.full(len(part.v), '', dtype='<U60')
    owner = np.empty(len(part.v), 'i')
    part.obj.data.attributes['Piece'].data.foreach_get('value', owner)
    return np.array(json.loads(part.obj['pieces']), dtype='<U60')[np.clip(owner, 0, None)]


def cover(x, tri, step=.003):
    """Points spread over every triangle, and the corner that each belongs to."""
    a, b, c = x[tri].transpose(1, 0, 2)
    n = np.ceil(np.stack([np.linalg.norm(q, axis=1) for q in (b - a, c - b, a - c)]).max(axis=0) / step).clip(1, 40).astype(int)
    out, owner = [x], [np.arange(len(x))]
    for m in np.unique(n):
        some = n == m
        u, w = np.array([(i, k) for i in range(m) for k in range(m - i)]).T[:, :, None, None] / m + 1. / (3. * m)
        out.append((a[some] + u * (b - a)[some] + w * (c - a)[some]).reshape(-1, 3))
        owner.append(np.tile(tri[some, 0], u.shape[0]))
    return np.concatenate(out), np.concatenate(owner)


def close(a, b, reach):
    """Every pair (row of a, row of b) no farther apart than reach, and the distances. A grid, because Blender has no scipy."""
    low = np.minimum(a.min(axis=0), b.min(axis=0)) - 2. * reach
    pack = lambda c: (c[:, 0] << 42) + (c[:, 1] << 21) + c[:, 2]
    here, there = np.floor((a - low) / reach).astype('i8'), np.floor((b - low) / reach).astype('i8')
    order = np.argsort(pack(there), kind='stable')
    keys, out, far = pack(there)[order], [], []
    for step in np.array(np.meshgrid(*[(-1, 0, 1)] * 3)).reshape(3, -1).T:
        want = pack(here + step)
        first, last = np.searchsorted(keys, want, 'left'), np.searchsorted(keys, want, 'right')
        many = last - first
        i = np.repeat(np.arange(len(a)), many)
        j = order[np.arange(many.sum()) - np.repeat(np.cumsum(many) - many, many) + np.repeat(first, many)]
        d = np.linalg.norm(a[i] - b[j], axis=1)
        keep = d <= reach
        out.append(np.stack((i[keep], j[keep]), axis=1))
        far.append(d[keep])
    return np.concatenate(out), np.concatenate(far)


def border(dots, piece, reach):
    """Rows of the dots that have a dot of another piece in their own or a neighbouring cell. Only those can touch."""
    cell = np.floor((dots - dots.min(axis=0)) / reach).astype('i8') + 1
    pack = lambda c: (c[:, 0] << 42) + (c[:, 1] << 21) + c[:, 2]
    keys, where = np.unique(pack(cell), return_inverse=True)
    where = where.ravel()
    low, high = np.full(len(keys), piece.max()), np.zeros(len(keys), piece.dtype)
    np.minimum.at(low, where, piece)
    np.maximum.at(high, where, piece)
    first = np.stack((keys >> 42, (keys >> 21) & 0x1fffff, keys & 0x1fffff), axis=1)
    below, above = low.copy(), high.copy()
    for step in np.array(np.meshgrid(*[(-1, 0, 1)] * 3)).reshape(3, -1).T:
        want = pack(first + step)
        at = np.minimum(np.searchsorted(keys, want), len(keys) - 1)
        there = keys[at] == want
        below[there] = np.minimum(below[there], low[at[there]])
        above[there] = np.maximum(above[there], high[at[there]])
    return np.flatnonzero(below[where] != above[where])


def touching(dots, piece, reach, every=1):
    """Pairs of dots of two different pieces, no farther apart than reach, and the distances. `every` tests a part of them."""
    rows = border(dots, piece, reach)
    if not len(rows):
        return np.zeros((0, 2), int), np.zeros(0)
    pair, far = close(dots[rows[::every]], dots[rows], reach)
    pair = np.stack((rows[::every][pair[:, 0]], rows[pair[:, 1]]), axis=1)
    keep = piece[pair[:, 0]] != piece[pair[:, 1]]
    return pair[keep], far[keep]


def nearest(points, wanted):
    """Distance to and row of the nearest of points, for each wanted one."""
    far, on = np.empty(len(wanted)), np.empty(len(wanted), int)
    for k in range(0, len(wanted), 32):
        d = ((wanted[k:k + 32, None] - points[None]) ** 2).sum(axis=2)
        on[k:k + 32] = d.argmin(axis=1)
        far[k:k + 32] = np.sqrt(d.min(axis=1))
    return far, on


def _measured(part, x, full, island):
    """For every loose bit of the gear its mean weight, its size in metres, and whether its weights differ enough to bend it."""
    n = island.max() + 1
    size = np.bincount(island)
    mean = np.stack([np.bincount(island, full[:, j], n) for j in range(full.shape[1])], axis=1) / size[:, None]
    apart = np.zeros(n)
    np.maximum.at(apart, island, abs(full - mean[island]).sum(axis=1))
    low, top = np.full((n, 3), np.inf), np.full((n, 3), -np.inf)
    np.minimum.at(low, island, x)
    np.maximum.at(top, island, x)
    return mean, np.linalg.norm(top - low, axis=1), apart > STRAIGHT


def _joined(part, x, island, stiff, reach):
    """The group of every bit: stiff bits that touch are one. Also the pairs (a, b) of bits that touch at all."""
    n = island.max() + 1
    dots, owner = cover(x, part.tri)
    owner = island[owner]
    # A sample of the dots joins most pieces. After that only places count where two things meet that are still apart.
    group = np.arange(n)
    a = b = np.zeros(0, int)
    for every in (9, 1):
        pair, _ = touching(dots, group[owner], reach, every)
        a, b = np.r_[a, owner[pair[:, 0]]], np.r_[b, owner[pair[:, 1]]]
        both = stiff[a] & stiff[b]
        group = weights.label(n, np.stack((a[both], b[both]), axis=1))
    return group, a, b


def _tie_in(group, a, b, stiff, bends, long, ringed):
    """A short tie that touches one group only holds that group together. It goes with it instead of bending by itself.

    So does a folded towel that hangs from a ring, with its borders. Changes group, stiff and bends in place."""
    for k in np.flatnonzero(bends & (long < TOWEL)):
        beside = np.r_[b[a == k], a[b == k]]
        beside = np.unique(group[beside[stiff[beside]]])
        hung = [int(q) for q in beside if int(q) in ringed]
        if len(hung) == 1 and all(long[(group == q) & stiff].max() < long[k] for q in beside if q != hung[0]):
            group[np.isin(group, beside) & stiff] = hung[0]             # its borders touch nothing but the towel
            beside = np.array(hung)
        if len(beside) == 1 and (long[k] < TIE or int(beside[0]) in ringed):
            bends[k], stiff[k], group[k] = False, True, beside[0]


class Carriers:
    """What can carry a thing: the straps, and the cloth."""

    def __init__(self, rig, parts, stance, rules, x, full, on_strap, hands):
        cloth = next(p for p in parts if p.name == 'Garments')
        body = next(p for p in parts if p.name == 'Body')
        count = len(rig.names)
        places = np.concatenate([x[on_strap], cloth.posed(stance), body.posed(stance)])
        carry = np.concatenate([full[on_strap], skins.dense(cloth.ids, cloth.w, count), skins.dense(body.ids, body.w, count)])
        self.arms = np.array([q.startswith(('upperarm', 'lowerarm', 'clavicle')) for q in rig.names]) | hands
        sleeve = carry[:, self.arms].sum(axis=1) > .25
        self.trees = {on_arm: (places[q], carry[q], np.flatnonzero(q)) for on_arm, q in ((True, np.ones(len(places), bool)), (False, ~sleeve))}
        # A skirt panel with its own bones turns by the share of its rule, whatever its first weights were.
        self.panel, names = np.full(len(places), np.nan), weights.names_of(cloth)
        for spec in rules.get('skirts', []):
            its = [any(q == p or q.startswith(p + ' ') for p in spec['pieces']) for q in names]
            self.panel[len(on_strap):len(on_strap) + len(names)][its] = np.atleast_1d(spec.get('share', [1.]))[0]
        self.leg = {t: np.array([q.startswith(LEGS) and q.endswith(t) or t in rig.follow.get(q, ('',))[0] and 'thigh' in rig.follow.get(q, ('',))[0]
                                 for q in rig.names]) for t in ('_l', '_r')}
        self.legs = self.leg['_l'] | self.leg['_r']
        self.much = np.array([rig.follow[q][1] if q in rig.follow else 1. for q in rig.names])
        self.pelvis = np.eye(count)[rig.ids['pelvis']]

    def hang(self, weight, x, own_share):
        """How a thing with the points x hangs: (weight at its upper end without the legs, upper points, lower points, side, share).

        side: the leg that it lies on. share: how much of the turn of that thigh it takes, 0 if it needs no bone of its own."""
        spots, load, number = self.trees[bool(weight[self.arms].sum() > .5)]        # A belt thing does not hang from a sleeve beside it.
        z = x[:, 2]
        upper, lower = x[z > z.max() - .02], x[z < z.min() + .03]
        weight = load[nearest(spots, upper)[1]].mean(axis=0)
        weight[self.legs] = 0.
        weight = weight / weight.sum() if weight.sum() > .05 else self.pelvis
        far, on = nearest(spots, lower)
        drag = {t: float((load[on] * self.much)[:, self.leg[t]].sum(axis=1).mean()) for t in self.leg}
        side = max(drag, key=drag.get)
        ruled = self.panel[number[on]]
        behind = float(np.nanmean(ruled)) if np.isfinite(ruled).mean() > .3 else drag[side]
        share = min(own_share.get('thigh' + side, behind), 1.2)
        needed = np.ptp(z) > BELOW and share > .1 and np.median(far) < .08
        return weight, upper, lower, side, share if needed else 0.


def _belt_marks(named, a, b):
    """Which bits stay on the belt, and which of them are the rings that things turn about. named: the name of each bit."""
    on_belt = np.array([bool(TONGUE.search(str(q))) for q in named])
    # A stud belongs to the belt if it sits on the tongue.
    for k in np.flatnonzero([str(q).endswith('Peened stud') for q in named]):
        near = [q for q in np.r_[b[a == k], a[b == k]]]
        on_belt[k] = bool(len(near)) and np.mean(on_belt[near]) > .5
    return on_belt, np.array([bool(RING.search(str(q))) for q in named])


def _stay(new, rig, own, parent, fixed):
    """Bind the tongue `own` to the belt. True if it takes the weight of the belt later, see on_belts()."""
    if not fixed:
        new[own, rig.ids[parent]] = 1.
        return True
    for name, much in fixed.items():        # {"belt_r": {"pelvis": .4, "spine_01": .6}}: the tongue slides a little along the belt, so that it stays with its load (14)
        new[own, rig.ids[name]] = much / sum(fixed.values())
    return False


def _bind(new, rig, rows, weight, fixed):
    """Give the rows the four largest of these weights. Returns the words for the report.

    fixed: weights from the settings that go before, such as {"spine_02": .5, "spine_04": .5} for a rack from shoulders to waist."""
    if fixed is not None:
        weight = np.zeros(len(rig.names))
        for name, much in fixed.items():
            weight[rig.ids[name]] = much
    keep = np.argsort(-weight)[:4]
    slim = np.zeros(len(rig.names))
    slim[keep] = weight[keep]
    new[rows, :len(slim)] = slim / slim.sum()
    return ' '.join(f'{rig.names[j]} {slim[j] / slim.sum():.2f}' for j in keep[:2] if slim[j] > .02)


def assemble(rig, parts, stance, rules, before=0):
    """Give gear that is fixed together one weight. Returns bones as rig_aux.skirts does."""
    part = next((p for p in parts if p.name == 'Equipment'), None)
    if part is None or not len(part.v):
        return []
    rule, count = rules.get('gear', {}), len(rig.names)
    island = weights.label(len(part.v), skins.edges(part.tri))
    n = island.max() + 1
    full, x = skins.dense(part.ids, part.w, count), part.posed(stance)
    mean, long, uneven = _measured(part, x, full, island)
    hands = np.array([q.startswith(('hand', 'thumb', 'index', 'middle', 'ring', 'pinky')) for q in rig.names])
    held = mean[:, hands].sum(axis=1) > .5
    bends = uneven & (long > weights.LONGEST) & ~held
    stiff = ~held & ~bends & ~np.isin(np.arange(n), rule.get('loose', []))
    group, a, b = _joined(part, x, island, stiff, rule.get('touch', TOUCH))
    named = piece_names(part)
    names = named[np.unique(island, return_index=True)[1]]
    _tie_in(group, a, b, stiff, bends, long, {int(group[k]) for k in range(n) if RING.search(str(names[k]))})
    strapped = np.zeros(n, bool)
    strapped[a[stiff[a] & bends[b]]] = True
    strapped[b[stiff[b] & bends[a]]] = True

    carriers = Carriers(rig, parts, stance, rules, x, full, np.flatnonzero(bends[island]), hands)
    on_belt, ring = _belt_marks(names, a, b)
    bones, fast = [], np.zeros(len(part.v), bool)
    new = np.zeros((len(part.v), count + before + n), 'f')
    where, said, belts = {}, [], []
    for g in np.unique(group[stiff]):
        mine = np.flatnonzero((group == g) & stiff)
        main = mine[np.argmax(long[mine])]
        if len(mine) == 1 and not strapped[mine[0]] and long[main] <= weights.LONGEST:
            continue                                    # A rivet on cloth. Riders takes it.
        rows = np.flatnonzero(np.isin(island, mine))
        weight, share = mean[main].copy(), 0.
        if long[main] <= weights.LONGEST or weight[carriers.legs].sum() > .02:
            weight, upper, lower, side, share = carriers.hang(weight, x[rows], rule.get('share', {}))
        if share:
            head, tail = upper.mean(axis=0), lower.mean(axis=0)
            stays = mine[on_belt[mine]]
            # A belt goes with the hips once its weights are settled, whatever they were before.
            parent = rule.get('parent') or ('pelvis' if len(stays) or weight[rig.ids['pelvis']] > .2 else rig.names[int(np.argmax(weight))])
            if len(stays) and len(stays) < len(mine):
                # The tongue goes with the belt. What hangs turns about the ring.
                own = np.flatnonzero(np.isin(island, stays))
                fast[own] = True
                if _stay(new, rig, own, parent, rule.get('carried_by', {}).get(str(named[own[0]]).split('/')[0])):
                    belts.append(own)
                rings = np.flatnonzero(np.isin(island, mine[ring[mine]]))
                if not len(rings):                  # a plain loop: the thing hangs from its lower end
                    rings = own[x[own, 2] < x[own, 2].min() + .01]
                head = x[rings].mean(axis=0)
                rows = np.flatnonzero(np.isin(island, np.setdiff1d(mine, stays)))
                said.append(f'{len(stays)} pieces stay on the belt')
            back = np.linalg.inv(stance[rig.ids[parent]])
            bones.append([f'aux_gear_{chr(97 + len(bones))}_01', parent, back[:3, :3] @ head + back[:3, 3],
                          back[:3, :3] @ tail + back[:3, 3], 'thigh' + side, round(share, 3)])
            where[len(bones) - 1] = rows
            fast[rows] = True
            said.append(f'{len(mine)} pieces on {parent}, {share:.2f} of thigh{side}')
            continue
        fast[rows] = True
        said.append(f'{len(mine)} pieces on ' + _bind(new, rig, rows, weight, rule.get('carried_by', {}).get(str(named[rows[0]]).split('/')[0])))
    for k, rows in where.items():
        new[rows, count + before + k] = 1.
    part.notes['fast'], part.notes['stance'], part.notes['belts'] = fast, x, belts
    if fast.any():
        ids, w = skins.sparse(new[fast])
        part.ids[fast], part.w[fast] = 0, 0.
        at = np.flatnonzero(fast)
        part.ids[at[:, None], np.arange(4)], part.w[at[:, None], np.arange(4)] = ids, w
    print('GEAR', '; '.join(said))
    return [tuple(b) for b in bones]


def on_belts(v, full, cloth, belts, legs, waist):
    """Every tongue takes the one mean weight of the belt it lies on, when that is settled. It goes where the belt goes.

    A cape or a coil of rope may lie nearer than the belt. Only cloth that follows the waist counts.
    """
    where = np.flatnonzero(cloth & (full[:, waist].sum(axis=1) > .8))
    if not len(where):
        return
    for rows in belts:
        far, on = nearest(v[where], v[rows])
        close = far <= max(np.quantile(far, .3), .004)
        one = full[where[on[close]]].mean(axis=0)
        one[legs] = 0.
        full[rows] = one / max(one.sum(), 1e-6)


def stiffen(rig, parts, stance, rules):
    """Clumps of straw do not bend. Every separate bit of the pieces under "stiff" gets the one weight it has at its upper end."""
    for part in parts:
        names = weights.names_of(part)
        mine = np.isin(names, rules.get('stiff', []))
        if part.name != 'Garments' or not mine.any():
            continue
        x, full = part.posed(stance), skins.dense(part.ids, part.w, len(rig.names))
        island = weights.label(len(part.v), skins.edges(part.tri))
        for k in np.unique(island[mine]):
            rows = np.flatnonzero(island == k)
            z = x[rows, 2]
            full[rows] = full[rows[z >= z.max() - .3 * np.ptp(z)]].mean(axis=0)
        ids, w = skins.sparse(full[mine])
        at = np.flatnonzero(mine)
        part.ids[at], part.w[at] = 0, 0.
        part.ids[at[:, None], np.arange(4)], part.w[at[:, None], np.arange(4)] = ids, w
        part.notes['fast'], part.notes['stance'] = mine, x


def back_to_bind(part, stance):
    """Move the points in the bind pose so that the stance looks as before with the new weights. True if anything moved."""
    rows = np.flatnonzero(part.notes['fast'])
    if not len(rows):
        return False
    m = np.einsum('nk,nkij->nij', part.w[rows], stance[part.ids[rows]])
    m[:, 3] = 0., 0., 0., 1.
    v = np.concatenate((part.notes['stance'][rows], np.ones((len(rows), 1))), axis=1)
    part.v = part.v.copy()
    part.v[rows] = np.einsum('nij,nj->ni', np.linalg.inv(m), v)[:, :3]
    return True


# ------------------------------------------------------------------ measures for check.py

def contacts(part, stance, touch=.005, step=.0045):
    """Two points for every pair of gear pieces that touch in the stance, and the number of the piece of every point."""
    island, x = weights.label(len(part.v), skins.edges(part.tri)), part.posed(stance)
    dots, owner = cover(x, part.tri, step)
    dot, far = touching(dots, island[owner], touch)
    once = island[owner[dot[:, 0]]] < island[owner[dot[:, 1]]]
    dot, far = dot[once], far[once]
    pair = owner[dot]
    order = np.lexsort((dot[:, 1], dot[:, 0], far))     # the closest place of every two pieces
    key = (island[pair[:, 0]] * (island.max() + 1) + island[pair[:, 1]])[order]
    return pair[order][np.unique(key, return_index=True)[1]], island, x


def comes_apart(part, poses, names):
    """The most that the distance of two touching gear pieces changes, over all poses. mm, with pose and place.

    A thing in the right hand, one in the left and one on the body may part, for example a drill set on a pot. Such pairs are
    left out and listed under "parted" as [right, left or body, the same for the other, place]. All other pairs count.
    """
    pair, _, x = contacts(part, poses['stance'])
    full, tails = skins.dense(part.ids, part.w, len(names)), ('_r', '_l')
    fingers = [np.array([n.startswith(('hand', 'thumb', 'index', 'middle', 'ring', 'pinky')) and n.endswith(t) for n in names]) for t in tails]
    in_hand = np.select([full[:, k].sum(axis=1) > .5 for k in fingers], [1, 2], 0)
    apart = in_hand[pair[:, 0]] != in_hand[pair[:, 1]]
    who = ('body', 'right hand', 'left hand')
    left_out = [[who[in_hand[a]], who[in_hand[b]], x[a].round(2).tolist()] for a, b in pair[apart]]
    pair = pair[~apart]
    out = {'contacts': len(pair), 'mm': 0., 'pose': '', 'at': [], 'parted': left_out}
    if len(pair):
        long = lambda q: np.linalg.norm(q[pair[:, 0]] - q[pair[:, 1]], axis=1)
        start = long(x)
        # What hangs turns about its ring, so it slides along the tongue. There the one place that moves least counts.
        joint = full.argmax(axis=1)
        turns = np.array([n.startswith('aux_gear') for n in names])
        hinge = (joint[pair[:, 0]] != joint[pair[:, 1]]) & (turns[joint[pair[:, 0]]] | turns[joint[pair[:, 1]]])
        kind = np.where(hinge, 1 + np.maximum(joint[pair[:, 0]] * turns[joint[pair[:, 0]]], joint[pair[:, 1]] * turns[joint[pair[:, 1]]]), 0)
        for name, m in poses.items():
            if name not in ('rest', 'flexed'):
                far = abs(long(part.posed(m)) - start)
                for q in np.unique(kind[hinge]):
                    those = np.flatnonzero(kind == q)
                    least = far[those].min()
                    far[those] = 0.
                    far[those[0]] = least
                k = int(np.argmax(far))
                if 1000. * far[k] > out['mm']:
                    out.update(mm=round(1000. * float(far[k]), 1), pose=name, at=x[pair[k, 0]].round(2).tolist())
    return out


def cords(parts, poses, touch=.004, few=5):
    """Cords, slings and straps of the clothes that touch gear in the stance: how far they leave the place where they touch it.

    [{cord, gear, walk_mm, walk, test_mm, test, at}], worst in the walk first. A quarter of the touching places has to keep its
    distance, because a knot may turn a little round a rail. Things that a hand holds are left out, they come and go.
    """
    gear, cloth = (next((p for p in parts if p.name == n and len(p.v)), None) for n in ('Equipment', 'Garments'))
    if gear is None or cloth is None:
        return []
    names, kinds, things = weights.names_of(cloth), weights.kinds_of(cloth), piece_names(gear)
    tie = np.isin(kinds, ('cord', 'strap')) | np.array([bool(CORD.search(str(n))) for n in names])
    if not tie[cloth.tri[:, 0]].any():
        return []
    y, z = cloth.posed(poses['stance']), gear.posed(poses['stance'])
    dots, own = cover(y, cloth.tri[tie[cloth.tri[:, 0]]], .004)
    others, owner = cover(z, gear.tri, .004)
    close = ((dots > others.min(axis=0) - touch) & (dots < others.max(axis=0) + touch)).all(axis=1) & tie[own]
    dots, own = dots[close], own[close]
    if not len(dots):
        return []
    from mathutils.kdtree import KDTree
    some = np.flatnonzero(((others > dots.min(axis=0) - touch) & (others < dots.max(axis=0) + touch)).all(axis=1))
    if not len(some):
        return []                                           # near the gear as a whole, but beside none of it (14)
    tree = KDTree(len(some))
    for k, p in enumerate(others[some].tolist()):
        tree.insert(p, k)
    tree.balance()
    found = [tree.find(p)[1:] for p in dots.tolist()]
    on, far = some[[q[0] for q in found]], np.array([q[1] for q in found])
    a, b = own[far < touch], owner[on[far < touch]]
    start, out = np.linalg.norm(y[a] - z[b], axis=1), {}
    pair = np.array([f'{names[p]}|{things[q]}' for p, q in zip(a, b)])
    for name, m in poses.items():
        if name in ('rest', 'flexed', 'stance', 'overhead') or not len(a):
            continue
        change = 1000. * abs(np.linalg.norm(cloth.posed(m)[a] - gear.posed(m)[b], axis=1) - start)
        kind = 'walk' if name.startswith('step') else 'test'
        for k in np.unique(pair):
            rows = np.flatnonzero(pair == k)
            if len(rows) < few:
                continue
            mm = round(float(np.quantile(change[rows], .25)), 1)
            row = out.setdefault(k, dict(zip(('cord', 'gear'), k.split('|')), walk_mm=0., walk='', test_mm=0., test='', at=y[a[rows]].mean(axis=0).round(2).tolist()))
            if mm > row[kind + '_mm']:
                row[kind + '_mm'], row[kind] = mm, name
    return sorted(out.values(), key=lambda r: (-r['walk_mm'], -r['test_mm']))


def in_the_air(parts, stance, gap=.008):
    """Gear that touches neither other gear that is held, nor cloth, skin or hair, farther off than gap. [mm, place] each."""
    part = next((p for p in parts if p.name == 'Equipment'), None)
    if part is None or not len(part.v):
        return []
    pair, island, x = contacts(part, stance, .007, .006)
    n = island.max() + 1
    group = weights.label(n, island[pair])[island]
    near, there = np.full(group.max() + 1, np.inf), []
    dots, owner = cover(x, part.tri, .006)
    for other in parts:
        if other.name in ('Body', 'Garments', 'Hair'):
            y = other.posed(stance)
            box = ((y[other.tri] > x.min(axis=0) - .05) & (y[other.tri] < x.max(axis=0) + .05)).all(axis=(1, 2))
            if box.any():
                there.append(cover(y, other.tri[box], .006)[0])
                for every in (25, 1):                   # most groups are settled by a few of their dots
                    rows = np.flatnonzero(near[group[owner]] > gap)[::every]
                    if len(rows):
                        hit, far = close(dots[rows], there[-1], gap)
                        np.minimum.at(near, group[owner[rows[hit[:, 0]]]], far)
    out = []
    for g in np.flatnonzero(near > gap):
        some = dots[group[owner] == g]
        some = some[::max(1, len(some) // 200)]             # enough to say how far it is
        far = min((float(nearest(q, some)[0].min()) for q in there), default=9.)
        out.append([round(1000. * far, 1), x[group == g].mean(axis=0).round(2).tolist()])
    return out


def left_behind(part, others, poses, names):
    """Gear that an arm or hand touches in the stance and leaves in the reach, when the arms go out: [arm, its joint, mm, place].

    A basket in the bend of an arm must go with it. Something worn, such as a sword under a resting hand, may stay. The
    caller knows which is which.
    """
    pair, island, x = contacts(part, poses['stance'], .007, .006)
    n = island.max() + 1
    group = weights.label(n, island[pair])[island]
    dots, owner = cover(x, part.tri, .006)
    full, out = skins.dense(part.ids, part.w, len(names)), []
    in_arm = np.array([q.startswith(('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky')) for q in names])
    away = part.posed(poses['reach'])
    for tail in 'lr':
        limb = np.array([q.startswith(('lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky')) and q.endswith('_' + tail) for q in names])
        arm = [(o, np.where(limb[o.ids], o.w, 0.).sum(axis=1) > .6) for o in others]
        still = np.concatenate([o.posed(poses['stance'])[on] for o, on in arm])
        out_ = np.concatenate([o.posed(poses['reach'])[on] for o, on in arm])
        if not len(still):
            continue
        low, high = still.min(axis=0) - .01, still.max(axis=0) + .01
        near = np.flatnonzero(((dots > low) & (dots < high)).all(axis=1))
        if not len(near):
            continue
        low, high = dots[near].min(axis=0) - .01, dots[near].max(axis=0) + .01
        some = np.flatnonzero(((still > low) & (still < high)).all(axis=1))
        if not len(some):
            continue
        hit, far = close(dots[near], still[some], .008)
        hit = np.stack((near[hit[:, 0]], some[hit[:, 1]]), axis=1)
        for g in np.unique(group[owner[hit[:, 0]]]):
            if full[group == g].mean(axis=0)[in_arm].sum() > .5:
                continue                                                        # it is in this hand or in the other one
            mine = group[owner[hit[:, 0]]] == g
            k = np.flatnonzero(mine)[np.argmin(far[mine])]                       # the closest place, followed into the reach
            a, b = owner[hit[k, 0]], hit[k, 1]
            left = np.linalg.norm(away[a] - out_[b]) - np.linalg.norm(x[a] - still[b])
            if left > .03:
                rows = group == g
                out.append([tail, names[int(np.argmax(full[rows].mean(axis=0)))], round(1000. * float(left)), x[rows].mean(axis=0).round(2).tolist()])
    return out
