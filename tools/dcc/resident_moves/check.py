"""Does a movement play without sliding feet and visible clipping? Measures it offline and names the frame and the pieces.

    python -B tools/dcc/resident_moves/check.py --ids 1 2 --moves Sit Eat [--full] [--pictures DIR]
    check_clip(person, clip) -> report                     from Python, with a Clip of your own making

Input: Saved/ResidentMoves/clips/<NN>/<Move>.npz and moves.json as README.md describes them. "Stance" and "Walk" need no file: they are the
delivered ones from check_walk.py, and the reference for everything else. Every third frame is measured, fewer
while somebody hardly moves, and --full takes all.
Feet and joints always use every frame, because they cost nothing.

| Check | What fails |
|---|---|
| slide | A point of the sole that touches the ground moves more than 2 mm against it while the foot is planted |
| scuff | A foot that no interval calls planted slides more than 10 mm along the floor |
| floor | A sole point is deeper than 5 mm in the floor, or a planted sole more than 5 mm above it |
| seen | A patch of an inner layer shows through the cloth that covers it in the stance |
| inside | A hand, sleeve, held thing or load lies deeper in the body or clothes than in the delivered stance and walk |
| grasp | A thing moves and no hand is within 30 mm of it. Broom and bundle need both hands |
| seat | Flesh deeper in a seat, bed or door than it may press, cloth that comes out of its side, or nobody carried by it |
| joint | An elbow or knee bent the wrong way, a wrist or neck beyond its range, a jump between frames |
| stretch | Only a warning: skin pulled past twice their length |

Limits, with the reasons, are in LIMITS. "seen" keeps the rule of check_seen.py: cloth up to 12 mm behind, 9 mm from the edge of the cloth,
and all of the patch that hangs together with it. A view up a hem, into a vent or below a hem is no fault: there the camera sees the inner
side of the cloth, or none. What the delivered stance and walk already show of the same two layers is allowed on top, and reported as "allowed".

Weak points. Pairs that lie either way round in the stance (lapels, the overlap of two panels) are not judged; --layers lists the pairs that are.
Patches in Reference.allowed exist in the delivered walk and stay allowed, so an old fault between the same two layers can hide a new one of the same
size. Hair and small trims only stand in front of things. Cloth deeper than 7 cm behind other cloth is trusted only through its points nearer to it.
Belly against thigh and leg against leg above 15 mm are not looked at closely. A door is measured only if moves.json gives it as "solids".
Unreal's own part (foot lock, aim of a hand at the real door, other seat heights) is not in here.
"""
import argparse
from dataclasses import dataclass, field
import json
from pathlib import Path
import sys
import time

import numpy as np
from scipy import ndimage as nd

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from person import IDS, ROOT, Person  # noqa: E402  first, because it opens the way to pose_rig
import check_walk  # noqa: E402  before the others: it sorts out sys.path
import check_feet  # noqa: E402
import check_figure  # noqa: E402
import check_gpu as gpu  # noqa: E402
import check_solids  # noqa: E402
import under  # noqa: E402
from check_figure import SCRATCH, Figure, Probes, finding, leg  # noqa: E402
from check_gpu import PIXEL, SIZE, VIEWS  # noqa: E402
from check_solids import Solid  # noqa: E402,F401  part of the API

SHOWN = .5
BENDS = 'PickUp', 'PutDown', 'TakeOff', 'PutOn'
CLIPS = ROOT / 'Saved/ResidentMoves/clips'
LIMITS = {
    'slide': 2., 'scuff': 10., 'floor': 5.,                # mm
    'roll': 8., 'roll above': 12.5,                        # mm, the same two while the foot rolls over heel or toes: the delivered walks reach 7.5 and 11.9
    # mm2 of one patch that hangs together. Legs: the raised floor of docs/character-model-standard.md. Everything else: a viewer at 2 m
    # notices about 1 cm2, and the delivered cast itself shows patches of up to that size where trims lie on cloth.
    'seen': {'leg': 300., 'other': 150.},
    # mm deeper than the delivered stance and walk at the same place. A finger is 15 mm thick, so 10 mm hides more than half of it.
    # An elbow or upper arm that is held close sinks into the coat without an edge to see, up to half its thickness: see give(). A wide sleeve is soft.
    'inside': {'fore': 10., 'held': 10., 'gear': 12., 'head': 12., 'thing': 10., 'grip': 14., 'upper': 45., 'sleeve': 25., 'leg': 15.},
    'stretch': {'usual': .2, 'long': .7},                  # percent of the skin, docs/character-model-standard.md, Technical checks
}
SOFT_THING = .025                                          # metres
GRASP = 30.                                                # mm between a thing on the move and the hand that should carry it
SPOTS = 3                                                  # so many probed points together make a finding, about 2 cm2
MARGIN = 1.1                                               # on what the delivered poses show
DEEPEST = .07                                              # metres behind a cloth that count as behind it. What went through has points near it, and farther off the side is a guess


@dataclass
class Clip:
    """One movement. worlds: (frames, joints, 4, 4), without a repeated last frame when it loops."""
    name: str
    worlds: np.ndarray
    loop: bool = False
    kind: str = ''                                         # 'Gait' for walks on the spot
    cycle_cm: float = 0.
    plant: dict = field(default_factory=dict)              # {'l': [[from, to]], 'r': ...} shares of the clip in which the sole stays put
    solids: list = field(default_factory=list)             # Solid(...)
    top: object = None                                     # settle.Top: the seat or bed onto which the game raises cloth
    aside: object = False                                  # True or the share of the clip (from, to) in which hide and rides hold
    hide: dict = field(default_factory=dict)               # {part: mask of points} that are off the body
    rides: dict = field(default_factory=dict)              # {spare joint: {part: mask of points}} own things on a spare joint
    things: list = field(default_factory=list)             # (name, spare joint, points, triangles, colours) shared things

    def off(self, frame):
        """Whether the own load and tools are off the body in a frame."""
        t = frame / max(len(self.worlds) - (not self.loop), 1)
        return self.aside if isinstance(self.aside, bool) else self.aside[0] <= t <= self.aside[1]


def ready(person):
    """The figure of a person with its probes and what the delivered stance and walk show. Kept with the person."""
    if getattr(person, 'checked', None) is None:
        person.checked = Reference(person)
    return person.checked


class Reference:
    PHASES = 34                                            # of the walk

    def __init__(self, person):
        self._measure(person)
        self.figure.play()                                 # the surfaces help while a move plays, not in the delivered poses

    def _measure(self, person):
        self.person, self.figure = person, Figure(person)
        self.probes = Probes(self.figure)
        file = SCRATCH / f'reference_{person.i:02d}.npz'
        stamp = self.figure._stamp() + check_figure.stamp(HERE / 'check.py', HERE / 'check_walk.py')
        self.allowed = {}
        self.usual = np.zeros(len(self.probes.of))
        if file.is_file():
            with np.load(file) as kept:
                if str(kept['stamp']) == stamp:
                    self.allowed, self.usual = {tuple(k): v for k, v in json.loads(str(kept['allowed']))}, kept['usual']
                    self.joints = json.loads(str(kept['joints']))
                    return
        walk, _ = check_walk.walk(person, self.PHASES)
        worlds = np.concatenate((self.figure.stance[None], walk))
        scene = Scene(self, Clip('Reference', worlds))
        deep = np.zeros(len(self.probes.of))
        for world in worlds:
            scene.pose(world)
            deep = np.maximum(deep, scene.depths()[0])
            for p in scene.patches(least=20.):
                k = p['pieces']
                self.allowed[k] = max(self.allowed.get(k, 0.), p['size'])
        self.usual = self.probes.spread(deep)
        self.joints = check_feet.usual_joints(person, worlds)
        np.savez_compressed(file, stamp=stamp, usual=self.usual, allowed=json.dumps([[list(k), v] for k, v in self.allowed.items()]), joints=json.dumps(self.joints))


class Scene:
    """A figure as one clip shows it: things hidden, things on spare joints, furniture that hides what is behind it."""

    def __init__(self, reference, clip, off=False):
        self.reference, self.clip = reference, clip
        f, probes = self.figure, self.probes = reference.figure, reference.probes
        self.rig = f.person.rig
        joints = len(self.rig.names)
        flat = lambda masks: np.concatenate([np.asarray(masks.get(n, np.zeros(len(q.v), bool)), bool) for n, q in f.person.parts.items()])
        ids, w = f.ids.copy(), f.w.copy()
        shown, self.riding = np.zeros(len(f.v), bool), []
        for joint, masks in clip.rides.items() if off else ():
            mine = flat(masks)
            ids[mine], w[mine] = (self.rig.ids[joint], 0, 0, 0), (1., 0., 0., 0.)
            shown |= mine
            self.riding.append((joint, mine))
        away = flat(clip.hide) & ~shown if off else shown
        self.away = away
        v, tri, rgb = [f.v], [f.tri], [f.rgb]
        ids, w = [ids], [w]
        kind, layer = [np.where(away[f.tri].any(axis=1), f.kind | gpu.GONE, f.kind)], [f.layer]
        self.names = list(f.names) + ['']
        blank = len(f.names)
        n, self.thing_tri = len(f.v), []
        self.settles = ~shown
        for name, joint, x, t, c in clip.things:
            self._add(v, tri, rgb, ids, w, kind, layer, x, t + n, c, self.rig.ids[joint], blank)
            self.thing_tri.append((name, joint, np.arange(sum(map(len, tri[:-1])), sum(map(len, tri)))))
            n += len(x)
        for k, s in enumerate(clip.solids):
            x, t, c = s.mesh()
            self._add(v, tri, rgb, ids, w, kind, layer, x, t + n, c, joints + k, blank)
            n += len(x)
        self.v, self.tri = np.concatenate(v), np.concatenate(tri)
        self.kind, self.layer = np.concatenate(kind), np.concatenate(layer)
        over = np.zeros((blank + 1, blank + 1), 'u4')
        over[:blank, :blank] = f.over
        self.level = np.zeros(len(self.v))
        if f.level.any() and clip.name not in ('Stance', 'Walk'):      # those are drawn as delivered. Things go with the hands, furniture stays
            self.level[:len(f.v)] = f.level
            self.level[shown.nonzero()[0]] = -under.HAND
            for _, _, mine in self.thing_tri:
                self.level[np.unique(self.tri[mine])] = -under.HAND
        self.card = gpu.Posed(self.v, np.concatenate(ids), np.concatenate(w), self.tri, self.kind, self.layer, over, np.concatenate(rgb),
                              np.r_[self.settles, np.zeros(len(self.v) - len(f.v), bool)], under.STEP * self.level)
        self.box_joints, self.box_weights = np.concatenate(ids), np.concatenate(w)
        self._probes(probes)
        self.world = None

    @staticmethod
    def _add(v, tri, rgb, ids, w, kind, layer, x, t, c, joint, blank):
        v.append(np.asarray(x, 'd')), tri.append(np.asarray(t, 'i')), rgb.append(np.asarray(c, 'u1'))
        ids.append(np.tile([joint, 0, 0, 0], (len(x), 1))), w.append(np.tile([1., 0., 0., 0.], (len(x), 1)))
        kind.append(np.full(len(t), gpu.SOFT)), layer.append(np.full(len(t), blank))

    def _probes(self, probes):
        gone = (self.kind & gpu.GONE) > 0
        keep = ~gone[probes.of]
        name, of, share, want, usual = [probes.name[keep]], [probes.of[keep]], [probes.share[keep]], [probes.want[keep]], [self.reference.usual[keep]]
        far = ~gone[probes.goals]
        goals, bits, rim = [probes.goals[far]], [probes.bits[far]], [probes.rim[far]]
        B = check_figure.BITS
        body = sum(B[k] for k in ('trunk', 'head', 'leg_l', 'leg_r', 'gear', 'cloth')) | check_figure.SHEET
        for thing, joint, mine in self.thing_tri:
            at, sh = check_figure.scatter(self.v, self.tri[mine], mine, probes.SPACE['thing'])
            arms = {'l': B['arm_l'], 'r': B['arm_r']}
            holds = 'l' if joint.endswith('_l') else 'r' if joint.endswith('_r') else 'lr'
            rows = [('thing', body | sum(arms[t] for t in 'lr' if t not in holds)), ('grip', sum(arms[t] for t in holds))]
            for tag, bit in rows:
                name.append(np.full(len(at), f'{tag}_{thing}'[:12])), of.append(at), share.append(sh)
                want.append(np.full(len(at), bit, 'u4')), usual.append(np.zeros(len(at)))
        # Whose hand carries what: own things on a spare joint and shared ones. Only the distance of these points is read.
        hands = {'l': B['arm_l'], 'r': B['arm_r']}
        self.held_by = []
        for joint, mine in [(j, m) for _, j, m in self.thing_tri] + [(j, np.flatnonzero(m[self.figure.tri].all(axis=1))) for j, m in self.riding]:
            at, sh = check_figure.scatter(self.v, self.tri[mine], mine, .015)
            what = next((n for n, j, m in self.thing_tri if m is mine), 'own things')
            sides = 'l' if joint.endswith('_l') else 'r' if joint.endswith('_r') else 'lr'
            for t in sides:
                tag = f'hold{len(self.held_by)}'
                self.held_by.append((tag, what, joint, t, what in ('Broom', 'Bundle') or len(sides) == 1))
                name.append(np.full(len(at), tag)), of.append(at), share.append(sh)
                want.append(np.full(len(at), hands[t] | 1 << 18, 'u4')), usual.append(np.full(len(at), 9.))
        self.name, self.of, self.share, self.want, self.usual = (np.concatenate(q) for q in (name, of, share, want, usual))
        self.limit = give(np.array([n.split('_')[0] for n in self.name]), np.r_[probes.along[keep], np.ones(len(self.name) - keep.sum())]) / 1000.
        self.goals, self.bits, self.rim = np.concatenate(goals), np.concatenate(bits), np.concatenate(rim)
        # Surfaces in runs of one layer each, with a few points of each to know the box round it in every pose.
        run = self.bits.astype('i8') << 16 | self.layer[self.goals]
        order = np.argsort(run, kind='stable')
        self.goals, self.bits, self.rim, run = self.goals[order], self.bits[order], self.rim[order], run[order]
        self.probe = gpu.Depths(self.card, self.tri[self.of], self.share, self.want, self.tri[self.goals], self.bits, run)
        dots, self.box_start = [], [0]
        for a, b in self.probe.lots['span'][:, :2]:
            own = np.unique(self.tri[self.goals[a:b]])
            _, few = np.unique(np.floor(self.figure.at_stance[own] / .03).astype(int), axis=0, return_index=True)
            dots.append(own[few])
            self.box_start.append(self.box_start[-1] + len(few))
        self.box_dots = np.concatenate(dots)
        self.box_w, self.box_ids, self.box_v = self.box_weights[self.box_dots], self.box_joints[self.box_dots], self.v[self.box_dots]

    def pose(self, world, frame=0):
        """Put the figure into one pose. frame: for furniture that moves."""
        if self.clip.solids:
            world = np.concatenate((world, [s.at(frame) for s in self.clip.solids]))
        self.card.pose(world, self.clip.top)
        self.world = world
        self._points = None

    @property
    def points(self):
        if self._points is None:
            self._points = self.card.points().astype('d')
        return self._points[:, :3]

    @property
    def raw(self):
        """The height of every point before a seat raised it."""
        self.points
        return self._points[:, 3]

    def middle(self):
        k = self.figure.first['Body']
        x = self.points[k:k + len(self.figure.person.parts['Body'].v)]
        return .5 * (x.min(axis=0) + x.max(axis=0))

    def boxes(self, spare=.035):
        """The box round every run of surfaces. spare: the few points lie up to 3 cm apart, so that much more."""
        m = np.einsum('nkij,nk->nij', self.world[self.box_ids][:, :, :3, :], self.box_w)
        x = np.einsum('nij,nj->ni', m[:, :, :3], self.box_v) + m[:, :, 3]
        if self.clip.top:
            x = np.r_[x, np.c_[x[:, :2], np.maximum(x[:, 2], self.clip.top.z)]].reshape(2, -1, 3)
            low, high = x.min(axis=0), x.max(axis=0)
        else:
            low = high = x
        start = self.box_start[:-1]
        return np.minimum.reduceat(low, start) - spare, np.maximum.reduceat(high, start) + spare

    def bones(self):
        """Points along the bones in this pose, and which of them belong to arms."""
        at = lambda n: (self.world[self.rig.ids[n]] @ np.r_[self.rig.at(n), 1.])[:3]
        arms = [(f'{a}_{t}', f'{b}_{t}') for t in 'lr' for a, b in (('upperarm', 'lowerarm'), ('lowerarm', 'hand'))]
        rows = [('pelvis', 'spine_03'), ('spine_03', 'spine_05'), ('spine_05', 'neck_01'), ('neck_01', 'head'), ('pelvis', 'thigh_l'), ('pelvis', 'thigh_r')]
        rows += [(f'{a}_{t}', f'{b}_{t}') for t in 'lr' for a, b in (('thigh', 'calf'), ('calf', 'foot'))]
        share = np.linspace(0., 1., 7)[:, None]
        return np.concatenate([at(a) + share * (at(b) - at(a)) for a, b in rows + arms]), np.repeat([False] * len(rows) + [True] * len(arms), 7)

    def depths(self):
        """(how deep every probe lies in metres, the triangle that it is measured from)."""
        wind, solid, a, cloth, side, b = self.probe.measure(*self.boxes())
        self.away_mm = 1000. * np.where(wind > .5, 0., solid)
        self.wind = wind
        in_solid = np.where((wind > .5) & (a >= 0), solid, 0.)
        in_cloth = np.where((side < -.6) & (cloth < DEEPEST) & (b >= 0) & ~self.rim[b], cloth, 0.)
        # Behind the cloth is where the bones are. At an open front or a fold the side of the cloth alone can mislead.
        some = np.flatnonzero(in_cloth > .004)
        if len(some):
            q = (self.points[self.tri[self.of[some]]] * self.share[some][:, :, None]).sum(axis=1)
            c = self.points[self.tri[self.goals[b[some]]]].mean(axis=1)
            bones, limb = self.bones()
            to = bones[None] - c[:, None]
            sleeve = (self.bits[b[some]] & (check_figure.BITS['sleeve_l'] | check_figure.BITS['sleeve_r'])) > 0
            far = np.linalg.norm(to, axis=2) + 9. * (sleeve[:, None] != limb[None])      # a sleeve has its arm inside, everything else trunk and legs
            to = to[np.arange(len(some)), far.argmin(axis=1)]
            in_cloth[some[((q - c) * to).sum(axis=1) < 0.]] = 0.
        return np.maximum(in_solid, in_cloth), np.where(in_solid >= in_cloth, a, b)

    def patches(self, least=None, views=VIEWS):
        """What shows through the cloth above it, one entry per patch that hangs together, least mm2 and more."""
        least = least or min(LIMITS['seen'].values())
        out, middle = [], self.middle()
        for view in views:
            many, sure = self.card.look(view, middle)
            if many * PIXEL ** 2 * 1e6 < least or sure < 3:
                continue
            col, row, start, front, back, deep = self.card.hits(many)
            left, low = col.min(), row.min()
            grid = np.zeros((row.max() - low + 1, col.max() - left + 1), bool)
            grid[row - low, col - left] = True
            lab = nd.label(grid, structure=np.ones((3, 3)))[0][row - low, col - left]
            size, begun = np.bincount(lab) * PIXEL ** 2 * 1e6, np.bincount(lab, start)
            for k in np.flatnonzero((size >= least) & (begun >= 3)):
                spot = lab == k
                often = np.bincount(self.layer[front[spot]] * len(self.names) + self.layer[back[spot]]).argmax()
                out.append({'view': list(view), 'pieces': (self.names[often // len(self.names)], self.names[often % len(self.names)]), 'size': float(size[k]),
                            'place': self._place(view, middle, col[spot].mean(), row[spot].mean(), np.median(deep[spot]))})
        return out

    @staticmethod
    def _place(view, middle, col, row, deep):
        _, right, top, eye = gpu.camera(view, middle)
        return middle + (col + .5 - SIZE / 2) * PIXEL * right + (row + .5 - SIZE / 2) * PIXEL * top - (deep - .5) * gpu.RANGE * eye

    def best_view(self, place, way):
        """The camera that looks most directly at a place from outside."""
        eyes = np.array([gpu.camera(v, place)[3] for v in VIEWS])
        return list(VIEWS[int((eyes @ way).argmax())])

    def clearest_view(self, place):
        """The camera with the least in front of a place."""
        middle, hidden = self.middle(), []
        for view in VIEWS:
            self.card.look(view, middle)
            deep = self.card.depth()
            _, right, top, eye = gpu.camera(view, middle)
            q = np.asarray(place) - middle
            col, row = (int(np.clip(q @ e / PIXEL + SIZE / 2, 3, SIZE - 4)) for e in (right, top))
            hidden.append((.5 - q @ eye / gpu.RANGE - np.median(deep[row - 3:row + 4, col - 3:col + 4])) * gpu.RANGE)
        return list(VIEWS[int(np.argmin(hidden))])


def bare_leg(pieces):
    """A leg through cloth that hangs over it. Skin through its own trousers or boots is judged like any other pair."""
    return leg(pieces[0]) and not leg(pieces[1])


def seen_limit(pieces):
    return LIMITS['seen']['leg' if bare_leg(pieces) else 'other']


def allowance(pieces, allowed):
    """What the delivered poses already show. A leg gets nothing on top: the raised floor counts from zero."""
    return 0. if bare_leg(pieces) and allowed.get(pieces, 0.) <= LIMITS['seen']['leg'] else MARGIN * allowed.get(pieces, 0.)


def look_seen(scene, frame, allowed):
    out = []
    for p in scene.patches():
        more = allowance(p['pieces'], allowed)
        limit = seen_limit(p['pieces']) + more
        if p['size'] > limit:
            out.append(finding('seen', frame, p['view'], p['pieces'], p['place'], p['size'], limit, 'mm2', allowed=round(more)))
    return out


def give(kind, along):
    """The limit in mm of a kind of point. On an arm it grows from the middle of the forearm to the elbow and on to the shoulder."""
    limit = np.full(len(along), 1e6)
    for k, most in LIMITS['inside'].items():
        limit[kind == k] = most
    fore, upper = LIMITS['inside']['fore'], LIMITS['inside']['upper']
    ramp = upper - (upper - fore) * along / .6
    limit = np.where(np.isin(kind, ('fore', 'sleeve')), np.maximum(limit, ramp), limit)
    return np.where(kind == 'upper', upper - 20. * along, limit)


def look_inside(scene, frame):
    deep, near = scene.depths()
    level = scene.level[scene.tri].mean(axis=1)
    # What went in no deeper than the surfaces step apart is not seen. Half of it, because one looks along the cloth as well.
    much = deep - scene.usual - SHOWN * under.STEP * np.clip(level[scene.goals[near]] - level[scene.of], 0., None)
    out = []
    limit = scene.limit
    bad = np.flatnonzero(much > limit)
    if not len(bad):
        return out
    what = scene.layer[scene.goals[near[bad]]]
    own = scene.layer[scene.of[bad]]
    called = lambda k, j: scene.names[k] or str(scene.name[bad[j]]).split('_', 1)[1]
    for key in {(a, b) for a, b in zip(scene.name[bad], what)}:
        mine = np.flatnonzero((scene.name[bad] == key[0]) & (what == key[1]))
        if len(mine) < SPOTS:
            continue
        j = mine[much[bad[mine]].argmax()]
        k = bad[j]
        if scene.names[key[1]] == 'Bundle' or str(key[0]).endswith('Bundle'):
            if much[k] < SOFT_THING:                           # a bundle of cloth gives way under hands and against a chest
                continue
        place = (scene.points[scene.tri[scene.of[k]]] * scene.share[k][:, None]).sum(axis=0)
        c = scene.points[scene.tri[scene.goals[near[k]]]]
        way = np.cross(c[1] - c[0], c[2] - c[0])
        out.append(finding('inside', frame, scene.best_view(place, way), (called(own[j], j), scene.names[key[1]]), place, 1000. * deep[k],
                           1000. * (limit[k] + scene.usual[k]), 'mm', points=len(mine)))
    return out


def look_grasp(scene, frame):
    """Things that move although no hand is near. Call it after look_inside()."""
    out, clip, rig = [], scene.clip, scene.rig
    last = len(clip.worlds) - 1
    near = {}
    for tag, what, joint, t, alone in scene.held_by:
        mine = scene.name == tag
        if not mine.any():
            continue
        k = np.flatnonzero(mine)[scene.away_mm[mine].argmin()]
        place = (scene.points[scene.tri[scene.of[k]]] * scene.share[k][:, None]).sum(axis=0)
        a, b = clip.worlds[max(frame - 1, 0), rig.ids[joint]], clip.worlds[min(frame + 1, last), rig.ids[joint]]
        still = np.linalg.norm((b - a) @ np.linalg.solve(clip.worlds[frame, rig.ids[joint]], np.r_[place, 1.])) < .003
        if clip.kind != 'Gait' and still and (joint == 'ik_hand_gun' or what == 'own things'):
            continue                                       # it stands on the floor
        near.setdefault((what, joint), []).append((scene.away_mm[k], t, place, alone))
    for (what, joint), rows in near.items():
        far = max(rows, key=lambda r: r[0]) if rows[0][3] else min(rows, key=lambda r: r[0])
        if far[0] > GRASP:
            out.append(finding('grasp', frame, [0, 8.], (what, f'Hand {far[1]}'), far[2], far[0], GRASP, 'mm away'))
    return out


def worst(found):
    """One entry per check and pair of pieces, the worst first, with the frames it shows in."""
    groups = {}
    for f in found:
        key = f['check'], tuple(f['pieces'])
        groups.setdefault(key, []).append(f)
    out = []
    for some in groups.values():
        top = max(some, key=lambda f: f['size'] / max(f['limit'], 1e-6))
        out.append({**top, 'frames': sorted({f['frame'] for f in some})})
    return sorted(out, key=lambda f: -f['size'] / max(f['limit'], 1e-6))


def check_clip(person, clip, every=3, pictures=None, checks=('feet', 'seen', 'inside', 'seat', 'joint', 'stretch')):
    """{passed, findings, warnings, ...} of one clip. every: 1 measures all frames. pictures: a folder for a crop of each finding."""
    start = time.perf_counter()
    reference = ready(person)
    count = len(clip.worlds)
    frames = sampled(person, clip, every)
    found, warnings, notes, stretch = [], [], [], 0.
    if 'feet' in checks:
        rows, more = check_feet.feet(person, clip, LIMITS)
        found += rows
        notes += more
    if 'joint' in checks:
        found += check_feet.joints(person, clip, reference.joints)
    scenes = {}
    if any(k in checks for k in ('seen', 'inside', 'seat', 'stretch')):
        rows, more, stretch = posed(reference, clip, frames, checks, scenes)
        found += rows
        warnings += more
    # A wrist bent too far is worth knowing, but it is neither sliding nor clipping. Elbows, knees and jumps still fail.
    strained = [f for f in found if f['check'] == 'joint' and f['pieces'][1] == 'range' and f['pieces'][0].startswith('wrist')]
    warnings += worst(strained)
    rows = worst([f for f in found if not any(f is g for g in strained)])
    for f in [r for r in rows if r['check'] in ('inside', 'grasp')][:6] if scenes else ():
        scene = scenes[bool(clip.off(f['frame']))]
        scene.pose(clip.worlds[f['frame']], f['frame'])
        f['view'] = scene.clearest_view(f['place'])
    out = {'id': person.i, 'key': person.key, 'move': clip.name, 'passed': not rows, 'findings': [{**r} for r in rows], 'warnings': warnings,
           'notes': notes, 'frames': count, 'measured': len(frames), 'stretch_percent': round(stretch, 3)}
    if pictures and scenes:
        import check_pictures
        check_pictures.save(scenes, out, Path(pictures))
    out['seconds'] = round(time.perf_counter() - start, 2)
    return out


def posed(reference, clip, frames, checks, scenes):
    """(findings, warnings, worst stretch) of what needs the body in its pose. Fills scenes: with the things on the body, and without."""
    found, warnings, gaps, stretch = [], [], {}, 0.
    for k in frames:
        off = bool(clip.off(k))
        if off not in scenes:
            scenes[off] = Scene(reference, clip, off)
        scene = scenes[off]
        scene.pose(clip.worlds[k], k)
        if 'seen' in checks:
            found += look_seen(scene, k, reference.allowed)
        if 'inside' in checks:
            found += look_inside(scene, k) + look_grasp(scene, k)
        if 'seat' in checks and clip.solids:
            found += check_solids.look(scene, k, gaps)
        if 'stretch' in checks:
            now, at = check_figure.stretched(reference.figure, scene.points)
            if now > stretch:
                stretch, where = now, (k, at)
    limit = LIMITS['stretch']['long' if clip.name == 'Walk' or clip.kind == 'Gait' else 'usual']
    if stretch > limit:
        warnings.append(finding('stretch', where[0], None, ('Body',), where[1], stretch, limit, 'percent'))
    return found + check_solids.carried(gaps), warnings, stretch


def sampled(person, clip, every):
    """The frames to measure: every third or so, less where somebody hardly moves (under 6 mm at any joint since the last one)."""
    count = len(clip.worlds)
    frames = sorted({*range(0, count, every), *(() if clip.loop else (count - 1,))})
    if every == 1:
        return frames
    out, x = frames[:1], clip.worlds[:, :, :3, :3] * .1    # a turn moves something 10 cm away from the joint
    at = np.einsum('fnij,nj->fni', clip.worlds[:, :, :3, :3], person.rig.head) + clip.worlds[:, :, :3, 3]
    for k in frames[1:]:
        moved = np.linalg.norm(at[k] - at[out[-1]], axis=1).max() + np.linalg.norm(x[k] - x[out[-1]], axis=1).max()
        if moved > .006 or bool(clip.off(k)) != bool(clip.off(out[-1])):
            out.append(k)
    return out


def load(person, move):
    """The Clip of one move: the delivered ones by formula, everything else from the files of clips.py."""
    if move == 'Stance':
        return Clip('Stance', check_walk.stance(person)[None], plant={'l': [[0., 1.]], 'r': [[0., 1.]]})
    folder = CLIPS / f'{person.i:02d}'
    facts = json.loads((folder / 'moves.json').read_text(encoding='utf-8')) if (folder / 'moves.json').is_file() else {'moves': {}}
    if move == 'Walk' and not (folder / 'Walk.npz').is_file():
        worlds, cycle = check_walk.walk(person)
        return Clip('Walk', worlds, True, 'Gait', cycle, {'l': [[0., check_walk.DOWN]], 'r': [[.5, .5 + check_walk.DOWN]]})
    if move not in facts['moves']:
        raise FileNotFoundError(f'{folder / "moves.json"} does not name {move}')
    fact = facts['moves'][move]
    worlds = worlds_from(person, folder / f'{move}.npz')
    loop = bool(fact.get('loop'))
    if loop and len(worlds) > 2 and np.abs(worlds[0] - worlds[-1]).max() < 1e-5:
        worlds = worlds[:-1]                               # the last key repeats the first
    clip = Clip(move, worlds, loop, fact.get('kind', ''), fact.get('cycleCm', 0.), fact.get('plant', {}))
    check_solids.furnish(clip, facts, fact)
    check_solids.carry(person, clip, fact)
    if move in BENDS:                                      # the game spreads the ground there, see SpreadGround in MurimResidentActorMoves.cpp
        clip.top = check_solids.Top(0., 0., -.004, 1.5, 1.5)
    return clip


def worlds_from(person, file):
    """Joint motions from the turns (w x y z, armature axes, after the parent) and moves of a clip file."""
    with np.load(file) as data:
        q, moves = data['turns'].astype('d'), data['moves'].astype('d')
    q = q / np.linalg.norm(q, axis=2, keepdims=True)
    w, x, y, z = q.transpose(2, 0, 1)
    turns = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                      [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                      [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]]).transpose(2, 3, 0, 1)
    rig = person.rig
    out = np.zeros((len(q), len(rig.names), 4, 4))
    own = np.tile(np.eye(4), (len(q), len(rig.names), 1, 1))
    own[:, :, :3, :3] = turns
    own[:, :, :3, 3] = rig.head + moves - np.einsum('fnij,nj->fni', turns, rig.head)
    for i in rig.order:
        out[:, i] = out[:, rig.parent[i]] @ own[:, i] if rig.parent[i] >= 0 else own[:, i]
    return out


def moves_of(i):
    """The moves that have a file, after the two delivered ones."""
    file = CLIPS / f'{i:02d}/moves.json'
    return ['Stance', 'Walk'] + ([m for m in json.loads(file.read_text(encoding='utf-8'))['moves'] if m not in ('Stance', 'Walk')] if file.is_file() else [])


def line(f):
    """One finding as text."""
    view = f"from {f['view'][0]:.0f}/{f['view'][1]:.0f}" if f['view'] else ''
    many = f" in {len(f['frames'])} frames" if len(f.get('frames', ())) > 1 else ''
    return f"{f['check']:7s} frame {f['frame']:3d}{many} {view}: {' <> '.join(f['pieces'])}, {f['size']:g} {f['unit']} (limit {f['limit']:g}) at {tuple(f['place'])}"


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--ids', type=int, nargs='+', default=list(IDS))
    parser.add_argument('--moves', nargs='+')
    parser.add_argument('--full', action='store_true', help='every frame')
    parser.add_argument('--pictures')
    parser.add_argument('--layers', action='store_true', help='list what covers what, and the pairs that are not judged')
    parser.add_argument('--most', type=int, default=6, help='findings to print per clip')
    args = parser.parse_args()
    good = True
    for i in args.ids:
        person = Person(i)
        if args.layers:
            check_figure.describe(ready(person).figure)
            continue
        for move in args.moves or moves_of(i):
            r = check_clip(person, load(person, move), 1 if args.full else 3, args.pictures)
            good &= r['passed']
            print(f"{'ok  ' if r['passed'] else 'FAIL'} {i:02d} {person.key} {move}, {r['measured']} of {r['frames']} frames, {r['seconds']} s", flush=True)
            for f in r['findings'][:args.most] + r['warnings']:
                print('     ' + line(f))
            if len(r['findings']) > args.most:
                print(f"     and {len(r['findings']) - args.most} more")
            for n in r['notes']:
                print('     note: ' + n)
    sys.exit(not good)


if __name__ == '__main__':
    main()
