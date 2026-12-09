#!/usr/bin/env python3
"""Headless Blender 5.2 contact-sheet renderer for ARCH-012 Tier 2 visual inspection checkpoints.

Outputs strictly to gitignored Saved/Previews/DCC/ (NEVER committed):
  - Saved/Previews/DCC/ART-003-deciduous.png  (full canopy + bare winter twigs)
  - Saved/Previews/DCC/ART-004-pines.png
  - Saved/Previews/DCC/ART-005-bamboo.png
  - Saved/Previews/DCC/ART-006-groundcover.png
  - Saved/Previews/DCC/ART-007-rocks.png
  - Saved/Previews/DCC/ART-002-water-profile.png

Run via Python wrapper or directly via BLENDER_BIN:
  python tools/dcc/render_contact_sheets.py [--only ART-003,ART-004,...]
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import zlib
from pathlib import Path
from typing import Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# Wrapper mode (outside Blender): launches BLENDER_BIN & composites PNG sheets
# ---------------------------------------------------------------------------
def _is_inside_blender() -> bool:
    try:
        import bpy  # noqa: F401
        return True
    except ImportError:
        return False


def _load_env_local(repo_root: Path) -> Dict[str, str]:
    env_map: Dict[str, str] = {}
    for candidate in (repo_root / ".env.local", repo_root.parent / "the-winds-of-murim" / ".env.local"):
        if candidate.is_file():
            for raw_line in candidate.read_text(encoding="utf-8", errors="replace").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                env_map[k.strip()] = v.strip().strip('"').strip("'")
            break
    return env_map


def _to_tool_path(p: Path, is_win: bool) -> str:
    if is_win and shutil.which("wslpath"):
        return subprocess.check_output(["wslpath", "-w", str(p.resolve())], text=True).strip()
    return str(p.resolve())


def _run_wrapper() -> int:
    from PIL import Image, ImageDraw

    parser = argparse.ArgumentParser(description="Render ARCH-012 Blender contact sheets to Saved/Previews/DCC/.")
    parser.add_argument("--only", default="", help="Optional comma-separated sheet IDs e.g. ART-003,ART-007")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    env_local = _load_env_local(repo_root)
    blender_bin = os.environ.get("BLENDER_BIN") or env_local.get("BLENDER_BIN", "")
    if not blender_bin or not Path(blender_bin).is_file():
        print("ERROR: BLENDER_BIN not found in .env.local", file=sys.stderr)
        return 2

    is_win = blender_bin.lower().endswith(".exe")
    out_dir = repo_root / "Saved/Previews/DCC"
    raw_dir = out_dir / "_tiles"
    raw_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        blender_bin,
        "--background",
        "--factory-startup",
        "--python-exit-code",
        "1",
        "--python",
        _to_tool_path(Path(__file__), is_win),
        "--",
        "--repo",
        _to_tool_path(repo_root, is_win),
        "--tiles-dir",
        _to_tool_path(raw_dir, is_win),
    ]
    if args.only:
        cmd.extend(["--only", args.only])

    print("[PREVIEW] Rendering contact sheet tiles in Blender 5.2 (Cycles CPU)...")
    proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if proc.returncode != 0:
        print(proc.stdout, file=sys.stderr)
        print(proc.stderr, file=sys.stderr)
        return proc.returncode
    for line in proc.stdout.splitlines():
        if line.startswith("[TILE]"):
            print(f"  {line}")

    # Composite rendered tiles into clean labeled multi-angle contact sheets
    sheets = {
        "ART-003": (
            "ART-003-deciduous.png",
            "ART-003 DECIDUOUS TREES — Side Ortho | -35 deg | -55 deg (Top: Full Canopy + Spring Blossoms, Bottom: Bare Winter Twigs)",
            [
                ("Decid_01 Side", "art003_d01_side.png"),
                ("Decid_01 -35deg", "art003_d01_35.png"),
                ("Decid_01 -55deg", "art003_d01_55.png"),
                ("Decid_02 -35deg", "art003_d02_35.png"),
                ("Decid_03 Blossom Side", "art003_d03_side.png"),
                ("Decid_03 Blossom -35deg", "art003_d03_35.png"),
                ("Decid_03 Blossom -55deg", "art003_d03_55.png"),
                ("Decid_01 Bare Winter", "art003_d01_winter.png"),
                ("Decid_02 Bare Winter", "art003_d02_winter.png"),
                ("Decid_03 Bare Winter", "art003_d03_winter.png"),
            ],
            5,
        ),
        "ART-004": (
            "ART-004-pines.png",
            "ART-004 MOUNTAIN PINES — Dense Layered Needle Pads & Gnarled Chinese Ridge Silhouettes (T_Leaf_Pine_D bound)",
            [
                ("Pine_01 Side Ortho", "art004_p01_side.png"),
                ("Pine_01 -35deg", "art004_p01_35.png"),
                ("Pine_01 -55deg", "art004_p01_55.png"),
                ("Pine_02 Ridge Side", "art004_p02_side.png"),
                ("Pine_02 Ridge -35deg", "art004_p02_35.png"),
                ("Pine_02 Ridge -55deg", "art004_p02_55.png"),
            ],
            3,
        ),
        "ART-005": (
            "ART-005-bamboo.png",
            "ART-005 BAMBOO GROVES — Thick Jade Culms + Dense Arching Crown Plumes (T_Bamboo_CulmLeaf_D bound)",
            [
                ("Bamboo_01 Side Ortho", "art005_b01_side.png"),
                ("Bamboo_01 -35deg", "art005_b01_35.png"),
                ("Bamboo_01 -55deg", "art005_b01_55.png"),
                ("Bamboo_02 Side Ortho", "art005_b02_side.png"),
                ("Bamboo_02 -35deg", "art005_b02_35.png"),
                ("Bamboo_02 -55deg", "art005_b02_55.png"),
            ],
            3,
        ),
        "ART-006": (
            "ART-006-groundcover.png",
            "ART-006 GROUNDCOVER — Crisp Low Tufted Grass (0.45m), Reeds (1.45m) & Shrub (1.15m) with Root AO (T_Groundcover_Atlas_D)",
            [
                ("Grass_01 Side Ortho", "art006_g01_side.png"),
                ("Grass_01 -35deg", "art006_g01_35.png"),
                ("Grass_01 -55deg", "art006_g01_55.png"),
                ("Reed_01 Side Ortho", "art006_r01_side.png"),
                ("Reed_01 -35deg", "art006_r01_35.png"),
                ("Reed_01 -55deg", "art006_r01_55.png"),
                ("Shrub_01 Side Ortho", "art006_s01_side.png"),
                ("Shrub_01 -35deg", "art006_s01_35.png"),
                ("Shrub_01 -55deg", "art006_s01_55.png"),
            ],
            3,
        ),
        "ART-007": (
            "ART-007-rocks.png",
            "ART-007 FRACTURED SANDSTONE CLIFFS & BOULDERS — Box-Projected UVs, Zero Onion Swirls (T_Rock_Mountain_D bound)",
            [
                ("Cliff_01 Side", "art007_c01_side.png"),
                ("Cliff_01 -35deg", "art007_c01_35.png"),
                ("Cliff_01 -55deg", "art007_c01_55.png"),
                ("Cliff_02 Side", "art007_c02_side.png"),
                ("Cliff_02 -35deg", "art007_c02_35.png"),
                ("Cliff_02 -55deg", "art007_c02_55.png"),
                ("Boulder_01 Side", "art007_b01_side.png"),
                ("Boulder_01 -35deg", "art007_b01_35.png"),
                ("Boulder_01 -55deg", "art007_b01_55.png"),
                ("Boulder_02 Side", "art007_b02_side.png"),
                ("Boulder_02 -35deg", "art007_b02_35.png"),
                ("Boulder_02 -55deg", "art007_b02_55.png"),
            ],
            3,
        ),
        "ART-002": (
            "ART-002-water-profile.png",
            "ART-002 WATER & DEEPENED TERRAIN FIT — SM_StreamRibbon_01 + SM_NaturalPool_01 on 2521x2521 H16 (Zero Terrain Poke)",
            [
                ("Valley Stream-to-Pool Overview (-35deg)", "art002_overview.png"),
                ("Natural Pool & East Meadow (-35deg)", "art002_pool.png"),
                ("Mid-Stream Channel Closeup (-45deg)", "art002_stream.png"),
                ("Horizon Ridge Ring & Valley Rim (-22deg)", "art002_horizon.png"),
            ],
            2,
        ),
    }

    only_set = {tok.strip().upper() for tok in args.only.split(",") if tok.strip()}
    for sid, (out_name, title, tiles, cols) in sheets.items():
        if only_set and sid not in only_set:
            continue
        loaded = []
        for lbl, fn in tiles:
            fp = raw_dir / fn
            if fp.is_file():
                loaded.append((lbl, Image.open(fp).convert("RGB")))
        if not loaded:
            continue
        tw, th = loaded[0][1].size
        rows = math.ceil(len(loaded) / float(cols))
        pad = 14
        hdr = 42
        lbl_h = 22
        cw = cols * (tw + pad) + pad
        ch = hdr + rows * (th + lbl_h + pad) + pad
        canvas = Image.new("RGB", (cw, ch), (24, 27, 32))
        draw = ImageDraw.Draw(canvas)
        draw.text((pad, 13), title, fill=(242, 234, 218))
        for idx, (lbl, im) in enumerate(loaded):
            r = idx // cols
            c = idx % cols
            x0 = pad + c * (tw + pad)
            y0 = hdr + r * (th + lbl_h + pad)
            draw.rectangle([x0 - 1, y0 - 1, x0 + tw + 1, y0 + th + lbl_h + 1], outline=(75, 82, 94))
            canvas.paste(im, (x0, y0))
            draw.rectangle([x0, y0 + th, x0 + tw, y0 + th + lbl_h], fill=(32, 36, 44))
            draw.text((x0 + 6, y0 + th + 4), lbl, fill=(225, 220, 210))
        out_p = out_dir / out_name
        canvas.save(out_p, format="PNG")
        print(f"[PREVIEW] Saved {out_p.relative_to(repo_root).as_posix()} ({cw}x{ch})")
    return 0


# ---------------------------------------------------------------------------
# Blender mode (inside Blender 5.2 bpy)
# ---------------------------------------------------------------------------
def _run_blender() -> int:
    import bmesh
    import bpy
    from mathutils import Vector

    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    parser.add_argument("--tiles-dir", required=True)
    parser.add_argument("--only", default="")
    args = parser.parse_args(argv)

    repo = Path(args.repo)
    tiles_dir = Path(args.tiles_dir)
    tiles_dir.mkdir(parents=True, exist_ok=True)
    only_set = {tok.strip().upper() for tok in args.only.split(",") if tok.strip()}

    def reset_render_scene(res_x: int = 440, res_y: int = 440, samples: int = 16) -> None:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = samples
        scene.cycles.use_denoising = False
        scene.cycles.max_bounces = 4
        scene.cycles.diffuse_bounces = 2
        scene.cycles.transparent_max_bounces = 64
        scene.render.resolution_x = res_x
        scene.render.resolution_y = res_y
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"

        # Warm high-altitude daylight world matching DEC-042 Family 3 Option C
        world = bpy.data.worlds.new("LookDevWorld")
        scene.world = world
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Color"].default_value = (0.48, 0.62, 0.78, 1.0)
            bg.inputs["Strength"].default_value = 0.75

        # Crisp warm sunlit key + cool sky fill
        sun_data = bpy.data.lights.new("SunKey", type="SUN")
        sun_data.energy = 3.8
        sun_data.color = (1.0, 0.95, 0.86)
        sun_obj = bpy.data.objects.new("SunKey", sun_data)
        sun_obj.rotation_euler = (math.radians(48.0), math.radians(12.0), math.radians(-38.0))
        bpy.context.collection.objects.link(sun_obj)

        # Subtle neutral ground disk so grounded base contact & cast shadows are clearly visible
        bpy.ops.mesh.primitive_circle_add(vertices=48, radius=30.0, fill_type="NGON", location=(0, 0, 0))
        gnd = bpy.context.active_object
        gnd.name = "PreviewGround"
        gmat = bpy.data.materials.new("PreviewGroundMat")
        gmat.use_nodes = True
        bsdf = gmat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (0.28, 0.32, 0.21, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.92
        gnd.data.materials.append(gmat)

    def import_render_mesh(fbx_path: Path) -> bpy.types.Object:
        bpy.ops.import_scene.fbx(filepath=str(fbx_path))
        render_obj = None
        for obj in list(bpy.context.scene.objects):
            if obj.type != "MESH" or obj.name == "PreviewGround":
                continue
            if obj.name.upper().startswith(("UCX_", "UCP_", "UBX_", "USP_")):
                bpy.data.objects.remove(obj, do_unlink=True)
            else:
                render_obj = obj
        assert render_obj is not None, f"No render mesh imported from {fbx_path}"
        return render_obj

    def build_foliage_material(
        name: str,
        leaf_tex: Path,
        bark_tex: Optional[Path],
        winter_bare: bool = False,
        apply_root_ao: bool = False,
    ) -> bpy.types.Material:
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()

        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Roughness"].default_value = 0.68
        # Match UE5 Two-Sided Foliage shading cleanly in Cycles: flip backfacing normals upward/outward
        # via Geometry -> Backfacing -> VectorMath negate, plus subtle Translucent BSDF mix.
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        v_neg = nt.nodes.new("ShaderNodeVectorMath")
        v_neg.operation = "SCALE"
        v_neg.inputs["Scale"].default_value = -1.0
        nt.links.new(geom.outputs["Normal"], v_neg.inputs[0])
        mix_n = nt.nodes.new("ShaderNodeMix")
        mix_n.data_type = "VECTOR"
        nt.links.new(geom.outputs["Backfacing"], mix_n.inputs["Factor"])
        nt.links.new(geom.outputs["Normal"], mix_n.inputs[4])
        nt.links.new(v_neg.outputs["Vector"], mix_n.inputs[5])
        nt.links.new(mix_n.outputs[1], bsdf.inputs["Normal"])
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        vcol = nt.nodes.new("ShaderNodeVertexColor")
        vcol.layer_name = "WindWeights"
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(vcol.outputs["Color"], sep.inputs["Color"])

        img_leaf = nt.nodes.new("ShaderNodeTexImage")
        img_leaf.image = bpy.data.images.load(str(leaf_tex), check_existing=True)

        leaf_col_out = img_leaf.outputs["Color"]
        if apply_root_ao:
            # Grounded root AO via WindWeights.A (0.48 at base -> 1.0 at tip matching M_MurimFoliage!)
            ao_ramp = nt.nodes.new("ShaderNodeMapRange")
            ao_ramp.inputs["To Min"].default_value = 0.48
            ao_ramp.inputs["To Max"].default_value = 1.00
            nt.links.new(vcol.outputs["Alpha"], ao_ramp.inputs["Value"])
            mix_ao = nt.nodes.new("ShaderNodeMix")
            mix_ao.data_type = "RGBA"
            mix_ao.blend_type = "MULTIPLY"
            mix_ao.inputs["Factor"].default_value = 1.0
            nt.links.new(leaf_col_out, mix_ao.inputs[6])
            nt.links.new(ao_ramp.outputs["Result"], mix_ao.inputs[7])
            leaf_col_out = mix_ao.outputs[2]

        if bark_tex is not None and bark_tex.is_file():
            img_bark = nt.nodes.new("ShaderNodeTexImage")
            img_bark.image = bpy.data.images.load(str(bark_tex), check_existing=True)
            mix_col = nt.nodes.new("ShaderNodeMix")
            mix_col.data_type = "RGBA"
            nt.links.new(sep.outputs["Blue"], mix_col.inputs["Factor"])
            nt.links.new(img_bark.outputs["Color"], mix_col.inputs[6])
            nt.links.new(leaf_col_out, mix_col.inputs[7])
            nt.links.new(mix_col.outputs[2], bsdf.inputs["Base Color"])
        else:
            nt.links.new(leaf_col_out, bsdf.inputs["Base Color"])

        # Opacity: bark (B < 0.5) = 1.0 opaque; leaf (B >= 0.5) = alpha cutout (or 0.0 in winter_bare!)
        if winter_bare:
            inv_b = nt.nodes.new("ShaderNodeMath")
            inv_b.operation = "LESS_THAN"
            inv_b.inputs[1].default_value = 0.5
            nt.links.new(sep.outputs["Blue"], inv_b.inputs[0])
            nt.links.new(inv_b.outputs["Value"], bsdf.inputs["Alpha"])
        else:
            alpha_clip = nt.nodes.new("ShaderNodeMath")
            alpha_clip.operation = "GREATER_THAN"
            alpha_clip.inputs[1].default_value = 0.38
            nt.links.new(img_leaf.outputs["Alpha"], alpha_clip.inputs[0])

            # If B < 0.5 (bark/culm), force alpha = 1.0
            is_bark = nt.nodes.new("ShaderNodeMath")
            is_bark.operation = "LESS_THAN"
            is_bark.inputs[1].default_value = 0.5
            nt.links.new(sep.outputs["Blue"], is_bark.inputs[0])

            max_a = nt.nodes.new("ShaderNodeMath")
            max_a.operation = "MAXIMUM"
            nt.links.new(alpha_clip.outputs["Value"], max_a.inputs[0])
            nt.links.new(is_bark.outputs["Value"], max_a.inputs[1])
            nt.links.new(max_a.outputs["Value"], bsdf.inputs["Alpha"])

        return mat

    def build_rock_material(name: str, rock_tex: Path) -> bpy.types.Material:
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        bsdf.inputs["Roughness"].default_value = 0.85
        img = nt.nodes.new("ShaderNodeTexImage")
        img.image = bpy.data.images.load(str(rock_tex), check_existing=True)
        nt.links.new(img.outputs["Color"], bsdf.inputs["Base Color"])
        return mat

    def render_views(
        obj: bpy.types.Object,
        view_specs: List[Tuple[str, float, float, bool]],
        ground_z: float = 0.0,
    ) -> None:
        """Render camera views: (filename, pitch_deg, yaw_deg, is_ortho)."""
        # Compute world bounding box
        depsgraph = bpy.context.evaluated_depsgraph_get()
        eval_obj = obj.evaluated_get(depsgraph)
        corners = [eval_obj.matrix_world @ Vector(b) for b in eval_obj.bound_box]
        xs = [c.x for c in corners]
        ys = [c.y for c in corners]
        zs = [c.z for c in corners]
        center = Vector((0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), 0.5 * (min(zs) + max(zs))))
        span_xy = max(max(xs) - min(xs), max(ys) - min(ys), 0.2)
        span_z = max(max(zs) - min(zs), 0.2)
        radius = 0.5 * math.sqrt(span_xy * span_xy + span_z * span_z)

        gnd = bpy.data.objects.get("PreviewGround")
        if gnd:
            gnd.location.z = ground_z
            gnd.scale = (max(radius * 0.15, 0.2), max(radius * 0.15, 0.2), 1.0)

        cam_data = bpy.data.cameras.new("PreviewCam")
        cam_obj = bpy.data.objects.new("PreviewCam", cam_data)
        bpy.context.collection.objects.link(cam_obj)
        bpy.context.scene.camera = cam_obj

        for fname, pitch_deg, yaw_deg, is_ortho in view_specs:
            p_rad = math.radians(abs(pitch_deg))
            y_rad = math.radians(yaw_deg)
            dist = radius * 3.1
            cam_dir = Vector((
                math.cos(p_rad) * math.cos(y_rad),
                math.cos(p_rad) * math.sin(y_rad),
                math.sin(p_rad),
            )).normalized()
            cam_obj.location = center + cam_dir * dist
            direction = (center - cam_obj.location).normalized()
            cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
            if is_ortho:
                cam_data.type = "ORTHO"
                cam_data.ortho_scale = max(span_xy, span_z) * 1.24
                cam_data.clip_end = 15000.0
            else:
                cam_data.type = "PERSP"
                cam_data.lens = 45.0
                cam_data.clip_end = 15000.0
            bpy.context.scene.render.filepath = str(tiles_dir / fname)
            bpy.ops.render.render(write_still=True)
            print(f"[TILE] {fname}")

        bpy.data.objects.remove(cam_obj, do_unlink=True)

    # 1. ART-003 Deciduous Trees (Full Canopy + Bare Winter Twigs)
    if not only_set or "ART-003" in only_set:
        leaf_d = repo / "ArtSource/Concepts_2D/Environment/Foliage/T_Leaf_Deciduous_D.png"
        bark_d = repo / "ArtSource/Concepts_2D/Environment/Foliage/T_Bark_Deciduous_D.png"
        for tag, fbx_name, views in (
            ("d01", "SM_Tree_Deciduous_01.fbx", [("art003_d01_side.png", 6, -35, True), ("art003_d01_35.png", 35, -35, False), ("art003_d01_55.png", 55, 25, False)]),
            ("d02", "SM_Tree_Deciduous_02.fbx", [("art003_d02_35.png", 35, -35, False)]),
            ("d03", "SM_Tree_Deciduous_03.fbx", [("art003_d03_side.png", 6, -35, True), ("art003_d03_35.png", 35, -35, False), ("art003_d03_55.png", 55, 25, False)]),
        ):
            reset_render_scene(380, 380, samples=14)
            obj = import_render_mesh(repo / "Staging/Meshes/Foliage" / fbx_name)
            obj.data.materials.clear()
            obj.data.materials.append(build_foliage_material(f"Mat_{tag}", leaf_d, bark_d, winter_bare=False))
            render_views(obj, views)
            # Also render bare Winter twigs view by cleanly removing leaf-card polygons (WindWeights.B >= 0.5)!
            mesh = obj.data
            cattr = mesh.color_attributes.get("WindWeights")
            if cattr is not None:
                leaf_poly_indices = {
                    p.index for p in mesh.polygons
                    if sum(cattr.data[li].color[2] for li in p.loop_indices) / max(1, len(p.loop_indices)) >= 0.5
                }
                bm_w = bmesh.new()
                bm_w.from_mesh(mesh)
                bm_w.faces.ensure_lookup_table()
                leaf_faces = [f for f in bm_w.faces if f.index in leaf_poly_indices]
                bmesh.ops.delete(bm_w, geom=leaf_faces, context="FACES")
                bm_w.to_mesh(mesh)
                mesh.update()
                bm_w.free()
            obj.data.materials.clear()
            obj.data.materials.append(build_foliage_material(f"Mat_{tag}_W", leaf_d, bark_d, winter_bare=True))
            render_views(obj, [(f"art003_{tag}_winter.png", 18, -35, False)])

    # 2. ART-004 Pines
    if not only_set or "ART-004" in only_set:
        leaf_p = repo / "ArtSource/Concepts_2D/Environment/Foliage/T_Leaf_Pine_D.png"
        bark_p = repo / "ArtSource/Concepts_2D/Environment/Foliage/T_Bark_Pine_D.png"
        for tag, fbx_name in (("p01", "SM_Tree_Pine_01.fbx"), ("p02", "SM_Tree_Pine_02.fbx")):
            reset_render_scene(440, 440, samples=16)
            obj = import_render_mesh(repo / "Staging/Meshes/Foliage" / fbx_name)
            obj.data.materials.clear()
            obj.data.materials.append(build_foliage_material(f"Mat_{tag}", leaf_p, bark_p))
            render_views(
                obj,
                [
                    (f"art004_{tag}_side.png", 6, -45, True),
                    (f"art004_{tag}_35.png", 35, -35, False),
                    (f"art004_{tag}_55.png", 55, 25, False),
                ],
            )

    # 3. ART-005 Bamboo Groves
    if not only_set or "ART-005" in only_set:
        bam_tex = repo / "ArtSource/Concepts_2D/Environment/Foliage/T_Bamboo_CulmLeaf_D.png"
        for tag, fbx_name in (("b01", "SM_Bamboo_Grove_01.fbx"), ("b02", "SM_Bamboo_Grove_02.fbx")):
            reset_render_scene(440, 440, samples=16)
            obj = import_render_mesh(repo / "Staging/Meshes/Foliage" / fbx_name)
            obj.data.materials.clear()
            obj.data.materials.append(build_foliage_material(f"Mat_{tag}", bam_tex, None))
            render_views(
                obj,
                [
                    (f"art005_{tag}_side.png", 6, -40, True),
                    (f"art005_{tag}_35.png", 35, -35, False),
                    (f"art005_{tag}_55.png", 55, 25, False),
                ],
            )

    # 4. ART-006 Groundcover
    if not only_set or "ART-006" in only_set:
        gc_tex = repo / "ArtSource/Concepts_2D/Environment/Foliage/T_Groundcover_Atlas_D.png"
        for tag, fbx_name in (
            ("g01", "SM_Groundcover_Grass_01.fbx"),
            ("r01", "SM_Groundcover_Reed_01.fbx"),
            ("s01", "SM_Groundcover_Shrub_01.fbx"),
        ):
            reset_render_scene(400, 400, samples=16)
            obj = import_render_mesh(repo / "Staging/Meshes/Foliage" / fbx_name)
            obj.data.materials.clear()
            obj.data.materials.append(build_foliage_material(f"Mat_{tag}", gc_tex, None, apply_root_ao=True))
            render_views(
                obj,
                [
                    (f"art006_{tag}_side.png", 8, -35, True),
                    (f"art006_{tag}_35.png", 35, -35, False),
                    (f"art006_{tag}_55.png", 55, 25, False),
                ],
            )

    # 5. ART-007 Rocks
    if not only_set or "ART-007" in only_set:
        rock_tex = repo / "ArtSource/Concepts_2D/Environment/Rocks/T_Rock_Mountain_D.png"
        for tag, fbx_name in (
            ("c01", "SM_Rock_Cliff_01.fbx"),
            ("c02", "SM_Rock_Cliff_02.fbx"),
            ("b01", "SM_Rock_Boulder_01.fbx"),
            ("b02", "SM_Rock_Boulder_02.fbx"),
        ):
            reset_render_scene(400, 400, samples=16)
            obj = import_render_mesh(repo / "Staging/Meshes/Rocks" / fbx_name)
            obj.data.materials.clear()
            obj.data.materials.append(build_rock_material(f"Mat_{tag}", rock_tex))
            render_views(
                obj,
                [
                    (f"art007_{tag}_side.png", 8, -35, True),
                    (f"art007_{tag}_35.png", 35, -35, False),
                    (f"art007_{tag}_55.png", 55, 30, False),
                ],
                ground_z=0.0,
            )

    # 6. ART-002 Water & Terrain Profile + Horizon Ring verification
    if not only_set or "ART-002" in only_set:
        reset_render_scene(640, 440, samples=12)
        gnd = bpy.data.objects.get("PreviewGround")
        if gnd:
            bpy.data.objects.remove(gnd, do_unlink=True)

        vars_cfg = json.loads((repo / "ArtSource/Terrain/HomeValley.vars.json").read_text(encoding="utf-8"))
        # Import helper from build_water_meshes to decode H16 without Pillow
        sys.path.insert(0, str(repo / "tools/dcc"))
        from build_water_meshes import load_h16_meters, catmull_rom_samples

        res_h, h_vals = load_h16_meters(repo / "Staging/Terrain/T_HomeValley_H16.png", vars_cfg)
        # Build a 316x316 terrain preview mesh (8 m spacing for valley overview + 2 m local pool crop)
        step = 4  # 631x631 = 4 m spacing -> crisp riverbank check!
        bm_t = bmesh.new()
        n_g = (res_h - 1) // step + 1
        verts_g = []
        for ry in range(n_g):
            row_idx = min(res_h - 1, ry * step)
            wy = -1260.0 + row_idx
            vrow = []
            for rx in range(n_g):
                col_idx = min(res_h - 1, rx * step)
                wx = -1260.0 + col_idx
                wz = h_vals[row_idx * res_h + col_idx]
                vrow.append(bm_t.verts.new(Vector((wx, wy, wz))))
            verts_g.append(vrow)
        for ry in range(n_g - 1):
            for rx in range(n_g - 1):
                bm_t.faces.new((verts_g[ry][rx], verts_g[ry][rx + 1], verts_g[ry + 1][rx + 1], verts_g[ry + 1][rx]))
        t_mesh = bpy.data.meshes.new("TerrainPreview")
        bm_t.to_mesh(t_mesh)
        bm_t.free()
        t_mesh.polygons.foreach_set("use_smooth", [True] * len(t_mesh.polygons))
        t_obj = bpy.data.objects.new("TerrainPreview", t_mesh)
        bpy.context.collection.objects.link(t_obj)
        t_mat = bpy.data.materials.new("TerrainMat")
        t_mat.use_nodes = True
        t_mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.38, 0.44, 0.24, 1.0)
        t_mat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.90
        t_obj.data.materials.append(t_mat)

        # Mount imported SM_StreamRibbon_01, SM_NaturalPool_01, and SM_HorizonRidgeRing at exact world coords!
        full_dense = catmull_rom_samples(vars_cfg["streamWaypointsMeters"], samples_per_seg=18)
        dense = [p for p in full_dense if -955.0 <= p[0] <= 565.0]
        cx_s = 0.5 * (min(p[0] for p in dense) + max(p[0] for p in dense))
        cy_s = 0.5 * (min(p[1] for p in dense) + max(p[1] for p in dense))
        zmin_s = min(p[2] for p in dense)

        w_mat = bpy.data.materials.new("WaterMat")
        w_mat.use_nodes = True
        w_bsdf = w_mat.node_tree.nodes["Principled BSDF"]
        w_bsdf.inputs["Base Color"].default_value = (0.08, 0.36, 0.44, 1.0)
        w_bsdf.inputs["Roughness"].default_value = 0.08

        stream_obj = import_render_mesh(repo / "Staging/Meshes/Water/SM_StreamRibbon_01.fbx")
        stream_obj.rotation_euler = (0.0, 0.0, 0.0)
        stream_obj.scale = (0.01, 0.01, 0.01)
        stream_obj.location = (cx_s, cy_s, zmin_s)
        stream_obj.data.materials.clear()
        stream_obj.data.materials.append(w_mat)

        pool_cfg = vars_cfg["naturalPoolMeters"]
        pool_obj = import_render_mesh(repo / "Staging/Meshes/Water/SM_NaturalPool_01.fbx")
        pool_obj.rotation_euler = (0.0, 0.0, 0.0)
        pool_obj.scale = (0.01, 0.01, 0.01)
        pool_obj.location = (float(pool_cfg["centerX"]), float(pool_cfg["centerY"]), float(pool_cfg["waterSurfaceZ"]) - 2.0)
        pool_obj.data.materials.clear()
        pool_obj.data.materials.append(w_mat)

        ring_obj = import_render_mesh(repo / "Staging/Meshes/Terrain/SM_HorizonRidgeRing.fbx")
        ring_obj.rotation_euler = (0.0, 0.0, 0.0)
        ring_obj.scale = (0.01, 0.01, 0.01)
        ring_obj.location = (0.0, 0.0, 0.0)
        r_mat = bpy.data.materials.new("RidgeMat")
        r_mat.use_nodes = True
        r_mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.34, 0.40, 0.48, 1.0)
        ring_obj.data.materials.clear()
        ring_obj.data.materials.append(r_mat)

        cam_data = bpy.data.cameras.new("WaterCam")
        cam_data.clip_end = 15000.0
        cam_data.lens = 35.0
        cam_obj = bpy.data.objects.new("WaterCam", cam_data)
        bpy.context.collection.objects.link(cam_obj)
        bpy.context.scene.camera = cam_obj

        water_shots = [
            ("art002_overview.png", (-680.0, -40.0, 320.0), (-120.0, 180.0, 12.0)),
            ("art002_pool.png", (-520.0, 100.0, 125.0), (-340.0, 220.0, 4.0)),
            ("art002_stream.png", (-120.0, -45.0, 68.0), (-15.0, 82.0, 8.0)),
            ("art002_horizon.png", (-420.0, -240.0, 180.0), (550.0, 260.0, 120.0)),
        ]
        for fname, loc, target in water_shots:
            cam_obj.location = Vector(loc)
            cam_obj.rotation_euler = (Vector(target) - Vector(loc)).normalized().to_track_quat("-Z", "Y").to_euler()
            bpy.context.scene.render.filepath = str(tiles_dir / fname)
            bpy.ops.render.render(write_still=True)
            print(f"[TILE] {fname}")

    return 0


if __name__ == "__main__":
    if _is_inside_blender():
        raise SystemExit(_run_blender())
    raise SystemExit(_run_wrapper())
