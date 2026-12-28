"""Skin of the hands, arms and feet, in the tone of the person's own face.

The first pass left bleached forearms and a dark wedge at the wrist. Its nails
and finger creases are good, so they stay as fine detail over a fresh tone.
"skin" in cast/<NN>/surface.json, each 0 to 1 unless noted:
  age: slack creases and sun spots    veins: raised veins and tendons    work: red, dry knuckles
  soil: dust and grime                tone: [L, a, b] shift in CIELAB
  tones: the same shift for one part more, {"arms": [..], "hands": [..], "legs": [..], "feet": [..]}
  stains: [{"dye": "27344A", "power": .7, "up": .6, "on": "arms"}], dye that work left in the skin.
      up: where it ends. -1 the knuckles, 0 the wrist, 1 the elbow. For "on": "legs" 0 is the ankle, 1 the knee.
      Creases and nail edges hold more of it, and it fades out in a ragged tide line.
  nape: [L, a, b] shift from the tone of the face for the back of the neck, where the first pass
      left some people pale and grey. Without this key the neck stays as Face painted it.
"""
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

import core
from surface_paint import DUST, Paint, mix
from surface_palette import from_lab, lab
from surface_parts import hexed, linear, pinned
from tiles import smooth

FINGERS = ('index', 'middle', 'ring', 'pinky')


def face_tone(p):
    """Skin of the face map as a whole, painted shade included, away from the eyes, brows and beard.

    A limb is lit more evenly than a face, so the bright half of the face alone would make it glare.
    """
    read = lambda tag: np.asarray(Image.open(core.map_path(p, tag, True)).convert('RGB').resize((512, 512), Image.BOX),
                                  'f') / 255.
    d, m = lab(linear(read('D'))), read('MSK')
    d = d[(m[..., 0] > .95) & (m[..., 1] < .05) & (m[..., 2] < .05)]
    colour = d[abs(d[:, 0] - np.median(d[:, 0])) < 12.]
    return np.array([np.quantile(d[:, 0], .40) - 1.5, *(.95 * np.median(colour[:, 1:], 0))])


def low(P, values, sigma, cell=.0035):
    """Smooth values over the surface itself, whatever chart they sit in."""
    key = np.floor(P / cell).astype('q')
    _, first, inverse = np.unique(key @ np.array([1, 4096, 4096**2]), return_index=True, return_inverse=True)
    count = np.bincount(inverse)
    mean = lambda a: np.stack([np.bincount(inverse, a[:, k]) for k in range(a.shape[1])], 1) / count[:, None]
    at, v = mean(P), mean(values)
    d, near = cKDTree(at).query(at, k=72, distance_upper_bound=2.4 * sigma, workers=4)
    ok = np.isfinite(d)
    w = np.where(ok, np.exp(-.5 * (np.where(ok, d, 0.) / sigma)**2), 0.) * count[np.where(ok, near, 0)]
    v = np.einsum('ij,ijk->ik', w, v[np.where(ok, near, 0)]) / w.sum(1)[:, None]
    d, near = cKDTree(at).query(P, k=4, workers=4)
    w = 1. / (d + 3e-4)
    return np.einsum('ij,ijk->ik', w, v[near]) / w.sum(1)[:, None]


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def segment(P, a, b):
    """Distance to a line piece in millimetres and the place along it, 0 to 1."""
    d = b - a
    t = np.clip((P - a) @ d / (d @ d), 0., 1.)
    return np.linalg.norm(P - a - t[:, None] * d, axis=1) * 1000., t


class Hand:
    def __init__(self, mesh, tail, P, N):
        j = lambda name: np.asarray(mesh.joint[name + tail][0], 'd')
        self.wrist, self.elbow = j('hand'), j('lowerarm')
        self.heads = [j(f + '_01') for f in FINGERS]
        ends = [np.asarray(mesh.joint[f + '_03' + tail][1], 'd') for f in FINGERS]
        self.along = unit(self.heads[1] - self.wrist)
        across = self.heads[0] - self.heads[3]
        self.across = unit(across - self.along * (across @ self.along))
        up = np.cross(self.along, self.across)
        # Fingers curl towards the palm.
        self.up = up if np.mean([(e - h) @ up for e, h in zip(ends, self.heads)]) < 0 else -up
        q = (P - self.wrist) * 1000.
        self.x, self.y = q @ self.along, q @ self.across
        self.reach = np.linalg.norm(self.heads[1] - self.wrist) * 1000.
        self.near = (np.linalg.norm(P - self.wrist, axis=1) < .24) | (segment(P, self.wrist, self.elbow)[0] < 90.)
        self.near &= np.sign(P[:, 0]) == np.sign(self.wrist[0])
        self.back = N @ self.up
        self.knuckle = np.zeros(len(P))
        self.crease = np.zeros(len(P))
        self.tip = np.zeros(len(P))
        self.finger = np.zeros(len(P))
        for name in (*FINGERS, 'thumb'):
            joints = [np.asarray(mesh.joint[f'{name}_0{n}{tail}'][0], 'd') for n in (1, 2, 3)]
            end = np.asarray(mesh.joint[f'{name}_03{tail}'][1], 'd')
            for n, at in enumerate(joints):
                axis = unit((joints + [end])[n + 1] - at)
                top = unit(self.up - axis * (self.up @ axis)) if name != 'thumb' else self.up
                face = smooth(.05, .75, N @ top)
                d = np.linalg.norm(P - at, axis=1) * 1000.
                size = 9. if n == 0 else 6.5
                self.knuckle = np.maximum(self.knuckle, np.exp(-(d / size / 1.25)**2) * face * (1., .95, .6)[n])
                if n == 0:
                    continue
                # Skin folds across the back of a joint in short curved lines.
                t, side = (P - at) @ axis * 1000., (P - at) @ np.cross(axis, top) * 1000.
                for m, power in ((-1, .7), (0, 1.), (1, .7)) if n == 1 else ((-.5, .6), (.5, .6)):
                    line = t - 2.5 * m - (.030 * m + .008) * side**2
                    self.crease = np.maximum(self.crease, power * face * np.exp(-(line / .55)**2 - (side / 6.)**2))
            self.tip = np.maximum(self.tip, np.exp(-(np.linalg.norm(P - end, axis=1) * 1000. / 13.)**2))
            d, _ = segment(P, joints[1] if name != 'thumb' else joints[1], end)
            self.finger = np.maximum(self.finger, smooth(17., 11., d))

    def veins(self):
        """Three veins leave the web between the knuckles, join and run up the forearm."""
        gap = [(a + b) * .5 for a, b in zip(self.heads, self.heads[1:])]
        at = [((g - self.wrist) * 1000. @ self.along, (g - self.wrist) * 1000. @ self.across) for g in gap]
        x, y, r = self.x, self.y, self.reach
        out = np.full(len(x), 99.)

        def run(x0, x1, y0, y1, bow, phase, x=x, y=y):
            t = np.clip((x - x0) / (x1 - x0), 0., 1.)
            line = y0 + (y1 - y0) * (t * t * (3 - 2 * t)) + bow * np.sin(np.pi * t) + 2.2 * np.sin(x / 19. + phase)
            beyond = np.maximum(np.maximum(x0 - x, x - x1) if x1 > x0 else np.maximum(x1 - x, x - x0), 0.)
            return np.hypot(y - line, beyond)

        inner, middle, outer = at
        out = np.minimum(out, run(.0, inner[0] - 6., 13., inner[1], 3., .4))
        out = np.minimum(out, run(.42 * r, middle[0] - 6., -3., middle[1], 2., 1.7))
        out = np.minimum(out, run(.0, outer[0] - 6., -9., outer[1], -3., 2.9))
        out = np.minimum(out, run(.10 * r, .42 * r, -8., -3., 1., .9))
        # A cross branch over the back of the hand.
        across = run(outer[1] * .4, inner[1] * .7, .60 * r, .66 * r, 5., .2, y, x)
        out = np.minimum(out, across)
        out = np.minimum(out, run(-190., 0., 19., 13., -6., 1.1))
        return np.minimum(out, run(-150., 0., -17., -9., 7., 2.2))


def nape(p, mesh, atlas, head, colour, shift):
    """Tan the back of the neck. `head` marks the texels of head skin, `colour` is their linear paint.

    Only the broad tone moves, so pores, moles and the shade of the muscles stay.
    Returns the texels touched and their new colour.
    """
    low_joint, top = (np.asarray(mesh.joint[n][0], 'd') for n in ('neck_01', 'head'))
    P = atlas.P.astype('d')
    near = np.flatnonzero(head & (P[:, 2] > low_joint[2] - .06) & (P[:, 2] < top[2] + .09) & (abs(P[:, 0]) < .10))
    q = P[near] - low_joint - (top - low_joint) * np.clip((P[near, 2] - low_joint[2]) / (top[2] - low_joint[2]), 0., 1.)[:, None]
    round_ = abs(np.degrees(np.arctan2(q[:, 0], -q[:, 1])))
    # All of the back up to the hair, and the sides only below the ear.
    w = smooth(62., 112., round_) * np.maximum(smooth(top[2] + .028, top[2] + .004, P[near, 2]), smooth(128., 146., round_))
    near, w = near[w > .002], w[w > .002]
    c = lab(colour[near].astype('d'))
    wide = low(P[near], c, .011)
    goal = face_tone(p) + np.asarray(shift, 'd') + (wide - np.median(wide, 0)) * (.55, .25, .25)
    return near, from_lab(c + (goal - wide) * w[:, None]).astype('f')


def shins(mesh, P):
    """Place on the leg: 0 at the ankle, 1 at the knee, below 0 on the foot."""
    out = np.full(len(P), 9.)
    for tail in ('_l', '_r'):
        knee, ankle = (np.asarray(mesh.joint[n + tail][0], 'd') for n in ('calf', 'foot'))
        side = np.sign(P[:, 0]) == np.sign(ankle[0])
        out = np.where(side, (P - ankle) @ (knee - ankle) / ((knee - ankle) @ (knee - ankle)), out)
    return out


def relief(h, P, r, drift, dorsal, c, vein, height):
    """Veins, tendons and knuckles of one hand. Adds to the colour c, the veins and the height in place."""
    d = np.where(h.near, h.veins(), 99.)
    show = smooth(.05, .6, h.back) * smooth(.86 * h.reach, .42 * h.reach, h.x) * (.6 + .4 * np.tanh(1.4 * drift))
    show *= np.where(h.x < 0, smooth(-200., -90., h.x) * .75, 1.) * r['veins']
    np.maximum(vein, np.exp(-(d / 4.2)**2) * show, out=vein)
    height += .78 * np.exp(-(d / 3.1)**2) * show
    cord = np.zeros(len(P))
    for n, head in enumerate(h.heads):
        root = h.wrist + h.across * (.006 - .004 * n)
        d, t = segment(P, root + h.along * .012, head)
        cord = np.maximum(cord, np.exp(-(d / 13.)**2 - ((h.y - ((root + (head - root) * t[:, None] - h.wrist) @ h.across)
                                                        * 1000.) / 2.9)**2) * smooth(.05, .5, t))
        bump = np.exp(-(np.linalg.norm(P - head, axis=1) * 1000. / 10.5)**2)
        height += np.where(h.near, 1.15 * bump * smooth(.2, .8, h.back), 0.)
    height += np.where(h.near, (.35 + .75 * r['age']) * cord * smooth(.1, .6, h.back), 0.)
    c[:, 0] += np.where(h.near, 1.1 * cord * dorsal * (.4 + r['age']), 0.)


def stained(c, stains, legs, arms, cloud, drift, speck, grit, palm, tip, crease, nail, tone):
    """Dye that work left in the skin. legs, arms: the place of each texel along the limb, see "up" above."""
    for stain in stains:
        # Dye sinks into dry skin: strongest at the fingertips, patchy at its upper end.
        at = legs if stain.get('on', 'arms') == 'legs' else arms
        up = stain.get('up', 0.)
        shore = at + .13 * cloud + .05 * drift + .03 * speck
        soak = smooth(up + .16, up - .30, shore) * (.62 + .38 * smooth(up, up - 1.6, at)) * (1. - .35 * palm)
        hold = np.clip(soak * (1. + .10 * drift + .05 * grit) + .30 * soak * np.maximum(crease, .8 * tip) - .30 * soak * nail, 0, 1)
        dyed = lab(hexed(stain['dye']).astype('d')) + (c - tone) * (.85, .25, .25) + (9., 0., 0.)
        w = stain.get('power', .6) * hold
        # The hue turns sooner than the light, or blue on skin goes mauve.
        c += np.stack((w, 1. - (1. - w)**2.2, 1. - (1. - w)**2.2), 1) * (dyed - c)
    return c


def limbs(p, mesh, atlas, k, ao, uv, yarn, rules, cuff):
    """Paint for the skin texels `k`. `cuff` is the distance to the nearest garment in millimetres."""
    r = {'age': .4, 'veins': .4, 'work': .5, 'soil': .25, 'tone': (0., 0., 0.), 'tones': {}, 'stains': (), **rules}
    P, N = atlas.P[k].astype('d'), atlas.N[k].astype('d')
    paint = np.stack([atlas.take(channel)[k] for channel in np.moveaxis(grow(pinned(p, 'D'), atlas.size), -1, 0)], 1)
    mask = atlas.take(grow(pinned(p, 'MSK')[..., :1], atlas.size)[..., 0])[k]
    old = lab(linear(np.clip(paint, 0, 1)))
    tone = face_tone(p) + np.asarray(r['tone'])
    u, v = uv
    cloud, drift, grit, speck = (yarn.at(n, u, v, s) for n, s in (('cloud', .5), ('drift', .6), ('grit', .45), ('speck', .4)))
    hands = [Hand(mesh, tail, P, N) for tail in ('_l', '_r')]
    pick = lambda name: np.where(hands[0].near, getattr(hands[0], name), np.where(hands[1].near, getattr(hands[1], name), 0.))
    finger, back, knuckle, tip, crease = (pick(n) for n in ('finger', 'back', 'knuckle', 'tip', 'crease'))
    x, reach = pick('x'), np.where(hands[0].near, hands[0].reach, hands[1].reach)
    arm = hands[0].near | hands[1].near
    made = np.where(arm, smooth(.62 * reach, .95 * reach, x), 0.)          # Finely drawn by the first pass
    made = np.maximum(made, finger)
    foot = smooth(.115, .075, P[:, 2]) * ~arm
    wide = low(P, old, .008)
    fine = np.clip(old - wide, -13., 13.)
    gain = np.maximum(.85 * made, .75 * foot)
    soft = np.sign(fine) * np.maximum(abs(fine) - .8, 0.)
    # The old paint smeared brown over the joints. Drawn creases take its place.
    gain = gain * (1. - .75 * smooth(.15, .6, knuckle))
    fine = fine * gain[:, None] + np.clip(soft, -2., 2.) * (.35 * (1. - gain))[:, None]

    # Place on the arm: 1 elbow, 0 wrist, -1 knuckles, below that the fingers.
    elbow = max(np.linalg.norm(hands[0].elbow - hands[0].wrist) * 1000., 1.)
    along = np.where(x < 0, -x / elbow, -x / np.maximum(reach, 1.))
    leg = np.where(arm | (P[:, 2] > mesh.p.height * .5), 9., shins(mesh, P))
    parts = {'arms': (P[:, 2] > mesh.p.height * .5) * 1., 'hands': arm * smooth(.10, -.15, along),
             'legs': (leg < 8.) * 1., 'feet': (leg < 8.) * smooth(.25, .05, leg)}
    c = np.repeat(tone[None], len(k), 0)
    for name, shift in r['tones'].items():
        c += parts[name][:, None] * np.asarray(shift, 'd')
    nail = smooth(.6, .25, mask) * (made > .5)      # The first mask is unreliable on feet
    palm = smooth(.25, -.35, back) * arm
    dorsal = smooth(-.05, .5, back) * arm
    # Outdoor work browns everything a sleeve does not cover.
    c += (r['work'] * (.6 + .4 * dorsal + .3 * foot))[:, None] * np.array([-3., .3, .3])
    # The face keeps painted depth, so limbs turn away from the sky the same way.
    turn = low(P, N, .012)[:, 2]
    form = (2.5 * smooth(.2, .95, turn) - 9. * smooth(.25, -.8, turn)) * (1. - .7 * np.maximum(made, foot))
    # Muscle and bone, as far as the old paint knew them.
    form += .45 * np.clip(wide[:, 0] - low(P, old[:, :1], .028)[:, 0], -7., 5.) * (1. - made)
    c += form[:, None] * np.array([1., -.07, -.05])
    c[:, 0] += 3.2 * palm - 1.2 * dorsal
    c[:, 1] += 1.6 * palm
    c[:, 2] += -2.4 * palm + 1.2 * dorsal
    red = knuckle * (.45 + .9 * r['work']) + .7 * tip + .35 * finger * palm
    # A pale, cool complexion flushes less.
    flush = np.clip(tone[1] / 19., .45, 1.05)
    c += red[:, None] * np.array([-2.6, 4.2, .9]) * flush
    for name, size in (('lowerarm', .034), ('calf', .040)):
        for tail in ('_l', '_r'):
            d = np.linalg.norm(P - mesh.joint[name + tail][0], axis=1)
            c += (np.exp(-(d / size / 1.6)**2) * .8)[:, None] * np.array([-1.8, 2.8, .4])
    for tail in ('_l', '_r'):
        ball, end = (np.asarray(q, 'd') for q in mesh.joint['ball' + tail])
        side = np.sign(P[:, 0]) == np.sign(ball[0])
        toes = smooth(ball[1] + .015, ball[1] - .030, P[:, 1]) * foot * side
        heel = np.exp(-(np.linalg.norm(P - mesh.joint['foot' + tail][0] * np.array([1., 1., .35]), axis=1) / .045)**2) * foot * side
        c += (.8 * toes + .6 * heel)[:, None] * np.array([-1.5, 4., .8])
    height = np.zeros(len(k))
    vein = np.zeros(len(k))
    for h in hands:
        relief(h, P, r, drift, dorsal, c, vein, height)
    c += vein[:, None] * np.array([-.7, -1.9, -2.0])
    # Mottled blood, dry skin over the knuckles, sun spots.
    c += np.stack((1.1 * cloud + .55 * speck, .9 * drift + .35 * speck, .5 * cloud), 1) * (.55 + .5 * r['age'])
    fold = crease * (.45 + .55 * r['age'])
    c += fold[:, None] * np.array([-5.5, 3.6, .6]) * [1., flush, 1.]
    height -= .20 * fold
    # Age spots: small, brown, each of its own strength, with a soft shore.
    spots = smooth(1.35, 3.1, yarn.at('speck', u + 71., v, .36) + .5 * np.tanh(drift)) * (.55 + .45 * np.tanh(cloud))
    spots *= np.maximum(dorsal, .25 * arm) * max(r['age'] - .35, 0.) * 1.4
    c += spots[:, None] * np.array([-6.5, .9, 1.6])
    c += fine
    # Nails keep their drawn half-moon and edge.
    plate = c + np.array([4., 0., -3.5]) * (1. - .7 * r['work']) + .3 * fine
    c += (plate - c) * nail[:, None]
    # Soot settles in creases and around nails, dust on the feet.
    crease = smooth(2.5, 8., -fine[:, 0]) * (1. - nail)
    c[:, 0] -= r['soil'] * (4.5 * crease + 3. * tip * smooth(-.4, .8, cloud))
    c[:, 1:] *= 1. - .30 * (r['soil'] * crease)[:, None]
    c = stained(c, r['stains'], leg, np.where(arm, along, 9.), cloud, drift, speck, grit, palm, tip, crease, nail, tone)
    colour = from_lab(c).astype('f')
    dust = r['soil'] * foot * (.35 + .65 * smooth(.085, .0, P[:, 2] + .012 * cloud)) * (.6 + .4 * np.tanh(drift + grit))
    colour = mix(colour, (DUST * .8).astype('f'), np.clip(1.15 * dust, 0, .8)) * (1. - .30 * smooth(.6, .15, ao))[:, None]
    height += .035 * speck + .022 * grit - .05 * np.clip(-fine[:, 0], 0, 6.) * .35
    rough = .53 + .09 * r['work'] * knuckle + .04 * r['age'] + .02 * np.tanh(grit) - .03 * palm + .14 * dust
    rough += (.33 - rough) * nail
    # The cuff rests on the wrist.
    shut = np.exp(-(cuff / 5.)**1.3)
    colour = colour * (1. - .5 * shut - .32 * np.exp(-cuff / 14.))[:, None]
    out = Paint(colour.astype('f'), rough.astype('f'), np.zeros(len(k), 'f'), (1. - .6 * shut).astype('f'), height.astype('f'))
    out.notes['skin'] = (1. - .65 * nail).astype('f')
    # The first sculpt left ridges and dents along bare limbs. Hands and feet keep their drawing.
    bare = np.where(arm, smooth(-.12, .12, along), (P[:, 2] > .12) * 1.)
    out.notes['calm'] = (1. - .72 * bare).astype('f')
    return out


def grow(a, size):
    if a.shape[0] == size:
        return a
    return np.stack([np.asarray(Image.fromarray(a[..., c]).resize((size, size), Image.BICUBIC)) for c in range(a.shape[2])], -1)
