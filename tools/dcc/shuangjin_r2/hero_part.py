"""Find the moulded ropes of hair below Hua Yan's bun on her fused shell. Python 3.12.

    python -B hero_part.py

Her body, neck and hair are one closed mesh. A minimum cut separates the loose hair
from skin and costume: colour votes for each triangle, and the cut prefers the creases
where a rope leaves the neck, the back or the bun. Metal, pearls and everything above
the bun line can never be cut. Writes Saved/ShuangjinR2/hero/hair_part.npz.
"""
import numpy as np
from PIL import Image
from scipy.ndimage import maximum_filter
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import breadth_first_order, connected_components, maximum_flow

import face_chart as fc
import hero_core as hc

BUN = 1.525             # metres. Every ornament of the coiffure lies above. The bun's own crease is near 1.505


def corners(mesh_uv, image, points=((1/3, 1/3, 1/3), (.6, .2, .2), (.2, .6, .2), (.2, .2, .6))):
    """Mean colour of each triangle from a few places on it."""
    out = 0.
    for w in points:
        at = np.einsum('ijk,j->ik', mesh_uv, np.array(w))
        out = out + fc.sample(image, at[:, 0]*hc.SIZE - .5, (1. - at[:, 1])*hc.SIZE - .5)
    return out/len(points)


def sheet(tag):
    with Image.open(hc.PINNED_MAPS / f'T_HuaYan_Body_{tag}.png') as im:
        return np.asarray(im.convert('RGB')).astype('f')


def cut(d):
    v, tri = d['body_v'].astype('d'), d['body_tri'].astype('i8')
    slots = hc.source_slots(d)
    ids = np.flatnonzero(d['body_slot'] == 0)
    tri, uv, slot = tri[ids], d['body_uv'][ids].astype('d'), slots[ids]
    rgb = corners(uv, sheet('D'))
    metal = corners(uv, maximum_filter(sheet('ORM')[..., 2], 5)[..., None])[:, 0] > 60.
    p = v[tri]
    mid = p.mean(1)
    x, y, z = mid.T
    # Rose hair has nearly equal green and blue, skin has much more green.
    gap = (rgb[:, 1] - rgb[:, 2])/rgb.max(1).clip(20.)*230.
    vote = ((14. - gap)/6.).clip(-1., 1.)
    cross = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    area = np.linalg.norm(cross, axis=1)*.5
    normal = cross/np.maximum(2.*area, 1e-15)[:, None]
    # Loose hair hangs behind the ears, and off the body everything is hair.
    never = (z > BUN) | (z < .93) | (y < -.035) | metal | (slot == hc.GOLD) | (slot == hc.FACE)
    never |= (abs(x) > .20) | (z < 1.36) & (y < .0) & (abs(x) < .13)
    body = torso(v, tri, vote, normal, mid)
    clear = y - body
    vote = np.where(clear > .012, np.maximum(vote, .6) + 1., vote)
    vote = np.where((clear < .004) & (z < 1.24), -2., vote)
    # What is left beside the neck lies in the shadow of the hair and has its dark brown.
    dark = (rgb@np.array((.3, .59, .11)) < 92.) & (z > 1.20) & (z < 1.47) & (y > -.034)
    vote = np.where(dark, np.maximum(vote, 1.2), vote)
    vote = np.where((z > 1.36) & (z < 1.47) & (y > .035), np.maximum(vote, 1.5), vote)
    vote -= 2.2*fc.step(1.499, 1.516, z)
    vote[never] = -50.
    edges = np.sort(np.stack((tri, np.roll(tri, -1, 1)), -1).reshape(-1, 2), 1)
    order = np.lexsort(edges.T)
    owner = np.repeat(np.arange(len(tri)), 3)[order]
    same = (edges[order][1:] == edges[order][:-1]).all(1)
    a, b, e = owner[:-1][same], owner[1:][same], edges[order][:-1][same]
    length = np.linalg.norm(v[e[:, 0]] - v[e[:, 1]], axis=1)
    bend = np.degrees(np.arccos((normal[a]*normal[b]).sum(1).clip(-1., 1.)))
    hollow = ((mid[b] - mid[a])*normal[a]).sum(1) > 0
    price = length*1000.*np.where(hollow, np.exp(-bend/14.), 1.)*8.
    unit = 100.
    n = len(tri)
    pay = vote*area*1e6*.9
    s, t = n, n + 1
    rows = np.concatenate((a, b, np.full(n, s), np.arange(n)))
    cols = np.concatenate((b, a, np.arange(n), np.full(n, t)))
    caps = np.concatenate((price, price, np.maximum(pay, 0.), np.maximum(-pay, 0.)))
    graph = coo_matrix(((caps*unit).round().astype('i4'), (rows, cols)), shape=(n + 2, n + 2)).tocsr()
    flow = maximum_flow(graph, s, t)
    left = graph - flow.flow
    left.data[left.data < 0] = 0
    left.eliminate_zeros()
    reach = breadth_first_order(left, s, return_predecessors=False)
    hair = np.zeros(n + 2, bool)
    hair[reach] = True
    hair = hair[:n]
    # Small islands take the side of what surrounds them.
    for side in (True, False):
        mine = hair[a] & hair[b] if side else ~hair[a] & ~hair[b]
        label = connected_components(coo_matrix((np.ones(mine.sum()), (a[mine], b[mine])), shape=(n, n)), directed=False)[1]
        size = np.bincount(label)
        small = (hair == side) & (size[label] < 260)
        hair[small & ~never] = not side
    return ids[hair], ids


def torso(v, tri, vote, normal, mid):
    """Depth of the bare back at every triangle, a smooth surface through what is surely skin."""
    x, y, z = mid.T
    skin = (vote < -.4) & (normal[:, 1] > .25) & (y > -.03) & (y < .085) & (z > .9) & (z < 1.45) & (abs(x) < .17)
    # The deepest skin of each cell belongs to the back and not to a rope.
    basis = lambda x, z: np.stack([(x/.15)**(2*i)*((z - 1.2)/.25)**j for i in range(4) for j in range(7 - i)], 1)
    keep = skin.copy()
    for _ in range(6):
        c = np.linalg.lstsq(basis(x[keep], z[keep]), y[keep], rcond=None)[0]
        fit = basis(x, z)@c
        keep = skin & (abs(y - fit) < .012)
    return np.where((abs(x) < .17) & (z < 1.42), fit, .055)


def main():
    d = hc.dump()
    hair, body = cut(d)
    np.savez(hc.PART, hair=hair)
    z = d['body_v'][d['body_tri'][hair]][..., 2]
    print(f'Hair triangles {len(hair)}, z {z.min():.3f} to {z.max():.3f}')


if __name__ == '__main__':
    main()
