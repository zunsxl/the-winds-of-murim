"""Measure finished clips: timing, loop closure, planted drift, sole height, joint limits, cadence, stride and hand clearance.
Loops are also judged on how they look: whether the knees open, the hips ride smoothly and the two sides match.

Everything is measured from joint transforms and the skinned mesh, so the same code judges a clip in memory and the
transforms read back from an exported FBX.
"""
from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree

from engine import LONG_KICKS
from rig import Rig, log, twist, unit

LIMITS = {"drift_cm": 1.5, "sole_low_cm": -.8, "swing_low_cm": -1.5, "closure_cm": .05, "closure_deg": .1, "velocity_cm_s": 25., "knee_min_deg": 3.,
          "elbow_min_deg": 5., "elbow_arc_min_deg": 8., "knee_max_deg": 150., "elbow_max_deg": 140., "hand_clear_cm": .4, "speed_share": .03,
          "cadence_share": .05, "knee_snap_deg": 22., "swing_ankle_stretch": 2., "forearm_roll_5_deg": 10.}

# How a loop has to look, as (least, most). Angles in degrees, lengths in centimetres, phases as shares of the stride from
# the strike of the same foot. Both feet have to pass. The walk is judged most closely: a crouched, lunging or lopsided one
# met every limit above.
WALKING = {"tilt_deg_s": (0., 45.), "uneven_knee_deg": (0., 4.), "uneven_thigh_deg": (0., 2.2), "uneven_foot_deg": (0., 4.)}
SHAPE = {
    "": {"open_knee_deg": (3., 32.), "uneven_yaw_deg": (0., 8.), "uneven_track_cm": (0., 2.), "toe_step_at_strike_deg": (0., 3.)},
    "Walk": {**WALKING,
             "strike_knee_deg": (4., 12.), "loading_knee_deg": (14., 25.), "stance_knee_deg": (4., 12.), "swing_knee_deg": (52., 70.),
             "thigh_fore_deg": (24., 36.), "toes_up_strike_deg": (15., 25.), "toes_up_most_deg": (15., 27.), "heel_rise": (.33, .43),
             "ankle_out_cm": (6.8, 8.5), "ankle_gap_cm": (12., 20.), "ball_lift_cm": (0., .6), "heel_room_cm": (2., 9.), "planted_reach": (.9, .9995),
             "hip_height_cm": (82.5, 86.), "hip_travel_cm": (2.5, 4.8), "hip_speed_cm_s": (0., 38.), "tilt_range_deg": (2., 8.),
             "lean_deg": (-2., 5.), "head_travel_cm": (0., 4.8), "hand_out_cm": (16., 23.5), "uneven_hand_cm": (0., 2.),
             "arm_reach_deg": (22., 45.), "uneven_arm_deg": (0., 6.)},
    # Known and left: its left foot points 17 degrees inward, see recipes.py.
    "StairDownSprint": {"uneven_yaw_deg": (0., 18.)},
    "StairUpWalk": {**WALKING, "hand_out_cm": (16., 24.5)}, "StairDownWalk": {**WALKING, "hand_out_cm": (16., 24.5)}}

# The same for the stops and reversals out of a jog. The named foot is the one that takes the weight.
MOVES = {
    "JogStopAir": {"hips_low_cm": (78., 90.), "brake_knee_deg": (38., 58.), "brake_step_deg": (0., 12.), "knee_off_foot_deg": (0., 40.),
                   "stance_cm": (0., 60.)},
    "JogPivot": {"hips_low_cm": (77., 90.), "brake_knee_deg": (30., 58.), "brake_step_deg": (0., 12.), "knee_off_foot_deg": (0., 40.),
                 "stance_cm": (0., 75.)}}


def angle(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.degrees(np.arccos(np.clip((unit(a) * unit(b)).sum(-1), -1., 1.)))


class Checker:
    def __init__(self, rig: Rig, body, soles):
        self.rig, self.body, self.soles = rig, body, soles
        group = lambda *keys: [i for i, n in enumerate(rig.names) if any(k in n for k in keys)]
        def owned(joints, least):
            return (body.weight * np.isin(body.joint, joints)).sum(1) > least
        fingers = ("index", "middle", "ring", "pinky", "thumb")
        self.hand, self.forearm, self.band = {}, {}, {}
        for s in "lr":
            joints = [i for i in group("hand_", *fingers) if rig.names[i].endswith("_" + s) and "ik_" not in rig.names[i]]
            self.hand[s] = np.flatnonzero(owned(joints, .9))[::5]
            self.forearm[s] = np.flatnonzero(owned([i for i in group("lowerarm_") if rig.names[i].endswith("_" + s)], .9))[::3]
            # The upper arm where the armlet and its chains sit, on the stretch that passes the ribs: 14 to 20 cm down.
            shoulder, elbow = (rig.head[rig.index[f"{k}_{s}"]] for k in ("upperarm", "lowerarm"))
            along = (body.v - shoulder) @ unit(elbow - shoulder)
            upper = [i for i, k in enumerate(rig.names) if k.startswith("upperarm") and k.endswith("_" + s)]
            self.band[s] = np.flatnonzero(owned(upper, .6) & (along > 14.) & (along < 20.5))
        # Hips, thighs and trunk with the jewellery on them. Loose hair is measured on its own: it hangs from the head here and
        # gives way to the arms in the game.
        self.trunk = np.flatnonzero(owned(group("pelvis", "spine", "thigh"), .75))
        self.hair = np.flatnonzero(owned(group("head"), .75) & (body.v[:, 2] < 138.) & (body.v[:, 0] < 6.))

    def normals(self, v: np.ndarray) -> np.ndarray:
        t = self.body.tri
        n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
        out = np.zeros_like(v)
        for k in range(3):
            for axis in range(3):
                out[:, axis] += np.bincount(t[:, k], n[:, axis], len(v))
        return unit(out)

    def hands(self, turn, at, frames) -> dict:
        """Least signed distance in centimetres from each hand to the hips, trunk, thighs and jewellery."""
        return self.arms(turn, at, frames)["hand"]

    def arms(self, turn, at, frames) -> dict:
        """The same for hands and forearms, and from both to the hair."""
        parts = {"hand": (self.hand, self.trunk), "forearm": (self.forearm, self.trunk), "armlet": (self.band, self.trunk),
                 "hair": ({s: np.concatenate([self.hand[s], self.forearm[s]]) for s in "lr"}, self.hair)}
        least = {k: {"l": (99., 0), "r": (99., 0)} for k in parts}
        for f in frames:
            v = self.body.pose(turn[f], at[f])
            n = self.normals(v)
            trees = {id(k): cKDTree(v[k]) for k in (self.trunk, self.hair)}
            for part, (limb, other) in parts.items():
                for s in "lr":
                    p = v[limb[s]]
                    far, near = trees[id(other)].query(p, k=4)
                    q = other[near]
                    side = np.einsum("pkj,pkj->pk", p[:, None] - v[q], n[q])
                    # The band lies beside the open surface of the armpit, which looks like an inside from further off. A band that
                    # went into the ribs would always have points just under the skin as well.
                    inside = (side < 0).all(1) & (far[:, 0] < (2. if part == "armlet" else 6.))
                    d = np.where(inside, -far[:, 0], far[:, 0])
                    if d.min() < least[part][s][0]:
                        least[part][s] = (float(d.min()), int(f))
        return least

    def low(self, turn, at, side: str):
        """Height and place along the way of a heel."""
        sole, foot = self.soles[side], self.rig.index[f"foot_{side}"]
        heel = at[:, foot] + turn[:, foot] @ (sole.heel - sole.ankle)
        return heel[:, 2], heel[:, 0]

    def shape(self, turn, at, planted, stride) -> dict:
        """How a loop moves: each foot's own stride from its strike on, and how far the two sides differ. Left is listed first."""
        rig, n = self.rig, len(turn) - 1
        grid = np.linspace(0., 1., 101)
        joint = lambda k: at[:, rig.index[k]]
        slope = lambda v: np.degrees(np.arctan2(v[:, 0], -v[:, 2]))
        speed = lambda v: float(np.abs(np.diff(v)).max() * 60.)
        curves, one = {}, {}
        for s, sign in (("l", 1.), ("r", -1.)):
            start = 0. if s == "l" else .5
            own = lambda v: np.interp((grid + start) % 1., np.arange(n + 1) / n, v)
            thigh, shin = joint(f"calf_{s}") - joint(f"thigh_{s}"), joint(f"foot_{s}") - joint(f"calf_{s}")
            toes = turn[:, rig.index[f"foot_{s}"]] @ (rig.offset(f"foot_{s}", f"ball_{s}") * [1., 1., 0.])
            arm = joint(f"lowerarm_{s}") - joint(f"upperarm_{s}")
            sole = self.soles[s]
            pad = joint(f"ball_{s}") + turn[:, rig.index[f"ball_{s}"]] @ (np.array([sole.ball[0], sole.ball[1], sole.lift]) - sole.ball)
            c = curves[s] = {"knee": own(angle(thigh, shin)), "thigh": own(slope(thigh)), "arm": own(slope(arm)),
                             "foot": own(np.degrees(np.arctan2(toes[:, 2], np.hypot(toes[:, 0], toes[:, 1])))),
                             "yaw": own(sign * np.degrees(np.arctan2(toes[:, 1], toes[:, 0]))),
                             "ankle": own(sign * joint(f"foot_{s}")[:, 1]), "track": own(sign * joint(f"ball_{s}")[:, 1]),
                             "hand": own(sign * joint(f"hand_{s}")[:, 1]),
                             "pad": own(pad[:, 2]), "heel": own(self.low(turn, at, s)[0]), "along": own(self.low(turn, at, s)[1]),
                             "reach": own(np.linalg.norm(joint(f"foot_{s}") - joint(f"thigh_{s}"), axis=1) / sum(rig.leg[s]))}
            down = grid <= max(b - a for a, b in planted[s]) + 1e-6   # a right foot planted across the seam is listed in two parts
            if s == "r" and len(planted[s]) == 2:
                down = grid <= sum(b - a for a, b in planted[s]) + 1e-6
            still = down & (grid > .10) & (grid < .20)
            lifted = np.flatnonzero((grid > .2) & (c["foot"] < -2.))
            # A heel that comes in low glides over the floor, which moves under it by the length of a stride in a cycle.
            to_go = c["along"][-1] + grid[-1] * stride - c["along"] - grid * stride
            late = (grid > .8) & (to_go > 5.)
            # The toe must already be bending as the ball lands. Compare its hinge, independent of the ankle.
            strike = 0 if s == "l" else (n + 1) // 2
            keys = [(strike - 1) % n, strike]
            hinge = np.swapaxes(turn[keys, rig.index[f"foot_{s}"]], -1, -2) @ turn[keys, rig.index[f"ball_{s}"]]
            one[s] = {"toe_step_at_strike_deg": np.degrees(np.linalg.norm(log(hinge[0].T @ hinge[1]))),
                      "open_knee_deg": c["knee"][down].min(), "strike_knee_deg": c["knee"][0], "loading_knee_deg": c["knee"][5:20].max(),
                      "stance_knee_deg": c["knee"][30:43].min(), "swing_knee_deg": c["knee"][55:].max(), "thigh_fore_deg": c["thigh"].max(),
                      "toes_up_strike_deg": c["foot"][0], "toes_up_most_deg": c["foot"].max(), "heel_rise": grid[lifted[0]] if len(lifted) else 1.,
                      "ball_lift_cm": np.ptp(c["pad"][down & (grid > .12)]), "heel_room_cm": c["heel"][late].min(),
                      "planted_reach": c["reach"][down].max(), "hand_out_cm": c["hand"].mean(),
                      "arm_reach_deg": np.ptp(c["arm"]), "ankle_out_cm": c["ankle"][still].mean(),
                      "yaw": np.median(c["yaw"][still]), "track": np.median(c["track"][still])}
        out = {k: [round(float(one[s][k]), 3) for s in "lr"] for k in one["l"] if k not in ("yaw", "track")}
        off = lambda k: round(float(np.sqrt(np.mean((curves["l"][k] - curves["r"][k]) ** 2))), 3)
        out.update({f"uneven_{k}_deg": off(k) for k in ("knee", "thigh", "foot", "arm")})
        out["uneven_yaw_deg"] = round(abs(float(one["l"]["yaw"] - one["r"]["yaw"])), 3)
        out["uneven_track_cm"] = round(abs(float(one["l"]["track"] - one["r"]["track"])), 3)
        out["uneven_hand_cm"] = round(abs(float(one["l"]["hand_out_cm"] - one["r"]["hand_out_cm"])), 3)
        out["ankle_gap_cm"] = round(float((joint("foot_l") - joint("foot_r"))[:, 1].min()), 3)  # as one foot passes the other
        hips, head = joint("pelvis")[:, 2], joint("head")[:, 2]
        tilt = np.degrees(np.arcsin(np.clip(turn[:, rig.index["pelvis"], 2, 1], -1., 1.)))
        up = joint("neck_01") - joint("pelvis")
        for key, value in (("hip_height_cm", hips[:-1].mean()), ("hip_travel_cm", np.ptp(hips)), ("hip_speed_cm_s", speed(hips)),
                           ("head_travel_cm", np.ptp(head)), ("tilt_range_deg", np.ptp(tilt)), ("tilt_deg_s", speed(tilt)),
                           ("lean_deg", np.degrees(np.arctan2(up[:, 0], up[:, 2])).mean())):
            out[key] = round(float(value), 3)
        return out

    def move(self, turn, at, side: str, planted) -> dict:
        """How she catches her weight on the foot of `side`: hips, knee, knee over foot, and how far apart both feet stand."""
        rig, n = self.rig, len(turn) - 1
        joint = lambda k: at[:, rig.index[k]]
        hip, knee, ankle = (joint(f"{k}_{side}") for k in ("thigh", "calf", "foot"))
        flex, line = angle(knee - hip, ankle - knee), unit(ankle - hip)
        out = (knee - hip) - ((knee - hip) * line).sum(1, keepdims=True) * line
        toes = turn[:, rig.index[f"foot_{side}"]] @ (rig.offset(f"foot_{side}", f"ball_{side}") * [1., 1., 0.])
        heading = lambda v: np.degrees(np.arctan2(v[:, 1], v[:, 0]))
        off = np.abs((heading(out) - heading(toes) + 180.) % 360. - 180.)
        share = np.arange(n + 1) / n
        start, end = next(w for w in planted[side] if w[0] > .05)
        stands = (share >= start) & (share <= end)
        bent = stands & (flex > 24.)  # a straighter knee points nowhere
        both = np.linalg.norm((joint("ball_l") - joint("ball_r"))[:, :2], axis=1)
        down = lambda s: np.any([(share >= a) & (share <= b) for a, b in planted[s]], 0)
        apart = both[down("l") & down("r") & (share >= start)]
        found = {"hips_low_cm": joint("pelvis")[:, 2].min(), "brake_knee_deg": flex[stands].max(),
                 "brake_step_deg": np.abs(np.diff(flex))[stands[1:]].max(), "knee_off_foot_deg": off[bent].max(),
                 "stance_cm": apart.max() if len(apart) else 0.}
        return {k: round(float(v), 3) for k, v in found.items()}

    def ankle_stretch(self, turn, at, side: str, contacts) -> float:
        """Largest stretch in the swinging ankle. Use the same edges over 0.5 mm as the sandal weight check."""
        v = self.body.v
        here = (v[:, 2] < 30.) & (v[:, 1] * (1. if side == "l" else -1.) > 0.)
        tri = self.body.tri[here[self.body.tri].all(1)]
        ends = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]])
        rest = np.linalg.norm(v[ends[:, 0]] - v[ends[:, 1]], axis=1)
        ends, rest = ends[rest > .05], rest[rest > .05]
        phase = np.linspace(0., 1., len(turn))
        free = np.ones(len(turn), bool)
        for a, b in contacts:
            free &= (phase < a - 1e-6) | (phase > b + 1e-6)
        worst = 1.
        for key in np.flatnonzero(free):
            posed = self.body.pose(turn[key], at[key])
            length = np.linalg.norm(posed[ends[:, 0]] - posed[ends[:, 1]], axis=1)
            worst = max(worst, float((length / rest).max()))
        return worst

    def contact(self, turn, world, side: str, windows, floor) -> tuple[float, float | None, float]:
        """How far a planted ball drifts, the lowest point of the sole while planted, and the lowest point in the whole clip."""
        n, sole = len(turn) - 1, self.soles[side]
        ankle, ball = (world[:, self.rig.index[f"{k}_{side}"]] for k in ("foot", "ball"))
        foot, toes = turn[:, self.rig.index[f"foot_{side}"]], turn[:, self.rig.index[f"ball_{side}"]]
        pad = ball + toes @ (np.array([sole.ball[0], sole.ball[1], sole.lift]) - sole.ball)
        tip = ball + toes @ (sole.toe - sole.ball)
        heel = ankle + foot @ (sole.heel - sole.ankle)
        every = np.minimum(np.minimum(pad[:, 2], tip[:, 2]), heel[:, 2])
        drift, low = 0., 9.
        for w0, w1 in windows:
            frames = np.arange(int(np.ceil(w0 * n - 1e-6)), int(np.floor(w1 * n + 1e-6)) + 1)
            if len(frames) < 2:
                continue
            ground = floor(side, w0) if floor else 0.
            # The ball of the foot is the contact that has to stay still. Compare with its place while flat.
            spot = np.median(pad[frames], 0)
            drift = max(drift, float(np.linalg.norm(pad[frames][:, :2] - spot[:2], axis=1).max()))
            low = min(low, float(every[frames].min()) - ground)
        return drift, low if low < 9 else None, float(every.min())

    def forearm_roll(self, turn, side: str) -> float:
        """Largest total twist in five consecutive 60 Hz intervals. Reversing cannot hide a snap."""
        elbow = "lowerarm_" + side
        axis = unit(self.rig.offset(elbow, "hand_" + side))
        arm = turn[:, self.rig.index[elbow]]
        roll = twist(arm[:-1].transpose(0, 2, 1) @ arm[1:], axis)
        return float(np.convolve(np.abs(roll), np.ones(5), mode="valid").max())

    def measure(self, name, turn, at, root, planted, fps=60, loop=False, speed=0., stride=0., steps_per_sec=0., floor=None,
                hand_step=3, rising=False) -> dict:
        """`planted` maps each side to frame windows as shares of the clip. `floor` gives the floor under a contact."""
        rig, n = self.rig, len(turn) - 1
        row = {"clip": name, "frames": n + 1, "seconds": round(n / fps, 4), "loop": loop}
        if loop:
            row["closure_cm"] = float(np.linalg.norm(at[-1] - at[0], axis=1).max())
            # From the skew part, because an arc cosine near zero turns rounding in the file into a tenth of a degree.
            row["closure_deg"] = float(np.degrees(np.linalg.norm(log(np.swapaxes(turn[0], -1, -2) @ turn[-1]), axis=1)).max())
            a, b = at[1] - at[0], at[-1] - at[-2]
            inner = np.diff(at, 2, axis=0) * fps
            row["velocity_jump_cm_s"] = float(np.linalg.norm(a - b, axis=1).max() * fps)
            row["velocity_step_inside_cm_s"] = float(np.linalg.norm(inner, axis=2).max())
            if stride:
                row["stride_cm"], row["speed_cm_s"], row["steps_per_sec"] = stride, stride / (n / fps), 2. * fps / n
        world = at + root[:, None]
        for s in "lr":
            hip, knee, ankle = (world[:, rig.index[f"{k}_{s}"]] for k in ("thigh", "calf", "foot"))
            flex = angle(knee - hip, ankle - knee)
            row[f"knee_{s}_deg"] = [float(flex.min()), float(flex.max())]
            row[f"knee_{s}_snap_deg"] = float(np.abs(np.diff(flex, 2)).max())
            arm = [world[:, rig.index[f"{k}_{s}"]] for k in ("upperarm", "lowerarm", "hand")]
            bend = angle(arm[1] - arm[0], arm[2] - arm[1])
            row[f"elbow_{s}_deg"] = [float(bend.min()), float(bend.max())]
            if name in LONG_KICKS:
                row[f"swing_ankle_{s}_stretch"] = self.ankle_stretch(turn, at, s, planted[s])
            drift, low, lowest = self.contact(turn, world, s, planted[s], floor)
            row[f"swing_low_{s}_cm"] = 0. if floor and rising else min(lowest, 0.)
            row[f"drift_{s}_cm"], row[f"sole_low_{s}_cm"] = drift, low
        for part, sides in self.arms(turn, at, range(0, n + 1, hand_step)).items():
            row[f"{part}_clear_cm"] = {s: [round(d, 2), f] for s, (d, f) in sides.items()}
        row["head_height_cm"] = [float(k) for k in (at[:, rig.index["head"], 2].min(), at[:, rig.index["head"], 2].max())]
        row["pelvis_height_cm"] = [float(k) for k in (at[:, 1, 2].min(), at[:, 1, 2].max())]
        up = at[:, rig.index["neck_01"]] - at[:, rig.index["pelvis"]]
        row["trunk_lean_deg"] = float(np.degrees(np.arctan2(up[:, 0], up[:, 2])).mean())
        if loop and stride:
            row["shape"] = self.shape(turn, at, planted, stride)
        if name[:-1] in MOVES:
            row["move"] = self.move(turn, at, name[-1].lower(), planted)
        if name in ("JumpRunL", "JumpRunR"):
            row["forearm_roll_5_deg"] = [self.forearm_roll(turn, side) for side in "lr"]
        row["faults"] = faults(row, speed, steps_per_sec)
        return {k: ([round(q, 3) for q in v] if isinstance(v, list) and v and isinstance(v[0], float) else round(v, 3) if isinstance(v, float) else v)
                for k, v in row.items()}


def loop_faults(row: dict, speed: float, cadence: float) -> list[str]:
    """Where a loop does not close, or misses the speed and cadence asked of it."""
    out = [key for key in ("closure_cm", "closure_deg") if row[key] > LIMITS[key]]
    if row["velocity_jump_cm_s"] > max(LIMITS["velocity_cm_s"], 1.1 * row["velocity_step_inside_cm_s"]):
        out.append("velocity_jump")
    if speed and abs(row["speed_cm_s"] / speed - 1) > LIMITS["speed_share"]:
        out.append("speed")
    if cadence and abs(row["steps_per_sec"] / cadence - 1) > LIMITS["cadence_share"]:
        out.append("cadence")
    return out


def side_faults(row: dict, s: str) -> list[str]:
    """What the arm and leg of one side get wrong."""
    out = []
    if row[f"drift_{s}_cm"] > LIMITS["drift_cm"]:
        out.append(f"drift_{s}")
    if row[f"sole_low_{s}_cm"] is not None and row[f"sole_low_{s}_cm"] < LIMITS["sole_low_cm"]:
        out.append(f"sole_low_{s}")
    for joint in ("knee", "elbow"):
        low, high = row[f"{joint}_{s}_deg"]
        if low < LIMITS[f"{joint}_min_deg"] or high > LIMITS[f"{joint}_max_deg"]:
            out.append(f"{joint}_{s}")
    # During a stride the forearm must fold and open, even with the elbow held near the ribs.
    if "shape" in row and np.ptp(row[f"elbow_{s}_deg"]) < LIMITS["elbow_arc_min_deg"]:
        out.append(f"elbow_arc_{s}")
    if row[f"knee_{s}_snap_deg"] > LIMITS["knee_snap_deg"]:
        out.append(f"knee_snap_{s}")
    if row["clip"] in LONG_KICKS and row[f"swing_ankle_{s}_stretch"] > LIMITS["swing_ankle_stretch"]:
        out.append(f"swing_ankle_{s}")
    if row[f"swing_low_{s}_cm"] < LIMITS["swing_low_cm"]:
        out.append(f"swing_low_{s}")
    return out + [f"{part}_{s}" for part in ("hand", "forearm", "armlet") if row[f"{part}_clear_cm"][s][0] < LIMITS["hand_clear_cm"]]


def faults(row: dict, speed: float, cadence: float) -> list[str]:
    out = loop_faults(row, speed, cadence) if row["loop"] else []
    for s in "lr":
        out += side_faults(row, s)
    if row["clip"] in ("JumpRunL", "JumpRunR") and max(row["forearm_roll_5_deg"]) >= LIMITS["forearm_roll_5_deg"]:
        out.append("forearm_roll_5_deg")
    if "shape" in row:
        out += outside(row["shape"], {**SHAPE[""], **SHAPE.get(row["clip"], {})})
    if "move" in row:
        out += outside(row["move"], MOVES[row["clip"][:-1]])
    return out


def outside(found: dict, limits: dict) -> list[str]:
    """The names of the values that leave their limits. A value may hold one number per foot."""
    return [k for k, (least, most) in limits.items() if not all(least <= v <= most for v in np.atleast_1d(found[k]))]
