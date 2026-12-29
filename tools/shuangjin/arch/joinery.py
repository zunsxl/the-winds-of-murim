"""Timber, plaster and stone parts for Shuangjin buildings. Local metres, z up, yaw 0 faces south (-y)."""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.common.meshkit import Mesh
from tools.shuangjin.arch.geo import Noise, emit, plate, rz, sheet

DARK, WORN = "Timber_Dark", "Timber_Worn"
DRY = (.15, .05, 0, 0)


def _frame(yaw):
    """Columns: along the face to the viewer's right, up, outward."""
    r = rz(yaw)
    return np.stack([r[:, 0], [0, 0, 1.0], -r[:, 1]], 1)


def _pt(x, y, z, yaw, a=0.0, up=0.0, out=0.0):
    return np.array([x, y, z], float) + _frame(yaw) @ np.array([a, up, out], float)


# -- frame ----------------------------------------------------------------------------------------------------
def shoe(m: Mesh, x, y, z, r, kind="drum", yaw=0.0):
    """Stone foot under a post. Returns its height."""
    if not kind:
        return 0.0
    if kind == "drum":
        m.lathe([(r * 1.75, -.06), (r * 1.75, .035), (r * 1.62, .055), (r * 1.72, .09), (r * 1.80, .14), (r * 1.62, .20), (r * 1.22, .225), (0.001, .225)],
                (x, y, z), "Stone_Ashlar", 16, (.3, .25, .15, 0))
        return .22
    s = r * 3.0
    m.box((x, y, z + .06), (s, s, .24), "Stone_Ashlar", yaw + m.rng.uniform(-1.5, 1.5), .028, (.3, .25, .15, 0))
    return .18


def column(m: Mesh, x, y, z0, z1, r=.16, shoe_kind="drum", mat=DARK, hull=True, *, shaft=sheet, **kw):
    """Round column with entasis on a stone shoe."""
    h = shoe(m, x, y, z0, r, kw.get("shoe", shoe_kind))
    z = np.array([0, .12, .45, 1.0, 1.7, 2.6, 3.6, 5, 7, 9]) + z0 + h
    z = np.append(z[z < z1 - .3], z1)
    t = (z - z[0]) / (z1 - z[0])
    rad = r * (.97 + .06 * np.sin(math.pi * np.clip(t * 1.1, 0, 1)) - .10 * t ** 2.2)
    a = np.linspace(0, 2 * math.pi, 14, endpoint=False)
    lean = np.array([m.rng.uniform(-.004, .004), m.rng.uniform(-.004, .004)])
    P = np.stack([np.stack([x + lean[0] * (q - z0) + np.cos(a) * k, y + lean[1] * (q - z0) + np.sin(a) * k, np.full(14, q)], 1) for q, k in zip(z, rad)])
    P = np.concatenate([P, P[:, :1]], 1)
    col = np.zeros((len(z), 15, 4))
    col[..., 0], col[..., 1] = .18, (.08 + .35 * np.exp(-((z - z0 - 1.15) / .5) ** 2))[:, None]
    shaft(m, P, mat, col)
    if hull:
        m.hull_box((x, y, (z0 + z1) / 2), (r * 1.8, r * 1.8, z1 - z0), 0)


def post(m: Mesh, x, y, z0, z1, s=.22, yaw=0.0, shoe_kind="square", mat=DARK, hull=False, *, shaft=sheet, **kw):
    """Square chamfered post."""
    h = shoe(m, x, y, z0, s * .5, kw.get("shoe", shoe_kind), yaw)
    z = np.array([0, .15, .5, 1.1, 1.8, 2.8, 4, 6]) + z0 + h
    z = np.append(z[z < z1 - .25], z1)
    c, k = min(.018, s * .1), s / 2
    ring = np.array([(-k + c, -k), (k - c, -k), (k, -k + c), (k, k - c), (k - c, k), (-k + c, k), (-k, k - c), (-k, -k + c)])
    ring = np.vstack([ring, ring[:1]])
    r = rz(yaw + m.rng.uniform(-.5, .5))[:2, :2]
    q = ring @ r.T
    lean = np.array([m.rng.uniform(-.003, .003), m.rng.uniform(-.003, .003)])
    P = np.stack([np.column_stack([q + [x, y] + lean * (v - z0), np.full(9, v)]) for v in z])
    col = np.zeros((len(z), 9, 4))
    col[..., 0], col[..., 1] = .18, (.10 + .25 * np.exp(-((z - z0 - 1.1) / .5) ** 2))[:, None]
    shaft(m, P, mat, col)
    if hull:
        m.hull_box((x, y, (z0 + z1) / 2), (s, s, z1 - z0), yaw)


def beam(m: Mesh, p0, p1, w=.2, h=.28, tenon=0.0, mat=DARK, bevel=.012, color=DRY):
    """Horizontal timber between two centres. tenon projects both ends as stepped tongues with a peg."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    m.beam(p0, p1, w, h, mat, bevel, color)
    if tenon > 0:
        d = (p1 - p0) / np.linalg.norm(p1 - p0)
        for p, s in ((p0, -1), (p1, 1)):
            q = p + d * s * tenon
            m.beam(p, q, w * .5, h * .62, mat, bevel, (.25, .3, 0, 0))
            side = np.array([-d[1], d[0], 0.0])
            c = p + d * s * tenon * .55
            m.beam(c - side * w * .42, c + side * w * .42, .035, .05, WORN, .006, (.2, .4, 0, 0))


def _dou(m, c, s, h, yaw, mat):
    r, k = rz(yaw), s / 2
    rings = [(k * .70, 0), (k * .84, h * .22), (k, h * .45), (k, h)]
    v = np.array([[x * q, y * q, z] for q, z in rings for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]) @ r.T + np.asarray(c)
    f = [(b * 4 + i, b * 4 + (i + 1) % 4, b * 4 + 4 + (i + 1) % 4, b * 4 + 4 + i) for b in range(3) for i in range(4)] + [(3, 2, 1, 0), (12, 13, 14, 15)]
    m.add(v, f, mat, color=(.2, .2, 0, 0))


def _arm(m, c, length, h, w, direction, mat):
    """Bracket arm, underside curved at both ends. c is the middle of its foot."""
    k, d = length / 2, np.asarray(direction, float)
    curve = [(k - .22 * length, 0), (k - .10 * length, h * .10), (k - .03 * length, h * .30), (k, h * .55), (k, h)]
    poly = [(-x, y) for x, y in reversed(curve)][::1] + []
    poly = curve + [(-x, y) for x, y in reversed(curve)]
    plate(m, poly, w, np.stack([d, [0, 0, 1.0], np.cross(d, [0, 0, 1.0])], 1), c, mat, .008, (.2, .2, 0, 0))


def bracket(m: Mesh, x, y, z, yaw=0.0, level=1, scale=1.0, mat=DARK, cinnabar=False):
    """Bracket set standing on a post head at z. Returns its height."""
    s, r = scale, rz(yaw)
    along, out = r[:, 0], -r[:, 1]
    p = np.array([x, y, z], float)
    trim = "Lacquer_Cinnabar" if cinnabar else mat
    _dou(m, p, .34 * s, .20 * s, yaw, trim)
    z1 = .13 * s
    if level <= 1:
        _arm(m, p + [0, 0, z1], .92 * s, .17 * s, .11 * s, along, mat)
        for a in (-.38, 0, .38):
            _dou(m, p + along * a * s + [0, 0, z1 + .16 * s], .17 * s, .11 * s, yaw, trim)
        return z1 + .27 * s
    for i, reach in enumerate((.34, .68)):
        z2 = z1 + i * .27 * s
        c = p + out * (reach / 2 - .10 + i * .0) * s + [0, 0, z2]
        _arm(m, c, (reach + .52) * s, .17 * s, .11 * s, out, mat)
        _arm(m, p + [0, 0, z2 + .002], (.80 + .22 * i) * s, .17 * s, .11 * s, along, mat)
        for a in (-.33 - .1 * i, .33 + .1 * i):
            _dou(m, p + along * a * s + [0, 0, z2 + .16 * s], .16 * s, .11 * s, yaw, trim)
        _dou(m, p + out * reach * s + [0, 0, z2 + .16 * s], .17 * s, .11 * s, yaw, trim)
        q = p + out * reach * s + [0, 0, z2 + .27 * s]
        _arm(m, q, .74 * s, .15 * s, .10 * s, along, mat)
        for a in (-.29, .29):
            _dou(m, q + along * a * s + [0, 0, .14 * s], .14 * s, .09 * s, yaw, trim)
    f = np.stack([out, [0, 0, 1.0], np.cross(out, [0, 0, 1.0])], 1)  # slanting arm
    plate(m, np.array([(-.30, .34), (.62, .02), (.86, -.07), (.80, .06), (.62, .15), (-.30, .47)]) * s, .10 * s, f, p + [0, 0, z1 + .30 * s], mat, .008, (.2, .25, 0, 0))
    return z1 + .54 * s


def corbel(m: Mesh, x, y, z, yaw=0.0, reach=.6, drop=.6, w=.10, mat=DARK, style="curved"):
    """Brace springing from a wall or post to carry something above. z is its top. Styles: curved, stepped, strut."""
    k, d = reach, drop
    out = -rz(yaw)[:, 1]
    if style == "strut":
        o = np.array([x, y, z], float)
        m.beam(o + [0, 0, -d] - out * .02, o + out * (k - .04) + [0, 0, -.03], w * .85, .09, mat, .01, (.2, .15, 0, 0))
        m.beam(o + [0, 0, -.04] - out * .02, o + out * k + [0, 0, -.04], w, .09, mat, .01, (.2, .15, 0, 0))
        return
    if style == "stepped":
        poly = [(0, 0), (0, -d), (k * .16, -d), (k * .22, -d * .72), (k * .45, -d * .68), (k * .52, -d * .42), (k * .74, -d * .38), (k * .80, -d * .18), (k, -d * .14), (k, 0)]
    else:
        poly = [(0, 0), (0, -d), (k * .10, -d * .97), (k * .22, -d * .74), (k * .36, -d * .52), (k * .60, -d * .33), (k * .82, -d * .25), (k, -d * .12), (k, 0)]
    plate(m, poly, w, np.stack([out, [0, 0, 1.0], np.cross(out, [0, 0, 1.0])], 1), (x, y, z), mat, .01, (.2, .15, 0, 0))


# -- openings -------------------------------------------------------------------------------------------------
def _clip(p, q, w, h):
    """Clip a segment to the centred-x, 0..h rectangle."""
    t0, t1 = 0.0, 1.0
    for a, b, lo, hi in ((p[0], q[0] - p[0], -w / 2, w / 2), (p[1], q[1] - p[1], 0, h)):
        if abs(b) < 1e-9:
            if a < lo or a > hi:
                return None
            continue
        u, v = sorted(((lo - a) / b, (hi - a) / b))
        t0, t1 = max(t0, u), min(t1, v)
    if t1 - t0 < .02:
        return None
    p, q = np.asarray(p, float), np.asarray(q, float)
    return p + (q - p) * t0, p + (q - p) * t1


def _bars_lines(w, h, _rng):
    n = max(3, round(w / .085))
    L = [((-w / 2 + w * i / n, 0), (-w / 2 + w * i / n, h), 0) for i in range(1, n)]
    L += [((-w / 2, h * t), (w / 2, h * t), 1) for t in ((.2, .5, .8) if h > .9 else (.5,))]
    return L


def _diamond_lines(w, h, _rng):
    L = []
    g = .17
    for i in range(-int(h / g) - 1, int(w / g) + 2):
        x = -w / 2 + i * g
        for s, k in ((1, 0), (-1, 1)):
            a = (x, 0) if s > 0 else (-x, 0)
            c = _clip(a, (a[0] + s * h, h), w, h)
            if c:
                L.append((*c, k))
    return L


def _steps_lines(w, h, _rng):
    L = []
    g, k = .105, 0
    while w / 2 - g * k > .09 and h / 2 - g * k > .09 and k < 5:
        a, b0, b1 = w / 2 - g * k, g * k, h - g * k
        if k:
            L += [((-a, b0), (a, b0), 1), ((-a, b1), (a, b1), 1), ((-a, b0), (-a, b1), 0), ((a, b0), (a, b1), 0)]
        nx, ny = max(1, round(2 * a / .42)), max(1, round((b1 - b0) / .42))
        for i in range(nx):
            x = -a + 2 * a * (i + (.5 if k % 2 else .28 + .44 * (nx == 1) * .5)) / nx
            L += [((x, b0), (x, b0 + g), 0), ((x, b1 - g), (x, b1), 0)]
        for i in range(ny):
            y = b0 + (b1 - b0) * (i + .5) / ny
            L += [((-a, y), (-a + g, y), 1), ((a - g, y), (a, y), 1)]
        k += 1
    return L


def _lantern_lines(w, h, _rng):
    a, b0, b1 = w * .27, h * .24, h * .76
    L = [((-a, b0), (a, b0), 1), ((-a, b1), (a, b1), 1), ((-a, 0), (-a, h), 0), ((a, 0), (a, h), 0), ((-w / 2, b0), (-a, b0), 1), ((a, b0), (w / 2, b0), 1),
         ((-w / 2, b1), (-a, b1), 1), ((a, b1), (w / 2, b1), 1)]
    n = max(2, round(2 * a / .10))
    for i in range(1, n):
        x = -a + 2 * a * i / n
        L += [((x, 0), (x, b0), 0), ((x, b1), (x, h), 0)]
    n = max(2, round((b1 - b0) / .10))
    for i in range(1, n):
        y = b0 + (b1 - b0) * i / n
        L += [((-w / 2, y), (-a, y), 1), ((a, y), (w / 2, y), 1)]
    return L


def _ice_lines(w, h, rng):
    L = []
    polys = [[(-w / 2, 0), (w / 2, 0), (w / 2, h), (-w / 2, h)]]
    while len(polys) < max(8, int(w * h / .035)):
        polys.sort(key=lambda q: -abs(sum(q[i - 1][0] * q[i][1] - q[i][0] * q[i - 1][1] for i in range(len(q)))))
        q = polys.pop(0)
        e = [math.dist(q[i], q[(i + 1) % len(q)]) for i in range(len(q))]
        i = e.index(max(e))
        j = max((x for x in range(len(q)) if x != i), key=lambda x: e[x] * (.6 + .4 * rng.random()) * (1 if (x - i) % len(q) not in (1, len(q) - 1) or len(q) < 4 else .4))
        i, j = sorted((i, j))
        t, u = rng.uniform(.33, .67), rng.uniform(.33, .67)
        a = tuple(q[i][k] + (q[(i + 1) % len(q)][k] - q[i][k]) * t for k in (0, 1))
        b = tuple(q[j][k] + (q[(j + 1) % len(q)][k] - q[j][k]) * u for k in (0, 1))
        L.append((a, b, len(L) % 3))
        polys += [q[:i + 1] + [a, b] + q[j + 1:], [a] + q[i + 1:j + 1] + [b]]
    return L


def _grid_lines(w, h, _rng):
    n, k = max(2, round(w / .125)), max(2, round(h / .16))
    L = [((-w / 2 + w * i / n, 0), (-w / 2 + w * i / n, h), 0) for i in range(1, n)] + [((-w / 2, h * i / k), (w / 2, h * i / k), 1) for i in range(1, k)]
    return L


LATTICE_LINES = {"bars": _bars_lines, "diamond": _diamond_lines, "steps": _steps_lines, "lantern": _lantern_lines, "ice": _ice_lines}


def lattice_lines(pattern, w, h, rng):
    """Muntin centre lines for a w x h light, x centred, y from 0. Each (p, q, layer)."""
    return LATTICE_LINES.get(pattern, _grid_lines)(w, h, rng)


def paper_tone(m):
    """Dirt and vacancy shared by all the panes of one window."""
    return m.rng.random(), float(m.rng.random() < .4)


def upright(m, centre, width, depth, levels, mat, color, bevel=.003, rotation=None):
    """Chamfered vertical board, cut at the heights where hands and feet reach it."""
    x, y, b = width / 2, depth / 2, bevel
    edge = [(-x + b, -y), (x - b, -y), (x, -y + b), (x, y - b),
            (x - b, y), (-x + b, y), (-x, y - b), (-x, -y + b)]
    ring = np.array(edge + edge[:1])
    p = np.stack(np.broadcast_arrays(ring[:, 0], ring[:, 1], np.array(levels)[:, None]), -1)
    if rotation is not None:
        p = p @ rotation.T
    ids = sheet(m, p + centre, mat, color)
    for start, sign in ((ids.start, -1), (ids.stop - len(ring), 1)):
        m.faces.append(tuple(range(start, start + 8))[::sign])
        m.fuv.append(ring[:-1][::sign])
        m.fmat.append(m.slot(mat))


def _paper(m, at, rot, b0, lw, lh, color, retainers, sheet_tone):
    """The sheet behind the muntins, now and then with a patch."""
    c = at(0, b0 + lh / 2, -.016)
    dirt, away = sheet_tone or paper_tone(m)
    m.box(c, (lw + .01, .003, lh + .01), "Paper_Window", rot, 0, (.1 + .25 * dirt, 0, away, color[3]))
    if m.rng.random() < .22 and lw > .4:  # a patched pane
        s = m.rng.uniform(.13, .24)
        px, py = m.rng.uniform(-lw / 2 + s, lw / 2 - s), b0 + m.rng.uniform(s, max(s + .01, lh - s))
        # a second sheet of the same paper, a little dirtier, as bright or as dark as the pane it mends
        m.box(at(px, py, -.018 if retainers else -.0195), (s, .002 if retainers else .003, s * 1.2), "Paper_Window", rot, 0, (.25 + .25 * dirt, 0, away, color[3]))


def lattice(m: Mesh, x, y, z, w, h, yaw=0.0, pattern="grid", paper=True, skirt=0.0, mat=DARK, frame=.055, thick=.05, tilt=None, color=DRY, *, retainers=False, sheet_tone=None, grip=0):
    """Framed lattice light. x, y, z is the bottom centre on the panel's middle plane. skirt: height of a timber lower panel.
    sheet_tone: (dirt 0..1, 1 where nobody is home) of the paper. The material keeps a pane with 1 dark at night, so one window or door
    shares one pair, see paper_tone(). Without it the panel stands alone and draws its own."""
    f, o = _frame(yaw), np.array([x, y, z], float)
    if tilt is not None:  # rotate about the head, the foot swings outward
        a = math.radians(tilt)
        q = np.array([[1, 0, 0], [0, math.cos(a), math.sin(a)], [0, -math.sin(a), math.cos(a)]])
        o = o + f @ (np.array([0, h, 0]) - q @ np.array([0, h, 0.0]))
        f = f @ q
    at = lambda a, b, c=0.0: o + f @ np.array([a, b, c], float)
    rot = f[:, [0, 2, 1]] * [1, -1, 1]

    def bar(a0, b0, a1, b1, t, depth, layer=0.0, bevel=0.0, tone=color):
        d = f @ np.array([a1 - a0, b1 - b0, 0.0])
        m.beam(at(a0, b0, layer), at(a1, b1, layer), t, depth, mat, bevel, tone, up=f[:, 2])

    k = frame / 2
    for s in (-1, 1):
        a = s * (w / 2 - k)
        if s == grip:
            # Only the leading stile carries the pull. One offset, like the
            # uncut stile, keeps the lattice and any patched paper unchanged.
            cuts = [q - z for q in (.145, .42, .78, .95, 1.07, 1.24, 1.43) if z + .06 < q < z + h - .06]
            upright(m, at(a, 0), frame, thick, [0, *cuts, h], mat, color, .006, rot)
            dz = m.v[-1][:, 2]
            touch = np.exp(-((dz - 1.07) / .176) ** 2)
            m.c[-1][:, 0] -= .12 * touch
            m.c[-1][:, 1] += .40 * touch + .28 * np.exp(-((dz - .17) / .12) ** 2)
        else:
            bar(a, 0, a, h, frame, thick, 0, .006)
    for b in [k, h - k] + ([skirt] if skirt else []):
        bar(-w / 2 + frame, b, w / 2 - frame, b, frame, thick * .92, 0, .006)
    if skirt:
        c = (frame + skirt - k) / 2
        m.box(at(0, c), (w - frame * 1.6, thick * .35, skirt - frame), mat, rot, 0, color)
        for s in (-1, 1):
            m.box(at(0, c, s * thick * .22), (w - frame * 3.6, thick * .3, skirt - frame * 3.0), mat, rot, .009, (color[0], .12, 0, color[3]))
    b0 = skirt + k if skirt else frame
    lw, lh = w - 2 * frame, h - frame - b0
    for p, q, layer in lattice_lines(pattern, lw, lh, m.rng):
        a, b = np.array([p[0], p[1] + b0]), np.array([q[0], q[1] + b0])     # four sides, the ends die into other bars
        u = (b - a) / max(np.linalg.norm(b - a), 1e-9)
        t, c = np.array([-u[1], u[0]]) * .0105, .004 * layer - .002
        ring = [(t, .013), (-t, .013), (-t, -.013), (t, -.013), (t, .013)]
        L = float(np.linalg.norm(b - a))
        P = np.array([[at(*(e + g), c + k) for g, k in ring] for e in (a, b)])
        sheet(m, P, mat, color, np.stack(np.broadcast_arrays(np.arange(5)[None, :] * .023, np.array([0, L])[:, None]), -1))
        if pattern in ("steps", "lantern", "ice"):         # some bars stop in the open
            m.add(np.concatenate([P[0, :4], P[1, :4]]), [(3, 2, 1, 0), (4, 5, 6, 7)], mat, color=color)
        if paper and retainers:
            # Thin reverse strips pin the paper against the lattice. Stagger
            # crossing faces and seat the strip ends into the bevelled frame.
            edge, back = t * (2 / 3), -.0215 - .001 * layer
            section = [(edge, -.0165), (-edge, -.0165), (-edge, back), (edge, back)]
            verts = [at(*(e + g), d) for e in (a - u * .006, b + u * .006) for g, d in section]
            sides = [(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)]
            m.add(verts, sides + [(3, 2, 1, 0), (4, 5, 6, 7)], mat, color=color, grain=f[:, :2] @ u, jitter=False)
    if paper:
        _paper(m, at, rot, b0, lw, lh, color, retainers, sheet_tone)


def shutter(m: Mesh, x, y, z, w, h, yaw=0.0, open=0.0, hinge="L", mat=DARK, boards=None):
    """Battened plank shutter, x, y, z bottom centre when shut. open: degrees swung outward from its hinge side."""
    s = -1 if hinge == "L" else 1
    f, o = _frame(yaw), np.array([x, y, z], float)
    a = math.radians(open)
    piv = o + f @ np.array([s * w / 2, 0, 0.0])
    along = f[:, 0] * -s * math.cos(a) + f[:, 2] * math.sin(a)
    nrm = np.cross([0, 0, 1.0], along) * s
    g = np.stack([along, nrm, [0, 0, 1.0]], 1)
    if np.linalg.det(g) < 0:
        g[:, 1] *= -1
    n = boards or max(2, round(w / .17))
    m.box(piv + along * w / 2 + [0, 0, h / 2], (w - .012, .018, h - .03), JOINT, g, 0, (SOOT, 0, 0, 0))      # no light passes between the boards
    for i in range(n):
        bw = w / n
        m.box(piv + along * (i + .5) * bw + [0, 0, h / 2 + m.rng.uniform(-.006, .006)], (bw - .003, .028 + m.rng.uniform(0, .006), h - .01), mat, g, .003,
              (.2 + .3 * m.rng.random(), .15 + .3 * m.rng.random(), 0, 0))
    for t in (.16, .84) if h < 1.6 else (.12, .5, .88):
        for q in (-1, 1):
            m.box(piv + along * w / 2 + [0, 0, h * t] + g[:, 1] * .024 * q, (w - .05, .022, .085), mat, g, .005, (.2, .3, 0, 0))
    for t in (.16, .84):
        m.cylinder(piv + [0, 0, h * t - .05], piv + [0, 0, h * t + .05], .014, n=6, mat="Iron")


def awning_sash(m: Mesh, x, y, z, w, h, yaw=0.0, open=35.0, pattern="grid", paper=True, mat=DARK, sheet_tone=None):
    """Top-hung lattice propped out on a stick."""
    lattice(m, x, y, z, w, h, yaw, pattern, paper, 0, mat, tilt=open, sheet_tone=sheet_tone)
    a = math.radians(open)
    foot, head = _pt(x, y, z, yaw, w * .34, .03, .03), _pt(x, y, z, yaw, w * .34, h * (1 - math.cos(a) * .82), math.sin(a) * h * .82 - .02)
    m.beam(foot, head, .025, .025, WORN, .004, (.1, .4, 0, 0))


def balustrade(m: Mesh, p0, p1, h=.95, pattern="bars", mat=DARK, posts=True, hull=True, ends=(True, True)):
    """Rail between two floor-level points. Slopes with them."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    run = p1 - p0
    L = float(np.linalg.norm(run))
    d, up = run / L, np.array([0, 0, 1.0])
    n = max(1, round(L / 1.7))
    if posts:
        for i in range(n + 1):
            if (i == 0 and not ends[0]) or (i == n and not ends[1]):
                continue
            c = p0 + run * i / n
            m.box(c + up * (h + .07) / 2, (.085, .085, h + .07), mat, math.degrees(math.atan2(d[1], d[0])), .012, (.2, .3, 0, 0))
            m.box(c + up * (h + .085), (.11, .11, .035), mat, math.degrees(math.atan2(d[1], d[0])), .01, (.2, .45, 0, 0))
    m.beam(p0 + up * h, p1 + up * h, .085, .06, mat, .018, (.15, .65, 0, 0), up=up)
    m.beam(p0 + up * .12, p1 + up * .12, .05, .07, mat, .008, (.3, .15, 0, 0), up=up)
    if pattern != "bars":
        m.beam(p0 + up * (h - .2), p1 + up * (h - .2), .045, .05, mat, .006, DRY, up=up)
    lo, hi = .15, h - (.03 if pattern == "bars" else .22)
    if pattern == "bars":
        k = max(2, round(L / .14))
        for i in range(1, k):
            if posts and abs((i * n / k) - round(i * n / k)) < .35 * n / k:
                continue
            c = p0 + run * i / k
            m.beam(c + up * lo, c + up * hi, .026, .034, mat, 0, DRY, up=d)
    else:
        cell = L / n
        for i in range(n):
            a, b = p0 + run * i / n + d * .05, p0 + run * (i + 1) / n - d * .05
            if pattern == "cross":
                m.beam(a + up * lo, b + up * hi, .028, .032, mat, 0, DRY, up=np.cross(d, up))
                m.beam(a + up * hi, b + up * lo, .024, .032, mat, 0, DRY, up=np.cross(d, up))
            else:
                j = max(2, round(cell / .42))
                for q in range(1, j):
                    c = a + (b - a) * q / j
                    m.beam(c + up * lo, c + up * hi, .03, .034, mat, 0, DRY, up=d)
                for t in (.33, .66):
                    m.beam(a + up * (lo + (hi - lo) * t), b + up * (lo + (hi - lo) * t), .024, .028, mat, 0, DRY, up=up)
    if hull:
        side = np.cross(up, d) * .05
        m.hull_points([q + s * side + up * e for q in (p0, p1) for s in (-1, 1) for e in (0, h + .05)])


# -- stairs ---------------------------------------------------------------------------------------------------
MAX_RISE = .18
BOARD_LIFT = .004
TREAD_X = np.array([-.5, -.42, -.25, 0, .25, .42, .5])
TREAD_DIP = np.array([0, 0, .6, 1, .55, .1, 0])
STONE_WEAR = .012


def stone_risers(height, rise):
    """Share the foot search and meshing rule, including a shallow single step."""
    return max(1, math.ceil(height / rise - .15), math.ceil(height / MAX_RISE - 1e-9))


def _tread(m, c, w, dep, thick, yaw, mat, wear, color, solid=False):
    """Slab with a hollowed, polished middle and a rounded nose. c: middle of the nose at tread level, runs back along +y."""
    r = rz(yaw)
    xs = TREAD_X * w
    dip = TREAD_DIP * wear
    prof = [(.0, -thick), (.0, -.022), (.010, -.005), (.030, 0), (dep, 0)]
    P = np.stack([np.stack([xs, np.full(7, a), b - dip * (1 if j > 1 else .4)], 1) for j, (a, b) in enumerate(prof)])
    col = np.tile(np.asarray(color, float), (5, 7, 1))
    col[..., 1] = np.clip(.12 + dip / max(wear, 1e-6) * .75 * np.array([.1, .7, 1, 1, .45])[:, None], 0, 1)
    ids = sheet(m, P @ r.T + np.asarray(c), mat, col, np.stack(np.broadcast_arrays(np.cumsum([0, thick, .02, .02, dep])[:, None], xs[None, :]), -1))
    for s in (-1, 1):
        q = np.array([[s * w / 2, prof[k][0], prof[k][1]] for k in range(5)] + [[s * w / 2, dep, -thick]]) @ r.T + np.asarray(c)
        m.add(q, [tuple(range(6))[::1 if s < 0 else -1]], mat, color=color)
    if solid:    # closed back and underside
        k = w / 2
        v = np.array([[-k, 0, -thick], [k, 0, -thick], [k, dep, -thick], [-k, dep, -thick], [-k, dep, 0], [k, dep, 0]]) @ r.T + np.asarray(c)
        m.add(v, [(3, 2, 1, 0), (2, 3, 4, 5)], mat, color=color)
    return ids


def stair(m: Mesh, x, y, z0, z1, yaw=0.0, w=2.0, going=.26, rise=.175, mat=DARK, closed=True, rail="", hull=True, *, joints=None):
    """Timber flight. x, y middle of the foot, climbs toward local +y. rail: any of 'L' 'R' seen going up. Returns its run.
    If supplied, joints collects the vertex ranges for each tread and the riser standing on its back edge."""
    n = max(1, round((z1 - z0) / rise))
    h, r = (z1 - z0) / n, rz(yaw)
    if h > MAX_RISE + 1e-9:
        raise ValueError(f"Timber stair needs more than {n} risers for {z1 - z0:g} m")
    run = going * (n - 1)
    at = lambda a, b, c: np.array([x, y, z0], float) + r @ np.array([a, b, c], float)
    previous = None
    for i in range(n - 1):
        # Ease out the worn hollow before the landing. Each next tread can
        # recover only the headroom left by this rise, including board lift.
        wear = min(.010, max(0.0, (n - i - 1) * (MAX_RISE - h - .0001) - BOARD_LIFT))
        tread = _tread(m, at(0, i * going - .028, (i + 1) * h), w - .1, going + .05, .045, yaw, WORN, wear, (.2, 0, 0, 1))
        riser = m.box(at(0, i * going + .012, (i + .5) * h - .02), (w - .1, .018, h - .03), mat, yaw, 0, (.35, .1, 0, 1))
        if joints is not None and previous is not None:
            joints.append((previous, riser))
        previous = tread
    last = m.box(at(0, run + .012, (n - .5) * h - .03), (w - .1, .018, h - .04), mat, yaw, 0, (.35, .1, 0, 1))
    if joints is not None and previous is not None:
        joints.append((previous, last))
    slope = h / going
    for s in (-1, 1):
        poly = [(-.06, 0), (.16, 0), (run + going * .4, run * slope - .02), (run + going * .4, run * slope + h + .0), (run + .0, run * slope + h + .06), (-.06, h + .06)]
        plate(m, poly, .055, np.stack([r[:, 1], [0, 0, 1.0], np.cross(r[:, 1], [0, 0, 1.0])], 1), at(s * (w / 2 - .028), 0, 0), mat, .008, (.2, .2, 0, 1))
        if closed:
            pts = np.stack([at(s * (w / 2 - .035), a, b) for a, b in ((.16, 0), (run, 0), (run, run * slope - .05))])
            pts2 = pts + (r @ np.array([-s * .03, 0, 0]))
            f = (0, 1, 2) if s > 0 else (2, 1, 0)
            m.add(pts, [f], mat, color=(.3, .1, 0, 1), grain=(0, 0, 1))
            m.add(pts2, [f[::-1]], mat, color=(.3, .1, 0, 1), grain=(0, 0, 1))
            m.box(at(s * (w / 2 - .05), run - .02, (run * slope - .05) / 2), (.05, .05, run * slope - .05), mat, yaw, 0, (.3, .1, 0, 1))      # closing post
        if ("L" if s < 0 else "R") in rail:
            balustrade(m, at(s * (w / 2 - .05), .0, h), at(s * (w / 2 - .05), run, run * slope + h), .92, "bars", mat, hull=False)
            a, b = at(s * (w / 2 - .05), 0, h), at(s * (w / 2 - .05), run, run * slope + h)
            m.hull_points([q + r[:, 0] * .04 * t + [0, 0, e] for q in (a, b) for t in (-1, 1) for e in (0, .95)])
    a, b = at(0, .16, 0), at(0, run, run * slope - .05)
    under = np.stack([np.stack([a - r[:, 0] * (w / 2 - .06), a + r[:, 0] * (w / 2 - .06)]), np.stack([b - r[:, 0] * (w / 2 - .06), b + r[:, 0] * (w / 2 - .06)])])
    sheet(m, under[:, ::-1], mat, (.25, .05, 0, 1))
    if hull:
        k = w / 2
        m.hull_points([at(s * k, a, b) for s in (-1, 1) for a, b in ((-.05, 0), (.25, 0), (run, run * slope + h), (run + .12, run * slope + h), (run + .12, run * slope - .1))])
        if closed:
            for s in (-1, 1):
                m.hull_points([at(s * k - s * e, a, b) for e in (0, .06) for a, b in ((.3, 0), (run, 0), (run, run * slope))])
    return run


def stone_steps(m: Mesh, x, y, z_top, z_foot, w, yaw=0.0, going=.32, rise=.17, cheeks=True, mat="Stone_Step", first=1, hull=True, z_base=None):
    """Entry steps. x, y middle of the edge they start from, at z_top. Descends outward (local -y). Returns the run.
    Every step is a closed block down to z_base, which should lie below the lowest ground under the flight."""
    z_base = z_foot - .15 if z_base is None else z_base
    n = stone_risers(z_top - z_foot, rise)
    h, r = (z_top - z_foot) / n, rz(yaw)
    at = lambda a, b, c: np.array([x, y, z_top], float) + r @ np.array([a, b, c], float)
    k = n - 1  # treads below the threshold
    for i in range(1, n):
        _tread(m, at(0, -i * going, -i * h), w, going + .02, z_top - i * h - z_base, yaw, mat, STONE_WEAR, (.35, 0, .12, 0), True)
    if cheeks and k:
        for s in (-1, 1):
            poly = [(0, .02), (0, z_base - z_top), (-k * going - .12, z_base - z_top), (-k * going - .12, z_foot - z_top + .12), (-k * going + .05, z_foot - z_top + .20)]
            plate(m, poly, .24, np.stack([r[:, 1], [0, 0, 1.0], np.cross(r[:, 1], [0, 0, 1.0])], 1), at(s * (w / 2 + .12), 0, 0), "Stone_Ashlar", .022, (.35, .15, .25, 0))
    if hull and k:
        t = w / 2 + (.24 if cheeks else 0)
        m.hull_points([at(s * t, a, b) for s in (-1, 1) for a, b in ((.05, 0), (.05, z_foot - z_top - .1), (-k * going - .2, z_foot - z_top - .1), (-k * going - .2, z_foot - z_top + .02), (0, 0))])
    return k * going


# -- wall skins and floors ------------------------------------------------------------------------------------
# Most room lamps cast no shadow, so they light every face that is turned to them, through any wall. A joint between two boards is
# therefore an opening in the board faces with a solid sheet BED behind it. It has no flanks that could catch such a lamp.
JOINT, BED, SOOT = DARK, .006, .95        # the sheet is grimed timber, SOOT its share of dirt
_MAT = {"lap": DARK, "plaster": "Plaster_Lime", "damp": "Plaster_Damp", "brick": "Brick_Grey", "stone": "Stone_Rubble", "planks": DARK, "worn": WORN, "pale": "Timber_Pale"}


def _levels(z0, z1, dry, wood):
    z = np.array([0, 1.3] if dry else [0, .14, .42, 1.1, 2.3] if wood else [0, .14, .34, .64, 1.05, 1.6, 2.3, 3.1, 4.2, 5.5])
    z = z[(z < z1 - z0 - .12) | (z == 0)]     # a short panel still needs both of its edges
    return np.append(z, z1 - z0) + z0


def _skin_cuts(m, L, wood, lap, board, dry):
    """Stations along the face, how proud each stands and its (grime, wear)."""
    if lap:      # horizontal weatherboards, each lower edge proud of the one below
        s = np.linspace(0, L, max(1, round(L / 2.0)) + 1)
        off, tone = np.zeros(len(s)), np.tile([.2, .12], (len(s), 1))
    elif wood:
        n = max(1, round(L / (board * (1 + .15 * m.rng.uniform(-1, 1)))))
        cuts = np.linspace(0, L, n + 1)
        if n > 2:
            cuts[1:-1] += np.array([m.rng.uniform(-.025, .025) for _ in range(n - 1)])
        s = np.stack([cuts[:-1] + .002, cuts[1:] - .002], 1).ravel()   # boards laid with one edge proud of the next
        lift = np.array([m.rng.uniform(0, .006) for _ in range(n)])
        flip = m.rng.random() < .5
        off = np.stack([lift + (.002 if flip else -.002), lift + (-.002 if flip else .002)], 1).ravel()
        s[0], s[-1] = 0, L
        tone = np.stack([[.12 + .3 * m.rng.random() for _ in range(n)], [.05 + .25 * m.rng.random() ** 2 for _ in range(n)]], 1).repeat(2, 0)
    else:
        n = max(1, round(L / (1.0 if dry else .45)))
        s = np.linspace(0, L, n + 1)
        off = np.zeros(len(s))
        tone = np.tile([.16, .05], (len(s), 1))
    return s, off, tone


def _weather_face(O, col, X, Y, Z, S, zt, z0, kind, seed, dry, drip):
    """Unevenness, lost lime and drip runs of plaster, brick and stone, written into O and col."""
    w = Noise(f"{seed}w", 1.1)(X, Y, Z)
    O += .007 * w
    if kind in ("plaster", "damp") and not dry:  # G is the share of lime lost: feet, ends and a few leaks. R at the head hangs drip runs
        foot = np.exp(-(Z - z0) / .5) * (.9 if z0 < .05 else 0)
        q = Noise(f"{seed}p", .9)(X, Y, Z * .7) * .5 + .5
        lost = np.clip((foot + .10) * np.clip(q * 1.9 - .55, 0, 1) + .85 * np.clip(q - .80, 0, 1) * 2.2, 0, .8)
        edge = np.zeros_like(lost)
        edge[1:-1, 1:-1] = 1
        O -= .010 * lost * edge
        col[..., 1] = lost * (.8 if kind == "damp" else .62)
        hang = float(drip) if isinstance(drip, bool) else ((S >= drip[0] - .06) & (S <= drip[1] + .06)).astype(float)
        head = hang * np.exp(-(zt[None, :] - Z) / .30) * (.25 + .5 * (Noise(f"{seed}g", .8)(X, Y, 0) * .5 + .5))
        col[..., 0] = np.clip(.08 + .20 * (Noise(f"{seed}h", 1.4)(X, Y, Z * .5) * .5 + .5) + head, 0, 1)
    elif kind in ("stone", "brick"):
        O += (.028 if kind == "stone" else .004) * Noise(f"{seed}r", .28)(X, Y, Z)
    O[:, 0] = O[:, -1] = 0


def _board_faces(m, P, col, uv, x, y, zt, s, O, nrm, z0, out, kind, wood, dry):
    """Boards over their backing sheet. Returns the face moved back behind that sheet, for the returns at the ends."""
    lap = not wood
    for i in range(0, P.shape[1 if wood else 0], 2):       # every board is its own face with its own piece of grain
        k = (slice(None), slice(i, i + 2)) if wood else slice(i, i + 2)
        sheet(m, P[k], _MAT[kind], col[k], uv[k])
    rear = out + float(O.min()) - BED
    k = np.arange(len(s)) if lap else np.append(np.arange(0, len(s), 2), len(s) - 1)       # follows a sloping head
    zb = np.stack([np.full(len(k), z0), zt[k]])
    sheet(m, np.stack([np.broadcast_to(x[k] + nrm[0] * rear, zb.shape), np.broadcast_to(y[k] + nrm[1] * rear, zb.shape), zb], -1), JOINT, (SOOT, 0, 0, 1.0 if dry else 0))
    return P - np.array([*(nrm * (O.max() - O.min() + BED)), 0])       # the returns below end behind that sheet


def skin(m: Mesh, p0, p1, z0, top, kind, out=0.0, seed=0, board=.21, dry=False, edges=True, thick=.09, drip=True):
    """One wall face from p0 to p1 (outside on the right of travel), standing `out` metres off the line.
    drip: True where an eave, beam or sill stands over the top edge, False where the wall simply carries on, or (a, b) metres along it."""
    p0, p1 = np.asarray(p0, float)[:2], np.asarray(p1, float)[:2]
    L = float(np.linalg.norm(p1 - p0))
    if L < .02:
        return
    d = (p1 - p0) / L
    nrm = np.array([d[1], -d[0]])
    ztop = (lambda x, y: np.full(np.shape(x), float(top))) if np.isscalar(top) else np.vectorize(top)
    wood, lap = kind in ("planks", "worn", "pale"), kind == "lap"
    s, off, tone = _skin_cuts(m, L, wood, lap, board, dry)
    x, y = p0[0] + d[0] * s, p0[1] + d[1] * s
    zt = ztop(x, y)
    base = _levels(z0, float(zt.max()), dry, wood)
    if lap:
        k = max(1, round((float(zt.max()) - z0) / .23))
        base = np.linspace(z0, float(zt.max()), k + 1).repeat(2)[1:-1] + np.tile([.001, 0], k)
        base[0] = z0
    t = (base - z0) / max(float(zt.max()) - z0, 1e-6)
    Z = z0 + t[:, None] * (zt - z0)[None, :]
    S, O = np.broadcast_to(s, Z.shape), np.broadcast_to(off, Z.shape).copy()
    col = np.zeros(Z.shape + (4,))
    col[..., 0], col[..., 1] = tone[:, 0], tone[:, 1]
    col[..., 3] = 1.0 if dry else 0.0
    X, Y = p0[0] + d[0] * S, p0[1] + d[1] * S
    if lap:
        O[0::2] += .012
        O[1::2] -= .004
        O *= np.clip((zt - z0) / max(float(zt.max()) - z0, 1e-6), 0, 1)      # courses that thin out under a gable keep their slope
        row = np.array([[m.rng.random(), m.rng.random()] for _ in range(len(base) // 2)]).repeat(2, 0)
        col[..., 0] += .3 * row[:, :1]
        col[..., 1] += .25 * row[:, 1:] ** 2
    elif not wood:
        _weather_face(O, col, X, Y, Z, S, zt, z0, kind, seed, dry, drip)
    P = np.stack([X + nrm[0] * (out + O), Y + nrm[1] * (out + O), Z], -1)
    uv = np.stack([S, Z] if not lap else [Z, S], -1)
    if wood or lap:
        P = _board_faces(m, P, col, uv, x, y, zt, s, O, nrm, z0, out, kind, wood, dry)
    else:
        sheet(m, P, _MAT[kind], col, uv)
    if edges:
        back = np.stack([X + nrm[0] * (out - thick), Y + nrm[1] * (out - thick), Z], -1)
        c = (.2, .1, 0, 1.0 if dry else 0)
        for a, b in ((back[:, 0], P[:, 0]), (P[:, -1], back[:, -1])):
            sheet(m, np.stack([a, b], 1), _MAT[kind], c)
        sheet(m, np.stack([P[-1], back[-1]]), _MAT[kind], c)
        sheet(m, np.stack([back[0], P[0]]), _MAT[kind], c)


def cover(m: Mesh, p0, p1, z0, z1, edges="LRTB", low=.086, high=(.1130, .1085, .1185), wide=.10, mat=DARK):
    """Bevelled cover strips where a boarded panel meets its frame, on the right of p0 -> p1. L and R are the ends p0 and p1.
    They rise from behind the boards to the faces of post, sill bar and beam, high off the line, whose sides would otherwise catch a lamp behind the wall."""
    p0, p1 = np.asarray(p0, float)[:2], np.asarray(p1, float)[:2]
    L = float(np.linalg.norm(p1 - p0))
    k = min(wide, L / 2, (z1 - z0) / 2)
    if k < .02:
        return
    d = (p1 - p0) / L
    n = np.array([d[1], -d[0]])
    at = lambda u, z, o: (*(p0 + d * u + n * o), z)
    e = .019        # laps the chamfer of the timber beside it
    x0, x1, y0, y1 = (-e if "L" in edges else 0), (L + e if "R" in edges else L), (z0 - e if "B" in edges else z0), (z1 + e if "T" in edges else z1)
    outer, inner = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], [(k, z0 + k), (L - k, z0 + k), (L - k, z1 - k), (k, z1 - k)]
    for i, name in enumerate("BRTL"):
        if name in edges:
            j = (i + 1) % 4
            # square the end where the neighbouring edge has no strip
            a = inner[i] if "BRTL"[i - 1] in edges else (outer[i][0], inner[i][1]) if name in "BT" else (inner[i][0], outer[i][1])
            b = inner[j] if "BRTL"[j] in edges else (outer[j][0], inner[j][1]) if name in "BT" else (inner[j][0], outer[j][1])
            top = high[{"B": 1, "T": 2}.get(name, 0)]
            lift = low + (top - low) * (1 - k / wide)
            (u0, v0), (u1, v1) = outer[i], outer[j]     # a strip laps the timber along its own edge, not past its ends
            u0, v0, u1, v1 = (min(max(u0, 0), L), v0, min(max(u1, 0), L), v1) if name in "BT" else (u0, min(max(v0, z0), z1), u1, min(max(v1, z0), z1))
            m.add([at(u0, v0, top), at(u1, v1, top), at(*b, lift), at(*a, lift)], [(0, 1, 2, 3)], mat, color=(.25, .15, 0, 0),
                  grain=(*d, 0) if name in "BT" else (0, 0, 1))


def wall(m: Mesh, p0, p1, z0, z1, out="plaster", inn="plaster", thick=.2, seed=0, hull=False, drip=True):
    """Solid infill with separate outer and inner faces. Outside is on the right of p0 -> p1."""
    skin(m, p0, p1, z0, z1, out, thick / 2, f"{seed}o", thick=thick / 2 - .004, drip=drip)
    skin(m, p1, p0, z0, z1, inn, thick / 2, f"{seed}i", dry=True, thick=thick / 2 - .004)
    if hull:
        p0, p1 = np.asarray(p0, float)[:2], np.asarray(p1, float)[:2]
        d = (p1 - p0) / np.linalg.norm(p1 - p0)
        n = np.array([d[1], -d[0]]) * thick / 2
        f = (lambda x, y: float(z1)) if np.isscalar(z1) else z1
        m.hull_points([(*(p + n * s), z) for p in (p0, p1) for s in (-1, 1) for z in (z0, float(f(p[0], p[1])))])


def gable_infill(m: Mesh, roof, gable, z0=None, out="plaster", inn="plaster", thick=.2, truss=True, seed=0, eps=.012, outset=0.0):
    """Closes the triangle between wall plate and rafters. Outer face lies on the gable plane, moved by outset."""
    side, at = gable["side"], gable["at"]
    z0 = gable.get("z0", z0) if z0 is None else z0
    sg = 1 if side in "EN" else -1
    c = at + sg * (outset - thick / 2)
    along_y = side in "EW"
    xy = (lambda a: (c, a)) if along_y else (lambda a: (a, c))
    a0, a1 = gable["a0"], gable["a1"]
    mid = (a0 + a1) / 2
    top = lambda x, y: max(roof.under(at - sg * .01 if along_y else x, y if along_y else at - sg * .01) + eps + .05, z0 + .01)
    flip = (side in "EN") == along_y  # E: outside on the right when travelling north; N: when travelling west
    for lo, hi in ((a0, mid), (mid, a1)):
        p, q = (xy(lo), xy(hi)) if (side == "E" or side == "S") else (xy(hi), xy(lo))
        wall(m, p, q, z0, top, out, inn, thick, seed)
    if truss:
        o = sg * (thick / 2 + .035)
        pt = lambda a, z: (c + o, a, z) if along_y else (a, c + o, z)
        peak = top(*xy(mid))
        H = peak - z0
        if truss == "vent" and H > 1.1:      # quiet lime gable with a small framed vent
            yaw = {"S": 0, "E": 90, "N": 180, "W": 270}[side]
            s = min(.62, H * .28)
            px, py = (c + sg * (thick / 2 + .02), mid) if along_y else (mid, c + sg * (thick / 2 + .02))
            lattice(m, px, py, z0 + H * .42, s, s, yaw, "diamond", False, 0, DARK, .06, .07)
            m.box((px - (sg * .012 if along_y else 0), py - (0 if along_y else sg * .012), z0 + H * .42 + s / 2), (.02, s - .04, s - .04) if along_y else (s - .04, .02, s - .04), "Ink_Black")
        elif H > .7:
            q = lambda t: a0 + (a1 - a0) * t
            lim = lambda t: top(*xy(q(t)))
            m.beam(pt(q(.5), z0), pt(q(.5), peak - .05), .16, .09, DARK, .01, DRY, up=(1, 0, 0) if along_y else (0, 1, 0))
            for t in (.26, .74):
                m.beam(pt(q(t), z0), pt(q(t), lim(t) - .04), .14, .08, DARK, .01, DRY, up=(1, 0, 0) if along_y else (0, 1, 0))
            if H > 1.5:
                zc = z0 + H * .48
                s = next((t for t in np.linspace(.05, .5, 40) if lim(t) > zc + .1), .3)
                m.beam(pt(q(s), zc), pt(q(1 - s), zc), .075, .17, DARK, .01, DRY)


def counter(m: Mesh, p0, p1, z=0.0, h=.95, depth=.62, mat=DARK, hull=True, *, dressed=False):
    """Sales counter between two posts. The customer stands on the right of p0 -> p1. Cabinet and slab are let into the posts."""
    p0, p1 = np.asarray(p0, float)[:2], np.asarray(p1, float)[:2]
    L = float(np.linalg.norm(p1 - p0))
    d = (p1 - p0) / L
    n, yaw, mid = np.array([d[1], -d[0]]), math.degrees(math.atan2(d[1], d[0])), (p0 + p1) / 2
    r = rz(yaw)
    k = 3
    xs, ys = np.linspace(-L / 2 - .04, L / 2 + .04, 7), np.array([-depth / 2, -depth / 2 + .012, 0, depth / 2 - .012, depth / 2])
    zz = np.array([-.012, 0, -.004, 0, -.012])
    dip = np.outer([.3, 1, .5, .2, 0], [0, .5, 1, .8, 1, .4, 0]) * .006
    P = np.stack([np.stack([xs, np.full(7, y), h + b - dip[j]], 1) for j, (y, b) in enumerate(zip(ys, zz))])
    P = np.concatenate([P[:1] - [0, 0, .06], P, P[-1:] - [0, 0, .06]])
    col = np.zeros(P.shape[:2] + (4,))
    col[..., 0], col[..., 1], col[..., 3] = .15, .55, 1
    col[1:3, 1:-1, 1] = .9
    uv = None
    if dressed:
        # Run the grain along the long board and roll the texture over its lip.
        u = np.vstack([np.zeros(len(xs)), np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=2), axis=0)])
        uv = np.stack([-u, P[..., 0]], -1)
        col[..., 0] = np.array([.42, .19, .11, .17, .16, .22, .41])[:, None]
        col[..., 1] = .10 + np.outer([.15, .76, .93, .66, .86, .38, .12], [.16, .58, 1, .57, .88, .39, .18])
    sheet(m, P @ r.T + [mid[0], mid[1], z], WORN, col, uv)
    m.box((mid[0], mid[1], z + h - .036), (L + .076, depth - .004, .05), WORN, yaw, .004, (.2, .4, 0, 1))
    m.box((mid[0], mid[1], z + (h - .06) / 2), (L + .05, depth - .16, h - .06), mat, yaw, .008, (.3, .1, 0, 1))
    c = mid + n * (depth / 2 - .072)
    bays = max(1, round(L / .75))
    for i in range(bays):
        q = c + d * (L * ((i + .5) / bays - .5))
        m.box((q[0], q[1], z + h * .48), (L / bays - .15, .026, h * .62), mat, yaw, .01, (.3, .2, 0, 1))
    m.box((c[0], c[1], z + .06), (L + .04, .05, .12), mat, yaw, .008, (.5, .35, 0, 1))
    if hull:
        m.hull_box((mid[0], mid[1], z + h / 2), (L, depth, h), yaw)


def _boards(m, x0, x1, y0, y1, z, along, mat, up, width, tone, wear):
    w, L = (y1 - y0, x1 - x0) if along == "x" else (x1 - x0, y1 - y0)
    n = max(1, round(w / width))
    cuts = np.linspace(0, w, n + 1)
    lift = np.array([m.rng.uniform(-BOARD_LIFT, BOARD_LIFT) for _ in range(n)])
    slit = .003 if up else .002
    s = np.stack([cuts[:-1] + slit, cuts[1:] - slit], 1).ravel()
    h = np.stack([lift, lift] if up else [lift + .008, lift - .008], 1).ravel()
    own = np.arange(n).repeat(2)
    t = np.linspace(0, L, max(2, int(L / (1.5 if up else 4)) + 1))
    S, T = np.meshgrid(s, t)
    H = np.broadcast_to(h, S.shape) * (1 if up else -1)
    P = np.stack([x0 + T, y1 - S, z + H], -1) if along == "x" else np.stack([x0 + S, y0 + T, z + H], -1)
    col = np.zeros(S.shape + (4,))
    col[..., 0] = np.array([tone * (.6 + .8 * m.rng.random()) for _ in range(n)])[own]
    mid = np.exp(-(((S - w / 2) / (w * .28)) ** 2)) * np.exp(-(((T - L / 2) / (L * .42)) ** 2))
    col[..., 1], col[..., 3] = wear * mid + .05, 1
    uv = np.stack([S, T], -1)
    turn = 1 if up == (along != "x") else -1
    bed = z - (BOARD_LIFT + .006 if up else -(BOARD_LIFT + .016))
    B = P[:, [0, -1]].copy()
    B[..., 2] = bed
    sheet(m, B[:, ::turn], mat, (.8, 0, 0, 1))
    for i in range(0, P.shape[1], 2):
        k = slice(i, i + 2)
        sheet(m, P[:, k][:, ::turn], mat, col[:, k][:, ::turn], uv[:, k][:, ::turn])


def floor_boards(m: Mesh, x0, x1, y0, y1, z, along="x", width=.27, hull=True, mat=WORN, wear=.7):
    """Plank floor, top at z."""
    _floor(m, x0, x1, y0, y1, z, along, mat, True, width, .25, wear)
    if hull:
        m.hull_box(((x0 + x1) / 2, (y0 + y1) / 2, z - .08), (x1 - x0, y1 - y0, .16))


def ceiling(m: Mesh, x0, x1, y0, y1, z, along="y", width=.32, mat=DARK, soot=.3):
    """Boarded ceiling seen from below, underside at z."""
    _floor(m, x0, x1, y0, y1, z, along, mat, False, width, soot, 0.0)


def _floor(m, x0, x1, y0, y1, z, along, mat, up, width, tone, wear):
    """Boards as separate faces over a bed, with the correct winding for its direction."""
    keep = m.count
    _boards(m, x0, x1, y0, y1, z, along, mat, up, width, tone, wear)
    q = m.faces[-1]
    p = np.vstack([m.v[-1][i - m.count + len(m.v[-1])] for i in q])
    n = np.cross(p[2] - p[0], p[3] - p[1])
    if (n[2] > 0) != up:
        k = len(m.faces) - 1
        while k >= 0 and m.faces[k][0] >= keep:
            m.faces[k], m.fuv[k] = m.faces[k][::-1], m.fuv[k][::-1]
            k -= 1


def _slabs(m, rects, z, mat, bevel, frame, origin, jitter, tone, wear=None, moss=.2):
    """Many chamfered slabs at once: rects (n, 4) as a0, b0, a1, b1 in the frame's first two axes, facing its third."""
    R = np.asarray(rects, float)
    if not len(R):
        return
    n, b = len(R), bevel
    rnd = np.array([m.rng.random() for _ in range(n * 4)]).reshape(n, 4)
    h = rnd[:, 0] * jitter
    a0, b0, a1, b1 = R.T
    lo = np.stack([np.stack([a0, b0], 1), np.stack([a1, b0], 1), np.stack([a1, b1], 1), np.stack([a0, b1], 1)], 1)
    wob = (np.array([m.rng.uniform(-.25, .25) for _ in range(n * 8)]).reshape(n, 4, 2)) * b
    hi = np.stack([np.stack([a0 + b, b0 + b], 1), np.stack([a1 - b, b0 + b], 1), np.stack([a1 - b, b1 - b], 1), np.stack([a0 + b, b1 - b], 1)], 1) + wob
    tilt = (rnd[:, 1:4] - .5) * jitter * .7
    V = np.zeros((n, 8, 3))
    V[:, :4, :2], V[:, 4:, :2] = lo, hi
    V[:, :4, 2] = z - b * 1.3
    V[:, 4:, 2] = z + h[:, None] - jitter + np.stack([tilt[:, 0], tilt[:, 1], tilt[:, 2], tilt.sum(1) * 0], 1)
    f, o = np.asarray(frame, float), np.asarray(origin, float)
    q = np.array([(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    Q = (np.arange(n)[:, None, None] * 8 + q[None]).reshape(-1, 4)
    off = np.array([[m.rng.random() * 9, m.rng.random() * 9] for _ in range(n)])
    uv = V[..., :2] + off[:, None]
    col = np.zeros((n, 8, 4))
    col[..., 0] = (tone * (.5 + rnd[:, 1]))[:, None]
    col[:, :4, 0] += .22
    col[:, :4, 2] = moss
    col[:, 4:, 1] = .12 + .2 * rnd[:, 2][:, None]
    if wear is not None:
        c = V[:, :, :2].mean(1)
        col[:, 4:, 1] += wear(c[:, 0], c[:, 1])[:, None]
    emit(m, V.reshape(-1, 3) @ f.T + o, Q, mat, uv[:, :, :].reshape(-1, 2)[Q], np.clip(col.reshape(-1, 4), 0, 1))


def floor_stone(m: Mesh, x0, x1, y0, y1, z, mat="Stone_Paver", size=(.62, .42), hull=True, dry=1.0):
    """Coursed paving, top at z, over a dark joint bed."""
    rects, y, k = [], y0, 0
    while y < y1 - 1e-6:
        h = min(size[1] * m.rng.uniform(.85, 1.15), y1 - y)
        if y1 - y - h < size[1] * .45:
            h = y1 - y
        x = x0 - (size[0] * m.rng.uniform(.2, .8))
        while x < x1 - 1e-6:
            w = size[0] * m.rng.uniform(.75, 1.3)
            a, b = max(x, x0), min(x + w, x1)
            if x1 - b < size[0] * .3:
                b = x1
                w = b - x + 1
            if b - a > .05:
                rects.append((a, y, b, y + h))
            x += w
        y += h
        k += 1
    keep = m.count
    _slabs(m, rects, z, mat, .010 if size[0] > .4 else .006, np.eye(3), (0, 0, 0), .007, .3, lambda a, b: .35 * np.exp(-(((a - (x0 + x1) / 2) / max(.6, (x1 - x0) * .3)) ** 2)), .08)
    m.c[-1][:, 3] = dry
    sheet(m, [[(x0, y0, z - .017), (x1, y0, z - .017)], [(x0, y1, z - .017), (x1, y1, z - .017)]], "Earth", (.6, 0, .1, dry))
    if hull:
        m.hull_box(((x0 + x1) / 2, (y0 + y1) / 2, z - .1), (x1 - x0, y1 - y0, .2))


def masonry(m: Mesh, p0, p1, z0, z1, mat="Stone_Ashlar", course=.32, length=.66, out=0.0, jitter=.012, bevel=.018, moss=.3):
    """Coursed block facing, outside on the right of p0 -> p1. A dark backing closes the joints."""
    p0, p1 = np.asarray(p0, float)[:2], np.asarray(p1, float)[:2]
    L = float(np.linalg.norm(p1 - p0))
    if L < .05 or z1 - z0 < .04:
        return
    d = (p1 - p0) / L
    n = np.array([d[1], -d[0], 0.0])
    if mat in ("Stone_Rubble", "Brick_Grey"):   # these textures draw their own joints: relief only
        g, amp, mean = (.17, .030, .004) if mat == "Stone_Rubble" else (.5, .004, 0)
        s, z = np.linspace(0, L, max(2, round(L / g)) + 1), np.linspace(z0, z1, max(1, round((z1 - z0) / g)) + 1)
        S, Z = np.meshgrid(s, z)
        X, Y = p0[0] + d[0] * S, p0[1] + d[1] * S
        a = Noise(f"{p0[0]:.2f}{p0[1]:.2f}", .22)(X, Y, Z)
        O = out + mean + amp * a
        O[:, [0, -1]] = out + mean
        col = np.zeros(S.shape + (4,))
        col[..., 0], col[..., 1], col[..., 2] = .25 - .2 * a, .12 + .12 * a, moss * np.clip(.5 - a, 0, 1)
        P = np.stack([X + n[0] * O, Y + n[1] * O, Z], -1)
        sheet(m, P, mat, np.clip(col, 0, 1), np.stack([S, Z], -1))
        for e, k in ((0, 1), (-1, -1)):   # returns, top edge
            q = np.stack([P[:, e] - n * .1, P[:, e]], 1)
            sheet(m, q[:, ::k], mat, (.3, .1, 0, 0))
        sheet(m, np.stack([P[-1], P[-1] - n * .12]), mat, (.3, .2, moss, 0))
        return
    f = np.stack([[d[0], d[1], 0.0], [0, 0, 1.0], n], 1)
    k = max(1, round((z1 - z0) / course))
    zs = np.linspace(0, z1 - z0, k + 1)
    if k > 1:
        zs[1:-1] += np.array([m.rng.uniform(-.04, .04) for _ in range(k - 1)])
    rects = []
    for a, b in zip(zs, zs[1:]):
        x = -length * m.rng.uniform(0, .7)
        while x < L - 1e-6:
            w = length * m.rng.uniform(.65, 1.35)
            lo, hi = max(x, 0), min(x + w, L)
            if L - hi < length * .3:
                hi, w = L, L - x + 1
            if hi - lo > .04:
                rects.append((lo, a, hi, b))
            x += w
    o = np.array([p0[0], p0[1], z0]) + n * out
    _slabs(m, rects, .012, mat, bevel, f, o, jitter, .35, None, moss)
    q = o - n * .016
    dd = np.array([d[0], d[1], 0]) * L
    up = np.array([0, 0, z1 - z0])
    sheet(m, [[q, q + dd], [q + up, q + dd + up]], "Earth", (.7, 0, .3, 0))


def plinth(m: Mesh, x0, x1, y0, y1, z1, z0, mat="Stone_Ashlar", cap=True, sides="SENW", hull=True, moss=.3, gaps=None, capmat=None, over=.05):
    """Base course from grade z0 up to z1 around a rectangle. gaps: {side: [(a0, a1)]} left open for steps."""
    c = {"S": ((x0, y0), (x1, y0)), "E": ((x1, y0), (x1, y1)), "N": ((x1, y1), (x0, y1)), "W": ((x0, y1), (x0, y0))}
    ch = .16 if cap else 0.0
    for s in sides:
        p, q = np.array(c[s][0], float), np.array(c[s][1], float)
        L = float(np.linalg.norm(q - p))
        d = (q - p) / L
        n = np.array([d[1], -d[0]])
        spans, at = [], 0.0
        for a, b in sorted((gaps or {}).get(s, [])):
            lo, hi = sorted((float((np.array([a, a]) - p) @ np.abs(d)) if False else (a - (p @ np.abs(d))) * np.sign(d.sum()), (b - (p @ np.abs(d))) * np.sign(d.sum())))
            spans.append((at, max(at, lo)))
            at = hi
        spans.append((at, L))
        for a, b in spans:
            if b - a < .05:
                continue
            masonry(m, p + d * a, p + d * b, z0, z1 - ch, mat, moss=moss, course=.32 if mat == "Stone_Ashlar" else .24, length=.66 if mat == "Stone_Ashlar" else .42,
                    jitter=.012 if mat == "Stone_Ashlar" else .03, bevel=.018 if mat == "Stone_Ashlar" else .03)
            if cap:
                x = a
                while x < b - 1e-6:
                    w = m.rng.uniform(.8, 1.3)
                    e = b if b - x - w < .4 else x + w
                    mid = p + d * (x + e) / 2 + n * (over / 2 - .15)
                    m.box((mid[0], mid[1], z1 - ch / 2 - .002 * m.rng.random()), (e - x - .008, .30 + over, ch), capmat or "Stone_Ashlar",
                          math.degrees(math.atan2(d[1], d[0])), .02, (.3, .3, moss * .5, 0))
                    x = e
    if hull:
        m.hull_box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0))


# -- roof furniture -------------------------------------------------------------------------------------------
def vent(m: Mesh, roof, x, y, axis="x", w=1.5, d=.9, seed=0):
    """Raised smoke louvre with its own small tiled roof. Returns the smoke point."""
    from tools.shuangjin.arch.roofs import Roof
    z = roof.top(x, y)
    hx, hy = (w / 2, d / 2) if axis == "x" else (d / 2, w / 2)
    lo = min(roof.top(x + a * hx, y + b * hy) for a in (-1, 1) for b in (-1, 1)) - .05
    top = z + .62
    for a in (-1, 1):
        for b in (-1, 1):
            m.box((x + a * hx, y + b * hy, (lo + top) / 2), (.09, .09, top - lo), DARK, 0, .01, (.6, .1, 0, .5))
    for i in range(3):
        q = z + .22 + i * .13
        for s in (-1, 1):
            m.box((x, y + s * hy, q), (2 * hx, .02, .11), DARK, np.array([[1, 0, 0], [0, .8, .6 * -s], [0, .6 * s, .8]]), 0, (.8, .1, 0, .6))
            m.box((x + s * hx, y, q), (.02, 2 * hy, .11), DARK, np.array([[.8, 0, .6 * s], [0, 1, 0], [-.6 * s, 0, .8]]), 0, (.8, .1, 0, .6))
    Roof(x - hx, x + hx, y - hy, y + hy, top, axis=axis, over=.24, pitch=27, lift=.02, sag=0, ridge_h=.16, seed=f"v{seed}", verge={s: "plaster" for s in "NSEW"}).build(m)
    return (x, y, top)


def chimney(m: Mesh, roof, x, y, s=.52, rise=1.0):
    """Brick flue with an open tiled cap. Returns the smoke point."""
    z = roof.top(x, y)
    z0, z1 = z - .5, z + rise
    k = s / 2
    c = [(x - k, y - k), (x + k, y - k), (x + k, y + k), (x - k, y + k)]
    for i in range(4):
        masonry(m, c[i], c[(i + 1) % 4], z0, z1, "Brick_Grey", .085, .24, 0, .006, .006, .2)
    m.box((x, y, z0 - .02), (s + .12, s + .12, .09), "Timber_Dark", 0, .012, (.8, .1, 0, 1))      # trimmer under the flue, seen from open-roofed rooms
    m.box((x, y, z1 - .02), (s + .10, s + .10, .07), "Brick_Grey", 0, .012, (.6, .2, .1, 0))
    m.box((x, y, z1 + .02), (s - .16, s - .16, .05), "Ink_Black", 0, 0, (1, 0, 0, 0))
    for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        m.box((x + a * k * .72, y + b * k * .72, z1 + .10), (.11, .11, .2), "Brick_Grey", 0, .008, (.8, .1, 0, .3))
    v = np.array([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0), (0, 0, .24 / (k + .12))]) * (k + .12) + [x, y, z1 + .22]
    m.add(v, [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], "Tile_Roof", color=(.6, .1, .2, 0))
    m.box((x, y, z1 + .205), (s + .24, s + .24, .04), "Tile_Roof", 0, .01, (.6, .2, .1, 0))
    m.hull_box((x, y, (z0 + z1) / 2 + .1), (s, s, z1 - z0 + .4))
    return (x, y, z1 + .3)
