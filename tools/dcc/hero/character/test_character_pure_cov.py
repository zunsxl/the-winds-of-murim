"""Pure-Python unit and behavioral coverage suite for tools/dcc/hero/character/.

100% synthetic, zero-LFS, self-contained unittest suite exercising all 9 pure-Python
modules (`clean_blend`, `hair_weights`, `hip_weights`, `limb_girth`, `proof_rules`, `regions`,
`sandal_weights`, `shading_data`, `worn_mask`) inside temporary directories.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import struct
import sys
import tempfile
import types
import unittest
import zlib
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image

CHAR_DIR = Path(__file__).resolve().parent
if str(CHAR_DIR) not in sys.path:
    sys.path.insert(0, str(CHAR_DIR))

import clean_blend  # noqa: E402
import hair_weights  # noqa: E402
import hip_weights  # noqa: E402
import limb_girth  # noqa: E402
import proof_rules  # noqa: E402
import regions  # noqa: E402
import sandal_weights  # noqa: E402
import shading_data  # noqa: E402
import worn_mask  # noqa: E402

# Built via pieces so this test module never contains a literal local user path.
WIN_USER_PREFIX = b"C:" + b"\\" + b"Users" + b"\\" + b"artist" + b"\\"
POSIX_HOME_PREFIX = b"/" + b"home" + b"/" + b"artist" + b"/"


# ---------------------------------------------------------------------------
# Synthetic geometry, texture, and zstandard helpers
# ---------------------------------------------------------------------------

def _make_fake_zstd(*, corrupt: bool = False) -> types.ModuleType:
    """Create a lightweight zlib-backed stand-in for Blender's zstandard module."""
    mod = types.ModuleType("zstandard")

    class _Compressor:
        def __init__(self, level: int = 3) -> None:
            self.level = level

        def compress(self, data: bytes) -> bytes:
            payload = zlib.compress(data, level=min(max(self.level, 1), 9))
            if corrupt and payload:
                payload = payload[:-1] + bytes([payload[-1] ^ 0xFF])
            return clean_blend.ZSTD + struct.pack("<I", len(payload)) + payload

    class _Reader:
        def __init__(self, bio: io.BytesIO) -> None:
            self._bio = bio

        def read(self) -> bytes:
            out = bytearray()
            while True:
                magic = self._bio.read(4)
                if not magic:
                    break
                if magic == clean_blend.ZSTD:
                    length = struct.unpack("<I", self._bio.read(4))[0]
                    payload = self._bio.read(length)
                    if corrupt:
                        out.extend(b"corrupted")
                    else:
                        out.extend(zlib.decompress(payload))
                elif struct.unpack("<I", magic)[0] == clean_blend.SKIP:
                    skip_len = struct.unpack("<I", self._bio.read(4))[0]
                    self._bio.read(skip_len)
                else:
                    raise ValueError(f"Unexpected frame magic: {magic!r}")
            return bytes(out)

    class _Decompressor:
        def stream_reader(self, bio: io.BytesIO, read_across_frames: bool = False) -> _Reader:
            if not read_across_frames:
                raise ValueError("Expected read_across_frames=True")
            return _Reader(bio)

    mod.ZstdCompressor = _Compressor  # type: ignore[attr-defined]
    mod.ZstdDecompressor = _Decompressor  # type: ignore[attr-defined]
    return mod


def _make_grid(
    nx: int,
    nz: int,
    x_range: tuple[float, float],
    z_range: tuple[float, float],
    y_val: float | object,
    uv_box: tuple[float, float, float, float],
    mat: int = 0,
) -> dict[str, np.ndarray]:
    """Build a connected quad-triangulated grid facing -Y with linear UVs."""
    xs = np.linspace(x_range[0], x_range[1], nx + 1)
    zs = np.linspace(z_range[0], z_range[1], nz + 1)
    us = np.linspace(uv_box[0], uv_box[1], nx + 1)
    vs = np.linspace(uv_box[2], uv_box[3], nz + 1)
    verts = []
    v_uv = []
    for iz, z in enumerate(zs):
        for ix, x in enumerate(xs):
            y = float(y_val(x, z)) if callable(y_val) else float(y_val)
            verts.append((x, y, z))
            v_uv.append((us[ix], vs[iz]))
    v = np.array(verts, dtype="f8")
    v_uv_arr = np.array(v_uv, dtype="f8")

    tris = []
    for iz in range(nz):
        for ix in range(nx):
            i00 = iz * (nx + 1) + ix
            i10 = i00 + 1
            i01 = i00 + (nx + 1)
            i11 = i01 + 1
            tris.append((i00, i10, i11))
            tris.append((i00, i11, i01))
    t = np.array(tris, dtype="i4")
    loops = np.arange(len(t) * 3, dtype="i4").reshape(-1, 3)
    uv = v_uv_arr[t.ravel()].astype("f4")
    p = v[t]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    loop_n = np.repeat(n, 3, axis=0).astype("f4")
    return {
        "v": v.astype("f4"),
        "t": t,
        "l": loops,
        "uv": uv,
        "loop_n": loop_n,
        "m": np.full(len(t), mat, dtype="i4"),
    }


def _merge_meshes(
    parts: list[dict[str, np.ndarray]],
    joint_names: list[str],
    default_joint: str = "spine_01",
) -> dict[str, np.ndarray]:
    """Concatenate synthetic mesh parts into a BodyClean-compatible dictionary."""
    v_list, t_list, l_list, uv_list, n_list, m_list = [], [], [], [], [], []
    v_off = 0
    l_off = 0
    for part in parts:
        v_list.append(part["v"])
        t_list.append(part["t"] + v_off)
        l_list.append(part["l"] + l_off)
        uv_list.append(part["uv"])
        n_list.append(part["loop_n"])
        m_list.append(part["m"])
        v_off += len(part["v"])
        l_off += len(part["uv"])
    v = np.concatenate(v_list, axis=0)
    w = np.zeros((len(v), len(joint_names)), dtype="f4")
    w[:, joint_names.index(default_joint)] = 1.0
    return {
        "v": v,
        "t": np.concatenate(t_list, axis=0),
        "l": np.concatenate(l_list, axis=0),
        "uv": np.concatenate(uv_list, axis=0),
        "loop_n": np.concatenate(n_list, axis=0),
        "m": np.concatenate(m_list, axis=0),
        "w": w,
        "names": np.array(joint_names),
    }


def _paint_tile(
    img: np.ndarray,
    uv_box: tuple[float, float, float, float],
    rgb: tuple[int, int, int],
) -> None:
    """Fill a UV box (u0, u1, v0, v1 with V pointing up) in an HxWx3 uint8 image."""
    high, wide = img.shape[:2]
    u0, u1, v0, v1 = uv_box
    x0 = max(0, int(np.floor(u0 * wide)) - 1)
    x1 = min(wide, int(np.ceil(u1 * wide)) + 1)
    y0 = max(0, int(np.floor((1.0 - v1) * high)) - 1)
    y1 = min(high, int(np.ceil((1.0 - v0) * high)) + 1)
    img[y0:y1, x0:x1] = rgb


def _build_region_fixture(tmp_dir: Path) -> tuple[Path, Path, Path, dict[str, int]]:
    """Build synthetic BodyClean/Lashes npz + 64x64 textures + dummy blend in tmp_dir."""
    work = tmp_dir / "work"
    maps = tmp_dir / "maps"
    work.mkdir(parents=True, exist_ok=True)
    maps.mkdir(parents=True, exist_ok=True)

    # Tiles in 64x64 texture (V up):
    # Hair mauve: u in [0.05, 0.45], v in [0.55, 0.95] (striped along V for shading_data!)
    # Skin peach: u in [0.55, 0.95], v in [0.55, 0.95]
    # Sheltered skin (MSK.R=0): u in [0.55, 0.95], v in [0.05, 0.25]
    # Eye (MSK.G=240): u in [0.05, 0.25], v in [0.05, 0.25]
    # Worn metal (MSK.B=220): u in [0.30, 0.50], v in [0.05, 0.25]
    tex_d = np.full((64, 64, 3), (210, 160, 120), dtype="u1")
    tex_msk = np.zeros((64, 64, 3), dtype="u1")
    tex_orm = np.full((64, 64, 3), (200, 140, 0), dtype="u1")

    hair_uv = (0.05, 0.45, 0.55, 0.95)
    skin_uv = (0.55, 0.95, 0.55, 0.95)
    shelt_uv = (0.55, 0.95, 0.05, 0.25)
    eye_uv = (0.05, 0.25, 0.05, 0.25)
    worn_uv = (0.30, 0.50, 0.05, 0.25)

    # Vertical stripes strictly inside hair tile (mauve B/G > 1.15) so structure tensor runs vertically along V.
    _paint_tile(tex_d, hair_uv, (120, 95, 118))
    for col in range(2, 30, 4):
        tex_d[2:30, col : col + 2] = (145, 115, 140)
    _paint_tile(tex_msk, hair_uv, (0, 0, 0))

    _paint_tile(tex_d, skin_uv, (210, 160, 125))
    _paint_tile(tex_msk, skin_uv, (230, 0, 0))

    _paint_tile(tex_d, shelt_uv, (205, 155, 120))
    _paint_tile(tex_msk, shelt_uv, (0, 0, 0))

    _paint_tile(tex_d, eye_uv, (180, 150, 130))
    _paint_tile(tex_msk, eye_uv, (0, 240, 0))

    _paint_tile(tex_d, worn_uv, (140, 110, 135))
    _paint_tile(tex_msk, worn_uv, (0, 0, 220))
    _paint_tile(tex_orm, worn_uv, (200, 80, 220))

    Image.fromarray(tex_d).save(maps / "T_HuaYan_Body_D.png")
    Image.fromarray(tex_msk).save(maps / "T_HuaYan_Body_MSK.png")
    Image.fromarray(tex_orm).save(maps / "T_HuaYan_Body_ORM.png")

    # Hair patch (8x5 quads = 80 tris >= 60) joined to connected non-hair body_grid along z = 1.48, y = 0.10.
    hair_patch = _make_grid(8, 5, (-0.10, 0.10), (1.02, 1.48), lambda x, z: 0.10 + 0.01 * np.sin(x * 15.0), hair_uv, mat=0)

    # One manifold 8x6 non-hair grid (96 tris >= 60) joined cleanly at iz=0 to top of hair_patch (z=1.48):
    # row 0: upper skin, row 1: eye (z 1.483..1.495, y=-0.09, MSK.G=240), row 2: neck skin,
    # row 3: sheltered skin (z 1.28..1.38, y=0.01, MSK.R=0), row 4: back skin, row 5: worn metal (z 0.84..0.90).
    nx_b = 8
    xs_b = np.linspace(-0.10, 0.10, nx_b + 1)
    row_specs = [
        (1.48, lambda x: 0.10 + 0.01 * np.sin(x * 15.0)),
        (1.483, lambda _x: -0.09),
        (1.495, lambda _x: -0.09),
        (1.38, lambda _x: 0.01),
        (1.28, lambda _x: 0.01),
        (0.90, lambda _x: 0.02),
        (0.84, lambda _x: 0.02),
    ]
    row_uvs = [skin_uv, eye_uv, skin_uv, shelt_uv, skin_uv, worn_uv]
    b_verts = []
    for z_val, y_fn in row_specs:
        for x in xs_b:
            b_verts.append((float(x), float(y_fn(x)), float(z_val)))
    b_v = np.array(b_verts, dtype="f8")
    b_tris, b_uv = [], []
    for iz, uv_box in enumerate(row_uvs):
        u0, u1, v0, v1 = uv_box
        for ix in range(nx_b):
            i00 = iz * (nx_b + 1) + ix
            i10, i01, i11 = i00 + 1, i00 + (nx_b + 1), i00 + (nx_b + 1) + 1
            ua, ub = u0 + (u1 - u0) * ix / nx_b, u0 + (u1 - u0) * (ix + 1) / nx_b
            b_tris.extend([(i00, i10, i11), (i00, i11, i01)])
            b_uv.extend([(ua, v0), (ub, v0), (ub, v1), (ua, v0), (ub, v1), (ua, v1)])
    b_t = np.array(b_tris, dtype="i4")
    b_p = b_v[b_t]
    b_n = np.cross(b_p[:, 1] - b_p[:, 0], b_p[:, 2] - b_p[:, 0])
    b_n /= np.maximum(np.linalg.norm(b_n, axis=1, keepdims=True), 1e-12)
    non_hair_patch = {
        "v": b_v.astype("f4"),
        "t": b_t,
        "l": np.arange(len(b_t) * 3, dtype="i4").reshape(-1, 3),
        "uv": np.array(b_uv, dtype="f4"),
        "loop_n": np.repeat(b_n, 3, axis=0).astype("f4"),
        "m": np.zeros(len(b_t), dtype="i4"),
    }
    # Loose hair card (m = 2): 2 tris behind back.
    card_patch = _make_grid(1, 1, (0.02, 0.06), (1.15, 1.30), 0.12, hair_uv, mat=2)

    joint_names = ["head", "spine_01", "calf_twist_01_l", "foot_l", "calf_twist_01_r", "foot_r"]
    # Share exact vertex indices along the hair-skin join (top row of hair_patch == row 0 of non_hair_patch),
    # matching Blender's shared vertex table so write_loose_hair() sees hair & ~rest exclude the seam.
    body = _merge_meshes(
        [hair_patch, non_hair_patch, card_patch],
        joint_names,
        default_joint="spine_01",
    )
    seam_hair_ids = np.arange(5 * (nx_b + 1), 6 * (nx_b + 1), dtype="i4")
    seam_body_off = len(hair_patch["v"])
    body_tris_slice = body["t"][len(hair_patch["t"]) : len(hair_patch["t"]) + len(non_hair_patch["t"])]
    for k in range(nx_b + 1):
        body_tris_slice[body_tris_slice == seam_body_off + k] = seam_hair_ids[k]
    np.savez(work / "BodyClean.npz", **body)

    # Synthetic HuaYan_Lashes:
    # 1) Eyelash component (1.47 < z < 1.52, y < -0.085, |x| < 0.065) -> lash=True, fine=False
    # 2) Center forehead strand (|x| < 0.07, z in [1.34, 1.44]) -> lash=False, fine=False
    # 3) Left jaw side strand (x = 0.09, z in [1.30, 1.44]) -> lash=False, fine=True
    # 4) Right jaw side strand (x = -0.09, z in [1.30, 1.44]) -> lash=False, fine=True
    lash_part = _make_grid(1, 1, (0.02, 0.04), (1.485, 1.500), -0.095, eye_uv, mat=0)
    center_part = _make_grid(1, 1, (-0.01, 0.01), (1.34, 1.44), -0.06, hair_uv, mat=0)
    left_part = _make_grid(1, 2, (0.085, 0.095), (1.30, 1.44), -0.04, hair_uv, mat=0)
    right_part = _make_grid(1, 2, (-0.095, -0.085), (1.30, 1.44), -0.04, hair_uv, mat=0)
    strands = _merge_meshes([lash_part, center_part, left_part, right_part], joint_names, default_joint="head")
    np.savez(work / "HuaYan_Lashes.npz", **strands)

    # Synthetic dummy pinned source .blend (zero real LFS reads!)
    source_blend = tmp_dir / "ArtSource/Characters/Shuangjin/HuaYan/SK_HuaYan_Shuangjin.blend"
    source_blend.parent.mkdir(parents=True, exist_ok=True)
    source_blend.write_bytes(b"BLENDER-synthetic-source-for-unit-test")
    (tmp_dir / "ArtSource/Characters/HuaYanHero").mkdir(parents=True, exist_ok=True)

    counts = {
        "hair": len(hair_patch["t"]),
        "row_tris": 2 * nx_b,
        "eye": 2 * nx_b,
        "card": len(card_patch["t"]),
        "lash_tris": len(lash_part["t"]),
        "fine_verts": len(left_part["v"]) + len(right_part["v"]),
    }
    return work, maps, source_blend, counts


# ---------------------------------------------------------------------------
# 1. clean_blend.py
# ---------------------------------------------------------------------------

class TestCleanBlend(unittest.TestCase):
    def test_unpack_passthrough_and_multiframe_pack_roundtrip(self) -> None:
        raw = b"BLENDER_v305_uncompressed_payload"
        fake_zstd = _make_fake_zstd()
        with mock.patch.dict(sys.modules, {"zstandard": fake_zstd}):
            self.assertEqual(clean_blend.unpack(raw), raw)

            payload = b"ABCD1234" * 25 + b"TAIL"  # 204 bytes -> 4 frames at FRAME=64
            with mock.patch.object(clean_blend, "FRAME", 64):
                packed = clean_blend.pack(payload)
            self.assertTrue(packed.startswith(clean_blend.ZSTD))
            # Verify Blender seekable frame table at the end: 4 * 8 + 9 = 41 bytes
            footer_len = 4 * 8 + 9
            skip_magic, table_size = struct.unpack("<II", packed[-(footer_len + 8) : -footer_len])
            self.assertEqual(skip_magic, clean_blend.SKIP)
            self.assertEqual(table_size, footer_len)
            num_frames, desc, seek_magic = struct.unpack("<IBI", packed[-9:])
            self.assertEqual((num_frames, desc, seek_magic), (4, 0, clean_blend.SEEK))
            decomp_sizes = [
                struct.unpack("<II", packed[-(footer_len) + i * 8 : -(footer_len) + (i + 1) * 8])[1]
                for i in range(4)
            ]
            self.assertEqual(decomp_sizes, [64, 64, 64, 12])
            self.assertEqual(clean_blend.unpack(packed), payload)

    def test_clean_scrubs_raw_and_compressed_files_preserving_binary_bytes(self) -> None:
        fake_zstd = _make_fake_zstd()
        proj = str(clean_blend.ROOT).encode()
        raw_blob = (
            b"HEADER\x00\x01"
            + WIN_USER_PREFIX + b"proj\\T_Body_D.png\x00"
            + b"MID"
            + POSIX_HOME_PREFIX + b"cache/folder\x00"
            + proj + b"\\ArtSource\\rig.blend\x00"
            + b"FOOTER\xff\xfe"
        )
        with tempfile.TemporaryDirectory() as td, mock.patch.dict(sys.modules, {"zstandard": fake_zstd}):
            blend = Path(td) / "hero.blend"
            blend.write_bytes(raw_blob)
            names = clean_blend.clean(blend)
            self.assertEqual(names, ["//T_Body_D.png", "//", "//rig.blend"])

            written = blend.read_bytes()
            self.assertTrue(written.startswith(clean_blend.ZSTD))
            unpacked = clean_blend.unpack(written)
            self.assertEqual(len(unpacked), len(raw_blob))
            self.assertTrue(unpacked.startswith(b"HEADER\x00\x01//T_Body_D.png\x00"))
            self.assertTrue(unpacked.endswith(b"FOOTER\xff\xfe"))
            self.assertEqual(clean_blend.left_over(unpacked), [])

            # Re-cleaning an already zstd-compressed clean file is a no-op on contents.
            self.assertEqual(clean_blend.clean(blend), [])
            self.assertEqual(clean_blend.unpack(blend.read_bytes()), unpacked)

    def test_clean_rejects_leftover_folder_marks_and_corrupt_repack(self) -> None:
        fake_zstd = _make_fake_zstd()
        corrupt_zstd = _make_fake_zstd(corrupt=True)
        with tempfile.TemporaryDirectory() as td:
            # UTF-16-BE leftover mark is not rewritten by byte-level HOME regex -> must raise ValueError.
            wide_bad = Path(td) / "wide.blend"
            wide_bad.write_bytes(b"HEAD" + ".t3/secret".encode("utf-16-be") + b"\x00\x00")
            with mock.patch.dict(sys.modules, {"zstandard": fake_zstd}):
                with self.assertRaisesRegex(ValueError, "still names a folder"):
                    clean_blend.clean(wide_bad)

            # Corrupt compressor causes post-pack unpack mismatch -> must raise ValueError.
            good_blend = Path(td) / "good.blend"
            good_blend.write_bytes(b"CLEAN_BLENDER_BYTES_123456")
            with mock.patch.dict(sys.modules, {"zstandard": corrupt_zstd}):
                with self.assertRaisesRegex(ValueError, "was not packed correctly"):
                    clean_blend.clean(good_blend)

    def test_left_over_detects_all_encodings_and_custom_marks(self) -> None:
        for enc in ("utf-8", "utf-16-le", "utf-16-be"):
            hits = clean_blend.left_over("prefix WORKTREES/x".encode(enc))
            self.assertIn(f"worktrees ({enc})", hits)
        custom = clean_blend.left_over(b"path/MyCustomFolder/a.png", more=("MyCustomFolder/",))
        self.assertEqual(custom, ["MyCustomFolder/ (utf-8)"])


# ---------------------------------------------------------------------------
# 2. regions.py
# ---------------------------------------------------------------------------

class TestRegions(unittest.TestCase):
    def test_smooth_weld_neighbours_and_missing_load(self) -> None:
        x = np.array([0.0, 0.2, 0.5, 0.8, 1.0])
        asc = regions.smooth(0.2, 0.8, x)
        self.assertTrue(np.allclose(asc, [0.0, 0.0, 0.5, 1.0, 1.0]))
        desc = regions.smooth(0.8, 0.2, x)
        self.assertTrue(np.allclose(desc, [1.0, 1.0, 0.5, 0.0, 0.0]))

        pts = np.array([[0.0, 0.0, 0.0], [1e-7, 0.0, 0.0], [0.01, 0.0, 0.0]])
        welded = regions.weld(pts, grid=1e-6)
        self.assertEqual(welded[0], welded[1])
        self.assertNotEqual(welded[0], welded[2])

        grid = _make_grid(2, 2, (0.0, 1.0), (0.0, 1.0), 0.0, (0.0, 1.0, 0.0, 1.0))
        a, b, edges = regions.neighbours(grid["t"])
        self.assertEqual(len(a), 8)  # 4 diagonals + 4 internal edges
        self.assertTrue(np.all(a != b))
        self.assertEqual(edges.shape, (8, 2))

        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(regions, "WORK", Path(td) / "missing_work"), mock.patch.object(regions, "ROOT", Path(td)):
                with self.assertRaises(SystemExit) as ctx_w:
                    regions.load("weights")
                self.assertIn("hair_weights.py", str(ctx_w.exception))
                with self.assertRaises(SystemExit) as ctx_b:
                    regions.load("BodyClean")
                self.assertIn("read_source.py", str(ctx_b.exception))

    def test_sample_barycentric_quadrants_and_uv_wrap(self) -> None:
        img = np.zeros((8, 8, 3), dtype="u1")
        img[:4, :4] = (200, 10, 20)   # top-left (u < 0.5, v > 0.5)
        img[:4, 4:] = (10, 210, 30)   # top-right (u > 0.5, v > 0.5)
        img[4:, :4] = (20, 30, 220)   # bottom-left (u < 0.5, v < 0.5)
        img[4:, 4:] = (240, 230, 40)  # bottom-right (u > 0.5, v < 0.5)
        corners = np.array([
            [[0.1, 0.6], [0.4, 0.6], [0.2, 0.9]],      # top-left
            [[1.1, 1.6], [1.4, 1.6], [1.2, 1.9]],      # wrapped top-left
            [[0.6, 0.1], [0.9, 0.1], [0.7, 0.4]],      # bottom-right
        ], dtype="f4")
        with tempfile.TemporaryDirectory() as td:
            png = Path(td) / "quad.png"
            Image.fromarray(img).save(png)
            out = regions.sample(png, corners)
        self.assertTrue(np.allclose(out[0], [200.0, 10.0, 20.0]))
        self.assertTrue(np.allclose(out[1], out[0]))
        self.assertTrue(np.allclose(out[2], [240.0, 230.0, 40.0]))

    def test_hair_cut_concave_crease_and_drop_islands(self) -> None:
        # 6x4 grid folded along x = 0 into a concave V-valley facing -Y (y increases on both sides).
        grid = _make_grid(6, 4, (-0.06, 0.06), (1.10, 1.20), lambda x, _z: -abs(x), (0.0, 1.0, 0.0, 1.0))
        v, tri = grid["v"].astype("f8"), grid["t"]
        centres = v[tri].mean(1)
        score = np.where(centres[:, 0] < 0.0, 0.85, -0.85)
        cut = regions.hair_cut(v, tri, score)
        self.assertTrue(np.all(cut[centres[:, 0] < 0.0]))
        self.assertFalse(np.any(cut[centres[:, 0] > 0.0]))

        # drop_islands flips a 2-triangle island surrounded by opposite label while keeping large patches.
        flat = _make_grid(4, 4, (0.0, 0.1), (0.0, 0.1), 0.0, (0.0, 1.0, 0.0, 1.0))
        labels = np.ones(len(flat["t"]), dtype=bool)
        labels[:2] = False  # tiny 2-tri False island in 30-tri True field
        cleaned = regions.drop_islands(flat["v"], flat["t"], labels, least=4)
        self.assertTrue(np.all(cleaned))

    def test_classify_and_write_loose_hair_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, maps, source_blend, counts = _build_region_fixture(root)
            with (
                mock.patch.object(regions, "ROOT", root),
                mock.patch.object(regions, "WORK", work),
                mock.patch.object(regions, "MAPS", maps),
            ):
                body, full = regions.classify()
                self.assertTrue((work / "regions.npz").is_file())
                c_hair = counts["hair"]
                r = counts["row_tris"]
                self.assertTrue(np.all(full[:c_hair] == regions.HAIR))
                self.assertTrue(np.all(full[c_hair : c_hair + r] == regions.SKIN))
                self.assertTrue(np.all(full[c_hair + r : c_hair + 2 * r] == regions.EYE))
                self.assertTrue(np.all(full[c_hair + 2 * r : c_hair + 5 * r] == regions.SKIN))
                self.assertTrue(np.all(full[c_hair + 5 * r : c_hair + 6 * r] == regions.WORN))
                self.assertTrue(np.all(full[c_hair + 6 * r :] == -1))

                body_loose_n, fine_n = regions.write_loose_hair()
                self.assertGreater(body_loose_n, 0)
                self.assertEqual(fine_n, counts["fine_verts"])
                out_json = root / "ArtSource/Characters/HuaYanHero/loose_hair.json"
                data = json.loads(out_json.read_text(encoding="utf8"))
                self.assertEqual(data["schemaVersion"], 1)
                self.assertEqual(data["sourceSha256"], hashlib.sha256(source_blend.read_bytes()).hexdigest())
                unpacked_body = proof_rules.unpack(data["BodyClean"], len(body["v"]))
                self.assertEqual(int(unpacked_body.sum()), body_loose_n)
                # Shared join vertices between hair_patch and skin_patch (z == 1.48) must NOT be marked loose!
                join_verts = np.isclose(body["v"][:, 2], 1.48, atol=1e-5)
                self.assertFalse(np.any(unpacked_body[join_verts]))


# ---------------------------------------------------------------------------
# 3. hair_weights.py
# ---------------------------------------------------------------------------

class TestHairWeights(unittest.TestCase):
    def test_joints_chains_spread_freedom_and_four_tie_breaking(self) -> None:
        rows = hair_weights.joints()
        self.assertEqual(len(rows), 40)
        by_name = {r[0]: r for r in rows}
        for chain in hair_weights.ORDER:
            self.assertEqual(by_name[f"hair_{chain}_01"][1], "head")
            self.assertEqual(by_name[f"hair_{chain}_02"][1], f"hair_{chain}_01")
        for left in ("backl", "outl", "sidel"):
            right = left[:-1] + "r"
            for (xl, yl, zl), (xr, yr, zr) in zip(hair_weights.CHAINS[left], hair_weights.CHAINS[right]):
                self.assertAlmostEqual(xr, 0.0066 - xl, places=6)
                self.assertEqual((yl, zl), (yr, zr))

        pts = hair_weights.CHAINS["back"]
        z_samples = np.array([1.56, 1.47, 1.32, 1.005, 0.90])
        u = hair_weights.along(pts, z_samples)
        self.assertLess(u[0], 0.0)
        self.assertAlmostEqual(u[1], 0.0, places=6)
        self.assertAlmostEqual(u[2], 2.0, places=6)
        self.assertAlmostEqual(u[3], 6.0, places=6)

        cw = hair_weights.chain_weights(pts, z_samples, first=3, wide=12)
        self.assertTrue(np.allclose(cw.sum(1), 1.0))
        self.assertAlmostEqual(cw[0, 0], 1.0)
        self.assertAlmostEqual(cw[-1, 8], 1.0)
        self.assertTrue(np.all(cw >= 0.0))

        v_spread = np.array([[-0.20, 0.1, 1.30], [0.003, 0.1, 1.30], [0.20, 0.1, 1.30]])
        sp = hair_weights.spread(v_spread)
        self.assertTrue(np.allclose(sp.sum(1), 1.0))
        self.assertAlmostEqual(sp[0, 0], 1.0)
        self.assertEqual(int(np.argmax(sp[1])), 2)
        self.assertAlmostEqual(sp[2, 4], 1.0)

        free = hair_weights.freedom(np.array([1.50, 1.30, 1.00]))
        self.assertAlmostEqual(free[0], 1.0)
        self.assertAlmostEqual(free[1], hair_weights.FUSED_SHARE)
        self.assertAlmostEqual(free[2], 1.0)

        # Verify tie-breaking branch in `four()` when >4 columns share equal weight.
        tied = np.array([[1.0 / 6.0] * 6 + [0.0, 0.0], [0.5, 0.3, 0.1, 0.05, 0.04, 0.01, 0.0, 0.0]])
        reduced = hair_weights.four(tied)
        self.assertTrue(np.allclose(reduced.sum(1), 1.0))
        self.assertTrue(np.all((reduced > 0).sum(1) <= 4))
        self.assertTrue(np.allclose(reduced[0, :4], 0.25))
        self.assertTrue(np.allclose(reduced[0, 4:], 0.0))

        base = np.array([[1.0, 0.0], [0.0, 1.0]])
        ch = np.array([[0.0, 1.0], [1.0, 0.0]])
        self.assertTrue(np.allclose(hair_weights.blended(base, ch, np.array([0.0, 0.25])), [[1.0, 0.0], [0.25, 0.75]]))

    def test_distance_body_weights_all_card_types_and_strand_weights(self) -> None:
        joint_names = ["head", "spine_01"]
        rows = hair_weights.joints()
        wide = len(joint_names) + len(rows)

        # Main fused hair (z in [1.10, 1.46], y=0.10) joined along z=1.46 to skin (z in [1.46, 1.54]),
        # plus face-framing hair (y=-0.05 -> excluded by y > -0.03) and crown hair (z > 1.52 -> excluded).
        hair_main = _make_grid(3, 4, (-0.06, 0.06), (1.10, 1.46), 0.10, (0.0, 1.0, 0.0, 1.0), mat=0)
        skin_main = _make_grid(3, 1, (-0.06, 0.06), (1.46, 1.54), 0.10, (0.0, 1.0, 0.0, 1.0), mat=0)
        cheek_hair = _make_grid(1, 1, (0.05, 0.07), (1.35, 1.42), -0.05, (0.0, 1.0, 0.0, 1.0), mat=0)

        # All 4 card branches (m = 2):
        card_head = _make_grid(1, 1, (-0.02, 0.02), (1.52, 1.58), 0.08, (0.0, 1.0, 0.0, 1.0), mat=2)
        card_sidel = _make_grid(1, 2, (0.07, 0.09), (1.30, 1.44), -0.06, (0.0, 1.0, 0.0, 1.0), mat=2)
        card_outr = _make_grid(1, 2, (-0.11, -0.09), (1.30, 1.44), 0.03, (0.0, 1.0, 0.0, 1.0), mat=2)
        card_back = _make_grid(1, 2, (-0.02, 0.02), (1.10, 1.40), 0.11, (0.0, 1.0, 0.0, 1.0), mat=2)

        body = _merge_meshes(
            [hair_main, skin_main, cheek_hair, card_head, card_sidel, card_outr, card_back],
            joint_names,
            default_joint="spine_01",
        )
        n_hm = len(hair_main["t"])
        n_sm = len(skin_main["t"])
        n_ch = len(cheek_hair["t"])
        label = np.full(len(body["t"]), -1, dtype="i4")
        label[:n_hm] = regions.HAIR
        label[n_hm : n_hm + n_sm] = regions.SKIN
        label[n_hm + n_sm : n_hm + n_sm + n_ch] = regions.HAIR

        # Geodesic distance from join increases monotonically down the main hair strip.
        main_mask = body["m"] == 0
        reach = hair_weights.distance_from_join(body["v"].astype("f8"), body["t"][main_mask], label[main_mask] == regions.HAIR)
        v_hm = body["v"][: len(hair_main["v"])]
        self.assertTrue(np.allclose(reach[: len(hair_main["v"])][np.isclose(v_hm[:, 2], 1.46)], 0.0))
        self.assertGreater(reach[: len(hair_main["v"])][np.isclose(v_hm[:, 2], 1.10)].min(), 0.30)

        new, changed, share, kinds = hair_weights.body_weights(body, label, wide)
        self.assertEqual(sorted(kinds.values()), ["back", "head", "outr", "sidel"])
        self.assertTrue(np.allclose(new.sum(1), 1.0))
        self.assertTrue(np.all((new > 1e-4).sum(1) <= 4))
        self.assertGreater(int(changed.sum()), 0)
        # Cheek lock (y = -0.05) stays unmoved.
        cheek_start = len(hair_main["v"]) + len(skin_main["v"])
        cheek_end = cheek_start + len(cheek_hair["v"])
        self.assertFalse(np.any(changed[cheek_start:cheek_end]))
        self.assertTrue(np.all(share >= 0.0) and np.all(share <= 1.0))

        # Strand weights: lash (z > 1.42), center (|x| < 0.07), left jaw, right jaw.
        lash = _make_grid(1, 1, (0.03, 0.05), (1.48, 1.50), -0.09, (0.0, 1.0, 0.0, 1.0))
        center = _make_grid(1, 1, (-0.01, 0.01), (1.35, 1.42), -0.05, (0.0, 1.0, 0.0, 1.0))
        sidel = _make_grid(1, 3, (0.08, 0.095), (1.30, 1.46), -0.04, (0.0, 1.0, 0.0, 1.0))
        sider = _make_grid(1, 3, (-0.095, -0.08), (1.30, 1.46), -0.04, (0.0, 1.0, 0.0, 1.0))
        strands = _merge_meshes([lash, center, sidel, sider], joint_names, default_joint="head")
        fine, fine_changed = hair_weights.strand_weights(strands, joint_names, wide)
        self.assertTrue(np.allclose(fine.sum(1), 1.0))
        self.assertTrue(np.all((fine > 1e-4).sum(1) <= 4))
        n_skip = len(lash["v"]) + len(center["v"])
        self.assertFalse(np.any(fine_changed[:n_skip]))
        self.assertTrue(np.any(fine_changed[n_skip:]))
        # Top root vertices of side strands keep 100% head weight (grip == 0).
        sidel_top = (strands["v"][:, 0] > 0.07) & np.isclose(strands["v"][:, 2], 1.46, atol=1e-5)
        self.assertFalse(np.any(fine_changed[sidel_top]))

    def test_main_writes_weights_and_rejects_non_head_strands(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, maps, _, _ = _build_region_fixture(root)
            with (
                mock.patch.object(regions, "ROOT", root),
                mock.patch.object(regions, "WORK", work),
                mock.patch.object(regions, "MAPS", maps),
                mock.patch.object(hair_weights, "WORK", work),
            ):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    hair_weights.main()
                self.assertIn("HERO weights 40 joints", buf.getvalue())
                with np.load(work / "weights.npz") as saved:
                    self.assertEqual(len(saved["names"]), 6 + 40)
                    self.assertTrue(np.allclose(saved["body"].sum(1), 1.0, atol=1e-5))
                    self.assertTrue(np.allclose(saved["strands"].sum(1), 1.0, atol=1e-5))
                joints_json = json.loads((work / "joints.json").read_text(encoding="utf8"))
                self.assertEqual(len(joints_json), 40)

                # Corrupt HuaYan_Lashes so head weight < 1.0 -> must raise ValueError.
                bad_strands = {k: v.copy() for k, v in regions.load("HuaYan_Lashes").items()}
                bad_strands["w"][0, 0] = 0.5
                bad_strands["w"][0, 1] = 0.5
                np.savez(work / "HuaYan_Lashes.npz", **bad_strands)
                with self.assertRaisesRegex(ValueError, "Expected every lash"):
                    hair_weights.main()


# ---------------------------------------------------------------------------
# 4. sandal_weights.py
# ---------------------------------------------------------------------------

class TestSandalWeights(unittest.TestCase):
    NAMES = [
        "spine_01",
        "calf_l",
        "calf_twist_01_l",
        "calf_twist_02_l",
        "foot_l",
        "ball_l",
        "calf_r",
        "calf_twist_01_r",
        "calf_twist_02_r",
        "foot_r",
        "ball_r",
    ]

    def _make_feet_fixture(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Build left and right foot+shin grids spanning heel, strap (0.094..0.116), and calf."""
        left = _make_grid(2, 10, (0.06, 0.12), (0.01, 0.22), 0.03, (0.0, 1.0, 0.0, 1.0))
        right = _make_grid(2, 10, (-0.12, -0.06), (0.01, 0.22), 0.03, (0.0, 1.0, 0.0, 1.0))
        body = _merge_meshes([left, right], self.NAMES, default_joint="spine_01")
        v = body["v"].astype("f8")
        w = np.zeros((len(v), len(self.NAMES)), dtype="f8")
        for side, sign in sandal_weights.SIDES:
            mine = v[:, 0] * sign > 0.0
            shin = self.NAMES.index(f"calf_twist_01_{side}")
            foot = self.NAMES.index(f"foot_{side}")
            # Put 80% on shin and 20% on foot so sandals initially lift with the shin.
            w[mine, shin] = 0.8
            w[mine, foot] = 0.2
        return v, body["t"], w

    def test_seat_turn_bend_and_report_heel_stability(self) -> None:
        rot90 = sandal_weights.turn(90.0)
        self.assertTrue(np.allclose(rot90 @ np.array([0.0, 1.0, 0.0]), [0.0, 0.0, 1.0]))
        self.assertAlmostEqual(float(np.linalg.det(rot90)), 1.0)

        v, tri, old = self._make_feet_fixture()
        # Add a tiny-shin-weight vertex at z=0.095 so kept < 1e-4 snap-to-zero runs,
        # and a vertex above SHIN (z=0.22) that stays untouched.
        extra_v = np.array([[0.08, 0.03, 0.095], [0.08, 0.03, 0.122]])
        extra_w = np.zeros((2, len(self.NAMES)), dtype="f8")
        extra_w[0, self.NAMES.index("calf_twist_01_l")] = 5e-5
        extra_w[0, self.NAMES.index("foot_l")] = 1.0 - 5e-5
        extra_w[1, self.NAMES.index("calf_twist_01_l")] = 0.2  # already < share*total (0.5)
        extra_w[1, self.NAMES.index("foot_l")] = 0.8
        v_all = np.vstack([v, extra_v])
        w_all = np.vstack([old, extra_w])

        seated, changed = sandal_weights.seat(v_all, w_all, self.NAMES)
        self.assertTrue(np.allclose(seated.sum(1), 1.0))
        # Below STRAP -> 100% foot, 0% shin.
        low_l = (v_all[:, 0] > 0.0) & (v_all[:, 2] <= sandal_weights.STRAP)
        self.assertTrue(np.allclose(seated[low_l, self.NAMES.index("calf_twist_01_l")], 0.0))
        self.assertTrue(np.allclose(seated[low_l, self.NAMES.index("foot_l")], 1.0))
        # Above SHIN -> untouched.
        high = v_all[:, 2] >= sandal_weights.SHIN
        self.assertFalse(np.any(changed[high]))
        # Tiny kept snapped to zero; lower shin share never increased.
        self.assertEqual(seated[-2, self.NAMES.index("calf_twist_01_l")], 0.0)
        self.assertAlmostEqual(seated[-1, self.NAMES.index("calf_twist_01_l")], 0.2)

        # Verify bend rotates ball_l vertices with toe angle and keeps rigid foot fixed.
        w_ball = np.zeros((2, len(self.NAMES)))
        w_ball[0, self.NAMES.index("foot_l")] = 1.0
        w_ball[1, self.NAMES.index("ball_l")] = 1.0
        pts = np.array([[0.08, 0.02, 0.02], [0.08, -0.12, 0.02]])
        bent = sandal_weights.bend(pts, w_ball, self.NAMES, "l", ankle=30.0, toe=20.0)
        self.assertTrue(np.allclose(bent[0], pts[0]))
        self.assertGreater(np.linalg.norm(bent[1] - pts[1]), 0.005)

        # Behavioral report check: seating sandals drops heel drift to 0 cm across all 6 angles.
        new_base, _ = sandal_weights.seat(v, old, self.NAMES)
        rows = sandal_weights.report(v, tri, old, new_base, self.NAMES)
        self.assertEqual(len(rows), 6)
        for row in rows.values():
            self.assertGreater(row["before"]["heelMeanCm"], 0.5)
            self.assertEqual(row["after"]["heelMeanCm"], 0.0)
            self.assertEqual(row["after"]["heelMaxCm"], 0.0)

    def test_main_updates_weights_writes_report_and_rejects_overlap(self) -> None:
        v, tri, old = self._make_feet_fixture()
        with tempfile.TemporaryDirectory() as td:
            work = Path(td) / "work"
            work.mkdir()
            report_path = Path(td) / "sandal_check.json"
            np.savez(
                work / "BodyClean.npz",
                v=v.astype("f4"),
                t=tri,
                w=old.astype("f4"),
                names=np.array(self.NAMES),
            )
            np.savez(
                work / "weights.npz",
                body=old.astype("f4"),
                body_loose=np.zeros(len(v), dtype=bool),
                names=np.array(self.NAMES),
            )
            with (
                mock.patch.object(regions, "WORK", work),
                mock.patch.object(sandal_weights, "WORK", work),
                mock.patch.object(sandal_weights, "REPORT", report_path),
            ):
                buf1 = io.StringIO()
                with mock.patch.object(sys, "argv", ["sandal_weights.py"]), contextlib.redirect_stdout(buf1):
                    sandal_weights.main()
                self.assertIn("HERO sandals", buf1.getvalue())
                self.assertFalse(report_path.exists())
                with np.load(work / "weights.npz") as updated:
                    self.assertGreater(int(updated["body_sandal"].sum()), 0)
                    first_body = updated["body"].copy()

                # Running again with --report is idempotent on weights and writes JSON report.
                buf2 = io.StringIO()
                with mock.patch.object(sys, "argv", ["sandal_weights.py", "--report"]), contextlib.redirect_stdout(buf2):
                    sandal_weights.main()
                self.assertIn("l +35", buf2.getvalue())
                self.assertTrue(report_path.is_file())
                rep = json.loads(report_path.read_text(encoding="utf8"))
                self.assertEqual(rep["schemaVersion"], 1)
                self.assertEqual(len(rep["angles"]), 6)
                with np.load(work / "weights.npz") as second:
                    self.assertTrue(np.allclose(second["body"], first_body))

                # Overlapping body_loose with sandal vertices raises ValueError.
                bad_loose = np.ones(len(v), dtype=bool)
                np.savez(work / "weights.npz", body=old.astype("f4"), body_loose=bad_loose, names=np.array(self.NAMES))
                with mock.patch.object(sys, "argv", ["sandal_weights.py"]):
                    with self.assertRaisesRegex(ValueError, "sandals and the hair overlap"):
                        sandal_weights.main()


class TestHipWeights(unittest.TestCase):
    def setUp(self):
        # A rear seam, mirrored inner thighs, a clasp, its backing and three out-of-bounds vertices.
        names = ["pelvis", "spine_01", "thigh_l", "thigh_twist_01_l", "thigh_twist_02_l",
                 "thigh_r", "thigh_twist_01_r", "thigh_twist_02_r"]
        v = np.array([[.09, 6.41, 79.2], [.56, 6.33, 78.91], [.9, -3., 73.], [-.9, -3., 73.],
                      [0., -13., 88.], [0., -12., 88.], [19., 1., 80.], [5., 1., 65.], [1., 2., 99.],
                      [.2, -11., 88.], [5., 2., 85.], [5., -6., 79.]], dtype="f4") / 100.
        weights = np.zeros((len(v), len(names)), dtype="f4")
        weights[:, [0, 1, 2, 5]] = [.5, .1, .2, .2]
        weights[0, [0, 1, 2, 5]] = [.65, 0., .08, .27]
        weights[1, [0, 1, 2, 5]] = [.48, 0., .39, .13]
        weights[2, [1, 4]] = [0., .1]
        weights[3, [1, 7]] = [0., .1]
        tri = np.array([[0, 1, 2], [3, 4, 5], [6, 7, 8], [9, 10, 11], [4, 5, 10]])
        self.body = dict(v=v, w=weights, names=np.array(names), t=tri, m=np.array([0, 0, 0, 0, 1]))

    def test_seam_and_independent_legs(self):
        rows, painted = hip_weights.repair(self.body)
        self.assertEqual(rows.tolist(), [0, 1, 2, 3, 11])
        self.assertTrue(np.all(painted >= 0.))
        self.assertTrue(np.allclose(painted.sum(1), 1., rtol=0., atol=2e-7))
        self.assertLessEqual(int((painted > 0.).sum(1).max()), 4)
        np.testing.assert_array_equal(painted[:, [1, 4, 7]], self.body["w"][rows][:, [1, 4, 7]])
        self.assertFalse(painted[[0, 1, 2, 4], 5:].any())
        self.assertFalse(painted[3, 2:5].any())
        np.testing.assert_allclose(painted[2, 2:5], painted[3, 5:])

        # Swing the two thighs in opposition about their rest height. Check the same edge at both extremes.
        edge = self.body["v"][:2] - [0., 0., .85]
        rest = np.linalg.norm(edge[1] - edge[0])

        def length(weights, angle):
            c, s = np.cos(angle), np.sin(angle)
            rotation = np.array([[1., 0., 0.], [0., c, -s], [0., s, c]])
            result = weights[:2, :1] * edge
            for start, turn in ((2, rotation), (5, rotation.T)):
                result += weights[:2, start:start + 3].sum(1, keepdims=True) * (edge @ turn)
            return np.linalg.norm(result[1] - result[0])

        for angle in (-1., 1.):
            self.assertGreater(length(self.body["w"], angle), 4. * rest)
            self.assertLess(abs(length(painted, angle) - rest), .25 * rest)

    def test_cache_round_trip_and_guards(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            work = Path(folder)
            np.savez(work / "BodyClean.npz", **self.body)
            data = dict(body=np.pad(self.body["w"], ((0, 0), (0, 1))), names=np.append(self.body["names"], "hair_back_01"),
                        body_loose=np.zeros(12, bool), body_sandal=np.zeros(12, bool))
            data["body"][8] = 0.
            data["body"][8, -1] = 1.
            path = work / "weights.npz"
            np.savez(path, **data)
            with mock.patch.object(regions, "WORK", work), mock.patch.object(hip_weights, "WORK", work):
                hip_weights.main()
                first = regions.load("weights")
                mask = first["body_hip"]
                self.assertEqual(int(mask.sum()), 5)
                np.testing.assert_array_equal(first["body"][~mask], data["body"][~mask])
                hip_weights.main()
                np.testing.assert_array_equal(regions.load("weights")["body"], first["body"])
                data["body_sandal"][2] = True
                np.savez(path, **data)
                with self.assertRaisesRegex(ValueError, "overlap"):
                    hip_weights.main()
                data["names"] = data["names"][::-1]
                np.savez(path, **data)
                with self.assertRaisesRegex(ValueError, "joint orders"):
                    hip_weights.main()
        self.body["w"][0, 1] = 1.
        with self.assertRaisesRegex(ValueError, "No room"):
            hip_weights.repair(self.body)


# ---------------------------------------------------------------------------
# 5. limb_girth.py
# ---------------------------------------------------------------------------

class TestLimbGirth(unittest.TestCase):
    def test_matrices_and_outline_geometry(self) -> None:
        # Non-unit quaternion for 90 deg rotation around Z: (0, 0, 1, 1) -> normalized (0, 0, s, c).
        mats = limb_girth.matrices([[10.0, 20.0, 30.0, 0.0, 0.0, 0.0, 2.0], [1.0, 2.0, 3.0, 0.0, 0.0, 1.0, 1.0]])
        self.assertTrue(np.allclose(mats[0, :3, :3], np.eye(3)))
        self.assertTrue(np.allclose(mats[0, :3, 3], [10.0, 20.0, 30.0]))
        self.assertTrue(np.allclose(mats[1, :3, :3] @ np.array([1.0, 0.0, 0.0]), [0.0, 1.0, 0.0]))
        self.assertAlmostEqual(float(np.linalg.det(mats[1, :3, :3])), 1.0)

        square = np.array([[0.0, 0.0, 5.0], [2.0, 0.0, 5.0], [2.0, 2.0, 5.0], [0.0, 2.0, 5.0]])
        self.assertAlmostEqual(limb_girth.outline(square, np.array([0.0, 0.0, 3.0])), 8.0, places=6)

    def test_measure_preserves_rigid_girth_and_detects_wrong_axis_twist(self) -> None:
        # Build rest pose for all 12 limb joints (6 per side) in Unreal cm (+X forward, -Y left, +Z up).
        rest: dict[str, list[float]] = {}
        for side, y_sign in (("l", -1.0), ("r", 1.0)):
            rest[f"upperarm_{side}"] = [0.0, y_sign * 15.0, 140.0, 0.0, 0.0, 0.0, 1.0]
            rest[f"lowerarm_{side}"] = [0.0, y_sign * 35.0, 140.0, 0.0, 0.0, 0.0, 1.0]
            rest[f"hand_{side}"] = [0.0, y_sign * 55.0, 140.0, 0.0, 0.0, 0.0, 1.0]
            rest[f"thigh_{side}"] = [0.0, y_sign * 10.0, 85.0, 0.0, 0.0, 0.0, 1.0]
            rest[f"calf_{side}"] = [0.0, y_sign * 10.0, 45.0, 0.0, 0.0, 0.0, 1.0]
            rest[f"foot_{side}"] = [0.0, y_sign * 10.0, 5.0, 0.0, 0.0, 0.0, 1.0]
        names = list(rest.keys())

        # Create a 6-vertex hexagonal ring around each limb midpoint, 50/50 owned by (a, b).
        verts_src, tris, weights_rows = [], [], []
        angles = np.linspace(0.0, 2.0 * np.pi, 6, endpoint=False)
        for _limb, (a, b) in limb_girth.LIMBS.items():
            for side in "lr":
                p0 = np.array(rest[f"{a}_{side}"][:3])
                p1 = np.array(rest[f"{b}_{side}"][:3])
                mid = 0.5 * (p0 + p1)
                axis = (p1 - p0) / np.linalg.norm(p1 - p0)
                u = np.cross(axis, np.eye(3)[np.argmin(np.abs(axis))])
                u /= np.linalg.norm(u)
                w_vec = np.cross(axis, u)
                base_idx = len(verts_src)
                for ang in angles:
                    p_cm = mid + 4.0 * (np.cos(ang) * u + np.sin(ang) * w_vec)
                    # Invert limb_girth transform: v_cm = (-y_src, -x_src, z_src) * 100
                    verts_src.append((-p_cm[1] / 100.0, -p_cm[0] / 100.0, p_cm[2] / 100.0))
                    row = np.zeros(len(names), dtype="f4")
                    row[names.index(f"{a}_{side}")] = 0.5
                    row[names.index(f"{b}_{side}")] = 0.5
                    weights_rows.append(row)
                for k in range(4):
                    tris.append((base_idx, base_idx + k + 1, base_idx + k + 2))

        # Clips: rest (identity), rigid_shift (all joints translated +10 cm), bad_twist (distal rotated 150 deg).
        rigid = {n: [row[0] + 10.0, row[1], row[2], 0.0, 0.0, 0.0, 1.0] for n, row in rest.items()}
        half_ang = np.radians(150.0) * 0.5
        s_t, c_t = float(np.sin(half_ang)), float(np.cos(half_ang))
        twisted = {}
        for n, row in rest.items():
            if n.startswith(("lowerarm_", "hand_")):
                # 150 deg around Y (arm axis) -> candy-wrapper pinch to cos(75 deg) ~= 0.2588
                twisted[n] = [*row[:3], 0.0, s_t, 0.0, c_t]
            elif n.startswith(("calf_", "foot_")):
                # 150 deg around Z (leg axis)
                twisted[n] = [*row[:3], 0.0, 0.0, s_t, c_t]
            else:
                twisted[n] = list(row)

        with tempfile.TemporaryDirectory() as td:
            work = Path(td) / "work"
            work.mkdir()
            np.savez(
                work / "BodyClean.npz",
                v=np.array(verts_src, dtype="f4"),
                t=np.array(tris, dtype="i4"),
                m=np.zeros(len(tris), dtype="i4"),
            )
            np.savez(work / "weights.npz", body=np.array(weights_rows, dtype="f4"), names=np.array(names))
            clip_json = Path(td) / "clips.json"
            clip_json.write_text(
                json.dumps({"rest": rest, "clips": {"rest": rest, "rigid": rigid, "twisted": twisted}}),
                encoding="utf8",
            )
            with mock.patch.object(regions, "WORK", work):
                rows = limb_girth.measure(clip_json)

        self.assertEqual(len(rows), 3 * 8)
        by_clip = {c: [r for r in rows if r["clip"] == c] for c in ("rest", "rigid", "twisted")}
        self.assertTrue(all(r["ratio"] == 1.0 and r["vertices"] == 6 for r in by_clip["rest"]))
        self.assertTrue(all(r["ratio"] == 1.0 for r in by_clip["rigid"]))
        # Upper arm and thigh have 50/50 split across proximal (0 deg) and distal (150 deg) -> candy-wrapper collapse!
        pinched = [r for r in by_clip["twisted"] if r["limb"].startswith(("upper arm", "thigh"))]
        self.assertTrue(all(0.20 < r["ratio"] < 0.35 for r in pinched))


# ---------------------------------------------------------------------------
# 6. shading_data.py
# ---------------------------------------------------------------------------

class TestShadingData(unittest.TestCase):
    def test_surface_axes_strokes_smoothed_directions_and_corner_frame(self) -> None:
        v = np.array([[0.0, 0.0, 0.0], [2.0, 0.0, 0.0], [0.0, 0.0, 4.0]])
        tri = np.array([[0, 1, 2]])
        uv = np.array([[[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]]])
        pu, pv = shading_data.surface_axes(v, tri, uv)
        self.assertTrue(np.allclose(pu[0], [2.0, 0.0, 0.0]))
        self.assertTrue(np.allclose(pv[0], [0.0, 0.0, 4.0]))

        # Degenerate UV area stays finite.
        bad_uv = np.zeros_like(uv)
        pu_d, pv_d = shading_data.surface_axes(v, tri, bad_uv)
        self.assertTrue(np.all(np.isfinite(pu_d)) and np.all(np.isfinite(pv_d)))

        # Vertical stripes in texture -> gradient along U -> strokes point along V (Z axis).
        img = np.zeros((64, 64, 3), dtype="u1")
        for col in range(0, 64, 4):
            img[:, col : col + 2] = 220
        with tempfile.TemporaryDirectory() as td:
            maps = Path(td)
            Image.fromarray(img).save(maps / "T_HuaYan_Body_D.png")
            with mock.patch.object(shading_data, "MAPS", maps):
                grid = _make_grid(4, 4, (-0.08, 0.08), (1.20, 1.50), 0.10, (0.1, 0.9, 0.1, 0.9))
                uv_tri = grid["uv"][grid["l"]].astype("f8")
                xx, _xy, yy = shading_data.painted_lines(uv_tri)
                self.assertGreater(float(xx.mean()), float(yy.mean()) * 5.0)

                tens = shading_data.strokes(grid["v"], grid["t"], uv_tri)
                self.assertEqual(tens.shape, (len(grid["t"]), 3, 3))
                a, b, _ = regions.neighbours(regions.weld(grid["v"])[grid["t"]])
                sm = shading_data.smoothed(tens, np.ones(len(tens)), a, b, rounds=4)
                self.assertEqual(sm.shape, tens.shape)

                # Test directions() sign flips on both start face (line[start, 2] > 0) and BFS neighbor flip.
                real_eigh = np.linalg.eigh

                def _alternating_eigh(mat: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
                    vals, vecs = real_eigh(mat)
                    # Force lowest face eigenvector to point +Z and alternate signs on odd faces.
                    vecs = vecs.copy()
                    for idx in range(len(vecs)):
                        if vecs[idx, 2, 2] < 0.0:
                            vecs[idx, :, 2] *= -1.0
                        if idx % 2 == 1:
                            vecs[idx, :, 2] *= -1.0
                    return vals, vecs

                with mock.patch.object(np.linalg, "eigh", side_effect=_alternating_eigh):
                    line, normals, area = shading_data.directions(grid["v"], grid["t"], uv_tri)
                self.assertTrue(np.allclose(np.linalg.norm(line, axis=1), 1.0))
                self.assertTrue(np.all(np.abs((line * normals).sum(1)) < 1e-6))
                self.assertTrue(np.all((line[a] * line[b]).sum(1) > 0.5))
                self.assertLess(float(line[:, 2].mean()), -0.8)

                along_u, along_v = shading_data.corner_frame(
                    grid["v"], grid["t"], uv_tri, grid["l"], area, grid["loop_n"].astype("f8")
                )
                n_flat = grid["loop_n"][grid["l"]].reshape(-1, 3)
                self.assertTrue(np.allclose(np.linalg.norm(along_u, axis=1), 1.0))
                self.assertTrue(np.allclose(np.linalg.norm(along_v, axis=1), 1.0))
                self.assertTrue(np.all(np.abs((along_u * n_flat).sum(1)) < 1e-5))
                self.assertTrue(np.all(np.abs((along_v * n_flat).sum(1)) < 1e-5))

    def test_main_writes_shading_npz_with_hairline_depth_and_lashes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, maps, _, counts = _build_region_fixture(root)
            with (
                mock.patch.object(regions, "ROOT", root),
                mock.patch.object(regions, "WORK", work),
                mock.patch.object(regions, "MAPS", maps),
                mock.patch.object(shading_data, "WORK", work),
                mock.patch.object(shading_data, "MAPS", maps),
            ):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    shading_data.main()
                self.assertIn("HERO shading 80 hair, 16 eye and 2 lash triangles", buf.getvalue())
                with np.load(work / "shading.npz") as npz:
                    data = {k: npz[k] for k in npz.files}
                self.assertEqual(int(data["hair"].sum()), counts["hair"])
                self.assertEqual(int(data["eye"].sum()), counts["eye"])
                self.assertEqual(int(data["lash"].sum()), counts["lash_tris"])

                body = regions.load("BodyClean")
                hair_loops = body["l"][data["hair"]].ravel()
                hair_col = data["colour"][hair_loops]
                # R and G encode unit tangent vector mapped to [0, 1]; B ramps 0..1 over 8 mm hairline.
                rg = hair_col[:, :2] * 2.0 - 1.0
                self.assertTrue(np.allclose(np.linalg.norm(rg, axis=1), 1.0, atol=1e-4))
                self.assertAlmostEqual(float(hair_col[:, 2].min()), 0.0, places=5)
                self.assertAlmostEqual(float(hair_col[:, 2].max()), 1.0, places=5)


# ---------------------------------------------------------------------------
# 7. proof_rules.py (extra edge & failure branches)
# ---------------------------------------------------------------------------

class TestProofRulesExtra(unittest.TestCase):
    NAMES = ["head", "spine_01", "calf_twist_01_l", "foot_l", "calf_twist_01_r", "foot_r", "hair_back_01"]

    def _base_mesh(self) -> tuple[dict[str, np.ndarray], dict[str, np.ndarray], np.ndarray, np.ndarray, np.ndarray]:
        v = np.array([
            [0.0, 0.05, 1.30], [0.02, 0.05, 1.30], [0.02, 0.05, 1.32], [0.0, 0.05, 1.32],
            [0.05, 0.10, 1.30], [0.07, 0.10, 1.30], [0.07, 0.10, 1.32], [0.05, 0.10, 1.32],
            [0.10, 0.0, 0.02], [0.12, 0.0, 0.02], [0.10, 0.0, 0.04],
            [0.10, 0.0, 0.65], [0.12, 0.0, 0.65], [0.10, 0.0, 0.67],
        ], dtype="f8")
        polys = [(0, 1, 2, 3), (4, 5, 6, 7), (8, 9, 10), (11, 12, 13)]
        size = np.array([len(p) for p in polys])
        loop_v = np.concatenate(polys)
        source = {
            "v": v,
            "poly_size": size,
            "poly_start": np.cumsum(size) - size,
            "loop_v": loop_v,
            "loop_uv": v[loop_v][:, [0, 2]],
            "loop_n": np.tile([0.0, 1.0, 0.0], (len(loop_v), 1)),
            "loop_colour": np.full((len(loop_v), 4), 0.5),
            "poly_slot": np.array(["M_SJ_HuaYan_Jewelry", "M_SJ_HuaYan_Body", "M_SJ_Damask", "M_SJ_HuaYan_Body"]),
        }
        faces = np.array([(0, 1, 2), (0, 2, 3), (4, 5, 7), (5, 6, 7), (8, 9, 10), (11, 12, 13)])
        copy = {
            "v": v.copy(),
            "faces": faces,
            "uv": v[faces][:, :, [0, 2]],
            "normal": np.tile([0.0, 1.0, 0.0], (len(faces), 3, 1)),
            "colour": np.full((len(faces), 3, 4), 0.5),
            "slot": np.array([
                "M_SJ_HuaYan_Jewelry",
                "M_SJ_HuaYan_Jewelry",
                "M_SJ_HuaYan_Eye",
                "M_SJ_HuaYan_Hair",
                "M_SJ_HuaYan_Strands",
                "M_SJ_HuaYan_Body",
            ]),
        }
        before = np.zeros((len(v), len(self.NAMES)))
        before[:, 1] = 1.0
        before[8:11] = 0.0
        before[8:11, 2] = 1.0
        after = before.copy()
        after[4:8] = 0.0
        after[4:8, 6] = 1.0
        after[8:11] = 0.0
        after[8:11, 3] = 1.0
        loose = np.zeros(len(v), dtype=bool)
        loose[4:8] = True
        return source, copy, before, after, loose

    def test_weights_count_sum_and_same_weights(self) -> None:
        source, _, before, after, loose = self._base_mesh()
        self.assertEqual(proof_rules.same_weights(after, after)[1], [])
        self.assertTrue(proof_rules.same_weights(after, before)[1])

        # 5 influences on a hair vertex triggers count.max() > 4.
        too_many = after.copy()
        too_many[4] = [0.2, 0.2, 0.2, 0.2, 0.0, 0.0, 0.2]
        _, faults_many = proof_rules.weights(source["v"], before, too_many, self.NAMES, loose)
        self.assertTrue(any("influences" in f for f in faults_many))

        # 0 influences and bad sum triggers count.min() < 1 and sum check.
        zero_w = after.copy()
        zero_w[4] = 0.0
        _, faults_zero = proof_rules.weights(source["v"], before, zero_w, self.NAMES, loose)
        self.assertTrue(any("influences" in f for f in faults_zero))

    def test_surface_error_paths_and_back_to_back_faces(self) -> None:
        source, copy, before, after, loose = self._base_mesh()
        # SPLIT mapping allows Eye/Hair -> Body and Strands -> Damask.
        rep, faults = proof_rules.surface(source, copy)
        self.assertEqual(faults, [])
        self.assertEqual(rep["changedSlots"], 0)

        # Vertex count mismatch exits early with empty report dict.
        short = {**copy, "v": copy["v"][:-1]}
        self.assertEqual(proof_rules.surface(source, short)[0], {})
        self.assertIn("vertices instead of", proof_rules.surface(source, short)[1][0])

        # Non-tri/quad polygon arity raises ValueError.
        bad_poly = {**source, "poly_size": np.array([5, 4, 3, 3])}
        with self.assertRaisesRegex(ValueError, "Only triangles and quads"):
            proof_rules.surface(bad_poly, copy)

        # Unknown face referencing valid vertices not forming an approved polygon.
        unknown = {**copy, "faces": copy["faces"].copy()}
        unknown["faces"][-1] = (0, 8, 11)
        rep_u, faults_u = proof_rules.surface(source, unknown)
        self.assertEqual(rep_u["unknownFaces"], 1)
        self.assertTrue(any("do not exist" in f for f in faults_u))

        # Back-to-back approved triangles sharing exact 3 vertices with distinct UVs match nearest UV on step=1.
        b2b_v = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
        b2b_src = {
            "v": b2b_v,
            "poly_size": np.array([3, 3]),
            "poly_start": np.array([0, 3]),
            "loop_v": np.array([0, 1, 2, 0, 2, 1]),
            "loop_uv": np.array([[0.0, 0.0], [0.2, 0.0], [0.0, 0.2], [0.8, 0.8], [0.8, 1.0], [1.0, 0.8]]),
            "loop_n": np.tile([0.0, 1.0, 0.0], (6, 1)),
            "poly_slot": np.array(["M_SJ_HuaYan_Body", "M_SJ_HuaYan_Body"]),
        }
        b2b_copy = {
            "v": b2b_v.copy(),
            "faces": np.array([[0, 2, 1], [0, 1, 2]]),
            "uv": np.array([[[0.8, 0.8], [0.8, 1.0], [1.0, 0.8]], [[0.0, 0.0], [0.2, 0.0], [0.0, 0.2]]]),
            "slot": np.array(["M_SJ_HuaYan_Body", "M_SJ_HuaYan_Body"]),
        }
        b2b_rep, b2b_faults = proof_rules.surface(b2b_src, b2b_copy)
        self.assertEqual(b2b_faults, [])
        self.assertEqual(b2b_rep["maxUvDelta"], 0.0)
        self.assertNotIn("colourFaces", b2b_rep)

        # Exercises wrong_copies when slot[0] is already M_SJ_HuaYan_Jewelry.
        refused = proof_rules.wrong_copies(source, copy, before, after, self.NAMES, loose)
        self.assertTrue(all(refused.values()))

    def test_materials_list_length_and_dict_key_diffs(self) -> None:
        want = {"M_A": {"scalars": {"a": 1.0}, "vectors": {"v": [1.0, 2.0]}, "tag": "ok"}}
        have = {"M_A": {"scalars": {"a": 1.0, "extra": 2.0}, "vectors": {"v": [1.0]}, "tag": "changed"}}
        faults = proof_rules.materials(want, have)
        self.assertEqual(len(faults), 3)


# ---------------------------------------------------------------------------
# 8. worn_mask.py
# ---------------------------------------------------------------------------

class TestWornMask(unittest.TestCase):
    def _build_worn_fixture(self, tmp_dir: Path, tex_size: int = 128) -> tuple[Path, Path, Path, Path]:
        """Create a compact ~300-triangle synthetic hero body with all anatomical regions for worn_mask."""
        work = tmp_dir / "work"
        maps = tmp_dir / "maps"
        work.mkdir(parents=True, exist_ok=True)
        maps.mkdir(parents=True, exist_ok=True)

        # Pack all UV tiles inside [0.02, 0.72] x [0.02, 0.72] so [0.75, 1.0] is >16 texels empty margin!
        tex_d = np.full((tex_size, tex_size, 3), (210, 160, 136), dtype="u1")  # exact clean skin RGB
        tex_msk = np.full((tex_size, tex_size, 3), (230, 0, 0), dtype="u1")
        tex_orm = np.full((tex_size, tex_size, 3), (200, 140, 0), dtype="u1")

        # UV tiles (non-overlapping):
        uv_skin_torso = (0.02, 0.20, 0.02, 0.20)
        uv_skin_neck = (0.22, 0.34, 0.02, 0.14)
        uv_jewel_pink = (0.02, 0.22, 0.24, 0.42)
        uv_jewel_chain = (0.24, 0.38, 0.24, 0.42)
        uv_crown_gold = (0.40, 0.56, 0.24, 0.42)
        uv_forehead = (0.58, 0.70, 0.24, 0.36)
        uv_foot_sole = (0.02, 0.18, 0.46, 0.54)
        uv_foot_strap = (0.02, 0.18, 0.54, 0.62)
        uv_foot_skin = (0.02, 0.18, 0.62, 0.72)
        uv_hair_base = (0.22, 0.46, 0.46, 0.72)
        uv_hair_orn = (0.50, 0.70, 0.46, 0.72)
        uv_eye = (0.58, 0.68, 0.02, 0.12)

        # Clean skin tiles already have (210, 160, 136), MSK=(230, 0, 0), ORM=(200, 140, 0).
        # Jewellery pink cloth + gold trim
        _paint_tile(tex_d, uv_jewel_pink, (225, 130, 155))
        _paint_tile(tex_msk, uv_jewel_pink, (220, 0, 190))
        # Dark chain (low light, high change, approved mask calls it skin -> tests wornTexelsTheApprovedMaskCallsSkin!)
        _paint_tile(tex_d, uv_jewel_chain, (75, 55, 45))
        _paint_tile(tex_msk, uv_jewel_chain, (220, 0, 10))
        # Crown gold
        _paint_tile(tex_d, uv_crown_gold, (235, 180, 50))
        _paint_tile(tex_msk, uv_crown_gold, (220, 0, 210))
        # Forehead chain (dark gold on skin)
        _paint_tile(tex_d, uv_forehead, (85, 65, 45))
        _paint_tile(tex_msk, uv_forehead, (220, 0, 0))
        # Foot: sole + strap (called skin in approved MSK!) + bare ankle skin
        _paint_tile(tex_d, uv_foot_sole, (80, 60, 50))
        _paint_tile(tex_msk, uv_foot_sole, (220, 0, 0))
        _paint_tile(tex_d, uv_foot_strap, (140, 105, 85))
        _paint_tile(tex_msk, uv_foot_strap, (220, 0, 0))
        # Hair base (dark mauve)
        _paint_tile(tex_d, uv_hair_base, (105, 92, 108))
        _paint_tile(tex_msk, uv_hair_base, (0, 0, 0))
        # Hair ornament (outer rim dark mauve, inner core bright gold metal)
        _paint_tile(tex_d, uv_hair_orn, (105, 92, 108))
        _paint_tile(tex_msk, uv_hair_orn, (0, 0, 0))
        uv_orn_core = (0.54, 0.66, 0.51, 0.67)
        _paint_tile(tex_d, uv_orn_core, (238, 185, 52))
        _paint_tile(tex_msk, uv_orn_core, (0, 0, 220))
        _paint_tile(tex_orm, uv_orn_core, (200, 60, 220))

        Image.fromarray(tex_d).save(maps / "T_HuaYan_Body_D.png")
        Image.fromarray(tex_msk).save(maps / "T_HuaYan_Body_MSK.png")
        Image.fromarray(tex_orm).save(maps / "T_HuaYan_Body_ORM.png")

        # 1) 72 clean torso skin faces (z in [0.82, 1.12]) -> >=60 clean faces + non-worn area in jewellery()
        p_skin_torso = _make_grid(6, 6, (0.04, 0.10), (0.82, 1.12), 0.06, uv_skin_torso, mat=0)
        # 2) 18 clean neck/head skin faces (z in [1.43, 1.50]) -> non-worn area in headdress()
        p_skin_neck = _make_grid(3, 3, (0.02, 0.08), (1.43, 1.50), 0.05, uv_skin_neck, mat=0)
        # 3) Jewellery pink cloth (3cm x 3cm at z in [0.95, 0.98], x in [-0.12, -0.09])
        p_jewel_pink = _make_grid(3, 3, (-0.12, -0.09), (0.95, 0.98), 0.05, uv_jewel_pink, mat=0)
        # 4) Jewellery dark chain right next to cloth (z in [0.95, 0.98], x in [-0.085, -0.055])
        p_jewel_chain = _make_grid(3, 3, (-0.085, -0.055), (0.95, 0.98), 0.05, uv_jewel_chain, mat=0)
        # 5) Crown gold ornament in body section (z in [1.565, 1.595], x in [-0.015, 0.015])
        p_crown_gold = _make_grid(3, 3, (-0.015, 0.015), (1.565, 1.595), 0.04, uv_crown_gold, mat=0)
        # 6) Forehead chain (z in [1.533, 1.539], x in [-0.014, 0.016], y = -0.08, outside face since z >= 1.512)
        p_forehead = _make_grid(3, 2, (-0.014, 0.016), (1.533, 1.539), -0.08, uv_forehead, mat=0)
        # 7) Foot (left foot x in [0.05, 0.11], z in [0.005, 0.14], facing -Y for azimuth=0)
        p_foot_sole = _make_grid(4, 2, (0.05, 0.11), (0.005, 0.025), -0.05, uv_foot_sole, mat=0)
        p_foot_strap = _make_grid(4, 2, (0.05, 0.11), (0.025, 0.080), -0.05, uv_foot_strap, mat=0)
        p_foot_skin = _make_grid(4, 2, (0.05, 0.11), (0.080, 0.140), -0.05, uv_foot_skin, mat=0)
        # 8) Hair base on back of head (6x5 quads = 60 hair faces, flipped winding facing +Y so front view never picks them!)
        p_hair_base = _make_grid(6, 5, (-0.08, 0.08), (1.515, 1.64), 0.08, uv_hair_base, mat=0)
        p_hair_base["t"] = p_hair_base["t"][:, [0, 2, 1]]
        # 9) Hair ornament patch (5x5 quads = 50 hair faces at y=-0.08, facing -Y for azimuth=0, inner 3x3 gold)
        p_hair_orn = _make_grid(5, 5, (-0.04, 0.04), (1.54, 1.62), -0.08, uv_hair_orn, mat=0)
        # 10) Eye triangles (eye=True) + non-main card (m=2)
        p_eye = _make_grid(1, 1, (0.01, 0.03), (1.485, 1.495), -0.09, uv_eye, mat=0)
        p_card = _make_grid(1, 1, (0.02, 0.04), (1.20, 1.25), 0.12, uv_hair_base, mat=2)

        parts = [
            p_skin_torso, p_skin_neck, p_jewel_pink, p_jewel_chain, p_crown_gold, p_forehead,
            p_foot_sole, p_foot_strap, p_foot_skin, p_hair_base, p_hair_orn, p_eye, p_card,
        ]
        body = _merge_meshes(parts, ["head", "spine_01"], default_joint="spine_01")
        np.savez(work / "BodyClean.npz", **body)

        n_total = len(body["t"])
        hair_mask = np.zeros(n_total, dtype=bool)
        eye_mask = np.zeros(n_total, dtype=bool)
        cursor = 0
        for part in parts:
            nxt = cursor + len(part["t"])
            if part is p_hair_base or part is p_hair_orn:
                hair_mask[cursor:nxt] = True
            elif part is p_eye:
                eye_mask[cursor:nxt] = True
            cursor = nxt
        np.savez(work / "shading.npz", hair=hair_mask, eye=eye_mask)

        # Outlines matching azimuth=0 (screen x = world x, screen y = world z)
        outline_data = {
            "ornaments": [
                {
                    "box": [-0.06, 0.06, 1.52, 1.64],
                    "perMetre": 1000,
                    "azimuth": 0,
                    "worn": [[[-0.025, 1.555], [0.025, 1.555], [0.025, 1.605], [-0.025, 1.605]]],
                }
            ],
            "sandals": [
                {
                    "box": [0.03, 0.13, 0.0, 0.16],
                    "perMetre": 1000,
                    "azimuth": 0,
                    "foot": "left",
                    "worn": [[[0.045, 0.025], [0.115, 0.025], [0.115, 0.080], [0.045, 0.080]]],
                    "skin": [[[0.045, 0.085], [0.115, 0.085], [0.115, 0.145], [0.045, 0.145]]],
                }
            ],
        }
        outline_path = tmp_dir / "worn_outline.json"
        outline_path.write_text(json.dumps(outline_data), encoding="utf8")
        out_png = tmp_dir / "T_HuaYan_Worn_MSK.png"
        return work, maps, outline_path, out_png

    def test_spatial_helpers_and_empty_texels_chunk(self) -> None:
        # cells & within
        pts = np.array([[0.0001, 0.0, 0.0], [0.0002, 0.0, 0.0], [0.01, 0.0, 0.0]])
        c = worn_mask.cells(pts, 0.001)
        self.assertEqual(len(c), 2)
        near = worn_mask.within(np.array([[0.0005, 0.0, 0.0], [0.05, 0.0, 0.0]]), c, 0.002)
        self.assertEqual(near.tolist(), [True, False])

        # without_specks keeps dense cluster (>=4 cells) and drops isolated 1-cell speck.
        cluster = np.array([[i * 0.0015, j * 0.0015, 0.0] for i in range(3) for j in range(3)])
        speck = np.array([[0.10, 0.10, 0.0]])
        dummy = types.SimpleNamespace(pos=np.vstack([cluster, speck]))
        kept = worn_mask.without_specks(dummy, np.ones(len(dummy.pos), dtype=bool), least=4)
        self.assertTrue(np.all(kept[:9]))
        self.assertFalse(kept[9])

        # closed fills an interior 1-cell hole surrounded by a ring while respecting area.
        grid_pts = np.array([[i * 0.002, j * 0.002, 0.0] for i in range(5) for j in range(5)])
        dummy2 = types.SimpleNamespace(pos=grid_pts)
        area = np.ones(len(grid_pts), dtype=bool)
        texels = np.zeros(len(grid_pts), dtype=bool)
        for idx, (px, py, _) in enumerate(grid_pts):
            if (0.001 < px < 0.007) and (0.001 < py < 0.007):
                texels[idx] = True
        texels[12] = False  # punch center hole at (0.004, 0.004)
        filled = worn_mask.closed(dummy2, texels, area, grow=0.0025, shrink=0.0020)
        self.assertTrue(filled[12])
        self.assertFalse(filled[0])

        # Body.texels() skips zero-count chunks cleanly when no main faces exist.
        stub = object.__new__(worn_mask.Body)
        stub.v = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
        stub.tri = np.array([[0, 1, 2]])
        stub.main = np.array([False])
        with mock.patch.object(worn_mask, "N", 16):
            stub.texels(np.array([[[0.1, 0.1], [0.2, 0.1], [0.1, 0.2]]]))
        self.assertEqual(len(stub.used), 0)

    def test_draw_end_to_end_generates_accurate_worn_and_ornament_channels(self) -> None:
        tex_size = 128
        with tempfile.TemporaryDirectory() as td:
            work, maps, outline_path, out_png = self._build_worn_fixture(Path(td), tex_size=tex_size)
            with contextlib.ExitStack() as stack:
                stack.enter_context(mock.patch.object(regions, "WORK", work))
                stack.enter_context(mock.patch.object(worn_mask, "MAPS", maps))
                stack.enter_context(mock.patch.object(worn_mask, "OUTLINE", outline_path))
                stack.enter_context(mock.patch.object(worn_mask, "OUT", out_png))
                stack.enter_context(mock.patch.object(worn_mask, "N", tex_size))
                stats = worn_mask.draw()

            self.assertGreater(stats["bodyTexels"], 500)
            self.assertGreater(stats["wornTexels"], 200)
            self.assertGreater(stats["wornTexelsTheApprovedMaskCallsSkin"], 100)
            self.assertEqual(stats["hairFaces"], 110)
            self.assertGreater(stats["ornamentFaces"], 8)
            self.assertGreater(stats["ornamentTexels"], 50)

            self.assertTrue(out_png.is_file())
            img = np.asarray(Image.open(out_png))
            self.assertEqual(img.shape, (tex_size, tex_size, 3))
            self.assertEqual(img.dtype, np.uint8)
            # Only binary 0/255 values on R and G; B stays 0 everywhere.
            self.assertTrue(set(np.unique(img[:, :, 0])).issubset({0, 255}))
            self.assertTrue(set(np.unique(img[:, :, 1])).issubset({0, 255}))
            self.assertEqual(int(img[:, :, 2].max()), 0)

            # Spot-check anatomical tiles in (row = (1-v)*N, col = u*N):
            def _px(u: float, v: float) -> tuple[int, int, int]:
                r, c = int((1.0 - v) * tex_size), int(u * tex_size)
                return int(img[r, c, 0]), int(img[r, c, 1]), int(img[r, c, 2])

            self.assertEqual(_px(0.11, 0.11), (0, 0, 0))      # clean torso skin -> untouched
            self.assertEqual(_px(0.12, 0.33), (255, 0, 0))    # jewellery pink cloth -> red
            self.assertEqual(_px(0.31, 0.33), (255, 0, 0))    # jewellery chain -> red
            self.assertEqual(_px(0.48, 0.33), (255, 0, 0))    # crown gold -> red
            self.assertEqual(_px(0.64, 0.30), (255, 0, 0))    # forehead chain -> red
            self.assertEqual(_px(0.10, 0.50), (255, 0, 0))    # sandal sole -> red
            self.assertEqual(_px(0.10, 0.58), (255, 0, 0))    # sandal strap -> red
            self.assertEqual(_px(0.10, 0.67), (0, 0, 0))      # bare ankle skin -> untouched
            self.assertEqual(_px(0.34, 0.59), (0, 0, 0))      # clean hair base -> untouched
            self.assertEqual(_px(0.60, 0.59), (0, 255, 0))    # hair ornament core -> green
            # Island dilation carries worn/ornament margin within 16 texels; strictly >16 texels away is zeroed.
            self.assertEqual(_px(0.75, 0.30), (255, 0, 0))    # ~6 texels right of forehead chain -> dilated red
            self.assertTrue(np.all(img[112:, 112:] == 0))


if __name__ == "__main__":
    unittest.main()
