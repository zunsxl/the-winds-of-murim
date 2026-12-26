"""Dressing regressions on the survey, the published rooms and the real prop builders. No Unreal, no Blender, nothing written outside a
temporary folder:  python -m unittest tools.shuangjin.dressing.test_dressing

House shells are built in memory. The street tests leave the neighbouring houses out, so verify_streets.py still has the last word.
"""
import json
import math
import random
import tempfile
import unittest
from functools import lru_cache
from pathlib import Path
from unittest.mock import patch

import numpy as np

from tools.shuangjin.arch.houses import House, context
from tools.shuangjin.common import cache_data
from tools.shuangjin.common.frame import STAGE, load_city, lot_to_plan, plan, ue
from tools.shuangjin.dressing import evidence, footing, infill, lampfit, landmark_rooms, library, lights, lines, night, recipes, rooms, shells, sites, streets, verify, verify_streets, vignettes, ways
from tools.shuangjin.dressing.compose import K, Item, info
from tools.shuangjin.dressing.kit import sides as kit_sides
from tools.shuangjin.dressing.quick import Tris

TABLES = STAGE / "Placements"


class Catalog(dict):
    """Reuse the real prop builder with a local, disposable cache."""
    def __missing__(self, name):
        if name not in library_names():
            raise KeyError(name)
        _, self[name] = library._one(name)
        return self[name]


@lru_cache(1)
def library_names():
    from tools.shuangjin.dressing import kit
    import tools.shuangjin.dressing.props  # noqa: F401
    return frozenset(kit.REG)


class Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        catalog = Catalog()
        for p in (patch.object(library, "CACHE", Path(tmp.name)), patch.object(library, "catalog", return_value=catalog), patch("tools.shuangjin.dressing.compose.catalog", return_value=catalog)):
            p.start()
            cls.addClassCleanup(p.stop)
        mesh = library.mesh
        for cached in (mesh, library.samples, library._tris):
            cached.cache_clear()
            cls.addClassCleanup(cached.cache_clear)
        built = patch.object(library, "mesh", side_effect=lambda name: (catalog[name], mesh(name))[1])      # build it before it is read
        built.start()
        cls.addClassCleanup(built.stop)

    def dress(self, lot_id):
        joined, canopy = context(load_city())[lot_id]
        house = House(rooms.lots()[lot_id], canopy, joined)
        shell = house.build()                                      # its own rooms and doors, whatever the staged tables still say
        self.enterContext(patch.object(shells, "published", return_value={lot_id: json.loads(json.dumps(house.rooms_out))}))
        self.enterContext(patch.object(shells, "door_rows", return_value={lot_id: house.door_rows(lot_to_plan, ue)}))
        self.shell = shell
        with patch.object(shells, "mesh", return_value=shell):
            out = rooms.dress_lot(lot_id)[1]
            self.assertEqual(verify.check_lot(lot_id, out)[1], [])
        return shell, out


class TeaRoom(Case):
    def test_painting_hangs_from_the_north_rail(self):
        shell, out = self.dress("D4-24")
        scroll, = [it for rid, _, _, items, _ in out for it in items if rid == "D4-24_R2" and it.prop == "Hanging_Painting"]
        self.assertEqual(scroll.yaw, 0)
        new = np.vstack(library.mesh(scroll.prop).v) + [scroll.e, -scroll.s, scroll.z]
        old = new - [0, -scroll.s, scroll.z] + [0, -scroll.s - .014, 2.05]
        # Full-width shell triangles above and below the former scroll form the
        # north rail's bevelled section. Blender +Y points back into this wall.
        tri = Tris(shell).p
        lo, hi = tri.min(axis=1), tri.max(axis=1)
        rail = tri[(lo[:, 0] < old[:, 0].min()) & (hi[:, 0] > old[:, 0].max()) & (lo[:, 1] < 1.12) & (hi[:, 1] > 1.07) & (lo[:, 2] > 1.7) & (hi[:, 2] < 2.2)]
        self.assertGreater(len(rail), 0)
        front, bottom, top = rail[:, :, 1].min(), rail[:, :, 2].min(), rail[:, :, 2].max()
        self.assertLess(new[:, 1].max(), front)
        loop = new[new[:, 2] > new[:, 2].max() - .006]
        self.assertLess(front - loop[:, 1].max(), .01)
        self.assertAlmostEqual(loop[:, 2].mean(), (bottom + top) * .5, delta=.005)
        self.assertLess(new[:, 2].max() - .072, bottom)


class Shops(Case):
    def surveyed(self):
        for house in json.loads((TABLES / "rooms_houses.json").read_text(encoding="utf-8"))["lots"]:
            for r in house["rooms"]:
                if r["id"][:2] in ("D2", "D3") and r["purpose"] == "shop":
                    yield house, r

    def test_every_market_and_customs_shop_has_its_own_line(self):
        shops = {h["lot"]: h for h, _ in self.surveyed()}
        self.assertEqual(shops.keys(), lines.LINES.keys())
        self.assertEqual(len(shops), 40)
        lots = rooms.lots()
        for a in shops:
            for b in shops:
                if a < b and shops[a]["trade"] == shops[b]["trade"] and math.dist((lots[a]["e"], lots[a]["s"]), (lots[b]["e"], lots[b]["s"])) < 25:
                    self.assertNotEqual(lines.LINES[a]["line"], lines.LINES[b]["line"], (a, b))
                    self.assertNotEqual(lines.LINES[a].get("counters"), lines.LINES[b].get("counters"), (a, b))

    def test_lines_name_real_props_and_jobs(self):
        for lot, line in lines.LINES.items():
            for p in [q for c in line.get("counters", []) for q in c if q] + [q for k in ("counter", "small", "floor", "wall", "over") for q in line.get(k, [])]:
                self.assertIn(p, library_names(), lot)
            self.assertLessEqual(set(line.get("work", [])), recipes.JOBS.keys(), lot)

    def test_counters_are_stocked_and_leave_the_keeper_an_elbow(self):
        class Bare:
            floor = 0.0
        for house, room in self.surveyed():
            line = lines.LINES[house["lot"]]
            mine = [c for c in house["counters"] if c["room"] == room["id"]]
            r = Bare()
            r.id, r.items = room["id"], []
            lines.lay_all(r, line, mine)
            for c in mine:
                ax = 0 if c["faces"] in "NS" else 1
                a, b = sorted((c["from"][ax], c["to"][ax]))
                spans = sorted((q[:, ax].min(), q[:, ax].max()) for q in (it.corners() for it in r.items) if a - .1 < q[:, ax].mean() < b + .1)
                with self.subTest(shop=house["lot"], counter=round(b - a, 1)):
                    self.assertGreater(sum(v - u for u, v in spans) / (b - a), .38)
                    self.assertTrue(all(v[0] > u[1] - .03 for u, v in zip(spans, spans[1:])))
                    self.assertTrue(a - .02 < spans[0][0] and spans[-1][1] < b + .02)
                    if b - a > 2.4:
                        self.assertGreater(max(v[0] - u[1] for u, v in zip(spans, spans[1:])), .4)

    def test_customer_walks_in_and_the_customs_mark_is_on_the_cutters_desk(self):
        for lot in ("D3-21", "D2-04", "D3-38"):                    # the end of the handoff, the review's bare counter, a courier without a built counter
            with self.subTest(shop=lot):
                _, out = self.dress(lot)
                rid, _, _, items, _ = next(q for q in out if q[1] == "shop")
                self.assertTrue({"service", "counter"} & {it.role for it in items})
                lotrow = rooms.lots()[lot]
                a = math.radians(-lotrow["yaw"])
                for e, s in lines.stands(lot):
                    u, v = e - lotrow["e"], s - lotrow["s"]
                    here = np.array([u * math.cos(a) - v * math.sin(a), u * math.sin(a) + v * math.cos(a)])
                    for it in items:
                        if it.kind == "cord" or info(it.prop).get("flat") or it.zr()[0] > 1.8:
                            continue
                        self.assertGreater(np.linalg.norm(verify.world(it)[:, :2] - here, axis=1).min(), .4, it.prop)
                if lot == "D3-21":
                    desk = next(i for i, it in enumerate(items) if it.prop == "Desk" and any(q.base == i and q.prop == "Seal_Set" for q in items))
                    self.assertIn("Tally_Bundle", {q.prop for q in items if q.base == desk})
                    free = [i for i, q in enumerate(items) if q.prop == "Counter_Shop"]
                    self.assertIn("Tally_Bundle", {q.prop for q in items if q.kind == "counter" or q.base in free})

    def test_ceramics_stand_at_the_daylit_edge_with_the_way_in_open(self):
        for lot in ("D2-04", "D2-09"):
            _, out = self.dress(lot)
            rid, _, _, items, _ = next(q for q in out if q[1] == "porch")
            room = next(r for r in shells.published()[lot]["rooms"] if r["id"] == rid)
            ware = [it for it in items if it.prop in ("Plate_Stand", "Vase_Tall", "Vase_Bottle", "Jar_Pickle") and room["rect"][3] - it.s < .6]
            self.assertGreaterEqual(len(ware), 5, lot)
            door = next(o for o in room["openings"] if o["kind"] == "door")
            for it in ware:
                if it.prop != "Jar_Pickle":
                    self.assertGreater(abs(it.e - door["at"][0]), door["width"] / 2 + .1, it.prop)

    def test_other_districts_keep_the_general_recipe(self):
        self.assertFalse([k for k in lines.LINES if k[:2] not in ("D2", "D3")])


class Yards(Case):
    def yard(self, name):
        sid, rect, fn, over, roofs = next(y for y in streets.YARDS if y[0] == name)
        lot = {"id": f"Yard-{sid}", "e": 0.0, "s": 0.0, "yaw": 0.0, "floor": 0.0, "use": sid}
        lot["floor"] = float(np.median(sites.height()(np.linspace(rect[0], rect[2], 7), np.linspace(rect[1], rect[3], 7))))
        with patch.object(sites, "near_lots", return_value=[]), patch.object(sites, "TAKEN", []):
            r = sites.Site(lot, f"Yard_{sid}", rect, random.Random(f"yard:{sid}"), "yard", 3.4, over=over, avoid=roofs)
            fn(streets.Yard(r, None), r)
            faults, _ = verify_streets.alone((0, (lot, r.id, rect, r.items)))
        self.assertEqual(r.fails, [])
        self.assertEqual(faults, [])
        keys = [np.unique(np.floor(verify_streets.plan_points(lot, it) / verify.V).astype(np.int64) @ [1 << 40, 1 << 20, 1]) for it in r.items]
        for i, a in enumerate(r.items):
            for j in range(i):
                b = r.items[j]
                if a.base == j or b.base == i or a.prop.startswith("Leanto_") or b.prop.startswith("Leanto_") or a.kind == "cord" or b.kind == "cord":
                    continue
                n = len(np.intersect1d(keys[i], keys[j]))
                self.assertLessEqual(n, max(verify.CELLS, verify.SHARE * min(len(keys[i]), len(keys[j]))), (a.prop, b.prop))
        return r

    @staticmethod
    def loads(r, prop, on):
        return [it for i, it in enumerate(r.items) if it.prop == prop and any(q.base == i and q.prop == on for q in r.items)]

    def test_one_consignment_from_scale_to_table_to_the_west_exit(self):
        r = self.yard("Inspection")
        s = self.yard("Scale")
        pan, = self.loads(s, "TeaChest_Full", "Tally_Bundle")
        desk = next(i for i, it in enumerate(r.items) if it.prop == "Table_Square")
        self.assertEqual({"Ledger_Open", "Seal_Set", "Tally_Bundle"}, {it.prop for it in r.items if it.base == desk})
        table = r.items[desk]
        tagged = self.loads(r, "TeaChest_Full", "Tally_Bundle")
        self.assertTrue(any(math.dist((it.e, it.s), (table.e, table.s)) < 3.2 for it in tagged))
        out, = self.loads(r, "Handcart", "TeaChest_Full")
        self.assertLess(out.e, table.e - 3)                        # leaves by the west, shafts west
        self.assertLess(table.e, pan.e)
        self.assertGreater(-math.sin(math.radians(out.yaw)) * -1, .9)
        queue = [it for it in r.items if it.prop in ("Handcart_Loaded", "Carry_Pole_Chests", "Handcart", "Sack_Pile") and it.s < 90 and it.base is None]
        self.assertEqual(len(queue), 4)
        self.assertTrue(all(it.e < pan.e for it in queue))
        self.assertFalse(any(q.base == r.items.index(it) and q.prop == "Tally_Bundle" for it in queue for q in r.items))
        self.assertEqual(sum(it.prop == "Carry_Pole_Chests" for it in r.items), 2)

    def test_yard_keeps_the_road_the_door_and_the_way_round(self):
        for name in ("Inspection", "Scale"):
            r = self.yard(name)
            for it in r.items:
                p = verify_streets.plan_points(r.lot, it)
                low = p[p[:, 2] < r.lot["floor"] + 2.4]
                e, s = low[:, 0], low[:, 1]
                road = [g for g in sites.segments() if g[0] == "Freight road"]
                self.assertGreater(min(float(sites.seg_dist(e, s, a, b).min()) - h for _, h, a, b in road), 0, it.prop)
                self.assertEqual(int(((e > 156.9) & (e < 159.1) & (s < 94.3)).sum()), 0, it.prop)
                self.assertEqual(int(((e > 144) & (e < 172) & (s < 81.9)).sum()), 0, it.prop)          # dry strip along the Customs House
                self.assertEqual(int(((e > 147.8) & (e < 168) & (s > 94.35) & (s < 96.35)).sum()), 0, it.prop)   # past the queue on foot

    def test_carrier_clerk_and_visitor_fit_at_once(self):
        r = self.yard("Inspection")
        clerk, carrier, visitor = (145.22, 97.5), (147.35, 96.95), (149.9, 95.6)
        spots = (carrier, visitor)
        street = [g for g in sites.segments() if g[0] in ("Customs street", "Freight road")]
        for p in spots:
            self.assertGreater(min(float(sites.seg_dist(np.array(p[0]), np.array(p[1]), a, b)) for _, _, a, b in street), 1.3)
            for it in r.items:
                q = verify_streets.plan_points(r.lot, it)
                q = q[q[:, 2] < r.lot["floor"] + 1.9]
                self.assertGreater(np.hypot(q[:, 0] - p[0], q[:, 1] - p[1]).min(), .3, it.prop)
        for a, b in ((clerk, carrier), (clerk, visitor), (carrier, visitor)):
            self.assertGreater(math.dist(a, b), .6)

    def test_tally_shelf_and_pan_carry_what_lies_on_them(self):
        r = self.yard("Scale")
        row, = [q for q in json.loads((TABLES / "infra.json").read_text(encoding="utf-8"))["rows"] if q["mesh"] == "SM_WeighingScale"]
        t = footing.triangles(STAGE / "Meshes/Works/SM_WeighingScale.fbx")
        e0, s0, h0 = plan(*row["at"])
        for it in r.items:
            if it.kind != "built":
                continue
            a = t - [it.e - e0, -(it.s - s0), 0]
            u, v = a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]
            w = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
            ok = np.abs(w) > 1e-9
            p, q = np.zeros(len(w)), np.zeros(len(w))
            p[ok] = (-a[ok, 0, 0] * v[ok, 1] + a[ok, 0, 1] * v[ok, 0]) / w[ok]
            q[ok] = (-u[ok, 0] * a[ok, 0, 1] + u[ok, 1] * a[ok, 0, 0]) / w[ok]
            hit = ok & (p >= 0) & (q >= 0) & (p + q <= 1)
            z = h0 + a[hit, 0, 2] + p[hit] * u[hit, 2] + q[hit] * v[hit, 2]
            self.assertLess(np.abs(z - (r.lot["floor"] + it.z)).min(), .01, it.prop)

    def test_west_lane_has_a_job_under_cover(self):
        r = self.yard("WestLane")
        have = {it.prop for it in r.items}
        self.assertLessEqual({"Leanto_Sail", "TeaChest_Open", "Parcel_Sealed", "Paper_Stack", "Seal_Set", "Stool_Work", "Handcart", "Tally_Bundle"}, have)
        self.assertIn("waiting", infill.IDLE["Lane 15"])
        self.assertIn("Lane 15", {g[0] for g in sites.segments()})
        with patch.object(streets, "under_eave", return_value=False):
            rows = [q for d in streets.rows([r]).values() for q in d]
        bench = next(q for q in rows if q["mesh"] == "SM_Table_Long")
        self.assertTrue(bench["dry"])
        self.assertFalse(any(q.get("fair") for q in rows if q["mesh"] in ("SM_TeaChest_Open", "SM_Paper_Stack", "SM_Seal_Set")))

    def test_shrine_forecourt_is_open_and_the_approach_clear(self):
        r = self.yard("ShrineFront")
        self.assertLessEqual(len(r.items), 4)
        for it in r.items:
            e = verify_streets.plan_points(r.lot, it)[:, 0]
            self.assertTrue((e > 147.4).all() or (e < 144.6).all(), it.prop)
        e0, s0, e1, s1 = infill.QUIET[0]
        self.assertTrue(e0 <= 130 and e1 >= 158 and s0 <= 446 and s1 >= 464)

    def test_turn_lantern_keeps_headroom_and_never_reaches_the_yard(self):
        from tools.shuangjin.dressing import lights
        r = self.yard("TurnGate")
        lamp, = r.items
        lo, hi = lamp.zr()
        self.assertGreaterEqual(lo + r.lot["floor"] - float(sites.height()(272.45, 261.78)), 2.38)
        self.assertAlmostEqual(hi + r.lot["floor"], float(sites.height()(274.0, 261.78)) + 2.7, delta=.005)
        source = Path(lights.__file__).read_text(encoding="utf-8")
        self.assertIn('"Threshold", 150, 320, 2850', source)
        self.assertGreater(277.05 - lamp.e, 3.2)                   # the court wall stands beyond its radius, the yard far beyond

    def test_practice_floor_stays_clear(self):
        for name in ("YardEdge", "YardCorner"):
            for it in self.yard(name).items:
                c = it.corners()
                self.assertTrue((c[:, 0] > 300).all() or (c[:, 1] > 271).all() or (c[:, 0] < 282).all(), it.prop)


class Shrine(Case):
    def test_keepers_corner_leaves_the_porch_open(self):
        data = next(r for l in json.loads((TABLES / "rooms_landmarks.json").read_text(encoding="utf-8"))["lots"] for r in l["rooms"] if r["id"] == "D6-01_Porch")
        from tools.shuangjin.dressing.compose import Room
        r = Room(rooms.lots()["D6-01"], data, random.Random(1))
        landmark_rooms.sh_porch(landmark_rooms.Set(r, None), r)
        self.assertEqual(r.fails, [])
        have = [it.prop for it in r.items]
        for p in ("Repair_Post", "Chest_Small", "Lamp_Oil_Out", "Wick_Bundles", "Shutters_Stacked", "Broom"):
            self.assertIn(p, have)
        for it in r.items:
            c = it.corners()
            self.assertFalse((np.abs(c[:, 0]) < 1.6).any(), it.prop)   # the way from the steps to the sanctuary
            if it.prop == "Repair_Post":
                self.assertGreater(c[:, 0].min(), 10)                  # at the foot of the end wall
                self.assertLess(it.zr()[0], .02)


class StairGoals(unittest.TestCase):
    """goal_way on a bare hall of 12 x 9 m. The stair arrives at the west end, the goal is in the middle."""

    START, GOAL, LEAST = (-5.5, -.8, -4.4, .8), (0.0, 0.0), 1.2

    @staticmethod
    def box(x0, y0, x1, y1, z0=0.0, z1=1.8):
        c = np.array([[x, y, z] for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], float)
        quads = ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))
        return np.array([c[list(t)] for q in quads for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3]))])

    def way(self, *furniture):
        hall = [self.box(-6, -4.5, 6, 4.5, -.2, 0.0), self.box(-6.2, -4.7, -6, 4.7, 0, 3), self.box(6, -4.7, 6.2, 4.7, 0, 3), self.box(-6, -4.7, 6, -4.5, 0, 3), self.box(-6, 4.5, 6, 4.7, 0, 3)]
        bare = np.concatenate(hall)
        return verify.goal_way(np.concatenate([bare, *furniture]) if furniture else bare, bare, 0.0, self.START, self.GOAL, True, 2.4, self.LEAST)

    def test_an_empty_hall_and_a_table_beside_the_goal_are_measured_directly(self):
        self.assertGreater(self.way()[0], 1.15)
        width, note = self.way(self.box(-.5, 1.4, .5, 2.2))
        self.assertGreater(width, 1.15)
        self.assertEqual(note, "")

    def test_a_table_on_the_goal_passes_when_one_can_walk_all_round_it(self):
        width, note = self.way(self.box(-.45, -.3, .45, .3))
        self.assertGreater(width, 1.15)
        self.assertIn("under furniture", note)

    def test_cupboards_across_the_room_fail_wherever_they_stand(self):
        for x in (-1.6, -.25, .4):                                 # before the goal, on it, and between it and the far side
            with self.subTest(x=x):
                self.assertLess(self.way(self.box(x, -4.5, x + .5, 4.5), self.box(-.45, -.3, .45, .3))[0], .1)

    def test_a_gap_too_narrow_for_a_load_fails(self):
        self.assertLess(self.way(self.box(-.25, -4.5, .25, 3.6))[0], 1.15)

    def test_a_long_council_table_passes_when_both_sides_are_in_reach(self):
        width, note = self.way(self.box(-3.2, -.35, .6, .35), *(self.box(x, y, x + .5, y + .5) for x in (-3, -1.6, -.4) for y in (-.95, .45)))
        self.assertGreater(width, 1.15)
        self.assertIn("100% of that is within reach", note)

    def test_a_hall_filled_with_goods_round_the_goal_fails(self):
        stacks = [self.box(x, y, x + .8, y + .8) for x in np.arange(-2.4, 2.4, 1.5) for y in np.arange(-4.2, 4.0, 1.5)]
        width, note = self.way(self.box(-.4, -.4, .4, .4), *stacks)
        self.assertLess(width, 1.15)
        self.assertIn("under furniture", note)


class Stairs(Case):
    """The landmark builders run in memory with the furniture on top. Nothing staged is read, so this follows a stair change at once."""

    def furnish(self, name, lot_id):
        import importlib
        from tools.shuangjin.common.meshkit import Mesh
        place = importlib.import_module(f"tools.shuangjin.arch.landmarks.{name}").build()
        shell = Mesh(name)
        for part in place.parts.values():
            shell.merge(part)
        record = json.loads(json.dumps(place.record()))
        self.enterContext(patch.object(shells, "mesh", return_value=shell))
        self.enterContext(patch.object(shells, "published", return_value={lot_id: record}))
        return rooms.dress_lot(lot_id)[1]

    def block(self, out, room, e, s):
        items = next(q[3] for q in out if q[0] == room)
        items.append(Item("Crate", e, s, 0, 0))
        found = verify.stair_ways(out[0][0].split("_")[0], out)
        items.pop()
        return found

    def test_warehouse_carriers_pass_the_clerk_with_a_load(self):
        out = self.furnish("warehouse", "D2-01")
        self.assertEqual([q[:3] for q in verify.check_lot("D2-01", out)[1]], [])
        self.assertTrue(self.block(out, "D2-01_Clerk", -8.6, 3.6))

    def test_customs_strong_room_and_archive_stair(self):
        out = self.furnish("customs", "D3-01")
        self.assertEqual([q[:3] for q in verify.check_lot("D3-01", out)[1]], [])
        for *_, items, _ in out:
            for it in items:
                if it.kind != "cord" and it.z < 3:
                    p = verify.world(it)
                    self.assertFalse(((p[:, 0] > -13.7) & (p[:, 0] < -10.05) & (p[:, 1] > -5.0) & (p[:, 1] < -1.55) & (p[:, 2] < 1.9)).any(), it.prop)
        self.assertTrue(self.block(out, "D3-01_Strong", -12.64, -2.8))
        passage = [items for rid, _, _, items, _ in out if rid == "D3-01_Passage"]
        self.assertEqual(len(passage), 1, "customs.py has no D3-01_Passage record yet")
        lamp, = passage[0]
        self.assertEqual(lamp.prop, "Lantern_Bracket")
        self.assertGreater(lamp.zr()[0], 2.4)


class Routes(Case):
    QUAY = {"id": "Ground-8-10", "e": 0.0, "s": 0.0, "yaw": 0.0, "floor": 4.0, "use": "ground"}

    def test_every_probed_route_is_a_keep_out(self):
        from tools.shuangjin.engine import traversal
        city, got = load_city(), ways.routes()
        self.assertEqual({q[0] for q in got if not q[1]}, set(traversal.routes(city)))
        self.assertEqual({q[0] for q in got if q[1]}, set(traversal.loaded_routes(city)))
        self.assertEqual((sum(not q[1] for q in got), sum(q[1] for q in got)), (32, 39))
        for name, loaded, p, half, corner, head in got:
            self.assertGreaterEqual((half, corner, head), (.6, .65, 2.4) if loaded else (.4, .4, 1.8), name)
            mid = (p[:-1] + p[1:]) / 2
            self.assertTrue(ways.inside(mid[:, 0], mid[:, 1], mid[:, 2] + 1).all(), name)
            self.assertTrue(sites.reserved(mid[:, 0], mid[:, 1], tall=False).all(), name)
        # The quay route is on no street. It is as wide as the load and no wider.
        self.assertEqual(ways.inside([210, 210, 210], [263.0, 263.58, 263.7]).tolist(), [True, True, False])

    def test_verify_streets_fails_on_the_tower_on_the_quay(self):
        def faults(prop, e, s):
            with patch.object(sites, "near_lots", return_value=[]):
                return [q[2] for q in verify_streets.alone((0, (self.QUAY, "Ground_8_10", None, [Item(prop, e, s, 0, 80)])))[0] if q[1] == "route"]
        found = faults("Basket_Tower", 208.48, 263.1)
        self.assertEqual(len(found), 1)
        self.assertIn("east-quay", found[0])
        self.assertEqual(faults("Basket_Tower", 208.48, 264.6), [])
        self.assertEqual(faults("Rope_Coil", 208.48, 263.1), [])       # stepped over, no collision

    def test_only_sites_that_block_a_route_are_composed_again(self):
        good, bad = Item("Crate", 208.4, 265.2, 0, 0), Item("Basket_Tower", 208.48, 263.1, 0, 80)
        data = [(self.QUAY, "Ground_8_10", None, [good, bad]), (self.QUAY, "Ground_8_11", None, [good])]
        self.assertEqual(set(streets.stale(data)), {"Ground_8_10"})

    def test_tea_room_keeps_a_service_line_and_its_tables(self):
        _, out = self.dress("D4-24")                               # verify, asserted inside, measures the 1.2 m load on the inside route
        items = next(q[3] for q in out if q[0] == "D4-24_R2")
        self.assertGreaterEqual(sum(it.prop == "Table_Tea" for it in items), 4)
        lot = rooms.lots()["D4-24"]
        line = next(q for q in ways.routes() if q[0] == "D4-24_R2-inside" and q[1])
        self.assertAlmostEqual(line[3], .62)
        items.append(Item("Stool_Drum", 0, 0, 0, 0))
        a = math.radians(-lot["yaw"])
        u, v = line[2][1][0] - lot["e"], line[2][1][1] - lot["s"]
        items[-1].e, items[-1].s = u * math.cos(a) - v * math.sin(a), u * math.sin(a) + v * math.cos(a)
        with patch.object(shells, "mesh", return_value=self.shell):
            self.assertTrue(any(q[1] == "routes" and "Stool_Drum" in q[2] for q in verify.check_lot("D4-24", out)[1]))

    def test_a_second_job_that_shuts_the_stair_goes_as_a_whole(self):
        _, out = self.dress("D3-40")                               # dress() already asserts that verify finds nothing
        items = next(q[3] for q in out if q[0] == "D3-40_R4")
        self.assertEqual(sum(it.prop == "Spinning_Wheel" for it in items), 1)
        self.assertEqual(sum(it.prop == "Stool_Work" for it in items), 1)
        self.assertTrue({"dailyUse", "storage"} <= {it.role for it in items})


class Doors(Case):
    LEAF = {"id": "T_Door_01", "lot": "D9-01", "at": [0.0, 0.0, 400.0], "yaw": 90.0, "width": 160.0, "variant": "DoubleHinged"}
    LOT = {"id": "D9-01", "e": 225.0, "s": 275.0, "yaw": 0.0, "floor": 4.0}

    def sweep(self, points, **kw):
        with patch.object(shells, "door_rows", return_value={"D9-01": [dict(self.LEAF, **kw)]}):
            leaves = shells.swings(self.LOT)
        p = np.array(points, float)
        return [bool(v) for v in np.any([shells.swept(q, p[:, 0], p[:, 1]) for q in leaves], axis=0)] if leaves else [False] * len(p)

    def test_both_leaves_sweep_inward_to_105_degrees(self):
        # faces south, so the room is north of it. Hinges stand 80 cm either side of the middle.
        self.assertEqual(self.sweep([(-.3, -.3), (.3, -.3), (-.8, -.7), (.98, -.72), (0, .2), (0, -.75), (1.1, -.5), (-.8, -.9)]), [True, True, True, True, False, False, False, False])

    def test_the_keep_out_follows_the_row(self):
        self.assertEqual(self.sweep([(-.8, -.9), (.5, -.05)], at=[0.0, -12.0, 400.0]), [True, False])
        self.assertEqual(self.sweep([(-.3, -.3)], variant="Sliding"), [False])

    def test_a_shop_door_is_kept_clear_and_verify_fails_on_a_blocked_leaf(self):
        shell, out = self.dress("D2-05")                          # a tub stood in this swing
        rid, _, _, items, _ = next(q for q in out if q[1] == "shop")
        leaf = next(q for q in shells.swings(rooms.lots()["D2-05"]) if "_Door_" in q[0])
        spot = leaf[2] + (leaf[3] + leaf[4]) * leaf[5] * .5
        items.append(Item("Bucket", spot[0], spot[1], 0, 0))
        with patch.object(shells, "mesh", return_value=shell):
            found = [q for q in verify.check_lot("D2-05", out)[1] if "swing" in q[2]]
        self.assertEqual([(q[0], q[1]) for q in found], [(rid, "doors")])


class Lamps(unittest.TestCase):
    """The lamp rule on one made-up room of 6 x 5 m with an open counter to the south, a street along its closed west wall and a kitchen
    behind it to the north. Then on the table a normal build would write now."""
    LOT = {"id": "D9-02", "e": 225.0, "s": 275.0, "yaw": 0.0, "floor": 4.0, "w": 6.5, "d": 9.5, "grade": dict.fromkeys("NSEW", 3.6)}
    SHOP = {"id": "a", "storey": 0, "purpose": "shop", "floor": 0.0, "ceiling": 3.4, "rect": [-3, -2, 3, 3], "openings": [{"kind": "counter", "side": "S", "at": [0, 3.1], "width": 6.0}]}
    BACK = {"id": "b", "storey": 0, "purpose": "kitchen", "floor": 0.0, "ceiling": 3.4, "rect": [-3, -6, 3, -2.2], "openings": []}

    def fit(self, e, s, public=0.0, extra=(), **row):
        q = {"at": [round(v, 1) for v in ue(225 + e, 275 + s, 5.4)], "kind": "Room", "radius": 640, "lumens": 230, "shadow": False, "owner": "D9-02", **row}
        with patch.object(lampfit, "_lots", return_value={"D9-02": self.LOT}), patch.object(lampfit, "_near", return_value=[]), patch.object(lampfit, "_public", return_value=public), \
                patch.object(shells, "published", return_value={"D9-02": {"rooms": [self.SHOP, self.BACK, *extra]}}):
            got = lampfit.fit(q)[0]
            r = {**q, "at": list(ue(225 + got[2], 275 + got[3], 5.4)), "radius": got[4] * 100, "lumens": got[5]}
            return got, max(lampfit.leaks(q, 72).values()), max(lampfit.leaks(r, 72).values())

    def test_a_visible_leak_is_brought_under_the_limit_with_the_widest_pool(self):
        got, before, after = self.fit(-2.6, 0)
        self.assertGreater(before, lampfit.SEEN)
        self.assertLessEqual(after, lampfit.LIMIT + 1e-9)
        self.assertLessEqual(got[1], 1.2)
        self.assertTrue(lampfit.LEAST <= got[4] < 6.4)

    def test_a_leak_nobody_can_see_changes_nothing(self):
        got, _, _ = self.fit(-2.6, 0, public=30.0)
        self.assertEqual((got[1], round(got[4], 6), got[5]), (0.0, 6.4, 230))

    def test_light_through_the_open_front_and_into_the_next_room_is_no_leak(self):
        with patch.object(lampfit, "_lots", return_value={"D9-02": self.LOT}), patch.object(shells, "published", return_value={"D9-02": {"rooms": [self.SHOP, self.BACK]}}):
            way = {round(math.degrees(a)): res for a, res in lampfit.trace(self.LOT, self.SHOP, 0, 1, 2.9)}
        self.assertEqual(way[90], (2.0, "S", True))                # south, open above the counter only
        self.assertIsNone(way[270])                                # north, into the kitchen
        self.assertEqual(self.fit(0, 1, radius=290)[0][4], 2.9)

    def test_the_foot_of_a_closed_counter_stays_dim(self):
        """Seen from the street, light on the paving right under a solid counter came through its boards."""
        row = {"at": [round(v, 1) for v in ue(225, 277.4, 5.4)], "kind": "Room", "radius": 640, "lumens": 230, "shadow": False, "owner": "D9-02"}
        with patch.object(lampfit, "_lots", return_value={"D9-02": self.LOT}), patch.object(lampfit, "_near", return_value=[]), patch.object(lampfit, "_public", return_value=0.0), \
                patch.object(shells, "published", return_value={"D9-02": {"rooms": [self.SHOP, self.BACK]}}):
            self.assertGreater(lampfit.leaks(row)["foot"], lampfit.FOOT)
            got = lampfit.fit(row)[0]
            fitted = {**row, "at": list(ue(225 + got[2], 275 + got[3], 5.4)), "radius": got[4] * 100, "lumens": got[5]}
            self.assertLessEqual(lampfit.leaks(fitted)["foot"], lampfit.FOOT + 1e-9)

    def test_overlapping_room_records_do_not_hold_a_ray_forever(self):
        self.assertIsNotNone(self.fit(0, 0, extra=({**self.BACK, "id": "c", "rect": [-3.05, -6.1, 3.05, 3.05]},))[0])

    def test_the_table_leaks_onto_no_street_and_leaves_no_room_dark_without_a_reason(self):
        if not (rooms.OUT.is_file() and streets.OUT.is_file()):
            self.skipTest("needs the dressed rooms and streets of a build in Saved/dressing")
        with patch("builtins.print"):
            rows, _, home, _ = lights.compose_tables()
        self.assertGreater(len(rows), 300)
        loud = {(q["owner"], q["kind"]): round(v, 3) for q in rows if lampfit.subject(q) for v in [lampfit.leaks(q)["street"]] if v >= lampfit.SEEN}
        self.assertEqual(loud, {})
        self.assertEqual(lampfit.dark(rows), {})
        self.assertEqual(lampfit.stale(rows), {}, "take these out of lampfit.DIM")
        self.assertLessEqual({q["owner"] for q in rows if q["kind"] in ("Room", "Hearth")}, home)
        lamps = {}
        for q in rows:
            if q["kind"] == "Room" and lampfit.subject(q):
                lamps.setdefault(lampfit.room_of(rooms.lots()[q["owner"]], q)[0]["id"], []).append(q)
        for k in night.HUNG:                                       # one lamp each, whose light ends in no hard ring on a near wall
            self.assertEqual([q["radius"] >= 240 for q in lamps[k]], [True] * len(night.HUNG[k]), k)
        self.assertEqual(lampfit.faults(rows), [])
        casting = [q for q in rows if q["kind"] in ("Room", "Hearth") and q["shadow"] and q["owner"] != "D4-02"]    # the hall's two are set by hand
        self.assertEqual(len(casting), lampfit.CAST)
        others = [q for t in ("lights_landmarks", "lights_infra") for q in json.loads((TABLES / f"{t}.json").read_text(encoding="utf-8"))["rows"]]
        self.assertLessEqual(sum(q["shadow"] for q in rows + others), 32)

    def test_a_hung_lantern_takes_the_place_of_the_floor_lamp_and_clears_every_head(self):
        for k in ("D3-25_R2", "D6-28_R2"):
            with self.subTest(room=k):
                out = rooms.dress_lot(k[:5])[1]
                self.assertEqual([q[:3] for q in verify.check_lot(k[:5], out)[1]], [])
                items = next(q[3] for q in out if q[0] == k)
                lamp, = [it for it in items if it.prop.startswith("Lantern_")]
                self.assertGreaterEqual(lamp.zr()[0], night.HEAD - .001)
                self.assertNotIn("Lamp_Floor", {it.prop for it in items})
        with patch.dict(night.HUNG, {"D3-25_R2": [(50., 50.)]}):       # no such place: the floor lamp stays
            items = next(q[3] for q in rooms.dress_lot("D3-25")[1] if q[0] == "D3-25_R2")
        self.assertIn("Lamp_Floor", {it.prop for it in items})

    def test_the_staged_table_holds_without_any_cache(self):
        """The table in the repository, read as it is: a checkout without Saved/dressing has nothing else."""
        rows = json.loads((TABLES / "lights_dressing.json").read_text(encoding="utf-8"))["rows"]
        self.assertGreater(len(rows), 300)
        self.assertEqual(lampfit.faults(rows), [])
        self.assertEqual(lampfit.stale(rows), {})
        self.assertEqual([q["owner"] for q in rows if lampfit.subject(q) and lampfit.leaks(q)["street"] >= lampfit.SEEN], [])
        others = [q for t in ("lights_landmarks", "lights_infra") for q in json.loads((TABLES / f"{t}.json").read_text(encoding="utf-8"))["rows"]]
        self.assertLessEqual(sum(q["shadow"] for q in rows + others), 32)

    def test_a_dark_room_stops_the_table(self):
        rows = [q for q in json.loads((TABLES / "lights_dressing.json").read_text(encoding="utf-8"))["rows"] if q["owner"] != "D2-12"]
        self.assertEqual(list(lampfit.unlit(rows)), ["D2-12_R2"])
        with patch.object(lights, "compose_tables", return_value=(rows, [], frozenset(), {})), patch.object(lights.frame, "write_json") as write:
            with self.assertRaisesRegex(SystemExit, "D2-12_R2"):
                lights.main()
        write.assert_not_called()

    def test_a_lamp_upstairs_does_not_light_the_walls_below(self):
        up = {"id": "u", "storey": 1, "purpose": "sleep", "floor": 4.0, "ceiling": 3.4, "rect": [-3, -2, 3, 3], "openings": []}
        porch = {**self.SHOP, "id": "p", "purpose": "porch", "rect": [-3, 3, 3, 4.4], "openings": []}
        with patch.object(shells, "published", return_value={"D9-02": {"rooms": [self.SHOP, {**up, "rect": [-3, -2, 3, 4.4]}, porch]}}):
            kinds = {k for k, d2, cos in lampfit._under(self.LOT, {**up, "rect": [-3, -2, 3, 4.4]}, 0, 2.5, 5.28, 6.4, 96)}
            self.assertEqual(list(lampfit._under(self.LOT, self.SHOP, 0, 1, 1.28, 6.4, 96)), [])
        self.assertEqual(kinds, {"below", "front"})
        row = {"at": [round(v, 1) for v in ue(225, 275.5, 9.28)], "kind": "Room", "radius": 640, "lumens": 230, "shadow": False, "owner": "D9-02"}
        with patch.object(lampfit, "_lots", return_value={"D9-02": self.LOT}), patch.object(lampfit, "_near", return_value=[]), patch.object(lampfit, "_public", return_value=30.0), \
                patch.object(shells, "published", return_value={"D9-02": {"rooms": [self.SHOP, up]}}):
            self.assertGreater(lampfit.leaks(row)["below"], lampfit.BELOW)
            got = lampfit.fit(row)[0]
            fitted = {**row, "at": list(ue(225 + got[2], 275 + got[3], 9.28)), "radius": got[4] * 100, "lumens": got[5]}
            self.assertLessEqual(lampfit.leaks(fitted)["below"], lampfit.BELOW + 1e-9)

    def test_every_shop_is_open_in_the_evening_or_shut_for_a_reason(self):
        home = night.plan()[0]
        dark = {k: rooms.lots()[k]["use"] for k, h in shells.published().items() if k not in home and any(r["purpose"] == "shop" for r in h["rooms"])}
        self.assertLessEqual(set(dark.values()), set(night.SHUT))
        self.assertFalse(set(night.OPEN) & set(night.SHUT))

    def test_an_empty_house_burns_no_lamp(self):
        empty = next(q for q in rooms.lots().values() if q["id"] not in night.plan()[0])
        self.assertEqual(rooms.row(empty, Item("Lamp_Oil", 0, 0, .8, 0))["mesh"], "SM_Lamp_Oil_Out")
        self.assertIn("D3-21", night.plan()[0])

    def test_a_dim_room_that_is_lit_again_or_has_no_lamp_is_stale(self):
        with patch.object(lampfit, "DIM", {"lit": "r", "dim": "r", "gone": "r"}), patch.object(lampfit, "shares", return_value={"lit": .3, "dim": .1, "other": .1}):
            self.assertEqual(lampfit.stale([]), {"lit": .3, "gone": "no lamp"})
            self.assertEqual(lampfit.dark([]), {"other": .1})

    def test_every_dim_room_exists_and_has_a_reason(self):
        ids = {r["id"] for house in shells.published().values() for r in house["rooms"]}
        self.assertLessEqual(lampfit.DIM.keys(), ids)
        self.assertTrue(all(len(v) > 25 for v in lampfit.DIM.values()))


class Inside(unittest.TestCase):
    """What shared surface cells cannot see: a thin thing deep inside a thick one."""

    @staticmethod
    def tube(r, z0, z1, x=0.0, step=.015):
        a = np.arange(0, 2 * np.pi, step / r)
        z = np.arange(z0, z1, step)
        return np.array([(x + r * np.cos(q), r * np.sin(q), h) for q in a for h in z])

    def test_a_post_in_a_trunk_is_found_and_a_post_beside_it_is_not(self):
        trunk = verify.Solid(self.tube(.3, 0, 3))
        self.assertGreater(trunk.swallows(verify.Solid(self.tube(.04, .5, 2)), (0, 1)), verify.INSIDE)
        self.assertEqual(trunk.swallows(verify.Solid(self.tube(.04, .5, 2, .36)), (0, 1)), 0)

    def test_verify_streets_measures_a_leaning_trunk_and_not_a_box_at_its_root(self):
        lean = np.concatenate([self.tube(.25, z, z + .1, .5 * z) for z in np.arange(0, 3, .1)])
        tree = [("Tree", verify.Solid(lean))]
        self.assertGreater(verify_streets.in_wood(self.tube(.04, 0, 2.5, 1.0), tree)[1], verify_streets.TREE)       # crosses it at 2 m
        self.assertEqual(verify_streets.in_wood(self.tube(.04, 0, 2.5, -.4), tree)[1], 0)

    def test_the_composer_sees_the_real_wood(self):
        e, s = next(t[:2] for t in sites.trees() if t[5] == "SM_Tree_Camphor_A")
        got = [q for q in sites.wood(np.array([e - 2, s - 2, -9]), np.array([e + 2, s + 2, 99])) if abs(q[1] - e) + abs(q[2] - s) < .01]
        self.assertGreater(np.ptp(got[0][3][:, 0]), .8)

    def test_a_piece_that_enters_a_wall_comes_out_with_what_it_carries(self):
        out = next(q for q in rooms.dress_lot("D6-05")[1] if q[0] == "D6-05_R5")
        room = next(r for r in shells.published()["D6-05"]["rooms"] if r["id"] == "D6-05_R5")
        self.assertEqual([q for q in verify.in_wall("D6-05", room, out[3]) if q[1] > verify.WALL], [])
        bed = next(it for it in out[3] if it.prop == "Bed_Made")
        bed.s += .006                                              # the wall face stands 5 mm inside the room record
        self.assertTrue([q for q in verify.in_wall("D6-05", room, out[3]) if q[1] > .004])

    def test_every_line_across_a_lane_is_tied_at_both_ends(self):
        shade = library.corners("Span_Shade")
        for s in (-1, 1):
            end = shade[shade[:, 0] * s > 2.96]
            self.assertLess(np.abs(end[:, 1]).max(), .06)          # one ring takes both corners, nothing else reaches the wall
        data = [tuple(row) for row in cache_data.loads(streets.OUT.read_bytes()) if any(it.kind == "span" for it in row[3])][:1]
        it = next(it for it in data[0][3] if it.kind == "span")
        was = it.scale[0]
        it.scale = (was - .08, *it.scale[1:])
        self.assertTrue([q for q in verify_streets.alone((0, data[0]))[0] if "not tied" in q[2]])
        with patch("builtins.print"):
            streets.tie(data)
        self.assertAlmostEqual(it.scale[0], was, delta=.01)

    def test_round_ware_is_round_at_arms_length(self):
        for r in (.03, .08, .25):
            n = kit_sides(r)
            self.assertLessEqual(r * (1 - math.cos(math.pi / n)), .0004 + 1e-9)

    def test_a_curtain_gives_way_to_the_lantern(self):
        lamp, near, far = Item("Lantern_Red_Pair", -1.1, -4.6, 3.58, 180), Item("Noren_Indigo", -1.37, -4.68, 3.65, 180), Item("Noren_Indigo", -3.05, -4.68, 3.65, 180)
        self.assertTrue(streets.clash(near, lamp))
        self.assertFalse(streets.clash(far, lamp))


class Weather(Case):
    def test_every_outdoor_prop_is_decided(self):
        self.assertFalse(streets.FAIR & streets.WETPROOF)
        used = set()
        rng = random.Random(3)
        for lib in (*vignettes.LIB.values(), vignettes.WHARF):
            for fn in lib:
                for _ in range(4):
                    used |= {p["prop"] for p in vignettes.make(fn, rng).parts}
        used |= {r["mesh"][3:] for d in range(1, 7) for r in json.loads((TABLES / f"dressing_D{d}.json").read_text(encoding="utf-8"))["rows"]}
        self.assertEqual({p for p in used if streets.spoils(p) is None}, set())
        for p in ("Sack_Pile", "Sack_Patched", "Bales_Stack", "Ledger_Open", "Basket_Greens", "Tray_Fish", "TeaChest_Open", "Laundry_Line", "Paper_Stack"):
            self.assertTrue(streets.spoils(p), p)

    def test_what_stands_on_a_thing_taken_in_goes_too_and_cover_keeps_it_out(self):
        def site(*items):
            return streets.Done({"id": "Yard-Test", "e": 0.0, "s": 0.0, "yaw": 0.0, "floor": 4.0, "use": "t"}, "Yard_Test", (150, 90, 156, 96), list(items))
        table = [Item("Table_Tea", 152, 92, 0, 0), Item("Chopstick_Jar", 152, 92, .74, 0, 0, None, "on")]
        roof = [Item("Leanto_Sail", 153, 93, 0, 0), Item("Paper_Stack", 153, 93, 0, 0)]
        with patch.object(streets, "under_eave", return_value=False):
            open_, = streets.rows([site(*table)]).values()
            dry, = streets.rows([site(*roof)]).values()
        self.assertEqual([q.get("fair", False) for q in open_], [True, True])
        self.assertEqual([(q["dry"], q.get("fair", False)) for q in dry], [(False, False), (True, False)])
        self.assertEqual(verify_streets.exposed({"D3": dry + open_})["missed"], [])
        self.assertEqual(len(verify_streets.exposed({"D3": [dict(open_[0], fair=False)]})["missed"]), 1)


class Stow(Case):
    def test_casks_stand_on_their_heads(self):
        names = {p["prop"] for lib in (*vignettes.LIB.values(), vignettes.WHARF) for fn in lib for p in vignettes.make(fn, random.Random(1)).parts}
        self.assertNotIn("Barrels_Bank", names)
        k = K("casks", 5.0)
        vignettes.casks(k, random.Random(1))
        depth = {}
        for i, p in enumerate(k.parts):
            depth[i] = depth[p["base"]] + 1 if p["base"] is not None else 0
        self.assertEqual(max(depth.values()), 1)
        self.assertGreaterEqual(sum(p["prop"] == "Barrel" and p["base"] is None for p in k.parts), 6)

    def test_lost_hand_placed_pieces_are_named(self):
        data = [({}, "Yard_X", None, [Item("Table_Square", 0, 0, 0, 0), Item("Ledger_Open", 0, 0, .8, 0, 0, None, "on")]), ({}, "Ground_1_1", None, [Item("Crate", 0, 0, 0, 0)])]
        faults = [("Yard_X", "overlap", "Ledger_Open and Seal_Set", (0, 1)), ("Ground_1_1", "street", "Crate", (1, 0))]
        with patch.object(verify_streets, "check", return_value=faults), patch("builtins.print") as said:
            self.assertEqual(streets.shortlist(data), faults[:1])
        self.assertTrue(any("HAND-PLACED PIECES LOST: 1" in str(c) for c in said.call_args_list))
        self.assertEqual([len(q[3]) for q in data], [1, 0])


    def test_filler_without_footing_is_dropped_but_a_hand_placed_piece_stops_the_build(self):
        def run(site):
            data = [({"id": "x"}, site, None, [Item("Crate", 0, 0, 0, 0), Item("Basket_Round", 0, 0, .5, 0, 0, None, "on")])]
            found = [[(site, "support", "Crate worst bearing 0.0186 m", (0, 0))], [] if not site.startswith("Yard_") else [(site, "support", "Crate", (0, 0))]]
            with patch.object(streets, "OUT") as saved, patch.object(footing, "reseat", return_value=[(site, "Crate")]), patch.object(verify_streets, "check", side_effect=found), \
                    patch.object(streets, "publish") as publish, patch.object(streets.cache_data, "loads", return_value=data), patch("builtins.print"):
                saved.read_bytes.return_value = b""
                try:
                    streets.main(["--reseat"])
                except SystemExit:
                    return False, publish.called
                return data[0][3] == [], publish.called
        self.assertEqual(run("Ground_1_1"), (True, True))
        self.assertEqual(run("Yard_Inspection"), (False, False))


class Evidence(unittest.TestCase):
    def test_full_output_and_input_hashes_reach_the_disk(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(evidence, "OUT", Path(tmp) / "out"), patch("builtins.print"):
            src = Path(tmp) / "table.json"
            src.write_text("{}", encoding="utf-8")
            log, js = evidence.write("probe", [f"line {i}" for i in range(500)], {"faults": 0}, {"support_m": .01}, [src, Path(tmp) / "gone.sjc"])
            text, body = log.read_text(encoding="utf-8"), json.loads(js.read_text(encoding="utf-8"))
        self.assertIn("line 499\n", text)
        self.assertIn("limit support_m: 0.01", text)
        self.assertIn("44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a", body["inputs"].values())
        self.assertIn("MISSING", body["inputs"].values())
        self.assertIn(body["inputsSha256"], text)

    def test_support_is_measured_to_the_centimetre(self):
        with patch("tools.shuangjin.dressing.compose.catalog", return_value={"Slab": {"min": [-.5, -.5, 0], "max": [.5, .5, .4], "tops": [[-.4, -.4, .4, .4, .4]]}, "Cup": {"min": [0, 0, 0], "max": [.1, .1, .1], "tops": []}}):
            items = [Item("Slab", 0, 0, .012, 0), Item("Cup", 0, 0, .4, 0, 0, None, "on")]
            got = verify.bearing(items, {"floor": 0.0})
        self.assertAlmostEqual(got[0][2], .012)
        self.assertAlmostEqual(got[1][2], -.012)
        self.assertGreater(abs(got[0][2]), verify.LIMIT)


if __name__ == "__main__":
    unittest.main()
