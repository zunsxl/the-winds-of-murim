"""Fine, head-bound ribbons following the exposed side locks of each sculpt."""
import numpy as np

from geometry import sample


# Dark strands, glints, and hand-traced paths from the roots to the ends.
# Coordinates are (x, depth, height) in thousandths of stature from the nose.
# Separate overlapping locks can have the same frontal silhouette.
LOCKS = {
    4: ('272323', '736157', (
        [(-38,39,34), (-41,43,24), (-40,46,13), (-40,47,5)],
        [(-40,47,7), (-39,48,0), (-38,47,-13), (-36,43,-27)],
        [(34,26,44), (39,35,32), (40,44,20), (40,45,7), (41,45,-7), (40,47,-20)],
        [(-43,48,21), (-42,49,10), (-43,50,0), (-44,49,-10), (-43,48,-17), (-39,46,-25)])),
    5: ('2A2423', '776256', (
        [(-41,24,47), (-45,32,35), (-48,44,22), (-52,56,14)],
        [(-51,72,6), (-48,73,-8), (-45,72,-20), (-42,72,-31)],
        [(47,50,29), (49,61,16), (50,73,3), (49,74,-10)])),
    7: ('1F1C1D', '695C52', (
        [(-41,12,32), (-47,25,20), (-47,25,7), (-44,25,-8), (-40,24,-17), (-36,22,-23)],
        [(-53,33,21), (-58,45,14), (-62,55,2), (-61,63,-10), (-59,65,-19)],
        [(-51,28,12), (-50,31,0), (-49,34,-12), (-46,38,-25), (-45,42,-37)],
        [(34,18,34), (37,29,22), (37,35,7), (38,39,-2), (37,41,-12), (35,41,-21)],
        [(40,40,13), (42,45,6), (42,50,-9), (39,51,-22)])),
    10: ('2D2523', '796455', (
        [(-34,8,47), (-39,15,35), (-41,23,22), (-41,32,6), (-40,36,-10), (-38,38,-20), (-33,39,-32)],
        [(-47,40,23), (-45,42,12), (-44,43,1), (-43,44,-10), (-40,40,-18), (-36,38,-25)],
        [(31,8,46), (35,16,28), (38,25,14), (37,30,5), (34,34,-7), (30,36,-19), (26,39,-29)],
        [(40,16,38), (44,31,23), (44,38,4), (42,42,-11), (36,45,-28)])),
    13: ('312925', '886D5C', (
        [(-24,15,58), (-32,20,46), (-39,26,35), (-45,36,25), (-47,45,18)],
        [(24,14,58), (30,15,47), (34,19,34), (39,29,23), (42,43,13)])),
    16: ('252223', '70655D', (
        [(-40,54,23), (-40,53,12), (-40,54,1), (-37,56,-10)],
        [(-37,43,35), (-38,44,24), (-39,47,12), (-38,44,-1), (-37,44,-13)],
        [(-37,40,26), (-36,38,16), (-33,34,9), (-31,32,3), (-29,32,-5)],
        [(39,46,36), (40,51,26), (39,53,18), (36,53,7)])),
    17: ('333332', '9B9589', (
        [(-34,10,50), (-42,16,33), (-50,24,21), (-59,35,11), (-65,51,5)],
        [(38,29,48), (47,39,34), (52,50,21), (53,58,7), (49,67,-7), (49,66,-18), (48,69,-26)],
        [(56,57,27), (57,63,18), (56,67,5), (56,71,-8), (54,68,-16), (49,69,-25)])),
    18: ('433D39', '998879', (
        [(-50,25,23), (-51,29,12), (-51,30,1), (-51,33,-10), (-50,37,-18)],
        [(-36,14,55), (-42,16,42), (-45,18,28), (-46,21,14), (-47,25,0), (-47,28,-14), (-46,31,-31)],
        [(-40,15,38), (-43,17,26), (-44,21,10), (-44,25,-7), (-44,28,-23)],
        [(31,24,55), (37,27,43), (40,31,30), (42,38,16), (42,44,2), (40,47,-8), (39,50,-16)])),
    21: ('191718', '604C40', (
        [(-40,27,38), (-45,34,24), (-44,37,13), (-42,39,4), (-40,41,-6), (-38,43,-16), (-40,43,-27)],
        [(-48,27,34), (-54,35,24), (-55,43,11), (-55,47,-2), (-53,49,-10), (-47,50,-18)],
        [(33,21,47), (40,23,36), (44,29,20), (46,37,5), (45,39,-9), (44,41,-21), (41,40,-30), (39,36,-37)],
        [(39,21,44), (46,33,32), (50,42,20), (50,50,7), (49,57,-6)])),
    23: ('22232A', '676877', (
        [(-44,36,27), (-48,37,16), (-51,40,6), (-55,43,0), (-54,52,-15)],
        [(-48,39,19), (-54,42,7), (-57,44,0), (-56,48,-15)],
        [(37,41,27), (39,45,17), (39,48,6), (36,50,-7), (34,51,-18), (33,53,-27)],
        [(41,45,24), (44,45,13), (44,50,0), (44,52,-16)])),
}


def _unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def _fit(groom, path, outward):
    # Cast only within a small interval about the traced lock. Beyond the
    # silhouette, continue along the guide instead of snapping into the ear.
    delta = np.zeros(len(path))
    for j, p in enumerate(path):
        start = groom.origin + (p + 3.5 * outward) * groom.unit
        hit = groom.tree.ray_cast(tuple(start), tuple(-outward), 7. * groom.unit)[0]
        if hit is not None:
            delta[j] = np.dot((np.asarray(hit) - groom.origin) / groom.unit - p, outward)
    # Fair the offsets along the strand, leaving the underlying curve intact.
    for _ in range(3):
        delta[1:-1] = .28 * (delta[:-2] + delta[2:]) + .44 * delta[1:-1]
    return path + delta[:, None] * outward


def add(groom):
    if groom.i not in LOCKS:
        return
    dark, glint, guides = LOCKS[groom.i]
    for k, guide in enumerate(guides):
        length = np.linalg.norm(np.diff(guide, axis=0), axis=1).sum()
        count = int(np.clip(np.ceil(length / 4.), 9, 21))
        t = np.linspace(0., 1., count)[:, None]
        arch = np.sin(np.pi * t)
        side = np.sign(guide[0][0])
        outward = _unit(np.array([side * .38, -1., 0.]))
        path = np.asarray(sample(guide, count))
        along = _unit(np.gradient(path, axis=0))
        across = _unit(np.cross(outward, along))
        phase = .72 * k + .41 * groom.i
        # A darker veil, a narrower highlight and a few hairs that loosen
        # from the outline. Vary their parting and release along each curl.
        for dye, offset, width, extension, loft in (
                (dark, 0., 4.1, 2., .76),
                (glint, -.94, 3.3, -.04 * length, .93),
                (dark, 1.53, 2.7, min(.12 * length, 4.75), 1.24)):
            drift = offset * (.42 + .68 * arch + t**3) + .53 * np.sin(phase + 5. * t + offset)
            drift += .72 * t * np.sin(phase + 8. * t + offset * 2.)
            strand = path + side * across * drift + along * extension * t**3
            strand = _fit(groom, strand, outward)
            strand += outward * (loft * (.13 + .88 * arch + .55 * t**2))
            span = across * width * .5 * (.56 + .45 * arch - .37 * t**2)
            rows = np.stack((strand - span, strand + .12 * outward, strand + span), axis=1)
            groom.ribbon(groom.origin + groom.unit * rows, dye, 0)
