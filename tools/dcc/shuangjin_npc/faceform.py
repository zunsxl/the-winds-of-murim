"""Local cheek and jaw refinements on the original welded Tripo body.

Measurements use the same nose-centred 256-unit projection as cornea.
Only sculpt offsets are applied, so the original seams and weights remain
registered. Distances in this patch are roughly three quarters of a mm.
"""
import numpy as np

from figure import step
from mouth import LIPS, contact


# Facial midline, exposed cheek half-width (inside the side locks), chin
# landmark, chin rounding and cheek fold fill. Zero chin keeps a beard,
# hat tie or short stubble intact.
PLANES = {
    1: (127, 87, 253, 4.5, 2.2),
    2: (133, 76,   0, 0., 1.2),
    3: (130, 83,   0, 0., 1.4),
    4: (127, 61, 205, 1.6, .6),
    5: (129, 85, 230, 2.1, 1.3),
    6: (127, 82,   0, 0., 1.1),
    7: (125, 70, 228, 3.7, .6),
    8: (127, 92,   0, 0., 1.6),
    9: (119, 82,   0, 0., 1.4),
    10: (126, 72, 220, 3.2, .4),
    11: (127, 74, 218, 3.4, 1.4),
    12: (129, 87, 235, 2.1, 1.5),
    13: (125, 80, 220, 2.9, .9),
    14: (120, 81,   0, 0., 1.5),
    15: (130, 80, 233, 2.3, 1.5),
    16: (130, 74, 208, 1.8, 1.1),
    17: (132, 89, 242, 1.4, 1.7),
    18: (125, 72, 224, 1.6, 1.3),
    19: (127, 85,   0, 0., 1.8),
    20: (132, 86, 236, 2.2, 1.3),
    21: (122, 71, 226, 3.8, .8),
    22: (126, 76,   0, 0., 1.),
    23: (127, 84, 236, 2., 1.1),
    24: (124, 80,   0, 0., 1.2),
}


def _fair(points, edges, amount):
    """Relax only the normal component of a one-ring Laplacian.

    Tangential drift on these irregular triangles would drag the painted
    smile or change the shape of a UV island. Estimate the local tangent
    plane from the incident edge directions, independent of winding.
    """
    a, b = edges.T
    src, dst = np.r_[a, b], np.r_[b, a]
    degree = np.bincount(src, minlength=len(points))
    for _ in range(3):
        delta = points[dst] - points[src]
        inverse = 1. / np.maximum(1., np.linalg.norm(delta, axis=1))
        direction = delta * inverse[:, None]
        covariance = np.zeros((len(points), 3, 3))
        np.add.at(covariance, src, direction[:, :, None] * direction[:, None, :])
        normal = np.linalg.eigh(covariance)[1][:, :, 0]
        projection = np.einsum('ij,ij->i', normal[src], direction)
        length = np.bincount(src, projection, minlength=len(points))
        length /= np.maximum(.01, np.bincount(src, inverse, minlength=len(points)))
        points += normal * (amount * (degree >= 3) * np.clip(length, -1.6, 1.6))[:, None]


def refine(f, edges, vertices):
    """Return a copy in normalized body space, after cornea.refine."""
    cx, width, chin, rounding, fill = PLANES[f.p.i]
    scale = np.array([1., 1., -1.]) * (256. / .11)
    patch = (vertices - f.nose) * scale + [128., 0., 128.]
    u, depth, v = patch.T
    near = (abs(u - cx) < width + 20) & (depth < 98) & (v > 70) & (v < 266)
    local = np.cumsum(near) - 1
    links = local[edges[near[edges].all(axis=1)]]
    original = patch[near]
    points = original.copy()
    u, depth, v = original.T
    x = u - cx
    r = abs(x)
    # Keep out of the orbital rim, nasal cartilage and temple hair.
    depth_limit = step(97, 73, depth) if f.p.i == 1 else step(84, 53, depth)
    mask = step(width, width - 19, r) * depth_limit * step(94, 112, v)
    mask *= 1. - step(41, 26, r) * step(154, 144, v)
    if chin:
        mask *= step(chin + 5, chin - 4, v)
    elif f.p.i == 2:
        mask *= step(192, 170, v)
    else:
        # Protect the projected tips of the moustaches.
        limit = {3: 133, 6: 141, 24: 127}.get(f.p.i, 146)
        mask *= step(limit, limit - 18, v) * step(31, 53, r)

    # Spare the vermilion edge. Lightly soften the ridges where a smile
    # folds into the cheek and even out ripples below the cheekbone.
    left, right, heights, top, bottom, _ = LIPS[f.p.i]
    t = (u - left) / (right - left)
    side = abs(2 * t - 1)
    line = v - contact(heights, t)
    lips = step(1.34, .84, side) * step(20, 8, abs(line))
    # Deep folds on the fish seller and grower contain slender triangles.
    amount = .22 if f.p.i in (6, 17) else .49
    _fair(points, links, mask * amount * (1. - .8 * lips))
    fold = np.exp(-((r - 47 - .25 * (v - 133)) / 18)**2 - ((v - 136) / 23)**2)
    points[:, 1] -= mask * fill * fold

    if chin or f.p.i == 2:
        # A narrow contact between two broader lip volumes. Keep the
        # grower's exposed teeth between them and feather into the dimples.
        gap = 6.3 * step(.79, .17, abs(2 * t - 1.14)) if f.p.i == 17 else 0.
        seam = np.exp(-((line - gap * .5) / 4.2)**2)
        upper = np.exp(-((line + top * .81) / 5.6)**2)
        lower = np.exp(-((line - gap - bottom * .58) / 6.)**2)
        points[:, 1] += mask * step(1.04, .44, side) * (.63 * seam - .54 * upper - .73 * lower)

    if chin:
        # Widen the mental pad at its shoulders and lift just the apex.
        pad = mask * step(chin - 47, chin - 8, v)
        points[:, 0] += rounding * pad * x / 31 * np.exp(-(x / 42)**2)
        points[:, 2] -= rounding * pad * np.exp(-(x / 23)**2)

    if f.p.i == 7:
        # The dyer's loose side locks approach the jaw at about v=175.
        # Follow the narrowing gap down to the chin, leaving the locks,
        # corners of the mouth and eyelids in place.
        edge = 86. - 14. * step(130., 174., v)
        bare = step(edge, edge - 13., r) * step(98., 73., depth)
        bare *= step(94., 117., v) * step(225., 202., v)
        cheek = np.exp(-((v - 123.) / 32.)**2) * step(30., 60., r)
        jaw = np.exp(-((v - 188.) / 35.)**2) * step(14., 48., r)
        bare *= 1. - lips
        points[:, 0] += np.sign(x) * bare * (3.5 * cheek + 5.2 * jaw)
        points[:, 1] -= bare * (1.6 * cheek + .8 * jaw)

    result = vertices.copy()
    result[near] += (points - original) / scale
    return result
