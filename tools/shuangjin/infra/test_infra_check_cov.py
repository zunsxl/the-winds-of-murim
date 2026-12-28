"""Offline, zero-LFS coverage and behavioral tests for tools/shuangjin/infra/check.py and views.py."""
from __future__ import annotations

import contextlib
import importlib
import io
import json
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.shuangjin.common import frame  # noqa: E402
from tools.shuangjin.common.meshkit import Mesh  # noqa: E402
from tools.shuangjin.infra import bridges, check, kit, shots, views  # noqa: E402
from tools.shuangjin.infra.streets import Rect, Strip  # noqa: E402


# ---------------------------------------------------------------------------
# Compact synthetic FBX 7400 & mesh cache helpers (zero repo LFS/binary reads)
# ---------------------------------------------------------------------------

def _fbx_node(name: bytes, props: bytes = b"", children: bytes = b"", offset: int = 0) -> bytes:
    body = props + children + (b"\x00" * 13 if children else b"")
    stop = offset + 13 + len(name) + len(body)
    num_props = 1 if props else 0
    return struct.pack("<IIIB", stop, num_props, len(props), len(name)) + name + body


def _fbx_array(code: bytes, arr: np.ndarray) -> bytes:
    raw = np.ascontiguousarray(arr).tobytes()
    comp = zlib.compress(raw)
    return code + struct.pack("<III", arr.size, 1, len(comp)) + comp


def _write_terrain_fbx(path: Path, verts_bl: np.ndarray, polys: list[list[int]]) -> None:
    """Write a minimal valid binary FBX 7400 file readable by dressing.footing.triangles()."""
    header = b"Kaydara FBX Binary  \x00\x1a\x00" + struct.pack("<I", 7400)
    idx = np.array([(~v if k == len(p) - 1 else v) for p in polys for k, v in enumerate(p)], dtype="<i4")
    v_prop = _fbx_array(b"d", np.asarray(verts_bl, dtype="<f8").ravel())
    i_prop = _fbx_array(b"i", idx)

    objects_off = len(header)
    geom_off = objects_off + 13 + len(b"Objects")
    geom_props = b"L\x00\x00\x00\x00\x00\x00\x00\x00S\x04\x00\x00\x00Mesh"
    v_off = geom_off + 13 + len(b"Geometry") + len(geom_props)
    v_node = _fbx_node(b"Vertices", v_prop, offset=v_off)
    i_node = _fbx_node(b"PolygonVertexIndex", i_prop, offset=v_off + len(v_node))
    geom_node = _fbx_node(b"Geometry", geom_props, v_node + i_node, offset=geom_off)
    objects_node = _fbx_node(b"Objects", b"", geom_node, offset=objects_off)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + objects_node + b"\x00" * 13)


def _bl_to_plan(pt: np.ndarray) -> list[float]:
    return [float(pt[0] + frame.CENTRE[0]), float(frame.CENTRE[1] - pt[1]), float(pt[2])]


def _synthetic_south_crossing() -> dict:
    """Valid South arch crossing with 2 flights up to +8 m crown and 2 down to +5.6 m."""
    ax = bridges.SOUTH
    spec = [
        (-16.0, 4.0, -10.0, 6.0, 12),
        (-9.0, 6.0, -4.0, 8.0, 12),
        (4.0, 8.0, 11.0, 6.8, 7),
        (12.0, 6.8, 19.0, 5.6, 7),
    ]
    flights = []
    for x0, z0, x1, z1, n in spec:
        flights.append({
            "from": _bl_to_plan(ax(x0, 0.0, z0)),
            "to": _bl_to_plan(ax(x1, 0.0, z1)),
            "risers": n,
            "rise": abs(z1 - z0) / n,
            "going": (x1 - x0) / (n - 1),
        })
    return {
        "id": "South",
        "deck": [_bl_to_plan(ax(-18.5, 0.0, 4.0)), _bl_to_plan(ax(23.5, 0.0, 5.6))],
        "flights": flights,
    }


def _save_mesh(cache_dir: Path, group: str, name: str, m: Mesh) -> None:
    with mock.patch.object(kit, "CACHE", cache_dir), contextlib.redirect_stdout(io.StringIO()):
        kit.save(name, group, m)


def _build_south_arch_body(valid: bool = True) -> Mesh:
    m = Mesh("SM_SouthArch_Body")
    ax = bridges.SOUTH
    r = bridges.R + 0.05
    angles = np.linspace(-0.96, 0.96, 61)
    y0, y1 = -2.6, 2.6
    verts, faces = [], []
    for i in range(len(angles) - 1):
        a0, a1 = float(angles[i]), float(angles[i + 1])
        x0, z0 = r * np.sin(a0), bridges.CZ + r * np.cos(a0)
        x1, z1 = r * np.sin(a1), bridges.CZ + r * np.cos(a1)
        if not valid and abs(x0) < 3.0:
            z0 -= 2.5
            z1 -= 2.5
        base = len(verts)
        verts.extend([ax(x0, y0, z0), ax(x0, y1, z0), ax(x1, y1, z1), ax(x1, y0, z1)])
        # (0, 1, 2, 3) yields inward-downward normal toward (0, 0, CZ); reversed flips it upward
        faces.append((base, base + 1, base + 2, base + 3) if valid else (base, base + 3, base + 2, base + 1))
    m.add(np.array(verts), faces, "Stone_Rubble")
    # Abutment faces near water level (0 < z < 1.2)
    span_x = 10.2 if valid else 8.5
    for sx in (-1.0, 1.0):
        m.box(ax(sx * (span_x + 0.5), 0.0, 0.6), (1.0, 4.0, 1.0), "Stone_Ashlar", ax.r)
    return m


def _build_south_arch_deck(treads: list[tuple[float, float, float]], clear_half: float = 2.55, low_z: float = 5.4) -> Mesh:
    m = Mesh("SM_SouthArch_Deck")
    ax = bridges.SOUTH
    for a, b, h in treads:
        mid = 0.5 * (a + b)
        m.box(ax(mid, 0.0, h - 0.15), (max(0.2, b - a), 4.6, 0.30), "Stone_Paver", ax.r)
        if -17.5 < mid < 22.5:
            for sy in (-1.0, 1.0):
                m.box(ax(mid, sy * (clear_half + 0.2), h + 0.55), (max(0.2, b - a), 0.4, 0.9), "Stone_Ashlar", ax.r)
    m.box(ax(0.0, 0.0, low_z + 0.1), (4.0, 2.0, 0.2), "Stone_Rubble", ax.r)
    return m


def _build_north_crossing(low_z: float = 5.6, kerb_half: float = 3.05) -> tuple[Mesh, Mesh]:
    ax = bridges.NORTH
    deck = Mesh("SM_NorthCrossing_Deck")
    for x in np.linspace(-20.0, 20.0, 17):
        h = float(bridges.north_deck(x))
        deck.box(ax(x, 0.0, h - 0.35), (1.0, 5.6, 0.4), "Timber_Worn", ax.r)
        for sy in (-1.0, 1.0):
            deck.box(ax(x, sy * (kerb_half + 0.15), h + 0.35), (1.0, 0.3, 0.5), "Timber_Dark", ax.r)
    deck.box(ax(0.0, 0.0, low_z + 0.1), (3.0, 2.0, 0.2), "Timber_Dark", ax.r)

    piers = Mesh("SM_NorthCrossing_Piers")
    for cx in (-9.0, 9.0):
        piers.box(ax(cx, 0.0, 2.5), (1.8, 6.0, 5.0), "Stone_Ashlar", ax.r)
    return deck, piers


def _build_west_walk(clear: float = 3.4, bay_offsets: tuple[float, ...] = (250.0, 253.0, 256.0, 259.0, 262.0),
                     roof_z: float = 13.4, ridge_z: float = 14.0) -> Mesh:
    m = Mesh("SM_WestWalkGallery")
    cx = 280.0
    half = clear / 2.0
    # West posts (x < 278.8 -> e = cx - half < 278.8 when clear > 2.4)
    for s in bay_offsets:
        m.box(kit.P(cx - half - 0.1, s, 10.0 + 1.5), (0.2, 0.2, 2.6), "Timber_Dark")
    # East rail / bench posts
    for s in bay_offsets:
        m.box(kit.P(cx + half + 0.1, s, 10.0 + 1.5), (0.2, 0.2, 2.6), "Timber_Dark")
    # Gallery roof beam and ridge
    m.box(kit.P(cx, 256.0, roof_z + 0.05), (3.6, 18.0, 0.1), "Timber_Dark")
    m.box(kit.P(cx, 256.0, ridge_z - 0.05), (0.3, 18.0, 0.1), "Tile_Roof")
    return m


def _build_tea_gallery(clear_z: float = 14.3, ridge_z: float = 15.8) -> Mesh:
    m = Mesh("SM_TeaGallery")
    m.box(kit.P(292.5, 232.0, clear_z + 0.05), (4.0, 24.0, 0.1), "Timber_Dark")
    m.box(kit.P(292.5, 232.0, ridge_z - 0.05), (0.4, 24.0, 0.1), "Tile_Roof")
    return m


# ---------------------------------------------------------------------------
# 1. views.py behavioral tests
# ---------------------------------------------------------------------------

class TestViewsCatalog(unittest.TestCase):
    def test_reload_registers_all_review_cameras_with_valid_plan_bounds(self) -> None:
        saved = dict(shots.VIEWS)
        try:
            shots.VIEWS.clear()
            importlib.reload(views)
            self.assertEqual(len(shots.VIEWS), 60)
            for name, (cam, target, lens, show) in shots.VIEWS.items():
                self.assertEqual(len(cam), 3, name)
                self.assertEqual(len(target), 3, name)
                self.assertGreater(float(np.linalg.norm(np.array(target) - np.array(cam))), 1.0, name)
                self.assertTrue(0.0 <= cam[0] <= 450.0, f"{name} cam e={cam[0]}")
                self.assertTrue(0.0 <= cam[1] <= 550.0, f"{name} cam s={cam[1]}")
                self.assertGreaterEqual(cam[2], 1.9, f"{name} eye height")
                self.assertTrue(50 <= lens <= 90, f"{name} lens={lens}")
                self.assertEqual(show, ("*",), name)

            # Spot-check governing review cameras against drawing landmarks
            self.assertEqual(shots.VIEWS["skiff"], ((190, 338.5, 1.9), (166, 346.5, 4.2), 72, ("*",)))
            self.assertEqual(shots.VIEWS["crown"][0], (168.634, 344.902, 9.6))
            self.assertEqual(shots.VIEWS["sj03"], ((291, 259, 11.6), (151, 470, 20), 90, ("*",)))
            self.assertEqual(shots.VIEWS["court_nw"], ((292, 266, 11.6), (278, 250, 11.4), 84, ("*",)))
        finally:
            shots.VIEWS.clear()
            shots.VIEWS.update(saved)


# ---------------------------------------------------------------------------
# 2. check.py unit & integration tests
# ---------------------------------------------------------------------------

class TestInfraCheckPureHelpers(unittest.TestCase):
    def setUp(self) -> None:
        check.FAILED.clear()

    def tearDown(self) -> None:
        check.FAILED.clear()

    def test_say_records_failures_only_and_formats_prefix(self) -> None:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            check.say(True, "channel clear")
            check.say(False, "low beam")
        lines = buf.getvalue().splitlines()
        self.assertEqual(lines, ["ok    channel clear", "FAIL  low beam"])
        self.assertEqual(check.FAILED, ["low beam"])

    def test_dense_samples_triangles_and_quads_at_exact_quarters_and_centres(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            m = Mesh("SM_Mixed")
            verts = np.array([
                [0.0, 0.0, 0.0], [4.0, 0.0, 0.0], [4.0, 4.0, 0.0], [0.0, 4.0, 0.0],
                [0.0, 0.0, 2.0], [2.0, 0.0, 2.0], [0.0, 2.0, 2.0],
            ])
            m.add(verts, [(0, 1, 2, 3), (4, 5, 6)], "Stone_Ashlar")
            _save_mesh(cache, "Works", "SM_Mixed", m)
            with mock.patch.object(kit, "CACHE", cache):
                pts = check.dense("SM_Mixed")
            # 7 base + (1 + 3*3) tri + (1 + 4*3) quad = 30 samples
            self.assertEqual(pts.shape, (30, 3))
            # Quad centroid (2, 2, 0), quarter point (1, 0, 0), triangle centroid (2/3, 2/3, 2)
            self.assertTrue(np.any(np.all(np.isclose(pts, [2.0, 2.0, 0.0]), axis=1)))
            self.assertTrue(np.any(np.all(np.isclose(pts, [1.0, 0.0, 0.0]), axis=1)))
            self.assertTrue(np.any(np.all(np.isclose(pts, [2.0 / 3.0, 2.0 / 3.0, 2.0]), axis=1)))

    def test_cover_faces_walk_points_cover_section_and_say_cover(self) -> None:
        # Build a mesh in Blender coords with:
        # - quad completely inside the central 3 m strip around cx=292.5, s in [210, 250]
        # - triangle crossing the east edge x=294.0 with sloped roof z
        # - triangle whose AABB overlaps the strip corner but clips to empty (misses strip)
        # - floor quad at z=10.0 (h=0.0 <= 0.25 must be excluded from headroom)
        # - upright triangle from z=10.0 to z=14.0 inside strip (mean z=12.0 caught!)
        m = Mesh("SM_CoverProbe")
        plan_verts = np.array([
            # Inside quad at z=14.0 (split into 2 tris by cover_faces)
            [291.5, 220.0, 14.0], [293.5, 220.0, 14.0], [293.5, 224.0, 14.0], [291.5, 224.0, 14.0],
            # Crossing tri across east boundary e=294.0, z=13.5..15.0
            [293.0, 225.0, 13.5], [295.0, 225.0, 15.0], [295.0, 229.0, 15.0],
            # Corner-missing tri: AABB covers [293.5, 296] x [216, 220] -> crosses [291, 294] x [218, 247] but clips empty!
            [293.8, 217.5, 16.0], [295.8, 217.5, 16.0], [295.8, 219.5, 16.0],
            # Low plinth inside strip (h=0.1 <= 0.25, ignored)
            [292.0, 230.0, 10.1], [293.0, 230.0, 10.1], [292.5, 231.0, 10.1],
        ])
        bl_verts = np.column_stack([plan_verts[:, 0] - 225.0, 275.0 - plan_verts[:, 1], plan_verts[:, 2]])
        m.add(bl_verts, [(0, 1, 2, 3), (4, 5, 6), (7, 8, 9), (10, 11, 12)], "Timber_Dark")

        faces = check.cover_faces(m)
        # 1 quad -> 2 tris + 3 tris = 5 triangles in plan metres
        self.assertEqual(faces.shape, (5, 3, 3))
        np.testing.assert_allclose(faces[0, 0], [291.5, 220.0, 14.0], atol=1e-9)

        # Cover spans levels.GALLERY cuts (218.0 and 247.0)
        tea_cover = {"id": "Tea gallery", "e": 289.3, "w": 6.4, "s": 210.0, "d": 40.0, "clear": 3.4, "top": 15.5}
        pts = check.walk_points(tea_cover, faces)
        self.assertTrue((pts[:, 0] >= 291.0 - 1e-9).all() and (pts[:, 0] <= 294.0 + 1e-9).all())
        # Clipped crossing triangle must touch e=294.0 at interpolated z=14.25
        self.assertTrue(np.any(np.isclose(pts[:, 0], 294.0, atol=1e-6) & np.isclose(pts[:, 2], 14.25, atol=1e-6)))

        floor_fn = lambda e, s: np.full(np.shape(e), 10.0)
        low, ridge = check.cover_section(tea_cover, faces, floor_fn)
        self.assertAlmostEqual(float(low), 3.5, places=6)
        self.assertAlmostEqual(float(ridge), 16.0, places=6)

        # 2D point-cloud branch of cover_section
        cloud = np.array([[292.5, 225.0, 10.2], [292.5, 225.0, 13.8], [296.0, 225.0, 11.0], [292.5, 230.0, 15.2]])
        low2, ridge2 = check.cover_section(tea_cover, cloud, floor_fn)
        self.assertAlmostEqual(float(low2), 3.8, places=6)
        self.assertAlmostEqual(float(ridge2), 15.2, places=6)

        # say_cover: Tea gallery (passes headroom 3.5 >= 3.4, fails ridge 16.0 > 15.5)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            check.say_cover(tea_cover, faces, floor_fn)
        self.assertEqual(len(check.FAILED), 1)
        self.assertIn("ridge +16.0000 m", check.FAILED[0])

        # say_cover: West walk exception uses CLEAR_ROOF (3.2) instead of cover["clear"] (3.4)
        check.FAILED.clear()
        west_cover = {"id": "West walk", "e": 289.3, "w": 6.4, "s": 210.0, "d": 40.0, "clear": 3.4, "top": 14.0}
        cloud_ok = np.array([[292.5, 225.0, 13.25], [292.5, 226.0, 13.9]])
        buf2 = io.StringIO()
        with contextlib.redirect_stdout(buf2):
            check.say_cover(west_cover, cloud_ok, floor_fn)
        self.assertEqual(check.FAILED, [])
        self.assertIn("exception:", buf2.getvalue())

    def test_grit_on_soil_filters_slits_non_gravel_masonry_and_height_bounds(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = root / "cache"
            stage = root / "stage"

            # Terrain tile covering plan [100, 164] x [100, 164] flat at z = 5.0
            # Blender x = e - 225 -> [-125, -61], Blender y = 275 - s -> [111, 175]
            tv = np.array([[-125.0, 111.0, 5.0], [-61.0, 111.0, 5.0], [-61.0, 175.0, 5.0], [-125.0, 175.0, 5.0]])
            _write_terrain_fbx(stage / "Meshes/Terrain/SM_Terrain_Test.fbx", tv, [[0, 1, 2, 3]])

            # Mesh 1: no Gravel slot (skipped)
            m_no_grit = Mesh("SM_Paving_00")
            m_no_grit.box(kit.P(120.0, 120.0, 5.1), (1.0, 1.0, 0.1), "Stone_Paver")
            _save_mesh(cache, "Streets", "SM_Paving_00", m_no_grit)

            # Mesh 2: Gravel only on paving zone 3 (filtered to empty -> continue)
            m_paved = Mesh("SM_Paving_01")
            m_paved.add(np.array([kit.P(110.0, 110.0, 5.1), kit.P(110.2, 110.0, 5.1), kit.P(110.1, 110.2, 5.1)]), [(0, 1, 2)], "Gravel")
            _save_mesh(cache, "Streets", "SM_Paving_01", m_paved)

            # Mesh 3: Gravel on open soil at three elevations (+0.001 below least, +0.08 flagged, +0.50 above most)
            # plus one triangle in a slit between two paving strips (filtered out!)
            m_mixed = Mesh("SM_Paving_02")
            tris = [
                (120.0, 120.0, 5.001),  # <= least (0.004)
                (130.0, 120.0, 5.080),  # flagged! (over = 0.080)
                (140.0, 120.0, 5.500),  # >= most (0.35, retained rim)
                (150.0, 120.0, 5.100),  # slit between two pavings at e=149.7 and e=150.3 -> excluded!
            ]
            verts, faces = [], []
            for idx, (e, s, z) in enumerate(tris):
                verts.extend([kit.P(e, s, z), kit.P(e + 0.02, s, z), kit.P(e + 0.01, s + 0.02, z)])
                faces.append((3 * idx, 3 * idx + 1, 3 * idx + 2))
            m_mixed.add(np.array(verts), faces, "Gravel")
            _save_mesh(cache, "Streets", "SM_Paving_02", m_mixed)

            # Fake zone: e < 115 is paving (3); near e=150: |e - 150| < 0.12 is soil (1), |e - 150| in [0.12, 0.5] is paving (3)
            def fake_zone(e, s):
                e_arr = np.asarray(e, float)
                slit_paving = (np.abs(e_arr - 150.0) >= 0.12) & (np.abs(e_arr - 150.0) <= 0.6)
                return np.where((e_arr < 115.0) | slit_paving, 3, 1)

            fake_city = {
                "retaining": [{"kind": "retaining", "line": [[10.0, 10.0, 0.0], [20.0, 10.0, 0.0]]}],
                "banks": [],
                "stairs": [],
            }

            with (
                mock.patch.object(kit, "CACHE", cache),
                mock.patch.object(frame, "STAGE", stage),
                mock.patch.object(frame, "load_city", return_value=fake_city),
                mock.patch.object(check.ground, "zone", side_effect=fake_zone),
                mock.patch("tools.shuangjin.survey.terrain.tiles", return_value=[("SM_Terrain_Test", 100.0, 100.0, 64.0)]),
            ):
                hits = check.grit_on_soil()
                # Only the triangle near (130, 120) at z=5.080 produces hits (centroid + 2 edge midpoints = 3)
                self.assertEqual(len(hits), 3)
                for mname, e_hit, s_hit, over in hits:
                    self.assertEqual(mname, "SM_Paving_02")
                    self.assertAlmostEqual(e_hit, 130.01, delta=0.02)
                    self.assertAlmostEqual(s_hit, 120.01, delta=0.02)
                    self.assertAlmostEqual(over, 0.08, places=4)

                # `names` filter excludes SM_Paving_02 when only SM_Paving_01 requested
                self.assertEqual(check.grit_on_soil(names={"SM_Paving_01"}), [])

    def test_in_the_ways_and_in_the_lots_rules(self) -> None:
        ways = [("ST-01", Strip([[100.0, 100.0], [120.0, 100.0]], 4.0))]
        lots = [("D1-01", Rect(150.0, 150.0, 10.0, 8.0, 0.0))]

        self.assertEqual(check.in_the_ways("SM_Wall", np.zeros((0, 3)), ways), {})
        inside_way = np.array([[110.0, 100.0, 1.0]])
        self.assertEqual(check.in_the_ways("SM_Wall", inside_way, ways), {"SM_Wall in ST-01": -2.0})
        self.assertEqual(check.in_the_ways("SM_WestWalkGallery", inside_way, ways), {})
        outside_way = np.array([[110.0, 102.5, 1.0]])
        self.assertEqual(check.in_the_ways("SM_Wall", outside_way, ways), {})

        inside_lot = np.array([[150.0, 150.0, 5.0]])
        self.assertEqual(check.in_the_lots("SM_Work", inside_lot, lots), {"SM_Work in D1-01": -4.0})
        self.assertEqual(check.in_the_lots("SM_Footing_01", inside_lot, lots), {})
        high_above_lot = np.array([[150.0, 150.0, 45.0]])
        self.assertEqual(check.in_the_lots("SM_Work", high_above_lot, lots), {})


class TestInfraCheckEndToEnd(unittest.TestCase):
    def setUp(self) -> None:
        check.FAILED.clear()

    def tearDown(self) -> None:
        check.FAILED.clear()

    def _make_full_fixture(self, root: Path, *, valid: bool = True) -> tuple[Path, Path, dict, dict]:
        cache = root / "cache"
        stage = root / "stage"
        crossing = _synthetic_south_crossing()
        city = {
            "crossings": [crossing],
            "covers": [
                {"id": "West walk", "e": 278.0, "w": 4.0, "s": 247.0, "d": 18.0, "clear": 3.4, "top": 14.2},
                {"id": "Tea gallery", "e": 289.3, "w": 6.4, "s": 218.0, "d": 29.0, "clear": 3.4, "top": 16.0},
            ],
            "streets": [
                {"id": "ST-01", "kind": "road", "width": 4.0, "points": [[100.0, 100.0, 2.0], [120.0, 100.0, 2.0]]},
                {"id": "ST-26", "kind": "walk", "width": 2.0, "points": [[100.0, 130.0, 2.0], [115.0, 130.0, 2.0]]},
                {"id": "ST-Deck", "kind": "deck", "width": 5.0, "points": [[160.0, 340.0, 8.0], [175.0, 360.0, 8.0]]},
            ],
            "lots": [{"id": "D1-01", "e": 200.0, "s": 200.0, "w": 8.0, "d": 8.0, "yaw": 0.0}],
            "retaining": [{"kind": "retaining", "line": [[10.0, 10.0, 0.0], [20.0, 10.0, 0.0]]}],
            "banks": [],
            "stairs": [],
        }
        plan = {"water": [[50.0, 340.0], [250.0, 340.0]]}
        treads = bridges.south_treads(city)

        # Save bridge & gallery meshes
        _save_mesh(cache, "Bridges", "SM_SouthArch_Body", _build_south_arch_body(valid=valid))
        _save_mesh(cache, "Bridges", "SM_SouthArch_Deck", _build_south_arch_deck(treads, clear_half=2.55 if valid else 2.2, low_z=5.4 if valid else 4.2))
        nd, np_ = _build_north_crossing(low_z=5.6 if valid else 4.2, kerb_half=3.05 if valid else 2.6)
        _save_mesh(cache, "Bridges", "SM_NorthCrossing_Deck", nd)
        _save_mesh(cache, "Bridges", "SM_NorthCrossing_Piers", np_)
        bays = (250.0, 253.0, 256.0, 259.0, 262.0) if valid else (250.0, 251.5, 256.0, 259.0, 262.0)
        _save_mesh(cache, "Works", "SM_WestWalkGallery", _build_west_walk(clear=3.4 if valid else 2.6, bay_offsets=bays))
        _save_mesh(cache, "Works", "SM_TeaGallery", _build_tea_gallery())

        # Save small placed prop, paved edge, quay, and berth meshes
        post = Mesh("SM_Post")
        post.box((0.0, 0.0, 1.0), (0.2, 0.2, 1.0), "Timber_Dark")
        _save_mesh(cache, "Works", "SM_Post", post)
        edges = Mesh("SM_PavedEdges")
        edges.box(kit.P(110.0, 100.0, 3.0) if not valid else kit.P(80.0, 80.0, 3.0), (0.3, 0.3, 0.8), "Stone_Ashlar")
        _save_mesh(cache, "Streets", "SM_PavedEdges", edges)
        quay = Mesh("SM_Quay_East")
        quay.box((0.0, 0.0, 1.0), (0.4, 0.4, 0.8), "Stone_Ashlar")
        _save_mesh(cache, "Quays", "SM_Quay_East", quay)
        berth = Mesh("SM_Skiff")
        berth.box((0.0, 0.0, 0.5), (0.4, 0.4, 0.4), "Timber_Worn")
        _save_mesh(cache, "Boats", "SM_Skiff", berth)

        # Placements: >200 rows when valid (using skipped SM_Paving entries so placed() stays instant)
        rows = [
            kit.row("SM_Post", 60.0, 60.0, 2.0, yaw=90.0),
            kit.city_row("SM_PavedEdges"),
            kit.row("SM_Quay_East", 110.0, 100.0, 2.0),  # quay exempted from way/lot check
            kit.row("SM_SouthArch_Body", 0.0, 0.0, 0.0),  # bridge exempted from boat channel check
        ]
        if valid:
            rows.extend(kit.city_row(f"SM_Paving_{i:03d}") for i in range(205))
        else:
            # Violate beacon sightline, skiff channel, way, and building lot
            rows.append(kit.row("SM_Post", 221.0, 364.5, 25.0))   # above beacon ray (midway z=22.8)
            rows.append(kit.row("SM_Post", 100.0, 340.0, 1.0))    # inside 8 m water channel at z=2
            rows.append(kit.row("SM_Post", 200.0, 200.0, 2.0))    # inside lot D1-01
        berth_rows = [kit.row("SM_Skiff", 60.0, 400.0, 0.0)]
        frame.write_json(stage / "Placements/infra.json", {"schemaVersion": 1, "rows": rows})
        frame.write_json(stage / "Placements/berths.json", {"schemaVersion": 1, "rows": berth_rows})
        return cache, stage, city, plan

    def test_placed_transforms_yaw_and_tags_berths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = root / "cache"
            stage = root / "stage"
            m = Mesh("SM_Mark")
            m.add(np.array([[1.0, 0.0, 0.0], [1.0, 0.0, 1.0], [1.0, 1.0, 0.0]]), [(0, 1, 2)], "Timber_Dark")
            _save_mesh(cache, "Works", "SM_Mark", m)
            frame.write_json(stage / "Placements/infra.json", {"rows": [
                kit.row("SM_Mark", 230.0, 270.0, 3.0, yaw=90.0),
                kit.row("SM_Mark", 240.0, 270.0, 3.0, yaw=0.0),
                kit.city_row("SM_Paving_01"),
                kit.city_row("SM_Stair_ST01"),
                kit.city_row("SM_Retaining_01"),
            ]})
            frame.write_json(stage / "Placements/berths.json", {"rows": [kit.row("SM_Mark", 225.0, 275.0, 0.0, yaw=0.0)]})
            with mock.patch.object(kit, "CACHE", cache), mock.patch.object(frame, "STAGE", stage):
                items = list(check.placed())
            # 2 infra + 1 berth (3 skipped prefixes)
            self.assertEqual(len(items), 3)
            # First placement at (230, 270, 3) with yaw=90 rotates local (1, 0, 0) by rot_z(-90) -> (0, -1, 0)
            # plan e = 0 + 5 + 225 = 230, s = 275 - (-1 - (-5)) = 271, z = 3
            r0, p0 = items[0]
            self.assertNotIn("berth", r0)
            np.testing.assert_allclose(p0[0], [230.0, 271.0, 3.0], atol=1e-6)
            # Berth carries berth=True and sits at origin (225, 275, 0) + local (1, 0, 0) -> (226, 275, 0)
            r2, p2 = items[2]
            self.assertTrue(r2["berth"])
            np.testing.assert_allclose(p2[0], [226.0, 275.0, 0.0], atol=1e-6)

    def test_main_clean_pass_and_failure_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache_ok, stage_ok, city_ok, plan = self._make_full_fixture(root / "ok", valid=True)
            fake_parting = [{"line": [[80.0, 79.0], [80.0, 81.0]]}]

            buf = io.StringIO()
            with (
                contextlib.redirect_stdout(buf),
                mock.patch.object(kit, "CACHE", cache_ok),
                mock.patch.object(frame, "STAGE", stage_ok),
                mock.patch.object(frame, "load_city", return_value=city_ok),
                mock.patch.object(frame, "load_plan", return_value=plan),
                mock.patch.object(check.ground, "load", return_value=object()),
                mock.patch.object(check.ground, "height", side_effect=lambda e, s: np.where(np.asarray(e) > 270.0, 10.0, 2.0)),
                mock.patch.object(check.ground, "on_land", side_effect=lambda e, s: np.ones(np.shape(e), bool)),
                mock.patch.object(check.forks, "walls", return_value=fake_parting),
                mock.patch.object(check.stair_check, "verify") as mock_stair,
            ):
                rc = check.main()
            self.assertEqual(rc, 0, msg=f"Unexpected failures: {check.FAILED}")
            self.assertEqual(check.FAILED, [])
            mock_stair.assert_called_once_with(city_ok)
            self.assertIn("placement table written", buf.getvalue())

            # Failing run catches every check failure cleanly and returns exit code 1
            check.FAILED.clear()
            cache_bad, stage_bad, city_bad, _ = self._make_full_fixture(root / "bad", valid=False)
            buf_bad = io.StringIO()
            with (
                contextlib.redirect_stdout(buf_bad),
                mock.patch.object(kit, "CACHE", cache_bad),
                mock.patch.object(frame, "STAGE", stage_bad),
                mock.patch.object(frame, "load_city", return_value=city_bad),
                mock.patch.object(frame, "load_plan", return_value=plan),
                mock.patch.object(check.ground, "load", return_value=object()),
                mock.patch.object(check.ground, "height", side_effect=lambda e, s: np.where(np.asarray(e) > 270.0, 10.0, 2.0)),
                mock.patch.object(check.ground, "on_land", side_effect=lambda e, s: np.ones(np.shape(e), bool)),
                mock.patch.object(check.forks, "walls", return_value=fake_parting),
                mock.patch.object(check.stair_check, "verify"),
            ):
                rc_bad = check.main()
            self.assertEqual(rc_bad, 1)
            joined = "\n".join(check.FAILED)
            for expected in (
                "south arch: lowest stone",
                "south arch: clear span",
                "south arch: joints backed",
                "south deck: clear between parapets",
                "south deck bedding clears",
                "north crossing: lowest member",
                "north deck: clear between kerbs",
                "west walk:",
                "beacon strip clear",
                "skiff channel 8 m clear",
                "streets clear of walls",
                "nothing stands inside a building",
                "placement table written",
            ):
                self.assertIn(expected, joined)


if __name__ == "__main__":
    unittest.main()
