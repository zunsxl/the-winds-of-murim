"""Cross-check the shipped routes against the city census. No editor or local survey cache required."""
from __future__ import annotations

import hashlib
import json
import math
import unittest
from collections import Counter

import numpy as np
from scipy import sparse
from scipy.spatial import cKDTree

from tools.shuangjin.common.frame import ROOT, load_city, ue
from tools.shuangjin.navigation.dressing import clearance_boxes
from tools.shuangjin.navigation.places import flights, sample_line
from tools.shuangjin.navigation.survey import doors, residents, rooms

DATA = ROOT / "Content/Data/Footpaths"


def intersections(points, pairs, boxes):
    """Clip each line against nearby oriented boxes independently of the survey grid and runtime sweeps."""
    start, end = points[pairs].transpose(1, 0, 2)
    radius = np.linalg.norm(end - start, axis=1).max() / 2 + np.linalg.norm(boxes[:, 3:6], axis=1)
    nearby = cKDTree((start + end) / 2).query_ball_point(boxes[:, :3], radius)
    candidate = np.array([i for group in nearby for i in group], dtype=int)
    which = np.repeat(np.arange(len(boxes)), [len(group) for group in nearby])
    # FMath::LineBoxIntersection allows a 1 mm tolerance on the sides of the box.
    center, half = boxes[which, :3], boxes[which, 3:6] + .1
    yaw = np.radians(boxes[which, 6])
    c, s = np.cos(yaw), np.sin(yaw)

    def local(xyz):
        x, y, z = (xyz[candidate] - center).T
        return np.column_stack((c * x + s * y, -s * x + c * y, z))

    a, b = local(start), local(end)
    delta = b - a
    still = abs(delta) < 1.e-10
    direction = np.where(still, 1, delta)
    enter = np.where(still, 0, (-np.copysign(half, direction) - a) / direction).max(axis=1)
    leave = np.where(still, 1, (np.copysign(half, direction) - a) / direction).min(axis=1)
    hit = (np.maximum(enter, 0) <= np.minimum(leave, 1)) & ~(still & (abs(a) > half)).any(axis=1)
    return np.column_stack((candidate[hit], which[hit]))


class Footpaths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = load_city()
        cls.lots = {lot["id"]: lot for lot in cls.city["lots"]}
        cls.index = json.loads((DATA / "Index.json").read_bytes())
        cls.pages = sorted(DATA.glob("[0-9][0-9][0-9].json"))
        pages = [json.loads(f.read_bytes()) for f in cls.pages]
        cls.points = np.array([p for page in pages for p in page["points"]])
        cls.links = [link for page in pages for link in page["links"]]
        cls.boxes = np.array([row for page in pages for row in page["obstacles"]])
        cls.pairs = np.array([link[:2] for link in cls.links])
        cls.places = dict(p for page in pages for p in page["places"])
        a, b = cls.pairs.T
        cls.lengths = np.linalg.norm(cls.points[a] - cls.points[b], axis=1)
        one_way = sparse.csr_matrix((cls.lengths, (a, b)), shape=(len(cls.points),) * 2)
        cls.graph = one_way + one_way.T

    def goal(self, name):
        self.assertIn(name, self.places)
        return self.points[self.places[name]]

    def test_bound_pages_and_connected_network(self):
        self.assertEqual(self.index["schemaVersion"], 1)
        self.assertEqual(len(self.index["pages"]), len(self.pages))
        for i, path in enumerate(self.pages):
            raw = path.read_bytes()
            self.assertEqual(path.name, f"{i:03}.json")
            self.assertLessEqual(len(raw), 65536)
            self.assertEqual(hashlib.sha256(raw).hexdigest(), self.index["pages"][i])
            page = json.loads(raw)
            self.assertEqual((page["schemaVersion"], page["page"]), (1, i))
        self.assertEqual(self.index["pointCount"], len(self.points))
        self.assertEqual(self.index["linkCount"], len(self.links))
        self.assertEqual(self.index["placeCount"], len(self.places))
        self.assertEqual(self.index["obstacleCount"], len(self.boxes))
        self.assertLessEqual(self.lengths.max(), 800.01)
        self.assertTrue(np.isfinite(self.points).all() and (self.points[:, 2] > 0).all())
        self.assertEqual(len(self.points), len(np.unique(self.points, axis=0)))
        self.assertEqual(len(self.links), len(set(map(tuple, np.sort(self.pairs, axis=1)))))
        a, b = self.pairs.T
        self.assertTrue((a != b).all())
        self.assertEqual(sparse.csgraph.connected_components(self.graph, return_labels=False), 1)

    def test_every_room_on_its_own_storey(self):
        census = Counter()
        visited = set()
        blocks = list(rooms())
        self.assertEqual(len(blocks), 213)
        for block in blocks:
            lot = self.lots[block["lot"]]
            angle = math.radians(lot["yaw"])
            for room in block["rooms"]:
                name = room["id"]
                census[name[:2]] += 1
                point = self.goal(name)
                visited.add(self.places[name])
                dx, dy = point[:2] - ue(lot["e"], lot["s"])[:2]
                x = (dx * math.cos(angle) + dy * math.sin(angle)) / 100
                y = (dy * math.cos(angle) - dx * math.sin(angle)) / 100
                west, north, east, south = room["rect"]
                self.assertTrue(west < x < east and north < y < south, name)
                self.assertAlmostEqual(point[2], (block["floor"] + room["floor"]) * 100, delta=18.01, msg=name)
        self.assertEqual(census, dict(D1=19, D2=119, D3=307, D4=269, D5=226, D6=127))
        self.assertEqual(len(visited), 1067)

    def test_city_tables_match_the_plan_and_room_census(self):
        def table(name):
            for path in (ROOT / "Content/Data/Crossings").glob(f"SJ_{name}_D*.json"):
                yield from json.loads(path.read_bytes())["rows"]

        # The game's Spaces table has one entry per storey. The building plans subdivide these
        # into the individual rooms checked above, with measured heights instead of nominal ones.
        storeys = {(block["lot"], room["storey"]) for block in rooms() for room in block["rooms"]}
        self.assertEqual(len(storeys), 343)
        self.assertEqual(storeys, {(row["buildingId"], row["floor"]) for row in table("Spaces")})
        self.assertEqual({block["lot"] for block in rooms()}, {row["id"] for row in table("Lots")})
        self.assertEqual({door["id"] for door in doors()}, {row["doorId"] for row in table("Doors")})
        streets = {"LNK_" + row["id"] for row in self.city["streets"]}
        courts = {"HUB_" + row["id"] for row in self.city["courts"]}
        self.assertEqual(streets | courts, {row["id"] for row in table("Links") if row["kind"] not in ("air", "canal")})

    def test_public_roads_decks_and_working_edges(self):
        def check(name, target, radius):
            point = self.goal(name)
            self.assertLessEqual(math.dist(point[:2], target[:2]), radius + .01, name)
            self.assertAlmostEqual(point[2], target[2], delta=42.01, msg=name)

        self.assertEqual(len(self.city["streets"]), 98)
        for street in self.city["streets"]:
            for i, point in enumerate(sample_line(street["points"])):
                name = f"{street['id']}/{i}"
                radius = 265 if street["cart"] else 190
                check(name, point, 210 if name == "ST-47/0" else radius)
        self.assertEqual({x["id"] for x in self.city["crossings"]}, {"North", "South"})
        for bridge in self.city["crossings"]:
            prefix = f"bridge/{bridge['id']}"
            deck = list(sample_line(bridge["deck"], 300))
            for i, point in enumerate(deck):
                check(f"{prefix}/{i}", point, 260 if bridge["id"] == "North" else 150)
            length = sum(math.dist(a, b) for a, b in zip(deck, deck[1:]))
            route = sparse.csgraph.dijkstra(self.graph, indices=self.places[f"{prefix}/0"])
            self.assertLess(route[self.places[f"{prefix}/{len(deck) - 1}"]], length * 1.2, prefix)
        for pier in self.city["piers"]:
            for i, point in enumerate(sample_line(pier["line"])):
                check(f"pier/{pier['id'].replace(' ', '')}/{i}", point, 165)
        for square in self.city["courts"]:
            mid = ue(square["e"] + square["w"] / 2, square["s"] + square["d"] / 2, square["h"])
            check(f"court/{square['id']}", mid, 300)
        for person in residents():
            check(f"home/{person['key']}", person["feetCm"], 165)

    def test_public_routes_do_not_depend_on_a_way_through_a_building(self):
        # A break in a street can be hidden by cutting through a shop with two doors.
        # Remove the door links and check the whole public network a second time.
        outside = np.array([len(link) == 2 or link[2] == "cart" for link in self.links])
        a, b = self.pairs[outside].T
        streets = sparse.csr_matrix((self.lengths[outside], (a, b)), shape=self.graph.shape)
        _, component = sparse.csgraph.connected_components(streets, directed=False)
        start = component[self.places["bridge/North/0"]]
        for name, i in self.places.items():
            if name.startswith(("ST-", "bridge/", "pier/", "court/", "post/", "public/")):
                self.assertEqual(component[i], start, name)

    def test_sleeping_rooms_workplaces_and_public_stops_are_reachable(self):
        from tools.shuangjin.population.check import load
        people, jobs, beds, stops = load()
        self.assertEqual((len(people), len(beds), len(stops)), (250, 373, 102))
        for bed in beds:
            self.goal(bed["room"])
        for person in people:
            self.goal(person["room"] or f"post/{person['workplace']}")
        for stop in stops:
            if stop["lot"]:
                self.goal(stop["id"])
        for table, prefix, expected, radius in ((jobs, "post", 28, 125), (stops, "public", 44, 200)):
            outdoor = [row for row in table if not row["lot"]]
            self.assertEqual(len(outdoor), expected)
            for row in outdoor:
                point = self.goal(f"{prefix}/{row['id']}")
                self.assertLessEqual(math.dist(point[:2], row["atCm"][:2]), radius + .01, row["id"])
                self.assertAlmostEqual(point[2], row["atCm"][2], delta=42.01, msg=row["id"])

    def test_dry_public_stops_leave_room_at_the_quay_edge(self):
        stops = np.array([self.points[i, :2] for name, i in self.places.items()
                          if name.startswith(("public/", "post/"))])
        self.assertEqual(len(stops), 44 + 28)
        for bank in self.city["banks"]:
            if bank["kind"] != "quay":
                continue
            rim = np.array([ue(x, y)[:2] for x, y, *_ in bank["line"]])
            for a, b in zip(rim, rim[1:]):
                t = np.clip((stops - a) @ (b - a) / np.dot(b - a, b - a), 0, 1)
                gap = np.linalg.norm(stops - (a + t[:, None] * (b - a)), axis=1)
                self.assertGreaterEqual(gap.min(), 30, bank["id"])

    def test_stair_landings_and_intermediate_steps(self):
        routes = list(flights(self.city, self.lots))
        self.assertEqual(len(routes), 416)
        self.assertEqual(self.places["stair/ST-47-F1/head"], self.places["ST-47/cross1/b"])
        self.assertEqual(self.places["ST-47/0"], self.places["ST-47/cross1/b"])
        for name, a, b in routes:
            bottom, top = sorted((a, b), key=lambda p: p[2])
            foot, head = (self.goal(f"stair/{name}/{end}") for end in ("foot", "head"))
            self.assertLess(foot[2], head[2], name)
            # A pair of reachable ends is not enough. The walk must actually go up the flight.
            walk = sparse.csgraph.dijkstra(self.graph, indices=self.places[f"stair/{name}/foot"],
                                           limit=math.dist(foot, head) + 80)
            self.assertTrue(np.isfinite(walk[self.places[f"stair/{name}/head"]]), name)
            for point, target in ((foot, bottom), (head, top)):
                self.assertLessEqual(math.dist(point[:2], target[:2]), 210 if name == "ST-47-F1" else 125, name)
                self.assertAlmostEqual(point[2], target[2], delta=25.01, msg=name)
            if top[2] - bottom[2] >= 100:
                middle = self.goal(f"stair/{name}/middle")
                self.assertTrue(foot[2] < middle[2] < head[2], name)
                self.assertLessEqual(math.dist(middle, (np.array(a) + b) / 2), 115, name)

    def test_one_guarded_passage_per_door(self):
        tagged = {label: (a, b) for a, b, label in (row for row in self.links if len(row) == 3) if label != "cart"}
        expected = {door["id"]: door for door in doors()}
        self.assertEqual(len(expected), 302)
        self.assertEqual(tagged.keys(), expected.keys())
        self.assertEqual(sum(1 for row in self.links if len(row) == 3 and row[2] != "cart"), 302)
        start, end = (self.points[idx] for idx in self.pairs.T)
        midpoints = cKDTree((start + end) / 2)
        for name, door in expected.items():
            theta = math.radians(door["yaw"])
            normal = np.array([math.cos(theta), math.sin(theta)])
            half = door["width"] / 2
            # Intersect all nearby walks with the opening, even if there is no door tag on the link.
            nearby = np.array(midpoints.query_ball_point(door["at"], self.lengths.max() / 2 + half + 200))
            a, b = start[nearby] - door["at"], end[nearby] - door["at"]
            u, v = a[:, :2] @ normal, b[:, :2] @ normal
            crosses = (u * v <= 0) & (abs(u - v) > .001)
            hit = a[crosses] + (b[crosses] - a[crosses]) * (u[crosses] / (u[crosses] - v[crosses]))[:, None]
            inside = (abs(hit[:, 2]) < 160) & (abs(hit[:, :2] @ [-normal[1], normal[0]]) < half + 30)
            self.assertEqual([self.links[i][-1] for i in nearby[crosses][inside]], [name], name)
            self.assertEqual(set(tagged[name]), {self.places[f"{name}/in"], self.places[f"{name}/out"]})
            for suffix, sign in (("in", -1), ("out", 1)):
                offset = self.goal(f"{name}/{suffix}") - door["at"]
                d = sign * (offset[:2] @ normal)
                t = abs(offset[:2] @ [-normal[1], normal[0]])
                self.assertGreaterEqual(d, 47.99, name)
                self.assertLess(t + 30, half, name)
                self.assertLess(abs(offset[2]), 47, name)
                if sign < 0 and door["variant"] != "Sliding":
                    self.assertGreater(math.hypot(d, half - t), half + 38, name)

    def test_routes_clear_non_blocking_props(self):
        # All six districts, including the loft's separately placed sail and net and two fixture panels.
        np.testing.assert_allclose(self.boxes, list(clearance_boxes(self.city)), atol=.01, rtol=0)
        self.assertGreater(len(self.boxes), 13000)
        hits = intersections(self.points, self.pairs, self.boxes)
        self.assertEqual(len(hits), 0, f"Link and obstacle indices: {hits[:10]}")

    def test_no_walk_along_a_cart_lane(self):
        # Work independently of the builder's clearance mask. The wheel tracks end at +/-1 m.
        centre = []
        roads = []
        for road in self.city["streets"]:
            if road["cart"]:
                roads.append(road["id"])
                points = [ue(*pt) for pt in road["points"]]
                centre.extend(points[1:] if centre else points)
        self.assertEqual(len(roads), 6)
        np.testing.assert_allclose(centre, self.index["cartWay"], atol=.01)
        a, b = self.points[self.pairs[:, 0], :2], self.points[self.pairs[:, 1], :2]
        marked = np.array([len(link) == 3 and link[2] == "cart" for link in self.links])
        direction = b - a
        length = np.linalg.norm(direction, axis=1)
        self.assertGreater(length.min(), 0)
        unit = direction / length[:, None]
        crossed = np.zeros(len(self.links), bool)
        for first, last in zip(centre, centre[1:]):
            c, d = np.array(first[:2]), np.array(last[:2])
            street = d - c
            # For disjoint segments the shortest distance uses an endpoint of one of the segments.
            t = np.clip((self.points[:, :2] - c) @ street / (street @ street), 0, 1)
            gap = np.linalg.norm(self.points[:, :2] - c - t[:, None] * street, axis=1)
            self.assertGreaterEqual(gap.min(), 130)
            for corner in (c, d):
                u = np.clip(((corner - a) * unit).sum(1), 0, length)
                gap = np.linalg.norm(corner - a - u[:, None] * unit, axis=1)
                self.assertFalse(((gap < 130) & ~marked).any(), "ordinary walk cuts a corner of the cart way")
            # A crossing must pierce the finite centre line, transversely, with an endpoint on each side.
            side = np.array([-street[1], street[0]])
            opposite = ((a - c) @ side) * ((b - c) @ side) <= 0
            perpendicular = np.column_stack((-unit[:, 1], unit[:, 0]))
            across = ((c - a) * perpendicular).sum(1) * ((d - a) * perpendicular).sum(1) <= 0
            # Collinear but disjoint runs have zero side tests too.
            overlaps = ((np.minimum(a, b) <= np.maximum(c, d)) & (np.maximum(a, b) >= np.minimum(c, d))).all(1)
            meets = opposite & across & overlaps
            if not meets.any():
                continue
            self.assertTrue(marked[meets].all())
            cosine = abs(unit[meets] @ street) / np.linalg.norm(street)
            self.assertLessEqual(cosine.max(), .55)  # ST-47 crosses the bend, all others are within 2 degrees
            crossed |= meets
        np.testing.assert_array_equal(crossed, marked)
        self.assertEqual(marked.sum(), 63)
        for road in roads:
            self.assertIn(f"{road}/cross1/a", self.places)


if __name__ == "__main__":
    unittest.main()
