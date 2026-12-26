"""Hanging trade signs. Every emblem is a carved picture, never writing. Origin at the hook, both faces alike."""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.dressing.kit import *  # noqa: F403

S = "Street"
Y = -.022


def arc(m, c, R, a0, a1, w, mat, t=.014, seg=14, z=Y):
    A = np.radians(np.linspace(a0, a1, seg + 1))
    relief(m, [(c[0] + (R + w / 2) * math.cos(a), c[1] + (R + w / 2) * math.sin(a)) for a in A],
           [(c[0] + (R - w / 2) * math.cos(a), c[1] + (R - w / 2) * math.sin(a)) for a in A], z, t, mat)


def dot(m, c, r, mat, t=.014, z=Y, seg=10, sx=1.0):
    X = np.linspace(-1, 1, seg + 1)
    relief(m, [(c[0] + r * sx * x, c[1] + r * math.sqrt(max(.004, 1 - x * x))) for x in X], [(c[0] + r * sx * x, c[1] - r * math.sqrt(max(.004, 1 - x * x))) for x in X], z, t, mat)


def _even(p, k):
    t = np.linspace(0, len(p) - 1, k)
    return np.stack([np.interp(t, np.arange(len(p)), p[:, i]) for i in (0, 1)], 1)


def shape(m, up, lo, mat, t=.014, z=Y, n=4):
    k = 3 * n + 1
    u, l = (_even(smooth([(x, 0, q) for x, q in c], n)[:, [0, 2]], k) for c in (up, lo))
    relief(m, u, l, z, t, mat)


def bar(m, a, b, w, mat, t=.014, z=Y, w1=None, bow=0.0):
    strip(m, a, b, w, w if w1 is None else w1, z, t, mat, bow=bow)


def steam(m, x, z, mat, n=3):
    for i in range(n):
        q = x + (i - (n - 1) / 2) * .07
        bar(m, (q, z), (q + .02, z + .05), .012, mat, bow=.015)
        bar(m, (q + .02, z + .05), (q, z + .1), .012, mat, w1=.005, bow=-.015)


def e_leaf(m, A, B):
    shape(m, [(-.15, -.08), (-.08, .07), (.05, .13), (.16, .12)], [(-.15, -.08), (-.02, -.09), (.1, .0), (.16, .12)], A)
    bar(m, (-.16, -.1), (.12, .1), .01, B, z=Y - .012, t=.006)
    shape(m, [(-.12, -.12), (-.02, -.1), (.08, -.12), (.14, -.1)], [(-.12, -.12), (-.02, -.17), (.08, -.17), (.14, -.1)], A)


def e_teapot(m, A, B):
    shape(m, [(-.1, 0), (-.06, .08), (.06, .08), (.1, 0)], [(-.1, 0), (-.07, -.08), (.07, -.08), (.1, 0)], A)
    bar(m, (.08, -.01), (.18, .08), .035, A, w1=.018)
    arc(m, (-.1, .01), .05, 80, 280, .016, A)
    bar(m, (-.055, .09), (.055, .09), .014, B)
    dot(m, (0, .112), .014, B)
    steam(m, .0, .13, B, 2)


def e_bowl(m, A, B):
    shape(m, [(-.15, .0), (0, .005), (.15, .0)], [(-.15, .0), (-.08, -.11), (.08, -.11), (.15, .0)], A)
    bar(m, (-.05, -.13), (.05, -.13), .02, A)
    bar(m, (-.17, .012), (.17, .012), .014, B)
    steam(m, 0, .04, B)


def e_dumpling(m, A, B):
    shape(m, [(-.17, -.04), (-.08, .06), (.08, .06), (.17, -.04)], [(-.17, -.04), (-.06, -.09), (.06, -.09), (.17, -.04)], A)
    for i in range(6):
        x = -.1 + .04 * i
        bar(m, (x, .055 - .09 * x * x * 10 * .4), (x + .008, .0), .01, B, z=Y - .012, t=.006)
    steam(m, 0, .08, B)


def e_noodle(m, A, B):
    e_bowl_low(m, A)
    for i in range(6):
        x = -.05 + .02 * i
        bar(m, (x, -.03), (x + .03, .14), .008, B)
    bar(m, (-.1, .11), (.16, .17), .012, A)
    bar(m, (-.1, .135), (.15, .2), .012, A)


def e_bowl_low(m, A):
    shape(m, [(-.14, -.03), (0, -.025), (.14, -.03)], [(-.14, -.03), (-.08, -.13), (.08, -.13), (.14, -.03)], A)


def e_lantern(m, A, B):
    shape(m, [(-.06, .1), (0, .1), (.06, .1)], [(-.06, -.1), (0, -.1), (.06, -.1)], A)
    shape(m, [(-.13, .0), (-.1, .08), (.1, .08), (.13, .0)], [(-.13, .0), (-.1, -.08), (.1, -.08), (.13, .0)], A)
    for z in (-.05, 0, .05):
        bar(m, (-.115, z), (.115, z), .006, B, z=Y - .013, t=.005)
    for z in (-.11, .11):
        bar(m, (-.055, z), (.055, z), .022, B)
    bar(m, (0, .12), (0, .17), .008, B)
    for x in (-.015, 0, .015):
        bar(m, (x, -.12), (x * 1.6, -.2), .008, B)


def e_frame(m, A, B):
    for x in (-.11, -.055, 0, .055, .11):
        bar(m, (x * .5, -.12), (x * .5, .12), .008, A, bow=x * 1.0)
    for z in (-.12, .12):
        bar(m, (-.06, z), (.06, z), .02, B)
    for z in (-.06, 0, .06):
        bar(m, (-.13 + abs(z) * .4, z), (.13 - abs(z) * .4, z), .009, A)


def e_shears(m, A, B):
    for s in (-1, 1):
        bar(m, (s * .02, -.03), (-s * .06, .17), .03, A, w1=.006, bow=s * .008, z=Y - (.004 if s > 0 else 0))
        arc(m, (s * .06, -.09), .05, 0, 360, .016, A, seg=18)
    dot(m, (0, .0), .013, B, z=Y - .015)


def e_brush(m, A, B):
    bar(m, (.1, .17), (-.03, -.03), .026, A)
    shape(m, [(-.12, -.16), (-.08, -.08), (-.04, -.02), (-.02, -.035)], [(-.12, -.16), (-.06, -.12), (-.025, -.08), (-.015, -.045)], B)
    bar(m, (-.02, -.15), (.13, -.12), .016, B, w1=.003, bow=-.02)


def e_flame(m, A, B):
    for s in (-1, 1):
        q = [(0, -.03), (s * .05, -.01), (s * .07, .04), (s * .025, .11), (.015, .19)]
        c = [(0, -.03), (0, -.01), (0, .04), (0, .11), (.015, .19)]
        shape(m, q, c, A)
    bar(m, (0, -.05), (0, -.02), .01, B)
    bar(m, (0, -.17), (0, -.05), .05, B)
    bar(m, (-.08, -.18), (.08, -.18), .022, B)


def e_gourd(m, A, B):
    dot(m, (0, -.075), .085, A)
    dot(m, (0, .05), .055, A)
    bar(m, (0, .1), (.02, .15), .018, A)
    bar(m, (-.04, -.008), (.04, -.008), .016, B, z=Y - .012)
    shape(m, [(.02, .14), (.07, .17), (.13, .15)], [(.02, .14), (.08, .11), (.13, .15)], B)


def e_letter(m, A, B):
    bar(m, (0, -.11), (0, .11), .17, A)
    bar(m, (0, -.11), (0, .11), .022, B, z=Y - .012, t=.006)
    bar(m, (-.085, .02), (.085, .02), .018, B, z=Y - .012, t=.006)
    dot(m, (0, .02), .028, CINNABAR, z=Y - .016)
    for s in (-1, 1):
        bar(m, (s * .1, .02), (s * .18, .09), .02, A, w1=.004, bow=s * .02)
        bar(m, (s * .1, -.02), (s * .17, .02), .018, A, w1=.004, bow=s * .02)


def e_moon(m, A, B):
    A2 = np.radians(np.linspace(-70, 250, 25))
    relief(m, [(-.0 + .13 * math.cos(a), .02 + .13 * math.sin(a)) for a in A2], [(.13 * math.cos(a) * (.62 + .36 * abs((k - 12) / 12) ** 2), .02 + .03 + .1 * math.sin(a) * (.75 + .5 * abs((k - 12) / 12) ** 2) - .03) for k, a in enumerate(A2)], Y, .014, A)
    for x, z in ((.02, .05), (-.03, -.01)):
        dot(m, (x, z), .012, B)
    bar(m, (-.15, -.16), (.15, -.16), .02, B)


def e_sword(m, A, B):
    for s in (-1, 1):
        bar(m, (-s * .1, -.17), (s * .09, .17), .03, A, w1=.008, z=Y - (.006 if s > 0 else 0))
        bar(m, (-s * .1 + s * .03 - .035, -.105 - s * .0), (-s * .1 + s * .03 + .035, -.105), .018, B, z=Y - .014)


def e_guard(m, A, B):
    arc(m, (0, 0), .1, 0, 360, .055, A, seg=24)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        dot(m, (.14 * math.cos(a), .14 * math.sin(a)), .03, A)
        dot(m, (.1 * math.cos(a), .1 * math.sin(a)), .012, B, z=Y - .012)
    bar(m, (0, -.035), (0, .035), .02, B)


def e_fan(m, A, B):
    arc(m, (0, -.1), .175, 20, 160, .12, A, seg=16)
    for k in range(7):
        a = math.radians(24 + 22 * k)
        bar(m, (0, -.1), (.23 * math.cos(a), -.1 + .23 * math.sin(a)), .007, B, z=Y - .012, t=.006)
    dot(m, (0, -.1), .016, B, z=Y - .014)


def e_parasol(m, A, B):
    shape(m, [(-.18, .0), (-.1, .1), (0, .14), (.1, .1), (.18, .0)], [(-.18, .0), (-.1, .02), (0, .0), (.1, .02), (.18, .0)], A)
    for x in (-.11, 0, .11):
        bar(m, (x * .15, .135), (x, .015), .006, B, z=Y - .012, t=.006)
    bar(m, (0, .0), (0, -.17), .014, B)
    bar(m, (0, .14), (0, .17), .014, B)


def e_vase(m, A, B):
    shape(m, [(-.05, .16), (0, .16), (.05, .16)], [(-.03, .08), (0, .08), (.03, .08)], A)
    shape(m, [(-.1, .0), (-.06, .08), (.06, .08), (.1, .0)], [(-.1, .0), (-.05, -.15), (.05, -.15), (.1, .0)], A)
    bar(m, (-.09, .02), (.09, .02), .008, B, z=Y - .012, t=.006)
    bar(m, (-.07, -.05), (.07, -.02), .02, B, w1=.005, z=Y - .012, t=.006, bow=.02)
    bar(m, (-.055, -.16), (.055, -.16), .014, B)


def e_drop(m, A, B):
    for x, z, s, c in ((0, .02, 1.0, A), (-.1, -.1, .5, B), (.11, -.08, .55, B)):
        for q in (-1, 1):
            shape(m, [(x, z - .08 * s), (x + q * .06 * s, z - .07 * s), (x + q * .085 * s, z - .01 * s), (x + q * .035 * s, z + .08 * s), (x, z + .16 * s)], [(x, z - .08 * s), (x, z - .07 * s), (x, z - .01 * s), (x, z + .08 * s), (x, z + .16 * s)], c)


def e_grain(m, A, B):
    for s, L in ((-1, .15), (0, .18), (1, .15)):
        bar(m, (0, -.17), (s * .1, L - .04), .009, B, bow=-s * .02)
        for k in range(5):
            t = .5 + .1 * k
            x, z = s * .1 * t * t ** .5, -.17 + (L + .13) * t
            for q in (-1, 1):
                bar(m, (x, z), (x + q * .024 + s * .01, z + .035), .018, A, w1=.004)


def e_coin(m, A, B):
    arc(m, (0, 0), .1, 0, 360, .1, A, seg=26)
    for a, b in (((-.05, -.05), (.05, -.05)), ((-.05, .05), (.05, .05)), ((-.05, -.05), (-.05, .05)), ((.05, -.05), (.05, .05))):
        bar(m, a, b, .012, B, z=Y - .01)
    arc(m, (0, 0), .148, 0, 360, .012, B, seg=26, z=Y - .01)


def e_boat(m, A, B):
    shape(m, [(-.17, -.06), (0, -.085), (.17, -.05)], [(-.17, -.06), (-.09, -.13), (.09, -.13), (.17, -.05)], A)
    bar(m, (0, -.09), (0, .17), .012, A)
    for k in range(4):
        z = .13 - .055 * k
        shape(m, [(-.1, z + .02), (.1, z + .025)], [(-.105, z - .025), (.105, z - .02)], B, n=2)
    bar(m, (-.17, -.16), (.17, -.16), .014, B, bow=.015)


def e_scale(m, A, B):
    bar(m, (0, -.14), (0, .14), .016, A)
    bar(m, (-.15, .08), (.15, .12), .016, A)
    for x, z in ((-.15, .08), (.15, .12)):
        for s in (-1, 1):
            bar(m, (x, z), (x + s * .045, z - .13), .005, B)
        shape(m, [(x - .055, z - .13), (x, z - .13), (x + .055, z - .13)], [(x - .055, z - .13), (x, z - .165), (x + .055, z - .13)], B)
    bar(m, (-.07, -.15), (.07, -.15), .02, A)


def e_seal(m, A, B):
    bar(m, (0, -.13), (0, .03), .17, A)
    for a, b in (((-.05, .0), (.05, .0)), ((-.05, -.1), (.05, -.1)), ((-.05, -.1), (-.05, .0)), ((.05, -.06), (.05, .0)), ((0, -.1), (0, -.03))):
        bar(m, a, b, .014, CINNABAR, z=Y - .012, t=.007)
    dot(m, (0, .09), .05, A)
    arc(m, (0, .1), .025, 0, 180, .01, B, z=Y - .012)


def e_book(m, A, B):
    for s in (-1, 1):
        shape(m, [(0, .06), (s * .07, .1), (s * .16, .07)], [(0, -.11), (s * .07, -.07), (s * .16, -.1)], A)
        for k in range(3):
            bar(m, (s * .035, .045 - .05 * k), (s * .13, .05 - .05 * k), .008, B, z=Y - .012, t=.005)
    bar(m, (0, -.12), (0, .07), .012, B, z=Y - .008)


def e_needle(m, A, B):
    bar(m, (-.13, -.15), (.12, .15), .016, A, w1=.03)
    P = smooth([(.115, 0, .145), (.02, 0, .12), (-.08, 0, .1), (-.02, 0, -.02), (.12, 0, -.04), (.06, 0, -.15)], 5)[:, [0, 2]]
    for a, b in zip(P, P[1:]):
        bar(m, a, b, .009, B, z=Y - .008)


def e_boot(m, A, B):
    shape(m, [(-.09, .16), (0, .165), (.06, .16)], [(-.075, -.05), (0, -.05), (.06, -.05)], A, n=2)
    shape(m, [(-.08, -.05), (.05, -.045), (.12, -.08), (.16, -.12)], [(-.08, -.13), (.05, -.13), (.12, -.13), (.16, -.12)], A)
    bar(m, (-.085, -.145), (.165, -.145), .02, B)
    bar(m, (-.09, .13), (.06, .13), .014, B, z=Y - .012, t=.006)


def e_sandal(m, A, B):
    shape(m, [(-.16, 0), (-.06, .055), (.08, .06), (.16, 0)], [(-.16, 0), (-.06, -.05), (.08, -.065), (.16, 0)], A)
    for s in (-1, 1):
        bar(m, (.1, 0), (-.03, s * .055), .016, B, z=Y - .012, bow=s * .015)
    for k in range(5):
        bar(m, (-.12 + .05 * k, -.035), (-.12 + .05 * k, .035), .004, B, z=Y - .012, t=.004)


def e_incense(m, A, B):
    shape(m, [(-.12, -.04), (0, -.04), (.12, -.04)], [(-.09, -.12), (0, -.14), (.09, -.12)], A)
    for s in (-1, 1):
        bar(m, (s * .07, -.12), (s * .09, -.17), .02, A)
    for x in (-.03, 0, .03):
        bar(m, (x, -.04), (x * 1.3, .07), .007, B)
    bar(m, (0, .08), (.03, .13), .012, B, bow=.02)
    bar(m, (.03, .13), (-.01, .19), .012, B, w1=.004, bow=-.02)


def e_ink(m, A, B):
    bar(m, (-.05, -.15), (-.05, .07), .13, A)
    shape(m, [(-.1, .02), (-.05, .035), (0, .02)], [(-.1, -.04), (-.05, -.055), (0, -.04)], B, z=Y - .012, t=.004)
    bar(m, (.09, -.08), (.09, .16), .045, B)
    bar(m, (.09, .02), (.09, .12), .012, A, z=Y - .012, t=.006)


def e_roll(m, A, B):
    for k, z in enumerate((-.09, .0, .09)):
        bar(m, (-.14 + .02 * k, z), (.12 + .02 * k, z), .07, A)
        arc(m, (.125 + .02 * k, z), .02, 0, 330, .009, B, z=Y - .012, t=.006)
    bar(m, (-.02, -.13), (.02, .13), .014, CINNABAR, z=Y - .014, t=.006)


def e_compass(m, A, B):
    arc(m, (0, 0), .135, 0, 360, .022, A, seg=26)
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        bar(m, (.09 * math.cos(a), .09 * math.sin(a)), (.12 * math.cos(a), .12 * math.sin(a)), .01, B)
    bar(m, (0, 0), (.04, .11), .035, CINNABAR, w1=.003)
    bar(m, (0, 0), (-.04, -.11), .035, B, w1=.003)


def e_shuttle(m, A, B):
    shape(m, [(-.18, 0), (-.08, .045), (.08, .045), (.18, 0)], [(-.18, 0), (-.08, -.045), (.08, -.045), (.18, 0)], A)
    shape(m, [(-.07, .02), (0, .025), (.07, .02)], [(-.07, -.02), (0, -.025), (.07, -.02)], B, z=Y - .012, t=.006)
    for z in (-.09, -.13, .09, .13):
        bar(m, (-.15, z), (.15, z), .01, B)


def e_cake(m, A, B):
    for x, z in ((-.08, -.08), (.08, -.08), (0, .04)):
        dot(m, (x, z), .07, A)
        for k in range(5):
            a = k * 1.257 + .3
            bar(m, (x, z), (x + .045 * math.cos(a), z + .045 * math.sin(a)), .012, CINNABAR if z > 0 else B, w1=.02, z=Y - .012, t=.006)


def e_tally(m, A, B):
    for i, (x, h) in enumerate(((-.1, .13), (-.035, .16), (.03, .12), (.095, .15))):
        bar(m, (x, -.15), (x, h), .046, A)
        for k in range(2 + i % 2):
            bar(m, (x - .014, .06 - .05 * k), (x + .014, .06 - .05 * k), .01, B, z=Y - .012, t=.005)
    bar(m, (-.13, -.08), (.125, -.08), .016, OCHRE, z=Y - .014)


def e_abacus(m, A, B):
    for a, b in (((-.16, -.12), (.16, -.12)), ((-.16, .12), (.16, .12)), ((-.16, -.12), (-.16, .12)), ((.16, -.12), (.16, .12)), ((-.16, .05), (.16, .05))):
        bar(m, a, b, .018, A)
    for i in range(5):
        x = -.11 + .055 * i
        bar(m, (x, -.12), (x, .12), .004, B)
        for z in (-.09 + .02 * (i % 3), -.055 + .02 * (i % 3), .085):
            dot(m, (x, z), .016, B, z=Y - .006, sx=1.3)


def e_knot(m, A, B):
    for s in (-1, 1):
        arc(m, (s * .065, 0), .075, 0, 360, .026, A, seg=22, z=Y - (.006 if s > 0 else 0))
    bar(m, (-.065, .075), (-.17, .14), .026, A)
    bar(m, (.065, -.075), (.17, -.14), .026, A)


def e_cocoon(m, A, B):
    shape(m, [(-.13, .0), (-.06, .07), (.0, .05), (.06, .07), (.13, .0)], [(-.13, .0), (-.06, -.07), (0, -.05), (.06, -.07), (.13, .0)], A)
    for k in range(4):
        bar(m, (-.07 + .04 * k, -.05), (-.04 + .04 * k, .05), .005, B, z=Y - .012, t=.005, bow=.01)
    P = smooth([(.12, 0, -.02), (.16, 0, -.1), (.02, 0, -.13), (-.1, 0, -.12), (-.14, 0, -.18)], 4)[:, [0, 2]]
    for a, b in zip(P, P[1:]):
        bar(m, a, b, .007, B)


def e_mat(m, A, B):
    for i in range(6):
        for k in range(6):
            x, z = -.125 + .05 * i, -.125 + .05 * k
            if (i + k) % 2:
                bar(m, (x - .024, z), (x + .024, z), .04, A)
            else:
                bar(m, (x, z - .024), (x, z + .024), .04, B)


def e_net(m, A, B):
    for s in (-1, 1):
        for k in range(-2, 3):
            a = np.array([-.14, k * .08 - s * .07])
            b = np.array([.14, k * .08 + s * .07])
            bar(m, a, b, .009, A, z=Y - (.004 if s > 0 else 0))
    for x in (-.1, 0, .1):
        dot(m, (x, .19), .024, B)


EMBLEMS = {"Tea": e_leaf, "Teahouse": e_teapot, "Cook": e_bowl, "Dumpling": e_dumpling, "Noodle": e_noodle, "Lantern": e_lantern,
           "Frame": e_frame, "Shears": e_shears, "Brush": e_brush, "Wick": e_flame, "Gourd": e_gourd, "Courier": e_letter, "Inn": e_moon,
           "Sword": e_sword, "Guard": e_guard, "Fan": e_fan, "Parasol": e_parasol, "Porcelain": e_vase, "Dye": e_drop, "Grain": e_grain,
           "Coin": e_coin, "Ship": e_boat, "Scale": e_scale, "Seal": e_seal, "Book": e_book, "Tailor": e_needle, "Boot": e_boot,
           "Sandal": e_sandal, "Incense": e_incense, "Ink": e_ink, "Paper": e_roll, "Survey": e_compass, "Weaver": e_shuttle, "Cake": e_cake,
           "Tally": e_tally, "Account": e_abacus, "Rope": e_knot, "Silk": e_cocoon, "Reed": e_mat, "Net": e_net}
DISC = {"Coin", "Guard", "Survey", "Cake", "Dumpling", "Teahouse", "Reed", "Incense"}
CLOTH = {"Cook", "Noodle", "Inn", "Dye", "Courier"}


def sign(m, key):
    fn = EMBLEMS[key]
    seed = m.rng.random()
    if key in CLOTH:                                               # a weighted cloth banner on a short yard
        m.cylinder((-.3, 0, -.1), (.3, 0, -.1), .013, .013, 8, WORN, color=OUT)
        cord(m, [(-.22, 0, -.1), (0, 0, 0), (.22, 0, -.1)], .005)
        mt = INDIGO if key != "Dye" else FLAX
        ink = PLAIN if key != "Dye" else INDIGO
        m.grid([[((c / 8 - .5) * .5, .008 * math.sin(c * 1.2 + seed * 6) * (1 - r / 7) ** .5 - .004, -.98 + .88 * r / 7) for c in range(9)] for r in range(8)], mt, OUT, .008)
        m.cylinder((-.27, 0, -.985), (.27, 0, -.985), .011, .011, 7, WORN, color=OUT)
        A, B, zc, y0, k = ink, OCHRE, -.52, .02, 1.25
    elif key in DISC:
        m.cylinder((0, -.021, -.42), (0, .021, -.42), .27, .27, 26, DARK, color=OUT)
        torus(m, (0, 0, -.42), .27, .022, WORN, axis="y", n=26, k=6)
        rope(m, [(0, 0, 0), (0, 0, -.14)], .008, per=3)
        A, B, zc, y0, k = PALE, BRONZE, -.42, 0, 1.15
    else:                                                          # carved plank with a shaped cap and iron eyes
        c = LACQ if seed < .35 else DARK
        planks(m, (0, 0, -.55), (.5, .042, .74), 1, "x", c, b=.008, col=OUT)
        m.box((0, 0, -.155), (.58, .07, .05), WORN, 0, .012, OUT)
        m.box((0, 0, -.13), (.4, .055, .03), WORN, 0, .012, OUT)
        m.box((0, 0, -.93), (.54, .055, .032), WORN, 0, .008, OUT)
        for s in (-1, 1):
            m.cylinder((s * .17, 0, 0), (s * .17, 0, -.12), .005, .005, 6, IRON, color=OUT)
        m.cylinder((-.2, 0, -.004), (.2, 0, -.004), .009, .009, 7, IRON, color=OUT)
        A, B, zc, y0, k = PALE, BRONZE, -.54, 0, 1.2
    q = Prop("q")
    q.rng = m.rng
    q.tone = (.1, .45, 0, 0)
    fn(q, A, B)
    for a in (0, 180):
        r = rot_z(a) @ np.diag([k, 1, k])
        if key in CLOTH:
            r = rot_z(a) @ np.diag([k * .85, .45, k * .85])
            m.merge(q, (0, 0 if a == 0 else .008, zc), r)
        else:
            m.merge(q, (0, 0, zc), r)


for _k in EMBLEMS:
    prop(f"Sign_{_k}", S, mount="hang", tone=OUT, drop=1.0)(lambda m, k=_k: sign(m, k))
