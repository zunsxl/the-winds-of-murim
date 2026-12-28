"""Self-contained offline coverage tests for tools/shuangjin/nature pure modules.

Covers atlas.py, memo.py, paving.py, planting.py, and repair.py using only
synthetic fixtures inside tempfile.TemporaryDirectory(). Zero LFS reads and
zero writes into the repository checkout.
"""
from __future__ import annotations

import contextlib
import copy
import io
import json
import math
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.shuangjin.common import cache_data  # noqa: E402
from tools.shuangjin.common.frame import CENTRE, ue  # noqa: E402
from tools.shuangjin.common.meshkit import Mesh  # noqa: E402
from tools.shuangjin.nature import atlas, memo, paving, planting, repair  # noqa: E402


def _fbx_node(name: bytes, props: bytes = b"", children: list[bytes] | None = None, offset: int = 0) -> bytes:
    """Build one binary FBX 7400 node starting at byte `offset`."""
    header_len = 13 + len(name)
    prop_start = offset + header_len
    body_start = prop_start + len(props)
    child_bytes = bytearray()
    if children:
        cur = body_start
        for child_fn in children:
            chunk = child_fn(cur)
            child_bytes.extend(chunk)
            cur += len(chunk)
        child_bytes.extend(b"\x00" * 13)
    stop = body_start + len(child_bytes)
    num_props = 1 if props else 0
    return struct.pack("<IIIB", stop, num_props, len(props), len(name)) + name + props + bytes(child_bytes)


def _fbx_array(type_code: bytes, values: np.ndarray, *, compressed: bool = False) -> bytes:
    raw = values.tobytes()
    payload = zlib.compress(raw) if compressed else raw
    return type_code + struct.pack("<III", values.size, int(compressed), len(payload)) + payload


def _write_fbx(
    path: Path,
    verts: np.ndarray,
    faces: list[list[int]],
    mats: list[int] | None = None,
    *,
    compressed: bool = False,
) -> Path:
    """Write a minimal binary FBX 7400 mesh with an ignored UCX collider and one render Geometry."""
    v_arr = np.asarray(verts, dtype="<f8").reshape(-1)
    idx_list: list[int] = []
    for face in faces:
        idx_list.extend(face[:-1])
        idx_list.append(~face[-1])
    i_arr = np.asarray(idx_list, dtype="<i4")
    mat_arr = np.asarray(mats if mats is not None else [0], dtype="<i4")

    v_prop = _fbx_array(b"d", v_arr, compressed=compressed)
    i_prop = _fbx_array(b"i", i_arr, compressed=compressed)
    m_prop = _fbx_array(b"i", mat_arr, compressed=compressed)

    def make_geom_children() -> list:
        kids = [
            lambda off: _fbx_node(b"Vertices", v_prop, None, off),
            lambda off: _fbx_node(b"PolygonVertexIndex", i_prop, None, off),
            lambda off: _fbx_node(
                b"LayerElementMaterial",
                b"",
                [lambda c_off: _fbx_node(b"Materials", m_prop, None, c_off)],
                off,
            ),
        ]
        return kids

    ucx_prop = b"S" + struct.pack("<I", 12) + b"UCX_Collider"
    geo_prop = b"S" + struct.pack("<I", 10) + b"RenderMesh"
    objects = _fbx_node(
        b"Objects",
        b"",
        [
            lambda off: _fbx_node(b"Geometry", ucx_prop, None, off),
            lambda off: _fbx_node(b"Geometry", geo_prop, make_geom_children(), off),
        ],
        offset=27,
    )
    header = b"Kaydara FBX Binary  \x00\x1a\x00" + struct.pack("<I", 7400)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + objects + b"\x00" * 13)
    return path


def _quad_mesh(e0: float, e1: float, s0: float, s1: float, z: float) -> tuple[np.ndarray, list[list[int]]]:
    """Build a counter-clockwise upward quad in Blender coordinates for plan bounds (e0..e1, s0..s1) at height z."""
    x0, x1 = e0 - CENTRE[0], e1 - CENTRE[0]
    y0, y1 = CENTRE[1] - s1, CENTRE[1] - s0
    verts = np.array([[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]], float)
    return verts, [[0, 1, 2, 3]]


def _make_rock_mesh(name: str, *, closed: bool) -> Mesh:
    """Create a small synthetic Mesh: closed cube or open-bottom bowl."""
    m = Mesh(name)
    if closed:
        m.box((0.0, 0.0, 0.0), (1.0, 1.0, 1.0), "Rock_Cliff")
        return m
    verts = np.array(
        [
            [-0.6, -0.6, -0.2],
            [0.6, -0.6, -0.2],
            [0.6, 0.6, -0.2],
            [-0.6, 0.6, -0.2],
            [0.0, 0.0, 0.7],
        ],
        float,
    )
    faces = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]
    m.add(verts, faces, "Rock_Cliff")
    return m


def _flat_soil(height: float = 10.0, zone: int = repair.OPEN, doors: list | None = None):
    def surface(e, s):
        e_arr = np.asarray(e, float)
        return np.full(e_arr.shape, height, float), np.full(e_arr.shape, zone, int)

    door_list = doors or []
    return SimpleNamespace(
        surface=surface,
        _near=lambda slot, e, s: list(range(len(door_list))) if slot == 1 else [],
        doors=door_list,
    )


class TestAtlas(unittest.TestCase):
    def test_cell_strip_and_atlas_invariants(self) -> None:
        u0, v0, u1, v1 = atlas.cell(0, 0)
        self.assertAlmostEqual(u0, atlas.INSET)
        self.assertAlmostEqual(u1, 0.25 - atlas.INSET)
        self.assertAlmostEqual(v0, 0.75 + atlas.INSET)
        self.assertAlmostEqual(v1, 1.0 - atlas.INSET)

        hu0, hv0, hu1, hv1 = atlas.cell(0, 1, w=1, h=3, hang=True)
        self.assertEqual((hu0, hu1), (0.25 + atlas.INSET, 0.5 - atlas.INSET))
        self.assertGreater(hv0, hv1)
        self.assertAlmostEqual(hv0 - hv1, 0.75 - 2 * atlas.INSET)

        blades = [atlas.strip(3, 0, k) for k in range(4)]
        for idx, (bu0, bv0, bu1, bv1) in enumerate(blades):
            self.assertLess(bu0, bu1)
            self.assertLess(bv0, bv1)
            if idx:
                self.assertGreater(bu0, blades[idx - 1][2])

        upright = (atlas.BROAD, atlas.PERSIMMON, atlas.MAPLE, atlas.PINE, atlas.BAMBOO, atlas.GRASS, atlas.REED)
        for sheet in upright:
            for cells in sheet.values():
                self.assertTrue(cells)
                for c_u0, c_v0, c_u1, c_v1 in cells:
                    self.assertTrue(0.0 <= c_u0 < c_u1 <= 1.0)
                    self.assertTrue(0.0 <= c_v0 < c_v1 <= 1.0)

        for cells in atlas.WILLOW.values():
            for c_u0, c_v0, c_u1, c_v1 in cells:
                self.assertLess(c_u0, c_u1)
                self.assertGreater(c_v0, c_v1)

        self.assertEqual(len(atlas.PERSIMMON["small"]), 3)
        self.assertEqual(len(atlas.MAPLE["small"]), 4)
        self.assertEqual(len(atlas.PINE["full"]), 12)
        self.assertEqual(len(atlas.GRASS["blade"]), 4)
        self.assertEqual(len(atlas.REED["plume"]), 2)


class TestPlanting(unittest.TestCase):
    def test_tables_and_moon_view_geometry(self) -> None:
        self.assertEqual(len(planting.LEDGES), 10)
        self.assertEqual(len(planting.FOOTINGS), 7)
        self.assertEqual(len(planting.MOVED), 7)
        self.assertEqual(len(planting.RESEATED), 11)
        self.assertTrue(all(a[0] < b[0] and a[1] > b[1] for a, b in zip(planting.LEDGES, planting.LEDGES[1:])))
        self.assertTrue(all(s0 < s1 and h > 0 for _, s0, s1, h in planting.FOOTINGS))

        eye = np.array(planting.MOON_VIEW["eye"][:2])
        gate = np.array(planting.MOON_VIEW["gate"])
        vec = gate - eye
        reach = float(np.hypot(*vec))
        axis = vec / reach
        perp = np.array([-axis[1], axis[0]])

        # Points: inside view, before gate, beyond clear distance, laterally outside, below sightline, widened into view.
        pts = np.array(
            [
                eye + axis * 40.0,
                eye + axis * (reach - 1.0),
                eye + axis * 95.0,
                eye + axis * 40.0 + perp * 6.0,
                eye + axis * 40.0,
                eye + axis * 40.0 + perp * (planting.MOON_VIEW["radius"] * 40.0 / reach + 0.4),
            ]
        )
        tops = np.array([15.0, 15.0, 15.0, 15.0, 5.0, 15.0])
        wides = np.array([0.2, 0.2, 0.2, 0.2, 0.2, 0.6])
        got = planting.in_moon_view(pts[:, 0], pts[:, 1], tops, wides)
        self.assertEqual(got.tolist(), [True, False, False, False, False, True])
        self.assertTrue(bool(planting.in_moon_view(pts[0, 0], pts[0, 1], 15.0, 0.2)))


class TestMemo(unittest.TestCase):
    def test_cache_queries_batching_persistence_and_invalidation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "ArtSource"
            stage = root / "Staging"
            survey_dir = root / "tools/shuangjin/survey"
            saved_dir = root / "Saved/nature"
            for folder in (source, stage / "Survey", survey_dir, saved_dir):
                folder.mkdir(parents=True)
            (source / "city.json").write_text('{"lots":[]}', encoding="utf-8")
            (stage / "Survey/ground_base.npz").write_bytes(b"npz-v1")
            (survey_dir / "ground.py").write_text("# v1\n", encoding="utf-8")

            calls: list[int] = []

            def fake_surface(e, s):
                e_arr, s_arr = np.asarray(e, float), np.asarray(s, float)
                calls.append(e_arr.size)
                return e_arr * 0.1 + s_arr * 0.01, np.where(e_arr > 50, 2, 1)

            fake_survey = SimpleNamespace(EXTENT=(0, 0, 500, 500), load=lambda: SimpleNamespace(surface=fake_surface), soil=lambda e, s: (0, 0))
            with (
                mock.patch.object(memo, "ROOT", root),
                mock.patch.object(memo, "SOURCE", source),
                mock.patch.object(memo, "STAGE", stage),
                mock.patch.object(memo, "survey", fake_survey),
            ):
                m = memo.Memo()
                self.assertEqual(m.known, {})

                # Small query with duplicate point caches only unique entries.
                h, z = m.surface(np.array([10.0, 10.0, 60.0]), np.array([20.0, 20.0, 30.0]))
                self.assertEqual(calls, [2])
                np.testing.assert_allclose(h, [1.2, 1.2, 6.3])
                self.assertEqual(z.tolist(), [1, 1, 2])

                # Repeat query hits cache without calling survey again.
                self.assertAlmostEqual(m.height(10.0, 20.0), 1.2)
                self.assertIsInstance(m.height(10.0, 20.0), float)
                np.testing.assert_allclose(m.height(np.array([10.0, 60.0]), np.array([20.0, 30.0])), [1.2, 6.3])
                self.assertEqual(m.zone(np.array([10.0, 60.0]), np.array([20.0, 30.0])).tolist(), [1, 2])
                self.assertEqual(calls, [2])

                # Large query (> 64 points) bypasses memo cache.
                big_e = np.arange(70, dtype=float)
                big_h, _ = m.surface(big_e, np.zeros(70))
                self.assertEqual(calls, [2, 70])
                self.assertEqual(len(m.known), 2)
                self.assertEqual(big_h.shape, (70,))

                # Save writes current file, deletes stale caches, and survives re-saving.
                stale = saved_dir / "ground_00000000.sjc"
                stale.write_bytes(b"old")
                m.save()
                self.assertFalse(stale.exists())
                self.assertTrue(m.path.is_file())
                m.save()

                # Reloading with unchanged inputs restores cache; changing input alters CRC path.
                m2 = memo.Memo()
                self.assertEqual(m2.path, m.path)
                self.assertAlmostEqual(m2.height(10.0, 20.0), 1.2)
                self.assertEqual(calls, [2, 70])

                (source / "city.json").write_text('{"lots":[1]}', encoding="utf-8")
                m3 = memo.Memo()
                self.assertNotEqual(m3.path, m.path)
                self.assertEqual(m3.known, {})


class TestPaving(unittest.TestCase):
    def tearDown(self) -> None:
        paving.stones.cache_clear()

    def test_stone_tops_parsing_filtering_and_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            bad_magic = folder / "bad_magic.fbx"
            bad_magic.write_bytes(b"not an fbx file at all!!")
            with self.assertRaisesRegex(ValueError, "Unexpected meshkit export format"):
                list(paving.stone_tops(bad_magic, ["Stone_Paver"], (0, 0, 10, 10)))

            bad_ver = folder / "bad_ver.fbx"
            bad_ver.write_bytes(b"Kaydara FBX Binary  \x00\x1a\x00" + struct.pack("<I", 7300))
            with self.assertRaisesRegex(ValueError, "Unexpected meshkit export format"):
                list(paving.stone_tops(bad_ver, ["Stone_Paver"], (0, 0, 10, 10)))

            # Build mesh with 4 faces: stone in box, gravel in box, vertical side wall, stone outside box.
            v_stone, _ = _quad_mesh(10.0, 11.0, 10.0, 11.0, 5.0)
            v_gravel, _ = _quad_mesh(11.0, 12.0, 10.0, 11.0, 5.0)
            v_side = np.array(
                [
                    [10.0 - CENTRE[0], CENTRE[1] - 10.0, 4.0],
                    [11.0 - CENTRE[0], CENTRE[1] - 10.0, 4.0],
                    [11.0 - CENTRE[0], CENTRE[1] - 10.0, 5.0],
                    [10.0 - CENTRE[0], CENTRE[1] - 10.0, 5.0],
                ]
            )
            v_far, _ = _quad_mesh(40.0, 41.0, 40.0, 41.0, 5.0)
            verts = np.vstack([v_stone, v_gravel, v_side, v_far])
            faces = [[0, 1, 2, 3], [4, 5, 6, 7], [8, 9, 10, 11], [12, 13, 14, 15]]

            fbx_multi = _write_fbx(folder / "multi.fbx", verts, faces, [0, 1, 0, 0], compressed=True)
            polys = list(paving.stone_tops(fbx_multi, ["Stone_Paver", "Gravel"], (9.0, 9.0, 13.0, 13.0)))
            self.assertEqual(len(polys), 1)
            np.testing.assert_allclose(polys[0].min(0), [10.0, 10.0])
            np.testing.assert_allclose(polys[0].max(0), [11.0, 11.0])

            # Single-material array repeats across all faces; mismatched length raises ValueError.
            fbx_single = _write_fbx(folder / "single.fbx", np.vstack([v_stone, v_gravel]), [[0, 1, 2, 3], [4, 5, 6, 7]], [0])
            self.assertEqual(len(list(paving.stone_tops(fbx_single, ["Stone_Paver"], (9.0, 9.0, 13.0, 13.0)))), 2)

            fbx_bad_mat = _write_fbx(folder / "bad_mat.fbx", verts, faces, [0, 0])
            with self.assertRaisesRegex(ValueError, "expected one material per face"):
                list(paving.stone_tops(fbx_bad_mat, ["Stone_Paver"], (9.0, 9.0, 13.0, 13.0)))

    def test_stones_raster_on_stone_and_seat(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            # Two stone slabs separated by a 5 cm joint along S in [11.00, 11.05].
            v1, _ = _quad_mesh(10.0, 12.0, 10.0, 11.0, 5.0)
            v2, _ = _quad_mesh(10.0, 12.0, 11.05, 12.0, 5.0)
            verts = np.vstack([v1, v2])
            _write_fbx(stage / "Meshes/tile.fbx", verts, [[0, 1, 2, 3], [4, 5, 6, 7]], [0, 0])
            manifest = {
                "meshes": [
                    {"name": "Far", "file": "Meshes/missing.fbx", "slots": ["Stone_Paver"], "min": [200, 200, 0], "max": [210, 210, 1]},
                    {
                        "name": "Tile_0_0",
                        "file": "Meshes/tile.fbx",
                        "slots": ["Stone_Paver"],
                        "min": [10 - CENTRE[0], CENTRE[1] - 12, 4.9],
                        "max": [12 - CENTRE[0], CENTRE[1] - 10, 5.1],
                    },
                ]
            }
            (stage / "Manifest").mkdir(parents=True)
            (stage / "Manifest/Streets.json").write_text(json.dumps(manifest), encoding="utf-8")

            paving.stones.cache_clear()
            with mock.patch.object(paving, "STAGE", stage):
                self.assertIsNone(paving.stones(3, 3))
                raster = paving.stones(0, 0)
                self.assertIsNotNone(raster)
                self.assertEqual(raster.shape, (5200, 5200))

                # Empty input, single-chunk fast path, and multi-chunk path.
                self.assertEqual(paving.on_stone([], []).size, 0)
                single = paving.on_stone([11.0, 11.0, 11.0], [10.5, 11.025, 11.5])
                self.assertEqual(single.tolist(), [True, False, True])
                multi = paving.on_stone([11.0, 11.0, 180.0], [10.5, 11.025, 180.0])
                self.assertEqual(multi.tolist(), [True, False, False])

                # Strip & rooted check for scalar and list scales.
                se, ss = paving.strip(11.0, 11.025, 0.0, 0.4, (-0.01, 0.0, 0.01))
                self.assertEqual(se.shape[0], 3)
                self.assertAlmostEqual(float(se.mean()), 11.0, places=5)
                self.assertGreater(paving.rooted({"mesh": "SM_Joint_Weed_C", "yaw": 0.0, "scale": [1.0, 0.8, 1.0]}, (11.0, 11.025)), 0.95)
                self.assertLess(paving.rooted({"mesh": "SM_Joint_Weed_C", "yaw": 0.0, "scale": 1.0}, (11.0, 10.5)), 0.05)

                # Seat shifts a weed off the stone face into the 5 cm joint.
                seated = paving.seat("SM_Joint_Weed_C", 11.0, 10.95, 0.0, 1.0, (0.0, 1.0), reach=0.12)
                self.assertIsNotNone(seated)
                rx, ry, ryaw, rk, rwide = seated
                self.assertAlmostEqual(ry, 11.025, delta=0.015)
                self.assertGreater(paving.rooted({"mesh": "SM_Joint_Weed_C", "yaw": ryaw, "scale": [rk, rwide, rk]}, (rx, ry)), 0.95)

    def test_seat_narrow_joint_fallback_and_impossible_width(self) -> None:
        # 1.6 cm wide joint at s in [10.00, 10.016]: full width (2.6 cm) hits stone, narrowed (wide=0.6) fits at s=10.008.
        narrow = lambda e, s: (np.asarray(s) < 10.0) | (np.asarray(s) > 10.016)
        with mock.patch.object(paving, "on_stone", side_effect=narrow):
            got = paving.seat("SM_Joint_Weed_C", 5.0, 10.002, 0.0, 1.0, (0.0, 1.0), reach=0.05)
            self.assertIsNotNone(got)
            self.assertAlmostEqual(got[1], 10.008, places=4)
            self.assertAlmostEqual(got[4], 0.6, places=4)

        # Spine clear at s=10.008 (width 2 mm), but even wide=0.3 (7.8 mm) hits stone on both sides -> returns None.
        hairline = lambda e, s: np.abs(np.asarray(s) - 10.008) > 0.001
        with mock.patch.object(paving, "on_stone", side_effect=hairline):
            self.assertIsNone(paving.seat("SM_Joint_Weed_C", 5.0, 10.002, 0.0, 1.0, (0.0, 1.0), reach=0.05))


class TestRepairRulesA(unittest.TestCase):
    def tearDown(self) -> None:
        repair.masonry.cache_clear()
        repair.crags.cache_clear()
        repair._surface.cache_clear()
        repair.rock_points.cache_clear()
        repair.body.cache_clear()
        repair.underside.cache_clear()
        repair._silhouettes.cache_clear()

    def test_helpers_and_reseat_branches(self) -> None:
        self.assertEqual(repair.size({"mesh": "X"}), [1, 1, 1])
        self.assertEqual(repair.size({"mesh": "X", "scale": 0.5}), [0.5, 0.5, 0.5])
        self.assertEqual(repair.size({"mesh": "X", "scale": [1.0, 0.5, 0.8]}), [1.0, 0.5, 0.8])
        self.assertEqual(repair.sink("SM_Shrub_A"), 0.06)
        self.assertIsNone(repair.sink("SM_Boulder_A"))

        city = {"banks": [{"kind": "cliff", "line": [[300.0, 300.0, 5.0], [310.0, 300.0, 5.0]]}]}

        def surf(e, s):
            e_arr = np.asarray(e, float)
            return np.full(e_arr.shape, 10.0), np.where(e_arr < 80.0, repair.OPEN, repair.STREET)

        rows = [
            {"mesh": "SM_Grass_Mid_A", "at": list(ue(50.0, 50.0, 10.25)), "yaw": 0.0},   # moved -> 9.97
            {"mesh": "SM_Garden_Mixed", "at": list(ue(52.0, 50.0, 10.06)), "yaw": 0.0},  # within 0.10 slack
            {"mesh": "SM_Garden_Cabbage", "at": list(ue(54.0, 50.0, 10.20)), "yaw": 0.0},  # moved -> 10.00
            {"mesh": "SM_Fern_A", "at": list(ue(55.0, 50.0, 12.5)), "yaw": 0.0},         # off >= 1.5 -> stays
            {"mesh": "SM_Fern_A", "at": list(ue(90.0, 50.0, 10.25)), "yaw": 0.0},        # on STREET -> stays
            {"mesh": "SM_Fern_A", "at": list(ue(305.0, 302.0, 10.25)), "yaw": 0.0},      # near cliff -> stays
            {"mesh": "SM_Fern_A", "at": list(ue(900.0, 900.0, 10.25)), "yaw": 0.0},      # out of extent -> stays
            {"mesh": "SM_Litter_Drift_A", "at": list(ue(50.0, 50.0, 10.5)), "yaw": 0.0},
            {"mesh": "SM_Boulder_A", "at": list(ue(50.0, 50.0, 10.5)), "yaw": 0.0},
            {"mesh": "SM_Fern_A", "at": [0, 0, 500], "yaw": 0.0},
        ]
        before = copy.deepcopy(rows)
        with mock.patch.multiple(repair.ground, load=lambda: SimpleNamespace(surface=surf), EXTENT=(0, 0, 500, 500)):
            moved = repair.reseat(rows, city)
        self.assertEqual(moved, 2)
        self.assertAlmostEqual(rows[0]["at"][2], 997.0)
        self.assertAlmostEqual(rows[2]["at"][2], 1000.0)
        self.assertEqual(rows[1], before[1])
        self.assertEqual(rows[3:], before[3:])

    def test_ivy_with_and_without_cache_and_missing_export(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp) / "stage"
            cache = Path(tmp) / "cache"
            (stage / "Manifest").mkdir(parents=True)
            cache.mkdir(parents=True)
            plants = {
                "meshes": [
                    {"name": "SM_Ivy_01", "at": [1.5, -2.0, 3.0]},
                    {"name": "SM_Ivy_02", "at": [4.0, 5.0, 1.0]},
                    {"name": "SM_Grass_Mid_A", "at": [0, 0, 0]},
                ]
            }
            (stage / "Manifest/Plants.json").write_text(json.dumps(plants), encoding="utf-8")
            rows = [
                {"mesh": "SM_Fern_A", "at": [10.0, 20.0, 30.0], "yaw": 0.0},
                {"mesh": "SM_Ivy_Old", "at": [0.0, 0.0, 0.0], "yaw": 0.0},
            ]
            with mock.patch.object(repair, "STAGE", stage), mock.patch("tools.shuangjin.nature.geo.CACHE", cache):
                # No cache files -> all manifest ivies placed, old one retired.
                out, counts = repair.ivy(rows)
                self.assertEqual(counts, (2, 1))
                self.assertEqual([r["mesh"] for r in out], ["SM_Fern_A", "SM_Ivy_01", "SM_Ivy_02"])
                self.assertEqual(out[1]["at"], [150.0, 200.0, 300.0])

                # With cache subset -> only cached ivies placed.
                (cache / "SM_Ivy_01.sjc").touch()
                out2, counts2 = repair.ivy(out)
                self.assertEqual(counts2, (1, 1))
                self.assertEqual([r["mesh"] for r in out2], ["SM_Fern_A", "SM_Ivy_01"])

                # Cache entry missing from manifest -> RuntimeError.
                (cache / "SM_Ivy_99.sjc").touch()
                with self.assertRaisesRegex(RuntimeError, "Export the creepers"):
                    repair.ivy(out2)

    def test_masonry_and_in_walls(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            v_wall, f_wall = _quad_mesh(100.0, 104.0, 100.0, 102.0, 12.0)
            _write_fbx(stage / "Meshes/wall.fbx", v_wall, f_wall, [0])
            (stage / "Manifest").mkdir(parents=True)
            (stage / "Manifest/Walls.json").write_text(
                json.dumps({"meshes": [{"name": "SM_Wall_01", "file": "Meshes/wall.fbx"}]}),
                encoding="utf-8",
            )
            repair.masonry.cache_clear()
            with mock.patch.object(repair, "STAGE", stage):
                hits = repair.in_walls(
                    np.array([102.0, 102.0, 102.0, 120.0]),
                    np.array([101.0, 101.0, 101.0, 101.0]),
                    np.array([11.0, 11.98, 8.0, 11.0]),
                )
            self.assertEqual(hits.tolist(), [True, False, False, False])

    def test_blocked_steps_overlap_and_clear(self) -> None:
        doors = [(np.array([60.0, 60.0]), np.array([62.0, 60.0]))]
        slope_soil = SimpleNamespace(
            surface=lambda e, s: (
                np.where(np.asarray(e) > 130.0, 10.0 + 0.5 * (np.asarray(e) - 130.0), 10.0),
                np.full(np.shape(e), repair.OPEN, int),
            ),
            _near=lambda slot, e, s: [0] if slot == 1 else [],
            doors=doors,
        )
        no_walls = lambda e, s, h: np.zeros(len(e), bool)
        no_props = lambda e, s, h, pad: np.zeros(len(e), bool)

        with (
            mock.patch.multiple(repair.ground, load=lambda: slope_soil, EXTENT=(0, 0, 500, 500)),
            mock.patch("tools.shuangjin.nature.placement.spread", return_value=0.4),
            mock.patch("tools.shuangjin.nature.placement.in_props", side_effect=no_props),
        ):
            # Doorway blocks grass; uneven ground blocks garden bed; shrub footprint works.
            check_rows = [
                {"mesh": "SM_Grass_Mid_A", "at": list(ue(61.0, 60.5, 10.0)), "yaw": 0.0},
                {"mesh": "SM_Garden_Mixed", "at": list(ue(132.0, 100.0, 10.0)), "yaw": 0.0},
                {"mesh": "SM_Shrub_A", "at": list(ue(80.0, 80.0, 10.0)), "yaw": 0.0, "scale": 1.0},
            ]
            bad, level = repair.blocked(check_rows, [(61.0, 60.5), (132.0, 100.0), (80.0, 80.0)], walls=no_walls)
            self.assertEqual(bad.tolist(), [True, True, False])
            self.assertAlmostEqual(float(level[2]), 10.0)

            # _overlap fast-reject, overlapping, and separated cases.
            bed_a = {"mesh": "SM_Garden_Cabbage", "at": list(ue(100.0, 100.0, 10.0)), "yaw": 0.0}
            self.assertFalse(repair._overlap(bed_a, (100.0, 100.0), bed_a, (110.0, 100.0)))
            self.assertTrue(repair._overlap(bed_a, (100.0, 100.0), bed_a, (101.0, 100.2)))
            self.assertFalse(repair._overlap(bed_a, (100.0, 100.0), bed_a, (100.0, 101.5)))

            # steps for pot, shrub, grass, and garden.
            pot = {"mesh": "SM_Pot_A", "at": list(ue(90.0, 90.0, 10.0)), "yaw": 0.0}
            self.assertEqual(len(repair.steps(pot)), 8)
            self.assertTrue(all(abs(dy) < 1e-9 for _, dy in repair.steps(pot)))

            # clear: bed collides on its west end so sliding east (+0.4) clears the crate but overlaps bed_block -> skips to another offset;
            # pot shifts sideways; trapped grass removed; out-of-extent row untouched.
            city = {"banks": [{"kind": "cliff", "line": [[400.0, 400.0, 5.0], [410.0, 400.0, 5.0]]}]}
            crate = lambda e, s, h, pad: (pad >= 0) & (
                ((e > 98.4) & (e < 98.6) & (s > 99.7) & (s < 100.3))
                | ((e > 89.8) & (e < 90.2) & (s > 89.8) & (s < 90.2))
                | ((e > 15.0) & (e < 25.0) & (s > 15.0) & (s < 25.0))
            )
            bed_main = {"mesh": "SM_Garden_Cabbage", "at": list(ue(100.0, 100.0, 10.0)), "yaw": 0.0}
            bed_block = {"mesh": "SM_Garden_Cabbage", "at": list(ue(103.3, 100.0, 10.0)), "yaw": 0.0}
            trapped = {"mesh": "SM_Grass_Mid_A", "at": list(ue(20.0, 20.0, 10.0)), "yaw": 0.0}
            outside = {"mesh": "SM_Grass_Mid_A", "at": list(ue(600.0, 600.0, 10.0)), "yaw": 0.0}
            out, counts = repair.clear([bed_main, bed_block, pot, trapped, outside], city, no_walls, crate)
            self.assertEqual(counts, (2, 1))
            self.assertEqual(len(out), 4)
            self.assertFalse(repair._overlap(out[0], repair.plan(out[0])[:2], out[1], repair.plan(out[1])[:2]))

            # clear with zero garden beds exercises the `if own:` False branch.
            _, counts_no_bed = repair.clear([dict(trapped)], city, no_walls, crate)
            self.assertEqual(counts_no_bed, (0, 1))


class TestRepairRulesB(unittest.TestCase):
    def tearDown(self) -> None:
        repair.masonry.cache_clear()
        repair.crags.cache_clear()
        repair._surface.cache_clear()
        repair.rock_points.cache_clear()
        repair.body.cache_clear()
        repair.underside.cache_clear()
        repair._silhouettes.cache_clear()

    def test_edge_trodden_and_joints_single_and_parallel(self) -> None:
        city = {
            "streets": [
                {"kind": "deck", "width": 4.0, "points": [[0.0, 0.0, 5.0], [10.0, 0.0, 5.0]]},
                {"kind": "paved", "width": 4.0, "points": [[0.0, 20.0, 8.0], [0.0, 20.0, 8.0], [20.0, 20.0, 8.0]]},
            ],
            "courts": [{"e": 50.0, "s": 50.0, "w": 10.0, "d": 10.0}],
        }
        along_s, into_s, is_lane = repair.edge(10.0, 22.0, city)
        self.assertTrue(is_lane)
        np.testing.assert_allclose(along_s, (1.0, 0.0))
        np.testing.assert_allclose(into_s, (0.0, -1.0))

        along_c, into_c, is_lane_c = repair.edge(50.1, 55.0, city)
        self.assertFalse(is_lane_c)
        self.assertEqual((along_c, into_c), ((0, 1), (1, 0)))

        self.assertTrue(repair.trodden(10.0, 20.0, city))
        self.assertFalse(repair.trodden(10.0, 21.85, city))
        self.assertFalse(repair.trodden(5.0, 0.0, city))

        # Test joints: already rooted (kept), seated on retry (moved), no seat (removed), and workers > 1 pool path.
        w_ok = {"mesh": "SM_Joint_Weed_A", "at": list(ue(10.0, 21.9, 8.0)), "yaw": 0.0, "scale": 1.0}
        w_move = {"mesh": "SM_Joint_Weed_B", "at": list(ue(12.0, 21.9, 8.0)), "yaw": 0.0, "scale": 1.0}
        w_drop = {"mesh": "SM_Joint_Weed_C", "at": list(ue(14.0, 21.9, 8.0)), "yaw": 0.0, "scale": 1.0}
        w_fail = {"mesh": "SM_Joint_Weed_C", "at": list(ue(16.0, 21.9, 8.0)), "yaw": 0.0, "scale": 1.0}

        def fake_rooted(r, pt):
            if abs(pt[0] - 10.0) < 0.2:
                return 0.99
            if abs(pt[0] - 12.0) < 0.5 and isinstance(r.get("scale"), list) and r["scale"][1] < 0.7:
                return 0.96
            return 0.2

        def fake_seat(mesh, e, s, yaw, scale, into, reach):
            if abs(e - 14.0) < 0.5:
                return None
            return (e, s, yaw, scale, 1.0)

        class _InlinePool:
            def __init__(self, _workers: int) -> None:
                pass

            def __enter__(self):
                return self

            def __exit__(self, *args) -> bool:
                return False

            def map(self, fn, items):
                return [fn(item) for item in items]

        with (
            mock.patch.object(paving, "rooted", side_effect=fake_rooted),
            mock.patch.object(paving, "seat", side_effect=fake_seat),
            mock.patch.object(repair.ground, "height", return_value=8.0),
            mock.patch.object(repair, "ProcessPoolExecutor", _InlinePool),
        ):
            out, counts = repair.joints([dict(w_ok), dict(w_move), dict(w_drop), dict(w_fail)], city, workers=2)
            self.assertEqual(counts, (1, 2))
            self.assertEqual(len(out), 2)
            self.assertAlmostEqual(out[1]["at"][2], (8.0 - repair.GRIT) * 100.0)
            self.assertAlmostEqual(out[1]["scale"][1], 0.6)

            out_seq, counts_seq = repair.joints([dict(w_ok)], city, workers=1)
            self.assertEqual(counts_seq, (0, 0))
            self.assertEqual(len(out_seq), 1)

    def test_crags_below_rock_points_and_perch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            (stage / "Manifest").mkdir(parents=True)
            v_cliff, f_cliff = _quad_mesh(200.0, 210.0, 200.0, 210.0, 15.0)
            v_terr, f_terr = _quad_mesh(200.0, 210.0, 200.0, 210.0, 10.0)
            _write_fbx(stage / "Meshes/cliff.fbx", v_cliff, f_cliff, [0])
            _write_fbx(stage / "Meshes/terr.fbx", v_terr, f_terr, [0])
            _write_fbx(stage / "Meshes/wall.fbx", *_quad_mesh(150.0, 155.0, 150.0, 155.0, 12.0), [0])

            (stage / "Manifest/Rocks.json").write_text(
                json.dumps({"meshes": [{"name": "SM_CliffFace_01", "file": "Meshes/cliff.fbx", "inPlace": True, "min": [-25, 65, 14], "max": [-15, 75, 16]}]}),
                encoding="utf-8",
            )
            (stage / "Manifest/Terrain.json").write_text(
                json.dumps({"meshes": [{"name": "SM_Terrain_01", "file": "Meshes/terr.fbx", "min": [-25, 65, 9], "max": [-15, 75, 11]}]}),
                encoding="utf-8",
            )
            (stage / "Manifest/Walls.json").write_text(
                json.dumps({"meshes": [{"name": "SM_Wall_01", "file": "Meshes/wall.fbx"}]}),
                encoding="utf-8",
            )
            for fn in (repair.masonry, repair.crags, repair._surface, repair.rock_points):
                fn.cache_clear()

            with mock.patch.object(repair, "STAGE", stage):
                self.assertEqual(len(repair.crags()), 2)
                b = repair.below(np.array([[205.0, 205.0, 15.5], [205.0, 205.0, 10.2], [50.0, 50.0, 10.0]]))
                np.testing.assert_allclose(b[:2], [15.0, 10.0])
                self.assertEqual(b[2], -np.inf)

                tree = repair.rock_points()
                self.assertEqual(tree.data.shape, (4, 3))
                self.assertAlmostEqual(float(tree.data[:, 2].mean()), 15.0)

                city = {"banks": [{"kind": "cliff", "line": [[200.0, 200.0, 10.0], [210.0, 200.0, 10.0]]}]}
                self.assertEqual(repair.perch([], city), (0, 0))
                far = [{"mesh": "SM_Fern_A", "at": list(ue(50.0, 50.0, 10.0))}]
                self.assertEqual(repair.perch(far, city), (0, 0))

                # Loose fern 0.4 m above terrain lowers; fern closer to cliff corner moves to rock.
                rows = [
                    {"mesh": "SM_Fern_A", "at": list(ue(205.0, 205.0, 10.4))},
                    {"mesh": "SM_Fern_A", "at": list(ue(200.5, 200.5, 14.5))},
                ]
                down, to_rock = repair.perch(rows, city)
                self.assertEqual((down, to_rock), (1, 1))
                self.assertAlmostEqual(rows[0]["at"][2] / 100.0, 9.97, places=2)
                self.assertAlmostEqual(rows[1]["at"][2] / 100.0, 14.97, places=2)

    def test_body_underside_bed_and_stand_off(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            for name, closed in (("SM_Cliff_Open", False), ("SM_Boulder_Closed", True)):
                (cache / f"{name}.sjc").write_bytes(cache_data.dumps(_make_rock_mesh(name, closed=closed)))

            repair.body.cache_clear()
            repair.underside.cache_clear()
            with mock.patch("tools.shuangjin.nature.geo.CACHE", cache):
                v_open, is_rim = repair.underside("SM_Cliff_Open")
                v_closed, is_rim_closed = repair.underside("SM_Boulder_Closed")
                self.assertTrue(is_rim)
                self.assertFalse(is_rim_closed)
                self.assertEqual(v_open.shape[1], 3)
                self.assertGreater(len(v_closed), 0)

                soil = _flat_soil(10.0, repair.OPEN)
                with mock.patch.multiple(repair.ground, load=lambda: soil, height=lambda e, s: 10.0, EXTENT=(0, 0, 500, 500)):
                    # bed: open rim overhanging -> lowered; closed boulder floating -> lowered; sea hides deep rim;
                    # non-rock / origin / out-of-extent skipped.
                    rows = [
                        {"mesh": "SM_Cliff_Open", "at": list(ue(100.0, 100.0, 10.5)), "yaw": 0.0, "scale": 1.0},
                        {"mesh": "SM_Boulder_Closed", "at": list(ue(110.0, 100.0, 11.0)), "yaw": 0.0, "scale": 1.0},
                        {"mesh": "SM_Cliff_Open", "at": list(ue(120.0, 100.0, -0.5)), "yaw": 0.0, "scale": 1.0},
                        {"mesh": "SM_Fern_A", "at": list(ue(100.0, 100.0, 15.0)), "yaw": 0.0},
                        {"mesh": "SM_Boulder_Closed", "at": [0, 0, 2000], "yaw": 0.0},
                        {"mesh": "SM_Boulder_Closed", "at": list(ue(900.0, 900.0, 15.0)), "yaw": 0.0},
                    ]
                    lowered, most = repair.bed(rows)
                    self.assertEqual(lowered, 2)
                    self.assertGreater(most, 0.2)
                    # Sea level check: rim at -0.7 below ground=-2.0 and sea=-0.6 stays put.
                    sea_row = [{"mesh": "SM_Cliff_Open", "at": list(ue(120.0, 100.0, -0.5)), "yaw": 0.0}]
                    self.assertEqual(repair.bed(sea_row, height=lambda e, s: np.full(np.shape(e), -2.0))[0], 0)

                    # stand_off: empty, shore rock kept, inland rock moved out of wall (hits early break), boxed rock removed.
                    city = {"banks": [{"line": [[200.0, 200.0, 0.0], [210.0, 200.0, 0.0]]}]}
                    self.assertEqual(repair.stand_off([], city)[1], (0, 0))
                    wall = lambda e, s, h: (np.abs(np.asarray(e) - 100.0) < 0.6) | ((np.asarray(e) > 20.0) & (np.asarray(e) < 40.0))
                    shore = {"mesh": "SM_Boulder_Closed", "at": list(ue(205.0, 201.0, 10.5)), "yaw": 0.0}
                    inland = {"mesh": "SM_Boulder_Closed", "at": list(ue(100.0, 100.0, 10.5)), "yaw": 0.0}
                    trapped = {"mesh": "SM_Boulder_Closed", "at": list(ue(30.0, 100.0, 10.5)), "yaw": 0.0}
                    kept, (moved, gone) = repair.stand_off([shore, inland], city, walls=wall)
                    self.assertEqual((moved, gone), (1, 0))
                    self.assertEqual(len(kept), 2)
                    self.assertEqual(repair.plan(kept[0])[:2], (205.0, 201.0))
                    self.assertFalse(repair.crossed([kept[1]], [repair.plan(kept[1])], walls=wall)[0])
                    kept_t, counts_t = repair.stand_off([trapped], city, walls=wall)
                    self.assertEqual((len(kept_t), counts_t), (0, (0, 1)))

    def test_lay_tilt_vary_crowns_silhouettes_indoors_and_repair(self) -> None:
        # tilt on flat clears pitch/roll; sloped sets both.
        r_flat = {"yaw": 0.0, "pitch": 5.0, "roll": 3.0}
        repair.tilt(r_flat, (0.0, 0.0, 1.0))
        self.assertNotIn("pitch", r_flat)
        self.assertNotIn("roll", r_flat)
        r_slope = {"yaw": 0.0}
        repair.tilt(r_slope, (-0.2, 0.1, 1.0))
        self.assertGreater(r_slope["pitch"], 10.0)
        self.assertNotEqual(r_slope["roll"], 0.0)

        # lay with default footing.load(), non-finite point, steep drop, kerb shrink, and clean flat drift.
        def top_fn(pts):
            e, s = np.asarray(pts, float).T
            return np.where(e < 20.0, np.nan, np.where(e < 40.0, 10.0 + 2.0 * e, np.where(s < 50.0, 8.0, 8.09)))

        drifts = [
            {"mesh": "SM_Litter_A", "at": list(ue(10.0, 52.0, 8.0)), "yaw": 0.0},
            {"mesh": "SM_Litter_B", "at": list(ue(30.0, 52.0, 8.0)), "yaw": 0.0},
            {"mesh": "SM_Litter_Maple_A", "at": list(ue(60.0, 52.0, 8.5)), "yaw": 45.0},
            {"mesh": "SM_Litter_Drift_A", "at": list(ue(60.0, 50.75, 8.09)), "yaw": 90.0, "scale": 1.0},
        ]
        with mock.patch("tools.shuangjin.dressing.footing.load", return_value=SimpleNamespace(top=top_fn)):
            laid_rows, (laid, small, removed) = repair.lay(drifts)
        self.assertEqual((laid, small, removed), (2, 1, 2))
        self.assertAlmostEqual(laid_rows[0]["at"][2], 809.2)
        self.assertLess(laid_rows[1]["scale"][0], 0.8)
        self.assertEqual(repair.lay([], top=top_fn)[1], (0, 0, 0))

        # vary with 0 shrubs returns 0; twins turn apart.
        self.assertEqual(repair.vary([]), 0)
        shrubs = [
            {"mesh": "SM_Shrub_A", "at": list(ue(10.0, 10.0, 5.0)), "yaw": 0.0},
            {"mesh": "SM_Shrub_A", "at": list(ue(11.0, 10.0, 5.0)), "yaw": 5.0},
        ]
        self.assertEqual(repair.vary(shrubs), 1)
        self.assertGreater(abs((shrubs[1]["yaw"] + 180) % 360 - 180), 25.0)

        # crowns appends only missing SM_FarTree rows.
        existing = [{"mesh": "SM_FarTree_A", "at": [1000.0, 2000.0, 500.0], "yaw": 0.0}]
        candidates = [
            {"mesh": "SM_FarTree_A", "at": [1000.2, 1999.8, 500.0], "yaw": 10.0},
            {"mesh": "SM_FarTree_B", "at": [3000.0, 4000.0, 600.0], "yaw": 20.0},
        ]
        with mock.patch("tools.shuangjin.nature.placement.far_crowns", return_value=candidates):
            with_crowns, added = repair.crowns(existing)
        self.assertEqual(added, 1)
        self.assertEqual(len(with_crowns), 2)

        # silhouettes, rooms (ridge="d"), and indoors (skip, far, ok, turn, shrink scalar & list, drop).
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            (stage / "Manifest").mkdir(parents=True)
            _write_fbx(stage / "Meshes/tree.fbx", *_quad_mesh(CENTRE[0], CENTRE[0] + 1.0, CENTRE[1] - 1.0, CENTRE[1], 3.0), [0])
            (stage / "Manifest/Plants.json").write_text(
                json.dumps({"meshes": [{"name": "SM_Tree_A", "file": "Meshes/tree.fbx"}]}),
                encoding="utf-8",
            )
            repair._silhouettes.cache_clear()
            with mock.patch.object(repair, "STAGE", stage):
                shapes = repair.silhouettes_of({"SM_Tree_A"})
                self.assertEqual(shapes["SM_Tree_A"].shape, (4, 3))

        lot = {"e": 100.0, "s": 100.0, "w": 6.0, "d": 8.0, "yaw": 0.0, "floor": 0.0, "storeys": 2, "roof": {"ridge": "d", "pitch": 30}}
        self.assertTrue(bool(repair.rooms(lot, np.array([100.0]), np.array([100.0]), np.array([3.0]))[0]))
        ring = np.column_stack([2.0 * np.cos(np.linspace(0, 2 * math.pi, 36, endpoint=False)),
                                2.0 * np.sin(np.linspace(0, 2 * math.pi, 36, endpoint=False)),
                                np.full(36, 3.0)])
        in_rows = [
            {"mesh": "NotATree", "at": list(ue(100.0, 100.0, 0.0)), "yaw": 0.0},
            {"mesh": "Ring", "at": list(ue(200.0, 200.0, 0.0)), "yaw": 0.0},
            {"mesh": "Ring", "at": list(ue(106.0, 100.0, 0.0)), "yaw": 0.0},
            {"mesh": "Ring", "at": list(ue(104.5, 100.0, 0.0)), "yaw": 0.0, "scale": 1.0},
            {"mesh": "Ring", "at": list(ue(104.5, 100.0, 0.0)), "yaw": 0.0, "scale": [1.0, 1.0, 1.0]},
            {"mesh": "Ring", "at": list(ue(100.0, 100.0, 0.0)), "yaw": 0.0, "scale": 1.0},
        ]
        out_in, (changed, dropped) = repair.indoors(in_rows, {"lots": [lot]}, {"Ring": ring})
        self.assertEqual((changed, dropped), (2, 1))
        self.assertIsInstance(out_in[3]["scale"], float)
        self.assertIsInstance(out_in[4]["scale"], list)
        self.assertLess(out_in[3]["scale"], 1.0)

        # Full repair() pipeline orchestrates all passes and skips Espalier trees from silhouettes.
        seed_rows = [
            {"mesh": "SM_Tree_Willow_A", "at": [0, 0, 0], "yaw": 0.0},
            {"mesh": "SM_Tree_Espalier_A", "at": [0, 0, 0], "yaw": 0.0},
            {"mesh": "SM_Forest_Pine_A", "at": [0, 0, 0], "yaw": 0.0},
        ]
        seen_names: list[set[str]] = []

        def fake_sil(names):
            seen_names.append(set(names))
            return {}

        buf = io.StringIO()
        with (
            mock.patch.object(repair, "load_city", return_value={"lots": [], "banks": [], "streets": [], "courts": []}),
            mock.patch.object(repair, "ivy", side_effect=lambda r: (r, (0, 0))),
            mock.patch.object(repair, "reseat", return_value=0),
            mock.patch.object(repair, "stand_off", side_effect=lambda r, c: (r, (0, 0))),
            mock.patch.object(repair, "bed", return_value=(0, 0.0)),
            mock.patch.object(repair, "clear", side_effect=lambda r, c: (r, (0, 0))),
            mock.patch.object(repair, "joints", side_effect=lambda r, c: (r, (0, 0))),
            mock.patch.object(repair, "silhouettes", side_effect=fake_sil),
            mock.patch.object(repair, "indoors", side_effect=lambda r, c, s: (r, (0, 0))),
            mock.patch("tools.shuangjin.nature.banks.plant", side_effect=lambda r: (r, (0, 0))),
            mock.patch.object(repair, "perch", return_value=(0, 0)),
            mock.patch.object(repair, "vary", return_value=0),
            mock.patch.object(repair, "lay", side_effect=lambda r: (r, (0, 0, 0))),
            mock.patch.object(repair, "crowns", side_effect=lambda r: (r, 0)),
            contextlib.redirect_stdout(buf),
        ):
            final = repair.repair(list(seed_rows))
        self.assertEqual(final, seed_rows)
        self.assertEqual(seen_names, [{"SM_Tree_Willow_A", "SM_Forest_Pine_A"}])
        self.assertIn("far crowns added", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
