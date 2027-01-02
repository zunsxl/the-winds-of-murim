"""Dressed shops and stairs, the slowest of the dressing regressions. They run beside test_dressing.py, which holds the shared cases.

    python -m unittest tools.shuangjin.dressing.test_dressing_rooms
"""
import json
import math
import unittest
from unittest.mock import patch

import numpy as np

from tools.shuangjin.dressing import lines, recipes, rooms, shells, verify
from tools.shuangjin.dressing.compose import Item, info
from tools.shuangjin.dressing.test_dressing import TABLES, Case, library_names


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
        ledgers = next(q[3] for q in out if q[0] == "D3-01_Ledgers")
        board, = [it for it in ledgers if it.prop == "Tallies_Wall"]
        self.assertGreater(board.zr()[0], 2.52, "The tally board must clear the strong-room door")
        self.assertLess(board.zr()[1], 3.5, "The board must fit beneath the ceiling")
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


if __name__ == "__main__":
    unittest.main()
