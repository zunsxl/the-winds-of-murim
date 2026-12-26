"""Local filtering of baked stair-steps in the original Hua Yan hair atlas."""
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, map_coordinates, distance_transform_edt


# Centres, half-extents, direction along the lock, smoothing across and
# along it (4096 texture pixels measured from upper left). The zigzags are
# in the source maps, even in an unlit projection without the hair cards.
LOCKS = (
    (844,817,29,68, .31,1, 2.05,8.5),
    (803,816,26,48, .32,1, 3.4,8.5),
    (920,751,24,42, -.35,1, 2.9,7.2),
    (1969,2172,34,28, 1,.15, 4.6,8.),
    (2024,2106,45,23, 1,.58, 3.9,6.5),
    (3274,3970,24,24, 1,.35, 2.8,4.),
    (2829,2777,54,35, 1,-.55, 4.,7.),
    (2873,2804,32,22, 1,.46, 3.9,6.5),
    (2885,2883,34,41, 1,.24, 4.7,8.),
    (571,1558,34,31, 1,-.57, 5.2,8.5),
    (610,1531,35,29, 1,-.74, 2.2,7.),
    (642,1518,23,19, 1,.16, 1.7,5.),
    (577,1605,23,18, 1,.1, 2.7,4.),
    (2836,2985,24,35, .22,1, 4.6,7.),
    (2821,3039,27,44, -.19,1, 2.1,8.),
)


def _coverage(v, tri, uv, mat):
    # Only the opaque hair on the body texture. Jewellery and alpha cards
    # have their own textures. Protect all other body and garment charts.
    p = uv * [4096., -4096.] + [-.5, 4095.5]
    eligible = (mat == 2) & (v[tri,2].min(1) > 1.38)
    # Exclude the known jaw slivers that cross unrelated atlas islands.
    valid = (mat < 4) & ((mat != 2) | (np.ptp(p,axis=1).max(1) < 300))
    mask = Image.new('L',(4096,4096))
    draw = ImageDraw.Draw(mask)
    for keep in (True, False):
        for poly in p[valid & (eligible == keep)].reshape(-1,6).round().astype(int).tolist():
            draw.polygon(poly,fill=int(keep))
    return np.asarray(mask)


def repair(v, tri, uv, mat, pixels, key):
    """Return a copy of a native RGB map. No mesh or UV modification."""
    if pixels.shape != (4096,4096,3):
        raise ValueError('Expected original RGB body map')
    result = pixels.copy()
    if key == 'MSK':
        return result
    mask = _coverage(v,tri,uv,mat)
    for x,y,w,h,dx,dy,across,along in LOCKS:
        margin = 28
        patch = np.s_[y-h-margin:y+h+margin,x-w-margin:x+w+margin]
        active = mask[patch].astype('f')
        original = pixels[patch].astype('f')
        # Normalised convolution keeps texels in adjacent packed islands
        # out of the colour and tangent vectors.
        across *= .6
        along *= .68
        source = np.dstack((original*active[...,None],active))
        blurred = gaussian_filter(source,(across,across,0))
        yy,xx = np.mgrid[-h:h,-w:w]
        strength = np.clip((1-(xx/w)**2-(yy/h)**2)*1.75,0,1)
        feather = distance_transform_edt(active)[margin:-margin,margin:-margin]
        strength *= np.clip((feather-.5)/8.,0.,1.) * (.84 if key=='D' else 1.)
        r,c = np.where(strength>0)
        sample = np.zeros((len(r),4))
        for t in np.linspace(-2.2,2.2,17):
            d = along*t/np.hypot(dx,dy)
            coords = [r+margin+d*dy,c+margin+d*dx]
            for j in range(4):
                sample[:,j] += np.exp(-.5*t*t)*map_coordinates(blurred[...,j],coords,order=1)
        colour = sample[:,:3]/sample[:,3:]
        rr,cc = y-h+r,x-w+c
        old = result[rr,cc].astype('f')
        value = old + (colour-old)*strength[r,c,None]
        if key == 'N':
            vec = value-127.5
            value = 127.5 + 127.5*vec/np.maximum(1,np.linalg.norm(vec,axis=1,keepdims=True))
        result[rr,cc] = np.rint(value.clip(0,255))
    return result
