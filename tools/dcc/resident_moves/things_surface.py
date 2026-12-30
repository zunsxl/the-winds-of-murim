"""How the surfaces tell a thing from the clothes: writes tools/ue_import/resident_fits/aside.json and proves it on the real meshes.

    python tools/dcc/resident_moves/things_surface.py [NN ...]             # write and check. Needs SciPy (the previewer's Python)
    python tools/dcc/resident_moves/things_surface.py --check [NN ...]     # check what is there

A shader sees neither names nor weights. It sees the point in the bind pose and both UV sets. Every rope, strap, sling and
garment has one constant distance between its two sets, its chart. Gear has none, but lies alone in a box, apart from clothes
whose charts are named. So a point is a thing when it has the chart of a rope that comes off, or lies in a box without one of
the charts that stay. The truth comes from things.py on the full mesh, and by position on both reduced ones.
"""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys

import numpy as np

import person as people
import things
import things_fbx

ROOT = Path(__file__).resolve().parents[3]
RULES = ROOT / 'tools/ue_import/resident_fits/aside.json'
NEAR = .001             # how close a chart must be, in decimetres of cloth
ROOM = .15              # cm between a thing and the wall of its box
BARE = 'Eye', 'EyeWet', 'Mouth', 'Lash', 'Hair', 'Fibres'      # slots of surfaces that take no part


class Seen:
    """Everything on one level that wears the tile or card surface: bind pose, chart, slot, and which corners are things."""

    def __init__(self, who, level):
        rows = []
        for slot, c in things_fbx.level(who.stem, level).items():
            if slot not in BARE and not slot.startswith(who.key):
                rows += [(c.rest, c.detail - c.main, np.full(len(c.rest), slot), c.mesh)]
        self.rest, self.chart, self.slot, mesh = (np.concatenate(column) for column in zip(*rows))
        self.gear = np.char.endswith(mesh, '_Equipment')
        self.name = np.where(self.gear, 'Equipment', 'Garments')


def told(who, seen):
    """On the full mesh: 0 for what stays, 1, 2 or 3 for Left, Right and Load."""
    from scipy.spatial import cKDTree
    out = np.zeros(len(seen.rest), 'i4')
    for part in ('Equipment', 'Garments'):
        mine = seen.name == part
        far, k = cKDTree(who.parts[part].v * (100., -100., 100.)).query(seen.rest[mine])
        if far.max() > .01:
            raise ValueError(f'{who.stem} has other points than the dump, {far.max():.3f} cm off')
        out[mine] = sum((n + 1) * things.mask(who, part, w).astype('i4') for n, w in enumerate(things.THINGS))[k]
    return out


def groups(seen):
    """A number per corner for every patch of triangles that hangs together."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    key = np.column_stack((np.round(seen.rest, 3), np.unique(np.char.add(seen.slot, seen.name), return_inverse=True)[1]))
    weld = np.unique(key, axis=0, return_inverse=True)[1].reshape(-1)
    tri, n = weld.reshape(-1, 3), weld.max() + 1
    joined = coo_matrix((np.ones(2 * len(tri)), (np.r_[tri[:, 0], tri[:, 1]], np.r_[tri[:, 1], tri[:, 2]])), shape=(n, n))
    return connected_components(joined, directed=False)[1][weld]


def carried(full, truth, seen):
    """The truth on a reduced mesh. Each patch is what most of its corners lie nearest to on the full mesh, by position alone.
    Returns it with the least share of votes that decided a patch."""
    from scipy.spatial import cKDTree
    votes = np.zeros((len(seen.rest), 4))
    for part in ('Equipment', 'Garments'):
        for slot in np.unique(seen.slot[seen.name == part]):
            mine, old = (seen.name == part) & (seen.slot == slot), (full.name == part) & (full.slot == slot)
            k = cKDTree(full.rest[old]).query(seen.rest[mine])[1]
            votes[np.flatnonzero(mine), truth[old][k]] = 1.
    patch = groups(seen)
    total = np.stack([np.bincount(patch, votes[:, k]) for k in range(4)], 1)
    return total.argmax(1)[patch], float((total.max(1) / total.sum(1)).min())


def hit(chart, charts):
    return (np.abs(chart[:, None] - np.reshape(charts, (1, -1, 2))) < NEAR).all(2).any(1) if len(charts) else np.zeros(len(chart), bool)


def inside(rest, box, more=0.):
    return (np.abs(rest - box['at']) < np.add(box['half'], more)).all(1)


def taken(rule, rest, chart):
    """The rule of the shader (aside.py), in NumPy."""
    out = hit(chart, rule['charts'])
    for box in rule['boxes']:
        stays = np.zeros(len(rest), bool)
        for cloth in box['stay']:
            stays |= hit(chart, [cloth['chart']]) & inside(rest, cloth)
        out |= inside(rest, box) & ~stays
    return out


def distinct(chart):
    """The charts among these corners, each once."""
    rows = np.unique(np.round(chart, 4), axis=0)
    kept = []
    for row in rows:
        if not kept or np.abs(np.array(kept) - row).max(1).min() > .0004:
            kept.append(row)
    return [[round(float(v), 4) for v in row] for row in kept]


def around(corners, more):
    """The box of these points with some room, to a tenth of a millimetre."""
    low, high = corners.min(0) - more, corners.max(0) + more
    return dict(at=[round(float(v), 2) for v in (low + high) / 2.], half=[round(float(v), 2) for v in (high - low) / 2.])


def staying(levels, box):
    """The clothes inside a box, chart by chart, each with the room it takes there. Gear has the chart (0, 0) in the corner of its
    own maps, so a chart alone does not tell a cuff from it."""
    near = [(s.rest[m], s.chart[m]) for s, t in levels for m in [(t == 0) & ~s.gear & inside(s.rest, box, .3)]]
    rest, chart = (np.concatenate(part) for part in zip(*near))
    return [dict(chart=c, **around(rest[hit(chart, [c])], .05)) for c in distinct(chart)]


def rule_for(levels):
    """levels: [(Seen, truth)] of one person."""
    boxes = []
    for n, which in enumerate(things.THINGS, 1):
        corners = np.concatenate([s.rest[(t == n) & s.gear] for s, t in levels])
        if len(corners):
            box = dict(what=which, **around(corners, ROOM))
            boxes.append(dict(box, stay=staying(levels, box)))
    charts = distinct(np.concatenate([s.chart[(t > 0) & ~s.gear] for s, t in levels]))
    return dict(charts=charts, boxes=boxes)


def tucks(who, full):
    """The cloth that moves while the thing before it is away, by its chart."""
    from scipy.spatial import cKDTree
    out = []
    for row in things.table()[who.i].get('tuck', ()):
        part = who.parts['Garments']
        near = full.name == 'Garments'
        k = cKDTree(part.v * (100., -100., 100.)).query(full.rest[near])[1]
        chart, = distinct(full.chart[near][part.piece[k] == part.pieces.index(row['piece'])])
        if (hit(full.chart, [chart]) & full.gear & inside(full.rest, row)).any():
            raise ValueError(f'{who.stem}: gear would move with {row["piece"]}')
        out.append(dict(chart=chart, at=row['at'], half=row['half'], soft=row['soft'], by=row['by']))
    return out


def faults(rule, name, seen, truth):
    """Corners that the rule calls wrongly, and triangles that would be torn."""
    got = taken(rule, seen.rest, seen.chart)
    out = [f'{name}: {int((got & (truth == 0)).sum())} corners of {sorted(map(str, set(seen.slot[got & (truth == 0)])))} hide by mistake'] \
        if (got & (truth == 0)).any() else []
    out += [f'{name}: {int((~got & (truth > 0)).sum())} corners of {sorted(map(str, set(seen.slot[~got & (truth > 0)])))} stay behind'] \
        if (~got & (truth > 0)).any() else []
    three = got.reshape(-1, 3)
    torn = three.any(1) != three.all(1)
    return out + ([f'{name}: {int(torn.sum())} triangles would be torn'] if torn.any() else [])


def one(i, old=None):
    """(rule, [fault], text) for one person."""
    who = people.Person(i)
    seen = [Seen(who, level) for level in things_fbx.LEVELS]
    truth = [told(who, seen[0])]
    sure = [1.]
    for s in seen[1:]:
        found, share = carried(seen[0], truth[0], s)
        truth.append(found), sure.append(share)
    rule = old or rule_for(list(zip(seen, truth)))
    wrong = [f for level, s, t in zip(things_fbx.LEVELS, seen, truth) for f in faults(rule, f'{i:02d} {who.key} {level}', s, t)]
    counts = ' '.join(f'{int((t > 0).sum()) // 3}/{len(t) // 3}' for t in truth)
    slots = sorted({str(k) for s, t in zip(seen, truth) for k in set(s.slot[t > 0])})
    if tuck := tucks(who, seen[0]):
        if old is None:
            rule['tuck'] = tuck
        elif old.get('tuck') != tuck:
            wrong.append(f'{i:02d} {who.key}: tucks other cloth than things.json')
    return dict(key=who.key, slots=slots, **rule) if old is None else old, wrong, f'{i:02d} {who.key}: triangles that hide / worn {counts}, ' \
        f'{len(rule["charts"])} charts, {len(rule["boxes"])} boxes, votes from {min(sure):.2f}'


def main(arguments):
    check = '--check' in arguments
    ids = [int(a) for a in arguments if a != '--check'] or list(people.IDS)
    rules = json.loads(RULES.read_text(encoding='utf8'))['residents'] if RULES.is_file() else {}
    wrong = []
    with ProcessPoolExecutor(min(4, len(ids))) as pool:
        found = list(pool.map(one, ids, [rules.get(str(i)) if check else None for i in ids]))
    for i, (rule, bad, text) in zip(ids, found):
        rules[str(i)] = rule
        wrong += bad
        print(text, *bad, sep='\n   ' if bad else '', flush=True)
    if not check:
        lines = ',\n'.join(f'  "{i}": {json.dumps(rules[str(i)])}' for i in sorted(map(int, rules)))
        RULES.write_text('{\n "about": "Written by tools/dcc/resident_moves/things_surface.py. Bind pose in Unreal cm, charts are UV1 - UV0.",\n'
                         f' "residents": {{\n{lines}\n }}\n}}\n', encoding='utf8', newline='\n')
    return 1 if wrong else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
