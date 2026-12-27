"""Sort every triangle of the fused body into skin, eye, hair or worn piece, without touching the textures.

The delivered mask map marks metal in blue and calls the lower hair skin, so hair is found by hue instead: it is
mauve (blue close to green) while skin is peach. A minimum cut along concave edges then gives one clean border.
"""
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import breadth_first_order, connected_components, maximum_flow

ROOT = Path(__file__).resolve().parents[4]
WORK = ROOT / 'Saved/HeroTeam/character/work'
MAPS = ROOT / 'Staging/Characters/Shuangjin/HuaYan/Textures'
MAKER = {'weights': 'hair_weights.py and sandal_weights.py', 'shading': 'shading_data.py'}  # the rest comes from read_source.py
WORN, SKIN, EYE, HAIR = range(4)
BARY = np.array([[1, 1, 1], [1.8, .6, .6], [.6, 1.8, .6], [.6, .6, 1.8]]) / 3.


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0., 1.)
    return t * t * (3. - 2. * t)


def load(name):
    if not (WORK / f'{name}.npz').is_file():
        raise SystemExit(f'{name}.npz is missing in {WORK.relative_to(ROOT).as_posix()}. Run {MAKER.get(name, "read_source.py")} first, '
                         'see the order in tools/dcc/hero/character/README.md')
    with np.load(WORK / f'{name}.npz') as data:
        return {key: data[key] for key in data.files}


def sample(path, corners):
    """Mean map value over each triangle."""
    image = np.asarray(Image.open(path)).astype('f4')
    high, wide = image.shape[:2]
    total = 0.
    for bary in BARY:
        uv = np.einsum('tcx,c->tx', corners, bary) % 1.
        total = total + image[np.minimum(((1. - uv[:, 1]) * high).astype(int), high - 1),
                              np.minimum((uv[:, 0] * wide).astype(int), wide - 1)]
    return total / len(BARY)


def weld(v, grid=1e-6):
    _, index = np.unique(np.round(v / grid).astype('i8'), axis=0, return_inverse=True)
    return index.ravel()


def neighbours(tri):
    """Pairs of triangles that share an edge, with the welded ends of the edge."""
    edges = np.sort(np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]), axis=1)
    owner = np.tile(np.arange(len(tri)), 3)
    order = np.lexsort((edges[:, 1], edges[:, 0]))
    edges, owner = edges[order], owner[order]
    same = (edges[1:] == edges[:-1]).all(1)
    return owner[:-1][same], owner[1:][same], edges[:-1][same]


def hair_cut(v, tri, score):
    """Minimum cut. Positive score favours hair, and concave edges are cheap to cut."""
    welded = weld(v)
    a, b, _ = neighbours(welded[tri])
    p = v[tri]
    normal = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    area = np.linalg.norm(normal, axis=1)
    normal /= np.maximum(area, 1e-14)[:, None]
    centre = p.mean(1)
    side = centre[b] - centre[a]
    side /= np.maximum(np.linalg.norm(side, axis=1), 1e-12)[:, None]
    fold = ((normal[a] - normal[b]) * -side).sum(1)  # above zero in a crease
    link = np.where(fold > .15, .25, 1.) * 260.
    n = len(tri)
    unary = np.clip(score, -1., 1.) * 300.
    rows = np.r_[np.full(n, n), np.arange(n), a, b]
    cols = np.r_[np.arange(n), np.full(n, n + 1), b, a]
    caps = np.r_[np.maximum(unary, 0.), np.maximum(-unary, 0.), link, link].astype('i4')
    graph = coo_matrix((caps, (rows, cols)), (n + 2, n + 2)).tocsr()
    flow = maximum_flow(graph, n, n + 1).flow
    left = graph - flow
    left.data = np.maximum(left.data, 0)
    left.eliminate_zeros()
    reach = breadth_first_order(left, n, return_predecessors=False)
    hair = np.zeros(n + 2, bool)
    hair[reach] = True
    return hair[:n]


def drop_islands(v, tri, label, least):
    """Flip fragments smaller than `least` triangles to what surrounds them."""
    a, b, _ = neighbours(weld(v)[tri])
    same = label[a] == label[b]
    n = len(tri)
    _, group = connected_components(coo_matrix((np.ones(same.sum()), (a[same], b[same])), (n, n)), False)
    small = np.bincount(group)[group] < least
    label = label.copy()
    label[small] = ~label[small]
    return label


def classify():
    body = load('BodyClean')
    v, main = body['v'], body['m'] == 0
    corners = body['uv'][body['l']]
    colour = sample(MAPS / 'T_HuaYan_Body_D.png', corners)[main, :3]
    mask = sample(MAPS / 'T_HuaYan_Body_MSK.png', corners)[main] / 255.
    orm = sample(MAPS / 'T_HuaYan_Body_ORM.png', corners)[main] / 255.
    tri = body['t'][main]
    x, y, z = v[tri].mean(1).T
    ratio = colour[:, 2] / np.maximum(colour[:, 1], 1.)
    metal = np.maximum(mask[:, 2], orm[:, 2])
    score = (ratio - .915) / .03
    score = np.where(metal > .25, -1., score)
    score = np.where(mask[:, 0] > .6, np.minimum(score, .55), score)
    # Hair exists only on the head and in the fall behind the shoulders. The pink cloth has the same hue.
    behind = y > np.interp(z, [.98, 1.04, 1.06, 1.15, 1.22, 1.3, 1.38, 1.42],
                           [.055, .055, .062, .062, .060, .045, .0, -.01])
    allowed = (z > 1.42) | ((z > .985) & behind & (np.abs(x) < .20))
    score = np.where(allowed, score, -1.)
    free = (z > .985) & (z < 1.17) & behind & (np.abs(x) < .20)  # low locks hang clear of the back on every side
    score = np.where(free, 1., score)
    hair = drop_islands(v, tri, hair_cut(v, tri, score), 60)
    face = (z > 1.40) & (y < -.06)
    label = np.full(len(tri), WORN)
    label[(mask[:, 0] > .4) & (metal < .3)] = SKIN
    sheltered = (z > 1.2) & (z < 1.45) & (y > -.03) & (metal < .15)  # skin the mask lost in the shade of the hair
    label[sheltered] = SKIN
    label[hair] = HAIR
    label[(mask[:, 1] > .5) & face & ~hair & (np.abs(z - 1.489) < .013)] = EYE
    full = np.full(len(main), -1)
    full[main] = label
    WORK.mkdir(parents=True, exist_ok=True)
    np.savez(WORK / 'regions.npz', label=full, hue=ratio, metal=metal, skin=mask[:, 0])
    return body, full


def write_loose_hair():
    """Which vertices are loose hair, judged from the approved source alone: every face around them is hair. For costume_proof.py."""
    import hashlib
    import json

    from proof_rules import pack
    body, label = classify()
    strands = load('HuaYan_Lashes')
    tri = body['t']
    hair, rest = np.zeros(len(body['v']), bool), np.zeros(len(body['v']), bool)
    hair[np.unique(tri[(body['m'] == 2) | (label == HAIR)])] = True
    rest[np.unique(tri[(body['m'] != 2) & (label != HAIR)])] = True
    welded = weld(strands['v'])
    links = welded[strands['t']]
    n = links.max() + 1
    ends = np.concatenate([links[:, [0, 1]], links[:, [1, 2]]])
    group = connected_components(coo_matrix((np.ones(len(ends)), (ends[:, 0], ends[:, 1])), (n, n)), False)[1][welded]
    fine = np.zeros(len(welded), bool)
    for part in np.unique(group):  # the fine hairs beside the jaw, never the lashes
        mine = group == part
        fine[mine] = strands['v'][mine, 2].min() < 1.42 and abs(strands['v'][mine, 0].mean()) > .07
    source = ROOT / 'ArtSource/Characters/Shuangjin/HuaYan/SK_HuaYan_Shuangjin.blend'
    data = dict(schemaVersion=1, sourceSha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                rule='every face around the vertex is hair by hue in the approved colour map, cut along creases',
                runs='first and last vertex of each run', BodyClean=pack(hair & ~rest), HuaYan_Lashes=pack(fine))
    (ROOT / 'ArtSource/Characters/HuaYanHero/loose_hair.json').write_text(json.dumps(data) + '\n', encoding='utf8')
    return int((hair & ~rest).sum()), int(fine.sum())


if __name__ == '__main__':
    print('HERO loose hair', write_loose_hair())
