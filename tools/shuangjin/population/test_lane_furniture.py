"""East terrace furniture bindings, including the approach and the first steps after getting up."""
import unittest
from unittest.mock import patch

import numpy as np

from tools.shuangjin.population import lane_furniture as lane


class LaneFurniture(unittest.TestCase):
    def test_placed_furniture_is_reachable_and_rebuilds_the_runtime_table(self):
        table = lane.build()
        self.assertEqual(table, lane.OUTPUT.read_text(encoding="utf-8"))
        self.assertEqual(set(lane.SIDE), {17, 19, 170, 173, 174})
        self.assertEqual(table.count("FVector("), 6 * len(lane.SIDE))

    def test_meals_rest_on_the_near_boards_in_front_of_the_turned_torso(self):
        dining, setting = lane.dining_place, lane.meal_setting
        seats = {}

        def sit(person, *args):
            place = dining(person, *args)
            seats[person["id"]] = place[:2]
            return place

        def serve(who, facing, table, *args):
            bowl, sticks, yaw = setting(who, facing, table, *args)
            # 17 uses the low plank and the crosspiece. The others use the high plank.
            bowl_top, stick_top = (73.891, 74.030) if who == 17 else (74.163, 74.163)
            self.assertAlmostEqual(bowl[2] - table["at"][2] - 3.2, bowl_top, delta=.005)
            self.assertAlmostEqual(sticks[2] - table["at"][2] - .364, stick_top, delta=.005)
            np.testing.assert_allclose(lane.rotate([0, 1], yaw), lane.rotate([1, 0], facing))
            seat, base = seats[who]
            chest = base + np.clip(facing - base, -38, 38)
            angles = []
            for prop in (bowl, sticks):
                ahead, right = lane.rotate(np.subtract(prop[:2], seat[:2]), -chest)
                self.assertLess(np.hypot(ahead, right), 80)
                angles.append(np.degrees(np.arctan2(right, ahead)))
            self.assertLess(max(map(abs, angles)), 45 if who == 17 else 20)
            self.assertLess(*angles)  # bowl in the left hand and chopsticks in the right
            return bowl, sticks, yaw

        with patch.object(lane, "dining_place", sit), patch.object(lane, "meal_setting", serve):
            lane.build()

    def test_meals_must_clear_the_table_edge_seams_and_other_things(self):
        for offsets, reason in (((31.5, 35.56), "overhangs"), ((26.5, 34), "uneven boards"),
                                ((0, 35.56), "SM_Cloth_Patched"), ((26.5, 28), "meal of 17")):
            with self.subTest(reason), patch.dict(lane.SETTING, {17: offsets}):
                with self.assertRaisesRegex(ValueError, reason):
                    lane.build()

    def test_two_members_of_a_household_cannot_take_the_same_stool(self):
        with patch.dict(lane.SIDE, {173: lane.SIDE[17]}):
            with self.assertRaisesRegex(ValueError, "share the same SM_Stool_Drum"):
                lane.build()

    def test_backwards_overhanging_and_blocked_seats_fail(self):
        for setting, reason in (((180, 0, (84, -14)), "facing away"),
                                ((-53, 20, (84, -14)), "off the drum"),
                                ((0, 0, (84, -14)), "meets table"),
                                ((-53, 10, (-84, -14)), "approach crosses")):
            with self.subTest(reason), patch.dict(lane.DINING, {17: setting}):
                with self.assertRaisesRegex(ValueError, reason):
                    lane.build()

    def test_housemates_can_eat_together_and_leave_their_loads_clear(self):
        places = []
        original = lane.dining_place

        def record(person, lot, drum, table, table_mesh, facts, scale):
            place = original(person, lot, drum, table, table_mesh, facts, scale)
            if person["household"] == "D5-21":
                seat, yaw, feet, by = place
                # TakeOff in resident_moves/moves.py sets the load 14 ahead and 47 to the free side.
                load = by + scale * lane.rotate([14, -47], yaw)
                path = np.linspace(feet, by, 100)
                self.assertGreater(np.linalg.norm(path - load, axis=1).min(), 40)
                places.append(np.vstack((seat[:2], path, load)))
            return place

        with patch.object(lane, "dining_place", record):
            lane.build()
        grower, porter = places
        gaps = np.linalg.norm(grower[:, None] - porter, axis=2)
        self.assertGreater(gaps.min(), 2 * lane.RADIUS_CM)

    def test_bed_with_open_side_turned_to_the_wall_fails(self):
        def turned(person, item, yaw, facts, scale):
            return pose(person, item, yaw + 180, facts, scale)

        pose = lane.pose
        with patch.object(lane, "pose", turned):
            with self.assertRaisesRegex(ValueError, "blocked last steps"):
                lane.build()

    def test_approach_must_be_clear_even_before_ignoring_the_bed(self):
        def too_close(person, item, yaw, facts, scale):
            feet, _ = pose(person, item, yaw, facts, scale)
            return feet, feet

        pose = lane.pose
        with patch.object(lane, "pose", too_close):
            with self.assertRaisesRegex(ValueError, "no clear route"):
                lane.build()

    def test_scaled_stance_and_seated_hip_measurement(self):
        facts = dict(feetCm=[-2, 1], bedCm=[-71, -18], seatBackCm=40)
        item = dict(mesh="SM_Bed_Plank", at=[55, 20, 80])
        feet, _ = lane.pose({"id": 17}, item, 90, facts, 1.03)
        np.testing.assert_allclose(feet, [55 - 17 * 1.03, 20 + 73 * 1.03])
        quilt = lane.quilt_vertices()
        self.assertAlmostEqual(lane.quilt_top(quilt, facts, 1), 58.51, places=2)
        self.assertAlmostEqual(lane.quilt_top(quilt, dict(facts, doze=True), 1), 57.31, places=2)
