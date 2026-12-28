"""Measure delivered people against the character model standard and write one report each.

    python -B slot.py blender check.py -- --ids 10 19 24 [--only native glb fbx levels clips] [--loose]

Opens the packed .blend, the GLB, the FBX and both levels as a separate reader would. Reports go to
ArtSource/Characters/ShuangjinR2/checks/<stem>.json. A batch that completes the cast also writes validation.json and
retarget.json. The exit code is 1 when a person fails, unless --loose is set.

Every limit in a report says where it comes from. "standard" is docs/character-model-standard.md. "team" is a limit
this team set for itself, because the standard asks for the thing but names no number: what folds over or passes
through a layer, torn seams, grips, cuts in view, the clips and the posed detail levels.

The standard's share of stretched body surface is measured over body and clothes together, since both were one surface
in the first pass. Reports also give the share with the equipment.

Costume cuts away skin that clothes cover. Those open edges are intended. `open_edges` lists them for each person with
the other open surfaces, and `open_body_edge` proves that nobody sees into one.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_gltf  # noqa: E402
import check_names  # noqa: E402
import check_seen  # noqa: E402
import core  # noqa: E402
import deliver  # noqa: E402
import pose_hand as hands  # noqa: E402
import rig as weighting  # noqa: E402
import rig_arms  # noqa: E402
import rig_gear  # noqa: E402
import rig_loose  # noqa: E402
import rig_retarget  # noqa: E402
import rig_skin as skins  # noqa: E402
import rig_weights as weights  # noqa: E402
from pose_rig import SIDES, Rig  # noqa: E402

SOLE, SEAM, OPPOSITE, STEP = .1, 180., .02, 2.        # mm, mm of torn seam, share of weight, mm a walking foot may sink
STRETCH = {'stride_l': .7, 'stride_r': .7}             # percent of the surface, .2 for every other pose
FOLDED, THROUGH = {'stride_l': 2.5, 'stride_r': 2.5, 'crouch': 2.5}, {'stride_l': 2.5, 'stride_r': 2.5, 'crouch': 2.5}
HEM = .25                                                 # metres: a shorter open rim in cloth is a hole and no hem
VIEWS = 3                                              # of the 45 directions that must see a cut edge. Fewer is a look down a sleeve
ARM, NOTE, WALKING = 20., 13., 25.                     # mm that an arm may press into the clothes of the trunk in the stance, from where it gets a note, and in the walk
HEIGHT, KNOT = 5., 12.                                 # mm of standing height, and when only the hair knot is the reason
TURNED, SPOT = 1., 5.                                  # degrees that a shading normal may turn on the way into a file, and from where one sees a single spot
TURNED_AREA, SPOT_CM2 = .2, .03                        # percent of a part's surface that may be turned, and cm2 of the largest spot
OPEN_MORE = 10.                                        # percent of the eyeball that a level may show more than the full figure
LIDS, SHUT = 1., 5.                                    # mm2 that a level may add, and the most it may show, of an eyeball that may stay in sight in a blink. An open eye of 24 shows 118 to 176
APART = 6.                                             # mm that two touching pieces of gear may move against each other
GAP = .12                                              # m behind a cut edge that still count as filled
TOUCH, SINK = .8, 3.                                   # mm from a digit to its prop, mm a digit may press in
MOVED = 'rest', 'stance', 'stride_l', 'stride_r', 'crouch'     # poses in which a detail level must keep the outline
CUT = 25.                                              # mm of cut body edge that may show
OPEN = {'Body': 'skin that clothes cover is cut away', 'Garments': 'frays and single sheets of cloth, and trouser legs that end unseen under a skirt',
        'Equipment': 'straw, paper, cords and vessels', 'Hair': 'hair cards', 'Lashes': 'lash cards', 'Eyes': 'eyeball and tear line behind the lids',
        'Mouth': 'inner mouth behind the lips'}
OUTLINE = {1: 3., 2: 7.2}                              # mm the outline of a level may move in a pose: one pixel of the game's lens at 5 and at 12 m
SECTIONS = ('native', 'glb', 'fbx', 'levels', 'clips')


class Sheet:
    """Values with their limits. Anything past a limit is a fault with a name."""

    def __init__(self):
        self.faults, self.rows = [], {}

    def most(self, name, value, limit, ours=False):
        """`ours` marks a limit that the standard does not name."""
        self.rows[name] = {'value': value, 'limit': limit, 'ok': bool(value <= limit), 'from': 'team' if ours else 'standard'}
        if not value <= limit:
            self.faults.append(f'{name} {value} > {limit}')

    def true(self, name, ok, detail=''):
        self.rows[name] = {'ok': bool(ok), **({'detail': detail} if detail else {})}
        if not ok:
            self.faults.append(f'{name} {detail}'.strip())


# ------------------------------------------------------------------ the native file

def skeleton(arm):
    """Names, parents and leaves. Returns what is wrong, and the helper bones."""
    shared = core.first_pass('frames').reference()
    wrong, helpers = [], []
    for bone in arm.data.bones:
        parent = bone.parent.name if bone.parent else None
        if bone.name in shared:
            if shared[bone.name][0] != parent:
                wrong.append(f'{bone.name} hangs from {parent}')
        elif bone.name.startswith('aux_'):
            helpers.append(bone.name)
        else:
            wrong.append(f'{bone.name} is not a shared joint')
    wrong += [f'{n} is missing' for n in shared if n not in arm.data.bones]
    return wrong, helpers


def influences(obj):
    """Fewest and most joints on a vertex, and the largest error of their sum."""
    counts, sums = [], []
    for v in obj.data.vertices:
        w = [g.weight for g in v.groups if g.weight > 1e-6]
        counts.append(len(w))
        sums.append(sum(w))
    return min(counts), max(counts), float(np.abs(np.array(sums) - 1.).max())


def shape(obj):
    """Triangles without area, edges with more than two faces, open edges, and UV triangles without area."""
    v, tri = core.vertices(obj), skins.triangles(obj)
    a, b, c = v[tri].transpose(1, 0, 2)
    area = .5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    used = np.empty(len(obj.data.loops), 'i')
    obj.data.loops.foreach_get('edge_index', used)
    count = np.bincount(used, minlength=len(obj.data.edges))
    corners = np.empty(3 * len(tri), 'i')
    obj.data.loop_triangles.foreach_get('loops', corners)
    flat = {}
    for layer in obj.data.uv_layers:
        uv = np.empty(2 * len(obj.data.loops), 'f')
        layer.uv.foreach_get('vector', uv)
        p, q, r = uv.reshape(-1, 2)[corners.reshape(-1, 3)].astype('d').transpose(1, 0, 2)
        size = abs((q - p)[:, 0] * (r - p)[:, 1] - (q - p)[:, 1] * (r - p)[:, 0])
        flat[layer.name] = int((size < 1e-13).sum()) if np.isfinite(uv).all() else -1
    ends = np.empty(2 * len(obj.data.edges), 'i')
    obj.data.edges.foreach_get('vertices', ends)
    crowded = ends.reshape(-1, 2)[count > 2]
    return {'vertices': len(v), 'triangles': len(tri), 'without_area': int((area <= 1e-14).sum()),
            'edges_over_two_faces': int((count > 2).sum()),
            'their_box': [np.round(f(v[crowded], axis=(0, 1)), 3).tolist() for f in (np.min, np.max)] if len(crowded) else [],
            'open_edges': int((count == 1).sum()),
            'open_mm': round(1000. * float(np.linalg.norm(np.subtract(*v[ends.reshape(-1, 2)[count == 1]].transpose(1, 0, 2)), axis=1).sum())),
            'flat_uv': flat}


def inside_out(obj):
    """Closed pieces whose faces look inward, as (count, a place on the largest). Unreal draws those black or not at all."""
    v, tri = core.vertices(obj), skins.triangles(obj)
    if not len(tri):
        return 0, []
    island, volume, bad = skins.inward(v, tri)
    wrong = np.flatnonzero(bad)
    at = v[tri[island == wrong[np.argmin(volume[wrong])]]].mean(axis=(0, 1)) if len(wrong) else None
    return len(wrong), [] if at is None else np.round(at, 3).tolist()


def woven(ctx, body):
    """For each triangle of the body part whether it is cloth there: CLS holds the four weaves, bare skin has none of them."""
    mesh = body.obj.data
    mesh.calc_loop_triangles()
    n = len(mesh.loop_triangles)
    loops, slot, uv = np.empty(3 * n, 'i'), np.empty(n, 'i'), np.empty(2 * len(mesh.loops), 'f')
    mesh.loop_triangles.foreach_get('loops', loops)
    mesh.loop_triangles.foreach_get('material_index', slot)
    mesh.uv_layers['UVMap'].uv.foreach_get('vector', uv)
    picture = bpy.data.images.load(str(core.map_path(ctx.p, 'CLS')), check_existing=False)
    wide, high = picture.size
    look = np.empty(4 * wide * high, 'f')
    picture.pixels.foreach_get(look)
    bpy.data.images.remove(picture)
    at = uv.reshape(-1, 2)[loops].reshape(-1, 3, 2).mean(axis=1)
    x, y = (np.clip((at[:, k] * size).astype(int), 0, size - 1) for k, size in enumerate((wide, high)))
    weave = look.reshape(high, wide, 4)[y, x].sum(axis=1)
    return (weave > .3) & (slot == 0)                       # slot 1 is the face


def hems(ctx, body, rim, face):
    """Which open edges are the torn hem of a garment that lies in the body part: cast/<NN>/rig.json names one of them,
    "body_hem": {"name": "the cape", "low": [x, y, z], "high": [x, y, z]}, a box in the bind pose.

    An edge is hem if its whole rim lies in the box and is at least HEM long, and its own face is cloth. So a hole in the skin
    under it still counts, and so does a small hole in the cloth. Never a rule for everybody: trousers cut away under a skirt
    are cloth with a long rim too, and where one sees that cut it is a fault (04, 67 mm at the knees).
    """
    spec = ctx.settings('rig').get('body_hem') if ctx is not None else None
    if not spec:
        return np.zeros(len(rim), bool)
    used, small = np.unique(rim, return_inverse=True)
    small = small.reshape(-1, 2)
    lab = weights.label(len(used), small)[small[:, 0]]
    v = body.v[rim]
    inside = ((v > np.array(spec['low'])) & (v < np.array(spec['high']))).all(axis=(1, 2))
    whole = np.bincount(lab, ~inside) == 0
    long = np.bincount(lab, np.linalg.norm(v[:, 0] - v[:, 1], axis=1)) >= HEM
    return whole[lab] & long[lab] & woven(ctx, body)[face]


def sewn_on(ctx, body):
    """Triangles of the garment that lies in the body part, see hems(). None for everybody else."""
    spec = ctx.settings('rig').get('body_hem')
    if not spec:
        return None
    middle = body.v[body.tri].mean(axis=1)
    return woven(ctx, body) & ((middle > np.array(spec['low'])) & (middle < np.array(spec['high']))).all(axis=1)


def exposed(ctx, parts, world):
    """Millimetres of cut body edge that show a hole to somebody standing near, in the stance.

    Returns the length that at least VIEWS of 45 directions see, the plain total from any direction, and the worst
    edges with the camera angle and height in degrees that show them best.

    Costume removes skin that garments hide, so cloth must close every cut. An edge counts when it is in view and
    a look 3 mm past it meets the inside of something, or nothing within 12 cm, the depth of an open collar. The eyes and the mouth fill their own openings.
    """
    from mathutils.bvhtree import BVHTree
    from mathutils.kdtree import KDTree
    body = next(p for p in parts if p.name == 'Body')
    # Two edges in the same place close each other, whether or not they share points.
    _, one, same = np.unique(np.round(body.v, 5), axis=0, return_index=True, return_inverse=True)
    whole = one[same.ravel()][body.tri]
    e = np.sort(np.stack((whole.ravel(), np.roll(whole, -1, axis=1).ravel()), axis=1), axis=1)
    rim, first, count = np.unique(e, axis=0, return_index=True, return_counts=True)
    rim, first = rim[count == 1], first[count == 1]
    third = body.tri.ravel()[first // 3 * 3 + (first + 2) % 3]     # the corner across from the edge
    points = np.concatenate([p.v for p in parts if p.name in ('Eyes', 'Mouth', 'Lashes')] or [np.full((1, 3), 9.)])
    near = KDTree(len(points))
    for k, p in enumerate(points.tolist()):
        near.insert(p, k)
    near.balance()
    x = body.posed(world)
    trees = [BVHTree.FromPolygons(p.posed(world).tolist(), p.tri.tolist(), all_triangles=True) for p in parts]
    ways = [(np.cos(a) * np.cos(b), np.sin(a) * np.cos(b), np.sin(b))
            for b in np.radians((-8., 8., 26.)) for a in np.radians(np.arange(0., 360., 24.))]
    ways = np.array(ways)

    def free(at, way):
        return all(t.ray_cast((at + .0015 * way).tolist(), way.tolist(), 3.)[0] is None for t in trees)

    def closed(at, way):
        hits = [h for t in trees if (h := t.ray_cast((at + .0015 * way).tolist(), (-way).tolist(), GAP))[0] is not None]
        return bool(hits) and float(np.dot(min(hits, key=lambda h: h[3])[1], way)) > 0.

    total, every, left, rows = 0., 0., 0., []
    hem = hems(ctx, body, rim, first // 3)
    for (a, b, c), sewn in zip(np.c_[rim, third].tolist(), hem.tolist()):
        if near.find((.5 * (body.v[a] + body.v[b])).tolist())[2] < .012:
            continue
        middle, along = .5 * (x[a] + x[b]), x[b] - x[a]
        away = middle - x[c]
        away -= along * (away @ along) / max(along @ along, 1e-12)
        past = middle + .003 * away / max(np.linalg.norm(away), 1e-9)
        seen = [way for way in ways if free(middle, way) and free(past, way) and not closed(past, way)]
        if seen:
            size = 1000. * float(np.linalg.norm(x[a] - x[b]))
            if sewn:
                left += size * (len(seen) >= VIEWS)
                continue
            every += size
            total += size * (len(seen) >= VIEWS)
            look = np.mean(seen, axis=0)
            rows.append({'mm': round(size, 1), 'directions': len(seen), 'at': np.round(middle, 3).tolist(),
                         'angle': round(float(np.degrees(np.arctan2(look[0], -look[1])))),
                         'height': round(float(np.degrees(np.arcsin(np.clip(look[2] / np.linalg.norm(look), -1., 1.)))))})
    rows.sort(key=lambda r: -r['mm'] * r['directions'])
    return {'in_view_mm': round(total, 1), 'from_any_direction_mm': round(every, 1), 'edges': rows[:8],
            **({'without': ctx.settings('rig')['body_hem']['name'], 'hem_left_out_mm': round(left, 1)} if hem.any() else {})}


def marked(obj):
    """The hand that holds each point: 1 left, 2 right, 0 none. pose_props.py writes it."""
    out = np.zeros(len(obj.data.vertices), 'i')
    if 'Held' in obj.data.attributes:
        obj.data.attributes['Held'].data.foreach_get('value', out)
    return out


def surfaces_at_hand(rig, parts, mine):
    """What the hand `mine` holds, and all other clothes and gear, as surfaces in the present pose."""
    prop, rest = [], []
    for part in parts:
        if part.name not in ('Garments', 'Equipment'):
            continue
        x = part.posed(rig.world())
        held = marked(part.obj) == mine
        for keep, into in ((held, prop), (~held, rest)):
            tri = part.tri[keep[part.tri].all(axis=1)]
            if len(tri):
                into.append(hands.Surface(x, tri, .06, .012, sure=into is prop))
    return prop, rest


def gripped(rig, parts, skin, tail, prop, how, sheet, carrier=None):
    """Measure the grip against the actual prop, including a second supporting hand."""
    carrier = carrier or tail
    mine, row = 1 + (carrier == 'r'), {}
    bound = [part.ids[marked(part.obj) == mine][part.w[marked(part.obj) == mine] > 0.]
             for part in parts if part.name in ('Garments', 'Equipment')]
    where = 'the hand' if carrier == tail else f'hand_{carrier}'
    sheet.true(f'grip {tail}: prop rigid on {where}', {rig.ids['hand_' + carrier]} == set(np.concatenate(bound).tolist()))
    sheet.true(f'grip {tail}: prop in the hand', bool(prop))
    if prop:
        found = hands.report(skin, hands.Union(prop))
        row = {'grip': how['grip'], **found}
        closing = {d: found['gap_mm'][d] for d in hands.DIGITS if d not in how['free']}
        if how['grip'] == 'power' and closing.get('thumb', 0.) > TOUCH:
            # A fist round a thin rope: the fingers hide the rope, and the thumb closes over them.
            end = skin.posed(skin.part('thumb_02', 'thumb_03'))
            row['thumb_to_finger_mm'] = round(1000. * min(float(skin.field(d + '_02', d + '_03').distance(end).min()) for d in ('index', 'middle')), 2)
            closing['thumb'] = min(closing['thumb'], max(row['thumb_to_finger_mm'], 0.))
        sheet.true(f'grip {tail}: thumb and a finger touch', closing.get('thumb', 0.) <= TOUCH and
                   min([g for d, g in closing.items() if d != 'thumb'], default=99.) <= TOUCH or
                   how['grip'] == 'flat' and min(found['gap_mm'].values()) <= TOUCH, str(closing))
        sheet.most(f'grip {tail}: digits inside the prop, mm', found['deepest_mm'], SINK, ours=True)
    return row


def grips(ctx, rig, parts, sheet):
    """Contact of every closing digit with the prop in that hand, on the posed skin."""
    asked = json.loads(ctx.arm.get('grips', '{}'))
    rests = json.loads(ctx.arm.get('rests', '[]'))
    pose = ctx.settings('pose')
    lookup = {p.name: p for p in parts}
    body, out = lookup['Body'], {}
    ids, w = body.ids[:, :4], body.w[:, :4]
    for tail in SIDES:
        skin = hands.Skin(rig, tail, body.v, ids, w, body.tri)
        prop, rest = surfaces_at_hand(rig, parts, 1 + (tail == 'r'))
        row = gripped(rig, parts, skin, tail, prop, asked[tail], sheet) if tail in asked else {}
        hold = pose.get('arms', {}).get(tail, {}).get('hold', {})
        if 'prop' in hold:
            carrier = pose['props'][hold['prop']]['hand']
            shared, _ = surfaces_at_hand(rig, parts, 1 + (carrier == 'r'))
            grip = hold.get('grip', 'pinch')
            how = {'grip': grip, 'free': set(hands.GRIPS[grip].get('free', {})) | set(hold.get('free', {}))}
            row = gripped(rig, parts, skin, tail, shared, how, sheet, carrier)
            row['carried_by'] = carrier
        # The finger patches are open, so this counts depths up to 7 mm, half a finger.
        thumb = skin.posed(skin.part('thumb_02', 'thumb_03'))
        through = max(-float(skin.field(d + '_02', d + '_03').distance(thumb).min()) for d in ('index', 'middle', 'ring'))
        sheet.most(f'hand {tail}: thumb inside a finger, mm', round(1000. * max(0., through), 2), SINK, ours=True)
        if tail in rests and rest:
            row = {'grip': 'rests', **hands.report(skin, hands.Union(rest))}
            gaps = row['gap_mm']
            sheet.true(f'hand {tail}: thumb and two fingers rest on the clothes', gaps['thumb'] <= TOUCH and
                       sum(gaps[d] <= TOUCH for d in hands.DIGITS[1:]) >= 2, str(gaps))
        if rest:
            digits = skin.part(*hands.DIGITS)
            d = hands.Union(rest).distance(skin.posed(digits))
            row['inside_clothing_mm'] = round(1000. * float(max(0., -d.min())), 2)
            row['points_inside_clothing'] = int((d < -.002).sum())
            sheet.most(f'hand {tail}: finger points more than 2 mm inside clothing', row['points_inside_clothing'], 0, ours=True)
        out[tail] = row
    return out


def actions(ctx, rig, parts):
    """Each clip at nine moments: stretch, the lowest point of the feet, and whether it closes."""
    arm, out = ctx.arm, {}
    stand = Rig.of(arm).read(arm)
    body = next(p for p in parts if p.name == 'Body')
    foot = (np.isin(body.ids, np.flatnonzero([n.startswith(('foot', 'ball')) for n in rig.names])) * body.w).sum(axis=1) > .5
    for action in bpy.data.actions:
        if not action.slots or not action.name.startswith(f'A_{core.stem(ctx.p)}_'):
            continue
        stand.write(arm)
        arm.animation_data_create().action = action
        arm.animation_data.action_slot = deliver.body_slot(action)
        first, last = (int(round(k)) for k in action.frame_range)
        poses, ends = {}, []
        for frame in np.linspace(first, last, 9).round().astype(int).tolist():
            ctx.scene.frame_set(frame)
            poses[str(frame)] = rig.read(arm).world().copy()
        ends = [poses[str(k)] for k in (first, last)]
        rows = skins.motion(rig, parts, poses, layers=False)
        out[action.name.rsplit('_', 1)[-1]] = {
            'frames': last - first + 1, 'most_stretched_percent': max(r['stretched_percent'] for r in rows.values()),
            'lowest_foot_mm': round(1000. * min(float(body.posed(m)[foot, 2].min()) for m in poses.values()), 1),
            'loop_gap_mm': round(1000. * float(np.abs(ends[0][:, :3, 3] - ends[1][:, :3, 3]).max()), 3)}
        arm.animation_data.action = None
    stand.write(arm)
    bpy.context.view_layer.update()
    return out


def over_border(obj):
    """Triangles of cloth with both signs of U in the second UV set. The sign says whether the cloth has folds there (costume_seams.hush)."""
    import levels_r2
    return int(levels_r2.both_sides(levels_r2.weave(obj)).sum())


def tall(ctx, parts):
    """From the soles to the highest point of body, clothes and hair cards in the bind pose, against the first pass measured the same way.

    There hair and clothes were part of the body, so its height is the one of the roster. Flying hairs do not count. A high knot
    is made of cards here and was a solid lump there. If only the knot is the reason for a difference, "reason" says so.
    """
    tops = {}
    for part in parts:
        z = part.v[:, 2]
        if part.name == 'Hair':
            loose = flying(ctx, part)
            z = z if loose is None else z[~loose]
        if part.name in ('Body', 'Garments', 'Hair') and len(z):
            tops[part.name] = float(z.max())
    low = float(next(p for p in parts if p.name == 'Body').v[:, 2].min())
    top = max(tops, key=tops.get)
    error = 1000. * (tops[top] - low - ctx.p.height)
    out = {'metres': round(tops[top] - low, 4), 'error_mm': round(abs(error), 1), 'highest': top,
           'over_the_first_pass_mm': {n: round(1000. * (z - low - ctx.p.height), 1) for n, z in tops.items()}}
    if abs(error) > HEIGHT and top == 'Hair' and knot(ctx.p.i):
        out['reason'] = 'hair knot'
    return out


def knot(i, over=130.):
    """Whether the hair rises more than `over` mm above the nose. A skull ends near 115."""
    import hair
    data = hair.solved(i)
    return data is not None and float(data['p'][:, 2].max()) > over


def surfaces(ctx, parts, sheet, out):
    """Weights, areas, UV sets and open edges of every part."""
    out['parts'] = {}
    for part in parts:
        low, most, error = influences(part.obj)
        row = {**shape(part.obj), 'influences': [low, most], 'weight_error': round(error, 8)}
        out['parts'][part.name] = row
        sheet.true(f'{part.name}: 1 to 4 influences', 1 <= low <= most <= 4, f'{low} to {most}')
        sheet.most(f'{part.name}: weight error', row['weight_error'], 1e-6)
        sheet.most(f'{part.name}: triangles without area', row['without_area'], 0)
        sheet.most(f'{part.name}: UV triangles without area', max(row['flat_uv'].values()), 0)
        row['inside_out'], where = inside_out(part.obj)
        sheet.true(f'{part.name}: closed pieces face outward', not row['inside_out'], f'{row["inside_out"]} inside out, one at {where}')
        sheet.true(f'{part.name}: UV sets', 'UVMap' in row['flat_uv'] and
                   (part.name not in skins.SOLID or 'Detail' in row['flat_uv']) and min(row['flat_uv'].values()) >= 0)
    cloth = ctx.object('Garments')
    if cloth is not None:
        out['fold_border'] = over_border(cloth)
        sheet.most('Clothes: triangles across the fold border', out['fold_border'], 0, ours=True)
    sheet.most('Body: edges with more than two faces', out['parts']['Body']['edges_over_two_faces'], 0)
    out['open_edges'] = {n: {'edges': r['open_edges'], 'mm': r['open_mm'], 'intended': OPEN[n]}
                         for n, r in out['parts'].items() if r['open_edges']}


def standing(ctx, rig, parts, stance, sheet, out):
    """Standing on the ground, in the bind pose and in the stance, and the height."""
    body = parts[0]
    soles = [1000. * abs(float(body.v[body.v[:, 0] * s > 0., 2].min())) for s in (1, -1)]
    x = body.posed(stance)
    leg = [np.array([n.startswith(('foot', 'ball')) and n.endswith(t) for n in rig.names]) for t in ('_l', '_r')]
    planted = [1000. * float(x[(np.where(k[body.ids], body.w, 0.).sum(axis=1) > .5), 2].min()) for k in leg]
    out['sole_error_mm'], out['stance_sole_mm'] = [round(k, 4) for k in soles], [round(k, 3) for k in planted]
    sheet.most('bind soles, mm', round(max(soles), 4), SOLE)
    sheet.most('stance soles, mm', round(max(abs(k) for k in planted), 3), 1., ours=True)
    out['height'] = tall(ctx, parts)
    out['height_m'] = out['height']['metres']
    sheet.most('height error, mm', out['height']['error_mm'], KNOT if 'reason' in out['height'] else HEIGHT, ours=True)


def carried(ctx, rig, parts, solid, stance, poses, sheet, out):
    """Gear stays together, lies on something and goes with the arm that carries it."""
    gear = next((p for p in solid if p.name == 'Equipment'), None)
    if gear is None:
        return
    out['gear'] = {'comes_apart': rig_gear.comes_apart(gear, poses, rig.names), 'in_the_air': rig_gear.in_the_air(parts, stance)}
    apart, air = out['gear']['comes_apart'], out['gear']['in_the_air']
    sheet.most('gear: touching pieces come apart, mm', apart['mm'], APART, ours=True)          # pose and place: native.gear.comes_apart
    sheet.most('gear: pieces in the air', len(air), 0, ours=True)
    out['gear']['cords'] = rig_gear.cords(solid, poses)
    loose = max((q['walk_mm'] for q in out['gear']['cords']), default=0.)
    sheet.most('gear: cords of the clothes leave the gear they are tied to, walk, mm', loose, APART, ours=True)      # the test poses are only reported
    out['gear']['groups_without_hold'] = rig_loose.unheld(solid, poses)
    sheet.most('gear: groups that touch no body, clothes or hand, stance and walk', len(out['gear']['groups_without_hold']), 0, ours=True)
    row = ctx.settings('pose').get('arms', {})
    out['gear']['left_behind'] = rig_gear.left_behind(gear, [p for p in solid if p.name != 'Equipment'], poses, rig.names)
    # A hand may rest on or hold something that is worn. pose.json says so with "hold" or "worn" in the row of that arm.
    lost = [q for q in out['gear']['left_behind'] if not ('hold' in row.get(q[0], {}) or row.get(q[0], {}).get('worn'))]
    sheet.true('gear: what an arm carries goes with it', not lost, str(lost[:4]))


def arms(ctx, rig, solid, stance, poses, sheet, out):
    """How far elbow, forearm and hand press into the trunk or its clothes, in the stance and in the walk."""
    over = [*ctx.settings('rig').get('over_arms', []), *(n for row in ctx.settings('pose').get('arms', {}).values() for n in row.get('hold', {}).get('pieces', []))]
    names = np.unique(weights.names_of(next(p for p in solid if p.name == 'Garments')))
    over = [n for n in names if any(n == q or n.startswith(q + ' ') for q in over)]         # a rope that a hand holds lies in that hand
    out['arms'] = rig_arms.measure(rig, solid, stance, over)
    walk = [rig_arms.measure(rig, solid, poses[n], over) for n in poses if n.startswith('step')]
    for tail, row in out['arms'].items():
        for limb in ('elbow', 'forearm', 'hand'):
            mm = row.get(limb, {}).get('mm', 0.)
            sheet.most(f'arm {tail}: {limb} in the trunk or its clothes, mm', mm, ARM, ours=True)
            if mm > NOTE:
                out.setdefault('notes', []).append(f'arm {tail}: {limb} {mm:g} mm in {row[limb]["in"]}')
            row.setdefault('walk_mm', {})[limb] = max((q[tail].get(limb, {}).get('mm', 0.) for q in walk), default=0.)
            sheet.most(f'arm {tail}: {limb} in the trunk or its clothes in the walk, mm', row['walk_mm'][limb], WALKING, ours=True)
        ways = [q[tail]['gear_mm'] for q in (out['arms'], *walk) if q[tail].get('gear_mm') is not None]
        row['gear_mm_with_walk'] = max(ways) if ways else None
        sheet.most(f'arm {tail}: gear of the body in the sleeve, stance and walk, mm', row['gear_mm_with_walk'] or 0., 3., ours=True)


def moving(sheet, out):
    """Limits of the poses that skins.motion() has measured."""
    for name, row in out['poses'].items():
        if name in skins.REPORTED:
            continue
        sheet.most(f'{name}: stretched, %', row['stretched_percent'], STRETCH.get(name, .2))
        sheet.most(f'{name}: folded, %', row['folded_percent'], FOLDED.get(name, 1.), ours=True)
        sheet.most(f'{name}: through a layer, %', row['through_percent'], THROUGH.get(name, 1.5), ours=True)
        sheet.most(f'{name}: abrupt seam, mm', row['abrupt_seam_mm'], SEAM, ours=True)


def slots(ctx, parts, sheet, out):
    """Every slot has its maps, and the file needs nothing else."""
    names = sorted({m.name for p in parts for m in p.obj.data.materials})
    missing = [s for s in names if s != 'M_SJ2_EyeWet' and not ({'D', 'DA'} & set(deliver.maps_of(s, ctx.p)[0]))]
    out['slots'] = names
    sheet.true('maps for every slot', not missing, ', '.join(missing))
    loose = [im.name for im in bpy.data.images if im.source == 'FILE' and im.users and not im.packed_file]
    sheet.true('textures packed', not loose, ', '.join(loose[:4]))


def native(ctx, sheet):
    out = {}
    rig = Rig.of(ctx.arm).read(ctx.arm)
    stance = rig.world().copy()
    parts = skins.gather(ctx, rig.names)
    wrong, helpers = skeleton(ctx.arm)
    sheet.true('89 shared joints', not wrong, '; '.join(wrong[:4]))
    out['helpers'] = helpers
    surfaces(ctx, parts, sheet, out)
    out['open_body_edge'] = exposed(ctx, parts, stance)
    sheet.most('Body: open cut in view, mm', out['open_body_edge']['in_view_mm'], CUT, ours=True)
    body = parts[0]
    used = {rig.names[j] for p in parts for j in np.unique(p.ids[p.w > 0.])}
    idle = sorted(n for n in rig.names if '_twist_' in n and n not in used)
    out['twists_without_skin'] = idle
    sheet.true('weighted twists', not idle, ', '.join(idle))
    standing(ctx, rig, parts, stance, sheet, out)
    opposite = skins.opposite_leg(rig, body)
    out['opposite_leg'] = round(opposite, 4)
    sheet.most('weight from the other leg', out['opposite_leg'], OPPOSITE)
    poses = skins.exercises(ctx, rig, stance)
    poses.update(weighting.paces(ctx))
    if ctx.settings('rig').get('lifts'):
        poses['raised'] = weighting.raised(ctx, rig, ctx.settings('rig')['lifts'])
    # In the walk a hem swings away from the leg. Only reported: the eye decides whether one sees it from eye height.
    out['open_body_edge_walk'] = {k: exposed(ctx, parts, poses[k]) for k in ('step_1', 'step_4') if k in poses}
    solid = [p for p in parts if p.name in skins.SOLID]
    # cast/<NN>/rig.json may name pieces made of single strands: "strands": ["Straw cape"]. They are left out of "through a layer", and the report says so.
    loose = ctx.settings('rig').get('strands', [])
    unknown = set(loose) - {str(n) for p in solid for n in np.unique(weights.names_of(p))}
    sheet.true('strands: known pieces', not unknown, ', '.join(sorted(unknown)))
    out['layers_without'] = sorted(loose)
    out['poses'] = skins.motion(rig, solid, poses, without=loose)
    figure = {p.name: p for p in solid}
    figure_file = core.ART / 'seen' / f'{core.stem(ctx.p)}.npz'
    check_seen.write(figure_file, ctx.p.i, rig.names, figure['Body'], figure['Garments'],
                     {k: poses[k] for k in poses if k in ('stance', 'walk') or k.startswith(('step_', 'stride_'))}, sewn_on(ctx, figure['Body']))
    out['seen_sha256'] = hashlib.sha256(figure_file.read_bytes()).hexdigest()
    carried(ctx, rig, parts, solid, stance, poses, sheet, out)
    out['loose_parts'] = rig_loose.loose(solid, poses)
    sheet.most('loose parts of gear and clothes', sum(q['fault'] for q in out['loose_parts']), 0, ours=True)
    arms(ctx, rig, solid, stance, poses, sheet, out)
    moving(sheet, out)
    rig.read(ctx.arm)
    out['hands'] = grips(ctx, rig, parts, sheet)
    out['clips'] = actions(ctx, rig, solid)
    for name, row in out['clips'].items():
        sheet.most(f'clip {name}: stretched, %', row['most_stretched_percent'], .2 if name != 'Raise' else .4, ours=name == 'Raise')
        sheet.most(f'clip {name}: loop gap, mm', row['loop_gap_mm'], .01, ours=True)
        sheet.most(f'clip {name}: foot under the ground, mm', max(0., -row['lowest_foot_mm']), STEP, ours=True)
    out['retarget'] = rig_retarget.solve(ctx, solid)
    sheet.true('retarget pose', out['retarget']['check']['passed'], json.dumps(out['retarget']['check']))
    slots(ctx, parts, sheet, out)
    return out


# ------------------------------------------------------------------ reopened exports

def evaluated(obj):
    obj = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m = np.array(obj.matrix_world)
    return core.vertices(obj) @ m[:3, :3].T + m[:3, 3]


def bounds(v):
    return np.concatenate((v.min(axis=0), v.max(axis=0)))


def reopened(stem):
    bpy.context.view_layer.update()
    rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    if len(rigs) != 1:
        raise ValueError(f'{len(rigs)} armatures after import')
    meshes = {o.name.split('.')[0].removeprefix(stem + '_'): o for o in bpy.data.objects
              if o.type == 'MESH' and o.name.startswith(stem)}
    return rigs[0], meshes


def compare(label, sheet, stem, expected, limit, ours=False):
    """Joints, weights, counts and bounds of an imported file against the native one."""
    arm, meshes = reopened(stem)
    wrong, helpers = skeleton(arm)
    sheet.true(f'{label}: joints', not wrong and len(helpers) == expected['helpers'], '; '.join(wrong[:4]))
    sheet.true(f'{label}: parts', set(meshes) == set(expected['parts']), str(sorted(meshes)))
    out = {'joints': len(arm.data.bones), 'parts': {}}
    for name, obj in meshes.items():
        want = expected['parts'].get(name)
        if want is None:
            continue
        low, most, error = influences(obj)
        obj.data.calc_loop_triangles()
        row = {'triangles': len(obj.data.loop_triangles), 'weight_error': round(error, 6),
               'bounds_error_mm': round(1000. * float(np.abs(bounds(evaluated(obj)) - want['bounds']).max()), 4),
               'shapes': len(obj.data.shape_keys.key_blocks) - 1 if obj.data.shape_keys else 0}
        out['parts'][name] = row
        if want.get('light') is not None:
            row['turned_normals'] = light_turned = turned_corners(want['light'], obj)
            sheet.true(f'{label} {name}: normals can be compared', light_turned is not None, 'other points or another order')
            sheet.most(f'{label} {name}: surface with a normal turned by more than {TURNED:g} degree, %', light_turned['area_percent'] if light_turned else 0., TURNED_AREA, ours=True)
            sheet.most(f'{label} {name}: largest spot turned by more than {SPOT:g} degrees, cm2', light_turned['spot_cm2'] if light_turned else 0., SPOT_CM2, ours=True)
        sheet.true(f'{label} {name}: weights', 1 <= low <= most <= 4 and error < 2e-4, f'{low} to {most}, {error:.6f}')
        sheet.most(f'{label} {name}: bounds, mm', row['bounds_error_mm'], limit, ours)
        sheet.true(f'{label} {name}: triangles', row['triangles'] == want['triangles'], f'{row["triangles"]} of {want["triangles"]}')
        sheet.true(f'{label} {name}: face shapes', row['shapes'] == want['shapes'], f'{row["shapes"]} of {want["shapes"]}')
        slots = {m.name.split('.')[0] for m in obj.data.materials if m}
        sheet.true(f'{label} {name}: slots', slots == want['slots'], str(sorted(slots ^ want['slots'])))
    return out


def light(obj):
    """Points, and by corner its point and its shading normal, both in scene space before pose and face shapes."""
    m, (_, vertex, normal) = np.array(obj.matrix_world), core.corners(obj.data)
    turn = np.linalg.inv(m[:3, :3])                         # row vectors: the inverse transpose turns normals
    normal = normal.astype('d') @ turn
    return core.vertices(obj) @ m[:3, :3].T + m[:3, 3], vertex, normal / np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-12)


def turned_corners(want, obj):
    """turned() for an imported mesh against the scene. None if the points are not the same."""
    v0, at0, n0 = want
    v1, at1, n1 = light(obj)
    if len(v0) != len(v1) or np.abs(v0 - v1).max() > 2e-4:
        return None
    count = np.empty(len(obj.data.polygons), 'i')
    obj.data.polygons.foreach_get('loop_total', count)
    return turned(v0, at0, n0, v1, at1, n1, np.repeat(np.arange(len(count)), count), areas(v1[at1], count))


def areas(points, count):
    """Square metres of faces from their corners in scene space. polygon.area is in the mesh's own unit, and an FBX comes in as
    centimetres on an object of scale .01: every spot was 10,000 times too large."""
    first = np.cumsum(count) - count
    after = np.arange(len(points)) + 1
    after[first + count - 1] = first
    points = points - np.repeat(points[first], count, axis=0)
    return .5 * np.linalg.norm(np.add.reduceat(np.cross(points, points[after]), first, axis=0), axis=1)


def turned(v0, at0, n0, v1, at1, n1, face, area):
    """Where the shading of a file differs from the scene: a corner whose normal is more than TURNED degrees from every one that the
    scene has at the same point. Cutting faces for a file makes Blender work normals out again, and scales then get a hard V.

    What counts is the surface one can see, not the number of corners: 10 has four lumps of clay hair, shrunk to a point under the new
    hair, with a hundredth of all corners on 11 mm2. So there are two numbers, the share of the surface and the largest single spot
    that is turned by more than SPOT degrees, for a fault that is small but plain to see.
    """
    order = np.argsort(at0, kind='stable')
    first = np.searchsorted(at0[order], np.arange(len(v0) + 1))
    many = (first[1:] - first[:-1])[at1]
    corner = np.repeat(np.arange(len(at1)), many)
    other = order[np.arange(many.sum()) - np.repeat(np.cumsum(many) - many, many) + np.repeat(first[at1], many)]
    best = np.full(len(at1), 9.)
    np.minimum.at(best, corner, np.linalg.norm(n1[corner] - n0[other], axis=1))
    angle = np.where(many > 0, np.degrees(2. * np.arcsin(np.minimum(best / 2., 1.))), 0.)
    each = (area / np.bincount(face, minlength=len(area)))[face]          # a corner stands for its part of the face
    out = {'corners_percent': round(100. * float((angle > TURNED).mean()), 3), 'area_percent': round(100. * float(each[angle > TURNED].sum() / area.sum()), 4),
           'spot_cm2': 0., 'spot_at': [], 'spot_degrees': 0.}
    plain = angle > SPOT
    if plain.any():
        # Turned corners of one face, or at one point, belong to one spot.
        ids = np.r_[at1[plain], len(v1) + face[plain]]
        n = plain.sum()
        used, small = np.unique(ids, return_inverse=True)
        spot = weights.label(len(used), np.stack((small[:n], small[n:]), axis=1))[small[:n]]
        size = np.bincount(spot, each[plain])
        k = int(np.argmax(size))
        out.update(spot_cm2=round(1e4 * float(size[k]), 3), spot_at=v1[at1[plain][spot == k]].mean(axis=0).round(3).tolist(), spot_degrees=round(float(angle[plain][spot == k].max()), 1))
    return out


def expectation(ctx, posed):
    """What an importer must find: part bounds in one pose, triangle counts, shapes and slots."""
    ctx.arm.data.pose_position = 'POSE' if posed else 'REST'
    bpy.context.view_layer.update()
    rows = {}
    for obj in deliver.parts(ctx):
        obj.data.calc_loop_triangles()
        rows[obj.name.rsplit('_', 1)[-1]] = {
            'bounds': bounds(evaluated(obj)), 'triangles': len(obj.data.loop_triangles),
            'shapes': len(obj.data.shape_keys.key_blocks) - 1 if obj.data.shape_keys else 0,
            'slots': {m.name for m in obj.data.materials}, 'light': None if posed else light(obj)}
    ctx.arm.data.pose_position = 'POSE'
    return {'parts': rows, 'helpers': sum(b.name.startswith('aux_') for b in ctx.arm.data.bones)}


def empty():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def outline(parts, x):
    """How far body, clothes, gear and locks of hair reach in 300 directions, evenly round the figure.

    Flying hairs do not count. The full figure leaves out Hair's own layer of them, which the reduced levels do not have.
    Of the rest only what three cards reach counts, so that no single strand decides.
    """
    k = np.arange(300) + .5
    z, turn = 1. - 2. * k / 300., np.pi * (1. + 5. ** .5) * k
    r = np.sqrt(1. - z * z)
    ways, out = np.stack((r * np.cos(turn), r * np.sin(turn), z)), []
    for part in parts:
        if part.name not in (*skins.SOLID, 'Hair'):
            continue
        far = x[part.name] @ ways
        if part.name == 'Hair':
            card = weights.label(len(part.v), skins.edges(part.tri))
            if part.notes.get('flying') is not None:
                far, card = far[~part.notes['flying']], card[~part.notes['flying']]
            order = np.argsort(card, kind='stable')
            each = np.maximum.reduceat(far[order], np.r_[0, np.flatnonzero(np.diff(card[order])) + 1], axis=0)
            far = np.sort(each, axis=0)[-3:]
            out.append(far[0])
        else:
            out.append(far.max(axis=0))
    return np.max(out, axis=0)


def flying(ctx, part):
    """Which points of the hair belong to the layer of flying hairs, or None if the solver's cards are not those of the mesh."""
    import hair
    data = hair.solved(ctx.p.i)
    if data is None:
        return None
    layer = np.repeat(data['layer'], data['size'][:, 0] * data['size'][:, 1])
    return layer == hair.LAYERS.index('fly') if len(layer) == len(part.v) else None


def eyeballs(skin, eyes):
    """mm2 of the right and the left eyeball that the lids leave free, seen from the front: at rest, and with every blink shape at 1.

    Rays on a half millimetre grid in the bind pose. The idea and the measure are Engine's (engine_scratch/lids.py).
    """
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    # Points as stored, before pose and face shapes: the full figure stands in its stance with the head turned, a level does not.
    still = lambda obj: core.vertices(obj) @ np.array(obj.matrix_world)[:3, :3].T + np.array(obj.matrix_world)[:3, 3]
    e, v = still(eyes), still(skin)
    ball, out = BVHTree.FromPolygons(e.tolist(), skins.triangles(eyes).tolist(), all_triangles=True), {}
    states, keys = {'rest': v}, skin.data.shape_keys
    shut = [k for k in keys.key_blocks[1:] if 'blink' in k.name.lower()] if keys else []
    if shut:
        read = lambda block: [block.data.foreach_get('co', at := np.empty(3 * len(v), 'f')), at.reshape(-1, 3).astype('d')][1]
        basis = read(keys.key_blocks[0])
        states['blink'] = v + sum(read(k) - basis for k in shut) @ np.array(skin.matrix_world)[:3, :3].T
    for name, x in states.items():
        face, seen = BVHTree.FromPolygons(x.tolist(), skins.triangles(skin).tolist(), all_triangles=True), []
        for side in (-1., 1.):
            c, hits = e[side * (e[:, 0] - (e[:, 0].min() + e[:, 0].max()) / 2.) > 0.].mean(axis=0), 0
            for a in np.arange(c[0] - .02, c[0] + .02, .0005):
                for b in np.arange(c[2] - .014, c[2] + .014, .0005):
                    ray = Vector((a, c[1] - .2, b)), Vector((0., 1., 0.))
                    near, lid = ball.ray_cast(*ray)[3], face.ray_cast(*ray)[3]
                    hits += near is not None and (lid is None or near < lid)
            seen.append(round(hits * .25, 1))
        out[name] = seen
    return out


def moved(ctx):
    """The full person in the poses that a detail level is compared in: joints, their matrices, and every part's points."""
    rig = Rig.of(ctx.arm).read(ctx.arm)
    poses = skins.exercises(ctx, rig, rig.world().copy())
    parts = skins.gather(ctx, rig.names)
    for part in parts:
        if part.name == 'Hair':
            part.notes['flying'] = flying(ctx, part)
    pick = {p.name: np.random.default_rng(4).choice(len(p.v), min(4000, len(p.v)), replace=False) for p in parts if p.name in skins.SOLID}
    rows = {}
    for name in MOVED:
        x = {p.name: p.posed(poses[name]) for p in parts}
        rows[name] = {'world': poses[name], 'outline': outline(parts, x), 'bounds': bounds(np.concatenate(list(x.values()))),
                      'some': {n: x[n][k] for n, k in pick.items()}}
    known = any(p.notes.get('flying') is not None for p in parts)
    return {'joints': rig.names, 'poses': rows, 'eyeballs_mm2': eyeballs(ctx.object('Body'), ctx.object('Eyes')), 'flying_hairs': 'left out by layer' if known else 'only by the rule of three cards'}


def reduced(n, meshes, full, sheet):
    """A reduced level beside the full person, all its parts, in rest and in motion.

    levels_r2.extremes moves the outermost points of the body back to its bounds. So the body's own bounds prove
    little, and this looks at the outline in many directions and at the distance between the surfaces. Stretch is only
    reported. The standard limits it on the full figure, and a few large triangles make a coarse share.
    """
    from mathutils.bvhtree import BVHTree
    parts, out = [], {}
    for name, obj in meshes.items():
        ids, w = skins.table(obj, full['joints'])
        parts.append(skins.Part(name, obj, evaluated(obj), skins.triangles(obj), ids, w))
    strain = skins.motion(None, parts, {k: r['world'] for k, r in full['poses'].items()}, layers=False)
    for pose, want in full['poses'].items():
        x = {p.name: p.posed(want['world']) for p in parts}
        away = outline(parts, x) - want['outline']
        trees = {p.name: BVHTree.FromPolygons(x[p.name].tolist(), p.tri.tolist(), all_triangles=True) for p in parts if p.name in want['some']}
        gap = np.concatenate([[trees[name].find_nearest(q)[3] for q in some.tolist()] for name, some in want['some'].items() if name in trees])
        out[pose] = {'bounds_change_mm': round(1000. * float(np.abs(bounds(np.concatenate(list(x.values()))) - want['bounds']).max()), 2),
                     'outline_change_mm': round(1000. * float(np.abs(away).max()), 2),
                     'surface_distance_mm': {str(q): round(1000. * float(np.quantile(gap, q / 100.)), 2) for q in (50, 95, 99)},
                     'stretched_percent': strain[pose]['stretched_percent']}
    return out


def level(i, n, body, full, sheet):
    """A reduced level: bounds, outline, joints, weights and how it moves."""
    p = core.person(i)
    stem = core.stem(p)
    path = core.STAGE / f'LOD{n}' / f'{stem}.fbx'
    sheet.true(f'LOD{n}: delivered', path.is_file())
    if not path.is_file():
        return None
    empty()
    bpy.ops.wm.fbx_import(filepath=str(path), use_anim=False)
    arm, meshes = reopened(stem)
    wrong, _ = skeleton(arm)
    sheet.true(f'LOD{n}: joints', not wrong, '; '.join(wrong[:4]))
    out = {'parts': {}}
    for name, obj in meshes.items():
        low, most, error = influences(obj)
        row = shape(obj)
        out['parts'][name] = {'triangles': row['triangles'], 'without_area': row['without_area']}
        sheet.true(f'LOD{n} {name}: weights', 1 <= low <= most <= 4 and error < 2e-4, f'{low} to {most}, {error:.6f}')
        sheet.most(f'LOD{n} {name}: triangles without area', row['without_area'], 0)
        if name == 'Garments':
            out['fold_border'] = over_border(obj)
            sheet.most(f'LOD{n}, clothes: triangles across the fold border', out['fold_border'], 0, ours=True)
    out['triangles'] = sum(r['triangles'] for r in out['parts'].values())
    drift = 1000. * float(np.abs(bounds(evaluated(meshes['Body'])) - body['bounds']).max())
    out['body_bounds_change_mm'] = round(drift, 3)
    sheet.most(f'LOD{n}: body bounds, mm', out['body_bounds_change_mm'], 2.)
    out['poses'] = reduced(n, meshes, full, sheet)
    out['flying_hairs'] = full['flying_hairs']
    out['eyeballs_mm2'] = {'full': full['eyeballs_mm2'], 'level': eyeballs(meshes['Body'], meshes['Eyes'])}
    out['lids_mm2'] = {k: max(abs(a - b) for a, b in zip(q, full['eyeballs_mm2'][k])) for k, q in out['eyeballs_mm2']['level'].items() if k in full['eyeballs_mm2']}
    whole, now = out['eyeballs_mm2']['full'], out['eyeballs_mm2']['level']
    out['eyes_open_percent'] = round(100. * max(b / max(a, 1.) - 1. for a, b in zip(whole['rest'], now['rest'])), 1)
    sheet.most(f'LOD{n}: eyeball seen more than in full, %', out['eyes_open_percent'], OPEN_MORE, ours=True)
    sheet.most(f'LOD{n}: eyeball seen less than in full, %', round(100. * max(1. - b / max(a, 1.) for a, b in zip(whole['rest'], now['rest'])), 1), OPEN_MORE, ours=True)
    if 'blink' in now:
        sheet.most(f'LOD{n}: eyeball seen with Blink at 1, mm2', max(now['blink']), min(SHUT, max(whole['blink']) + LIDS), ours=True)
    out['outline_mm'] = max(r['outline_change_mm'] for r in out['poses'].values())
    for pose, row in out['poses'].items():
        sheet.most(f'LOD{n} {pose}: outline, mm', row['outline_change_mm'], OUTLINE[n], ours=True)
    return out


def played(ctx):
    """What each clip file must play: joint places at some frames, in metres, and every face curve."""
    rig, out = Rig.of(ctx.arm).read(ctx.arm), {}
    stand = Rig.of(ctx.arm).read(ctx.arm)
    for action in [a for a in bpy.data.actions if a.name.startswith(f'A_{core.stem(ctx.p)}_') and deliver.body_slot(a)]:
        stand.write(ctx.arm)
        ctx.arm.animation_data_create().action = action
        ctx.arm.animation_data.action_slot = deliver.body_slot(action)
        first, last = (int(round(k)) for k in action.frame_range)
        frames = np.unique(np.linspace(first, last, 7).round().astype(int)).tolist()
        joints = {}
        for frame in frames:
            ctx.scene.frame_set(frame)
            rig.read(ctx.arm)
            joints[frame - first] = {n: rig.posed(n).copy() for n in rig.names}
        faces = {n: [c.evaluate(f) for f in range(first, last + 1)] for n, c in deliver.expressions(action).items()}
        out[action.name] = {'length': last - first, 'joints': joints, 'faces': faces}
        ctx.arm.animation_data.action = None
    stand.write(ctx.arm)
    bpy.context.view_layer.update()
    return out


def clip(name, want, sheet):
    """Open one clip file and compare the skeleton and the face curves with the native action, frame by frame."""
    path = core.STAGE / 'Clips' / f'{name}.fbx'
    label = 'clip file ' + name.rsplit('_', 1)[-1]
    sheet.true(f'{label}: delivered', path.is_file())
    if not path.is_file():
        return None
    empty()
    scene = bpy.context.scene
    scene.render.fps, scene.render.fps_base = 30, 1.
    bpy.ops.import_scene.fbx(filepath=str(path))
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    start = int(round(min(a.frame_range[0] for a in bpy.data.actions)))
    missing = {joint for joints in want['joints'].values() for joint in joints if joint not in arm.pose.bones}
    sheet.true(f'{label}: all sampled joints present', not missing, ', '.join(sorted(missing)))
    worst = 0.
    for frame, joints in want['joints'].items():
        scene.frame_set(start + frame)
        for joint, place in joints.items():
            if joint in arm.pose.bones:
                worst = max(worst, float(np.linalg.norm(np.array(arm.matrix_world @ arm.pose.bones[joint].head) - place)))
    out = {'joint_error_mm': round(1000. * worst, 3), 'face_curves': 0}
    sheet.most(f'{label}: joints, mm', out['joint_error_mm'], 1., ours=True)
    if want['faces']:
        blocks = {b.name: b for o in bpy.data.objects if o.type == 'MESH' and o.data.shape_keys
                  for b in o.data.shape_keys.key_blocks[1:]}
        error = 0.
        for frame in range(want['length'] + 1):
            scene.frame_set(start + frame)
            error = max([error] + [abs(blocks[n].value - v[frame]) for n, v in want['faces'].items() if n in blocks])
        out.update(face_curves=len(blocks), face_curve_error=round(error, 4),
                   strongest=round(max(max(v) for v in want['faces'].values()), 3))
        sheet.true(f'{label}: face curves', set(want['faces']) <= set(blocks), f'{len(blocks)} of {len(want["faces"])}')
        sheet.most(f'{label}: face curve error', out['face_curve_error'], .01, ours=True)
    return out


def person(i, only, sheet):
    p = core.person(i)
    stem = core.stem(p)
    path = core.ART / 'rig' / f'{stem}.blend'
    ctx = core.open_person(i, path)
    report = {'asset': stem}
    # Another version of Blender lets the cloth settle some millimetres elsewhere. A delivery comes from one run. The build
    # stamps its version and the role of its computer into the scene. Whoever measures only copies them.
    built = ctx.arm.get('built_with')
    report['made_with'] = {'blender': bpy.app.version_string, 'built_with': built, 'role': ctx.arm.get('built_role')}
    sheet.true('one Blender version from the clothes to the checks', built == bpy.app.version_string,
               f'clothes {built or "unknown"}, checks {bpy.app.version_string}')
    posed, bind = expectation(ctx, True), expectation(ctx, False)
    moves = played(ctx) if 'clips' in only else {}
    full = moved(ctx) if 'levels' in only else None
    if 'native' in only:
        report['native'] = native(ctx, sheet)
    if 'glb' in only:
        source = core.STAGE / 'GLB' / f'{stem}.glb'
        report['gltf'] = check_gltf.check(source)
        sheet.true('GLB: structure', not report['gltf']['errors'], '; '.join(report['gltf']['errors'][:3]))
        empty()
        bpy.ops.import_scene.gltf(filepath=str(source), merge_vertices=False)
        report['glb'] = compare('GLB', sheet, stem, posed, .25)
    if 'fbx' in only:
        empty()
        bpy.ops.wm.fbx_import(filepath=str(core.STAGE / 'FBX' / f'{stem}.fbx'), use_anim=False)
        report['fbx'] = compare('FBX', sheet, stem, bind, .2, ours=True)
    if 'levels' in only:
        report['levels'] = {f'LOD{n}': level(i, n, bind['parts']['Body'], full, sheet) for n in (1, 2)}
    if 'clips' in only:
        report['clip_files'] = {name.rsplit('_', 1)[-1]: clip(name, want, sheet) for name, want in moves.items()}
    files = [path, core.STAGE / 'GLB' / f'{stem}.glb', *(core.STAGE / k / f'{stem}.fbx' for k in ('FBX', 'LOD1', 'LOD2'))]
    clips = sorted((core.STAGE / 'Clips').glob(f'A_{stem}_*.fbx'))
    told = {f'{f.parent.name}/{f.name}': n for f in [*files[1:], *clips]
            if f.is_file() and (n := check_names.private(f))}
    sheet.true('exports name no folder and no user', not told, str(told) if told else '')
    if 'clips' in only:
        found = {f.stem for f in clips}
        sheet.true('clips match the scene actions', found == set(moves), str(sorted(found ^ set(moves))))
        files.extend(f for f in clips if f.stem in moves)
    report['sha256'] = {f.relative_to(core.ROOT).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest()
                        for f in files if f.is_file()}
    return report


def gather():
    """The cast's reports in one file each, once everybody has one."""
    folder = core.ART / 'checks'
    rows = [folder / f'{core.stem(p)}.json' for p in core.PEOPLE]
    if not all(r.is_file() for r in rows):
        return
    data = [json.loads(r.read_text(encoding='utf-8')) for r in rows]
    write(core.ART / 'validation.json', data)
    write(core.ART / 'retarget.json', {'convention': rig_retarget.convention(),
                                       'residents': [d['native']['retarget'] for d in data]})


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, default=lambda v: v.item() if hasattr(v, 'item') else str(v)) + '\n',
                    encoding='utf-8', newline='\n')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids', type=int, nargs='+', required=True)
    ap.add_argument('--only', nargs='+', choices=SECTIONS, default=list(SECTIONS))
    ap.add_argument('--loose', action='store_true')
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
    failed = []
    for i in args.ids:
        sheet = Sheet()
        report = person(i, args.only, sheet)
        path = core.ART / 'checks' / f'{report["asset"]}.json'
        # A partial run renews its own sections and keeps the others.
        old = json.loads(path.read_text(encoding='utf-8')) if path.is_file() and set(args.only) != set(SECTIONS) else {}
        if old:
            # A partial check can reuse a result only for the exact file that
            # produced it. In particular a levels-only run must retain clips.
            for name, expected in old['sha256'].items():
                src = Path(name)
                section = {'FBX': 'fbx', 'GLB': 'glb', 'LOD1': 'levels', 'LOD2': 'levels',
                           'Clips': 'clips', 'rig': 'native'}[src.parent.name]
                if section in args.only and section != 'native':
                    continue
                base = core.ART if section == 'native' else core.STAGE
                current = base / src.parent.name / src.name
                relative = current.relative_to(core.ROOT).as_posix()
                digest = report['sha256'].get(relative)
                if not digest and current.is_file():
                    digest = hashlib.sha256(current.read_bytes()).hexdigest()
                if digest != expected:
                    raise ValueError(f'{src.name} changed since the last check. Run all sections together.')
                report['sha256'][relative] = expected
        limits = {k: v for k, v in old.get('limits', {}).items()} | sheet.rows
        report = {**old, **report, 'limits': limits, 'faults': [k for k, v in limits.items() if not v['ok']]}
        report['passed'] = not report['faults']
        write(path, report)
        print('PASS' if report['passed'] else 'FAIL', report['asset'], *sheet.faults, sep='\n   ', flush=True)
        if sheet.faults:
            failed.append(i)
    gather()
    if failed and not args.loose:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
