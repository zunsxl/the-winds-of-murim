"""Walk, jog, sprint and stair loops: one full stride, the left foot striking at 0 and the right at one half."""
from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np
from scipy.interpolate import PchipInterpolator

import arms
import body
import engine
from engine import Contact, Track, close
from retarget import Take, spread, straight_legs
from rig import FLIP, Rig, about, blend, exp, log, unit

FPS = 60


@dataclass
class Finished:
    """A clip in the character's own frame, ready to export."""
    name: str
    turn: np.ndarray
    pelvis: np.ndarray
    loop: bool
    root: np.ndarray           # path the game drives, for the drift check
    contacts: list             # in seconds from the start of the clip
    speed: float = 0.
    stride: float = 0.
    note: str = ""
    stairs: dict = field(default_factory=dict)
    carry: object = None       # the arms, as a function of the share of the clip


@dataclass
class Gait:
    name: str
    take: str
    events: tuple              # captured seconds: left on, left off, right on, right off, left on again
    frames: int
    stride: float              # centimetres
    duty: tuple                # share of the stride each foot carries weight, left then right
    pitch: tuple               # foot roll through a contact
    bend: tuple = Contact.bend # how far the sandal bends at the ball, see engine.Contact
    fore: float = 3.           # toe joint ahead of the hips at mid stance
    track: float = 0.          # least sideways distance of each foot from the middle
    harmonics: int = 7
    lean: tuple = (0., 0., 0.) # hips, chest, head
    arms: arms.Swing = None    # how she carries her arms
    chest: float = 1.          # share of the captured counter-turn of the chest. Its tipping to the sides is calmed a little more
    knock: float | None = None # the most a knee may fall inward, where the performer's does
    tidy: float | None = None  # the same while the foot is in the air
    square: tuple = (0., 0.)   # hips and chest turned to her left, where the performer runs with them to one side
    head: float = .45
    rise: float = 0.           # hips up or down
    bounce: float = 1.         # share of the captured vertical travel
    sway: float = 1.
    lift: float = 1.2          # sole clearance in the swing
    upper: tuple | None = None # a second performance for the upper body: take, events, share
    low: tuple | None = None   # keeps a climbing foot close over the step edges, see engine.step_over
    stairs: dict | None = None # tread, rise, treads per step (negative rise goes down)
    toe: float = 1.            # share of captured toe-out
    knee: float = 0.           # raise the swing foot by this much at mid swing
    soft: float = .985         # most of the leg length a swinging leg may use
    kick: float = 1.           # share of the captured heel kick in the swing
    straight: float = .988     # most of the leg length a planted leg may use before the hips give way
    planted: tuple = (.985, engine.REACH)   # where a planted knee begins to resist straightening, and the most it straightens
    swing: tuple | None = None # the same for a leg in the air. Without it both follow from `soft`
    even: float = 0.           # share of the performer's difference between left and right that is taken out
    ride: tuple | None = None  # height of the hips, half their rise and fall, the phase at which they are highest and share of fore and aft
    legs: bool = False         # the swinging leg follows the captured angles of thigh and shin, not the captured path of the ankle
    hips: tuple | None = None  # hips in harmonics, share of their turn, share of their tipping to the sides
    transfer: tuple | None = None  # yaw and roll in degrees, side travel in cm from centre at a run
    fade: tuple | None = None  # how quickly the swinging foot leaves and rejoins the planned footprints, see engine.feet
    heel: tuple = (0., 0.)     # room under the heel as a foot comes in: the most, and how much of it per centimetre still to go
    droop: float = 0.          # how much of the hanging of the toes is taken out in the middle of the swing
    lane: tuple | None = None  # least and most sideways distance of a swinging ankle from the middle, so the feet never cross
    ahead: float = 0.          # how far a swinging knee is turned from the captured way towards the way she goes
    toes_out: float | None = None  # both feet turned out by this much from the way she goes, in place of the captured toe-out
    note: str = ""


def cycle(rig: Rig, take: Take, events, harmonics: int):
    """One captured stride as smooth periodic functions of its own time, 0 to 1."""
    t0, t1 = events[0], events[-1]
    t = np.arange(len(take.turn)) / take.fps
    n = 64
    u = np.linspace(t0, t1, n + 1)
    turn, pelvis, al, ar = Track(t, take.turn, take.pelvis, take.ankle["l"], take.ankle["r"])(u)
    travel = pelvis[-1] - pelvis[0]
    drift = travel * [1., 1., 0.]
    relative = pelvis - np.linspace(0., 1., n + 1)[:, None] * drift
    # Close rotations around their mean as vectors.
    w, _, vt = np.linalg.svd(turn.mean(0))
    w[..., -1] *= np.linalg.det(w @ vt)[:, None]
    mean = w @ vt
    wave = close(log(np.swapaxes(mean, -1, -2) @ turn).reshape(n + 1, -1), harmonics)
    loop = mean @ exp(wave.reshape(len(wave), -1, 3))
    parts = [close(k, harmonics) for k in (relative, al - pelvis, ar - pelvis)]
    grid = np.linspace(0., 1., len(loop) + 1)
    wrap = lambda k: np.concatenate([k, k[:1]])
    return Track(grid, wrap(loop), *(wrap(k) for k in parts), periodic=True), float(np.linalg.norm(drift[:2]))


def warp(events, targets):
    """Clip phase to captured phase, matching both strikes and both lifts."""
    e = (np.array(events, float) - events[0]) / (events[-1] - events[0])
    p = np.array(targets, float)
    e3 = np.concatenate([e[:-1] - 1., e[:-1], e[:-1] + 1., [2.]])
    p3 = np.concatenate([p[:-1] - 1., p[:-1], p[:-1] + 1., [2.]])
    order = np.argsort(p3)
    f = PchipInterpolator(p3[order], e3[order])
    # Walks overlap: the right foot lands before the left lifts, and the order of events may differ from the capture.
    if (np.diff(e3[order]) <= 0).any():
        raise ValueError("Contact order differs from the capture")
    return lambda phase: f(phase % 1.)


def calm_hips(rig: Rig, turn: np.ndarray, n: int, harmonics: int, turning: float, tipping: float) -> None:
    """Keep the slow part of the hips' own movement. `turn` holds whole strides of `n` frames. Trunk and legs stay as they are."""
    j = rig.index["pelvis"]
    mean = Track(np.arange(n), turn[:n], turn[:n, 0, 0]).mean[j]
    wave = close(log(mean.T @ turn[:n + 1, j]), harmonics, n)
    slow = mean @ exp(wave)
    fore, up = slow[:, :, 0], slow[:, :, 1]
    yaw = np.degrees(np.arctan2(fore[:, 1], fore[:, 0]))
    slow = about((0., 0., 1.), (turning - 1.) * yaw) @ slow
    roll = np.degrees(np.arcsin(np.clip(up[:, 2], -1., 1.)))
    slow = about(slow[:, :, 0], (tipping - 1.) * roll) @ slow
    turn[:, j] = slow[np.arange(len(turn)) % n]


class Stride:
    """One gait as it is performed: the captured stride on the clip's own phase, her trunk and hips over three strides, and
    the paths her feet take through the air. The middle stride is the one that is kept, so the loop closes by construction."""

    def __init__(self, rig: Rig, soles, gait: Gait, takes):
        self.rig, self.soles, self.gait = rig, soles, gait
        self.take = straight_legs(rig, takes(gait.take)) if gait.legs else takes(gait.take)
        self.motion, self.travel = cycle(rig, self.take, gait.events, gait.harmonics)
        self.seconds = gait.frames / FPS
        dl, dr = gait.duty
        self.marks = (0., dl, .5, .5 + dr, 1.)
        self.remap = self.clock()
        self.n = gait.frames
        self.phase = np.arange(-self.n, 2 * self.n + 1) / self.n
        self.t = self.phase * self.seconds
        self.kept = slice(self.n, 2 * self.n + 1)
        self.ball = {s: rig.offset(f"foot_{s}", f"ball_{s}") for s in "lr"}
        self.climb = gait.stairs["rise"] * gait.stairs["treads"] * 2. if gait.stairs else 0.
        self.root = np.stack([self.phase * gait.stride, np.zeros_like(self.t), self.phase * self.climb], 1)
        self.hips = None

    def clock(self):
        e, (dl, dr) = self.gait.events, self.gait.duty
        if .5 + dr > 1. and e[3] > e[4]:   # walking: right lift falls in the next stride
            return warp((e[0], e[3] - (e[-1] - e[0]), e[2], e[1], e[4]), (0., dr - .5, .5, dl, 1.))
        return warp(e, self.marks)

    def perform(self, at):
        """The captured body at these clip phases, with the performer's own two sides brought as near to each other as asked."""
        turn, relative, *paths = self.motion(self.remap(at))
        if self.gait.even:
            other, over, *across = self.motion(self.remap(np.asarray(at) + .5))
            share = .5 * self.gait.even
            turn = blend(turn, self.rig.mirrored(other), np.full(turn.shape[:2], share))
            relative = relative + share * (over @ FLIP - relative)
            paths = [k + share * (across[1 - i] @ FLIP - k) for i, k in enumerate(paths)]
        return turn, relative, *paths

    def trunk(self, takes) -> np.ndarray:
        """Hips, trunk, head and arms over all three strides. Returns the turns and leaves the hips' path in `pelvis`."""
        rig, gait, n, phase = self.rig, self.gait, self.n, self.phase
        turn, relative, _, _ = self.perform(phase)
        turn = turn.copy()
        if gait.hips:
            calm_hips(rig, turn, n, *gait.hips)
            slow = close(relative[:n + 1, :2], gait.hips[0], n)
            relative = np.column_stack([slow[np.arange(len(phase)) % n], relative[:, 2]])
        if gait.upper:
            other, _ = cycle(rig, takes(gait.upper[0]), gait.upper[1], gait.harmonics)
            second = other(warp(gait.upper[1], self.marks)(phase))[0]
            top = body.tree(rig, "spine_01")
            turn[:, top] = blend(turn[:, top], second[:, top], np.full((len(phase), len(top)), gait.upper[2]))
        if any(gait.square):
            body.tilt(rig, turn, *gait.square, axis=(0., 0., 1.))
        body.tilt(rig, turn, *gait.lean)
        if gait.chest != 1.:
            calm_chest(rig, turn, n, gait.chest)
        body.steady_head(rig, turn, np.eye(3), gait.head)
        arms.pose(rig, turn, arms.swing(gait.arms, phase))
        self.pelvis = self.seat(turn, relative)
        if gait.transfer:
            self.transfer_weight(turn, *gait.transfer)
        return turn

    def transfer_weight(self, turn, reach, tip, across):
        """The advancing hip leads the foot. Once that foot lands, take the weight over it.

        The captured sprint swings the pelvis and ribs together at each strike. Match the
        pelvis to the new footfalls, retaining some of the performer's own timing. These
        are absolute rotations, so the shoulders and gaze keep their counter-movement.
        """
        hips = turn[:, self.rig.index["pelvis"]]
        yaw = np.degrees(np.arctan2(hips[:, 1, 0], hips[:, 0, 0]))
        roll = np.degrees(np.arcsin(np.clip(hips[:, 2, 1], -1., 1.)))
        # Left foot strikes at zero, right half a stride later. The free side
        # drops under load, then comes forward before the next strike.
        lead = -reach * np.cos(2. * np.pi * (self.phase + .10))
        load = tip * np.cos(2. * np.pi * (self.phase - .10))
        over = across * np.cos(2. * np.pi * (self.phase - .12))
        share = .8
        hips[:] = about((0., 0., 1.), share * (lead - yaw)) @ hips
        hips[:] = about(hips[:, :, 0], share * (load - roll)) @ hips
        self.pelvis[:, 1] += share * (over - self.pelvis[:, 1])

    def seat(self, turn, relative) -> np.ndarray:
        """The path of the hips."""
        gait, root, phase, kept = self.gait, self.root, self.phase, self.kept
        self.level = level = relative.mean(0)
        pelvis = root + (relative - level) * [gait.stride / self.travel * .5 + .5, gait.sway, gait.bounce] + [0., 0., level[2] + gait.rise]
        if gait.ride:  # one even wave per step. The captured path belongs to another leg length and other footfalls
            height, half, top, along = gait.ride
            pelvis[:, 2] = root[:, 2] + height + half * np.cos(4. * np.pi * (phase - top))
            pelvis[:, 0] = root[:, 0] + along * (relative - level)[:, 0]
        if gait.legs:
            seat, place = turn[kept][:, [self.rig.index["pelvis"]]], (pelvis - root)[kept]
            seat[-1], place[-1] = seat[0], place[0]  # equal but for rounding, and a periodic spline wants them the same
            self.hips = Track(phase[kept], seat, place, periodic=True)
        return pelvis

    def footprint(self, i: int, side: str):
        """Sideways place and toe-out of the planted foot, and how far the captured foot has to be turned for it."""
        gait, ball, sign = self.gait, self.ball[side], 1. if side == "l" else -1.
        turn, _, *paths = self.perform(np.array([.5 * i + gait.duty[i] * .4]))
        foot = turn[0, self.rig.index[f"foot_{side}"]]
        way, bind = foot @ (ball * [1, 1, 0]), np.arctan2(ball[1], ball[0])
        yaw, turned = np.degrees(np.arctan2(way[1], way[0]) - bind) * gait.toe, 0.
        if gait.toes_out is not None:
            turned = sign * gait.toes_out - np.degrees(np.arctan2(way[1], way[0]))
            yaw = sign * gait.toes_out - np.degrees(bind)
        y = (paths[i][0] + foot @ ball)[1]
        return sign * max(sign * y, gait.track), yaw, turned

    def contacts(self, i: int, side: str, y: float, yaw: float) -> list[Contact]:
        """A straight line of footprints with captured sideways placement and toe-out."""
        gait, duty, start = self.gait, self.gait.duty[i], .5 * i
        out = []
        for c in (-2, -1, 0, 1, 2):
            on = (c + start) * self.seconds
            centre = (c + start + duty * .5) * gait.stride + gait.fore
            floor = 0.
            if gait.stairs:
                # Toe joints land on tread centres. The origin rides the line through those centres.
                floor = (centre - gait.fore) / gait.stride * self.climb
            out.append(Contact(side, on, on + duty * self.seconds, (centre, y, floor), yaw, gait.pitch, gait.bend))
        return out

    def along(self, p):
        return np.stack([p * self.gait.stride, 0 * p, p * self.climb], 1)

    def ankle_by_legs(self, time, side: str) -> np.ndarray:
        """The ankle under her own hips and at the end of the captured thigh and shin."""
        rig, p = self.rig, np.asarray(time) / self.seconds
        hip_turn, hip = self.hips(p % 1.)
        legs = self.perform(p)[0]
        chain = ((hip_turn[:, 0], "pelvis", "thigh_"), (legs[:, rig.index[f"thigh_{side}"]], "thigh_", "calf_"),
                 (legs[:, rig.index[f"calf_{side}"]], "calf_", "foot_"))
        for r, a, b in chain:
            hip = hip + r @ rig.offset(a + side if a.endswith("_") else a, b + side)
        return hip + self.along(p)

    def ankle_by_path(self, time, i: int) -> np.ndarray:
        """The captured path of the ankle, measured from the hips and stretched to her stride."""
        gait, level, p = self.gait, self.level, np.asarray(time) / self.seconds
        _, rel, *paths = self.perform(p)
        path = paths[i] * [gait.stride / self.travel, 1., 1.]
        bottom = -level[2] + 10.
        path[:, 2] = np.where(path[:, 2] > bottom, bottom + (path[:, 2] - bottom) * gait.kick, path[:, 2])
        z = np.zeros_like(path)
        if gait.knee:
            s = ((p - .5 * i - gait.duty[i]) % 1.) / (1. - gait.duty[i])
            z[:, 2] = gait.knee * np.where(s <= 1., np.sin(np.pi * np.clip(s, 0, 1)) ** 2, 0.)
        out = self.along(p) + rel * [1., 1., 0.] - level * [1., 1., 0.] + [0., 0., level[2]] + path + z
        if gait.lane:
            sign, middle, half = 1. - 2. * i, .5 * sum(gait.lane), .5 * (gait.lane[1] - gait.lane[0])
            out[:, 1] = sign * (middle + half * np.tanh((sign * out[:, 1] - middle) / half))
        return out

    def ankle(self, i: int, side: str, y: float, yaw: float):
        """The guide of a swinging ankle, a function of time."""
        if not self.gait.legs:
            return lambda time: self.ankle_by_path(time, i)
        # A foot in the air keeps to the side of its footprints, and passes clear of the other ankle.
        start, duty = .5 * i, self.gait.duty[i]
        still = engine.foot_pose(self.soles[side], Contact(side, 0., 1., (0., y, 0.), yaw), np.zeros(1))[0][0, 1]
        swing = np.linspace(start + duty, start + 1., 25) * self.seconds
        aside = [0., still - self.ankle_by_legs(swing, side)[:, 1].mean(), 0.]
        return lambda time: self.ankle_by_legs(time, side) + aside

    def foot(self, time, i: int, side: str, yaw: float, turned: float) -> np.ndarray:
        """The guide of a swinging foot's turn."""
        gait, start, duty = self.gait, .5 * i, self.gait.duty[i]
        foot = self.perform(np.asarray(time) / self.seconds)[0][:, self.rig.index[f"foot_{side}"]]
        if gait.toes_out is None:
            return foot
        foot = about((0., 0., 1.), turned) @ foot
        if not gait.legs:
            return foot
        # A steep foot shows its small rolls as a wide swing of the toes. Keep how it pitches and a third of the rest.
        pitch = -np.degrees(np.arcsin(np.clip((foot @ unit(self.ball[side] * [1., 1., 0.]))[:, 2], -1., 1.)))
        if gait.droop:
            s = ((np.asarray(time) / self.seconds - start - duty) % 1.) / (1. - duty)
            pitch = pitch - gait.droop * np.maximum(pitch, 0.) * np.where(s <= 1., np.sin(np.pi * np.clip(s, 0., 1.)) ** 2, 0.)
        plain = about((0., 0., 1.), yaw) @ about((0., 1., 0.), pitch)
        return blend(foot, plain, np.full(len(foot), .67))

    def steps(self):
        """The foot plan, and the ankles, feet and toes that follow it."""
        gait, plan, guides, turns = self.gait, [], {}, {}
        for i, side in enumerate("lr"):
            y, yaw, turned = self.footprint(i, side)
            plan += self.contacts(i, side, y, yaw)
            guides[side] = self.ankle(i, side, y, yaw)
            turns[side] = lambda time, i=i, side=side, yaw=yaw, turned=turned: self.foot(time, i, side, yaw, turned)
        treads = None
        if gait.stairs:
            x0, _, z0 = plan[0].at
            treads = lambda x: z0 + gait.stairs["rise"] * np.round((np.asarray(x) - x0) / gait.stairs["tread"])
        return plan, engine.feet(self.rig, self.soles, plan, self.t, guides, turns, gait.lift, treads, stairs=gait.stairs, low=gait.low,
                                 fade=gait.fade, heel=gait.heel)


def calm_chest(rig: Rig, turn: np.ndarray, n: int, keep: float) -> None:
    """Keep this share of the captured counter-turn of the chest, and a little less of its tipping to the sides."""
    chest = turn[:, rig.index["spine_05"]]
    yaw = np.degrees(np.arctan2(chest[:, 1, 0], chest[:, 0, 0]))
    for bone in body.SPINE:
        body.rotate(rig, turn, bone, about((0., 0., 1.), (keep - 1.) * (yaw - yaw[n:2 * n].mean()) / len(body.SPINE)))
    side = body.side_lean(rig, turn)
    body.tilt(rig, turn, 0., (keep - 1.) * 1.4 * (side - side[n:2 * n].mean()), axis=(1., 0., 0.))


def build(rig: Rig, soles, gait: Gait, takes) -> Finished:
    stride = Stride(rig, soles, gait, takes)
    t, s, seconds = stride.t, stride.kept, stride.seconds
    turn = stride.trunk(takes)
    plan, target = stride.steps()
    planted = {side: np.any([(t >= c.on - 1e-6) & (t <= c.off + 1e-6) for c in plan if c.side == side], 0) for side in "lr"}
    pelvis, drop = engine.settle(rig, turn, stride.pelvis, target, planted, 1. / FPS, False, gait.straight)
    at = rig.forward(turn, pelvis)
    short = 0.
    for side in "lr":
        free = engine.airborne(plan, side, t)
        knock = gait.knock if gait.tidy is None else engine.swing_knock(free, gait.tidy, gait.knock or 30.)
        aim = (np.array([1., 0., 0.]), gait.ahead * free) if gait.ahead else None
        _, miss = engine.solve_leg(rig, side, turn, at, *target[side], free, gait.swing or (gait.soft - .105, gait.soft), knock=knock,
                                   planted=gait.planted, aim=aim)
        short = max(short, np.abs(miss[s][planted[side][s]]).max())
        spread(rig, turn, side)
    turn, pelvis = turn[s].copy(), (pelvis - stride.root)[s]
    turn[-1], pelvis[-1] = turn[0], pelvis[0]
    contacts = [replace(c) for c in plan if -seconds < c.on < seconds - 1e-6 and c.off > 1e-6]
    return Finished(gait.name, turn, pelvis, True, stride.root[s] - stride.root[stride.n], contacts, gait.stride / seconds, gait.stride,
                    gait.note + f" drop {drop[s].max():.1f} short {short:.2f}", gait.stairs or {}, lambda share: arms.swing(gait.arms, share))
