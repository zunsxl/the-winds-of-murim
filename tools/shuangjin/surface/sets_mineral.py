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
        # Drag from a grain of sand lasts a stroke. Keep the spacing resolvable at the authored texel pitch.
        k = line[((q / (.0016 + t.dx)).astype(int) + int(t.rng.integers(3000))) % 4096]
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
    # Equalise so the shader's threshold equals the exposed share.
    ref = np.sort(f[::4, ::4].ravel())
    return np.interp(f, ref, np.linspace(0, 1, ref.size)).astype(np.float32)


def lichen(t: Tile, spacing, radius, keep):
    c = t.cells(spacing, jitter=1.0, edge=False, wu=radius * .5 * t.noise(radius * 1.2, radius * .1, .8),
                wv=radius * .5 * t.noise(radius * 1.2, radius * .1, .8))
    r = radius * (.25 + .75 * c["rnd"][..., 1])
    x = c["d"] / r
    body = (1 - ss(.75, 1.0, x)) * (c["rnd"][..., 0] < keep)
    return body * (.55 + .45 * ss(.2, .9, x)), c


# -- plaster ----------------------------------------------------------------------------------------------------
def limewash(t: Tile, order):
    """A patchy finishing coat over older, cross-brushed lime. Ledges, beams and eaves set runoff in the shader."""
    skim = t.noise(.17, .012, 1.05, stretch=1.9, angle=-.12)
    brush = mix(t.noise(.013, .003, .5, stretch=8, angle=.09),
                t.noise(.016, .003, .6, stretch=6, angle=-1.27), ss(-.4, .4, skim))
    fleck = t.noise(.031, .003, .54)
    thin = ss(-.30, .75, skim + .31 * fleck)
    # Pinpricks cluster at incipient flake edges. Sound areas keep their first coat over the core.
    loss = ss(.19, .012, order) * ss(.50, 1.74, fleck + .2 * brush)
    bloom = ss(.06, .008, np.abs(skim + .2 * fleck - .45)) * ss(-.2, 1.35, brush)
    return brush, thin, loss, bloom


def plaster_lime():
    t = Tile("Plaster_Lime", 2048, (2.4, 2.4))
    tr, tone = trowel(t, 560, ridge=.00072, drag=.00014, tilt=.0010)
    sand = t.noise(.0045, .0014, .4)
    crack, _ = map_cracks(t, .30, .0017, -.1)
    fine, _ = map_cracks(t, .055, .0011, .7, .004)
    pit, _ = pits(t, .021, .0022, .22)
    order = flake_field(t, .11)
    brush, thin, loss, bloom = limewash(t, order)
    h = tr + .00007 * sand + .0011 * t.noise(.5, .12, 1.6) - .0011 * crack - .0007 * fine - .0011 * pit
    h += .000085 * brush - .00045 * thin - .00085 * loss + .00042 * bloom
    wash = .5 + .13 * t.noise(.55, .02, 1.0) + .22 * tone + .12 * brush
    c = mix(rgb(.329, .305, .260), rgb(.449, .426, .381), sat(wash))
    c = mix(c, rgb(.227, .216, .183), .28 * thin)
    c = mix(c, rgb(.233, .189, .132), .60 * loss)
    c = mix(c, rgb(.52, .50, .46), .47 * bloom)
    c *= (1 + .037 * sand - .54 * crack - .34 * fine - .37 * pit)[..., None]
    r = sat(.815 + .038 * thin + .018 * sand - .033 * tone + .09 * loss + .055 * bloom)
    save(t, c, h, r, ao=t.ao(h, (.003, .012), .9) * (1 - .3 * crack), metal=order)


def plaster_damp():
    t = Tile("Plaster_Damp", 2048, (2.4, 2.4))
    tr, tone = trowel(t, 420, ridge=.00048)
    sand = t.noise(.0055, .0014, .4)
    crack, _ = map_cracks(t, .15, .0014, -.2)
    fine, _ = map_cracks(t, .045, .0009, .4, .004)
    pit, _ = pits(t, .017, .0028, .4)
    order = flake_field(t, .10)
    brush, thin, loss, bloom = limewash(t, order)
    # Mineral deposits remain on the edge of each bloom as the damp retreats.
    wetf = .5 + .125 * t.noise(.21, .013, .97, stretch=1.8) + .105 * (thin - .5)
    edge = np.exp(-((wetf - .56) / .036) ** 2)
    salt = sat(edge * t.noise(.010, .002, .6) * .75 + .55 * bloom)
    h = tr + .00014 * sand + .0014 * t.noise(.4, .08, 1.5) - .0016 * crack - .0009 * fine
    h += .00011 * brush + .00059 * salt - .0014 * pit - .00145 * loss
    dry, wet, algae = rgb(.271, .243, .189), rgb(.166, .148, .111), rgb(.098, .100, .064)
    c = mix(dry, wet, ss(.15, .85, wetf + .12 * tone + .054 * brush))
    c = mix(c, algae, .42 * ss(.50, .90, wetf) * ss(-.6, 1.45, t.noise(.055, .003, .7, stretch=2.1)) + .5 * loss)
    c = mix(c, rgb(.44, .425, .38), .62 * salt)
    c *= (1 + .048 * sand - .52 * crack - .31 * fine - .38 * pit)[..., None]
    r = sat(.88 - .10 * ss(.5, .7, wetf) + .068 * salt + .053 * loss - .018 * tone)
    save(t, c, h, r, ao=t.ao(h, (.003, .012), .9) * (1 - .3 * crack), metal=order)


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
    drag = t.noise(.009, .002, .55, stretch=5.5, angle=1.5)
    h = .0052 * face * (1 - .75 * lost) + .0016 * (rnd[..., 2] - .5) * face + .03 * (rnd[..., 3] - .5) * lv * face
    h += (.00016 * sand + .00012 * drag) * face - .0010 * pit * face + .0006 * lost * t.noise(.012, .003, .9)
    mortar_grain = t.noise(.018, .003, .86)
    h += (1 - face) * (.0010 * mortar_grain)
    # Lime and sand adhere to the sides of the clay. Respect the modelled running bond inside damaged panels.
    crumbs = ss(-.002, .002, e) * ss(.015, .002, e) * ss(.3, 1.4, mortar_grain + .26 * drag)
    h += .00085 * crumbs
    cool, warm = rgb(.135, .142, .142), rgb(.178, .172, .158)
    c = mix(cool, warm, rnd[..., 0]) * (.78 + .44 * rnd[..., 1:2])
    c *= (1 + .05 * sand + .049 * drag - .35 * pit)[..., None]
    c = mix(c, rgb(.205, .185, .155), .6 * lost)
    mortar = mix(rgb(.250, .235, .200), rgb(.120, .108, .088), norm01(t.noise(.12, .006, .9)))
    c = mix(mortar, c, face * (1 - .72 * crumbs))
    c = c * (1 - .28 * ss(.0, 1.6, t.noise(.3, .02, 1.1))[..., None])
    save(t, c, h, sat(.89 - .069 * face + .048 * crumbs + .024 * sand - .023 * drag))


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
    """Short drags of heels and cargo. The shader only reveals them on a walked lane."""
    marks = np.zeros_like(t.u)
    for _ in range(count):
        cu, cv = t.rng.random(2) * t.size
        length = t.rng.uniform(.024, .16)
        angle = t.rng.normal(0., .38) + t.rng.integers(2) * np.pi / 2
        cs, sn = np.cos(angle), np.sin(angle)
        spacing = t.rng.uniform(.002, .006)
        for j in range(t.rng.integers(2, 6)):
            offset = j * spacing + t.rng.normal(0, .001)
            half = length * t.rng.uniform(.25, .55)
            width = t.rng.uniform(.0006, .0018)
            ix, u, v = t.window(cu - offset * sn, cv + offset * cs, half * abs(cs) + .005, half * abs(sn) + .005)
            s = (u * cs + v * sn) / half
            q = v * cs - u * sn + t.rng.uniform(-.002, .002) * s
            cut = sat((width - np.abs(q)) / t.dx + .5) * ss(1, .38, np.abs(s))
            marks[ix] = np.maximum(marks[ix], cut * t.rng.uniform(.25, 1.0))
    grit = t.noise(.011, .0025, .5, stretch=2.1)
    return sat(marks * (1.0 + .24 * grit) + .34 * t.blur(marks, .003))


def cleft(t: Tile, scale, angle):
    """Split along beds. A fine tear follows the broader change of level, disappearing where the stone held."""
    bed = t.noise(scale, scale * .14, 1.15, stretch=3.2, angle=angle)
    tear = t.noise(scale * .19, .003, .8, stretch=2.6, angle=angle + .18)
    fault = t.noise(scale * 2.3, scale * .3, 1.25, stretch=1.7, angle=angle + 1.21)
    broken = ss(-.46, 1.1, fault)
    shelf = .89 * bed + .16 * tear + .36 * fault
    lift = .31 * shelf + broken * (ss(-.17, .23, shelf) - .5)
    vein = ss(.14, .01, np.abs(shelf)) * ss(-.2, 1.5, tear) * broken
    return lift, vein


def stone_paver():
    t = Tile("Stone_Paver", 2048, (2.0, 2.0))
    shelf, vein = cleft(t, .127, -.21)
    pit, _ = pits(t, .016, .0030, .30)
    chip = ss(.70, 1.6, t.noise(.026, .004, .8, stretch=1.75, angle=-.28))
    chip *= ss(.12, 1.55, t.noise(.14, .024, 1.2) - .65 * shelf)
    fine = t.noise(.006, .0016, .6)
    tooth = t.noise(.021, .003, .7, stretch=2.4, angle=-.16)
    face = .0016 * t.noise(.29, .045, 1.6) + .0028 * shelf + .00029 * tooth
    # Lapping truncates the ridges. Chips and mineral seams stay rough in the hollows.
    crest = -t.cavity(face, .020)
    polish = ss(-.86, 1.15, crest + .33 * t.noise(.09, .016, 1.1))
    h = face - .0006 * np.maximum(crest, 0) * polish + .00015 * fine * (1 - .53 * polish)
    h -= .0015 * pit + .0018 * chip
    cool, warm = rgb(.089, .095, .100), rgb(.111, .107, .095)
    c = mix(cool, warm, sat(.40 + .23 * t.noise(.14, .01, .8, stretch=2.7, angle=-.21)))
    c *= (1 + .072 * fine + .040 * tooth + .054 * (polish - .5))[..., None]
    c = mix(c, rgb(.20, .195, .17), .42 * vein)
    c = mix(c, rgb(.070, .057, .042), .36 * sat(.5 - crest) * ss(.0, 1.6, tooth))
    c *= (1 - .35 * pit - .18 * chip)[..., None]
    r = sat(.815 - .164 * polish + .055 * chip + .062 * pit + .031 * fine)
    save(t, c, h, r, ao=t.ao(h, (.003, .010, .03), 1.1), metal=scuffs(t))


def tooling(t: Tile, pitch, depth, patch=.13, angle=.35, spread=.16):
    """Each reach of a mason's chisel leaves several offset strokes with a bite and a taper."""
    cuts = np.zeros_like(t.u)
    # The number of passes scales with physical area, independently of texture resolution.
    for _ in range(round(1.65 * np.prod(t.size) / patch**2)):
        cu, cv = t.rng.random(2) * t.size
        direction = t.rng.normal(angle, spread)
        length = patch * t.rng.uniform(.45, 1.15)
        spacing = pitch * t.rng.uniform(.75, 1.25)
        for i in range(t.rng.integers(4, 12)):
            offset = i * spacing + t.rng.normal(0, pitch * .09)
            s0 = t.rng.normal(0, length * .12)
            a = direction + t.rng.normal(0, .038)
            cs, sn = np.cos(a), np.sin(a)
            half = length * t.rng.uniform(.26, .55)
            width = pitch * t.rng.uniform(.21, .48)
            ix, u, v = t.window(cu - offset * sn + s0 * cs, cv + offset * cs + s0 * sn,
                                half * abs(cs) + width, half * abs(sn) + width)
            s = (u * cs + v * sn) / half
            q = (v * cs - u * sn) / width
            hit = ss(-1, -.61, s) * ss(1, -.48, s) * ss(1, 0, np.abs(q))
            cuts[ix] = np.maximum(cuts[ix], hit * t.rng.uniform(.52, 1))
    return -depth * cuts * sat(.73 + .25 * t.noise(.021, .003, .9))


def stone_step():
    t = Tile("Stone_Step", 2048, (1.6, 1.6))
    tool = tooling(t, .011, .0016)
    a, b = grains(t, .0030)
    bed, vein = cleft(t, .09, .17)
    pit, _ = pits(t, .019, .0035, .32)
    fine = t.noise(.005, .0015, .5)
    face = .0014 * t.noise(.25, .04, 1.6) + .0018 * bed
    # Stone is rubbed smoother on proud grains. The shader adds wear only where the foot actually lands.
    rub = ss(-1.25, .95, .34 * t.noise(.18, .016, 1.1) - t.cavity(face, .026))
    cut = tool * (1 - .66 * rub)
    h = face + cut + .00012 * fine * (1 - .55 * rub) - .0014 * pit + .00012 * (a[..., 1] - .5)
    c = mix(rgb(.112, .117, .117), rgb(.156, .151, .142), sat(.39 + .28 * bed + .18 * t.noise(.11, .005, .6)))
    c *= .90 + .20 * a[..., :1]
    c = mix(c, rgb(.060, .060, .058), .45 * (a[..., 2] > .94))  # biotite
    c = mix(c, rgb(.26, .25, .23), .31 * (b[..., 0] > .88) + .39 * vein)  # feldspar
    c = mix(c, rgb(.094, .077, .056), .67 * sat(-cut / .0016) + .26 * sat(t.cavity(h, .012) * .5))
    c *= (1 - .40 * pit)[..., None]
    r = sat(.785 - .176 * rub + .03 * fine + .06 * pit - 40 * cut)
    save(t, c, h, r, ao=t.ao(h, (.003, .010), 1.1), metal=scuffs(t, 330))


def stone_ashlar():
    t = Tile("Stone_Ashlar", 2048, (2.0, 2.0))
    p, _ = pits(t, .0135, .0060, .68, .95)                      # point-dressed face
    tool = tooling(t, .019, .0028, .19, .66, .24)
    a, b = grains(t, .0036)
    quarry = t.noise(.38, .02, 1.7)
    fine = t.noise(.006, .0016, .5)
    dress = ss(-.8, .6, t.noise(.4, .05, 1.2))
    bed, vein = cleft(t, .12, -.28)
    h = .0027 * quarry + .0021 * bed - .00128 * p * dress + tool + .00013 * fine + .00014 * (a[..., 1] - .5)
    c = mix(rgb(.112, .123, .129), rgb(.167, .163, .150), sat(.45 + .36 * bed + .18 * t.noise(.14, .004, .5)))
    c *= .88 + .24 * a[..., :1]
    c = mix(c, rgb(.050, .051, .050), .45 * (a[..., 2] > .92))
    c = mix(c, rgb(.25, .24, .22), .33 * (b[..., 0] > .90) + .52 * vein)
    recess = sat(.45 * t.cavity(h, .018))
    crust = ss(-.4, 2.4, t.noise(.16, .006, .85) + .50 * recess)
    c = mix(c, rgb(.086, .082, .070), .38 * crust)
    lic, lc = lichen(t, .085, .025, .41)
    lic *= sat(.22 + .65 * crust + .42 * recess)
    c = mix(c, mix(rgb(.29, .30, .25), rgb(.24, .215, .13), lc["rnd"][..., 2]), .72 * lic)
    c = mix(c, rgb(.073, .063, .048), .41 * p * dress + .5 * recess)
    h += .00082 * lic
    r = sat(.819 + .067 * recess + .036 * crust + .035 * fine + .029 * p + .082 * lic)
    save(t, c, h, r, ao=t.ao(h, (.004, .012, .04), 1.0))


def stone_pale():
    t = Tile("Stone_Pale", 1024, (1.4, 1.4))
    bed, vein = cleft(t, .125, .30)
    fine = t.noise(.006, .0028, .5)
    tool = tooling(t, .011, .0008, .16, .2, .1)
    pit, _ = pits(t, .022, .0040, .30)
    fos, fc = pits(t, .05, .011, .22, .3)
    ring = fos * (.5 + .5 * np.sin(fc["d"] * 1900))
    h = .0010 * t.noise(.3, .04, 1.6) + tool - .0015 * pit + .0016 * bed + .0004 * ring + .0001 * fine
    c = mix(rgb(.251, .231, .203), rgb(.333, .325, .298), sat(.5 + .45 * bed + .18 * vein))
    c = mix(c, rgb(.222, .203, .171), .5 * fos * (.4 + .6 * ring) + .4 * pit)
    c = mix(c, rgb(.180, .172, .158), .28 * ss(.2, 1.8, t.noise(.08, .004, .7)))
    c = c * (1 + .04 * fine[..., None])
    r = sat(.69 + .035 * fine + .08 * pit + .028 * t.cavity(h, .018))
    save(t, c, h, r, metal=scuffs(t, 250))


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
    # Broken faces leave angular ledges. Finer striations run along a second cleavage direction.
    stria = t.noise(.045, .005, .95, stretch=2.7, angle=.52)
    flint = ss(.51, 1.23, stria) * ss(.2, 1.45, rough)
    h = facet + chip_ + .0015 * rough + .00043 * stria + .0017 * flint + .00022 * fine - .0011 * pit
    c = mix(rgb(.098, .100, .096), rgb(.158, .152, .138), sat(.5 + .20 * t.noise(.30, .01, .9) + .12 * rough))
    c = mix(c, rgb(.150, .128, .098), .30 * ss(.6, 1.9, t.noise(.35, .01, 1.0)))
    c *= (1 + .067 * fine + .19 * flint - .3 * pit)[..., None]
    lic, lc = lichen(t, .16, .030, .20)
    c = mix(c, mix(rgb(.22, .225, .19), rgb(.17, .15, .09), lc["rnd"][..., 2]), .42 * lic)
    hollow = sat(t.cavity(h, .012) * .6)
    c = mix(c, rgb(.070, .066, .055), .39 * hollow)
    r = sat(.868 + .048 * hollow + .03 * fine - .12 * flint + .06 * lic)
    save(t, c, h, r, ao=t.ao(h, (.005, .015), .8))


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
    face = .029 + .013 * (r1[..., 0] - .4) + .115 * tilt + .17 * slope
    h = body * (round_ * face + .0016 * rough + .0003 * fine)
    h = np.where(body > .02, h, 0) + (1 - body) * (.007 * kb * (1 - np.exp(-k["e"] / .006)) - .006 + .0012 * rough)
    lo, hi, sand = rgb(.115, .115, .108), rgb(.205, .198, .180), rgb(.195, .162, .120)
    c0 = mix(lo, hi, r1[..., 0])
    c0 = mix(c0, sand, .75 * (r1[..., 2] > .78) * (.5 + .5 * r1[..., 3]))
    c0 = c0 * (.80 + .35 * k["rnd"][..., 1:2] * (1 - body[..., None]) + .22 * r1[..., 3:4] * body[..., None])
    c0 = c0 * (1 + .10 * rough[..., None]) * (1 + .06 * fine[..., None])
    mud = mix(rgb(.095, .078, .056), rgb(.165, .140, .105), norm01(t.noise(.2, .008, .9)))
    # Chinking pieces sit inside the joint. Abraded chips at varying depths keep the margin porous.
    chip_rim = body * ss(.037, .014, e) * ss(.18, 1.15, rough + .4 * fine)
    solid = np.maximum(body, kb)
    col = mix(mud, c0, solid)
    col = mix(col, rgb(.185, .175, .156), .46 * chip_rim)
    h += .00035 * fine * (1 - body) - .0016 * chip_rim
    lic, lc = lichen(t, .10, .022, .22)
    col = mix(col, mix(rgb(.30, .30, .26), rgb(.24, .20, .10), lc["rnd"][..., 2]), .5 * lic * body)
    col = mix(col, rgb(.075, .070, .058), .35 * ss(.1, 1.6, t.noise(.35, .006, .8)))
    r = sat(.915 - .079 * body + .03 * fine - .05 * chip_rim - .025 * rough)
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

    # Roll each break over a finite width. Abrupt jumps between the planes put a black line around every facet.
    mass = .052 * (big["rnd"][..., 0] - .5) + plane(big, .25)
    ledge = .019 * (mid["rnd"][..., 0] - .5) + plane(mid, .26)
    h = t.blur(mass, .013) + t.blur(ledge, .0065)
    h += t.blur(.004 * (sml["rnd"][..., 0] - .5) + plane(sml, .20), .003)
    # Folded beds vary in thickness. A single repeating sine made distant banks read as cut ribs.
    layers = t.noise(.127, .019, 1.1, stretch=3.7, angle=1.46)
    lam = t.warp(layers, wu, dip + wv)
    h += .0023 * lam * ss(-.2, 1, t.noise(.9, .2, 1.3)) + .0026 * t.noise(.07, .004, 1.1) + .0005 * t.noise(.012, .004, .5)
    split = np.maximum(ss(.014, .002, big["e"]) * ss(-.3, .8, t.noise(.7, .1, 1.3)),
                       ss(.005, .001, mid["e"]) * .5 * (mid["rnd"][..., 3] > .72))
    h -= .011 * split
    c = mix(rgb(.112, .113, .108), rgb(.200, .192, .172), sat(.25 + .55 * mid["rnd"][..., 3] + .12 * t.noise(.5, .01, .8)))
    c = c * (.84 + .30 * sml["rnd"][..., 3:4]) * (1 + .06 * lam[..., None])
    c = mix(c, rgb(.165, .105, .058), .42 * ss(.5, 1.8, t.noise(.6, .012, .9, stretch=2.5)))
    up = sat(-t.cavity(h, .05) * .5 + .3)
    lic, lc = lichen(t, .22, .075, .5)
    c = mix(c, rgb(.31, .315, .285), .55 * lic * (.4 + .6 * up))
    c = mix(c, rgb(.052, .058, .034), .6 * ss(.3, 1.9, t.cavity(h, .05) + .5 * t.noise(.2, .008, .8)))
    c *= (1 - .40 * split)[..., None]
    r = sat(.854 + .064 * split + .03 * lic + .028 * t.noise(.03, .004, .6))
    save(t, c, h, r, ao=t.ao(h, (.01, .035, .12), .87), nstrength=.91)


# -- fired clay -------------------------------------------------------------------------------------------------
def clay(name, px, size, lime):
    t = Tile(name, px, size)
    # Across the curved profile and along the fall. Broad slip wears through first on the proud clay.
    skin = t.noise(.078, .008, 1.1, stretch=2.3, angle=-.09)
    wipe = t.noise(.012, .002, .6, stretch=8.5, angle=.04)
    fine = t.noise(.007, .0018, .5)
    pit, _ = pits(t, .015, .0024, .35)
    pop, _ = pits(t, .07, .007, .20, .3)                       # lime blow-outs
    kiln = .5 + .135 * t.noise(.28, .020, 1.1, stretch=1.5) + .078 * skin
    flash = ss(.58, .82, kiln)
    bare = ss(.31, 1.23, .85 * skin + .35 * wipe + .22 * fine)
    grey, gc = lichen(t, .062, .016, .38)
    crust = grey * ss(-.1, 1.3, t.noise(.35, .05, 1.2))
    h = .00012 * wipe + .00010 * fine + .0006 * t.noise(.12, .02, 1.6) + .00047 * skin
    h += .00046 * crust - .00042 * bare - .0010 * pit - .0014 * pop
    c = mix(rgb(.024, .028, .032), rgb(.054, .061, .067), sat(kiln))
    c = mix(c, rgb(.057, .050, .045), .25 * flash + .26 * bare)
    c *= (1 + .079 * wipe + .054 * fine)[..., None]
    c = mix(c, mix(rgb(.150, .158, .140), rgb(.125, .115, .070), gc["rnd"][..., 2]), .54 * crust)
    c = mix(c, rgb(.018, .019, .018), .35 * ss(.4, 1.9, t.noise(.05, .004, .7, stretch=4)))
    c *= (1 - .35 * pit)[..., None]
    c = mix(c, rgb(.13, .115, .095), .5 * pop)
    rough = .723 - .106 * flash + .038 * fine + .088 * bare + .12 * crust + .07 * pop
    if lime:
        smear = ss(1.2, 1.7, t.noise(.07, .004, .9, stretch=.8)) * ss(.2, 1.2, t.noise(.3, .05))
        c = mix(c, rgb(.21, .20, .172), .55 * smear)
        h += .0006 * smear
        rough += .10 * smear
    save(t, c, h, sat(rough), ao=t.ao(h, (.003, .010), 1.0))


def tile_roof():
    clay("Tile_Roof", 2048, (2.0, 2.0), False)


def tile_ridge():
    clay("Tile_Ridge", 1024, (1.0, 1.0), True)


ALL = dict(Plaster_Lime=plaster_lime, Plaster_Damp=plaster_damp, Plaster_Core=plaster_core, Brick_Grey=brick_grey,
           Stone_Paver=stone_paver, Stone_Step=stone_step, Stone_Ashlar=stone_ashlar, Stone_Pale=stone_pale,
           Stone_Rubble=stone_rubble, Rubble_Wall=rubble_wall, Rock_Cliff=rock_cliff, Tile_Roof=tile_roof, Tile_Ridge=tile_ridge)
