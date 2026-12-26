"""Reconnect the short split on Hua Yan's jaw below the cheek."""
import numpy as np


def repair(v, tri, uv, mat):
    """Return a copy of Blender loop UVs. The original maps are untouched."""
    result = uv.copy()
    hair = np.flatnonzero(mat == 2)
    centre = v[tri[hair]].mean(axis=1)
    local = (np.abs(centre - [-.046, -.055, 1.426]) < [.009, .027, .011]).all(axis=1)
    span = np.linalg.norm(uv[hair] - np.roll(uv[hair], 1, axis=1), axis=2)
    faces = hair[local & (span.max(axis=1) > .052)]
    if not len(faces):
        return result

    # Two tiny wedges meet the far corner of a detached ear chart.
    ear = faces[v[tri[faces], 0].mean(axis=1) < -.050]
    for f in ear:
        for j, (x, y, _) in enumerate(v[tri[f]]):
            if x > -.051:
                result[f, j] = [.9285, .104]
            elif y > -.052:
                result[f, j] = [.929, .101]
    faces = np.setdiff1d(faces, ear)

    # These loops cross several atlas islands but belong to jaw skin.
    # Extend the neck and rear jaw charts into their skin-coloured padding.
    skin = mat == 0
    for rear, origin in ((False, [.77, .45]), (True, [.029, .034])):
        group = faces[(v[tri[faces], 1].mean(axis=1) > -.0475) == rear]
        if not len(group):
            continue
        verts, indices = np.unique(tri[group], return_inverse=True)
        xyz = v[verts] * 1000
        points = (uv[skin] - origin) * 4096
        anchor = np.max(abs(points), axis=2) < 55
        # Match by position so split GLB and welded mesh vertices agree.
        lut = {tuple(p.round(6)): q for p, q in zip(v[tri[skin][anchor]], points[anchor])}
        mapped = np.array([lut.get(tuple(p.round(6)), [np.nan] * 2) for p in v[verts]])
        missing = ~np.isfinite(mapped[:, 0])
        if rear:
            # A single missing corner joins four triangles behind the jaw.
            mapped[missing] = (6., 6.)
        else:
            # Continue the chart border along the neck. The shift in
            # texels per mm samples the shadow under the curve of the jaw.
            edge = np.argsort(xyz[~missing, 1])
            ys = xyz[~missing, 1][edge]
            y = xyz[missing, 1]
            rise = xyz[missing, 2] - np.interp(y, ys, xyz[~missing, 2][edge])
            mapped[missing, 0] = np.interp(y, ys, mapped[~missing, 0][edge]) + rise * 1.9
            mapped[missing, 1] = rise * .95 + 1.
        result[group] = (mapped / 4096 + origin)[indices.reshape(-1, 3)]
    return result
