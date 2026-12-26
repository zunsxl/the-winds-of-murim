"""Remove short faceted ridges from the residents' facial features.

Work on the original welded mesh in the 256-unit portrait frame. One
unit here is about 0.75 mm. No reindexing, UV or topology changes.
"""
from pathlib import Path

import numpy as np

from cornea import LANDMARKS, contours
from figure import step
from mouth import LIPS, contact

WORK = Path(__file__).resolve().parents[3] / 'Saved' / 'ShuangjinNPC'


def _area(points, faces):
    a, b, c = points[faces].transpose(1, 0, 2)
    return np.cross(b - a, c - a)


def _unfold(points, faces, aperture):
    """Open a folded lid without turning any triangle inside out in 3D."""
    original = _area(points, faces)
    magnitude = np.linalg.norm(original, axis=1)
    axis = original / np.maximum(1.e-9, magnitude[:, None])
    # The portrait's vertical axis points down. Positive Y in the cross
    # product therefore means front facing after orthographic projection.
    forward = np.broadcast_to([0., 1., 0.], original.shape)
    current = points.copy()
    src, dst = faces.ravel(), np.roll(faces, -1, axis=1).ravel()
    degree = np.maximum(1, np.bincount(src, minlength=len(points)))

    def enforce(direction, fraction, weight):
        # Project the three corners along the signed area gradient. Constrain
        # projected coverage first, then area along the initial triangle normal.
        area = np.einsum('ij,ij->i', _area(current, faces), direction)
        shortfall = np.maximum(0., fraction * magnitude - area) * weight
        edges = current[faces[:, [1, 2, 0]]] - current[faces[:, [2, 0, 1]]]
        gradient = np.cross(edges, direction[:, None, :])
        denominator = np.maximum(.01, (gradient**2).sum((1, 2)))
        delta = gradient * (shortfall / denominator)[:, None, None]
        np.add.at(current, faces, .41 * delta)

    for _ in range(55):
        # Smooth the offset field only. The original surface stays intact
        # outside of the folded lid, even on the deeply creased brows.
        delta = current - points
        total = np.zeros_like(delta)
        np.add.at(total, src, delta[dst])
        current += .072 * (total / degree[:, None] - delta)
        enforce(forward, .20, aperture)
        enforce(axis, .65, 1.)
    for _ in range(9):
        enforce(axis, .57, 1.)
    return current


def eyes(f, tri, vertices):
    """Match the frontal face bake and the mesh on the four folded sockets."""
    result = vertices.copy()
    i = f.p.i
    if i not in (3, 8, 11, 24):
        return result
    scale = np.array([1., 1., -1.]) * (256. / .11)
    patch = (vertices - f.nose) * scale + [128., 0., 128.]
    x, d, y = patch.T
    for side, (a, b, c, e) in enumerate(LANDMARKS[i][:2]):
        if i == 11 and side == 0:
            continue
        near = (abs(x - (a + c) / 2) < 35.) & (abs(y - (b + e) / 2) < 29.) & (d < 84.)
        area = tri[near[tri].all(axis=1)]
        ids = np.unique(area)
        faces = np.searchsorted(ids, area)
        points = patch[ids]
        u, _, h = points[faces].mean(1).T
        _, _, upper, lower, dx, dy = contours(i, side, u, h)
        aperture = step(1.95, 1.1, np.hypot(dx, dy)) * step(-7., -1., np.minimum(upper, lower))
        offset = _unfold(points, faces, aperture) - points
        if i == 11:
            # The constable has a true overhang. Seat it above the lash line
            # rather than stretching the return surface across his iris.
            offset *= .56
            u, _, h = (points + offset).T
            offset[:, 2] -= step(21., 7., abs(u - 166.)) * step(20., 3., abs(h - 73.)) * 3.1
        result[ids] += offset / scale
    return result


def _normals(points, faces):
    normal = _area(points, faces)
    # Moderate area weighting avoids letting a long triangle dominate
    # the tiny facets along the alar rim.
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), .01)**.5
    summed = np.zeros_like(points)
    for col in faces.T:
        np.add.at(summed, col, normal)
    return summed / np.maximum(np.linalg.norm(summed, axis=1, keepdims=True), 1.e-8)


def _settle(points, faces, weight):
    """Cancel the height error relative to each incident edge's curvature."""
    a, b, c = faces.T
    src, dst = np.r_[a, b, c], np.r_[b, c, a]
    for _ in range(3):
        normal = _normals(points, faces)
        delta = points[dst] - points[src]
        # A chord of a smooth arc is perpendicular to the bisector of
        # its end normals. This residual vanishes even on a round tip.
        mean = (normal[src] + normal[dst]) * .5
        error = np.einsum('ij,ij->i', delta, mean)
        agreement = np.einsum('ij,ij->i', mean, mean)
        importance = step(.45, .91, agreement) / np.maximum(2., np.linalg.norm(delta, axis=1))
        value = np.bincount(src, importance * error, minlength=len(points))
        degree = np.bincount(src, importance, minlength=len(points))
        move = np.clip(value / np.maximum(degree, .28), -.85, .85)
        points += (weight * move)[:, None] * normal


def _lip_line(i, points):
    """Reconcile lip fullness along the original painted mouth curve."""
    left, right, heights, upper, lower, _ = LIPS[i]
    x, d, y = points.T
    t = (x - left) / (right - left)
    s = y - contact(heights, t)
    # Only the bare lips have an uninterrupted surface. Keep facial hair
    # and the grower's exposed teeth out of the depth fit.
    if i in (6, 8, 9, 14, 17, 19, 22, 24):
        return
    area = np.flatnonzero((abs(s) < 19.) & (abs(t - .5) < .64) & (d < 60.))
    u, depth, v = x[area], d[area], s[area]
    # Fit across neighbouring samples along the lip. Preserve the depth
    # gradient, corner slope and seam, including asymmetric smiles.
    dx = (u - u[:, None]) / 14.
    dv = (v - v[:, None]) / 5.
    basis = np.stack((np.ones_like(dx), dx, dx*dx, dv, dv*dv, dx*dv), axis=2)
    weights = np.exp(-dx*dx - dv*dv)
    rows = (basis * weights[..., None]).transpose(0, 2, 1)
    system = rows @ basis + np.diag([.01, .04, .10, .04, .1, .06])
    residual = (depth - depth[:, None])[..., None]
    offset = np.linalg.solve(system, rows @ residual)[:, 0, 0]
    # The narrow contact is deepest at centre and fades into the dimples.
    fade = step(1.09, .72, abs(2. * t[area] - 1.)) * step(17., 9., abs(v))
    seam = np.exp(-(v / 3.65)**2)
    top = np.exp(-((v + .82*upper) / 4.7)**2)
    bottom = np.exp(-((v - .64*lower) / 5.5)**2)
    amount = {1: .81, 5: 1., 11: .74, 15: .57, 16: .58, 20: .71, 21: 1., 23: .84}.get(i, .33)
    profile = amount * (.72 * seam - .42 * top - .69 * bottom)
    points[area, 1] += fade * (profile + .77 * np.clip(offset, -1.2, 1.2))


def _weaver_cheek(points):
    """Lift a short dent beyond the right mouth corner on the loom keeper."""
    # Fit this cheek in its own sloping plane, including the surrounding
    # roll toward the jaw. Do not assume the opposite cheek is identical.
    x, depth, y = points.T
    u = (x + depth - 224.) / (18. * np.sqrt(2.))
    v = (y - 177.) / 17.
    h = (depth - x + 112.) / np.sqrt(2.)
    radius = np.hypot(u, v)
    local = (radius < 1.55) & (abs(h) < 13.)
    a, b = u[local], v[local]
    basis = np.column_stack((np.ones_like(a), a, b, a*a, a*b, b*b))
    fit = np.linalg.lstsq(basis, h[local], rcond=None)[0]
    lift = (h[local] - basis @ fit) * step(1.43, .45, radius[local])
    points[local] += lift[:, None] * [.55, -.55, 0.]


def refine(f, tri, vertices):
    """Apply after faceform.refine and before any pose or facial accessories.

    The larger repairs to hair and ears need SciPy, which Blender does not
    ship. The portrait bake solves them on these same vertices.
    """
    result = ridges(f, tri, vertices)
    path = WORK / f'mend_{f.p.i:02d}.npz'
    if not path.exists():
        raise FileNotFoundError(f'{path.name} is missing: run portrait.py first')
    saved = np.load(path)
    if saved['before'].shape != result.shape or abs(saved['before']-result).max() > 2.e-6:
        raise ValueError(f'{path.name} is out of date: run portrait.py again')
    return result + (saved['after'] - saved['before'])


def ridges(f, tri, vertices):
    """Smooth the short faceted ridges of nose and lips."""
    vertices = eyes(f, tri, vertices)
    scale = np.array([1., 1., -1.]) * (256. / .11)
    patch = (vertices - f.nose) * scale + [128., 0., 128.]
    x, depth, y = patch.T
    near = (abs(x - 128.) < 85.) & (depth < 83.) & (y > 37.) & (y < 214.)
    ids = np.cumsum(near) - 1
    faces = ids[tri[near[tri].all(axis=1)]]
    original = patch[near]
    points = original.copy()
    x, depth, y = points.T
    i = f.p.i
    r = abs(x - 128.)
    nose = step(45., 25., r) * step(151., 137., y) * step(75., 99., y)
    nose *= step(38., 21., depth)
    left, right, heights, _, _, _ = LIPS[i]
    t = (x - left) / (right - left)
    line = y - contact(heights, t)
    lip = step(1.19, .82, abs(2. * t - 1.)) * step(21., 10., abs(line))
    lip *= step(58., 31., depth)
    if i in (6, 8, 9, 14, 19, 22, 24):
        lip *= 0.
        nose *= step(143., 131., y)
    # Leave room around the particularly thin triangles at the constable's
    # nostrils and the escort's septum.
    strength = .43 if i in (11, 16) else .59
    _settle(points, faces, strength * nose + .45 * lip)
    _lip_line(i, points)
    if i == 18:
        _weaver_cheek(points)
    result = vertices.copy()
    result[near] += (points - original) / scale
    return result
