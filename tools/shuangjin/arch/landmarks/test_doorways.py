"""D4-DOOR-001 and SJ-04. Sweep every landmark door, first from the builders and then as exported.

BuiltDoorways needs nothing on disk but the survey. StagedDoorways reads Staging, so it fails until the leaves, the landmark
meshes and the placement table have been exported from the current source.
"""
import unittest
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from tools.shuangjin.arch import doors
from tools.shuangjin.arch.landmarks import doorways, stairways
from tools.shuangjin.arch.landmarks.build import NAMES

SLIDERS = {"teahouse": 7, "hall": 2}


class SlidingChecks:
    """Shared by the built and the exported doors."""

    def test_leaves_slide_clear_of_everything(self):
        for name, count in SLIDERS.items():
            found = [r for r in self.found[name] if r["variant"] == "Sliding"]
            self.assertEqual(len(found), count)
            for r in found:
                with self.subTest(door=r["id"]):
                    self.assertEqual((r["contact"], r["crossed"]), ([], []))
                    self.assertGreater(min(r["back"], r["front"]), .004, "the leaf scrapes a wall, post or frame")

    def test_open_door_admits_a_loaded_porter(self):
        for name in SLIDERS:
            for r in self.found[name]:
                if r["variant"] == "Sliding":
                    with self.subTest(door=r["id"]):
                        self.assertEqual(r["blocked"], [])
                        self.assertGreater(r["clears"], .01, "the parked leaf stands in its own opening")

    def test_closed_leaves_lap_the_opening(self):
        # Without a lap the court saw straight into the hall at both jambs and over the doors.
        for name in SLIDERS:
            for r in self.found[name]:
                if r["variant"] == "Sliding":
                    with self.subTest(door=r["id"]):
                        self.assertGreater(min(r["cover"]), .02, "light passes round the closed leaf")


class SwingChecks:
    """All 32 hinged pairs, through their full arc and including the threshold under the leaf."""

    def test_pairs_swing_clear_of_everything(self):
        pairs = [r for rows in self.found.values() for r in rows if r["variant"] != "Sliding"]
        self.assertEqual(len(pairs), 32)
        for r in pairs:
            with self.subTest(door=r["id"]):
                self.assertEqual(r["contact"], [], r["reach"])

    def test_open_pair_admits_a_loaded_porter(self):
        for rows in self.found.values():
            for r in rows:
                if r["variant"] != "Sliding":
                    with self.subTest(door=r["id"]):
                        self.assertEqual(r["blocked"], [])


class BuiltDoorways(SlidingChecks, SwingChecks, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        names = sorted(NAMES, key=("teahouse", "guildhall", "customs").__contains__, reverse=True)      # longest first
        with ProcessPoolExecutor(4) as ex:
            done = dict(zip(names, ex.map(doorways.measured, names)))
        cls.leaves = doorways.built_leaves()
        cls.places, cls.found = {n: d[0] for n, d in done.items()}, {n: d[1] for n, d in done.items()}

    def test_original_layout_is_caught(self):
        # A pair hung in the middle of its wall, as all were at first, digs into both jambs.
        row, = [r for r in self.places["customs"]["doors"] if r["id"] == "D3-01_InteriorDoor_02"]
        r, = doorways.survey({**self.places["customs"], "doors": [dict(row, at=[row["at"][0], row["at"][1] + 10.8, row["at"][2]])]}, self.leaves)
        self.assertEqual(r["contact"], ["SM_CustomsHouse_Interior"])
        # The first rows hung every leaf on x = 7.30 or 5.10 and sent Inn1 north into the gallery post.
        now = [r for r in self.places["teahouse"]["doors"] if r["variant"] == "Sliding"]
        old = [dict(r, at=[r["at"][0] + 6, *r["at"][1:]], slide=-1 if "Upper" in r["id"] else 1) for r in now]
        found = {r["id"]: r for r in doorways.survey({**self.places["teahouse"], "doors": old}, self.leaves)}
        for name, r in found.items():
            self.assertEqual(r["contact"], ["SM_GrandTeahouse_Interior"], name)
        self.assertGreater(found["D4-01_UpperDoor_02"]["depth"], .06)       # right through the post

    def test_handles_lead_the_closing_leaf(self):
        irons = {}
        for m in doors.leaves():
            if m.name.startswith("SM_Door_Slide_"):
                ids = [i for f, k in zip(m.faces, m.fmat) if m.slots[k] == "Iron" for i in f]
                irons[m.name] = np.vstack(m.v)[ids][:, 0]
        for name in SLIDERS:
            for r in self.places[name]["doors"]:
                if r["variant"] == "Sliding":
                    self.assertTrue((irons[r["leaf"]] * r["slide"] < 0).all(), r["id"])
        south, north = (r for r in self.places["hall"]["doors"])
        self.assertNotEqual(south["leaf"], north["leaf"])
        # both hall handles stand within 10 cm of the meeting line in the middle of the opening
        for r in (south, north):
            self.assertLess(np.abs(r["at"][1] + 1600 + irons[r["leaf"]] * 100).max(), 10)

    def test_lattice_shows_on_both_faces(self):
        # Seen from the paper side a leaf was a blank sheet, and the actor turns that side of every second leaf to the street.
        found = 0
        for m in doors.leaves():
            if "Paper_Window" not in m.slots:
                continue
            found += 1
            pick = lambda slot: doorways.triangles([f for f, k in zip(m.faces, m.fmat) if m.slots[k] == slot], np.vstack(m.v))
            paper, wood = pick("Paper_Window"), pick("Timber_Dark")
            x0, z0, x1, z1 = *paper.min((0, 1))[[0, 2]], *paper.max((0, 1))[[0, 2]]
            # drop the stiles, rails and the board, which stand in front on both faces anyway
            bars = wood[(np.ptp(wood[..., 1], axis=1) < .03) & (wood[..., 0].min(1) > x0 - .02) & (wood[..., 0].max(1) < x1 + .02)
                        & (wood[..., 2].min(1) > z0 - .02) & (wood[..., 2].max(1) < z1 + .02)]
            views = []
            for side in (-1, 1):
                front = (paper[..., 1] * side).max()
                views.append(stairways.draw(bars[(bars[..., 1] * side).min(1) > front][..., [0, 2, 1]], -1, 1, (x0, z0, x1, z1), .004))
            for view in views:
                self.assertGreater(view.mean(), .1, f"{m.name} shows blank paper on one face")
            # the strips on the back follow the bars on the front
            self.assertGreater((views[0] & views[1]).sum() / min(v.sum() for v in views), .9, m.name)
        self.assertEqual(found, 9)

    def test_hinged_pairs_mirror_their_rings(self):
        # The actor turns the second leaf by 180 degrees, so a ring near the free edge is enough.
        for m in doors.leaves():
            if "_Slide_" in m.name or "_Shutter_" in m.name:
                continue
            width = np.vstack(m.v)[:, 0].max()
            ids = [i for f, k in zip(m.faces, m.fmat) if m.slots[k] == "Iron" for i in f]
            p = np.vstack(m.v)[ids]
            ring = p[np.abs(p[:, 1]) > .0555]       # prouder than the nail heads
            self.assertGreater(len(ring), 0, m.name)
            self.assertGreater(ring[:, 0].min(), width - .25, m.name)


class StagedDoorways(SlidingChecks, SwingChecks, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        leaves = doorways.staged_leaves()
        cls.found = {n: doorways.survey(doorways.staged(i), leaves) for n, i in doorways.LOTS.items()}


if __name__ == "__main__":
    unittest.main()
