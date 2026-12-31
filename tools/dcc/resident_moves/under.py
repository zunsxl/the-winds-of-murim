"""Which garment lies under which, as a step back from the camera that the surfaces take while a move plays.

    levels(figure) -> steps per point. 0: where it is, 2: two steps back, -1: one step towards the camera

A step along the line of sight does not move a point on the screen. It only changes what stands in front of what, so an apron
stays in front of its coat although both are bent through each other. ORDER ranks the garments of each person, outermost first.
Only a difference to other garments nearby counts: a trouser leg alone on a stool stays where it is.
"""
import hashlib
from pathlib import Path
import re

import numpy as np
from scipy.spatial import cKDTree

from check_gpu import SOFT
from person import IDS, ROOT, Person

SCRATCH = ROOT / 'Saved/ResidentMoves/check_scratch'
OUT = ROOT / 'Saved/ResidentMoves/under'

STEP = .045                                                # metres
REACH = .35                                                # metres in the stance within which garments compare their ranks
NEAR = .08                                                 # metres round what is covered, where skin steps back with it
RING = .02                                                 # metres along a limb that step together
HAND = 1.                                                  # steps towards the camera for hands, their sleeves and what they hold
FLOOR = (.06, .20)                                         # heights in the stance between which the step grows: shoes stand on the ground
VIEWS = [(a, e) for e in (0., 20., 45.) for a in range(0, 360, 30)]
LEG, SHIN = r'trouser', r'wrap (top|band)|^(left|right) wrap|ankle wrap|garter|^(left|right) boot|boot welt'

# Ranks by name, the first that fits. What no line names goes with the garment that lies nearest.
ORDER = {
    1: 'chest rope|knot|load:0 sash|shoulder pad:1 jacket skirt front right:2.4 jacket skirt:2 LEG:3',
    2: 'straw cape|coil|fid|yoke|knot:0 cape base:1 sash:1 tunic:2 LEG:3',
    3: 'tool|sling|knot:0 sash:1 apron:2 jacket:3 LEG:4',
    4: 'mantle|hood:0 cord|knife|waist cloth:1 tail|tunic|sleeve:2 LEG:3',
    5: 'caddy:0 facing|silk jacket:1 cord:1.5 silk sash:2 skirt:3 LEG:4',
    6: 'creel|rope|knot|cord:0 sash:1 apron:2 smock:3 LEG:4',
    7: 'yoke|rope|knot|lashing:0 sash:.5 apron:1.2 dress|neckband:2 LEG:3',
    8: 'sling:2.5 towel:2.7 knot:0 sash:1 apron:2 jacket:3 LEG:4',
    9: 'case:0 belt|sash:1 coat (front|back):2.4 coat:2 LEG:4',
    10: 'cord|knot|writing:0 sash:1 vest:2 skirt|sleeve|neckband:3 LEG:4',
    11: 'saber|cord|hide yoke:0 belt|plate|stud:1 vent:2.6 coat side:2.4 coat|waist cloth:2 linen|neckband:3 LEG:4',
    12: 'cord:0 sash:1 under:3.5 (gold|line):2 (band|facing):2.35 robe|sleeve|wrist:2.7 LEG:4',
    13: 'cord|mend:0 waist cloth:1 apron:2 collar:2.5 jacket|cuff:3 skirt|sleeve|wrist:4 LEG:5',
    14: 'cross-belt|knot|ring|patch|chest:0 sash:1 apron:2 coat|sleeve:3 linen|neckband:4 LEG:4',
    15: 'knot|darn:0 sash:1 coat|sleeve:2 LEG:3',
    16: 'throat|scarf:0 mantle:.5 belt|strap|ring:1 waist cloth:1.5 coat body|sleeve|collar:2 coat front right:3.4 coat:3 neckband:4 under:5 LEG:6',
    17: 'tie|knot:0 sash:1 apron:2 jacket|sleeve|collar|rope:3 LEG:4',
    18: 'knot|pouch:0 sash:1 jacket|collar:2 apron:3 skirt:4 LEG:5',
    19: 'knot|patch|chest|shoulder:0 sash:1 apron|cloth:2 jacket|collar:3 under:4 LEG:5',
    20: 'barrel|rope|knot|pad:0 sash:1 tail|shirt:2 LEG:3',
    21: 'knot:0 sash:.5 jacket|sleeve|collar:1 over apron:1.5 under apron:2 skirt:2.5 LEG:3.5',       # small steps, or the basket on the far hip shows through the skirt
    22: 'knot|loop:0 sash:1 under:3.5 (gold|line):2 (band|facing):2.35 robe|sleeve|wrist|collar:2.7 LEG:4',
    23: 'cape|horn|rack|ring:0 belt:1 waist cloth|smock|sleeve:2 LEG:3',
    24: 'pauldron|strap|knot|ring|cord:0 mantle:.3 tasset|belt|under sash:1 baldric|board|plates|yoke:2 under coat body|under coat gore:3 under coat right front:4.2 under coat left front:4.5 under coat left back:4.8 gore|under coat|neckband:4 coat:3 LEG:5',
}
WRAPPED = ()                                               # cloth wound round bare shins
BELT_FIRST = (2, 3)                                        # tools on the belt stand before jacket and tunic
TUCKED = (11, 20)                                          # trousers in the boots or bindings
HEAD = (.14, .28)                                          # metres from the neck and the head between which the step grows
Z = np.array((0., 0., 1.))
CAPES = r'cape|mantle|coil'


def of(figure):
    """levels(), kept beside the other scratch files."""
    file = SCRATCH / f'under_{figure.person.i:02d}.npz'
    stamp = hashlib.sha256(figure._stamp().encode() + Path(__file__).read_bytes()).hexdigest()
    if file.is_file():
        with np.load(file) as kept:
            if str(kept['stamp']) == stamp:
                return kept['level']
    level = levels(figure)
    np.savez_compressed(file, stamp=stamp, level=level)
    return level


def ranks(figure):
    """A rank for every layer, NaN where ORDER is silent."""
    rows = [w.rsplit(':', 1) for w in re.split(r'(?<=\d) (?=\D)', ORDER[figure.person.i])]
    out = np.full(len(figure.names), np.nan)
    for k, (name, group) in enumerate(zip(figure.names, figure.group)):
        if group != 'cloth':
            continue
        base = name.split(' > ')[0]
        for words, rank in [(LEG, rows[-1][1]), (SHIN, float(rows[-1][1]) - .8)] + rows[:-1]:
            if re.search(words, base, re.I):
                out[k] = float(rank) + (.3 if re.search('backing|lining', base, re.I) else -.4 if re.search('^jacket collar', base, re.I) else 0.)
                break
    return out


def piece_ranks(person):
    """{part: rank of each of its pieces}. What hangs on the belt is outermost, and a trim goes with the garment that lies nearest."""
    rows = [w.rsplit(':', 1) for w in re.split(r'(?<=\d) (?=\D)', ORDER[person.i])]
    out = {}
    for name, q in person.parts.items():
        rank = np.full(len(q.pieces), np.nan if name == 'Garments' else 0.)
        for k, piece in enumerate(q.pieces if name == 'Garments' else ()):
            for words, r in [(LEG, rows[-1][1]), (SHIN, float(rows[-1][1]) - .8)] + rows[:-1]:
                if re.search(words, piece, re.I):
                    rank[k] = float(r)
                    break
        lost = np.flatnonzero(~np.isfinite(rank))
        if len(lost):
            known = np.isfinite(rank)[q.piece]
            tree = cKDTree(q.v[known])
            for k in lost:
                mine = q.v[q.piece == k]
                rank[k] = np.median(rank[q.piece[known]][tree.query(mine)[1]]) if len(mine) else 0.
        out[name] = rank
    return out


def levels(figure):
    x, tri = figure.at_stance, figure.tri
    layer = ranks(figure)
    of = np.zeros(len(x), int)
    of[tri.reshape(-1)] = np.repeat(figure.layer, 3)
    group = figure.group[of]
    soft = np.zeros(len(x), bool)
    soft[tri[(figure.kind & SOFT) > 0].reshape(-1)] = True
    cloth = group == 'cloth'
    rank = np.where(cloth, layer[of], np.nan)
    known = np.flatnonzero(np.isfinite(rank) & ~soft)
    lost = np.flatnonzero(cloth & ~np.isfinite(rank))
    if len(lost):
        rank[lost] = rank[known[cKDTree(x[known]).query(x[lost])[1]]]
    arm = along(figure)
    # The difference to every garment further out, less with the distance to it.
    level = np.zeros(len(x))
    main = cloth & ~soft & (arm < .5)
    legs = np.isin(figure.limb_names[figure.share.argmax(axis=1)], ('leg_l', 'leg_r', 'foot_l', 'foot_r')) & (group == 'Body')
    rank[legs] = float(ORDER[figure.person.i].rsplit(':', 1)[1]) - (0. if figure.person.i in WRAPPED else .6)      # boots stand before the trousers in them
    mine = np.flatnonzero(cloth | legs)
    for r in np.unique(rank[main]):                        # outermost first, so that a step counts from where the garment above went to
        there = np.flatnonzero(main & (rank == r))
        ask = mine[rank[mine] > r]
        if len(ask):
            far, k = cKDTree(x[there]).query(x[ask], distance_upper_bound=1.3 * REACH)
            some = np.isfinite(far)
            q = ask[some]
            level[q] = np.maximum(level[q], (level[there[k[some]]] + rank[q] - r) * np.clip(1.3 - far[some] / REACH, 0., 1.))
    cape = np.array([bool(re.search(CAPES, n, re.I)) for n in figure.names])
    level = level * (1. - arm) + arm * np.where(cloth & ~cape[of], rank % 1., 0.)
    under = covered(figure, level, cape)
    sleeve = cloth & (arm > 0) & ~cape[of]
    level[sleeve] = np.maximum(level[sleeve], 1.5 * under[sleeve])
    under = covered(figure, level, np.ones(len(cape), bool))
    # An arm lies one step under the sleeve next to it, whatever hangs over it further up.
    arms, sleeves = np.flatnonzero((group == 'Body') & (arm > .3)), np.flatnonzero(cloth & (arm > .3) & ~cape[of] & ~soft)
    if len(sleeves):
        far, k = cKDTree(x[sleeves]).query(x[arms])
        under[arms] = np.minimum(under[arms], level[sleeves[k]] + 1.)
    else:
        under[arms] = np.minimum(under[arms], 1.)
    under = rings(figure, under, group == 'Body')
    skin = group == 'Body'
    if figure.person.i in TUCKED:
        under[legs & (x[:, 2] < .55)] = 0.
    level[skin] = np.where(legs, np.maximum(level, under), under)[skin]
    # Head and collar move as one. Hair hangs behind the neck, so nothing there may step back.
    neck, head = (figure.person.rig.posed(n) for n in ('neck_01', 'head'))
    way = np.clip((x - neck) @ (head + .15 * Z - neck) / ((head + .15 * Z - neck) ** 2).sum(), 0., 1.)
    far = np.linalg.norm(x - neck - way[:, None] * (head + .15 * Z - neck), axis=1)
    level *= np.clip((far - HEAD[0]) / (HEAD[1] - HEAD[0]), 0., 1.)
    level[figure.share[:, list(figure.limb_names).index('head')] * (cloth | (x[:, 2] > neck[2] + .06)) > .5] = 0.
    level *= np.clip((x[:, 2] - FLOOR[0]) / (FLOOR[1] - FLOOR[0]), 0., 1.)
    belt = np.array([n.startswith('Gear belt') and figure.person.i in BELT_FIRST for n in figure.names])[of]
    return level - HAND * np.maximum(np.maximum(arm, group == 'Held'), belt)


def along(figure):
    """0 at the shoulder to 1 from two thirds of the upper arm on, for what the arm moves."""
    rig, x, out = figure.person.rig, figure.at_stance, np.zeros(len(figure.v))
    names = list(figure.limb_names)
    of = lambda k: figure.share[:, names.index(k)] if k in names else 0.
    for t in 'lr':
        shoulder, elbow = rig.posed('upperarm_' + t), rig.posed('lowerarm_' + t)
        way = np.clip((x - shoulder) @ (elbow - shoulder) / ((elbow - shoulder) ** 2).sum(), 0., 1.)
        out = np.maximum(out, np.clip(of('fore_' + t) + of('hand_' + t) + of('arm_' + t) * np.clip((way - .3) / .4, 0., 1.), 0., 1.))
    return out


def rings(figure, under, skin):
    """The same step all round a limb, or one would look through one side of a hand onto the other."""
    rig, x, out = figure.person.rig, figure.at_stance, under.copy()
    names, limb = list(figure.limb_names), figure.share.argmax(axis=1)
    of = lambda *k: np.flatnonzero(skin & np.isin(limb, [names.index(n) for n in k if n in names]))
    sets = []
    for t in 'lr':
        sets.append((of('hand_' + t), np.zeros(len(x))))   # a hand is one ring
        sets.append((of('leg_' + t, 'foot_' + t), x[:, 2]))
        for a, b, k in (('upperarm_', 'lowerarm_', 'arm_'), ('lowerarm_', 'hand_', 'fore_')):
            start, end = rig.posed(a + t), rig.posed(b + t)
            sets.append((of(k + t), (x - start) @ (end - start) / np.linalg.norm(end - start)))
    for mine, way in sets:
        if len(mine):
            k = np.floor((way[mine] - way[mine].min()) / RING).astype(int)
            many = np.maximum(np.bincount(k), 1)
            shut, most = np.bincount(k, under[mine] > .5) / many, np.zeros(len(many))
            np.maximum.at(most, k, under[mine])
            level = most * np.clip((shut - .25) / .25, 0., 1.)
            middle = way[mine].min() + (np.arange(len(many)) + .5) * RING
            out[mine] = np.interp(way[mine], middle, level)
    return out


def covered(figure, level, by):
    """One step more than the cloth over it, for every point that lies under one of the layers `by` from most sides."""
    card, tri = figure.card, figure.tri
    card.pose(figure.stance)
    middle = .5 * (figure.at_stance.min(axis=0) + figure.at_stance.max(axis=0))
    skin = (figure.group == 'Body')[figure.layer]
    lid = (figure.group == 'cloth')[figure.layer] & ((figure.kind & SOFT) == 0) & by[figure.layer]
    ask = (skin | (figure.group == 'cloth')[figure.layer]) & ~lid if not by.all() else skin
    side = figure.side[figure.layer]
    cape = np.array([bool(re.search(CAPES, n, re.I)) for n in figure.names])[figure.layer]
    mean = level[tri].mean(axis=1)
    hit, shut, most = np.zeros(len(tri)), np.zeros(len(tri)), np.zeros(len(tri))
    for view in VIEWS:
        ids, front, deep = card.layers_along(view, middle, deepest=12, size=1024, half=1.05)
        over = np.full(ids.shape[1], -1)
        for k in range(len(ids)):
            at = np.flatnonzero((ids[k] >= 0) & front[k])
            i = ids[k][at]
            b = ask[i]
            q, o = i[b], over[at[b]]
            good = (o >= 0) & ((side[o] == side[q]) | ((side[o] == '') & cape[o]))   # from behind, a coat covers the hand on its belly
            np.add.at(hit, q, 1)
            np.add.at(shut, q[good], 1)
            np.maximum.at(most, q[good], mean[o[good]])
            over[at[skin[i]]] = -1                         # what lies behind skin is another limb
            c = lid[i]
            over[at[c]] = i[c]
    under = ask & (shut > .5 * hit) & (hit > 0)
    centre = figure.at_stance[tri].mean(axis=1)
    unseen, known = np.flatnonzero(ask & (hit == 0)), np.flatnonzero(ask & (hit > 0))      # deep in a fold
    if len(unseen):
        near = known[cKDTree(centre[known]).query(centre[unseen])[1]]
        under[unseen], most[unseen] = under[near], most[near]
    out = np.zeros(len(level))
    if under.any():
        far, k = cKDTree(centre[under]).query(figure.at_stance, distance_upper_bound=NEAR)
        some = np.isfinite(far)
        near = np.where(np.isin(figure.limb_names[figure.share.argmax(axis=1)], ('head', 'trunk')), NEAR, .4 * NEAR)
        out[some] = (most[under][k[some]] + 1.) * np.clip(2. - 2. * far[some] / near[some], 0., 1.)
    return out


def main():
    """Write Saved/ResidentMoves/under/<NN>.npz: per part its points at rest (metres, as in person.py) and their steps."""
    from check_figure import Figure
    OUT.mkdir(parents=True, exist_ok=True)
    for i in IDS:
        figure = Figure(Person(i))
        level, out = of(figure), {}
        for name, q in figure.person.parts.items():
            k = figure.first[name]
            out[f'{name}/v'], out[f'{name}/level'] = q.v.astype('f4'), level[k:k + len(q.v)].astype('f4')
        np.savez_compressed(OUT / f'{i:02d}.npz', **out)
        print(f'{i:02d} {figure.person.key}: {level.min():.1f} to {level.max():.1f} steps', flush=True)


if __name__ == '__main__':
    main()
