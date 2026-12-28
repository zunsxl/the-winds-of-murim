"""Plant feet where a plan says, and let the captured body ride over them.

Time is in seconds. `root` is the path of the character origin that the game will drive, so a planted foot is still in
the world and moves backwards in the finished clip at exactly the set speed. Pitch is positive with the heel up.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator

from rig import Rig, about, between, blend, exp, log, unit

# These clips drive a high swing from a planted toe. Check the same set again after the FBX round trip.
LONG_KICKS = frozenset({"Sprint", "JogStart", "SprintStart", "SprintStopL", "SprintStopR", "PivotL", "PivotR"})
TOE_BEND = 38.      # degrees the sandal bends at the ball before the foot rolls on to the toe tip
REACH = .996      # of the full leg length. Keeps every knee off its stop


@dataclass
class Sole:
    """Contact points of one sandal in the bind pose, on its centre line."""
    heel: np.ndarray
    ball: np.ndarray   # the toe joint itself. The sole under it stays flat while the heel lifts
    toe: np.ndarray
    ankle: np.ndarray
    lift: float        # how far the bind sole floats above the floor


@dataclass
class Contact:
    side: str
    on: float
    off: float
    at: tuple                  # world position of the toe joint over the flat foot: x, y, floor height
    yaw: float = 0.            # degrees away from the bind toe-out, positive to her left
    pitch: tuple = ((0., 0.), (.55, 0.), (1., 45.))   # (share of the contact, degrees)
    bend: tuple = (24., TOE_BEND)   # the ball stays down until the sandal has bent this far, and the most it bends
    spin: tuple | None = None       # degrees the foot turns on its ball while it stands, as (share of the contact, degrees)

    def curve(self):
        u, p = np.array(self.pitch, float).T
        return PchipInterpolator(self.on + u * (self.off - self.on), p)

    def pose(self, sole, t: np.ndarray):
        """Ankle, foot, toes and toe joint at these times."""
        pitch = self.curve()(t)
        if self.spin is None:
            return foot_pose(sole, self, pitch)
        u, d = np.array(self.spin, float).T
        turned = about((0., 0., 1.), PchipInterpolator(self.on + u * (self.off - self.on), d)(t))
        ankle, foot, toes, ball = foot_pose(sole, self, pitch)
        pivot = np.asarray(self.at, float) * [1., 1., 0.]  # the toe joint of the flat foot, which stays where it is
        swing = lambda p: pivot + np.einsum("fij,fj->fi", turned, p - pivot)
        return swing(ankle), turned @ foot, turned @ toes, swing(ball)


def soles(rig: Rig, vertices: np.ndarray) -> dict[str, Sole]:
    out = {}
    for side, sign in (("l", 1.), ("r", -1.)):
        ankle, ball = (rig.head[rig.index[f"{k}_{side}"]] for k in ("foot", "ball"))
        near = vertices[(np.abs(vertices[:, 1] - ankle[1]) < 8.) & (vertices[:, 2] < 1.4) & (vertices[:, 1] * sign > 0)]
        low = near[:, 2].min()
        out[side] = Sole(np.array([near[:, 0].min() + .8, ankle[1], low]), ball.copy(),
                         np.array([near[:, 0].max() - .6, ball[1], low]), ankle.copy(), low)
    return out


def foot_pose(sole: Sole, contact: Contact, pitch: np.ndarray):
    """Ankle position, foot turn and toe turn for a foot rolling over its plan without slipping."""
    base = about((0., 0., 1.), contact.yaw)
    pitch = np.atleast_1d(np.asarray(pitch, float))
    place = np.asarray(contact.at, float) + [0., 0., sole.ball[2] - sole.lift]
    axis = np.array([0., 1., 0.])
    back = about(axis, np.minimum(pitch, 0.))
    up = np.maximum(pitch, 0.)
    free, most = contact.bend
    bend = np.where(up < free, up, free + (most - free) * (1. - np.exp(-(up - free) / (most - free))))
    tip = about(axis, up - bend)
    foot = about(axis, up)
    mul = lambda r, v: np.einsum("fij,j->fi", r, v)
    # Heel phase: the whole foot is rigid about the heel. Toe phase: toes turn about the tip, the foot about the toe joint.
    ball = (sole.heel - sole.ball) + mul(back, sole.ball - sole.heel)
    ball = np.where(pitch[:, None] < 0., ball, (sole.toe - sole.ball) + mul(tip, sole.ball - sole.toe))
    whole = np.where(pitch[:, None, None] < 0., back, foot)
    toes = np.where(pitch[:, None, None] < 0., back, tip)
    ankle = ball + mul(whole, sole.ankle - sole.ball)
    return place + ankle @ base.T, base @ whole, base @ toes, place + ball @ base.T


def hermite(t, t0, t1, p0, v0, p1, v1):
    """Quintic with zero end acceleration, so corrections start and finish softly."""
    h = t1 - t0
    s = np.clip((np.asarray(t) - t0) / h, 0., 1.)[:, None]
    s3, s4, s5 = s ** 3, s ** 4, s ** 5
    return (p0 * (1 - 10 * s3 + 15 * s4 - 6 * s5) + v0 * h * (s - 6 * s3 + 8 * s4 - 3 * s5)
            + p1 * (10 * s3 - 15 * s4 + 6 * s5) + v1 * h * (-4 * s3 + 7 * s4 - 3 * s5))


class Track:
    """Smooth resampling of a pose through time. Rotations are splined as vectors around each joint's mean."""

    def __init__(self, t: np.ndarray, turn: np.ndarray, *others: np.ndarray, periodic: bool = False):
        u, _, vt = np.linalg.svd(turn.mean(0))
        flip = np.linalg.det(u @ vt)
        u[..., -1] *= flip[:, None]
        self.mean = u @ vt
        flat = log(np.swapaxes(self.mean, -1, -2) @ turn).reshape(len(t), -1)
        self.count = turn.shape[1]
        kind = "periodic" if periodic else "not-a-knot"
        self.turn = CubicSpline(t, flat, bc_type=kind, axis=0)
        self.others = [CubicSpline(t, k, bc_type=kind, axis=0) for k in others]

    def __call__(self, t: np.ndarray):
        return (self.mean @ exp(self.turn(t).reshape(len(t), self.count, 3)), *(k(t) for k in self.others))


def close(values: np.ndarray, harmonics: int, points: int = 96) -> np.ndarray:
    """Turn one uneven cycle, sampled with both ends, into `points` samples of a smooth loop."""
    n = len(values) - 1
    ramp = np.linspace(-.5, .5, n + 1)[:, None]
    flat = values.reshape(n + 1, -1)
    flat = (flat - ramp * (flat[-1] - flat[0]))[:-1]
    wave = np.fft.rfft(flat, axis=0)[:harmonics + 1]
    if len(wave) > harmonics:
        wave[-1] *= .5
    full = np.zeros((points // 2 + 1, flat.shape[1]), complex)
    full[:len(wave)] = wave
    return (np.fft.irfft(full, points, axis=0) * points / n).reshape(points, *values.shape[1:])


def airborne(plan: list[Contact], side: str, t: np.ndarray) -> np.ndarray:
    """0 while a foot carries weight, easing to 1 through the first and last third of its swing."""
    steps = sorted((c for c in plan if c.side == side), key=lambda c: c.on)
    free = np.zeros(len(t))
    for a, b in zip(steps, steps[1:]):
        if b.on > a.off:
            s = np.clip((t - a.off) / (b.on - a.off), 0., 1.)
            k = np.clip(np.minimum(s, 1. - s) / .34, 0., 1.)
            free = np.maximum(free, k * k * (3. - 2. * k))
    return free


def shorten(far: np.ndarray, soft: float, limit: float) -> np.ndarray:
    return np.where(far > soft, soft + (limit - soft) * (1. - np.exp(-(far - soft) / (limit - soft))), far)


def swing_knock(free: np.ndarray, least: float, planted: float = 30.) -> np.ndarray:
    """Knee limit that closes to `least` as a foot leaves the ground and lets a planted leg be."""
    return least + (planted - least) * (1. - free) ** 6


def ease_running_ankles(rig: Rig, turn: np.ndarray, at: np.ndarray, contacts: list[Contact],
                        fps: int, running: np.ndarray | None = None) -> None:
    """Keep a running kick from folding the sandal back against the shin.

    The turn that leaves the planted toe can overshoot the captured swing. Follow the shin through the kick,
    keeping the bend at the ball. Leave the support and landing poses alone.
    """
    t = np.arange(len(turn)) / fps
    for side in "lr":
        calf, foot, ball = (rig.index[f"{k}_{side}"] for k in ("calf", "foot", "ball"))
        # Leave the last two centimetres above the resting ankle alone. At 20 cm the toes clear the floor.
        lift = np.clip((at[:, foot, 2] - 11.5) / 8.5, 0., 1.)
        free = lift * lift * (3. - 2. * lift)
        for c in contacts:
            if c.side == side:
                # Spread both transitions over four keys. Release quickly after toe-off and settle into landing.
                leaving = 1. - (1. - np.clip((t - c.off) * fps / 4., 0., 1.)) ** 3
                landing = np.clip((c.on - t) * fps / 4., 0., 1.)
                free = np.minimum(free, np.maximum(leaving, landing * landing * (3. - 2. * landing)))
        def follow_shin(least, most, weight):
            delta = log(turn[:, calf] @ np.swapaxes(turn[:, foot], -1, -2))
            angle = np.degrees(np.linalg.norm(delta, axis=1))
            share = (angle - shorten(angle, least, most)) / np.maximum(angle, 1e-6)
            follow = exp(delta * (share * weight)[:, None])
            for joint in (foot, ball):
                turn[:, joint] = follow @ turn[:, joint]
        follow_shin(20., 25., free)
        if running is not None:
            # The end of each start shares the loop's footfalls. Ease into the matching swing, as far as her own shin allows.
            for joint in (foot, ball):
                tail = turn[-len(running):, joint]
                catch = np.minimum(1., np.linspace(0., 4., len(tail)))
                tail[:] = blend(tail, running[:, joint], catch * catch * (3. - 2. * catch) * free[-len(tail):])
            late = np.clip((np.arange(len(turn)) - len(turn) + len(running)) / (len(running) - 1.), 0., 1.)
            follow_shin(28., 36., free * (1. - np.clip((late - .5) / .4, 0., 1.)))  # by the end she is in the loop's own pose


def align_hinges(rig: Rig, turn: np.ndarray, at: np.ndarray) -> None:
    """Roll thigh and shin about their own length until their sideways axis is the axis the knee really bends about.

    No joint moves. The game bends the knee about that axis, so a thigh rolled by a few degrees more than its knee, as a
    capture leaves it, would send the knee inward there although it is right here.
    """
    right = np.array([0., -1., 0.])
    for side in "lr":
        hip, knee, ankle = (at[:, rig.index[f"{k}_{side}"]] for k in ("thigh", "calf", "foot"))
        line = unit(ankle - hip)
        bent = (knee - hip) - ((knee - hip) * line).sum(1, keepdims=True) * line
        size = np.linalg.norm(bent, axis=1)
        sure = np.clip((size - .8) / 2.4, 0., 1.)  # a straight knee says nothing about its axis
        sure = sure * sure * (3. - 2. * sure)
        hinge = np.cross(line, bent / np.maximum(size, 1e-6)[:, None])
        for bone, along in ((f"thigh_{side}", unit(knee - hip)), (f"calf_{side}", unit(ankle - knee))):
            j = rig.index[bone]
            now = turn[:, j] @ right
            now = unit(now - (now * along).sum(1, keepdims=True) * along)
            want = unit(hinge - (hinge * along).sum(1, keepdims=True) * along)
            angle = np.degrees(np.arctan2((np.cross(now, want) * along).sum(1), (now * want).sum(1)))
            turn[:, j] = about(along, angle * sure) @ turn[:, j]


def solve_leg(rig: Rig, side: str, turn: np.ndarray, at: np.ndarray, ankle: np.ndarray, foot: np.ndarray, toes: np.ndarray,
              free: np.ndarray, swing=(.88, .985), own=None, knock=None, planted=(.985, REACH), aim=None):
    """Two-bone IK. The knee points where the captured thigh faces. A swinging leg (free = 1) never reaches full length.

    `swing` and `planted` hold the share of the leg length where a leg begins to resist stretching and the most it reaches.
    `own` is the share of each frame's own captured knee direction, used where a move has to meet another clip exactly.
    `aim` is a level direction per frame for the knee to point in, and how far it is followed. A fast turn needs it.
    `knock` is the most a knee may fall inward of the line from hip to ankle, in degrees, as one number or one per frame. Hip,
    ankle and sole do not move."""
    hip = at[:, rig.index[f"thigh_{side}"]]
    a, b = rig.leg[side]
    thigh, calf = rig.index[f"thigh_{side}"], rig.index[f"calf_{side}"]
    way = ankle - hip
    far = np.linalg.norm(way, axis=1)
    full = a + b
    reach = (1. - free) * shorten(far, planted[0] * full, planted[1] * full) + free * shorten(far, swing[0] * full, swing[1] * full)
    line = way / far[:, None]
    ankle = hip + line * reach[:, None]
    # Where the knee points, fixed in the thigh. Averaged over every bent frame, because a straight knee is only noise.
    upper = np.einsum("fij,j->fi", turn[:, thigh], rig.offset(f"thigh_{side}", f"calf_{side}"))
    lower = np.einsum("fij,j->fi", turn[:, calf], rig.offset(f"calf_{side}", f"foot_{side}"))
    chain = unit(upper + lower)
    bent = upper - (upper * chain).sum(1, keepdims=True) * chain
    inside = np.einsum("fji,fj->i", turn[:, thigh], bent * np.linalg.norm(bent, axis=1, keepdims=True))
    front = unit(unit(inside) + [.35, 0., 0.])
    pole = turn[:, thigh] @ front
    if own is not None:
        size = np.linalg.norm(bent, axis=1, keepdims=True)
        share = np.asarray(own)[:, None] * np.clip((size - 1.5) / 2.5, 0., 1.)
        pole = unit(pole * (1. - share) + share * bent / np.maximum(size, 1e-6))
    pole = between(chain, line) @ pole[..., None]
    pole = pole[..., 0]
    if aim is not None:
        way, share = aim
        pole = unit(pole * (1. - share)[:, None] + way * share[:, None])
    pole = unit(pole - (pole * line).sum(1, keepdims=True) * line)
    if knock is not None:
        outward = np.array([0., 1. if side == "l" else -1., 0.])
        outward = unit(outward - (line * outward).sum(1, keepdims=True) * line)
        sideways = (pole * outward).sum(1)
        middle = (a * a - b * b + reach ** 2) / (2. * reach)
        high = np.sqrt(np.maximum(a * a - middle ** 2, 1e-6))
        inward = np.degrees(np.arcsin(np.clip(-sideways * high / a, -1., 1.)))
        held = np.where(inward > knock, knock + (1. - np.exp(-np.maximum(inward - knock, 0.))), inward)
        kept = np.clip(-np.sin(np.radians(held)) * a / high, -.98, .98)
        kept = np.where(inward > knock, kept, sideways)
        ahead = unit(pole - sideways[:, None] * outward)
        pole = kept[:, None] * outward + np.sqrt(1. - np.minimum(kept ** 2, 1.))[:, None] * ahead
    along = (a * a - b * b + reach ** 2) / (2. * reach)
    out = np.sqrt(np.maximum(a * a - along ** 2, 0.))
    knee = hip + line * along[:, None] + pole * out[:, None]
    for j, tip, bone in ((thigh, f"calf_{side}", knee - hip), (calf, f"foot_{side}", ankle - knee)):
        offset = rig.offset(rig.names[j], tip)
        turn[:, j] = between(np.einsum("fij,j->fi", turn[:, j], offset), bone) @ turn[:, j]
    turn[:, rig.index[f"foot_{side}"]] = foot
    turn[:, rig.index[f"ball_{side}"]] = toes
    return ankle, far - reach


def rate(values, t, eps=1e-3):
    return (values(np.array([t + eps]))[0] - values(np.array([t - eps]))[0]) / (2. * eps)


def step_over(sole: Sole, landing: Contact, stairs: dict, low, s: np.ndarray, ankle: np.ndarray, foot: np.ndarray):
    """Lead a climbing foot closely over the step edges, so that the knee need not come up higher than the step asks.

    `low` holds the room its toes keep over the line of the edges in centimetres, how steeply they may point down in degrees,
    how many centimetres the foot hangs back late in the swing and how many it passes further outside the standing leg. The path
    keeps its ends and its speed there."""
    room, steep, late, wide = low
    window = np.clip(np.minimum(s / .3, (1. - s) / .16), 0., 1.)
    window = window * window * (3. - 2. * window)
    way = np.einsum("fij,j->fi", foot, unit((sole.ball - sole.ankle) * [1., 1., 0.]))
    down = np.degrees(np.arcsin(np.clip(-way[:, 2], -1., 1.)))
    # A foot that hung steeply would show its toes turned out and its sole tipped once it is lifted. Straighten it as well.
    level = about([0., 0., 1.], landing.yaw) @ about([0., 1., 0.], shorten(down, steep - 14., steep))
    foot = blend(foot, level, .85 * window)
    ankle = ankle.copy()
    ankle[:, 0] -= late * np.sin(np.pi * s ** 4) ** 2
    ankle[:, 1] += np.sign(landing.at[1]) * wide * np.sin(np.pi * s) ** 2
    tip = ankle + np.einsum("fij,j->fi", foot, sole.toe - sole.ankle)
    edge = landing.at[0] - .5 * stairs["tread"]
    line = landing.at[2] + np.minimum(tip[:, 0] - edge, 0.) * stairs["rise"] / stairs["tread"]
    over = tip[:, 2] - line
    ankle[:, 2] -= (over - shorten(over, room, 2. * room)) * window
    return ankle, foot


def feet(rig: Rig, soles_: dict, plan: list[Contact], t: np.ndarray, ankle_guide: dict, foot_guide: dict,
         clearance: float = 1.2, profile=None, span=(-1e9, 1e9), stairs=None, low=None, fade=None, heel=(0., 0.)):
    """World ankle, foot turn and toe turn for both feet. Guides are callables giving the captured swing in the world.

    `fade` holds the share of a swing over which the foot leaves its last footprint for the captured path, and the share over
    which it comes down on the next one. Without it both take the whole swing, which lifts a long step on its way.
    `heel` keeps an arriving heel off the floor: by its first number, or by its second times the way still to go if that is less.
    Outside `span` a swinging foot stays on its guide, so a move leaves and rejoins its neighbours on their own path."""
    result = {}
    for side in "lr":
        sole = soles_[side]
        steps = sorted((c for c in plan if c.side == side), key=lambda c: c.on)
        ankle = ankle_guide[side](t)
        foot = foot_guide[side](t)
        toes = foot.copy()
        for c in steps:
            m = (t >= c.on - 1e-9) & (t <= c.off + 1e-9)
            if m.any():
                ankle[m], foot[m], toes[m], _ = c.pose(sole, t[m])
        for a, b in zip(steps, steps[1:]):
            first, last = max(a.off, span[0]), min(b.on, span[1])
            m = (t > first + 1e-9) & (t < last - 1e-9)
            if not m.any() or b.on - a.off < 1e-3:
                continue
            e = 2e-3
            def edge(contact, inside, sign):
                p0, r0, toe0, _ = contact.pose(sole, np.array([inside, inside + sign * e]))
                v = (p0[1] - p0[0]) / (sign * e)
                w = log(r0[1] @ r0[0].T) / (sign * e)
                return p0[0], v, r0[0], w, toe0[0]
            pa, va, ra, wa, ta = edge(a, a.off, -1.)
            pb, vb, rb, wb, tb = edge(b, b.on, 1.)
            guide = ankle_guide[side]
            err0, err1 = pa - guide(np.array([a.off]))[0], pb - guide(np.array([b.on]))[0]
            dv0, dv1 = va - rate(guide, a.off), vb - rate(guide, b.on)
            if first > a.off:
                err0, dv0 = 0. * err0, 0. * dv0
            if last < b.on:
                err1, dv1 = 0. * err1, 0. * dv1
            if fade is None:
                ankle[m] += hermite(t[m], first, last, err0, dv0, err1, dv1)
            else:
                ankle[m] += (hermite(t[m], first, first + fade[0] * (last - first), err0, dv0, 0. * err0, 0. * dv0)
                             + hermite(t[m], last - fade[1] * (last - first), last, 0. * err1, 0. * dv1, err1, dv1))
            # Rotation error is measured in the world and faded across the swing the same way.
            g = foot_guide[side]
            g0, g1 = g(np.array([a.off]))[0], g(np.array([b.on]))[0]
            e0, e1 = log(ra @ g0.T), log(rb @ g1.T)
            gw0 = log(g(np.array([a.off + e]))[0] @ g0.T) / e
            gw1 = log(g1 @ g(np.array([b.on - e]))[0].T) / e
            r0, r1 = .7 * (wa - gw0), .35 * (wb - gw1)
            if first > a.off:
                e0, r0 = 0. * e0, 0. * r0
            if last < b.on:
                e1, r1 = 0. * e1, 0. * r1
            foot[m] = exp(hermite(t[m], first, last, e0, r0, e1, r1)) @ foot[m]
            near = np.clip(((t[m] - a.off) / (b.on - a.off) - .7) / .3, 0., 1.) * (last == b.on)
            near = near * near * (3. - 2. * near)
            foot[m] = blend(foot[m], np.broadcast_to(rb, foot[m].shape), near)
            s = (t[m] - a.off) / (b.on - a.off)
            if low:
                ankle[m], foot[m] = step_over(sole, b, stairs, low, s, ankle[m], foot[m])
            bend0 = log(ra.T @ ta)
            relax = np.exp(-(s / .28) ** 1.6)
            toes[m] = foot[m] @ exp(relax[:, None] * bend0)
            # Keep the sandal off the floor, or off the real step edges, without a kink in its path.
            floor = profile or (lambda x: np.full(len(x), a.at[2]))
            window = np.clip(np.minimum(s / .10, (1. - s) / .26), 0., 1.)
            window = window * window * (3. - 2. * window)
            window *= np.clip((t[m] - span[0]) / .06, 0., 1.) * np.clip((span[1] - t[m]) / .06, 0., 1.)
            for _ in range(6):
                need = np.zeros(m.sum())
                for point, pivot, r, base in ((sole.heel, sole.ankle, foot[m], None), (sole.toe, sole.ball, toes[m], 1)):
                    p = ankle[m] + np.einsum("fij,j->fi", foot[m], (sole.ball if base else point) - sole.ankle)
                    if base:
                        p = p + np.einsum("fij,j->fi", r, point - pivot)
                    ahead = np.maximum(floor(p[:, 0]), floor(p[:, 0] + (2. if profile else 0.)))
                    need = np.maximum(need, (ahead + clearance * np.minimum(1., 7. * s * (1 - s)) - p[:, 2]) * window)
                if need.max() < .05:
                    break
                wide = np.maximum.reduce([np.roll(np.pad(need, 3), k)[3:-3] for k in (-2, -1, 0, 1, 2)])
                kernel = np.array([1., 4., 7., 4., 1.]) / 17.
                ankle[m, 2] += np.convolve(np.pad(np.maximum(wide, 0.), 2), kernel, "valid") * window ** .25
            if heel[0]:
                # Not smoothed: a heel that drops only over its last centimetres lands, one that glides in skims the floor.
                low_heel = ankle[m] + np.einsum("fij,j->fi", foot[m], sole.heel - sole.ankle)
                to_go = np.linalg.norm(ankle[m][:, :2] - pb[:2], axis=1)
                need = b.at[2] + np.minimum(heel[0], heel[1] * to_go) - low_heel[:, 2]
                late = np.clip((s - .5) / .2, 0., 1.)
                ankle[m, 2] += .5 * (need + np.sqrt(need ** 2 + .15)) * late * late * (3. - 2. * late) * np.clip(to_go / 4., 0., 1.)
            if stairs:
                # A stair strike lands on a bent sandal. Ease into that bend with the foot, after checking
                # clearance with the longer, unbent toes, so her ankle and knee keep their paths.
                toes[m] = toes[m] @ exp(near[:, None] * log(rb.T @ tb))
        result[side] = (ankle, foot, toes)
    return result


def settle(rig: Rig, turn: np.ndarray, pelvis: np.ndarray, targets: dict, planted: dict, dt: float, periodic: bool, straight: float = .988,
           spread: float = .055):
    """Lower the hips, smoothly and only where a planted leg would otherwise lock straight."""
    drop = np.zeros(len(pelvis))
    for _ in range(12):
        at = rig.forward(turn, pelvis - drop[:, None] * [0., 0., 1.])
        need = np.zeros(len(pelvis))
        for side, on in planted.items():
            hip = at[:, rig.index[f"thigh_{side}"]]
            way = hip - targets[side][0]
            limit = straight * sum(rig.leg[side])
            flat = np.linalg.norm(way[:, :2], axis=1)
            tall = np.sqrt(np.maximum(limit ** 2 - flat ** 2, 1.))
            need = np.maximum(need, np.where(on, way[:, 2] - tall, 0.))
        if need.max() < .02:
            break
        width = max(int(round(spread / dt)), 1)
        kernel = np.exp(-.5 * (np.arange(-3 * width, 3 * width + 1) / width) ** 2)
        kernel /= kernel.sum()
        pad = np.pad(np.maximum(need, 0.), 3 * width, mode="wrap" if periodic else "edge")
        drop += 1.25 * np.convolve(pad, kernel, "valid")
    return pelvis - drop[:, None] * [0., 0., 1.], drop
