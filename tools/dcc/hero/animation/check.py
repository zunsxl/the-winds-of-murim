"""Measure finished clips: timing, loop closure, planted drift, sole height, joint limits, cadence, stride and hand clearance.

Everything is measured from joint transforms and the skinned mesh, so the same code judges a clip in memory and the
transforms read back from an exported FBX.
"""
from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree

from rig import Rig, log, unit

LIMITS = {"drift_cm": 1.5, "sole_low_cm": -.8, "swing_low_cm": -1.5, "closure_cm": .05, "closure_deg": .1, "velocity_cm_s": 25., "knee_min_deg": 3.,
          "elbow_min_deg": 5., "knee_max_deg": 150., "elbow_max_deg": 140., "hand_clear_cm": .0, "speed_share": .03,
          "cadence_share": .05, "knee_snap_deg": 22.}


def angle(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.degrees(np.arccos(np.clip((unit(a) * unit(b)).sum(-1), -1., 1.)))


class Checker:
    def __init__(self, rig: Rig, body, soles):
        self.rig, self.body, self.soles = rig, body, soles
        group = lambda *keys: [i for i, n in enumerate(rig.names) if any(k in n for k in keys)]
        def owned(joints, least):
            return (body.weight * np.isin(body.joint, joints)).sum(1) > least
        fingers = ("index", "middle", "ring", "pinky", "thumb")
        self.hand, self.trunk = {}, None
        for s in "lr":
            joints = [i for i in group("hand_", *fingers) if rig.names[i].endswith("_" + s) and "ik_" not in rig.names[i]]
            self.hand[s] = np.flatnonzero(owned(joints, .9))[::5]
        # Hips, thighs, trunk and everything that hangs on them: jewellery and long hair included.
        trunk = [i for i in group("pelvis", "spine", "thigh", "head", "neck")]
        self.trunk = np.flatnonzero(owned(trunk, .75))
        corner = body.v[body.tri]
        self.face_of = body.tri
        self.front, self.back = {}, {}
        for s, sign in (("l", 1.), ("r", -1.)):
            foot = (body.v[:, 1] * sign > 0) & (np.abs(body.v[:, 1]) < 18.) & (body.v[:, 2] < 1.1)
            self.front[s] = np.flatnonzero(foot & (body.v[:, 0] > 7.))
            self.back[s] = np.flatnonzero(foot & (body.v[:, 0] < 0.))

    def normals(self, v: np.ndarray) -> np.ndarray:
        t = self.body.tri
        n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
        out = np.zeros_like(v)
        for k in range(3):
            for axis in range(3):
                out[:, axis] += np.bincount(t[:, k], n[:, axis], len(v))
        return unit(out)

    def hands(self, turn, at, frames) -> dict:
        """Least signed distance in centimetres from each hand to the hips, trunk, thighs, hair and jewellery."""
        least = {"l": (99., 0), "r": (99., 0)}
        for f in frames:
            v = self.body.pose(turn[f], at[f])
            n = self.normals(v)
            tree = cKDTree(v[self.trunk])
            for s in "lr":
                p = v[self.hand[s]]
                far, near = tree.query(p, k=4)
                q = self.trunk[near]
                side = np.einsum("pkj,pkj->pk", p[:, None] - v[q], n[q])
                inside = (side < 0).all(1) & (far[:, 0] < 6.)
                d = np.where(inside, -far[:, 0], far[:, 0])
                if d.min() < least[s][0]:
                    least[s] = (float(d.min()), int(f))
        return least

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
            row["stride_cm"], row["speed_cm_s"], row["steps_per_sec"] = stride, stride / (n / fps), 2. * fps / n
        world = at + root[:, None]
        for s in "lr":
            hip, knee, ankle, ball = (world[:, rig.index[f"{k}_{s}"]] for k in ("thigh", "calf", "foot", "ball"))
            flex = angle(knee - hip, ankle - knee)
            row[f"knee_{s}_deg"] = [float(flex.min()), float(flex.max())]
            row[f"knee_{s}_snap_deg"] = float(np.abs(np.diff(flex, 2)).max())
            arm = [world[:, rig.index[f"{k}_{s}"]] for k in ("upperarm", "lowerarm", "hand")]
            bend = angle(arm[1] - arm[0], arm[2] - arm[1])
            row[f"elbow_{s}_deg"] = [float(bend.min()), float(bend.max())]
            sole = self.soles[s]
            foot, toes = turn[:, rig.index[f"foot_{s}"]], turn[:, rig.index[f"ball_{s}"]]
            pad = ball + toes @ (np.array([sole.ball[0], sole.ball[1], sole.lift]) - sole.ball)
            tip = ball + toes @ (sole.toe - sole.ball)
            heel = ankle + foot @ (sole.heel - sole.ankle)
            drift, low, lift, flat_bend = 0., 9., 0., 0.
            every = np.minimum(np.minimum(pad[:, 2], tip[:, 2]), heel[:, 2])
            row[f"swing_low_{s}_cm"] = 0. if floor and rising else float(min(every.min(), 0.))
            for w0, w1 in planted[s]:
                frames = np.arange(int(np.ceil(w0 * n - 1e-6)), int(np.floor(w1 * n + 1e-6)) + 1)
                if len(frames) < 2:
                    continue
                ground = floor(s, w0) if floor else 0.
                # The ball of the foot is the contact that has to stay still. Compare with its place while flat.
                spot = np.median(pad[frames], 0)
                drift = max(drift, float(np.linalg.norm(pad[frames][:, :2] - spot[:2], axis=1).max()))
                low = min(low, float(np.minimum(np.minimum(pad[frames, 2], tip[frames, 2]), heel[frames, 2]).min()) - ground)
                for f in frames:
                    tilt = np.degrees(np.arccos(np.clip(foot[f, 2, 2], -1, 1)))
                    if tilt < 4.:
                        # The heel is skinned to the shin in the source rig, so it leaves the rigid foot when the ankle bends.
                        v = self.skin(turn[f], at[f], self.back[s]) + root[f]
                        rigid = ankle[f] + (self.body.v[self.back[s]] - sole.ankle) @ foot[f].T
                        off = np.linalg.norm(v - rigid, axis=1).max()
                        if off > lift:
                            lift = float(off)
                            row[f"heel_{s}_height_cm"] = [float(v[:, 2].min() - ground), float(v[:, 2].max() - ground)]
                        shin = turn[f, rig.index[f"calf_{s}"]]
                        flat_bend = max(flat_bend, float(np.degrees(np.arccos(np.clip(shin[:, 2] @ foot[f][:, 2], -1, 1)))))
            row[f"drift_{s}_cm"], row[f"sole_low_{s}_cm"] = drift, low if low < 9 else None
            row[f"heel_{s}_skin_error_cm"], row[f"ankle_{s}_bend_flat_deg"] = lift, flat_bend
        hands = self.hands(turn, at, range(0, n + 1, hand_step))
        row["hand_clear_cm"] = {s: [round(d, 2), f] for s, (d, f) in hands.items()}
        row["head_height_cm"] = [float(k) for k in (at[:, rig.index["head"], 2].min(), at[:, rig.index["head"], 2].max())]
        row["pelvis_height_cm"] = [float(k) for k in (at[:, 1, 2].min(), at[:, 1, 2].max())]
        up = at[:, rig.index["neck_01"]] - at[:, rig.index["pelvis"]]
        row["trunk_lean_deg"] = float(np.degrees(np.arctan2(up[:, 0], up[:, 2])).mean())
        row["faults"] = faults(row, speed, steps_per_sec)
        return {k: ([round(q, 3) for q in v] if isinstance(v, list) and v and isinstance(v[0], float) else round(v, 3) if isinstance(v, float) else v)
                for k, v in row.items()}

    def skin(self, turn, at, rows) -> np.ndarray:
        body = self.body
        shift = at - (turn @ self.rig.head[..., None])[..., 0]
        j, w = body.joint[rows], body.weight[rows]
        return np.einsum("vk,vkc->vc", w, np.einsum("vkij,vj->vki", turn[j], body.v[rows]) + shift[j])


def faults(row: dict, speed: float, cadence: float) -> list[str]:
    out = []
    if row["loop"]:
        for key, limit in (("closure_cm", "closure_cm"), ("closure_deg", "closure_deg")):
            if row[key] > LIMITS[limit]:
                out.append(key)
        if row["velocity_jump_cm_s"] > max(LIMITS["velocity_cm_s"], 1.1 * row["velocity_step_inside_cm_s"]):
            out.append("velocity_jump")
        if speed and abs(row["speed_cm_s"] / speed - 1) > LIMITS["speed_share"]:
            out.append("speed")
        if cadence and abs(row["steps_per_sec"] / cadence - 1) > LIMITS["cadence_share"]:
            out.append("cadence")
    for s in "lr":
        if row[f"drift_{s}_cm"] > LIMITS["drift_cm"]:
            out.append(f"drift_{s}")
        if row[f"sole_low_{s}_cm"] is not None and row[f"sole_low_{s}_cm"] < LIMITS["sole_low_cm"]:
            out.append(f"sole_low_{s}")
        for joint in ("knee", "elbow"):
            low, high = row[f"{joint}_{s}_deg"]
            if low < LIMITS[f"{joint}_min_deg"] or high > LIMITS[f"{joint}_max_deg"]:
                out.append(f"{joint}_{s}")
        if row[f"knee_{s}_snap_deg"] > LIMITS["knee_snap_deg"]:
            out.append(f"knee_snap_{s}")
        if row[f"swing_low_{s}_cm"] < LIMITS["swing_low_cm"]:
            out.append(f"swing_low_{s}")
        if row["hand_clear_cm"][s][0] < LIMITS["hand_clear_cm"]:
            out.append(f"hand_{s}")
    return out
