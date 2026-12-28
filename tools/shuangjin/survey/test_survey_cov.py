"""Focused unit coverage for Shuangjin survey geometry, ground, runtime, and analysis modules."""
from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from tools.shuangjin.survey import (
    district_coverage as dc,
    drawing,
    forks,
    geom,
    ground,
    levels,
    noise,
    plot,
    roof_reach,
    runtime_data as rt,
    shore,
)


def _make_lot(lot_id: str, e: float, s: float, *, w: float = 8.0, d: float = 6.0, yaw: float = 0.0,
              storeys: int = 1, door: str = "S", family: str = "merchant", landmark: bool = False,
              frontage: str = "TimberArcade", floor: float = 4.3, pad_h: float = 4.0,
              margin=(1.0, 1.0, 1.0, 1.0), eaves=None, ridge: str = "w", pitch: int = 30,
              te: float | None = None, ts: float | None = None, to_h: float | None = None) -> dict:
    te = e if te is None else te
    ts = s + d / 2 + 2.0 if ts is None else ts
    to_h = pad_h if to_h is None else to_h
    return {
        "id": lot_id, "use": "Shop", "e": e, "s": s, "w": w, "d": d, "yaw": yaw,
        "storeys": storeys, "door": door, "te": te, "ts": ts, "family": family,
        "landmark": landmark, "upkeep": "DailyTrade", "frontage": frontage,
        "floor": floor, "gradeMin": pad_h - 0.1, "gradeMax": pad_h + 0.1,
        "pad": {"h": pad_h, "margin": list(margin)},
        "eaves": eaves or {"N": 0.5, "S": 0.5, "E": 0.5, "W": 0.5},
        "roof": {"form": "gable", "pitch": pitch, "ridge": ridge},
        "approach": {"to": [te, ts, to_h], "width": 2.2},
    }


def _make_base_grid(h_val: float = 6.0, terrace_val: float = 0.0, wild_val: float = 0.0) -> dict:
    shape = (160, 160)
    h = np.full(shape, h_val, dtype=np.float32)
    terrace = np.full(shape, terrace_val, dtype=np.float32)
    wild = np.full(shape, wild_val, dtype=np.float32)
    return {
        "h": h, "terrace": terrace, "wild": wild,
        "coast_a": np.array([[0.0, 0.0], [100.0, 0.0], [0.0, 100.0]], dtype=float),
        "coast_b": np.array([[100.0, 0.0], [100.0, 100.0], [0.0, 0.0]], dtype=float),
        "coast_sa": np.log([60.0, 2.3, 0.34]),
        "coast_sb": np.log([60.0, 2.3, 0.34]),
        "coast_fa": np.array([-1.8, -0.7, -0.1]),
        "coast_fb": np.array([-1.8, -0.7, -0.1]),
        "coast_kind": np.array(["quay", "cliff", "slope"]),
    }


class GeomAndNoiseTests(unittest.TestCase):
    def test_flatten_path_all_commands_and_area(self):
        pts = geom.flatten_path("M 0 0 10 0 H 20 V 10 Q 20 20 10 20 T 0 10 L 0 0 Z", step=5.0)
        self.assertGreater(len(pts), 8)
        t_no_ctrl = geom.flatten_path("M 0 0 T 6 0", step=3.0)
        np.testing.assert_allclose(t_no_ctrl[-1], [6.0, 0.0])
        sq = np.array([[0.0, 0.0], [10.0, 0.0], [10.0, 5.0], [0.0, 5.0]])
        self.assertAlmostEqual(abs(geom.area(sq)), 50.0)

    def test_inside_scalar_small_large_and_outside_box(self):
        poly = np.array([[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0]])
        self.assertTrue(bool(geom.inside(poly, 5.0, 5.0)))
        self.assertFalse(bool(geom.inside(poly, 20.0, 20.0)))
        out = geom.inside(poly, np.array([25.0, 30.0]), np.array([25.0, 30.0]))
        self.assertFalse(out.any())
        gx, gy = np.meshgrid(np.linspace(-2.0, 12.0, 8), np.linspace(-2.0, 12.0, 8))
        hits = geom.inside(poly, gx, gy)
        self.assertGreater(int(hits.sum()), 10)
        self.assertFalse(bool(hits[0, 0]))

    def test_distances_rects_overlap_hits_resample_and_simplify(self):
        d0, t0 = geom.seg_dist((2.0, 2.0), (2.0, 2.0), np.array([5.0]), np.array([6.0]))
        self.assertAlmostEqual(float(d0[0]), 5.0)
        self.assertAlmostEqual(float(t0[0]), 0.0)
        open_d = geom.line_dist([(0, 0), (10, 0), (10, 10)], np.array([0.0]), np.array([5.0]), closed=False)
        closed_d = geom.line_dist([(0, 0), (10, 0), (10, 10)], np.array([0.0]), np.array([5.0]), closed=True)
        self.assertGreater(float(open_d[0]), float(closed_d[0]))

        lot = _make_lot("D1-01", 10.0, 20.0, w=8.0, d=6.0, yaw=90.0, door="E")
        for s_name in "NSEW":
            self.assertEqual(len(geom.side_vec(s_name)), 2)
        dp = geom.door_point(lot)
        self.assertAlmostEqual(dp[0], 10.0, places=5)
        self.assertAlmostEqual(dp[1], 24.0, places=5)
        u, v = geom.lot_local(lot, dp[0], dp[1])
        self.assertAlmostEqual(float(u), 4.0, places=5)
        self.assertAlmostEqual(float(v), 0.0, places=5)

        r1 = geom.lot_rect(lot)
        r2 = geom.rect(10.0, 20.0, 8.0, 6.0, 0.0)
        r3 = geom.rect(50.0, 50.0, 4.0, 4.0, 0.0)
        degen = np.array([[0.0, 0.0], [0.0, 0.0], [2.0, 0.0], [2.0, 2.0]])
        self.assertTrue(geom.convex_overlap(r1, r2))
        self.assertFalse(geom.convex_overlap(r1, r3))
        self.assertFalse(geom.convex_overlap(degen, r3))
        self.assertIsNone(geom.seg_hits((0, 0), (10, 0), (0, 2), (10, 2)))
        self.assertIsNotNone(geom.seg_hits((0, 0), (10, 10), (0, 10), (10, 0)))

        res = geom.resample([[0, 0, 1], [10, 0, 3]], 2.5)
        self.assertEqual(len(res), 5)
        short = np.array([[0.0, 0.0], [1.0, 1.0]])
        np.testing.assert_array_equal(geom.simplify(short, 0.1), short)
        zig = np.array([[0.0, 0.0], [0.0, 0.0], [5.0, 3.0], [10.0, 0.0]])
        self.assertEqual(len(geom.simplify(zig, 0.5)), 3)
        loop = np.array([[0.0, 0.0], [2.0, 2.0], [0.0, 0.0]])
        self.assertEqual(len(geom.simplify(loop, 0.5)), 3)

    def test_noise_functions_deterministic(self):
        e = np.array([10.0, 25.0, 40.0])
        s = np.array([15.0, 30.0, 45.0])
        v = noise.value(e, s, 10.0, seed=2)
        f = noise.fbm(e, s, 20.0, octaves=3, seed=3)
        r = noise.ridged(e, s, 30.0, octaves=2, seed=4)
        self.assertEqual(v.shape, (3,))
        self.assertEqual(f.shape, (3,))
        self.assertTrue(((r >= 0.0) & (r <= 1.0)).all())


class DrawingAndShoreTests(unittest.TestCase):
    def test_drawing_paths_form_lines_and_check(self):
        # Synthetic coast + island tuned to check()'s exact geometry assertions.
        coast_d = "M 0 0 L 400 0 L 400 500 L 0 500 L 0 370.04 L 300 370.04 L 300 131.2 L 0 131.2 Z"
        island_d = "M 50 180 L 190 180 L 190 330.2857 L 50 330.2857 Z"
        html = (
            f'<svg><path id="coast" d="{coast_d}"/><path id="island" d="{island_d}"/>'
            '<g fill="none" stroke="#707f6d"><path d="M 10 10 L 30 10"/><path d="M 10 20 L 30 20"/></g></svg>'
        )
        with tempfile.TemporaryDirectory() as tmp:
            html_path = Path(tmp) / "index.html"
            html_path.write_text(html, encoding="utf-8")
            with patch.object(drawing, "PLAN_HTML", html_path), patch.object(
                drawing, "load_plan", return_value={"pool": [[220, 180], [260, 180], [260, 220], [220, 220]]}
            ):
                with self.assertRaises(RuntimeError):
                    drawing._path("nonexistent")
                forms = drawing.form_lines(step=10.0)
                self.assertEqual(len(forms), 2)
                res = drawing.check()
                self.assertAlmostEqual(res["island_m2"], 21040.0, delta=10.0)
                self.assertAlmostEqual(res["north"][0], 48.8, delta=0.2)
                self.assertAlmostEqual(res["south"][0], 41.9, delta=0.2)

    def test_shore_rings_kinds_segments_steepen_and_on_land(self):
        fake_shores = {
            "mainland": np.array([[350.0, 598.0], [200.0, 400.0], [100.0, 140.0], [-36.0, 29.0], [350.0, 598.0]]),
            "island": np.array([[80.0, 200.0], [160.0, 200.0], [160.0, 280.0], [80.0, 280.0]]),
            "inlet": np.array([[220.0, 200.0], [260.0, 200.0], [260.0, 240.0], [220.0, 240.0]]),
        }
        with patch.object(shore, "shores", return_value=fake_shores):
            rings = shore.land_rings()
        self.assertIn("mainland", rings)
        self.assertEqual(shore.kind_at("island", 100, 250), "quay")
        self.assertEqual(shore.kind_at("inlet", 240, 220), "quay")
        self.assertEqual(shore.kind_at("mainland", -40, 200), "flat")
        self.assertEqual(shore.kind_at("mainland", 10, 20), "flat")
        self.assertEqual(shore.kind_at("mainland", 360, 200), "slope")
        self.assertEqual(shore.kind_at("mainland", 200, 610), "slope")
        self.assertEqual(shore.kind_at("mainland", 50, 80), "cliff")
        self.assertEqual(shore.kind_at("mainland", 50, 50), "slope")
        self.assertEqual(shore.kind_at("mainland", 120, 140), "quay")
        self.assertEqual(shore.kind_at("mainland", 240, 208), "landing")
        self.assertEqual(shore.kind_at("mainland", 200, 560), "slope")
        self.assertEqual(shore.kind_at("mainland", 200, 300), "cliff")

        synth = {
            "mainland": np.array([
                [0.0, 0.0], [1000.0, 0.0], [260.0, 150.0], [240.0, 205.0], [240.0, 211.0],
                [240.0, 230.0], [240.0, 240.0], [240.0, 300.0], [120.0, 140.0], [100.0, 140.0],
            ]),
            "island": np.array([[80.0, 220.0], [90.0, 220.0], [90.0, 230.0], [80.0, 230.0]]),
            "inlet": np.array([[235.0, 225.0], [260.0, 225.0], [260.0, 245.0], [235.0, 245.0]]),
        }
        coast = shore.coast_segments(synth)
        self.assertIn("landing", set(coast["kind"]))
        self.assertIn("cliff", set(coast["kind"]))
        steep = shore.steepen(coast, [[242.0, 270.0, 12.0], [242.0, 275.0, 14.0]])
        self.assertEqual(len(steep["sa"]), len(coast["a"]))
        land_mask = shore.on_land(synth, np.array([85.0, 250.0, -50.0]), np.array([225.0, 235.0, -50.0]))
        self.assertTrue(bool(land_mask[0]))
        self.assertFalse(bool(land_mask[1]))
        self.assertFalse(bool(land_mask[2]))


class LevelsTests(unittest.TestCase):
    def test_clip_network_and_solve_on_synthetic_plan(self):
        self.assertIsNone(levels._clip((0.0, 0.0), (0.0, 10.0), (5.0, 0.0, 5.0, 10.0)))
        self.assertEqual(levels._clip((6.0, 0.0), (6.0, 10.0), (5.0, 0.0, 5.0, 10.0)), (0.0, 1.0))
        self.assertIsNotNone(levels._clip((0.0, 0.0), (10.0, 10.0), (2.0, 2.0, 4.0, 4.0)))
        self.assertAlmostEqual(levels.gallery_level(218.0), 10.8)
        self.assertAlmostEqual(levels.gallery_level(247.0), 10.0)

        streets = [[4.0, [[82.0, 229.0], [55.0, 226.0]]] for _ in range(23)]
        streets[0] = [4.0, [[82.0, 229.0], [100.0, 229.0], [118.0, 217.0]]]
        streets[1] = [4.0, [[100.0, 229.0], [100.0, 250.0]]]
        streets[22] = [3.0, [[290.0, 230.0], [305.0, 230.0]]]
        plan = {
            "streets": streets,
            "courts": [["Market", 90.0, 224.0, 20.0, 10.0]],
            "profile": [[100.0, 250.0, 3.0, "Station", 0.0]],
        }
        out = levels.solve(plan)
        self.assertTrue(out["ok"])
        self.assertIn((296.0, 230.0), out["fixed"])
        self.assertAlmostEqual(out["h"][(82.0, 229.0)], 2.0)

    def test_flights_watch_slope_and_split_edges(self):
        pts, rows = levels.flights((159.0, 460.0), (159.0, 470.0), 20.0, 24.0)
        self.assertEqual([r["risers"] for r in rows], [12, 12])
        self.assertEqual(len(pts), 6)
        with self.assertRaisesRegex(ValueError, "Watch stair"):
            levels.flights((159.0, 465.0), (159.0, 470.0), 20.0, 24.0)
        with self.assertRaisesRegex(ValueError, "No room for stair landings"):
            levels.flights((0.0, 0.0), (2.6, 0.0), 0.0, 0.01)
        # Span shrinks and flight splits cleanly around a doorway.
        pts2, rows2 = levels.flights((0.0, 0.0), (10.0, 0.0), 0.0, 2.45, doorways=[(5.0, 0.0)])
        self.assertEqual(len(rows2), 2)
        self.assertGreater(len(pts2), 4)
        # Doorway too close to flight start leaves no room to split.
        with self.assertRaisesRegex(ValueError, "No room to split stair"):
            levels.flights((0.0, 0.0), (6.92, 0.0), 0.0, 2.465, doorways=[(1.5, 0.0)])


class ForksTests(unittest.TestCase):
    def test_walls_cuts_beds_split_and_cobbled(self):
        city = {
            "streets": [
                {"id": "U1", "width": 4.0, "points": [[0.0, 0.0, 5.0], [10.0, 0.0, 5.0]]},
                {"id": "L1", "width": 4.0, "points": [[0.0, 2.0, 3.0], [10.0, 2.0, 4.9]]},
                {"id": "U2", "width": 4.0, "points": [[20.0, 2.0, 5.0], [30.0, 2.0, 5.0]]},
                {"id": "L2", "width": 4.0, "points": [[20.0, 0.0, 3.0], [30.0, 0.0, 4.9]]},
            ]
        }

        class FakeGround:
            def _street(self, e, s):
                e_arr, s_arr = np.asarray(e, float), np.asarray(s, float)
                on = np.ones(e_arr.shape, bool)
                first = e_arr < 15.0
                up_zone = np.where(first, s_arr < 1.0, s_arr > 1.0)
                x_loc = np.where(first, e_arr, e_arr - 20.0)
                low_h = 3.0 + 1.9 * np.clip(x_loc / 10.0, 0.0, 1.0)
                return on, np.where(up_zone, 5.0, low_h), np.zeros(e_arr.shape, bool)

        fake_forks = (
            ("F1", "U1", "L1", (2.0, 1.0), forks.KERB, ((0.5, 0.9), (1.4, 1.0)),
             ((0.4, 0.8), (2.2, 0.8), (2.2, 2.2), (0.4, 2.2))),
            ("F2", "U2", "L2", (22.0, 1.0), forks.FLUSH, (), ()),
        )
        g = FakeGround()
        forks.walls.cache_clear()
        try:
            with patch.object(forks.frame, "load_city", return_value=city), patch.object(forks, "FORKS", fake_forks):
                ws = forks.walls(g)
                self.assertEqual(len(ws), 2)
                self.assertGreater(len(list(forks.cuts(g))), 2)
                self.assertEqual(len(forks.beds(g)), 1)
                e = np.array([1.0, 3.0, 3.0, 23.0, 90.0])
                s = np.array([1.2, 0.5, 1.5, 0.5, 90.0])
                h = np.full(5, 4.0)
                sp = forks.split(g, e, s, h)
                self.assertEqual(sp.shape, (5,))
                self.assertAlmostEqual(float(sp[-1]), 4.0)
                cob = forks.cobbled(g, np.array([[1.2, 50.0]]), np.array([[1.4, 50.0]]), np.array([[3.5, 3.5]]))
                self.assertEqual(cob.shape, (1, 2))
                self.assertGreater(float(cob[0, 0]), 3.5)
                self.assertAlmostEqual(float(cob[0, 1]), 3.5)
        finally:
            forks.walls.cache_clear()


class RoofReachTests(unittest.TestCase):
    def test_roofs_gaps_links_spread_and_main(self):
        self.assertEqual(roof_reach.Move().reach(-2.0), -1.0)
        self.assertGreater(roof_reach.Move(2, 4, hang=3.2).reach(5.0), 30.0)
        city = {
            "water": {"shore": {"island": [[0.0, 0.0], [40.0, 0.0], [40.0, 40.0], [0.0, 40.0]]}},
            "lots": [
                _make_lot("D2-01", 20.0, 20.0, w=8.0, d=6.0, ridge="w"),
                _make_lot("D4-01", 60.0, 20.0, w=8.0, d=6.0, ridge="d"),
                _make_lot("D4-02", 72.0, 20.0, w=6.0, d=6.0, ridge="w"),
                _make_lot("D4-03", 84.0, 20.0, w=8.0, d=6.0, ridge="w"),
                _make_lot("D4-04", 86.0, 20.0, w=8.0, d=6.0, ridge="w"),
                _make_lot("D6-02", 52.0, 20.0, w=8.0, d=8.0, ridge="w"),
                _make_lot("D5-99", 400.0, 20.0, w=8.0, d=6.0, ridge="w"),
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            (stage / "Manifest").mkdir(parents=True)
            (stage / "Placements").mkdir(parents=True)
            (stage / "Manifest/Houses.json").write_text(json.dumps({"meshes": [
                {"name": "M_House", "max": [4, 3, 6.0]},
                {"name": "M_Tall", "max": [4, 3, 18.0]},
                {"name": "M_Fixtures", "max": [1, 1, 99.0]},
            ]}), encoding="utf-8")
            (stage / "Manifest/Landmarks.json").write_text(json.dumps({"meshes": [
                {"name": "M_Tower", "max": [4, 4, 24.0]},
            ]}), encoding="utf-8")
            (stage / "Placements/houses.json").write_text(json.dumps({"rows": [
                {"owner": "D2-01", "mesh": "M_House", "at": [0, 0, 400]},
                {"owner": "D4-01", "mesh": "M_House", "at": [0, 0, 400]},
                {"owner": "D4-02", "mesh": "M_Tall", "at": [0, 0, 400]},
                {"owner": "D4-03", "mesh": "M_House", "at": [0, 0, 400]},
                {"owner": "D4-04", "mesh": "M_House", "at": [0, 0, 400]},
                {"owner": "D5-99", "mesh": "M_House", "at": [0, 0, 400]},
                {"owner": "D4-01", "mesh": "M_Fixtures", "at": [0, 0, 400]},
            ]}), encoding="utf-8")
            (stage / "Placements/landmarks.json").write_text(json.dumps({"rows": [
                {"owner": "D6-02", "mesh": "M_Tower", "at": [0, 0, 1200]},
            ]}), encoding="utf-8")
            buf = io.StringIO()
            with patch.object(roof_reach, "STAGE", stage), patch.object(roof_reach, "load_city", return_value=city):
                rows = roof_reach.roofs(city)
                gap, wall = roof_reach.gaps(rows)
                self.assertEqual(gap[3, 4], 0.0)
                self.assertTrue(np.isinf(gap[0, 6]))
                self.assertGreater(wall[1, 3], 15.0)
                ok = roof_reach.links(rows, gap, wall, roof_reach.MOVES["2 steps, glide 4:1"])
                reached = roof_reach.spread(ok, 5)
                self.assertTrue(bool(reached[0]))
                with contextlib.redirect_stdout(buf):
                    roof_reach.main()
            self.assertIn("narrowest roof gap", buf.getvalue())


class PlotTests(unittest.TestCase):
    def test_draw_fine_and_coarse_sheets(self):
        city = {
            "banks": [
                {"kind": "quay", "line": [[0, 2], [20, 2]]},
                {"kind": "cliff", "line": [[0, 18], [20, 18]], "crest": [[0, 16], [20, 16]]},
                {"kind": "landing", "line": [[2, 4], [6, 4]]},
                {"kind": "slope", "line": [[10, 4], [14, 4]]},
            ],
            "retaining": [
                {"kind": "kerb", "line": [[1, 6], [5, 6]]},
                {"kind": "garden", "line": [[6, 6], [10, 6]]},
                {"kind": "retaining", "line": [[11, 6], [15, 6]]},
                {"kind": "bund", "line": [[16, 6], [19, 6]]},
            ],
            "lots": [
                _make_lot("D1-01", 6.0, 10.0, w=4.0, d=4.0, landmark=True, te=6.0, ts=14.0),
                _make_lot("D2-02", 14.0, 10.0, w=4.0, d=4.0, landmark=False, te=14.0, ts=14.0),
            ],
            "walls": [{"line": [[2, 8], [18, 8]]}],
            "covers": [{"e": 4, "s": 12, "w": 6, "d": 3}],
            "piers": [{"line": [[1, 1], [5, 1]], "width": 2.0}],
            "crossings": [{"deck": [[8, 1], [12, 19]], "width": 2.0}],
            "water": {"skiff": [[1, 1], [19, 1]]},
            "sightline": {"from": [2, 2], "to": [18, 18]},
            "rill": {"line": [[3, 15], [17, 15]]},
            "streets": [{"points": [[2, 14, 4.0], [18, 14, 5.0]]}],
        }

        class FakeGround:
            def surface(self, e, s):
                z = (e - 4.0) * 0.6 + (s - 4.0) * 0.4
                zone = np.ones(e.shape, dtype=np.int8)
                zone[e < 4.0] = 0
                zone[(e >= 4.0) & (e < 6.0)] = 2
                zone[(e >= 6.0) & (e < 8.0)] = 3
                zone[(e >= 8.0) & (e < 10.0)] = 4
                zone[(e >= 10.0) & (e < 12.0)] = 5
                zone[e >= 16.0] = 6
                return z, zone

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            with patch.object(plot, "OUT", out_dir), patch.object(plot, "load_city", return_value=city), patch.object(
                plot.ground, "load", return_value=FakeGround()
            ):
                p1 = plot.draw("fine", 0, 0, 20, 20, 5.0, labels=True)
                p2 = plot.draw("coarse", 0, 0, 20, 20, 1.6, labels=False)
                self.assertTrue(p1.is_file())
                self.assertTrue(p2.is_file())
                self.assertGreater(p1.stat().st_size, 100)


class GroundTests(unittest.TestCase):
    def _synthetic_ground_and_city(self):
        base = _make_base_grid(h_val=6.0, terrace_val=0.5, wild_val=0.6)
        # Put a gentle ramp in h so contours, cliffs, and open ground vary.
        yy, xx = np.mgrid[0:160, 0:160]
        base["h"] = (4.0 + 0.02 * xx + 0.01 * yy).astype(np.float32)
        city = {
            "water": {"shore": {
                "mainland": [[0.0, 0.0], [100.0, 0.0], [100.0, 100.0], [0.0, 100.0]],
                "island": [[-60.0, 10.0], [-20.0, 10.0], [-20.0, 50.0], [-60.0, 50.0]],
                "inlet": [[10.0, 0.0], [20.0, 0.0], [20.0, 10.0], [10.0, 10.0]],
            }},
            "lots": [
                _make_lot("D5-01", 30.0, 30.0, w=8.0, d=6.0, family="hillside", floor=6.5, pad_h=6.0,
                          margin=(1.0, 1.0, 1.0, 1.0), te=30.0, ts=42.0, to_h=6.4),
                _make_lot("D2-01", -40.0, 30.0, w=6.0, d=6.0, family="watch", floor=4.5, pad_h=4.0,
                          margin=(1.0, 1.0, 1.0, 1.0), te=-40.0, ts=36.0, to_h=4.0),
                # Building covering the west edge of a small court to exercise settle's non-paved kerb branch.
                _make_lot("D4-99", 80.0, 80.0, w=10.0, d=10.0, family="merchant", floor=7.5, pad_h=7.0,
                          margin=(0.2, 0.2, 0.2, 0.2), te=80.0, ts=86.0, to_h=7.0),
            ],
            "courts": [
                {"id": "Main", "e": 50.0, "s": 20.0, "w": 12.0, "d": 12.0, "h": 6.2},
                {"id": "Covered", "e": 76.0, "s": 76.0, "w": 8.0, "d": 8.0, "h": 7.0},
            ],
            "terraces": [
                {"id": "FlatT", "h": 6.3, "poly": [[24.0, 36.0], [36.0, 36.0], [36.0, 41.0], [24.0, 41.0]]},
                {"id": "SlopeP", "h": 6.8, "hSouth": 6.0, "poly": [[50.0, 40.0], [60.0, 40.0], [60.0, 50.0], [50.0, 50.0]]},
                {"id": "FarT", "h": 9.0, "poly": [[300.0, 300.0], [310.0, 300.0], [310.0, 310.0], [300.0, 310.0]]},
            ],
            "streets": [
                {"id": "ST-01", "source": 1, "width": 4.0, "kind": "paved",
                 "points": [[20.0, 42.0, 6.4], [45.0, 42.0, 6.4], [25.0, 44.0, 6.9]]},
                {"id": "ST-02", "source": 2, "width": 3.0, "kind": "stair",
                 "points": [[61.0, 21.0, 6.2], [61.0, 31.0, 4.5]]},
                {"id": "ST-47", "source": 47, "width": 3.0, "kind": "stair",
                 "points": [[72.0, 20.0, 6.0], [65.0, 20.0, 4.0]]},
                {"id": "ST-90", "source": 90, "width": 4.0, "kind": "deck",
                 "points": [[10.0, 50.0, 7.0], [15.0, 50.0, 7.0]]},
            ],
            "stairs": [{"id": "ST-02-F1", "width": 3.0, "from": [61.0, 21.0, 6.2], "to": [61.0, 31.0, 4.5]}],
            "retaining": [
                {"kind": "retaining", "above": "street", "below": "garden",
                 "line": [[20.0, 46.0, 7.0, 5.5], [40.0, 46.0, 7.0, 5.5]]},
                {"kind": "kerb", "above": "garden", "below": "yard",
                 "line": [[40.0, 60.0, 6.8, 6.0], [50.0, 60.0, 6.8, 6.0]]},
            ],
            "berm": {"line": [[88.0, 10.0], [88.0, 40.0]], "top": 9.0, "fall": 0.5, "offset": 1.0, "from": 10.0, "to": 40.0},
            "shafts": [{"id": "Well", "e": 55.0, "s": 25.0, "radius": 1.2, "floor": 2.0}],
        }
        return city, base, ground.Ground(city, base)

    def test_ground_surface_subgrade_soil_and_helpers(self):
        city, base, g = self._synthetic_ground_and_city()
        with patch.object(forks, "walls", return_value=[]):
            # Sample across every zone: water, open ground, cliff, berm, building center + wall edges,
            # court, sunk stair, sloped plane, street, hairpin, boat stair, terrace, path, apron, shaft, low_step.
            pts = np.array([
                [-5.0, -5.0], [15.0, 5.0], [95.0, 50.0], [85.0, 25.0],
                [30.0, 30.0], [26.1, 30.0], [33.9, 30.0], [30.0, 27.1], [30.0, 32.9],
                [55.0, 25.0], [61.0, 26.0], [55.0, 45.0], [30.0, 42.0], [28.0, 43.5],
                [69.0, 20.0], [30.0, 38.0], [30.0, 34.5], [45.0, 60.2], [30.0, 46.5],
                [85.5, 80.0], [-40.0, 35.0], [50.5, 40.5], [50.1, 20.1],
            ])
            h, z = g.surface(pts[:, 0], pts[:, 1], sub=False)
            hs, zs = g.surface(pts[:, 0], pts[:, 1], sub=True)
            self.assertEqual(h.shape, (len(pts),))
            self.assertEqual(hs.shape, (len(pts),))
            self.assertEqual(int(z[0]), 0)
            self.assertEqual(int(z[4]), 6)
            self.assertLessEqual(float(hs[9]), 2.01)  # well shaft floor cuts subgrade
            np.testing.assert_array_equal(z, zs)

            # Trigger _near wide-box fallback (> 600 buckets) and empty array guards.
            wide_h, _ = g.surface(np.array([-200.0, 600.0]), np.array([-200.0, 600.0]))
            self.assertEqual(wide_h.shape, (2,))
            self.assertEqual(len(g.verge(np.array([]), np.array([]), np.array([]))), 0)
            d_empty, w_empty = g.reach(np.array([]), np.array([]))
            self.assertEqual((len(d_empty), len(w_empty)), (0, 0))
            gr_empty, tu_empty = g.soil(np.array([]), np.array([]), np.array([]), np.array([]))
            self.assertEqual((len(gr_empty), len(tu_empty)), (0, 0))

            # Settle path where nearest kerb lands inside building (zone 6 -> filtered out).
            s_out = g.settle(np.array([85.5]), np.array([80.0]), np.array([6.0]))
            self.assertEqual(s_out.shape, (1,))
            # Kerb + depth + reach + soil across mainland and island.
            kerb_d, _, _ = g.kerb(np.array([49.8, 30.0, 50.0]), np.array([45.0, 38.0, 20.0]))
            self.assertLess(float(kerb_d[0]), 1.0)
            dep = g.depth(np.array([55.0, 55.0, 30.0]), np.array([25.0, 45.0, 42.0]))
            self.assertTrue((dep > 0.0).all())
            gr, tu = g.soil(pts[:, 0], pts[:, 1], z, np.full(len(pts), 0.2))
            self.assertTrue(((gr >= 0.0) & (gr <= 1.0)).all())
            self.assertTrue(((tu >= 0.0) & (tu <= 1.0)).all())

            # Module-level wrappers backed by temporary city.json + ground_base.npz.
            with tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp)
                (tmp_path / "city.json").write_text(json.dumps(city), encoding="utf-8")
                grid_path = tmp_path / "ground_base.npz"
                np.savez_compressed(grid_path, **base)
                ground.load.cache_clear()
                try:
                    with patch.object(ground, "SOURCE", tmp_path), patch.object(ground, "GRID", grid_path):
                        self.assertIsInstance(ground.height(55.0, 25.0), float)
                        self.assertEqual(ground.height(np.array([55.0]), np.array([25.0])).shape, (1,))
                        self.assertIsInstance(ground.subgrade(55.0, 25.0), float)
                        self.assertEqual(int(ground.zone(55.0, 25.0)), 5)
                        s_gr, s_tu = ground.soil(55.0, 25.0)
                        self.assertIsInstance(s_gr, float)
                        self.assertIsInstance(s_tu, float)
                        a_gr, a_tu = ground.soil(np.array([55.0, 95.0]), np.array([25.0, 50.0]))
                        self.assertEqual(a_gr.shape, (2,))
                        self.assertEqual(a_tu.shape, (2,))
                        self.assertTrue(ground.on_land(55.0, 25.0))
                        self.assertFalse(bool(ground.on_land(np.array([-5.0]), np.array([-5.0]))[0]))
                finally:
                    ground.load.cache_clear()


class RuntimeAndDistrictCoverageTests(unittest.TestCase):
    def _build_fixture(self, tmp_path: Path):
        lots = [
            _make_lot("D1-01", 60.0, 240.0, family="shed", frontage="CanvasMarket", yaw=0.0,
                      eaves={"N": 0.05, "S": 0.5, "E": 0.5, "W": 0.5}, te=60.0, ts=246.0, to_h=2.0, pad_h=2.0, floor=2.2),
            _make_lot("D2-01", 150.0, 250.0, family="merchant", frontage="CanvasMarket", yaw=3.0, storeys=2,
                      te=150.0, ts=256.0, to_h=4.0, pad_h=4.0, floor=4.3),
            _make_lot("D3-01", 180.0, 90.0, family="civic", frontage="LimeStone", yaw=12.0,
                      te=180.0, ts=96.0, to_h=8.0, pad_h=8.0, floor=8.6),
            _make_lot("D4-01", 300.0, 250.0, family="merchant", frontage="TimberArcade", yaw=0.0, landmark=True,
                      te=300.0, ts=256.0, to_h=10.0, pad_h=10.0, floor=10.45),
            _make_lot("D5-01", 370.0, 100.0, family="hillside", frontage="LimeStone", yaw=0.0,
                      te=370.0, ts=106.0, to_h=18.0, pad_h=18.0, floor=18.45),
            _make_lot("D6-02", 200.0, 440.0, family="watch", frontage="LimeStone", yaw=30.0, landmark=True,
                      te=200.0, ts=447.0, to_h=24.0, pad_h=24.0, floor=24.45),
        ]
        # Place one blocking lot directly at t=1.7 in front of D3-01 to advance the air-link clearance loop.
        streets = [
            {"id": "ST-01", "name": "Dock", "width": 4.0, "kind": "paved", "points": [[50.0, 246.0, 2.0], [70.0, 246.0, 2.0]]},
            {"id": "ST-02", "name": "Market", "width": 4.0, "kind": "ramp", "points": [[140.0, 256.0, 4.0], [160.0, 256.0, 4.0]]},
            {"id": "ST-03", "name": "Customs", "width": 4.0, "kind": "path", "points": [[170.0, 96.0, 8.0], [190.0, 96.0, 8.0]]},
            {"id": "ST-04", "name": "Court", "width": 4.0, "kind": "stair", "points": [[290.0, 256.0, 10.0], [310.0, 256.0, 10.0]]},
            {"id": "ST-05", "name": "Hill", "width": 4.0, "kind": "paved", "points": [[360.0, 106.0, 18.0], [380.0, 106.0, 18.0]]},
            {"id": "ST-06", "name": "Tower", "width": 4.0, "kind": "deck", "points": [[190.0, 447.0, 24.0], [210.0, 447.0, 24.0]]},
            {"id": "ST-07", "name": "Join", "width": 4.0, "kind": "paved", "points": [[70.0, 246.0, 2.0], [140.0, 256.0, 4.0]]},
        ]
        city = {
            "revision": rt.REVISION,
            "lots": lots,
            "streets": streets,
            "courts": [{"id": "Practice", "e": 280.0, "s": 245.0, "w": 10.0, "d": 10.0, "h": 10.0}],
            "covers": [
                {"id": "Tea Gallery", "e": 290.0, "s": 218.0, "w": 5.0, "d": 32.0, "top": 14.0, "floor": [10.8, 10.0]},
                {"id": "West Walk", "e": 274.0, "s": 246.0, "w": 4.0, "d": 12.0, "top": 13.5, "floor": [10.0, 10.0]},
            ],
            "crossings": [
                {"id": "North", "centre": [140.0, 158.0], "width": 6.0, "yaw": 1.0},
                {"id": "South", "centre": [168.0, 345.0], "width": 5.0, "yaw": -18.0},
            ],
            "water": {"skiff": [[140.0, 150.0], [168.0, 350.0]]},
        }
        old_dir, out_dir, stage_dir = tmp_path / "old", tmp_path / "out", tmp_path / "stage"
        place_dir = stage_dir / "Placements"
        for folder in (old_dir, out_dir, place_dir):
            folder.mkdir(parents=True, exist_ok=True)
        (old_dir / "ShuangjinDoors.json").write_text(json.dumps({"variants": ["SingleHinged"]}), encoding="utf-8")
        (old_dir / "ShuangjinMotion.json").write_text(json.dumps({"schemaVersion": 1}), encoding="utf-8")
        (old_dir / "GhostCameraConfig.json").write_text(json.dumps({"fov": 60.0}), encoding="utf-8")
        (out_dir / "SJ_Lots_D1_01.json").write_text("{}\n", encoding="utf-8")
        (out_dir / "SJ_Doors_D1_01.json").write_text("{}\n", encoding="utf-8")
        doors = [
            {"id": "D2-01_Door_01", "lot": "D2-01", "variant": "SingleHinged", "at": [0, 0, 400], "yaw": 0, "width": 120},
            {"id": "D3-01_Door_01", "lot": "D3-01", "variant": "DoubleHinged", "at": [0, 0, 800], "yaw": 90, "width": 160, "hinge": 1},
            {"id": "D4-01_Door_01", "lot": "D4-01", "variant": "Sliding", "at": [0, 0, 1000], "yaw": 180, "width": 140, "slide": -1},
            {"id": "D5-01_Door_01", "lot": "D5-01", "variant": "CourtyardGate", "at": [0, 0, 1800], "yaw": 270, "width": 180},
            {"id": "D6-02_Door_01", "lot": "D6-02", "variant": "SlidingLattice", "at": [0, 0, 2400], "yaw": 45, "width": 130},
        ]
        (place_dir / "doors_01.json").write_text(json.dumps({"rows": doors}), encoding="utf-8")
        (place_dir / "rooms_houses.json").write_text(json.dumps({"lots": [
            {"lot": "D1-01", "rooms": [{"id": "D1-01_R1", "storey": 0}]},
            {"lot": "D2-01", "rooms": [{"id": "D2-01_R1", "storey": 0}, {"id": "D2-01_R2", "storey": 1}]},
            {"lot": "D3-01", "rooms": [{"id": "D3-01_R1", "storey": 0}]},
            {"lot": "D5-01", "rooms": [{"id": "D5-01_R1", "storey": 0}]},
        ]}), encoding="utf-8")
        (place_dir / "rooms_landmarks.json").write_text(json.dumps({"lots": [
            {"lot": "D4-01", "rooms": [{"id": "D4-01_R1", "storey": 0}]},
            {"lot": "D6-02", "rooms": [{"id": "D6-02_R1", "storey": 0}]},
        ]}), encoding="utf-8")
        return city, old_dir, out_dir, stage_dir, place_dir

    def test_runtime_data_main_and_guards(self):
        self.assertEqual(rt.district_of(-500.0, 255.0), 1)
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            city, old_dir, out_dir, stage_dir, place_dir = self._build_fixture(tmp_path)
            buf = io.StringIO()
            with patch.object(rt, "OUT", out_dir), patch.object(rt, "OLD", old_dir), \
                    patch.object(rt, "STAGE", stage_dir), patch.object(rt, "load_city", return_value=city), \
                    patch.object(rt.ground, "height", return_value=4.0), contextlib.redirect_stdout(buf):
                rt.main()
                self.assertTrue((out_dir / "ShuangjinBuildings.json").is_file())
                self.assertTrue((out_dir / "ShuangjinDoors.json").is_file())
                # Oversized page splits into chunks and write() rejects > MAX_BYTES.
                big_rows = {1: [{"id": f"X{i}", "pad": "a" * 900} for i in range(90)]}
                parts = rt.pages("Lots", big_rows)
                self.assertGreater(len(parts), 1)
                with self.assertRaises(RuntimeError):
                    rt.write(out_dir / "too_big.json", b"x" * (rt.MAX_BYTES + 1))
                # Peak shelter load error.
                with patch.object(rt, "shelter_load", return_value=33):
                    with self.assertRaisesRegex(RuntimeError, "shelter cell"):
                        rt.main()
                # Duplicate door id and invalid hinge sign errors.
                (place_dir / "doors_02.json").write_text(json.dumps({"rows": [
                    {"id": "D2-01_Door_01", "lot": "D2-01", "variant": "SingleHinged", "at": [0, 0, 0], "yaw": 0, "width": 100}
                ]}), encoding="utf-8")
                with self.assertRaisesRegex(RuntimeError, "share the id"):
                    rt.door_rows()
                (place_dir / "doors_02.json").write_text(json.dumps({"rows": [
                    {"id": "D2-01_Door_99", "lot": "D2-01", "variant": "SingleHinged", "at": [0, 0, 0], "yaw": 0, "width": 100, "hinge": 0}
                ]}), encoding="utf-8")
                with self.assertRaisesRegex(RuntimeError, "sign"):
                    rt.door_rows()

    def test_district_coverage_pages_validation_and_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            city, old_dir, out_dir, stage_dir, place_dir = self._build_fixture(tmp_path)
            with patch.object(rt, "OUT", out_dir), patch.object(rt, "OLD", old_dir), \
                    patch.object(rt, "STAGE", stage_dir), patch.object(rt, "load_city", return_value=city), \
                    patch.object(rt.ground, "height", return_value=4.0), \
                    patch.object(dc, "PLACEMENTS", place_dir), patch.object(dc, "load_city", return_value=city):
                with contextlib.redirect_stdout(io.StringIO()):
                    rt.main()
                pages = dc._pages()
                res = dc.coverage(city, pages)
                self.assertEqual(len(res["lots"]), 6)

                # CLI: full dump, filtered route, and unknown route error.
                for argv in (["dc"], ["dc", "LNK_ST-01"]):
                    out_buf = io.StringIO()
                    with patch.object(sys, "argv", argv), contextlib.redirect_stdout(out_buf):
                        dc.main()
                    self.assertIn("LNK_ST-01", json.loads(out_buf.getvalue())["routes"])
                with patch.object(sys, "argv", ["dc", "LNK_UNKNOWN"]), contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit):
                        dc.main()

                # Coverage revision & duplicate lot errors.
                with self.assertRaisesRegex(ValueError, "revision"):
                    dc.coverage(dict(city, revision=1), pages)
                dup_city = copy.deepcopy(city)
                dup_city["lots"].append(copy.deepcopy(dup_city["lots"][0]))
                with self.assertRaisesRegex(ValueError, "Duplicate"):
                    dc.coverage(dup_city, pages)

                # Room ownership & OpenAir/door consistency errors.
                rooms_path = place_dir / "rooms_houses.json"
                orig_rooms = rooms_path.read_text(encoding="utf-8")
                bad_rooms = json.loads(orig_rooms)
                bad_rooms["lots"][0]["rooms"].append({"id": "D1-01_R1", "storey": 0})
                rooms_path.write_text(json.dumps(bad_rooms), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "duplicate room"):
                    dc._lot_records(city, pages)
                bad_rooms2 = json.loads(orig_rooms)
                bad_rooms2["lots"][0]["rooms"] = []
                rooms_path.write_text(json.dumps(bad_rooms2), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "missing rooms"):
                    dc._lot_records(city, pages)
                rooms_path.write_text(orig_rooms, encoding="utf-8")

                # _pages() error paths: duplicate key, descriptor mismatch, hash mismatch, bad descriptor, bad schema.
                b_idx = out_dir / "ShuangjinBuildings.json"
                orig_idx = b_idx.read_bytes()
                idx_obj = json.loads(orig_idx)
                first_part = idx_obj["parts"][0]
                page_path = out_dir / f"SJ_{first_part['kind']}_D{first_part['district']}_{first_part['page']:02}.json"
                orig_page = page_path.read_bytes()

                # Duplicate row key across two rows in page (with updated count & hash).
                p_obj = json.loads(orig_page)
                p_obj["rows"].append(p_obj["rows"][0])
                raw_dup = rt.dump(p_obj)
                page_path.write_bytes(raw_dup)
                idx_dup = copy.deepcopy(idx_obj)
                idx_dup["parts"][0].update({"count": len(p_obj["rows"]), "sha256": hashlib.sha256(raw_dup).hexdigest()})
                b_idx.write_bytes(rt.dump(idx_dup))
                with self.assertRaisesRegex(ValueError, "duplicate"):
                    dc._pages()

                # Descriptor mismatch (wrong count in page vs index, hash updated).
                idx_desc = copy.deepcopy(idx_obj)
                idx_desc["parts"][0].update({"count": len(p_obj["rows"]) + 1, "sha256": hashlib.sha256(raw_dup).hexdigest()})
                b_idx.write_bytes(rt.dump(idx_desc))
                with self.assertRaisesRegex(ValueError, "descriptor mismatch"):
                    dc._pages()

                # Hash mismatch.
                page_path.write_bytes(orig_page)
                idx_hash = copy.deepcopy(idx_obj)
                idx_hash["parts"][0]["sha256"] = "0" * 64
                b_idx.write_bytes(rt.dump(idx_hash))
                with self.assertRaisesRegex(ValueError, "hash mismatch"):
                    dc._pages()

                # Invalid page descriptor (district 9).
                idx_bad = copy.deepcopy(idx_obj)
                idx_bad["parts"][0]["district"] = 9
                b_idx.write_bytes(rt.dump(idx_bad))
                with self.assertRaisesRegex(ValueError, "invalid page descriptor"):
                    dc._pages()

                # Wrong schemaVersion.
                idx_ver = copy.deepcopy(idx_obj)
                idx_ver["schemaVersion"] = 999
                b_idx.write_bytes(rt.dump(idx_ver))
                with self.assertRaisesRegex(ValueError, "wrong Crossings"):
                    dc._pages()


if __name__ == "__main__":
    unittest.main()
