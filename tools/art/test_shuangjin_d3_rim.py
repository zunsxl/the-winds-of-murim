"""Physical regression checks on the east walk's staged, placed FBXs (cm)."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / name) for name in ("art", "dcc", "city", "ue_import")]
from test_shuangjin_sites import (
    assert_sign_letters, assert_site_item_contact, catalog, feet, landscape, mesh,
    placements, sj, surface, terrain, triangles, world,
)


class EastWalk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = placements(3)
        cls.lots = {lot["id"]: lot for lot in sj.load_layout()["Lots"]}
        cls.road = dict(triangles(mesh(cls.plan["Street_D3"]["variant"])))
        cls.height = terrain()

    def test_signs_read_correctly_on_both_faces(self):
        # Atlas cells from the right (horizontal boards) or top (hanging cloth).
        for number, cells in enumerate(((8,), (0, 9), (8, 9), (10, 9), (15,)), 43):
            name = f"SM_Trade_Sign_{number}"
            self.assertEqual(self.plan[f"BLD_D3_{number + 16:03d}_Sign"]["variant"], name)
            assert_sign_letters(self, name, cells, vertical=number == 46)

    def test_floor_plates_meet_the_street(self):
        # End the check on the old kerb past the joint, even on the oblique
        # courier lane. Include the centre and both edges of a 200 cm strip.
        for number, length in enumerate((900, 640, 532, 768, 490), 59):
            key = f"BLD_D3_{number:03d}"
            edge = self.lots[key]["footprintCm"][0][1]
            x, run = np.meshgrid(np.linspace(-100, 100, 11), np.arange(54, length+1, 4))
            path = np.column_stack((x.ravel(), edge-run.ravel(), np.zeros(x.size)))
            points = world(path, self.plan[key])
            contact = landscape(self.height, points).max(axis=0)
            for kind, faces in self.road.items():
                with self.subTest(building=key, surface=kind):
                    floor = surface(faces, points, 60)
                    self.assertTrue(np.isfinite(floor).all(), "break in approach")
                    self.assertGreater(float(np.min(floor - contact)), 0, "exposed landscape")
                    profile = floor.reshape(x.shape)
                    self.assertLessEqual(float(np.max(np.abs(np.diff(profile, axis=0)))), 18.01)
                    self.assertLessEqual(float(np.max(np.abs(profile[0] - points[0, 2]))), 1)

    def test_treads_and_turns_have_full_support_and_headroom(self):
        for number in (60, 61, 63):
            key = f"BLD_D3_{number:03d}"
            lot = self.lots[key]
            name = self.plan[key]["variant"]
            start, end = sj.RIM_STAIRS[name]
            center = lot["footprintCm"][0][0] + 128
            # Sample all twenty rises between the stringers, as well as the
            # clear 2 m squares where a porter turns at each end of the flight.
            run = start + (end-start) * (np.arange(20)+.5) / 20
            ys = np.r_[start-214:start-13:20, run, end+16:end+217:20]
            zs = np.r_[np.zeros(11), np.arange(18, 361, 18), np.full(11, 360)]
            x, y = np.meshgrid(center + np.linspace(-100, 100, 21), ys)
            points = np.column_stack((x.ravel(), y.ravel(), np.repeat(zs, x.shape[1])))
            for kind, faces in triangles(mesh(name)):
                with self.subTest(kit=name, surface=kind):
                    floor = surface(faces, points, 1)
                    self.assertTrue(np.all(np.abs(floor - points[:, 2]) <= 1), "missing support")
                    # Invert the downward faces and test for a soffit below 320.
                    flip = (1, 1, -1)
                    reach = (points + (0, 0, 160)) * flip
                    intrusions = surface(faces[:, ::-1] * flip, reach, 159.99)
                    self.assertFalse(np.isfinite(intrusions).any(), "low soffit")

    def test_placed_trades_and_window_contacts(self):
        owners = {
            59: {10, 11, 12}, 60: {13, 14, 17, 18}, 61: {13, 14, 15, 16, 17, 18},
            62: {19}, 63: {20, 21, 22},
        }
        for number, expected in owners.items():
            key = f"BLD_D3_{number:03d}"
            rooms = [r for r in self.plan.values() if r["ownerId"] == key and r["spaceId"]]
            used = {r["variant"] for r in rooms}
            with self.subTest(building=key):
                self.assertFalse({f"SM_Int_Registry_{n}" for n in expected} - used)
                for row in rooms:
                    if row["variant"] in {f"SM_Int_Registry_{n}" for n in (11, 15, 17, 21)}:
                        assert_site_item_contact(self, row["id"], self.plan, self.height, self.road["visible"])
        for site in ("ManifestWindow_Receipt", "ManifestWindow_Twine", "AssayWindow_Bowl", "AssayWindow_Scoop"):
            with self.subTest(site=site):
                self.assertTrue(self.plan[site]["shelteredInterior"])
                assert_site_item_contact(self, site, self.plan, self.height, self.road["visible"])

    def test_manifest_slide_and_access(self):
        # A kit-mounted counter is installed by the site plan. Each shoe
        # seats on a different ledge. The moving board is 10 cm above zero.
        key = "BLD_D3_059"
        shell = self.plan[key]
        slide = self.plan["ManifestWindow_Slide"]
        self.assertEqual(slide["variant"], "SM_Int_Registry_23")
        self.assertEqual(slide["supportId"], key)
        self.assertTrue(slide["shelteredInterior"])
        self.assertEqual(catalog()[slide["variant"]]["spanCm"], [152, 44, 16])
        for item, cx, cy in (("Receipt", 258, -96), ("Twine", 258, 164)):
            prop = self.plan["ManifestWindow_" + item]
            self.assertEqual(prop["supportId"], slide["id"])
            station = world([[cx, cy-280, 0]], shell)[0]
            reach = np.linalg.norm(np.asarray(prop["locationCm"][:2]) - station[:2])
            self.assertLess(reach, 80, item)
        for kind, faces in triangles(mesh(shell["variant"])):
            with self.subTest(surface=kind):
                shell_faces = world(faces, shell)
                slide_faces = world(dict(triangles(mesh(slide["variant"])))[kind], slide)
                for center, half, z in ((16, 10, 0), (44, 4, 2)):
                    points = world([[center+x, y, z] for x in (-half, half) for y in (-20, 20)], slide)
                    sill = surface(shell_faces, points, 3)
                    bottom = -surface(slide_faces[:, ::-1] * (1, 1, -1), points * (1, 1, -1), .5)
                    np.testing.assert_allclose(sill, bottom, atol=.05)
                    np.testing.assert_allclose(sill, points[:, 2], atol=.05)

                # Probe the joints on the path from the aisle to the clerk's
                # end of the drawer, including the seam at local X = 176.
                local = [[x, y-280, 0] for x in range(0, 301, 4) for y in range(122, 207, 6)]
                samples = world(local, shell)
                deck = np.maximum(surface(shell_faces, samples, 5), surface(self.road[kind], samples, 5))
                np.testing.assert_allclose(deck, samples[:, 2], atol=1)
                self.assertTrue(np.all(deck > landscape(self.height, samples).max(axis=0)))

        # Keep an 84 cm wide standing strip between the drawer and the
        # furniture. Both stations connect to the reserved central aisle.
        yaw = np.deg2rad(shell["yawDeg"])
        c, s = np.cos(yaw), np.sin(yaw)
        axes = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
        for row in self.plan.values():
            if row["ownerId"] != key:
                continue
            for kind, faces in triangles(mesh(row["variant"])):
                if not len(faces):
                    continue
                local_faces = (world(faces, row) - shell["locationCm"]) @ axes + [0, 280, 0]
                lo, hi = local_faces.min(axis=1), local_faces.max(axis=1)
                for y in (-96, 164):
                    blocked = ((lo < [300, y+42, 212]) & (hi > [0, y-42, 1])).all(axis=1)
                    self.assertFalse(blocked.any(), (row["id"], kind, y))

    def test_fitted_runners(self):
        for number, n in ((59, 36), (61, 37), (63, 38)):
            key = f"BLD_D3_{number:03d}_Sp_01"
            name = f"SM_Trace_Wear_{n}"
            with self.subTest(room=key):
                match = [r for r in self.plan.values() if r["spaceId"] == key and r["variant"] == name]
                self.assertEqual(len(match), 1)
                self.assertTrue(match[0]["shelteredInterior"])
                self.assertFalse(mesh(name).collision_hulls)
                self.assertLessEqual(catalog()[name]["spanCm"][2], 1)
                # Indoor "Ground" is the timber floor. The backing strip
                # under the print shop also closes the joints between planks.
                pose = self.plan[match[0]["ownerId"]]
                rim = feet(match[0])
                for kind, faces in triangles(mesh(pose["variant"])):
                    deck = surface(world(faces, pose), rim, 5)
                    backing = surface(self.road[kind], rim, 5)
                    error = np.abs(rim[:, 2] - np.maximum(deck, backing))
                    self.assertLessEqual(float(np.max(error)), 1, kind)


if __name__ == "__main__":
    unittest.main()
