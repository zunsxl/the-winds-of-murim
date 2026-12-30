"""The four things that any resident may use: rice bowl, chopsticks, broom and bundle. Own work in the city's prop kit.

    Saved/ResidentMoves/venv/Scripts/python.exe tools/dcc/resident_moves/things_shared.py      # Saved/ResidentMoves/shared/<Name>.npz

Metres in rig axes, +Z up and -Y ahead. The origin is where a hand holds the thing, see ORIGIN. The kit names its slots after the
city's materials. WORN gives each the cloth surface of the residents and a dye, because only those step towards the camera with the
hands that hold the thing (steps.py). UVs are in decimetres as on the residents, and the alpha of the dye is wear.
"""
from math import cos, pi, radians, sin
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tools.shuangjin.dressing import kit  # noqa: E402
from tools.shuangjin.dressing.props.goods import bowl as thrown  # noqa: E402

OUT = ROOT / 'Saved/ResidentMoves/shared'
ORIGIN = dict(Bowl='its centre of mass', Chopsticks='where the fingers hold them, 15.5 cm before the tips',
              Broom='the grip of the upper hand, 12 cm below the end of the shaft', Bundle='its centre')
LEAN = 32.              # degrees by which the broom leans ahead when its brush lies flat on the floor
REACH = 1.33            # metres from the upper hand down the shaft to the floor
# The surface and the linear colour that shows. MEAN is how bright the weave itself is (Textures/tiles.json).
WORN = {kit.CELADON: ('Ceramic', (.25, .34, .28)), kit.PLAIN: ('Linen', (.60, .56, .45)), kit.BAMBOO: ('Timber', (.27, .19, .085)),
        kit.STRAW: ('Rope', (.33, .24, .10)), kit.ROPE: ('Rope', (.21, .15, .08)), kit.INDIGO: ('Hemp', (.034, .046, .085))}
MEAN = dict(Ceramic=.77, Linen=.724, Timber=.606, Rope=.61, Hemp=.659)
SHADE = {kit.CELADON: (150, 163, 146), kit.BAMBOO: (150, 118, 72), kit.STRAW: (158, 132, 82), kit.ROPE: (138, 112, 78), kit.DARK: (62, 46, 36),
         kit.INDIGO: (52, 62, 84), kit.FLAX: (158, 146, 120), 'Food_Mixed': (206, 196, 170), kit.PLAIN: (214, 206, 186)}      # for previews


def bowl():
    """A bowl of rice, 12 cm across. The heap of rice hides the bottom."""
    m = kit.Prop('SM_SJ2_Bowl')
    thrown(m, (0, 0, 0), .06, .056, n=24)
    # Grains lie close, so the heap is a smooth dome with a little unevenness.
    rings, around, top = 7, 28, .064
    v, f = [(0., 0., top)], []
    for k in range(1, rings + 1):
        r = k / rings
        for i in range(around):
            a = 2 * pi * i / around
            v.append((.0535 * r * cos(a), .0535 * r * sin(a), .044 + (top - .044) * (1 - r ** 2.4) + (m.rng.uniform(-.0011, .0011) if k < rings else 0.)))
    for i in range(around):
        j = (i + 1) % around
        f.append((0, 1 + i, 1 + j))
        f += [(1 + k * around + i, 1 + (k + 1) * around + i, 1 + (k + 1) * around + j, 1 + k * around + j) for k in range(rings - 1)]
    m.add(v, f, kit.PLAIN, color=kit.IN)
    return moved(m, (0, 0, -.032))


def chopsticks():
    """A pair of 24 cm. The upper one is the one that moves. Both tips meet the food side by side."""
    m = kit.Prop('SM_SJ2_Chopsticks')
    for z, tip, x in ((.0065, .0022, .0012), (-.0065, -.0022, -.0012)):
        a, b = np.array((x, .085, z * 1.45)), np.array((x, -.155, tip))
        m.cylinder(a, a + .55 * (b - a), .0036, .0032, 8, kit.BAMBOO, color=kit.HAND)
        m.cylinder(a + .55 * (b - a), b, .0032, .0017, 8, kit.BAMBOO, color=kit.HAND)
    return m


def broom():
    """1.45 m over all. The twigs end on the plane of the floor when the shaft leans LEAN degrees ahead."""
    m = kit.Prop('SM_SJ2_Broom')
    m.cylinder((0, 0, .12), (0, 0, -.4), .0125, .0130, 10, kit.BAMBOO, color=(.1, .8, 0, 0))
    m.cylinder((0, 0, -.4), (0, 0, -.98), .0130, .0135, 10, kit.BAMBOO, color=(.12, .5, 0, 0))
    for z in (-.02, -.33, -.62, -.88):                       # the knots of the cane
        kit.torus(m, (0, 0, z), .0132, .0022, kit.BAMBOO, n=12, k=4, col=(.2, .6, 0, 0))
    slope, count = np.tan(radians(LEAN)), 190
    for i in range(count):
        q = ((i + .5) / count) ** .5
        a = i * 2.39996
        x, y = q * cos(a), q * sin(a)
        tip = np.array((.15 * x + m.rng.uniform(-.006, .006), .062 * y + m.rng.uniform(-.005, .005), 0.))
        tip[2] = -REACH + tip[1] * slope + m.rng.uniform(0., .012)
        root = np.array((.022 * x, .019 * y, -.86 - .03 * m.rng.random()))
        waist = np.array((.027 * x, .021 * y, -1.0))
        bulge = np.array((.088 * x, .044 * y, -1.17))        # the twigs spread below the last tie
        mat = kit.STRAW if i % 5 else kit.BAMBOO
        for p, r in zip(((root, waist), (waist, bulge), (bulge, tip)), ((.0028, .0028), (.0028, .0024), (.0024, .0012))):
            m.cylinder(*p, *r, 3, mat, caps=False, color=(.22, .2, 0, 0))
    for z, wide in ((-.895, .0265), (-.945, .027), (-.995, .028)):
        for k in range(3):
            kit.torus(m, (0, 0, z - .0072 * k), wide, .0038, kit.ROPE, n=18, k=5, col=(.2, .3, 0, 0))
    return m


def rounded(p, half, power=5.):
    """A point of the unit cube's skin on a soft block."""
    p = np.asarray(p, 'd')
    return p / (np.abs(p) ** power).sum(-1, keepdims=True) ** (1. / power) * half


def swell(p):
    """What the ropes and the weight do to the cloth, as a factor on the block at the direction p (-1 to 1 each way)."""
    x, y, z = np.moveaxis(p, -1, 0)
    pinch = .055 * np.exp(-(x / .10) ** 2) * (np.abs(y) + np.abs(z) > .9) + .05 * np.exp(-(y / .13) ** 2)
    folds = .012 * np.sin(9. * x + 5. * z + 2.) * np.cos(7. * y - 3. * z) + .008 * np.sin(17. * x - 11. * y + 6. * z)
    return 1. - pinch + folds


HALF = np.array((.205, .145, .115))


def bundle():
    """A cloth bundle tied both ways with rope, its corners knotted on top. 42 x 30 x 26 cm."""
    m = kit.Prop('SM_SJ2_Bundle')
    n = 18
    t = np.linspace(-1., 1., n + 1)
    for axis in range(3):
        for side in (-1., 1.):
            u, w = np.meshgrid(t, t, indexing='ij')
            p = np.empty((n + 1, n + 1, 3))
            p[..., axis], p[..., (axis + 1) % 3], p[..., (axis + 2) % 3] = side, u, w
            v = rounded(p, HALF) * swell(rounded(p, 1.))[..., None]
            ids = np.arange((n + 1) ** 2).reshape(n + 1, n + 1)
            quads = np.stack((ids[:-1, :-1], ids[1:, :-1], ids[1:, 1:], ids[:-1, 1:]), -1).reshape(-1, 4)
            quads = quads if side > 0 else quads[:, ::-1]
            uv = np.stack((u * HALF[(axis + 1) % 3], w * HALF[(axis + 2) % 3]), -1).reshape(-1, 2) + axis + .5 * side
            m.add(v.reshape(-1, 3), quads, kit.INDIGO, uvs=uv[quads], color=(.16, .24, 0, 1), jitter=False)
    for axis in (0, 1):                                      # one loop each way, sunk into the cloth
        path = []
        for a in np.linspace(0., 2 * pi, 49):
            p = np.zeros(3)
            p[1 - axis], p[2] = cos(a), sin(a)
            p /= np.abs(p).max()
            path.append(rounded(p, HALF) * swell(rounded(p, 1.)[None])[0] + .0035 * rounded(p, 1.))
        kit.rope(m, path, .0062, col=(.14, .3, 0, 1))
    top = HALF[2] * .93
    kit.torus(m, (0, 0, top + .006), .013, .0075, kit.ROPE, n=14, k=6, col=(.14, .3, 0, 1))
    kit.torus(m, (.004, 0, top + .013), .011, .0068, kit.ROPE, axis='y', n=14, k=6, col=(.14, .3, 0, 1))
    for x, y in ((.055, .03), (-.05, -.038)):                # loose ends lie on the cloth
        kit.rope(m, kit.smooth([(0, 0, top + .012), (.5 * x, .5 * y, top + .017), (x, y, top + .006)], 5), .0052, col=(.14, .3, 0, 1))
    for sx, sy in ((1, 1), (-1, -1), (1, -1), (-1, 1)):      # four corners of the cloth come out of the knot
        d = np.array((sx * .8, sy * .6, 0.))
        across = np.array((-d[1], d[0], 0.))
        rows, wide = [], (.008, .017, .02, .013, .002)
        for k, w in enumerate(wide):
            c = d * (.012 + .021 * k) + (0, 0, top + (.012, .02, .019, .013, .007)[k])
            rows.append([c + across * w * s + (0, 0, .005 * (1 - s * s)) for s in (-1., -.5, 0., .5, 1.)])
        m.grid(np.array(rows), kit.INDIGO, color=(.16, .3, 0, 1), thickness=.0016)
    v = np.vstack(m.v)
    return moved(m, -.5 * (v.min(0) + v.max(0)))


def moved(m, by):
    m.v = [v + np.asarray(by, 'd') for v in m.v]
    return m


BUILD = dict(Bowl=bowl, Chopsticks=chopsticks, Broom=broom, Bundle=bundle)


def arrays(m):
    """Points, triangles, and a preview colour per point."""
    v = np.vstack(m.v)
    tri = np.array([(f[0], f[k], f[k + 1]) for f in m.faces for k in range(1, len(f) - 1)], 'i4')
    rgb = np.zeros((len(v), 3), 'u1')
    for f, k in zip(m.faces, m.fmat):
        rgb[list(f)] = SHADE[m.slots[k]]
    return v, tri, rgb


def corners(m, sharp=38.):
    """{slot: Corners} for things_fbx.write, in its axes. Faces that meet at less than `sharp` degrees share a normal, as in the city's kit."""
    import things_fbx as fbx
    v, colour = np.vstack(m.v), np.clip(np.vstack(m.c), 0., 1.)
    loops, uv, slot = [], [], []
    for f, k, flat in zip(m.faces, m.fmat, m.fuv):
        for n in range(1, len(f) - 1):
            loops += [f[0], f[n], f[n + 1]]
            uv += [flat[0], flat[n], flat[n + 1]]
            slot.append(k)
    loops, uv, slot = np.array(loops), np.array(uv), np.array(slot)
    p = v[loops].reshape(-1, 3, 3)
    face = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    unit = face / np.maximum(np.linalg.norm(face, axis=1), 1e-15)[:, None]
    weld = np.unique(np.round(v[loops], 6), axis=0, return_inverse=True)[1].reshape(-1)
    around = {}
    for corner, point in enumerate(weld):
        around.setdefault(point, []).append(corner // 3)
    normal = np.empty((len(loops), 3))
    for corner, point in enumerate(weld):
        near = np.array(around[point])
        near = near[unit[near] @ unit[corner // 3] > cos(radians(sharp))]
        total = face[near].sum(0) if len(near) else unit[corner // 3]
        normal[corner] = total / max(np.linalg.norm(total), 1e-15)
    out = {}
    for k, name in enumerate(m.slots):
        mine = np.repeat(slot == k, 3)
        flat = 10. * uv[mine] * fbx.FLIP + (0., 1.)
        tile, shown = WORN[name]
        dye = np.column_stack((np.tile(np.array(shown) / MEAN[tile], (mine.sum(), 1)), .5 * colour[loops][mine][:, 1]))
        row = fbx.Corners(v[loops][mine] * 100. * fbx.AHEAD, flat, flat, normal[mine] * fbx.AHEAD, dye, np.full(mine.sum(), m.name))
        old = out.get('M_SJ2_' + tile)
        out['M_SJ2_' + tile] = row if old is None else fbx.Corners(*(np.concatenate((getattr(old, f), getattr(row, f))) for f in fbx.Corners.__dataclass_fields__))
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, build in BUILD.items():
        v, tri, rgb = arrays(build())
        np.savez_compressed(OUT / f'{name}.npz', v=v.astype('f4'), tri=tri, rgb=rgb)
        low, high = v.min(0) * 100, v.max(0) * 100
        print(f'{name}: {len(tri)} triangles, {np.round(low, 1).tolist()} to {np.round(high, 1).tolist()} cm')


if __name__ == '__main__':
    main()
