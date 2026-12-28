"""Compare the head of each delivered GLB with the pinned first pass. No Blender, no working caches.

    python -B tools/dcc/shuangjin_r2/check_head.py                     every GLB in Staging, writes head.json
    python -B tools/dcc/shuangjin_r2/check_head.py --ids 02 10         some people, the other rows stay while their GLB does
    python -B tools/dcc/shuangjin_r2/check_head.py --folder DIR --out FILE.json      GLB files somewhere else

Python 3.12 with NumPy, SciPy and Pillow. The exit code is 1 on any fault. A later step can crush, cut or lose a part of
the face while every other check passes. This one measures GLB against GLB, in the bind pose, in millimetres.

What counts: every body point on the face slot, and every body point that follows the head joint by at least one half.

missing  a point of the first pass has no delivered skin near it, such as a lost or crushed jaw or nose
added    a delivered point stands away from the skin of the first pass
moved    the same point of the paint has another place. Face cuts and adds points but keeps the old ones
joint    the head joint has another rest position
edges    a hole in the skin around lids and lips, too small for the distances above. Face leaves three open rims there on
         purpose, one behind each pair of lids and one behind the lips, each with a known number of edges

The areas that may change come from the settings of their owners, so nobody draws them here:
lids, lips   around the lines on the face chart that Face cuts
mended       the spots under "mend" in cast/<NN>/face.json
hair         the forms in cast/<NN>/hair.json. They are compared with the form that hair_groom.py makes of the first
             pass, so a jaw under a beard is checked as well
throat       face slot that follows the neck. It has the limit of the skin, but new clothes may press or cut it where they
             lie over it
declared     anything else, in cast/<NN>/head.json, a list of balls. The report repeats the reason and the limit:
             [{"area": "left lids", "why": "...", "limit_mm": 8, "centre": [31, 24, 38], "radius_mm": 22}]
             Millimetres, X to the person's left, Y back, Z up. The centre counts from the tip of the nose, as in
             hair.json, or from the floor between the feet, as Blender shows it. Its height tells which
             A row that holds no point of the head allows nothing. The run names it, in case its centre is wrong
             The older form {"changed": [{"name", "reason", "limit", "take": outlines of hair.json}]} is read as well
Hua Yan has no face chart. Everything that changes on her head has to be declared, lids and lips too. Without the chart
nobody knows where her eye opens, so inside a declared ball her eyeball may stand in for a lid, and holes are not looked for.
The first pass painted each eye on the back wall of a slot behind the lids. A real eyeball fills that slot now, so its
walls do not count as missing. Such a point lies inside the delivered eyeball, and in the first pass it lay where Face
opens the eye or hidden behind the lids. The visible skin of the lids always counts, whatever the eyeball does, and an
eyeball never passes for it.
A fault of missing points also says how many of them lie behind the new surface, seen from outside. Those are an old
fold that a new eye or lid now covers. The others are skin that was lost or pushed in. The limit is the same for both.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_r2  # noqa: E402
import check_gltf  # noqa: E402
import core  # noqa: E402
import face_chart as fc  # noqa: E402
import face_eyes  # noqa: E402
import face_mesh  # noqa: E402
import face_mouth  # noqa: E402
import hair_groom  # noqa: E402

first = core.first_pass('hair_check')           # its exact distance to a surface, signed, in mm
# Millimetres. Skin: refining a face lifts new points by at most .12 of an edge. The other areas change on purpose.
LIMIT = {'skin': 2., 'throat': 2., 'lids': 6., 'lips': 5., 'mended': 6., 'hair': 4.}
ADDED = {'lids': 8.}                            # where a delivered point may stand further away: new lids stand in front
MOVED = .5                                      # the same point of the paint, on skin
JOINT = .25                                     # rest position of the head joint
KEPT = 50.                                      # percent of the skin points that must still be found on the map
CLOTH = 15.                                     # a throat point this near to a new garment lies under it
MARGIN = 4.                                     # chart units around the rings of a cut, where the old skin is stitched


def read(path, key):
    """The body, the other parts and the head joint of a GLB. Blender's axes, metres, V up."""
    doc, buf = check_gltf.load(path)
    report = check_gltf.Report()
    get = lambda index: check_gltf.accessor(doc, buf, index, report)
    names = [doc['nodes'][k]['name'] for k in doc['skins'][0]['joints']]
    head = names.index('head')
    own = {key, key + '_Face', key + '_Body'}
    named = any(m['name'].endswith('_Body') for m in doc['meshes'])
    body, rest = [], {}
    for mesh in doc['meshes']:
        for prim in mesh['primitives']:
            family = doc['materials'][prim['material']]['name'].split('_', 2)[2]
            q = get(prim['attributes']['POSITION']).astype('d')
            q, tri = np.stack((q[:, 0], -q[:, 2], q[:, 1]), 1), get(prim['indices']).reshape(-1, 3).astype('i8')
            if family in own and (mesh['name'].endswith('_Body') or not named):
                uv = get(prim['attributes']['TEXCOORD_0']).astype('d')
                share = (get(prim['attributes']['JOINTS_0']) == head) * get(prim['attributes']['WEIGHTS_0'])
                body.append((q, tri, np.stack((uv[:, 0], 1. - uv[:, 1]), 1), family.endswith('_Face'), share.sum(axis=1)))
            else:
                rest.setdefault(mesh['name'].rsplit('_', 1)[-1], []).append(q[tri])
    if report.errors or not body:
        raise ValueError('; '.join(report.errors[:3]) or 'no body mesh')
    base = np.cumsum([0] + [len(b[0]) for b in body])
    v, at, same = np.unique(np.vstack([b[0] for b in body]), axis=0, return_index=True, return_inverse=True)
    same = same.ravel()
    corner = np.vstack([b[1] + n for b, n in zip(body, base)])
    bind = get(doc['skins'][0]['inverseBindMatrices'])[head].reshape(4, 4).T.astype('d')
    joint = np.linalg.inv(bind)[:3, 3]
    return SimpleNamespace(v=v, tri=same[corner], uv=np.vstack([b[2] for b in body])[corner],
                           face=np.concatenate([np.full(len(b[1]), b[3]) for b in body]),
                           share=np.concatenate([b[4] for b in body])[at], joint=np.array((joint[0], -joint[2], joint[1])),
                           rest={k: np.vstack(q) for k, q in rest.items()})


def chart(p, body):
    """The face chart of a person. The nose is the origin of every coordinate."""
    if p.i in fc.LANDMARKS:
        return fc.Head(p, body.v, body.tri, body.uv, body.face, fc.origin(p, body.v))
    skull = body.v[body.share > .9]
    middle = skull[abs(skull[:, 0] - np.median(skull[:, 0])) < .02]
    tall = SimpleNamespace(i=p.i, height=float(np.ptp(body.v[:, 2])))
    return fc.Head(tall, body.v, body.tri, body.uv, body.face, middle[middle[:, 1].argmin()])


def groomed(p, head):
    """Where Hair moves the sculpted hair of the first pass: new points in metres, and which points belong to it."""
    spec = p.i in fc.LANDMARKS and core.settings(p.i, 'hair')      # Hua Yan's hair has another form and is declared
    if not spec:
        return head.v.copy(), np.zeros(len(head.v), bool)
    mesh = dict(v=(head.v - head.nose) * 1000., tri=head.tri, uv=head.uv, slot=head.face.astype('b'), nose=head.nose, height=p.height)
    loader, hair_groom.hair_mesh = hair_groom.hair_mesh, SimpleNamespace(load=lambda i: mesh)      # not Blender's cache
    try:
        groom = object.__new__(hair_groom.Groom)
        groom.spec, groom.body = spec, hair_groom.Body(p.i)
        groom.regions()
        groom.forms()
    finally:
        hair_groom.hair_mesh = loader
    moved = groom.any | (np.linalg.norm(groom.new - groom.body.v, axis=1) > 2e-3)
    # hair.py also takes along the points of the finer mesh that lie on the triangles around a moved one.
    near = groom.body.rings(moved, 2)
    near |= cKDTree(groom.body.v[near]).query(groom.body.v, distance_upper_bound=2.5)[0] < 2.5
    return groom.new * .001 + head.nose, near


def areas(p, head, q, hair):
    """The area of each point, given on the chart. Later ones win. Also the same areas without the declared rows,
    and those rows."""
    face, out = core.settings(p.i, 'face'), np.full(len(q), 'skin', 'U40')
    out[hair] = 'hair'
    flat, front = q[:, :2], q[:, 2] < 150.
    around = lambda loop, reach: front & (face_mesh.inside(loop, flat) | (face_mesh.distance(loop, flat) < reach + MARGIN))
    if p.i in fc.LANDMARKS:
        for spot in face.get('mend', ()):
            seen = fc.turned(q, spot.get('turn', 0.))
            x, y, radius = spot['at']
            if 'seal' in spot:
                # A tunnel is selected in three dimensions. A disc projected
                # onto the frontmost skin would test the cheek in front of it.
                distance = np.linalg.norm(seen - (x, y, spot['seal']), axis=1)
                out[distance < radius + MARGIN] = 'mended'
                continue
            near = np.linalg.norm(seen[:, :2] - (x, y), axis=1) < radius + MARGIN
            if near.any():
                out[near & (seen[:, 2] < seen[near, 2].min() + spot.get('depth', 2. * radius) + MARGIN)] = 'mended'
        out[around(face_mouth.line(p.i, face), max(face_mouth.UPPER_ROWS[-1], face_mouth.LOWER_ROWS[-1]))] = 'lips'
        for eye in face_eyes.measure(p.i, face):
            out[around(face_eyes.rim(eye), float(face_eyes.rows(eye).max()))] = 'lids'
    plain = out.copy()
    changes, mm = declared(p, head.nose), (head.to_world(q) - head.nose) * 1000.
    for row in changes:
        ball = hair_groom.pick(mm, row['take'])
        out[ball], row['points'] = row['name'], int(ball.sum())
    return out, plain, changes


def declared(p, nose):
    """The changes in cast/<NN>/head.json as name, reason, limit and outlines from the tip of the nose, in mm."""
    data, out = core.settings(p.i, 'head'), []
    for row in data if isinstance(data, list) else data.get('changed', []):
        name, reason, limit = (row.get(a) or row.get(b) for a, b in (('area', 'name'), ('why', 'reason'), ('limit_mm', 'limit')))
        if not (name and reason and limit):
            raise ValueError(f'cast/{p.i:02d}/head.json: "{name}" needs an area, a reason (why) and a limit (limit_mm)')
        take = row.get('take')
        if not take:
            centre = np.array(row['centre'], 'd')
            if centre[2] > 500.:                        # no head reaches 500 mm above its nose, and no nose is that low
                centre -= nose * 1000.
            take = [{'ball': [*centre, float(row['radius_mm'])]}]
        # A name of its own for each row, so that a declared "skin" never lifts the limit of all skin.
        taken, base, k = {*LIMIT, *(r['name'] for r in out)}, name[:30], 2
        name = base if base not in taken else base + ', declared'
        while name in taken:
            name, k = f'{base}, declared {k}', k + 1
        out.append(dict(name=name, reason=reason, limit=float(limit), take=take))
    return out


def opening(p, q):
    """Which chart points lie where Face opens the eye: between the outer edges of the new lids."""
    out = np.zeros(len(q), bool)
    for eye in face_eyes.measure(p.i, core.settings(p.i, 'face')) if p.i in fc.LANDMARKS else ():
        line = face_eyes.rim(eye)
        edge = line + face_eyes.rows(eye)[face_eyes.LIP][:, None] * face_eyes.outward(line)
        out |= (q[:, 2] < 150.) & face_mesh.inside(edge, q[:, :2])
    return out


def eyes_and_mouth(i):
    """Height of the eyes and the mouth and the middle of the face on the chart. For Hua Yan the usual ones."""
    rows = [i] if i in fc.LANDMARKS else sorted(fc.LANDMARKS)
    eyes = np.median([np.mean(fc.LANDMARKS[k][:2], axis=0) for k in rows], axis=0)
    return np.mean(eyes[[1, 3]]), np.median([np.mean(fc.LIPS[k][2]) for k in rows]), np.mean(eyes[[0, 2]])


def place(i, q):
    """Plain words for a point on the chart."""
    top, low, middle = eyes_and_mouth(i)
    size = low - top
    side, down, back = (q[0] - middle) / size, (q[1] - top) / size, q[2] / size
    mark = 'left ' if side > 0. else 'right '           # the person's own sides
    side = abs(side)
    if down < -1.5 or down < -.9 and .9 < back <= 2.1:
        return 'crown or headwear'
    if back > 2.1:
        return 'back of the crown' if down < -.9 else 'nape' if down > .6 else 'back of the head'
    if down > 1.95:
        return 'throat'
    if down < -.2:
        return 'forehead' if side < .75 else mark + 'temple'
    if side > .85 and back > .9:
        return mark + ('temple' if down < 0. else 'ear' if down < .8 else 'jaw')
    if down < .25:
        return 'bridge of the nose' if side < .2 else mark + 'eye'
    if down < .8:
        return 'nose' if side < .35 else mark + 'cheek'
    if down < 1.2:
        return 'mouth' if side < .5 else mark + ('cheek' if side < .8 else 'jaw')
    return 'chin' if side < .45 else mark + 'jaw'


def samples(v, tri, use):
    """Corners and middles of the triangles in use. Which triangle each middle came from does not matter."""
    ids = np.unique(tri[use])
    return np.vstack((v[ids], v[tri[use]].mean(axis=1))), ids


def distance(points, faces):
    """Signed millimetres to the triangles near the points. Positive is outside."""
    if not len(points):
        return np.zeros(0)
    low, high = points.min(axis=0) - .06, points.max(axis=0) + .06
    near = ((faces.max(axis=1) > low) & (faces.min(axis=1) < high)).all(axis=1)
    return first.proximity(points, faces[near]) if near.any() else np.full(len(points), 999.)


def hidden(points, faces, middle):
    """Whether a triangle lies over each point, seen from outside the head. `middle` is one point or one for each."""
    middle = np.broadcast_to(middle, points.shape)
    a, u, w = faces[:, 0], faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0]
    out = np.zeros(len(points), bool)
    for k, point in enumerate(points):
        ray = point - middle[k]
        h = np.cross(ray, w)
        size = (u * h).sum(axis=1)
        size = np.where(abs(size) < 1e-15, np.inf, size)
        s = point - a
        side = np.cross(s, u)
        x, y, far = (s * h).sum(axis=1) / size, (side @ ray) / size, (side * w).sum(axis=1) / size
        out[k] = ((x >= 0.) & (y >= 0.) & (x + y <= 1.) & (far * np.linalg.norm(ray) > 1e-4)).any()
    return out


def open_rims(tri):
    """The free edges of a mesh, grouped where they touch. Each group is a list of pairs of points."""
    edges = np.sort(np.stack((tri, np.roll(tri, -1, axis=1)), axis=-1).reshape(-1, 2), axis=1)
    edges, count = np.unique(edges[edges[:, 0] != edges[:, 1]], axis=0, return_counts=True)
    edges = edges[count == 1]
    ends, at = np.unique(edges, return_inverse=True)
    if not len(ends):
        return []
    at = at.reshape(-1, 2)
    label = connected_components(coo_matrix((np.ones(len(at)), at.T), (len(ends), len(ends))), directed=False)[1][at[:, 0]]
    return [edges[label == k] for k in range(label.max() + 1)]


def holes(p, body, near):
    """Open rims that touch the lids or lips and are not the ones that Face leaves there. `near` marks the points."""
    meant = [face_eyes.COUNT, face_eyes.COUNT, face_mouth.COUNT] if p.i in fc.LANDMARKS else []
    out = []
    for rim in open_rims(body.tri):
        if not near[rim].any():
            continue
        if len(rim) in meant:
            meant.remove(len(rim))
        else:
            out.append(rim)
    return out


def solid(v, tri):
    """Triangles with an area. Locks that Hair removes shrink to a point."""
    a, b, c = v[tri].transpose(1, 0, 2)
    return np.linalg.norm(np.cross(b - a, c - a), axis=1) > 1e-10


def compare(p, old, new):
    """All differences of one head: rows of kind, area, place and size, and what else the report holds."""
    head = chart(p, old)
    target, hair = groomed(p, head)
    belongs = lambda body: (body.face | (body.share[body.tri] >= .5).any(axis=1))
    use = belongs(old) & solid(target, old.tri)
    at, ids = samples(head.v, old.tri, use)             # areas are read where the first pass has the point
    want = samples(target, old.tri, use)[0]
    q = head.to_chart(at)
    share = np.concatenate((old.share[ids], old.share[old.tri[use]].mean(axis=1)))
    corner = np.concatenate((hair[ids], hair[old.tri[use]].any(axis=1)))
    area, plain, changes = areas(p, head, q, corner)
    area[(area == 'skin') & (share < .5)] = 'throat'
    limit = {**LIMIT, **{row['name']: row['limit'] for row in changes}}
    skin = new.v[new.tri]
    parts = [skin] + [new.rest[k] for k in ('Eyes', 'Mouth') if k in new.rest]
    gone = np.abs(distance(want, skin))
    renewed = ['lids', 'lips', *(row['name'] for row in changes)]
    opened = np.isin(area, renewed)                     # an eye or teeth stand where the first pass had painted skin
    lids, filled = np.flatnonzero(plain == 'lids'), np.zeros(len(at), bool)
    if len(lids):
        spot = want[lids]
        ahead = lambda q: q[((q.max(axis=1) >= spot.min(axis=0)) & (q.min(axis=1) <= spot.max(axis=0)))[:, [0, 2]].all(axis=1)]
        behind = lambda q: hidden(spot, ahead(q), spot + (0., 1., 0.))      # seen from the front, along Y
        slot = opening(p, q[lids]) | behind(target[old.tri])
        # An eye stands in for the walls of the slot and for a hollow behind the new lids, never for lids that one can see.
        opened[lids] = slot | behind(skin)
        if 'Eyes' in new.rest:
            filled[lids] = slot & (distance(spot, new.rest['Eyes']) < 0.)
    gone[opened] = np.minimum(gone[opened], np.abs(distance(want[opened], np.vstack(parts))))
    under = area == 'throat'
    cloth = [q for k, part in new.rest.items() if k in ('Garments', 'Equipment') for q in part]
    covered = np.zeros(len(at), bool)
    if cloth and under.any():
        covered[under] = cKDTree(np.concatenate(cloth)).query(at[under])[0] * 1000. < CLOTH
    # Delivered points against the first pass. The hidden side of lids and lips is new and may lie as deep as it wants.
    mine = np.unique(new.tri[belongs(new)])
    extra = distance(new.v[mine], target[old.tri[solid(target, old.tri)]])
    near = cKDTree(want).query(new.v[mine])[1]
    zone = area[near]
    inner = np.isin(zone, renewed) & (extra < 0.)
    extra = np.where(inner | covered[near], 0., np.abs(extra))
    beside = np.zeros(len(new.v), bool)
    beside[mine] = np.isin(plain[near], ('lids', 'lips'))
    torn = [dict(edges=len(rim), place=place(p.i, head.to_chart(new.v[rim].mean(axis=(0, 1)))),
                 at_mm=np.round((new.v[rim].mean(axis=(0, 1)) - head.nose) * 1000.).astype(int).tolist())
            for rim in holes(p, new, beside)]
    # The same place on the map. Many corners can share it, so look at more than the first few.
    split = old.face.any()                              # Hua Yan has one map for face and body
    paint = lambda body, pick: np.column_stack((body.uv[pick].reshape(-1, 2), 9. * split * np.repeat(body.face[pick], 3)))
    count = len(ids)
    still = np.zeros(len(old.v), bool)
    still[ids] = (area[:count] == 'skin')
    gap, match = cKDTree(paint(new, slice(None))).query(paint(old, use), k=16, distance_upper_bound=2e-5)
    corners, twins = old.tri[use].ravel(), np.append(new.tri.ravel(), 0)
    step = np.linalg.norm(new.v[twins[np.minimum(match, len(twins) - 1)]] - old.v[corners][:, None], axis=2) * 1000.
    step = np.where(np.isfinite(gap), step, np.inf).min(axis=1)
    pick = still[corners]
    found = pick & np.isfinite(step)
    kept = 100. * found.sum() / max(pick.sum(), 1)
    top = np.fromiter((limit[a] for a in area), float, len(area))
    counts = ~covered & ~filled
    over, behind = (gone > top) & counts, {}
    for name in np.unique(area[over]):                  # the worst ones are enough to tell the two causes apart
        worst = np.flatnonzero(over & (area == name))
        worst = worst[np.argsort(-gone[worst])][:200]
        behind[str(name)] = len(worst), int(hidden(want[worst], np.vstack(parts), np.median(want, axis=0)).sum())
    rows = [('missing', area[counts], gone[counts], q[counts]),
            ('added', zone, extra, head.to_chart(new.v[mine])),
            ('moved', np.full(found.sum(), 'skin'), step[found], head.to_chart(old.v[corners[found]]))]
    extra = dict(points=len(at), covered_throat_points=int(covered.sum()), points_inside_the_eyes=int(filled.sum()),
                 same_paint_percent=round(kept, 1), holes=torn,
                 head_joint_mm=round(float(np.linalg.norm(new.joint - old.joint)) * 1000., 3))
    return rows, limit, changes, behind, extra, head


def summary(p, rows, limit, changes, behind, extra, head):
    """The entry of one person in head.json, without its hashes."""
    found, faults = {}, []
    for kind, area, size, q in rows:
        for name in np.unique(area):
            here = np.flatnonzero(area == name)
            k = here[size[here].argmax()]
            most = MOVED if kind == 'moved' else ADDED.get(name, limit[name]) if kind == 'added' else limit[name]
            row = dict(mm=round(float(size[k]), 2), limit_mm=most, over=int((size[here] > most).sum()), points=len(here),
                       place=place(p.i, q[k]), at_mm=np.round((head.to_world(q[k]) - head.nose) * 1000.).astype(int).tolist())
            text = ''
            if kind == 'missing' and row['over']:
                seen, row['behind_new_surface'] = behind[str(name)]
                text = f'. Behind the new surface: {row["behind_new_surface"]} of ' + ('them' if seen == row['over'] else f'the worst {seen}')
            found.setdefault(str(name), {})[kind] = row
            if size[k] > most:
                faults.append((size[k] / most, f'{name}: {row["mm"]} mm {kind}, limit {most:g} mm, {row["place"]} at {row["at_mm"]}, '
                               f'{row["over"]} of {len(here)} points over it{text}'))
    if extra['same_paint_percent'] < KEPT:
        faults.append((1., f'only {extra["same_paint_percent"]}% of the skin points are on the map where the first pass had them'))
    for hole in extra['holes']:
        faults.append((10., f'a hole in the skin with {hole["edges"]} open edges, {hole["place"]} at {hole["at_mm"]}'))
    if extra['head_joint_mm'] > JOINT:
        faults.append((1., f'the head joint rests {extra["head_joint_mm"]} mm from its place, limit {JOINT} mm'))
    ranked = [(r['mm'] / r['limit_mm'], dict(kind=kind, area=name, **{k: r[k] for k in ('mm', 'limit_mm', 'place', 'at_mm')}))
              for name, kinds in found.items() for kind, r in kinds.items()]
    return dict(largest=max(ranked, key=lambda r: r[0])[1], **extra, areas=found,
                declared=[{k: row[k] for k in ('name', 'reason', 'limit', 'points')} for row in changes],
                faults=[text for _, text in sorted(faults, key=lambda f: -f[0])])


def attempt(job):
    """One person. Whatever goes wrong here is a fault of this person. It never ends the run and never passes."""
    p, path = job
    try:
        old, new = audit_r2.first_glb(p), path
        for f in (old, new):
            if f.read_bytes()[:7] == b'version':
                raise ValueError(f'{f.name} is an LFS pointer, not the file')
        found = summary(p, *compare(p, read(old, p.key), read(new, p.key)))
        return dict(asset=path.stem, sha256=audit_r2.digest(new), first_pass_sha256=audit_r2.digest(old), **found)
    except Exception as error:
        return f'{type(error).__name__}: {error}'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--ids', type=int, nargs='+', help='Numbers of the people. Without it, every GLB in the folder')
    ap.add_argument('--folder', type=Path, default=core.STAGE / 'GLB')
    ap.add_argument('--out', type=Path, default=core.ART / 'head.json')
    ap.add_argument('--workers', type=int, default=3)
    args = ap.parse_args()
    everybody = [(p, args.folder / f'{core.stem(p)}.glb') for p in (*core.PEOPLE, audit_r2.HERO)]
    jobs = [(p, f) for p, f in everybody if (p.i in args.ids if args.ids else f.is_file())]
    if not jobs:
        sys.exit(f'No SK_SJ2_*.glb in {args.folder.as_posix()}')
    limits = dict(limits_mm=dict(LIMIT, moved=MOVED, joint=JOINT), limits_added_mm=ADDED)
    rows, bad = {}, False
    if args.out.is_file():
        old = json.loads(args.out.read_text(encoding='utf-8'))
        # Rows that were measured against other limits do not stay.
        old = {r['asset']: r for r in old['residents']} if all(old.get(k) == v for k, v in limits.items()) else {}
        rows = {f.stem: old[f.stem] for job in everybody if job not in jobs and (f := job[1]).stem in old
                and f.is_file() and audit_r2.digest(f) == old[f.stem]['sha256']}
    with ProcessPoolExecutor(min(args.workers, len(jobs))) as pool:
        for (p, path), row in zip(jobs, pool.map(attempt, jobs)):
            if isinstance(row, str):
                print(f'FAIL  {path.stem}: {row}', flush=True)
                bad = True
                continue
            rows[path.stem], big = row, row['largest']
            bad |= bool(row['faults'])
            print(f'{"FAIL" if row["faults"] else "ok  "}  {path.stem}: largest difference {big["mm"]} mm {big["kind"]} of {big["limit_mm"]:g} allowed, '
                  f'{big["area"]}, {big["place"]} at {big["at_mm"]}', flush=True)
            for text in row['faults']:
                print(f'      {text}')
            idle = [f'"{r["name"]}"' for r in row['declared'] if not r['points']]
            if idle:
                print(f'      note: cast/{p.i:02d}/head.json, no point of the head lies in {", ".join(idle)}')
    report = dict(space='GLB bind pose, millimetres from the tip of the nose: X to the person\'s left, Y back, Z up', **limits,
                  residents=[rows[k] for k in sorted(rows)])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=1) + '\n', encoding='utf-8', newline='\n')
    sys.exit(bad)


if __name__ == '__main__':
    main()
