"""Small CPU mesh builder for Shuangjin's residents. Right-handed, metres, forward -Y.

Trade equipment is built in attachment space and then fitted to the wearer.
Keeping this separate from bpy permits independent mesh tests.
"""
from dataclasses import dataclass
from math import cos, dist, pi, sin, sqrt, tau


def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def mix(a, b, f):
    return tuple(x + (y - x) * f for x, y in zip(a, b))


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def unit(a):
    return mul(a, 1 / max(sqrt(dot(a, a)), 1e-15))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def clamp(x, lo=0., hi=1.):
    return max(lo, min(x, hi))


def ease(lo, hi, value):
    x = clamp((value - lo) / (hi - lo))
    return x * x * (3. - 2. * x)


def rotate(p, rot):
    """Blender XYZ Euler angles in radians."""
    if not any(rot):
        return p
    x, y, z = p
    a, b, c = rot
    y, z = y * cos(a) - z * sin(a), z * cos(a) + y * sin(a)
    x, z = x * cos(b) + z * sin(b), z * cos(b) - x * sin(b)
    return (x * cos(c) - y * sin(c), y * cos(c) + x * sin(c), z)


def spline(rows, t):
    """Interpolate a table of (abscissa, x, y, ...) with nonuniform cubics."""
    if t <= rows[0][0]:
        return rows[0][1:]
    if t >= rows[-1][0]:
        return rows[-1][1:]
    j = next(i for i, row in enumerate(rows) if row[0] >= t)
    a, b, c, d = rows[max(0, j - 2)], rows[j - 1], rows[j], rows[min(len(rows) - 1, j + 1)]
    r = c[0] - b[0]
    u = (t - b[0]) / r
    e = u * u * (3. - 2. * u)
    s = r * u * (1. - u) ** 2 / (c[0] - a[0])
    f = r * u * u * (u - 1.) / (d[0] - b[0])
    return tuple(v + (w - v) * e + (w - p) * s + (q - v) * f
                 for p, v, w, q in zip(a[1:], b[1:], c[1:], d[1:]))


def sample(points, n):
    rows = [(i, *pt) for i, pt in enumerate(points)]
    return [spline(rows, i * (len(rows) - 1) / (n - 1)) for i in range(n)]


@dataclass
class Part:
    name: str
    mat: str
    verts: list
    faces: list
    uvs: list | None
    smooth: bool
    anchor: str
    # Linear RGB modulation can vary at every vertex. 'skin' is a weight field.
    tint: list | None = None
    skin: object = None
    # Period in U and V for a closed mesh with a welded UV seam.
    repeat: tuple = (0., 0.)


_ZERO = (0., 0., 0.)


class Model:
    def __init__(self):
        self.parts = []
        self.pivot = 'body'
        self.binding = None

    def anchor(self, key):
        self.pivot = key
        self.binding = None

    def mesh(self, name, mat, verts, faces, uvs=None, smooth=True):
        part = Part(name, mat, list(verts), list(faces),
                    None if uvs is None else list(uvs), smooth, self.pivot, skin=self.binding)
        self.parts.append(part)
        return part

    def grid(self, name, mat, rows, closed=False, caps=False, reverse=False,
             uvs=None, smooth=True, loop=False):
        """Quad patch in rows with shared borders. Closed rows wrap in U, loop in V."""
        n, h = len(rows[0]), len(rows)
        if n < 2 or h < 2 or any(len(row) != n for row in rows):
            raise ValueError(f"Invalid grid for {name}")
        faces = []
        for j in range(h if loop else h - 1):
            a, b = j * n, ((j + 1) % h) * n
            for i in range(n if closed else n - 1):
                k = (i + 1) % n
                faces.append((a + i, a + k, b + k, b + i))
        if caps and closed and not loop:
            faces.extend([tuple(reversed(range(n))), tuple(range(n * (h - 1), n * h))])
        if reverse:
            faces = [face[::-1] for face in faces]
        if uvs is None:
            # Develop fibre coordinates along the warp and weft, not world axes.
            width = sum(dist(row[i], row[i - 1]) for row in rows
                        for i in range(0 if closed else 1, n)) / h
            offsets = [0.]
            for row, prev in zip(rows[1:], rows):
                offsets.append(offsets[-1] + sum(map(dist, row, prev)) / n)
            total = offsets[-1]
            if loop:
                total += sum(map(dist, rows[-1], rows[0])) / n
            uvs = [(i * width / (n if closed else n - 1), y) for y in offsets for i in range(n)]
            repeat = (width if closed else 0., total if loop else 0.)
        else:
            repeat = (0., 0.)
        p = self.mesh(name, mat, [pt for row in rows for pt in row], faces, uvs, smooth)
        p.repeat = repeat
        return p

    def box(self, name, mat, center, size, bevel=0., rot=_ZERO):
        hx, hy, hz = (s * .5 for s in size)
        b = min(bevel, .9 * min(hx, hy, hz))
        if b <= 0.:
            verts = [(x * hx, y * hy, z * hz) for z in (-1, 1) for x, y in
                     ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            faces = [(3, 2, 1, 0), (4, 5, 6, 7)] + [
                (i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)]
        else:
            # Truncated cuboid: six flat fields, twelve bevels and eight triangular corners.
            verts, faces, ids = [], [], {}
            half = (hx, hy, hz)
            for k in range(8):
                for a in range(3):
                    ids[k, a] = len(verts)
                    verts.append(tuple((1 if k & (1 << j) else -1) *
                                       (half[j] if j == a else half[j] - b) for j in range(3)))
            for a in range(3):
                c, d = (a + 1) % 3, (a + 2) % 3
                for bit in (0, 1 << a):
                    faces.append(tuple(ids[k | bit, a] for k in
                                       (0, 1 << c, (1 << c) | (1 << d), 1 << d)))
                for k in range(8):
                    if not k & (1 << a):
                        j = k | (1 << a)
                        faces.append((ids[k, c], ids[k, d], ids[j, d], ids[j, c]))
            faces.extend(tuple(ids[k, i] for i in range(3)) for k in range(8))
            for i, face in enumerate(faces):
                a, c, d = [verts[k] for k in face[:3]]
                if dot(cross(sub(c, a), sub(d, a)), a) < 0:
                    faces[i] = face[::-1]
        return self.mesh(name, mat, [add(center, rotate(v, rot)) for v in verts],
                         faces, smooth=False)

    def ellipsoid(self, name, mat, center, radii, seg=16, rings=10, rot=_ZERO):
        rx, ry, rz = radii
        verts = [(0, 0, -rz)]
        faces = []
        for j in range(1, rings):
            b = pi * (j / rings - .5)
            verts.extend((rx * cos(b) * cos(i * tau / seg), ry * cos(b) * sin(i * tau / seg),
                          rz * sin(b)) for i in range(seg))
        verts.append((0, 0, rz))
        top = len(verts) - 1
        for i in range(seg):
            a, b = i + 1, (i + 1) % seg + 1
            faces.append((0, b, a))
            for _ in range(rings - 2):
                faces.append((a, b, b + seg, a + seg))
                a, b = a + seg, b + seg
            faces.append((a, b, top))
        return self.mesh(name, mat, [add(center, rotate(v, rot)) for v in verts], faces)

    def tube(self, name, mat, points, radius, sides=8, closed=False, caps=True):
        """Parallel-transport frame with seam twist distributed around closed paths."""
        from math import atan2
        points = list(points)
        n = len(points)
        radii = [radius] * n if isinstance(radius, (int, float)) else list(radius)
        if len(radii) != n or n < (3 if closed else 2):
            raise ValueError(f"Invalid path for {name}")
        dirs = [unit(sub(points[(i + 1) % n], points[i])) for i in range(n if closed else n - 1)]
        ts = [unit(add(dirs[i - 1], dirs[i])) if closed or 0 < i < n - 1 else
              (dirs[0] if i == 0 else dirs[-1]) for i in range(n)]
        v = unit(cross(ts[0], (0., 0., 1.) if abs(ts[0][2]) < .93 else (0., 1., 0.)))
        uvec = [v]
        for i in range(1, n + int(closed)):
            t0, t1 = ts[i - 1], ts[i % n]
            v = unit(sub(v, mul(add(t0, t1), dot(v, t1) / max(1e-8, 1 + dot(t0, t1)))))
            uvec.append(v)
        twist = atan2(dot(cross(v, uvec[0]), ts[0]), dot(v, uvec[0])) if closed else 0.
        rows = []
        for i, (p, r, t, u) in enumerate(zip(points, radii, ts, uvec)):
            w = cross(t, u)
            row = []
            for j in range(sides):
                a = tau * j / sides + twist * i / n
                row.append(add(p, add(mul(u, r * cos(a)), mul(w, r * sin(a)))))
            rows.append(row)
        return self.grid(name, mat, rows, closed=True, caps=caps, loop=closed)

    def lathe(self, name, mat, center, profile, seg=24, rot=_ZERO, caps=True):
        rows = [[add(center, rotate((r * cos(tau * i / seg), r * sin(tau * i / seg), z), rot))
                 for i in range(seg)] for r, z in profile]
        return self.grid(name, mat, rows, closed=True, caps=caps)

    def ring(self, name, mat, center, radius, wire, seg=24, sides=6, rot=_ZERO):
        pts = [add(center, rotate((radius * cos(tau * i / seg), radius * sin(tau * i / seg), 0.), rot))
               for i in range(seg)]
        return self.tube(name, mat, pts, wire, sides=sides, closed=True)
