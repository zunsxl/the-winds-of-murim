#!/usr/bin/env python3
"""Fast, zero-LFS unit tests for tools/art/lint_art.py (LINT-ART-01..LINT-ART-12)."""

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
from typing import Any, Dict, List, Optional, Sequence, Tuple
from unittest import mock

import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
for _p in (REPO_ROOT / "tools/art", REPO_ROOT / "quality-gates"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import lint_art  # noqa: E402
from gates.art_quality_gate import (  # noqa: E402
    ArtDeliverable,
    FBX_MAGIC,
    FontRule,
    ModelRule,
    ParsedArtContract,
    TextureRule,
)
from gates.common import GateReport  # noqa: E402


# ---------------------------------------------------------------------------
# Lightweight synthetic fixture builders (100% in-memory / TemporaryDirectory)
# ---------------------------------------------------------------------------

class _MemImg:
    """Zero-disk PIL.Image stand-in for repeated large-grid error-branch tests."""

    def __init__(self, arr: np.ndarray, *, fmt: str = "PNG") -> None:
        self._arr = arr
        self.format = fmt
        self.info: Dict[str, Any] = {}
        self.size = (int(arr.shape[1]), int(arr.shape[0]))
        self.mode = "RGBA" if arr.ndim == 3 and arr.shape[2] == 4 else ("RGB" if arr.ndim == 3 else "L")

    def __enter__(self) -> "_MemImg":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def __array__(self, dtype: Any = None) -> np.ndarray:
        return np.asarray(self._arr, dtype=dtype)


def _write(root: Path, rel: str, data: str | bytes) -> Path:
    fp = root / rel
    fp.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, bytes):
        fp.write_bytes(data)
    else:
        fp.write_text(data, encoding="utf-8")
    return fp


def _inject_srgb_chunk(png_bytes: bytes) -> bytes:
    """Insert a valid PNG sRGB chunk right after IHDR."""
    ihdr_len = struct.unpack_from(">I", png_bytes, 8)[0]
    pos = 8 + 4 + 4 + ihdr_len + 4
    body = b"sRGB\x00"
    chunk = struct.pack(">I", 1) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)
    return png_bytes[:pos] + chunk + png_bytes[pos:]


def _save_png(
    root: Path,
    rel: str,
    arr: np.ndarray,
    *,
    mode: Optional[str] = None,
    srgb: bool = False,
    compress_level: int = 1,
) -> Path:
    fp = root / rel
    fp.parent.mkdir(parents=True, exist_ok=True)
    im = Image.fromarray(arr, mode=mode)
    if srgb:
        buf = io.BytesIO()
        im.save(buf, format="PNG", compress_level=compress_level)
        fp.write_bytes(_inject_srgb_chunk(buf.getvalue()))
    else:
        im.save(fp, format="PNG", compress_level=compress_level)
    return fp


def _build_sfnt(intervals: Sequence[Tuple[int, int]], *, variable: bool = False) -> bytes:
    """Synthesize a minimal valid SFNT TrueType binary with cmap format 4 (+ optional fvar)."""
    segs = list(intervals) + [(0xFFFF, 0xFFFF)]
    seg_count = len(segs)
    ends = b"".join(struct.pack(">H", e) for _, e in segs)
    starts = b"".join(struct.pack(">H", s) for s, _ in segs)
    zeros = b"\x00\x00" * seg_count
    fmt4_len = 14 + seg_count * 8 + 2
    sub = struct.pack(">HHHHHHH", 4, fmt4_len, 0, seg_count * 2, 0, 0, 0) + ends + b"\x00\x00" + starts + zeros + zeros
    cmap = struct.pack(">HH", 0, 1) + struct.pack(">HHI", 3, 1, 12) + sub
    tables: List[Tuple[bytes, bytes]] = [(b"cmap", cmap)]
    if variable:
        tables.append((b"fvar", b"\x00" * 16))
    header = struct.pack(">4sHHHH", b"\x00\x01\x00\x00", len(tables), 16, 0, 0)
    offset = 12 + len(tables) * 16
    directory = bytearray()
    payload = bytearray()
    for tag, body in tables:
        directory.extend(struct.pack(">4sIII", tag, 0, offset, len(body)))
        payload.extend(body)
        offset += len(body)
    return header + bytes(directory) + bytes(payload)


def _fbx_prop(ptype: str, val: Any, *, compress: bool = False) -> bytes:
    scalars = {"Y": "<h", "I": "<i", "F": "<f", "D": "<d", "L": "<q"}
    if ptype in scalars:
        return ptype.encode("ascii") + struct.pack(scalars[ptype], val)
    if ptype == "C":
        return b"C" + bytes([1 if val else 0])
    if ptype == "S":
        raw = str(val).encode("utf-8")
        return b"S" + struct.pack("<I", len(raw)) + raw
    if ptype == "R":
        raw = bytes(val)
        return b"R" + struct.pack("<I", len(raw)) + raw
    arr_fmts = {"f": "f", "d": "d", "i": "i", "l": "q", "b": "B"}
    seq = list(val)
    packed = struct.pack(f"<{len(seq)}{arr_fmts[ptype]}", *seq) if seq else b""
    body = zlib.compress(packed) if compress else packed
    return ptype.encode("ascii") + struct.pack("<III", len(seq), 1 if compress else 0, len(body)) + body


def _fbx_node(
    name: str,
    props: Sequence[Tuple[str, Any]],
    children: Sequence[Tuple[str, Sequence[Tuple[str, Any]], Sequence[Any]]],
    offset: int,
    *,
    version: int = 7400,
    compress: bool = False,
) -> bytes:
    is_64 = version >= 7500
    hdr_fmt = "<QQQB" if is_64 else "<IIIB"
    null_size = 25 if is_64 else 13
    nb = name.encode("utf-8")
    pb = b"".join(_fbx_prop(t, v, compress=compress) for t, v in props)
    cur = offset + null_size + len(nb) + len(pb)
    cb = bytearray()
    for ch in children:
        built = _fbx_node(ch[0], ch[1], ch[2], cur, version=version, compress=compress)
        cb.extend(built)
        cur += len(built)
    if children:
        cb.extend(b"\x00" * null_size)
        cur += null_size
    return struct.pack(hdr_fmt, cur, len(props), len(pb), len(nb)) + nb + pb + bytes(cb)


def _build_fbx_doc(
    top_nodes: Sequence[Tuple[str, Sequence[Tuple[str, Any]], Sequence[Any]]],
    *,
    version: int = 7400,
    compress: bool = False,
) -> bytes:
    header = FBX_MAGIC + struct.pack("<I", version)
    null_size = 25 if version >= 7500 else 13
    pos = len(header)
    out = bytearray(header)
    for name, props, children in top_nodes:
        built = _fbx_node(name, props, children, pos, version=version, compress=compress)
        out.extend(built)
        pos += len(built)
    out.extend(b"\x00" * null_size)
    return bytes(out)


def _box_verts_polys_m(
    x0: float, y0: float, z0: float, x1: float, y1: float, z1: float, *, triangulate: bool = False
) -> Tuple[List[Tuple[float, float, float]], List[Tuple[int, ...]]]:
    verts = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    quads: List[Tuple[int, ...]] = [
        (0, 3, 2, 1), (4, 5, 6, 7),
        (0, 1, 5, 4), (2, 3, 7, 6),
        (0, 4, 7, 3), (1, 2, 6, 5),
    ]
    if not triangulate:
        return verts, quads
    tris: List[Tuple[int, ...]] = []
    for a, b, c, d in quads:
        tris.append((a, b, c))
        tris.append((a, c, d))
    return verts, tris


def _encode_poly_indices(polys: Sequence[Sequence[int]]) -> List[int]:
    out: List[int] = []
    for poly in polys:
        for v in poly[:-1]:
            out.append(int(v))
        out.append(~int(poly[-1]))
    return out


def _flatten_verts_cm(verts_m: Sequence[Tuple[float, float, float]]) -> List[float]:
    out: List[float] = []
    for x, y, z in verts_m:
        out.extend((x * 100.0, y * 100.0, z * 100.0))
    return out


def _make_fbx(
    *,
    verts_m: Sequence[Tuple[float, float, float]] = ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)),
    polys: Sequence[Sequence[int]] = ((0, 1, 2),),
    uv0: Optional[Sequence[Tuple[float, float]]] = ((0.1, 0.1), (0.9, 0.1), (0.1, 0.9)),
    uv1: Optional[Sequence[Tuple[float, float]]] = None,
    normals: Optional[Sequence[Tuple[float, float, float]]] = ((0.0, 0.0, 1.0), (0.0, 0.0, 1.0), (0.0, 0.0, 1.0)),
    materials: Sequence[str] = ("M_Clamp",),
    poly_mats: Optional[Sequence[int]] = None,
    wind_weights: Optional[Sequence[Tuple[float, float, float, float]]] = None,
    hulls: Optional[Dict[str, Tuple[Sequence[Tuple[float, float, float]], Sequence[Sequence[int]]]]] = None,
    sockets: Optional[Dict[str, Tuple[float, float, float]]] = None,
    front_axis: Optional[int] = 0,
    up_axis: int = 2,
    unit_scale: Any = 1.0,
    version: int = 7400,
    extra_objects: Sequence[Tuple[str, Sequence[Tuple[str, Any]], Sequence[Any]]] = (),
    extra_geom_children: Sequence[Tuple[str, Sequence[Tuple[str, Any]], Sequence[Any]]] = (),
    geom_name: str = "SM_Mesh",
) -> bytes:
    """Build a compact synthetic binary FBX matching lint_art & art_quality_gate parsers."""
    g_children: List[Tuple[str, Sequence[Tuple[str, Any]], Sequence[Any]]] = [
        ("Vertices", [("d", _flatten_verts_cm(verts_m))], []),
        ("PolygonVertexIndex", [("i", _encode_poly_indices(polys))], []),
    ]
    if normals is not None:
        flat_n = [c for n in normals for c in n]
        g_children.append(("LayerElementNormal", [("I", 0)], [("Normals", [("d", flat_n)], [])]))
    if uv0 is not None:
        flat_uv0 = [c for uv in uv0 for c in uv]
        g_children.append(("LayerElementUV", [("I", 0)], [("UV", [("d", flat_uv0)], [])]))
    if uv1 is not None:
        flat_uv1 = [c for uv in uv1 for c in uv]
        g_children.append(("LayerElementUV", [("I", 1)], [("UV", [("d", flat_uv1)], [])]))
    if poly_mats is not None:
        map_type = "AllSame" if len(poly_mats) == 1 else "ByPolygon"
        g_children.append((
            "LayerElementMaterial", [("I", 0)],
            [("MappingInformationType", [("S", map_type)], []), ("Materials", [("i", list(poly_mats))], [])],
        ))
    if wind_weights is not None:
        flat_c = [c for col in wind_weights for c in col]
        g_children.append((
            "LayerElementColor", [("I", 0)],
            [("Name", [("S", "WindWeights")], []), ("Colors", [("d", flat_c)], [])],
        ))
    g_children.extend(extra_geom_children)

    gs_props: List[Tuple[str, Sequence[Tuple[str, Any]], Sequence[Any]]] = [
        ("P", [("S", "UnitScaleFactor"), ("S", "double"), ("S", "Number"), ("S", ""),
               ("D" if isinstance(unit_scale, (int, float)) else "S", unit_scale)], []),
        ("P", [("S", "UpAxis"), ("S", "int"), ("S", "Integer"), ("S", ""), ("I", up_axis)], []),
    ]
    if front_axis is not None:
        gs_props.append(("P", [("S", "FrontAxis"), ("S", "int"), ("S", "Integer"), ("S", ""), ("I", front_axis)], []))

    objects: List[Tuple[str, Sequence[Tuple[str, Any]], Sequence[Any]]] = [
        ("Geometry", [("L", 10), ("S", f"{geom_name}\x00\x01Geometry"), ("S", "Mesh")], g_children),
    ]
    for idx, mname in enumerate(materials):
        objects.append(("Material", [("L", 100 + idx), ("S", f"{mname}\x00\x01Material"), ("S", "")], []))
    if hulls:
        for h_idx, (hname, (hv, hp)) in enumerate(hulls.items()):
            objects.append((
                "Geometry",
                [("L", 200 + h_idx), ("S", f"{hname}\x00\x01Geometry"), ("S", "Mesh")],
                [
                    ("Vertices", [("d", _flatten_verts_cm(hv))], []),
                    ("PolygonVertexIndex", [("i", _encode_poly_indices(hp))], []),
                ],
            ))
    if sockets:
        for s_idx, (sname, (sx, sy, sz)) in enumerate(sockets.items()):
            objects.append((
                "Model",
                [("L", 300 + s_idx), ("S", f"{sname}\x00\x01Model"), ("S", "Null")],
                [("Properties70", [], [(
                    "P", [("S", "Lcl Translation"), ("S", "Lcl Translation"), ("S", ""), ("S", "A"),
                          ("D", sx), ("D", sy), ("D", sz)], [],
                )])],
            ))
    objects.extend(extra_objects)
    return _build_fbx_doc([("GlobalSettings", [], [("Properties70", [], gs_props)]), ("Objects", [], objects)], version=version)


def _periodic_tile_rgb(size: int = 64, seed: int = 7) -> np.ndarray:
    """High-frequency dielectric tile with zero LR/TB seam error, sharp borders, low autocorr/mirror."""
    rng = np.random.default_rng(seed)
    arr = rng.integers(80, 180, size=(size, size, 3), dtype=np.uint8)
    arr[:, -1, :] = arr[:, 0, :]
    arr[-1, :, :] = arr[0, :, :]
    return arr


def _botanical_rgba(size: int = 128) -> np.ndarray:
    """Synthetic RGBA botanical cutout passing fill [28..36%] & sky-gap >= 8% for all 4 species."""
    arr = np.zeros((size, size, 4), dtype=np.uint8)
    arr[..., :3] = 120
    yy, xx = np.mgrid[0:size, 0:size]
    # 4x4 opaque blocks every 7 px -> 16/49 ~= 32.65% fill, 3px holes closed by iterations=12 -> ~67% sky-gap
    opaque = ((yy % 7) < 4) & ((xx % 7) < 4)
    arr[opaque, 3] = 255
    return arr


def _make_tex_deliv(
    rel_path: str,
    *,
    art_id: str = "ART-001",
    width: int = 64,
    height: int = 64,
    channels: str = "RGB",
    bit_depth: int = 8,
    seamless_4way: bool = False,
    seamless_lr: bool = False,
    import_settings: Optional[Dict[str, Any]] = None,
    source_rule_text: str = "",
) -> ArtDeliverable:
    return ArtDeliverable(
        art_id=art_id,
        kind="texture",
        rel_path=rel_path,
        filename=Path(rel_path).name,
        source_line=1,
        texture_rule=TextureRule(
            width=width,
            height=height,
            channels=channels,
            bit_depth=bit_depth,
            seamless_4way=seamless_4way,
            seamless_lr=seamless_lr,
            import_settings=dict(import_settings or {}),
        ),
        source_rule_text=source_rule_text,
    )


def _make_model_deliv(
    rel_path: str,
    *,
    art_id: str = "ART-002",
    max_materials: int = 1,
    max_triangles: Optional[int] = 1000,
    height_m: Optional[float] = None,
    max_radius_m: Optional[float] = None,
    max_span_xyz_m: Optional[Tuple[float, float, float]] = None,
    allow_wrap_uv0: bool = False,
    source_rule_text: str = "",
) -> ArtDeliverable:
    return ArtDeliverable(
        art_id=art_id,
        kind="model",
        rel_path=rel_path,
        filename=Path(rel_path).name,
        source_line=1,
        model_rule=ModelRule(
            max_materials=max_materials,
            max_triangles=max_triangles,
            height_m=height_m,
            max_radius_m=max_radius_m,
            max_span_xyz_m=max_span_xyz_m,
            allow_wrap_uv0=allow_wrap_uv0,
        ),
        source_rule_text=source_rule_text,
    )


def _home_valley_vars() -> Dict[str, Any]:
    return {
        "schemaVersion": 1,
        "seed": 20260101,
        "vertexSpacingCm": 100.0,
        "landscapeHalfExtentCm": 126000.0,
        "u16ZeroElevation": 32768,
        "u16UnitsPerMeter": 128.0,
        "streamWaypointsMeters": [
            [585.0, 475.0, 141.0, 3.2],
            [548.0, 422.0, 131.5, 4.4],
            [505.0, 368.0, 117.0, 5.8],
            [432.0, 392.0, 93.0, 7.8],
            [338.0, 238.0, 58.0, 10.4],
            [236.0, 254.0, 31.0, 12.8],
            [138.0, 114.0, 17.4, 14.8],
            [36.0, 48.0, 10.8, 17.2],
            [-64.0, 138.0, 7.2, 18.4],
            [-166.0, 96.0, 5.2, 19.4],
            [-254.0, 168.0, 4.04, 22.8],
            [-340.0, 210.0, 4.0, 33.0],
            [-430.0, 232.0, 3.94, 22.8],
            [-546.0, 196.0, 3.05, 19.6],
            [-686.0, 314.0, 2.25, 20.6],
            [-856.0, 276.0, 1.65, 21.6],
            [-1046.0, 436.0, 1.15, 22.8],
            [-1260.0, 535.0, 0.8, 24.0],
        ],
        "springheadGrottoMeters": {"zeroMaskCutoffXM": 602.0},
        "naturalPoolMeters": {
            "centerX": -340.0,
            "centerY": 210.0,
            "waterSurfaceZ": 4.0,
            "bedDepth": 2.45,
            "radiusX": 74.0,
            "radiusY": 58.0,
            "rotationDeg": -22.0,
            "meanRadiusM": 65.5,
            "confluenceSminRadiusM": 22.0,
            "levelRadiusMax": 1.25,
        },
        "clearingPads": lint_art.clearing_pads(),
    }


def _make_wind_uv1(verts_m: Sequence[Tuple[float, float, float]], indices: Sequence[int]) -> List[Tuple[float, float]]:
    arr = np.asarray(verts_m, dtype=float)
    x, y, z = arr.T
    height = (z - z.min()) / max(float(np.ptp(z)), 1e-4)
    radius = np.hypot(x, y)
    ao = 0.25 + 0.45 * height + 0.30 * radius / max(float(radius.max()), 1e-4)
    return [(float(ao[i]), float(height[i])) for i in indices]


# ---------------------------------------------------------------------------
# 1. Predicates, height-alpha, spec parsing, filters & contract loading
# ---------------------------------------------------------------------------

class TestPredicatesAndSpecParsing(unittest.TestCase):
    def test_mesh_and_texture_predicates(self) -> None:
        self.assertTrue(lint_art.is_botanical_mesh("Staging/Meshes/Foliage/SM_Tree_Pine_01.fbx"))
        self.assertTrue(lint_art.is_botanical_mesh("Staging/Meshes/Debris/SM_Debris_Fern_01.fbx"))
        self.assertTrue(lint_art.is_botanical_mesh("Staging/Meshes/Aquatic/SM_Aquatic_Reed_01.fbx"))
        self.assertFalse(lint_art.is_botanical_mesh("Staging/Meshes/Rocks/SM_Rock_01.fbx"))

        d_ground = _make_tex_deliv("Staging/Textures/Ground/T_Ground_Grass_D.png", channels="RGBA")
        d_rock = _make_tex_deliv("Staging/Textures/Rocks/T_Rock_Mountain_D.png", channels="RGBA")
        d_city = _make_tex_deliv("Staging/Textures/Shuangjin/T_Arch_RoofClayTile_D.png", channels="RGBA")
        d_rgb = _make_tex_deliv("Staging/Textures/Ground/T_Ground_Grass_D.png", channels="RGB")
        self.assertTrue(lint_art.is_height_alpha_albedo(d_ground))
        self.assertTrue(lint_art.is_height_alpha_albedo(d_rock))
        self.assertTrue(lint_art.is_height_alpha_albedo(d_city))
        self.assertFalse(lint_art.is_height_alpha_albedo(d_rgb))

        d_lat = _make_tex_deliv("Staging/Textures/Shuangjin/T_Arch_LatticeScreen_D.png", channels="RGBA")
        self.assertTrue(lint_art.is_translucency_alpha_albedo(d_lat))
        self.assertFalse(lint_art.is_translucency_alpha_albedo(d_ground))

        self.assertTrue(lint_art.is_dielectric_world_albedo(d_rgb))
        self.assertFalse(lint_art.is_dielectric_world_albedo(_make_model_deliv("Staging/Meshes/SM_A.fbx")))
        self.assertFalse(lint_art.is_dielectric_world_albedo(_make_tex_deliv("Staging/Textures/Ground/T_G_N.png")))
        self.assertFalse(lint_art.is_dielectric_world_albedo(_make_tex_deliv("Staging/UI/T_UI_Icon_D.png")))
        self.assertFalse(lint_art.is_dielectric_world_albedo(_make_tex_deliv("Staging/Textures/VFX/T_VFX_A_D.png")))
        self.assertFalse(
            lint_art.is_dielectric_world_albedo(
                _make_tex_deliv("Staging/Textures/T_Lut_D.png", import_settings={"texture_group": "ColorLookupTable"})
            )
        )

        self.assertTrue(lint_art.is_botanical_lamina_orm(_make_tex_deliv("Staging/Textures/Foliage/T_Leaf_Pine_ORM.png")))
        self.assertFalse(lint_art.is_botanical_lamina_orm(_make_tex_deliv("Staging/Textures/Ground/T_Ground_ORM.png")))
        self.assertFalse(lint_art.is_botanical_lamina_orm(_make_tex_deliv("Staging/Textures/Foliage/T_Leaf_Pine_D.png")))

    def test_validate_height_alpha(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            rgb_p = _save_png(root, "rgb.png", np.full((8, 8, 3), 120, dtype=np.uint8))
            self.assertIn("Expected 8-bit RGBA", lint_art.validate_height_alpha(rgb_p, "rgb.png") or "")
            flat = np.full((8, 8, 4), 120, dtype=np.uint8)
            flat_p = _save_png(root, "flat.png", flat)
            self.assertIn("flat/degenerate", lint_art.validate_height_alpha(flat_p, "flat.png") or "")
            varied = np.full((8, 8, 4), 120, dtype=np.uint8)
            varied[:, :, 3] = np.linspace(0, 255, 8, dtype=np.uint8)[None, :]
            ok_p = _save_png(root, "ok.png", varied)
            self.assertIsNone(lint_art.validate_height_alpha(ok_p, "ok.png"))

    def test_spec_row_collision_embed_and_material_parsing(self) -> None:
        spec = "\n".join([
            "Intro line without fbx",
            "| `Staging/Meshes/SM_Rock_01.fbx` | max 1 material | `UCX_SM_Rock_01_01..NN` | `0.45 m` below origin |",
            "| `Staging/Meshes/SM_Door_01.fbx` | up to 2 materials | `UBX_SM_Door_01` |",
            "Later prose about `Staging/Meshes/SM_Rock_01.fbx` max 5 materials should not overwrite.",
            "Standalone prose `Staging/Meshes/SM_Pier_01.fbx` extends 0.6 m below origin.",
        ])
        rows = lint_art.parse_spec_model_rows(spec)
        self.assertIn("UCX_SM_Rock_01_01..NN", rows["Staging/Meshes/SM_Rock_01.fbx"])
        self.assertIn("Staging/Meshes/SM_Pier_01.fbx", rows)

        colls = lint_art.parse_expected_collisions(spec)
        self.assertEqual(colls["Staging/Meshes/SM_Rock_01.fbx"], ["UCX_SM_Rock_01_01..NN"])
        self.assertEqual(colls["Staging/Meshes/SM_Door_01.fbx"], ["UBX_SM_Door_01"])

        embeds = lint_art.parse_expected_rock_embeds(spec)
        self.assertAlmostEqual(embeds["Staging/Meshes/SM_Rock_01.fbx"], 0.45)
        self.assertAlmostEqual(embeds["Staging/Meshes/SM_Pier_01.fbx"], 0.6)

        caps = lint_art.parse_expected_max_materials(spec)
        self.assertEqual(caps["Staging/Meshes/SM_Door_01.fbx"], 2)

        # resolve_max_materials precedence
        d_row = _make_model_deliv("Staging/Meshes/SM_Door_01.fbx", max_materials=1)
        self.assertEqual(lint_art.resolve_max_materials(d_row, caps), 2)
        d_rule = _make_model_deliv("Staging/Meshes/SM_Prop.fbx", max_materials=3)
        self.assertEqual(lint_art.resolve_max_materials(d_rule, {}), 3)
        d_arch = _make_model_deliv("Staging/Meshes/Architecture/SM_Wall_01.fbx", max_materials=0)
        self.assertEqual(lint_art.resolve_max_materials(d_arch, {}), 6)
        d_tree = _make_model_deliv("Staging/Meshes/Foliage/SM_Tree_Pine_01.fbx", max_materials=0)
        self.assertEqual(lint_art.resolve_max_materials(d_tree, {}), 2)
        d_def = _make_model_deliv("Staging/Meshes/Props/SM_Cup_01.fbx", max_materials=0)
        self.assertEqual(lint_art.resolve_max_materials(d_def, {}), 1)

    def test_collision_errors(self) -> None:
        box = _box_verts_polys_m(0, 0, 0, 1, 1, 1)
        bad = ([(0.0, 0.0, 0.0)], [])
        self.assertEqual(
            lint_art.collision_errors("m.fbx", ["UBX_M_01..NN"], {"UBX_M_01": box, "UBX_M_02": box}),
            [],
        )
        errs = lint_art.collision_errors("m.fbx", ["UBX_M_01..NN", "UCX_Fixed"], {"UBX_M_99": bad})
        self.assertTrue(any("Missing contracted collision hull UBX_M_01" in e for e in errs))
        self.assertTrue(any("Missing contracted collision hull UCX_Fixed" in e for e in errs))
        self.assertTrue(any("Unexpected collision hull UBX_M_99" in e for e in errs))
        self.assertTrue(any("invalid:" in e for e in errs))

    def test_filters_scoping_and_load_effective_contract(self) -> None:
        self.assertIsNone(lint_art.compile_filter_matchers(None))
        self.assertIsNone(lint_art.compile_filter_matchers(" , , "))
        matchers = lint_art.compile_filter_matchers("LINT-ART-02, LINT-ART-05")
        self.assertTrue(lint_art.should_run("LINT-ART-02", matchers))
        self.assertFalse(lint_art.should_run("LINT-ART-03", matchers))
        self.assertTrue(lint_art.should_run("LINT-ART-09", None))

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            d1 = _make_tex_deliv("Staging/Textures/T_A_D.png")
            d2 = ArtDeliverable("ART-019", "font", "Staging/UI/Fonts/Song", "Song", 1, font_rule=FontRule())
            all_d = [d1, d2]
            self.assertEqual(lint_art.resolve_scoped_deliverables(all_d, root, None), (all_d, set()))
            scoped, prefs = lint_art.resolve_scoped_deliverables(
                all_d, root, [str(root / "Staging/Textures"), "Staging/UI/Fonts/Song/Regular.ttf"]
            )
            self.assertEqual(len(scoped), 2)
            self.assertIn("Staging/Textures", prefs)

            with self.assertRaisesRegex(ValueError, "scope escapes repository"):
                lint_art.resolve_scoped_deliverables(all_d, root, [str(root.parent)])
            with self.assertRaisesRegex(ValueError, "invalid staging scope"):
                lint_art.resolve_scoped_deliverables(all_d, root, ["."])
            with self.assertRaisesRegex(ValueError, "invalid staging scope"):
                lint_art.resolve_scoped_deliverables(all_d, root, ["Staging/../Staging/Textures"])
            with self.assertRaisesRegex(ValueError, "No contracted files"):
                lint_art.resolve_scoped_deliverables(all_d, root, ["Staging/Meshes"])

            # _resolve_baseline_spec_text & load_effective_contract
            base_spec = _write(
                root,
                "docs/specs/v0.1.0-technical-spec.md",
                "# Spec\n\n## Art Delivery Contract\n\n### ART-001 · Base\n"
                "- `Staging/Textures/T_Base_D.png` — 64×64 8-bit RGB\n",
            )
            rem_spec = _write(
                root,
                "docs/specs/v0.1.0-remediation-spec.md",
                "**Baseline Technical Spec:** [Base](v0.1.0-technical-spec.md)\n",
            )
            miss_spec = _write(
                root,
                "docs/specs/v0.1.0-missing.md",
                "**Baseline Technical Spec:** [Nope](nope.md)\n",
            )
            self.assertIsNotNone(lint_art._resolve_baseline_spec_text(rem_spec, rem_spec.read_text(encoding="utf-8")))
            self.assertIsNone(lint_art._resolve_baseline_spec_text(miss_spec, miss_spec.read_text(encoding="utf-8")))
            self.assertIsNone(lint_art._resolve_baseline_spec_text(base_spec, base_spec.read_text(encoding="utf-8")))

            delivs, eff_text, linked = lint_art.load_effective_contract(root, rem_spec)
            self.assertEqual(len(delivs), 1)
            self.assertIsNotNone(linked)
            self.assertIn("T_Base_D.png", eff_text)

            # SJ recipe complete (877 for SJ021) and incomplete
            fake_sj = [
                _make_tex_deliv(f"Staging/Textures/T_{i}_D.png", source_rule_text=f"SJ021 rule {i}")
                for i in range(877)
            ]
            with mock.patch.object(lint_art, "parse_art_contract", return_value=ParsedArtContract(deliverables=fake_sj)):
                got, eff, _ = lint_art.load_effective_contract(root, base_spec)
                self.assertEqual(len(got), 877)
                self.assertIn("SJ021 rule 0", eff)
            with mock.patch.object(
                lint_art, "parse_art_contract", return_value=ParsedArtContract(deliverables=fake_sj[:5])
            ):
                with self.assertRaisesRegex(ValueError, "Incomplete SJ021 recipe"):
                    lint_art.load_effective_contract(root, base_spec)


# ---------------------------------------------------------------------------
# 2. FBX inspection, hull convexity, oriented boxes & geometry signatures
# ---------------------------------------------------------------------------

class TestFbxInspectionAndGeometry(unittest.TestCase):
    def test_inspect_fbx_extended_full_and_edge_cases(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            bad = _write(root, "bad.fbx", b"not-an-fbx")
            self.assertEqual(lint_art.inspect_fbx_extended(bad).version, 0)

            box_v, box_p = _box_verts_polys_m(0, 0, 0, 1, 1, 1)
            extra_geom = [
                # UV layer 0 with UVIndex including an OOB index, UV layer 1 ByVertice, UV layer 2 extra
                (
                    "LayerElementUV", [("I", 0)],
                    [
                        ("UV", [("d", [0.1, 0.2, 0.8, 0.2, 0.1, 0.8])], []),
                        ("UVIndex", [("i", [0, 1, 99])], []),
                    ],
                ),
                (
                    "LayerElementUV", [("I", 1)],
                    [
                        ("MappingInformationType", [("S", "ByVertice")], []),
                        ("UV", [("d", [0.1, 0.1, 0.5, 0.5, 0.9, 0.9])], []),
                    ],
                ),
                ("LayerElementUV", [("I", 2)], [("UV", [("d", [0.2, 0.3, 0.4, 0.5])], [])]),
                # Normals ByVertice with NormalsIndex
                (
                    "LayerElementNormal", [("I", 0)],
                    [
                        ("MappingInformationType", [("S", "ByVertice")], []),
                        ("Normals", [("d", [0.0, 0.0, 1.0, 0.0, 1.0, 0.0, 1.0, 0.0, 0.0])], []),
                        ("NormalsIndex", [("i", [0, 1, 2])], []),
                    ],
                ),
                # Color unnamed + ByVertice with ColorIndex
                (
                    "LayerElementColor", [("I", 0)],
                    [
                        ("MappingInformationType", [("S", "ByVertice")], []),
                        ("Colors", [("d", [0.0, 0.0, 1.0, 1.0, 0.5, 0.0, 1.0, 1.0, 1.0, 0.0, 1.0, 1.0])], []),
                        ("ColorIndex", [("i", [0, 1, 2])], []),
                    ],
                ),
            ]
            extra_objs = [
                # Non-socket Model with non-default transform + default scaling + short P + non-Properties70
                (
                    "Model", [("L", 400), ("S", "MeshNode\x00\x01Model"), ("S", "Mesh")],
                    [
                        ("OtherChild", [], []),
                        ("Properties70", [], [
                            ("P", [("S", "Short")], []),
                            ("P", [("S", "Lcl Translation"), ("S", ""), ("S", ""), ("S", ""), ("D", 5.0), ("D", 0.0), ("D", 0.0)], []),
                            ("P", [("S", "Lcl Scaling"), ("S", ""), ("S", ""), ("S", ""), ("D", 1.0), ("D", 1.0), ("D", 1.0)], []),
                        ]),
                    ],
                ),
                # Non-mesh Geometry (skipped)
                ("Geometry", [("L", 401), ("S", "Curve\x00\x01Geometry"), ("S", "NurbsCurve")], []),
                # Duplicate collision hull (with .001 suffix stripped)
                (
                    "Geometry", [("L", 402), ("S", "UCX_Hull.001\x00\x01Geometry"), ("S", "Mesh")],
                    [("Vertices", [("d", _flatten_verts_cm(box_v))], []), ("PolygonVertexIndex", [("i", _encode_poly_indices(box_p))], [])],
                ),
                (
                    "Geometry", [("L", 403), ("S", "UCX_Hull.002\x00\x01Geometry"), ("S", "Mesh")],
                    [("Vertices", [("d", _flatten_verts_cm(box_v))], []), ("PolygonVertexIndex", [("i", _encode_poly_indices(box_p))], [])],
                ),
            ]
            fbx_p = _write(
                root,
                "complex.fbx",
                _make_fbx(
                    uv0=None,
                    normals=None,
                    poly_mats=[0],
                    sockets={"SOCKET_A": (10.0, 20.0, 30.0)},
                    unit_scale="bad-float",
                    version=7500,
                    extra_geom_children=extra_geom,
                    extra_objects=extra_objs,
                ),
            )
            ext = lint_art.inspect_fbx_extended(fbx_p)
            self.assertEqual(ext.version, 7500)
            self.assertEqual(ext.unit_scale_factor, 0.0)
            self.assertEqual(ext.sockets_cm["SOCKET_A"], (10.0, 20.0, 30.0))
            self.assertEqual(ext.transformed_nodes, ["Lcl Translation"])
            self.assertEqual(ext.uv_layer_count, 3)
            self.assertTrue(math.isnan(ext.uv0_per_corner[2][0]))
            self.assertEqual(len(ext.uv1_per_corner), 3)
            self.assertIn("UCX_Hull", ext.collision_hulls)
            self.assertIn("UCX_Hull (duplicate)", ext.collision_hulls)
            self.assertIn("Color", ext.color_layers)
            self.assertEqual(len(ext.normals_per_corner), 3)

            # ByPolygon normals + ByPolygon materials + duplicate socket error
            norm_bp = [(
                "LayerElementNormal", [("I", 0)],
                [("MappingInformationType", [("S", "ByPolygon")], []), ("Normals", [("d", [0.0, 0.0, 1.0])], [])],
            )]
            bp_p = _write(
                root,
                "bp.fbx",
                _make_fbx(
                    polys=((0, 1, 2), (0, 2, 1)),
                    uv0=((0.1, 0.1),) * 6,
                    normals=None,
                    materials=("M_A", "M_B"),
                    poly_mats=[0, 1],
                    extra_geom_children=norm_bp,
                ),
            )
            ext_bp = lint_art.inspect_fbx_extended(bp_p)
            self.assertEqual(len(ext_bp.normals_per_corner), 6)
            self.assertEqual(ext_bp.poly_material_indices, [0, 1])

            dup_sock_objs = [
                ("Model", [("L", 500), ("S", "SOCKET_X\x00\x01Model"), ("S", "Null")], []),
                ("Model", [("L", 501), ("S", "SOCKET_X\x00\x01Model"), ("S", "Null")], []),
            ]
            dup_p = _write(root, "dupsock.fbx", _make_fbx(extra_objects=dup_sock_objs))
            with self.assertRaisesRegex(ValueError, "duplicate socket"):
                lint_art.inspect_fbx_extended(dup_p)

    def test_hull_closed_and_convex_and_oriented_box(self) -> None:
        verts, quads = _box_verts_polys_m(0, 0, 0, 2, 1, 3)
        # Flip one face winding so dot(normal, p0-center) < 0 branch runs
        quads_flipped = [quads[0][::-1], *quads[1:]]
        self.assertEqual(lint_art.is_hull_closed_and_convex(verts, quads_flipped), (True, "ok"))
        self.assertFalse(lint_art.is_hull_closed_and_convex(verts[:3], quads)[0])
        self.assertFalse(lint_art.is_hull_closed_and_convex(verts, [(0, 0, 1), *quads[1:]])[0])
        self.assertFalse(lint_art.is_hull_closed_and_convex(verts, quads[:-1])[0])
        flat_v = [(x, y, 0.0) for x, y, _ in verts]
        self.assertFalse(lint_art.is_hull_closed_and_convex(flat_v, quads)[0])
        # Collinear face (v1 == v0)
        col_v = [verts[0], verts[0], *verts[2:]]
        self.assertFalse(lint_art.is_hull_closed_and_convex(col_v, quads)[0])
        # Non-planar quad face (pull vertex 6 slightly out of plane)
        np_v = list(verts)
        np_v[6] = (2.0, 1.2, 3.0)
        self.assertFalse(lint_art.is_hull_closed_and_convex(np_v, quads)[0])
        # Closed non-convex triangulated box (indent a face center vertex inward)
        bv, bt = _box_verts_polys_m(0, 0, 0, 2, 2, 2, triangulate=True)
        # Replace top face (tris 2,3 = (4,5,6), (4,6,7)) with 4 tris meeting an indented apex (1,1,1)
        nc_v = bv + [(1.0, 1.0, 1.0)]
        nc_p = [t for t in bt if set(t) != {4, 5, 6} and set(t) != {4, 6, 7}] + [
            (4, 5, 8), (5, 6, 8), (6, 7, 8), (7, 4, 8),
        ]
        ok, reason = lint_art.is_hull_closed_and_convex(nc_v, nc_p)
        self.assertFalse(ok)
        self.assertIn("convexity", reason)

        # is_oriented_box
        ang = math.radians(30.0)
        c, s = math.cos(ang), math.sin(ang)
        rot_box = [(c * x - s * y, s * x + c * y, z) for x, y, z in verts]
        self.assertTrue(lint_art.is_oriented_box(rot_box))
        self.assertFalse(lint_art.is_oriented_box(rot_box[:7]))
        self.assertFalse(lint_art.is_oriented_box([(0.0, 0.0, 0.0)] * 8))
        skew = list(verts)
        skew[7] = (0.3, 1.0, 3.0)
        self.assertFalse(lint_art.is_oriented_box(skew))

    def test_geometry_signature_invariance_and_errors(self) -> None:
        verts, tris = _box_verts_polys_m(0, 0, 0, 2, 3, 5, triangulate=True)
        uv0 = [(float(i % 3) * 0.3, float(i // 3) * 0.05) for i in range(len(tris) * 3)]
        e1 = lint_art.FbxExtendedInfo(render_verts_m=verts, render_polys=tris, uv0_per_corner=uv0)
        verts_rot = [(y * 2.0 + 10.0, -x * 2.0 - 5.0, z * 2.0 + 3.0) for x, y, z in verts]
        e2 = lint_art.FbxExtendedInfo(render_verts_m=verts_rot, render_polys=tris, uv0_per_corner=uv0)
        s1, m1, _ = lint_art.geometry_signature(e1)
        s2, m2, _ = lint_art.geometry_signature(e2)
        self.assertEqual(s1, s2)
        self.assertEqual(m1, m2)

        with self.assertRaises(ValueError):
            lint_art.geometry_signature(lint_art.FbxExtendedInfo())
        with self.assertRaises(ValueError):
            lint_art.geometry_signature(lint_art.FbxExtendedInfo(render_verts_m=verts, render_polys=tris, uv0_per_corner=[(0.0, 0.0)]))


# ---------------------------------------------------------------------------
# 3. Texture checks, botanical fill, UV validation, wind & foliage normals
# ---------------------------------------------------------------------------

class TestTextureChecksAndUVs(unittest.TestCase):
    def test_dielectric_albedo_and_normal_map(self) -> None:
        errs, _ = lint_art.check_dielectric_albedo_array(np.zeros((8, 8), dtype=np.uint8), "g.png", seamless_wrap=False)
        self.assertIn("Expected 3- or 4-channel", errs[0])

        ok_rgb = np.full((16, 16, 3), 128, dtype=np.uint8)
        self.assertEqual(lint_art.check_dielectric_albedo_array(ok_rgb, "ok.png", seamless_wrap=True)[0], [])

        dark = np.full((16, 16, 3), 10, dtype=np.uint8)
        self.assertTrue(any("p05=" in e for e in lint_art.check_dielectric_albedo_array(dark, "d.png", seamless_wrap=False)[0]))

        bright = np.full((16, 16, 3), 250, dtype=np.uint8)
        self.assertTrue(any("p95=" in e for e in lint_art.check_dielectric_albedo_array(bright, "b.png", seamless_wrap=False)[0]))

        biased = np.full((16, 16, 3), 180, dtype=np.uint8)
        biased[8:, :, :] = 80
        self.assertTrue(any("bias" in e for e in lint_art.check_dielectric_albedo_array(biased, "tb.png", seamless_wrap=True)[0]))

        # RGBA cutout (opaque & all-transparent) + translucency alpha
        rgba = np.full((16, 16, 4), 120, dtype=np.uint8)
        rgba[:, :, 3] = 255
        self.assertEqual(lint_art.check_dielectric_albedo_array(rgba, "cut.png", seamless_wrap=False)[0], [])
        rgba[:, :, 3] = 0
        self.assertEqual(lint_art.check_dielectric_albedo_array(rgba, "alltrans.png", seamless_wrap=False)[0], [])
        self.assertTrue(
            any("translucency alpha" in e for e in lint_art.check_dielectric_albedo_array(rgba, "lat.png", seamless_wrap=False, translucency_in_alpha=True)[0])
        )
        rgba[0, 0, 3] = 200
        self.assertEqual(
            lint_art.check_dielectric_albedo_array(rgba, "lat.png", seamless_wrap=False, translucency_in_alpha=True)[0], []
        )

        # Normal map checks
        self.assertTrue(lint_art.check_normal_map_array(np.zeros((8, 8), dtype=np.uint8), "n.png"))
        ok_n = np.zeros((8, 8, 3), dtype=np.uint8)
        ok_n[:, :, 0] = 128
        ok_n[:, :, 1] = 128
        ok_n[:, :, 2] = 255
        self.assertEqual(lint_art.check_normal_map_array(ok_n, "n.png"), [])
        bad_b = np.full((8, 8, 3), 100, dtype=np.uint8)
        self.assertTrue(any("blue mean" in e for e in lint_art.check_normal_map_array(bad_b, "n.png")))
        bad_len = np.full((8, 8, 3), 255, dtype=np.uint8)
        self.assertTrue(any("unit-length" in e for e in lint_art.check_normal_map_array(bad_len, "n.png")))

    def test_seamless_tile_quality_all_branches(self) -> None:
        good = _periodic_tile_rgb(64, seed=11)
        self.assertEqual(lint_art.check_seamless_tile_quality(good, "ok.png", seamless_4way=True)[0], [])
        self.assertEqual(lint_art.check_seamless_tile_quality(good[..., 0], "gray.png", seamless_4way=True)[0], [])
        self.assertEqual(lint_art.check_seamless_tile_quality(good, "norm.png", seamless_4way=True, is_normal_map=True)[0], [])
        self.assertEqual(lint_art.check_seamless_tile_quality(good, "lr.png", seamless_4way=False)[0], [])

        # LR-only failures: RGB RMSE, Alpha RMSE, blurry LR seam
        lr_bad = np.dstack((good, np.full((64, 64), 120, dtype=np.uint8)))
        lr_bad[:, 0, :3] = 10
        lr_bad[:, -1, :3] = 240
        lr_bad[:, 0, 3] = 0
        lr_bad[:, -1, 3] = 255
        lr_bad[:, :16, :] = 128
        lr_bad[:, -16:, :] = 128
        lr_bad[:, 0, :3] = 10
        lr_bad[:, -1, :3] = 240
        lr_bad[:, 0, 3] = 0
        lr_bad[:, -1, 3] = 255
        errs_lr, _ = lint_art.check_seamless_tile_quality(lr_bad, "lr_bad.png", seamless_4way=False)
        self.assertTrue(any("left-right edge RMSE" in e for e in errs_lr))
        self.assertTrue(any("left-right alpha edge RMSE" in e for e in errs_lr))
        self.assertTrue(any("Blurry left-right" in e for e in errs_lr))

        # 4-way edge RMSE (RGB & alpha) + blurry 4-way border
        bad4 = np.dstack((good, np.full((64, 64), 120, dtype=np.uint8)))
        bad4[:16, :, :] = 128
        bad4[-16:, :, :] = 128
        bad4[:, :16, :] = 128
        bad4[:, -16:, :] = 128
        bad4[0, :, :3] = 10
        bad4[-1, :, :3] = 240
        bad4[0, :, 3] = 0
        bad4[-1, :, 3] = 255
        errs4, _ = lint_art.check_seamless_tile_quality(bad4, "bad4.png", seamless_4way=True)
        self.assertTrue(any("Seamless edge RMSE" in e for e in errs4))
        self.assertTrue(any("Seamless alpha edge RMSE" in e for e in errs4))
        self.assertTrue(any("border-band Laplacian" in e for e in errs4))

        # 2x2 repeat -> autocorr peak > 0.42
        half = _periodic_tile_rgb(32, seed=19)
        rep = np.tile(half, (2, 2, 1))
        errs_ac, _ = lint_art.check_seamless_tile_quality(rep, "rep.png", seamless_4way=True)
        self.assertTrue(any("cross-correlation peak" in e for e in errs_ac))

        # Mirror symmetry -> mirror_corr > 0.45
        mir = good.copy()
        mir[:, 32:, :] = mir[:, :32, :][:, ::-1, :]
        errs_m, _ = lint_art.check_seamless_tile_quality(mir, "mir.png", seamless_4way=True)
        self.assertTrue(any("Mirror-symmetry" in e for e in errs_m))

    def test_botanical_fill_and_atlas_folder(self) -> None:
        self.assertEqual(lint_art._compute_region_sky_gap_pct(np.zeros((16, 16), dtype=bool)), 0.0)
        self.assertTrue(lint_art.check_botanical_fill_array(np.zeros((16, 16, 3), dtype=np.uint8), "pine", "x.png")[0])
        with self.assertRaises(ValueError):
            lint_art.check_botanical_fill_array(np.zeros((16, 16, 4), dtype=np.uint8), "cactus", "x.png")

        good_bot = _botanical_rgba(128)
        for sp in ("pine", "bamboo", "deciduous", "willow"):
            errs, note = lint_art.check_botanical_fill_array(good_bot, sp, f"T_{sp}.png")
            self.assertEqual(errs, [], f"{sp}: {errs}")
            self.assertIn("fill=", note)

        solid = np.full((64, 64, 4), 255, dtype=np.uint8)
        errs_s, _ = lint_art.check_botanical_fill_array(solid, "pine", "solid.png")
        self.assertTrue(any("outside airy window" in e for e in errs_s))
        self.assertTrue(any("sky-gap aperture" in e for e in errs_s))

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            errs_miss, _ = lint_art.check_foliage_atlas_fill(root)
            self.assertEqual(len(errs_miss), 4)
            for fname in ("T_Leaf_Pine_D.png", "T_Leaf_Bamboo_D.png", "T_Leaf_Deciduous_D.png", "T_Leaf_Willow_D.png"):
                _save_png(root, f"Staging/Textures/Foliage/{fname}", good_bot)
            errs_ok, note_ok = lint_art.check_foliage_atlas_fill(root)
            self.assertEqual(errs_ok, [])
            self.assertIn("T_Leaf_Pine_D.png", note_ok)

    def test_classify_slots_and_validate_fbx_slot_uvs(self) -> None:
        ext = lint_art.FbxExtendedInfo(
            material_names=[
                "StoneWrap", "TrimClamp", "M_Foliage_Leaf", "LatticeScreen", "M_Bark", "UnknownMat"
            ]
        )
        modes = lint_art.classify_fbx_material_slots(ext, "Staging/Meshes/Shuangjin/Kits/SM_Kit.fbx")
        self.assertEqual(modes, {0: "Wrap", 1: "Clamp", 2: "Clamp", 3: "Clamp", 4: "Wrap", 5: "Clamp"})
        self.assertEqual(lint_art.classify_fbx_material_slots(lint_art.FbxExtendedInfo(material_names=["M_X"]), "SM_Rock_01.fbx"), {0: "Wrap"})
        self.assertEqual(
            lint_art.classify_fbx_material_slots(lint_art.FbxExtendedInfo(material_names=["M_0", "M_1"]), "SM_Tree_01.fbx"),
            {0: "Wrap", 1: "Clamp"},
        )
        self.assertEqual(
            lint_art.classify_fbx_material_slots(
                lint_art.FbxExtendedInfo(material_names=["M_A", "M_B"]),
                "Staging/Meshes/Shuangjin/Kits/SM_A.fbx",
                spec_row_text="Wrap only",
            ),
            {0: "Wrap", 1: "Wrap"},
        )

        # validate_fbx_slot_uvs errors
        self.assertTrue(lint_art.validate_fbx_slot_uvs(lint_art.FbxExtendedInfo(), "a.fbx"))
        verts = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)]
        polys = [(0, 1, 2)]
        self.assertTrue(
            any("Incomplete" in e for e in lint_art.validate_fbx_slot_uvs(
                lint_art.FbxExtendedInfo(render_verts_m=verts, render_polys=polys, uv0_per_corner=[(0.1, 0.1)]), "a.fbx"
            ))
        )
        self.assertTrue(
            any("Invalid UV0 material mapping" in e for e in lint_art.validate_fbx_slot_uvs(
                lint_art.FbxExtendedInfo(
                    render_verts_m=verts, render_polys=polys,
                    uv0_per_corner=[(0.1, 0.1), (0.5, 0.1), (0.1, 0.5)],
                    poly_material_indices=[5],
                ),
                "a.fbx",
            ))
        )

        # Clamp OOB across 2 polys (hits prev is None and prev is not None)
        oob_ext = lint_art.FbxExtendedInfo(
            render_verts_m=verts,
            render_polys=[(0, 1, 2), (0, 2, 1)],
            uv0_per_corner=[(0.0, 0.1), (0.5, 0.1), (0.1, 0.5), (0.2, 0.2), (1.05, 0.2), (0.2, 0.9)],
            material_names=["M_Clamp"],
        )
        self.assertTrue(any("Clamp slot 0" in e for e in lint_art.validate_fbx_slot_uvs(oob_ext, "a.fbx")))

        # Wrap valid (Streets, Water, Bark, explicit texture_size_px), degenerate, collapsed, OOB density, anisotropy
        wrap_ok = lint_art.FbxExtendedInfo(
            render_verts_m=verts,
            render_polys=polys,
            uv0_per_corner=[(0.0, 0.0), (0.25, 0.0), (0.0, 0.25)],
            material_names=["StoneWrap"],
        )
        self.assertEqual(lint_art.validate_fbx_slot_uvs(wrap_ok, "Staging/Meshes/Shuangjin/Streets/SM_S.fbx", allow_wrap_uv0=True), [])
        self.assertEqual(lint_art.validate_fbx_slot_uvs(wrap_ok, "Staging/Meshes/Shuangjin/Water/SM_W.fbx", allow_wrap_uv0=True), [])
        self.assertEqual(lint_art.validate_fbx_slot_uvs(wrap_ok, "Staging/Meshes/Foliage/SM_Tree_01.fbx", allow_wrap_uv0=True), [])
        self.assertEqual(lint_art.validate_fbx_slot_uvs(wrap_ok, "SM_Rock_01.fbx", texture_size_px=1024), [])

        # Degenerate 3D tri -> no measurable UV triangles
        degen = lint_art.FbxExtendedInfo(
            render_verts_m=[(0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)],
            render_polys=polys,
            uv0_per_corner=[(0.0, 0.0), (0.5, 0.0), (0.0, 0.5)],
            material_names=["M_Bark"],
        )
        self.assertTrue(any("no measurable UV triangles" in e for e in lint_art.validate_fbx_slot_uvs(degen, "SM_Rock_01.fbx")))

        # Collapsed UV -> immediate error
        col_uv = lint_art.FbxExtendedInfo(
            render_verts_m=verts, render_polys=polys,
            uv0_per_corner=[(0.1, 0.1), (0.1, 0.1), (0.1, 0.1)],
            material_names=["M_Bark"],
        )
        self.assertTrue(any("collapsed Wrap mapping" in e for e in lint_art.validate_fbx_slot_uvs(col_uv, "SM_Rock_01.fbx")))

        # Low density + high anisotropy
        stretched = lint_art.FbxExtendedInfo(
            render_verts_m=verts, render_polys=polys,
            uv0_per_corner=[(0.0, 0.0), (0.01, 0.0), (0.0, 0.1)],
            material_names=["M_Bark"],
        )
        errs_st = lint_art.validate_fbx_slot_uvs(stretched, "SM_Rock_01.fbx")
        self.assertTrue(any("texel density" in e for e in errs_st))
        self.assertTrue(any("anisotropy" in e for e in errs_st))

    def test_wind_channels_leaf_normals_and_rock_pinching(self) -> None:
        verts = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 2.0)]
        idx = [0, 1, 2]
        uv1 = _make_wind_uv1(verts, idx)
        cols = [(0.0, 0.0, 1.0, 1.0), (0.5, 0.0, 1.0, 1.0), (1.0, 0.0, 1.0, 1.0)]
        ext = lint_art.FbxExtendedInfo(
            render_verts_m=verts, render_polys=[(0, 1, 2)], render_poly_indices=idx,
            uv1_per_corner=uv1, color_layers={"WindWeights": cols}, poly_material_indices=[1],
        )
        self.assertEqual(lint_art.check_wind_channels("Staging/Meshes/Foliage/SM_Tree_01.fbx", ext), [])
        self.assertEqual(lint_art.check_wind_channels("Staging/Meshes/Foliage/SM_Grass_01.fbx", ext), [])

        # Mismatched bark/leaf slot, non-tree B<0.98, bad UV1, bad vertex indices, bad WindWeights shape
        ext_bad = lint_art.FbxExtendedInfo(
            render_verts_m=verts, render_polys=[(0, 1, 2)], render_poly_indices=idx,
            uv1_per_corner=[(0.0, 0.0)] * 3,
            color_layers={"WindWeights": [(0.0, 0.0, 0.0, 1.0)] * 3},
            poly_material_indices=[1],
        )
        errs_tree = lint_art.check_wind_channels("SM_Tree_01.fbx", ext_bad)
        self.assertTrue(any("bark (0) / leaf (1)" in e for e in errs_tree))
        self.assertTrue(any("macro AO" in e for e in errs_tree))
        self.assertTrue(any("WindWeights.B=1" in e for e in lint_art.check_wind_channels("SM_Grass_01.fbx", ext_bad)))

        ext_oob = lint_art.FbxExtendedInfo(
            render_verts_m=verts, render_poly_indices=[0, 1, 99],
            uv1_per_corner=[(0.0, 0.0)], color_layers={"WindWeights": [(0.0, 0.0, 1.0, 1.0)]},
        )
        errs_oob = lint_art.check_wind_channels("SM_Grass_01.fbx", ext_oob)
        self.assertTrue(any("finite normalized RGBA" in e for e in errs_oob))
        self.assertTrue(any("Invalid vertex indices" in e for e in errs_oob))

        ext_uv1 = lint_art.FbxExtendedInfo(
            render_verts_m=verts, render_poly_indices=idx,
            uv1_per_corner=[(2.0, 0.0)] * 3, color_layers={"WindWeights": cols},
        )
        self.assertTrue(any("UV1 wind-pivot" in e for e in lint_art.check_wind_channels("SM_Grass_01.fbx", ext_uv1)))

        # check_foliage_leaf_normals
        self.assertIn("Missing WindWeights", lint_art.check_foliage_leaf_normals("t.fbx", lint_art.FbxExtendedInfo())[0] or "")
        self.assertIn(
            "Missing LayerElementNormal",
            lint_art.check_foliage_leaf_normals("t.fbx", lint_art.FbxExtendedInfo(color_layers={"WindWeights": cols}))[0] or "",
        )
        # Bark-only + degenerate poly + overflow -> 0 leaf tris
        bark_ext = lint_art.FbxExtendedInfo(
            render_polys=[(0, 1), (0, 1, 2), (0, 1, 2)],
            color_layers={"WindWeights": [(0.0, 0.0, 0.0, 1.0)] * 5},
            normals_per_corner=[(0.0, 0.0, 1.0)] * 5,
        )
        self.assertIn("0 leaf-card triangles", lint_art.check_foliage_leaf_normals("t.fbx", bark_ext)[0] or "")
        # Good upward leaf normals
        good_ln = lint_art.FbxExtendedInfo(
            render_polys=[(0, 1, 2)],
            color_layers={"WindWeights": cols},
            normals_per_corner=[(0.0, 0.0, 1.0)] * 3,
        )
        err_ln, metric = lint_art.check_foliage_leaf_normals("t.fbx", good_ln)
        self.assertIsNone(err_ln)
        self.assertIn("mean_nz=1.000", metric)
        # Downward + zero-length normals -> fail mean_nz & neg_pct
        down_ln = lint_art.FbxExtendedInfo(
            render_polys=[(0, 1, 2), (0, 1, 2)],
            color_layers={"WindWeights": cols * 2},
            normals_per_corner=[(0.0, 0.0, -1.0)] * 3 + [(0.0, 0.0, 0.0)] * 3,
        )
        err_down, _ = lint_art.check_foliage_leaf_normals("t.fbx", down_ln)
        self.assertIn("mean normal.z", err_down or "")
        self.assertIn("normal.z < 0.0", err_down or "")

        # check_rock_polar_uv_pinching
        self.assertIsNone(lint_art.check_rock_polar_uv_pinching("r.fbx", lint_art.FbxExtendedInfo()))
        top_verts = [(0.0, 0.0, 1.0), (1.0, 0.0, 1.0), (0.0, 1.0, 1.0)]
        top_polys = [(0, 1, 2)] * 10
        ok_rock = lint_art.FbxExtendedInfo(
            render_verts_m=top_verts, render_polys=top_polys,
            uv0_per_corner=[(0.0, 0.0), (0.5, 0.0), (0.0, 0.5)] * 10,
        )
        self.assertIsNone(lint_art.check_rock_polar_uv_pinching("r.fbx", ok_rock))
        pinched = lint_art.FbxExtendedInfo(
            render_verts_m=top_verts, render_polys=top_polys,
            uv0_per_corner=[(0.5, 0.5), (0.5, 0.5), (0.5, 0.5)] * 10,
        )
        self.assertIn("polar/degenerate UV pinching", lint_art.check_rock_polar_uv_pinching("r.fbx", pinched) or "")


# ---------------------------------------------------------------------------
# 4. Home Valley terrain checks (LINT-ART-05 & LINT-ART-10)
# ---------------------------------------------------------------------------

class TestHomeValleyTerrain(unittest.TestCase):
    _td: tempfile.TemporaryDirectory[str]
    _repo: Path
    _vars: Dict[str, Any]
    _cache: lint_art._TerrainLintCache

    @classmethod
    def setUpClass(cls) -> None:
        cls._td = tempfile.TemporaryDirectory()
        cls._repo = Path(cls._td.name)
        cls._vars = _home_valley_vars()
        _write(cls._repo, "ArtSource/Terrain/HomeValley.vars.json", json.dumps(cls._vars))

        # Construct a clean 2521x2521 synthetic heightfield satisfying both LINT-ART-05 & LINT-ART-10
        shape = (2521, 2521)
        half = 1260
        height_m = np.full(shape, 20.0, dtype=np.float32)

        # Carve flat pads at each locked clearing pad's target elevation (>= 2.0% coverage)
        ct_mask = np.zeros(shape, dtype=np.uint8)
        for pad in cls._vars["clearingPads"]:
            cx = int(round(pad["centerXM"] + half))
            cy = int(round(pad["centerYM"] + half))
            r = 112
            y0, y1 = max(0, cy - r), min(2521, cy + r)
            x0, x1 = max(0, cx - r), min(2521, cx + r)
            height_m[y0:y1, x0:x1] = float(pad["targetElevationM"])
            ct_mask[y0 + 8 : y1 - 8, x0 + 8 : x1 - 8] = 255

        # Add steep-slope hydraulic gully relief (>16 deg, high-freq +/-3m) in an outer corner
        gy_idx = np.arange(0, 120, dtype=np.float32)
        gx_idx = np.arange(0, 120, dtype=np.float32)
        height_m[50:170, 50:170] = (
            40.0 + 0.6 * gy_idx[:, None] + 3.5 * np.sin(gx_idx[None, :] * 0.45) * np.cos(gy_idx[:, None] * 0.35)
        )

        # Carve stream spline centerline (>= 160 cm) and Natural Pool basin & confluence (>= 220 cm)
        pool_cfg = cls._vars["naturalPoolMeters"]
        dense = lint_art.catmull_rom_samples(
            cls._vars["streamWaypointsMeters"], samples_per_seg=20, pool_cfg=pool_cfg, monotone_z=True
        )
        for wx, wy, wz, _ in dense:
            c = int(round(wx + half))
            r = int(round(wy + half))
            if 0 <= r < 2521 and 0 <= c < 2521:
                height_m[max(0, r - 2) : min(2521, r + 3), max(0, c - 2) : min(2521, c + 3)] = float(wz - 3.0)
        pc = int(round(pool_cfg["centerX"] + half))
        pr = int(round(pool_cfg["centerY"] + half))
        height_m[pr - 115 : pr + 116, pc - 125 : pc + 126] = float(pool_cfg["waterSurfaceZ"] - 3.0)

        u16 = np.clip(np.rint(height_m * 128.0 + 32768.0), 0, 65535).astype(np.uint16)
        slope_deg = np.zeros(shape, dtype=np.float32)
        slope_deg[50:170, 50:170] = 28.0
        cls._cache = lint_art._TerrainLintCache(
            vars_cfg=cls._vars,
            u16=u16.astype(np.float32),
            height_m=height_m,
            slope_deg=slope_deg,
            spacing_m=1.0,
            half_ext_m=1260.0,
            fft_ratio=1.2,
            fft_peak_wl=10.0,
        )

        # Save real 2521x2521 PNGs once with compress_level=1 for fast compact I/O
        _save_png(cls._repo, "Staging/Terrain/T_HomeValley_H16.png", u16, compress_level=1)
        cls._zero_2521_png = _save_png(cls._repo, "Staging/Terrain/T_HomeValley_Mask_Meadow.png", np.zeros(shape, dtype=np.uint8), mode="L", compress_level=1).read_bytes()
        for mname in lint_art.TERRAIN_MASKS_V011:
            if mname == "T_HomeValley_Mask_ClearingTurf.png":
                _save_png(cls._repo, f"Staging/Terrain/{mname}", ct_mask, mode="L", compress_level=1)
            elif mname != "T_HomeValley_Mask_Meadow.png":
                _write(cls._repo, f"Staging/Terrain/{mname}", cls._zero_2521_png)
        fm = np.zeros((1024, 1024, 3), dtype=np.uint8)
        fm[0, 0, 2] = 200
        _save_png(cls._repo, "Staging/Terrain/T_Water_FlowMap.png", fm, compress_level=1)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._td.cleanup()

    def test_load_terrain_lint_cache(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            self.assertEqual(lint_art._load_terrain_lint_cache(r)[2], "missing H16")
            _save_png(r, "Staging/Terrain/T_HomeValley_H16.png", np.zeros((16, 16), dtype=np.uint16))
            self.assertEqual(lint_art._load_terrain_lint_cache(r)[2], "missing vars")
            _write(r, "ArtSource/Terrain/HomeValley.vars.json", json.dumps(self._vars))
            self.assertIn("bad shape", lint_art._load_terrain_lint_cache(r)[2])

        with mock.patch.object(lint_art, "compute_steep_slope_fft_ratio", return_value=(1.4, 9.5, {})):
            cache, errs, status = lint_art._load_terrain_lint_cache(self._repo)
        self.assertEqual(status, "ok")
        self.assertEqual(errs, [])
        self.assertIsNotNone(cache)
        assert cache is not None
        self.assertAlmostEqual(cache.fft_ratio, 1.4)

    def test_terrain_destriping_and_troughs_pass_and_fail(self) -> None:
        errs, info = lint_art.check_terrain_destriping_and_troughs(self._repo, terrain_cache=self._cache)
        self.assertEqual(errs, [], info)
        self.assertIn("masks=10/10", info)

        # Error branches in a fresh temp dir (fast tiny masks + cache overrides)
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            # terrain_cache=None missing H16
            e0, _ = lint_art.check_terrain_destriping_and_troughs(r, terrain_cache=None)
            self.assertTrue(e0)

            # One wrong shape mask, one RGB 2521x2521 mask, rest missing; bad flowmap; upstream streambed (fast in-memory arrays)
            _write(r, "Staging/Terrain/T_HomeValley_Mask_Meadow.png", b"stub")
            _write(r, "Staging/Terrain/T_HomeValley_Mask_Bench.png", b"stub")
            _write(r, "Staging/Terrain/T_HomeValley_Mask_Streambed.png", b"stub")
            _write(r, "Staging/Terrain/T_Water_FlowMap.png", b"stub")
            sb = np.zeros((2521, 2521), dtype=np.uint8)
            sb[10, 2000] = 255
            stub_imgs: Dict[str, np.ndarray] = {
                "T_HomeValley_Mask_Meadow.png": np.zeros((8, 8), dtype=np.uint8),
                "T_HomeValley_Mask_Bench.png": np.broadcast_to(np.zeros((1, 1, 3), dtype=np.uint8), (2521, 2521, 3)),
                "T_HomeValley_Mask_Streambed.png": sb,
                "T_Water_FlowMap.png": np.zeros((32, 32, 3), dtype=np.uint8),
            }
            open_stub = lambda fp, *a, **kw: _MemImg(stub_imgs[Path(fp).name])

            flat_h = np.full((2521, 2521), 500.0, dtype=np.float32)
            bad_cache = lint_art._TerrainLintCache(
                vars_cfg=self._vars,
                u16=np.full((2521, 2521), 32768.0, dtype=np.float32),
                height_m=flat_h,
                slope_deg=self._cache.slope_deg,
                spacing_m=1.0,
                half_ext_m=1260.0,
                fft_ratio=3.5,
                fft_peak_wl=10.0,
            )
            fake_uphill = [(0.0, 0.0, 10.0, 5.0), (10.0, 0.0, 12.0, 5.0)]
            with (
                mock.patch.object(lint_art.Image, "open", new=open_stub),
                mock.patch.object(lint_art, "catmull_rom_samples", return_value=fake_uphill),
            ):
                errs_bad, _ = lint_art.check_terrain_destriping_and_troughs(r, terrain_cache=bad_cache)
            joined = "\n".join(errs_bad)
            for needle in ("flatline", "Expected 2521x2521", "8-bit single-channel", "Missing terrain mask",
                           "Expected 1024x1024x3", "de-striping limit", "monotonicity violated",
                           "carved streambed", "Natural Pool center depth", "upstream of X >"):
                self.assertIn(needle, joined)

            # Missing flowmap & constant-B flowmap
            (r / "Staging/Terrain/T_Water_FlowMap.png").unlink()
            with mock.patch.object(lint_art.Image, "open", new=open_stub):
                self.assertTrue(any("Missing spline-baked" in e for e in lint_art.check_terrain_destriping_and_troughs(r, terrain_cache=bad_cache)[0]))
            _write(r, "Staging/Terrain/T_Water_FlowMap.png", b"stub")
            stub_imgs["T_Water_FlowMap.png"] = np.broadcast_to(np.zeros((1, 1, 3), dtype=np.uint8), (1024, 1024, 3))
            with mock.patch.object(lint_art.Image, "open", new=open_stub):
                self.assertTrue(any("Flow speed channel B" in e for e in lint_art.check_terrain_destriping_and_troughs(r, terrain_cache=bad_cache)[0]))

    def test_clearing_slopes_and_gullies_pass_and_fail(self) -> None:
        sdf_miss = {"d_pool": 10.0, "d_stream": 10.0, "d_water": 10.0}
        sdf_ok = {"d_pool": 0.0, "d_stream": 0.0, "d_water": -5.0}
        sdf_cusp = {"d_pool": 0.0, "d_stream": 0.0, "d_water": 0.0}

        def _fast_sdf(wx: float, wy: float, *_a: Any, **_kw: Any) -> Dict[str, float]:
            return sdf_ok if (-344.0 <= wx <= -336.0 and 206.0 <= wy <= 214.0) else sdf_miss

        with (
            mock.patch.object(lint_art, "gaussian_filter", new=lambda a, sigma=8.0: np.full_like(a, 20.0)),
            mock.patch.object(lint_art, "sample_fluvial_channel_field", new=lambda wx, wy, cfg: {"d_water": np.full(wx.shape, 60.0, dtype=np.float32)}),
            mock.patch.object(lint_art, "evaluate_pool_confluence_sdf", new=_fast_sdf),
        ):
            errs, summary = lint_art.check_clearing_slopes_and_gullies(self._repo, terrain_cache=self._cache)
        self.assertEqual(errs, [], summary)
        self.assertIn("clearing_cov=", summary)

        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            self.assertEqual(lint_art.check_clearing_slopes_and_gullies(r, terrain_cache=None)[1], "missing terrain inputs")
            self.assertEqual(lint_art.check_clearing_slopes_and_gullies(r, terrain_cache=self._cache)[1], "missing terrain inputs")
            _save_png(r, "Staging/Terrain/T_HomeValley_Mask_ClearingTurf.png", np.zeros((8, 8), dtype=np.uint8), mode="L")
            self.assertEqual(lint_art.check_clearing_slopes_and_gullies(r, terrain_cache=self._cache)[1], "bad shape")

            # Tiny clearing coverage, flat terrain (0 steep pixels), bad pads, low SI, uphill, pool drift, small k_smin, C1 jump, 0 junctions
            ct_small = np.zeros((2521, 2521), dtype=np.uint8)
            ct_small[10:20, 10:20] = 255
            bad_vars = json.loads(json.dumps(self._vars))
            bad_vars["clearingPads"] = []
            bad_vars["naturalPoolMeters"]["confluenceSminRadiusM"] = 10.0
            bad_cache = lint_art._TerrainLintCache(
                vars_cfg=bad_vars,
                u16=self._cache.u16,
                height_m=np.zeros((2521, 2521), dtype=np.float32),
                slope_deg=np.zeros((2521, 2521), dtype=np.float32),
                spacing_m=1.0,
                half_ext_m=1260.0,
                fft_ratio=3.5,
                fft_peak_wl=8.0,
            )
            fake_dense = [(-340.0, 210.0, 6.0, 10.0), (500.0, 210.0, 8.0, 10.0)]
            kink_smin = lambda a, b, k: 0.0 if a <= b + k else (a - b - k) * 10.0
            with (
                mock.patch.object(lint_art.Image, "open", new=lambda _fp: _MemImg(ct_small)),
                mock.patch.object(lint_art, "gaussian_filter", new=lambda a, sigma=8.0: a),
                mock.patch.object(lint_art, "catmull_rom_samples", return_value=fake_dense),
                mock.patch.object(lint_art, "poly_smin", new=kink_smin),
                mock.patch.object(lint_art, "evaluate_pool_confluence_sdf", new=lambda *a, **kw: sdf_miss),
            ):
                e1, _ = lint_art.check_clearing_slopes_and_gullies(r, terrain_cache=bad_cache)
            j1 = "\n".join(e1)
            for needle in ("too small", "clearingPads must match", "0 steep-slope", "periodic striping",
                           "Full-valley river sinuosity", "Upper-to-pool river sinuosity", "monotonicity violated",
                           "leveling drift", "confluenceSminRadiusM", "C1 derivative jump", "0 Natural Pool confluence"):
                self.assertIn(needle, j1)

            # Second failure pass: steep clearing slopes, pad_metrics fail & ValueError, low gully relief, dry cusps
            ct_big = np.zeros((2521, 2521), dtype=np.uint8)
            ct_big[0:400, 0:400] = 255
            bad_slope = np.full((2521, 2521), 20.0, dtype=np.float32)
            cache2 = lint_art._TerrainLintCache(
                vars_cfg=self._vars,
                u16=self._cache.u16,
                height_m=np.full((2521, 2521), 10.0, dtype=np.float32),
                slope_deg=bad_slope,
                spacing_m=1.0,
                half_ext_m=1260.0,
                fft_ratio=1.0,
                fft_peak_wl=8.0,
            )
            with (
                mock.patch.object(lint_art.Image, "open", new=lambda _fp: _MemImg(ct_big)),
                mock.patch.object(lint_art, "gaussian_filter", new=lambda a, sigma=8.0: a),
                mock.patch.object(lint_art, "sample_fluvial_channel_field", new=lambda *a, **kw: {"d_water": np.full(10, 5.0, dtype=np.float32)}),
                mock.patch.object(lint_art, "pad_metrics", return_value=[("PadA", None, 9.0, 12.0, 5.0)]),
                mock.patch.object(lint_art, "evaluate_pool_confluence_sdf", new=lambda wx, wy, *a, **kw: sdf_cusp if (-341.0 <= wx <= -339.0 and 209.0 <= wy <= 211.0) else sdf_miss),
            ):
                e2, _ = lint_art.check_clearing_slopes_and_gullies(r, terrain_cache=cache2)
            j2 = "\n".join(e2)
            for needle in ("mean slope", "p95 slope", "PadA:", "micro-relief std", "gully relief p95", "V-cusp junction"):
                self.assertIn(needle, j2)

            with (
                mock.patch.object(lint_art.Image, "open", new=lambda _fp: _MemImg(ct_big)),
                mock.patch.object(lint_art, "gaussian_filter", new=lambda a, sigma=8.0: a),
                mock.patch.object(lint_art, "sample_fluvial_channel_field", new=lambda *a, **kw: {"d_water": np.full(10, 25.0, dtype=np.float32)}),
                mock.patch.object(lint_art, "pad_metrics", side_effect=ValueError("Empty protected pad")),
                mock.patch.object(lint_art, "evaluate_pool_confluence_sdf", new=lambda *a, **kw: sdf_miss),
            ):
                e3, _ = lint_art.check_clearing_slopes_and_gullies(r, terrain_cache=cache2)
            self.assertTrue(any("Empty protected pad" in e for e in e3))


# ---------------------------------------------------------------------------
# 5. Shuangjin source ledger, terrain, doors, buildings, water & inventory
# ---------------------------------------------------------------------------

class TestShuangjinCityChecks(unittest.TestCase):
    def test_git_lines_and_source_ledger(self) -> None:
        with mock.patch.object(lint_art.subprocess, "check_output", return_value="a\nb\n"):
            self.assertEqual(lint_art._git_lines(Path("."), "status"), ["a", "b"])

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            base_paths = [f"ArtSource/Concepts_2D/Base/T_{i:03d}.png" for i in range(140)]
            detail_paths = [
                f"ArtSource/Concepts_2D/Shuangjin/Detail/T_SJ_{fam}_{suf}.png"
                for fam in ("Joinery", "Trade", "Household", "Textile", "Lettering", "Contact")
                for suf in ("D", "H")
            ]
            conn_paths = [
                f"ArtSource/Concepts_2D/Shuangjin/Connectives/T_SJ_{fam}_{suf}.png"
                for fam in ("ConnectiveStone", "WeatheredPlaster", "BazaarCloth", "CurvedFlagstone")
                for suf in ("D", "H")
            ]
            for sub in ("ArtSource/Concepts_2D/Base", "ArtSource/Concepts_2D/Shuangjin/Detail",
                        "ArtSource/Concepts_2D/Shuangjin/Connectives", "docs/references", "Staging", "Content"):
                (root / sub).mkdir(parents=True, exist_ok=True)
            all_160 = base_paths + detail_paths + conn_paths
            outputs = []
            for idx, rel in enumerate(all_160):
                payload = (f"synthetic-source-bytes-{idx:04d}-" * 10).encode("ascii")
                (root / rel).write_bytes(payload)
                outputs.append({"path": rel, "sha256": hashlib.sha256(payload).hexdigest()})
            _write(root, "ArtSource/NanoBanana_Manifest.json", json.dumps({"schemaVersion": 1, "outputs": outputs}))

            with mock.patch.object(lint_art, "_git_lines", return_value=base_paths):
                self.assertEqual(lint_art.check_source_ledger(root, sj021=True, sj022=True), [])

            # Trigger path mismatch, schema/count mismatch, SHA mismatch, and copied reference
            ref_bytes = b"copied-reference-image-bytes-" * 10
            _write(root, "docs/references/ref_board.png", ref_bytes)
            _write(root, "Staging/copied.png", ref_bytes)
            _write(root, base_paths[0], b"tiny")
            _write(root, "ArtSource/NanoBanana_Manifest.json", json.dumps({"schemaVersion": 2, "outputs": outputs[:10]}))
            with mock.patch.object(lint_art, "_git_lines", return_value=base_paths[:10]):
                errs = lint_art.check_source_ledger(root, sj021=True, sj022=False)
            joined = "\n".join(errs)
            self.assertIn("specified source paths", joined)
            self.assertIn("NanoBanana_Manifest.json", joined)
            self.assertIn("SHA-256 mismatch", joined)
            self.assertIn("copy of a non-shipping reference", joined)

    def test_check_city_terrain_dry_and_full(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            shape = (1009, 1009)
            h16 = np.full(shape, 33000, dtype=np.uint16)
            h16[:, :20] = 32700  # western estuary
            # Canal line along y=0 (row 504), x from -504 to -470
            h16[504, :35] = 32700
            cfg = {"canals": {"North": {"pointsM": [[-500.0, 0.0], [-480.0, 0.0]]}}}
            districts = [{"id": f"D{i + 1}", "centroidCm": [(-200 + i * 50) * 100, 0]} for i in range(6)]
            lot_closed = {
                "id": "BLD_1", "kind": "Modular", "centerCm": [10000, 0, 100],
                "footprintCm": [[-100, -100], [100, -100], [100, 100], [-100, 100]], "yawDeg": 0,
            }
            lot_open = {"id": "SHED_1", "kind": "OpenAir", "centerCm": [0, 0, 0], "footprintCm": [[-50, -50], [50, 50]], "yawDeg": 0}
            grid = np.meshgrid(np.arange(-504.0, 505.0), np.arange(-504.0, 505.0))
            sl, _, hit = lint_art.shuangjin.lot_field(*grid, lot_closed)
            h16[sl][hit] = round(32768 + 128 * (100 - 2) / 100)
            city = {
                "Cover": [],
                "Lots": [lot_open, lot_closed],
                "Links": [{"id": "L1", "widthCm": 400, "headroomMinCm": 280}, {"id": "L2", "widthCm": 600, "headroomMinCm": 340}],
                "Connectives": [
                    {"id": "C1", "subfamily": "OverheadSpan", "linkId": "L1", "headroomClearCm": 280},
                    {"id": "C2", "subfamily": "Paifang", "linkId": "L2", "headroomClearCm": 340},
                ],
                "Spaces": [{"id": "S1", "clearBoxCm": [0, 0, 0, 300, 300, 350]}],
                "Doors": [{"doorId": "D1", "variant": "SingleHinged"}],
                "DoorsIndex": {"variants": {"SingleHinged": {"clearWidthCm": 180, "clearHeightCm": 260}}},
                "Berths": [{"id": "B1", "centerCm": [-49500, 0, 0]}],
            }

            _save_png(root, "Staging/Terrain/T_Shuangjin_H16.png", h16, compress_level=1)
            dry_arr = np.broadcast_to(np.zeros((1, 1, 4), dtype=np.uint8), (2048, 2048, 4))
            real_open = lint_art.Image.open
            open_h16_real = lambda fp: _MemImg(dry_arr) if Path(fp).name == "T_Shuangjin_Mask_InteriorDry.png" else real_open(fp)

            # Dry PASS (real PNG I/O on H16 + fast zero-copy InteriorDry)
            with (
                mock.patch.object(lint_art.shuangjin, "load_inputs", return_value=(cfg, {}, districts, city)),
                mock.patch.object(lint_art.shuangjin, "shelter_texture", return_value=dry_arr),
                mock.patch.object(lint_art.Image, "open", new=open_h16_real),
            ):
                self.assertEqual(lint_art.check_city_terrain(root, dry=True), [])

            # Error branch: real sRGB chunk rejected by read()
            _save_png(root, "Staging/Terrain/T_Shuangjin_H16.png", h16, srgb=True, compress_level=1)
            with mock.patch.object(lint_art.shuangjin, "load_inputs", return_value=(cfg, {}, districts, city)):
                with self.assertRaisesRegex(ValueError, "expected linear PNG"):
                    lint_art.check_city_terrain(root, dry=True)

            # In-memory PNG reader for fast full-grid matrix tests (avoids encoding 15x 1009/2048 PNGs)
            layer_maps: Dict[str, np.ndarray] = {}
            for idx, layer in enumerate(lint_art.shuangjin.LAYERS):
                m = np.zeros(shape, dtype=np.uint8)
                x0 = 0 if idx == 0 else (304 + idx * 50 - 25)
                x1 = 1009 if idx == 5 else (304 + (idx + 1) * 50 - 25)
                m[:, x0:x1] = 255
                layer_maps[f"T_Shuangjin_Mask_{layer}.png"] = m
            aux_arr = np.zeros(shape, dtype=np.uint8)
            aux_arr[0, 0] = 200
            wflow = np.zeros((1024, 1024, 3), dtype=np.uint8)
            wflow[0, 0, :] = 200
            contact = np.zeros((2048, 2048, 4), dtype=np.uint8)
            contact[0, 0, :] = 200
            u_b, v_b = (np.array([-49500, 0]) + 50400) * 2048 // 100800
            contact[v_b, u_b, 1] = 0
            contact[v_b, u_b, 3] = 255
            paving = np.zeros(shape, dtype=np.uint8)
            paving[0, 0] = 255
            expected_gen = {"H16": h16, "WaterFlowMap": wflow, "ContactMap": contact, "Mask_PavingExclude": paving}
            mem_ok = {
                "T_Shuangjin_H16.png": h16,
                "T_Shuangjin_Mask_InteriorDry.png": dry_arr,
                **layer_maps,
                "T_Shuangjin_Mask_Flow.png": aux_arr,
                "T_Shuangjin_Mask_Cavity.png": aux_arr,
                "T_Shuangjin_Mask_Puddle.png": aux_arr,
                "T_Shuangjin_WaterFlowMap.png": wflow,
                "T_Shuangjin_ContactMap.png": contact,
                "T_Shuangjin_Mask_PavingExclude.png": paving,
            }
            with (
                mock.patch.object(lint_art.shuangjin, "load_inputs", return_value=(cfg, {}, districts, city)),
                mock.patch.object(lint_art.shuangjin, "generate", return_value=expected_gen),
                mock.patch.object(lint_art.Image, "open", side_effect=lambda fp: _MemImg(mem_ok[Path(fp).name])),
            ):
                self.assertEqual(lint_art.check_city_terrain(root, dry=False), [])

            # Trigger dry=True & dry=False failure branches using fast in-memory arrays
            h16_bad = np.full(shape, 33000, dtype=np.uint16)
            h16_bad[10, 10] = 32700
            h16_bad[200, 200] = 32700
            bad_city = json.loads(json.dumps(city))
            bad_city["Connectives"][0]["headroomClearCm"] = 200
            bad_city["Spaces"][0]["clearBoxCm"] = [0, 0, 0, 150, 300, 300]
            bad_city["DoorsIndex"]["variants"]["SingleHinged"] = {"clearWidthCm": 120, "clearHeightCm": 200}
            mem_bad = {
                "T_Shuangjin_H16.png": h16_bad,
                "T_Shuangjin_Mask_InteriorDry.png": dry_arr,
                **{f"T_Shuangjin_Mask_{layer}.png": np.zeros(shape, dtype=np.uint8) for layer in lint_art.shuangjin.LAYERS},
                "T_Shuangjin_Mask_Flow.png": np.zeros(shape, dtype=np.uint8),
                "T_Shuangjin_Mask_Cavity.png": np.zeros(shape, dtype=np.uint8),
                "T_Shuangjin_Mask_Puddle.png": np.zeros(shape, dtype=np.uint8),
                "T_Shuangjin_WaterFlowMap.png": np.zeros((1024, 1024, 3), dtype=np.uint8),
                "T_Shuangjin_ContactMap.png": np.zeros((2048, 2048, 4), dtype=np.uint8),
                "T_Shuangjin_Mask_PavingExclude.png": np.full(shape, 128, dtype=np.uint8),
            }
            with (
                mock.patch.object(lint_art.shuangjin, "load_inputs", return_value=(cfg, {}, districts, bad_city)),
                mock.patch.object(lint_art.shuangjin, "shelter_texture", return_value=np.ones((2048, 2048, 4), dtype=np.uint8)),
                mock.patch.object(lint_art.Image, "open", side_effect=lambda fp: _MemImg(mem_bad[Path(fp).name])),
            ):
                e_dry = "\n".join(lint_art.check_city_terrain(root, dry=True))
            for needle in ("collar interrupted", "isolated water pocket", "dry obstruction", "InteriorDry:",
                           "not seated", "Unseated rotated", "insufficient street headroom", "clear box", "aperture"):
                self.assertIn(needle, e_dry)

            with (
                mock.patch.object(lint_art.shuangjin, "load_inputs", return_value=(cfg, {}, districts, city)),
                mock.patch.object(lint_art.shuangjin, "generate", return_value=expected_gen),
                mock.patch.object(lint_art.Image, "open", side_effect=lambda fp: _MemImg(mem_bad[Path(fp).name])),
            ):
                e_full = "\n".join(lint_art.check_city_terrain(root, dry=False))
            for needle in ("wrong district centre", "do not sum to 255", "Constant Shuangjin", "Degenerate Shuangjin",
                           "binary exclusion", "differs from SJ022", "constant distance", "missing contact or dry berth"):
                self.assertIn(needle, e_full)

    def test_door_pivot_and_building_clearance(self) -> None:
        settings = {"clearWidthCm": 200, "clearHeightCm": 260}
        self.assertTrue(lint_art.check_door_pivot(lint_art.FbxExtendedInfo(), "SingleHinged", settings))
        # Valid SingleHinged, DoubleHinged, SlidingLattice
        for var, x0, x1 in (("SingleHinged", 0.0, 2.0), ("DoubleHinged", 0.0, 1.0), ("SlidingLattice", -1.0, 1.0)):
            box = _box_verts_polys_m(x0, -0.05, 0.0, x1, 0.05, 2.6)
            ext = lint_art.FbxExtendedInfo(render_verts_m=box[0], collision_hulls={"UBX_D": box})
            self.assertEqual(lint_art.check_door_pivot(ext, var, settings), [])
        # Empty UBX (with valid render leaf so loop reaches UBX), bad width/pivot, off-center UBX
        good_r = _box_verts_polys_m(0.0, -0.05, 0.0, 2.0, 0.05, 2.6)
        self.assertEqual(
            lint_art.check_door_pivot(
                lint_art.FbxExtendedInfo(render_verts_m=good_r[0], collision_hulls={"UBX_D": ([], [])}),
                "SingleHinged", settings,
            ),
            ["Empty UBX leaf."],
        )
        bad_box = _box_verts_polys_m(0.1, 0.0, 0.0, 1.5, 0.2, 2.0)
        self.assertTrue(
            any("wrong hinge/rail" in e for e in lint_art.check_door_pivot(
                lint_art.FbxExtendedInfo(render_verts_m=bad_box[0], collision_hulls={"UBX_D": bad_box}), "SingleHinged", settings
            ))
        )
        off_ubx = _box_verts_polys_m(0.0, 0.0, 0.0, 2.0, 0.2, 2.0)
        self.assertTrue(
            any("not centred" in e for e in lint_art.check_door_pivot(
                lint_art.FbxExtendedInfo(render_verts_m=good_r[0], collision_hulls={"UBX_D": off_ubx}), "SingleHinged", settings
            ))
        )

        # check_building_clearance
        self.assertTrue(lint_art.check_building_clearance(lint_art.FbxExtendedInfo(), "SM_Kit_01"))
        self.assertTrue(
            lint_art.check_building_clearance(
                lint_art.FbxExtendedInfo(render_verts_m=[(0.0, 0.0, 0.0)], collision_hulls={"UBX_1": ([(0.0, 0.0, 0.0)], [])}),
                "SM_Kit_01",
            )
        )
        # Narrow stairs on Balcony (early return after stair check)
        s1 = _box_verts_polys_m(0.0, 0.0, 0.0, 0.3, 1.2, 0.2)
        s2 = _box_verts_polys_m(0.3, 0.0, 0.0, 0.6, 1.2, 0.4)
        balc = lint_art.FbxExtendedInfo(render_verts_m=s1[0], collision_hulls={"UBX_1": s1, "UBX_2": s2})
        self.assertEqual(lint_art.check_building_clearance(balc, "SM_Balcony_01"), ["Stair tread clear width below 2 m."])

        # CourtyardWall gateway: narrow vs wide
        p_left = _box_verts_polys_m(0.0, 0.0, 0.0, 2.0, 0.5, 3.0)
        p_right_narrow = _box_verts_polys_m(3.0, 0.0, 0.0, 5.0, 0.5, 3.0)
        p_right_wide = _box_verts_polys_m(4.0, 0.0, 0.0, 6.0, 0.5, 3.0)
        self.assertTrue(
            lint_art.check_building_clearance(
                lint_art.FbxExtendedInfo(render_verts_m=p_left[0], collision_hulls={"UBX_1": p_left, "UBX_2": p_right_narrow}),
                "SM_CourtyardWall_01",
            )
        )
        self.assertEqual(
            lint_art.check_building_clearance(
                lint_art.FbxExtendedInfo(render_verts_m=p_left[0], collision_hulls={"UBX_1": p_left, "UBX_2": p_right_wide}),
                "SM_CourtyardWall_01",
            ),
            [],
        )

        # Invalid room footprint (< 2m)
        tiny = _box_verts_polys_m(0.0, 0.0, 0.0, 1.0, 1.0, 1.0)
        self.assertTrue(
            any("Invalid room footprint" in e for e in lint_art.check_building_clearance(
                lint_art.FbxExtendedInfo(render_verts_m=tiny[0], collision_hulls={"UBX_1": tiny}), "SM_House_01"
            ))
        )

        # Full enclosed room with raised floor slab: pass, blocked doorway, low ceiling
        floor = _box_verts_polys_m(-3.0, -3.0, 0.0, 3.0, 3.0, 0.2)
        w_n = _box_verts_polys_m(-3.0, 2.8, 0.2, 3.0, 3.0, 4.0)
        w_w = _box_verts_polys_m(-3.0, -3.0, 0.2, -2.8, 3.0, 4.0)
        w_e = _box_verts_polys_m(2.8, -3.0, 0.2, 3.0, 3.0, 4.0)
        w_s_l = _box_verts_polys_m(-3.0, -3.0, 0.2, -1.2, -2.8, 4.0)
        w_s_r = _box_verts_polys_m(1.2, -3.0, 0.2, 3.0, -2.8, 4.0)
        roof_hi = _box_verts_polys_m(-3.0, -3.0, 3.6, 3.0, 3.0, 4.0)
        roof_lo = _box_verts_polys_m(-3.0, -3.0, 3.0, 3.0, 3.0, 3.3)
        w_s_shut = _box_verts_polys_m(-3.0, -3.0, 0.2, 3.0, -2.8, 4.0)
        base_hulls = {"F": floor, "N": w_n, "W": w_w, "E": w_e, "SL": w_s_l, "SR": w_s_r, "R": roof_hi}
        self.assertEqual(
            lint_art.check_building_clearance(lint_art.FbxExtendedInfo(render_verts_m=floor[0], collision_hulls=base_hulls), "SM_House"),
            [],
        )
        self.assertIn(
            "No connected 2 m corridor with 3.2 m ceiling.",
            lint_art.check_building_clearance(
                lint_art.FbxExtendedInfo(render_verts_m=floor[0], collision_hulls={**base_hulls, "R": roof_lo}), "SM_House"
            ),
        )
        self.assertIn(
            "No 1.6 x 2.45 m doorway route to interior.",
            lint_art.check_building_clearance(
                lint_art.FbxExtendedInfo(render_verts_m=floor[0], collision_hulls={**base_hulls, "SL": w_s_shut}), "SM_House"
            ),
        )

    def test_catalog_mesh_water_join_connective_apertures_and_connections(self) -> None:
        box = _box_verts_polys_m(-1.0, -1.0, 0.0, 1.0, 1.0, 2.0, triangulate=True)
        row = {
            "artId": "ART-022", "variant": "SM_Test", "spanCm": [200, 200, 200],
            "boundsCm": [-100, -100, 0, 100, 100, 200], "pivot": "bottom",
            "slots": ["StoneWrap"], "sockets": {"A": [0.0, 0.0, 0.0]}, "collision": "UBX",
        }
        rule = ModelRule(max_span_xyz_m=(3.0, 3.0, 3.0))
        ok_ext = lint_art.FbxExtendedInfo(
            render_verts_m=box[0], render_polys=box[1], material_names=["StoneWrap"],
            sockets_cm={"SOCKET_SM_Test_A": (0.0, 0.0, 0.0)},
            collision_hulls={"UBX_SM_Test_01": _box_verts_polys_m(-1, -1, 0, 1, 1, 2)},
        )
        self.assertEqual(lint_art.check_catalog_mesh(ok_ext, row, rule), [])
        self.assertTrue(lint_art.check_catalog_mesh(lint_art.FbxExtendedInfo(), row, rule))
        bad_row = {**row, "artId": "ART-021", "spanCm": [100, 100, 100]}
        bad_ext = lint_art.FbxExtendedInfo(
            render_verts_m=box[0], transformed_nodes=["Lcl Translation"], material_names=["Wrong"],
            sockets_cm={}, collision_hulls={"UBX_1": ([(0.0, 0.0, 0.0)] * 5, [])},
        )
        errs_cat = "\n".join(lint_art.check_catalog_mesh(bad_ext, bad_row, ModelRule(max_span_xyz_m=(1.0, 1.0, 1.0))))
        for needle in ("Span ceiling", "Catalog span", "pivot/bounds", "Water not at datum", "ordered slots", "catalog socket", "not an oriented box"):
            self.assertIn(needle, errs_cat)

        # check_water_join
        self.assertEqual(lint_art.check_water_join(Path("."), []), [])
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            h16 = np.full((1009, 1009), 33000, dtype=np.uint16)
            h16[504:506, 504 - 140] = 32700  # wet y = {-1, 0, 1}
            _save_png(root, "Staging/Terrain/T_Shuangjin_H16.png", h16, compress_level=0)
            s1_v = [(-145.0, -2.0, 0.0), (-140.0, -2.0, 0.0), (-140.0, 2.0, 0.0), (-145.0, 2.0, 0.0)]
            s2_v = [(-140.0, -2.0, 0.0), (-135.0, -2.0, 0.0), (-135.0, 2.0, 0.0), (-140.0, 2.0, 0.0)]
            tris = [(0, 1, 2), (0, 2, 3)]
            d1 = _make_model_deliv("Staging/Meshes/Shuangjin/Water/SM_W1.fbx", art_id="ART-021")
            d2 = _make_model_deliv("Staging/Meshes/Shuangjin/Water/SM_W2.fbx", art_id="ART-021")
            _write(root, d1.rel_path, _make_fbx(verts_m=s1_v, polys=tris, uv0=[(0.1, 0.1)] * 6, normals=[(0.0, 0.0, 1.0)] * 6))
            _write(root, d2.rel_path, _make_fbx(verts_m=s2_v, polys=tris, uv0=[(0.1, 0.1)] * 6, normals=[(0.0, 0.0, 1.0)] * 6))
            self.assertEqual(lint_art.check_water_join(root, [d1, d2]), [])

            # Unmatched / inverted / open seam / non-tri
            s2_bad = [(-140.0, 0.5, 0.1), (-135.0, 0.5, 0.1), (-135.0, 2.0, 0.1)]
            _write(root, d2.rel_path, _make_fbx(verts_m=s2_bad, polys=[(0, 2, 1)], uv0=[(0.1, 0.1)] * 3, normals=[(0.0, 0.0, 1.0)] * 3))
            wj_errs = "\n".join(lint_art.check_water_join(root, [d1, d2]))
            self.assertIn("invalid water winding or datum", wj_errs)
            self.assertIn("open seam", wj_errs)
            self.assertIn("Unmatched water boundary", wj_errs)
            _write(root, d2.rel_path, _make_fbx(verts_m=s2_v, polys=[(0, 1, 2, 3)], uv0=[(0.1, 0.1)] * 4, normals=[(0.0, 0.0, 1.0)] * 4))
            self.assertTrue(any("missing triangular sheet" in e for e in lint_art.check_water_join(root, [d1, d2])))

        # check_connective & passage_blocked
        layout = {
            "Connectives": [{"id": "C1", "design": "SM_Arch", "linkId": "L1", "headroomClearCm": 300}],
            "Links": [{"id": "L1", "widthCm": 400, "headroomMinCm": 280, "design": "SM_Bridge", "pointsCm": [[0, 0, 0], [1000, 0, 0]]}],
            "Lots": [
                {"id": "B1", "design": "SM_House", "kind": "Modular", "apertureKind": "OpenStorefront",
                 "centerCm": [0, 0, 0], "yawDeg": 0, "footprintCm": [[-200, -200], [200, 200]]},
                {"id": "B2", "design": "SM_Other", "kind": "Modular", "apertureKind": "Door",
                 "centerCm": [0, 0, 0], "yawDeg": 0, "footprintCm": [[-200, -200], [200, 200]]},
            ],
            "Doors": [
                {"doorId": "B1_Door_01", "buildingId": "B1", "locationCm": [0, -200, 0]},
                {"doorId": "B1_Door_02", "buildingId": "B1", "locationCm": [0, 0, 0]},
                {"doorId": "B2_Door_01", "buildingId": "B2", "locationCm": [0, 0, 0]},
            ],
            "DistrictById": {"B1": 1, "B2": 2},
        }
        self.assertEqual(lint_art.check_connective(lint_art.FbxExtendedInfo(), {"category": "Curb"}, layout), [])
        clear_conn = lint_art.FbxExtendedInfo(render_verts_m=[(0.0, 0.0, 3.5)], collision_hulls={})
        self.assertEqual(lint_art.check_connective(clear_conn, {"category": "Paifang", "id": "SM_Arch", "headroomClearCm": 320}, layout), [])
        blk_conn = lint_art.FbxExtendedInfo(
            render_verts_m=[(0.0, 0.0, 1.5)],
            collision_hulls={"UBX": _box_verts_polys_m(-0.5, -0.5, 0.5, 0.5, 0.5, 2.0)},
        )
        self.assertTrue(any("Blocked ART-033" in e for e in lint_art.check_connective(blk_conn, {"category": "Paifang", "id": "SM_Arch", "headroomClearCm": 320}, layout)))
        intr_conn = lint_art.FbxExtendedInfo(render_verts_m=[(0.0, 0.0, 1.5)], collision_hulls={})
        self.assertTrue(any("Render intrusion" in e for e in lint_art.check_connective(intr_conn, {"category": "Paifang", "id": "SM_Arch", "headroomClearCm": 320}, layout)))

        # check_apertures (_Ext and _Int)
        plinth_v = [(0.0, 0.0, -0.30), (1.0, 0.0, -0.30), (0.0, 1.0, 0.05)]
        ext_ok = lint_art.FbxExtendedInfo(
            render_verts_m=plinth_v, render_polys=[(0, 1, 2)],
            material_names=["StoneWrap"], poly_material_indices=[0],
            sockets_cm={"SOCKET_SM_House_Ext_Door_01": (0.0, -200.0, 0.0)},
        )
        self.assertEqual(lint_art.check_apertures(ext_ok, "SM_House_Ext", layout), [])
        ext_bad = lint_art.FbxExtendedInfo(
            render_verts_m=[(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.1)],
            render_polys=[(0, 1, 2)], material_names=["StoneWrap"], poly_material_indices=[0],
            sockets_cm={"SOCKET_SM_House_Ext_Door_01": (0.0, -200.0, 0.0)},
            collision_hulls={"UBX": _box_verts_polys_m(-1.0, -2.5, 0.0, 1.0, -1.5, 2.0)},
        )
        ap_errs = "\n".join(lint_art.check_apertures(ext_bad, "SM_House_Ext", layout))
        self.assertIn("Missing 24 cm", ap_errs)
        self.assertIn("blocked 240x280", ap_errs)
        self.assertIn("collision across 160x250", ap_errs)
        int_bad = lint_art.FbxExtendedInfo(sockets_cm={})
        self.assertTrue(any("sill/socket mismatch" in e for e in lint_art.check_apertures(int_bad, "SM_House_Int", layout)))

        # touches_surface, connection_errors, check_port_connections
        tri = np.array([[[0.0, 0.0, 0.0], [100.0, 0.0, 0.0], [0.0, 100.0, 0.0]]])
        self.assertFalse(lint_art.touches_surface(tri, (500.0, 500.0, 0.0), 1.0))
        self.assertTrue(lint_art.touches_surface(tri, (50.0, 0.0, 0.5), 1.0))  # edge proximity
        self.assertTrue(lint_art.touches_surface(tri, (20.0, 20.0, 0.5), 1.0))  # interior face
        self.assertFalse(lint_art.touches_surface(tri, (80.0, 80.0, 0.5), 1.0))  # outside triangle inside bbox

        self.assertTrue(lint_art.connection_errors(lint_art.FbxExtendedInfo(), "S", {}, 1.0))
        self.assertTrue(
            any("missing collision faces" in e for e in lint_art.connection_errors(
                lint_art.FbxExtendedInfo(render_verts_m=plinth_v, render_polys=[(0, 1, 2)], collision_hulls={"U": (plinth_v, [])}),
                "S", {}, 1.0,
            ))
        )
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            deck_v = [(0.0, -3.0, 0.0), (12.0, -3.0, 0.0), (12.0, 3.0, 0.0), (0.0, 3.0, 0.0)]
            deck_p = [(0, 1, 2), (0, 2, 3)]
            hull = _box_verts_polys_m(-1.0, -3.0, -0.5, 12.0, 3.0, 0.0)
            st_d = _make_model_deliv("Staging/Meshes/Shuangjin/Streets/SM_Street_D1_Main.fbx", art_id="ART-020")
            br_d = _make_model_deliv("Staging/Meshes/Shuangjin/Waterfront/SM_Bridge.fbx", art_id="ART-023")
            shed_d = _make_model_deliv("Staging/Meshes/Shuangjin/Waterfront/SM_BoatShed_01.fbx", art_id="ART-023")
            _write(root, st_d.rel_path, _make_fbx(
                verts_m=deck_v, polys=deck_p, uv0=[(0.1, 0.1)] * 6, normals=[(0.0, 0.0, 1.0)] * 6,
                hulls={"UBX_1": hull}, sockets={"SOCKET_SM_Street_D1_Main_Sill_B1": (0.0, -200.0, 0.0)},
            ))
            _write(root, br_d.rel_path, _make_fbx(
                verts_m=deck_v, polys=deck_p, uv0=[(0.1, 0.1)] * 6, normals=[(0.0, 0.0, 1.0)] * 6,
                hulls={"UBX_1": hull}, sockets={"SOCKET_SM_Bridge_Approach": (0.0, 0.0, 0.0), "SOCKET_SM_Bridge_Exit": (1000.0, 0.0, 0.0)},
            ))
            self.assertEqual(lint_art.check_port_connections(root, [st_d, br_d, shed_d], layout), [])
            # Displaced socket + no contact
            self.assertEqual(
                len(lint_art.connection_errors(
                    lint_art.FbxExtendedInfo(render_verts_m=deck_v, render_polys=deck_p, collision_hulls={"UBX": hull}),
                    "SM_X", {"Far": (9999.0, 9999.0, 9999.0)}, 1.0,
                )),
                3,
            )

    def test_protected_arrangements_neighbors_compositions_and_inventory(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            arr = np.zeros((16, 16), dtype=np.uint8)
            _save_png(root, "Staging/Terrain/T_Shuangjin_H16.png", arr, mode="L")
            t_items = [
                _make_tex_deliv("Staging/Terrain/T_Shuangjin_ContactMap.png"),
                _make_tex_deliv("Staging/Terrain/T_Shuangjin_Mask_PavingExclude.png"),
                _make_tex_deliv("Staging/Terrain/T_Shuangjin_H16.png"),
            ]
            with (
                mock.patch.object(lint_art, "_git_lines", return_value=["Staging/Terrain/T_HomeValley_H16.png"]),
                mock.patch.object(lint_art.shuangjin, "baseline_map", return_value=np.ones((16, 16), dtype=np.uint8)),
                mock.patch.object(lint_art.shuangjin, "outside", return_value=np.ones((16, 16), dtype=bool)),
            ):
                p_errs = lint_art.check_protected(root, t_items)
            self.assertEqual(len(p_errs), 2)

        # arrangement_signature errors + canonicalization
        cat = {
            "V1": {"category": "Table", "counted": True, "artId": "ART-025"},
            "V2": {"category": "Cup", "counted": True, "artId": "ART-025"},
            "V3": {"category": "Lamp", "counted": True, "artId": "ART-025"},
        }
        with self.assertRaises(ValueError):
            lint_art.arrangement_signature([], cat)
        with self.assertRaises(ValueError):
            lint_art.arrangement_signature([{"id": "Ground", "variant": "V1", "supportId": "Ground", "offsetCm": [0, 0, 0]}], cat)
        with self.assertRaises(ValueError):
            lint_art.arrangement_signature([
                {"id": "a", "variant": "V1", "supportId": "b", "offsetCm": [0, 0, 0]},
                {"id": "b", "variant": "V2", "supportId": "a", "offsetCm": [1, 0, 0]},
            ], cat)
        with self.assertRaises(ValueError):
            lint_art.arrangement_signature([{"id": "a", "variant": "V1", "supportId": "Ground", "locationCm": [float("nan"), 0, 0]}], cat)
        sig = lint_art.arrangement_signature([
            {"id": "a", "variant": "V1", "supportId": "Ground", "offsetCm": [0, 0, 0], "layer": "Primary"},
            {"id": "b", "variant": "V2", "supportId": "a", "locationCm": [10, 0, 50], "layer": "Functional"},
        ], cat)
        self.assertEqual(len(sig), 2)

        # neighbor_pairs & street_neighbors
        lots = [
            {"id": "L1", "design": "K1", "kind": "Modular", "courtId": "C1", "streetLinkId": "S1",
             "centerCm": [0, 0, 0], "yawDeg": 0, "footprintCm": [[-100, -100], [100, 100]]},
            {"id": "L2", "design": "K1", "kind": "Modular", "courtId": "C1", "streetLinkId": "S1",
             "centerCm": [300, 0, 0], "yawDeg": 5, "footprintCm": [[-100, -100], [100, 100]]},
            {"id": "L3", "design": "K2", "kind": "Modular", "streetLinkId": "S1",
             "centerCm": [600, 500, 0], "yawDeg": 180, "footprintCm": [[-100, -100], [100, 100]]},
        ]
        links = [
            {"id": "S1", "pointsCm": [[0, 0, 0], [800, 0, 0]]},
            {"id": "S_EMPTY", "pointsCm": [[0, 0, 0], [100, 0, 0]]},
        ]
        self.assertIn(("L1", "L2"), lint_art.neighbor_pairs(lots))
        self.assertEqual(list(lint_art.street_neighbors(lots, links)), [("L1", "L2")])

        # check_assignments, check_compositions, check_closed_inventory, check_city_inventory
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            folder = root / "Staging/City"
            layout = {
                "Lots": lots[:2],
                "Links": links,
                "Spaces": [
                    {"id": "SP1", "buildingId": "L1", "floor": 0, "purpose": "Tea", "layout": "A"},
                    {"id": "SP2", "buildingId": "L2", "floor": 0, "purpose": "Tea", "layout": "B"},
                ],
                "Scenes": [{"id": "SC1", "lotId": "CONN_1", "linkId": "S1"}],
                "Connectives": [{"id": "CONN_1", "linkId": "S1"}],
                "DistrictById": {"SC1": 1},
            }
            def _prow(pid: str, sid: str, var: str, layer: str, sup: str, pos: List[int]) -> Dict[str, Any]:
                return {
                    "id": pid, "ownerId": "L1", "spaceId": sid, "variant": var, "layer": layer,
                    "locationCm": pos, "offsetCm": pos, "yawDeg": 0, "supportId": sup,
                    "shelteredInterior": True, "materialClass": "Wood", "motionIds": [], "sourceId": "S", "connectorIds": [],
                }
            rows_d1 = [
                _prow("P1", "SP1", "V1", "Primary", "Ground", [0, 0, 0]),
                _prow("P2", "SP1", "V2", "Functional", "P1", [10, 0, 0]),
                _prow("P3", "SP1", "V3", "Incidental", "Ground", [20, 0, 0]),
                _prow("P4", "SP2", "V1", "Primary", "Ground", [0, 0, 0]),
                _prow("P5", "SP2", "V2", "Functional", "P4", [10, 0, 0]),
                _prow("P6", "SP2", "V3", "Incidental", "Ground", [20, 0, 0]),
            ]
            # Duplicate neighboring arrangement detected
            with mock.patch.object(lint_art.sj, "read_table", side_effect=[rows_d1, [], [], [], [], []]):
                a_errs = lint_art.check_assignments(folder, cat, layout)
            self.assertTrue(any("duplicate neighboring room arrangement" in e for e in a_errs))

            # Unplaced design & incomplete dressing
            with mock.patch.object(lint_art.sj, "read_table", side_effect=[rows_d1[:2], [], [], [], [], []]):
                a_errs2 = lint_art.check_assignments(folder, cat, layout)
            self.assertTrue(any("unplaced designs" in e for e in a_errs2))
            self.assertTrue(any("incomplete dressing" in e for e in a_errs2))

            # Duplicate ID / unknown variant & cyclic support errors
            with mock.patch.object(lint_art.sj, "read_table", side_effect=[[rows_d1[0], rows_d1[0]], [], [], [], [], []]):
                with self.assertRaisesRegex(ValueError, "duplicate placement"):
                    lint_art.check_assignments(folder, cat, layout)
            cyc = [_prow("C1", "SP1", "V1", "Primary", "C2", [0, 0, 0]), _prow("C2", "SP1", "V2", "Functional", "C1", [1, 0, 0])]
            with mock.patch.object(lint_art.sj, "read_table", side_effect=[cyc, [], [], [], [], []]):
                with self.assertRaisesRegex(ValueError, "cyclic or missing support"):
                    lint_art.check_assignments(folder, cat, layout)

            # check_compositions (Kits, Interiors, Props, full=True)
            presets = [
                {"id": "R1", "purpose": "Tea", "layout": "A", "items": [
                    {"id": "i1", "variant": "V1", "supportId": "Ground", "offsetCm": [0, 0, 0], "layer": "Primary"},
                    {"id": "i2", "variant": "V2", "supportId": "i1", "offsetCm": [10, 0, 0], "layer": "Functional"},
                ]},
                {"id": "R2", "purpose": "Tea", "layout": "B", "items": [
                    {"id": "j1", "variant": "V1", "supportId": "Ground", "offsetCm": [0, 0, 0], "layer": "Primary"},
                    {"id": "j2", "variant": "V2", "supportId": "j1", "offsetCm": [10, 0, 0], "layer": "Functional"},
                ]},
            ]
            scenes = [
                {"id": "SC1", "lotId": "CONN_1", "linkId": "S1", "items": [
                    {"id": "s1", "variant": "V1", "supportId": "Ground", "offsetCm": [0, 0, 0], "layer": "Primary"},
                    {"id": "s2", "variant": "V2", "supportId": "s1", "offsetCm": [10, 0, 0], "layer": "Functional"},
                ]},
                {"id": "SC1", "lotId": "CONN_1", "linkId": "S1", "items": [
                    {"id": "t1", "variant": "V1", "supportId": "Ground", "offsetCm": [0, 0, 0], "layer": "Primary"},
                    {"id": "t2", "variant": "V2", "supportId": "t1", "offsetCm": [10, 0, 0], "layer": "Functional"},
                ]},
            ]
            models = [
                _make_model_deliv("Staging/Meshes/Shuangjin/Kits/V1.fbx"),
                _make_model_deliv("Staging/Meshes/Shuangjin/Interiors/V2.fbx"),
                _make_model_deliv("Staging/Meshes/Shuangjin/Props/V3.fbx"),
            ]
            with (
                mock.patch.object(lint_art.sj, "load_layout", return_value=layout),
                mock.patch.object(lint_art.sj, "read_table", side_effect=[presets, scenes, rows_d1, [], [], [], [], []]),
            ):
                c_errs = "\n".join(lint_art.check_compositions(root, cat, models, full=True))
            for needle in ("same neighboring shell", "64 modular room", "missing dressing layer", "cloned layout",
                           "Missing or extra outdoor scenes", "detached from its approach", "cloned scene"):
                self.assertIn(needle, c_errs)

            # check_closed_inventory
            font_d = ArtDeliverable("ART-019", "font", "Staging/UI/Fonts/Song", "Song", 1, font_rule=FontRule())
            tex_d = _make_tex_deliv("Staging/Textures/Shuangjin/T_A_D.png")
            _write(root, "Staging/City/Rooms.json", "{}")
            _write(root, "Staging/Textures/Shuangjin/T_Extra.png", b"x")
            _write(root, "Content/Environment/Shuangjin/M_Skip.uasset", b"x")
            _write(root, "Content/Environment/Shuangjin/SM_Extra.uasset", b"x")
            with mock.patch.object(lint_art, "_git_lines", return_value=["Staging/Terrain/T_HomeValley_H16.png"]):
                ci_errs = "\n".join(lint_art.check_closed_inventory(root, [font_d, tex_d], [font_d, tex_d], set(), True))
            self.assertIn("missing font family", ci_errs)
            self.assertIn("missing or linked deliverable", ci_errs)
            self.assertIn("T_Extra.png: unexpected staging file", ci_errs)
            self.assertIn("SM_Extra.uasset: unexpected imported asset", ci_errs)

            # check_city_inventory (missing, non-counted skip, clone, near-match, composition error catch)
            v_a, t_a = _box_verts_polys_m(0, 0, 0, 2, 3, 5, triangulate=True)
            uv_a = [(0.1 + 0.02 * i, 0.1 + 0.01 * i) for i in range(len(t_a) * 3)]
            n_a = [(0.0, 0.0, 1.0)] * (len(t_a) * 3)
            _write(root, models[0].rel_path, _make_fbx(verts_m=v_a, polys=t_a, uv0=uv_a, normals=n_a))
            _write(root, models[1].rel_path, _make_fbx(verts_m=v_a, polys=t_a, uv0=uv_a, normals=n_a))
            m_skip = _make_model_deliv("Staging/Meshes/Shuangjin/Props/VSkip.fbx")
            _write(root, m_skip.rel_path, _make_fbx(verts_m=v_a, polys=t_a, uv0=uv_a, normals=n_a))
            inv_cat = {
                "V1": {"category": "Prop", "counted": True, "artId": "ART-025"},
                "V2": {"category": "Prop", "counted": True, "artId": "ART-025"},
                "V3": {"category": "Prop", "counted": True, "artId": "ART-025"},
                "VSkip": {"category": "Prop", "counted": False, "artId": "ART-025"},
            }
            with mock.patch.object(lint_art, "check_compositions", side_effect=ValueError("bad comp")):
                inv_errs = "\n".join(lint_art.check_city_inventory(root, inv_cat, [models[0], models[1], models[2], m_skip], False))
            self.assertIn("missing staged design", inv_errs)
            self.assertIn("geometry clone (same UV motif: True)", inv_errs)
            self.assertIn("near-match", inv_errs)
            self.assertIn("Invalid SJ022 arrangements: bad comp", inv_errs)


# ---------------------------------------------------------------------------
# 6. Full run_lint (LINT-ART-01..12) and CLI main()
# ---------------------------------------------------------------------------

class TestRunLintAndCli(unittest.TestCase):
    def _build_standard_repo(self, root: Path) -> Path:
        """Create a minimal passing non-city staged repo for LINT-ART-01..09."""
        readme = "\n".join(f"- ART-{i:03d}: original asset (zero watermark)" for i in range(1, 20))
        _write(root, "ArtSource/ART_README.md", readme)
        # 2 valid static fonts with ASCII + REQUIRED_EXTRA_GLYPHS + licenses
        sfnt = _build_sfnt([(0x0020, 0x007E), (0x00B7, 0x00B7), (0x00D7, 0x00D7), (0x2014, 0x2014)])
        for name in ("SongRegular", "SongBold"):
            _write(root, f"Staging/UI/Fonts/Song/{name}.ttf", sfnt)
            _write(root, f"Staging/UI/Fonts/Song/{name}-LICENSE.txt", "SIL OPEN FONT LICENSE Version 1.1\n")
        # Textures (periodic alpha wave so LR/TB alpha edge RMSE == 0 while span >= 16 & std >= 5)
        tile = _periodic_tile_rgb(64, seed=3)
        alpha_wave = np.rint(128.0 + 100.0 * np.sin(np.linspace(0.0, 2.0 * np.pi, 64))).astype(np.uint8)
        rgba_h = np.dstack((tile, np.tile(alpha_wave, (64, 1))))
        _save_png(root, "Staging/Textures/Ground/T_Ground_Grass_D.png", rgba_h)
        norm = np.zeros((64, 64, 3), dtype=np.uint8)
        norm[..., 0] = 128
        norm[..., 1] = 128
        norm[..., 2] = 255
        _save_png(root, "Staging/Textures/Ground/T_Ground_Grass_N.png", norm)
        orm = np.zeros((64, 64, 3), dtype=np.uint8)
        orm[..., 0] = 200
        orm[..., 1] = 180
        _save_png(root, "Staging/Textures/Ground/T_Ground_Grass_ORM.png", orm)
        lam_orm = orm.copy()
        lam_orm[..., 2] = 150
        _save_png(root, "Staging/Textures/Foliage/T_Leaf_Pine_ORM.png", lam_orm)
        _save_png(root, "Staging/Textures/Weather/T_Weather_Rain_ORM.png", lam_orm)
        # Foliage atlases for LINT-ART-04
        bot = _botanical_rgba(128)
        for fname in ("T_Leaf_Pine_D.png", "T_Leaf_Bamboo_D.png", "T_Leaf_Deciduous_D.png", "T_Leaf_Willow_D.png"):
            _save_png(root, f"Staging/Textures/Foliage/{fname}", bot)
        # Botanical 2-slot tree FBX passing LINT-ART-05, 06, 07, 09
        verts = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 5.0), (0.0, 0.0, 4.0), (0.5, 0.0, 5.0), (0.0, 0.5, 5.0)]
        polys = [(0, 1, 2), (3, 4, 5)]
        uv0 = [(0.0, 0.0), (0.25, 0.0), (0.0, 1.25), (0.1, 0.1), (0.8, 0.1), (0.1, 0.8)]
        uv1 = _make_wind_uv1(verts, [0, 1, 2, 3, 4, 5])
        ww = [
            (0.0, 0.0, 0.0, 1.0), (0.3, 0.0, 0.0, 1.0), (0.6, 0.0, 0.0, 1.0),
            (0.6, 0.0, 1.0, 1.0), (0.9, 0.0, 1.0, 1.0), (1.0, 0.0, 1.0, 1.0),
        ]
        _write(
            root,
            "Staging/Meshes/Foliage/SM_Tree_Pine_01.fbx",
            _make_fbx(
                verts_m=verts, polys=polys, uv0=uv0, uv1=uv1, normals=[(0.0, 0.0, 1.0)] * 6,
                materials=("M_Bark", "M_Foliage_Leaf"), poly_mats=[0, 1], wind_weights=ww,
            ),
        )
        return _write(root, "docs/specs/v0.1.4-technical-spec.md", "# Spec\n")

    def test_run_lint_standard_pass_skip_and_fail_branches(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            spec = self._build_standard_repo(root)
            delivs = [
                ArtDeliverable("ART-019", "font", "Staging/UI/Fonts/Song", "Song", 1, font_rule=FontRule()),
                _make_tex_deliv("Staging/Textures/Ground/T_Ground_Grass_D.png", channels="RGBA", seamless_4way=True),
                _make_tex_deliv("Staging/Textures/Ground/T_Ground_Grass_N.png"),
                _make_tex_deliv("Staging/Textures/Ground/T_Ground_Grass_ORM.png"),
                _make_tex_deliv("Staging/Textures/Foliage/T_Leaf_Pine_ORM.png"),
                _make_tex_deliv("Staging/Textures/Weather/T_Weather_Rain_ORM.png"),
                _make_model_deliv(
                    "Staging/Meshes/Foliage/SM_Tree_Pine_01.fbx",
                    art_id="ART-003", max_materials=2, max_triangles=100, height_m=5.0, max_radius_m=3.0,
                ),
            ]
            # PASS pass across LINT-ART-01..09 (with scoped paths to skip terrain in 05/10)
            with mock.patch.object(lint_art, "load_effective_contract", return_value=(delivs, "", None)):
                res = lint_art.run_lint(
                    root, spec,
                    paths=["Staging/UI/Fonts/Song", "Staging/Textures", "Staging/Meshes"],
                    require_imported=False,
                )
            by_id = {r.check_id: r for r in res}
            for cid in ("LINT-ART-01", "LINT-ART-02", "LINT-ART-03", "LINT-ART-04", "LINT-ART-05", "LINT-ART-06", "LINT-ART-07", "LINT-ART-09"):
                self.assertEqual(by_id[cid].status, "PASS", f"{cid}: {by_id[cid].errors}")
            self.assertEqual(by_id["LINT-ART-08"].status, "SKIP")
            self.assertEqual(by_id["LINT-ART-10"].status, "SKIP")

            # SKIP branches when scoped to fonts only
            with mock.patch.object(lint_art, "load_effective_contract", return_value=(delivs, "", None)):
                res_sk = lint_art.run_lint(root, spec, paths=["Staging/UI/Fonts/Song"])
            for cid in ("LINT-ART-02", "LINT-ART-03", "LINT-ART-04", "LINT-ART-05", "LINT-ART-06", "LINT-ART-07", "LINT-ART-09", "LINT-ART-10"):
                self.assertEqual({r.check_id: r for r in res_sk}[cid].status, "SKIP")

            # LINT-ART-08 require_imported PASS & FAIL
            with mock.patch.object(lint_art, "load_effective_contract", return_value=(delivs, "", None)):
                res_imp_fail = lint_art.run_lint(root, spec, filter_expr="LINT-ART-08", require_imported=True)
            self.assertEqual(res_imp_fail[0].status, "FAIL")
            for name in ("SongRegular", "SongBold"):
                _write(root, f"Content/UI/Fonts/{name}.uasset", b"\xc1\x83\x2a\x9e0000")
            for d in delivs:
                if d.kind != "font":
                    _write(root, lint_art.ue_asset_path_for(d), b"\xc1\x83\x2a\x9e0000")
            with mock.patch.object(lint_art, "load_effective_contract", return_value=(delivs, "", None)):
                res_imp_ok = lint_art.run_lint(root, spec, filter_expr="LINT-ART-08", require_imported=True)
            self.assertEqual(res_imp_ok[0].status, "PASS", res_imp_ok[0].errors)

    def test_run_lint_standard_error_paths(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            spec = _write(root, "docs/specs/v0.1.4-technical-spec.md", "# Spec\n")
            # Missing ART_README, missing font dir, bad fonts (invalid, variable, missing ASCII/extra, no license)
            _write(root, "Staging/UI/Fonts/Bad/a.ttf", b"broken")
            _write(root, "Staging/UI/Fonts/Bad/b.ttf", _build_sfnt([(0x0041, 0x0045)], variable=True))
            _write(root, "Staging/UI/Fonts/Bad/c.ttf", _build_sfnt([(0x0020, 0x007E)]))
            # Retired legacy texture
            _save_png(root, "Staging/Textures/Foliage/T_Bamboo_CulmLeaf_D.png", np.zeros((4, 4, 3), dtype=np.uint8))
            # Bad textures: missing, no T_, invalid PNG, non-POT, dim/bit/channel mismatch, LatticeScreen flat alpha, bad ORM, bad PBR
            _write(root, "Staging/Textures/BadName_Icon.png", b"not-png")
            _save_png(root, "Staging/Textures/T_NonPot_D.png", np.full((30, 30, 3), 120, dtype=np.uint8))
            _save_png(root, "Staging/Textures/Shuangjin/T_Arch_LatticeScreen_D.png", np.full((16, 16, 4), 120, dtype=np.uint8))
            _save_png(root, "Staging/Textures/T_BadPbr_N.png", np.zeros((8, 8), dtype=np.uint8), mode="L")
            _save_png(root, "Staging/Textures/T_Zero_ORM.png", np.zeros((8, 8, 4), dtype=np.uint8))
            _save_png(root, "Staging/Textures/Foliage/T_Leaf_Pine_ORM.png", np.full((8, 8, 3), [100, 100, 0], dtype=np.uint8))
            _save_png(root, "Staging/Textures/T_MetalBad_ORM.png", np.full((8, 8, 3), [100, 100, 200], dtype=np.uint8))
            _save_png(root, "Staging/Textures/Ground/T_Ground_Flat_D.png", np.full((16, 16, 4), 120, dtype=np.uint8))
            # Bad FBXs: missing, invalid, wrong axes/scale/meshcount/mats/nontri/normals/uv/rig/submerged/horizon/pivot/bounds/wind
            _write(root, "Staging/Meshes/SM_Invalid.fbx", b"nope")
            cam_obj = [("NodeAttribute", [("L", 900), ("S", "Cam\x00\x01NodeAttribute"), ("S", "Camera")], [])]
            extra_mesh = [(
                "Geometry", [("L", 901), ("S", "Mesh2\x00\x01Geometry"), ("S", "Mesh")],
                [("Vertices", [("d", [0, 0, 0, 100, 0, 0, 0, 100, 0])], []), ("PolygonVertexIndex", [("i", [0, 1, ~2])], [])],
            )]
            _write(
                root,
                "Staging/Meshes/Foliage/SM_Tree_Bad_01.fbx",
                _make_fbx(
                    verts_m=[(0.0, 0.0, -0.2), (10.0, 0.0, 0.0), (0.0, 10.0, 10.0), (1.0, 1.0, 1.0)],
                    polys=[(0, 1, 2, 3)], uv0=None, normals=None,
                    materials=("M1",), front_axis=1, up_axis=1, unit_scale=2.0,
                    extra_objects=cam_obj + extra_mesh,
                ),
            )
            _write(
                root,
                "Staging/Meshes/Rocks/SM_Rock_Submerged_01.fbx",
                _make_fbx(
                    verts_m=[(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 1.0)],
                    polys=[(0, 1, 2)], uv0=[(0.5, 0.5)] * 3, normals=[(0.0, 0.0, 1.0)] * 3,
                    materials=("M1", "M2"),
                ),
            )
            _write(
                root,
                "Staging/Meshes/SM_YunchuanDeltaHorizon.fbx",
                _make_fbx(
                    verts_m=[(-600.0, 0.0, 0.0), (-550.0, 0.0, 0.0), (-550.0, 10.0, 0.0)],
                    polys=[(0, 1, 2)], uv0=[(0.1, 0.1), (0.5, 0.1), (0.1, 0.5)],
                ),
            )
            _write(
                root,
                "Staging/Meshes/Foliage/SM_Tree_BadWind_01.fbx",
                _make_fbx(
                    verts_m=[(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 1.0)],
                    polys=[(0, 1, 2)], uv0=[(0.1, 0.1), (0.5, 0.1), (0.1, 0.5)],
                    materials=("M_Bark", "M_Leaf"), poly_mats=[0],
                    wind_weights=[(0.2, 0.0, 0.5, 1.0), (0.3, 0.0, 0.5, 1.0), (0.4, 0.0, 0.5, 1.0)],
                ),
            )
            _write(
                root,
                "Staging/Meshes/Foliage/SM_Tree_NoWind_01.fbx",
                _make_fbx(verts_m=[(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 1.0)], polys=[(0, 1, 2)]),
            )
            _write(
                root,
                "Staging/Meshes/SM_BelowGround.fbx",
                _make_fbx(verts_m=[(0.0, 0.0, -0.2), (1.0, 0.0, 0.0), (0.0, 1.0, 1.0)], polys=[(0, 1, 2)]),
            )

            delivs = [
                ArtDeliverable("ART-019", "font", "Staging/UI/Fonts/Missing", "Missing", 1, font_rule=FontRule()),
                ArtDeliverable("ART-019", "font", "Staging/UI/Fonts/Bad", "Bad", 1, font_rule=FontRule()),
                _make_tex_deliv("Staging/Textures/T_Missing_D.png", seamless_4way=True),
                _make_tex_deliv("Staging/Textures/Ground/T_Ground_Missing_D.png", channels="RGBA"),
                _make_tex_deliv("Staging/Textures/T_Missing_N.png"),
                _make_tex_deliv("Staging/Textures/BadName_Icon.png"),
                _make_tex_deliv("Staging/Textures/T_NonPot_D.png", width=64, height=64, bit_depth=16, channels="RGBA"),
                _make_tex_deliv("Staging/Textures/Shuangjin/T_Arch_LatticeScreen_D.png", width=16, height=16, channels="RGBA"),
                _make_tex_deliv("Staging/Textures/T_BadPbr_N.png", width=8, height=8),
                _make_tex_deliv("Staging/Textures/T_Zero_ORM.png", width=8, height=8),
                _make_tex_deliv("Staging/Textures/Foliage/T_Leaf_Pine_ORM.png", width=8, height=8),
                _make_tex_deliv("Staging/Textures/T_MetalBad_ORM.png", width=8, height=8),
                _make_tex_deliv("Staging/Textures/Ground/T_Ground_Flat_D.png", width=16, height=16, channels="RGBA"),
                _make_model_deliv("Staging/Meshes/Foliage/SM_Missing_01.fbx", art_id="ART-003"),
                _make_model_deliv("Staging/Meshes/SM_Invalid.fbx"),
                _make_model_deliv("Staging/Meshes/Foliage/SM_Tree_Bad_01.fbx", art_id="ART-003", max_materials=2, max_triangles=0, height_m=2.0, max_radius_m=1.0),
                _make_model_deliv("Staging/Meshes/Rocks/SM_Rock_Submerged_01.fbx", max_materials=1),
                _make_model_deliv("Staging/Meshes/SM_YunchuanDeltaHorizon.fbx"),
                _make_model_deliv("Staging/Meshes/Foliage/SM_Tree_BadWind_01.fbx", art_id="ART-003", max_materials=2),
                _make_model_deliv("Staging/Meshes/Foliage/SM_Tree_NoWind_01.fbx", art_id="ART-003", max_materials=2),
                _make_model_deliv("Staging/Meshes/SM_BelowGround.fbx"),
            ]
            with (
                mock.patch.object(lint_art, "load_effective_contract", return_value=(delivs, "", None)),
                mock.patch.object(lint_art, "check_rock_polar_uv_pinching", return_value="pinched"),
            ):
                res = lint_art.run_lint(root, spec, paths=["Staging/UI/Fonts", "Staging/Textures", "Staging/Meshes"])
            by_id = {r.check_id: r for r in res}
            for cid in ("LINT-ART-01", "LINT-ART-02", "LINT-ART-03", "LINT-ART-04", "LINT-ART-05", "LINT-ART-06", "LINT-ART-07", "LINT-ART-09"):
                self.assertEqual(by_id[cid].status, "FAIL", cid)
            self.assertIn("Ground-pivot mesh extends below origin", "\n".join(by_id["LINT-ART-05"].errors))

            # Empty WindWeights entries branch in LINT-ART-07
            with (
                mock.patch.object(lint_art, "load_effective_contract", return_value=([delivs[-2]], "", None)),
                mock.patch.object(lint_art, "inspect_fbx_extended", return_value=lint_art.FbxExtendedInfo(color_layers={"WindWeights": []})),
            ):
                r7 = lint_art.run_lint(root, spec, filter_expr="LINT-ART-07")[0]
            self.assertIn("0 entries", "\n".join(r7.errors))

            # Watermark text & missing ART-IDs in ART_README + >8192 ceiling via inspect_png mock
            _write(root, "ArtSource/ART_README.md", "Shutterstock watermark text")
            with (
                mock.patch.object(lint_art, "load_effective_contract", return_value=(delivs[:1], "", None)),
                mock.patch.object(lint_art, "run_lint", wraps=lint_art.run_lint),
            ):
                r1 = lint_art.run_lint(root, spec, filter_expr="LINT-ART-01")[0]
            self.assertTrue(any("forbidden watermark" in e for e in r1.errors))
            self.assertTrue(any("missing entry for ART-001" in e for e in r1.errors))

            big_info = mock.Mock(valid=True, width=9000, height=64, bit_depth=8, channels="RGB")
            with (
                mock.patch.object(lint_art, "load_effective_contract", return_value=([delivs[6]], "", None)),
                mock.patch.object(lint_art, "inspect_png", return_value=big_info),
            ):
                r2 = lint_art.run_lint(root, spec, filter_expr="LINT-ART-02")[0]
            self.assertTrue(any("exceeds 8192" in e for e in r2.errors))

    def test_run_lint_shuangjin_sj021_sj022_paths(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            spec = _write(root, "docs/specs/v0.2.2-technical-spec.md", "# SJ022\n")
            _write(root, "docs/specs/v0.1.6-technical-spec.md", "| `Staging/Meshes/SM_Rock_Legacy.fbx` | `0.5 m` below origin |\n")
            _write(root, "ArtSource/ART_README.md", "\n".join(f"ART-{i:03d}" for i in range(1, 34)))

            # Build compact SJ022 deliverables covering all LINT-ART-01..12 city branches
            d_h16 = _make_tex_deliv("Staging/Terrain/T_Shuangjin_H16.png", source_rule_text="SJ0220 h16", import_settings={"compression": "Default", "srgb": True})
            d_cm = _make_tex_deliv("Staging/Terrain/T_Shuangjin_ContactMap.png", source_rule_text="SJ0220 cm", import_settings={"compression": "VectorDisplacementmap", "srgb": False})
            d_pe = _make_tex_deliv("Staging/Terrain/T_Shuangjin_Mask_PavingExclude.png", source_rule_text="SJ0220 pe", import_settings={"compression": "Grayscale", "srgb": False, "mip_gen": "Bad"})
            d_d = _make_tex_deliv("Staging/Textures/Shuangjin/Detail/T_SJ_Joinery_D.png", width=16, height=16, source_rule_text="SJ0220 d", import_settings={"compression": "Default", "srgb": False})
            d_n = _make_tex_deliv("Staging/Textures/Shuangjin/Detail/T_SJ_Joinery_N.png", width=16, height=16, source_rule_text="SJ0220 n", import_settings={"compression": "Normalmap", "srgb": False})
            d_aux = _make_tex_deliv("Staging/Textures/Shuangjin/Detail/T_SJ_Joinery_Aux.png", width=2048, height=2048, source_rule_text="SJ0220 aux", import_settings={"compression": "VectorDisplacementmap", "srgb": False})
            d_orm = _make_tex_deliv("Staging/Textures/Shuangjin/Detail/T_SJ_Joinery_ORM.png", width=16, height=1024, source_rule_text="SJ0220 orm", import_settings={"compression": "Masks", "srgb": False})
            d_det_miss = _make_tex_deliv("Staging/Textures/Shuangjin/Detail/T_SJ_Miss_D.png")
            d_font = ArtDeliverable("ART-019", "font", "Staging/UI/Fonts/Song", "Song", 1, font_rule=FontRule())
            d_conn = _make_model_deliv("Staging/Meshes/Shuangjin/Connectives/SM_Conn_01.fbx", art_id="ART-033", max_span_xyz_m=(2.0, 2.0, 2.0), max_triangles=0)
            d_front = _make_model_deliv("Staging/Meshes/Shuangjin/Kits/SM_Storefront_01.fbx", art_id="ART-022", max_span_xyz_m=(2.0, 2.0, 2.0), max_triangles=100)
            d_door = _make_model_deliv("Staging/Meshes/Shuangjin/Doors/SM_Door_SingleHinged_01.fbx", art_id="ART-024", max_span_xyz_m=(2.0, 2.0, 2.0), max_triangles=100)
            d_bld = _make_model_deliv("Staging/Meshes/Shuangjin/Kits/SM_Kit_D1_01.fbx", art_id="ART-022", max_span_xyz_m=(2.0, 2.0, 2.0), max_triangles=100)
            d_miss = _make_model_deliv("Staging/Meshes/Shuangjin/Kits/SM_Missing_01.fbx", art_id="ART-022", max_span_xyz_m=(2.0, 2.0, 2.0), max_triangles=100)
            d_leg = _make_model_deliv("Staging/Meshes/SM_Rock_Legacy.fbx", art_id="ART-017")

            # Write assets on disk
            _write(root, d_h16.rel_path, b"version https://git-lfs.github.com/spec/v1\n")  # unhydrated LFS pointer!
            _save_png(root, d_cm.rel_path, np.zeros((16, 16, 4), dtype=np.uint8))
            _save_png(root, d_pe.rel_path, np.zeros((16, 16), dtype=np.uint8), mode="L")
            _save_png(root, d_d.rel_path, np.full((16, 16, 3), 120, dtype=np.uint8))
            _save_png(root, d_n.rel_path, np.full((16, 16, 3), [128, 128, 255], dtype=np.uint8))
            # 2048x2048 Detail atlas with an unfilled top gutter (in-memory _MemImg avoids 12MB PNG write/parse)
            det_arr = np.full((2048, 2048, 3), 120, dtype=np.uint8)
            det_arr[:16, :, :] = 0
            _save_png(root, d_aux.rel_path, np.full((16, 16, 3), 120, dtype=np.uint8))
            real_img_open = lint_art.Image.open
            real_inspect_png = lint_art.inspect_png

            def open_with_aux(fp: Any, *args: Any, **kwargs: Any) -> Any:
                if Path(fp).name == "T_SJ_Joinery_Aux.png":
                    return _MemImg(det_arr)
                return real_img_open(fp, *args, **kwargs)

            def inspect_with_aux(fp: Path, *args: Any, **kwargs: Any) -> Any:
                if fp.name == "T_SJ_Joinery_Aux.png":
                    info = real_inspect_png(fp, *args, **kwargs)
                    info.width = 2048
                    info.height = 2048
                    return info
                return real_inspect_png(fp, *args, **kwargs)
            # T_SJ_Joinery_ORM (height 1024, width 16) + source _H
            _save_png(root, "ArtSource/Concepts_2D/Shuangjin/Detail/T_SJ_Joinery_H.png", np.full((1024, 16), 120, dtype=np.uint8), mode="L", compress_level=1)
            _save_png(root, d_orm.rel_path, np.full((1024, 16, 3), [120, 120, 0], dtype=np.uint8), compress_level=1)
            _write(root, "Staging/Textures/Shuangjin/T_Uncontracted.png", b"extra")
            # Font with OFL mismatch
            sfnt = _build_sfnt([(0x0020, 0x007E), (0x00B7, 0x00B7), (0x00D7, 0x00D7), (0x2014, 0x2014)])
            for fn in ("SongA", "SongB"):
                _write(root, f"Staging/UI/Fonts/Song/{fn}.ttf", sfnt)
                _write(root, f"Staging/UI/Fonts/Song/{fn}-LICENSE.txt", "SIL OPEN FONT LICENSE Version 1.1\n")
            # City FBXs
            fbx_ok = _make_fbx(
                verts_m=[(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 1.0)], polys=[(0, 1, 2)],
                uv0=[(0.1, 0.1), (0.5, 0.1), (0.1, 0.5)], uv1=[(0.1, 0.1)],  # invalid UV1 length
                wind_weights=[(0.5, 0.0, 0.0, 1.0)] * 3,  # invalid fabric root R != 0
            )
            for md in (d_conn, d_front, d_door, d_bld, d_leg):
                _write(root, md.rel_path, fbx_ok)
            # Invalid .uasset header for LINT-ART-08
            _write(root, lint_art.ue_asset_path_for(d_cm), b"BAD!")
            _write(root, "Content/Data/ShuangjinDoors.json", json.dumps({"variants": {"SingleHinged": {"clearWidthCm": 180, "clearHeightCm": 260}}}))

            delivs = [d_h16, d_cm, d_pe, d_d, d_n, d_aux, d_orm, d_det_miss, d_font, d_conn, d_front, d_door, d_bld, d_miss, d_leg]
            catalog = {
                Path(d.filename).stem: {
                    "mesh": d.rel_path, "collision": "UBX" if d is d_bld else "none", "fabric": d is d_conn,
                    "artId": d.art_id, "variant": Path(d.filename).stem, "category": "Paifang", "id": Path(d.filename).stem,
                    "headroomClearCm": 300, "spanCm": [100, 100, 100], "boundsCm": [0, 0, 0, 100, 100, 100],
                    "pivot": "b", "slots": ["M_Clamp"], "sockets": {}, "counted": False,
                }
                for d in (d_conn, d_front, d_door, d_bld, d_miss)
            }
            bad_aq = GateReport("AQ", "Art")
            bad_aq.add_finding("AQ-1", "HIGH", "x", "fail", "fix")
            with (
                mock.patch.object(lint_art.Image, "open", side_effect=open_with_aux),
                mock.patch.object(lint_art, "inspect_png", side_effect=inspect_with_aux),
                mock.patch.object(lint_art, "load_effective_contract", return_value=(delivs, "", None)),
                mock.patch.object(lint_art.sj, "load_catalog", return_value=catalog),
                mock.patch.object(lint_art, "check_source_ledger", side_effect=ValueError("ledger boom")),
                mock.patch.object(lint_art, "_load_terrain_lint_cache", return_value=(None, [], "skip")),
                mock.patch.object(lint_art, "check_terrain_destriping_and_troughs", return_value=([], "ok")),
                mock.patch.object(lint_art, "check_clearing_slopes_and_gullies", return_value=([], "ok")),
                mock.patch.object(lint_art, "check_city_terrain", side_effect=ValueError("city boom")),
                mock.patch.object(lint_art, "check_protected", return_value=[]),
                mock.patch.object(lint_art, "check_foliage_atlas_fill", return_value=([], "")),
                mock.patch.object(lint_art, "run_art_quality_gate", return_value=bad_aq),
                mock.patch.object(lint_art.sj, "load_layout", return_value={
                    "Connectives": [{"id": "C", "design": "SM_Conn_01", "linkId": "L1", "headroomClearCm": 300}],
                    "Links": [{"id": "L1", "widthCm": 400, "headroomMinCm": 280}],
                    "Lots": [], "Doors": [], "DistrictById": {},
                }),
                mock.patch.object(lint_art, "check_water_join", return_value=[]),
                mock.patch.object(lint_art, "check_port_connections", return_value=[]),
                mock.patch.object(lint_art, "check_apertures", return_value=[]),
                mock.patch.object(lint_art, "check_city_inventory", return_value=[]),
                mock.patch.object(lint_art, "check_closed_inventory", return_value=[]),
            ):
                res = lint_art.run_lint(root, spec, require_imported=True)
            by_id = {r.check_id: r for r in res}
            self.assertIn("unhydrated LFS pointer", "\n".join(by_id["LINT-ART-01"].errors))
            self.assertIn("uncontracted city output", "\n".join(by_id["LINT-ART-01"].errors))
            self.assertIn("ledger boom", "\n".join(by_id["LINT-ART-01"].errors))
            self.assertIn("OFL notice parity", "\n".join(by_id["LINT-ART-01"].errors))
            self.assertIn("invalid foliage exclusion", "\n".join(by_id["LINT-ART-02"].errors))
            self.assertIn("wrong compression class", "\n".join(by_id["LINT-ART-02"].errors))
            self.assertIn("bronze mask differs", "\n".join(by_id["LINT-ART-03"].errors))
            self.assertIn("unfilled atlas gutter", "\n".join(by_id["LINT-ART-04"].errors))
            self.assertIn("expected 4x4 RGB", "\n".join(by_id["LINT-ART-04"].errors))
            self.assertIn("Invalid Shuangjin terrain: city boom", "\n".join(by_id["LINT-ART-05"].errors))
            self.assertIn("city triangle budget exceeded", "\n".join(by_id["LINT-ART-05"].errors))
            self.assertIn("invalid UV1", "\n".join(by_id["LINT-ART-07"].errors))
            self.assertIn("fabric anchor", "\n".join(by_id["LINT-ART-07"].errors))
            self.assertIn("AQ --require-imported", "\n".join(by_id["LINT-ART-08"].errors))
            self.assertIn("invalid package header", "\n".join(by_id["LINT-ART-08"].errors))
            self.assertEqual(by_id["LINT-ART-11"].status, "FAIL")
            self.assertIn("463 standing", by_id["LINT-ART-11"].summary)
            self.assertEqual(by_id["LINT-ART-12"].status, "PASS")

            # LINT-ART-11 with check_city_terrain succeeding so rebuilt & city_models loops execute fully
            with (
                mock.patch.object(lint_art.Image, "open", side_effect=open_with_aux),
                mock.patch.object(lint_art, "inspect_png", side_effect=inspect_with_aux),
                mock.patch.object(lint_art, "load_effective_contract", return_value=(delivs, "", None)),
                mock.patch.object(lint_art.sj, "load_catalog", return_value=catalog),
                mock.patch.object(lint_art, "check_city_terrain", return_value=[]),
                mock.patch.object(lint_art.sj, "load_layout", return_value={
                    "Connectives": [{"id": "C", "design": "SM_Conn_01", "linkId": "L1", "headroomClearCm": 300}],
                    "Links": [{"id": "L1", "widthCm": 400, "headroomMinCm": 280}],
                    "Lots": [], "Doors": [], "DistrictById": {},
                }),
                mock.patch.object(lint_art, "check_water_join", return_value=[]),
                mock.patch.object(lint_art, "check_port_connections", return_value=[]),
                mock.patch.object(lint_art, "check_apertures", return_value=[]),
            ):
                r11_models = lint_art.run_lint(root, spec, filter_expr="LINT-ART-11")[0]
            self.assertEqual(r11_models.status, "FAIL")
            self.assertIn("Missing staged FBX", "\n".join(r11_models.errors))

            # Unsafe escaping path in sj021 LINT-ART-01 raises ValueError
            d_esc = _make_tex_deliv("Staging/Terrain/../../../outside.png")
            with (
                mock.patch.object(lint_art, "load_effective_contract", return_value=([d_h16, d_cm, d_esc], "", None)),
                mock.patch.object(lint_art.sj, "load_catalog", return_value={}),
            ):
                with self.assertRaisesRegex(ValueError, "unsafe staging path"):
                    lint_art.run_lint(root, spec, filter_expr="LINT-ART-01")

            # Catalog disagreement raises ValueError
            with (
                mock.patch.object(lint_art.Image, "open", side_effect=open_with_aux),
                mock.patch.object(lint_art, "inspect_png", side_effect=inspect_with_aux),
                mock.patch.object(lint_art, "load_effective_contract", return_value=(delivs, "", None)),
                mock.patch.object(lint_art.sj, "load_catalog", return_value={}),
            ):
                with self.assertRaisesRegex(ValueError, "Catalog and city mesh rules disagree"):
                    lint_art.run_lint(root, spec)

            # terrain_only branch in LINT-ART-01 (missing look-lock / copied ref PNG) + LINT-ART-11 SKIP & summary variants
            t_only = [d_h16, d_cm]
            _write(root, "docs/references/v0.2.1/ref.png", b"ref-bytes")
            _write(root, d_cm.rel_path, b"ref-bytes")
            with (
                mock.patch.object(lint_art, "load_effective_contract", return_value=(t_only, "", None)),
                mock.patch.object(lint_art.sj, "load_catalog", return_value={}),
                mock.patch.object(lint_art.shuangjin, "load_inputs", return_value=({}, {}, [], {})),
            ):
                r_to = lint_art.run_lint(root, spec, filter_expr="LINT-ART-01,LINT-ART-12")
            self.assertIn("Missing look-lock or copied reference PNG", "\n".join(r_to[0].errors))
            self.assertEqual(r_to[1].status, "SKIP")

            # Exercise all LINT-ART-11 recipe summary branches cleanly
            for prefix, expected_tok in (
                ("SJ0218C ", "444 standing"), ("SJ0219 ", "459 standing"), ("SJ0218B ", "451 standing"),
                ("SJ0218A ", "448 standing"), ("SJ0216 ", "440 standing"), ("SJ0214 ", "432 standing"),
                ("SJ0213 ", "374 standing"), ("SJ0212 ", "356 standing"), ("OTHER ", "340 standing"),
            ):
                d_one = _make_tex_deliv("Staging/Terrain/T_Shuangjin_H16.png", source_rule_text=prefix + "x")
                with (
                    mock.patch.object(lint_art, "load_effective_contract", return_value=([d_one], "", None)),
                    mock.patch.object(lint_art, "check_city_terrain", return_value=[]),
                ):
                    r11 = lint_art.run_lint(root, spec, filter_expr="LINT-ART-11")[0]
                self.assertIn(expected_tok, r11.summary)

    def test_cli_main_exit_codes_and_formats(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            spec = _write(root, "docs/specs/spec.md", "# Spec\n")

            def _invoke(argv: List[str]) -> Tuple[int, str, str]:
                out, err = io.StringIO(), io.StringIO()
                with mock.patch.object(sys, "argv", ["lint_art.py", *argv]):
                    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                        rc = lint_art.main()
                return rc, out.getvalue(), err.getvalue()

            # Missing spec -> 2
            rc, _, err = _invoke(["--repo", str(root), "--spec", "missing.md"])
            self.assertEqual(rc, 2)
            self.assertIn("Spec file not found", err)

            # All SKIP -> 2
            skip_res = [lint_art.LintCheckResult("LINT-ART-01", "T", "SKIP", "skip")]
            with mock.patch.object(lint_art, "run_lint", return_value=skip_res):
                rc, _, err = _invoke(["--repo", str(root), "--spec", str(spec)])
            self.assertEqual(rc, 2)
            self.assertIn("No applicable checks", err)

            # PASS text -> 0
            pass_res = [lint_art.LintCheckResult("LINT-ART-01", "T", "PASS", "ok")]
            with mock.patch.object(lint_art, "run_lint", return_value=pass_res):
                rc, out, _ = _invoke(["--repo", str(root), "--spec", "docs/specs/spec.md", "--format", "text"])
            self.assertEqual(rc, 0)
            self.assertIn("Decision: PASS", out)

            # FAIL text -> 1 & FAIL json -> 1
            fail_res = [lint_art.LintCheckResult("LINT-ART-02", "T", "FAIL", "1 error", ["bad pixel"])]
            with mock.patch.object(lint_art, "run_lint", return_value=fail_res):
                rc_t, out_t, _ = _invoke(["--repo", str(root), "--spec", str(spec), "--format", "text"])
                rc_j, out_j, _ = _invoke(["--repo", str(root), "--spec", str(spec), "--format", "json"])
            self.assertEqual(rc_t, 1)
            self.assertIn("bad pixel", out_t)
            self.assertEqual(rc_j, 1)
            payload = json.loads(out_j)
            self.assertEqual(payload["decision"], "FAIL")
            self.assertEqual(payload["checks"][0]["errors"], ["bad pixel"])


if __name__ == "__main__":
    unittest.main()
