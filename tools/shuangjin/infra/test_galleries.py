"""Check both gallery returns against the survey without opening a DCC or writing caches."""
import unittest
from unittest.mock import patch

import numpy as np

from tools.shuangjin.common import frame
from tools.shuangjin.infra import check, kit, works
from tools.shuangjin.survey import ground


class GalleryTests(unittest.TestCase):
    def test_drains_run_under_both_eaves_and_leave_the_crossings_open(self):
        survey = frame.load_city()
        covers = {c["id"]: c for c in survey["covers"]}
        channels = []
        sweep = kit.Mesh.sweep

        def record(mesh, profile, path, material, *args, **kwargs):
            ids = sweep(mesh, profile, path, material, *args, **kwargs)
            if material == "Stone_Step":
                channels.append(mesh.v[-1] * [1, -1, 1] + [225, 275, 0])
            return ids

        for name, gaps in (("West walk", [(256., 261.)]),
                           ("Tea gallery", [(224.3, 230.2), (240.4, 245.9)])):
            with self.subTest(gallery=name), patch.object(works, "save") as save, patch.object(kit.Mesh, "sweep", record):
                channels.clear()
                if name == "West walk":
                    works.west_walk()
                else:
                    works.tea_gallery(ground.height)
                cover = covers[name]
                cx = cover["e"] + cover["w"] / 2
                mesh = save.call_args.args[2]
                vertices = np.vstack(mesh.v) * [1, -1, 1] + [225, 275, 0]
                self.assertLessEqual(vertices[:, 2].max(), cover["top"])
                if name == "West walk":
                    eye, target = (np.array(survey["sightline"][k][:2]) for k in ("from", "to"))
                    dx, dy = target - eye
                    side = (vertices[:, :2] - eye) @ [-dy, dx] / np.hypot(dx, dy)
                    self.assertGreater(side.min(), survey["sightline"]["clear"])
                self.assertTrue(channels)
                tiles = [k for k, slot in enumerate(mesh.slots) if slot.startswith("Tile")]
                tiles = vertices[np.unique([v for f, k in zip(mesh.faces, mesh.fmat) if k in tiles for v in f])]
                for piece in channels:
                    e, s, _ = piece.T
                    # The lowest edge of the tiles overhead has to fall between the two rims, and the
                    # groove has to show: the flags underneath are uneven by about a centimetre.
                    side = np.sign(e.mean() - cx)
                    over = tiles[((tiles[:, 0] - cx) * side > 1.5) & (tiles[:, 1] > s.min()) & (tiles[:, 1] < s.max())]
                    drip = over[over[:, 2] < over[:, 2].min() + .01, 0]
                    self.assertGreater(drip.min(), e.min())
                    self.assertLess(drip.max(), e.max())
                    invert = piece[np.argsort(abs(e - e.mean()))[:4]]
                    self.assertGreater((invert[:, 2] - ground.height(*invert[:, :2].T)).min(), .012)
                    self.assertLess((piece[:, 2] - ground.height(np.clip(e, 270., 281.99) if name == "West walk" else e, s)).max(), .07)
                    self.assertGreater(np.ptp(s), np.ptp(e))
                    self.assertTrue(all(s.max() <= a or s.min() >= b for a, b in gaps))
                    if name == "West walk":
                        self.assertLessEqual(max(e.max(), drip.max()), next(c["e"] for c in survey["courts"] if c["id"] == "Practice"))
                for sign in (-1, 1):
                    edge = [p for p in channels if (p[:, 0].mean() - cx) * sign > 0]
                    self.assertGreater(sum(np.ptp(p[:, 1]) for p in edge), .65 * cover["d"])

    def test_west_gable_covers_the_ties_and_stops_short_of_the_north_wall(self):
        city = frame.load_city()
        walk = next(c for c in city["covers"] if c["id"] == "West walk")
        wall = next(w for w in city["walls"] if w["id"] == "Court north wall west")
        with patch.object(works, "save") as save:
            works.west_walk()
        vertices = np.vstack(save.call_args.args[2].v) * [1, -1, 1] + [225, 275, 0]
        e, s, z = vertices.T
        # The wall coping projects 8 cm past the wall end towards the public lane.
        e0, s0 = wall["line"][0][:2]
        ends = s[(e > e0 - .08) & (z > walk["floor"][0] + 2.4)]
        self.assertGreater(ends.min(), s0 + wall["thickness"] / 2 + .01)
        # Both ridge finials stay in the drawn length. The eaves still protect every tie.
        roof = s[z > walk["floor"][0] + 2.4]
        self.assertGreaterEqual(roof.min(), walk["s"])
        self.assertLessEqual(roof.max(), walk["s"] + walk["d"])
        over_lane = (e > walk["e"]) & (e < walk["e"] + walk["w"]) & (z > walk["floor"][0] + 2.4)
        ties = s[np.isclose(z, z[over_lane].min())]
        self.assertLess(ends.min(), ties.min())
        self.assertGreater(ends.max(), ties.max())

    def test_both_galleries_clear_the_walk_under_the_drawn_ridge(self):
        for cover in frame.load_city()["covers"]:
            with self.subTest(cover["id"]), patch.object(works, "save") as save:
                works.west_walk() if cover["id"] == "West walk" else works.tea_gallery(ground.height)
                faces = check.cover_faces(save.call_args.args[2])
                low, ridge = check.cover_section(cover, faces, ground.height)
                self.assertGreaterEqual(low, 3.2 if cover["id"] == "West walk" else cover["clear"])
                self.assertLessEqual(ridge, cover["top"])

    def test_beam_falling_across_either_edge_is_checked_at_the_edge(self):
        cover = next(c for c in frame.load_city()["covers"] if c["id"] == "West walk")
        # Original first tie. Nine evenly spaced samples per edge gave 3.204 m.
        for sign in (-1, 1):
            a, b = 280 + sign * (1.90 * 10 / 12), 280 + sign * 1.425
            face = np.array([[[a, 247.416, 13.158], [a, 247.284, 13.158], [b, 247.284, 13.231575]]])
            low, _ = check.cover_section(cover, face, ground.height)
            self.assertAlmostEqual(low, 3.19672368, places=6)
            with patch.object(check, "FAILED", []) as failed, patch("builtins.print"):
                check.say_cover(cover, face, ground.height)
                self.assertEqual(len(failed), 1)

    def test_end_of_the_walk_can_cut_through_the_middle_of_a_face(self):
        cover = next(c for c in frame.load_city()["covers"] if c["id"] == "West walk")
        # The two corners of the entrance are strictly inside this triangle.
        face = np.array([[[277., 246., 13.], [283., 246., 13.], [280., 260., 14.4]]])
        low, ridge = check.cover_section(cover, face, ground.height)
        self.assertAlmostEqual(low, 3.1)
        self.assertAlmostEqual(ridge, 14.4)

    def test_tea_gallery_checks_the_start_of_the_fall(self):
        cover = next(c for c in frame.load_city()["covers"] if c["id"] == "Tea gallery")
        # Each corner clears 3.4 m. At S218 the floor starts descending faster than the timber.
        face = np.array([[[291.4, 216., 14.21], [293.6, 216., 14.21], [292.5, 222., 14.15]]])
        low, _ = check.cover_section(cover, face, ground.height)
        self.assertAlmostEqual(low, 3.39)

    def test_each_cover_needs_its_own_surveyed_height_and_only_the_west_walk_may_be_lower(self):
        self.assertEqual({k: v[0] for k, v in check.LOWER.items()}, {"West walk": 3.2})
        self.assertIn("O-3", check.LOWER["West walk"][1])
        flat = lambda e, s: np.full(len(e), 10.)  # noqa: E731
        for name, clear, beam, passed in (("Tea gallery", 3.4, 13.21, False), ("Tea gallery", 3.4, 13.39, False),
                                          ("Tea gallery", 3.4, 13.41, True), ("Tea gallery", 3.6, 13.44, False),
                                          ("A later walk", 3.4, 13.21, False), ("A later walk", 2.8, 12.9, True),
                                          ("West walk", 3.4, 13.19, False), ("West walk", 3.4, 13.21, True)):
            cover = {"id": name, "e": 0., "s": 0., "w": 3., "d": 9., "top": 14., "clear": clear}
            with self.subTest(name, beam=beam), patch.object(check, "FAILED", []) as failed, patch("builtins.print") as said:
                check.say_cover(cover, np.array([[1.4, 4., beam], [1.4, 4., 13.9], [1.4, 4., 10.05]]), flat)
                self.assertEqual(not failed, passed)
                self.assertEqual("owner decision O-3" in said.call_args_list[0].args[0], name == "West walk")
        cover = {"id": "Walk", "e": 0., "s": 0., "w": 3., "d": 9., "top": 14., "clear": 3.4}
        with patch.object(check, "FAILED", []) as failed, patch("builtins.print"):
            check.say_cover(cover, np.array([[1.4, 4., 14.2]]), flat)
            self.assertEqual(len(failed), 1)


if __name__ == "__main__":
    unittest.main()
