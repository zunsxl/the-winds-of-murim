"""Follow the existing rose locks with fine strands on the opaque body maps.

Prepare once on the cleaned D map, then apply the same field to D, N and ORM.
The atlas, geometry and separate jewelry and hair card images stay independent.
"""
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import (distance_transform_edt, find_objects, gaussian_filter,
                           label, map_coordinates, maximum_filter)

import huayan_seam
import huayan_temple
from huayan_portrait import OUT


def _fade(a, b, x):
    t = np.clip((x-a)/(b-a), 0., 1.)
    return t*t*(3. - 2.*t)


def _islands(v, tri, uv, mat):
    # Several jaw triangles cross unrelated charts in the source. Use their
    # actual repaired positions as exclusions, never as paintable hair.
    fixed = huayan_seam.repair(v, tri, uv, mat)
    fixed = huayan_temple.repair(v, tri, fixed, mat)
    unchanged = (uv == fixed).all(axis=(1, 2))
    # Material 2 also covers two shoulders, parts of the ears and jaw,
    # and a fringe of forehead. Only take the rear tail, the bun and the
    # elevated temple locks. Require all three corners to pass.
    x, y, z = v[tri].transpose(2, 0, 1)
    rear = (y > .098) | ((y > .032) & (z > 1.375))
    temples = (abs(x) > .059) & (y < -.037) & (z > 1.505)
    hair = (mat == 2) & unchanged & (rear | temples | (z > 1.56)).all(axis=1)
    hair &= np.ptp(uv, axis=1).max(1)*4096 < 300.

    def coverage(polys):
        canvas = Image.new('L', (4096, 4096))
        draw = ImageDraw.Draw(canvas)
        coords = polys * [4096., -4096.] + [-.5, 4095.5]
        for poly in coords.round().astype(int).reshape(-1, 6).tolist():
            draw.polygon(poly, fill=1)
        return np.asarray(canvas)

    # Protect both sets of skin UVs and a two-texel filtering margin. Slots
    # 4 and 5 have independent sheets with unrelated UVs.
    guard = coverage(np.concatenate((fixed[(mat < 4) & ~hair],
                                     uv[(mat == 0) & ~unchanged])))
    # A few bright ornament and skin patches are baked into the nominal
    # hair material. Skip them even when the mesh position looks plausible.
    with Image.open(OUT / 'T_HuaYan_Body_MSK.png') as image:
        semantic = np.asarray(image.convert('RGB')).max(axis=2)
    blocked = maximum_filter((guard > 0) | (semantic > 32), size=5)
    return (coverage(uv[hair]) > 0) & ~blocked


def _flow(light, mask):
    """Estimate an unoriented tangent field from the painted lock ridges."""
    # Normalised convolution avoids pulling the colours of neighbouring
    # charts across a seam. Average quadratic gradients so opposite sides
    # of a light streak reinforce the same direction.
    blur = gaussian_filter(mask, 1.4)
    toned = gaussian_filter(light*mask, 1.4) / blur.clip(.001)
    dy, dx = np.gradient(toned)
    support = mask * _fade(.18, .86, blur)

    def mean(value):
        return gaussian_filter(value * support, 4.)

    a, b = mean(dy*dy - dx*dx), mean(-2.*dx*dy)
    angle = .5 * np.arctan2(b, a)
    coherence = np.hypot(a, b) / (.19 + mean(dy*dy + dx*dx))
    return np.sin(angle), np.cos(angle), coherence


def _strands(light, mask, rng):
    """Convolve noise along curved streamlines in both directions."""
    dy, dx, coherence = _flow(light, mask)
    noise = gaussian_filter(rng.standard_normal(light.shape, dtype='f'), .45)
    grain = noise.copy()
    y, x = np.indices(light.shape, dtype='f')
    for sign in (-1., 1.):
        row, col = y.copy(), x.copy()
        vy, vx = sign*dy, sign*dx
        live = mask.copy()
        for step in range(1, 15):
            row += vy
            col += vx
            coords = [row, col]
            live *= map_coordinates(mask, coords, order=1)
            grain += live * np.exp(-.5*(step/8.)**2) * map_coordinates(noise, coords, order=1)
            # Keep the tangent continuous through the half-angle branch cut.
            iy = row.round().astype('i').clip(0, len(y)-1)
            ix = col.round().astype('i').clip(0, x.shape[1]-1)
            ty, tx = dy[iy, ix], dx[iy, ix]
            orient = np.where(vy*ty + vx*tx < 0., -1., 1.)
            vy, vx = ty*orient, tx*orient
    # Remove the broad component to keep the original dye and lock shading.
    high = grain - gaussian_filter(grain, 2.1)
    value = 2.*np.tanh(.36*high)
    return value * _fade(.08, .68, coherence)


def prepare(v, tri, uv, mat, diffuse):
    """Return apply(pixels, tag) fitted to this 4K BodyClean albedo."""
    if diffuse.shape != (4096, 4096, 3) or diffuse.dtype != np.uint8:
        raise ValueError('Expected a 4096 RGB body atlas')
    shape = diffuse.shape
    ids, count = label(_islands(v, tri, uv, mat))
    sizes = np.bincount(ids.ravel(), minlength=count+1)
    rng = np.random.default_rng(214796)
    fields = []
    for i, area in enumerate(find_objects(ids), 1):
        if sizes[i] < 140:
            continue
        # Leave small slivers and the island boundaries in their original
        # state. Padding makes the distance transform see all four edges.
        inside = ids[area] == i
        depth = distance_transform_edt(np.pad(inside, 1))[1:-1, 1:-1]
        if depth.max() < 5.:
            continue
        r, g, b = diffuse[area].astype('f').transpose(2, 0, 1)
        rose = _fade(16., 28., r-g) * _fade(14., 8., g-b) * _fade(-8., -2., g-b)
        rose *= _fade(240., 209., r)
        weight = _fade(1.5, 6., depth) * rose
        if not np.any(weight):
            continue
        light = .30*r + .59*g + .11*b
        strand = _strands(light, inside.astype('f'), rng) * weight
        strand -= weight * (strand.sum() / weight.sum())
        gy, gx = np.gradient(gaussian_filter(strand, .62))
        row, col = np.nonzero(weight)
        fields.append((row+area[0].start, col+area[1].start, strand[row, col],
                       gx[row, col]*weight[row, col], gy[row, col]*weight[row, col]))
    if not fields:
        raise ValueError('No eligible Hua Yan hair charts')
    row, col, strand, gx, gy = (np.concatenate(values) for values in zip(*fields))

    def apply(pixels, tag):
        if tag not in ('D', 'N', 'ORM') or pixels.shape != shape or pixels.dtype != np.uint8:
            raise ValueError('Expected a 4K RGB body D, N or ORM map')
        result = pixels.copy()
        values = pixels[row, col].astype('f')
        if tag == 'D':
            values *= 1. + .061*strand[:, None]
        elif tag == 'ORM':
            values[:, 1] -= 5.2*strand
        else:
            # Tangent +V is upwards on the sheet. The image rows run down.
            vector = values/127.5 - 1.
            vector[:, 0] -= .144*gx
            vector[:, 1] += .144*gy
            vector /= np.maximum(1.e-6, np.linalg.norm(vector, axis=1, keepdims=True))
            values = (vector+1.)*127.5
        result[row, col] = values.round().clip(0, 255)
        return result

    return apply
