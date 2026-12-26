"""Retouch Hua Yan's own four 4096 body maps on her unchanged UVs.

Run with Python, NumPy, SciPy and Pillow after exporting the approved body
to Saved/ShuangjinNPC/huayan/body.npz. Writes only to its face directory.
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.interpolate import PchipInterpolator, LinearNDInterpolator
from scipy.ndimage import gaussian_filter, distance_transform_edt, map_coordinates, maximum_filter

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / 'ArtSource/Characters/CHAR_PeachVale_HuaYan/clean'
WORK = ROOT / 'Saved/ShuangjinNPC/huayan'
OUT = WORK / 'face'
BOX = (2030, 804, 3054, 1828)
SIZE = 1024


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0., 1.)
    return t*t*(3. - 2.*t)


def blend(rgb, target, amount):
    rgb += (target - rgb) * amount[..., None]


def face_charts():
    """Mask the face island and map its split upper eyelid fragments."""
    data = np.load(WORK / 'body.npz')
    tri = data['tri']
    points = data['v'][tri]
    centre = points.mean(1)
    head = (data['mat'] <= 1) & (centre[:, 2] > 1.38) & (centre[:, 1] < -.055)
    xyz = points[head]
    uv = data['uv'][head] * [4096., -4096.] - [.5, -4095.5]
    chart = np.stack((uv[..., 1] - BOX[1], BOX[2] - 1 - uv[..., 0]), axis=-1)
    main = ((chart > 0) & (chart < SIZE)).all(axis=(1, 2))
    canvas = Image.new('L', (SIZE, SIZE))
    draw = ImageDraw.Draw(canvas)
    for p in chart[main].reshape(-1, 6).round().astype('i').tolist():
        draw.polygon(p, fill=255)
    inside = np.asarray(canvas) > 0
    weight = smooth(8., 1., distance_transform_edt(~inside)).astype('f')

    # A few tiny fragments of the same sculpt are packed into the borders
    # of the sheet. Transfer colour and masks through the frontal projection.
    p = xyz[main][:, :, [0, 2]].reshape(-1, 2)
    interp = LinearNDInterpolator(p, chart[main].reshape(-1, 2))
    fragments = []
    for verts, coords in zip(xyz[~main], uv[~main]):
        local = interp(verts[:, [0, 2]])
        if not np.isfinite(local).all():
            continue
        x, y = local.mean(0)
        if not (630 < x < 780 and 120 < y < 210):
            continue
        lo = np.maximum(0, np.floor(coords.min(0)).astype('i') - 2)
        hi = np.minimum(4096, np.ceil(coords.max(0)).astype('i') + 3)
        yy, xx = np.mgrid[lo[1]:hi[1], lo[0]:hi[0]]
        inv = np.linalg.pinv(np.c_[coords, np.ones(3)])
        bary = np.c_[xx.ravel(), yy.ravel(), np.ones(xx.size)] @ inv
        keep = np.all(bary >= -.001, axis=1)
        fragments.append((yy.ravel()[keep], xx.ravel()[keep], bary[keep] @ local))
    # Exclude adjacent hair and garment islands from the forehead crop and
    # padding. A handful of malformed hair UVs span most of the sheet and
    # overlap the face itself. Keep the original maps bound to hair (slot 2).
    on_sheet = data['mat'] <= 3
    extent = np.max(np.ptp(data['uv'], axis=1), axis=1)
    guard = on_sheet & ~head & ((data['mat'] != 2) | (extent < 300./4096.))
    protected = Image.new('L', (4096, 4096))
    draw = ImageDraw.Draw(protected)
    polygons = data['uv'][guard] * [4096., -4096.] - [.5, -4095.5]
    for poly in polygons.reshape(-1, 6).round().astype('i').tolist():
        draw.polygon(poly, fill=1)
    return weight, fragments, maximum_filter(np.asarray(protected), size=3) > 0


# Initialise the eye relief and move the reflective film off the cheek.
# huayan_eyes refines the iris, liner and material response after this pass.
from huayan_relief import EYES


def gaze(h, wet, aperture, gx, gy):
    for side, (knots, above, below, cx, cy, size) in enumerate(EYES):
        region = np.s_[135:352, 146:464] if not side else np.s_[135:352, 565:912]
        x, y = gx[region], gy[region]
        sample = np.clip(x, knots[0], knots[-1])
        top = y - PchipInterpolator(knots, above)(sample)
        lower = PchipInterpolator(knots, below)(sample) - y
        t = (x - knots[0]) / (knots[-1] - knots[0])
        span = np.clip(4.*t*(1.-t), 0., 1.)
        ends = np.minimum(x-knots[0], knots[-1]-x)
        margin = np.minimum(top, lower)
        eye = smooth(-2.4, 2.6, margin) * smooth(-1., 4., ends)
        r = np.hypot((x-cx)/size, (y-cy)/size)
        # Retain the painted glints on the original amber irises. A second
        # broad reflection here would desaturate the lower half of the iris.
        wet[region] = smooth(0., 7., margin) * smooth(2.25, 1.05, r) * (.36 + .64*smooth(.7, 1.1, r))
        aperture[region] = eye
        h[region] += 2.25 * np.exp(-r*r) * eye
        h[region] += span * (1.9*np.exp(-((top+7.)/8.)**2)
                             + 1.35*np.exp(-((lower+5.)/6.)**2))


def original_makeup(d, paint, x, y):
    """Restore the original makeup as the base for the final eye pass.

    Feather the junction with the new cheek texture. The two overexposed
    patches below the tear ducts are outside the pigmented part of the lids.
    """
    u = np.minimum(abs(x-283.),abs(x-742.))
    inside = smooth(185., 131., u) * smooth(88., 139., y) * smooth(351., 296., y)
    glare = smooth(186., 236., paint[...,1]) * smooth(261., 282., y)
    glare = np.maximum(glare, smooth(201., 248., paint[...,1]) *
                       smooth(98., 131., u) * smooth(49., 12., abs(y-229.)))
    # A detached fragment crosses the upper crease on the camera-right
    # side. Interpolate the shadow from the skin immediately around it,
    # keeping the reflected light, the lash roots and the iris intact.
    tear = np.hypot((x - 714.)/40., (y - 169.)/18.)
    fix = smooth(1.64, .95, tear) * smooth(194., 176., y)
    sample = smooth(.97, 1.5, tear) * smooth(194., 180., y)
    patch = gaussian_filter(paint * sample[...,None], (11., 15., 0.))
    patch /= np.maximum(1.e-5, gaussian_filter(sample, (11., 15.)))[...,None]
    clean = paint.copy()
    blend(clean, patch, fix)
    blend(d, clean, inside * (1. - glare))


def forehead(maps):
    """Remove a hard exposure change crossing the chain above the brows."""
    d, n, orm, masks = (maps[k] for k in ('D','N','ORM','MSK'))
    yy, xx = np.indices(d.shape[:2], dtype='f')
    x, y = xx + 180., yy + 160.
    # Keep the original links and pearl, including their individual glints.
    chain = PchipInterpolator(
        [310, 335, 375, 419, 460, 491, 517, 545, 580, 623, 662, 695, 730],
        [175, 207, 233, 261, 281, 298, 286, 294, 277, 251, 226, 203, 175])
    links = smooth(20., 8., np.abs(y-chain(np.clip(x,310,730))))
    links *= smooth(218., 198., np.abs(x-519.))
    drop = smooth(1.22, .91, np.hypot((x-517.)/24., (y-356.)/53.))
    metal = smooth(0., 24., masks[...,2]) * smooth(243., 210., np.abs(x-519.))
    keep = np.maximum(np.maximum(links, drop), metal)
    # The exposure break is at y=239. Match skin on both sides with a
    # soft rolloff at the temples, instead of lightening the inner chain.
    brow = smooth(433., 333., y) * smooth(181., 215., y)
    brow *= smooth(330., 255., np.abs(x-510.))
    brow *= smooth(127., 185., d[...,0])
    weight = (1. - keep) * brow
    temple = smooth(749., 784., x)*smooth(850., 823., x)*smooth(185., 219., d[...,1])
    weight = np.maximum(weight, temple*smooth(408., 371., y))
    tone = smooth(130., 301., np.abs(x-510.))
    target = np.array([239., 199., 180.]) - tone[...,None] * [15., 21., 19.]
    blend(d, target, .94*weight)
    blend(orm, np.array([245.,123.,0.]), weight)
    blend(masks, np.array([209.,0.,0.]), weight)
    blend(n, np.array([128.,128.,255.]), .72*weight)
    # A stray reflective triangle sits immediately to the left of the pearl.
    fleck = smooth(1.3, .62, np.hypot((x-475.)/24., (y-351.)/16.)) * (1.-keep)
    blend(d, target, fleck)
    blend(masks, np.array([209.,0.,0.]), fleck)
    blend(orm, np.array([245.,123.,0.]), fleck)
    grain = np.random.default_rng(715).standard_normal(x.shape, dtype='f')
    pores = gaussian_filter(grain, .94) - gaussian_filter(grain, 2.64)
    d += weight[...,None]*(5.7*pores + 16.*gaussian_filter(grain, 6.))[...,None]
    gy, gx = np.gradient(gaussian_filter(pores, .79))
    n[...,0] += 28.*gy*weight
    n[...,1] += 28.*gx*weight
    orm[...,1] += 9.*pores*weight


def retouch(maps, support):
    d, n, orm, masks = (maps[k] for k in ('D', 'N', 'ORM', 'MSK'))
    pigment = d.copy()
    x, y = np.meshgrid(np.arange(SIZE, dtype='f'), np.arange(SIZE, dtype='f'))

    def oval(cx, cy, a, b):
        return np.hypot((x-cx)/a, (y-cy)/b)

    # Do not touch the circlet, hanging bead, hair or stray islands.
    face = smooth(1., .865, oval(511, 369, 404, 518))
    face *= smooth(30., 87., y) * smooth(1., 1.7, oval(513, 28, 30, 47))
    eyes = np.minimum(oval(288, 240, 164, 124), oval(736, 240, 164, 124))
    face = np.maximum(face, smooth(1., .86, eyes)) * support
    eye_zone = smooth(1., .63, eyes)
    # The green channel in the approved map lies on the cheeks. Include
    # its full footprint before assigning the tear film to the actual eyes.
    old = (y > 130) & (y < 355) & (x > 160) & (x < 865) & (masks[...,1] > 0.)
    eye_zone[old] = 1.
    face[old] = support[old]
    h = np.zeros_like(x)
    wet, aperture = h.copy(), h.copy()
    rng = np.random.default_rng(39184)
    grain = rng.standard_normal(x.shape, dtype='f')
    pores = gaussian_filter(grain, .94) - gaussian_filter(grain, 2.64)
    blush = np.minimum(oval(270, 391, 180, 96), oval(754, 391, 180, 96))
    skin = smooth(65., 154., d[...,0])
    bloom = skin*np.exp(-blush**2)
    mottling = gaussian_filter(grain, 10.) * 34.
    d += bloom[...,None] * [1., -6.3, -3.2]
    d += (bloom * mottling)[...,None] * [1., 2.42, 1.81]
    # Reconstruct skin in the overexposed lower crescents of the original.
    blown = np.minimum(oval(354, 274, 82, 69), oval(674, 274, 82, 69))
    patch = smooth(1.75, 1.18, blown) * smooth(230., 265., y)
    outside = np.minimum(oval(226, 273, 78, 51), oval(799, 273, 78, 51))
    blend(d, np.array([218., 148., 127.]), .84*smooth(1.27, .45, outside))
    patch = np.maximum(patch, smooth(218., 248., d[...,1]) * eye_zone)
    blend(d, np.array([242., 188., 168.]), .96*patch)
    # The upper lid is split through its crease. Feather the paint there
    # before sampling it onto the detached atlas fragments.
    upper = np.minimum(oval(741, 170, 131, 44), oval(275, 170, 124, 39))
    corners = np.minimum(oval(201, 219, 64, 49), oval(838, 212, 74, 62))
    shadow = np.minimum(corners, upper)
    feather = smooth(1.36, .53, shadow)
    blend(d, gaussian_filter(d, (11., 16., 0.)), feather)
    blend(d, np.array([186., 120., 103.]), .73*smooth(1.34, .56, upper))
    blend(d, np.array([158., 91., 76.]), .38*smooth(1.2, .48, corners))
    # Remove the misplaced glossy area below the nose and over the upper lip.
    philtrum = smooth(1., .45, oval(511, 531, 93, 33))
    blend(d, gaussian_filter(d, (14.,14.,0.)), .89*philtrum)
    lips = smooth(1., .67, oval(514, 642, 170, 66))
    edge = np.abs(x-514.)/160.
    seam = 641. - 5.*edge**3 - 3.*np.exp(-((x-470.)/28.)**2)
    seam += 1.23*np.sin((x-480.)*.057)
    blend(d, gaussian_filter(d, (5.,4.,0.)), .67*lips)
    d += (lips * np.exp(-((y-seam)/4.3)**2))[...,None]*[-45., -17., -11.]
    d += lips[...,None] * [1., 4., 4.]
    arc = x + (x-514.)*(y-641.)*.002 + 2.4*np.sin(y*.054 + x*.048)
    texture = np.sin(arc*.37) + .54*np.sin(arc*.93 + y*.027)
    texture *= .74 + .23*np.sin(x*.103)
    d += (texture*lips)[...,None]*[4.48, 2.98, 2.74]
    h += lips * (.234*texture - 1.52*np.exp(-((y-seam)/4.6)**2))
    # Fine tapered brow hairs follow each existing arch.
    for side, anchor in enumerate((148., 599.)):
        window = np.s_[42:171, int(anchor):int(anchor)+280]
        t = (x[window] - anchor)/279.
        if side:
            t = 1. - t
        centre = 85. + 41.*t - 22.*np.sin(np.pi*t)
        for _ in range(92):
            along = rng.uniform(.055, 1.)
            length = rng.uniform(.066, .202)
            progress = (along-t)/length
            line = centre + rng.uniform(-15., 24.) - 15.*progress + 6.*progress**2
            ink = np.exp(-((y[window]-line)/1.35)**2) * smooth(.5, .29, abs(progress-.5))
            ink *= smooth(0., .21, t) * smooth(1.02, .86, t)
            d[window] *= 1. - .123*ink[...,None]
    gaze(h, wet, aperture, x, y)
    dry = (1.-aperture) * skin
    # Pair fine variation with sparse shallow pores on the upper cheek and
    # sides of the nose. Their relief is visible across broad soft lights.
    pits = np.maximum(-pores - .27, 0.)
    depth = dry * (.81 + .39*bloom)
    d += (depth*(7.*pores - 16.*pits + 24.*gaussian_filter(grain, 6.)))[...,None]*[1., .86, .78]
    h += (.291*pores - .55*pits)*depth

    # Make the material response follow the newly aligned anatomy.
    blend(masks, np.array([209., 0., 0.]), np.maximum(eye_zone, philtrum))
    blend(masks, np.array([209., 0., 0.]), smooth(1.18, .91, oval(512,635,180,79)))
    masks[...,1][(y > 300.) & (x > 175.) & (x < 852.)] = 0.
    masks[...,0] *= 1. - aperture
    masks[...,1] = np.maximum(masks[...,1], 255.*wet)
    orm[...,0] += (235. - orm[...,0])*eye_zone*.76
    orm[...,1] += (.49*255. - orm[...,1])*np.maximum(.54*skin, np.maximum(eye_zone, philtrum))
    orm[...,1] += (98. - orm[...,1])*lips
    orm[...,1] += (79. - orm[...,1])*wet
    orm[...,1] += (12.*pores + 2.6*mottling)*dry
    orm[...,2] *= 1. - np.maximum(eye_zone, lips)

    # OpenGL tangent normal. The face chart was rotated counterclockwise.
    gy, gx = np.gradient(gaussian_filter(h, .72))
    tangent = n / 127.5 - 1.
    relax = np.maximum(.93*eye_zone, .62*lips)
    relax = np.maximum(np.maximum(relax, .73*philtrum), .92*feather)
    tangent[..., :2] *= (1. - relax[...,None])
    tangent[..., 0] += gy
    tangent[..., 1] += gx
    tangent[..., 2] = np.sqrt(np.maximum(.01, 1. - (tangent[..., :2]**2).sum(-1)))
    tangent /= np.maximum(1.e-6, np.linalg.norm(tangent, axis=-1, keepdims=True))
    n[:] = (tangent + 1.) * 127.5
    from huayan_facedetail import refine
    refine(maps)
    original_makeup(d, pigment, x, y)
    import huayan_skin_focus, huayan_mouth_focus, huayan_eyes
    huayan_skin_focus.apply(maps)
    huayan_mouth_focus.apply(maps)
    huayan_eyes.refine(maps,pigment)
    return face


def bake():
    OUT.mkdir(exist_ok=True)
    support, fragments, protected = face_charts()
    names = {k: f'T_HuaYan_Body_{k}.png' for k in ('D','N','ORM','MSK')}
    maps = {}
    for key, name in names.items():
        with Image.open(SOURCE/name) as im:
            maps[key] = np.asarray(im.crop(BOX).transpose(Image.Transpose.ROTATE_90), dtype='f')
    original = {k: a.copy() for k, a in maps.items()}
    face = retouch(maps, support)
    top_box = (2960, 984, 3240, 1654)
    top = {}
    for key, name in names.items():
        with Image.open(SOURCE/name) as im:
            top[key] = np.asarray(im.crop(top_box).transpose(Image.Transpose.ROTATE_90), dtype='f')
    forehead(top)
    for key, name in names.items():
        im = Image.open(SOURCE/name).convert('RGB')
        protected_pixels = np.asarray(im)[protected]
        block = original[key]
        blend(block, maps[key], face)
        if not np.isfinite(block).all():
            raise ValueError(name)
        out = np.clip(block.round(), 0, 255).astype('uint8')
        im.paste(Image.fromarray(out).transpose(Image.Transpose.ROTATE_270), BOX)
        strip = im.crop(top_box).transpose(Image.Transpose.ROTATE_90)
        forehead_map = np.asarray(strip, dtype='f')
        blend(forehead_map, top[key], smooth(250., 190., np.arange(strip.height)[:,None]))
        patch = np.clip(forehead_map.round(), 0, 255).astype('uint8')
        im.paste(Image.fromarray(patch).transpose(Image.Transpose.ROTATE_270), top_box)
        atlas = np.array(im)
        padding = np.zeros(atlas.shape[:2], dtype=bool)
        for row, col, local in fragments:
            xy = local[:, ::-1].T
            colour = np.stack([map_coordinates(ch, xy, order=1)
                               for ch in maps[key].transpose(2,0,1)], axis=-1)
            if key == 'N':
                colour[:] = [128,128,255]
            if key == 'MSK':
                colour[:] = [209,0,0]
            if key == 'ORM':
                colour[:] = [228,118,0]
            atlas[row,col] = np.clip(colour.round(), 0, 255)
            padding[row,col] = True
        # Bleed one texel into the gutters of the detached small islands
        # to avoid sampling their previous colour at bilinear boundaries.
        row, col = np.nonzero(padding)
        for dy, dx in ((-1,-1), (-1,1), (1,-1), (1,1), (1,0), (-1,0), (0,1), (0,-1)):
            yy, xx = np.clip(row+dy, 0, 4095), np.clip(col+dx, 0, 4095)
            keep = ~padding[yy, xx]
            atlas[yy[keep], xx[keep]] = atlas[row[keep], col[keep]]
        atlas[protected] = protected_pixels
        Image.fromarray(atlas).save(OUT/name, compress_level=3)
        print(name, len(fragments), 'split fragments')


if __name__ == '__main__':
    bake()
