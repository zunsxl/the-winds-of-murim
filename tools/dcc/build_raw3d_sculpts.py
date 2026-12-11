#!/usr/bin/env python3
"""Headless Blender 5.2 deterministic high-poly Nanite karst rock & debris sculpt generator (v0.1.4 REM1).

Generates voxel-remeshed, diagonally fault-cleaved, blocky-angular Jiangnan karst limestone and
woodland debris binary PLY sculpts under ``ArtSource/Raw3D/{Rocks,Debris}/`` consumed deterministically
by ``tools/dcc/build_rocks.py`` and ``tools/dcc/build_woodland_debris.py`` (DEC-064, DEC-065):

  Pass 1 Art & Visual Review Remediation (AR-P0-02 / VR-P0-01 / AR-P1-01):
    - Completely eliminates symmetrical pointed conical beehive / pagoda / termite-mound rock shapes
      and horizontal concentric step-ring banding.
    - Raw_Rock_Cliff_01.ply   : Broad, asymmetric blocky-angular cleaved Jiangnan limestone cliff
                                buttress / escarpment wall with sheared vertical crag faces, diagonal
                                tectonic fault planes, and stepped mossy ledges (<= 350,000 tris).
    - Raw_Rock_Cliff_02.ply   : Asymmetric cantilevered / overhanging fractured karst outcrop massif
                                with solid interlocking interior mass (zero hole defects, <= 300,000 tris).
    - Raw_Rock_Boulder_01/02  : Rugged fractured angular boulders with diagonal cleavage facets (<= 80k/70k).
    - Raw_Rock_Scree_01/02    : Asymmetric tumbled angular talus/scree clusters (<= 80k/70k).
    - Raw_Debris_CobbleScatter_01 : Irregular organic asymmetric drift of varied-size river cobbles.
    - Shared finalize/export pipeline helper eliminates CQ-7 code duplication (0 High findings).
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import math
import os
import random
import subprocess
import sys
from pathlib import Path
from typing import List, Sequence, Tuple


@dataclass(frozen=True)
class _RockSpec:
    stem: str
    height_m: float
    max_radius_m: float
    below_origin_m: float
    voxel_size: float
    target_tris: int
    max_tris: int
    seed: int
    is_cliff: bool = False
    is_boulder: bool = False
    fault_strength: float = 0.85
    cleave_planes: int = 12
    variant: str = ""
    n_blocks: int = 0
    subdir: str = "Rocks"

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
        fault_strength: float = 1.0,
        cleave_planes: int = 12,
    ) -> None:
        """Vectorized diagonal tectonic cleavage, sheared crag faces, and vertical karst dissolution flutes.

        Zero concentric horizontal bedding rings — preserves clean sheared blocky limestone facets.
        """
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

        # Keep bottom bedrock keel rooted so there is zero hovering underside
        keel_mask = np.clip((p[:, 2] + below_origin_m) / max(below_origin_m * 0.38, 0.24), 0.0, 1.0)
        scale_ref = max(max_radius_m, 1.0)

        # 1. Steep vertical & oblique tectonic cleavage planes (sheared angular limestone faces, NEVER cones!)
        for ci in range(cleave_planes):
            az = rng.uniform(0.0, math.tau)
            if is_cliff:
                # Mix steep near-vertical crag shears (0..22 deg) and diagonal escarpment shelves (32..68 deg)
                elev = rng.uniform(-0.14, 0.34) if (ci % 3 != 0) else rng.uniform(0.45, 1.18)
            else:
                elev = rng.uniform(-0.10, 0.42) if (ci % 2 == 0) else rng.uniform(0.45, 1.25)
            pn = np.array([math.cos(az) * math.cos(elev), math.sin(az) * math.cos(elev), math.sin(elev)])
            pn /= np.linalg.norm(pn)
            proj = p @ pn
            q_cut = np.quantile(proj, rng.uniform(0.75, 0.91) if is_cliff else rng.uniform(0.70, 0.89))
            excess = np.maximum(0.0, proj - q_cut)
            # Crisp planar rock shear with subtle natural fracture waviness
            plane_jitter = (
                0.012 * scale_ref * np.sin(p[:, 0] * 1.7 + p[:, 1] * 2.1 + ci)
                + 0.006 * scale_ref * np.cos(p[:, 2] * 2.6 - p[:, 0] * 2.3 + ci * 1.9)
            )
            flatten = excess * rng.uniform(0.72, 0.92) * keel_mask
            p -= pn[None, :] * np.maximum(0.0, flatten + np.where(excess > 0.0, plane_jitter * 0.20, 0.0))[:, None]

        # 2. Localized diagonal tectonic fault seams (steeply dipped 32..64 deg, spatially masked -> ZERO horizontal rings!)
        n_faults = 4 if is_cliff else 2
        for fi in range(n_faults):
            faz = rng.uniform(0.0, math.tau)
            fdip = rng.uniform(0.56, 1.12)  # Steeply diagonal fault plane (32..64 deg), never horizontal!
            fn = np.array([math.cos(faz) * math.sin(fdip), math.sin(faz) * math.sin(fdip), math.cos(fdip)])
            fn /= np.linalg.norm(fn)
            f_proj = p @ fn
            f_loc = np.quantile(f_proj, rng.uniform(0.28, 0.76))
            f_w = scale_ref * rng.uniform(0.032, 0.058)
            # Spatial localization mask so each fault fissure terminates organically across the massif
            orth = np.array([-math.sin(faz), math.cos(faz), 0.0])
            loc_mask = np.clip(0.55 + 0.55 * np.sin((p @ orth) / max(scale_ref * 0.42, 0.3) + fi * 2.1), 0.0, 1.0)
            groove = np.exp(-(((f_proj - f_loc) / max(f_w, 0.04)) ** 2)) * loc_mask
            groove_depth = (0.042 if is_cliff else 0.028) * scale_ref * fault_strength
            p -= n * (groove * groove_depth * keel_mask)[:, None]

        # 3. Multi-octave angular karst fracture facets & vertical dissolution flutes (Rillenkarren)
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
                ridge = (1.0 - np.abs(wave)) ** 1.55 - 0.40
                acc += amp * ridge
                w_tot += amp
            return acc / max(w_tot, 1e-6)

        inv_r = 1.0 / scale_ref
        # Vertical fracture flutes (very low z_stretch so grooves run vertically down sheared limestone walls!)
        vert_flute = _ridged_field(p * inv_r, ((3.2, 0.46), (6.8, 0.34), (13.2, 0.20)), z_stretch=0.14)
        macro_facet = _ridged_field(p * inv_r, ((1.6, 0.54), (3.1, 0.30), (5.8, 0.16)), z_stretch=0.78)
        fine_crag = _ridged_field(p * inv_r, ((8.5, 0.50), (17.5, 0.32), (31.0, 0.18)), z_stretch=0.68)

        # Modulate vertical flutes stronger on steep vertical cliff sides, softer on flat mossy ledges
        steep_side = np.clip(1.0 - np.abs(n[:, 2]) * 0.85, 0.20, 1.0)
        if is_cliff:
            disp = (macro_facet * 0.072 + vert_flute * 0.048 * steep_side + fine_crag * 0.015) * scale_ref * keel_mask
        elif is_boulder:
            disp = (macro_facet * 0.068 + vert_flute * 0.024 * steep_side + fine_crag * 0.014) * scale_ref * keel_mask
        else:
            disp = (macro_facet * 0.062 + vert_flute * 0.022 * steep_side + fine_crag * 0.013) * scale_ref * keel_mask

        # Clamp inward displacement so thin crevices can never fold through and create holes
        disp = np.clip(disp, -0.055 * scale_ref, 0.095 * scale_ref)
        p += n * disp[:, None]

        # Enforce full contracted horizontal footprint & exact contracted height above origin
        z_lo = float(p[:, 2].min())
        z_hi = float(p[:, 2].max())
        z_sc = (height_m + below_origin_m) / max(z_hi - z_lo, 1e-4)
        p[:, 2] = -below_origin_m + (p[:, 2] - z_lo) * z_sc

        r_now = float(np.hypot(p[:, 0], p[:, 1]).max())
        if is_cliff and r_now < max_radius_m * 0.90:
            # Ensure cliff walls realize their full broad horizontal escarpment footprint (wider than tall!)
            r_sc = (max_radius_m * 0.94) / max(r_now, 1e-4)
            p[:, 0] *= r_sc
            p[:, 1] *= r_sc
        elif r_now > max_radius_m * 0.96:
            r_sc = (max_radius_m * 0.95) / r_now
            p[:, 0] *= r_sc
            p[:, 1] *= r_sc

        mesh.vertices.foreach_set("co", p.astype(np.float32).ravel())
        mesh.update()

    def _add_cleaved_block(
        bm: bmesh.types.BMesh,
        center_xy: Tuple[float, float],
        z_bot: float,
        z_top: float,
        rx: float,
        ry: float,
        yaw_rad: float,
        lean_xy: Tuple[float, float],
        top_slope_xy: Tuple[float, float],
        sides: int,
        rng: random.Random,
        *,
        block_style: str = "buttress",
    ) -> None:
        """Build a blocky-angular sheared limestone escarpment slab, cantilever, or fractured boulder.

        NEVER tapers to a symmetrical pointed cone; maintains broad sheared angular faces and
        asymmetric tilted tabletop/ledge roofs matching Jiangnan karst cliffs (Option A).
        """
        cx, cy = center_xy
        cyaw, syaw = math.cos(yaw_rad), math.sin(yaw_rad)
        angles = sorted((math.tau * i / float(sides)) + rng.uniform(-0.22, 0.22) for i in range(sides))
        # Asymmetric blocky polygonal footprint (sharp rectangular/trapezoidal facets, NOT round circles!)
        ribs = [rng.uniform(0.76, 1.24) * (1.0 + 0.22 * math.cos(2.0 * a + 0.4)) for a in angles]

        if block_style == "buttress":
            # Broad sheer cliff wall buttress: wide solid base -> vertical sheer crag -> broad flat/tilted ledge top
            levels = [
                (0.00, 0.72, 0.66),
                (0.14, 0.96, 0.92),
                (0.32, 1.04, 0.98),
                (0.54, 1.00, 0.94),
                (0.76, 0.94, 0.88),
                (0.92, 0.86, 0.80),
                (1.00, 0.76, 0.70),
            ]
        elif block_style == "cantilever":
            # Overhanging fractured karst massif: recessed stout solid pedestal -> projecting sheared upper slab
            levels = [
                (0.00, 0.76, 0.72),
                (0.18, 0.92, 0.86),
                (0.40, 0.86, 0.82),
                (0.62, 1.02, 0.96),
                (0.84, 1.08, 1.00),
                (0.95, 0.96, 0.88),
                (1.00, 0.82, 0.74),
            ]
        else:
            # Angular fractured boulder / talus slab: broad tilted facets, flat-sheared upper bevel (zero pointed cone!)
            levels = [
                (0.00, 0.84, 0.78),
                (0.24, 1.04, 0.98),
                (0.56, 0.98, 0.92),
                (0.82, 0.86, 0.78),
                (1.00, 0.64, 0.56),
            ]

        span_z = max(z_top - z_bot, 0.25)
        rings = []
        for th, sx, sy in levels:
            ox = cx + lean_xy[0] * (th ** 1.10)
            oy = cy + lean_xy[1] * (th ** 1.10)
            zb = z_bot + th * span_z
            ring = []
            for ang, rm in zip(angles, ribs):
                # Subtle angular facet bevel variation without creating concentric horizontal bands
                px = math.cos(ang) * rx * rm * sx * rng.uniform(0.95, 1.05)
                py = math.sin(ang) * ry * rm * sy * rng.uniform(0.95, 1.05)
                wx = ox + (px * cyaw - py * syaw)
                wy = oy + (px * syaw + py * cyaw)
                if th == 0.0:
                    wz = z_bot
                else:
                    # Tilted cleavage roof plane so cliff tops are slanted flat ledges, never flat cylinders or cones
                    slope_dz = (px * top_slope_xy[0] + py * top_slope_xy[1]) * (0.25 + 0.75 * th)
                    wz = max(z_bot + 0.05 * span_z, zb + slope_dz)
                ring.append(bm.verts.new(Vector((wx, wy, wz))))
            rings.append(ring)

        for ri in range(len(rings) - 1):
            for si in range(sides):
                sn = (si + 1) % sides
                try:
                    bm.faces.new((rings[ri][si], rings[ri][sn], rings[ri + 1][sn], rings[ri + 1][si]))
                except ValueError:
                    pass
        # Flat-slanted polygonal cap (NO raised pointed apex!)
        top_c = sum((v.co for v in rings[-1]), Vector()) / float(sides)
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

    def _finalize_and_export_rock(bm: bmesh.types.BMesh, spec: _RockSpec) -> None:
        """Shared voxel-remesh, karst cleavage sculpt, and binary PLY export helper (zero CQ-7 duplication)."""
        mesh = bpy.data.meshes.new(spec.stem)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(spec.stem, mesh)
        bpy.context.collection.objects.link(obj)

        tris = _voxel_remesh_and_decimate(
            obj,
            voxel_size=spec.voxel_size,
            target_tris=spec.target_tris,
            max_tris=spec.max_tris,
        )
        _sculpt_karst_numpy(
            obj.data,
            height_m=spec.height_m,
            max_radius_m=spec.max_radius_m,
            below_origin_m=spec.below_origin_m,
            seed=spec.seed + 101,
            is_cliff=spec.is_cliff,
            is_boulder=spec.is_boulder,
            fault_strength=spec.fault_strength,
            cleave_planes=spec.cleave_planes,
        )
        dst_dir = rocks_dir if spec.subdir == "Rocks" else debris_dir
        _export_ply(obj, dst_dir / f"{spec.stem}.ply")
        print(
            f"[RAW3D] {spec.subdir}/{spec.stem}.ply: {tris:,} tris "
            f"(H={spec.height_m}m, R<={spec.max_radius_m}m, embed=-{spec.below_origin_m}m)"
        )

    def _build_rock_from_spec(spec: _RockSpec) -> None:
        if only_set and spec.stem not in only_set:
            return
        _reset_m()
        rng = random.Random(spec.seed)
        bm = bmesh.new()
        h_m, r_m, emb = spec.height_m, spec.max_radius_m, spec.below_origin_m

        if spec.variant in ("escarpment", "cantilever"):
            yaw0 = rng.uniform(-0.35, 0.35)
            wall = Vector((math.cos(yaw0), math.sin(yaw0), 0.0))
            face = Vector((-wall.y, wall.x, 0.0))
            if spec.variant == "escarpment":
                # Broad multi-tiered Jiangnan limestone escarpment wall (~26m wide x ~18m deep x 20m tall: WIDER THAN TALL!)
                blocks = [
                    # Main left-center sheer limestone cliff face with slanted flat crest
                    ((-wall.x * r_m * 0.30 - face.x * r_m * 0.12, -wall.y * r_m * 0.30 - face.y * r_m * 0.12),
                     -emb, h_m * 1.00, 0.50, 0.38, yaw0 + 0.06, (face.x * 0.4, face.y * 0.4), (0.16, -0.14), 7, "buttress"),
                    # Broad right-center stepped mid-high escarpment buttress (clear terraced step-down!)
                    ((wall.x * r_m * 0.28 - face.x * r_m * 0.06, wall.y * r_m * 0.28 - face.y * r_m * 0.06),
                     -emb, h_m * 0.78, 0.50, 0.38, yaw0 - 0.12, (wall.x * 0.4, wall.y * 0.4), (-0.18, 0.14), 7, "buttress"),
                    # Far-left flanking fractured sheer crag buttress extending wall width cleanly
                    ((-wall.x * r_m * 0.68 + face.x * r_m * 0.02, -wall.y * r_m * 0.68 + face.y * r_m * 0.02),
                     -emb * 0.96, h_m * 0.64, 0.38, 0.34, yaw0 + 0.34, (-wall.x * 0.3, -wall.y * 0.3), (0.20, 0.12), 6, "buttress"),
                    # Far-right flanking cliff shoulder extending broad horizontal escarpment silhouette
                    ((wall.x * r_m * 0.68 + face.x * r_m * 0.08, wall.y * r_m * 0.68 + face.y * r_m * 0.08),
                     -emb * 0.94, h_m * 0.50, 0.38, 0.34, yaw0 - 0.28, (wall.x * 0.4, wall.y * 0.4), (-0.22, -0.12), 6, "buttress"),
                    # Projecting mid-height mossy limestone ledge shelf on valley-facing front
                    ((-wall.x * r_m * 0.06 + face.x * r_m * 0.34, -wall.y * r_m * 0.06 + face.y * r_m * 0.34),
                     -emb * 0.94, h_m * 0.52, 0.46, 0.32, yaw0 - 0.18, (face.x * 0.6, face.y * 0.6), (0.12, -0.18), 7, "buttress"),
                    # Lower-right stepped rocky bench / basal talus shoulder
                    ((wall.x * r_m * 0.36 + face.x * r_m * 0.38, wall.y * r_m * 0.36 + face.y * r_m * 0.38),
                     -emb * 0.90, h_m * 0.32, 0.38, 0.30, yaw0 - 0.45, (face.x * 0.4, face.y * 0.4), (0.14, 0.16), 6, "boulder"),
                    # Solid central rear hillside core tying all buttresses seamlessly (zero holes!)
                    ((0.0, -face.y * r_m * 0.22),
                     -emb, h_m * 0.72, 0.54, 0.34, yaw0, (0.0, 0.0), (0.08, 0.10), 7, "buttress"),
                ]
            else:
                blocks = [
                    ((wall.x * r_m * 0.06, wall.y * r_m * 0.06),
                     -emb, h_m * 1.00, 0.58, 0.44, yaw0 + 0.15,
                     (face.x * r_m * 0.22 + wall.x * r_m * 0.10, face.y * r_m * 0.22 + wall.y * r_m * 0.10), (0.18, -0.24), 7, "cantilever"),
                    ((-wall.x * r_m * 0.30 - face.x * r_m * 0.10, -wall.y * r_m * 0.30 - face.y * r_m * 0.10),
                     -emb, h_m * 0.82, 0.52, 0.42, yaw0 - 0.28, (-wall.x * 0.5, -wall.y * 0.5), (-0.22, 0.16), 7, "buttress"),
                    ((wall.x * r_m * 0.42 + face.x * r_m * 0.08, wall.y * r_m * 0.42 + face.y * r_m * 0.08),
                     -emb * 0.94, h_m * 0.66, 0.42, 0.34, yaw0 + 0.48,
                     (wall.x * 1.1 + face.x * 0.7, wall.y * 1.1 + face.y * 0.7), (0.24, 0.18), 6, "cantilever"),
                    ((-wall.x * r_m * 0.18 + face.x * r_m * 0.32, -wall.y * r_m * 0.18 + face.y * r_m * 0.32),
                     -emb * 0.90, h_m * 0.46, 0.42, 0.32, yaw0 - 0.55, (face.x * 0.6, face.y * 0.6), (-0.16, -0.22), 6, "buttress"),
                    ((0.0, 0.0),
                     -emb, h_m * 0.68, 0.48, 0.42, yaw0, (0.0, 0.0), (0.12, -0.10), 7, "buttress"),
                ]
            for cxy, zb, zt, rxf, ryf, yw, ln, slp, sd, sty in blocks:
                _add_cleaved_block(bm, cxy, zb, zt, r_m * rxf, r_m * ryf, yw, ln, slp, sd, rng, block_style=sty)
        elif spec.variant == "boulder":
            yaw0 = rng.uniform(0.0, math.tau)
            _add_cleaved_block(bm, (-r_m * 0.06, 0.02), -emb, h_m * 1.00, r_m * 0.72, r_m * 0.56, yaw0, (0.16, -0.10), (0.28, -0.18), 7, rng, block_style="boulder")
            _add_cleaved_block(bm, (r_m * 0.28, -r_m * 0.16), -emb * 0.94, h_m * 0.74, r_m * 0.48, r_m * 0.38, yaw0 + 0.88, (-0.10, 0.12), (-0.24, 0.20), 6, rng, block_style="boulder")
            _add_cleaved_block(bm, (-r_m * 0.24, r_m * 0.20), -emb * 0.92, h_m * 0.58, r_m * 0.44, r_m * 0.36, yaw0 - 1.08, (0.08, 0.10), (0.18, 0.22), 6, rng, block_style="boulder")
        elif spec.variant == "scree":
            # Broad multi-boulder fractured talus cluster (stout angular tumbled rocks, zero thin sharp fins!)
            _add_cleaved_block(bm, (-r_m * 0.18, -r_m * 0.12), -emb, h_m * 1.00, r_m * 0.40, r_m * 0.34, rng.uniform(0.0, math.tau), (0.18, 0.10), (0.20, -0.16), 7, rng, block_style="boulder")
            for bi in range(spec.n_blocks):
                ang = bi * (math.tau / float(spec.n_blocks)) + rng.uniform(-0.28, 0.28)
                dist = r_m * rng.uniform(0.30, 0.66)
                brx = r_m * rng.uniform(0.22, 0.32)
                _add_cleaved_block(
                    bm, (math.cos(ang) * dist, math.sin(ang) * dist), -emb * rng.uniform(0.86, 1.0),
                    h_m * rng.uniform(0.34, 0.74), brx, brx * rng.uniform(0.70, 0.92), rng.uniform(0.0, math.tau),
                    (math.cos(ang) * 0.12, math.sin(ang) * 0.12), (rng.uniform(-0.22, 0.22), rng.uniform(-0.22, 0.22)),
                    6, rng, block_style="boulder",
                )
        elif spec.variant == "ground_stone":
            for cx, cy, sh, rx, ry, yaw in (
                (-0.04, 0.04, 0.56, 0.50, 0.40, 0.24),
                (0.42, -0.22, 0.40, 0.36, 0.30, 1.18),
                (-0.38, -0.26, 0.34, 0.34, 0.28, 2.15),
                (-0.14, 0.40, 0.28, 0.30, 0.25, 0.78),
            ):
                _add_cleaved_block(bm, (cx, cy), -emb, sh, rx, ry, yaw, (0.04, -0.02), (0.16, -0.12), 6, rng, block_style="boulder")

        _finalize_and_export_rock(bm, spec)

    def _build_fallen_log_sculpt(seed: int) -> None:
        stem = "Raw_Debris_FallenLog_01"
        if only_set and stem not in only_set:
            return
        _reset_m()
        _ = random.Random(seed)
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
                ring.append(
                    bm.verts.new(
                        Vector((x, yc + math.cos(ang) * rb * bark, max(-below_origin_m, zc + math.sin(ang) * rb * bark)))
                    )
                )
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
            for pt, rad in zip(s_pts, rads):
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

    def _build_cobble_scatter_sculpt(seed: int) -> None:
        """Irregular organic asymmetric drift of varied-size water-worn river cobbles (AR-P1-01)."""
        stem = "Raw_Debris_CobbleScatter_01"
        if only_set and stem not in only_set:
            return
        _reset_m()
        rng = random.Random(seed)
        height_m = 0.28
        max_radius_m = 1.32
        below_origin_m = 0.12
        bm = bmesh.new()

        # Broken asymmetric crescent drift (2 larger anchor river stones + 5 mid cobbles + 9 varied pebbles)
        # Prevents identical stamped circular pebble mounds along shorelines!
        cobbles = [
            # (cx, cy, rx, ry, h, yaw, subdivs)
            (-0.46,  0.14, 0.40, 0.27, 0.28, 0.38, 4),
            ( 0.34, -0.26, 0.33, 0.22, 0.23, 1.92, 4),
            (-0.04, -0.12, 0.25, 0.19, 0.20, 2.74, 4),
            (-0.78, -0.16, 0.24, 0.17, 0.18, 0.96, 4),
            ( 0.72,  0.08, 0.22, 0.15, 0.17, 1.44, 4),
            (-0.18,  0.48, 0.21, 0.16, 0.16, 2.18, 4),
            ( 0.16,  0.24, 0.18, 0.13, 0.15, 0.55, 4),
            # Irregular trailing river pebbles of varied size/elongation
            ( 0.96, -0.22, 0.16, 0.11, 0.13, 2.60, 4),
            (-0.98,  0.22, 0.15, 0.11, 0.12, 1.25, 4),
            ( 0.52,  0.46, 0.15, 0.10, 0.12, 0.18, 4),
            (-0.56, -0.52, 0.14, 0.11, 0.11, 1.80, 4),
            ( 0.08, -0.64, 0.14, 0.09, 0.11, 2.95, 4),
            (-0.34, -0.34, 0.13, 0.09, 0.10, 0.72, 4),
            ( 0.58, -0.56, 0.12, 0.08, 0.09, 1.62, 3),
            (-0.68,  0.54, 0.11, 0.08, 0.09, 2.34, 3),
            ( 0.32,  0.02, 0.10, 0.07, 0.08, 0.94, 3),
        ]
        for ci, (cx, cy, rx, ry, ch, yaw, subd) in enumerate(cobbles):
            bms = bmesh.new()
            bmesh.ops.create_icosphere(bms, subdivisions=subd, radius=1.0)
            cyw, syw = math.cos(yaw), math.sin(yaw)
            tilt_x = rng.uniform(-0.12, 0.12)
            tilt_y = rng.uniform(-0.12, 0.12)
            flat_exp = rng.uniform(0.72, 0.92)
            for v in bms.verts:
                # Water-worn asymmetric flattened river cobble with gentle natural rock planes
                z01 = 0.5 * (v.co.z + 1.0)
                w = (
                    1.0
                    + 0.11 * math.sin(v.co.x * 2.7 + ci * 1.9) * math.cos(v.co.y * 2.5 - ci * 1.3)
                    + 0.045 * math.cos(v.co.z * 5.2 + v.co.x * 3.8 + ci)
                )
                lx = v.co.x * rx * w
                ly = v.co.y * ry * w
                lz = -below_origin_m * rng.uniform(0.75, 1.0) + (z01 ** flat_exp) * (ch + below_origin_m)
                lz += lx * tilt_x + ly * tilt_y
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
    rock_specs = (
        _RockSpec("Raw_Rock_Cliff_01", 20.0, 13.7, 3.4, 0.140, 265000, 335000, s + 11, is_cliff=True, fault_strength=1.10, cleave_planes=14, variant="escarpment"),
        _RockSpec("Raw_Rock_Cliff_02", 14.0, 10.2, 2.6, 0.118, 225000, 285000, s + 22, is_cliff=True, fault_strength=1.10, cleave_planes=14, variant="cantilever"),
        _RockSpec("Raw_Rock_Boulder_01", 3.2, 3.30, 0.65, 0.050, 62000, 76000, s + 33, is_boulder=True, fault_strength=0.85, cleave_planes=12, variant="boulder"),
        _RockSpec("Raw_Rock_Boulder_02", 1.9, 2.52, 0.58, 0.041, 54000, 66000, s + 44, is_boulder=True, fault_strength=0.85, cleave_planes=12, variant="boulder"),
        _RockSpec("Raw_Rock_Scree_01", 3.5, 6.35, 0.75, 0.080, 62000, 76000, s + 55, fault_strength=0.78, cleave_planes=11, variant="scree", n_blocks=7),
        _RockSpec("Raw_Rock_Scree_02", 2.2, 5.08, 0.60, 0.062, 54000, 66000, s + 66, fault_strength=0.78, cleave_planes=11, variant="scree", n_blocks=6),
        _RockSpec("Raw_Debris_GroundStone_01", 0.56, 0.92, 0.17, 0.025, 20500, 24000, s + 88, is_boulder=True, fault_strength=0.65, cleave_planes=10, variant="ground_stone", subdir="Debris"),
    )
    for spec in rock_specs:
        _build_rock_from_spec(spec)
    _build_fallen_log_sculpt(seed=s + 77)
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
