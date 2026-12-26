"""Blend the tucked edges behind the two pearl strings into the hair."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def repair(v, tri, uv, mat, pixels, key):
    """Return a copy of the 4K body atlas. Use original positions before trim_spike."""
    if pixels.shape != (4096, 4096, 3) or pixels.dtype != np.uint8:
        raise ValueError('Expected 4096 RGB body pixels')
    result = pixels.copy()
    if key not in ('D', 'N', 'ORM'):
        return result
    # Only the thin protrusions tucked back into the hair in the native rig.
    # The pink ornament and pearls occupy separate, untouched materials.
    x, y, z = v[tri].transpose(2, 0, 1)
    tips = (mat == 2) & (x.min(1) < -.115) & (z.max(1) > 1.524) & (z.min(1) < 1.536)
    tips &= (y.max(1) > -.005) & (y.min(1) < .05)
    opposite = (mat == 2) & (x.max(1) > .097) & (z.max(1) > 1.518) & (z.min(1) < 1.542)
    opposite &= (y.max(1) > -.005) & (y.min(1) < .046)
    tips |= opposite
    coords = uv[tips] * [4096., -4096.] + [-.5, 4095.5]
    if not len(coords) or np.ptp(coords, axis=1).max() > 20.:
        raise ValueError('Unexpected temple charts')
    mask = Image.new('L', (4096, 4096))
    draw = ImageDraw.Draw(mask)
    for poly in coords.reshape(-1, 6).round().astype(int).tolist():
        draw.polygon(poly, fill=1)
    # Include the one-texel bilinear footprint of the hair island. Explicitly
    # protect the same footprint for every other chart using this atlas.
    mask = mask.filter(ImageFilter.MaxFilter(3))
    guard = Image.new('L', mask.size)
    draw = ImageDraw.Draw(guard)
    other = (mat < 4) & (mat != 2)
    protected = uv[other] * [4096., -4096.] + [-.5, 4095.5]
    for poly in protected.reshape(-1, 6).round().astype(int).tolist():
        draw.polygon(poly, fill=1)
    row, col = np.nonzero(np.asarray(mask) & ~np.asarray(guard.filter(ImageFilter.MaxFilter(3))))
    value = pixels[row, col].astype('f')
    if key == 'D':
        # Compress the baked pearl highlights, retaining a slight variation
        # following the lock. This is a shadowed recess in the coiffure.
        brightness = (value[:, 0] - 167.).clip(-80., 70.)
        value = [111., 71., 66.] + .12 * brightness[:, None]
    elif key == 'N':
        tangent = value - 127.5
        tangent[:, :2] *= .29
        value = 127.5 + 127.5*tangent / np.maximum(1., np.linalg.norm(tangent, axis=1, keepdims=True))
    else:
        value[:, 1] = np.maximum(value[:, 1], 144.)
        value[:, 2] = 0.
    result[row, col] = np.rint(value.clip(0, 255)).astype('uint8')
    return result
