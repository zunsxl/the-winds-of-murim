"""How she carries her arms: quiet, close to the ribs, the opposite arm answering each leg.

The captured performers run with loose elbows and hanging forearms, so the arms are set here by script. Everything is
measured from her ribs, which keeps the armlet, its chains and the hands clear however she leans or turns. A carry is a
row of numbers per side and frame, so two carries can be mixed and an arm still never leaves its natural path.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from rig import SIDES, Rig, about, unit

# Degrees. Upper arm forward and away from the ribs, elbow bend, forearm turned in, palm turned down, wrist back, shoulder up,
# shoulder drawn forward.
FORE, OUT, ELBOW, INWARD, PALM, WRIST, SHOULDER, DRAWN = range(8)
FINGERS = ("index", "middle", "ring", "pinky", "thumb")
CURL = 8                    # the first finger column
WIDTH = CURL + 3 * len(FINGERS)

# Curl at the three joints of index, middle, ring and little finger, then the thumb.
REST = {"l": ((11, 15, 8), (15, 19, 10), (18, 22, 12), (20, 24, 13), (5, 9, 7)),
        "r": ((20, 27, 15), (25, 32, 18), (28, 35, 20), (29, 35, 20), (8, 13, 10))}
SOFT = {"l": ((17, 24, 13), (22, 30, 16), (26, 34, 18), (29, 35, 19), (6, 11, 8)),   # half open: walking, down stairs
        "r": ((21, 29, 16), (26, 35, 19), (30, 38, 21), (32, 39, 21), (8, 13, 10))}
OPEN = {"l": ((8, 12, 6), (11, 15, 8), (14, 18, 10), (16, 20, 11), (4, 8, 6)),   # up stairs, where the camera sees the hands from behind
        "r": ((11, 15, 8), (14, 19, 10), (17, 22, 12), (19, 24, 13), (5, 10, 7))}
EASY = {"l": ((9, 14, 7), (14, 20, 11), (20, 27, 14), (24, 31, 16), (3, 7, 5)),     # jogging: the first fingers all but open
        "r": ((11, 17, 9), (17, 24, 13), (23, 31, 17), (27, 34, 19), (4, 8, 6))}
LOOSE = {"l": ((15, 22, 12), (21, 29, 16), (26, 34, 19), (30, 37, 20), (5, 9, 7)),   # sprinting: folded a little more, never a fist
         "r": ((17, 25, 14), (23, 32, 18), (29, 37, 21), (33, 40, 22), (6, 10, 8))}


@dataclass
class Swing:
    """Arms through one stride. The left hand is foremost as the right foot reaches out, and the other way round.

    Running, the arm hangs from the shoulder. It is longest as the hand passes the thigh, and the forearm folds up in front of
    her and falls back again behind her, so the elbow opens and closes twice a stride. Each elbow is driven back faster than it
    returns. Shoulder, elbow, forearm and hand follow one another, each a little late."""
    fore: tuple                 # middle and reach of the upper arm
    elbow: tuple                # middle, and how much more it bends in front than behind
    out: tuple                  # middle, and how much more it opens behind than in front
    inward: tuple               # middle, and how much more the forearm crosses in front than behind
    palm: float = 12.
    curl: dict = None
    foremost: float = .42       # stride phase of the left hand
    lag: float = .05            # the forearm crosses this share of a stride after the upper arm
    bend: float = .05           # the same for the elbow. Below zero it opens on the way back and folds on the way forward
    twice: float = 0.           # the elbow is longest at both passes of the hip and folds by this much at either end, over the plain swing
    waist: float = 0.           # degrees the upper arm comes in while the hand passes the hip
    early: float = 0.           # share of a stride by which the fold behind her comes sooner, so the hand turns round on a bent elbow
    drive: float = 0.           # 0 swings evenly. More drives the elbow back sooner and lets it return more slowly
    recover: float = 0.         # degrees the upper arm comes forward to carry the wrist through the second fold
    wrist: tuple = (4., 0.)     # middle, and how far the hand trails the forearm
    drawn: float = 0.           # share of the upper arm's swing that comes from the shoulder
    shoulder: float = -2.5
    uneven: tuple = (0., 0., 0., 0., 0., 0.)  # added to the right side: fore, reach, elbow, out, inward and its swing


def row(fore, out, elbow, inward, palm, wrist, shoulder, curl, drawn=0.) -> np.ndarray:
    head = (fore, out, elbow, inward, palm, wrist, shoulder, drawn)
    n = max(np.size(k) for k in head)
    head = [np.broadcast_to(np.asarray(k, float), (n,)) for k in head]
    return np.concatenate([np.stack(head, 1), np.broadcast_to(np.ravel(curl).astype(float), (n, WIDTH - CURL))], 1)


def swing(s: Swing, phase: np.ndarray) -> np.ndarray:
    """Carry for stride phases: frames x 2 sides x WIDTH, left first."""
    out = []
    for side, late in (("l", 0.), ("r", .5)):
        fore, reach, elbow, wide, turned, turning = s.uneven if side == "r" else (0.,) * 6
        def ahead(behind=0.):
            at = 2. * np.pi * (np.asarray(phase, float) - s.foremost - late - behind)
            return np.cos(at + s.drive * (1. - np.cos(at)))
        upper, after = ahead(), ahead(s.lag)
        fold = ahead(s.bend - s.early * (.5 - .5 * upper))
        # As the elbow opens behind her it cancels much of the arm's return. Let the upper arm come through
        # sooner there, tapering to zero at both extremes so the hand keeps moving without a longer reach.
        through = 1. - upper * upper
        sweep = s.fore[1] + reach
        forward = sweep * upper + s.recover * through * (1. - .6 * upper)
        # The clavicle starts the swing. The palm rolls after the forearm and the fingers loosen on the way back.
        shoulder = s.drawn * sweep
        hand = s.wrist[1] * ahead(.10)
        carry = row(s.fore[0] + fore + forward, s.out[0] + wide - s.out[1] * upper - s.waist * through,
                    s.elbow[0] + elbow + s.elbow[1] * fold + s.twice * (2. * fold * fold - 1.),
                    s.inward[0] + turned + (s.inward[1] + turning) * after,
                    s.palm - .6 * hand, s.wrist[0] + s.wrist[1] * ahead(.25),
                    s.shoulder + .4 * shoulder * ahead(-.08), s.curl[side], shoulder * ahead(-s.lag))
        carry[:, CURL:] *= 1. + .01 * np.atleast_1d(hand)[:, None]
        out.append(carry)
    return np.stack(out, 1)


def mix(*parts) -> np.ndarray:
    """Blend carries in order: the first one, then (carry, weight per frame) pairs over it."""
    out = parts[0].copy()
    for carry, weight in parts[1:]:
        out += (carry - out) * np.asarray(weight, float)[:, None, None]
    return out


def make_room(carry: np.ndarray, amount: np.ndarray, forearm: float = 14., fore: float = 4.) -> np.ndarray:
    """Hold hanging hands a little off the thighs while she steps. `amount` runs from 0 to 1 over the frames."""
    out = carry.copy()
    bent = np.clip((carry[..., ELBOW] - 25.) / 70., 0., 1.)
    hanging = 1. - bent * bent * (3. - 2. * bent)
    out[..., INWARD] -= forearm * amount[:, None] * hanging
    out[..., FORE] += fore * amount[:, None] * hanging
    return out


def frame(along: np.ndarray, ahead: np.ndarray) -> np.ndarray:
    """Axes of a limb: along it, ahead of it, and across. Rows are frames."""
    along = unit(along)
    ahead = unit(ahead - (ahead * along).sum(-1, keepdims=True) * along)
    return np.stack([along, ahead, np.cross(along, ahead)], -1)


def facing_up(along: np.ndarray) -> np.ndarray:
    """The thumb side of a relaxed forearm: ahead when it hangs, up when it points ahead."""
    return unit(np.cross(along, np.array([0., 1., 0.])))


def pose(rig: Rig, turn: np.ndarray, carry: np.ndarray) -> None:
    """Set shoulders, arms, wrists and fingers from a carry. The trunk must be final."""
    chest = turn[:, rig.index["spine_05"]]
    put = lambda name, r: turn.__setitem__((slice(None), rig.index[name]), r)
    for i, (side, sign) in enumerate(SIDES.items()):
        c = carry[:, i]
        fore, out, elbow, inward = (np.radians(c[:, k]) for k in (FORE, OUT, ELBOW, INWARD))
        put(f"clavicle_{side}", chest @ about((0., 0., 1.), -sign * c[:, DRAWN]) @ about((1., 0., 0.), sign * c[:, SHOULDER]))
        upper = np.stack([np.sin(fore) * np.cos(out), sign * np.sin(out), -np.cos(fore) * np.cos(out)], 1)
        ahead = frame(upper, np.broadcast_to(np.array([1., 0., 0.]), upper.shape) + [0., 0., 1e-3])[..., 1]
        ahead = np.where(np.abs(fore)[:, None] < 1.4, ahead, unit(np.cross(upper, [0., 1., 0.])))
        across = np.cross(upper, ahead)
        inside = across * np.sign((across * [0., -sign, 0.]).sum(1, keepdims=True))
        fold = np.cos(inward)[:, None] * ahead + np.sin(inward)[:, None] * inside
        lower = np.cos(elbow)[:, None] * upper + np.sin(elbow)[:, None] * fold
        # The shoulder turns the arm in with the forearm only as far as the elbow is bent. A hanging arm keeps its own roll.
        share = np.clip(np.sin(elbow) / np.sin(np.radians(60.)), 0., 1.)
        roll = np.cos(share * inward)[:, None] * ahead + np.sin(share * inward)[:, None] * inside
        bind = unit(rig.offset(f"upperarm_{side}", f"lowerarm_{side}"))
        front = np.array([1., 0., 0.])
        put(f"upperarm_{side}", chest @ frame(upper, roll) @ frame(bind, front).T)
        bind = unit(rig.offset(f"lowerarm_{side}", f"hand_{side}"))
        rest = frame(bind, facing_up(bind))
        thumb = frame(lower, facing_up(lower))
        # The elbow hinges the forearm. Turning the palm is shared along it by the twist joints.
        down = about(lower, sign * c[:, PALM])
        put(f"lowerarm_{side}", chest @ about(lower, sign * .35 * c[:, PALM]) @ thumb @ rest.T)
        hand = down @ thumb @ rest.T
        knuckles = (hand @ unit(rig.offset(f"pinky_01_{side}", f"index_01_{side}"))[None, :, None])[..., 0]
        put(f"hand_{side}", chest @ about(knuckles, -sign * c[:, WRIST]) @ hand)
        rig.follow(turn, *(k for k in rig.names if k.endswith("metacarpal_" + side) or k == "thumb_01_" + side))
        for j, finger in enumerate(FINGERS):
            for k in range(3):
                b = rig.index[f"{finger}_0{k + 1}_{side}"]
                turn[:, b] = turn[:, rig.parents[b]] @ about(rig.rest[b][:, 2], c[:, CURL + 3 * j + k])
