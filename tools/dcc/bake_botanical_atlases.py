#!/usr/bin/env python3
"""Deterministic Headless Blender 5.2 Cycles 3D-to-2D Botanical & Architectural Trim Baker (v0.1.3 PB-04).

Constructs high-poly 3D botanical clusters and architectural trim reliefs oriented for -35 deg to -58 deg
angled top-down management camera readability (ART-RULE-002, DEC-061, DEC-062) and bakes pixel-registered:
  - <Name>_D.png    : 8-bit sRGB delighted BaseColor (RGBA cutout w/ warm RGB dilation, or RGB trim)
                      strictly inside dielectric bounds (p05 >= 32, p95 <= 238 sRGB) and species airy fill
                      windows (Pine [28%, 48%], Bamboo [22%, 42%], Deciduous/Willow/Blossom [26%, 46%])
                      with >= 8% interior sky-gap perforations.
  - <Name>_N.png    : 8-bit RGB linear 3D tangent-space DirectX (-Y) normal map (unit-length, mean B >= 0.70).
  - <Name>_ORM.png  : 8-bit RGB linear (R = OIDN-denoised Cycles raytraced AO, G = physical Roughness,
                      B = botanical leaf-lamina transmission metadata on cutouts, 0 on opaque dielectrics).
  - <Name>_T.png    : 8-bit Grayscale linear leaf-lamina subsurface transmission mask (0 on woody twigs/trim).
  - <Name>_H16.png  : 16-bit Grayscale linear heightmap (0..65535) pixel-registered to the 3D bake geometry.
  - <Name>_preview.png : 5-panel visual inspection strip (_D on sky | _N | _ORM | _T | _H16).

Defaults Cycles denoiser to CPU-universal OPENIMAGEDENOISE (OIDN) with automatic GPU acceleration when
available. Dry-run outputs default strictly to gitignored Saved/Previews/DCC/Bakes/ (NEVER committed).

Usage (either Python wrapper or direct BLENDER_BIN invocation):
  python tools/dcc/bake_botanical_atlases.py [--targets pine,bamboo,deciduous,willow,blossom,arch_trim]
                                             [--res 1024] [--samples 32] [--seed 20260103]
                                             [--output-dir Saved/Previews/DCC/Bakes] [--cpu]
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

_DCC_DIR = Path(__file__).resolve().parent
if str(_DCC_DIR) not in sys.path:
    sys.path.insert(0, str(_DCC_DIR))

from dcc_env import load_env_local as _load_env_local, to_tool_path as _to_tool_path  # noqa: E402

ALL_TARGETS: Tuple[str, ...] = ("pine", "bamboo", "deciduous", "willow", "wildflower", "aquatic")
EXTRA_TARGETS: Tuple[str, ...] = ("blossom", "arch_trim")

TARGET_FILENAMES: Dict[str, str] = {
    "pine": "T_Leaf_Pine",
    "bamboo": "T_Leaf_Bamboo",
    "deciduous": "T_Leaf_Deciduous",
    "willow": "T_Leaf_Willow",
    "wildflower": "T_Wildflower_Atlas",
    "blossom": "T_Wildflower_Atlas",
    "aquatic": "T_Aquatic_Flora",
    "arch_trim": "T_Arch_Trim_RoofStoneTimber",
}

TARGET_STAGE_SUBDIR: Dict[str, str] = {
    "pine": "Foliage",
    "bamboo": "Foliage",
    "deciduous": "Foliage",
    "willow": "Foliage",
    "wildflower": "Foliage",
    "blossom": "Foliage",
    "aquatic": "Aquatic",
}

TARGET_DEFAULT_RES: Dict[str, int] = {
    "pine": 2048,
    "bamboo": 2048,
    "deciduous": 2048,
    "willow": 2048,
    "wildflower": 1024,
    "blossom": 1024,
    "aquatic": 1024,
    "arch_trim": 2048,
}

DIELECTRIC_P05_SRGB = 34.0
DIELECTRIC_P95_SRGB = 234.0


def _is_inside_blender() -> bool:
    try:
        import bpy  # noqa: F401
        return True
    except ImportError:
        return False


# ---------------------------------------------------------------------------
# Pure-Numpy + Stdlib PNG Writer (works inside Blender Python & .venv)
# ---------------------------------------------------------------------------


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def save_png(path: Path, arr: np.ndarray, *, srgb: bool = False) -> None:
    """Write 8-bit Grayscale/RGB/RGBA or 16-bit Grayscale PNG deterministically without PIL."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if arr.ndim == 2:
        h, w = arr.shape
        if arr.dtype == np.uint16:
            bit_depth, color_type = 16, 0
            raw_rows = arr.astype(">u2", copy=False).view(np.uint8).reshape(h, w * 2)
        else:
            bit_depth, color_type = 8, 0
            raw_rows = np.ascontiguousarray(arr, dtype=np.uint8)
    elif arr.ndim == 3 and arr.shape[2] in (3, 4):
        h, w, ch = arr.shape
        bit_depth = 8
        color_type = 2 if ch == 3 else 6
        raw_rows = np.ascontiguousarray(arr, dtype=np.uint8).reshape(h, w * ch)
    else:
        raise ValueError(f"Unsupported PNG array shape/dtype: {arr.shape} {arr.dtype}")

    filtered = np.empty((h, raw_rows.shape[1] + 1), dtype=np.uint8)
    filtered[:, 0] = 0  # Filter type 0 (None)
    filtered[:, 1:] = raw_rows

    ihdr = struct.pack(">IIBBBBB", w, h, bit_depth, color_type, 0, 0, 0)
    chunks = [b"\x89PNG\r\n\x1a\n", _png_chunk(b"IHDR", ihdr)]
    if srgb:
        chunks.append(_png_chunk(b"sRGB", b"\x00"))
    chunks.append(_png_chunk(b"IDAT", zlib.compress(filtered.tobytes(), level=6)))
    chunks.append(_png_chunk(b"IEND", b""))
    path.write_bytes(b"".join(chunks))


def linear_to_srgb_u8(lin: np.ndarray) -> np.ndarray:
    c = np.clip(lin.astype(np.float32), 0.0, 1.0)
    srgb = np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.maximum(c, 1e-8), 1.0 / 2.4) - 0.055)
    return np.clip(np.rint(srgb * 255.0), 0.0, 255.0).astype(np.uint8)


def dilate_rgb_into_transparent(
    rgb: np.ndarray,
    alpha_mask: np.ndarray,
    iterations: int = 20,
    fallback_rgb: Tuple[int, int, int] = (72, 98, 56),
    use_fallback_for_far: bool = False,
) -> np.ndarray:
    """Iteratively bleed opaque edge RGB into transparent gutter pixels to eliminate UE5 mip halos."""
    out = rgb.astype(np.float32, copy=True)
    valid = alpha_mask.copy()
    if not np.any(valid):
        out[:, :] = fallback_rgb
        return np.clip(np.rint(out), 0, 255).astype(np.uint8)

    h, w = valid.shape
    directions = ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1))
    slices = [
        (
            slice(0, h - dy) if dy > 0 else slice(-dy, h),
            slice(dy, h) if dy > 0 else slice(0, h + dy),
            slice(0, w - dx) if dx > 0 else slice(-dx, w),
            slice(dx, w) if dx > 0 else slice(0, w + dx),
        )
        for dy, dx in directions
    ]
    acc = np.empty_like(out)
    cnt = np.empty((h, w), dtype=np.float32)

    for _ in range(iterations):
        if np.all(valid):
            break
        acc.fill(0.0)
        cnt.fill(0.0)
        for sy, dy_sl, sx, dx_sl in slices:
            v_view = valid[sy, sx]
            w_view = v_view.astype(np.float32)
            acc[dy_sl, dx_sl] += out[sy, sx] * w_view[..., None]
            cnt[dy_sl, dx_sl] += w_view
        fill = (~valid) & (cnt > 0.0)
        if not np.any(fill):
            break
        out[fill] = acc[fill] / cnt[fill, None]
        valid[fill] = True

    if not np.all(valid):
        out[~valid] = np.array(fallback_rgb, dtype=np.float32) if use_fallback_for_far else out[alpha_mask].mean(axis=0)
    return np.clip(np.rint(out), 0, 255).astype(np.uint8)


def enforce_dielectric_bounds(rgb_u8: np.ndarray, opaque_mask: np.ndarray) -> np.ndarray:
    """Gently lift dark crevices and cap highlights so opaque sRGB stays inside [34, 234]."""
    out = rgb_u8.astype(np.float32, copy=True)
    lum = 0.2126 * out[..., 0] + 0.7152 * out[..., 1] + 0.0722 * out[..., 2]
    mask = opaque_mask if np.any(opaque_mask) else np.ones(lum.shape, dtype=bool)
    op_lum = lum[mask]
    p05 = float(np.percentile(op_lum, 5.0))
    p95 = float(np.percentile(op_lum, 95.0))

    if p05 < DIELECTRIC_P05_SRGB:
        lift = DIELECTRIC_P05_SRGB - p05 + 1.5
        low_w = np.clip((72.0 - lum) / 72.0, 0.0, 1.0)
        out += (lift * low_w)[..., None]

    lum2 = 0.2126 * out[..., 0] + 0.7152 * out[..., 1] + 0.0722 * out[..., 2]
    p95_2 = float(np.percentile(lum2[mask], 95.0))
    if p95_2 > DIELECTRIC_P95_SRGB:
        scale = DIELECTRIC_P95_SRGB / max(p95_2, 1.0)
        hi_w = np.clip((lum2 - 175.0) / 80.0, 0.0, 1.0)
        out = out * (1.0 - hi_w[..., None] * (1.0 - scale))

    return np.clip(np.rint(out), 0.0, 255.0).astype(np.uint8)


def build_five_panel_preview(
    d_arr: np.ndarray,
    n_arr: np.ndarray,
    orm_arr: np.ndarray,
    t_arr: np.ndarray,
    h16_arr: np.ndarray,
    is_cutout: bool,
) -> np.ndarray:
    """Assemble a 5-panel inspection strip (_D on alpine sky | _N | _ORM | _T | _H16) at 512 px panels."""
    h, w = n_arr.shape[:2]
    step = max(1, h // 512)
    ph, pw = h // step, w // step

    def _down(a: np.ndarray) -> np.ndarray:
        return a[: ph * step : step, : pw * step : step]

    if is_cutout and d_arr.shape[2] == 4:
        ds = _down(d_arr).astype(np.float32)
        alpha = ds[..., 3:4] / 255.0
        sky = np.array([122.0, 162.0, 206.0], dtype=np.float32)[None, None, :]
        p_d = np.clip(np.rint(ds[..., :3] * alpha + sky * (1.0 - alpha)), 0, 255).astype(np.uint8)
    else:
        p_d = _down(d_arr[..., :3])

    p_n = _down(n_arr)
    p_orm = _down(orm_arr)
    p_t = np.repeat(_down(t_arr)[..., None], 3, axis=-1)
    p_h = np.repeat((_down(h16_arr) >> 8).astype(np.uint8)[..., None], 3, axis=-1)

    pad = 12
    panels = (p_d, p_n, p_orm, p_t, p_h)
    canvas = np.full((ph + 2 * pad, len(panels) * (pw + pad) + pad, 3), (24, 27, 32), dtype=np.uint8)
    for idx, pnl in enumerate(panels):
        x0 = pad + idx * (pw + pad)
        canvas[pad : pad + ph, x0 : x0 + pw] = pnl
    return canvas


# ---------------------------------------------------------------------------
# Blender 5.2 3D Botanical & Architectural Relief Builders + Cycles Baker
# ---------------------------------------------------------------------------


def _run_blender() -> int:
    import bmesh
    import bpy
    from mathutils import Matrix, Vector

    from common_fbx import configure_cycles_oidn

    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--targets", default=",".join(ALL_TARGETS))
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--preview-dir", default="")
    parser.add_argument("--stage-mode", action="store_true")
    parser.add_argument("--res", type=int, default=0)
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--seed", type=int, default=20260103)
    parser.add_argument("--cpu", action="store_true")
    args = parser.parse_args(argv)

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    preview_dir = Path(args.preview_dir) if args.preview_dir else out_dir
    preview_dir.mkdir(parents=True, exist_ok=True)
    req_targets = [t.strip().lower() for t in args.targets.split(",") if t.strip()]
    for t in req_targets:
        if t not in TARGET_FILENAMES:
            raise ValueError(f"Unknown bake target '{t}' (valid: {', '.join(ALL_TARGETS + EXTRA_TARGETS)})")

    res_override = int(args.res)
    samples = max(8, int(args.samples))
    prefer_gpu = not args.cpu

    def _srgb_hex_to_linear(hex_str: str) -> Tuple[float, float, float]:
        s = hex_str.lstrip("#")
        vals = [int(s[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
        return tuple(
            (v / 12.92) if v <= 0.04045 else (((v + 0.055) / 1.055) ** 2.4)
            for v in vals
        )

    def _create_pbr_bake_material(
        name: str,
        base_hex_a: str,
        base_hex_b: str,
        roughness: float,
        transmission: float,
        noise_scale: float = 14.0,
        rough_jitter: float = 0.08,
        ao_distance: float = 0.22,
    ) -> Dict[str, object]:
        """Register material metadata for the 4 pixel-registered Cycles orthographic bake passes."""
        return {
            "name": name,
            "col_a": _srgb_hex_to_linear(base_hex_a),
            "col_b": _srgb_hex_to_linear(base_hex_b),
            "roughness": float(roughness),
            "rough_jitter": float(rough_jitter),
            "transmission": float(transmission),
            "noise_scale": float(noise_scale),
            "ao_distance": float(ao_distance),
        }

    def _configure_material_for_pass(
        mat: bpy.types.Material,
        spec: Dict[str, object],
        pass_kind: str,
        z_min: float,
        z_max: float,
    ) -> None:
        """Rewire material node tree for exact linear emission output per bake pass."""
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()

        out = nt.nodes.new("ShaderNodeOutputMaterial")
        emit = nt.nodes.new("ShaderNodeEmission")
        emit.inputs["Strength"].default_value = 1.0
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])

        geom = nt.nodes.new("ShaderNodeNewGeometry")

        if pass_kind == "albedo":
            # Procedural 3D pigment variation + vertex-color tint (TipMask / HueVar) -> strictly delighted BaseColor
            noise = nt.nodes.new("ShaderNodeTexNoise")
            noise.inputs["Scale"].default_value = float(spec["noise_scale"])
            noise.inputs["Detail"].default_value = 5.0
            noise.inputs["Roughness"].default_value = 0.58
            nt.links.new(geom.outputs["Position"], noise.inputs["Vector"])

            vcol = nt.nodes.new("ShaderNodeVertexColor")
            vcol.layer_name = "BakeAttr"
            sep_v = nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(vcol.outputs["Color"], sep_v.inputs["Color"])

            # Blend procedural grain with vertex tip/variation factor (R = tip gradient, G = organic jitter)
            mix_f = nt.nodes.new("ShaderNodeMath")
            mix_f.operation = "MULTIPLY_ADD"
            mix_f.inputs[1].default_value = 0.55
            nt.links.new(noise.outputs["Fac"], mix_f.inputs[0])
            add_f = nt.nodes.new("ShaderNodeMath")
            add_f.operation = "ADD"
            add_f.use_clamp = True
            nt.links.new(mix_f.outputs["Value"], add_f.inputs[0])
            mul_r = nt.nodes.new("ShaderNodeMath")
            mul_r.operation = "MULTIPLY"
            mul_r.inputs[1].default_value = 0.55
            nt.links.new(sep_v.outputs["Red"], mul_r.inputs[0])
            nt.links.new(mul_r.outputs["Value"], add_f.inputs[1])

            mix_col = nt.nodes.new("ShaderNodeMix")
            mix_col.data_type = "RGBA"
            mix_col.inputs[6].default_value = (*spec["col_a"], 1.0)
            mix_col.inputs[7].default_value = (*spec["col_b"], 1.0)
            nt.links.new(add_f.outputs["Value"], mix_col.inputs["Factor"])
            nt.links.new(mix_col.outputs[2], emit.inputs["Color"])

        elif pass_kind == "normal":
            # True 3D camera-space tangent DirectX (-Y) normal: R=0.5*Nx+0.5, G=0.5*(-Ny)+0.5, B=0.5*Nz+0.5
            v_neg = nt.nodes.new("ShaderNodeVectorMath")
            v_neg.operation = "SCALE"
            v_neg.inputs["Scale"].default_value = -1.0
            nt.links.new(geom.outputs["Normal"], v_neg.inputs[0])

            mix_n = nt.nodes.new("ShaderNodeMix")
            mix_n.data_type = "VECTOR"
            nt.links.new(geom.outputs["Backfacing"], mix_n.inputs["Factor"])
            nt.links.new(geom.outputs["Normal"], mix_n.inputs[4])
            nt.links.new(v_neg.outputs["Vector"], mix_n.inputs[5])

            n_norm = nt.nodes.new("ShaderNodeVectorMath")
            n_norm.operation = "NORMALIZE"
            nt.links.new(mix_n.outputs[1], n_norm.inputs[0])

            sep = nt.nodes.new("ShaderNodeSeparateXYZ")
            nt.links.new(n_norm.outputs["Vector"], sep.inputs["Vector"])

            # R = 0.5*X + 0.5, G = -0.5*Y + 0.5 (DirectX -Y), B = 0.5*Z + 0.5
            r_map = nt.nodes.new("ShaderNodeMath")
            r_map.operation = "MULTIPLY_ADD"
            r_map.inputs[1].default_value = 0.5
            r_map.inputs[2].default_value = 0.5
            nt.links.new(sep.outputs["X"], r_map.inputs[0])

            g_map = nt.nodes.new("ShaderNodeMath")
            g_map.operation = "MULTIPLY_ADD"
            g_map.inputs[1].default_value = -0.5
            g_map.inputs[2].default_value = 0.5
            nt.links.new(sep.outputs["Y"], g_map.inputs[0])

            b_map = nt.nodes.new("ShaderNodeMath")
            b_map.operation = "MULTIPLY_ADD"
            b_map.inputs[1].default_value = 0.5
            b_map.inputs[2].default_value = 0.5
            nt.links.new(sep.outputs["Z"], b_map.inputs[0])

            comb = nt.nodes.new("ShaderNodeCombineColor")
            nt.links.new(r_map.outputs["Value"], comb.inputs["Red"])
            nt.links.new(g_map.outputs["Value"], comb.inputs["Green"])
            nt.links.new(b_map.outputs["Value"], comb.inputs["Blue"])
            nt.links.new(comb.outputs["Color"], emit.inputs["Color"])

        elif pass_kind == "ormt":
            # R = Cycles raytraced AO (OIDN-denoised), G = Roughness + micro-variation, B = Lamina Transmission
            ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
            ao.samples = 4
            ao.only_local = False
            ao.inputs["Distance"].default_value = float(spec["ao_distance"])

            noise = nt.nodes.new("ShaderNodeTexNoise")
            noise.inputs["Scale"].default_value = float(spec["noise_scale"]) * 1.4
            noise.inputs["Detail"].default_value = 4.0
            nt.links.new(geom.outputs["Position"], noise.inputs["Vector"])

            r_map = nt.nodes.new("ShaderNodeMapRange")
            r_map.inputs["From Min"].default_value = 0.2
            r_map.inputs["From Max"].default_value = 0.8
            r_map.inputs["To Min"].default_value = max(0.15, float(spec["roughness"]) - float(spec["rough_jitter"]))
            r_map.inputs["To Max"].default_value = min(0.97, float(spec["roughness"]) + float(spec["rough_jitter"]))
            nt.links.new(noise.outputs["Fac"], r_map.inputs["Value"])

            vcol = nt.nodes.new("ShaderNodeVertexColor")
            vcol.layer_name = "BakeAttr"
            sep_v = nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(vcol.outputs["Color"], sep_v.inputs["Color"])

            # Modulate lamina transmission stronger toward thin tips/margins (BakeAttr.R)
            t_base = float(spec["transmission"])
            t_node = nt.nodes.new("ShaderNodeMath")
            t_node.operation = "MULTIPLY_ADD"
            t_node.use_clamp = True
            t_node.inputs[1].default_value = t_base * 0.28
            t_node.inputs[2].default_value = t_base * 0.78
            nt.links.new(sep_v.outputs["Red"], t_node.inputs[0])

            comb = nt.nodes.new("ShaderNodeCombineColor")
            nt.links.new(ao.outputs["AO"], comb.inputs["Red"])
            nt.links.new(r_map.outputs["Result"], comb.inputs["Green"])
            nt.links.new(t_node.outputs["Value"], comb.inputs["Blue"])
            nt.links.new(comb.outputs["Color"], emit.inputs["Color"])

        elif pass_kind == "height":
            sep_p = nt.nodes.new("ShaderNodeSeparateXYZ")
            nt.links.new(geom.outputs["Position"], sep_p.inputs["Vector"])
            h_map = nt.nodes.new("ShaderNodeMapRange")
            h_map.clamp = True
            h_map.inputs["From Min"].default_value = float(z_min)
            h_map.inputs["From Max"].default_value = max(float(z_max), float(z_min) + 1e-4)
            h_map.inputs["To Min"].default_value = 0.0
            h_map.inputs["To Max"].default_value = 1.0
            nt.links.new(sep_p.outputs["Z"], h_map.inputs["Value"])
            comb = nt.nodes.new("ShaderNodeCombineColor")
            nt.links.new(h_map.outputs["Result"], comb.inputs["Red"])
            nt.links.new(h_map.outputs["Result"], comb.inputs["Green"])
            nt.links.new(h_map.outputs["Result"], comb.inputs["Blue"])
            nt.links.new(comb.outputs["Color"], emit.inputs["Color"])

    # --- High-Poly 3D Geometry Primitives (meters in canonical [-1, +1] XY bake frame) ---

    def _add_tube_3d(
        bm: bmesh.types.BMesh,
        attr_layer,
        points: Sequence[Vector],
        radii: Sequence[float],
        mat_idx: int,
        sides: int = 8,
    ) -> None:
        if len(points) < 2:
            return
        rings: List[List[bmesh.types.BMVert]] = []
        prev_t = (points[1] - points[0]).normalized()
        ref = Vector((0.0, 0.0, 1.0)) if abs(prev_t.z) < 0.85 else Vector((1.0, 0.0, 0.0))
        n_vec = prev_t.cross(ref).normalized()
        b_vec = prev_t.cross(n_vec).normalized()

        for i, (pt, rad) in enumerate(zip(points, radii)):
            if i == 0:
                tan = (points[1] - points[0]).normalized()
            elif i == len(points) - 1:
                tan = (points[-1] - points[-2]).normalized()
            else:
                tan = (points[i + 1] - points[i - 1]).normalized()
            axis = prev_t.cross(tan)
            if axis.length > 1e-6 and prev_t.length > 1e-6 and tan.length > 1e-6:
                rot = Matrix.Rotation(prev_t.angle(tan), 3, axis.normalized())
                n_vec = (rot @ n_vec).normalized()
                b_vec = tan.cross(n_vec).normalized()
            if tan.length > 1e-6:
                prev_t = tan
            ring = []
            for s in range(sides):
                ang = 2.0 * math.pi * s / float(sides)
                ring.append(bm.verts.new(pt + (n_vec * math.cos(ang) + b_vec * math.sin(ang)) * rad))
            rings.append(ring)

        for r_i in range(len(rings) - 1):
            t0 = r_i / float(len(rings) - 1)
            t1 = (r_i + 1) / float(len(rings) - 1)
            for s in range(sides):
                sn = (s + 1) % sides
                try:
                    f = bm.faces.new((rings[r_i][s], rings[r_i][sn], rings[r_i + 1][sn], rings[r_i + 1][s]))
                except ValueError:
                    continue
                f.material_index = mat_idx
                f.smooth = True
                for lp, tv in zip(f.loops, (t0, t0, t1, t1)):
                    lp[attr_layer] = (tv, 0.5, 0.0, 1.0)

    def _leaf_basis(direction: Vector, pitch_deg: float, roll_deg: float) -> Tuple[Vector, Vector, Vector]:
        """Compute orthonormal (fwd, right, up) basis for a pitched/rolled 3D leaf or petal."""
        fwd_xy = Vector((direction.x, direction.y, 0.0))
        if fwd_xy.length < 1e-6:
            fwd_xy = Vector((0.0, 1.0, 0.0))
        fwd_xy.normalize()
        right0 = Vector((fwd_xy.y, -fwd_xy.x, 0.0)).normalized()
        p_rad = math.radians(pitch_deg)
        fwd = (fwd_xy * math.cos(p_rad) + Vector((0.0, 0.0, 1.0)) * math.sin(p_rad)).normalized()
        up0 = right0.cross(fwd).normalized()
        if up0.z < 0.0:
            right0 = -right0
            up0 = -up0
        r_rad = math.radians(roll_deg)
        right = (right0 * math.cos(r_rad) + up0 * math.sin(r_rad)).normalized()
        up = right.cross(fwd).normalized()
        return fwd, right, up

    def _add_sculpted_leaf(
        bm: bmesh.types.BMesh,
        attr_layer,
        base_pos: Vector,
        direction: Vector,
        length: float,
        width: float,
        mat_idx: int,
        arch_z: float = 0.025,
        v_fold: float = 0.012,
        pitch_deg: float = 28.0,
        roll_deg: float = 0.0,
        segs: int = 5,
        profile_power: float = 0.75,
        var_g: float = 0.5,
        rounded_tip: bool = False,
    ) -> None:
        """Build a 3D curved botanical leaf/lance/petal with central V-fold midrib & 3D camber."""
        fwd, right, up = _leaf_basis(direction, pitch_deg, roll_deg)

        rows: List[Tuple[bmesh.types.BMVert, bmesh.types.BMVert, bmesh.types.BMVert]] = []
        v_base = bm.verts.new(base_pos)
        for i in range(1, segs):
            t = i / float(segs)
            # Natural botanical ovate/lanceolate or rounded peach-petal silhouette profile
            if rounded_tip:
                w_prof = math.sin(math.pow(t, 0.48) * math.pi) ** 0.62
            else:
                w_prof = math.sin(math.pow(t, profile_power) * math.pi) ** 0.85
            hw = 0.5 * width * max(0.08, w_prof)
            droop = arch_z * math.sin(t * math.pi) - 0.16 * arch_z * (t * t)
            mid_p = base_pos + fwd * (t * length) + up * droop
            fold = v_fold * w_prof
            vl = bm.verts.new(mid_p - right * hw + up * fold)
            vc = bm.verts.new(mid_p - up * (fold * 0.35))
            vr = bm.verts.new(mid_p + right * hw + up * fold)
            rows.append((vl, vc, vr))
        v_tip = bm.verts.new(base_pos + fwd * length + up * (-0.12 * arch_z))

        def _add_face(vs, ts) -> None:
            try:
                f = bm.faces.new(vs)
            except ValueError:
                return
            f.material_index = mat_idx
            f.smooth = True
            for lp, tv in zip(f.loops, ts):
                lp[attr_layer] = (tv, var_g, 1.0, 1.0)

        t_first = 1.0 / float(segs)
        _add_face((v_base, rows[0][1], rows[0][0]), (0.0, t_first, t_first))
        _add_face((v_base, rows[0][2], rows[0][1]), (0.0, t_first, t_first))
        for i in range(len(rows) - 1):
            t0 = (i + 1) / float(segs)
            t1 = (i + 2) / float(segs)
            l0, c0, r0 = rows[i]
            l1, c1, r1 = rows[i + 1]
            _add_face((l0, c0, c1, l1), (t0, t0, t1, t1))
            _add_face((c0, r0, r1, c1), (t0, t0, t1, t1))
        t_last = (segs - 1) / float(segs)
        _add_face((rows[-1][0], rows[-1][1], v_tip), (t_last, t_last, 1.0))
        _add_face((rows[-1][1], rows[-1][2], v_tip), (t_last, t_last, 1.0))

    def _add_rounded_petal(
        bm: bmesh.types.BMesh,
        attr_layer,
        base_pos: Vector,
        direction: Vector,
        length: float,
        width: float,
        mat_idx: int,
        cup_z: float = 0.018,
        pitch_deg: float = 28.0,
        roll_deg: float = 0.0,
        var_g: float = 0.5,
    ) -> None:
        """Build a soft, organically rounded obovate 3D flower petal with a multi-vertex semicircular apex.

        Eliminates sharp pointed origami-starfish petal tips on peach blossoms and wildflowers.
        """
        fwd, right, up = _leaf_basis(direction, pitch_deg, roll_deg)

        # Soft obovate petal profile (narrow base claw -> broad full rounded belly -> semicircular tip)
        # 5 cross-columns per ring (far-left, mid-left, center, mid-right, far-right) for smooth cupped roundness
        ring_specs = (
            (0.08, 0.24, 0.00),
            (0.28, 0.62, 0.25),
            (0.52, 0.94, 0.55),
            (0.74, 1.00, 0.80),
            (0.90, 0.78, 0.92),
            (0.98, 0.42, 0.96),
        )
        col_u = (-1.0, -0.52, 0.0, 0.52, 1.0)
        v_base = bm.verts.new(base_pos)
        rows: List[List[bmesh.types.BMVert]] = []
        for t_len, w_fac, cup_fac in ring_specs:
            hw = 0.5 * width * w_fac
            row = []
            for cu in col_u:
                # Semicircular rounding pushes outer edges slightly back near the petal apex
                apex_back = (1.0 - math.sqrt(max(0.0, 1.0 - 0.85 * cu * cu))) * (0.14 * length * (t_len ** 2.0))
                local_t = max(0.04, t_len - apex_back / max(length, 1e-4))
                # Gentle 3D bowl cupping (edges lift softly upward relative to midrib)
                z_bowl = cup_z * (0.45 * cup_fac + 0.55 * (cu * cu) * w_fac)
                pt = base_pos + fwd * (local_t * length) + right * (cu * hw) + up * z_bowl
                row.append(bm.verts.new(pt))
            rows.append(row)

        def _face(vs, ts) -> None:
            try:
                f = bm.faces.new(vs)
            except ValueError:
                return
            f.material_index = mat_idx
            f.smooth = True
            for lp, tv in zip(f.loops, ts):
                lp[attr_layer] = (tv, var_g, 1.0, 1.0)

        # Base fan into first ring
        t0 = ring_specs[0][0]
        for ci in range(len(col_u) - 1):
            _face((v_base, rows[0][ci + 1], rows[0][ci]), (0.0, t0, t0))
        # Quad strips through rounded body & semicircular tip
        for ri in range(len(rows) - 1):
            ta = ring_specs[ri][0]
            tb = ring_specs[ri + 1][0]
            for ci in range(len(col_u) - 1):
                _face((rows[ri][ci], rows[ri][ci + 1], rows[ri + 1][ci + 1], rows[ri + 1][ci]), (ta, ta, tb, tb))

    def _add_blossom_3d(
        bm: bmesh.types.BMesh,
        attr_layer,
        center: Vector,
        radius: float,
        petal_mat: int,
        stamen_mat: int,
        rng: random.Random,
        n_petals: int = 5,
        tilt_deg: float = 28.0,
    ) -> None:
        """Build a soft, rounded 3D cupped flower blossom oriented toward the -35..-58 deg camera."""
        az0 = rng.uniform(0.0, math.tau)
        for p_i in range(n_petals):
            ang = az0 + p_i * (math.tau / float(n_petals)) + rng.uniform(-0.08, 0.08)
            p_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
            p_w_scale = 0.72 if n_petals <= 5 else (0.48 if n_petals >= 8 else 0.68)
            _add_rounded_petal(
                bm,
                attr_layer,
                center + p_dir * (radius * 0.12) + Vector((0, 0, (p_i % 2) * radius * 0.03)),
                p_dir,
                length=radius * rng.uniform(0.92, 1.08),
                width=radius * p_w_scale * rng.uniform(0.92, 1.06),
                mat_idx=petal_mat,
                cup_z=radius * 0.24,
                pitch_deg=tilt_deg + rng.uniform(-7.0, 9.0),
                roll_deg=rng.uniform(-9.0, 9.0),
                var_g=rng.uniform(0.2, 0.85),
            )
        # Sculpted golden stamen center dome + subtle stamen dots
        ret = bmesh.ops.create_icosphere(
            bm, subdivisions=1, radius=radius * 0.17, matrix=Matrix.Translation(center + Vector((0, 0, radius * 0.14)))
        )
        for v in ret["verts"]:
            for f in v.link_faces:
                f.material_index = stamen_mat
                f.smooth = True
                for lp in f.loops:
                    lp[attr_layer] = (0.5, 0.5, 0.3, 1.0)

    def _build_pine_scene(bm: bmesh.types.BMesh, attr_layer, rng: random.Random) -> List[Dict[str, object]]:
        """ART-004: 2x2 gnarled mountain pine boughs with radiating 3D needle fascicles (airy [28%, 48%])."""
        mats = [
            _create_pbr_bake_material("PineTwig", "#503B2C", "#6C523D", roughness=0.86, transmission=0.0, ao_distance=0.18),
            _create_pbr_bake_material("PineNeedleDark", "#254026", "#395D32", roughness=0.46, transmission=0.68, ao_distance=0.16),
            _create_pbr_bake_material("PineNeedleSun", "#2E4F2C", "#4A723B", roughness=0.42, transmission=0.76, ao_distance=0.16),
        ]
        quad_centers = ((-0.5, 0.5), (0.5, 0.5), (-0.5, -0.5), (0.5, -0.5))
        for q_idx, (qx, qy) in enumerate(quad_centers):
            # Central gnarled woody pine shoot anchored near bottom-center of quadrant
            base = Vector((qx + rng.uniform(-0.07, 0.07), qy - 0.41, 0.03))
            spine = [
                base,
                Vector((qx + rng.uniform(-0.06, 0.06), qy - 0.16, 0.07)),
                Vector((qx + rng.uniform(-0.06, 0.06), qy + 0.08, 0.11)),
                Vector((qx + rng.uniform(-0.05, 0.05), qy + 0.30, 0.14)),
            ]
            _add_tube_3d(bm, attr_layer, spine, [0.017, 0.013, 0.010, 0.0065], mat_idx=0, sides=7)

            # Wide-spreading woody sub-twigs distributing airy pine-needle fascicle rosettes across quadrant
            bud_sites: List[Tuple[Vector, float]] = [(spine[2], math.pi * 0.5), (spine[3], math.pi * 0.5)]
            sub_specs = (
                (0, -1.08, 0.36),
                (0, 1.05, 0.36),
                (1, -0.96, 0.37),
                (1, 0.94, 0.37),
                (2, -0.78, 0.34),
                (2, 0.76, 0.34),
                (2, -0.34, 0.25),
                (2, 0.34, 0.25),
                (3, -0.58, 0.24),
                (3, 0.56, 0.24),
            )
            for s_i, (anchor_i, ang_off, slen) in enumerate(sub_specs):
                orig = spine[anchor_i]
                az = math.pi * 0.5 + ang_off + rng.uniform(-0.10, 0.10)
                s_dir = Vector((math.cos(az), math.sin(az), 0.0))
                mid = orig + s_dir * (slen * 0.55) + Vector((0.0, 0.0, 0.03))
                tip = orig + s_dir * slen + Vector((0.0, 0.0, 0.05))
                for p in (mid, tip):
                    p.x = max(qx - 0.35, min(qx + 0.35, p.x))
                    p.y = max(qy - 0.35, min(qy + 0.35, p.y))
                _add_tube_3d(bm, attr_layer, [orig, mid, tip], [0.0095, 0.007, 0.0045], mat_idx=0, sides=6)
                bud_sites.append((mid, az))
                bud_sites.append((tip, az))

            # Radiating 3D pine-needle fascicles hitting ~36-42% airy fill with crisp internal sky-gap perforations
            for b_i, (bpos, baz) in enumerate(bud_sites):
                n_needles = 22 if b_i < 12 else 18
                for k in range(n_needles):
                    n_ang = baz + (k * math.tau / float(n_needles)) + rng.uniform(-0.12, 0.12)
                    n_len = rng.uniform(0.115, 0.165)
                    dx = math.cos(n_ang) * n_len
                    dy = math.sin(n_ang) * n_len
                    if abs((bpos.x + dx) - qx) > 0.455 or abs((bpos.y + dy) - qy) > 0.455:
                        n_len *= 0.65
                    n_dir = Vector((math.cos(n_ang), math.sin(n_ang), 0.0))
                    _add_sculpted_leaf(
                        bm,
                        attr_layer,
                        bpos + n_dir * 0.005 + Vector((0, 0, rng.uniform(-0.008, 0.018))),
                        n_dir,
                        length=n_len,
                        width=rng.uniform(0.015, 0.020),
                        mat_idx=2 if (k % 3 == 0) else 1,
                        arch_z=0.024,
                        v_fold=0.008,
                        pitch_deg=rng.uniform(20.0, 42.0),
                        roll_deg=rng.uniform(-16.0, 16.0),
                        segs=4,
                        profile_power=0.55,
                        var_g=rng.uniform(0.15, 0.85),
                    )
        return mats

    def _build_bamboo_scene(bm: bmesh.types.BMesh, attr_layer, rng: random.Random) -> List[Dict[str, object]]:
        """ART-005 (v0.1.4 PC-03): Pure 2x2 airy feathered lance-leaf bamboo sprays [24%, 36%] (culm separated to T_Bark_Bamboo_*)."""
        mats = [
            _create_pbr_bake_material("BambooBranch", "#4B6D34", "#698D46", roughness=0.60, transmission=0.0, ao_distance=0.14),
            _create_pbr_bake_material("BambooLeafDark", "#3B6B2E", "#659843", roughness=0.40, transmission=0.80, noise_scale=12.0, ao_distance=0.15),
            _create_pbr_bake_material("BambooLeafSun", "#4D823A", "#82B454", roughness=0.38, transmission=0.86, noise_scale=14.0, ao_distance=0.15),
        ]
        # 2x2 airy feathered bamboo lance-leaf spray quadrants (each hitting ~27-33% fill inside [24%, 36%] + >=14% sky-gap!)
        quad_centers = ((-0.5, 0.5), (0.5, 0.5), (-0.5, -0.5), (0.5, -0.5))
        for q_idx, (qx, qy) in enumerate(quad_centers):
            # Delicate arched bamboo branchlet anchored near bottom-left/bottom-center of each quadrant
            x_bias = -0.34 if (q_idx % 2 == 0) else -0.30
            y_bias = -0.36
            spine = [
                Vector((qx + x_bias, qy + y_bias, 0.03)),
                Vector((qx - 0.12 + rng.uniform(-0.04, 0.04), qy - 0.14 + rng.uniform(-0.04, 0.04), 0.07)),
                Vector((qx + 0.08 + rng.uniform(-0.04, 0.04), qy + 0.06 + rng.uniform(-0.04, 0.04), 0.11)),
                Vector((qx + 0.28 + rng.uniform(-0.04, 0.04), qy + 0.26 + rng.uniform(-0.04, 0.04), 0.13)),
            ]
            _add_tube_3d(bm, attr_layer, spine, [0.0085, 0.0068, 0.0052, 0.0036], mat_idx=0, sides=6)

            fan_sites: List[Tuple[Vector, float]] = [
                (spine[1], 0.85),
                (spine[2], 0.72),
                (spine[3], 0.64),
            ]
            sub_specs = (
                (0, 1.32, 0.32),
                (0, 0.42, 0.36),
                (0, -0.08, 0.34),
                (1, 1.48, 0.34),
                (1, 0.96, 0.30),
                (1, -0.18, 0.36),
                (2, 1.24, 0.30),
                (2, 0.44, 0.28),
                (2, -0.34, 0.32),
                (3, 1.05, 0.22),
                (3, 0.22, 0.24),
                (3, -0.42, 0.22),
            )
            for s_i, (a_i, ang_rad, slen) in enumerate(sub_specs):
                orig = spine[a_i]
                # Turn successive internode fans away from the central spine.
                az = ang_rad + rng.uniform(-0.14, 0.14) + (0.055 if s_i % 2 else -0.055)
                s_dir = Vector((math.cos(az), math.sin(az), 0.0))
                mid = orig + s_dir * (slen * 0.55) + Vector((0, 0, 0.02))
                tip = orig + s_dir * slen + Vector((0, 0, 0.035))
                for p in (mid, tip):
                    p.x = max(qx - 0.37, min(qx + 0.37, p.x))
                    p.y = max(qy - 0.37, min(qy + 0.37, p.y))
                _add_tube_3d(bm, attr_layer, [orig, mid, tip], [0.0054, 0.0038, 0.0026], mat_idx=0, sides=5)
                fan_sites.append((mid, az))
                fan_sites.append((tip, az))

            # Feathery palmate fans of 6-7 slender lanceolate bamboo leaves per twig node (~28-33% airy fill, >=15% sky-gap)
            for f_idx, (f_pos, base_ang) in enumerate(fan_sites):
                n_blades = 7 if (f_idx % 2 == 0) else 6
                for bi in range(n_blades):
                    spread = (bi - 0.5 * (n_blades - 1)) * 0.27 + rng.uniform(-0.05, 0.05)
                    ang = base_ang + spread
                    blen = rng.uniform(0.175, 0.235)
                    ex = f_pos.x + math.cos(ang) * blen
                    ey = f_pos.y + math.sin(ang) * blen
                    if abs(ex - qx) > 0.455 or abs(ey - qy) > 0.455:
                        blen *= 0.66
                    _add_sculpted_leaf(
                        bm,
                        attr_layer,
                        f_pos + Vector((0, 0, rng.uniform(-0.006, 0.015))),
                        Vector((math.cos(ang), math.sin(ang), 0.0)),
                        length=blen,
                        width=rng.uniform(0.027, 0.036),
                        mat_idx=2 if ((f_idx + bi) % 2 == 0) else 1,
                        arch_z=0.024,
                        v_fold=0.008,
                        pitch_deg=rng.uniform(20.0, 38.0),
                        roll_deg=rng.uniform(-14.0, 14.0),
                        segs=5,
                        profile_power=0.66,
                        var_g=rng.uniform(0.2, 0.85),
                    )
        return mats

    def _build_deciduous_scene(bm: bmesh.types.BMesh, attr_layer, rng: random.Random) -> List[Dict[str, object]]:
        """ART-003: 2x2 broad-leaf boughs (TL/TR/BL sunlit jade-olive; BR soft rounded blush-pink peach blossoms)."""
        mats = [
            _create_pbr_bake_material("DecidTwig", "#4E3A2B", "#6B523E", roughness=0.86, transmission=0.0, ao_distance=0.18),
            _create_pbr_bake_material("DecidLeafA", "#3F6B33", "#689848", roughness=0.48, transmission=0.76, ao_distance=0.18),
            _create_pbr_bake_material("DecidLeafB", "#4B7A3B", "#78A954", roughness=0.45, transmission=0.82, ao_distance=0.18),
            _create_pbr_bake_material("PeachPetalSoft", "#D68FA4", "#F4DCE3", roughness=0.44, transmission=0.86, ao_distance=0.14),
            _create_pbr_bake_material("PeachStamen", "#C98D3A", "#E3B962", roughness=0.58, transmission=0.25, ao_distance=0.12),
            _create_pbr_bake_material("PeachBud", "#C9758F", "#E6A8BC", roughness=0.48, transmission=0.76, ao_distance=0.12),
        ]
        quad_centers = ((-0.5, 0.5), (0.5, 0.5), (-0.5, -0.5), (0.5, -0.5))
        for q_idx, (qx, qy) in enumerate(quad_centers):
            is_blossom_quad = q_idx == 3  # BR = Spring Peach Blossom quadrant per ART_README.md §3.1
            base = Vector((qx + rng.uniform(-0.08, 0.08), qy - 0.42, 0.03))
            spine = [
                base,
                Vector((qx + rng.uniform(-0.09, 0.09), qy - 0.16, 0.07)),
                Vector((qx + rng.uniform(-0.09, 0.09), qy + 0.10, 0.11)),
                Vector((qx + rng.uniform(-0.08, 0.08), qy + 0.32, 0.14)),
            ]
            _add_tube_3d(bm, attr_layer, spine, [0.013, 0.010, 0.0075, 0.0048], mat_idx=0, sides=7)

            nodes: List[Tuple[Vector, float]] = [(spine[1], math.pi * 0.5), (spine[2], math.pi * 0.5), (spine[3], math.pi * 0.5)]
            sub_branches = (
                (0, -1.04, 0.35),
                (0, 1.02, 0.35),
                (0, -0.44, 0.27),
                (0, 0.48, 0.28),
                (1, -0.92, 0.36),
                (1, 0.90, 0.36),
                (1, -0.40, 0.27),
                (1, 0.42, 0.26),
                (2, -0.78, 0.33),
                (2, 0.72, 0.33),
                (3, -0.54, 0.24),
                (3, 0.50, 0.24),
            )
            for s_i, (a_i, ang_off, slen) in enumerate(sub_branches):
                orig = spine[a_i]
                az = math.pi * 0.5 + ang_off + rng.uniform(-0.14, 0.14)
                s_dir = Vector((math.cos(az), math.sin(az), 0.0))
                mid = orig + s_dir * (slen * 0.52) + Vector((rng.uniform(-0.02, 0.02), rng.uniform(-0.02, 0.02), 0.022))
                tip = orig + s_dir * slen + Vector((0, 0, 0.04))
                for p in (mid, tip):
                    p.x = max(qx - 0.37, min(qx + 0.37, p.x))
                    p.y = max(qy - 0.37, min(qy + 0.37, p.y))
                _add_tube_3d(bm, attr_layer, [orig, mid, tip], [0.0068, 0.0048, 0.0032], mat_idx=0, sides=6)
                nodes.append((mid, az))
                nodes.append((tip, az))

            if is_blossom_quad:
                # BR: Soft, rounded, organic 5-petal blush-pink peach blossoms clustered along delicate twigs!
                # Zero origami starfish spikes; crisp inter-cluster sky-gap apertures (~34-40% fill).
                for n_i, (npos, naz) in enumerate(nodes):
                    n_blooms = 2 if (n_i % 3 == 0) else (1 if (n_i % 2 == 0 or n_i < 12) else 0)
                    for b_k in range(n_blooms):
                        off_ang = naz + (0.62 if (n_i + b_k) % 2 == 0 else -0.62) + rng.uniform(-0.25, 0.25)
                        off_d = rng.uniform(0.022, 0.052) if b_k == 0 else rng.uniform(0.050, 0.088)
                        # Lift blossoms cleanly above leaf plane so green leaves never poke through pink petals
                        b_center = npos + Vector((math.cos(off_ang) * off_d, math.sin(off_ang) * off_d, 0.048 + b_k * 0.014))
                        b_center.x = max(qx - 0.37, min(qx + 0.37, b_center.x))
                        b_center.y = max(qy - 0.37, min(qy + 0.37, b_center.y))
                        rad = rng.uniform(0.058, 0.080) * (1.0 if b_k == 0 else 0.78)
                        _add_blossom_3d(bm, attr_layer, b_center, rad, petal_mat=3, stamen_mat=4, rng=rng, n_petals=5, tilt_deg=24.0)
                    # Occasional small plump pink peach flower bud tucked beside twig nodes
                    if n_i % 3 == 1:
                        bud_p = npos + Vector((math.cos(naz + 0.9) * 0.032, math.sin(naz + 0.9) * 0.032, 0.022))
                        bud_p.x = max(qx - 0.39, min(qx + 0.39, bud_p.x))
                        bud_p.y = max(qy - 0.39, min(qy + 0.39, bud_p.y))
                        ret = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.018, matrix=Matrix.Translation(bud_p))
                        for v in ret["verts"]:
                            for f in v.link_faces:
                                f.material_index = 5
                                f.smooth = True
                                for lp in f.loops:
                                    lp[attr_layer] = (0.45, 0.5, 1.0, 1.0)
                    # Delicate spring peach leaves scattered organically around blossoms
                    for li in range(4):
                        lang = naz + (li - 1.5) * 0.52 + rng.uniform(-0.18, 0.18)
                        llen = rng.uniform(0.095, 0.132)
                        if abs((npos.x + math.cos(lang) * llen) - qx) > 0.455 or abs((npos.y + math.sin(lang) * llen) - qy) > 0.455:
                            llen *= 0.68
                        _add_sculpted_leaf(
                            bm,
                            attr_layer,
                            npos + Vector((math.cos(lang) * 0.014, math.sin(lang) * 0.014, rng.uniform(-0.008, 0.008))),
                            Vector((math.cos(lang), math.sin(lang), 0.0)),
                            length=llen,
                            width=llen * 0.28,
                            mat_idx=2 if (li % 2 == 0) else 1,
                            arch_z=0.020,
                            v_fold=0.008,
                            pitch_deg=rng.uniform(20.0, 36.0),
                            roll_deg=rng.uniform(-16.0, 16.0),
                            segs=5,
                            profile_power=0.68,
                            var_g=rng.uniform(0.2, 0.8),
                        )
            else:
                # TL/TR/BL: Airy Jiangnan compound broad-leaf sprays (~34-40% fill, >=12% interior sky-gap at 2048px)
                for n_i, (npos, naz) in enumerate(nodes):
                    n_leaves = 7 if n_i < 16 else 6
                    for li in range(n_leaves):
                        ang = naz + (li - 0.5 * (n_leaves - 1)) * 0.46 + rng.uniform(-0.14, 0.14)
                        llen = rng.uniform(0.112, 0.152)
                        # Keep outer silhouettes full, taper crowded axial leaflets.
                        lw = llen * rng.uniform(0.32, 0.40)
                        if abs(li - 0.5 * (n_leaves - 1)) < 1.0:
                            lw *= 0.92
                        petiole = 0.014
                        if abs((npos.x + math.cos(ang) * (llen + petiole)) - qx) > 0.455 or abs((npos.y + math.sin(ang) * (llen + petiole)) - qy) > 0.455:
                            llen *= 0.70
                            lw *= 0.74
                        _add_sculpted_leaf(
                            bm,
                            attr_layer,
                            npos + Vector((math.cos(ang) * petiole, math.sin(ang) * petiole, rng.uniform(-0.008, 0.018))),
                            Vector((math.cos(ang), math.sin(ang), 0.0)),
                            length=llen,
                            width=lw,
                            mat_idx=2 if ((n_i + li) % 2 == 0) else 1,
                            arch_z=0.024,
                            v_fold=0.010,
                            pitch_deg=rng.uniform(20.0, 40.0),
                            roll_deg=rng.uniform(-18.0, 18.0),
                            segs=6,
                            profile_power=0.62,
                            var_g=rng.uniform(0.15, 0.85),
                        )
        return mats

    def _build_willow_scene(bm: bmesh.types.BMesh, attr_layer, rng: random.Random) -> List[Dict[str, object]]:
        """ART-016 (REM1): 4 organic asymmetric hanging willow tendril strips with feathered tips (ZERO herringbone!)."""
        # Natural sunlit Jiangnan willow jade-sage palette (avoiding harsh neon chartreuse!)
        mats = [
            _create_pbr_bake_material("WillowWand", "#554B34", "#706546", roughness=0.78, transmission=0.0, ao_distance=0.14),
            _create_pbr_bake_material("WillowLeafA", "#467032", "#6A9445", roughness=0.45, transmission=0.80, ao_distance=0.14),
            _create_pbr_bake_material("WillowLeafB", "#527E3A", "#7DA852", roughness=0.41, transmission=0.86, ao_distance=0.14),
            _create_pbr_bake_material("WillowTip", "#5E8B42", "#8AB45E", roughness=0.39, transmission=0.90, ao_distance=0.14),
        ]
        strip_xs = (-0.75, -0.25, 0.25, 0.75)

        def _populate_willow_tendril(
            pts: List[Vector],
            sx: float,
            r_top: float,
            r_bot: float,
            leaf_step_lo: float,
            leaf_step_hi: float,
            len_scale: float,
            is_sub: bool = False,
        ) -> None:
            n_pts = len(pts)
            rads = [r_top + (r_bot - r_top) * (k / float(max(1, n_pts - 1))) for k in range(n_pts)]
            _add_tube_3d(bm, attr_layer, pts, rads, mat_idx=0, sides=5)

            # Walk cumulative arc length with randomized organic spacing (ZERO rhythmic herringbone pairs!)
            arc_lens = [0.0]
            for k in range(1, n_pts):
                arc_lens.append(arc_lens[-1] + (pts[k] - pts[k - 1]).length)
            total_l = max(arc_lens[-1], 1e-4)

            s_cur = rng.uniform(0.02, 0.07)
            leaf_idx = 0
            while s_cur < total_l - 0.015:
                t_along = s_cur / total_l
                # Find segment containing s_cur
                seg_i = 0
                for k in range(n_pts - 1):
                    if arc_lens[k + 1] >= s_cur:
                        seg_i = k
                        break
                seg_span = max(arc_lens[seg_i + 1] - arc_lens[seg_i], 1e-5)
                seg_f = max(0.0, min(1.0, (s_cur - arc_lens[seg_i]) / seg_span))
                attach = pts[seg_i].lerp(pts[seg_i + 1], seg_f)
                tang = (pts[seg_i + 1] - pts[seg_i]).normalized()
                tang_ang = math.atan2(tang.y, tang.x)

                # Leaves hang steeply downward with gravity & delicate organic droop (NOT 45-deg geometric chevron V's!)
                # Occasional cluster of 1-2 overlapping slender leaves on one side, then gap on other side
                side = 1.0 if rng.random() < 0.5 else -1.0
                # Narrower hanging angle near bottom tips so tendrils feather into whisper-thin weeping tails
                angle_spread = rng.uniform(0.08, 0.34) * (1.0 - 0.45 * t_along)
                ang = tang_ang + side * angle_spread + rng.uniform(-0.08, 0.08)

                # Taper leaf length smoothly from fuller upper curtain -> delicate feathered bottom tip
                tip_taper = 1.0 - 0.38 * (t_along ** 1.40)
                llen = rng.uniform(0.135, 0.210) * len_scale * tip_taper
                lw = rng.uniform(0.020, 0.030) * (0.92 if is_sub else 1.0) * (1.0 - 0.26 * t_along)

                # Keep strictly inside the strip's 0.50-wide column & safe 2 px gutter
                if abs((attach.x + math.cos(ang) * llen) - sx) > 0.232:
                    ang = -math.pi * 0.5 + side * 0.08
                if attach.y + math.sin(ang) * llen < -0.965:
                    llen = max(0.04, (-0.965 - attach.y) / min(-0.2, math.sin(ang)))

                mat_pick = 3 if (t_along > 0.65 and rng.random() < 0.55) else (2 if ((leaf_idx + int(s_cur * 20)) % 2 == 0) else 1)
                _add_sculpted_leaf(
                    bm,
                    attr_layer,
                    attach + Vector((0.0, 0.0, rng.uniform(-0.008, 0.016))),
                    Vector((math.cos(ang), math.sin(ang), 0.0)),
                    length=llen,
                    width=lw,
                    mat_idx=mat_pick,
                    arch_z=0.016,
                    v_fold=0.005,
                    pitch_deg=rng.uniform(16.0, 34.0),
                    roll_deg=rng.uniform(-20.0, 20.0),
                    segs=5,
                    profile_power=0.58,
                    var_g=rng.uniform(0.10, 0.90),
                )
                # Sparse organic spacing widens gently toward feathered lower tips
                step_mult = 1.0 + 0.52 * (t_along ** 1.6)
                s_cur += rng.uniform(leaf_step_lo, leaf_step_hi) * step_mult
                leaf_idx += 1

        for s_idx, sx in enumerate(strip_xs):
            # Asymmetric organic cluster offsets + dramatically staggered hanging lengths (ZERO flat apron edge!)
            # 9 varied-length primary weeping stems hitting ~32-38% fill inside [26%, 44%] with >= 14% sky-gap
            wand_profiles = (
                (-0.184 + rng.uniform(-0.014, 0.014), rng.uniform(-0.56, -0.30), 0.94),
                (-0.140 + rng.uniform(-0.016, 0.016), rng.uniform(-0.88, -0.68), 1.04),
                (-0.088 + rng.uniform(-0.018, 0.016), rng.uniform(-0.95, -0.82), 1.08),
                (-0.042 + rng.uniform(-0.018, 0.018), rng.uniform(-0.68, -0.44), 0.98),
                ( 0.006 + rng.uniform(-0.018, 0.018), rng.uniform(-0.96, -0.84), 1.10),
                ( 0.056 + rng.uniform(-0.018, 0.018), rng.uniform(-0.76, -0.52), 1.00),
                ( 0.106 + rng.uniform(-0.018, 0.016), rng.uniform(-0.94, -0.76), 1.06),
                ( 0.152 + rng.uniform(-0.016, 0.014), rng.uniform(-0.78, -0.54), 0.98),
                ( 0.190 + rng.uniform(-0.012, 0.012), rng.uniform(-0.50, -0.24), 0.90),
            )
            rot = (s_idx * 2) % len(wand_profiles)
            for w_i in range(len(wand_profiles)):
                base_dx, y_bot, l_sc = wand_profiles[(w_i + rot) % len(wand_profiles)]
                x0 = sx + base_dx
                sway_a = rng.uniform(0.016, 0.040) * (1.0 if (w_i + s_idx) % 2 == 0 else -1.0)
                sway_ph = rng.uniform(0.0, math.tau)
                # Splay neighbouring curtains without changing the four strip gutters.
                drift_x = rng.uniform(-0.040, 0.040) + 0.085 * base_dx
                n_steps = 14
                pts: List[Vector] = []
                for k in range(n_steps):
                    tk = k / float(n_steps - 1)
                    wy = 0.96 + (y_bot - 0.96) * tk
                    wx = x0 + drift_x * (tk ** 1.3) + math.sin(tk * math.pi * rng.uniform(1.1, 1.8) + sway_ph) * sway_a * tk
                    wx = max(sx - 0.215, min(sx + 0.215, wx))
                    wz = 0.06 + math.sin(tk * math.pi) * 0.05 + (w_i % 3) * 0.016
                    pts.append(Vector((wx, wy, wz)))

                _populate_willow_tendril(
                    pts,
                    sx=sx,
                    r_top=0.0046,
                    r_bot=0.0018,
                    leaf_step_lo=0.024,
                    leaf_step_hi=0.056,
                    len_scale=l_sc,
                    is_sub=False,
                )

                # Spawn delicate forking sub-tendrils branching softly off upper/mid stem -> rich airy cascade!
                if w_i in (1, 2, 4, 6, 7):
                    fork_k = rng.randint(2, 6)
                    f0 = pts[fork_k]
                    f_side = 1.0 if ((w_i + s_idx) % 2 == 0) else -1.0
                    f_len = rng.uniform(0.36, 0.68)
                    f_dx = f_side * rng.uniform(0.040, 0.085)
                    sub_pts: List[Vector] = []
                    for sk in range(8):
                        ts = sk / 7.0
                        swx = max(sx - 0.215, min(sx + 0.215, f0.x + f_dx * (1.0 - (1.0 - ts) ** 1.7)))
                        swy = max(-0.94, f0.y - f_len * ts)
                        swz = f0.z + 0.018 * math.sin(ts * math.pi)
                        sub_pts.append(Vector((swx, swy, swz)))
                    _populate_willow_tendril(
                        sub_pts,
                        sx=sx,
                        r_top=0.0030,
                        r_bot=0.0014,
                        leaf_step_lo=0.028,
                        leaf_step_hi=0.064,
                        len_scale=l_sc * 0.88,
                        is_sub=True,
                    )
        return mats

    def _build_blossom_scene(bm: bmesh.types.BMesh, attr_layer, rng: random.Random) -> List[Dict[str, object]]:
        """ART-006 (REM1): Soft rounded 3D wildflower sprigs in loose asymmetric organic clusters (ZERO star discs!)."""
        mats = [
            _create_pbr_bake_material("WildStem", "#456430", "#5F833F", roughness=0.62, transmission=0.20, ao_distance=0.14),
            _create_pbr_bake_material("WildFoliage", "#3E6932", "#659146", roughness=0.48, transmission=0.78, ao_distance=0.16),
            _create_pbr_bake_material("DaisyCream", "#D2CBB6", "#E7E1CE", roughness=0.46, transmission=0.84, ao_distance=0.14),
            _create_pbr_bake_material("ButtercupGold", "#C8A03C", "#E2C360", roughness=0.42, transmission=0.84, ao_distance=0.14),
            _create_pbr_bake_material("AsterLilac", "#9281B4", "#B5A6D4", roughness=0.46, transmission=0.84, ao_distance=0.14),
            _create_pbr_bake_material("BlushPetal", "#D5ACB8", "#EACBD4", roughness=0.46, transmission=0.86, ao_distance=0.14),
            _create_pbr_bake_material("FlowerCenter", "#C48A2F", "#DFB14F", roughness=0.58, transmission=0.25, ao_distance=0.12),
        ]
        quad_configs = (
            (-0.5, 0.5, 2, 8),   # TL: Warm-cream meadow daisies (soft rounded petals)
            (0.5, 0.5, 3, 5),    # TR: Pale buttercup-gold florets (rounded 5-petal cups)
            (-0.5, -0.5, 4, 8),  # BL: Soft lavender-lilac mountain asters
            (0.5, -0.5, 5, 5),   # BR: Delicate blush-white & cream meadow sprigs
        )
        for q_idx, (qx, qy, petal_m, n_pet) in enumerate(quad_configs):
            # Asymmetric off-center organic sprig base (NOT a symmetrical circular cookie-cutter medallion!)
            hub = Vector((qx + rng.uniform(-0.08, 0.08), qy - 0.14 + rng.uniform(-0.05, 0.05), 0.02))
            # Graceful narrow curved basal meadow leaves radiating asymmetrically (~22-28% wildflower fill)
            n_leaves = 20
            for li in range(n_leaves):
                lang = li * (math.tau / float(n_leaves)) + rng.uniform(-0.24, 0.24)
                llen = rng.uniform(0.22, 0.38)
                if abs((hub.x + math.cos(lang) * llen) - qx) > 0.44 or abs((hub.y + math.sin(lang) * llen) - qy) > 0.44:
                    llen *= 0.65
                _add_sculpted_leaf(
                    bm,
                    attr_layer,
                    hub + Vector((math.cos(lang) * 0.02, math.sin(lang) * 0.02, rng.uniform(0.0, 0.025))),
                    Vector((math.cos(lang), math.sin(lang), 0.0)),
                    length=llen,
                    width=rng.uniform(0.036, 0.056),
                    mat_idx=1,
                    arch_z=0.032,
                    v_fold=0.008,
                    pitch_deg=rng.uniform(22.0, 42.0),
                    roll_deg=rng.uniform(-14.0, 14.0),
                    segs=5,
                    profile_power=0.68,
                    var_g=rng.uniform(0.2, 0.85),
                )
            # 12 loose, varied-size asymmetric wildflower florets on graceful curving stems (ZERO uniform ring!)
            bloom_offsets = (
                (-0.06,  0.10, 0.17, 0.098),
                ( 0.14,  0.22, 0.16, 0.086),
                (-0.22,  0.20, 0.15, 0.080),
                ( 0.26,  0.04, 0.14, 0.088),
                (-0.26, -0.02, 0.14, 0.076),
                ( 0.04,  0.32, 0.14, 0.072),
                (-0.14, -0.20, 0.13, 0.084),
                ( 0.20, -0.18, 0.13, 0.074),
                (-0.04,  0.24, 0.15, 0.068),
                ( 0.28,  0.22, 0.13, 0.068),
                (-0.28, -0.22, 0.12, 0.070),
                ( 0.02, -0.28, 0.12, 0.072),
            )
            for b_i, (bx, by, bz, brad) in enumerate(bloom_offsets):
                # Rotate offsets asymmetrically per quadrant so every quadrant has an organic broken contour
                rot_a = q_idx * 1.15
                rx = bx * math.cos(rot_a) - by * math.sin(rot_a)
                ry = bx * math.sin(rot_a) + by * math.cos(rot_a)
                bpos = Vector((
                    max(qx - 0.36, min(qx + 0.36, qx + rx + rng.uniform(-0.035, 0.035))),
                    max(qy - 0.36, min(qy + 0.36, qy + ry + rng.uniform(-0.035, 0.035))),
                    bz,
                ))
                mid = hub.lerp(bpos, 0.52) + Vector((rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), 0.03))
                _add_tube_3d(bm, attr_layer, [hub, mid, bpos], [0.0052, 0.0038, 0.0026], mat_idx=0, sides=5)
                _add_blossom_3d(bm, attr_layer, bpos, brad * rng.uniform(0.85, 1.12), petal_m, 6, rng, n_petals=n_pet, tilt_deg=26.0)
        return mats

    def _build_aquatic_scene(bm: bmesh.types.BMesh, attr_layer, rng: random.Random) -> List[Dict[str, object]]:
        """ART-018: 2x2 cupped floating water-lily pads (TL), cupped ivory-blush lotus blooms (TR), shallow rushes (BL/BR)."""
        mats = [
            _create_pbr_bake_material("LilyPadDark", "#335B2B", "#4F7D3B", roughness=0.38, transmission=0.68, noise_scale=16.0, ao_distance=0.14),
            _create_pbr_bake_material("LilyPadRim", "#446D33", "#648F44", roughness=0.42, transmission=0.72, noise_scale=18.0, ao_distance=0.14),
            _create_pbr_bake_material("LotusPetal", "#DFC6CC", "#EEDCE1", roughness=0.42, transmission=0.84, noise_scale=14.0, ao_distance=0.12),
            _create_pbr_bake_material("LotusStamen", "#CFA13D", "#E4C15E", roughness=0.56, transmission=0.30, noise_scale=22.0, ao_distance=0.10),
            _create_pbr_bake_material("RushBladeA", "#30522A", "#4D7339", roughness=0.48, transmission=0.70, noise_scale=16.0, ao_distance=0.14),
            _create_pbr_bake_material("RushBladeB", "#3C6231", "#5E8643", roughness=0.44, transmission=0.76, noise_scale=18.0, ao_distance=0.14),
        ]

        def _add_notched_lily_pad(center: Vector, radius: float, notch_ang: float, mat_idx: int) -> None:
            """Build a 3D cupped notched water-lily pad with subtle radial veins and upturned rim."""
            n_ang = 26
            n_rad = 4
            gap_half = 0.24  # Crisp iconic V-notch
            ring_verts: List[List[bmesh.types.BMVert]] = []
            c_vert = bm.verts.new(center + Vector((0.0, 0.0, 0.008)))
            for ir in range(1, n_rad + 1):
                tr = ir / float(n_rad)
                row = []
                for ia in range(n_ang + 1):
                    ta = ia / float(n_ang)
                    ang = notch_ang + gap_half + ta * (math.tau - 2.0 * gap_half)
                    wob = 1.0 + 0.04 * math.sin(ang * 5.0 + radius * 11.0) + 0.025 * math.cos(ang * 9.0)
                    rr = radius * tr * wob
                    vein = 0.0045 * (math.sin(ang * 14.0) ** 2) * tr * (1.0 - 0.4 * tr)
                    cup = 0.018 * (tr ** 2.6)  # Gently cupped floating rim
                    pt = center + Vector((math.cos(ang) * rr, math.sin(ang) * rr, cup + vein))
                    row.append(bm.verts.new(pt))
                ring_verts.append(row)

            for ia in range(n_ang):
                try:
                    f = bm.faces.new((c_vert, ring_verts[0][ia], ring_verts[0][ia + 1]))
                    f.material_index = mat_idx
                    f.smooth = True
                    for lp, tv in zip(f.loops, (0.1, 0.3, 0.3)):
                        lp[attr_layer] = (tv, 0.5, 1.0, 1.0)
                except ValueError:
                    pass
            for ir in range(n_rad - 1):
                t0 = (ir + 1) / float(n_rad)
                t1 = (ir + 2) / float(n_rad)
                for ia in range(n_ang):
                    try:
                        f = bm.faces.new((ring_verts[ir][ia], ring_verts[ir + 1][ia], ring_verts[ir + 1][ia + 1], ring_verts[ir][ia + 1]))
                        f.material_index = 1 if (ir == n_rad - 2) else mat_idx
                        f.smooth = True
                        for lp, tv in zip(f.loops, (t0, t1, t1, t0)):
                            lp[attr_layer] = (tv, 0.5, 1.0, 1.0)
                    except ValueError:
                        pass

        # TL quadrant (x in [-1, 0], y in [0, 1]): 3 varied notched water-lily pads
        _add_notched_lily_pad(Vector((-0.66, 0.66, 0.02)), 0.25, 0.85, 0)
        _add_notched_lily_pad(Vector((-0.26, 0.62, 0.03)), 0.21, 3.65, 0)
        _add_notched_lily_pad(Vector((-0.46, 0.26, 0.025)), 0.22, -1.20, 0)

        # TR quadrant (x in [0, 1], y in [0, 1]): Two distinct cupped ivory-blush lotus blooms on small pads
        # Placed cleanly inside UV_LILY_BLOOM_1 ([0.516..0.784]x[0.696..0.956]) and UV_LILY_BLOOM_2 ([0.723..0.983]x[0.545..0.826])
        for b_cx, b_cy, pad_r, bloom_r, notch_a in (
            (0.28, 0.68, 0.20, 0.145, 2.50),
            (0.70, 0.36, 0.20, 0.140, -0.75),
        ):
            _add_notched_lily_pad(Vector((b_cx, b_cy, 0.02)), pad_r, notch_a, 0)
            # Outer ring (8 cupped petals) + inner ring (6 upright petals) + golden stamen crown
            _add_blossom_3d(bm, attr_layer, Vector((b_cx, b_cy, 0.055)), bloom_r, 2, 3, rng, n_petals=8, tilt_deg=32.0)
            _add_blossom_3d(bm, attr_layer, Vector((b_cx, b_cy, 0.080)), bloom_r * 0.66, 2, 3, rng, n_petals=6, tilt_deg=54.0)

        # BL & BR quadrants (y in [-1, 0]): Two lush fanned shallow-water dark-olive rush tufts (bottom-rooted!)
        for q_idx, qx in enumerate((-0.5, 0.5)):
            n_blades = 26
            for bi in range(n_blades):
                t = bi / float(n_blades - 1)
                bx = qx + (t - 0.5) * 0.56 + rng.uniform(-0.025, 0.025)
                by = -0.94 + rng.uniform(0.0, 0.05)
                fan_ang = math.pi * 0.5 + (t - 0.5) * 0.88 + rng.uniform(-0.10, 0.10)
                blen = rng.uniform(0.56, 0.84) * (1.0 - 0.24 * abs(t - 0.5) * 2.0)
                ex = bx + math.cos(fan_ang) * blen
                ey = by + math.sin(fan_ang) * blen
                if abs(ex - qx) > 0.44 or ey > -0.05:
                    blen *= 0.72
                _add_sculpted_leaf(
                    bm,
                    attr_layer,
                    Vector((bx, by, 0.02 + (bi % 4) * 0.015)),
                    Vector((math.cos(fan_ang), math.sin(fan_ang), 0.0)),
                    length=blen,
                    width=rng.uniform(0.026, 0.040),
                    mat_idx=5 if (bi % 2 == 0) else 4,
                    arch_z=0.045,
                    v_fold=0.010,
                    pitch_deg=rng.uniform(14.0, 32.0),
                    roll_deg=rng.uniform(-12.0, 12.0),
                    segs=6,
                    profile_power=0.72,
                    var_g=rng.uniform(0.15, 0.85),
                )
        return mats

    def _build_arch_trim_scene(bm: bmesh.types.BMesh, attr_layer, rng: random.Random) -> List[Dict[str, object]]:
        """v0.2.0 Prep: Seamless horizontal-tiling Radiant Celestial Courts roof tile + limestone + carved timber relief."""
        mats = [
            _create_pbr_bake_material("RoofTileGrey", "#585E65", "#7B828A", roughness=0.56, transmission=0.0, noise_scale=22.0, ao_distance=0.14),
            _create_pbr_bake_material("EaveCapBronze", "#726A5A", "#938874", roughness=0.50, transmission=0.0, noise_scale=26.0, ao_distance=0.12),
            _create_pbr_bake_material("LimestoneAshlar", "#8A8478", "#ACA496", roughness=0.80, transmission=0.0, noise_scale=18.0, ao_distance=0.16),
            _create_pbr_bake_material("MortarGroove", "#58544D", "#6C675E", roughness=0.90, transmission=0.0, noise_scale=24.0, ao_distance=0.14),
            _create_pbr_bake_material("AgedTimber", "#5A4332", "#785B44", roughness=0.74, transmission=0.0, noise_scale=28.0, ao_distance=0.14),
            _create_pbr_bake_material("CinnabarAccent", "#88392D", "#A54A3B", roughness=0.52, transmission=0.0, noise_scale=20.0, ao_distance=0.12),
        ]

        def _add_beveled_block(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, bev: float, mat_i: int, var_r: float) -> None:
            bx0, bx1 = x0 + bev, x1 - bev
            by0, by1 = y0 + bev, y1 - bev
            if bx1 <= bx0 or by1 <= by0:
                return
            b_verts = [
                bm.verts.new(Vector((x0, y0, z0))),
                bm.verts.new(Vector((x1, y0, z0))),
                bm.verts.new(Vector((x1, y1, z0))),
                bm.verts.new(Vector((x0, y1, z0))),
            ]
            t_verts = [
                bm.verts.new(Vector((bx0, by0, z1))),
                bm.verts.new(Vector((bx1, by0, z1))),
                bm.verts.new(Vector((bx1, by1, z1))),
                bm.verts.new(Vector((bx0, by1, z1))),
            ]
            quads = [
                (t_verts[0], t_verts[1], t_verts[2], t_verts[3]),
                (b_verts[0], b_verts[1], t_verts[1], t_verts[0]),
                (b_verts[1], b_verts[2], t_verts[2], t_verts[1]),
                (b_verts[2], b_verts[3], t_verts[3], t_verts[2]),
                (b_verts[3], b_verts[0], t_verts[0], t_verts[3]),
            ]
            for q in quads:
                f = bm.faces.new(q)
                f.material_index = mat_i
                f.smooth = False
                for lp in f.loops:
                    lp[attr_layer] = (var_r, 0.5, 0.0, 1.0)

        # Full backplate mortar/recess plane covering [-1.05, +1.05] so zero background gaps exist
        bp = [
            bm.verts.new(Vector((-1.05, -1.05, 0.0))),
            bm.verts.new(Vector((1.05, -1.05, 0.0))),
            bm.verts.new(Vector((1.05, 1.05, 0.0))),
            bm.verts.new(Vector((-1.05, 1.05, 0.0))),
        ]
        fbp = bm.faces.new(bp)
        fbp.material_index = 3
        for lp in fbp.loops:
            lp[attr_layer] = (0.3, 0.5, 0.0, 1.0)

        # Band 1 (Top: Y in [0.10, +1.02]): Periodic Chinese curved grey roof tiles (8 seamless columns across X in [-1, +1])
        n_cols = 8
        col_w = 2.0 / float(n_cols)
        n_courses = 4
        course_h = 0.90 / float(n_courses)
        # Render extra ghost columns at -1 and +n_cols so X=-1 and X=+1 are 100% periodic seamless!
        for c_i in range(-1, n_cols + 1):
            cx_left = -1.0 + c_i * col_w
            # Periodic per-column tone using modulo n_cols
            col_tone = 0.25 + 0.55 * (((c_i % n_cols) * 37 % 11) / 10.0)
            for r_i in range(n_courses):
                ry0 = 0.12 + r_i * course_h
                ry1 = ry0 + course_h * 1.04
                # Concave pan tile (板瓦) + convex barrel ridge (筒瓦)
                nx_p, ny_p = 10, 6
                grid = []
                for iy in range(ny_p + 1):
                    ty = iy / float(ny_p)
                    wy = ry0 + (ry1 - ry0) * ty
                    # Overlapped shingle slope tilted toward -Y for -45 deg top-down catchlight
                    shingle_z = 0.035 + 0.042 * (1.0 - ty)
                    row = []
                    for ix in range(nx_p + 1):
                        tx = ix / float(nx_p)
                        wx = cx_left + col_w * tx
                        # Half-cylinder concave pan + convex ridge on edges (periodic at tx=0 and tx=1!)
                        wave = math.cos(tx * math.tau)
                        # Ridge peaks at edges (tx=0,1), concave trough in middle (tx=0.5)
                        profile_z = 0.042 * max(0.0, wave) ** 1.2 + 0.018 * (0.5 * wave + 0.5)
                        row.append(bm.verts.new(Vector((wx, wy, shingle_z + profile_z))))
                    grid.append(row)
                for iy in range(ny_p):
                    for ix in range(nx_p):
                        f = bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
                        f.material_index = 0
                        f.smooth = True
                        for lp in f.loops:
                            lp[attr_layer] = (col_tone, 0.5, 0.0, 1.0)
            # Sculpted circular eave drip cap (瓦当) along bottom ridge of roof band (Y = 0.13)
            cap_c = Vector((cx_left, 0.145, 0.085))
            ret = bmesh.ops.create_cone(
                bm,
                cap_ends=True,
                cap_tris=False,
                segments=16,
                radius1=0.052,
                radius2=0.036,
                depth=0.045,
                matrix=Matrix.Translation(cap_c),
            )
            for v in ret["verts"]:
                for f in v.link_faces:
                    f.material_index = 1
                    f.smooth = True
                    for lp in f.loops:
                        lp[attr_layer] = (0.65, 0.5, 0.0, 1.0)

        # Band 2 (Middle: Y in [-0.50, +0.08]): Periodic Jiangnan stratified limestone ashlar masonry (3 running-bond courses)
        stone_courses = (
            (0.08, -0.11, 5, 0.0),
            (-0.11, -0.30, 4, 0.5),
            (-0.30, -0.50, 5, 0.25),
        )
        for r_idx, (y_top, y_bot, n_blk, phase) in enumerate(stone_courses):
            bw = 2.0 / float(n_blk)
            for b_i in range(-1, n_blk + 2):
                bx0 = -1.0 + (b_i + phase) * bw + 0.008
                bx1 = -1.0 + (b_i + 1 + phase) * bw - 0.008
                tone = 0.22 + 0.62 * ((((b_i % n_blk) * 19 + r_idx * 7) % 13) / 12.0)
                z_top = 0.068 + 0.016 * (((b_i % n_blk) + r_idx) % 3)
                _add_beveled_block(bx0, bx1, y_bot + 0.008, y_top - 0.008, 0.01, z_top, 0.022, 2, tone)

        # Band 3 (Bottom: Y in [-1.02, -0.52]): Aged carved timber lintel, cinnabar trim & bracket blocks
        # Main horizontal timber beam (seamless across X)
        _add_beveled_block(-1.05, 1.05, -0.74, -0.53, 0.015, 0.078, 0.018, 4, 0.45)
        # Restrained cinnabar lacquer recessed molding strip
        _add_beveled_block(-1.05, 1.05, -0.82, -0.74, 0.015, 0.066, 0.012, 5, 0.55)
        # Lower timber rail + periodic carved dougong-inspired bracket blocks (4 periodic bays)
        _add_beveled_block(-1.05, 1.05, -1.02, -0.82, 0.015, 0.072, 0.016, 4, 0.60)
        n_bays = 4
        bay_w = 2.0 / float(n_bays)
        for bi in range(-1, n_bays + 1):
            bx = -1.0 + bi * bay_w
            _add_beveled_block(bx - 0.075, bx + 0.075, -0.98, -0.56, 0.065, 0.115, 0.018, 4, 0.72)
            _add_beveled_block(bx - 0.145, bx + 0.145, -0.70, -0.58, 0.072, 0.102, 0.014, 1, 0.60)

        return mats

    builders = {
        "pine": (_build_pine_scene, True),
        "bamboo": (_build_bamboo_scene, True),
        "deciduous": (_build_deciduous_scene, True),
        "willow": (_build_willow_scene, True),
        "wildflower": (_build_blossom_scene, True),
        "blossom": (_build_blossom_scene, True),
        "aquatic": (_build_aquatic_scene, True),
        "arch_trim": (_build_arch_trim_scene, False),
    }

    summary_manifest: Dict[str, Dict[str, object]] = {}
    all_keys = ALL_TARGETS + EXTRA_TARGETS

    for target_key in req_targets:
        builder_fn, is_cutout = builders[target_key]
        out_stem = TARGET_FILENAMES[target_key]
        res = max(256, res_override) if res_override > 0 else TARGET_DEFAULT_RES[target_key]
        target_out_dir = (out_dir / TARGET_STAGE_SUBDIR[target_key]) if (args.stage_mode and target_key in TARGET_STAGE_SUBDIR) else out_dir
        target_out_dir.mkdir(parents=True, exist_ok=True)
        # Deterministic per-target seed independent of --targets subset ordering
        target_seed_offset = all_keys.index(target_key) * 997
        rng = random.Random(int(args.seed) + target_seed_offset)

        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        dev_label, den_label = configure_cycles_oidn(
            scene,
            samples=samples,
            res_x=res,
            res_y=res,
            prefer_gpu=prefer_gpu,
            transparent_bounces=64,
        )
        scene.render.film_transparent = is_cutout
        scene.view_settings.view_transform = "Standard"
        scene.view_settings.look = "None"
        scene.view_settings.exposure = 0.0
        scene.view_settings.gamma = 1.0
        scene.render.image_settings.file_format = "OPEN_EXR"
        scene.render.image_settings.color_mode = "RGBA"
        scene.render.image_settings.color_depth = "32"

        # Neutral white world so AO raytracing has clean uniform skylight
        world = bpy.data.worlds.new("BakeWorld")
        scene.world = world
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
            bg.inputs["Strength"].default_value = 1.0

        # Build high-poly 3D scene geometry
        bm = bmesh.new()
        attr_layer = bm.loops.layers.color.new("BakeAttr")
        mat_specs = builder_fn(bm, attr_layer, rng)
        bm.normal_update()

        zs = [v.co.z for v in bm.verts]
        z_min = min(zs) if zs else 0.0
        z_max = max(zs) if zs else 0.25

        mesh = bpy.data.meshes.new(f"BakeMesh_{target_key}")
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

        obj = bpy.data.objects.new(f"BakeObj_{target_key}", mesh)
        bpy.context.collection.objects.link(obj)

        bl_mats: List[bpy.types.Material] = []
        for spec in mat_specs:
            m = bpy.data.materials.new(str(spec["name"]))
            obj.data.materials.append(m)
            bl_mats.append(m)

        # Top-down orthographic bake camera looking along -Z over exact [-1, +1] XY square
        cam_data = bpy.data.cameras.new("BakeOrthoCam")
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = 2.0
        cam_data.clip_start = 0.05
        cam_data.clip_end = 10.0
        cam_obj = bpy.data.objects.new("BakeOrthoCam", cam_data)
        cam_obj.location = (0.0, 0.0, 4.0)
        cam_obj.rotation_euler = (0.0, 0.0, 0.0)
        bpy.context.collection.objects.link(cam_obj)
        scene.camera = cam_obj

        def _render_pass_exr(pass_kind: str, pass_samples: int, use_oidn: bool) -> np.ndarray:
            for bl_mat, spec in zip(bl_mats, mat_specs):
                _configure_material_for_pass(bl_mat, spec, pass_kind, z_min, z_max)
            scene.cycles.samples = pass_samples
            scene.cycles.use_denoising = use_oidn
            if use_oidn:
                try:
                    scene.cycles.denoiser = "OPENIMAGEDENOISE"
                except Exception:
                    pass
            with tempfile.TemporaryDirectory() as tmpd:
                exr_path = Path(tmpd) / f"{pass_kind}.exr"
                scene.render.filepath = str(exr_path)
                bpy.ops.render.render(write_still=True)
                img = bpy.data.images.load(str(exr_path))
                try:
                    iw, ih = int(img.size[0]), int(img.size[1])
                    flat = np.empty(ih * iw * 4, dtype=np.float32)
                    img.pixels.foreach_get(flat)
                    arr = flat.reshape(ih, iw, 4)
                finally:
                    bpy.data.images.remove(img)
            return arr[::-1, :, :].copy()  # Flip bottom-left -> top-left image coordinates

        albedo_exr = _render_pass_exr("albedo", min(16, samples), use_oidn=False)
        normal_exr = _render_pass_exr("normal", 8, use_oidn=False)
        ormt_exr = _render_pass_exr("ormt", samples, use_oidn=True)
        height_exr = _render_pass_exr("height", 8, use_oidn=False)

        # Unpremultiply straight alpha for clean cutout edges
        alpha_f = np.clip(albedo_exr[..., 3], 0.0, 1.0)
        if is_cutout:
            # Strict alpha == 0 on 2 px outer gutter of all cutout atlases
            alpha_f[:2, :] = 0.0
            alpha_f[-2:, :] = 0.0
            alpha_f[:, :2] = 0.0
            alpha_f[:, -2:] = 0.0
            opaque_mask = alpha_f >= 0.5
        else:
            opaque_mask = np.ones(alpha_f.shape, dtype=bool)

        safe_a = np.where(alpha_f > 0.05, alpha_f, 1.0)[..., None]

        # 1. Delighted BaseColor _D.png
        albedo_lin = np.where((alpha_f > 0.05)[..., None], albedo_exr[..., :3] / safe_a, 0.0)
        d_rgb = linear_to_srgb_u8(albedo_lin)
        d_rgb = enforce_dielectric_bounds(d_rgb, opaque_mask)
        if is_cutout:
            d_rgb = dilate_rgb_into_transparent(d_rgb, opaque_mask, iterations=22)
            a_u8 = np.clip(np.rint(alpha_f * 255.0), 0, 255).astype(np.uint8)
            d_out = np.concatenate([d_rgb, a_u8[..., None]], axis=-1)
        else:
            d_out = d_rgb
        save_png(target_out_dir / f"{out_stem}_D.png", d_out, srgb=True)

        # 2. 3D Tangent-Space DirectX (-Y) Normal _N.png (dilated, then re-normalized to exact unit length!)
        n_raw = np.where(
            (alpha_f > 0.05)[..., None],
            normal_exr[..., :3] / safe_a,
            np.array([0.5, 0.5, 1.0], dtype=np.float32),
        )
        n_vec = n_raw * 2.0 - 1.0
        n_vec[..., 2] = np.maximum(n_vec[..., 2], 0.15)
        n_len = np.sqrt(np.sum(n_vec * n_vec, axis=-1, keepdims=True) + 1e-12)
        n_vec /= n_len
        n_u8 = np.clip(np.rint((n_vec * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
        if is_cutout:
            n_u8 = dilate_rgb_into_transparent(
                n_u8,
                opaque_mask,
                iterations=10,
                fallback_rgb=(128, 128, 255),
                use_fallback_for_far=True,
            )
            # Re-normalize all pixels (incl. dilated edge band & flat gutter) to exact unit length
            n_post = (n_u8.astype(np.float32) / 255.0) * 2.0 - 1.0
            n_post[..., 2] = np.maximum(n_post[..., 2], 0.15)
            n_post /= np.sqrt(np.sum(n_post * n_post, axis=-1, keepdims=True) + 1e-12)
            n_u8 = np.clip(np.rint((n_post * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
        save_png(target_out_dir / f"{out_stem}_N.png", n_u8, srgb=False)

        # 3. _ORM.png (R=OIDN Cycles AO, G=Roughness, B=Lamina Transmission on cutouts / 0 on dielectrics)
        ormt_raw = np.where(
            (alpha_f > 0.05)[..., None],
            ormt_exr[..., :3] / safe_a,
            np.array([1.0, 0.65, 0.0], dtype=np.float32),
        )
        ao_f = np.clip(ormt_raw[..., 0], 0.25, 1.0)
        rough_f = np.clip(ormt_raw[..., 1], 0.15, 0.96)
        trans_f = np.clip(ormt_raw[..., 2], 0.0, 1.0) if is_cutout else np.zeros_like(ao_f)

        orm_u8 = np.stack(
            [
                np.clip(np.rint(ao_f * 255.0), 0, 255),
                np.clip(np.rint(rough_f * 255.0), 0, 255),
                np.clip(np.rint(trans_f * 255.0), 0, 255),
            ],
            axis=-1,
        ).astype(np.uint8)
        if is_cutout:
            orm_u8 = dilate_rgb_into_transparent(orm_u8, opaque_mask, iterations=12, fallback_rgb=(255, 150, 0))
        save_png(target_out_dir / f"{out_stem}_ORM.png", orm_u8, srgb=False)

        # 4. Non-contracted diagnostics (_T, _H16, 5-panel preview) go strictly to preview_dir (never polluting Staging!)
        t_u8 = np.clip(np.rint(np.where(opaque_mask, trans_f, 0.0) * 255.0), 0, 255).astype(np.uint8)
        save_png(preview_dir / f"{out_stem}_T.png", t_u8, srgb=False)

        h_raw = np.where(alpha_f > 0.05, height_exr[..., 0] / safe_a[..., 0], 0.0)
        h16_u16 = np.clip(np.rint(np.clip(h_raw, 0.0, 1.0) * 65535.0), 0, 65535).astype(np.uint16)
        save_png(preview_dir / f"{out_stem}_H16.png", h16_u16, srgb=False)

        preview = build_five_panel_preview(d_out, n_u8, orm_u8, t_u8, h16_u16, is_cutout=is_cutout)
        save_png(preview_dir / f"{out_stem}_preview.png", preview, srgb=True)

        op_pct = float(opaque_mask.mean() * 100.0)
        lum = 0.2126 * d_out[..., 0] + 0.7152 * d_out[..., 1] + 0.0722 * d_out[..., 2]
        op_lum = lum[opaque_mask] if np.any(opaque_mask) else lum.ravel()
        p05 = float(np.percentile(op_lum, 5.0))
        p95 = float(np.percentile(op_lum, 95.0))
        mean_nb = float(n_u8[..., 2].mean() / 255.0)
        summary_manifest[target_key] = {
            "stem": out_stem,
            "res": res,
            "samples": samples,
            "device": dev_label,
            "denoiser": den_label,
            "is_cutout": is_cutout,
            "opaque_pct": round(op_pct, 2),
            "p05_srgb": round(p05, 1),
            "p95_srgb": round(p95, 1),
            "normal_mean_b": round(mean_nb, 3),
        }
        print(
            f"[BAKE] {out_stem} ({res}x{res}, {dev_label}, {den_label}): "
            f"fill={op_pct:.1f}% p05={p05:.1f} p95={p95:.1f} mean_N.B={mean_nb:.3f}"
        )

    (preview_dir / "bake_manifest.json").write_text(json.dumps(summary_manifest, indent=2), encoding="utf-8")
    return 0


# ---------------------------------------------------------------------------
# Host Python Wrapper (invokes BLENDER_BIN + runs strict LINT-ART-03/04 check)
# ---------------------------------------------------------------------------


def _validate_baked_outputs(
    repo_root: Path,
    out_dir: Path,
    preview_dir: Path,
    targets: Sequence[str],
    stage_mode: bool = False,
) -> int:
    """Validate newly baked outputs strictly against LINT-ART-03 & LINT-ART-04 (--allow-legacy-fill RETIRED)."""
    art_dir = repo_root / "tools" / "art"
    if str(art_dir) not in sys.path:
        sys.path.insert(0, str(art_dir))

    from PIL import Image
    from lint_art import (
        check_botanical_fill_array,
        check_dielectric_albedo_array,
        check_normal_map_array,
        check_seamless_tile_quality,
    )

    all_errs: List[str] = []
    print("\n=== Strict Cycles Bake Validation (LINT-ART-03 / LINT-ART-04) ===")
    for tkey in targets:
        stem = TARGET_FILENAMES[tkey]
        t_out = (out_dir / TARGET_STAGE_SUBDIR[tkey]) if (stage_mode and tkey in TARGET_STAGE_SUBDIR) else out_dir
        d_p = t_out / f"{stem}_D.png"
        n_p = t_out / f"{stem}_N.png"
        orm_p = t_out / f"{stem}_ORM.png"
        t_p = preview_dir / f"{stem}_T.png"
        h16_p = preview_dir / f"{stem}_H16.png"

        t_errs: List[str] = []
        for p in (d_p, n_p, orm_p, t_p, h16_p):
            if not p.is_file():
                t_errs.append(f"Missing baked output {p.name}")
        if t_errs:
            all_errs.extend(t_errs)
            print(f"[FAIL] {stem}: {'; '.join(t_errs)}")
            continue

        with Image.open(d_p) as im:
            arr_d = np.asarray(im)
        with Image.open(n_p) as im:
            arr_n = np.asarray(im)
        with Image.open(orm_p) as im:
            arr_orm = np.asarray(im)
        with Image.open(t_p) as im:
            arr_t = np.asarray(im)
        with Image.open(h16_p) as im:
            arr_h16 = np.asarray(im)

        # 16-bit height verification
        if arr_h16.ndim != 2 or (arr_h16.dtype != np.uint16 and int(arr_h16.max()) <= 255):
            t_errs.append(f"{h16_p.name}: Expected 16-bit grayscale heightmap (shape={arr_h16.shape}, max={int(arr_h16.max())})")

        # DirectX normal verification
        t_errs.extend(check_normal_map_array(arr_n, n_p.name))

        # Dielectric albedo bounds (p05 >= 32, p95 <= 238)
        d_errs, d_metrics = check_dielectric_albedo_array(arr_d, d_p.name, seamless_wrap=False, height_in_alpha=False)
        t_errs.extend(d_errs)

        # _ORM and _T sanity
        if arr_orm.ndim != 3 or arr_orm.shape[2] != 3:
            t_errs.append(f"{orm_p.name}: Expected 3-channel RGB _ORM")
        elif float(arr_orm[..., 0].std()) < 1.0:
            t_errs.append(f"{orm_p.name}: _ORM.R AO channel is flat/degenerate")

        note_parts = [f"p05={d_metrics.get('p05', 0):.1f}", f"p95={d_metrics.get('p95', 0):.1f}", f"N.B={arr_n[...,2].mean()/255.0:.3f}"]

        if tkey == "arch_trim":
            # Verify horizontal LR seamlessness + strict dielectric _ORM.B == 0
            s_errs, s_met = check_seamless_tile_quality(arr_d, d_p.name, seamless_4way=False, is_normal_map=False)
            t_errs.extend(s_errs)
            if int(arr_orm[..., 2].max()) != 0:
                t_errs.append(f"{orm_p.name}: Opaque dielectric arch_trim _ORM.B must be 0 (got {int(arr_orm[..., 2].max())})")
            note_parts.append(f"LR_RMSE={s_met.get('lr_rmse', 0):.2f}")
        elif tkey in ("pine", "bamboo", "deciduous", "willow"):
            # Strict airy fill window + >= 8% sky-gap aperture (--allow-legacy-fill RETIRED!)
            f_errs, f_note = check_botanical_fill_array(arr_d, tkey, rel_path=d_p.name)
            t_errs.extend(f_errs)
            if int(arr_orm[..., 2].max()) == 0 or int(arr_t.max()) == 0:
                t_errs.append(f"{t_p.name}: Botanical cutout missing non-zero leaf-lamina transmission")
            note_parts.append(f_note)
        else:
            # Wildflower / Aquatic cutouts: verify non-zero transmission and reasonable non-empty cutout fill
            fill_pct = float((arr_d[..., 3] >= 128).mean() * 100.0)
            if fill_pct < 15.0 or fill_pct > 65.0:
                t_errs.append(f"{d_p.name}: Cutout fill {fill_pct:.1f}% outside [15%, 65%]")
            if int(arr_orm[..., 2].max()) == 0 or int(arr_t.max()) == 0:
                t_errs.append(f"{t_p.name}: Botanical cutout missing non-zero leaf-lamina transmission")
            note_parts.append(f"fill={fill_pct:.1f}%")

        status = "PASS" if not t_errs else "FAIL"
        print(f"[{status}] {stem}: {' | '.join(note_parts)}")
        for err in t_errs:
            print(f"       - {err}")
        all_errs.extend(t_errs)

    print(f"Cycles Bake Validation Decision: {'PASS' if not all_errs else 'FAIL'} ({len(all_errs)} error(s))")
    return 0 if not all_errs else 1


def _run_wrapper() -> int:
    parser = argparse.ArgumentParser(
        description="Bake 3D-to-2D botanical & architectural trim atlases via headless Blender 5.2 Cycles (v0.1.4 PC-03)."
    )
    parser.add_argument("--targets", default=",".join(ALL_TARGETS), help="Comma-separated targets to bake")
    parser.add_argument("--output-dir", default="Staging/Textures", help="Output dir (default: Staging/Textures with --stage)")
    parser.add_argument("--preview-dir", default="Saved/Previews/DCC/Bakes", help="Preview/diagnostics dir (gitignored)")
    parser.add_argument("--stage", action="store_true", help="Route _D/_N/_ORM into Staging/Textures/{Foliage,Aquatic}/ at contracted resolutions")
    parser.add_argument("--res", type=int, default=0, help="Optional resolution override (0 = per-target contracted res: 2048 trees, 1024 wildflower/aquatic)")
    parser.add_argument("--samples", type=int, default=32, help="Cycles samples for OIDN AO pass (default: 32)")
    parser.add_argument("--seed", type=int, default=20260103, help="Deterministic RNG seed")
    parser.add_argument("--cpu", action="store_true", help="Force Cycles CPU instead of automatic GPU acceleration")
    parser.add_argument("--skip-validate", action="store_true", help="Skip post-bake LINT-ART-03/04 verification")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    env_local = _load_env_local(repo_root)
    blender_bin = os.environ.get("BLENDER_BIN") or env_local.get("BLENDER_BIN", "")
    if not blender_bin or not Path(blender_bin).is_file():
        print("ERROR: BLENDER_BIN not found in .env.local", file=sys.stderr)
        return 2

    is_win = blender_bin.lower().endswith(".exe")
    out_dir = Path(args.output_dir) if Path(args.output_dir).is_absolute() else (repo_root / args.output_dir)
    preview_dir = Path(args.preview_dir) if Path(args.preview_dir).is_absolute() else (repo_root / args.preview_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    preview_dir.mkdir(parents=True, exist_ok=True)
    stage_mode = bool(args.stage or out_dir.name == "Textures")
    targets = [t.strip().lower() for t in args.targets.split(",") if t.strip()]
    unknown = [t for t in targets if t not in TARGET_FILENAMES]
    if not targets or unknown:
        print(
            f"ERROR: Invalid bake target(s) {unknown or targets} (valid: {', '.join(ALL_TARGETS + EXTRA_TARGETS)})",
            file=sys.stderr,
        )
        return 2

    cmd = [
        blender_bin,
        "--background",
        "--factory-startup",
        "--python-exit-code",
        "1",
        "--python",
        _to_tool_path(Path(__file__), is_win),
        "--",
        "--targets",
        ",".join(targets),
        "--output-dir",
        _to_tool_path(out_dir, is_win),
        "--preview-dir",
        _to_tool_path(preview_dir, is_win),
        "--res",
        str(args.res),
        "--samples",
        str(args.samples),
        "--seed",
        str(args.seed),
    ]
    if stage_mode:
        cmd.append("--stage-mode")
    if args.cpu:
        cmd.append("--cpu")

    print(
        f"[BAKE] Launching Blender 5.2 Cycles 3D-to-2D baker "
        f"(targets={','.join(targets)}, stage={stage_mode}, res={args.res or 'contract'}, samples={args.samples}, seed={args.seed})..."
    )
    proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if proc.returncode != 0:
        print(proc.stdout, file=sys.stderr)
        print(proc.stderr, file=sys.stderr)
        return proc.returncode

    for line in proc.stdout.splitlines():
        if line.startswith("[BAKE]"):
            print(f"  {line}")

    if not args.skip_validate:
        return _validate_baked_outputs(repo_root, out_dir, preview_dir, targets, stage_mode=stage_mode)
    return 0


if __name__ == "__main__":
    if _is_inside_blender():
        raise SystemExit(_run_blender())
    raise SystemExit(_run_wrapper())
