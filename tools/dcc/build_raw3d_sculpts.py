#!/usr/bin/env python3
"""Headless Blender 5.2 deterministic high-poly Nanite karst rock & debris sculpt generator (v0.1.4 PC-02).

Generates voxel-remeshed, plane/fault-cleaved, multi-scale Jiangnan karst limestone and woodland
debris binary PLY sculpts under ``ArtSource/Raw3D/{Rocks,Debris}/`` consumed deterministically by
``tools/dcc/build_rocks.py`` and ``tools/dcc/build_woodland_debris.py`` (DEC-064, DEC-065):

  Rocks (ArtSource/Raw3D/Rocks/):
    - Raw_Rock_Cliff_01.ply   : ~240k-310k tris (<= 350,000), H=20.0m, R<=14.0m, tapered keel -3.2m
    - Raw_Rock_Cliff_02.ply   : ~200k-265k tris (<= 300,000), H=14.0m, R<=10.5m, tapered keel -2.4m
    - Raw_Rock_Boulder_01.ply : ~54k-72k tris   (<= 80,000),  H=3.2m,  R<=3.4m,  embed -0.65m
    - Raw_Rock_Boulder_02.ply : ~48k-62k tris   (<= 70,000),  H=1.9m,  R<=2.6m,  embed -0.58m
    - Raw_Rock_Scree_01.ply   : ~54k-72k tris   (<= 80,000),  H=3.5m,  R<=6.5m,  embed -0.75m
    - Raw_Rock_Scree_02.ply   : ~48k-62k tris   (<= 70,000),  H=2.2m,  R<=5.2m,  embed -0.60m

  Debris (ArtSource/Raw3D/Debris/):
    - Raw_Debris_FallenLog_01.ply     : ~22k-31k tris (<= 35,000), H=0.75m, R<=2.10m, embed -0.22m
    - Raw_Debris_GroundStone_01.ply   : ~18k-23k tris (<= 25,000), H=0.55m, R<=0.95m, embed -0.17m
    - Raw_Debris_CobbleScatter_01.ply : ~18k-23k tris (<= 25,000), H=0.28m, R<=1.35m, embed -0.12m
"""

from __future__ import annotations

import argparse
import math
import os
import random
import subprocess
import sys
from pathlib import Path
from typing import List, Sequence, Tuple

import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from dcc_env import load_env_local, to_tool_path  # noqa: E402


def _is_inside_blender() -> bool:
    try:
        import bpy  # noqa: F401
        return True
    except ImportError:
        return False


def _run_blender() -> int:
    import bmesh
    import bpy
    from mathutils import Vector

    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-root", required=True)
    parser.add_argument("--seed", type=int, default=20260104)
    parser.add_argument("--only", default="")
    args = parser.parse_args(argv)

    out_root = Path(args.output_root)
    rocks_dir = out_root / "Rocks"
    debris_dir = out_root / "Debris"
    rocks_dir.mkdir(parents=True, exist_ok=True)
    debris_dir.mkdir(parents=True, exist_ok=True)
    only_set = {tok.strip() for tok in args.only.split(",") if tok.strip()}

    def _reset_m() -> None:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        scene.unit_settings.system = "METRIC"
        scene.unit_settings.scale_length = 1.0

    def _voxel_remesh_and_decimate(
        obj: bpy.types.Object,
        voxel_size: float,
        target_tris: int,
        max_tris: int,
        adaptivity: float = 0.0,
    ) -> int:
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)

        rem = obj.modifiers.new(name="VoxelRemesh", type="REMESH")
        rem.mode = "VOXEL"
        rem.voxel_size = float(voxel_size)
        rem.adaptivity = float(adaptivity)
        rem.use_smooth_shade = False
        bpy.ops.object.modifier_apply(modifier=rem.name)

        tri = obj.modifiers.new(name="Triangulate", type="TRIANGULATE")
        tri.quad_method = "BEAUTY"
        bpy.ops.object.modifier_apply(modifier=tri.name)

        cur_tris = len(obj.data.polygons)
        if cur_tris > max_tris or (target_tris > 0 and cur_tris > int(target_tris * 1.12)):
            ratio = max(0.08, min(0.98, float(target_tris) / float(max(cur_tris, 1))))
            dec = obj.modifiers.new(name="Decimate", type="DECIMATE")
            dec.decimate_type = "COLLAPSE"
            dec.ratio = ratio
            dec.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier=dec.name)
            cur_tris = len(obj.data.polygons)
        return cur_tris

    def _export_ply(obj: bpy.types.Object, ply_path: Path) -> None:
        ply_path.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.wm.ply_export(
            filepath=str(ply_path),
            export_selected_objects=True,
            ascii_format=False,
            export_normals=True,
            export_uv=False,
            export_colors="NONE",
            export_triangulated_mesh=True,
            forward_axis="Y",
            up_axis="Z",
        )

    def _sculpt_karst_numpy(
        mesh: bpy.types.Mesh,
        height_m: float,
        max_radius_m: float,
        below_origin_m: float,
        seed: int,
        *,
        is_cliff: bool,
        is_boulder: bool = False,
        strata_strength: float = 1.0,
        cleave_planes: int = 10,
    ) -> None:
        """Vectorized multi-scale Jiangnan karst cleavage, vertical dissolution flutes & bedding strata."""
        n_verts = len(mesh.vertices)
        if n_verts == 0:
            return

        co = np.empty(n_verts * 3, dtype=np.float32)
        nrm = np.empty(n_verts * 3, dtype=np.float32)
        mesh.vertices.foreach_get("co", co)
        mesh.vertices.foreach_get("normal", nrm)
        p = co.reshape((n_verts, 3)).astype(np.float64)
        n = nrm.reshape((n_verts, 3)).astype(np.float64)
        n_len = np.linalg.norm(n, axis=1, keepdims=True)
        n = np.where(n_len > 1e-6, n / np.maximum(n_len, 1e-6), np.array([0.0, 0.0, 1.0]))

        rng = np.random.default_rng(seed)

        # Keep bottom bedrock keel smooth/rooted so there is zero flat hovering underside
        keel_mask = np.clip((p[:, 2] + below_origin_m) / max(below_origin_m * 0.35, 0.25), 0.0, 1.0)
        scale_ref = max(max_radius_m, 1.0)

        # 1. Tectonic oblique cleavage planes (planar shear & angular facet flattening -> ZERO blobby spheres!)
        for ci in range(cleave_planes):
            az = rng.uniform(0.0, math.tau)
            elev = rng.uniform(0.10, 0.58) if is_cliff else rng.uniform(0.18, 0.95)
            pn = np.array([math.cos(az) * math.cos(elev), math.sin(az) * math.cos(elev), math.sin(elev)])
            pn /= np.linalg.norm(pn)
            proj = p @ pn
            q_cut = np.quantile(proj, rng.uniform(0.76, 0.92) if is_cliff else rng.uniform(0.72, 0.90))
            excess = np.maximum(0.0, proj - q_cut)
            # Crisp planar rock shear with slight natural roughness along the cleavage plane
            plane_jitter = (
                0.015 * scale_ref * np.sin(p[:, 0] * 1.9 + p[:, 1] * 2.3 + ci)
                + 0.008 * scale_ref * np.cos(p[:, 2] * 3.1 - p[:, 0] * 2.7 + ci * 1.7)
            )
            flatten = excess * rng.uniform(0.68, 0.88) * keel_mask
            p -= pn[None, :] * np.maximum(0.0, flatten + np.where(excess > 0.0, plane_jitter * 0.25, 0.0))[:, None]

        # 2. Tilted Jiangnan karst sedimentary bedding shelves + recessed cleavage joints
        dip_x = rng.uniform(0.11, 0.21) * (1.0 if rng.random() > 0.5 else -1.0)
        dip_y = rng.uniform(0.07, 0.16) * (1.0 if rng.random() > 0.5 else -1.0)
        z_tilted = p[:, 2] + dip_x * p[:, 0] + dip_y * p[:, 1]
        r_xy = np.hypot(p[:, 0], p[:, 1])
        rx_dir = np.where(r_xy > 1e-4, p[:, 0] / np.maximum(r_xy, 1e-4), 1.0)
        ry_dir = np.where(r_xy > 1e-4, p[:, 1] / np.maximum(r_xy, 1e-4), 0.0)

        n_beds = 14 if is_cliff else 6
        bed_z = np.sort(rng.uniform(-below_origin_m * 0.4, height_m * 1.02, size=n_beds))
        bed_juts = rng.uniform(-0.36, 0.42, size=n_beds) * (scale_ref / 10.0) * strata_strength
        bed_w = rng.uniform(0.28, 0.65, size=n_beds) * max(height_m / 16.0, 0.18)

        strata_rad = np.zeros(n_verts, dtype=np.float64)
        joint_cut = np.zeros(n_verts, dtype=np.float64)
        for bz, bj, bw in zip(bed_z, bed_juts, bed_w):
            dz = z_tilted - bz
            t_s = np.clip(dz / max(bw, 0.06), 0.0, 1.0)
            strata_rad += bj * (t_s * t_s * (3.0 - 2.0 * t_s))
            joint_cut -= (0.15 * scale_ref / 10.0) * strata_strength * np.exp(-((dz / max(bw * 0.30, 0.04)) ** 2))

        p[:, 0] += rx_dir * (strata_rad + joint_cut) * keel_mask
        p[:, 1] += ry_dir * (strata_rad + joint_cut) * keel_mask

        # 3. Sharp multi-octave ridged karst fracture facets & vertical dissolution flutes (Rillenkarren)
        #    Using deterministic phase-randomized trigonometric ridged multifractal (zero smooth blobs!)
        def _ridged_field(coords: np.ndarray, freqs: Sequence[Tuple[float, float]], z_stretch: float = 1.0) -> np.ndarray:
            acc = np.zeros(coords.shape[0], dtype=np.float64)
            w_tot = 0.0
            for f_val, amp in freqs:
                dirs = rng.normal(size=(3, 3))
                dirs /= np.maximum(np.linalg.norm(dirs, axis=1, keepdims=True), 1e-6)
                ph = rng.uniform(0.0, math.tau, size=3)
                scaled = np.column_stack([coords[:, 0], coords[:, 1], coords[:, 2] * z_stretch]) * f_val
                wave = (
                    np.sin(scaled @ dirs[0] + ph[0])
                    + 0.72 * np.cos(scaled @ dirs[1] + ph[1])
                    + 0.55 * np.sin(scaled @ dirs[2] + ph[2])
                ) / 2.27
                # Sharp ridged fracture crest: 1 - |w| raised to crisp power
                ridge = (1.0 - np.abs(wave)) ** 1.45 - 0.42
                acc += amp * ridge
                w_tot += amp
            return acc / max(w_tot, 1e-6)

        inv_r = 1.0 / scale_ref
        macro_ridge = _ridged_field(p * inv_r, ((1.8, 0.52), (3.4, 0.32), (6.2, 0.16)), z_stretch=0.85)
        vert_flute = _ridged_field(p * inv_r, ((3.6, 0.45), (7.5, 0.35), (14.5, 0.20)), z_stretch=0.22)
        fine_crag = _ridged_field(p * inv_r, ((9.5, 0.50), (19.0, 0.32), (34.0, 0.18)), z_stretch=0.75)

        if is_cliff:
            disp = (macro_ridge * 0.095 + vert_flute * 0.052 + fine_crag * 0.018) * scale_ref * keel_mask
        elif is_boulder:
            disp = (macro_ridge * 0.085 + vert_flute * 0.032 + fine_crag * 0.016) * scale_ref * keel_mask
        else:
            disp = (macro_ridge * 0.075 + vert_flute * 0.028 + fine_crag * 0.015) * scale_ref * keel_mask

        p += n * disp[:, None]

        # 4. Enforce exact contracted height above origin, deep embedded base, and max_radius_m envelope
        z_lo = float(p[:, 2].min())
        z_hi = float(p[:, 2].max())
        z_sc = (height_m + below_origin_m) / max(z_hi - z_lo, 1e-4)
        p[:, 2] = -below_origin_m + (p[:, 2] - z_lo) * z_sc

        r_now = float(np.hypot(p[:, 0], p[:, 1]).max())
        if r_now > max_radius_m * 0.96:
            r_sc = (max_radius_m * 0.95) / r_now
            p[:, 0] *= r_sc
            p[:, 1] *= r_sc

        mesh.vertices.foreach_set("co", p.astype(np.float32).ravel())
        mesh.update()

    def _add_crag_block(
        bm: bmesh.types.BMesh,
        center_xy: Tuple[float, float],
        z_bot: float,
        z_top: float,
        rx: float,
        ry: float,
        yaw_rad: float,
        lean_xy: Tuple[float, float],
        tilt_xy: Tuple[float, float],
        sides: int,
        rng: random.Random,
        taper_keel: bool = True,
    ) -> None:
        """Build an angular stratified geological karst massif prism with deeply tapered bedrock keel."""
        cx, cy = center_xy
        cyaw, syaw = math.cos(yaw_rad), math.sin(yaw_rad)
        angles = sorted((math.tau * i / float(sides)) + rng.uniform(-0.18, 0.18) for i in range(sides))
        ribs = [rng.uniform(0.70, 1.28) * (1.0 + 0.16 * abs(math.cos(a))) for a in angles]
        if taper_keel:
            levels = [
                (0.00, 0.42, 0.38),
                (0.10, 0.78, 0.74),
                (0.20, 0.98, 0.95),
                (0.32, 1.04, 1.00),
                (0.48, 0.92, 0.86),
                (0.64, 0.80, 0.72),
                (0.80, 0.65, 0.54),
                (0.92, 0.48, 0.36),
                (1.00, 0.28, 0.18),
            ]
        else:
            levels = [
                (0.00, 0.86, 0.82),
                (0.22, 1.05, 1.00),
                (0.52, 0.94, 0.86),
                (0.78, 0.72, 0.60),
                (1.00, 0.36, 0.24),
            ]
        span_z = max(z_top - z_bot, 0.3)
        rings = []
        for li, (th, sx, sy) in enumerate(levels):
            lt = max(0.0, (th - 0.15) / 0.85) if taper_keel else th
            ox = cx + lean_xy[0] * (lt ** 1.15)
            oy = cy + lean_xy[1] * (lt ** 1.15)
            zb = z_bot + th * span_z
            jit = rng.uniform(0.92, 1.08) if (0.12 < th < 0.95) else 1.0
            ring = []
            for ang, rm in zip(angles, ribs):
                px = math.cos(ang) * rx * rm * sx * jit * rng.uniform(0.93, 1.07)
                py = math.sin(ang) * ry * rm * sy * jit * rng.uniform(0.93, 1.07)
                wx = ox + (px * cyaw - py * syaw)
                wy = oy + (px * syaw + py * cyaw)
                wz = z_bot if th == 0.0 else (zb + (px * tilt_xy[0] + py * tilt_xy[1]) * (0.2 + 0.8 * lt))
                ring.append(bm.verts.new(Vector((wx, wy, wz))))
            rings.append(ring)

        for ri in range(len(rings) - 1):
            for si in range(sides):
                sn = (si + 1) % sides
                try:
                    bm.faces.new((rings[ri][si], rings[ri][sn], rings[ri + 1][sn], rings[ri + 1][si]))
                except ValueError:
                    pass
        top_c = sum((v.co for v in rings[-1]), Vector()) / float(sides)
        top_c.z += 0.25 * (span_z / 16.0)
        vt = bm.verts.new(top_c)
        bot_c = sum((v.co for v in rings[0]), Vector()) / float(sides)
        bot_c.z = z_bot
        vb = bm.verts.new(bot_c)
        for si in range(sides):
            sn = (si + 1) % sides
            try:
                bm.faces.new((rings[-1][si], rings[-1][sn], vt))
                bm.faces.new((rings[0][sn], rings[0][si], vb))
            except ValueError:
                pass

    def _build_cliff(
        stem: str,
        height_m: float,
        max_radius_m: float,
        below_origin_m: float,
        aspect_xy: Tuple[float, float],
        voxel_size: float,
        target_tris: int,
        max_tris: int,
        seed: int,
    ) -> None:
        if only_set and stem not in only_set:
            return
        _reset_m()
        rng = random.Random(seed)
        bm = bmesh.new()
        yaw0 = rng.uniform(-0.50, 0.50)
        dip = Vector((math.cos(yaw0), math.sin(yaw0), 0.0))
        perp = Vector((-dip.y, dip.x, 0.0))

        # 6 interlocking stepped karst buttresses (primary cliff massif + 3 stepped shoulders + 2 lower talus spurs)
        massifs = [
            ((-dip.x * max_radius_m * 0.06, -dip.y * max_radius_m * 0.06), -below_origin_m, height_m * 1.02, 0.56, 0.48, yaw0, (dip.x * max_radius_m * 0.16, dip.y * max_radius_m * 0.16), (0.28, -0.18), 12),
            ((dip.x * max_radius_m * 0.26 + perp.x * max_radius_m * 0.16, dip.y * max_radius_m * 0.26 + perp.y * max_radius_m * 0.16), -below_origin_m * 0.96, height_m * 0.76, 0.46, 0.38, yaw0 + 0.62, (dip.x * max_radius_m * 0.14, dip.y * max_radius_m * 0.14), (-0.26, 0.20), 10),
            ((-dip.x * max_radius_m * 0.25 - perp.x * max_radius_m * 0.20, -dip.y * max_radius_m * 0.25 - perp.y * max_radius_m * 0.20), -below_origin_m * 0.94, height_m * 0.62, 0.44, 0.36, yaw0 - 0.78, (-perp.x * max_radius_m * 0.12, -perp.y * max_radius_m * 0.12), (0.24, 0.22), 10),
            ((perp.x * max_radius_m * 0.36 - dip.x * max_radius_m * 0.08, perp.y * max_radius_m * 0.36 - dip.y * max_radius_m * 0.08), -below_origin_m * 0.90, height_m * 0.44, 0.38, 0.30, yaw0 + 1.25, (perp.x * max_radius_m * 0.09, perp.y * max_radius_m * 0.09), (-0.22, -0.18), 9),
            ((-perp.x * max_radius_m * 0.32 + dip.x * max_radius_m * 0.22, -perp.y * max_radius_m * 0.32 + dip.y * max_radius_m * 0.22), -below_origin_m * 0.88, height_m * 0.34, 0.36, 0.28, yaw0 - 1.35, (dip.x * max_radius_m * 0.08, dip.y * max_radius_m * 0.08), (0.20, -0.22), 8),
            ((dip.x * max_radius_m * 0.38 - perp.x * max_radius_m * 0.24, dip.y * max_radius_m * 0.38 - perp.y * max_radius_m * 0.24), -below_origin_m * 0.86, height_m * 0.50, 0.32, 0.26, yaw0 + 2.05, (dip.x * max_radius_m * 0.10, -perp.y * max_radius_m * 0.06), (-0.18, 0.24), 8),
        ]
        for cxy, zb, zt, rxf, ryf, yw, ln, tl, sd in massifs:
            _add_crag_block(
                bm,
                cxy,
                zb,
                zt,
                max_radius_m * rxf * aspect_xy[0],
                max_radius_m * ryf * aspect_xy[1],
                yw,
                ln,
                tl,
                sd,
                rng,
                taper_keel=True,
            )

        mesh = bpy.data.meshes.new(stem)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(stem, mesh)
        bpy.context.collection.objects.link(obj)

        tris = _voxel_remesh_and_decimate(obj, voxel_size=voxel_size, target_tris=target_tris, max_tris=max_tris)
        _sculpt_karst_numpy(
            obj.data,
            height_m=height_m,
            max_radius_m=max_radius_m,
            below_origin_m=below_origin_m,
            seed=seed + 101,
            is_cliff=True,
            strata_strength=1.15,
            cleave_planes=12,
        )
        _export_ply(obj, rocks_dir / f"{stem}.ply")
        print(f"[RAW3D] Rocks/{stem}.ply: {tris:,} tris (H={height_m}m, R<={max_radius_m}m, embed=-{below_origin_m}m)")

    def _build_boulder(
        stem: str,
        height_m: float,
        max_radius_m: float,
        below_origin_m: float,
        voxel_size: float,
        target_tris: int,
        max_tris: int,
        seed: int,
    ) -> None:
        if only_set and stem not in only_set:
            return
        _reset_m()
        rng = random.Random(seed)
        bm = bmesh.new()
        yaw0 = rng.uniform(0.0, math.tau)
        # Main cleaved karst boulder + 2 fused shoulder lobes
        _add_crag_block(bm, (0.0, 0.0), -below_origin_m, height_m * 1.02, max_radius_m * 0.78, max_radius_m * 0.64, yaw0, (0.14, -0.08), (0.24, -0.18), 10, rng, taper_keel=False)
        _add_crag_block(bm, (max_radius_m * 0.24, -max_radius_m * 0.14), -below_origin_m * 0.95, height_m * 0.72, max_radius_m * 0.48, max_radius_m * 0.40, yaw0 + 0.95, (-0.08, 0.10), (-0.20, 0.16), 8, rng, taper_keel=False)
        _add_crag_block(bm, (-max_radius_m * 0.22, max_radius_m * 0.16), -below_origin_m * 0.92, height_m * 0.56, max_radius_m * 0.42, max_radius_m * 0.36, yaw0 - 1.15, (0.06, 0.08), (0.16, 0.18), 8, rng, taper_keel=False)

        mesh = bpy.data.meshes.new(stem)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(stem, mesh)
        bpy.context.collection.objects.link(obj)

        tris = _voxel_remesh_and_decimate(obj, voxel_size=voxel_size, target_tris=target_tris, max_tris=max_tris)
        _sculpt_karst_numpy(
            obj.data,
            height_m=height_m,
            max_radius_m=max_radius_m,
            below_origin_m=below_origin_m,
            seed=seed + 202,
            is_cliff=False,
            is_boulder=True,
            strata_strength=0.75,
            cleave_planes=11,
        )
        _export_ply(obj, rocks_dir / f"{stem}.ply")
        print(f"[RAW3D] Rocks/{stem}.ply: {tris:,} tris (H={height_m}m, R<={max_radius_m}m, embed=-{below_origin_m}m)")

    def _build_scree(
        stem: str,
        height_m: float,
        max_radius_m: float,
        below_origin_m: float,
        n_blocks: int,
        voxel_size: float,
        target_tris: int,
        max_tris: int,
        seed: int,
    ) -> None:
        if only_set and stem not in only_set:
            return
        _reset_m()
        rng = random.Random(seed)
        bm = bmesh.new()
        # Interlocking fractured talus/scree apron of angular tumbled karst blocks
        _add_crag_block(bm, (-max_radius_m * 0.10, -max_radius_m * 0.08), -below_origin_m, height_m * 1.02, max_radius_m * 0.44, max_radius_m * 0.36, rng.uniform(0, math.tau), (0.25, 0.12), (0.26, -0.18), 9, rng, taper_keel=False)
        for bi in range(n_blocks):
            ang = bi * (math.tau / float(n_blocks)) + rng.uniform(-0.28, 0.28)
            dist = max_radius_m * rng.uniform(0.24, 0.62)
            bh = height_m * rng.uniform(0.32, 0.78)
            brx = max_radius_m * rng.uniform(0.20, 0.34)
            bry = brx * rng.uniform(0.68, 0.92)
            _add_crag_block(
                bm,
                (math.cos(ang) * dist, math.sin(ang) * dist),
                -below_origin_m * rng.uniform(0.85, 1.0),
                bh,
                brx,
                bry,
                rng.uniform(0.0, math.tau),
                (math.cos(ang) * 0.18, math.sin(ang) * 0.18),
                (rng.uniform(-0.26, 0.26), rng.uniform(-0.26, 0.26)),
                8,
                rng,
                taper_keel=False,
            )

        mesh = bpy.data.meshes.new(stem)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(stem, mesh)
        bpy.context.collection.objects.link(obj)

        tris = _voxel_remesh_and_decimate(obj, voxel_size=voxel_size, target_tris=target_tris, max_tris=max_tris)
        _sculpt_karst_numpy(
            obj.data,
            height_m=height_m,
            max_radius_m=max_radius_m,
            below_origin_m=below_origin_m,
            seed=seed + 303,
            is_cliff=False,
            strata_strength=0.65,
            cleave_planes=10,
        )
        _export_ply(obj, rocks_dir / f"{stem}.ply")
        print(f"[RAW3D] Rocks/{stem}.ply: {tris:,} tris (H={height_m}m, R<={max_radius_m}m, embed=-{below_origin_m}m)")

    def _build_fallen_log_sculpt(seed: int) -> None:
        stem = "Raw_Debris_FallenLog_01"
        if only_set and stem not in only_set:
            return
        _reset_m()
        rng = random.Random(seed)
        height_m = 0.78
        max_radius_m = 2.04
        below_origin_m = 0.22

        bm = bmesh.new()
        n_rings = 32
        sides = 24
        log_len = 3.88
        rings = []
        centers = []
        for ri in range(n_rings):
            t = ri / float(n_rings - 1)
            x = (t - 0.5) * log_len
            yc = math.sin(t * math.pi * 1.15) * 0.24
            rb = 0.40 * (1.20 - 0.34 * t) + 0.14 * ((1.0 - t) ** 3.0)
            zc = 0.20 + 0.06 * math.sin(t * math.pi)
            centers.append(Vector((x, yc, zc)))
            ring = []
            for si in range(sides):
                ang = math.tau * si / float(sides)
                flute = (0.16 * ((1.0 - t) ** 2.4)) * math.cos(ang * 4.0)
                bark = 1.0 + flute + 0.08 * math.sin(ang * 5.0 + t * 7.0) + 0.04 * math.cos(ang * 9.0 - t * 12.0)
                ring.append(bm.verts.new(Vector((x, yc + math.cos(ang) * rb * bark, max(-below_origin_m, zc + math.sin(ang) * rb * bark)))))
            rings.append(ring)

        for ri in range(n_rings - 1):
            for si in range(sides):
                sn = (si + 1) % sides
                bm.faces.new((rings[ri][si], rings[ri + 1][si], rings[ri + 1][sn], rings[ri][sn]))
        for end_i, flip in ((0, True), (n_rings - 1, False)):
            ec = bm.verts.new(centers[end_i])
            for si in range(sides):
                sn = (si + 1) % sides
                tri = (rings[end_i][sn], rings[end_i][si], ec) if flip else (rings[end_i][si], rings[end_i][sn], ec)
                bm.faces.new(tri)

        # Two gnarled broken branch stubs
        for orig_i, d_vec, rads in (
            (10, Vector((0.52, 0.72, 0.56)), (0.19, 0.14, 0.10, 0.075)),
            (22, Vector((0.36, -0.52, 0.32)), (0.15, 0.11, 0.08)),
        ):
            o = centers[orig_i] + Vector((0.0, 0.0, 0.16))
            s_pts = [o + d_vec * (k / float(len(rads) - 1)) for k in range(len(rads))]
            s_rings = []
            tang = d_vec.normalized()
            n1 = tang.cross(Vector((0.0, 0.0, 1.0))).normalized()
            n2 = tang.cross(n1).normalized()
            for k, (pt, rad) in enumerate(zip(s_pts, rads)):
                sr = []
                for s in range(12):
                    a = math.tau * s / 12.0
                    sr.append(bm.verts.new(pt + (n1 * math.cos(a) + n2 * math.sin(a)) * rad))
                s_rings.append(sr)
            for k in range(len(s_rings) - 1):
                for s in range(12):
                    sn = (s + 1) % 12
                    bm.faces.new((s_rings[k][s], s_rings[k + 1][s], s_rings[k + 1][sn], s_rings[k][sn]))
            sc = bm.verts.new(s_pts[-1])
            for s in range(12):
                sn = (s + 1) % 12
                bm.faces.new((s_rings[-1][s], s_rings[-1][sn], sc))

        mesh = bpy.data.meshes.new(stem)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(stem, mesh)
        bpy.context.collection.objects.link(obj)

        tris = _voxel_remesh_and_decimate(obj, voxel_size=0.036, target_tris=27000, max_tris=33000)
        # Sculpt longitudinal weathered bark fissures & heartwood grain cracks
        n_v = len(obj.data.vertices)
        co = np.empty(n_v * 3, dtype=np.float32)
        nrm = np.empty(n_v * 3, dtype=np.float32)
        obj.data.vertices.foreach_get("co", co)
        obj.data.vertices.foreach_get("normal", nrm)
        p = co.reshape((n_v, 3)).astype(np.float64)
        n = nrm.reshape((n_v, 3)).astype(np.float64)
        ang = np.arctan2(p[:, 2] - 0.20, p[:, 1])
        furrow = (
            0.022 * (1.0 - np.abs(np.sin(ang * 9.0 + p[:, 0] * 1.4))) ** 1.6
            + 0.012 * np.sin(ang * 19.0 - p[:, 0] * 3.8)
            + 0.008 * np.cos(p[:, 0] * 7.5 + ang * 5.0)
        )
        p += n * furrow[:, None]
        z_lo, z_hi = float(p[:, 2].min()), float(p[:, 2].max())
        p[:, 2] = -below_origin_m + (p[:, 2] - z_lo) * ((height_m + below_origin_m) / max(z_hi - z_lo, 1e-4))
        r_now = float(np.hypot(p[:, 0], p[:, 1]).max())
        if r_now > max_radius_m:
            p[:, 0] *= max_radius_m / r_now
            p[:, 1] *= max_radius_m / r_now
        obj.data.vertices.foreach_set("co", p.astype(np.float32).ravel())
        obj.data.update()

        _export_ply(obj, debris_dir / f"{stem}.ply")
        print(f"[RAW3D] Debris/{stem}.ply: {tris:,} tris (H={height_m}m, R<={max_radius_m}m)")

    def _build_ground_stone_sculpt(seed: int) -> None:
        stem = "Raw_Debris_GroundStone_01"
        if only_set and stem not in only_set:
            return
        _reset_m()
        rng = random.Random(seed)
        height_m = 0.56
        max_radius_m = 0.92
        below_origin_m = 0.17
        bm = bmesh.new()
        for cx, cy, sh, rx, ry, yaw in (
            (0.00, 0.02, 0.58, 0.52, 0.44, 0.24),
            (0.42, -0.22, 0.42, 0.38, 0.32, 1.18),
            (-0.38, -0.26, 0.36, 0.36, 0.30, 2.15),
            (-0.18, 0.42, 0.32, 0.34, 0.28, 0.78),
        ):
            _add_crag_block(bm, (cx, cy), -below_origin_m, sh, rx, ry, yaw, (0.04, -0.02), (0.14, -0.10), 8, rng, taper_keel=False)

        mesh = bpy.data.meshes.new(stem)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(stem, mesh)
        bpy.context.collection.objects.link(obj)
        tris = _voxel_remesh_and_decimate(obj, voxel_size=0.025, target_tris=20500, max_tris=24000)
        _sculpt_karst_numpy(obj.data, height_m=height_m, max_radius_m=max_radius_m, below_origin_m=below_origin_m, seed=seed + 404, is_cliff=False, is_boulder=True, strata_strength=0.60, cleave_planes=9)
        _export_ply(obj, debris_dir / f"{stem}.ply")
        print(f"[RAW3D] Debris/{stem}.ply: {tris:,} tris (H={height_m}m, R<={max_radius_m}m)")

    def _build_cobble_scatter_sculpt(seed: int) -> None:
        stem = "Raw_Debris_CobbleScatter_01"
        if only_set and stem not in only_set:
            return
        _reset_m()
        rng = random.Random(seed)
        height_m = 0.28
        max_radius_m = 1.32
        below_origin_m = 0.12
        bm = bmesh.new()
        cobbles = [
            (0.02, 0.04, 0.30, 0.24, 0.28, 0.22),
            (0.46, 0.20, 0.26, 0.20, 0.23, 1.08),
            (-0.44, 0.24, 0.25, 0.20, 0.22, 2.04),
            (-0.36, -0.34, 0.24, 0.19, 0.21, 0.72),
            (0.38, -0.36, 0.23, 0.18, 0.20, 2.66),
            (0.84, -0.10, 0.22, 0.17, 0.19, 1.62),
            (-0.82, -0.06, 0.22, 0.17, 0.18, 0.44),
            (0.14, 0.68, 0.21, 0.17, 0.18, 2.28),
            (-0.18, -0.74, 0.21, 0.16, 0.17, 1.32),
            (0.66, 0.56, 0.20, 0.15, 0.16, 0.90),
            (-0.68, 0.58, 0.19, 0.15, 0.16, 1.94),
            (-0.70, -0.62, 0.19, 0.15, 0.15, 0.58),
            (0.76, -0.58, 0.18, 0.14, 0.15, 2.40),
            (0.12, -0.32, 0.18, 0.14, 0.15, 1.15),
        ]
        for ci, (cx, cy, rx, ry, ch, yaw) in enumerate(cobbles):
            bms = bmesh.new()
            bmesh.ops.create_icosphere(bms, subdivisions=4, radius=1.0)
            cyw, syw = math.cos(yaw), math.sin(yaw)
            for v in bms.verts:
                # Smooth river-worn flattened ovoid cobble with subtle geological pebble facets & bedding ripples
                z01 = 0.5 * (v.co.z + 1.0)
                w = (
                    1.0
                    + 0.085 * math.sin(v.co.x * 3.1 + ci * 1.7) * math.cos(v.co.y * 2.9 - ci)
                    + 0.032 * math.cos(v.co.z * 6.4 + v.co.x * 4.2 + ci)
                )
                lx = v.co.x * rx * w
                ly = v.co.y * ry * w
                lz = -below_origin_m + (z01 ** 0.85) * (ch + below_origin_m)
                wx = cx + lx * cyw - ly * syw
                wy = cy + lx * syw + ly * cyw
                v.co = Vector((wx, wy, lz))
            vmap = {v: bm.verts.new(v.co.copy()) for v in bms.verts}
            for f in bms.faces:
                try:
                    bm.faces.new([vmap[v] for v in f.verts])
                except ValueError:
                    pass
            bms.free()

        bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
        zs = [v.co.z for v in bm.verts]
        z_lo, z_hi = min(zs), max(zs)
        z_sc = (height_m + below_origin_m) / max(z_hi - z_lo, 1e-4)
        for v in bm.verts:
            v.co.z = -below_origin_m + (v.co.z - z_lo) * z_sc
        cur_r = max(math.hypot(v.co.x, v.co.y) for v in bm.verts)
        if cur_r > max_radius_m:
            r_sc = max_radius_m / cur_r
            for v in bm.verts:
                v.co.x *= r_sc
                v.co.y *= r_sc

        mesh = bpy.data.meshes.new(stem)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(stem, mesh)
        bpy.context.collection.objects.link(obj)
        tris = len(obj.data.polygons)
        _export_ply(obj, debris_dir / f"{stem}.ply")
        print(f"[RAW3D] Debris/{stem}.ply: {tris:,} tris (H={height_m}m, R<={max_radius_m}m)")

    s = int(args.seed)
    # Hero Nanite Karst Cliffs (150k-350k tris)
    _build_cliff("Raw_Rock_Cliff_01", height_m=20.0, max_radius_m=13.7, below_origin_m=3.4, aspect_xy=(1.08, 0.86), voxel_size=0.145, target_tris=265000, max_tris=335000, seed=s + 11)
    _build_cliff("Raw_Rock_Cliff_02", height_m=14.0, max_radius_m=10.2, below_origin_m=2.6, aspect_xy=(1.04, 0.90), voxel_size=0.120, target_tris=225000, max_tris=285000, seed=s + 22)
    # Nanite Karst Boulders & Scree (40k-80k tris)
    _build_boulder("Raw_Rock_Boulder_01", height_m=3.2, max_radius_m=3.30, below_origin_m=0.65, voxel_size=0.052, target_tris=62000, max_tris=76000, seed=s + 33)
    _build_boulder("Raw_Rock_Boulder_02", height_m=1.9, max_radius_m=2.52, below_origin_m=0.58, voxel_size=0.042, target_tris=54000, max_tris=66000, seed=s + 44)
    _build_scree("Raw_Rock_Scree_01", height_m=3.5, max_radius_m=6.35, below_origin_m=0.75, n_blocks=7, voxel_size=0.082, target_tris=62000, max_tris=76000, seed=s + 55)
    _build_scree("Raw_Rock_Scree_02", height_m=2.2, max_radius_m=5.08, below_origin_m=0.60, n_blocks=6, voxel_size=0.064, target_tris=54000, max_tris=66000, seed=s + 66)
    # Nanite Woodland Debris & Shoreline Cobbles (15k-35k tris)
    _build_fallen_log_sculpt(seed=s + 77)
    _build_ground_stone_sculpt(seed=s + 88)
    _build_cobble_scatter_sculpt(seed=s + 99)
    return 0


def _run_wrapper() -> int:
    parser = argparse.ArgumentParser(description="Generate v0.1.4 high-poly Nanite Raw3D karst & debris PLY sculpts.")
    parser.add_argument("--output-root", default="ArtSource/Raw3D")
    parser.add_argument("--seed", type=int, default=20260104)
    parser.add_argument("--only", default="")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    env_local = load_env_local(repo_root)
    blender_bin = os.environ.get("BLENDER_BIN") or env_local.get("BLENDER_BIN", "")
    if not blender_bin or not Path(blender_bin).is_file():
        print("ERROR: BLENDER_BIN not found in .env.local", file=sys.stderr)
        return 2

    is_win = blender_bin.lower().endswith(".exe")
    out_root = Path(args.output_root) if Path(args.output_root).is_absolute() else (repo_root / args.output_root)
    (out_root / "Rocks").mkdir(parents=True, exist_ok=True)
    (out_root / "Debris").mkdir(parents=True, exist_ok=True)

    cmd = [
        blender_bin,
        "--background",
        "--factory-startup",
        "--python-exit-code",
        "1",
        "--python",
        to_tool_path(Path(__file__), is_win),
        "--",
        "--output-root",
        to_tool_path(out_root, is_win),
        "--seed",
        str(args.seed),
    ]
    if args.only:
        cmd.extend(["--only", args.only])

    print("[RAW3D] Sculpting high-poly Nanite karst cliffs, boulders, scree & debris PLYs...")
    proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if proc.returncode != 0:
        print(proc.stdout, file=sys.stderr)
        print(proc.stderr, file=sys.stderr)
        return proc.returncode
    for line in proc.stdout.splitlines():
        if line.startswith("[RAW3D]"):
            print(f"  {line}")
    return 0


if __name__ == "__main__":
    if _is_inside_blender():
        raise SystemExit(_run_blender())
    raise SystemExit(_run_wrapper())
