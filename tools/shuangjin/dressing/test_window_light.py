"""Check the sky patches against the actual Shuangjin rooms without starting Unreal."""
import math
import unittest
from unittest.mock import patch

from tools.shuangjin.common import frame
from tools.shuangjin.dressing import lampfit, shells, window_light


class WindowLightTest(unittest.TestCase):
    def test_diffuse_return_stays_between_walls_and_storeys(self):
        checked = 0
        for lot in frame.load_city()["lots"]:
            for room in shells.published().get(lot["id"], {}).get("rooms", []):
                direct = window_light.choose(lot, room)
                if not direct or not (row := window_light.reflected(lot, room, direct)):
                    continue
                checked += 1
                with self.subTest(room=room["id"]):
                    actual, x, y, z = lampfit.room_of(lot, row)
                    self.assertEqual(actual["id"], room["id"])
                    self.assertFalse(row["shadow"])
                    self.assertGreater(row["diffuse"], 0)
                    yaw, pitch, outer = row["cone"]
                    yaw, pitch, outer = map(math.radians, (yaw - lot["yaw"], pitch, outer))
                    axis = (math.cos(yaw) * math.cos(pitch), math.sin(yaw) * math.cos(pitch), math.sin(pitch))
                    a, b, c, d = room["rect"]
                    h = z - room["floor"]
                    for component, low, high in zip(axis, (x - a, y - b, h + .34 if room["storey"] else math.inf),
                                                    (c - x, d - y, room["ceiling"] - h + .34)):
                        # Project the furthest ray onto each of the six room normals.
                        for dot, bound in ((-component, low), (component, high)):
                            reach = row["radius"] / 100
                            if dot < math.cos(outer):
                                reach *= dot * math.cos(outer) + math.sqrt(1 - dot ** 2) * math.sin(outer)
                            self.assertLess(reach, bound)
        self.assertGreater(checked, 400)

    def check_opening(self, room, rooms, x, y, h):
        sources = []
        for opening in room["openings"]:
            if opening["kind"] not in ("window", "counter") or not opening["sill"] < h < opening["head"]:
                continue
            # The source sits on the aperture centreline, including across the
            # deep east reveal of the Customs House (50 cm plus 16 cm inset).
            axis = 0 if opening["side"] in "NS" else 1
            if abs(opening["at"][axis] - (x, y)[axis]) < .001 and math.dist((x, y), opening["at"]) < .67:
                sources.append(opening)
        source, = sources
        for other in rooms:
            if other["storey"] == room["storey"] and not lampfit.outdoors(other):
                self.assertFalse(any(o["at"] == source["at"] and o["side"] != source["side"] for o in other["openings"]))
        return .09 if source["paper"] else .15

    def test_only_exterior_openings_and_stairs_guide_the_patch(self):
        lot = dict(id="A", e=225, s=275, floor=3, yaw=31, family="house")
        window = dict(kind="window", at=[0, -3], side="N", paper=False, sill=1, head=2.4)
        counter = dict(window, at=[0, 3], side="S", kind="counter")
        west = dict(window, at=[-4, 0], side="W", paper=True)
        stair = dict(kind="stair", at=[2.5, 2])
        door = dict(kind="door", at=[0, -3])
        room = dict(id="A1", floor=0, storey=0, ceiling=3.6, purpose="shop", rect=[-4, -3, 4, 3],
                    openings=[counter, west, door, stair, window])
        other = dict(room, id="A2", rect=[-4, -6, 4, -3.2], purpose="gallery")
        with patch.object(shells, "published", return_value={"A": {"rooms": [room, other]}}):
            def local(row):
                return lampfit.local(lot, *frame.plan(*row["at"])[:2])

            # A clear window onto the gallery beats both paper and the counter.
            light = window_light.choose(lot, room)
            self.assertAlmostEqual(local(light)[1], -2.84, delta=.001)
            self.assertTrue(0 < light["cone"][0] - lot["yaw"] < 90)  # southeast to the stair
            other["purpose"] = "store"
            self.assertAlmostEqual(local(window_light.choose(lot, room))[0], -3.84, delta=.001)
            room["openings"].remove(west)
            self.assertAlmostEqual(local(window_light.choose(lot, room))[1], 2.84, delta=.001)
            room["openings"].remove(counter)
            self.assertIsNone(window_light.choose(lot, room))

    def test_every_cone_stays_in_its_room_and_reaches_the_floor(self):
        count = 0
        for lot in frame.load_city()["lots"]:
            rooms = shells.published()[lot["id"]]["rooms"]
            for room in rooms:
                light = window_light.choose(lot, room)
                if not light:
                    continue
                count += 1
                with self.subTest(room=room["id"]):
                    self.assertFalse(lampfit.outdoors(room) or room.get("openAir") or lot["family"] == "shed")
                    self.assertEqual((light["owner"], light["kind"], light["shadow"]), (lot["id"], "Window", False))
                    self.assertEqual(light["kelvin"], 9000)
                    actual, x, y, z = lampfit.room_of(lot, light)
                    self.assertEqual(actual["id"], room["id"])
                    h = z - room["floor"]
                    expected_lux = self.check_opening(room, rooms, x, y, h)
                    yaw, pitch, half = light["cone"]
                    self.assertTrue(0 < half <= -pitch < 90)
                    yaw, pitch, half = map(math.radians, (yaw - lot["yaw"], pitch, half))
                    reach = light["radius"] / 100
                    distance = h / -math.sin(pitch)
                    self.assertLess(distance, reach)
                    solid_angle = math.tau * (1 - math.cos(half))
                    floor_lux = light["lumens"] * .24 * h * (1 - (distance / reach) ** 4) ** 2 / (solid_angle * distance ** 3)
                    self.assertAlmostEqual(floor_lux, expected_lux, delta=.002)
                    a, b, c, d = room["rect"]
                    if room["storey"]:
                        for below in rooms:
                            e, f, g, j = below["rect"]
                            if below["storey"] < room["storey"] and max(a, e) < min(c, g) and max(b, f) < min(d, j):
                                self.assertGreater(z - reach, below["floor"] + below["ceiling"])
                    # Sample the outer rim after world rotation and serialization,
                    # including the narrow alcoves and oblique lots.
                    for step in range(24):
                        t = math.tau * step / 24
                        along = math.cos(half) * math.cos(pitch) - math.sin(half) * math.cos(t) * math.sin(pitch)
                        across = math.sin(half) * math.sin(t)
                        px = x + reach * (along * math.cos(yaw) - across * math.sin(yaw))
                        py = y + reach * (along * math.sin(yaw) + across * math.cos(yaw))
                        self.assertTrue(a < px < c and b < py < d)
        self.assertEqual(count, 783)
