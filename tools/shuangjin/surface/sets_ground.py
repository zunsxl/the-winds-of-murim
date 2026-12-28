"""Earth, gravel, turf, tidal mud and moss. U and V are both horizontal."""
from __future__ import annotations

import numpy as np

from tools.shuangjin.surface.sets_mineral import map_cracks, pits
from tools.shuangjin.surface.tex import Tile, mix, norm01, rgb, sat, save, ss


def stones(t: Tile, size, keep, flat=.45, warp=.04):
    """Bedded pebbles. Returns height 0..1 of each dome, a coverage mask, and per-stone random."""
    wu, wv = size * warp * t.noise(size * .9, size * .45, 1.8), size * warp * t.noise(size * .9, size * .45, 1.8)
    c = t.cells(size, jitter=.9, wu=wu, wv=wv, weight=.10)
    here = c["rnd"][..., 1] < keep
    edge = np.maximum(c["e"] - size * .035, 0) / (size * .42)
    dome = sat(1 - (1 - sat(edge)) ** 2.4) ** flat * here
    tilt = ((c["rnd"][..., 2] - .5) * c["lu"] + (c["rnd"][..., 3] - .5) * c["lv"]) / size
    return dome * (.75 + .25 * c["rnd"][..., 0]) + .5 * tilt * (dome > 0), sat(edge * 7) * here, c["rnd"]


def stone_tones(r, pale_=.7):
    cool, warm, pale = rgb(.120, .124, .120), rgb(.185, .165, .135), rgb(.30, .285, .25)
    c = mix(cool, warm, r[..., 2])
    c = mix(c, pale, pale_ * (r[..., 3] > .86))
    return c * (.70 + .55 * r[..., :1])


def blades(t: Tile, count, length, width, palette, lay=1.0, lean=None):
    """Z-buffered grass or straw strokes. palette: (n, 3) linear. Returns height, colour, coverage, along."""
    z = np.zeros((t.px, t.px), np.float32)
    col = np.zeros((t.px, t.px, 3), np.float32)
    alongs = np.zeros_like(z)
    for i in range(count):
        ln, w = t.rng.uniform(*length), t.rng.uniform(*width)
        a = t.rng.uniform(0, 2 * np.pi) if lean is None else t.rng.normal(*lean)
        bend = t.rng.normal(0, 1.1) / ln * .22
        cu, cv = t.rng.random(2) * t.size
        r = ln * .56 + w
        ix, x, y = t.window(cu, cv, r, r) if lean is None else t.window(cu, cv, ln * .24 + w, r)
        s, q = x * np.cos(a) + y * np.sin(a), -x * np.sin(a) + y * np.cos(a)
        k = s / ln + .5
        q = q - bend * (s * s - ln * ln / 12)
        half = w * .5 * np.minimum(1, 3.2 * np.maximum(1 - k, 0) ** .8) * (.55 + .45 * np.minimum(1, k * 4))
        m = (np.abs(q) < np.maximum(half, 0) + t.dx * .3) & (k > 0) & (k < 1)
        lift = lay * (.35 + .65 * np.sin(np.pi * np.clip(k * .8 + .1, 0, 1))) * t.rng.uniform(.35, 1) + .12 * (1 - np.abs(q) / (w * .5 + 1e-6))
        old = z[ix]
        m &= lift > old
        z[ix] = np.where(m, lift, old)
        c = palette[t.rng.integers(len(palette))] * t.rng.uniform(.75, 1.25)
        c = c[None, None, :] * (.62 + .5 * k[..., None]) * (1 + .22 * (np.abs(q) < w * .10))[..., None]
        col[ix] = np.where(m[..., None], c, col[ix])
        alongs[ix] = np.where(m, k, alongs[ix])
    return z, col, z > 0, alongs


def sediment(t: Tile):
    """A bed of loose fines and harder scoured patches. Small stones sit deeper where the fines collect."""
    flow = t.noise(.15, .017, 1.05, stretch=1.35, angle=.24)
    grain = t.noise(.033, .004, .70)
    silt = ss(-.32, 1.16, flow + .45 * t.noise(.32, .04, 1.2) + .19 * grain)
    return silt, grain


def aggregate(t: Tile, c, h, bed, silt, layers, pale=.7):
    """Nest different sizes of stone into the same bed. Keep the highest exposed face at each point."""
    exposed = np.zeros_like(h)
    for size, keep, lift in layers:
        dome, cover, rnd = stones(t, size, keep, .56)
        # Use local height to trim the contact with silt. Neither draw a full outline nor pile stones on one another.
        z = np.where(cover > 0, bed + lift * (dome * cover - .38 * silt - .08), h)
        top = ss(0, min(.0018, lift * .28), z - h)
        face = stone_tones(rnd, pale) * (1 + .089 * t.noise(size * .42, .002, .8, angle=.71)[..., None])
        c = mix(c, face, top)
        h = np.maximum(h, z)
        exposed = np.maximum(exposed, top)
    return c, h, exposed


def earth():
    t = Tile("Earth", 2048, (2.5, 2.5))
    crack, _ = map_cracks(t, .11, .0020, .4, .008)
    silt, grain = sediment(t)
    trod = ss(-.44, .86, t.noise(.39, .06, 1.4) + .48 * silt)
    crumb = t.cells(.010, jitter=1.0)
    crumbs = (1 - np.exp(-crumb["e"] / .0016)) * (crumb["rnd"][..., 0] > .45) * ss(-.3, 1, grain)
    fine = t.noise(.006, .0025, .4)
    bed = .010 * t.noise(.6, .05, 1.7) + .0012 * grain * (1 - .38 * trod) - .0022 * trod
    h = bed + .0024 * crumbs * (1 - .6 * trod) + .00024 * fine
    c = mix(rgb(.092, .066, .044), rgb(.165, .125, .086),
            sat(.46 + .15 * t.noise(.45, .007, .85) + .12 * grain + .14 * (trod - .5)))
    c *= 1 + .36 * (crumb["rnd"][..., 1:2] - .5) * crumbs[..., None]
    z, straw, on, _ = blades(t, 1500, (.012, .05), (.0011, .0026), np.array([[.27, .20, .11], [.17, .12, .07]], np.float32), .6)
    c = mix(c, straw, .85 * on)
    c, h, exposed = aggregate(t, c, h + .0009 * z, bed, silt + .72 * trod, ((.055, .11, .009), (.020, .20, .0048)))
    crack *= 1 - exposed
    h -= .0028 * crack
    damp = ss(.25, 1.75, .74 * t.noise(.40, .02, 1.1) + .56 * silt)
    c *= (1 - .26 * damp - .50 * crack + .048 * fine)[..., None]
    r = sat(.937 - .076 * trod - .056 * damp - .074 * exposed + .018 * grain)
    save(t, c, h, r, ao=t.ao(h, (.004, .014), 1.0))


def gravel():
    t = Tile("Gravel", 2048, (1.6, 1.6))
    silt, grain = sediment(t)
    bed = .0010 * grain + .0025 * silt
    c = mix(rgb(.082, .066, .048), rgb(.125, .102, .076), norm01(t.noise(.1, .004, .8)))
    grit = t.cells(.0052, jitter=1.0)
    g = 1 - np.exp(-grit["e"] / .0010)
    h = bed + .0016 * g
    c = mix(c, stone_tones(grit["rnd"], .35), .82 * g)
    c, h, exposed = aggregate(t, c, h, bed, silt, ((.014, .76, .005), (.025, .48, .009), (.044, .13, .015)), pale=.26)
    # Grit lies bedded in soil. Pale stones as wide as the joint read as blurred blobs between dark slabs.
    c = mix(c, rgb(.098, .080, .060), .10 + .20 * silt)
    recess = sat(t.cavity(h, .006) * .6)
    c = mix(c, rgb(.075, .062, .046), .48 * recess)
    r = sat(.864 - .078 * exposed + .061 * recess + .022 * grain)
    save(t, c, h, r, ao=t.ao(h, (.004, .012), .9), nstrength=.72)


def turf():
    t = Tile("Turf", 2048, (1.8, 1.8))
    soil = mix(rgb(.040, .031, .020), rgb(.075, .058, .038), norm01(t.noise(.05, .003, .8)))
    green = np.array([[.056, .082, .026], [.070, .096, .034], [.042, .064, .024], [.092, .104, .044], [.052, .072, .030],
                      [.165, .135, .070], [.120, .095, .052]], np.float32)
    z, col, on, k = blades(t, 34000, (.028, .085), (.0020, .0042), green, 1.0)
    # low broad-leaved weeds between the blades
    c = t.cells(.030, jitter=1.0, edge=False)
    an = np.arctan2(c["lv"], c["lu"]) + c["rnd"][..., 2] * 6.28
    leaf = c["d"] / (.013 * (.55 + .45 * c["rnd"][..., 1]) * (.72 + .28 * np.abs(np.cos(1.5 * an))))
    patch = ss(.3, 1.0, t.noise(.35, .04, 1.2))
    w = (leaf < 1) & (c["rnd"][..., 0] < .8) & (patch > .4) & (z < .82)
    wz = .55 + .3 * (1 - leaf)
    wc = rgb(.046, .088, .030) * (.75 + .5 * c["rnd"][..., 3:4]) * (1.12 - .35 * ss(.10, .0, np.abs(np.sin(1.5 * an)))[..., None])
    col = np.where(w[..., None], wc, col)
    z = np.where(w, wz, z)
    on = on | w
    alb = np.where(on[..., None], col, soil)
    dry = ss(.2, 1.6, t.noise(.6, .03, 1.2))
    alb = mix(alb, alb * rgb(1.35, 1.12, .9), dry)
    h = .021 * z + .010 * t.noise(.30, .05, 1.6)
    ao = sat(.30 + .70 * z ** .8) * np.where(on, 1, .75)
    save(t, alb * (.55 + .45 * z[..., None]), h, np.where(on, .62 + .12 * z, .93).astype(np.float32), ao=ao.astype(np.float32),
         nstrength=.34)


def mud_tidal():
    t = Tile("Mud_Tidal", 2048, (3.0, 3.0))
    bend = 1.5 * t.noise(.9, .12, 1.5)
    ph = t.v / t.size[1] * 34 * 2 * np.pi + bend * 2.0
    rip = (np.sin(ph) + .28 * np.sin(2 * ph + .9))
    calm = ss(-.7, .7, t.noise(.8, .1, 1.4))
    ch = t.ridged(.9, .03, 1.7)
    rill = ss(.16, .0, ch) * ss(-.2, 1.5, t.noise(1.2, .3, 1.4))
    hole, hc = pits(t, .050, .0045, .40, .5)
    casts, cc = pits(t, .062, .013, .30, .9)
    coil = casts * (.6 + .4 * np.sin(cc["d"] * 2400 + 3 * np.arctan2(cc["lv"], cc["lu"])))
    sh, sm, sr = stones(t, .038, .016, .6)
    h = .0042 * rip * calm + .008 * t.noise(.8, .1, 1.7) - .007 * rill - .005 * hole + .0045 * coil
    h += .0006 * t.noise(.03, .004, 1.0)
    h = np.maximum(h, h + .006 * sh * sm)
    low = sat(.5 + .30 * t.cavity(h, .05))
    c = mix(rgb(.105, .090, .068), rgb(.052, .047, .037), sat(low + .10 * t.noise(.06, .004, .7)))
    c = mix(c, rgb(.050, .060, .032), .40 * ss(.4, 1.6, t.noise(.35, .008, .9)))
    c = mix(c, rgb(.030, .029, .027), .35 * rill + .8 * hole)
    c = mix(c, mix(rgb(.23, .215, .18), rgb(.075, .080, .088), sr[..., 2] > .35), .85 * sm)
    r = sat(.60 - .34 * ss(.45, .9, low) - .18 * rill + .10 * coil + .03 * t.noise(.02, .003, .5))
    save(t, c, h, r, ao=t.ao(h, (.006, .02), .8))


def moss():
    t = Tile("Moss", 1024, (.8, .8))
    a = t.cells(.105, jitter=1.0, wu=.010 * t.noise(.05, .008), wv=.010 * t.noise(.05, .008))
    b = t.cells(.034, jitter=1.0, wu=.004 * t.noise(.02, .004), wv=.004 * t.noise(.02, .004))
    f = t.cells(.0052, jitter=1.0)
    dome = np.sqrt(sat(1 - np.exp(-a["e"] / .022))) * (.6 + .4 * a["rnd"][..., 0])
    lump = np.sqrt(sat(1 - np.exp(-b["e"] / .008))) * (.6 + .4 * b["rnd"][..., 0])
    tip = 1 - sat(f["d"] / .0034)
    h = .016 * dome + .0065 * lump * dome + .0024 * tip * (.5 + .5 * f["rnd"][..., 0]) + .0006 * t.noise(.004, .0016, .3)
    lit = sat(.10 + .35 * dome + .25 * lump + .45 * tip)
    c = mix(rgb(.012, .017, .007), rgb(.062, .080, .026), lit)
    c = mix(c, rgb(.110, .100, .036), .40 * ss(.0, 1.6, t.noise(.22, .012, 1.0)) * lit)
    c = mix(c, rgb(.055, .040, .024), .75 * ss(.75, 1.5, t.noise(.12, .005, .8) + .6 * (1 - dome)))
    save(t, c, h, np.full_like(h, .95), ao=t.ao(h, (.002, .008, .02), 1.0), nstrength=.7)


ALL = dict(Earth=earth, Gravel=gravel, Turf=turf, Mud_Tidal=mud_tidal, Moss=moss)
