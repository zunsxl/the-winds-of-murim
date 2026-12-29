"""Idle, starts, stops, pivots, turns on the spot and the jump.

A move is laid out on a timeline that runs past both ends into the clip it joins, then cropped. A stop therefore begins on
the very pose of the running loop and ends on the first pose of the idle.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.interpolate import CubicHermiteSpline, PchipInterpolator

import arms
import body
import engine
from engine import Contact, Track, close
from loops import FPS, Finished
from retarget import Take, spread
from rig import FLIP, Rig, about, blend, exp, log

# Arms at rest, in the order of arms.row. The left hand hangs a little further forward and more open.
# The palms turn partly back, so the fingers curl behind the hand and not into the thigh.
AT_REST = {"l": (10., 9.8, 27., 12., 24., 0., -2.), "r": (8., 14.6, 29., 16., 38., 2., -2.5)}
PAD = 24  # frames kept on each side while building
RUN_STRAIGHT, RUN_SWING = .985, (.88, .985)   # how far a leg reaches in the running loops, see Gait.straight and Gait.soft


def keys(*points, clock=False):
    """Smooth curve through (time, value) keys, held flat outside them. Values may be vectors.

    One that begins or ends at nothing does so at rest, or it would set in with a jerk. A clock keeps its pace there."""
    t = np.array([p[0] for p in points], float)
    v = np.array([p[1] for p in points], float)
    if len(t) == 1:
        return lambda x: np.broadcast_to(v[0], (len(np.atleast_1d(x)), *v.shape[1:])).copy()
    slope = PchipInterpolator(t, v, axis=0).derivative()(t)
    for end in (0, -1):
        if not clock and not np.any(v[end]):
            slope[end] = 0.
    f = CubicHermiteSpline(t, v, slope, axis=0)
    return lambda x: f(np.clip(x, t[0], t[-1]))


def ease(t, a, b):
    s = np.clip((np.asarray(t, float) - a) / (b - a), 0., 1.)
    return s * s * s * (s * (6. * s - 15.) + 10.)


def run_on(t, now, start, stop, end, back):
    """A turn that keeps its speed at `start`, slows down evenly to reach `end` degrees at `stop` and is back in its old course
    at `back`."""
    pace = np.gradient(now, t)
    first, speed = np.interp(start, t, now), np.interp(start, t, pace)
    u = np.clip((t - start) / (stop - start), 0., 1.)
    slows = end - (end - first) * (1. - u) ** max(speed * (stop - start) / (end - first), 1.5)
    home = CubicHermiteSpline([stop, back], [end, np.interp(back, t, now)], [0., np.interp(back, t, pace)])
    return np.where((t < start) | (t > back), now, np.where(t < stop, slows, home(np.clip(t, stop, back))))


def ramp(points):
    """Distance travelled under a speed that changes in straight lines between (time, speed) keys."""
    t, v = np.array(points, float).T
    x = np.concatenate([[0.], np.cumsum(np.diff(t) * (v[1:] + v[:-1]) / 2.)])
    def path(at):
        at = np.asarray(at, float)
        i = np.clip(np.searchsorted(t, at, side="right") - 1, 0, len(t) - 2)
        d = at - t[i]
        slope = (v[i + 1] - v[i]) / (t[i + 1] - t[i])
        inside = x[i] + v[i] * d + .5 * slope * d * d
        inside = np.where(at < t[0], v[0] * (at - t[0]), inside)
        return np.where(at > t[-1], x[-1] + v[-1] * (at - t[-1]), inside)
    return path


def mirror(rig: Rig, take: Take) -> Take:
    other = {"l": "r", "r": "l"}
    side = lambda d, f: {s: f(d[other[s]]) for s in "lr"}
    return Take(take.fps, rig.mirrored(take.turn), take.pelvis @ FLIP, side(take.ankle, lambda k: k @ FLIP),
                side(take.pitch, lambda k: k), side(take.ball, lambda k: k @ FLIP), take.scale)


def planted_frames(plan: list[Contact], side: str, t: np.ndarray) -> np.ndarray:
    """Mark each frame covered by a contact of this foot, including both endpoints."""
    planted = np.zeros(t.shape, dtype=bool)
    for contact in plan:
        if contact.side == side:
            planted |= (t >= contact.on - 1e-6) & (t <= contact.off + 1e-6)
    return planted


class Maker:
    def __init__(self, rig: Rig, soles, takes, loops: dict[str, Finished]):
        self.rig, self.soles, self.takes, self.done = rig, soles, takes, loops
        self.tracks = {}
        self.made = []

    def add(self, clip: Finished) -> None:
        self.done[clip.name] = clip
        self.made.append(clip)

    def at_idle(self, start: float):
        """Idle, reaching its first pose at `start`."""
        return self.loop("Idle", start, 0.)

    def held(self, name: str, phase):
        """The arms of a finished clip, with its share of the clip as a function of time."""
        return lambda t: self.done[name].carry(phase(np.asarray(t, float)))

    # Layers: functions of time giving a turn and a pelvis offset from the root, in the direction she faces.
    def loop(self, name: str, start: float = 0., phase: float = 0.):
        """A finished loop at `phase` when the time is `start`. The phase holds its pace on both sides."""
        clip = self.done[name]
        if name not in self.tracks:
            grid = np.linspace(0., 1., len(clip.turn))
            turn, pelvis = clip.turn.copy(), clip.pelvis.copy()
            turn[-1], pelvis[-1] = turn[0], pelvis[0]
            self.tracks[name] = Track(grid, turn, pelvis, periodic=True)
        seconds = (len(clip.turn) - 1) / FPS
        return lambda t: self.tracks[name]((phase + (np.asarray(t) - start) / seconds) % 1.)

    def capture(self, name: str, times, flip=False, out=None, elbow=14., curls=None, bend=None, head=.4, wrist=.5, height=.45, level=True):
        """A captured passage. `times` pairs clip seconds with captured frames. Heading and travel are taken out."""
        take = self.takes(name)
        if flip:
            take = mirror(self.rig, take)
        turn = take.turn.copy()
        fore = turn[:, 1] @ np.array([1., 0., 0.])
        yaw = np.unwrap(np.arctan2(fore[:, 1], fore[:, 0]))
        smooth = np.convolve(np.pad(yaw, 6, mode="edge"), np.ones(13) / 13., "valid")
        turn = about((0., 0., 1.), -np.degrees(smooth))[:, None] @ turn
        body.calm_trunk(self.rig, turn)
        if level:
            body.steady_head(self.rig, turn, np.eye(3), head)
        body.arms(self.rig, turn, out or {"l": 6., "r": 7.}, elbow, bend)
        body.soften_wrists(self.rig, turn, wrist)
        body.hands(self.rig, turn, curls or body.RELAXED)
        clock = np.arange(len(turn)) / take.fps
        z = np.zeros((len(turn), 3))
        z[:, 2] = 84.5 + (take.pelvis[:, 2] - 84.5) * height  # she is lighter on her feet than the performer
        track = Track(clock, turn, z)
        remap = keys(*((a, b / take.fps) for a, b in times), clock=True)
        # Carry on at the end speeds, so a layer never freezes while it fades.
        t0, t1 = times[0][0], times[-1][0]
        first = (times[1][1] - times[0][1]) / (times[1][0] - t0) / take.fps
        last = (times[-1][1] - times[-2][1]) / (t1 - times[-2][0]) / take.fps
        def layer(t):
            t = np.asarray(t, float)
            u = remap(t) + np.minimum(t - t0, 0.) * first + np.maximum(t - t1, 0.) * last
            r, p = track(np.clip(u, clock[0], clock[-1]))
            return r, p
        return layer

    def footfalls(self, name: str, path, start: float, phase: float = 0., cycles=(-2, -1, 0, 1), yaw=0.):
        """World contacts of a finished loop that is at `phase` when the time is `start`."""
        clip = self.done[name]
        seconds = (len(clip.turn) - 1) / FPS
        zero = start - phase * seconds
        sign = -1. if abs(abs(yaw) - 180.) < 1. else 1.
        out = []
        for c in clip.contacts:
            if c.on < -1e-6:
                continue  # the same step of the next stride is listed too
            for k in cycles:
                on = zero + c.on + k * seconds
                # Where the origin would be had it always kept this speed through `start`.
                origin = float(path(np.array([start]))[0]) + sign * clip.speed * (zero + k * seconds - start)
                out.append(Contact(c.side, on, on + c.off - c.on, (origin + sign * c.at[0], sign * c.at[1], 0.), c.yaw + yaw, c.pitch))
        return out

    def stand(self, side: str, at=(0., 0.), yaw: float = 0.):
        """Idle foot placement around a point, turned by `yaw`."""
        c = next(k for k in self.done["Idle"].contacts if k.side == side)
        p = about((0., 0., 1.), yaw) @ np.array(c.at)
        return (p[0] + at[0], p[1] + at[1], 0.), c.yaw + yaw

    @staticmethod
    def towards(heading, share):
        """A level direction for a heading in degrees, and how far to follow it."""
        return about((0., 0., 1.), heading) @ np.array([1., 0., 0.]), share

    def follow_through(self, turn, t, heading, runs) -> None:
        """Bring chest and then head on to their own way round. `runs` holds the side and the arguments of `run_on` for both,
        or None for one that keeps its course. The head arrives the way she will go and stays there."""
        s, chest, head = runs
        for top, bones, shares, way in (("spine_05", body.SPINE, (.2,) * 5, chest), ("head", ("neck_01", "neck_02", "head"), (.3, .3, .4), head)):
            if way is None:
                continue
            j = self.rig.index[top]
            now = s * (heading + np.degrees(np.arctan2(turn[:, j, 1, 0], turn[:, j, 0, 0])))
            more = s * (run_on(t, now, *way) - now)
            for bone, share in zip(bones, shares):
                body.rotate(self.rig, turn, bone, about((0., 0., 1.), share * more))

    def hold_trunk(self, turn, t, end, tilt, roll, tipping, lead) -> None:
        """Lean the trunk, tip it to a side, calm its captured tipping and turn the chest ahead of the hips."""
        rig = self.rig
        if tilt is not None:
            k = tilt(t)
            body.tilt(rig, turn, k[:, 0], k[:, 1], k[:, 2])
        if roll is not None:
            body.tilt(rig, turn, 0. * t, roll(t), .8 * roll(t), axis=(1., 0., 0.))
        if tipping != 1.:
            calm = (tipping - 1.) * ease(np.minimum(t, end - t), 0., .13)
            body.tilt(rig, turn, 0., calm * body.side_lean(rig, turn), calm * body.side_lean(rig, turn), axis=(1., 0., 0.))
        if lead is not None:
            k = lead(t)
            for bone in body.SPINE:
                body.rotate(rig, turn, bone, about((0., 0., 1.), k / len(body.SPINE)))
            for bone in ("neck_01", "neck_02", "head"):
                body.rotate(rig, turn, bone, about((0., 0., 1.), k * .22))

    def build(self, name, frames, path, layers, plan, yaw=None, lead=None, shift=None, tilt=None, lift=2., straight=.985,
              loop=False, note="", swing=(.955, .99), dip=.05, roll=None, tall=None, carry=None, knock=None, tidy=None, tipping=1., enter=0., aim=None, runs=None, game=None) -> Finished:
        """`layers` is [(layer, weight function of time)], blended in order. `lead` turns the chest ahead of the hips.

        `carry` sets the arms as a function of time. Without it they come from the layers.
        `aim` gives the heading of a knee in degrees and how far to follow it, as a function of side and time.
        `runs` lets chest and head run on after the hips and come back, see `run_on`. The game turns her hips as `game` says,
        where that is not `yaw`, and chest and head go by what the player sees.
        `enter` is when the move leaves the clip it begins in. Until then she keeps that clip's own pose.
        `tipping` is the share of the captured side lean of the ribs that stays between the two ends."""
        rig = self.rig
        t = np.arange(-PAD, frames + PAD + 1) / FPS
        turn, rel = layers[0][0](t)
        turn, rel = turn.copy(), rel.copy()
        for layer, weight in layers[1:]:
            w = np.broadcast_to(np.asarray(weight(t), float), t.shape)
            r, p = layer(t)
            turn = blend(turn, r, np.repeat(w[:, None], turn.shape[1], 1))
            rel += (p - rel) * w[:, None]
        if tall is not None:
            rel[:, 2] = tall(t)
        self.hold_trunk(turn, t, frames / FPS, tilt, roll, tipping, lead)
        heading = np.zeros(len(t)) if yaw is None else yaw(t)
        if runs is not None:
            self.follow_through(turn, t, heading if game is None else game(t), runs)
        if carry is not None:
            arms.pose(rig, turn, carry(t))
        spin = about((0., 0., 1.), heading)
        moving = body.tree(rig, "pelvis")
        turn[:, moving] = spin[:, None] @ turn[:, moving]
        root = np.stack([path(t), 0. * t, 0. * t], 1)
        pelvis = root + np.einsum("fij,fj->fi", spin, rel)
        if shift is not None:
            pelvis = pelvis + shift(t)
        at = rig.forward(turn, pelvis)
        guide, facing = {}, {}
        for s in "lr":
            track = Track(t, turn[:, [rig.index[f"foot_{s}"]]], at[:, rig.index[f"foot_{s}"]])
            guide[s] = lambda x, k=track: k(np.asarray(x, float))[1]
            facing[s] = lambda x, k=track: k(np.asarray(x, float))[0][:, 0]
        if plan:
            planted = {s: planted_frames(plan, s, t) for s in "lr"}
            target = engine.feet(rig, self.soles, plan, t, guide, facing, lift, None, (enter, frames / FPS))
            toe = {s: turn[:, rig.index[f"ball_{s}"]].copy() for s in "lr"}
            # Within a few frames of either end the leg keeps the neighbour's own reach and toe bend.
            inside = np.clip(np.minimum(t - enter, frames / FPS - t) / .07, 0., 1.)
            own = lambda mine, run: run + (mine - run) * inside
            straight, swing = own(straight, RUN_STRAIGHT), tuple(own(k, run) for k, run in zip(swing, RUN_SWING))
            pelvis, _ = engine.settle(rig, turn, pelvis, target, planted, 1. / FPS, False, straight, dip)
            at = rig.forward(turn, pelvis)
            for s in "lr":
                ankle, foot, toes = target[s]
                toes = np.where(planted[s][:, None, None], toes, blend(toe[s], toes, inside))
                engine.solve_leg(rig, s, turn, at, ankle, foot, toes, engine.airborne(plan, s, t) * inside, swing,
                                 1. - ease(np.minimum(t - enter, frames / FPS - t), 0., .13),
                                 knock if tidy is None else engine.swing_knock(engine.airborne(plan, s, t), tidy, knock or 30.),
                                 aim=None if aim is None else self.towards(*aim(s, t)))
        for s in "lr":
            spread(rig, turn, s)
        cut = slice(PAD, PAD + frames + 1)
        turn, pelvis, root = turn[cut].copy(), pelvis[cut] - root[cut], root[cut]
        if loop:
            turn[-1], pelvis[-1] = turn[0], pelvis[0]
        end = frames / FPS
        seen = [c for c in plan if c.off > 1e-6 and c.on < end - 1e-6]
        return Finished(name, turn, pelvis, loop, root, seen, note=note,
                        carry=(lambda share: carry(np.asarray(share, float) * end)) if carry is not None else None)

    def idle(self, take="Male2_A2_Sway", start=1.0, seconds=8., harmonics=14, keep=.16) -> Finished:
        rig = self.rig
        source = self.takes(take)
        clock = np.arange(len(source.turn)) / source.fps
        n = int(seconds * FPS)
        u = start + np.arange(n + 1) / FPS
        turn, pelvis = Track(clock, source.turn, source.pelvis)(u)
        mean = Track(u, turn).mean
        flat = close(log(np.swapaxes(mean, -1, -2) @ turn).reshape(n + 1, -1), harmonics, n)
        # The performer was asked to sway. Keep his balance corrections and a sixth of their size.
        turn = mean @ exp(keep * flat.reshape(n, -1, 3))
        sway = close(pelvis - pelvis.mean(0), harmonics, n)
        phase = np.arange(n) / n
        body.steady_head(rig, turn, np.eye(3), .5)
        # Two breaths of different depth. The ribs open, the shoulders ride up a little and the arms follow.
        breath = (.5 - .5 * np.cos(4. * np.pi * phase - .5 * np.sin(4. * np.pi * phase))) * (1. + .22 * np.cos(2. * np.pi * phase))
        body.tilt(rig, turn, 1. + 0. * phase, 3.6 - 1.6 * breath, 2.2 - .9 * breath)
        def carry(time):
            """Hanging, the two sides not quite alike, riding on the breath and swaying a little in their own time."""
            p = np.asarray(time, float) / seconds
            lung = (.5 - .5 * np.cos(4. * np.pi * p - .5 * np.sin(4. * np.pi * p))) * (1. + .22 * np.cos(2. * np.pi * p))
            wave = lambda k, shift: np.sin(2. * np.pi * (k * p + shift))
            left, right = AT_REST["l"], AT_REST["r"]
            return np.stack([
                arms.row(left[0] + .7 * wave(1, .1), left[1] + .35 * lung, left[2] + .8 * wave(2, .3), left[3], left[4], left[5],
                         left[6] + 1.2 * lung, arms.REST["l"]),
                arms.row(right[0] + .6 * wave(2, .55), right[1] + .35 * lung, right[2] + .9 * wave(1, .7), right[3], right[4], right[5],
                         right[6] + 1.2 * lung, arms.REST["r"])], 1)
        plan = [Contact("l", -9., 99., (12., 11.5, 0.), 5., ((0., 0.), (1., 0.))),
                Contact("r", -9., 99., (4.5, -12.5, 0.), -9., ((0., 0.), (1., 0.)))]
        place = np.array([.6, .3, 85.9]) + sway * [.3, .22, .2] + breath[:, None] * [0., 0., .25]
        wrap = lambda k: np.concatenate([k, k[:1]])
        grid = np.arange(n + 1) / FPS
        track = Track(grid, wrap(turn), wrap(place), periodic=True)
        return self.build("Idle", n, lambda x: 0. * np.asarray(x), [(lambda x: track(np.asarray(x) % seconds), None)], plan, loop=True,
                          straight=.985, carry=carry, note=f"{take} {start:.1f} to {start + seconds:.1f} s")


def leave(off: float, lead: float, peak: float) -> tuple:
    """Roll of a foot that has stood since long before the clip and lifts at `off`, rising for `lead` seconds."""
    return ((0., 0.), ((off - lead + 9.) / (off + 9.), 0.), (1., peak))


def under_hip(m: Maker, side: str, stop: float):
    """A running stop closes on a narrower line than the relaxed stance.
    Keep each contact close enough to Idle for the standing solver to leave it planted."""
    (x, y, _), yaw = m.stand(side, (stop, 0.))
    return (x, y - np.sign(y) * 5.5, 0.), yaw


def beside(m: Maker, side: str, stop: float, near: float = .6):
    """Where the last foot of a stop closes: drawn in from its stand in Idle towards the line of the other foot. The game leaves a
    foot at rest that is less than 13 cm out of place, so she ends with her feet side by side."""
    (x, y, _), yaw = under_hip(m, side, stop)
    (ahead, _, _), _ = under_hip(m, "r" if side == "l" else "l", stop)
    return (x + near * (ahead - x), y, 0.), yaw


STILL = lambda x: 0. * np.asarray(x, float)
FLAT = ((0., 0.), (1., 0.))


def settle_arms(m: Maker, name: str, phase: float, clock: tuple, a: float, b: float, end: float, steps: tuple):
    """The swing of a running loop, kept in time with the last steps, dying down into the arms at rest.

    `steps` is when the last step begins, is at its height, comes down and is over: the hands keep clear of the lifting thigh."""
    pace = keys(*clock, clock=True)
    seconds = (len(m.done[name].turn) - 1) / FPS
    share = lambda t: phase + np.where(t < 0., t / seconds, pace(t))
    room = keys((steps[0], 0.), (steps[1], 1.), (steps[2], 1.), (steps[3], 0.))
    return lambda t: arms.make_room(arms.mix(m.held(name, share)(t), (m.held("Idle", lambda x: (x - end) / 8.)(t), ease(t, a, b))), room(t))


def braced(foremost: str, t: np.ndarray) -> np.ndarray:
    """Arms as she brakes with her ribs back: open and low beside the hips, the named one a little ahead. They
    swing on past her weight and come to rest after it."""
    n = np.ones(len(t))
    sway = keys((0., 0.), (.20, 1.), (.42, -.4), (.65, .1), (.85, 0.))(t)
    ahead, behind = (-3., 16., 43., 1., 14., 7., -3., 1.), (-20., 16., 40., 1., 14., 5., -3., -1.)
    out = []
    for key in "lr":
        side = ahead if key == foremost else behind
        side = (side[0], side[1] + (2.5 if key == "r" else 0.), *side[2:])  # room for the armlet
        swing = sway if key == foremost else -sway
        out.append(arms.row(side[0] + 4. * swing, side[1] + 2. * sway, side[2] + 4. * swing, *(k * n for k in side[3:-1]), arms.EASY[key], side[-1] * n))
    return np.stack(out, 1)


def slowing(t: np.ndarray, still: float = .2) -> np.ndarray:
    """Seconds of the running swing that are left in the arms: they keep their pace at 0 and have lost it at `still`."""
    t = np.asarray(t, float)
    u = np.clip(t, 0., still)
    return np.where(t < 0., t, u - .5 * u * u / still)


def balanced(s: float, t: np.ndarray, reach: float = 1., draw: float = 1.) -> np.ndarray:
    """Arms for a reversal: the outside arm opens away from her side and swings round with the turn, the inside elbow draws back
    all the while, so neither rests over the planted foot. s is 1 when she turns to her right, with the left arm on the outside. `reach` and
    `draw` are the shares of the two swings: at a sprint she may turn back beside a wall, and the elbow that draws back comes near it."""
    t = np.asarray(t, float)
    still = 0. * t
    outside = [keys((.04, -6.), (.20, 6.), (.36, 24.), (.46, 26.))(t), keys((.04, 25.), (.18, 31.), (.40, 22.))(t),
               keys((.06, 36.), (.20, 34.), (.40, 56.))(t), keys((.10, -8.), (.38, 6.))(t), 14. + still, 6. + still, -3. + still,
               keys((.10, -1.), (.38, 5.))(t)]
    inside = [keys((.04, -14.), (.21, -18.), (.38, -32.), (.48, -33.))(t), keys((.04, 16.), (.30, 18.), (.44, 26.))(t),
              keys((.06, 36.), (.22, 34.), (.40, 52.))(t), -7. + still, 14. + still, keys((.10, 0.), (.38, 9.))(t), -3. + still,
              keys((.10, 0.), (.38, -5.))(t)]
    for side, share, rest in ((outside, reach, (4., 27., 42., -6.)), (inside, draw, (-25., 14., 58., -7.))):
        side[:4] = [calm + share * (lively - calm) for calm, lively in zip(rest, side)]
    left, right = (outside, inside) if s > 0. else (inside, outside)
    right = [right[0], right[1] + 3.2, *right[2:]]  # room for the armlet
    return np.stack([arms.row(*side[:-1], arms.EASY[key], side[-1]) for side, key in ((left, "l"), (right, "r"))], 1)


def trailing(m: Maker, s: float, end: float):
    """Arms at rest that hang back a moment as she turns on the spot. s is 1 for a turn to her left."""
    lag = keys((0., 0.), (.45 * end, 1.), (.75 * end, -.25), (end, 0.))
    free = keys((0., 0.), (.3 * end, 1.), (.7 * end, 1.), (end, 0.))
    def carry(t):
        out = arms.mix(m.held("Idle", lambda x: x / 8.)(t), (m.held("Idle", lambda x: (x - end) / 8.)(t), ease(t, 0., end)))
        out[:, 0, arms.FORE] += 6. * s * lag(t)
        out[:, 1, arms.FORE] -= 6. * s * lag(t)
        out[:, :, arms.ELBOW] += 4. * np.abs(lag(t))[:, None]
        out[:, :, arms.INWARD] -= 12. * free(t)[:, None]  # the thighs come up as she steps round
        return out
    return carry


class Soothed:
    """The arms averaged over some frames either way, until the loop takes over. Keeping them clear of her body sets in at once otherwise."""
    def __init__(self, carry, until: float, frames: int = 4):
        self.carry, self.until, self.frames = carry, until, frames

    def __call__(self, t):
        led = self.carry
        n = self.frames
        soft = sum(math.comb(2 * n, k) / 4. ** n * led(t + (k - n) / FPS) for k in range(2 * n + 1))
        return soft + (led(t) - soft) * (1. - ease(t, 0., .03) * (1. - ease(t, self.until - .12, self.until)))[:, None, None]


def standing(m: Maker) -> None:
    """A weight shift that starts and ends on the first pose of Idle."""
    # One weight shift: on to the left leg, a small lift of the right heel, back to the middle.
    l, lyaw = m.stand("l")
    r, ryaw = m.stand("r")
    m.add(m.build("IdleShift", 210, STILL, [(m.at_idle(0.), None), (m.at_idle(3.5), lambda t: ease(t, .3, 3.2))],
                [Contact("l", -9., 99., l, lyaw, FLAT),
                 Contact("r", -9., 91., r, ryaw, ((0., 0.), (.1, 0.), (.107, 13.), (.117, 13.), (.1235, 0.), (1., 0.)))],
                shift=keys((0., (0., 0., 0.)), (.25, (0., -.8, -.2)), (1.15, (1.6, 5.4, -.9)), (1.9, (1.4, 5.0, -.8)),
                           (2.7, (-.2, -.7, -.3)), (3.5, (0., 0., 0.))),
                tilt=keys((0., (0., 0., 0.)), (1.2, (0., -1.5, 0.)), (2., (0., -1., 1.5)), (3.5, (0., 0., 0.))),
                roll=keys((0., 0.), (1.2, 2.2), (2., 1.8), (2.8, -.4), (3.5, 0.)),
                lead=keys((0., 0.), (.9, 5.), (1.9, 6.), (3., 0.), (3.5, 0.)),
                carry=lambda t: arms.mix(m.held("Idle", lambda x: x / 8.)(t), (m.held("Idle", lambda x: (x - 3.5) / 8.)(t), ease(t, .3, 3.2))),
                note="keyed over Idle"))


def jog_stops(m: Maker) -> None:
    """The named foot has just struck. The other one lands ahead and takes the rest of the speed."""
    for side, phase in (("L", 0.), ("R", .5)):
        a, b = ("l", "r") if side == "L" else ("r", "l")
        flip = side == "L"      # the capture brakes on the right foot
        path = ramp([(0., 380.), (.20, 0.), (3., 0.)])
        stop = float(path(np.array([1.]))[0])
        before = [c for c in m.footfalls("Jog", path, 0., phase) if c.on < 1e-4]
        brake = max((c for c in before if c.side == a), key=lambda c: c.on)
        before.remove(brake)
        home, turned = beside(m, a, stop)
        other, other_yaw = under_hip(m, b, stop)
        move = [Contact(a, 0., .42, brake.at, brake.yaw, ((0., -4.), (.12, 0.), (.4, 0.), (.75, 9.), (1., 28.))),
                Contact(a, .58, 99., home, turned, ((0., -4.), (.001, 0.), (1., 0.))),
                Contact(b, .235, 99., other, other_yaw, ((0., -5.), (.0007, 0.), (1., 0.)))]
        dying = settle_arms(m, "Jog", phase, ((0., 0.), (.06, .10), (.235, .42), (.5, .68), (1.1, .93)), .12, .70, 1.1, (.22, .38, .53, .70))
        braces = keys((0., 0.), (.24, .6), (.39, .52), (.74, 0.))
        m.add(m.build(f"JogStop{side}", 66, path,
                    [(m.loop("Jog", 0., phase), None),
                     (m.capture("Male2_C2_RunToStand", ((0., 31.), (.2, 36.5), (.55, 46.), (1.1, 62.)), flip), lambda t: ease(t, .02, .26)),
                     (m.at_idle(1.1), lambda t: ease(t, .45, 1.05))],
                    [c for c in before if c.off < .3] + move,
                    shift=keys((0., (0., 0., 0.)), (.17, (-1., 0., -1.2)), (.32, (2., 0., -1.)), (.6, (.4, 0., -.2)), (1.1, (0., 0., 0.))),
                    carry=lambda t, a=a, dying=dying: arms.mix(dying(t), (braced(a, t), braces(t))),
                    tilt=keys((0., (0., 0., 0.)), (.12, (-2., -6., -5.)), (.32, (2., 7., 5.)), (.6, (.5, 2., 1.)), (1.1, (0., 0., 0.))),
                    note="Male2_C2_RunToStand" + (" mirrored" if flip else "")))


# A stop with the braking foot still in the air: frames, and the seconds at which she begins to brake, lands and closes.
AIR_STOP, BRAKES, LANDS, CLOSES = 54, .10, .18, .44


def jog_air_stops(m: Maker) -> None:
    """The named foot is on its way forward. It comes down where she will stand and takes the speed alone, the other foot
    closes beside it and the weight settles between the two. The first tenth of a second is the jog itself, so that the game
    can come in at the pose she is in."""
    end = AIR_STOP / FPS
    at = lambda s: BRAKES + s
    for side, phase in (("L", 2 / 3), ("R", 1 / 6)):
        a, b = ("l", "r") if side == "L" else ("r", "l")
        flip, s = side == "L", 1. if side == "L" else -1.      # the capture brakes on the right foot
        path = ramp([(0., 380.), (BRAKES, 380.), (at(.20), 0.), (3., 0.)])
        stop = float(path(np.array([1.]))[0])
        before = [c for c in m.footfalls("Jog", path, 0., phase) if c.on < 1e-4]
        home, turned = under_hip(m, a, stop)
        other, other_yaw = beside(m, b, stop)
        plan = before + [Contact(a, LANDS, 99., home, turned, ((0., -3.), (.0005, 0.), (1., 0.))),
                         Contact(b, CLOSES, 99., other, other_yaw, ((0., 9.), (.0009, 0.), (1., 0.)))]
        dying = settle_arms(m, "Jog", phase, ((0., 0.), (BRAKES, 1 / 6), (LANDS, .3), (CLOSES, .65), (end, .95)), at(.10), at(.60), end,
                            (at(.12), at(.24), at(.38), at(.54)))
        braces = keys((BRAKES, 0.), (at(.22), .6), (at(.34), .45), (at(.62), 0.))
        taken = ((BRAKES, 28.5), (LANDS, 31.), (at(.3), 37.), (at(.55), 46.), (end, 57.))
        m.add(m.build(f"JogStopAir{side}", AIR_STOP, path,
                    [(m.loop("Jog", 0., phase), None),
                     (m.capture("Male2_C2_RunToStand", taken, flip), lambda t: ease(t, .08, at(.24))),
                     (m.at_idle(end), lambda t: ease(t, at(.32), at(.76)))], plan,
                    shift=keys((BRAKES, (0., 0., 0.)), (LANDS, (-2., 0., -.5)), (at(.21), (-7.5, 2.5 * s, .4)),
                               (at(.36), (-3., 1.6 * s, .3)), (at(.55), (.5, -.4 * s, 0.)), (end, (0., 0., 0.))),
                    carry=lambda t, b=b, dying=dying: arms.mix(dying(t), (braced(b, t - BRAKES), braces(t))),
                    tilt=keys((BRAKES, (0., 0., 0.)), (at(.12), (3., -6., -6.)), (at(.30), (8., 8., 5.)), (at(.52), (3.5, 2.5, 1.5)),
                              (end, (0., 0., 0.))),
                    enter=BRAKES, note="Male2_C2_RunToStand" + (" mirrored" if flip else "") + f", Jog from phase {phase} for 0.1 s"))


# The ribs stay back against the speed while the second step takes it. Hips, chest and head: the hips do not take part.
BRAKE = np.array([0., -1., -.85])


def sprint_stops(m: Maker) -> None:
    """As the jog stops, with one more step to absorb the speed. The second foot reaches ahead of where it stands in Idle and
    brakes there with her hips behind it. It stays there: the game leaves a foot at rest that is less than 13 cm out of place."""
    for side, phase in (("L", 0.), ("R", .5)):
        a, b = ("l", "r") if side == "L" else ("r", "l")
        flip = side == "L"      # the capture brakes on the right foot
        path = ramp([(0., 590.), (.25, 0.), (3., 0.)])
        stop = float(path(np.array([1.]))[0])
        before = [c for c in m.footfalls("Sprint", path, 0., phase) if c.on < 1e-4]
        brake = max((c for c in before if c.side == a), key=lambda c: c.on)
        before.remove(brake)
        home, turned = under_hip(m, a, stop)
        other, other_yaw = under_hip(m, b, stop)
        dying = settle_arms(m, "Sprint", phase, ((0., 0.), (.05, .09), (.19, .37), (.42, .80), (.79, 1.1), (1.25, 1.15)), .06, .63, 1.25, (.18, .32, .41, .65))
        braces = keys((0., 0.), (.23, 1.), (.36, .75), (.65, 0.))
        move = [Contact(a, 0., .185, brake.at, brake.yaw, ((0., -1.), (.15, 0.), (.45, 4.), (1., 48.))),
                Contact(b, .16, 99., (other[0] + (1.5 if b == "l" else 6.5), other[1], 0.), other_yaw, ((0., -14.), (.0007, 0.), (1., 0.))),
                Contact(a, .40, 99., (other[0] + (-1.5 if b == "l" else 5.), home[1], 0.), turned, ((0., 8.), (.0009, 0.), (1., 0.)))]
        m.add(m.build(f"SprintStop{side}", 75, path,
                    [(m.loop("Sprint", 0., phase), None),
                     (m.capture("Male2_C2_RunToStand", ((0., 24.), (.15, 31.), (.3, 37.), (.65, 48.), (1.25, 63.)), not flip), lambda t: ease(t, .02, .24)),
                     (m.at_idle(1.25), lambda t: ease(t, .32, 1.))],
                    [c for c in before if c.off < .1] + move,
                    shift=keys((0., (0., 0., 0.)), (.10, (-1.2, 0., -.3)), (.18, (-5.5, 0., 0.)), (.25, (-9.5, 0., -.6)), (.38, (-3., 0., .1)), (.52, (2., 0., .5)), (.80, (2., 0., .2)), (1.25, (0., 0., 0.))),
                    tilt=lambda t: keys((0., (0., 0., 0.)), (.16, (-1., -2., -1.5)), (.36, (2., 7., 5.)), (.7, (0., 1.5, .5)), (1.25, (0., 0., 0.)))(t)
                    + BRAKE * keys((.14, 0.), (.27, 1.2), (.42, 1.), (.60, .4), (.78, 0.))(t)[:, None],
                    carry=lambda t, a=a, dying=dying: arms.mix(dying(t), (braced(a, t), braces(t))),
                    swing=(.87, .975), note="Male2_C2_RunToStand" + ("" if flip else " mirrored")))


def first_push(out: np.ndarray, t: np.ndarray, back: float) -> np.ndarray:
    """The rear elbow drives back and the left hand swings forward with the very first push, before the running swing takes over."""
    drive = keys((0., 0.), (.09, 1.), (.13, .95), (.27, 0.))(t)
    past = keys((0., 0.), (.04, 1.), (.09, .8), (.20, 0.))(t)      # the hand goes round her hip
    out[:, 1, arms.OUT] += 6. * past
    out[:, 1, arms.INWARD] -= 9. * past
    out[:, 1, arms.FORE] -= back * drive
    out[:, 0, arms.FORE] += 15. * drive
    # She sets off from the shoulders. Keep the elbows loose through the first landing, then let them fold.
    loose = keys((0., 0.), (.07, 1.), (.18, 1.), (.28, 0.))(t)
    out[..., arms.ELBOW] += loose[:, None] * (np.array([24., 26.]) - out[..., arms.ELBOW])
    return out


def jog_start(m: Maker) -> Finished:
    """The right foot takes a short step under her. The next left strike is the first key of Jog."""
    frames = 22
    first, end = 10 / FPS, frames / FPS
    stride = (len(m.done["Jog"].turn) - 1) / FPS
    path = ramp([(0., 0.), (.25, 380.), (3., 380.)])
    front, fyaw = m.stand("l")
    back, byaw = m.stand("r")
    step = (float(path(first)) + 12., -4., 0.)
    after = m.footfalls("Jog", path, end, cycles=(0, 1))

    # Keep the swing opposite each landing, slowing to the loop's rhythm as the steps lengthen.
    clock = CubicHermiteSpline([0., first, end], [0., .5, 1.], [.5 / first, .5 / first, 1. / stride])
    phase = lambda t: np.where(t < end, clock(np.maximum(t, 0.)), 1. + (t - end) / stride)
    away = keys((0., 0.), (.07, 1.), (.22, 1.), (end, 0.))
    def drive(t):
        out = arms.mix(m.held("Idle", lambda x: x / 8.)(t), (m.held("Jog", phase)(t), ease(t, .025, .25)))
        return first_push(arms.make_room(out, away(t)), t, 17.)

    return m.build("JogStart", frames, path,
                   [(m.at_idle(0.), None),
                    (m.capture("Male2_C1_StandToRun", ((0., 64.), (first, 71.), (end, 83.)), height=.15,
                               out={"l": 13., "r": 17.}, bend={"l": 14., "r": 14.}), lambda t: .35 * ease(t, 0., .14)),
                    (m.loop("Jog", end), lambda t: ease(t, .045, .275))],
                   [Contact("l", -9., .135, front, fyaw, leave(.135, .11, 26.)),
                    Contact("r", -9., .03, back, byaw, leave(.03, .028, 6.)),
                    Contact("r", first, .28, step, 0., ((0., 0.), (.1, 0.), (.25, 6.), (1., 58.)))] + after,
                   shift=keys((0., (0., 0., 0.)), (.09, (2., 1., -.75)), (.24, (1.6, -.6, -.525)), (end, (0., 0., 0.))),
                   tilt=keys((0., (0., 0., 0.)), (.1, (1., 6., 5.)), (.23, (1., 4.8, 4.)), (end, (0., 0., 0.))),
                   carry=Soothed(drive, end), knock=4., tidy=1., tipping=.45, lift=1.5,
                   note="Male2_C1_StandToRun, right step at frame 10, Jog phase 0 at frame 22")


def starts(m: Maker) -> None:
    """Jog and sprint starts from Idle."""
    m.add(jog_start(m))
    away = keys((0., 0.), (.07, 1.), (.22, 1.), (.36, 0.))
    fronts, fyaw = m.stand("l")
    back, byaw = m.stand("r")
    path = ramp([(0., 0.), (.38, 590.), (3., 590.)])
    after = [c for c in m.footfalls("Sprint", path, 25 / FPS, 0., (0, 1, 2)) if c.on > .3]
    x = lambda at: float(path(np.array([at]))[0])
    # The first two steps are slower than the loop, so the arms keep time with the feet that really land.
    first = keys((-1., -3.32), (.205, -.5), (25 / FPS, 0.))
    reach = lambda t: np.where(t < 25 / FPS, first(t), (t - 25 / FPS) * FPS / 32.)
    def off_the_line(t):
        out = arms.make_room(arms.mix(m.held("Idle", lambda x: x / 8.)(t), (m.held("Sprint", reach)(t), ease(t, .02, .24))), .9 * away(t))
        out = first_push(out, t, 15.)
        low = keys((.20, 0.), (.30, 1.), (.40, 1.), (.50, 0.))(t)  # she is still bent low as the right forearm comes across
        out[:, 1, arms.INWARD] -= 9. * low
        out[:, 1, arms.OUT] += 1.5 * low
        out[:, 0, arms.FORE] += 20. * low       # the lean alone carries the left elbow back, so the shoulder need not lift it
        out[:, 0, arms.OUT] -= 5. * low
        soft = keys((.05, 0.), (.15, 1.), (.38, 1.), (.52, 0.))(t)     # and it folds less and turns round softly on the quick first steps
        out[:, 0, arms.ELBOW] += .6 * soft * (40. - out[:, 0, arms.ELBOW])
        rising = keys((.70, 0.), (.80, 1.), (.85, 1.), (.92, 0.))(t)  # and the left thigh comes up past the left hand
        out[:, 0, arms.ELBOW] += 7. * rising
        return out
    m.add(m.build("SprintStart", 57, path,
                [(m.at_idle(0.), None),
                 (m.capture("Male1_C01_StandToRun", ((0., 42.), (.2, 50.), (25 / FPS, 62.), (.7, 74.)), True, {"l": 20., "r": 20.}, bend={"l": 30., "r": 30.}), lambda t: ease(t, 0., .14)),
                 (m.loop("Sprint", 25 / FPS, 0.), lambda t: ease(t, .28, .55))],
                [Contact("l", -9., .24, fronts, fyaw, ((0., 0.), (.98, 0.), (.99, 12.), (1., 58.))),
                 Contact("r", -9., .045, back, byaw, leave(.045, .042, 24.)),
                 Contact("r", .205, .355, (x(.205) + 24., -5.5, 0.), 0., ((0., 0.), (.1, 0.), (.35, 4.), (1., 60.)))] + after,
                shift=keys((-.2, (0., 0., 0.)), (0., (0., 0., 0.)), (.12, (7., 0., -2.)), (.28, (6., 0., -1.5)), (.5, (0., 0., 0.))),
                tilt=keys((0., (0., 0., 0.)), (.13, (1., 5., 2.)), (.3, (2., 5., 4.)), (.55, (0., 0., 0.))),
                carry=Soothed(off_the_line, .6),
                knock=4., tidy=1., tipping=.45, lift=3., note="Male1_C01_StandToRun mirrored, loop phase 0 at 0.417 s and at the end"))


def pivots(m: Maker) -> None:
    """Sprint reversals off either foot."""
    # Pivots. The other foot checks the run, the named foot plants across the path, turns her and drives her back.
    for side, first, last in (("L", .5, 0.), ("R", 0., .5)):
        a, b = ("l", "r") if side == "L" else ("r", "l")
        s = 1. if side == "L" else -1.     # planting the left foot turns her to the right
        path = ramp([(0., 590.), (.25, 0.), (.27, 0.), (.65, -590.), (3., -590.)])  # brake, hold, drive, as the movement model does
        x = lambda at: float(path(np.array([at]))[0])
        before = [c for c in m.footfalls("Sprint", path, 0., first) if c.on < 1e-4]
        check = max((c for c in before if c.side == b), key=lambda c: c.on)
        before.remove(check)
        after = [c for c in m.footfalls("Sprint", path, .65, last, yaw=-180. * s) if c.on > .64]
        plan = [c for c in before if c.off < .05] + [
            Contact(b, 0., .115, check.at, check.yaw, ((0., -1.), (.15, 0.), (.4, 6.), (1., 48.))),
            Contact(a, .165, .425, (x(.26) + 27., s * 9., 0.), -s * 68., ((0., 4.), (.15, 0.), (.5, 0.), (.75, 14.), (1., 52.))),
            Contact(b, .315, .485, (x(.315) - 14., s * 6., 0.), -s * 168., ((0., 8.), (.2, 0.), (.45, 6.), (1., 58.)))] + after
        def reversing(t, s=s, first=first, last=last):
            out = arms.mix(m.held("Sprint", lambda x: first + slowing(x) * FPS / 32.)(t), (balanced(s, t, .5, .3), ease(t, .0, .24)))
            rising = ease(t, -.03, .09) * (1. - ease(t, .12, .24))          # the thigh comes up past the outside hand
            outside = 0 if s > 0. else 1
            out[:, outside, arms.OUT] += 4. * rising
            out[:, outside, arms.INWARD] -= 6. * rising
            return arms.mix(out, (m.held("Sprint", lambda x: last + (x - .65) * FPS / 32.)(t), ease(t, .34, .64)))
        m.add(m.build(f"Pivot{side}", 39, path,
                    [(m.loop("Sprint", 0., first), None),
                     (m.capture("Male2_C16_RunTurnAround", ((.0, 33.), (.17, 40.), (.3, 49.), (.45, 58.), (.65, 68.)), side == "R", {"l": 10., "r": 10.}, bend={"l": 14., "r": 14.}), lambda t: ease(t, .0, .17)),
                     (m.loop("Sprint", .65, last), lambda t: ease(t, .36, .60))],
                    plan,
                    yaw=keys((-1., 0.), (.05, 0.), (.17, -s * 38.), (.28, -s * 98.), (.40, -s * 152.), (.52, -s * 180.), (2., -s * 180.)),
                    lead=keys((-1., 0.), (.0, 0.), (.1, -s * 24.), (.22, -s * 30.), (.36, -s * 18.), (.55, 0.), (2., 0.)),
                    shift=keys((-1., (0., 0., 0.)), (0., (0., 0., 0.)), (.14, (-4., 0., -3.)), (.27, (-7., s * 1., -6.)), (.42, (-6., 0., -4.)), (.62, (0., 0., 0.)), (2., (0., 0., 0.))),
                    tilt=keys((-1., (0., 0., 0.)), (0., (0., 0., 0.)), (.14, (-5., -12., -10.)), (.29, (4., 9., 5.)), (.38, (6., 14., 9.)), (.47, (5., 16., 12.)), (.65, (0., 0., 0.))),
                    carry=reversing,
                    lift=2.5, straight=.975, swing=(.85, .97), runs=(-s, None, (.20, .35, 181., .64)),
                    game=lambda t: -s * model_hips(t, .25, .02, .38), note="Male2_C16_RunTurnAround" + (" mirrored" if side == "R" else "")))


# A jog reversal as the movement model does it: brake, hold, drive the other way. She runs on by the clock into the jog.
JOG_PIVOT, JOG_STOPS, JOG_HOLDS, JOG_DRIVES, HIPS_DEG_PER_SEC = 40, .20, .02, .25, 1200.


def model_hips(t: np.ndarray, stops: float = JOG_STOPS, holds: float = JOG_HOLDS, drives: float = JOG_DRIVES) -> np.ndarray:
    """The movement model's turn of the hips in a reversal, in degrees: from half way through the braking until she is three
    tenths into the drive, and never faster than its limit."""
    a, b = .5 * stops, stops + holds + .3 * drives
    fine = np.arange(0., .6, 1. / 960.)
    s = np.clip((fine - a) / (b - a), 0., 1.)
    want, now = 180. * s * s * (3. - 2. * s), np.zeros(len(fine))
    for i in range(1, len(fine)):
        now[i] = min(want[i], now[i - 1] + HIPS_DEG_PER_SEC / 960.)
    return np.interp(t, fine, now)


def jog_pivots(m: Maker) -> None:
    """Jog reversals. The named foot comes down ahead, turns on its ball under her while the shoulders lead the way round, and
    drives her back. The other foot takes the first step."""
    end = JOG_PIVOT / FPS
    stride = (len(m.done["Jog"].turn) - 1) / FPS
    turn_at = JOG_STOPS + JOG_HOLDS
    path = ramp([(0., 380.), (JOG_STOPS, 0.), (turn_at, 0.), (turn_at + JOG_DRIVES, -380.), (3., -380.)])
    stop = float(path(np.array([turn_at]))[0])
    for side, first, last in (("L", .75, 0.), ("R", .25, .5)):
        a, b = ("l", "r") if side == "L" else ("r", "l")
        s = 1. if side == "L" else -1.     # planting the left foot turns her to the right
        before = [c for c in m.footfalls("Jog", path, 0., first) if c.on < 1e-4]
        after = [c for c in m.footfalls("Jog", path, end, last, yaw=-180. * s) if c.on > .3]
        plant = Contact(a, .135, .375, (stop + 18., -s * 2.5, 0.), -s * 24., ((0., 2.), (.12, 5.), (.55, 9.), (.72, 17.), (1., 46.)),
                        spin=tuple((u, -s * d) for u, d in ((0., 0.), (.146, 12.), (.27, 43.), (.41, 84.), (.55, 117.), (.69, 132.), (1., 139.))))
        def knees(leg, t, a=a, s=s, plant=plant):
            """Over the foot that turns under her, or the way her hips face."""
            hips = -s * model_hips(t)
            over = plant.yaw + keys(*plant.spin)(np.clip((t - plant.on) / (plant.off - plant.on), 0., 1.))
            stands = ease(t, .10, .16) * (1. - ease(t, .34, .42)) if leg == a else 0. * t
            return hips + (over - hips) * .6 * stands, .9 * ease(t, .04, .13) * (1. - ease(t, .44, .58))
        m.add(m.build(f"JogPivot{side}", JOG_PIVOT, path,
                    [(m.loop("Jog", 0., first), None),
                     (m.capture("Male2_C16_RunTurnAround", ((0., 38.), (.135, 43.), (.25, 49.), (.375, 57.), (.55, 66.)), side == "R"),
                      lambda t: ease(t, .02, .20)),
                     (m.loop("Jog", end, last), lambda t: ease(t, .30, .54))],
                    before + [plant] + after,
                    yaw=lambda t: -s * model_hips(t),
                    lead=keys((-1., 0.), (.03, 0.), (.13, -s * 30.), (.20, -s * 27.), (.30, -s * 16.), (.44, 0.), (2., 0.)),
                    shift=keys((0., (0., 0., 0.)), (.15, (-3., 0., .5)), (.24, (-2.5, 0., 1.)), (.36, (-4.5, 0., 1.6)), (.46, (-3., 0., 1.6)), (.60, (0., 0., 0.))),
                    tilt=keys((0., (0., 0., 0.)), (.13, (-3., -9., -7.)), (.25, (1., 1., 0.)), (.35, (4., 8., 5.)), (.45, (4., 11., 8.)), (.62, (0., 0., 0.))),
                    carry=lambda t: arms.mix(m.held("Jog", lambda x: first + slowing(x) / stride)(t), (balanced(s, t), .8 * ease(t, .0, .24)),
                                             (m.held("Jog", lambda x: last + (x - end) / stride)(t), ease(t, .32, .58))),
                    lift=2.5, straight=.98, swing=(.87, .975), aim=knees, runs=(-s, (.20, .45, 187., .64), (.15, .36, 181., .57)),
                    note="Male2_C16_RunTurnAround" + (" mirrored" if side == "R" else "") + f", Jog phase {first} at the start and {last} at the end"))


def turns(m: Maker) -> None:
    """Quarter and half turns with stepping feet."""
    # Turns on the spot. Eyes and chest go first, the near foot opens, the far foot closes the stance.
    for degrees, frames in ((90., 42), (180., 60)):
        for side, s, a, b in (("L", 1., "l", "r"), ("R", -1., "r", "l")):
            z = s * degrees
            half = degrees == 180.
            pa, ya = m.stand(a)
            pb, yb = m.stand(b)
            down = ((0., 7.), (.0010, 0.), (1., 0.))
            if half:
                mid, my = m.stand(a, yaw=s * 112.)
                far, fy = m.stand(b, yaw=z)
                end, ey = m.stand(a, yaw=z)
                plan = [Contact(a, -9., .10, pa, ya, leave(.10, .08, 17.)), Contact(a, .31, .62, mid, my, ((0., 7.), (.2, 0.), (.7, 0.), (1., 22.))),
                        Contact(b, -9., .31, pb, yb, leave(.31, .12, 24.)), Contact(b, .60, 99., far, fy, down), Contact(a, .83, 99., end, ey, down)]
                turnk = keys((-1., 0.), (.05, 0.), (.32, s * 72.), (.62, s * 160.), (.8, s * 180.), (3., s * 180.))
                leadk = keys((-1., 0.), (0., 0.), (.14, s * 30.), (.38, s * 26.), (.62, s * 12.), (.9, 0.), (3., 0.))
                move = keys((0., (0., 0., 0.)), (.18, (0., -s * 3., -1.)), (.45, (-1., 0., -1.4)), (.68, (0., s * 1.5, -.8)), (1., (0., 0., 0.)))
            else:
                end, ey = m.stand(a, yaw=z)
                far, fy = m.stand(b, yaw=z)
                plan = [Contact(a, -9., .08, pa, ya, leave(.08, .07, 16.)), Contact(a, .28, 99., end, ey, down),
                        Contact(b, -9., .27, pb, yb, leave(.27, .11, 23.)), Contact(b, .50, 99., far, fy, down)]
                turnk = keys((-1., 0.), (.04, 0.), (.28, s * 52.), (.52, s * 90.), (3., s * 90.))
                leadk = keys((-1., 0.), (0., 0.), (.12, s * 24.), (.3, s * 16.), (.55, 0.), (3., 0.))
                move = keys((0., (0., 0., 0.)), (.15, (0., -s * 2.5, -.7)), (.38, (0., s * 1.5, -1.)), (.7, (0., 0., 0.)))
            m.add(m.build(f"Turn{side}{int(degrees)}", frames, STILL, [(m.at_idle(0.), None), (m.at_idle(frames / FPS), lambda t, e=frames / FPS: ease(t, 0., e))], plan, yaw=turnk, lead=leadk, shift=move,
                        carry=trailing(m, s, frames / FPS),
                        lift=1.6, note="keyed over Idle"))


def aloft(m: Maker, t: np.ndarray, pelvis: np.ndarray, feet: dict, tilt: np.ndarray, carry: np.ndarray):
    """A keyed pose off the ground, over the stand of Idle. Everything is a row per frame, in the frame of the origin.

    `feet` gives each side's toe joint over a flat sole (x, y, height), the pitch of the foot and how much its toes still
    press on something, 0 to 1. Returns the layer that `Maker.build` expects.
    """
    rig = m.rig
    turn, _ = m.at_idle(0.)(0. * t)
    turn = turn.copy()
    body.tilt(rig, turn, tilt[:, 0], tilt[:, 1], tilt[:, 2])
    arms.pose(rig, turn, carry)
    at = rig.forward(turn, pelvis)
    for side in "lr":
        ball, pitch, press = feet[side]
        _, yaw = m.stand(side)
        ankle, foot, toes, _ = engine.foot_pose(m.soles[side], Contact(side, 0., 1., (0., 0., 0.), yaw), pitch)
        engine.solve_leg(rig, side, turn, at, ankle + ball, foot, blend(foot, toes, press), 0. * t, knock=3.)
    return turn, pelvis


def jump_arms(fore, out, elbow, inward) -> np.ndarray:
    """Arms in the air. Near her sides the right one keeps wider, for the armlet. Spread for balance it stays below the left
    one, further back and more bent, so the two never look like a pair of wings."""
    n = np.ones(len(fore))
    spread_ = np.maximum(out - 19., 0.)
    return np.stack([arms.row(fore, out, elbow, inward, 14. * n, 2. * n, -1. + .1 * spread_, arms.EASY["l"]),
                     arms.row(fore - 4. - .15 * spread_, out + 2. - .3 * spread_, elbow - 5. + .25 * spread_, inward, 14. * n, 2. * n, -1. + .08 * spread_,
                              arms.EASY["r"])], 1)


def floating(p: np.ndarray) -> np.ndarray:
    """Arms through one turn of the falling loop: both near shoulder height with the forearms lifted, then down as the legs reach
    for the ground. The right one stays lower and follows the left a little late."""
    p = np.asarray(p, float)
    left = .5 + .5 * np.cos(2. * np.pi * p)
    right = .5 + .5 * np.cos(2. * np.pi * (p - .1))
    up = keys((0., 1.), (.17, 1.), (.42, 0.), (.82, 1.), (1., 1.))
    early, late = up(p % 1.), up((p - .05) % 1.)
    out = jump_arms(4. + 9. * left, 57. + 27. * early, 32. + 10. * left + 14. * early, -2. - 50. * early)
    out[:, 1] = jump_arms(6. + 5. * right, 60. + 29. * late, 34. + 8. * right + 6. * late, -2. - 20. * late)[:, 1]
    out[:, :, arms.WRIST] -= np.stack([16. * early, 11. * late], 1)    # soft hands on lifted forearms
    return out


FALL_SEC, TOP_SEC, REACH_SHARE = 48 / FPS, 20 / FPS, .42


def falling(m: Maker, t: np.ndarray):
    """Knees a little drawn at the top, then the legs reach for the ground with the toes down. A jump on level ground lands
    just as they have reached it. In a longer fall she draws them up again and the loop goes on."""
    p = (np.asarray(t, float) / FALL_SEC) % 1.
    drawn = .5 + .5 * np.cos(2. * np.pi * np.where(p < REACH_SHARE, .5 * p / REACH_SHARE, .5 + .5 * (p - REACH_SHARE) / (1. - REACH_SHARE)))
    n = np.ones(len(p))
    (lx, ly, _), _ = m.stand("l")
    (rx, ry, _), _ = m.stand("r")
    put = lambda *k: np.stack([np.broadcast_to(np.asarray(q, float), p.shape) for q in k], 1)
    feet = {"l": (put(lx - 2. + 5. * drawn, ly, 6. * drawn), 34. + 5. * drawn, (1. - drawn) ** 2),
            "r": (put(rx - 2. - 7. * drawn, ry, 1. * drawn), 34. + 13. * drawn, (1. - drawn) ** 2)}
    return aloft(m, p, put(0., 0., 90.2 - 6. * drawn), feet, put(3. + 3. * drawn, 5. + 6. * drawn, 3. + 5. * drawn),
                 floating(p))


# The origin leaves the ground with the key press, as the baseline asks: 0.55 m high, 0.67 s in the air.
JUMP_CM, AIR_SEC, DIP_SEC, TOES_OFF_SEC = 55., .67, .05, .155


def pushing(m: Maker, t: np.ndarray):
    """Dip, push and stretch. Her toes stay on the ground while the origin already rises, so the push costs no time.
    The game blends into this clip within its first frames, so the dip is deeper here than it shows."""
    t = np.asarray(t, float)
    up = 4. * JUMP_CM / AIR_SEC
    origin = np.where(t > 0., up * t - up / AIR_SEC * t * t, 0.)
    drawn_l, drawn_r = 84.2 - 6., 84.2 - 1.
    top = 84.2 + up * TOP_SEC - up / AIR_SEC * TOP_SEC ** 2
    world = CubicHermiteSpline([0., DIP_SEC, TOES_OFF_SEC, TOP_SEC], [m.done["Idle"].pelvis[0, 2], 74.8, 96.6, top], [-60., 0., 322., 12.])
    height = np.where(t < 0., world(0.), np.where(t > TOP_SEC, top, world(np.clip(t, 0., TOP_SEC))))
    (lx, ly, _), _ = m.stand("l")
    (rx, ry, _), _ = m.stand("r")
    # The feet leave the ground at full stretch. Then she draws up her knees, the left one first, and is there before the top.
    left = np.where(t <= TOES_OFF_SEC, height, keys((TOES_OFF_SEC, 96.6), (.18, 95.8), (.27, 80.5), (TOP_SEC, drawn_l))(t))
    right = np.where(t <= TOES_OFF_SEC, height, keys((TOES_OFF_SEC, 96.6), (.19, 96.3), (.29, 85.), (TOP_SEC, drawn_r))(t))
    press = keys((TOES_OFF_SEC, 1.), (.21, 0.))(t)
    pelvis = np.stack([keys((0., 0.), (DIP_SEC, -4.5), (TOES_OFF_SEC, 1.5), (.24, 1.), (TOP_SEC, 0.))(t), 0. * t, height - origin], 1)
    foot = lambda x, y, below, pitch: (np.stack([x, y + 0. * t, height - below - origin], 1), pitch, press)
    feet = {"l": foot(keys((TOES_OFF_SEC, lx), (.21, lx - 4.), (TOP_SEC, lx + 3.))(t), ly, left,
                      keys((.04, 0.), (.11, 13.), (TOES_OFF_SEC, 58.), (.19, 66.), (TOP_SEC, 39.))(t)),
            "r": foot(keys((TOES_OFF_SEC, rx), (.22, rx - 6.), (TOP_SEC, rx - 9.))(t), ry, right,
                      keys((.037, 0.), (.11, 15.), (TOES_OFF_SEC, 58.), (.20, 68.), (TOP_SEC, 47.))(t))}
    tilt = keys((0., (0., 0., 0.)), (DIP_SEC, (10., 15., 10.)), (TOES_OFF_SEC, (0., -3., -4.)), (.21, (0., -2., -2.)), (TOP_SEC, (6., 11., 8.)))(t)
    def drive(t):
        # Both hands swing back with the dip. The left one comes up in front of her ribs, as in her run.
        out = jump_arms(keys((0., 0.), (DIP_SEC, -14.), (.10, 0.), (.16, 11.), (.23, 15.), (TOP_SEC, 13.))(t),
                        keys((0., 15.), (DIP_SEC, 18.), (.09, 32.), (.165, 78.), (.26, 85.), (TOP_SEC, 84.))(t),
                        keys((0., 27.), (DIP_SEC, 36.), (.10, 53.), (.165, 58.), (.23, 47.), (TOP_SEC, 42.))(t),
                        keys((0., -8.), (DIP_SEC, -20.), (.11, -2.), (.17, 2.), (TOP_SEC, -38.))(t))
        # The right arm stays low and opens for balance, so the two never rise like a pair of rails.
        out[:, 1] = jump_arms(keys((0., 0.), (DIP_SEC, -10.), (.11, -11.), (.19, -5.), (.26, 4.), (TOP_SEC, 10.5))(t),
                              keys((0., 15.), (DIP_SEC, 17.), (.10, 28.), (.19, 78.), (.29, 89.), (TOP_SEC, 89.))(t),
                              keys((0., 27.), (DIP_SEC, 32.), (.11, 36.), (.19, 41.), (.26, 41.), (TOP_SEC, 41.2))(t),
                              keys((0., -8.), (DIP_SEC, -20.), (.13, -14.), (.20, -8.), (TOP_SEC, -32.))(t))[:, 1]
        out = arms.mix(out, (floating(0. * t), ease(t, .17, TOP_SEC)))     # into the first pose of the fall
        # The hips drop past the hanging hands, so these open first.
        room = 1.7 * keys((0., 0.), (.025, 1.), (.07, 1.), (.13, 0.))(t)
        return arms.make_room(arms.mix(m.held("Idle", lambda x: x / 8.)(0. * t), (out, ease(t, 0., .05))), room, fore=0.)

    return aloft(m, t, pelvis, feet, tilt, Soothed(drive, TOP_SEC)(t))


LEAP = 40  # frames, as long as a jump on level ground is in the air


def leaping(m: Maker, t: np.ndarray, near: str):
    """The whole of a jump from a run: one long stride through the air. The near foot pushes off behind her, the other knee
    drives up and then reaches for the ground, and she comes down in the pose in which the running loop strikes on that foot."""
    t = np.asarray(t, float)
    far, late = ("r", 0.) if near == "l" else ("l", .5)
    # Trunk, hips and arms run on slowly through the part of the loop that is off the ground.
    phase = keys((-.4, .10), (0., .27), (.14, .37), (.30, .42), (.48, .455), (LEAP / FPS, .5), (1.07, .62))(t)
    running, hips = m.loop("Jog", 0., 0.)(((phase + late) % 1.) * (len(m.done["Jog"].turn) - 1) / FPS)
    turn = running.copy()
    lift = keys((0., 0.), (.14, .7), (.26, .3), (.46, 1.), (LEAP / FPS, 0.))(t)     # her chest opens at the top
    body.tilt(m.rig, turn, 2. * lift, 5. * lift, 4. * lift)
    carry = m.held("Jog", lambda x: (phase + late) % 1.)(t)
    front, back = (0, 1) if near == "l" else (1, 0)     # the hand on the near side is ahead with the far knee
    # Both open sideways for balance and come down with her weight.
    # The front arm leads, the back arm opens farther as the ribs turn and comes down last.
    for i, wide, rises in ((front, 80., ((0., 0.), (.15, .93), (.28, 1.), (.43, .92), (.55, .48), (LEAP / FPS, 0.))),
                           (back, 85., ((.01, 0.), (.17, .61), (.34, 1.), (.49, .88), (.59, .36), (LEAP / FPS, 0.)))):
        spread_ = keys(*rises)(t)
        carry[:, i, arms.OUT] += (wide - carry[:, i, arms.OUT]) * spread_
        carry[:, i, arms.SHOULDER] += 6. * spread_          # the shoulder goes up with an arm that is raised this far
        # Open the elbow as the arm rises. Leave the forearm a little below
        # horizontal so the fingers clear a wall and the wrist never flips over.
        carry[:, i, arms.ELBOW] += (12. - carry[:, i, arms.ELBOW]) * .7 * spread_
        carry[:, i, arms.FORE] *= 1. - .55 * spread_
        carry[:, i, arms.INWARD] += 6. * spread_
    arms.pose(m.rig, turn, carry)
    up = 4. * JUMP_CM / AIR_SEC
    origin = np.where(t > 0., up * t - up / AIR_SEC * t * t, 0.)
    # The origin is off with the key press. Her hips take the length of the push to gain its speed.
    height = keys((-.05, 82.5), (0., 82.), (.045, 72.8), (.09, 69.5), (.15, 78.), (.22, 85.2), (.31, 86.6), (.44, 86.4), (.55, 85.2), (LEAP / FPS, 82.))(t)
    pelvis = np.stack([keys((0., -.5), (.2, .5), (LEAP / FPS, 1.5))(t), 0. * t, height], 1)
    floor_ = keys((0., 1.), (.07, 1.), (.11, 0.))(t)    # while the toe still pushes
    push = np.stack([keys((-.05, 2.), (0., -14.), (.045, -32.), (.085, -44.), (.16, -52.), (.27, -48.), (.39, -46.), (.52, -50.), (LEAP / FPS, -46.3))(t),
                     keys((0., 5.), (LEAP / FPS, 1.8))(t),
                     floor_ * -origin + (1. - floor_) * keys((.07, -20.), (.12, -9.), (.2, 6.), (.29, 17.), (.40, 25.), (.52, 28.), (LEAP / FPS, 31.))(t)], 1)
    reach = np.stack([keys((-.05, 0.), (0., 10.), (.1, 32.), (.18, 41.), (.27, 45.), (.40, 53.), (.53, 51.), (LEAP / FPS, 40.))(t),
                      keys((0., 8.), (.2, 7.), (LEAP / FPS, 4.7))(t),
                      keys((-.05, 14.), (0., 14.), (.1, 21.), (.2, 32.), (.28, 34.), (.40, 25.), (.53, 11.), (LEAP / FPS, 1.))(t)], 1)
    sides = {near: (push, keys((-.05, 8.), (0., 16.), (.045, 38.), (.085, 60.), (.16, 72.), (.33, 90.), (.5, 104.), (LEAP / FPS, 136.))(t), keys((.07, 1.), (.2, 0.))(t)),
             far: (reach, keys((-.05, 70.), (0., 52.), (.1, 28.), (.2, 20.), (.29, 14.), (.42, 1.), (.54, -3.), (LEAP / FPS, -4.))(t), 0. * t)}
    at = m.rig.forward(turn, pelvis)
    lands = ease(t, .4, LEAP / FPS)
    limits = .9 + .075 * lands, .985 + .012 * lands     # she comes down on a leg as long as the one she runs on
    for side, (ball, pitch, press) in sides.items():
        _, yaw = m.stand(side)
        ball = ball * [1., 1. if side == "l" else -1., 1.]
        sole = m.soles[side]
        ankle, foot, toes, rolled = engine.foot_pose(sole, Contact(side, 0., 1., (0., 0., 0.), yaw), pitch)
        ankle -= (1. - press)[:, None] * (rolled - [0., 0., sole.ball[2] - sole.lift])  # off the ground it turns about the toe joint
        engine.solve_leg(m.rig, side, turn, at, ankle + ball, foot, blend(foot, toes, press), 1. + 0. * t, swing=limits, knock=4.)
    # Over the last ten frames let both legs follow the same stride as the trunk. The trailing
    # sandal is still swinging at touchdown and must meet the loop as closely as the landing heel.
    share = ease(t, .50, LEAP / FPS)
    for side in "lr":
        leg = body.tree(m.rig, f"thigh_{side}")
        turn[:, leg] = blend(turn[:, leg], running[:, leg], share[:, None])
    pelvis += (hips - pelvis) * share[:, None]
    return turn, pelvis


def jumps(m: Maker) -> None:
    """The leap from a run off either foot, the push from standing, the fall loop and the landing."""
    # The game lifts the origin from the first frame and counts her as in the air, so no clip here plants a foot before Land.
    drop = lambda t: falling(m, t)
    for near in "lr":
        m.add(m.build(f"JumpRun{near.upper()}", LEAP, STILL, [(lambda t, near=near: leaping(m, t, near), None)], [],
                      note=f"keyed over Jog, pushes off the {'left' if near == 'l' else 'right'} foot"))
    m.add(m.build("JumpRiseStand", 20, STILL, [(lambda t: pushing(m, t), None)], [], note="keyed over Idle, both feet"))
    m.add(m.build("Fall", 48, STILL, [(drop, None)], [], loop=True, note="keyed over Idle"))
    end = 39 / FPS
    l, lyaw = m.stand("l")
    r, ryaw = m.stand("r")
    floor_ = m.done["Idle"].pelvis[0, 2]
    down = CubicHermiteSpline([-.05, 0., .15, .30, .45, .80], [104.5, 90.2, 69.5, 81.2, floor_, floor_], [-290., -285., 0., 62., 0., 0.])
    m.add(m.build("Land", 39, STILL, [(m.at_idle(end), None)],
                  [Contact("l", 0., 99., l, lyaw, ((0., 34.), (.0003, 15.), (.0008, 0.), (1., 0.))),
                   Contact("r", 0., 99., r, ryaw, ((0., 34.), (.0004, 17.), (.0010, 0.), (1., 0.)))],
                  tall=lambda t: down(np.clip(t, -.05, .8)),
                  shift=keys((0., (0., 0., 0.)), (.15, (-4.5, 0., 0.)), (.30, (-1., 0., 0.)), (.48, (0., 0., 0.))),
                  tilt=keys((0., (3., 5., 3.)), (.15, (11., 23., 17.)), (.31, (3., 6., 4.)), (.52, (0., 0., 0.))),
                  carry=lambda t: arms.mix(jump_arms(keys((0., 6.), (.16, 3.), (.4, 6.))(t), keys((0., 57.), (.10, 31.), (.17, 19.), (.4, 13.))(t),
                                                     keys((0., 34.), (.16, 38.), (.4, 30.))(t), -2. + 0. * t),
                                           (m.held("Idle", lambda x: (x - end) / 8.)(t), ease(t, .18, .52))),
                  dip=.02, straight=.99, note="keyed over Idle"))


def everything(m: Maker) -> list[Finished]:
    """All moves, in the order they depend on each other."""
    m.add(m.idle())
    for group in (standing, starts, jog_stops, sprint_stops, pivots, jog_air_stops, jog_pivots, turns, jumps):
        group(m)
    return m.made
