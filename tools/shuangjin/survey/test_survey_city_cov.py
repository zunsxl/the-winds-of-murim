"""Focused unit coverage for base hillside solver, city survey builder, and survey verifier."""
from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from tools.shuangjin.survey import (
    base as base_mod,
    build_city as bc,
    forks,
    ground,
    levels,
    runtime_data as rt,
    verify,
)


def _synth_rings() -> dict[str, np.ndarray]:
    mainland = np.array([
        [350.0, 598.0], [300.0, 370.0], [0.0, 370.0], [-420.0, -90.0],
        [-420.0, -400.0], [1000.0, -400.0], [1000.0, 920.0], [420.0, 650.0],
    ], float)
    # Add north shore cutout around the island so north & south water cuts both have 2 crossings.
    mainland = np.array([
        [350.0, 598.0], [0.0, 598.0], [0.0, 370.0], [260.0, 370.0], [260.0, 131.0],
        [0.0, 131.0], [-420.0, -90.0], [-420.0, -400.0], [1000.0, -400.0], [1000.0, 920.0],
    ], float)
    island = np.array([[50.0, 180.0], [210.0, 180.0], [210.0, 330.0], [50.0, 330.0]], float)
    inlet = np.array([[220.0, 180.0], [260.0, 180.0], [260.0, 230.0], [220.0, 230.0]], float)
    return {"mainland": mainland, "island": island, "inlet": inlet}


def _lot_stub(lid: str, e: float, s: float, *, use: str = "Shop", w: float = 8.0, d: float = 6.0,
              yaw: float = 0.0, storeys: int = 1, door: str = "S", te: float | None = None,
              ts: float | None = None) -> dict:
    return {
        "id": lid, "use": use, "e": e, "s": s, "w": w, "d": d, "yaw": yaw, "storeys": storeys,
        "door": door, "te": e if te is None else te, "ts": (s + d / 2 + 2.0) if ts is None else ts,
    }


def _synth_plan() -> dict:
    lots = [
        _lot_stub("D1-01", 70.0, 220.0, use="Hoist warehouse", door="S", te=70.0, ts=229.0),
        _lot_stub("D2-03", 120.0, 240.0, use="Market shop", w=8.0, door="S", te=120.0, ts=249.0),
        _lot_stub("D2-04", 128.0, 240.0, use="Market shop", w=8.0, door="S", te=128.0, ts=249.0),
        _lot_stub("D2-05", 136.0, 240.0, use="Market shop", w=8.0, door="S", te=136.0, ts=249.0),
        _lot_stub("D3-01", 175.0, 82.0, use="Customs hall", w=14.0, d=10.0, door="S", te=175.0, ts=93.0),
        _lot_stub("D4-01", 293.0, 210.0, use="Grand teahouse", w=10.0, d=8.0, door="S", te=293.0, ts=216.0),
        _lot_stub("D4-10", 300.0, 278.0, use="Lantern shop", w=8.0, door="N", te=300.0, ts=272.0),
        _lot_stub("D4-48", 308.0, 278.0, use="Lantern shop", w=8.0, door="N", te=308.0, ts=272.0),
        _lot_stub("D4-31", 320.0, 278.0, use="Tea shop", w=8.0, door="N", te=320.0, ts=272.0),
        _lot_stub("D4-32", 328.0, 278.0, use="Tea shop", w=8.0, door="N", te=328.0, ts=272.0),
        _lot_stub("D4-33", 336.0, 278.0, use="Tea shop", w=8.0, door="N", te=336.0, ts=272.0),
        _lot_stub("D4-34", 344.0, 278.0, use="Tea shop", w=8.0, door="N", te=344.0, ts=272.0),
        _lot_stub("D4-49", 285.0, 286.0, use="Garden house", w=8.0, d=6.0, door="N", te=285.0, ts=278.0),
        _lot_stub("D5-01", 370.0, 92.0, use="Terrace home", w=10.0, d=8.0, door="S", te=370.0, ts=100.0),
        _lot_stub("D6-01", 150.0, 440.0, use="Harbor shrine", w=10.0, d=8.0, door="S", te=150.0, ts=448.0),
        _lot_stub("D6-02", 151.0, 470.0, use="Signal tower", w=8.0, d=8.0, door="E", te=159.0, ts=470.0),
    ]
    streets = [
        [6.0, [[60.0, 229.0], [140.0, 229.0], [140.0, 184.0], [141.0, 126.0]]],
        [4.0, [[110.0, 249.0], [160.0, 249.0]]],
        [4.0, [[150.0, 93.0], [200.0, 93.0]]],
        [4.0, [[280.0, 272.0], [360.0, 272.0], [360.0, 100.0], [385.0, 100.0], [385.0, 15.0]]],
    ]
    return {
        "lots": lots,
        "streets": streets,
        "courts": [["Practice", 280.0, 247.0, 18.0, 22.0], ["Market", 141.5, 236.0, 15.0, 15.0]],
        "profile": [
            [274.0, 271.0, 10.0, "Lantern turn", 0.0],
            [280.0, 259.0, 10.0, "Wall end", 14.0],
            [168.634, 344.902, 8.0, "Crown", 0.0],
        ],
        "horizon": [[30.0, 9.0], [100.0, 12.0], [240.0, 22.0]],
        "walls": [
            ["Bank wall", 15.0, [[277.2, 260.0], [277.2, 275.0], [250.0, 320.0]]],
            ["Slip screen", 13.0, [[271.8, 250.0], [271.8, 272.0]]],
        ],
        "covers": [
            ["West walk", 274.0, 246.0, 3.0, 14.0, 13.5],
            ["Tea gallery", 289.5, 218.0, 5.5, 29.0, 14.2],
        ],
        "trees": [[310.0, 260.0, 3.0], [250.0, 100.0, 4.0]],
        "edges": [],
        "water": [[140.0, 150.0], [168.0, 350.0]],
    }


def _fast_grid() -> dict[str, np.ndarray]:
    yy, xx = np.mgrid[0:401, 0:401]
    h = (6.0 + 0.03 * xx + 0.02 * yy).astype(np.float32)
    terrace = np.zeros((401, 401), dtype=np.float32)
    terrace[120:130, 240:250] = 0.6
    wild = np.zeros((401, 401), dtype=np.float32)
    return {"h": h, "terrace": terrace, "wild": wild}


class BaseTests(unittest.TestCase):
    def test_far_hills_and_coarse_solve(self):
        ee, ss = np.meshgrid(np.linspace(-100.0, 700.0, 9), np.linspace(-100.0, 700.0, 9))
        fh = base_mod.far_hills(ee, ss)
        self.assertEqual(fh.shape, (9, 9))
        self.assertTrue(np.isfinite(fh).all())

        city = {
            "streets": [
                {"kind": "deck", "points": [[140.0, 184.0, 6.2], [141.0, 126.0, 8.0]]},
                {"kind": "paved", "points": [[80.0, 230.0, 2.0], [160.0, 250.0, 4.0]]},
            ],
            "lots": [{"e": 120.0, "s": 240.0, "pad": {"h": 4.0}}],
            "courts": [{"e": 280.0, "s": 250.0, "w": 12.0, "d": 12.0, "h": 10.0}],
            "sightline": {"from": [291.0, 259.0, 10.0], "to": [151.0, 470.0, 34.0],
                          "length": 253.22, "horizon": [[20.0, 8.0], [120.0, 14.0], [240.0, 22.0]]},
        }
        rings = {"island": np.array([[60.0, 190.0], [180.0, 190.0], [180.0, 240.0], [60.0, 240.0]])}
        fake_forms = [np.array([[100.0 + i * 50, 100.0], [100.0 + i * 50, 300.0]]) for i in range(4)]
        with patch.multiple(base_mod, CELL=25.0, E0=-50.0, S0=-50.0, E1=500.0, S1=600.0), \
                patch.object(base_mod, "form_lines", return_value=fake_forms):
            res = base_mod.solve(city, rings)
        self.assertEqual(set(res), {"h", "terrace", "wild"})
        self.assertEqual(res["h"].dtype, np.float32)
        self.assertTrue(np.isfinite(res["h"]).all())


class BuildCityTests(unittest.TestCase):
    def test_clean_family_helpers_and_roofs(self):
        cleaned = bc.clean({"i": np.int64(7), "f": np.float32(1.23456), "a": np.array([1.0, 2.0]), "s": "ok"})
        self.assertEqual(cleaned["i"], 7)
        self.assertIsInstance(cleaned["i"], int)
        self.assertEqual(cleaned["f"], 1.235)

        cases = [
            ("D1-01", "Warehouse", "landmark"),
            ("D1-02", "Boatwright shed", "shed"),
            ("D4-05", "Sword school", "gallery"),
            ("D6-05", "Repair shop", "merchant"),
            ("D6-06", "Signal post", "watch"),
            ("D3-05", "Ink shop", "merchant"),
            ("D3-06", "Customs hall", "civic"),
            ("D5-02", "House", "hillside"),
            ("D4-09", "Worker home", "hillside"),
            ("D2-09", "Fish stall", "merchant"),
        ]
        for lid, use, expected in cases:
            self.assertEqual(bc.family({"id": lid, "use": use}), expected)

        lot_a = _lot_stub("D2-10", 10.0, 10.0, w=8.0, d=6.0)
        lot_b = _lot_stub("D2-11", 20.0, 10.0, w=8.0, d=6.0)
        lot_far = _lot_stub("D2-12", 80.0, 10.0, w=8.0, d=6.0)
        lot_side = _lot_stub("D2-13", 10.0, 22.0, w=8.0, d=6.0)
        self.assertAlmostEqual(bc.lot_gap(lot_a, "E", [lot_a, lot_b, lot_far, lot_side]), 2.0, delta=0.05)
        self.assertEqual(bc.lot_gap(lot_a, "W", [lot_a, lot_b, lot_far, lot_side]), 6.0)

        streets = [{"id": "ST-01", "width": 4.0, "points": [[0.0, 20.0, 5.0], [30.0, 20.0, 5.0]]}]
        courts = [{"e": 40.0, "s": 0.0, "w": 10.0, "d": 10.0, "h": 7.0}]
        terraces = [{"poly": [[60.0, 0.0], [70.0, 0.0], [70.0, 10.0], [60.0, 10.0]]}]
        mask = bc.pave_mask(streets, courts, terraces)
        self.assertTrue(bool(mask(np.array([65.0]), np.array([5.0]))[0]))
        self.assertAlmostEqual(bc.street_height(streets, courts, 45.0, 5.0), 7.0)
        self.assertAlmostEqual(bc.street_height(streets, courts, 15.0, 20.0), 5.0)

        roof_lots = [
            dict(_lot_stub(lid, 10.0 + idx * 9.0, 10.0, w=14.0 if idx % 3 == 0 else 8.0, d=6.0,
                           door="E" if idx % 2 else "S"), family=fam)
            for idx, (lid, fam) in enumerate([
                ("D4-10", "merchant"), ("D4-48", "merchant"),
                ("D4-31", "merchant"), ("D4-32", "merchant"), ("D4-33", "merchant"), ("D4-34", "merchant"),
                ("D2-03", "merchant"), ("D2-04", "merchant"), ("D2-05", "merchant"),
                ("D4-49", "hillside"), ("D6-02", "watch"), ("D3-01", "landmark"), ("D1-01", "landmark"),
                ("D1-02", "shed"), ("D3-05", "civic"), ("D6-05", "watch"), ("D5-03", "hillside"),
            ])
        ]
        bc.roofs(roof_lots)
        by_id = {x["id"]: x for x in roof_lots}
        self.assertEqual(by_id["D4-49"]["roof"]["pitch"], 25)
        self.assertEqual(by_id["D6-02"]["roof"]["form"], "hip")
        self.assertEqual(by_id["D4-10"]["roof"], by_id["D4-48"]["roof"])

    def test_build_streets_contours_chain_bridge_walls_and_banks(self):
        rings = _synth_rings()
        # Exercise special street indices 0, 3, 26, 47, 55, 58, ramp, paved, path, stair.
        plan_streets = [[4.0, [[10.0, 10.0], [30.0, 10.0]]] for _ in range(59)]
        lines = [[(10.0, 10.0), (30.0, 10.0)] for _ in range(59)]
        h_map = {(10.0, 10.0): 4.0, (30.0, 10.0): 4.0}
        plan_streets[0] = [6.0, [[140.0, 184.0], [141.0, 126.0]]]
        lines[0] = [(140.0, 184.0), (141.0, 126.0)]
        h_map.update({(140.0, 184.0): 6.23, (141.0, 126.0): 8.0})
        lines[1] = [(0.0, 50.0), (20.0, 50.0), (40.0, 50.0)]
        h_map.update({(0.0, 50.0): 4.0, (20.0, 50.0): 5.5, (40.0, 50.0): 7.0})  # ramp + merged ramp
        lines[2] = [(0.0, 70.0), (15.0, 70.0)]
        h_map.update({(0.0, 70.0): 4.0, (15.0, 70.0): 6.2})  # stair
        lines[26] = [(200.0, 350.0), (220.0, 350.0)]
        h_map.update({(200.0, 350.0): 6.0, (220.0, 350.0): 6.5})
        lines[47] = [(271.0, 208.0), (249.0, 208.0)]
        h_map.update({(271.0, 208.0): 10.8, (249.0, 208.0): 0.8})
        lines[55] = [(178.0, 284.0), (194.0, 294.0)]
        h_map.update({(178.0, 284.0): 4.0, (194.0, 294.0): 4.0})
        lines[58] = [(162.0, 325.0), (183.0, 388.0)]
        h_map.update({(162.0, 325.0): 4.0, (183.0, 388.0): 5.6})
        streets, stairs = bc.build_streets({"streets": plan_streets, "lots": []}, {"lines": lines, "h": h_map}, rings)
        self.assertTrue(any(st["id"] == "ST-59" for st in streets))
        self.assertTrue(any(f["street"] == "ST-47" for f in stairs))

        # Contour pieces: standard 2-cut slope + 4-cut saddle cell + bilinear curve refinement.
        grid = {"h": np.full((8, 8), 1.0), "terrace": np.full((8, 8), 0.5)}
        grid["h"][1, 1], grid["h"][1, 2], grid["h"][2, 2], grid["h"][2, 1] = 1.0, 3.0, 1.0, 3.0
        grid["h"][4:, :] = 5.5
        pcs = bc.contour_pieces(grid)
        self.assertGreater(len(pcs), 4)

        # Chain & bridge: join collinear runs separated by 0.5 m and skip distant runs.
        p_a = (np.array([0.0, 0.0]), np.array([1.0, 0.0]), 5.0, 4.0, 3, 1)
        p_b = (np.array([1.0, 0.0]), np.array([2.0, 0.0]), 5.0, 4.0, 3, 1)
        p_c = (np.array([2.5, 0.0]), np.array([3.5, 0.0]), 5.0, 4.0, 3, 1)
        p_far = (np.array([20.0, 20.0]), np.array([21.0, 20.0]), 5.0, 4.0, 3, 1)
        chained = bc.chain([p_a, p_b, p_c, p_far])
        bridged = bc.bridge(chained, gap=1.0)
        self.assertEqual(len(bridged), 2)

        # Bank rows: quay, landing, cliff (with crest + flipped orientation), and out-of-extent run.
        class FakeCoastGround:
            coast = {
                "a": np.array([[10.0, 10.0], [15.0, 10.0], [30.0, 10.0], [50.0, 10.0], [-400.0, 900.0]]),
                "b": np.array([[15.0, 10.0], [20.0, 10.0], [35.0, 10.0], [55.0, 10.0], [-405.0, 900.0]]),
                "kind": np.array(["quay", "quay", "landing", "cliff", "slope"]),
            }

            def land(self, e, s):
                return s > 10.0

            def surface(self, e, s):
                e_a, s_a = np.asarray(e, float), np.asarray(s, float)
                return np.where(s_a > 10.0, np.minimum(12.0, 2.0 + (s_a - 10.0) * 1.2), -1.0), np.ones(e_a.shape, np.int8)

        banks = bc.bank_rows(rings, FakeCoastGround())
        self.assertEqual({b["kind"] for b in banks}, {"quay", "landing", "cliff"})
        self.assertTrue(any("crest" in b for b in banks))

        # Low 0.20 m step (< 0.32 m threshold) is filtered out by walls_from_steps.
        flat_grid = {"h": np.full((64, 64), 6.0, dtype=np.float32),
                     "terrace": np.zeros((64, 64), dtype=np.float32),
                     "wild": np.zeros((64, 64), dtype=np.float32)}
        low_base = {**flat_grid, "coast_a": np.array([[0.0, 0.0]]), "coast_b": np.array([[10.0, 0.0]]),
                    "coast_sa": np.array([1.0]), "coast_sb": np.array([1.0]),
                    "coast_fa": np.array([-1.0]), "coast_fb": np.array([-1.0]), "coast_kind": np.array(["quay"])}
        low_city = {
            "water": {"shore": {"mainland": [[0, 0], [100, 0], [100, 100], [0, 100]], "island": [[0, 0], [1, 0], [1, 1]], "inlet": [[0, 0], [1, 0], [1, 1]]}},
            "streets": [{"id": "ST-01", "source": 1, "width": 4.0, "kind": "paved", "points": [[10.0, 10.0, 6.0], [20.0, 10.0, 6.0]]}],
            "stairs": [], "lots": [], "terraces": [],
            "courts": [{"id": "LowStep", "e": 40.0, "s": 40.0, "w": 6.0, "d": 6.0, "h": 6.2}],
        }
        with patch.object(forks, "walls", return_value=[]):
            self.assertEqual(bc.walls_from_steps(low_city, ground.Ground(low_city, low_base), flat_grid, low_city["water"]["shore"]), [])

    def test_build_end_to_end_in_temp_dir(self):
        plan = _synth_plan()
        rings = _synth_rings()
        net_lines, _ = levels.network(plan)
        h_nodes = {p: (24.0 if p[1] > 400 else 10.0 if p[0] > 260 else 4.0) for ln in net_lines for p in ln}
        fake_net = {"lines": net_lines, "h": h_nodes, "ok": True, "fixed": set()}
        mini_coast = {
            "a": np.array([[120.0, 131.0], [150.0, 131.0], [160.0, 370.0]]),
            "b": np.array([[125.0, 131.0], [155.0, 131.0], [165.0, 370.0]]),
            "sa": np.log([60.0, 2.3, 2.3]), "sb": np.log([60.0, 2.3, 2.3]),
            "fa": np.array([-1.8, -0.7, -0.7]), "fb": np.array([-1.8, -0.7, -0.7]),
            "kind": np.array(["quay", "cliff", "cliff"]),
        }
        with tempfile.TemporaryDirectory() as tmp:
            src_dir = Path(tmp) / "src"
            grid_file = Path(tmp) / "stage" / "ground_base.npz"
            with patch.object(bc, "load_plan", return_value=copy.deepcopy(plan)), \
                    patch.object(bc.shore, "land_rings", return_value=rings), \
                    patch.object(bc.shore, "coast_segments", return_value=mini_coast), \
                    patch.object(bc.levels, "solve", return_value=fake_net), \
                    patch.object(bc.base_mod, "solve", return_value=_fast_grid()), \
                    patch.object(bc, "SOURCE", src_dir), \
                    patch.object(bc, "GRID", grid_file), \
                    patch.object(forks, "walls", return_value=[]):
                city = bc.build()
            self.assertTrue((src_dir / "city.json").is_file())
            self.assertTrue(grid_file.is_file())
            self.assertEqual(len(city["lots"]), len(plan["lots"]))
            self.assertEqual(len(city["crossings"]), 2)
            self.assertEqual(len(city["stations"]), 5)
            self.assertGreater(len(city["piers"]), 4)
            self.assertIn("line", city["rill"])


class VerifyTests(unittest.TestCase):
    def _synth_verify_bundle(self):
        rings = _synth_rings()
        north_deck = bc.north_profile()
        south_deck, south_fl = bc.south_profile()
        lots = [
            {
                "id": "D4-49", "use": "House", "e": 285.0, "s": 286.0, "w": 6.0, "d": 6.0, "yaw": 0.0,
                "storeys": 1, "door": "N", "te": 285.0, "ts": 272.0, "floor": 10.4, "gradeMin": 9.9, "gradeMax": 10.1,
                "pad": {"h": 10.0, "margin": [1.0, 1.0, 1.0, 1.0]},
                "eaves": {"N": 0.5, "S": 0.5, "E": 0.5, "W": 0.5},
                "roof": {"form": "gable", "pitch": 25, "ridge": "w"},
                "approach": {"to": [285.0, 272.0, 10.0], "width": 2.2},
            },
            {
                "id": "D4-50", "use": "Shop", "e": 300.0, "s": 286.0, "w": 6.0, "d": 6.0, "yaw": 0.0,
                "storeys": 1, "door": "N", "te": 300.0, "ts": 272.0, "floor": 10.4, "gradeMin": 9.9, "gradeMax": 10.1,
                "pad": {"h": 10.0, "margin": [1.0, 1.0, 1.0, 1.0]},
                "eaves": {"N": 1.0, "S": 0.2, "E": 0.5, "W": 0.5},
                "roof": {"form": "gable", "pitch": 30, "ridge": "w"},
                "approach": {"to": [300.0, 272.0, 10.0], "width": 2.2},
            },
            {
                "id": "D6-02", "use": "Signal tower", "e": 151.0, "s": 470.0, "w": 8.0, "d": 8.0, "yaw": 0.0,
                "storeys": 2, "door": "E", "te": 159.0, "ts": 470.0, "floor": 24.45, "gradeMin": 23.9, "gradeMax": 24.1,
                "pad": {"h": 24.0, "margin": [1.0, 1.0, 1.0, 1.0]},
                "eaves": {"N": 1.2, "S": 1.2, "E": 1.2, "W": 1.2},
                "roof": {"form": "hip", "pitch": 28, "ridge": "w"},
                "approach": {"to": [159.0, 470.0, 24.0], "width": 2.2},
            },
        ]
        # Build valid ST-47, ST-55b, ST-05d flights for stairs() verification.
        st47_pts, st47_fl, d_pos, z_pos = [], [], 271.0, 10.8
        for idx, n_ris in enumerate(bc.BOAT_FLIGHTS):
            p = [round(d_pos, 3), 208.0, round(z_pos, 3)]
            d_pos -= n_ris * bc.BOAT_GOING
            z_pos -= n_ris * 10.0 / sum(bc.BOAT_FLIGHTS)
            q = [round(d_pos, 3), 208.0, round(z_pos, 3)]
            st47_pts.extend((p, q))
            st47_fl.append({"id": f"ST-47-F{idx + 1}", "street": "ST-47", "width": 3.0, **levels.flight(p, q, n_ris)})
            d_pos -= bc.BOAT_REST
        st55_pts = [[186.0, 288.0, 4.0], [189.0, 288.0, 2.2], [190.5, 288.0, 2.2], [193.5, 288.0, 0.4]]
        st55_fl = [
            {"id": "ST-55b-F1", "street": "ST-55b", "width": 3.0, **levels.flight(st55_pts[0], st55_pts[1], 11)},
            {"id": "ST-55b-F2", "street": "ST-55b", "width": 3.0, **levels.flight(st55_pts[2], st55_pts[3], 11)},
        ]
        st05_pts = [[159.0, 460.0, 20.0], [159.0, 463.2, 22.0], [159.0, 464.7, 22.0], [159.0, 467.9, 24.0]]
        st05_fl = [
            {"id": "ST-05d-F1", "street": "ST-05d", "width": 3.0, **levels.flight(st05_pts[0], st05_pts[1], 12)},
            {"id": "ST-05d-F2", "street": "ST-05d", "width": 3.0, **levels.flight(st05_pts[2], st05_pts[3], 12)},
        ]
        streets = [
            {"id": "ST-01", "source": 0, "name": "Cart", "width": 4.0, "kind": "paved", "cart": True,
             "points": [[280.0, 272.0, 10.0], [310.0, 272.0, 10.0], [310.0, 272.0, 10.0]]},
            {"id": "ST-03", "source": 3, "name": "Carrier", "width": 4.0, "kind": "paved", "cart": False,
             "points": [[280.0, 272.0, 10.0], [280.0, 260.0, 10.0]]},
            {"id": "ST-10", "source": 10, "name": "Walk", "width": 4.0, "kind": "paved", "cart": False,
             "points": [[159.0, 467.9, 24.0], [159.0, 472.0, 24.0]]},
            {"id": "ST-47", "source": 47, "name": "Boat", "width": 3.0, "kind": "stair", "cart": False, "points": st47_pts},
            {"id": "ST-55b", "source": 55, "name": "Water", "width": 3.0, "kind": "stair", "cart": False, "points": st55_pts},
            {"id": "ST-05d", "source": 5, "name": "Climb", "width": 3.0, "kind": "stair", "cart": False, "points": st05_pts},
            {"id": "ST-58", "source": 58, "name": "Arch", "width": 5.0, "kind": "deck", "cart": False, "points": south_deck},
        ]
        city = {
            "lots": lots,
            "streets": streets,
            "stairs": st47_fl + st55_fl + st05_fl,
            "courts": [{"id": "Practice", "e": 280.0, "s": 247.0, "w": 18.0, "d": 22.0, "h": 10.0}],
            "terraces": [{"id": "T1", "h": 10.0, "poly": [[280.0, 243.0], [298.0, 243.0], [298.0, 247.0], [280.0, 247.0]]}],
            "retaining": [{"id": "RW-001", "kind": "retaining", "above": "street", "below": "garden",
                           "line": [[280.0, 274.0, 10.2, 8.0], [310.0, 274.0, 10.2, 8.0]]}],
            "profile": [
                {"e": 278.5, "s": 261.0, "h": 10.0, "name": "Lantern turn", "d": 0.0},
                {"e": 280.0, "s": 259.0, "h": 10.0, "name": "Wall end", "d": 2.5},
                {"e": 168.634, "s": 344.902, "h": 8.0, "name": "Crown", "d": 0.0},
            ],
            "sightline": {"from": [291.0, 259.0, 10.0], "eye": 11.6, "to": [249.0, 322.3, 22.0],
                          "length": 76.0, "clear": 4.0, "horizon": [[30.0, 10.0], [60.0, 14.0]]},
            "walls": [
                {"id": "Bank wall", "top": 15.0, "thickness": 0.30,
                 "line": [[277.2, 260.0, 15.0, 10.0], [277.2, 275.0, 15.0, 10.0], [250.0, 320.0, 15.0, 10.0]],
                 "openings": [{"id": "SJ-03-court", "shape": "rect", "from": [277.2, 265.52], "to": [277.2, 266.52],
                               "mesh_from": [277.35, 265.45], "mesh_to": [277.35, 266.45], "sill": 10.76, "head": 11.75}]},
                {"id": "Slip screen", "top": 13.0, "thickness": 0.30,
                 "line": [[271.8, 250.0, 13.0, 10.0], [271.8, 272.0, 13.0, 10.0]],
                 "openings": [{"id": "SJ-03-slip", "shape": "rect", "from": [271.8, 268.17], "to": [271.8, 269.45],
                               "sill": 10.44, "head": 11.9}]},
                {"id": "Court reveal", "parent": "Bank wall", "top": 12.2, "thickness": 0.14,
                 "line": [[277.35, 266.55, 12.2, 10.0], [276.15, 267.10, 12.2, 10.0]]},
                {"id": "Slip reveal", "parent": "Slip screen", "top": 12.0, "thickness": 0.14,
                 "line": [[271.8, 269.55, 12.0, 10.0], [269.8, 270.56, 12.0, 10.0]]},
            ],
            "covers": [{"id": "West walk", "e": 274.0, "s": 246.0, "w": 3.0, "d": 14.0, "top": 13.5}],
            "trees": [[290.0, 270.0, 10.0, 2.0]],
            "piers": bc.piers(),
            "crossings": [
                {"id": "North", "centre": [140.434, 158.827], "yaw": 0.988, "deck": north_deck,
                 "soffit": {"centre": {"springing": 2.1, "crown": 6.5}},
                 "piers": [{"offset": -9.0, "thick": 2.0}, {"offset": 9.0, "thick": 2.0}]},
                {"id": "South", "centre": [168.634, 344.902], "yaw": -18.435, "deck": south_deck,
                 "flights": south_fl, "soffit": {"centre": {"springing": 1.5, "crown": 6.75}}},
            ],
            "water": {
                "level": 0.0,
                "shore": {k: v.tolist() for k, v in rings.items()},
                "polygons": [{"id": "Estuary", "outer": [[-300, -100], [400, -100], [400, 600], [-300, 600]],
                              "holes": [rings["island"].tolist()]}],
                "skiff": [[140.0, 150.0], [168.0, 350.0]],
            },
        }
        plan = {"lots": copy.deepcopy(lots)}
        base = {
            **_fast_grid(),
            "coast_a": np.array([[0.0, 131.0]]), "coast_b": np.array([[260.0, 131.0]]),
            "coast_sa": np.array([0.8]), "coast_sb": np.array([0.8]),
            "coast_fa": np.array([-0.5]), "coast_fb": np.array([-0.5]),
            "coast_kind": np.array(["cliff"]),
        }
        g = ground.Ground(city, base)
        return city, plan, g

    def test_verify_geometry_fits_ways_stairs_and_levels(self):
        city, plan, g = self._synth_verify_bundle()
        poly = np.array([[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0]])
        self.assertEqual(verify.poly_seg_dist(poly, (5.0, 5.0), (15.0, 5.0)), 0.0)
        self.assertEqual(verify.poly_seg_dist(poly, (-2.0, 5.0), (12.0, 5.0)), 0.0)
        self.assertAlmostEqual(verify.poly_seg_dist(poly, (12.0, 5.0), (15.0, 5.0)), 2.0)
        self.assertLess(len(list(verify.segments(city, decks=False))), len(list(verify.segments(city, decks=True))))
        self.assertFalse(verify.valid_flight({"risers": 0, "rise": 0.15, "going": 0.3, "from": [0, 0, 0], "to": [1, 0, 1]}))

        verify.FAILS.clear()
        try:
            with patch.object(forks, "walls", return_value=[]), contextlib.redirect_stdout(io.StringIO()):
                verify.check("ok-case", True, "good")
                verify.check("fail-case", False, "bad")
                self.assertIn("fail-case", verify.FAILS)
                verify.FAILS.clear()

                # Trigger wet lot, overlapping pair, street overlap, and bad eave in fits().
                bad_city = copy.deepcopy(city)
                bad_city["lots"].append(dict(bad_city["lots"][0], id="D4-98", e=140.0, s=155.0, eaves={"N": -0.1, "S": 0.2, "E": 0.2, "W": 0.2}))
                bad_city["lots"].append(dict(bad_city["lots"][0], id="D4-99", e=285.5, s=286.0))
                bad_city["lots"].append(dict(bad_city["lots"][0], id="D4-97", e=285.5, s=272.0))
                bad_plan = {"lots": copy.deepcopy(bad_city["lots"])}
                verify.fits(bad_city, bad_plan, g)

                # Trigger short approach, steep approach, and stairs failures (duplicate, consecutive, unstepped).
                ways_city = copy.deepcopy(city)
                ways_city["lots"][0]["te"], ways_city["lots"][0]["ts"] = 200.0, 200.0
                ways_city["lots"][0]["floor"] = 15.0
                ways_city["stairs"].append(copy.deepcopy(ways_city["stairs"][0]))
                ways_city["streets"].append({"id": "ST-99", "source": 99, "name": "BadStair", "width": 3.0, "kind": "stair", "cart": False,
                                             "points": [[10.0, 10.0, 0.0], [15.0, 10.0, 2.0]]})
                ways_city["stairs"].append({"id": "ST-99-F1", "street": "ST-99", "width": 2.5, "risers": 2, "rise": 0.15,
                                            "going": 0.3, "from": [10.0, 10.0, 0.0], "to": [15.0, 10.0, 2.0]})
                ways_city["streets"].append({"id": "ST-98", "source": 98, "name": "Drop", "width": 3.0, "kind": "stair", "cart": False,
                                             "points": [[20.0, 10.0, 0.0], [22.0, 10.0, 1.0]]})
                verify.ways(ways_city, g)

                # Exercise levels() including the err > 0.03 diagnostic print.
                lvl_city = copy.deepcopy(city)
                lvl_city["profile"][0]["h"] = 99.0
                verify.levels(lvl_city, plan, g)
        finally:
            verify.FAILS.clear()

    def test_verify_masonry_verges_views_water_runtime_and_main(self):
        city, plan, g = self._synth_verify_bundle()
        verify.FAILS.clear()
        try:
            with patch.object(forks, "walls", return_value=[]), contextlib.redirect_stdout(io.StringIO()):
                verify.masonry(city, g)
                verify.verges(city, g)

                # Court water ray rejection branches: bad yaw, outside estuary, solid wall, one wall, blocking lot.
                self.assertFalse(verify.court_water_ray(city, g, 10.0, 100.0))
                self.assertFalse(verify.court_water_ray(city, g, 152.75, 1000.0))
                no_open = copy.deepcopy(city)
                no_open["walls"][0]["openings"] = []
                self.assertFalse(verify.court_water_ray(no_open, g, 152.75, 265.0))
                one_wall = copy.deepcopy(city)
                one_wall["walls"] = [one_wall["walls"][0]]
                self.assertFalse(verify.court_water_ray(one_wall, g, 152.75, 265.0))
                lot_block = copy.deepcopy(city)
                lot_block["lots"].append(dict(lot_block["lots"][0], id="D4-BLK", e=260.0, s=275.0, w=20.0, d=20.0))
                self.assertFalse(verify.court_water_ray(lot_block, g, 152.75, 265.0))

                # Views: include a wall crossing the beacon sightline & a lot overlapping the strip.
                v_city = copy.deepcopy(city)
                v_city["walls"][0]["line"].append([288.0, 285.0, 15.0, 10.0])
                v_city["lots"].append(dict(v_city["lots"][0], id="D4-HIT", e=270.0, s=290.6))
                verify.views(v_city, g)

                fake_draw = {"island_m2": 21040.0, "north": (48.8, (0, 0), (0, 48.8)), "south": (41.9, (0, 0), (0, 41.9))}
                with patch.object(verify.drawing, "check", return_value=fake_draw):
                    verify.water(city, g)

                # Runtime page verification in temp dir (valid + missing doors file + tampered hash).
                with tempfile.TemporaryDirectory() as tmp:
                    out = Path(tmp)
                    cov_rows = [{"id": "COV_1", "boxCm": [0, 0, 0, 400, 400, 400]}]
                    cov_raw = rt.dump({"schemaVersion": rt.SCHEMA, "revision": rt.REVISION, "kind": "Cover",
                                       "district": 4, "page": 1, "rows": cov_rows})
                    (out / "SJ_Cover_D4_01.json").write_bytes(cov_raw)
                    (out / "ShuangjinBuildings.json").write_bytes(rt.dump({
                        "schemaVersion": rt.SCHEMA, "revision": rt.REVISION,
                        "parts": [{"kind": "Cover", "district": 4, "page": 1, "count": 1,
                                   "sha256": hashlib.sha256(cov_raw).hexdigest()}],
                    }))
                    with patch.object(rt, "OUT", out):
                        verify.runtime(city)
                        door_raw = rt.dump({"schemaVersion": rt.SCHEMA, "revision": rt.REVISION, "kind": "Doors",
                                            "district": 4, "page": 1, "rows": [{"doorId": "D_1", "buildingId": "D4-49"}]})
                        (out / "SJ_Doors_D4_01.json").write_bytes(door_raw)
                        (out / "ShuangjinDoors.json").write_bytes(rt.dump({
                            "schemaVersion": rt.SCHEMA, "revision": rt.REVISION,
                            "parts": [{"kind": "Doors", "district": 4, "page": 1, "count": 1, "sha256": "0" * 64}],
                        }))
                        verify.runtime(city)

                # main() returns 0 on clean run and 1 when a failure is recorded.
                verify.FAILS.clear()
                noop = lambda *a, **k: None
                with patch.object(verify, "load_city", return_value=city), \
                        patch.object(verify, "load_plan", return_value=plan), \
                        patch.object(verify.ground, "load", return_value=g), \
                        patch.multiple(verify, fits=noop, ways=noop, levels=noop, masonry=noop,
                                       verges=noop, views=noop, water=noop, runtime=noop):
                    self.assertEqual(verify.main(), 0)
                    verify.FAILS.append("synthetic")
                    self.assertEqual(verify.main(), 1)
        finally:
            verify.FAILS.clear()


if __name__ == "__main__":
    unittest.main()
