"""Self-contained offline coverage tests for pure-Python Shuangjin nature placement modules.

Covers banks.py, check.py, placement.py, and window.py using only compact synthetic
city dicts, synthetic ground surfaces, synthetic Mesh objects, and temporary staging
directories. Zero repository LFS/binary reads and zero writes inside the checkout.
"""
from __future__ import annotations

import contextlib
import io
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.shuangjin.common.frame import CENTRE, ue  # noqa: E402
from tools.shuangjin.common.meshkit import Mesh  # noqa: E402
from tools.shuangjin.nature import banks, check, paving, placement, planting, repair, vista, window  # noqa: E402


class _FakeGround:
    """Lightweight synthetic ground implementing both memo.ground and survey.ground APIs."""

    def __init__(
        self,
        surface_fn,
        *,
        reach_fn=None,
        soil_fn=None,
        zone_fn=None,
        extent: tuple[float, float, float, float] = (-20.0, -20.0, 500.0, 500.0),
        doors: list | None = None,
    ) -> None:
        self._surface = surface_fn
        self._reach = reach_fn
        self._soil = soil_fn or (
            lambda e, s: (
                np.zeros_like(np.asarray(e, float), dtype=float),
                np.full_like(np.asarray(e, float), 0.9, dtype=float),
            )
        )
        self._zone_fn = zone_fn
        self.EXTENT = extent
        self.doors = doors or []
        self.saved = 0

    def load(self) -> _FakeGround:
        return self

    def surface(self, e, s):
        e_arr, s_arr = np.asarray(e, float), np.asarray(s, float)
        h, z = self._surface(e_arr, s_arr)
        return np.asarray(h, float).reshape(e_arr.shape), np.asarray(z, int).reshape(e_arr.shape)

    def height(self, e, s):
        h = self.surface(e, s)[0]
        return float(h) if np.ndim(e) == 0 else h

    def zone(self, e, s):
        if self._zone_fn is not None:
            e_arr, s_arr = np.asarray(e, float), np.asarray(s, float)
            return np.asarray(self._zone_fn(e_arr, s_arr), int).reshape(e_arr.shape)
        return self.surface(e, s)[1]

    def soil(self, e, s):
        return self._soil(e, s)

    def reach(self, e, s, limit: float):
        e_arr, s_arr = np.asarray(e, float), np.asarray(s, float)
        if self._reach is not None:
            return self._reach(e_arr, s_arr, limit)
        return np.full(e_arr.shape, 2.0, float), np.full(e_arr.shape, 5.0, float)

    def _near(self, slot: int, e, s) -> list[int]:
        return list(range(len(self.doors))) if slot == 1 else []

    def save(self) -> None:
        self.saved += 1


def _make_mesh(
    name: str,
    *,
    radius: float = 1.0,
    height: float = 2.0,
    crown_r: float | None = None,
    group: str = "Plants",
    meta: dict | None = None,
) -> Mesh:
    """Create a tiny synthetic Mesh whose horizontal spread is `radius` and top is `height`."""
    m = Mesh(name)
    r = float(radius)
    verts = np.array(
        [
            [r, 0.0, 0.0],
            [0.0, r, 0.0],
            [-r, 0.0, 0.0],
            [0.0, -r, 0.0],
            [r, 0.0, height],
            [0.0, r, height],
            [-r, 0.0, height],
            [0.0, -r, height],
        ],
        float,
    )
    faces = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6)]
    m.add(verts, faces, "Leaf_Broad", jitter=False)
    m.meta = {"group": group}
    if crown_r is not None:
        m.meta["crown"] = crown_r
    if meta:
        m.meta.update(meta)
    return m


def _synthetic_mesh_for(name: str) -> Mesh:
    """Deterministic lightweight Mesh generator for any SM_* name."""
    if name.startswith(("SM_Tree", "SM_Forest", "SM_FarTree")):
        return _make_mesh(name, radius=3.5, height=9.0, crown_r=4.0, group="Plants")
    if name.startswith("SM_Shrub"):
        return _make_mesh(name, radius=1.2, height=1.8, crown_r=1.2, group="Plants")
    if name.startswith("SM_Garden"):
        return _make_mesh(name, radius=1.5, height=0.6, crown_r=1.5, group="Plants")
    if name.startswith(("SM_Boulder", "SM_Cliff", "SM_TidalRock", "SM_Riprap", "SM_Scree")):
        return _make_mesh(name, radius=1.0, height=1.5, group="Rocks")
    return _make_mesh(name, radius=0.4, height=0.5, crown_r=0.4, group="Plants")


def _base_city() -> dict:
    """Compact synthetic city dict with all keys expected by banks, check, and placement."""
    return {
        "lots": [
            {
                "id": "L1",
                "district": "D2_Town",
                "family": "house",
                "e": 16.0,
                "s": 16.0,
                "w": 6.0,
                "d": 6.0,
                "yaw": 0.0,
                "door": "S",
                "te": 16.0,
                "ts": 22.0,
                "floor": 10.0,
                "storeys": 2,
                "joined": {},
                "approach": {"to": [16.0, 22.0, 10.0], "width": 2.0},
                "roof": {"ridge": "w", "pitch": 30},
            }
        ],
        "streets": [
            {"id": "S1", "kind": "paved", "width": 4.0, "points": [[2.0, 24.0, 10.0], [34.0, 24.0, 10.0]]},
            {"id": "S2", "kind": "deck", "width": 3.0, "points": [[2.0, 2.0, 4.0], [10.0, 2.0, 4.0]]},
        ],
        "courts": [
            {"id": "Practice", "e": 280.0, "s": 250.0, "w": 20.0, "d": 20.0},
            {"id": "Market", "e": 24.0, "s": 28.0, "w": 10.0, "d": 8.0},
        ],
        "crossings": [{"id": "CR1", "width": 3.0, "deck": [[2.0, 36.0, 5.0], [10.0, 36.0, 5.0]]}],
        "piers": [{"id": "PR1", "width": 2.5, "line": [[2.0, 32.0, 2.0], [8.0, 32.0, 2.0]]}],
        "covers": [{"id": "CV1", "e": 26.0, "s": 4.0, "w": 4.0, "d": 4.0}],
        "walls": [{"id": "Bank wall", "line": [[4.0, 6.0, 13.0, 10.0], [20.0, 6.0, 13.0, 10.0]]}],
        "retaining": [],
        "banks": [
            {"id": "BK-CL", "kind": "cliff", "line": [[400.0, 400.0, 16.0, 0.0], [420.0, 400.0, 16.0, 0.0]]},
            {"id": "BK-02", "kind": "quay", "line": [[200.0, 270.0, 6.0, 0.0], [200.0, 370.0, 6.0, 0.0]]},
            {"id": "BK-03", "kind": "quay", "line": [[180.0, 210.0, 5.0, 0.0], [180.0, 240.0, 5.0, 0.0]]},
            {"id": "BK-05", "kind": "quay", "line": [[170.0, 165.0, 4.5, 0.0], [170.0, 205.0, 4.5, 0.0]]},
        ],
        "trees": [],
        "sightline": {"from": [291.0, 259.0, 11.6], "to": [151.0, 470.0, 25.0], "eye": 11.6, "clear": 4.0},
        "water": {
            "skiff": [[450.0, 10.0], [450.0, 60.0]],
            "shore": {
                "island": [[0.0, 0.0], [8.0, 0.0], [8.0, 8.0], [0.0, 8.0]],
                "mainland": [[-50.0, -50.0], [500.0, -50.0], [500.0, 500.0], [-50.0, 500.0]],
            },
        },
        "rill": {"width": 1.0, "line": [[6.0, 10.0, 10.0], [14.0, 10.0, 10.0]]},
    }


def _moon_axis() -> tuple[np.ndarray, np.ndarray, np.ndarray, float]:
    eye = np.array(window.V["eye"], float)
    gate = np.array(window.V["gate"], float)
    vec = gate - eye[:2]
    reach = float(np.hypot(*vec))
    axis = vec / reach
    perp = np.array([-axis[1], axis[0]])
    return eye, axis, perp, reach


class TestWindow(unittest.TestCase):
    def setUp(self) -> None:
        self._orig_mesh = dict(window._mesh)
        window._mesh.clear()

    def tearDown(self) -> None:
        window._mesh.clear()
        window._mesh.update(self._orig_mesh)

    def test_geometry_transform_cache_and_scales(self) -> None:
        m = Mesh("SM_Test_Card")
        verts = np.array([[1.0, 2.0, 0.0], [1.0, 2.0, 3.0], [0.0, 0.0, 0.0]], float)
        m.add(verts, [(0, 1, 2)], "Leaf_Broad", jitter=False)
        m.meta = {"group": "Plants"}

        with mock.patch.object(window, "load", return_value=m) as loader:
            row = {"mesh": "SM_Test_Card", "at": list(ue(100.0, 200.0, 10.0)), "yaw": 0.0, "scale": 2.0}
            v1, faces1 = window.geometry(row)
            self.assertEqual(loader.call_count, 1)
            self.assertEqual(faces1, [(0, 1, 2)])
            # Blender +Y flips to plan -S before translation.
            np.testing.assert_allclose(v1[0], [102.0, 196.0, 10.0], atol=1e-6)
            np.testing.assert_allclose(v1[1], [102.0, 196.0, 16.0], atol=1e-6)

            # Second call uses _mesh cache and applies yaw=90 deg + non-uniform scale.
            row2 = {
                "mesh": "SM_Test_Card",
                "at": list(ue(100.0, 200.0, 10.0)),
                "yaw": 90.0,
                "pitch": 0.0,
                "roll": 0.0,
                "scale": [1.0, 2.0, 0.5],
            }
            v2, _ = window.geometry(row2)
            self.assertEqual(loader.call_count, 1)
            # Local (1, -4, 1.5) rotated +90 deg about Z -> (4, 1, 1.5).
            np.testing.assert_allclose(v2[1], [104.0, 201.0, 11.5], atol=1e-6)

    def test_estuary_frustum_blocking_with_manifest_and_mesh_cache(self) -> None:
        eye = np.array(window.V["eye"], float)
        yaw = math.radians(153.0)
        along = np.array([math.cos(yaw), math.sin(yaw)])
        at_hit = list(ue(eye[0] + 40.0 * along[0], eye[1] + 40.0 * along[1], eye[2] * (1.0 - 40.0 / 400.0)))
        at_high = [at_hit[0], at_hit[1], at_hit[2] + 400.0]
        at_behind = list(ue(eye[0] - 20.0 * along[0], eye[1] - 20.0 * along[1], eye[2]))

        card_m = Mesh("SM_Card_Hit")
        card_m.add(np.array([[0.0, -1.0, -1.0], [0.0, 1.0, -1.0], [0.0, 1.0, 1.0], [0.0, -1.0, 1.0]]), [(0, 1, 2, 3)], "Leaf_Broad", jitter=False)
        card_m.meta = {"group": "Plants"}

        # Offset mesh: bounding sphere radius ~10m overlaps frustum, but actual face sits far above (+8m Z).
        miss_m = Mesh("SM_Card_OffsetMiss")
        miss_m.add(np.array([[0.0, -0.5, 8.0], [0.0, 0.5, 8.0], [0.0, 0.5, 9.0], [0.0, -0.5, 9.0]]), [(0, 1, 2, 3)], "Leaf_Broad", jitter=False)
        miss_m.meta = {"group": "Plants"}

        rock_m = _make_mesh("SM_Boulder_A", radius=2.0, height=2.0, group="Rocks")
        ivy_m = _make_mesh("SM_Ivy_1", radius=2.0, height=2.0, group="Plants")
        meshes = {m.name: m for m in (card_m, miss_m, rock_m, ivy_m)}

        rows = [
            {"mesh": "SM_Card_Hit", "at": at_hit, "yaw": 153.0, "scale": [1.0, 1.0, 1.0]},
            {"mesh": "SM_Card_Hit", "at": at_high, "yaw": 153.0, "scale": 1.0},
            {"mesh": "SM_Card_Hit", "at": at_behind, "yaw": 153.0},
            {"mesh": "SM_Card_OffsetMiss", "at": at_hit, "yaw": 153.0},
            {"mesh": "SM_Boulder_A", "at": at_hit, "yaw": 0.0},
            {"mesh": "SM_Ivy_1", "at": at_hit, "yaw": 0.0},
            {"mesh": "SM_Card_Hit", "at": [0.0, 0.0, 0.0], "yaw": 0.0},
        ]

        # Path 1: man=None loads mesh cache, skips rocks/ivy/origin rows.
        with mock.patch.object(window, "load", side_effect=lambda name: meshes[name]):
            blocked_cache = window.estuary(rows, man=None)
        self.assertEqual(blocked_cache, {0})

        # Path 2: manifest provided directly.
        man = {
            "SM_Card_Hit": {"group": "Plants", "min": [0, -1, -1], "max": [0, 1, 1]},
            "SM_Card_OffsetMiss": {"group": "Plants", "min": [0, -0.5, 8], "max": [0, 0.5, 9]},
            "SM_Boulder_A": {"group": "Rocks", "min": [-2, -2, 0], "max": [2, 2, 2]},
            "SM_Ivy_1": {"group": "Plants", "min": [-2, -2, 0], "max": [2, 2, 2]},
        }
        with mock.patch.object(window, "load", side_effect=lambda name: meshes[name]):
            blocked_man = window.estuary(rows, man=man)
        self.assertEqual(blocked_man, {0})

    def test_cover_projection_fractions_and_bounds(self) -> None:
        eye, axis, perp, reach = _moon_axis()
        dist = 2.0 * reach
        # Center of moon opening projected out to `dist` along the eye-to-gate ray.
        centre_h = eye[2] + (window.MID - eye[2]) * (dist / reach)
        centre_es = eye[:2] + axis * dist
        yaw_deg = math.degrees(math.atan2(axis[1], axis[0]))

        # A square perpendicular to the ray (x=0, y in [-a, a], z in [-a, a]) projects to
        # half-width `a / 2` on the gate plane. For full coverage use a = 2.5 * R; for partial use a = R.
        r_gate = window.V["radius"]
        full_a = 2.5 * r_gate
        part_a = r_gate  # projects to [-0.5, 0.5] x [-0.5, 0.5] in normalized disc -> area = 1 / pi ~= 0.3183

        def quad_mesh(name: str, half: float) -> Mesh:
            m = Mesh(name)
            v = np.array([[0.0, -half, -half], [0.0, half, -half], [0.0, half, half], [0.0, -half, half]], float)
            m.add(v, [(0, 1, 2, 3)], "Leaf_Broad", jitter=False)
            m.meta = {"group": "Plants"}
            return m

        meshes = {"M_Full": quad_mesh("M_Full", full_a), "M_Part": quad_mesh("M_Part", part_a)}
        with mock.patch.object(window, "load", side_effect=lambda n: meshes[n]):
            # In front of the gate (t < reach) -> 0.0
            near_es = eye[:2] + axis * (reach * 0.5)
            self.assertEqual(window.cover({"mesh": "M_Part", "at": list(ue(near_es[0], near_es[1], centre_h)), "yaw": yaw_deg}), 0.0)
            # Past the gate but shifted far laterally outside the circle -> 0.0
            off_es = centre_es + perp * 20.0
            self.assertEqual(window.cover({"mesh": "M_Part", "at": list(ue(off_es[0], off_es[1], centre_h)), "yaw": yaw_deg}), 0.0)
            # Centered full quad fills the entire round opening -> 1.0
            cov_full = window.cover({"mesh": "M_Full", "at": list(ue(centre_es[0], centre_es[1], centre_h)), "yaw": yaw_deg})
            self.assertAlmostEqual(cov_full, 1.0, delta=0.01)
            # Centered half-radius square fills 1 / pi of the unit disc (~0.3183)
            cov_part = window.cover({"mesh": "M_Part", "at": list(ue(centre_es[0], centre_es[1], centre_h)), "yaw": yaw_deg})
            self.assertAlmostEqual(cov_part, 1.0 / math.pi, delta=0.015)

    def test_main_prints_sorted_cover_percentages(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            (stage / "Placements").mkdir(parents=True)
            rows = [
                {"mesh": "SM_Tree_Small", "at": list(ue(250.0, 240.0, 10.0)), "yaw": 0.0},
                {"mesh": "SM_Shrub_Big", "at": list(ue(260.0, 245.0, 10.0)), "yaw": 0.0},
                {"mesh": "SM_Forest_Clear", "at": list(ue(100.0, 100.0, 10.0)), "yaw": 0.0},
                {"mesh": "SM_Grass_Ignored", "at": list(ue(260.0, 245.0, 10.0)), "yaw": 0.0},
            ]
            (stage / "Placements/nature.json").write_text(json.dumps({"rows": rows}), encoding="utf-8")
            covers = {"SM_Tree_Small": 0.125, "SM_Shrub_Big": 0.45, "SM_Forest_Clear": 0.0005}
            buf = io.StringIO()
            with (
                mock.patch.object(window, "STAGE", stage),
                mock.patch.object(window, "cover", side_effect=lambda r: covers[r["mesh"]]),
                contextlib.redirect_stdout(buf),
            ):
                window.main()
            lines = [ln.strip() for ln in buf.getvalue().strip().splitlines()]
            self.assertEqual(len(lines), 2)
            self.assertTrue(lines[0].startswith("45.0 % SM_Shrub_Big"))
            self.assertTrue(lines[1].startswith("12.5 % SM_Tree_Small"))


class TestBanks(unittest.TestCase):
    def test_slopes_planar_and_discontinuous_cut(self) -> None:
        plane_g = _FakeGround(lambda e, s: (5.0 + 0.6 * e - 0.8 * s, np.ones_like(e, int)))
        with mock.patch.object(banks, "ground", plane_g):
            ge, gs, bend = banks.slopes(np.array([10.0, 20.0]), np.array([15.0, 25.0]))
        np.testing.assert_allclose(ge, [0.6, 0.6], atol=1e-6)
        np.testing.assert_allclose(gs, [-0.8, -0.8], atol=1e-6)
        np.testing.assert_allclose(bend, [0.0, 0.0], atol=1e-6)

        cut_g = _FakeGround(lambda e, s: (np.where(e >= 10.0, 12.0, 8.0), np.ones_like(e, int)))
        with mock.patch.object(banks, "ground", cut_g):
            _, _, cut_bend = banks.slopes(np.array([10.0]), np.array([10.0]))
        self.assertGreater(float(cut_bend[0]), 0.3)

    def test_banks_slope_steepness_reach_curvature_and_cliff_filtering(self) -> None:
        def surface(e, s):
            # Tile 0 (e < 32.5 incl. +/-0.2 m jitter): paved -> skipped; Tile 1 (32.5..64.5): open far -> skipped; Tile 2: bands by s.
            z = np.where(e < 32.5, 3, 1)
            h = np.where(
                s < 8.0,
                10.0,  # flat (rise 0 <= STEEP)
                np.where(
                    s < 16.0,
                    10.0 + 0.8 * (s - 8.0),  # valid bank (rise 0.8 in (0.4, 1.6), bend ~ 0)
                    np.where(
                        s < 24.0,
                        16.4 + 2.5 * (s - 16.0),  # sheer (rise 2.5 >= SHEER)
                        10.0 + 3.0 * (s - 24.0) ** 2,  # curved cut (bend = 0.54 >= 0.3)
                    ),
                ),
            )
            return h, z

        def reach(e, s, limit):
            # Tile 1 (including +/-0.2 m jitter) is far from paving & walls; Tile 2 is within REACH.
            walk = np.where(e < 64.5, 10.0, 2.0)
            wall = np.where(e < 64.5, 10.0, 5.0)
            return walk, wall

        fg = _FakeGround(surface, reach_fn=reach)
        city = _base_city()
        # Cliff right on the western edge of Tile 2 (e=66, s=8..16) excludes points within 9 m.
        city["banks"] = [{"id": "CL", "kind": "cliff", "line": [[66.0, 8.0, 16.0, 0.0], [66.0, 16.0, 16.0, 0.0]]}]

        with mock.patch.object(banks, "ground", fg), mock.patch.object(banks, "load_city", return_value=city):
            pts = banks.banks(box=(0.0, 0.0, 96.0, 32.0))
            empty = banks.banks(box=(0.0, 0.0, 32.0, 32.0))

        self.assertEqual(empty.shape, (0, 10))
        self.assertGreater(len(pts), 20)
        e, s, ge, gs, walk, wall = pts[:, 0], pts[:, 1], pts[:, 2], pts[:, 3], pts[:, 4], pts[:, 5]
        rise = np.hypot(ge, gs)
        self.assertTrue(((rise > banks.STEEP) & (rise < banks.SHEER)).all())
        # Every surviving point must be inside the valid slope band (s in [8, 16]) and >= 9 m east of the cliff at e=66.
        self.assertTrue(((s > 8.0) & (s < 16.0)).all())
        self.assertTrue((e > 74.5).all())
        self.assertTrue(((walk > 0.05) & (wall > 0.3)).all())

    def test_choose_sun_vs_shade_island_shrub_kerb_bare_and_overlap_thinning(self) -> None:
        city = _base_city()
        # Island covers [0..8, 0..8]. Place trial rows well separated except the last two overlap pair.
        rows = np.array(
            [
                # 0: Sun (gs=-0.8, wall=5.0), d1=0.80 -> Weed (never fern in sun!)
                [20.0, 20.0, 0.0, -0.8, 3.0, 5.0, 0.0, 0.80, 0.5, 0.25],
                # 1: Shade via north-facing slope (gs=+0.8, wall=5.0), d1=0.80 -> SM_Fern_A
                [25.0, 20.0, 0.0, 0.8, 3.0, 5.0, 0.0, 0.80, 0.5, 0.25],
                # 2: Shade via close wall (gs=-0.8, wall=1.2 < 1.6), d1=0.90 -> SM_Fern_C
                [30.0, 20.0, 0.0, -0.8, 3.0, 1.2, 0.0, 0.90, 0.5, 0.25],
                # 3: Off-island sun, d1=0.65 -> SM_Grass_Tall_A
                [35.0, 20.0, 0.0, -0.8, 3.0, 5.0, 0.0, 0.65, 0.5, 0.25],
                # 4: On-island [4, 4] sun, d1=0.65 -> downgraded from Tall to SM_Grass_Mid_A
                [4.0, 4.0, 0.0, -0.8, 3.0, 5.0, 0.0, 0.65, 0.5, 0.25],
                # 5: Shrub with room (walk=3.5, wall=3.5), d1=0.99 -> kept as SM_Shrub_B
                [40.0, 20.0, 0.0, -0.8, 3.5, 3.5, 0.0, 0.99, 0.5, 0.25],
                # 6: Shrub too close to paving (walk=1.0), d1=0.99 -> downgraded to SM_Grass_Mid_A
                [45.0, 20.0, 0.0, -0.8, 1.0, 3.5, 0.0, 0.99, 0.5, 0.25],
                # 7: Kerb-bare surviving tuft (walk=0.26 < 0.30, >= 0.75*0.44*0.6=0.198) -> SM_Grass_Short_A
                [50.0, 20.0, 0.0, -0.8, 0.26, 3.5, 0.0, 0.05, 0.0, 0.25],
                # 8: Trampled kerb too close (walk=0.10 < 0.198) -> dropped
                [55.0, 20.0, 0.0, -0.8, 0.10, 3.5, 0.0, 0.05, 0.0, 0.25],
                # 9: Overlap neighbor 0.1 m from Shrub #5 -> thinned out by KDTree
                [40.1, 20.0, 0.0, -0.8, 3.5, 3.5, 0.0, 0.05, 0.5, 0.25],
            ],
            float,
        )
        with mock.patch.object(banks, "load_city", return_value=city):
            picked = banks.choose(rows)
            none_picked = banks.choose(np.array([[20.0, 20.0, 0.0, -0.8, 3.0, 5.0, 0.999, 0.5, 0.5, 0.5]]))

        self.assertEqual(none_picked, [])
        by_e = {round(p[1], 1): p[0] for p in picked}
        self.assertEqual(by_e[20.0], "SM_Weed_Broad_A")
        self.assertEqual(by_e[25.0], "SM_Fern_A")
        self.assertEqual(by_e[30.0], "SM_Fern_C")
        self.assertEqual(by_e[35.0], "SM_Grass_Tall_A")
        self.assertEqual(by_e[4.0], "SM_Grass_Mid_A")
        self.assertEqual(by_e[40.0], "SM_Shrub_B")
        self.assertEqual(by_e[45.0], "SM_Grass_Mid_A")
        self.assertEqual(by_e[50.0], "SM_Grass_Short_A")
        self.assertNotIn(55.0, by_e)
        self.assertNotIn(40.1, by_e)

        # Exhaustive d1 sweep in sun must never pick any SM_Fern_*.
        sweep = np.column_stack(
            [
                np.arange(100.0, 150.0, 1.0),
                np.full(50, 40.0),
                np.zeros(50),
                np.full(50, -0.8),
                np.full(50, 3.0),
                np.full(50, 5.0),
                np.zeros(50),
                np.linspace(0.0, 0.999, 50),
                np.full(50, 0.5),
                np.zeros(50),
            ]
        )
        with mock.patch.object(banks, "load_city", return_value=city):
            sun_meshes = [p[0] for p in banks.choose(sweep)]
        self.assertTrue(sun_meshes)
        self.assertFalse(any(m.startswith("SM_Fern") for m in sun_meshes))

    def test_row_tilt_sink_and_shrub_vs_tuft_flags(self) -> None:
        fg = _FakeGround(lambda e, s: (np.full_like(e, 10.0), np.ones_like(e, int)))
        with mock.patch.object(banks, "ground", fg):
            tuft = banks.row(("SM_Grass_Mid_A", 230.0, 280.0, 0.5, -0.3, 1.0, 45.0, 0.43, 0.38, 0.75))
            shrub = banks.row(("SM_Shrub_A", 230.0, 280.0, 0.5, -0.3, 0.3, 45.0, 1.47, 1.98, 0.25))

        self.assertEqual(tuft["cull"], 7000)
        self.assertIs(tuft["shadow"], False)
        self.assertIs(tuft["solid"], False)
        self.assertIn("pitch", tuft)
        # z = 10.0 - 0.03 (grass sink) - 0.025 = 9.945 m -> 994.5 cm
        self.assertAlmostEqual(tuft["at"][2], 994.5, delta=0.1)

        self.assertEqual(shrub["cull"], 12000)
        self.assertNotIn("shadow", shrub)
        self.assertIs(shrub["solid"], False)
        # z = 10.0 - 0.06 (shrub sink) - 0.025 = 9.915 m -> 991.5 cm
        self.assertAlmostEqual(shrub["at"][2], 991.5, delta=0.1)

    def test_in_view_checks_all_five_kept_views(self) -> None:
        city = _base_city()
        # Beacon sightline runs from (291, 259, 11.6) to (151, 470, 25.0); midpoint is (221, 364.5) with ray ~18.3 m.
        rows = [
            {"mesh": "SM_Grass_Mid_A", "at": list(ue(10.0, 10.0, 5.0)), "yaw": 0.0},  # 0: clean
            {"mesh": "SM_Grass_Mid_A", "at": list(ue(20.0, 10.0, 5.0)), "yaw": 0.0},  # 1: in_channel
            {"mesh": "SM_Grass_Mid_A", "at": list(ue(30.0, 10.0, 5.0)), "yaw": 0.0},  # 2: moon
            {"mesh": "SM_Grass_Mid_A", "at": list(ue(40.0, 10.0, 5.0)), "yaw": 0.0},  # 3: estuary
            {"mesh": "SM_Grass_Mid_A", "at": list(ue(221.0, 364.5, 19.0)), "yaw": 0.0},  # 4: beacon corridor
            {"mesh": "SM_Grass_Mid_A", "at": list(ue(280.0, 255.0, 12.0)), "yaw": 0.0},  # 5: round opening cover
        ]
        with (
            mock.patch.object(banks, "load_city", return_value=city),
            mock.patch.object(placement, "in_channel", return_value=np.array([False, True, False, False, False, False])),
            mock.patch.object(placement, "moon", side_effect=lambda r: r is rows[2]),
            mock.patch.object(window, "estuary", return_value={3}),
            mock.patch.object(window, "cover", side_effect=lambda r: 0.05 if r is rows[5] else 0.0),
        ):
            masked = banks.in_view(rows)
        self.assertEqual(masked.tolist(), [False, True, True, True, True, True])

    def test_plant_adds_valid_rows_filters_blocked_and_is_idempotent(self) -> None:
        city = _base_city()
        fg = _FakeGround(lambda e, s: (np.full_like(e, 10.0), np.ones_like(e, int)))
        base_rows = [
            {"mesh": "SM_Grass_Mid_A", "at": list(ue(100.0, 100.0, 9.945)), "yaw": 0.0},
            {"mesh": "SM_Litter_A", "at": list(ue(110.0, 100.0, 9.945)), "yaw": 0.0},
        ]

        # 1. Empty choose() branch returns unchanged.
        with mock.patch.object(banks, "banks", return_value=np.zeros((0, 10))), mock.patch.object(banks, "choose", return_value=[]):
            res, counts = banks.plant(base_rows)
        self.assertEqual(res, base_rows)
        self.assertEqual(counts, (0, 0))

        # 2. All candidates already present -> second empty-new early return.
        dup_cand = [("SM_Grass_Mid_A", 100.0, 100.0, 0.5, 0.0, 1.0, 0.0, 0.43, 0.38, 0.75)]
        with (
            mock.patch.object(banks, "ground", fg),
            mock.patch.object(banks, "banks", return_value=np.zeros((1, 10))),
            mock.patch.object(banks, "choose", return_value=dup_cand),
        ):
            res2, counts2 = banks.plant(base_rows)
        self.assertEqual(res2, base_rows)
        self.assertEqual(counts2, (1, 0))

        # 3. Mix of candidates: too close to old grass (drop), close to low litter (keep),
        #    blocked (drop), in_view (drop), dropped by clear (drop), shifted by perch (drop).
        cands = [
            ("SM_Grass_Mid_B", 100.1, 100.0, 0.5, 0.0, 1.0, 0.0, 0.43, 0.38, 0.75),  # within 0.4 m of existing grass
            ("SM_Grass_Mid_B", 110.05, 100.0, 0.5, 0.0, 1.0, 0.0, 0.43, 0.38, 0.75),  # near low litter -> KEPT!
            ("SM_Grass_Mid_B", 120.0, 100.0, 0.5, 0.0, 1.0, 0.0, 0.43, 0.38, 0.75),  # blocked
            ("SM_Grass_Mid_B", 130.0, 100.0, 0.5, 0.0, 1.0, 0.0, 0.43, 0.38, 0.75),  # in_view
            ("SM_Grass_Mid_B", 140.0, 100.0, 0.5, 0.0, 1.0, 0.0, 0.43, 0.38, 0.75),  # removed by clear()
            ("SM_Grass_Mid_B", 150.0, 100.0, 0.5, 0.0, 1.0, 0.0, 0.43, 0.38, 0.75),  # shifted by perch()
        ]

        def fake_blocked(new_rows, at):
            return np.array([abs(p[0] - 120.0) < 0.5 for p in at]), np.full(len(at), 10.0)

        def fake_in_view(new_rows):
            return np.array([abs(r["at"][0] / 100 + CENTRE[0] - 130.0) < 0.5 for r in new_rows])

        def fake_clear(trial, c):
            kept = [r for r in trial if abs(r["at"][0] / 100 + CENTRE[0] - 140.0) > 0.5]
            return kept, (0, len(trial) - len(kept))

        def fake_perch(trial, c):
            for r in trial:
                if abs(r["at"][0] / 100 + CENTRE[0] - 150.0) < 0.5:
                    r["at"][2] -= 50.0
            return (1, 0)

        with (
            mock.patch.object(banks, "ground", fg),
            mock.patch.object(banks, "load_city", return_value=city),
            mock.patch.object(banks, "banks", return_value=np.zeros((6, 10))),
            mock.patch.object(banks, "choose", return_value=cands),
            mock.patch.object(banks, "in_view", side_effect=fake_in_view),
            mock.patch.object(repair, "blocked", side_effect=fake_blocked),
            mock.patch.object(repair, "clear", side_effect=fake_clear),
            mock.patch.object(repair, "perch", side_effect=fake_perch),
        ):
            planted, (n_pts, added) = banks.plant(base_rows)
            self.assertEqual((n_pts, added), (6, 1))
            self.assertEqual(len(planted), 3)
            self.assertAlmostEqual(planted[-1]["at"][0] / 100 + CENTRE[0], 110.05, delta=0.02)
            # Idempotency: running plant() a second time adds zero rows.
            again, (_, added_again) = banks.plant(planted)
            self.assertEqual(added_again, 0)
            self.assertEqual(again, planted)


class TestCheck(unittest.TestCase):
    def _setup_stage(self, root: Path, rows: list[dict], plants: list[dict], rocks: list[dict], vista_m: list[dict]) -> None:
        (root / "Placements").mkdir(parents=True, exist_ok=True)
        (root / "Manifest").mkdir(parents=True, exist_ok=True)
        (root / "Meshes").mkdir(parents=True, exist_ok=True)
        (root / "Placements/nature.json").write_text(json.dumps({"rows": rows}), encoding="utf-8")
        (root / "Manifest/Plants.json").write_text(json.dumps({"meshes": plants}), encoding="utf-8")
        (root / "Manifest/Rocks.json").write_text(json.dumps({"meshes": rocks}), encoding="utf-8")
        (root / "Manifest/Vista.json").write_text(json.dumps({"meshes": vista_m}), encoding="utf-8")

    def test_main_passes_on_valid_synthetic_scene(self) -> None:
        city = _base_city()
        # Ground: street strip along s in [22, 26] (zone 3), open soil elsewhere (zone 1), height 10 m.
        fg = _FakeGround(
            lambda e, s: (np.full_like(e, 10.0), np.where((s >= 22.0) & (s <= 26.0), 3, 1)),
            extent=(0.0, 0.0, 500.0, 500.0),
        )

        # Fake Land.height: sails sit in deep water (-4 m); beacon sky profile clears tower frame (<= 3.5 deg at 212..215),
        # rises on flanks (>= 4.6 deg at 204,206,219,221), and stays below 5.0 deg everywhere.
        class _GoodLand:
            def height(self, e, s):
                e_arr, s_arr = np.asarray(e, float), np.asarray(s, float)
                dx, dy = e_arr - vista.COURT[0], s_arr - vista.COURT[1]
                d = np.hypot(dx, dy)
                b = np.degrees(np.arctan2(dx, -dy)) % 360.0
                ang = np.where((b >= 211.5) & (b <= 215.5), 3.4, 4.6)
                z = np.where(d > 900.0, vista.COURT[2] + d * np.tan(np.radians(ang)), -4.0)
                return z, np.zeros_like(z)

        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            for fname in ("tree.fbx", "shrub.fbx", "grass.fbx", "weed.fbx", "ivy.fbx", "litter.fbx", "rock.fbx", "junk.fbx", "ring.fbx"):
                (stage / "Meshes" / fname).parent.mkdir(parents=True, exist_ok=True)
                (stage / "Meshes" / fname).write_bytes(b"ok")

            plants = [
                {"name": "SM_Tree_Maple_A", "group": "Plants", "min": [-2, -2, 0], "max": [2, 2, 7], "crown": 2.0, "triangles": 12000, "file": "Meshes/tree.fbx"},
                {"name": "SM_Shrub_A", "group": "Plants", "min": [-1, -1, 0], "max": [1, 1, 1.5], "triangles": 4000, "file": "Meshes/shrub.fbx"},
                {"name": "SM_Grass_Mid_A", "group": "Plants", "min": [-0.4, -0.4, 0], "max": [0.4, 0.4, 0.4], "triangles": 300, "file": "Meshes/grass.fbx"},
                {"name": "SM_Joint_Weed_A", "group": "Plants", "min": [-0.2, -0.2, 0], "max": [0.2, 0.2, 0.2], "triangles": 200, "file": "Meshes/weed.fbx"},
                {"name": "SM_Litter_A", "group": "Plants", "min": [-0.3, -0.3, 0], "max": [0.3, 0.3, 0.05], "triangles": 100, "file": "Meshes/litter.fbx"},
                {"name": "SM_Ivy_1", "group": "Plants", "at": [10.0, -20.0, 10.0], "min": [0, 0, 0], "max": [1, 1, 1], "triangles": 1500, "file": "Meshes/ivy.fbx"},
                # Unplaced non-exempt manifest mesh triggers the informational note branch.
                {"name": "SM_Fern_Unused", "group": "Plants", "min": [-0.3, -0.3, 0], "max": [0.3, 0.3, 0.3], "triangles": 200, "file": "Meshes/grass.fbx"},
            ]
            rocks = [{"name": "SM_Boulder_A", "group": "Rocks", "min": [-1, -1, 0], "max": [1, 1, 1], "triangles": 1000, "file": "Meshes/rock.fbx"}]
            vista_m = [
                {"name": "SM_Vista_Junk_A", "group": "Vista", "min": [-5, -2, 0], "max": [5, 2, 8], "triangles": 2000, "file": "Meshes/junk.fbx"},
                {"name": "SM_Vista_Ring", "group": "Vista", "min": [-10, -10, 0], "max": [10, 10, 10], "triangles": 3000, "file": "Meshes/ring.fbx"},
            ]
            rows = [
                {"mesh": "SM_Tree_Maple_A", "at": list(ue(50.0, 50.0, 10.0)), "yaw": 0.0, "scale": 1.0},
                {"mesh": "SM_Shrub_A", "at": list(ue(60.0, 50.0, 10.0)), "yaw": 0.0, "scale": [1.0, 1.0, 1.0]},
                {"mesh": "SM_Grass_Mid_A", "at": list(ue(70.0, 50.0, 10.0)), "yaw": 0.0, "scale": 1.0},
                # Weed right at the street kerb edge (s=22.1 -> dd=0.1 <= 0.3).
                {"mesh": "SM_Joint_Weed_A", "at": list(ue(15.0, 22.1, 10.0)), "yaw": 0.0, "scale": 1.0},
                {"mesh": "SM_Litter_A", "at": list(ue(15.0, 22.1, 10.0)), "yaw": 0.0, "scale": 1.0},
                {"mesh": "SM_Boulder_A", "at": list(ue(80.0, 50.0, 10.0)), "yaw": 0.0, "scale": 1.0},
                {"mesh": "SM_Ivy_1", "at": [1000.0, 2000.0, 1000.0], "yaw": 0.0, "cull": 18000},
                {"mesh": "SM_Vista_Junk_A", "at": list(ue(100.0, 100.0, -0.1)), "yaw": 0.0, "scale": 1.0},
                {"mesh": "SM_Vista_Ring", "at": [0.0, 0.0, 0.0], "yaw": 0.0},
            ]
            self._setup_stage(stage, rows, plants, rocks, vista_m)

            buf = io.StringIO()
            patches = [
                mock.patch.object(check, "STAGE", stage),
                mock.patch.object(check, "load_city", return_value=city),
                mock.patch.object(check, "ground", fg),
                mock.patch.object(placement, "spread", return_value=1.0),
                mock.patch.object(placement, "small_pad", return_value=0.3),
                mock.patch.object(placement, "in_props", return_value=np.zeros(3, bool)),
                mock.patch.object(placement, "in_channel", return_value=np.zeros(7, bool)),
                mock.patch.object(window, "estuary", return_value=set()),
                mock.patch.object(window, "cover", return_value=0.0),
                mock.patch.object(paving, "rooted", return_value=1.0),
                mock.patch.object(repair, "silhouettes_of", return_value={"SM_Tree_Maple_A": np.zeros((4, 3))}),
                mock.patch.object(repair, "indoors", return_value=([], (0, 0))),
                mock.patch.object(repair, "lay", side_effect=lambda r: (r, (len(r), 0, 0))),
                mock.patch.object(repair, "stand_off", side_effect=lambda r, c: (r, (0, 0))),
                mock.patch.object(repair, "bed", return_value=(0, 0.0)),
                mock.patch.object(repair, "perch", return_value=(0, 0)),
                mock.patch.object(banks, "plant", side_effect=lambda r: (r, (0, 0))),
                mock.patch.object(vista, "Land", _GoodLand),
                mock.patch.object(vista, "missed", return_value={}),
                contextlib.redirect_stdout(buf),
            ]
            with contextlib.ExitStack() as stack:
                for p in patches:
                    stack.enter_context(p)
                rc = check.main()

            out = buf.getvalue()
            self.assertFalse(rc)
            self.assertIn("note: in a manifest but not placed: SM_Fern_Unused", out)
            self.assertIn("\nok\n", out)

    def test_main_detects_all_violation_kinds(self) -> None:
        city = _base_city()
        # Ground layout:
        #   s in [22, 26] -> zone 3 (street); e in [10, 20] & s in [40, 50] -> zone 6 (building);
        #   elsewhere -> zone 1 (open soil) at h = 10 m.
        def surface(e, s):
            z = np.where((s >= 22.0) & (s <= 26.0), 3, np.where((e >= 10.0) & (e <= 20.0) & (s >= 40.0) & (s <= 50.0), 6, 1))
            return np.full_like(e, 10.0), z

        fg = _FakeGround(surface, extent=(0.0, 0.0, 500.0, 500.0))

        # Bad Land.height: sails aground (-0.2 > -1.5), beacon center 5.4 deg (>5.0 and >3.9), flanks 2.0 deg (<4.3).
        class _BadLand:
            def height(self, e, s):
                e_arr, s_arr = np.asarray(e, float), np.asarray(s, float)
                dx, dy = e_arr - vista.COURT[0], s_arr - vista.COURT[1]
                d = np.hypot(dx, dy)
                b = np.degrees(np.arctan2(dx, -dy)) % 360.0
                ang = np.where((b >= 212.0) & (b <= 215.5), 5.4, 2.0)
                z = np.where(d > 900.0, vista.COURT[2] + d * np.tan(np.radians(ang)), -0.2)
                return z, np.zeros_like(z)

        eye, axis, _, _ = _moon_axis()
        moon_es = eye[:2] + axis * 40.0
        # Sightline runs from (291, 259, 11.6) to (151, 470, 25.0), L ~= 253.2 m.
        a = np.array(city["sightline"]["from"][:2])
        b = np.array(city["sightline"]["to"][:2])
        d_vec = b - a
        L = float(np.hypot(*d_vec))
        u_ray = d_vec / L
        p_ray = np.array([-u_ray[1], u_ray[0]])
        mid_corridor = a + u_ray * 60.0 + p_ray * 1.0
        near_beacon = a + u_ray * (L - 40.0) + p_ray * 5.0

        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            (stage / "Meshes").mkdir(parents=True, exist_ok=True)
            (stage / "Meshes/ok.fbx").write_bytes(b"ok")

            plants = [
                {"name": "SM_Tree_Pine_A", "group": "Plants", "min": [-6, -6, 0], "max": [6, 6, 15], "crown": 5.0, "triangles": 500, "file": "Meshes/missing_tree.fbx"},
                {"name": "SM_Shrub_A", "group": "Plants", "min": [-1, -1, 0], "max": [1, 1, 2], "triangles": 3000, "file": "Meshes/ok.fbx"},
                {"name": "SM_Grass_Tall_A", "group": "Plants", "min": [-0.5, -0.5, 0], "max": [0.5, 0.5, 0.8], "triangles": 400, "file": "Meshes/ok.fbx"},
                {"name": "SM_Joint_Weed_A", "group": "Plants", "min": [-0.2, -0.2, 0], "max": [0.2, 0.2, 0.2], "triangles": 200, "file": "Meshes/ok.fbx"},
                {"name": "SM_Litter_A", "group": "Plants", "min": [-0.3, -0.3, 0], "max": [0.3, 0.3, 0.1], "triangles": 100, "file": "Meshes/ok.fbx"},
                {"name": "SM_Reed_A", "group": "Plants", "min": [-0.3, -0.3, 0], "max": [0.3, 0.3, 1.0], "triangles": 200, "file": "Meshes/ok.fbx"},
                {"name": "SM_Ivy_Bad", "group": "Plants", "at": [1.0, -2.0, 5.0], "min": [0, 0, 0], "max": [1, 1, 1], "triangles": 500, "file": "Meshes/ok.fbx"},
            ]
            rocks = [{"name": "SM_Boulder_Huge", "group": "Rocks", "min": [-1, -1, 0], "max": [1, 1, 1], "triangles": 99999, "file": "Meshes/ok.fbx"}]
            vista_m = [{"name": "SM_Vista_Junk_A", "group": "Vista", "min": [-5, -2, 0], "max": [5, 2, 8], "triangles": 2000, "file": "Meshes/ok.fbx"}]

            rows = [
                {"mesh": "SM_Ghost_Missing", "at": list(ue(50.0, 50.0, 10.0)), "yaw": 0.0},  # not in manifest
                {"mesh": "SM_Grass_Tall_A", "at": list(ue(15.0, 24.0, 10.0)), "yaw": 0.0},  # stands on paving
                {"mesh": "SM_Joint_Weed_A", "at": list(ue(15.0, 24.0, 10.0)), "yaw": 0.0},  # weed inside the lane + bad rooted
                {"mesh": "SM_Shrub_A", "at": list(ue(15.0, 21.6, 10.0)), "yaw": 0.0, "scale": 1.5},  # leans into a lane
                {"mesh": "SM_Grass_Tall_A", "at": list(ue(15.0, 45.0, 10.0)), "yaw": 0.0},  # inside a building
                {"mesh": "SM_Grass_Tall_A", "at": list(ue(285.0, 255.0, 10.0)), "yaw": 0.0},  # on the practice floor
                {"mesh": "SM_Grass_Tall_A", "at": list(ue(70.0, 70.0, 12.0)), "yaw": 0.0},  # floats (> 0.45 m)
                {"mesh": "SM_Tree_Pine_A", "at": list(ue(moon_es[0], moon_es[1], 10.0)), "yaw": 0.0},  # round window view + cover + indoors
                {"mesh": "SM_Tree_Pine_A", "at": list(ue(mid_corridor[0], mid_corridor[1], 10.0)), "yaw": 0.0},  # rises into beacon corridor
                {"mesh": "SM_Tree_Pine_A", "at": list(ue(near_beacon[0], near_beacon[1], 15.0)), "yaw": 0.0},  # crowds beacon + crown reaches corridor
                {"mesh": "SM_Reed_A", "at": list(ue(450.0, 30.0, 10.0)), "yaw": 0.0},  # in the skiff channel
                {"mesh": "SM_Grass_Tall_A", "at": list(ue(4.0, 4.0, 10.0)), "yaw": 0.0},  # meadow on the trade island
                {"mesh": "SM_Litter_A", "at": list(ue(60.0, 60.0, 10.0)), "yaw": 0.0},  # hangs over kerb + off surface
                {"mesh": "SM_Boulder_Huge", "at": list(ue(80.0, 80.0, 10.0)), "yaw": 0.0},  # rock stand_off + bed
                {"mesh": "SM_Vista_Junk_A", "at": list(ue(100.0, 100.0, 0.0)), "yaw": 0.0},  # sail aground
                {"mesh": "SM_Ivy_Bad", "at": [200.0, 200.0, 500.0], "yaw": 0.0},  # ivy off wall + no cull
            ]
            self._setup_stage(stage, rows, plants, rocks, vista_m)

            def shifted_lay(laid):
                out = [{**r, "at": [r["at"][0], r["at"][1], r["at"][2] + 10.0]} for r in laid]
                return out, (len(out), 1, 0)

            buf = io.StringIO()
            patches = [
                mock.patch.object(check, "STAGE", stage),
                mock.patch.object(check, "load_city", return_value=city),
                mock.patch.object(check, "ground", fg),
                mock.patch.object(placement, "spread", return_value=1.2),
                mock.patch.object(placement, "small_pad", return_value=0.4),
                mock.patch.object(placement, "in_props", side_effect=lambda e, *_: np.r_[True, np.zeros(len(e) - 1, bool)]),
                mock.patch.object(placement, "in_channel", side_effect=lambda rs: np.r_[True, np.zeros(len(rs) - 1, bool)]),
                mock.patch.object(window, "estuary", return_value={1}),
                mock.patch.object(window, "cover", return_value=0.05),
                mock.patch.object(paving, "rooted", return_value=0.2),
                mock.patch.object(repair, "silhouettes_of", return_value={"SM_Tree_Pine_A": np.zeros((4, 3))}),
                mock.patch.object(repair, "indoors", return_value=([], (1, 0))),
                mock.patch.object(repair, "lay", side_effect=shifted_lay),
                mock.patch.object(repair, "stand_off", side_effect=lambda r, c: (r, (1, 0))),
                mock.patch.object(repair, "bed", return_value=(1, 0.4)),
                mock.patch.object(repair, "perch", return_value=(1, 0)),
                mock.patch.object(banks, "plant", side_effect=lambda r: (r, (10, 3))),
                mock.patch.object(vista, "Land", _BadLand),
                mock.patch.object(vista, "missed", return_value={"SJ-01": 4}),
                contextlib.redirect_stdout(buf),
            ]
            with contextlib.ExitStack() as stack:
                for p in patches:
                    stack.enter_context(p)
                rc = check.main()

            out = buf.getvalue()
            self.assertTrue(rc)
            self.assertIn("\nfailed\n", out)
            expected_failures = (
                "FAIL mesh not in a manifest",
                "FAIL stands on paving",
                "FAIL weed inside the lane",
                "FAIL shrub leans into a lane",
                "FAIL inside a building",
                "FAIL on the practice floor",
                "FAIL floats or is buried",
                "FAIL stands in the round window view",
                "FAIL rises into the beacon corridor",
                "FAIL crowds the beacon outline",
                "FAIL crown reaches the beacon corridor",
                "FAIL in the skiff channel",
                "FAIL plant inside a prop",
                "FAIL in front of the estuary through both court windows",
                "FAIL in front of the water in the round opening",
                "FAIL stands in the rill or the well",
                "FAIL joint weed on the face of a stone",
                "FAIL tree reaches into a building",
                "FAIL leaf drift hangs over a kerb or step",
                "FAIL leaf drift off the surface",
                "FAIL 1 loose rocks in masonry, paving or a house",
                "FAIL 1 rocks hang over the soil, by 0.4 m at most",
                "FAIL 1 plants hang in the air beside a cliff",
                "FAIL 3 plants missing on the lane banks",
                "FAIL far land left out in view of SJ-01",
                "FAIL ivy placed away from the wall it grew on",
                "FAIL ivy without cull distance",
                "FAIL land behind the beacon stands",
                "FAIL land shows through the open tower frame",
                "FAIL land on the beacon flanks hides behind the roofs",
                "FAIL meadow on the trade island",
                "FAIL sail aground",
                "FAIL triangle budget SM_Tree_Pine_A 500",
                "FAIL triangle budget SM_Boulder_Huge 99999",
                "FAIL missing fbx",
            )
            for label in expected_failures:
                self.assertIn(label, out, f"Missing expected check failure: {label}")


class TestPlacement(unittest.TestCase):
    def setUp(self) -> None:
        self._orig_crown = dict(placement.CROWN)
        self._orig_spread = dict(placement.SPREAD)
        placement.CROWN.clear()
        placement.SPREAD.clear()
        placement.prop_boxes.cache_clear()

    def tearDown(self) -> None:
        placement.CROWN.clear()
        placement.CROWN.update(self._orig_crown)
        placement.SPREAD.clear()
        placement.SPREAD.update(self._orig_spread)
        placement.prop_boxes.cache_clear()

    def test_site_fields_ray_normals_and_add_variants(self) -> None:
        city = _base_city()
        city["sightline"] = {"from": [5.0, 5.0, 12.0], "to": [35.0, 5.0, 18.0], "eye": 12.0, "clear": 3.0}
        # Tilted plane h = 10 + 0.2*e + 0.1*s; water on e < 4, built at (16, 16) box, street at s in [22, 26].
        def surface(e, s):
            z = np.where(
                e < 4.0,
                placement.WATER,
                np.where(
                    (e >= 13.0) & (e <= 19.0) & (s >= 13.0) & (s <= 19.0),
                    placement.BUILT,
                    np.where((s >= 22.0) & (s <= 26.0), placement.STREET, placement.OPEN),
                ),
            )
            return 10.0 + 0.2 * e + 0.1 * s, z

        fg = _FakeGround(surface, extent=(0.0, 0.0, 40.0, 40.0))
        with (
            mock.patch.object(placement, "E0", 0.0),
            mock.patch.object(placement, "S0", 0.0),
            mock.patch.object(placement, "E1", 40.0),
            mock.patch.object(placement, "S1", 40.0),
            mock.patch.object(placement, "C", 1.0),
            mock.patch.object(placement, "load_city", return_value=city),
            mock.patch.object(placement, "ground", fg),
        ):
            site = placement.Site()
            # Paved distance is 0 on crossings, piers, covers, and streets.
            self.assertEqual(float(site.at(site.d_paved, 6.0, 36.0)[0]), 0.0)
            self.assertEqual(float(site.at(site.d_paved, 5.0, 32.0)[0]), 0.0)
            self.assertEqual(float(site.at(site.d_paved, 28.0, 6.0)[0]), 0.0)
            self.assertEqual(float(site.at(site.d_door, 16.0, 20.0)[0]), 0.0)
            self.assertEqual(float(site.at(site.d_wall, 10.0, 6.0)[0]), 0.0)
            self.assertGreater(float(site.at(site.d_water, 20.0, 20.0)[0]), 10.0)
            self.assertEqual(int(site.zone(2.0, 10.0)[0]), placement.WATER)

            # Ray interpolation inside vs outside the corridor.
            ray_h, across = site.ray(np.array([20.0, 50.0]), np.array([7.0, 7.0]))
            self.assertAlmostEqual(float(ray_h[0]), 15.0, delta=1e-5)
            self.assertAlmostEqual(float(across[0]), 2.0, delta=1e-5)
            self.assertEqual(float(ray_h[1]), 999.0)
            self.assertEqual(float(across[1]), 999.0)

            # Single and vectorized normals match analytic plane gradient (-0.2, -0.1, 1) normalized.
            expected_n = np.array([-0.2, -0.1, 1.0]) / np.linalg.norm([-0.2, -0.1, 1.0])
            np.testing.assert_allclose(site.normal(20.0, 20.0), expected_n, atol=1e-6)
            ns = site.normals(np.array([15.0, 25.0]), np.array([15.0, 25.0]))
            np.testing.assert_allclose(ns, [expected_n, expected_n], atol=1e-6)

            # add() handles unit scale (omitted), scalar scale, vector scale, and slope normal tilt.
            site.add("SM_A", 20.0, 20.0, 10.0, yaw=30.0, scale=1.0)
            site.add("SM_B", 20.0, 20.0, 10.0, yaw=30.0, scale=1.25, normal=expected_n, cull=5000)
            site.add("SM_C", 20.0, 20.0, 10.0, yaw=30.0, scale=(1.1, 1.0, 0.9))

        self.assertNotIn("scale", site.rows[0])
        self.assertEqual(site.rows[1]["scale"], 1.25)
        self.assertIn("pitch", site.rows[1])
        self.assertIn("roll", site.rows[1])
        self.assertEqual(site.rows[1]["cull"], 5000)
        self.assertEqual(site.rows[2]["scale"], [1.1, 1.0, 0.9])
        self.assertEqual(site.count["SM_B"], 1)

    def test_crown_spread_pick_variant_and_lot_dist(self) -> None:
        m_with = _make_mesh("SM_With", radius=2.5, height=8.0, crown_r=3.2)
        m_default = _make_mesh("SM_Default", radius=0.6, height=1.2, crown_r=None)
        with mock.patch.object(placement, "load", side_effect=lambda n: m_with if n == "SM_With" else m_default) as loader:
            self.assertEqual(placement.crown("SM_With"), (3.2, 8.0))
            self.assertEqual(placement.crown("SM_With"), (3.2, 8.0))  # cached
            self.assertEqual(placement.crown("SM_Default"), (1.0, 1.2))
            self.assertAlmostEqual(placement.spread("SM_With"), 2.5, delta=1e-6)
            self.assertAlmostEqual(placement.spread("SM_With"), 2.5, delta=1e-6)  # cached
            self.assertEqual(loader.call_count, 3)

        rng = np.random.default_rng(7)
        self.assertEqual(placement.pick(rng, [("Only", 1.0)]), "Only")
        self.assertIn(placement.variant(rng, "SM_Tree_Pine", "ABC"), {"SM_Tree_Pine_A", "SM_Tree_Pine_B", "SM_Tree_Pine_C"})

        site = SimpleNamespace(city={"lots": [{"id": "L1", "e": 10.0, "s": 10.0, "w": 4.0, "d": 4.0}]})
        dist, lot = placement.lot_dist(site, 15.0, 10.0)
        self.assertAlmostEqual(dist, 3.0)
        self.assertEqual(lot["id"], "L1")

    def test_plan_trees_species_selection_and_tree_clearances(self) -> None:
        city = _base_city()
        city["lots"] = [
            {**city["lots"][0], "id": "D5_L", "district": "D5_Orchard", "e": 340.0, "s": 100.0, "w": 8.0, "d": 6.0},
            {**city["lots"][0], "id": "D2_L", "district": "D2_Town", "e": 310.0, "s": 310.0, "w": 6.0, "d": 6.0},
        ]
        # Eight drawn trees exercising every geographic/environmental species rule in plan_trees().
        city["trees"] = [
            [120.0, 250.0, 3.0, 4.0],  # 0: island (40<e<222, 180<s<345, h<6) -> Willow
            [120.0, 430.0, 10.0, 4.0],  # 1: windy headland (s>405, e<262) -> Pine/Bare
            [345.0, 105.0, 10.0, 4.0],  # 2: D5 orchard -> Persimmon/Bare/Bamboo/Maple
            [260.0, 200.0, 5.0, 4.0],  # 3: near water & low (dw<26, h<7.5) -> Willow/Camphor
            [275.0, 200.0, 10.0, 4.0],  # 4: mid water (dw<34, h>=7.5) -> Camphor
            [150.0, 80.0, 10.0, 4.0],  # 5: north town (s<130, e<300) -> Camphor/Street/Maple/Bare
            [316.0, 310.0, 10.0, 4.0],  # 6: near lot (dl<14) -> Maple/Camphor/Bamboo/Bare
            [420.0, 350.0, 10.0, 4.0],  # 7: open hillside fallback
        ]
        # Water strip along e in [245, 250] so dw at e=260 is ~10 (<26) and at e=275 is ~25 (<34) while e=150,316,420 have dw>=95.
        def surface(e, s):
            z = np.where((e >= 245.0) & (e <= 250.0), placement.WATER, placement.OPEN)
            h = np.where(e < 265.0, np.where(s > 400.0, 10.0, 4.0), 10.0)
            return h, z

        fg = _FakeGround(surface, extent=(0.0, 0.0, 480.0, 480.0))
        with (
            mock.patch.object(placement, "E0", 0.0),
            mock.patch.object(placement, "S0", 0.0),
            mock.patch.object(placement, "E1", 460.0),
            mock.patch.object(placement, "S1", 460.0),
            mock.patch.object(placement, "C", 5.0),
            mock.patch.object(placement, "load_city", return_value=city),
            mock.patch.object(placement, "ground", fg),
            mock.patch.object(placement, "load", side_effect=_synthetic_mesh_for),
        ):
            site = placement.Site()
            placement.plan_trees(site)

            # Verify species invariants: tree 0 must be Willow, tree 4 must be Camphor.
            self.assertTrue(site.trees[0][4].startswith("SM_Tree_Willow_"))
            self.assertTrue(site.trees[4][4].startswith("SM_Tree_Camphor_"))
            self.assertEqual(len(site.trees), 8)

            # Direct clearance tests for tree() & beacon_halo():
            rng = np.random.default_rng(1)
            # 1. Eaves shrink when db is tiny.
            n0 = len(site.rows)
            placement.tree(site, rng, "SM_Tree_Maple_A", 350.0, 350.0, 10.0, 5.0, db=0.5, dp=5.0, dw=99.0, owner="L1")
            self.assertEqual(site.rows[n0]["owner"], "L1")
            self.assertLess(site.rows[n0]["scale"], 1.0)

            # 2. Beacon sightline shrink -> keeps tree when across >= clear + 1.5 and k >= 0.45.
            a = np.array(city["sightline"]["from"][:2])
            b = np.array(city["sightline"]["to"][:2])
            d_vec = b - a
            L = float(np.hypot(*d_vec))
            u_ray = d_vec / L
            p_ray = np.array([-u_ray[1], u_ray[0]])
            p_shrink = a + u_ray * 80.0 + p_ray * 6.0  # across=6 > clear+1.5=5.5, ray~15.8 -> room=6.8 -> k~0.75
            n1 = len(site.rows)
            placement.tree(site, rng, "SM_Tree_Maple_A", float(p_shrink[0]), float(p_shrink[1]), 9.0, 5.0, db=20.0, dp=20.0, dw=99.0)
            self.assertTrue(site.rows[n1]["mesh"].startswith("SM_Tree_Maple_"))
            self.assertLess(site.rows[n1]["scale"], 0.85)

            # 3. Inside sightline core (across=1 < clear+1.5) -> replaced by 2 SM_Shrub_*.
            p_block = a + u_ray * 80.0 + p_ray * 1.0
            n2 = len(site.rows)
            placement.tree(site, rng, "SM_Tree_Maple_A", float(p_block[0]), float(p_block[1]), 10.0, 5.0, db=20.0, dp=20.0, dw=99.0)
            self.assertEqual(len(site.rows) - n2, 2)
            self.assertTrue(all(r["mesh"].startswith("SM_Shrub_") for r in site.rows[n2:]))

            # 4. Beacon halo shrink -> outside sightline (across=11 > clear+cr*k) but inside halo (across-cr*k < 10).
            p_halo = a + u_ray * (L - 30.0) + p_ray * 11.0  # halo ~ 21.4 m
            n3 = len(site.rows)
            placement.tree(site, rng, "SM_Tree_Maple_A", float(p_halo[0]), float(p_halo[1]), 16.0, 5.0, db=20.0, dp=20.0, dw=99.0)
            self.assertTrue(site.rows[n3]["mesh"].startswith("SM_Tree_Maple_"))
            n4 = len(site.rows)
            placement.tree(site, rng, "SM_Tree_Maple_A", float(p_halo[0]), float(p_halo[1]), 19.5, 5.0, db=20.0, dp=20.0, dw=99.0)
            self.assertEqual(len(site.rows) - n4, 1)
            self.assertTrue(site.rows[n4]["mesh"].startswith("SM_Shrub_"))

            # 5. Water-leaning yaw for Willow/Camphor (dw < 24) and wind-sheared yaw for Pine.
            n5 = len(site.rows)
            placement.tree(site, rng, "SM_Tree_Willow_A", 260.0, 200.0, 4.0, 4.0, db=20.0, dp=20.0, dw=10.0)
            placement.tree(site, rng, "SM_Tree_Pine_A", 120.0, 430.0, 10.0, 4.0, db=20.0, dp=20.0, dw=99.0)
            self.assertEqual(len(site.rows) - n5, 2)
            self.assertEqual(placement.beacon_halo(site, 0.0, 0.0), 999.0)
            self.assertLess(placement.beacon_halo(site, float(p_halo[0]), float(p_halo[1])), 90.0)

    def test_feature_trees_and_espalier_placement(self) -> None:
        city = _base_city()
        city["lots"] = [
            {**city["lots"][0], "id": "D5_1", "district": "D5_Orchard", "e": 350.0, "s": 60.0, "w": 10.0, "d": 6.0, "door": "N"},
            {**city["lots"][0], "id": "D5_2", "district": "D5_Orchard", "e": 380.0, "s": 60.0, "w": 10.0, "d": 6.0, "door": "N"},
            {**city["lots"][0], "id": "D5_3", "district": "D5_Orchard", "e": 410.0, "s": 60.0, "w": 10.0, "d": 6.0, "door": "N"},
            {**city["lots"][0], "id": "D5_4", "district": "D5_Orchard", "e": 350.0, "s": 100.0, "w": 10.0, "d": 6.0, "door": "N"},
            {**city["lots"][0], "id": "D5_5", "district": "D5_Orchard", "e": 380.0, "s": 100.0, "w": 10.0, "d": 6.0, "door": "N"},
            {**city["lots"][0], "id": "D5_S", "district": "D5_Orchard", "e": 410.0, "s": 100.0, "w": 10.0, "d": 6.0, "door": "S"},
            {**city["lots"][0], "id": "D1_L", "district": "D1_Port", "e": 120.0, "s": 200.0, "w": 10.0, "d": 6.0, "door": "N"},
        ]
        # Grid [50..450] x [-10..440] at C=2.0 (200 x 225): fast (~5 ms) and hits every zone/feature_trees mask!
        def surface(e, s):
            water = ((e >= 176.0) & (e <= 180.0) & (s >= 70.0) & (s <= 405.0)) | ((s >= 412.0) & (s <= 416.0) & (e <= 280.0)) | ((e >= 100.0) & (e <= 104.0) & (s >= 220.0) & (s <= 390.0))
            built = ((e >= 346.0) & (e <= 354.0) & (s >= 57.0) & (s <= 63.0)) | ((e >= 280.0) & (e <= 290.0) & (s >= 190.0) & (s <= 200.0))
            street = ((e >= 250.0) & (e <= 254.0) & (s >= 50.0) & (s <= 350.0)) | ((e >= 130.0) & (e <= 134.0) & (s >= 50.0) & (s <= 200.0))
            pad = (e >= 270.0) & (e <= 320.0) & (s >= 180.0) & (s <= 220.0) & ~built
            z = np.where(water, placement.WATER, np.where(built, placement.BUILT, np.where(street, placement.STREET, np.where(pad, placement.PAD, placement.OPEN))))
            h = np.where((e < 160.0) & (s < 340.0), 3.0, 9.0)
            return h, z

        # Make exact ground.zone mark one thin band on the bank as STREET so site.zone(*p) rejects lattice-proposed spots.
        def exact_zone(e, s):
            _, z = surface(e, s)
            return np.where((e >= 181.5) & (e <= 184.5), placement.STREET, z)

        fg = _FakeGround(surface, zone_fn=exact_zone, extent=(0.0, -20.0, 480.0, 480.0))
        with (
            mock.patch.object(placement, "E0", 50.0),
            mock.patch.object(placement, "S0", -10.0),
            mock.patch.object(placement, "E1", 450.0),
            mock.patch.object(placement, "S1", 440.0),
            mock.patch.object(placement, "C", 2.0),
            mock.patch.object(placement, "load_city", return_value=city),
            mock.patch.object(placement, "ground", fg),
            mock.patch.object(placement, "load", side_effect=_synthetic_mesh_for),
        ):
            site = placement.Site()
            espalier_count = placement.feature_trees(site)

        meshes = {r["mesh"] for r in site.rows}
        self.assertGreater(espalier_count, 0)
        self.assertIn("SM_Tree_Camphor_A", meshes)
        self.assertIn("SM_Tree_Court_Pruned", meshes)
        self.assertIn("SM_Tree_Court_Espalier", meshes)
        self.assertTrue(any(m.startswith("SM_Tree_Persimmon_") for m in meshes))
        self.assertTrue(any(m.startswith("SM_Tree_Pine_") for m in meshes))
        self.assertTrue(any(m.startswith("SM_Tree_Willow_") for m in meshes))
        self.assertTrue(any(m.startswith("SM_Tree_Bamboo_") for m in meshes))
        self.assertTrue(any(m.startswith("SM_Tree_Maple_") for m in meshes))
        self.assertTrue(any(m.startswith("SM_Tree_Street_") for m in meshes))

    def test_forest_near_far_ridge_orchard_and_sightline_rules(self) -> None:
        city = _base_city()
        # Height varies across lowland (s<40 -> h=12), mid-hill (h=35), and high ridge (s>340 -> h=68 > 55).
        def surface(e, s):
            h = np.where(s < 40.0, 12.0, np.where(s > 340.0, 68.0, 35.0))
            z = np.where((e >= 240.0) & (e <= 248.0) & (s >= 150.0) & (s <= 158.0), placement.BUILT, placement.OPEN)
            return h, z

        fg = _FakeGround(surface, extent=(100.0, 0.0, 440.0, 440.0))
        # Inner Site covers [150..360] x [50..320] so points outside Site have dn=200 >= 175 -> SM_FarTree_*.
        with (
            mock.patch.object(placement, "E0", 150.0),
            mock.patch.object(placement, "S0", 50.0),
            mock.patch.object(placement, "E1", 360.0),
            mock.patch.object(placement, "S1", 320.0),
            mock.patch.object(placement, "C", 5.0),
            mock.patch.object(placement, "load_city", return_value=city),
            mock.patch.object(placement, "ground", fg),
        ):
            site = placement.Site()
            site.trees.append((260.0, 200.0, 35.0, 4.0, "SM_Tree_Maple_A"))
            placement.forest(site)

        near_rows = [r for r in site.rows if r["mesh"].startswith("SM_Forest_")]
        far_rows = [r for r in site.rows if r["mesh"].startswith("SM_FarTree_")]
        self.assertGreater(len(near_rows), 20)
        self.assertGreater(len(far_rows), 20)
        self.assertTrue(all(r.get("solid") is False for r in far_rows))
        self.assertTrue(all("solid" not in r for r in near_rows))
        # Existing tree clearance: no newly placed forest tree within 1.4 m of (260, 200).
        for r in near_rows:
            re_e, re_s = r["at"][0] / 100 + CENTRE[0], r["at"][1] / 100 + CENTRE[1]
            self.assertGreater(math.hypot(re_e - 260.0, re_s - 200.0), 4.0)

    def test_ground_cover_and_scatter_invariants(self) -> None:
        city = _base_city()
        city["sightline"] = {"from": [0.0, 30.0, 10.5], "to": [40.0, 30.0, 10.5], "eye": 10.5, "clear": 3.0}

        def surface(e, s):
            z = np.where(
                (e >= 14.0) & (e <= 18.0) & (s >= 14.0) & (s <= 18.0),
                placement.BUILT,
                np.where(
                    (s >= 22.0) & (s <= 26.0),
                    placement.STREET,
                    np.where((e >= 12.0) & (e <= 20.0) & (s >= 12.0) & (s <= 20.0), placement.PAD, placement.OPEN),
                ),
            )
            # Three terrain regimes: flat (e < 20), gentle slope (20..35), sheer cut (e >= 35 -> nrm[2] < 0.5).
            h = np.where(e < 20.0, 10.0, np.where(e < 35.0, 10.0 + 0.25 * (e - 20.0), 13.75 + 2.5 * (e - 35.0)))
            return h, z

        fg = _FakeGround(surface, extent=(0.0, 0.0, 40.0, 40.0))
        with (
            mock.patch.object(placement, "E0", 0.0),
            mock.patch.object(placement, "S0", 0.0),
            mock.patch.object(placement, "E1", 40.0),
            mock.patch.object(placement, "S1", 40.0),
            mock.patch.object(placement, "C", 0.5),
            mock.patch.object(placement, "load_city", return_value=city),
            mock.patch.object(placement, "ground", fg),
        ):
            site = placement.Site()
            site.trees = [(24.0, 12.0, 11.0, 5.0, "SM_Tree_A"), (10.0, 18.0, 10.0, 4.0, "SM_Tree_B")]
            # Verify scatter returns empty arrays on an all-False mask.
            empty_e, empty_s = placement.scatter(site, np.random.default_rng(0), 2.0, np.zeros_like(site.e, bool))
            self.assertEqual((len(empty_e), len(empty_s)), (0, 0))

            placement.ground_cover(site)

        self.assertGreater(len(site.rows), 50)
        # No ground-cover plant lands on paving (STREET), inside BUILT, or on the sheer slope (e > 35.7).
        for r in site.rows:
            pe, ps = r["at"][0] / 100 + CENTRE[0], r["at"][1] / 100 + CENTRE[1]
            self.assertFalse(22.0 <= ps <= 26.0, f"ground_cover landed on street: {r}")
            self.assertFalse(14.0 <= pe <= 18.0 and 14.0 <= ps <= 18.0, f"ground_cover landed in building: {r}")
            self.assertLess(pe, 36.2, f"ground_cover landed on sheer cliff: {r}")
        # Tall grass / turf must not spawn inside the trodden trade island ([0..8, 0..8], allowing +/-C/2 cell jitter).
        tall_on_isle = [
            r
            for r in site.rows
            if r["mesh"].startswith(("SM_Grass_Tall", "SM_Grass_Patch", "SM_Grass_Turf"))
            and (r["at"][0] / 100 + CENTRE[0] < 7.5)
            and (r["at"][1] / 100 + CENTRE[1] < 7.5)
        ]
        self.assertEqual(tall_on_isle, [])

    def test_edge_growth_walls_rill_ledges_gardens_and_pots(self) -> None:
        city = _base_city()
        city["streets"] = [
            {"id": "Deck", "kind": "deck", "width": 3.0, "points": [[2.0, 2.0, 4.0], [10.0, 2.0, 4.0]]},
            {"id": "Lane", "kind": "paved", "width": 4.0, "points": [[2.0, 10.0, 10.0], [36.0, 10.0, 10.0]]},
        ]
        city["courts"] = [
            {"id": "Practice", "e": 2.0, "s": 2.0, "w": 4.0, "d": 4.0},
            {"id": "Market", "e": 22.0, "s": 12.0, "w": 12.0, "d": 10.0},
        ]
        city["retaining"] = [
            {"kind": "bund", "line": [[4.0, 28.0, 12.0, 10.0], [12.0, 28.0, 12.0, 10.0]]},
            {"kind": "retaining", "line": [[4.0, 28.0, 12.0, 10.0]]},  # < 2 points
            {"kind": "retaining", "line": [[4.0, 26.0, 10.3, 10.0], [18.0, 26.0, 10.3, 10.0]]},  # tall < 0.75
            {"kind": "retaining", "line": [[4.0, 30.0, 13.0, 10.0], [36.0, 30.0, 13.0, 10.0]]},
        ]
        city["walls"] = [
            {"id": "Bank wall", "line": [[4.0, 36.0, 13.0, 10.0], [36.0, 36.0, 13.0, 10.0]]},
            {"id": "Other", "line": [[4.0, 38.0, 13.0, 10.0], [20.0, 38.0, 13.0, 10.0]]},
        ]
        city["rill"] = {"width": 1.0, "line": [[4.0, 20.0, 10.0], [28.0, 20.0, 10.0]]}
        city["banks"].append({"id": "BK-05-extra", "kind": "quay", "line": [[140.0, 175.0, 4.4, 0.0], [170.0, 175.0, 4.4, 0.0]]})
        # Update BK-05 to include a western end with e < 160 so the q[0] < 160 guard executes.
        city["banks"][-2] = {"id": "BK-05", "kind": "quay", "line": [[140.0, 165.0, 4.5, 0.0], [175.0, 185.0, 4.5, 0.0], [175.0, 205.0, 4.5, 0.0]]}
        city["lots"] = [
            # D1 skipped by gardens, used by pots (door N against street so pots hit street-skip branch too)
            {**city["lots"][0], "id": "L_D1", "district": "D1_Port", "family": "house", "e": 6.0, "s": 14.0, "w": 6.0, "d": 4.0, "door": "N", "te": 6.0, "ts": 11.0, "approach": {"to": [6.0, 11.0, 10.0]}},
            {**city["lots"][0], "id": "L_D1b", "district": "D1_Port", "family": "house", "e": 14.0, "s": 14.0, "w": 6.0, "d": 4.0, "door": "N", "te": 14.0, "ts": 11.0, "approach": {"to": [14.0, 11.0, 10.0]}},
            # Landmark skipped by gardens & pots
            {**city["lots"][0], "id": "L_LM", "district": "D5_Orchard", "family": "landmark", "e": 14.0, "s": 4.0, "w": 6.0, "d": 4.0, "door": "S", "te": 14.0, "ts": 7.0, "approach": {"to": [14.0, 7.0, 10.0]}},
            # Lot with door crossing the retaining wall at s=30 so walls() hits door/built exclusion
            {**city["lots"][0], "id": "L_WallDoor", "district": "D2_Town", "family": "house", "e": 10.0, "s": 33.0, "w": 4.0, "d": 4.0, "door": "N", "te": 10.0, "ts": 28.0, "approach": {"to": [10.0, 28.0, 10.0]}},
            # D5 houses on flat ground -> gardens + pots (doors S, E, W, N, plus narrow lot and joined lots)
            {**city["lots"][0], "id": "L_G1", "district": "D5_Orchard", "family": "house", "e": 8.0, "s": 46.0, "w": 6.0, "d": 6.0, "door": "S", "te": 8.0, "ts": 51.0, "approach": {"to": [8.0, 51.0, 10.0]}},
            {**city["lots"][0], "id": "L_G2", "district": "D5_Orchard", "family": "house", "e": 24.0, "s": 46.0, "w": 6.0, "d": 6.0, "door": "E", "te": 29.0, "ts": 46.0, "joined": {"W": "L_G1"}, "approach": {"to": [29.0, 46.0, 10.0]}},
            {**city["lots"][0], "id": "L_G3", "district": "D4_Craft", "family": "house", "e": 38.0, "s": 46.0, "w": 2.4, "d": 4.0, "door": "W", "te": 35.0, "ts": 46.0, "joined": {"E": "L_G4"}, "approach": {"to": [35.0, 46.0, 10.0]}},
            {**city["lots"][0], "id": "L_G4", "district": "D5_Orchard", "family": "house", "e": 52.0, "s": 46.0, "w": 6.0, "d": 6.0, "door": "N", "te": 52.0, "ts": 41.0, "joined": {"W": "L_G3"}, "approach": {"to": [52.0, 41.0, 10.0]}},
            {**city["lots"][0], "id": "L_G5", "district": "D5_Orchard", "family": "house", "e": 52.0, "s": 24.0, "w": 6.0, "d": 6.0, "door": "E", "te": 57.0, "ts": 24.0, "joined": {"N": "L_G6"}, "approach": {"to": [57.0, 24.0, 10.0]}},
            {**city["lots"][0], "id": "L_G6", "district": "D5_Orchard", "family": "house", "e": 52.0, "s": 10.0, "w": 6.0, "d": 6.0, "door": "W", "te": 47.0, "ts": 10.0, "joined": {"S": "L_G5"}, "approach": {"to": [47.0, 10.0, 10.0]}},
        ]

        def surface(e, s):
            street = (s >= 8.0) & (s <= 12.0) & (e >= 2.0) & (e <= 36.0)
            court = (e >= 22.0) & (e <= 34.0) & (s >= 12.0) & (s <= 22.0)
            stair = (e >= 18.0) & (e <= 36.0) & (s >= 27.0) & (s <= 33.0)
            built = (e >= 5.0) & (e <= 11.0) & (s >= 43.0) & (s <= 49.0)
            z = np.where(street, placement.STREET, np.where(court, placement.COURT, np.where(stair, placement.STAIR, np.where(built, placement.BUILT, placement.OPEN))))
            # Steep slope on e > 54 forces garden slope-flatness rejection (h.max() - h.min() > 0.3).
            h = np.where(e > 54.0, 10.0 + 0.5 * (e - 54.0), 10.0)
            return h, z

        fg = _FakeGround(surface, extent=(0.0, 0.0, 300.0, 400.0))
        with (
            mock.patch.object(placement, "E0", 0.0),
            mock.patch.object(placement, "S0", 0.0),
            mock.patch.object(placement, "E1", 64.0),
            mock.patch.object(placement, "S1", 60.0),
            mock.patch.object(placement, "C", 0.5),
            mock.patch.object(placement, "load_city", return_value=city),
            mock.patch.object(placement, "ground", fg),
        ):
            site = placement.Site()
            site.trees = [(8.0, 41.6, 10.0, 2.0, "SM_Tree_A"), (24.0, 41.6, 10.0, 2.0, "SM_Tree_B")]
            placement.edge_growth(site)
            n_edge = len(site.rows)
            placement.walls(site)
            n_walls = len(site.rows)
            placement.rill(site)
            n_rill = len(site.rows)
            placement.ledges(site)
            n_ledges = len(site.rows)
            placement.gardens(site)
            n_gardens = len(site.rows)
            placement.pots(site)

        self.assertGreater(n_edge, 5)
        self.assertGreater(n_walls, n_edge)
        self.assertGreater(n_rill, n_walls)
        self.assertGreater(n_ledges, n_rill)
        self.assertGreater(n_gardens, n_ledges)
        self.assertGreater(len(site.rows), n_gardens)
        self.assertGreater(len(site.beds), 0)
        # Practice court stays swept; no edge_growth weed inside [2..6, 2..6].
        for r in site.rows[:n_edge]:
            pe, ps = r["at"][0] / 100 + CENTRE[0], r["at"][1] / 100 + CENTRE[1]
            self.assertFalse(2.0 <= pe <= 6.0 and 2.0 <= ps <= 6.0)
        # All ledge & footing plants carry kept=True.
        self.assertTrue(all(r.get("kept") is True for r in site.rows[n_rill:n_ledges]))
        # Every garden bed clears the trees at (8, 41.6) and (24, 41.6) by >= 1.2 m.
        for a, b, _ in site.beds:
            self.assertGreaterEqual(math.hypot(a - 8.0, b - 41.6), 1.2)
            self.assertGreaterEqual(math.hypot(a - 24.0, b - 41.6), 1.2)

    def test_shore_and_rocks_placement_rules(self) -> None:
        city = _base_city()
        city["water"]["skiff"] = [[15.0, 5.0], [15.0, 15.0]]
        city["piers"] = [{"id": "P1", "width": 2.0, "line": [[5.0, 2.0], [5.0, 8.0]]}]
        city["crossings"] = [{"id": "C1", "width": 2.0, "deck": [[25.0, 2.0], [25.0, 8.0]]}]
        city["banks"] = [
            {"id": "Q1", "kind": "quay", "line": [[5.0, 10.0, 3.0, 0.0], [75.0, 10.0, 3.0, 0.0]]},
            {"id": "L1", "kind": "landing", "line": [[5.0, 15.0, 2.0, 0.0], [20.0, 15.0, 2.0, 0.0]]},
            # Cliff walking east along s=20 -> out=(0,-1) water north, inland is south (s>20), crest top 16 m (>13).
            {"id": "CL", "kind": "cliff", "line": [[5.0, 20.0, 16.0, 0.0], [125.0, 20.0, 16.0, 0.0]]},
            {"id": "SL", "kind": "slope", "line": [[5.0, 50.0, 0.5, 0.0], [45.0, 50.0, 0.5, 0.0]]},
            {"id": "FL_far", "kind": "flat", "line": [[-60.0, 50.0, 0.4, 0.0], [-10.0, 50.0, 0.4, 0.0]]},
            {"id": "FL_out", "kind": "flat", "line": [[-260.0, 50.0, 0.4, 0.0], [-220.0, 50.0, 0.4, 0.0]]},
        ]

        def shore_surface(e, s):
            # Behind cliff (s in [20, 35]), terrain climbs steadily from 0 to 16.5 m; around slope/flat (s > 40) it is 0.2 m.
            h = np.where(s < 20.0, -0.2, np.where(s < 35.0, np.minimum(16.5, (s - 20.0) * 2.0), 0.2))
            return h, np.full_like(e, placement.OPEN, int)

        fg_shore = _FakeGround(shore_surface, extent=(-300.0, -50.0, 150.0, 100.0))
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            (stage / "Placements").mkdir(parents=True)
            (stage / "Placements/berths.json").write_text(
                json.dumps({"rows": [{"mesh": "SM_Boat", "at": list(ue(20.0, 9.0, 0.0))}]}),
                encoding="utf-8",
            )
            with (
                mock.patch.object(placement, "STAGE", stage),
                mock.patch.object(placement, "E0", 0.0),
                mock.patch.object(placement, "S0", 0.0),
                mock.patch.object(placement, "E1", 60.0),
                mock.patch.object(placement, "S1", 60.0),
                mock.patch.object(placement, "C", 2.0),
                mock.patch.object(placement, "load_city", return_value=city),
                mock.patch.object(placement, "ground", fg_shore),
                mock.patch.object(placement, "load", side_effect=_synthetic_mesh_for),
            ):
                site = placement.Site()
                placement.shore(site)

        shore_meshes = {r["mesh"] for r in site.rows}
        self.assertTrue(any(m.startswith("SM_Algae_Skirt_") for m in shore_meshes))
        self.assertTrue(any(m.startswith("SM_TidalRock_") for m in shore_meshes))
        self.assertTrue(any(m.startswith(("SM_Reed_", "SM_Rush_")) for m in shore_meshes))
        self.assertTrue(any(m.startswith(("SM_Cliff_C", "SM_Cliff_E")) for m in shore_meshes))
        # No tidal rock or reed may violate the 9 m skiff keepout.
        for r in site.rows:
            if r["mesh"].startswith(("SM_TidalRock", "SM_Riprap", "SM_Cliff_E", "SM_Reed", "SM_Rush")):
                pe, ps = r["at"][0] / 100 + CENTRE[0], r["at"][1] / 100 + CENTRE[1]
                d_skiff = math.hypot(pe - 15.0, min(max(ps, 5.0), 15.0) - ps)
                self.assertGreaterEqual(d_skiff, 9.0)

        # Rocks on a steep hillside (> 0.55 slope) clear of paving/built/water/wall, with sightline exclusion.
        rock_city = _base_city()
        rock_city["lots"] = []
        rock_city["streets"] = []
        rock_city["crossings"] = []
        rock_city["piers"] = []
        rock_city["covers"] = []
        rock_city["walls"] = []
        rock_city["sightline"] = {"from": [30.0, 10.0, 25.0], "to": [30.0, 50.0, 25.0], "eye": 25.0, "clear": 4.0}
        # Steep hillside h = 10 + 0.8 * e; water strip only on e < 2. Compact 56x56 grid at C=4.0 runs in ~5 ms.
        fg_rock = _FakeGround(lambda e, s: (10.0 + 0.8 * e, np.where(e < 2.0, placement.WATER, placement.OPEN)), extent=(0.0, 0.0, 80.0, 80.0))
        with (
            mock.patch.object(placement, "E0", 0.0),
            mock.patch.object(placement, "S0", 0.0),
            mock.patch.object(placement, "E1", 56.0),
            mock.patch.object(placement, "S1", 56.0),
            mock.patch.object(placement, "C", 4.0),
            mock.patch.object(placement, "load_city", return_value=rock_city),
            mock.patch.object(placement, "ground", fg_rock),
        ):
            r_site = placement.Site()
            placement.rocks(r_site)

        rock_meshes = {r["mesh"] for r in r_site.rows}
        self.assertTrue(any(m.startswith("SM_Cliff_") for m in rock_meshes))
        self.assertTrue(any(m.startswith(("SM_Boulder_", "SM_Scree_")) for m in rock_meshes))

    def test_in_place_vista_and_far_crowns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = root / "cache"
            cache.mkdir()
            for stem in ("SM_NotInPlace", "SM_Vista_Sky", "SM_Ivy_At"):
                (cache / f"{stem}.sjc").write_bytes(b"")

            metas = {
                "SM_NotInPlace": {"inPlace": False},
                "SM_Vista_Sky": {"inPlace": True, "vista": True, "night": True},
                "SM_Ivy_At": {"inPlace": True, "at": [1.5, -2.5, 3.0]},
            }

            site = SimpleNamespace(rows=[], count={}, add=lambda *a, **k: site.rows.append({"mesh": a[0], "at": list(ue(a[1], a[2], a[3])), "yaw": a[4], "scale": a[5], **k}))
            from collections import Counter

            site.count = Counter()
            with (
                mock.patch.object(placement, "CACHE", cache),
                mock.patch.object(placement, "load", side_effect=lambda n: SimpleNamespace(meta=metas[n])),
            ):
                placement.in_place(site)

            self.assertEqual([r["mesh"] for r in site.rows], ["SM_Ivy_At", "SM_Vista_Sky"])
            self.assertEqual(site.rows[0]["at"], [150.0, 250.0, 300.0])
            self.assertEqual(site.rows[0]["cull"], 18000)
            self.assertEqual(site.rows[1]["at"], [0, 0, 0])
            self.assertIs(site.rows[1]["night"], True)
            self.assertIs(site.rows[1]["shadow"], False)

            # far_crowns returns [] when polar.npz is absent.
            with mock.patch.object(placement, "CACHE", cache):
                self.assertEqual(placement.far_crowns(), [])

            # Write compact synthetic polar.npz (small ring area -> ~80 crowns, < 5 ms) and verify town vs high-only streams.
            th = np.linspace(-math.pi, math.pi, 36, endpoint=False)
            rr = np.linspace(780.0, 795.0, 4)[:, None]
            R = np.broadcast_to(rr, (4, 36)).copy()
            E = CENTRE[0] + R * np.cos(th)[None, :]
            S = CENTRE[1] + R * np.sin(th)[None, :]
            forest_arr = np.full(E.shape, 0.8)
            town = np.zeros(E.shape, bool)
            town[:2, :] = True
            see = np.ones(E.shape, bool)
            np.savez(root / "polar.npz", E=E, S=S, R=R, forest=forest_arr, town=town, see=see)

            class _StubLand:
                def height(self, e, s, detail=False):
                    return np.full_like(np.asarray(e, float), 40.0), None

            fg = _FakeGround(lambda e, s: (np.zeros_like(e), np.ones_like(e, int)), extent=(-275.0, -225.0, 725.0, 775.0))
            with (
                mock.patch.object(placement, "CACHE", cache),
                mock.patch.object(placement, "ground", fg),
                mock.patch.object(vista, "Land", _StubLand),
                mock.patch.object(vista, "beacon_ridges", side_effect=lambda e, s: (np.zeros_like(e), np.where(e < 0, 1.0, 0.0))),
            ):
                all_crowns = placement.far_crowns(high=False)
                high_only = placement.far_crowns(high=True)
                self.assertGreater(len(all_crowns), len(high_only))
                self.assertGreater(len(high_only), 0)
                self.assertTrue(all(r["mesh"].startswith("SM_FarTree_") and r["solid"] is False for r in all_crowns))

                v_site = SimpleNamespace(rows=[], count=Counter())
                v_site.add = lambda m, e, s, h, yaw=0.0, scale=1.0, **kw: v_site.rows.append({"mesh": m, "at": list(ue(e, s, h)), "yaw": yaw, "scale": scale, **kw})
                placement.vista(v_site)
                self.assertEqual(sum(1 for r in v_site.rows if r["mesh"].startswith("SM_Vista_Junk_")), 11)
                self.assertGreater(sum(1 for r in v_site.rows if r["mesh"].startswith("SM_FarTree_")), 0)

    def test_small_pad_prop_boxes_in_props_in_channel_and_moon(self) -> None:
        with mock.patch.object(placement, "load", side_effect=_synthetic_mesh_for):
            self.assertEqual(placement.small_pad({"mesh": "SM_Litter_A"}), -1.0)
            self.assertEqual(placement.small_pad({"mesh": "SM_Moss_B"}), -1.0)
            self.assertEqual(placement.small_pad({"mesh": "SM_Pot_Herbs", "scale": 2.0}), 0.22)
            self.assertAlmostEqual(placement.small_pad({"mesh": "SM_Shrub_A", "scale": [2.0, 1.0, 1.0]}), 0.7 * 1.2 * 2.0, delta=1e-6)
            self.assertAlmostEqual(placement.small_pad({"mesh": "SM_Grass_Mid_A", "scale": 1.5}), 0.5 * 0.4 * 1.5, delta=1e-6)

            # prop_boxes + in_props
            with tempfile.TemporaryDirectory() as tmp:
                stage = Path(tmp)
                (stage / "Manifest").mkdir(parents=True)
                (stage / "Placements").mkdir(parents=True)
                (stage / "Manifest/Furniture.json").write_text(
                    json.dumps({"meshes": [{"name": "SM_Crate", "min": [-1.0, -0.5, 0.0], "max": [1.0, 0.5, 1.2]}]}),
                    encoding="utf-8",
                )
                (stage / "Manifest/Ignored.json").write_text(json.dumps({"meshes": [{"name": "SM_Skip", "min": [0, 0, 0], "max": [1, 1, 1]}]}), encoding="utf-8")
                (stage / "Placements/dressing_a.json").write_text(
                    json.dumps(
                        {
                            "rows": [
                                {"mesh": "SM_Crate", "at": list(ue(100.0, 100.0, 10.0)), "yaw": 0.0, "scale": 1.0},
                                {"mesh": "SM_Crate", "at": list(ue(200.0, 200.0, 10.0)), "yaw": 90.0, "scale": [1.0, 1.0, 1.0]},
                                {"mesh": "SM_Unknown", "at": list(ue(100.0, 100.0, 10.0)), "yaw": 0.0},
                            ]
                        }
                    ),
                    encoding="utf-8",
                )
                placement.prop_boxes.cache_clear()
                with mock.patch.object(placement, "STAGE", stage):
                    boxes = placement.prop_boxes()
                    self.assertEqual(len(boxes), 2)
                    # Points: inside crate 1, outside crate 1, negative pad (allowed), overhead crate (allowed).
                    hits = placement.in_props(
                        np.array([100.2, 105.0, 100.2, 100.2]),
                        np.array([100.0, 100.0, 100.0, 100.0]),
                        np.array([10.0, 10.0, 10.0, 8.0]),
                        np.array([0.2, 0.2, -1.0, 0.2]),
                    )
                    self.assertEqual(hits.tolist(), [True, False, False, False])

                # in_channel using synthetic keepout.npy
                cache = stage / "cache"
                cache.mkdir()
                np.save(stage / "keepout.npy", np.array([[50.0, 50.0], [51.0, 50.0]]))
                ch_rows = [
                    {"mesh": "SM_Tree_Maple_A", "at": list(ue(50.05, 50.0, 10.0))},  # 0.05 < 0.12 -> True
                    {"mesh": "SM_Tree_Maple_A", "at": list(ue(50.25, 50.0, 10.0))},  # 0.25 >= 0.12 -> False
                    {"mesh": "SM_Litter_A", "at": list(ue(50.15, 50.0, 10.0)), "scale": [1.0, 1.0, 1.0]},  # 0.15 < 0.1+0.25*0.4=0.20 -> True
                    {"mesh": "SM_Grass_Mid_A", "at": list(ue(50.25, 50.0, 10.0)), "scale": 1.0},  # 0.25 < 0.1+0.45*0.4=0.28 -> True
                    {"mesh": "SM_Grass_Mid_A", "at": list(ue(60.0, 50.0, 10.0)), "scale": 1.0},  # far -> False
                ]
                with mock.patch.object(placement, "CACHE", cache):
                    wet = placement.in_channel(ch_rows)
                self.assertEqual(wet.tolist(), [True, False, True, True, False])

            # moon() check with scalar and list scales.
            eye, axis, _, _ = _moon_axis()
            hit_es = eye[:2] + axis * 40.0
            self.assertTrue(placement.moon({"mesh": "SM_Tree_Maple_A", "at": list(ue(hit_es[0], hit_es[1], 10.0)), "scale": [1.0, 1.0, 1.0]}))
            self.assertFalse(placement.moon({"mesh": "SM_Grass_Mid_A", "at": list(ue(10.0, 10.0, 10.0)), "scale": 1.0}))

    def test_settle_and_replant_invariants(self) -> None:
        city = _base_city()
        city["banks"] = [{"id": "CL", "kind": "cliff", "line": [[200.0, 200.0, 16.0, 0.0], [210.0, 200.0, 16.0, 0.0]]}]
        # Street at s in [20, 24], built at e in [40, 44], open elsewhere at h = 10.
        def surface(e, s):
            z = np.where((s >= 20.0) & (s <= 24.0), placement.STREET, np.where((e >= 40.0) & (e <= 44.0), placement.BUILT, placement.OPEN))
            return np.full_like(e, 10.0), z

        fg = _FakeGround(surface, extent=(0.0, 0.0, 300.0, 300.0))
        rows = [
            {"mesh": "SM_Grass_Mid_A", "at": list(ue(10.0, 22.0, 10.0)), "yaw": 0.0},  # on street -> dropped
            {"mesh": "SM_Litter_A", "at": list(ue(10.0, 22.0, 10.0)), "yaw": 0.0},  # litter on street -> KEPT
            {"mesh": "SM_Grass_Mid_A", "at": list(ue(42.0, 10.0, 10.0)), "yaw": 0.0},  # in building -> dropped
            {"mesh": "SM_Grass_Mid_A", "at": list(ue(10.0, 10.0, 11.5)), "yaw": 0.0},  # floating far from cliff -> dropped
            {"mesh": "SM_Grass_Mid_A", "at": list(ue(202.0, 202.0, 11.5)), "yaw": 0.0},  # floating near cliff -> KEPT
            {"mesh": "SM_Shrub_A", "at": list(ue(10.0, 19.25, 10.0)), "yaw": 0.0, "scale": 1.0},  # shrinks to clear street at s=20
            {"mesh": "SM_Shrub_B", "at": list(ue(10.0, 19.8, 10.0)), "yaw": 0.0, "scale": 1.0},  # cannot shrink enough -> dropped
            {"mesh": "SM_Grass_Mid_A", "at": list(ue(10.0, 22.0, 10.0)), "yaw": 0.0, "kept": True},  # kept=True survives & strips flag
        ]
        with (
            mock.patch.object(placement, "ground", fg),
            mock.patch.object(placement, "load", side_effect=_synthetic_mesh_for),
            mock.patch.object(placement, "in_props", side_effect=lambda e, *_: np.zeros(len(e), bool)),
        ):
            kept = placement.settle(rows, city)

        self.assertEqual([r["mesh"] for r in kept], ["SM_Litter_A", "SM_Grass_Mid_A", "SM_Shrub_A", "SM_Grass_Mid_A"])
        self.assertLess(kept[2]["scale"], 1.0)
        self.assertTrue(all("kept" not in r for r in kept))

        # replant(): 2-tuple tree (sink=0.06), 3-tuple reseated grass (no ground.height call), and untouched row.
        mesh_t, old_t, new_t, _ = planting.MOVED[0]  # SM_Tree_Willow_C -> 2-tuple
        mesh_3, old_3, new_3, edits_3 = planting.RESEATED[0]  # SM_Grass_Tall_A -> 3-tuple
        r_rows = [
            {"mesh": mesh_t, "at": [round(v, 1) for v in ue(*old_t, 5.0)], "yaw": 0.0, "pitch": 5.0, "roll": 3.0},
            {"mesh": mesh_3, "at": [round(v, 1) for v in ue(*old_3, 8.0)], "yaw": 0.0, "pitch": 2.0},
            {"mesh": "SM_Untouched", "at": [100.0, 200.0, 300.0], "yaw": 12.0},
        ]
        with mock.patch.object(placement, "ground", _FakeGround(lambda e, s: (np.full_like(e, 4.0), np.ones_like(e, int)))):
            placement.replant(r_rows)
        self.assertEqual(r_rows[0]["at"], [round(v, 1) for v in ue(*new_t, 4.0 - 0.06)])
        self.assertNotIn("pitch", r_rows[0])
        self.assertNotIn("roll", r_rows[0])
        self.assertEqual(r_rows[1]["at"], [round(v, 1) for v in ue(*new_3)])
        self.assertEqual(r_rows[1]["scale"], edits_3["scale"])
        self.assertEqual(r_rows[2], {"mesh": "SM_Untouched", "at": [100.0, 200.0, 300.0], "yaw": 12.0})

    def test_main_end_to_end_pipeline(self) -> None:
        city = _base_city()
        city["lots"] = [
            {**city["lots"][0], "id": "L_D5", "district": "D5_Orchard", "family": "house", "e": 14.0, "s": 14.0, "w": 6.0, "d": 6.0, "door": "S", "te": 14.0, "ts": 19.0, "approach": {"to": [14.0, 19.0, 10.0]}},
        ]
        city["trees"] = [[24.0, 24.0, 10.0, 3.0]]
        fg = _FakeGround(lambda e, s: (np.full_like(e, 10.0), np.ones_like(e, int)), extent=(0.0, 0.0, 32.0, 32.0))

        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            cache = stage / "cache"
            cache.mkdir()
            np.save(stage / "keepout.npy", np.array([[24.0, 24.0]]))
            (stage / "Manifest").mkdir()
            (stage / "Placements").mkdir()

            def fake_gardens(site):
                site.add("SM_Garden_Cabbage", 14.0, 8.0, 10.0, 0.0, 1.0, owner="L_D5", cull=12000, solid=False)
                site.beds = [(14.0, 8.0, 0.0)]

            def fake_ground_cover(site):
                # One grass inside the worked bed (must be cleared by main!), one clean grass outside.
                site.add("SM_Grass_Mid_A", 14.0, 8.0, 9.97, 0.0, 1.0, cull=5000, solid=False)
                site.add("SM_Grass_Mid_A", 20.0, 20.0, 9.97, 0.0, 1.0, cull=5000, solid=False)

            buf = io.StringIO()
            patches = [
                mock.patch.object(placement, "E0", 0.0),
                mock.patch.object(placement, "S0", 0.0),
                mock.patch.object(placement, "E1", 32.0),
                mock.patch.object(placement, "S1", 32.0),
                mock.patch.object(placement, "C", 2.0),
                mock.patch.object(placement, "STAGE", stage),
                mock.patch.object(placement, "CACHE", cache),
                mock.patch.object(placement, "load_city", return_value=city),
                mock.patch.object(placement, "ground", fg),
                mock.patch.object(placement, "load", side_effect=_synthetic_mesh_for),
                mock.patch.object(placement, "gardens", side_effect=fake_gardens),
                mock.patch.object(placement, "ground_cover", side_effect=fake_ground_cover),
                mock.patch.object(placement, "feature_trees", return_value=0),
                mock.patch.object(placement, "forest", return_value=None),
                mock.patch.object(placement, "rocks", return_value=None),
                mock.patch.object(placement, "shore", return_value=None),
                mock.patch.object(placement, "walls", return_value=None),
                mock.patch.object(placement, "edge_growth", return_value=None),
                mock.patch.object(placement, "rill", return_value=None),
                mock.patch.object(placement, "ledges", return_value=None),
                mock.patch.object(placement, "pots", return_value=None),
                mock.patch.object(window, "estuary", return_value={0}),
                mock.patch.object(repair, "repair", side_effect=lambda rs: rs),
                contextlib.redirect_stdout(buf),
            ]
            with contextlib.ExitStack() as stack:
                for p in patches:
                    stack.enter_context(p)
                placement.main()

            self.assertEqual(fg.saved, 1)
            written = json.loads((stage / "Placements/nature.json").read_text(encoding="utf-8"))
            self.assertEqual(written["schemaVersion"], 1)
            self.assertEqual(written["table"], "nature")
            # Wild grass inside the worked bed at (14, 8) was stripped; clean grass at (20, 20) survived.
            grass_pts = [
                (round(r["at"][0] / 100 + CENTRE[0], 1), round(r["at"][1] / 100 + CENTRE[1], 1))
                for r in written["rows"]
                if r["mesh"] == "SM_Grass_Mid_A"
            ]
            self.assertNotIn((14.0, 8.0), grass_pts)
            self.assertIn((20.0, 20.0), grass_pts)
            self.assertIn("cleared from rill and well:", buf.getvalue())
            self.assertIn("cleared from the paired court windows: 1", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
