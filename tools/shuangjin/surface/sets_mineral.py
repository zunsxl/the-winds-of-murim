"""Plaster, dressed stone, brick, clay tile and living rock."""
from __future__ import annotations

import numpy as np

from tools.shuangjin.surface.tex import Tile, mix, norm01, rgb, sat, save, ss


# -- shared craft -----------------------------------------------------------------------------------------------
def trowel(t: Tile, count, length=(.22, .55), width=(.08, .14), ridge=.00035, drag=.00012, tilt=.0005, vertical=.25):
    """Overlapping float strokes painted in order: each flattens what was under it and leaves drag lines and one lip."""
    h = np.zeros((t.px, t.px), np.float32)
    tone = np.zeros_like(h)
    line = np.interp(np.arange(4096), np.arange(0, 4096, 6), t.rng.standard_normal(683)).astype(np.float32)
    line += .6 * t.rng.standard_normal(4096).astype(np.float32)
    for _ in range(count):
        ln, w = t.rng.uniform(*length), t.rng.uniform(*width)
        a = t.rng.normal(0, .45) + (np.pi / 2 if t.rng.random() < vertical else 0)
        bend = t.rng.normal(0, .9)
        cu, cv = t.rng.random(2) * t.size
        ix, lu, lv = t.window(cu, cv, ln * .62, ln * .62)
        s = lu * np.cos(a) + lv * np.sin(a)
        q = -lu * np.sin(a) + lv * np.cos(a) + bend * (s * s - ln * ln / 12)
        inside = ss(w * .5, w * .5 - .004, np.abs(q)) * ss(ln * .5, ln * .5 - .05, np.abs(s))
        fade = ss(ln * .5, ln * .1, np.abs(s))
        k = line[(((q / w + .5) * 900).astype(int) + int(t.rng.integers(3000))) % 4096]
        new = tilt * t.rng.normal() * q / w + drag * k + t.rng.normal(0, .00018)
        lip = ridge * np.exp(-((q - w * .5) / .0014) ** 2) * fade * t.rng.uniform(.2, 1)
        m = inside * t.rng.uniform(.55, .95)
        h[ix] = h[ix] * (1 - m) + new * m + lip
        tone[ix] = tone[ix] * (1 - m) + (t.rng.normal(0, .5) + .10 * k) * m
    return h, tone


def map_cracks(t: Tile, spacing, width, cover, warp=.010):
    """Shrinkage cracks: a warped cell network that only opens in places."""
    wu, wv = warp * t.noise(spacing * .6, .004, 1.1), warp * t.noise(spacing * .6, .004, 1.1)
    c = t.cells(spacing, jitter=1.0, wu=wu, wv=wv)
    open_ = ss(cover, cover + 1.1, t.noise(spacing * 2.4, spacing * .3, 1.2))
    w = width * (.35 + .65 * open_)
    return sat((w * .5 - c["e"]) / t.dx + .5) * open_, c


def pits(t: Tile, spacing, radius, keep, soft=.5):
    c = t.cells(spacing, jitter=.95, edge=False)
    r = radius * (.35 + .65 * c["rnd"][..., 1]) * (1 + .22 * t.noise(radius * 1.6, radius * .5, 1.2))
    return (1 - ss(r * (1 - soft), r, c["d"])) * (c["rnd"][..., 0] < keep), c


def flake_field(t: Tile, scale=.09):
    """0..1. Low values break away first. Loss creeps out along a crack network in angular chips, so an exposed area has
    fingers and islands instead of a round outline."""
    wu, wv = scale * .5 * t.noise(scale * 2, scale * .3, 1.2), scale * .5 * t.noise(scale * 2, scale * .3, 1.2)
    net = t.cells(scale * 4.2, jitter=1.0, wu=wu, wv=wv)["e"]
    twig = t.cells(scale * 1.5, jitter=1.0, wu=wu * .5, wv=wv * .5)["e"]
    creep = np.minimum(net / (scale * .75), .55 + twig / (scale * .35))
    big = .75 * t.noise(scale * 9, scale * 2, 1.6) + .95 * np.minimum(creep, 1.9)
    a = t.cells(scale, jitter=1.0, wu=scale * .16 * t.noise(scale, scale * .08), wv=scale * .16 * t.noise(scale, scale * .08))
    b = t.cells(scale * .33, jitter=1.0, wu=scale * .06 * t.noise(scale * .4, scale * .05), wv=0)
    f = big + .75 * (a["rnd"][..., 0] - .5) + .35 * (b["rnd"][..., 0] - .5) + .16 * t.noise(scale * .2, scale * .03, .8)
    order = np.argsort(np.argsort(f[::4, ::4].ravel()))          # equalise so the threshold equals the exposed share
    ref = np.sort(f[::4, ::4].ravel())
    del order
    return np.interp(f, ref, np.linspace(0, 1, ref.size)).astype(np.float32)


def lichen(t: Tile, spacing, radius, keep):
    c = t.cells(spacing, jitter=1.0, edge=False, wu=radius * .5 * t.noise(radius * 1.2, radius * .1, .8),
                wv=radius * .5 * t.noise(radius * 1.2, radius * .1, .8))
    r = radius * (.25 + .75 * c["rnd"][..., 1])
    x = c["d"] / r
    body = (1 - ss(.75, 1.0, x)) * (c["rnd"][..., 0] < keep)
    return body * (.55 + .45 * ss(.2, .9, x)), c


# -- plaster ----------------------------------------------------------------------------------------------------
def plaster_lime():
    t = Tile("Plaster_Lime", 2048, (2.4, 2.4))
    tr, tone = trowel(t, 560, ridge=.0007, drag=.00020, tilt=.0010)
    sand = t.noise(.0045, .0014, .4)
    crack, net = map_cracks(t, .30, .0017, -.1)
    fine, _ = map_cracks(t, .055, .0011, .7, .004)
    pit, _ = pits(t, .021, .0022, .22)
    brush = .5 * t.noise(.02, .0025, .5, stretch=9) + .5 * t.noise(.02, .0025, .5, stretch=.11)   # crossed limewash coats
    wash = .5 + .16 * t.noise(.9, .02, 1.0) + .10 * brush
    runs = ss(.2, 2.0, t.noise(.05, .006, .7, stretch=16)) * ss(-.4, 1.2, t.noise(.7, .1, 1.2))
    chips = ss(.010, .006, flake_field(t, .03))                  # small losses of the top wash only
    h = tr + .00007 * sand + .0011 * t.noise(.5, .12, 1.6) - .0011 * crack - .0007 * fine - .0011 * pit - .00035 * chips
    warm, pale, ochre = rgb(.330, .306, .262), rgb(.455, .432, .386), rgb(.262, .222, .168)
    c = mix(warm, pale, sat(wash + .30 * tone))
    stain = ss(.2, 2.2, t.noise(.35, .004, 1.15, stretch=1.8))   # grey damp memory, broad with a fine edge
    c = mix(c, rgb(.235, .225, .188), .36 * stain)
    c = c * (1 + .05 * t.noise(.02, .003, .4)[..., None])
    c = mix(c, ochre, .16 * ss(.55, 1.0, norm01(t.noise(.45, .03, 1.1))) + .20 * runs)
    c = mix(c, ochre, .30 * chips)
    c = c * (1 - .16 * sat(t.cavity(tr, .006) * .5)[..., None])
    c = c * (1 - .62 * crack[..., None]) * (1 - .40 * fine[..., None]) * (1 - .45 * pit[..., None])
    r = sat(.86 - .07 * sat(.5 + tone * .4) + .03 * sand * .3 + .05 * chips)
    save(t, c, h, r, ao=t.ao(h, (.003, .012), .9) * (1 - .3 * crack), metal=flake_field(t, .11))


def plaster_damp():
    t = Tile("Plaster_Damp", 2048, (2.4, 2.4))
    tr, tone = trowel(t, 420, ridge=.0003)
    sand = t.noise(.0055, .0014, .4)
    crack, _ = map_cracks(t, .15, .0014, -.2)
    fine, _ = map_cracks(t, .045, .0009, .4, .004)
    blis = t.cells(.05, jitter=1.0, edge=False)
    blister = (1 - ss(.15, 1, blis["d"] / (.022 * (.4 + .6 * blis["rnd"][..., 1])))) * (blis["rnd"][..., 0] < .30)
    pit, _ = pits(t, .017, .0028, .4)
    wetf = .5 + .20 * t.noise(.8, .015, 1.0, stretch=1.6)
    edge = np.exp(-((wetf - .56) / .045) ** 2)                   # salts stop where the damp stops
    salt = sat(edge * t.noise(.010, .002, .6) * .8) * ss(-.4, .8, t.noise(.3, .06, 1.2))
    runs = ss(.0, 1.8, t.noise(.045, .005, .7, stretch=18))
    h = tr * .8 + .00016 * sand + .0014 * t.noise(.4, .08, 1.5) - .0016 * crack - .0009 * fine + .0011 * blister
    h += .0004 * salt * sat(sand) - .0014 * pit
    dry, wet, algae = rgb(.285, .255, .200), rgb(.180, .160, .122), rgb(.098, .100, .064)
    c = mix(dry, wet, ss(.15, .85, wetf + .10 * tone + .05 * t.noise(.05, .004, .7)))
    c = mix(c, algae, .50 * ss(.45, .9, wetf) * ss(-.2, 1.6, t.noise(.06, .003, .7)) + .30 * runs)
    c = mix(c, rgb(.44, .425, .38), .6 * salt)
    c = c * (1 - .6 * crack[..., None]) * (1 - .35 * fine[..., None]) * (1 - .4 * pit[..., None])
    r = sat(.88 - .10 * ss(.5, .7, wetf) + .05 * salt)
    save(t, c, h, r, ao=t.ao(h, (.003, .012), .9) * (1 - .3 * crack), metal=flake_field(t, .10))


def brick_lay(t: Tile, bw=.24, bh=.06, joint=.0095, chip=.0011):
    """Running bond. Returns brick mask 0..1 with chipped edges, edge distance, per-brick random (4), local uv."""
    wob = chip * t.noise(.05, .006, 1.2) - .004 * ss(1.3, 2.4, t.noise(.022, .005, .9))
    v = t.v / bh
    row = np.floor(v).astype(int)
    rows = round(t.size[1] / bh)
    u = t.u / bw + .5 * (row % 2) + .03 * np.sin(row * 2.4)
    col = np.floor(u).astype(int)
    cols = round(t.size[0] / bw)
    rnd = t.rng.random((rows, cols, 4)).astype(np.float32)[row % rows, col % cols]
    lu, lv = (u - col - .5) * bw, (v - row - .5) * bh
    skew = (rnd[..., 0] - .5) * .02 * lu
    e = np.minimum(bw / 2 - np.abs(lu), bh / 2 - np.abs(lv + skew)) - joint / 2 + wob
    return e, rnd, lu, lv


def brick_grey():
    t = Tile("Brick_Grey", 1024, (.96, .96))
    e, rnd, lu, lv = brick_lay(t)
    face = ss(-.0004, .0016, e)
    lost = ss(.86, .97, rnd[..., 1]) * ss(.3, 1.2, t.noise(.06, .010, 1.3) + .6 * rnd[..., 3])
    pit, _ = pits(t, .010, .0018, .35)
    sand = t.noise(.004, .0013, .5)
    drag = t.noise(.004, .0012, .4, stretch=.06)
    h = .0052 * face * (1 - .75 * lost) + .0016 * (rnd[..., 2] - .5) * face + .03 * (rnd[..., 3] - .5) * lv * face
    h += (.00016 * sand + .00012 * drag) * face - .0010 * pit * face + .0006 * lost * t.noise(.012, .003, .9)
    h += (1 - face) * (.0012 * t.noise(.02, .003, .9))
    cool, warm = rgb(.135, .142, .142), rgb(.178, .172, .158)
    c = mix(cool, warm, rnd[..., 0]) * (.78 + .44 * rnd[..., 1:2])
    c = c * (1 + .05 * sand[..., None]) * (1 - .35 * pit[..., None])
    c = mix(c, rgb(.205, .185, .155), .6 * lost)
    mortar = mix(rgb(.250, .235, .200), rgb(.120, .108, .088), norm01(t.noise(.12, .006, .9)))
    c = mix(mortar, c, face)
    c = c * (1 - .28 * ss(.0, 1.6, t.noise(.3, .02, 1.1))[..., None])
    save(t, c, h, sat(.88 - .05 * face + .04 * sand * .5))


def plaster_core():
    """What shows where plaster has fallen: straw-bound mud over grey brick. Not a slot. Used by both plasters."""
    t = Tile("Plaster_Core", 2048, (1.92, 1.92))
    e, rnd, lu, lv = brick_lay(t)
    face = ss(-.0004, .0022, e)
    sand = t.noise(.005, .0014, .5)
    hb = .0048 * face + .0022 * (rnd[..., 2] - .5) * face + .0003 * sand
    cb = mix(rgb(.112, .115, .112), rgb(.158, .148, .130), rnd[..., 0]) * (.75 + .4 * rnd[..., 1:2])
    cb = mix(rgb(.235, .210, .165), cb, face)
    straw = np.zeros((t.px, t.px), np.float32)
    shade = np.zeros_like(straw)
    for _ in range(5200):
        ln, w, a = t.rng.uniform(.008, .035), t.rng.uniform(.0009, .0020), t.rng.uniform(0, np.pi)
        ix, x, y = t.window(*(t.rng.random(2) * t.size), ln * .55, ln * .55)
        s, q = x * np.cos(a) + y * np.sin(a), -x * np.sin(a) + y * np.cos(a)
        m = sat((w * .5 - np.abs(q)) / t.dx + .5) * (np.abs(s) < ln / 2)
        straw[ix] = np.maximum(straw[ix], m)
        shade[ix] = np.where(m > .4, t.rng.random(), shade[ix])
    tr, tone = trowel(t, 260, width=(.10, .18), ridge=.0008, drag=.0004, tilt=.002)
    crack, _ = map_cracks(t, .10, .0018, -.3, .006)
    hm = .0065 + tr + .0014 * t.noise(.12, .01, 1.2) + .0004 * sand + .0005 * straw - .0028 * crack
    cm = mix(rgb(.170, .130, .088), rgb(.245, .195, .138), sat(.5 + .2 * tone + .16 * t.noise(.25, .01, .9)))
    cm = mix(cm, mix(rgb(.20, .145, .080), rgb(.40, .320, .200), shade), .75 * straw) * (1 - .55 * crack[..., None])
    gone = flake_field(t, .10)
    m = ss(.40, .43, gone)                                       # the mud coat covers about 60 per cent
    h = hb * (1 - m) + (hm + .0045) * m
    c = mix(cb, cm, m)
    save(t, c, h, sat(.92 - .03 * face * (1 - m)), ao=t.ao(h, (.004, .014, .04), 1.0))


# -- stone ------------------------------------------------------------------------------------------------------
def grains(t: Tile, size=.0032):
    """Interlocking crystals. Returns per-crystal random fields at two sizes."""
    a = t.cells(size, jitter=1.0, edge=False)["rnd"]
    b = t.cells(size * 2.3, jitter=1.0, edge=False)["rnd"]
    return a, b


def scuffs(t: Tile, count=520):
    """Marks of nailed soles, dragged crates and iron tyres: short, near straight, in loose bundles. The ground material shows
    them only where vertex G says people walk."""
    out = t.cracks(count, (.02, .16), (.0010, .0022), wander=.0015) + t.cracks(count, (.02, .16), (.0010, .0022), False, .0015)
    drag = ss(.9, 2.2, t.noise(.012, .003, .5, stretch=11)) + ss(.9, 2.2, t.noise(.012, .003, .5, stretch=.09))
    return sat(.85 * out + .45 * drag * ss(-.2, 1.2, t.noise(.22, .04, 1.2)))


def stone_paver():
    t = Tile("Stone_Paver", 2048, (2.0, 2.0))
    base = t.noise(.55, .006, 1.25, stretch=.55)
    lam = 1.55 * base + .30 * t.noise(.05, .004, 1.1)
    stair = np.floor(lam) + ss(.0, .07, lam - np.floor(lam))    # riven sheets, each with a sharp broken lip
    split = ss(-.3, .9, t.noise(.6, .1, 1.3))
    pit, pc = pits(t, .016, .0030, .30)
    spall, _ = pits(t, .10, .030, .22, .25)
    fine = t.noise(.006, .0016, .6)
    peck = t.noise(.012, .004, .3)
    scr = t.cracks(90, (.03, .22), (.0007, .0014), wander=.004) + t.cracks(90, (.03, .22), (.0007, .0014), False, .004)
    vein = ss(.030, .008, t.ridged(.55, .01, 1.5)) * ss(.6, 1.4, t.noise(.8, .2, 1.4))
    h = .00125 * stair * split + .0016 * t.noise(.30, .05, 1.6) + .00012 * fine + .00016 * peck * (1 - split * .5)
    h -= .0013 * pit + .0009 * spall + .0002 * scr
    worn = sat(.5 - .28 * t.cavity(h, .02))
    cool, warm, dark = rgb(.096, .103, .107), rgb(.114, .112, .106), rgb(.053, .056, .057)
    c = mix(cool, warm, sat(.45 + .20 * t.noise(.12, .004, .5)))
    # Tone inside one tile stays fine and even. Anything as wide as a slab comes back every two metres and reads as a stamp.
    c = mix(c, dark, sat(.30 + .13 * t.noise(.05, .003, .45) - .35 * (worn - .5)) * .50)
    c = c * (1 + .075 * fine[..., None]) * (1 + .10 * (np.mod(np.floor(lam), 3)[..., None] - 1) * split[..., None])
    c = mix(c, rgb(.115, .092, .068), .16 * ss(.6, 1.9, t.noise(.05, .004, .6)))         # iron in the bed
    c = mix(c, rgb(.24, .24, .23), .20 * vein + .22 * sat(scr))
    c = c * (1 - .42 * pit[..., None]) * (1 - .12 * spall[..., None])
    c = mix(c, rgb(.085, .072, .054), .38 * sat(t.cavity(h, .010) * .6))                 # silt left in hollows
    r = sat(.74 - .17 * (worn - .5) + .06 * pit + .035 * fine)
    save(t, c, h, r, ao=t.ao(h, (.003, .010, .03), 1.1), metal=scuffs(t))


def tooling(t: Tile, pitch, depth, patch=.13, angle=.35, spread=.16):
    """Batches of parallel chisel strokes, each batch from one stance of the mason."""
    wob = t.noise(.06, .01, 1.2) * .012
    c = t.cells(patch * 1.5, patch, jitter=.9, wu=wob, wv=wob[::-1], edge=False)
    a = angle + (c["rnd"][..., 1] - .5) * spread * 2
    q = -c["lu"] * np.sin(a) + c["lv"] * np.cos(a)
    s = c["lu"] * np.cos(a) + c["lv"] * np.sin(a)
    x = q / (pitch * (.8 + .4 * c["rnd"][..., 2])) + .10 * np.sin(s * 40 + c["rnd"][..., 3] * 6)
    f = x - np.floor(x)
    groove = (1 - ss(0, .62, f)) + ss(.86, 1, f)                # steep on one side, long on the other
    live = ss(-.9, .5, t.noise(.02, .005, .7, stretch=.4))
    return -depth * groove * live, c


def stone_step():
    t = Tile("Stone_Step", 2048, (1.6, 1.6))
    tool, tc = tooling(t, .0085, .0011)
    a, b = grains(t, .0030)
    trod = sat(.55 + .25 * t.noise(.5, .06, 1.4))
    pit, _ = pits(t, .019, .0035, .32)
    fine = t.noise(.005, .0015, .5)
    h = tool * (1 - .72 * trod) + .0015 * t.noise(.25, .04, 1.6) + .00010 * fine - .0014 * pit + .00012 * (a[..., 1] - .5)
    c = mix(rgb(.120, .125, .125), rgb(.158, .156, .149), sat(.5 + .2 * t.noise(.12, .004, .5)))
    c = c * (.88 + .24 * a[..., :1])
    c = mix(c, rgb(.060, .060, .058), .55 * (a[..., 2] > .94))  # biotite
    c = mix(c, rgb(.26, .25, .23), .40 * (b[..., 0] > .88))      # feldspar
    c = mix(c, rgb(.100, .085, .065), .5 * sat(-tool / .0011) * (1 - .6 * trod) + .30 * sat(t.cavity(h, .012) * .5))
    c = c * (1 - .4 * pit[..., None]) * (1 - .10 * tc["rnd"][..., :1])
    r = sat(.80 - .20 * trod + .05 * fine + .05 * pit)
    save(t, c, h, r, ao=t.ao(h, (.003, .010), 1.1), metal=scuffs(t, 330))


def stone_ashlar():
    t = Tile("Stone_Ashlar", 2048, (2.0, 2.0))
    p, pc = pits(t, .0135, .0072, .80, .95)                      # point-dressed face
    tool, tc = tooling(t, .022, .0022, .24, .9, .3)
    a, b = grains(t, .0036)
    quarry = t.noise(.38, .02, 1.7)
    fine = t.noise(.006, .0016, .5)
    dress = ss(-.8, .6, t.noise(.4, .05, 1.2))
    h = .0030 * quarry - .0016 * p * dress + tool * .7 + .00013 * fine + .00014 * (a[..., 1] - .5)
    c = mix(rgb(.116, .122, .122), rgb(.153, .151, .143), sat(.45 + .22 * t.noise(.14, .004, .5)))
    c = c * (.86 + .28 * a[..., :1])
    c = mix(c, rgb(.050, .051, .050), .55 * (a[..., 2] > .92))
    c = mix(c, rgb(.25, .24, .22), .40 * (b[..., 0] > .90))
    crust = ss(-.4, 2.4, t.noise(.55, .006, 1.1) + .35 * quarry)
    c = mix(c, rgb(.088, .086, .076), .36 * crust)
    lic, lc = lichen(t, .13, .028, .26)
    c = mix(c, mix(rgb(.29, .30, .25), rgb(.24, .215, .13), lc["rnd"][..., 2]), .55 * lic)
    c = mix(c, rgb(.090, .078, .058), .40 * p * dress)
    r = sat(.86 - .04 * crust + .03 * fine + .02 * p)
    save(t, c, h, r, ao=t.ao(h, (.004, .012, .04), 1.0))


def stone_pale():
    t = Tile("Stone_Pale", 1024, (1.4, 1.4))
    bed = t.noise(.5, .006, 1.0, stretch=.45)
    fine = t.noise(.006, .0028, .5)
    tool, _ = tooling(t, .011, .0006, .16, .2, .1)
    pit, _ = pits(t, .022, .0040, .30)
    fos, fc = pits(t, .05, .011, .22, .3)
    ring = fos * (.5 + .5 * np.sin(fc["d"] * 1900))
    h = .0010 * t.noise(.3, .04, 1.6) + tool * .5 - .0015 * pit + .0002 * bed + .0004 * ring + .0001 * fine
    c = mix(rgb(.264, .244, .210), rgb(.324, .312, .287), sat(.5 + .22 * bed))
    c = mix(c, rgb(.222, .203, .171), .5 * fos * (.4 + .6 * ring) + .4 * pit)
    c = mix(c, rgb(.180, .172, .158), .28 * ss(.2, 1.8, t.noise(.08, .004, .7)))
    c = c * (1 + .04 * fine[..., None])
    save(t, c, h, sat(.70 + .05 * fine + .08 * pit), metal=scuffs(t, 250))


def stone_rubble():
    """The split face of one fieldstone. Builders model each stone, so no joints are drawn here."""
    t = Tile("Stone_Rubble", 2048, (2.4, 2.4))
    f1 = t.cells(.22, .15, jitter=1.0, wu=.02 * t.noise(.2, .05, 1.6), wv=.02 * t.noise(.2, .05, 1.6), edge=False)
    f2 = t.cells(.07, .05, jitter=1.0, edge=False)
    facet = t.blur(.16 * ((f1["rnd"][..., 1] - .5) * f1["lu"] + (f1["rnd"][..., 2] - .5) * f1["lv"]), .010)
    chip_ = t.blur(.18 * ((f2["rnd"][..., 1] - .5) * f2["lu"] + (f2["rnd"][..., 2] - .5) * f2["lv"]), .004)
    rough = t.noise(.09, .003, 1.2)
    fine = t.noise(.008, .002, .5)
    pit, _ = pits(t, .020, .0035, .25)
    h = facet + chip_ + .0016 * rough + .00028 * fine - .0010 * pit
    c = mix(rgb(.098, .100, .096), rgb(.158, .152, .138), sat(.5 + .20 * t.noise(.30, .01, .9) + .12 * rough))
    c = mix(c, rgb(.150, .128, .098), .30 * ss(.6, 1.9, t.noise(.35, .01, 1.0)))
    c = c * (1 + .07 * fine[..., None]) * (1 - .3 * pit[..., None])
    lic, lc = lichen(t, .16, .030, .20)
    c = mix(c, mix(rgb(.22, .225, .19), rgb(.17, .15, .09), lc["rnd"][..., 2]), .42 * lic)
    c = mix(c, rgb(.070, .066, .055), .30 * sat(t.cavity(h, .012) * .6))
    save(t, c, h, sat(.88 + .03 * fine), ao=t.ao(h, (.005, .015), .8))


def rubble_wall():
    t = Tile("Rubble_Wall", 2048, (2.4, 2.4))
    wu, wv = .010 * t.noise(.16, .035, 1.6), .008 * t.noise(.16, .035, 1.6)
    c = t.cells(.34, .215, jitter=.80, wu=wu, wv=wv, weight=.16, stagger=True)
    k = t.cells(.085, .06, jitter=1.0, wu=wu, wv=wv)              # chinking stones in the wide joints
    r1, e = c["rnd"], c["e"]
    chip = .0016 * t.noise(.02, .004, 1.0) + .010 * ss(.6, 1.6, t.noise(.10, .02, 1.3))
    body = ss(.009, .015, e - chip)
    round_ = 1 - np.exp(-np.maximum(e - chip - .010, 0) / (.014 + .028 * r1[..., 2]))
    fac = t.cells(.12, .09, jitter=1.0, edge=False)
    slope = t.blur((fac["rnd"][..., 1] - .5) * fac["lu"] + (fac["rnd"][..., 2] - .5) * fac["lv"], .006)
    tilt = (r1[..., 1] - .5) * c["lu"] + (r1[..., 3] - .5) * c["lv"]
    rough = t.noise(.09, .003, 1.3)
    fine = t.noise(.008, .002, .5)
    kb = ss(.002, .005, k["e"]) * (k["rnd"][..., 0] > .35)
    h = body * (.030 * round_ + .016 * (r1[..., 0] - .4) + .14 * tilt + .20 * slope + .0016 * rough + .0003 * fine)
    h = np.where(body > .02, h, 0) + (1 - body) * (.007 * kb * (1 - np.exp(-k["e"] / .006)) - .006 + .0012 * rough)
    lo, hi, sand = rgb(.115, .115, .108), rgb(.205, .198, .180), rgb(.195, .162, .120)
    c0 = mix(lo, hi, r1[..., 0])
    c0 = mix(c0, sand, .75 * (r1[..., 2] > .78) * (.5 + .5 * r1[..., 3]))
    c0 = c0 * (.80 + .35 * k["rnd"][..., 1:2] * (1 - body[..., None]) + .22 * r1[..., 3:4] * body[..., None])
    c0 = c0 * (1 + .10 * rough[..., None]) * (1 + .06 * fine[..., None])
    mud = mix(rgb(.095, .078, .056), rgb(.165, .140, .105), norm01(t.noise(.2, .008, .9)))
    solid = np.maximum(body, kb)
    col = mix(mud, c0, solid)
    lic, lc = lichen(t, .10, .022, .22)
    col = mix(col, mix(rgb(.30, .30, .26), rgb(.24, .20, .10), lc["rnd"][..., 2]), .5 * lic * body)
    col = mix(col, rgb(.075, .070, .058), .35 * ss(.1, 1.6, t.noise(.35, .006, .8)))
    r = sat(.88 - .05 * body + .03 * fine)
    save(t, col, h, r, ao=t.ao(h, (.006, .02, .06), 1.0))


def rock_cliff():
    t = Tile("Rock_Cliff", 2048, (4.0, 4.0))
    wu, wv = .035 * t.noise(.7, .10, 1.8) + .003 * t.noise(.05, .01, 1), .025 * t.noise(.7, .10, 1.8) + .003 * t.noise(.05, .01, 1)
    dip = .22 * (t.size[0] / (2 * np.pi)) * np.sin(t.u / t.size[0] * 2 * np.pi + .6)   # tilted beds that still tile
    big = t.cells(.95, .50, jitter=1.0, wu=wu * 1.6, wv=wv * 1.6 + dip, stagger=True)
    mid = t.cells(.33, .19, jitter=1.0, wu=wu, wv=wv + dip)
    sml = t.cells(.10, .065, jitter=1.0, wu=wu * .5, wv=wv * .5 + dip)

    def plane(c, k):
        return k * ((c["rnd"][..., 1] - .5) * c["lu"] + (c["rnd"][..., 2] - .30) * c["lv"]) + 0

    h = .10 * (big["rnd"][..., 0] - .5) + plane(big, .55) + .030 * (mid["rnd"][..., 0] - .5) + plane(mid, .55)
    h = t.blur(h, .004) + .005 * (sml["rnd"][..., 0] - .5) + plane(sml, .42)
    h = t.blur(h, .0022)
    beds = t.v + dip + wv
    lam = np.sin(beds * 2 * np.pi * 21 / t.size[1] * 1 + 1.6 * t.noise(.3, .04, 1.2))
    h += .0035 * lam * ss(-.2, 1, t.noise(.9, .2, 1.3)) + .0028 * t.noise(.07, .004, 1.1) + .0006 * t.noise(.012, .004, .5)
    split = np.maximum(ss(.014, .002, big["e"]) * ss(-.3, .8, t.noise(.7, .1, 1.3)),
                       ss(.005, .001, mid["e"]) * .5 * (mid["rnd"][..., 3] > .72))
    h -= .022 * split
    c = mix(rgb(.112, .113, .108), rgb(.200, .192, .172), sat(.25 + .55 * mid["rnd"][..., 3] + .12 * t.noise(.5, .01, .8)))
    c = c * (.84 + .30 * sml["rnd"][..., 3:4]) * (1 + .06 * lam[..., None])
    c = mix(c, rgb(.165, .105, .058), .42 * ss(.5, 1.8, t.noise(.6, .012, .9, stretch=2.5)))
    up = sat(-t.cavity(h, .05) * .5 + .3)
    lic, lc = lichen(t, .22, .075, .5)
    c = mix(c, rgb(.31, .315, .285), .55 * lic * (.4 + .6 * up))
    c = mix(c, rgb(.052, .058, .034), .6 * ss(.3, 1.9, t.cavity(h, .05) + .5 * t.noise(.2, .008, .8)))
    c = c * (1 - .65 * split[..., None])
    save(t, c, h, sat(.86 + .04 * t.noise(.03, .004, .6)), ao=t.ao(h, (.01, .035, .12), .8))


# -- fired clay -------------------------------------------------------------------------------------------------
def clay(name, px, size, lime):
    t = Tile(name, px, size)
    wipe = t.noise(.0042, .0016, .35, stretch=22)               # wet-hand wiping along the tile
    cloth = np.sin(t.u * 2 * np.pi * round(t.size[0] / .0042) / t.size[0]) * np.sin(t.v * 2 * np.pi * round(t.size[1] / .0042) / t.size[1])
    fine = t.noise(.007, .0018, .5)
    pit, _ = pits(t, .015, .0024, .35)
    pop, _ = pits(t, .07, .007, .20, .3)                         # lime blow-outs
    kiln = .5 + .14 * t.noise(.30, .02, 1.1, stretch=1.5) + .07 * t.noise(.05, .004, .6)
    flash = ss(.58, .82, kiln)
    h = .00012 * wipe + .00004 * cloth * ss(0, 1, t.noise(.2, .05)) + .00010 * fine + .0008 * t.noise(.12, .02, 1.6)
    h -= .0010 * pit + .0014 * pop
    c = mix(rgb(.024, .028, .032), rgb(.054, .061, .067), sat(kiln))
    c = mix(c, rgb(.054, .050, .045), .30 * flash)
    c = c * (1 + .07 * wipe[..., None] + .05 * fine[..., None])
    grey, gc = lichen(t, .062, .016, .38)
    clump = ss(-.1, 1.3, t.noise(.35, .05, 1.2))
    c = mix(c, mix(rgb(.150, .158, .140), rgb(.125, .115, .070), gc["rnd"][..., 2]), .55 * grey * clump)
    c = mix(c, rgb(.018, .019, .018), .35 * ss(.4, 1.9, t.noise(.06, .004, .7, stretch=9)))     # rain soot
    c = c * (1 - .35 * pit[..., None])
    c = mix(c, rgb(.13, .115, .095), .5 * pop)
    if lime:
        smear = ss(1.2, 1.7, t.noise(.07, .004, .9, stretch=.8)) * ss(.2, 1.2, t.noise(.3, .05))
        c = mix(c, rgb(.21, .20, .172), .55 * smear)
        h += .0006 * smear
    save(t, c, h, sat(.74 - .08 * flash + .05 * fine + .10 * grey * clump), ao=t.ao(h, (.003, .010), 1.0))


def tile_roof():
    clay("Tile_Roof", 2048, (2.0, 2.0), False)


def tile_ridge():
    clay("Tile_Ridge", 1024, (1.0, 1.0), True)


ALL = dict(Plaster_Lime=plaster_lime, Plaster_Damp=plaster_damp, Plaster_Core=plaster_core, Brick_Grey=brick_grey,
           Stone_Paver=stone_paver, Stone_Step=stone_step, Stone_Ashlar=stone_ashlar, Stone_Pale=stone_pale,
           Stone_Rubble=stone_rubble, Rubble_Wall=rubble_wall, Rock_Cliff=rock_cliff, Tile_Roof=tile_roof, Tile_Ridge=tile_ridge)
