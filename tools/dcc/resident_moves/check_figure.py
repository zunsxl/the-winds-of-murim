"""A resident prepared for check.py: which layer every triangle belongs to, what covers what in the stance, and which points to probe.

Layers. The skin with its sculpted clothes splits by limb (Body trunk, head, arm_l, hand_l, leg_l ...). A garment is one layer by its
piece name, a sleeve of it another one. Gear is one layer by its group (back, belt_l) and one for each hand that holds something.

Which side of a cloth is the outer one, and which layer covers which, comes from the delivered stance and holds in every pose:
a ray that goes into B through its outer side and meets A before it leaves B again says that B covers A.
"""
import hashlib
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.spatial import cKDTree

import check_gpu as gpu
import slim
from check_gpu import COVER, GONE, OUTER, SOFT, VIEWS
from person import PEOPLE, ROOT
from person import SOFT as SOFT_PARTS

SCRATCH = ROOT / 'Saved/ResidentMoves/check_scratch'
HERE = Path(__file__).resolve().parent
TRIMS = ('fray', 'stitch', 'lacing', 'holes', 'stud', 'rivet', 'cape lace', 'straw cape', 'straw at', 'tassel', ' pin', 'hitch', 'knot end')
THIN = ('tail', 'knot', 'cord', 'rope', 'strap', 'sling', 'thong', 'ring', 'loop', 'tie', 'tongue', 'hoop', 'lashing')      # nothing can hide behind these
CAPES = 'cape', 'mantle', 'hood', 'coil', 'scarf'            # an arm may be under them
ON_THE_LEG = 'trouser', 'wrap top', 'ankle wrap', 'boot', 'garter'
# What a probed point can be measured against. Cloth over an arm (a cape) is apart, because an arm belongs under it.
BITS = {k: 1 << j for j, k in enumerate(('trunk', 'head', 'arm_l', 'arm_r', 'leg_l', 'leg_r', 'gear', 'held_l', 'held_r', 'cloth', 'cape', 'sleeve_l', 'sleeve_r', 'thing'))}
SOLID, SHEET = 1 << 16, 1 << 17
COVERS_MM2, SURE = 600., 4.                                # over all views together, and how much oftener than the other way round


def finding(check, frame, view, pieces, place, size, limit, unit, **more):
    return {'check': check, 'frame': int(frame), 'view': view, 'pieces': [str(p) for p in pieces], 'place': [round(float(k), 3) for k in place],
            'size': round(float(size), 1), 'limit': round(float(limit), 1), 'unit': unit, **more}


def leg(name):
    """Whether a viewer takes this layer for a leg."""
    return name.startswith('Body leg') or any(k in name.lower() for k in ON_THE_LEG)


def limbs(rig):
    """For every joint the part of the body it moves: trunk, head, arm_l, leg_r ... and whether it is a hand or forearm."""
    out = []
    for i, name in enumerate(rig.names):
        k = i
        while rig.names[k].startswith(('aux_', 'cloth_', 'ik_', 'interaction', 'center')) and rig.parent[k] >= 0:
            k = rig.parent[k]
        n = rig.names[k]
        tail = n[-2:]
        if n.startswith(('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky')):
            out.append(('arm' if n.startswith('upperarm') else 'fore' if n.startswith('lowerarm') else 'hand') + tail)
        elif n.startswith(('thigh', 'calf', 'foot', 'ball')):
            out.append(('foot' if n.startswith(('foot', 'ball')) else 'leg') + tail)
        else:
            out.append('head' if n.startswith(('neck', 'head')) else 'trunk')
    return np.array(out)


def weld(v):
    _, k = np.unique(np.round(v, 5), axis=0, return_inverse=True)
    return k.reshape(-1)


class Figure:
    """The arrays of one person, all parts in one list of points and triangles, and the same on the graphics card."""

    def __init__(self, person):
        self.person = person
        rig = person.rig
        parts = person.parts
        self.first, n = {}, 0
        for name, q in parts.items():
            self.first[name], n = n, n + len(q.v)
        join = lambda tag: np.concatenate([getattr(q, tag) for q in parts.values()])
        self.v, self.ids, self.w, self.rgb = join('v'), join('ids'), join('w'), join('rgb')
        self.tri = np.concatenate([q.tri + self.first[k] for k, q in parts.items()])
        self.part = np.concatenate([np.full(len(q.tri), j) for j, q in enumerate(parts.values())])
        self.part_names = list(parts)
        self.point_part = np.concatenate([np.full(len(q.v), j) for j, q in enumerate(parts.values())])
        self.held = np.concatenate([q.held for q in parts.values()]).astype('i')
        limb = limbs(rig)
        self.limb_names, of = np.unique(limb, return_inverse=True)
        share = np.zeros((n, len(self.limb_names)))
        ids, w = self.ids.copy(), self.w.copy()
        for name, (which, old, much, *_) in getattr(person, 'delivered', {}).items():       # cloth joints change how a skirt moves, not what it is
            ids[self.first[name] + which], w[self.first[name] + which] = 0, 0.
            ids[self.first[name] + which, :old.shape[1]], w[self.first[name] + which, :old.shape[1]] = old, much
        for k in range(self.ids.shape[1]):
            np.add.at(share, (np.arange(n), of[ids[:, k]]), w[:, k])
        self.share = share                                  # of each point in each limb
        self.limb = self.limb_names[share[self.tri].sum(axis=1).argmax(axis=1)]
        self._layers()
        self.stance = person.start().world().copy()
        self.at_stance = self.skin(self.stance)
        file = SCRATCH / f'figure_{person.i:02d}.npz'
        stamp = self._stamp()
        kept = np.load(file) if file.is_file() else {}
        if str(kept['stamp']) == stamp if 'stamp' in kept else False:
            outer, self.over = kept['outer'], kept['over']
        else:
            outer = self._outward()
        outer = outer & ~self.lining                        # it is the inner side of the coat, wherever one sees it
        self.kind = self.soft * SOFT + outer * OUTER + (outer & self.covers) * COVER
        if 'over' not in self.__dict__:
            self.over = self._order()
            SCRATCH.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(file, stamp=stamp, outer=outer, over=self.over)
        self.level = np.zeros(len(self.v))                 # steps back from the camera, none in the delivered poses
        self.card = gpu.Posed(self.v, self.ids, self.w, self.tri, self.kind, self.layer, self.over, self.rgb)
        self.gone = np.zeros(len(self.tri), bool)

    def play(self):
        """What the surfaces do while a move plays: garments step back behind each other (under.py), legs draw in under a long closed skirt (slim.py)."""
        import under
        self.level = under.of(self)
        if self.person.i in slim.HEM:
            slim.slim(self.person)
            self.v = np.concatenate([q.v for q in self.person.parts.values()])
        self.card = gpu.Posed(self.v, self.ids, self.w, self.tri, self.kind, self.layer, self.over, self.rgb, back=under.STEP * self.level)

    def _stamp(self):
        h = hashlib.sha256()
        for f in (PEOPLE / f'{self.person.i:02d}.npz', HERE / 'check_figure.py', HERE / 'check_gpu.py'):
            h.update(f.read_bytes())
        h.update(self.person.parts['Body'].v.tobytes())    # hidden.py may have shrunk it
        return h.hexdigest()

    def skin(self, world, points=None):
        ids, w, v = (self.ids, self.w, self.v) if points is None else (self.ids[points], self.w[points], self.v[points])
        m = np.einsum('nkij,nk->nij', world[ids][:, :, :3, :], w)
        return np.einsum('nij,nj->ni', m[:, :, :3], v) + m[:, :, 3]

    def _layers(self):
        """layer: a number per triangle. names, group ('Body', 'cloth', 'gear', 'soft') and limb of each layer. soft: only stands before things."""
        label = np.empty(len(self.tri), dtype=object)
        soft = np.zeros(len(self.tri), bool)
        k = 0
        for name, q in self.person.parts.items():
            mine = slice(k, k + len(q.tri))
            k += len(q.tri)
            limb = self.limb[mine]
            if name in SOFT_PARTS:
                label[mine], soft[mine] = name, True
            elif name == 'Body':
                label[mine] = np.char.add('Body ', np.char.replace(np.char.replace(limb.astype(str), 'foot', 'leg'), 'fore', 'arm'))
            elif name == 'Equipment':
                held = q.held[q.tri[:, 0]]
                group = np.array([p.split('/')[0] for p in q.pieces])[q.piece[q.tri[:, 0]]]
                label[mine] = np.where(held == 1, 'Held l', np.where(held == 2, 'Held r', np.char.add('Gear ', group.astype(str))))
            else:
                piece = np.array(q.pieces)[q.piece[q.tri[:, 0]]].astype(str)
                arm = np.array([s.startswith(('arm', 'fore', 'hand')) for s in limb])
                label[mine] = np.where(arm, np.char.add(piece, np.array([' > arm' + s[-2:] for s in limb])), piece)
                small = np.char.lower(piece)
                soft[mine] = np.any([np.char.find(small, t) >= 0 for t in TRIMS], axis=0)
        self.names, self.layer = np.unique(label.astype(str), return_inverse=True)
        self.layer = self.layer.reshape(-1)
        self.soft = soft
        self.group = np.array([n.split()[0] if n.startswith(('Body', 'Gear', 'Held')) else 'soft' if n in SOFT_PARTS else 'cloth' for n in self.names])
        # Where a layer belongs: the trunk with legs and head, or one arm.
        self.side = np.array([n[-1] if n.startswith(('Body arm', 'Body hand', 'Held')) or ' > arm' in n else '' for n in self.names])
        self.lining = np.array(['lining' in n.lower() for n in self.names])[self.layer]
        self.covers = ~soft & np.isin(self.group, ('Body', 'cloth'))[self.layer]

    def _outward(self):
        """Whether a triangle lies on the outer sheet of its cloth. Everything of the skin and the gear does."""
        out = np.ones(len(self.tri), bool)
        body = self.part == self.part_names.index('Body')
        cloth = (self.group[self.layer] == 'cloth')
        if not cloth.any():
            return out
        x, tri = self.at_stance, self.tri
        face = np.cross(x[tri[:, 1]] - x[tri[:, 0]], x[tri[:, 2]] - x[tri[:, 0]])
        size = np.linalg.norm(face, axis=1)
        n = face / np.maximum(size, 1e-15)[:, None]
        mid = x[tri].mean(axis=1)
        mine = np.flatnonzero(cloth)
        side = self.side[self.layer]
        score = np.zeros(len(tri))
        for s in ('', 'l', 'r'):
            ask, have = mine[side[mine] == s], np.flatnonzero(body & (side == s))
            if len(ask) and len(have):
                far, near = cKDTree(mid[have]).query(mid[ask], workers=4)
                score[ask] = (n[ask] * n[have[near]]).sum(axis=1) * np.clip(1.4 - far / .15, .15, 1.)
        # A ray from the inner sheet of a tube meets the other wall.
        hit = self._ahead(mid[mine] + n[mine] * 2e-4, n[mine], mine)
        score[mine] += np.where(hit < .5, -.45, .35)
        # Neighbours on the same sheet agree. A sharp rim separates the two sheets.
        k = weld(x)
        t = k[tri[mine]]
        edge = np.sort(np.concatenate((t[:, :2], t[:, 1:], t[:, [2, 0]])), axis=1)
        who = np.tile(np.arange(len(mine)), 3)
        key = edge[:, 0].astype('i8') * (k.max() + 1) + edge[:, 1]
        s = np.argsort(key, kind='stable')
        same = np.flatnonzero(key[s][1:] == key[s][:-1])
        a, b = who[s][same], who[s][same + 1]
        good = (n[mine[a]] * n[mine[b]]).sum(axis=1) > .3
        a, b = a[good], b[good]
        area = np.maximum(size[mine], 1e-10)
        m = coo_matrix((np.ones(2 * len(a)), (np.r_[a, b], np.r_[b, a])), shape=(len(mine), len(mine))).tocsr()
        own, value = score[mine] * area, score[mine] * area
        total = area.copy()
        for _ in range(60):
            value, total = own + .95 * (m @ value) / 3., area + .95 * (m @ total) / 3.
        out[mine] = value / total > 0.
        return out

    def _ahead(self, start, way, of):
        """Metres to the first triangle of the same layer along a ray."""
        gl = gpu.Card.get().gl
        code = '''#version 460
layout(local_size_x=64) in;
layout(std430, binding=0) readonly buffer A { vec4 s[]; }; layout(std430, binding=1) readonly buffer B { vec4 d[]; };
layout(std430, binding=2) readonly buffer C { vec4 c[]; }; layout(std430, binding=3) writeonly buffer D { float o[]; };
uniform uint first; uniform uint count;
void main(){ uint i = first + gl_GlobalInvocationID.x; if(i >= count) return; vec3 q = s[i].xyz, w = d[i].xyz; float best = 1e9;
 uint from = uint(s[i].w), to = uint(d[i].w);
 for(uint t = from; t < to; t++){ vec3 a = c[3u * t].xyz, e = c[3u * t + 1u].xyz - a, f = c[3u * t + 2u].xyz - a, h = cross(w, f); float g = dot(e, h);
  if(abs(g) < 1e-14) continue; float r = 1. / g; vec3 z = q - a; float u = r * dot(z, h); if(u < 0. || u > 1.) continue;
  vec3 y = cross(z, e); float v = r * dot(w, y); if(v < 0. || u + v > 1.) continue; float l = r * dot(f, y); if(l > 1e-5 && l < best) best = l; }
 o[i] = best; }'''
        program = gl.compute_shader(code)
        order = np.argsort(self.layer[of], kind='stable')
        lay = self.layer[of][order]
        lo, hi = np.searchsorted(lay, lay, 'left'), np.searchsorted(lay, lay, 'right')
        corners = np.c_[self.at_stance[self.tri[of[order]]].reshape(-1, 3), np.zeros(3 * len(of))]
        buffers = [gl.buffer(np.ascontiguousarray(b, 'f4').tobytes()) for b in (np.c_[start[order], lo], np.c_[way[order], hi], corners)] + [gl.buffer(reserve=4 * len(of))]
        for k, b in enumerate(buffers):
            b.bind_to_storage_buffer(k)
        program['count'].value = len(of)
        for k in range(0, len(of), 8192):
            program['first'].value = k
            program.run(128)
            gl.finish()
        out = np.empty(len(of))
        out[order] = np.frombuffer(buffers[3].read(), 'f4')
        for b in buffers:
            b.release()
        return out

    def _order(self):
        """(layers, layers) 1 where the first covers the second in the stance."""
        count = len(self.names)
        card = gpu.Posed(self.v, self.ids, self.w, self.tri, self.kind, self.layer)
        card.pose(self.stance)
        middle = self.middle(self.at_stance)
        seen, self.shown = np.zeros((count, count)), np.zeros(count)
        half, size = 1., 512
        outer, body = (self.kind & OUTER) > 0, (self.group == 'Body')[self.layer]
        for view in VIEWS:
            tri, front, deep = card.layers_along(view, middle, size=size, half=half)
            self.shown += np.bincount(self.layer[tri[0][tri[0] >= 0]], minlength=count)
            for i in range(len(tri) - 1):
                b = tri[i]
                go = np.flatnonzero((b >= 0) & front[i])
                go = go[outer[b[go]] & self.covers[b[go]]]
                b = b[go]
                lay, skin, start = self.layer[b], body[b], deep[i][go]
                live = np.ones(len(go), bool)
                for j in range(i + 1, len(tri)):
                    a = tri[j][go]
                    live &= a >= 0
                    if not live.any():
                        break
                    q = np.where(a >= 0, a, 0)
                    mine = np.where(skin, body[q], self.layer[q] == lay)
                    live &= ~(mine & ~front[j][go] & outer[q]) & (deep[j][go] - start < .35)
                    good = live & ~mine & front[j][go] & outer[q]
                    np.add.at(seen, (lay[good], self.layer[q[good]]), 1)
        seen *= 1e6 * (2. * half / size) ** 2
        over = (seen > COVERS_MM2) & (seen > SURE * seen.T)
        a, b = np.meshgrid(np.arange(count), np.arange(count), indexing='ij')           # a covers b
        cloth, skin = self.group == 'cloth', self.group == 'Body'
        over &= (cloth | skin)[a] & np.isin(self.group, ('Body', 'cloth', 'Gear'))[b]
        # A sleeve covers its own arm. The trunk's cloth may cover an arm too (a cape), an arm never covers the trunk.
        # So does a cape only if a good part of the arm is under it: a sash that happens to hang in front of a hand is none.
        share = seen / np.maximum(seen.max(axis=0) + self.shown * 1e6 * (2. * half / size) ** 2, 1.)[None]
        over &= (self.side[a] == self.side[b]) | ((self.side[a] == '') & cloth[a] & (share > .15))
        # Gear is under cloth only if it is hidden there. What hangs from a belt or is half tucked in comes and goes.
        over &= (self.group[b] != 'Gear') | (share > .9)
        # Two trouser legs or a leg and the other one cover each other only by the way one happens to look.
        over &= ~(np.array([_leg(n) for n in self.names])[a] & np.array([_leg(n) for n in self.names])[b] & (_tail(self.names)[a] != _tail(self.names)[b]))
        self.seen = seen
        return over.astype('u4')

    def middle(self, points):
        """Where the cameras look: the middle of the skin."""
        k = self.first['Body']
        x = points[k:k + len(self.person.parts['Body'].v)]
        return .5 * (x.min(axis=0) + x.max(axis=0))


def _leg(name):
    return name.startswith(('Body leg', 'Trouser leg'))


def _tail(names):
    return np.array([n[-1] for n in names])


class Probes:
    """Points on hands, sleeves, held things, gear and feet, and the surfaces they are measured against."""

    SPACE = {'gear': .02, 'thing': .008, 'leg': .012, 'sleeve': .012, 'upper': .015, 'head': .015}
    HUG = .015                                             # metres: a sleeve that lies nearer to the arm counts as the arm

    def __init__(self, figure):
        f = self.figure = figure
        x, tri = f.at_stance, f.tri
        limb, side, group = f.limb, f.side[f.layer], f.group[f.layer]
        outer = (f.kind & OUTER) > 0
        mid = x[tri].mean(axis=1)
        rig = f.person.rig
        name = np.full(len(tri), '', dtype='<U8')
        for t in 'lr':
            arm = (group == 'Body') & (side == t)
            low = arm & np.isin(limb, ('fore_' + t, 'hand_' + t))
            name[low] = 'fore_' + t
            root = rig.posed('upperarm_' + t)
            name[arm & ~low & (np.linalg.norm(mid - root, axis=1) > .14)] = 'upper_' + t
            cloth = np.flatnonzero((group == 'cloth') & (side == t) & outer & ~f.soft)
            if len(cloth) and arm.any():
                far, near = cKDTree(mid[arm]).query(mid[cloth])
                lower = low[np.flatnonzero(arm)[near]]
                name[cloth] = np.where(~lower, np.where(np.linalg.norm(mid[cloth] - root, axis=1) > .14, 'upper_' + t, ''), np.where(far > self.HUG, 'sleeve_' + t, 'fore_' + t))
            name[(group == 'Held') & (side == t)] = 'held_' + t
        name[group == 'Gear'] = 'gear'
        name[(group == 'Body') & (limb == 'head')] = 'head'
        for t in 'lr':
            name[(group == 'Body') & np.isin(limb, ('leg_' + t, 'foot_' + t))] = 'leg_' + t
        # What each kind of point is measured against.
        sums = lambda *k: sum(BITS[q] for q in k)
        legs = ('leg_l', 'leg_r')
        want = {'gear': sums('trunk', 'head', *legs, 'cloth') | SHEET, 'head': sums('gear', 'held_l', 'held_r'), 'leg_l': sums('leg_r')}
        for t, u in ('lr', 'rl'):
            want['fore_' + t] = sums('trunk', 'head', 'arm_' + u, *legs, 'gear', 'held_' + u, 'cloth', 'sleeve_' + u) | SHEET
            want['sleeve_' + t] = sums('trunk', 'head', 'arm_' + u, *legs, 'gear', 'cloth') | SHEET
            want['upper_' + t] = sums('trunk', 'head', *legs, 'gear')
            want['held_' + t] = sums('trunk', 'head', 'arm_l', 'arm_r', *legs, 'gear', 'held_' + u, 'cloth') | SHEET
        rows = []
        for k, bits in want.items():
            at, share = scatter(x, tri[name == k], np.flatnonzero(name == k), self.SPACE.get(k.split('_')[0], .008))
            rows.append((np.full(len(at), k), at, share, np.full(len(at), bits, 'u4')))
        self.name, self.of, self.share, self.want = (np.concatenate(q) for q in zip(*rows))
        # How far along the arm a point sits: 0 at the elbow, 1 at the wrist, below 0 on the upper arm. See give() in check.py.
        self.place = (x[tri[self.of]] * self.share[:, :, None]).sum(axis=1)
        self.along = np.ones(len(self.of))
        for t in 'lr':
            mine = np.flatnonzero(np.isin(self.name, ('fore_' + t, 'upper_' + t, 'sleeve_' + t)))
            shoulder, elbow, wrist = (rig.posed(f'{k}_{t}') for k in ('upperarm', 'lowerarm', 'hand'))
            q = self.place[mine]
            down = np.clip((q - elbow) @ (wrist - elbow) / ((wrist - elbow) ** 2).sum(), 0., 1.)
            up = np.clip((q - elbow) @ (shoulder - elbow) / ((shoulder - elbow) ** 2).sum(), 0., 1.)
            self.along[mine] = np.where(np.char.startswith(self.name[mine], 'upper'), -up, down)
        # The surfaces.
        bits = np.zeros(len(tri), 'u4')
        skin = group == 'Body'
        for k in ('trunk', 'head'):
            bits[skin & (limb == k)] = BITS[k]
        for t in 'lr':
            bits[skin & (side == t)] = BITS['arm_' + t]
            bits[skin & np.isin(limb, ('leg_' + t, 'foot_' + t))] = BITS['leg_' + t]
            bits[(group == 'Held') & (side == t)] = BITS['held_' + t]
        bits[group == 'Gear'] = BITS['gear']
        bits[bits > 0] |= SOLID
        thin = np.array([any(q in n.lower() for q in THIN) for n in f.names])[f.layer]
        sheet = (group == 'cloth') & outer & ~f.soft & ~thin
        arms = np.flatnonzero(np.isin(f.group, ('Body', 'cloth')) & (f.side != ''))
        cape = (f.over[:, arms].any(axis=1) | np.array([any(q in n.lower() for q in CAPES) for n in f.names]))[f.layer]
        bits[sheet & (side == '')] = np.where(cape, BITS['cape'], BITS['cloth'])[sheet & (side == '')] | SHEET
        for t in 'lr':
            bits[sheet & (side == t)] = BITS['sleeve_' + t] | SHEET
        self.goals = np.flatnonzero(bits)
        self.bits = bits[self.goals]
        self.rim = self._rims(sheet)[self.goals]

    def _rims(self, sheet):
        """Triangles at the edge of an outer sheet. A point beyond the edge is nearest to them, and there is no telling inside from outside."""
        f = self.figure
        mine = np.flatnonzero(sheet)
        out = np.zeros(len(f.tri), bool)
        if len(mine):
            k = weld(f.at_stance)
            t, lay = k[f.tri[mine]], f.layer[mine].astype('i8')
            edge = np.sort(np.concatenate((t[:, :2], t[:, 1:], t[:, [2, 0]])), axis=1).astype('i8')
            key = (np.tile(lay, 3) * (k.max() + 1) + edge[:, 0]) * (k.max() + 1) + edge[:, 1]
            _, back, count = np.unique(key, return_inverse=True, return_counts=True)
            dots = np.unique(edge[count[back] == 1])
            out[mine] = np.isin(t, dots).any(axis=1)
        return out

    def spread(self, depth, reach=.015):
        """The largest value among the neighbours of the same kind in the stance."""
        out = depth.copy()
        for k in np.unique(self.name):
            mine = np.flatnonzero(self.name == k)
            if not depth[mine].any():
                continue
            pairs = cKDTree(self.place[mine]).query_pairs(max(reach, 1.5 * self.SPACE.get(k.split('_')[0], .008)), output_type='ndarray')
            for a, b in ((0, 1), (1, 0)):
                np.maximum.at(out, mine[pairs[:, a]], depth[mine[pairs[:, b]]])
        return out


def scatter(x, tri, number, space):
    """Points on triangles, about one in every cube of the given size: (numbers of the triangles, shares of their corners)."""
    if not len(tri):
        return np.zeros(0, 'i8'), np.zeros((0, 3))
    c = x[tri]
    long = np.max([np.linalg.norm(c[:, k] - c[:, k - 1], axis=1) for k in range(3)], axis=0)
    parts = np.clip(np.ceil(long / space), 1, 400).astype(int)
    of, share = [], []
    for n in np.unique(parts):
        mine = np.flatnonzero(parts == n)
        i, j = np.meshgrid(np.arange(n), np.arange(n), indexing='ij')
        ok = i + j < n
        s = np.c_[i[ok] + 1 / 3., j[ok] + 1 / 3.] / n
        s = np.c_[s, 1. - s.sum(axis=1)]
        of.append(np.repeat(mine, len(s)))
        share.append(np.tile(s, (len(mine), 1)))
    of, share = np.concatenate(of), np.concatenate(share)
    at = (c[of] * share[:, :, None]).sum(axis=1)
    _, keep = np.unique(np.floor(at / space).astype(int), axis=0, return_index=True)
    return number[of[keep]], share[keep]


def stamp(*files):
    h = hashlib.sha256()
    for f in files:
        h.update(Path(f).read_bytes())
    return h.hexdigest()


def stretched(figure, points):
    """(percent of the skin on edges pulled past twice their length, the middle of it), by the rule of strain() in shuangjin_npc/verify.py."""
    if not hasattr(figure, 'lengths'):
        t = figure.tri[figure.part == figure.part_names.index('Body')]
        v = figure.v
        figure.skin_tri = t
        figure.lengths = np.linalg.norm(v[t] - v[np.roll(t, -1, axis=1)], axis=2)
        figure.areas = np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1)
    c = points[figure.skin_tri]
    now = np.linalg.norm(c - np.roll(c, -1, axis=1), axis=2)
    torn = ((now > 2. * figure.lengths) & (now - figure.lengths > .004)).any(axis=1)
    if not torn.any():
        return 0., np.zeros(3)
    return float(100. * figure.areas[torn].sum() / figure.areas.sum()), np.median(c[torn].mean(axis=1), axis=0)


def describe(figure):
    """Print what covers what."""
    print(f'{figure.person.i:02d} {figure.person.key}')
    for k, n in enumerate(figure.names):
        if figure.over[k].any():
            print(f"  {n} covers {', '.join(figure.names[figure.over[k] > 0])}")
