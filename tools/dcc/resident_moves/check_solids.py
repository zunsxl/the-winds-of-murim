"""Furniture and carried things for check.py: seats, beds and doors as boxes, and what moves.json says about them."""
import numpy as np

import check_gpu as gpu
from check_figure import finding, leg
from check_gpu import PIXEL, SIZE
from settle import Top

PRESS = .025                                               # metres that thighs and buttocks may press into the top
TOUCH = {'flesh': .010, 'hand': .010, 'gear': .010}        # metres into anything else than the top
PILLOW = .035                                              # metres that a head may sink into a bolster
FOLD = .015                                                # metres that cloth between thigh and seat may lie deeper than the thigh
HOVER = .010                                               # metres
LAP = .075                                                 # metres of coat and skirt between flesh and seat: more, and the coat only hangs down
EXIT = 40.                                                 # mm of visible line along which cloth comes out of a side: less is the tip of a fold
STOOL, BED = .03, .175                                     # metres thick, as strip.py draws them
HOLDS = {'Sit': (0., 1.), 'SitBare': (0., 1.), 'Eat': (0., 1.), 'Sleep': (0., 1.), 'SitDown': (1., 1.), 'SitDownBare': (1., 1.),
         'StandUp': (0., 0.), 'StandUpBare': (0., 0.), 'LieDown': (1., 1.), 'GetUp': (0., 0.)}       # when the seat or bed must carry somebody
LYING = 'LieDown', 'Sleep', 'GetUp'
HALF = {'arm': 40., 'hand': 40., 'Gear': 40., 'Held': 40., '': 75.}      # mm: half as thick as a forearm, a thigh or a head. What sinks deeper into a seat or bed looks cut off


class Solid:
    """A box. role: 'seat', 'bed', 'pillow', 'door' or another name. poses: (frames, 4, 4) or one matrix, for a door that turns."""

    def __init__(self, role, low, high, poses=None):
        self.role, self.low, self.high = role, np.asarray(low, 'd'), np.asarray(high, 'd')
        self.poses = np.eye(4)[None] if poses is None else np.asarray(poses, 'd').reshape(-1, 4, 4)

    def at(self, frame):
        return self.poses[min(frame, len(self.poses) - 1)]

    def mesh(self):
        x = np.array([[a, b, c] for a in (0, 1) for b in (0, 1) for c in (0, 1)], 'd')
        quads = ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))
        tri = np.concatenate([[[4 * k, 4 * k + 1, 4 * k + 2], [4 * k, 4 * k + 2, 4 * k + 3]] for k in range(6)])
        return np.concatenate([(self.low + x * (self.high - self.low))[list(q)] for q in quads]), tri, np.tile(np.array((130, 100, 70), 'u1'), (24, 1))

    def local(self, points, frame):
        m = self.at(frame)
        return (points - m[:3, 3]) @ m[:3, :3]


def seat(top, thick=STOOL):
    """A stool with its four legs under a settle.Top."""
    x, y, z, a, b = top.x, top.y, top.z, top.half_x, top.half_y
    legs = [Solid('leg of the seat', (x + p * (a - .02) - .02, y + q * (b - .02) - .02, 0.), (x + p * (a - .02) + .02, y + q * (b - .02) + .02, z - thick))
            for p in (-1, 1) for q in (-1, 1)]
    return [Solid('seat', (x - a, y - b, z - thick), (x + a, y + b, z)), *legs]


def bed(top, head):
    """A plank bed with its bolster. head: +1 when the head lies to the person's left."""
    x, y, z = top.x, top.y, top.z
    return [Solid('bed', (x - top.half_x, y - top.half_y, z - BED), (x + top.half_x, y + top.half_y, z)),
            Solid('pillow', (x + head * .82 - .062, y - .24, z - .02), (x + head * .82 + .062, y + .24, .592))]


def cut_off(f):
    """Whether a player sees a finding of this file as a fault. Flesh and bolsters give way: up to half of a limb may vanish in them. A gap below somebody
    and cloth that comes out of the side of a seat, bed or door are seen as such."""
    if f['unit'] == 'mm':
        return f['size'] > next(v for k, v in HALF.items() if k in f['pieces'][0]) or f['pieces'][1] not in ('Seat', 'Bed', 'Pillow')
    return f['unit'] != 'mm of line' or not f['pieces'][1].startswith('Pillow')


def furnish(clip, facts, fact):
    """The furniture of a move: "solids" of its entry in moves.json, and the seat or bed under its "top"."""
    clip.solids = [Solid(s['role'], s['low'], s['high'], s.get('poses')) for s in fact.get('solids', ())]
    t = fact.get('top')
    if t:
        clip.top = Top(t['x'], t['y'], t['z'], *t['half'], t.get('yaw', 0.))
        clip.dozes = bool(facts.get('doze'))
        clip.solids += bed(clip.top, facts.get('bed', {}).get('head', 1.)) if t['half'][0] > .5 else seat(clip.top)


def carry(person, clip, fact):
    """Own and shared things: hidden ones, and what rides on a spare joint."""
    from things import THINGS, mask
    masks = {w: {n: mask(person, n, w) for n in person.parts} for w in THINGS}
    clip.aside = tuple(fact['aside']) if isinstance(fact.get('aside'), list) else bool(fact.get('aside'))
    clip.hide = {n: np.any([masks[w][n] for w in THINGS], axis=0) for n in person.parts}
    for joint, what in (fact.get('carry') or {}).items():
        if what in THINGS:
            clip.rides[joint] = masks[what]
        else:
            from strip import shared
            v, tri, rgb = shared(what)
            clip.things.append((what, joint, v + person.rig.at(joint), tri, rgb))


def look(scene, frame, gaps):
    """Skin, gear and cloth against every solid in one frame. gaps: keeps how far somebody sits above the seat."""
    f, out = scene.figure, []
    if not hasattr(scene, 'matter'):
        _sort(scene)
    # Only what comes near any of the solids, the rest of the figure costs time.
    whole, tall = scene.points[:len(f.v)], scene.raw[:len(f.v)]
    corners = np.concatenate([s.mesh()[0] @ s.at(frame)[:3, :3].T + s.at(frame)[:3, 3] for s in scene.clip.solids])
    low, high = corners.min(axis=0) - .01, corners.max(axis=0) + .01
    near = np.flatnonzero(((whole[:, :2] > low[:2]) & (whole[:, :2] < high[:2])).all(axis=1) & (np.minimum(whole[:, 2], tall) < high[2]) & (whole[:, 2] > low[2]) & ~scene.away)
    if not len(near):
        near = np.zeros(1, int)
    x, of_point, matter = whole[near], scene.of_point[near], {k: m[near] for k, m in scene.matter.items()}
    for s in scene.clip.solids:
        soft = s.role in ('seat', 'bed') and scene.clip.top is not None
        true = np.c_[x[:, :2], tall[near]] if soft else x                 # flesh that the surface rule had to lift was too deep
        q = s.local(true, frame)
        inside = ((q > s.low) & (q < s.high)).all(axis=1)
        top, room = s.high[2] - q[:, 2], np.minimum(q - s.low, s.high - q)[:, :2].min(axis=1)
        deep = np.minimum(np.minimum(top, room), q[:, 2] - s.low[2])
        for kind, touch in TOUCH.items():
            if s.role == 'pillow' and kind == 'flesh':
                touch = PILLOW
            # From above flesh may press further in than from a side. Under a seat the game lifts everything down to the ground, a shin too.
            mine = matter[kind] & (inside & (deep > touch) if not (soft and kind == 'flesh') else
                                         (room > TOUCH[kind]) & (top > PRESS))
            if mine.sum() < 3:
                continue
            size = np.where(mine, np.minimum(top, room) if soft and kind == 'flesh' else deep, 0.)
            k = int(size.argmax())
            limit = PRESS if soft and kind == 'flesh' and top[k] <= room[k] else touch
            out.append(finding('seat', frame, scene.best_view(x[k], _way(s, frame, q[k])), (scene.names[of_point[k]], s.role.capitalize()), x[k],
                               1000. * size[k], 1000. * limit, 'mm'))
        now = s.local(x, frame)
        inside = np.zeros(len(whole), bool)
        inside[near] = ((now > s.low) & (now < s.high)).all(axis=1)
        out += _exits(scene, s, frame, whole, inside)
    _hover(scene, frame, whole, tall, gaps)
    return out


def _sort(scene):
    """What each point is made of: flesh with everything that lies on a leg, hands, gear, hanging cloth."""
    f = scene.figure
    scene.of_point = np.zeros(len(f.v), int)
    scene.of_point[f.tri.ravel()] = np.repeat(f.layer, 3)
    hand = np.array([n.startswith('Body hand') for n in f.names])
    flesh = np.array([(g == 'Body' and not n.startswith('Body hand')) or (g == 'cloth' and leg(n)) for n, g in zip(f.names, f.group)])
    cloth = (f.group == 'cloth') & ~flesh
    scene.matter = {k: m[scene.of_point] for k, m in (('flesh', flesh), ('hand', hand), ('gear', np.isin(f.group, ('Gear', 'Held'))), ('cloth', cloth))}
    scene.cloth_tri = f.tri[cloth[f.layer] & ~f.soft & ~scene.away[f.tri].any(axis=1)]


def _way(s, frame, q):
    """The way out of a solid through its nearest side, for the choice of a view."""
    k = int(np.r_[q - s.low, s.high - q].argmin())
    way = np.zeros(3)
    way[k % 3] = -1. if k < 3 else 1.
    return s.at(frame)[:3, :3] @ way


def _exits(scene, s, frame, points, inside):
    """Cloth that enters a seat through its top and comes out of a side or the underside. What hangs into a side from outside stays hidden there
    and is no fault. In a door every line where cloth goes in or out counts."""
    soft = s.role in ('seat', 'bed')
    t = scene.cloth_tri
    some = inside[t].sum(axis=1)
    t = t[(some > 0) & (some < 3)]
    if not len(t):
        return []
    rest = scene.figure.v[:, 2]
    a, b, of = t.ravel(), t[:, [1, 2, 0]].ravel(), np.repeat(np.arange(len(t)), 3)
    cut = inside[a] != inside[b]
    a, b, of = a[cut], b[cut], of[cut]
    a, b = np.where(inside[a], a, b), np.where(inside[a], b, a)                 # a inside, b outside
    start, m = s.local(points[a], frame), s.at(frame)
    way = s.local(points[b], frame) - start
    with np.errstate(divide='ignore', invalid='ignore'):
        share = np.where(way > 1e-9, (s.high - start) / way, np.where(way < -1e-9, (s.low - start) / way, np.inf))
    face = share.argmin(axis=1)
    hit = start + share.min(axis=1)[:, None] * way
    bad = ~((face == 2) & (way[:, 2] > 0.))
    if soft:
        bad &= (rest[b] < rest[a] - 2e-4) & (s.high[2] - hit[:, 2] > PRESS + FOLD)
    row = np.flatnonzero(bad)
    row = row[np.argsort(of[row], kind='stable')]
    two = np.flatnonzero(of[row][1:] == of[row][:-1])
    if not len(two):
        return []
    one, other = row[two], row[two + 1]
    long = 1000. * np.linalg.norm(hit[one] - hit[other], axis=1)
    if long.sum() < EXIT:
        return []
    middle = .5 * (hit[one] + hit[other]) @ m[:3, :3].T + m[:3, 3]
    seen = visible(scene, middle)
    best = max(seen, key=lambda v: long[seen[v]].sum())
    mine = seen[best]
    if long[mine].sum() < EXIT:
        return []
    name = scene.names[np.bincount(scene.of_point[a[one]][mine], long[mine]).argmax()]
    return [finding('seat', frame, list(best), (name, f'{s.role.capitalize()} side'), np.average(middle[mine], axis=0, weights=long[mine]), long[mine].sum(), EXIT, 'mm of line')]


def visible(scene, points, near=.006):
    """{view: mask of the points that nothing hides}."""
    middle, out = scene.middle(), {}
    for view in gpu.VIEWS:
        scene.card.look(view, middle)
        deep = scene.card.depth()
        _, right, top, eye = gpu.camera(view, middle)
        q = points - middle
        col, row = ((q @ e / PIXEL + SIZE / 2).astype(int) for e in (right, top))
        ok = (col >= 0) & (col < SIZE) & (row >= 0) & (row < SIZE)
        z = .5 - q @ eye / gpu.RANGE
        out[view] = ok & (z <= deep[np.clip(row, 0, SIZE - 1), np.clip(col, 0, SIZE - 1)] + near / gpu.RANGE)
    return out


def _hover(scene, frame, points, tall, gaps):
    """Keep how far somebody is above what should carry them. The skin of some ends under their skirt, so cloth close to the bones counts too."""
    clip, rig = scene.clip, scene.rig
    span = HOLDS.get(clip.name)
    t = frame / max(len(clip.worlds) - 1, 1)
    if not span or clip.top is None or not span[0] - 1e-6 <= t <= span[1] + 1e-6:
        return
    at = lambda n: (clip.worlds[frame, rig.ids[n]] @ np.r_[rig.at(n), 1.])[:3]
    flat = np.c_[points[:, :2], tall]
    solid = scene.matter['flesh'] | scene.matter['cloth']
    roles = {s.role: s.high[2] for s in clip.solids}
    rows = []
    if clip.name in LYING and 'bed' in roles and not clip.dozes:
        head = np.isin(scene.figure.names[scene.of_point], ('Body head', 'Hair'))
        rows = [('Chest', 'bed', solid, at('spine_04'), .14, .30), ('Hips', 'bed', solid, at('pelvis'), .14, .30)]
        if 'pillow' in roles:
            rows.append(('Body head', 'pillow', head, at('head'), .16, .30))
    elif clip.name not in LYING or clip.dozes:
        rows = [('Seated body', next((r for r in ('seat', 'bed') if r in roles), None), solid, at('thigh_' + t) + (0., -.03, 0.), .05, .17) for t in 'lr']
    for part, role, mine, bone, wide, low in rows:
        if role is None:
            continue
        if role == 'pillow':                                # the head must meet the bolster, wherever its joint is
            box = next(s for s in clip.solids if s.role == role)
            near = mine & ((flat[:, :2] > box.low[:2]) & (flat[:, :2] < box.high[:2])).all(axis=1)
            gap = float(np.percentile(flat[near, 2], .5)) - roles[role] if near.sum() >= 10 else 1.
            if gap > gaps.get((part, role), (-1.,))[0]:
                gaps[part, role] = gap, frame, (*bone[:2], roles[role])
            continue
        near = mine & (np.linalg.norm(flat[:, :2] - bone[:2], axis=1) < wide) & (flat[:, 2] < bone[2]) & (flat[:, 2] > bone[2] - low)
        if near.sum() < 10:
            continue
        level = lambda some: float(np.percentile(flat[some, 2], 5. if part == 'Seated body' else .5)) - roles[role]
        gap, bare = level(near), near & scene.matter['flesh']
        if (bare & (flat[:, 2] < bone[2] - .06)).sum() >= 10:
            gap = max(gap, level(bare) - LAP)               # cloth carries only what lies close above it
        if gap > gaps.get((part, role), (-1.,))[0]:
            gaps[part, role] = gap, frame, (*bone[:2], roles[role])


def carried(gaps):
    return [finding('seat', frame, [0, 8.] if role in ('bed', 'pillow') else [90, 8.], (part, f'{role.capitalize()} below'), place, 1000. * gap, 1000. * HOVER, 'mm above')
            for (part, role), (gap, frame, place) in gaps.items() if gap > HOVER]
