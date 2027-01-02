"""Lines where two surfaces cut each other, as a player sees them. What check.py uses to tell a fault from a view.

    lines(posed, who, view, middle, which) -> Lines      every pixel edge at which one drawn surface goes into another
    Watch(scene).gather(view, middle), then .faults(...)  what of it a player sees as a fault in one frame

A border between two things on the screen is one of three. At the silhouette of a limb, at a hem and at the rim of a sleeve one of the two
ENDS there: nothing of it goes on beside the border. That is how things look that lie on each other or open to a view. Where they CUT each
other, both go on: right beside the border each lies a hair behind the other. Only the third kind is a fault, and it needs no names for it.
The surfaces are the drawn ones, so what under.py moves back along the line of sight is measured where the player sees it.
"""
from dataclasses import dataclass

import moderngl
import numpy as np
from scipy import ndimage as nd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import check_gpu as gpu
from check_figure import finding
from check_gpu import PIXEL, SIZE

CLOSE = .012                                               # metres: how far behind each other two surfaces lie one pixel from their common line, both sides together
HEM, DIP = 6, .06                                          # pixels (1 cm) that both must go on behind each other, and metres that they may lie apart there
DIPS = .25                                                 # how much of a line counts where they do not
AT_ONCE = 3000                                             # so many of them come with the first read
SLOTS = 16                                                 # views whose hollow() is read together
MANY = 60000                                               # pixel edges a picture may report
SHOWN = 'cut', 'hole', 'blotch'                            # the checks of this file, all of them faults that a player sees
BRIEF, LONG = .2, 120.                                                                                    # seconds and mm: a line that is gone sooner must be so long
NOBODY = 0xffff                                            # hair, stitches, frays: they cross everything

# The nearest surface behind the front one that belongs to whom the neighbour pixel shows.
BESIDE = '''#version 460
layout(std430, binding=5) readonly buffer F { uint kind[]; };
layout(std430, binding=16) readonly buffer Q { uint who[]; }; layout(std430, binding=18) readonly buffer S { uint which[]; };
uniform usampler2D front; uniform sampler2D deep; uniform ivec2 go; uniform float most;
layout(location=0) out uint o;
void main(){ ivec2 at = ivec2(gl_FragCoord.xy); uint a = texelFetch(front, at, 0).x, b = texelFetch(front, at + go, 0).x;
 if(a == 0u || b == 0u) discard; uint me = which[gl_PrimitiveID], w = who[b - 1u]; if(w == who[a - 1u] || w != who[me] || w == 0xffffu || who[a - 1u] == 0xffffu) discard;
 float z = texelFetch(deep, at, 0).x; if((kind[me] & 8u) != 0u || gl_FragCoord.z <= z || gl_FragCoord.z > z + most) discard;
 o = me + 1u; }'''

MEET = '''#version 460
#define HITS 60000u
layout(local_size_x=16, local_size_y=16) in;
layout(std430, binding=9) buffer J { uint many; uint a_; uvec2 b_; uvec4 hits[]; };
uniform usampler2D front; uniform sampler2D deep; uniform usampler2D ahead; uniform sampler2D ahead_z; uniform usampler2D before; uniform sampler2D before_z;
uniform ivec2 go; uniform float range; uniform float near;
void main(){ ivec2 p = ivec2(gl_GlobalInvocationID.xy), q = p + go; if(q.x >= textureSize(front, 0).x || q.y >= textureSize(front, 0).y) return;
 if(texelFetch(ahead, p, 0).x == 0u || texelFetch(before, q, 0).x == 0u) return;
 float zp = texelFetch(deep, p, 0).x, zq = texelFetch(deep, q, 0).x;
 float one = (texelFetch(ahead_z, p, 0).x - zp) * range, two = (texelFetch(before_z, q, 0).x - zq) * range;
 if(one + two > near) return;
 uint k = atomicAdd(many, 1u); if(k < HITS) hits[k] = uvec4(uint(p.x) | uint(p.y) << 12 | uint(go.y) << 24, texelFetch(front, p, 0).x - 1u, texelFetch(front, q, 0).x - 1u, floatBitsToUint(zp)); }'''


# For every edge that MEET has found: does each of the two still go on a centimetre further behind the other? Bit 26 the first, bit 27 the second.
REACH = '''#version 460
layout(local_size_x=64) in;
layout(std430, binding=9) buffer J { uint many; uint a_; uvec2 b_; uvec4 hits[]; };
layout(std430, binding=16) readonly buffer Q { uint who[]; };
uniform usampler2D front; uniform usampler2D ahead; uniform usampler2D before; uniform ivec2 go; uniform int deep_in; uniform uint total;
uint at(ivec2 p){ uint t = texelFetch(front, p, 0).x; return t == 0u ? 0xfffffu : who[t - 1u]; }
void main(){ uint k = gl_GlobalInvocationID.x; if(k >= total) return; uint x = hits[k].x; if((x >> 24 & 1u) != uint(go.y)) return;
 ivec2 p = ivec2(x & 4095u, x >> 12 & 4095u), a = p - (deep_in - 1) * go, b = p + deep_in * go; uint one = who[hits[k].y], two = who[hits[k].z];
 if(at(b) == one || texelFetch(before, b, 0).x != 0u) x |= 1u << 26;
 if(at(a) == two || texelFetch(ahead, a, 0).x != 0u) x |= 1u << 27;
 hits[k].x = x; }'''

# The inside of the skin, seen where nothing hides it: the body is hollow and open under a skirt.
HOLLOW = '''#version 460
layout(std430, binding=9) buffer J { uvec4 sums[]; };
uniform sampler2D deep; uniform int slot;
void main(){ if(gl_FrontFacing) discard;
 ivec2 at = ivec2(gl_FragCoord.xy); if(gl_FragCoord.z > texelFetch(deep, at, 0).x + 1e-6) discard;
 atomicAdd(sums[slot].x, 1u); atomicAdd(sums[slot].y, uint(at.x)); atomicAdd(sums[slot].z, uint(at.y)); atomicAdd(sums[slot].w, uint(gl_FragCoord.z * 4096.)); }'''


@dataclass
class Lines:
    """One row per pixel edge. col, row from below. a, b: triangles on both sides. deep: as in check_gpu.
    through: whether both go on behind each other for a centimetre. Where a hem or a strap only dips in with its edge, one of them does not."""
    col: np.ndarray
    row: np.ndarray
    a: np.ndarray
    b: np.ndarray
    deep: np.ndarray
    through: np.ndarray


def _tools(card):
    if not hasattr(card, 'beside'):
        card.beside = card.gl.program(vertex_shader=gpu.VERTEX, fragment_shader=BESIDE)
        card.meet, card.reach = card.gl.compute_shader(MEET), card.gl.compute_shader(REACH)
        card.hollow = card.gl.program(vertex_shader=gpu.VERTEX, fragment_shader=HOLLOW)
        card.hollows = card.gl.buffer(reserve=16 * SLOTS)
        card.meetings = card.gl.buffer(reserve=16 + 16 * MANY)
    return card.beside, card.meet


def lines(posed, who, view, middle, which, worth=None):
    """posed: check_gpu.Posed right after look() from the same view. who: buffer with a number per triangle. which: the triangles that can take part.
    worth: from Lines whether it is worth finding out what goes through. Without it that is always done."""
    card, gl = posed.card, posed.card.gl
    beside, meet = _tools(card)
    if not hasattr(posed, 'draw_beside'):
        index = gl.buffer(np.ascontiguousarray(posed.tri[which], 'i4').tobytes())
        posed.which_beside = gl.buffer(which.astype('u4').tobytes())
        posed.draw_beside = gl.vertex_array(beside, [(posed.p, '4f', 'p'), (posed.back, '1f', 'u')], index)
    m, _, _, eye = gpu.camera(view, middle)
    beside['m'].write(m.T.astype('f4').tobytes())
    beside['eye'].write(eye.astype('f4').tobytes())
    beside['top'].value, beside['span'].value = posed.bench
    _, ids, deep = card.board('front')
    posed.kind.bind_to_storage_buffer(5)
    who.bind_to_storage_buffer(16)
    posed.which_beside.bind_to_storage_buffer(18)
    card.meetings.write(b'\0' * 16)
    card.meetings.bind_to_storage_buffer(9)
    gl.disable(moderngl.CULL_FACE)

    def draw(go, steps, most):
        for name, sign in (('ahead', 1), ('before', -1)):
            board = card.board(name)
            board[0].use()
            board[0].clear(depth=1.)
            ids.use(0), deep.use(1)
            beside['front'].value, beside['deep'].value, beside['most'].value, beside['go'].value = 0, 1, most, (sign * steps * go[0], sign * steps * go[1])
            posed.draw_beside.render()
        ids.use(0), deep.use(1)
        for k, name in enumerate(('ahead', 'before')):
            card.board(name)[1].use(2 + 2 * k), card.board(name)[2].use(3 + 2 * k)

    for go in ((1, 0), (0, 1)):
        draw(go, 1, 1.)
        for k, name in enumerate(('front', 'deep', 'ahead', 'ahead_z', 'before', 'before_z')):
            meet[name].value = k
        meet['go'].value, meet['range'].value, meet['near'].value = go, gpu.RANGE, CLOSE
        meet.run(SIZE // 16, SIZE // 16)
        gl.memory_barrier()
    few = 0

    def told():
        nonlocal few
        a = np.frombuffer(card.meetings.read(16 + 16 * max(few, AT_ONCE)), 'u4').reshape(-1, 4)      # one read, because every read waits for the card
        few = min(int(a[0, 0]), MANY)
        if few > len(a) - 1:
            a = np.frombuffer(card.meetings.read(16 + 16 * few), 'u4').reshape(-1, 4)
        a = a[1:few + 1]
        return Lines((a[:, 0] & 4095).astype('i8'), (a[:, 0] >> 12 & 4095).astype('i8'), a[:, 1].astype('i8'), a[:, 2].astype('i8'), a[:, 3].copy().view('f4'), (a[:, 0] >> 26 & 3) == 3)

    found = told()
    if not few or worth and not worth(found):
        return found
    reach = card.reach
    for go in ((1, 0), (0, 1)):
        draw(go, HEM, DIP / gpu.RANGE)
        reach['front'].value, reach['ahead'].value, reach['before'].value = 0, 2, 4
        reach['go'].value, reach['deep_in'].value, reach['total'].value = go, HEM, few
        reach.run((few + 63) // 64)
        gl.memory_barrier()
    return told()


# What makes a line a fault. The measure is its length in mm, less where both sides look alike: a dark fold in dark cloth is seen from nobody's distance.
SEEN = 40.                                                 # mm of plainly visible line, the same as check_solids.EXIT: at 2 m that is 1.1 degrees, half a thumb at arm's length
CUT_OFF = 15.                                              # mm where a limb lies too deep in something as well: the width of a finger that ends at a knee
BLOTCH = 100.                                              # mm of plain border between layers that a seat or bed presses to one height, 2.5 times SEEN: they flicker through each other
FLECK = 300.                                               # mm2: a smaller patch of a layer between others that lie as low is a fleck, if one of them goes all round it
DYE = 5.                                                   # and dE between the dyes alone, without light and shade: two panels of one coat stay one coat
FAR, FAR_DYE, FAR_LONG = 20., 15., 100.                    # the same for what one finds in the whole figure at 6 m, and mm of such a line: SEEN under nearly the same angle
FAR_PATCH, FAR_HOLE, FAR_DEEP = 2000., 5000., 30.          # mm2 of something that ought to be hidden, mm2 of the hollow body, mm that a limb is gone in something
DIFFERS = 8.                                               # CIE dE between the drawn colours on both sides from which a player tells them apart. A crease in one dye has less
ISLAND = 1.55                                              # times as long as it is wide: a ragged line, or one that comes back to where it began, runs round a patch
TOUCH, MOSTLY = .010, .3                                   # metres and share: cloth of which so much lies so near to another in the stance lies on it
JOIN = 3                                                   # pixels between parts of one line
SLIVER = .005                                              # metres that must show of both sides along a line. A strip of lining between belt and coat is no more than an outline
ROUND = 8                                                  # pixels round a line whose colours are compared (1.4 cm)
RIM = .03                                                  # metres from the end of a sleeve: there an arm leaves it, and touching is no cut
BAND = 6                                                   # pixels on each side of a line in which that is measured
FOREARM = 30.                                              # mm, the limits of check.give() below which a point sits well past the elbow
AROUND = .15                                               # metres on the screen between a depth that was measured and the line that shows it
AS_DELIVERED = 1.5                                         # a line between two things that cut each other in the delivered stance or walk as well must be so much longer
HOLE = 2000.                                               # mm2 of the inside of the hollow body on top of what the delivered poses show. Backs of folds reach 800, a look up a skirt in bed 7000 and more
MANHATTAN = 4. / np.pi                                     # pixel edges along a slanted line are more than its length


class Things:
    """Who is who in a scene: a number and a name per layer, shared thing and piece of furniture, and how they lie to each other in the stance."""

    def __init__(self, scene):
        f = scene.figure
        n = len(f.tri)
        who = np.full(len(scene.tri), NOBODY, 'u4')
        who[:n] = np.where((scene.kind[:n] & gpu.SOFT) > 0, NOBODY, scene.layer[:n])
        self.names = [str(k) for k in f.names]
        group = list(f.group)
        for name, _, mine in scene.thing_tri:
            who[mine] = len(self.names)
            self.names.append(name), group.append('Held')
        at = len(scene.tri) - 12 * len(scene.clip.solids)
        for s in scene.clip.solids:
            who[at:at + 12] = len(self.names)
            self.names.append(s.role), group.append('solid')
            at += 12
        self.who, self.group, self.named = who, np.array(group), np.r_[np.array([NOBODY], 'u4'), who]
        self.buffer = scene.card.card.gl.buffer(who.tobytes())
        self.hull = np.flatnonzero((f.group[f.layer] == 'Body') & (f.limb == 'trunk') & ((scene.kind[:n] & gpu.GONE) == 0))    # sleeves, boots and hats may show their inside
        count = len(self.names)
        self.over, self.near = np.zeros((count, count), bool), np.zeros((count, count), bool)
        k = len(f.names)
        self.over[:k, :k] = (f.over > 0) | (f.over.T > 0)
        self.near[:k, :k] = lying(f)
        # An arm and the sleeves and cuffs on it, and where these end.
        side, body = np.r_[np.array(f.side), [''] * (count - k)], self.group == 'Body'
        own = (side[:, None] == side[None]) & (side != '')[:, None]
        self.sleeve = own & ((body[:, None] & (self.group == 'cloth')[None]) | (body[None] & (self.group == 'cloth')[:, None]))
        self.end = np.zeros(len(scene.tri), bool)
        self.end[:n] = ends(f)
        self.limb = np.zeros((count, count), bool)         # a forearm and its own hand never rest on each other
        for side in 'lr':
            if f'Body arm_{side}' in self.names and f'Body hand_{side}' in self.names:
                a, b = self.names.index(f'Body arm_{side}'), self.names.index(f'Body hand_{side}')
                self.limb[a, b] = self.limb[b, a] = True
        colour = np.concatenate([f.rgb] + [t[4] for t in scene.clip.things] + [s.mesh()[2] for s in scene.clip.solids])
        self.rgb = colour[scene.tri].mean(axis=1) / 255.
        self.inner = np.zeros(len(scene.tri), bool)
        self.inner[:n] = (scene.kind[:n] & (gpu.SOFT | gpu.OUTER)) == 0
        self.part = np.flatnonzero((who != NOBODY) & ((scene.kind & gpu.GONE) == 0))

    def contact(self, a, b):
        """Whether two things may touch: a hand, tool or limb and something that does not cover it in the stance."""
        firm = np.isin(self.group, ('Body', 'Held'))
        return (firm[a] | firm[b]) & ~self.over[a, b] & ~self.near[a, b] & ~self.limb[a, b]


def ends(figure):
    """Triangles of sleeves and cuffs that lie within RIM of an edge of their outer side."""
    if not hasattr(figure, 'sleeve_ends'):
        out = np.zeros(len(figure.tri), bool)
        side = np.array(figure.side)[figure.layer]
        cloth = np.flatnonzero((figure.group[figure.layer] == 'cloth') & (side != '') & ((figure.kind & gpu.OUTER) > 0))
        if len(cloth):
            from check_figure import weld
            k = weld(figure.at_stance)
            t = k[figure.tri[cloth]]
            for layer in np.unique(figure.layer[cloth]):
                mine = np.flatnonzero(figure.layer[cloth] == layer)
                edge = np.sort(np.concatenate((t[mine][:, :2], t[mine][:, 1:], t[mine][:, [2, 0]])), axis=1).astype('i8')
                one, count = np.unique(edge[:, 0] * (k.max() + 1) + edge[:, 1], return_counts=True)
                dots = np.unique(np.r_[one[count == 1] // (k.max() + 1), one[count == 1] % (k.max() + 1)])
                if len(dots):
                    place = np.zeros((k.max() + 1, 3))
                    place[k] = figure.at_stance
                    far = cKDTree(place[dots]).query(figure.at_stance[figure.tri[cloth[mine]]].mean(axis=1), distance_upper_bound=RIM)[0]
                    out[cloth[mine[np.isfinite(far)]]] = True
        figure.sleeve_ends = out
    return figure.sleeve_ends


def lying(figure):
    """(layers, layers) whether two layers of cloth or skin lie on each other in the stance."""
    if not hasattr(figure, 'lies'):
        x, count = figure.at_stance[figure.tri].mean(axis=1), len(figure.names)
        mine = [np.flatnonzero((figure.layer == k) & ((figure.kind & gpu.SOFT) == 0)) for k in range(count)]
        tree = [cKDTree(x[m]) if len(m) else None for m in mine]
        box = [(x[m].min(axis=0) - TOUCH, x[m].max(axis=0) + TOUCH) if len(m) else None for m in mine]
        out = np.zeros((count, count), bool)
        for a in range(count):
            for b in range(count):
                if a == b or not len(mine[a]) or not len(mine[b]) or (box[a][0] > box[b][1]).any() or (box[b][0] > box[a][1]).any():
                    continue
                some = x[mine[a][::max(1, len(mine[a]) // 400)]]
                out[a, b] = np.isfinite(tree[b].query(some, distance_upper_bound=TOUCH)[0]).mean() > MOSTLY
        # Sleeve and body of one jacket are one cloth, whatever their layers are called.
        base = np.array([n.split(' > ')[0] for n in figure.names])
        figure.lies = out | out.T | ((base[:, None] == base[None]) & (np.array(figure.group) == 'cloth')[:, None])
    return figure.lies


def tones(points, tri, rgb, eye):
    """What colour the preview gives to triangles, see check_gpu.SHOW_F."""
    c = points[tri]
    n = np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-15)[:, None]
    n = np.where((n @ eye)[:, None] < 0., -n, n)
    lamp = eye + np.array((.35, 0., .75))
    return rgb ** .7 * (.35 + .25 * n[:, 2] + .7 * np.maximum(0., n @ lamp / np.linalg.norm(lamp)))[:, None]


def lab(rgb):
    """CIE L*a*b* of display colours from 0 to 1."""
    rgb = np.clip(rgb, 0., 1.)
    flat = np.where(rgb > .04045, ((rgb + .055) / 1.055) ** 2.4, rgb / 12.92)
    xyz = flat @ np.array(((.4124, .2126, .0193), (.3576, .7152, .1192), (.1805, .0722, .9505))) / (.9505, 1., 1.089)
    f = np.where(xyz > .008856, np.cbrt(xyz), 7.787 * xyz + 16. / 116.)
    return np.stack((116. * f[..., 1] - 16., 500. * (f[..., 0] - f[..., 1]), 200. * (f[..., 1] - f[..., 2])), axis=-1)


SPOTS = np.array([(x, y) for x in range(-ROUND, ROUND + 1, 2) for y in range(-ROUND, ROUND + 1, 2) if x * x + y * y <= ROUND * ROUND])


def contrast(scene, view, e, pick, eye, island):
    """For the chosen edges the difference (dE) between what the picture shows of both things round them, and that of their dyes. Of a thing of which
    next to nothing shows there is no telling, unless it is a patch by itself."""
    t = scene.things
    ids = front(scene, view)[np.clip(e.row[pick][:, None] + SPOTS[:, 1], 0, SIZE - 1), np.clip(e.col[pick][:, None] + SPOTS[:, 0], 0, SIZE - 1)].astype('i8') - 1
    some, back = np.unique(ids, return_inverse=True)
    colour, dye = np.zeros((len(some), 3)), np.zeros((len(some), 3))
    real = some >= 0
    colour[real] = lab(tones(scene.points, scene.tri[some[real]], t.rgb[some[real]], eye))
    dye[real] = lab(t.rgb[some[real]])
    back, who = back.reshape(ids.shape), np.where(ids >= 0, t.who[ids], NOBODY)
    masks = [who == own[:, None] for own in (t.who[e.a[pick]], t.who[e.b[pick]])]
    count = [m.sum(axis=1) for m in masks]
    out = []
    for kind in (colour, dye):
        one, two = (np.einsum('nkc,nk->nc', kind[back], m) / np.maximum(c, 1)[:, None] for m, c in zip(masks, count))
        out.append(np.where(np.minimum(*count) >= np.where(island, 1, 3), np.linalg.norm(one - two, axis=1), 0.))
    return out


def cuts(scene, view, middle, least=None):
    """Lines of one view that a player can see, one entry per line that hangs together. Call it right after card.look(view, middle).
    least: mm of line between two things that are worth a look. Without it half of what can become a fault."""
    t = scene.things
    solid = t.group == 'solid'

    def sort(e):
        """(which edges are worth a look, their pairs as one number, the two things, mm that their pair needs)"""
        a, b = t.who[e.a].astype('i8'), t.who[e.b].astype('i8')
        low, high = np.minimum(a, b), np.maximum(a, b)
        key = low * 4096 + high
        # Inside of an open hem or sleeve things may lie as they like, and a bolster on its bed.
        good = ~(t.inner[e.a] | t.inner[e.b]) & ~(solid[low] & solid[high]) & ~(t.sleeve[low, high] & (t.end[e.a] | t.end[e.b]))
        need = np.where(t.contact(low, high), .5 * CUT_OFF, .5 * SEEN) if least is None else np.full(len(key), least)
        if len(key):
            _, back = np.unique(key, return_inverse=True)
            good &= np.bincount(back, good)[back] * PIXEL * 1000. / MANHATTAN >= need
        return good, key, low, high, need

    e = lines(scene.card, t.buffer, view, middle, t.part, lambda e: sort(e)[0].any())
    good, key, low, high, need = sort(e)
    if not good.any():
        return []
    pick = np.flatnonzero(good)
    # Parts that hang together: edges of one pair no further apart than JOIN pixels.
    at = np.c_[e.col[pick], e.row[pick]].astype('d')
    near = cKDTree(at).query_pairs(1.5 * JOIN, output_type='ndarray')
    near = near[key[pick][near[:, 0]] == key[pick][near[:, 1]]]
    count, part = connected_components(coo_matrix((np.ones(len(near)), near.T), shape=(len(pick), len(pick))), directed=False)
    many = np.bincount(part, minlength=count)
    long = many * PIXEL * 1000. / MANHATTAN
    first = np.zeros(count, int)
    first[part[::-1]] = np.arange(len(pick))[::-1]
    one, two = low[pick][first], high[pick][first]
    ends = np.full((2, count, 2), 1e9)
    np.minimum.at(ends[0], part, at), np.minimum.at(ends[1], part, -at)
    island = long >= ISLAND * 1000. * PIXEL * np.hypot(*(1. - ends[0] - ends[1]).T)
    # A patch with the other cloth all round it is seen however thin it is, and so are fingers that end in a knee. Of any other line what goes
    # through counts, and the edge of a hem or strap that dips in a little.
    share = np.where(e.through[pick], 1., DIPS)
    long = np.where(island | t.contact(one, two), long, np.bincount(part, share, count) * PIXEL * 1000. / MANHATTAN)
    use = (long >= .25 * need[pick][first]) & (island | ~t.near[one, two])
    if not use.any():
        return []
    _, right, top, eye = gpu.camera(view, middle)
    pick, part = pick[use[part]], part[use[part]]
    mean = lambda v: np.bincount(part, v, count) / np.maximum(many, 1)
    differ, dyes = contrast(scene, view, e, pick, eye, island[part])
    strong = mean((differ > FAR) & (dyes > FAR_DYE))
    plain, col, row, deep = mean((differ > DIFFERS) & (dyes > DYE)), mean(e.col[pick]), mean(e.row[pick]), mean(e.deep[pick])
    out, shown = [], None
    for q in np.flatnonzero(use):
        pair = int(one[q]), int(two[q])
        if not island[q] and long[q] * plain[q] >= .5 * SEEN:
            shown = front(scene, view) if shown is None else shown
            some = pick[part == q]
            if width(shown, t.named, e.col[some], e.row[some], pair) < SLIVER:
                continue
        place = middle + (col[q] + .5 - SIZE / 2) * PIXEL * right + (row[q] + .5 - SIZE / 2) * PIXEL * top - (deep[q] - .5) * gpu.RANGE * eye
        out.append({'view': list(view), 'pair': pair, 'mm': long[q], 'seen': long[q] * plain[q], 'strong': long[q] * strong[q], 'island': bool(island[q]), 'place': place})
    return out


def front(scene, view):
    """The number of the front triangle plus one for every pixel of the view that card.look() has drawn last. Kept until the next pose or view."""
    if getattr(scene, 'kept_front', (None,))[0] != (id(scene.world), tuple(view)):
        scene.kept_front = (id(scene.world), tuple(view)), np.frombuffer(scene.card.card.board('front')[1].read(), 'u4').reshape(SIZE, SIZE)
    return scene.kept_front[1]


def width(shown, named, col, row, pair):
    """Metres that show of the narrower side of a line, up to BAND pixels. shown: from front(), named: who a number there is."""
    a, b = max(row.min() - BAND, 0), max(col.min() - BAND, 0)
    part = named[shown[a:row.max() + BAND + 2, b:col.max() + BAND + 2]]
    line = np.zeros(part.shape, bool)
    line[row - a, col - b] = True
    many = line.sum()
    band = nd.maximum_filter(line, 2 * BAND + 1)
    return min(((part == k) & band).sum() for k in pair) / many * PIXEL


def hollow(scene, view, middle, slot):
    """Count the inside of the body in the picture that lines() has just looked at. holes() tells the result."""
    card, gl, posed, t = scene.card.card, scene.card.card.gl, scene.card, scene.things
    if not hasattr(posed, 'draw_hollow'):
        posed.draw_hollow = gl.vertex_array(card.hollow, [(posed.p, '4f', 'p'), (posed.back, '1f', 'u')], gl.buffer(np.ascontiguousarray(posed.tri[t.hull], 'i4').tobytes()))
    m, right, top, eye = gpu.camera(view, middle)
    card.hollow['m'].write(m.T.astype('f4').tobytes())
    card.hollow['eye'].write(eye.astype('f4').tobytes())
    card.hollow['top'].value, card.hollow['span'].value = posed.bench
    card.hollow['slot'].value = slot
    card.hollows.bind_to_storage_buffer(9)
    board = card.board('ahead')
    board[0].use()
    board[0].clear(depth=1.)
    card.board('front')[2].use(1)
    card.hollow['deep'].value = 1
    gl.disable(moderngl.DEPTH_TEST)
    posed.draw_hollow.render()
    gl.enable(moderngl.DEPTH_TEST)
    gl.memory_barrier()


def holes(card, views):
    """[(mm2 of the inside of the body, view, place)] of the views that hollow() has counted: (view, middle), one per slot."""
    out = []
    for (many, x, y, z), (view, middle) in zip(np.frombuffer(card.hollows.read(16 * len(views)), 'u4').reshape(-1, 4).astype(float), views):
        if many:
            _, right, top, eye = gpu.camera(view, middle)
            place = middle + (x / many + .5 - SIZE / 2) * PIXEL * right + (y / many + .5 - SIZE / 2) * PIXEL * top - (z / many / 4096. - .5) * gpu.RANGE * eye
            out.append((float(many * PIXEL ** 2 * 1e6), list(view), place))
    return out


def blotches(scene, view, middle):
    """(mm of border, names, place) where a seat or bed presses several layers onto one height and the lower comes through the upper in flecks. The edge of a
    layer that lies on the others in good order is no blotch, however plain."""
    top, t = scene.clip.top, scene.things
    if getattr(scene, 'pressed', (None,))[0] != id(scene.world):
        flat = (scene.raw < top.z) & (np.abs(scene.points[:, 2] - top.z - gpu.GAP) < 1e-3)
        mine = flat[scene.tri].all(axis=1)
        scene.pressed = id(scene.world), mine, scene.points[np.unique(scene.tri[mine])]
    _, flat, x = scene.pressed
    if flat.sum() < 50:
        return None
    _, right, up, eye = gpu.camera(view, middle)
    c0, c1, r0, r1 = (int(np.clip(k, 0, SIZE)) for a in (right, up) for v in [(x - middle) @ a / PIXEL + SIZE / 2] for k in (v.min() - 2, v.max() + 3))
    ids = front(scene, view)[r0:r1, c0:c1].astype('i8') - 1
    whole = np.where(ids >= 0, t.who[ids].astype('i8') * 2 + t.inner[ids], -1)
    code = np.where((ids >= 0) & flat[ids], whole, -1)
    # Pixels of one layer that hang together, and which of these patches are flecks: small, with one and the same patch all round.
    at = np.arange(code.size).reshape(code.shape)
    i, j = (np.concatenate(k) for k in zip(*((at[a].ravel(), at[b].ravel()) for a, b in ((np.s_[:, 1:], np.s_[:, :-1]), (np.s_[1:], np.s_[:-1])))))
    same = whole.flat[i] == whole.flat[j]
    away, i, j = (i[~same], j[~same]), i[same], j[same]
    _, patch = connected_components(coo_matrix((np.ones(len(i), bool), (i, j)), shape=(code.size, code.size)), directed=False)
    a, b = (patch[k].astype('i8') for k in away)
    round_it = np.unique(np.r_[a, b] * len(patch) + np.r_[b, a]) // len(patch)
    size = np.bincount(patch)
    fleck = ((size * (PIXEL * 1000.) ** 2 < FLECK) & (np.bincount(round_it, minlength=len(size)) == 1))[patch].reshape(code.shape)
    rows, cols, one, two = [], [], [], []
    for a, b, way in ((np.s_[:, 1:], np.s_[:, :-1], (0, 1)), (np.s_[1:], np.s_[:-1], (1, 0))):
        r, c = np.nonzero((code[a] != code[b]) & (code[a] >= 0) & (code[b] >= 0) & (fleck[a] | fleck[b]))
        rows.append(r), cols.append(c), one.append(ids[a][r, c]), two.append(ids[b][r, c])
    r, c, one, two = (np.concatenate(k) for k in (rows, cols, one, two))
    r, c = r + r0, c + c0
    if not len(r):
        return None
    plain = np.linalg.norm(lab(t.rgb[one]) - lab(t.rgb[two]), axis=1) > DIFFERS
    pair = np.sort(np.c_[t.who[one], t.who[two]], axis=1)
    kinds, count = np.unique(pair, axis=0, return_counts=True)
    names = tuple(t.names[k] if k < len(t.names) else 'trim' for k in kinds[count.argmax()])
    place = middle + (np.median(c) - SIZE / 2) * PIXEL * right + (np.median(r) - SIZE / 2) * PIXEL * up
    place = place + eye * ((top.z - place[2]) / eye[2])
    return plain.sum() * PIXEL * 1000. / MANHATTAN, names, place


class Watch:
    """Collects what the cameras see of one frame: give gather() to Scene.patches(), then ask faults()."""

    def __init__(self, scene):
        self.scene, self.parts, self.blots, self.views, self.known = scene, [], [], [], []
        _tools(scene.card.card)
        scene.card.card.hollows.write(b'\0' * 16 * SLOTS)

    def gather(self, view, middle):
        self.parts += cuts(self.scene, view, middle)
        hollow(self.scene, view, middle, len(self.views))
        self.views.append((view, middle))
        if len(self.views) == SLOTS:
            self.known, self.views = self.holes, []
            self.scene.card.card.hollows.write(b'\0' * 16 * SLOTS)
        if self.scene.clip.top:
            blot = blotches(self.scene, view, middle)
            if blot:
                self.blots.append((*blot, list(view)))

    @property
    def holes(self):
        if self.views:
            self.known, self.views = self.known + holes(self.scene.card.card, self.views), []
        return self.known

    def totals(self, deep=None):
        """{(name, name): [(mm seen, view, place)]}, one entry per view. deep: what look_inside() found, for things that may touch."""
        t, out = self.scene.things, {}
        for p in self.parts:
            a, b = p['pair']
            if 'solid' in (t.group[a], t.group[b]):
                continue
            if deep is not None and t.contact(a, b) and not any(beside_it(p, f, (t.names[a], t.names[b])) for f in deep):
                continue
            row = out.setdefault((t.names[a], t.names[b]), {}).setdefault(tuple(p['view']), [0., None, 0., 0., 0.])
            row[0] += p['seen']
            row[3 + (not p['island'])] += p['strong']
            if p['seen'] > row[2]:
                row[1:3] = p['place'], p['seen']
        return {k: [(row[0], list(v), row[1], row[3], row[4]) for v, row in views.items()] for k, views in out.items()}

    def usual(self):
        """The most of each pair in one view, for the delivered poses."""
        out = {k: max(r[0] for r in rows) for k, rows in self.totals().items()}
        return out, max([h[0] for h in self.holes], default=0.)

    def faults(self, frame, deep, usual, hole):
        out, t = [], self.scene.things
        for pair, rows in self.totals(deep).items():
            least = SEEN
            if t.contact(*(t.names.index(n) for n in pair)) and not any(t.group[t.names.index(n)] == 'Held' for n in pair):
                least = CUT_OFF                            # totals() has asked for the depth. A handle in a fist always shows some line
            limit = max(least, AS_DELIVERED * usual.get(pair, 0.))
            seen, view, place, *_ = max(rows, key=lambda r: r[0])
            if seen > limit:
                gone = max((f['size'] for f in deep if t.contact(*(t.names.index(n) for n in pair)) and set(f['pieces'][:1]) & set(pair)), default=0.)
                out.append(finding('cut', frame, view, pair, place, seen, limit, 'mm of line', views=int(sum(r[0] > limit for r in rows)),
                                   patch_mm=round(float(max(r[3] for r in rows))), strong_mm=round(float(max(r[3] + r[4] for r in rows))), gone_mm=round(float(gone))))
        if self.blots:
            size, pair, place, view = max(self.blots, key=lambda b: b[0])
            if size > BLOTCH:
                out.append(finding('blotch', frame, view, pair, place, size, BLOTCH, 'mm of line'))
        if self.holes:
            size, view, place = max(self.holes, key=lambda h: h[0])
            if size > HOLE + AS_DELIVERED * hole:
                out.append(finding('hole', frame, view, ('Body', 'inside'), place, size, HOLE + AS_DELIVERED * hole, 'mm2'))
        return out


def aside(place, other, view):
    """Metres between two places on the screen of a view."""
    _, right, top, _ = gpu.camera(view, place)
    way = np.asarray(place) - np.asarray(other)
    return float(np.hypot(way @ right, way @ top))


def beside_it(part, found, names):
    """Whether something that lies too deep belongs to a line: the same thing or limb, and near it on the screen. An upper arm against its own chest
    is a crease in one jacket. Only the forearm, which has the smaller limits, can vanish there."""
    if all(n.startswith(('Body arm', 'Body trunk')) for n in names) and found['limit'] > FOREARM:
        return False
    first = str(found['pieces'][0])
    same = any(n == first or n.startswith(first) or n.split()[0] == 'Body' == first.split()[0] and n[-1] == first[-1] for n in names)
    return same and aside(part['place'], found['place'], part['view']) < AROUND


def far(f):
    """Whether one finds a fault in the whole figure, as from the usual 6 m: a patch of strong contrast by itself, a large piece of something that ought to
    be hidden, a hand that is gone in something, a line of 30 cm, or a wide look into the body. It only ranks: seen close up the others are faults too."""
    if f['check'] == 'hole':
        return f['size'] > FAR_HOLE
    if f['check'] != 'cut':
        return False
    large = f.get('patch_mm2', 0.) > FAR_PATCH                   # of what ought to be hidden, by look_seen() in the same frames
    hand = f['gone_mm'] > FAR_DEEP and any(str(n).startswith(('Body hand', 'Body arm')) for n in f['pieces'])
    return f['size'] > 3. * FAR_LONG or f['patch_mm'] > FAR_LONG or f['strong_mm'] > FAR_LONG and (large or hand)


def verdict(found, faults):
    """'fault' if a line or hole that a player sees in the same frame shows what this measure found, else 'view'."""
    at = np.array(found['place'])
    near = [f for f in faults if f['frame'] == found['frame'] and aside(np.array(f['place']), at, f['view']) < AROUND]
    return ('fault', max(near, key=lambda f: f['size'] / f['limit'])) if near else ('view', None)
