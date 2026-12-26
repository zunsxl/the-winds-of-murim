"""AC-006: from SJ-03 the water has to read on the right while the bridge still cannot see the yard. Plain Python, no meshes."""
import copy
import unittest

import numpy as np

from tools.shuangjin.common import frame
from tools.shuangjin.infra import kit, walls
from tools.shuangjin.survey import ground

EYE = np.array([291., 259., 11.6])
HALF = {"Bank wall": .17, "Slip screen": .15}


def passes(city, o, targets, gate=261.3):
    """True for each target seen from o past both court walls: through the paired low windows or round their ends."""
    o, d = np.asarray(o, float), np.asarray(targets, float) - o
    free = np.ones(len(d), bool)
    panes = {"Bank wall": (277.35, gate, 271.25), "Slip screen": (271.8, 256.5, 270.)}
    for wall in city["walls"]:
        if wall["id"] in panes:
            e, s0, s1 = panes[wall["id"]]
            w = next(q for q in wall["openings"] if q["id"].startswith("SJ-03"))
            a, b = sorted(p[1] for p in (w.get("mesh_from", w["from"]), w.get("mesh_to", w["to"])))
            for face in (e - HALF[wall["id"]], e + HALF[wall["id"]]):
                t = (face - o[0]) / d[:, 0]
                s, z = o[1] + d[:, 1] * t, o[2] + d[:, 2] * t
                met = (t > 0) & (t < 1) & (s > s0) & (s < s1)
                free &= ~met | (s > a) & (s < b) & (z > w["sill"]) & (z < w["head"])
        elif wall["id"] in ("Court reveal", "Slip reveal") or wall["id"] == "Tile lane":
            for p, q in zip(np.array(wall["line"], float), np.array(wall["line"], float)[1:]):
                free &= ~crosses(o, d, p, q, wall["top"])
    # the rest of both walls has no opening on this side. 13.5 m is their lowest stepped head
    for wall in (w for w in city["walls"] if w["id"] in panes):
        line = np.array(wall["line"], float)
        for p, q in zip(line, line[1:]):
            if abs(p[0] - q[0]) > .01:
                free &= ~crosses(o, d, p, q, 13.5)
    return free


def crosses(o, d, p, q, top):
    de, ds = (q - p)[:2]
    den = d[:, 0] * ds - d[:, 1] * de
    with np.errstate(divide="ignore", invalid="ignore"):
        t = ((p[0] - o[0]) * ds - (p[1] - o[1]) * de) / den
        u = ((p[0] - o[0]) * d[:, 1] - (p[1] - o[1]) * d[:, 0]) / den
        return (t > 0) & (t < 1) & (u >= 0) & (u <= 1) & (o[2] + d[:, 2] * t < top)


class CourtViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = frame.load_city()

    def far(self, yaw, distance, height=0.):
        a = np.radians(yaw)
        return np.stack([EYE[0] + np.cos(a) * distance, EYE[1] + np.sin(a) * distance, np.full(len(a), height)], 1)

    def test_the_low_windows_show_the_water_up_to_the_far_shore_and_a_sail(self):
        """The heads used to cut off everything beyond 420 m: the brightest strip of water, the horizon and the junk."""
        yaw = np.linspace(152.0, 154.4, 25)
        for distance, height in ((255., 0.), (420., 0.), (900., 0.), (1500., 0.), (1611., 24.)):
            self.assertGreater(passes(self.city, EYE, self.far(yaw, distance, height)).mean(), .9, f"{distance} m")
        low = copy.deepcopy(self.city)
        for wall in low["walls"]:
            for w in wall.get("openings", ()):
                w["head"] = {"SJ-03-court": 11.39, "SJ-03-slip": 11.27}.get(w["id"], w["head"])
        self.assertLess(passes(low, EYE, self.far(yaw, 1500.)).mean(), .5)

    def test_neither_bridge_stop_sees_the_yard_through_them(self):
        yard = np.array([(282.5 + i, 247.5 + j, z) for i in range(18) for j in range(24) for z in (10.02, 11., 11.8)])
        for e, s, h in ((168.634, 344.902, 8.), (183., 388., 5.6)):
            for eye in (1.6, 2.2):
                seen = yard[passes(self.city, (e, s, h + eye), yard)]
                if len(seen):  # the ground may still stand between
                    t = np.linspace(.01, .995, 600)[:, None, None]
                    q = np.array([e, s, h + eye]) + (seen - (e, s, h + eye)) * t
                    seen = seen[~(ground.height(q[..., 0], q[..., 1]) > q[..., 2] + .02).any(0)]
                self.assertEqual(len(seen), 0, f"{len(seen)} points from E{e} at {eye} m, first {seen[:1]}")

    def test_the_bay_stays_off_the_way_and_under_the_coping(self):
        m = kit.Mesh("bay")
        cheek = next(w for w in self.city["walls"] if w["id"] == "Court reveal")
        walls.window_bay(m, walls.court_window(self.city, "SJ-03-court"), cheek, lambda p: 10.)
        v = np.vstack(m.v) * [1, -1, 1] + [225, 275, 0]
        self.assertGreater(v[v[:, 2] < 12.2, 0].min(), 276.)  # the 4 m way ends at E276
        self.assertGreater(v[:, 0].min(), 275.9)              # tile lips may lean over its edge above head height
        self.assertLess(v[:, 2].max(), 13.3)
        window = walls.court_window(self.city, "SJ-03-court")
        inside = (v[:, 1] > 265.5) & (v[:, 1] < 266.4) & (v[:, 2] > window["sill"]) & (v[:, 2] < window["head"])
        self.assertFalse(inside.any())


if __name__ == "__main__":
    unittest.main()
