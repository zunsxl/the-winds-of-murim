"""Offline, zero-LFS coverage and behavioral tests for tools/shuangjin/dressing pure modules.

Covers evidence.py, footing.py, inputs.py, and ways.py using synthetic binary FBX 7400
meshes, synthetic caches, and temporary directories.
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import math
import os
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

from tools.shuangjin.common import cache_data, frame  # noqa: E402
from tools.shuangjin.common.meshkit import Mesh  # noqa: E402
from tools.shuangjin.dressing import compose, evidence, footing, inputs, ways  # noqa: E402
from tools.shuangjin.dressing.compose import Item  # noqa: E402


# ---------------------------------------------------------------------------
# Minimal binary FBX 7400 builder (matching footing.geometry())
# ---------------------------------------------------------------------------

def _fbx_node(name: bytes, props: bytes = b"", children: bytes = b"", offset: int = 0) -> bytes:
    body = props + children + (b"\x00" * 13 if children else b"")
    stop = offset + 13 + len(name) + len(body)
    return struct.pack("<IIIB", stop, 1 if props else 0, len(props), len(name)) + name + body


def _fbx_array(code: bytes, arr: np.ndarray, compressed: bool = False) -> bytes:
    raw = np.ascontiguousarray(arr).tobytes()
    payload = zlib.compress(raw) if compressed else raw
    return code + struct.pack("<III", arr.size, 1 if compressed else 0, len(payload)) + payload


def _write_fbx(
    path: Path,
    verts: np.ndarray,
    polys: list[list[int]],
    *,
    compressed: bool = False,
    include_header_and_ucx: bool = False,
) -> Path:
    """Write a compact valid binary FBX 7400 mesh readable by footing.geometry()."""
    header = b"Kaydara FBX Binary  \x00\x1a\x00" + struct.pack("<I", 7400)
    idx = np.array([(~v if k == len(p) - 1 else v) for p in polys for k, v in enumerate(p)], dtype="<i4")
    v_prop = _fbx_array(b"d", np.asarray(verts, dtype="<f8").ravel(), compressed=compressed)
    i_prop = _fbx_array(b"i", idx, compressed=compressed)

    prefix = b""
    pos = len(header)
    if include_header_and_ucx:
        hdr_node = _fbx_node(b"FBXHeaderExtension", b"I\x00\x00\x00\x00", offset=pos)
        prefix += hdr_node
        pos += len(hdr_node)

    obj_children = bytearray()
    child_pos = pos + 13 + len(b"Objects")
    if include_header_and_ucx:
        mdl = _fbx_node(b"Model", b"S\x03\x00\x00\x00Foo", offset=child_pos)
        obj_children.extend(mdl)
        child_pos += len(mdl)
        ucx = _fbx_node(b"Geometry", b"S\x0a\x00\x00\x00UCX_Box_00", offset=child_pos)
        obj_children.extend(ucx)
        child_pos += len(ucx)

    g_props = b"S\x06\x00\x00\x00Render"
    v_off = child_pos + 13 + len(b"Geometry") + len(g_props)
    v_node = _fbx_node(b"Vertices", v_prop, offset=v_off)
    i_node = _fbx_node(b"PolygonVertexIndex", i_prop, offset=v_off + len(v_node))
    geom = _fbx_node(b"Geometry", g_props, v_node + i_node, offset=child_pos)
    obj_children.extend(geom)

    objects = _fbx_node(b"Objects", b"", bytes(obj_children), offset=pos)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + prefix + objects + b"\x00" * 13)
    return path


def _box_verts_polys(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> tuple[np.ndarray, list[list[int]]]:
    v = np.array([
        [x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
        [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1],
    ], float)
    p = [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [2, 3, 7, 6], [1, 2, 6, 5], [3, 0, 4, 7]]
    return v, p


def _four_leg_bench_fbx(path: Path) -> Path:
    """Four disconnected legs (x=+-0.4, y=+-0.3, z=0..0.6) joined only by a seat above 0.15 m."""
    all_v, all_p = [], []
    base = 0
    for sx in (-0.4, 0.4):
        for sy in (-0.3, 0.3):
            v, p = _box_verts_polys(sx - 0.04, sx + 0.04, sy - 0.04, sy + 0.04, 0.0, 0.6)
            all_v.append(v)
            all_p.extend([[i + base for i in f] for f in p])
            base += len(v)
    v_top, p_top = _box_verts_polys(-0.5, 0.5, -0.4, 0.4, 0.6, 0.68)
    all_v.append(v_top)
    all_p.extend([[i + base for i in f] for f in p_top])
    return _write_fbx(path, np.vstack(all_v), all_p, compressed=True)


# ---------------------------------------------------------------------------
# 1. evidence.py tests
# ---------------------------------------------------------------------------

class TestEvidence(unittest.TestCase):
    def test_digest_name_sources_shells_and_write(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # digest() matches hashlib.sha256 exactly
            sample = root / "sample.bin"
            payload = b"shuangjin-evidence-check" * 10
            sample.write_bytes(payload)
            self.assertEqual(evidence.digest(sample), hashlib.sha256(payload).hexdigest())

            # name() returns repo-relative POSIX inside ROOT, absolute POSIX outside ROOT
            inside = frame.ROOT / "tools/shuangjin/dressing/evidence.py"
            self.assertEqual(evidence.name(inside), "tools/shuangjin/dressing/evidence.py")
            self.assertEqual(evidence.name(sample), sample.as_posix())

            # sources() lists dressing/*.py, dressing/props/*.py, and city.json
            srcs = evidence.sources()
            self.assertIn(inside, srcs)
            self.assertEqual(srcs[-1], frame.SOURCE / "city.json")

            # shells() reads from DRESSING_INPUTS and filters lots while always keeping landmarks
            inp = root / "inputs"
            (inp / "shells").mkdir(parents=True)
            (inp / "landmarks").mkdir(parents=True)
            for rel in ("shells/D1-01.sjc", "shells/D1-02.sjc", "landmarks/L_Tea.sjc"):
                (inp / rel).write_bytes(b"x")
            with mock.patch.dict(os.environ, {"DRESSING_INPUTS": str(inp)}):
                self.assertEqual([p.name for p in evidence.shells()], ["D1-01.sjc", "D1-02.sjc", "L_Tea.sjc"])
                self.assertEqual([p.name for p in evidence.shells(lots={"D1-01"})], ["D1-01.sjc", "L_Tea.sjc"])

            # write() creates atomic .log and .json with exact SHA-256 manifest & MISSING sentinel
            out_dir = root / "evidence_out"
            missing = root / "does_not_exist.json"
            buf = io.StringIO()
            with mock.patch.object(evidence, "OUT", out_dir), contextlib.redirect_stdout(buf):
                log_path, js_path = evidence.write(
                    "rooms",
                    ["ok 12 rooms", "0 faults"],
                    {"faults": 0, "rooms": 12},
                    {"clearance": 0.8},
                    [sample, missing],
                )
            self.assertTrue(log_path.is_file() and js_path.is_file())
            self.assertFalse((out_dir / "rooms.log.tmp").exists())
            doc = json.loads(js_path.read_text(encoding="utf-8"))
            self.assertEqual(doc["check"], "rooms")
            self.assertEqual(doc["result"], {"faults": 0, "rooms": 12})
            self.assertEqual(doc["limits"], {"clearance": 0.8})
            self.assertEqual(doc["inputs"][sample.as_posix()], hashlib.sha256(payload).hexdigest())
            self.assertEqual(doc["inputs"][missing.as_posix()], "MISSING")
            expected_total = hashlib.sha256(
                "\n".join(f"{v}  {k}" for k, v in sorted(doc["inputs"].items())).encode()
            ).hexdigest()
            self.assertEqual(doc["inputsSha256"], expected_total)
            log_text = log_path.read_text(encoding="utf-8")
            self.assertIn("limit clearance: 0.8", log_text)
            self.assertIn("ok 12 rooms", log_text)
            self.assertIn(f"MISSING  {missing.as_posix()}", log_text)


# ---------------------------------------------------------------------------
# 2. inputs.py tests
# ---------------------------------------------------------------------------

class TestInputs(unittest.TestCase):
    def test_folder_freeze_retry_error_and_moved(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src_shells = root / "src_shells"
            src_places = root / "src_places"
            frozen = root / "frozen"
            src_shells.mkdir()
            src_places.mkdir()

            m = Mesh("SM_Shell")
            m.box((0, 0, 0), (1, 1, 1), "Plaster_Damp")
            sjc_bytes = cache_data.dumps(m)
            (src_shells / "D1-01.sjc").write_bytes(sjc_bytes)
            (src_places / "infra.json").write_text('{"rows": []}', encoding="utf-8")
            (src_places / "dressing_rooms.json").write_text('{"rows": [1]}', encoding="utf-8")

            fake_sources = {
                "shells": (src_shells, "*.sjc"),
                "Placements": (src_places, "*.json"),
            }
            orig_env = os.environ.get("DRESSING_INPUTS")
            try:
                os.environ.pop("DRESSING_INPUTS", None)
                with mock.patch.object(inputs, "SOURCES", fake_sources), mock.patch.object(inputs, "FROZEN", frozen):
                    self.assertEqual(inputs.folder("shells"), src_shells)

                    # Simulate one mid-write truncated read before succeeding on try #2
                    orig_read = Path.read_bytes
                    flaky_calls = {"n": 0}

                    def flaky_read(self_path: Path) -> bytes:
                        if self_path.name == "infra.json" and flaky_calls["n"] == 0:
                            flaky_calls["n"] += 1
                            return b"{truncated"
                        return orig_read(self_path)

                    with mock.patch.object(Path, "read_bytes", flaky_read), mock.patch.object(inputs.time, "sleep") as slp:
                        inputs.freeze(tries=3)
                    slp.assert_called_once_with(1)
                    self.assertEqual(os.environ.get("DRESSING_INPUTS"), str(frozen))
                    self.assertEqual(inputs.folder("shells"), frozen / "shells")
                    self.assertEqual(inputs.moved(), [])

                    # Mutate non-OURS file, add new file, delete frozen-only file, and mutate OURS file
                    (src_places / "infra.json").write_text('{"rows": [9]}', encoding="utf-8")
                    (src_places / "dressing_rooms.json").write_text('{"rows": [2]}', encoding="utf-8")  # ignored (OURS)
                    (src_places / "added.json").write_text("{}", encoding="utf-8")
                    (frozen / "Placements" / "removed.json").write_text("{}", encoding="utf-8")
                    self.assertEqual(
                        inputs.moved(),
                        ["Placements/added.json", "Placements/infra.json", "Placements/removed.json"],
                    )

                    # Exhausted retries re-raise the decode error
                    (src_places / "infra.json").write_text("{bad json", encoding="utf-8")
                    with mock.patch.object(inputs.time, "sleep"), self.assertRaises(ValueError):
                        inputs.freeze(tries=2)
            finally:
                if orig_env is None:
                    os.environ.pop("DRESSING_INPUTS", None)
                else:
                    os.environ["DRESSING_INPUTS"] = orig_env


# ---------------------------------------------------------------------------
# 3. ways.py tests
# ---------------------------------------------------------------------------

class TestWays(unittest.TestCase):
    def setUp(self) -> None:
        ways.routes.cache_clear()
        ways._legs.cache_clear()

    def tearDown(self) -> None:
        ways.routes.cache_clear()
        ways._legs.cache_clear()

    def test_routes_inside_names_and_stops_a_body(self) -> None:
        walk_routes = {
            "market-walk": [[10.0, 10.0, 2.0], [20.0, 10.0, 4.0], [20.0, 20.0, 4.0]],
        }
        loaded_routes = {
            "freight-run": ([[50.0, 50.0, 1.0], [60.0, 50.0, 1.0]], "loaded"),
        }
        with (
            mock.patch.object(frame, "load_city", return_value={}),
            mock.patch("tools.shuangjin.engine.traversal.routes", return_value=walk_routes),
            mock.patch("tools.shuangjin.engine.traversal.loaded_routes", return_value=loaded_routes),
        ):
            rlist = ways.routes()
            self.assertEqual(len(rlist), 2)
            self.assertEqual(rlist[0][0], "market-walk")
            self.assertFalse(rlist[0][1])
            self.assertEqual(rlist[0][3:], (0.42, 0.42, 1.9))
            self.assertEqual(rlist[1][0], "freight-run")
            self.assertTrue(rlist[1][1])
            self.assertAlmostEqual(rlist[1][3], 0.62, places=6)
            self.assertAlmostEqual(rlist[1][4], math.hypot(1.2, 0.5) / 2.0 + 0.02, places=6)
            self.assertAlmostEqual(rlist[1][5], 2.4, places=6)

            # Empty input and isolated far/single-leg queries exercising route & segment bbox skips
            self.assertEqual(ways.inside([], []).shape, (0,))
            self.assertEqual(ways.names([], [], []), [])
            self.assertEqual(ways.inside([0.0], [0.0]).tolist(), [False])
            self.assertEqual(ways.inside([15.0], [10.0]).tolist(), [True])

            # Plan-only inside(): center hit, edge miss, loaded corner radius (0.65: >0.62 half, <0.67 corner)
            e = np.array([15.0, 15.0, 50.0, 55.0, 200.0])
            s = np.array([10.40, 10.45, 50.65, 50.65, 200.0])
            self.assertEqual(ways.inside(e, s).tolist(), [True, False, True, False, False])

            # With z on sloped leg (10,10,2)->(20,10,4): floor at e=15 is z=3.0
            ez = np.array([15.0, 15.0, 15.0, 15.0, 20.0, 55.0, 55.0])
            sz = np.array([10.0, 10.0, 10.0, 10.0, 15.0, 50.0, 50.0])
            zz = np.array([3.05, 3.07, 4.89, 4.92, 5.00, 3.35, 3.45])
            # 3.05 <= STEP_OVER(0.06) -> False; 3.07 & 4.89 -> True; 4.92 >= head(1.9) -> False;
            # (20,15,5) on second leg of market-walk -> True; (55,50,3.35) < 1+2.4 -> True; 3.45 -> False
            self.assertEqual(ways.inside(ez, sz, zz).tolist(), [False, True, True, False, True, True, False])

            # names() aggregates across both legs of market-walk and appends " with a load" for loaded routes
            hit_names = dict(ways.names(ez, sz, zz))
            self.assertEqual(hit_names, {"market-walk": 3, "freight-run with a load": 1})
            self.assertEqual(ways.names([200.0], [200.0], [1.0]), [])

        # stops_a_body()
        fake_info = {
            "Crate": {"hulls": 1, "flat": False},
            "Mat": {"hulls": 1, "flat": True},
            "Cloth": {"hulls": 0, "flat": False},
            "Bench": {"hulls": 2},
        }
        with mock.patch.object(compose, "info", side_effect=fake_info.__getitem__):
            self.assertTrue(ways.stops_a_body("Crate"))
            self.assertFalse(ways.stops_a_body("Mat"))
            self.assertFalse(ways.stops_a_body("Cloth"))
            self.assertTrue(ways.stops_a_body("Bench"))


# ---------------------------------------------------------------------------
# 4. footing.py tests
# ---------------------------------------------------------------------------

class TestFootingGeometryAndSurface(unittest.TestCase):
    def setUp(self) -> None:
        footing.load.cache_clear()
        footing.masonry.cache_clear()
        footing.spread.cache_clear()
        footing.soles.cache_clear()

    def tearDown(self) -> None:
        footing.load.cache_clear()
        footing.masonry.cache_clear()
        footing.spread.cache_clear()
        footing.soles.cache_clear()

    def test_fbx_geometry_triangles_and_validation_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Raw FBX with header, Model, UCX_ geometry (skipped), then Render geometry with tri + quad + pentagon
            verts = np.array([
                [0.0, 0.0, 1.0], [2.0, 0.0, 1.0], [2.0, 2.0, 1.0], [0.0, 2.0, 1.0],
                [1.0, 3.0, 2.0],
            ])
            raw_fbx = _write_fbx(
                root / "raw.fbx", verts, [[0, 1, 2], [0, 1, 2, 3], [0, 1, 2, 4, 3]],
                compressed=False, include_header_and_ucx=True,
            )
            v_out, idx_out = footing.geometry(raw_fbx)
            np.testing.assert_allclose(v_out, verts)
            self.assertEqual(len(idx_out), 12)
            tris = footing.triangles(raw_fbx)
            # 1 tri + 2 (quad) + 3 (pentagon) = 6 triangles
            self.assertEqual(tris.shape, (6, 3, 3))
            np.testing.assert_allclose(tris[2], verts[[0, 2, 3]])

            # Zlib-compressed FBX round-trip
            comp_fbx = _write_fbx(root / "comp.fbx", verts, [[0, 1, 2, 3]], compressed=True)
            np.testing.assert_allclose(footing.geometry(comp_fbx)[0], verts)

            # Error 1: bad magic / version
            bad_hdr = root / "bad_hdr.fbx"
            bad_hdr.write_bytes(b"NOT FBX" + b"\x00" * 32)
            with self.assertRaisesRegex(ValueError, "Unexpected meshkit export format"):
                footing.geometry(bad_hdr)

            # Error 2: invalid node stop past EOF
            bad_node = root / "bad_node.fbx"
            bad_node.write_bytes(b"Kaydara FBX Binary  \x00\x1a\x00" + struct.pack("<I", 7400) + struct.pack("<IIIB", 9999, 0, 0, 1) + b"X")
            with self.assertRaisesRegex(ValueError, "Invalid node"):
                footing.geometry(bad_node)

            # Error 3: no render mesh (only UCX_ geometry inside Objects)
            no_mesh = root / "no_mesh.fbx"
            hdr = b"Kaydara FBX Binary  \x00\x1a\x00" + struct.pack("<I", 7400)
            ucx = _fbx_node(b"Geometry", b"S\x08\x00\x00\x00UCX_Only", offset=len(hdr) + 13 + 7)
            objs = _fbx_node(b"Objects", b"", ucx, offset=len(hdr))
            no_mesh.write_bytes(hdr + objs + b"\x00" * 13)
            with self.assertRaisesRegex(ValueError, "No render mesh"):
                footing.geometry(no_mesh)

    def test_surface_multi_radius_overhang_slope_load_masonry_and_spread(self) -> None:
        # Blender coords: x = e - 225, y = 275 - s.
        # Build: downward tri (ignored), large sloped tri z = 2.0 + 0.1*x, small seam tri at z=4.5 over (x=1, y=1)
        down_tri = np.array([[[0.0, 0.0, 10.0], [0.0, 4.0, 10.0], [4.0, 0.0, 10.0]]])  # CW -> cross.z < 0
        slope_tri = np.array([[[0.0, 0.0, 2.0], [10.0, 0.0, 3.0], [0.0, 10.0, 2.0]]])  # CCW -> z = 2 + 0.1*x
        seam_tri = np.array([[[0.95, 0.95, 4.5], [1.05, 0.95, 4.5], [0.95, 1.05, 4.5]]])
        surf = footing.Surface([down_tri, slope_tri, seam_tri])
        self.assertEqual(len(surf.blocks), 2)

        # Query plan points:
        # (227, 273) -> bl (2, 2) -> z = 2.2
        # (225.98, 274.02) -> bl (0.98, 0.98) -> hits both slope (2.098) and seam (4.5) -> returns max 4.5!
        # (300, 300) -> bl (75, -25) -> miss -> -inf
        z = surf.top([[227.0, 273.0], [225.98, 274.02], [300.0, 300.0]])
        self.assertAlmostEqual(float(z[0]), 2.2, places=6)
        self.assertAlmostEqual(float(z[1]), 4.5, places=6)
        self.assertEqual(float(z[2]), -np.inf)

        # Staged load(), masonry(), and spread() on temp FBXs
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            _write_fbx(stage / "Meshes/Terrain/T0.fbx", np.array([[0.0, 0.0, 3.0], [6.0, 0.0, 3.0], [0.0, 6.0, 3.0]]), [[0, 1, 2]])
            _write_fbx(stage / "Meshes/Streets/S0.fbx", np.array([[0.0, 0.0, 3.2], [2.0, 0.0, 3.2], [0.0, 2.0, 3.2]]), [[0, 1, 2]])
            _write_fbx(stage / "Meshes/Walls/W0.fbx", np.array([[0.0, 0.0, 5.0], [2.0, 0.0, 5.0], [0.0, 2.0, 5.0]]), [[0, 1, 2]])
            frame.write_json(stage / "Manifest/Terrain.json", {"meshes": [{"name": "T0", "file": "Meshes/Terrain/T0.fbx"}]})
            frame.write_json(stage / "Manifest/Streets.json", {"meshes": [{"name": "S0", "file": "Meshes/Streets/S0.fbx"}]})
            frame.write_json(stage / "Manifest/Walls.json", {"meshes": [{"name": "W0", "file": "Meshes/Walls/W0.fbx"}]})
            with mock.patch.object(footing, "STAGE", stage):
                np.testing.assert_allclose(footing.load().top([[225.5, 274.5], [229.0, 274.5]]), [3.2, 3.0], atol=1e-6)
                np.testing.assert_allclose(footing.masonry().top([[225.5, 274.5]]), [5.0], atol=1e-6)
                pts = footing.spread("S0", step=0.5)
                # spread flips Blender Y -> UE local Y (y in [-2, 0]), all on z=3.2
                self.assertGreater(len(pts), 10)
                np.testing.assert_allclose(pts[:, 2], 3.2, atol=1e-6)
                self.assertTrue((pts[:, 1] <= 1e-6).all() and (pts[:, 1] >= -2.0 - 1e-6).all())


class TestFootingSolesFitClearanceAndReseat(unittest.TestCase):
    def setUp(self) -> None:
        footing.load.cache_clear()
        footing.soles.cache_clear()
        self.tmp = tempfile.TemporaryDirectory()
        self.stage = Path(self.tmp.name)
        _four_leg_bench_fbx(self.stage / "Meshes/Furniture/SM_Bench.fbx")
        _four_leg_bench_fbx(self.stage / "Meshes/Street/SM_Leanto_A.fbx")
        v_box, p_box = _box_verts_polys(-0.3, 0.3, -0.3, 0.3, 0.0, 0.5)
        for name in ("Crate", "Rope_Coil_Heavy", "TeaChest_Full", "TeaChest_Nested", "TeaChest_Empty",
                     "TeaChest_Tipped", "Stool_Work", "Reed_Bundle", "Firewood"):
            _write_fbx(self.stage / f"Meshes/Trade/SM_{name}.fbx", v_box, p_box)

        self.catalog = {
            "Bench": {"group": "Furniture", "min": [-0.5, -0.4, 0.0], "max": [0.5, 0.4, 0.68]},
            "Leanto_A": {"group": "Street", "min": [-0.5, -0.4, 0.0], "max": [0.5, 0.4, 2.0]},
        }
        for name in ("Crate", "Rope_Coil_Heavy", "TeaChest_Full", "TeaChest_Nested", "TeaChest_Empty",
                     "TeaChest_Tipped", "Stool_Work", "Reed_Bundle", "Firewood"):
            self.catalog[name] = {"group": "Trade", "min": [-0.3, -0.3, 0.0], "max": [0.3, 0.3, 0.5]}

    def tearDown(self) -> None:
        footing.load.cache_clear()
        footing.soles.cache_clear()
        self.tmp.cleanup()

    def test_soles_rotation_points_patches_fit_and_place(self) -> None:
        with (
            mock.patch.object(footing, "STAGE", self.stage),
            mock.patch.object(footing.library, "catalog", return_value=self.catalog),
        ):
            p_bench, labels_bench = footing.soles("Bench")
            # 4 legs * 4 bottom vertices = 16 foot vertices, 4 distinct bearing labels
            self.assertEqual(len(p_bench), 16)
            self.assertEqual(len(np.unique(labels_bench)), 4)

            p_crate, labels_crate = footing.soles("Crate")
            # Single broad sole split into 4 quadrants
            self.assertEqual(len(p_crate), 4)
            self.assertEqual(len(np.unique(labels_crate)), 4)

            # rotation(): positive pitch lifts +X axis (+Z > 0)
            it = Item("Bench", 1.0, 2.0, 0.0, yaw=0.0)
            it.pitch, it.roll = 10.0, 0.0
            fwd = footing.rotation(it).apply([1.0, 0.0, 0.0])
            self.assertAlmostEqual(float(fwd[2]), math.sin(math.radians(10.0)), places=6)

            # points() transforms into plan metres at exact floor height
            lot = {"id": "D1-01", "e": 230.0, "s": 270.0, "yaw": 0.0, "floor": 4.0}
            it_flat = Item("Bench", 0.0, 0.0, 0.0, yaw=0.0)
            wpts = footing.points(lot, it_flat)
            np.testing.assert_allclose(wpts[:, 2], 4.0, atol=1e-4)
            np.testing.assert_allclose(wpts[:, :2].mean(0), [230.0, 270.0], atol=1e-4)

            # fit() on flat, tilted (2.5 deg pitch, -1.5 deg roll), clamped (>4 deg), and warped (minimise=True)
            err0, pitch0, roll0 = footing.fit(it_flat, np.zeros(len(p_bench)))
            self.assertAlmostEqual(err0, 0.0, places=6)
            self.assertAlmostEqual(pitch0, 0.0, places=6)
            self.assertAlmostEqual(roll0, 0.0, places=6)

            slope_true = np.array([math.sin(math.radians(2.5)), -math.sin(math.radians(-1.5)) * math.cos(math.radians(2.5))])
            delta_tilted = p_bench[:, :2] @ slope_true + 0.05
            err_t, pitch_t, roll_t = footing.fit(it_flat, delta_tilted)
            self.assertLess(err_t, 1e-4)
            self.assertAlmostEqual(pitch_t, 2.5, places=2)
            self.assertAlmostEqual(roll_t, -1.5, places=2)

            # Steep 10 deg slope clamps tilt magnitude to MAX_TILT = 4.0 deg
            delta_steep = p_bench[:, 0] * math.sin(math.radians(10.0))
            _, pitch_s, _ = footing.fit(it_flat, delta_steep)
            self.assertAlmostEqual(pitch_s, footing.MAX_TILT, places=2)

            # Non-planar saddle (3 legs at 0, 1 leg at +0.06): minimise=True runs linprog minimax
            delta_warp = np.where((p_bench[:, 0] > 0) & (p_bench[:, 1] > 0), 0.06, 0.0)
            err_ls, _, _ = footing.fit(it_flat, delta_warp, minimise=False)
            err_lp, _, _ = footing.fit(it_flat, delta_warp, minimise=True)
            self.assertLessEqual(err_lp, err_ls + 1e-6)

            # place() rigidly moves root + child + grandchild while leaving unrelated item unchanged
            base = Item("Bench", 0.0, 0.0, 0.0, yaw=0.0)
            child = Item("Crate", 0.2, 0.0, 0.68, yaw=0.0, base=0, kind="on")
            grand = Item("Crate", 0.2, 0.0, 1.18, yaw=0.0, base=1, kind="on")
            other = Item("Crate", 5.0, 5.0, 0.0, yaw=0.0, kind="floor")
            stack = [base, child, grand, other]
            footing.place(stack, 0, dz=0.1, pitch=0.0, roll=0.0, dx=1.0, dy=2.0, turn=90.0)
            self.assertAlmostEqual(base.e, 1.0, places=5)
            self.assertAlmostEqual(base.s, 2.0, places=5)
            self.assertAlmostEqual(base.z, 0.1, places=5)
            self.assertAlmostEqual(child.e, 1.0, places=4)
            self.assertAlmostEqual(child.s, 2.2, places=4)
            self.assertAlmostEqual(grand.z, 1.28, places=4)
            self.assertAlmostEqual(other.e, 5.0, places=5)

    def test_clearance_and_spread_stacks(self) -> None:
        lot_d = {"id": "D1-01", "e": 230.0, "s": 270.0, "yaw": 0.0, "floor": 0.0}
        rect = (-5.0, -5.0, 5.0, 5.0)
        with (
            mock.patch.object(footing, "STAGE", self.stage),
            mock.patch.object(footing.library, "catalog", return_value=self.catalog),
            mock.patch.object(compose, "catalog", return_value=self.catalog),
            mock.patch.object(footing.sites, "reserved", side_effect=lambda e, s, tall=False: np.asarray(e) > 233.0),
        ):
            a = Item("Crate", 0.0, 0.0, 0.0, yaw=0.0)
            b = Item("Crate", 0.4, 0.0, 0.0, yaw=0.0)  # overlaps a
            far = Item("Crate", 8.0, 0.0, 0.0, yaw=0.0)
            tent = Item("Leanto_A", 0.0, 0.0, 0.0, yaw=0.0)
            under_center = Item("Crate", 0.0, 0.0, 0.0, yaw=0.0)  # clear of Leanto_A posts at (+-0.4, +-0.3)
            on_post = Item("Crate", 0.4, 0.3, 0.0, yaw=0.0)       # hits Leanto_A post!

            self.assertFalse(footing.clearance(lot_d, rect, Item("Crate", 5.5, 0.0, 0.0, 0.0), [a], 0))  # outside rect
            self.assertFalse(footing.clearance(lot_d, rect, Item("Crate", 3.5, 0.0, 0.0, 0.0), [a], 0))  # reserved
            self.assertFalse(footing.clearance(lot_d, rect, a, [a, b], 0))                               # SAT overlap
            self.assertTrue(footing.clearance(lot_d, rect, a, [a, far], 0))                              # far skipped
            self.assertTrue(footing.clearance(lot_d, rect, under_center, [under_center, tent], 0))       # canopy clear
            self.assertFalse(footing.clearance(lot_d, rect, on_post, [on_post, tent], 0))                # hits canopy post
            self.assertFalse(footing.clearance(lot_d, rect, tent, [tent, on_post], 0))                   # reversed order

            # spread_stacks() across Stool_Work, TeaChest_Full, TeaChest_Nested, TeaChest_Tipped, Firewood, freight_wall
            items = [
                Item("Crate", 0.0, 0.0, 0.0, 0.0, kind="on", base=0),
                Item("TeaChest_Full", 0.0, 0.0, 0.0, 0.0, tag="freight_wall"),
                Item("Reed_Bundle", 0.0, 0.0, 0.0, 0.0, tag="reed_corner"),
                Item("Stool_Work", 0.5, 0.0, 0.0, 0.0, tag="reed_corner"),
                Item("TeaChest_Full", 10.0, 0.0, 0.0, 0.0, tag="row1"),
                Item("TeaChest_Full", 10.4, 0.0, 0.0, 0.0, tag="row1"),
                Item("TeaChest_Nested", 20.0, 0.0, 0.0, 0.0, tag="row2"),
                Item("TeaChest_Nested", 20.4, 0.0, 0.0, 0.0, tag="row2"),
                Item("TeaChest_Empty", 30.0, 0.0, 0.0, 0.0, tag="row3"),
                Item("TeaChest_Tipped", 30.4, 0.0, 0.0, 0.0, tag="row3"),
                Item("Firewood", 40.0, 0.0, 0.0, 0.0, tag="row4"),
                Item("Firewood", 40.5, 0.0, 0.0, 0.0, tag="row4"),
                Item("Firewood", 50.0, 0.0, 0.0, 0.0, tag="alone"),  # other is None
            ]
            footing.spread_stacks(items)
            self.assertAlmostEqual(items[3].e - items[2].e, 1.14, places=5)
            self.assertAlmostEqual(items[5].e - items[4].e, 0.77, places=5)
            # TeaChest_Nested pushes the *earlier* chest backward (-dx)
            self.assertAlmostEqual(items[7].e, 20.4, places=5)
            self.assertAlmostEqual(items[7].e - items[6].e, 0.76, places=5)
            self.assertAlmostEqual(items[9].e - items[8].e, 0.83, places=5)
            self.assertAlmostEqual(items[11].e - items[10].e, 1.39, places=5)

    def test_contacts_and_reseat_full_pipeline(self) -> None:
        # Synthetic terrain in Blender coords (x = e - 225, y = 275 - s):
        # 1) Flat pad around plan (225, 275) [x in -8..8, y in -8..8] at z = 2.0
        # 2) Gently sloped ramp around plan (245, 275) [x in 15..25, y in -5..5], 2 deg tilt along +x
        # 3) Cliff step around plan (265, 275): x < 40 is z = 2.0, x >= 40 is z = 2.2 (piece at x=40 must shift!)
        # 4) Flat pad around Yard_Watch (plan e=225, s=461.2 -> x=0, y=-186.2) at z = 5.0
        # 5) Flat pad around D1-08_Front mark (-2.22, -5.076) on lot at (225, 275)
        slope = math.tan(math.radians(2.0))
        tris = np.array([
            # Pad 1 (flat z=2.0) + tiny 2.1 cm bump at x in [-5.4, -5.1], y in [-0.4, -0.1]
            [[-8.0, -8.0, 2.0], [8.0, -8.0, 2.0], [8.0, 8.0, 2.0]],
            [[-8.0, -8.0, 2.0], [8.0, 8.0, 2.0], [-8.0, 8.0, 2.0]],
            [[-5.4, -0.4, 2.021], [-5.1, -0.4, 2.021], [-5.1, -0.1, 2.021]],
            [[-5.4, -0.4, 2.021], [-5.1, -0.1, 2.021], [-5.4, -0.1, 2.021]],
            # Pad 2 (2 deg slope in x around x=20)
            [[15.0, -5.0, 2.0], [25.0, -5.0, 2.0 + 10.0 * slope], [25.0, 5.0, 2.0 + 10.0 * slope]],
            [[15.0, -5.0, 2.0], [25.0, 5.0, 2.0 + 10.0 * slope], [15.0, 5.0, 2.0]],
            # Pad 3 (step at x=40: low [35..40] at 2.0, high [40..45] at 2.2)
            [[35.0, -5.0, 2.0], [40.0, -5.0, 2.0], [40.0, 5.0, 2.0]],
            [[35.0, -5.0, 2.0], [40.0, 5.0, 2.0], [35.0, 5.0, 2.0]],
            [[40.0, -5.0, 2.2], [45.0, -5.0, 2.2], [45.0, 5.0, 2.2]],
            [[40.0, -5.0, 2.2], [45.0, 5.0, 2.2], [40.0, 5.0, 2.2]],
            # Pad 4 (Yard_Watch at e=225, s=461.2 -> x=0, y=-186.2, z=5.0)
            [[-5.0, -190.0, 5.0], [5.0, -190.0, 5.0], [5.0, -180.0, 5.0]],
            [[-5.0, -190.0, 5.0], [5.0, -180.0, 5.0], [-5.0, -180.0, 5.0]],
        ])
        surf = footing.Surface([tris])

        lot_flat = {"id": "Ground_1", "e": 225.0, "s": 275.0, "yaw": 0.0, "floor": 2.0}
        lot_mark = {"id": "D1-08", "e": 225.0, "s": 275.0, "yaw": 0.0, "floor": 2.0}
        lot_watch = {"id": "Ground_W", "e": 225.0, "s": 0.0, "yaw": 0.0, "floor": 5.0}

        # Already seated clean site (kept untouched)
        clean_it = Item("Crate", 0.0, 0.0, 0.0, 0.0)
        clean_it.pitch, clean_it.roll = 0.0, 0.0
        # Already seated drifted site (floating by 0.2 m -> detected in `changed` and reseated!)
        drifted_it = Item("Crate", 2.0, 0.0, 0.2, 0.0)
        drifted_it.pitch, drifted_it.roll = 0.0, 0.0
        # New sloped site (tilts ~2 deg)
        sloped_it = Item("Bench", 20.0, 0.0, 0.1, 0.0)
        # Edge-of-cliff site + 2.1 cm bump site (passes fit() err<=0.011, fails ptp<=0.0198 -> line 440 continue)
        step_it = Item("Crate", 40.0, 0.0, 0.0, 0.0)
        step_blocker = Item("Crate", 40.75, 0.0, 0.2, 0.0)
        step_blocker.pitch, step_blocker.roll = 0.0, 0.0
        bump_it = Item("Crate", -5.0, 0.0, 0.0, 0.0)
        # Mark-adjusted site (D1-08_Front, Rope_Coil_Heavy within 4 m of (-2.22, -5.076))
        mark_it = Item("Rope_Coil_Heavy", -2.0, -5.0, 0.0, 15.0)
        # Yard_Watch rope clamped to s <= 461.20
        watch_it = Item("Rope_Coil_Heavy", 0.0, 464.0, 0.0, 0.0)
        # Void site (no surface -> stays pending!)
        void_it = Item("Crate", 120.0, 0.0, 0.0, 0.0)

        built = [
            (lot_flat, "Keep_Clean", (-10, -10, 10, 10), [clean_it]),
            (lot_flat, "Fix_Drift", (-10, -10, 10, 10), [drifted_it]),
            (lot_flat, "Ground_Slope", (15, -5, 25, 5), [sloped_it]),
            (lot_flat, "Bump_Shift", (-8, -5, -2, 5), [bump_it]),
            (lot_flat, "Step_Shift", (35, -5, 45, 5), [step_it, step_blocker]),
            (lot_mark, "D1-08_Front", (-10, -10, 10, 10), [mark_it]),
            (lot_watch, "Yard_Watch", (-5, 450, 5, 470), [watch_it]),
            (lot_flat, "Void_Site", (100, -5, 130, 5), [void_it]),
        ]

        buf = io.StringIO()
        with (
            contextlib.redirect_stdout(buf),
            mock.patch.object(footing, "STAGE", self.stage),
            mock.patch.object(footing, "load", return_value=surf),
            mock.patch.object(footing.library, "catalog", return_value=self.catalog),
            mock.patch.object(compose, "catalog", return_value=self.catalog),
            mock.patch.object(footing.sites, "reserved", side_effect=lambda e, s, tall=False: np.zeros(np.shape(e), bool)),
        ):
            # Empty built returns [] cleanly
            self.assertEqual(footing.reseat([]), [])
            self.assertEqual(list(footing.contacts([])), [])

            pending = footing.reseat(built)

        # Only Void_Site remains pending
        self.assertEqual(pending, [("Void_Site", "Crate")])
        # Keep_Clean stayed untouched; Fix_Drift dropped back to z ~= 0.0
        self.assertAlmostEqual(clean_it.z, 0.0, places=5)
        self.assertAlmostEqual(drifted_it.z, 0.0, places=3)
        # Sloped bench tilted to match 2 deg ramp
        self.assertAlmostEqual(sloped_it.pitch, 2.0, delta=0.15)
        # Step-straddling crate shifted off the x=40 cliff to rest flat (|e - 40| >= 0.30)
        self.assertGreaterEqual(abs(step_it.e - 40.0), 0.30)
        # Mark moved D1-08_Front Rope_Coil_Heavy onto (-2.22, -5.076)
        self.assertAlmostEqual(mark_it.e, -2.22, places=3)
        self.assertAlmostEqual(mark_it.s, -5.076, places=3)
        # Yard_Watch rope clamped to s <= 461.20
        self.assertLessEqual(watch_it.s, 461.201)


if __name__ == "__main__":
    unittest.main()
