#!/usr/bin/env python3
"""Headless Blender 5.2 contact-sheet renderer for v0.1.1 ARCH-004 Tier 2 visual inspection checkpoints.

Outputs strictly to gitignored Saved/Previews/DCC/ (NEVER committed):
  - Saved/Previews/DCC/ART-001-horizon.png        (3-tier SM_HorizonRidgeRing + SM_RidgeCloudBank_01)
  - Saved/Previews/DCC/ART-002-water-profile.png  (SM_StreamRibbon_01 + SM_NaturalPool_01 on 2521x2521 H16)
  - Saved/Previews/DCC/ART-003-deciduous.png      (3 deciduous trees: full canopy + bare winter twigs)
  - Saved/Previews/DCC/ART-004-pines.png          (2 gnarled mountain pines)
  - Saved/Previews/DCC/ART-005-bamboo.png         (2 tall graceful arching bamboo groves)
  - Saved/Previews/DCC/ART-006-groundcover.png    (all 5 groundcover variants incl. clearing turf & wildflowers)
  - Saved/Previews/DCC/ART-007-rocks-scree.png    (all 6 rock variants: 2 cliffs, 2 boulders, 2 scree clusters)
  - Saved/Previews/DCC/ART-016-willows.png        (both weeping willows: draping curtains + bare winter twigs)
  - Saved/Previews/DCC/ART-017-debris-cobbles.png (all 4 debris/cobble props: fern, fallen log, stone, cobbles)
  - Saved/Previews/DCC/ART-018-aquatic.png        (both aquatic flora props: water-lily + submerged rush at Z=0)

Run via Python wrapper:
  python tools/dcc/render_contact_sheets.py [--only ART-001,ART-016,...]
"""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
from pathlib import Path
from typing import List, Optional, Tuple


def _is_inside_blender() -> bool:
    try:
        import bpy  # noqa: F401
        return True
    except ImportError:
        return False


_DCC_DIR = Path(__file__).resolve().parent
if str(_DCC_DIR) not in sys.path:
    sys.path.insert(0, str(_DCC_DIR))

from dcc_env import load_env_local as _load_env_local, to_tool_path as _to_tool_path  # noqa: E402


def _run_wrapper() -> int:
    from PIL import Image, ImageDraw

    parser = argparse.ArgumentParser(description="Render v0.1.1 ARCH-004 Blender contact sheets to Saved/Previews/DCC/.")
    parser.add_argument("--only", default="", help="Optional comma-separated sheet IDs e.g. ART-016,ART-017")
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

    print("[PREVIEW] Rendering v0.1.1 contact sheet tiles in Blender 5.2 (Cycles CPU)...")
    proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if proc.returncode != 0:
        print(proc.stdout, file=sys.stderr)
        print(proc.stderr, file=sys.stderr)
        return proc.returncode
    for line in proc.stdout.splitlines():
        if line.startswith("[TILE]"):
            print(f"  {line}")

    sheets = {
        "ART-001": (
            "ART-001-horizon.png",
            "ART-001 / ART-008 — 3-Tier Overlapping SM_HorizonRidgeRing (720 m) & Drifting SM_RidgeCloudBank_01 (85 m)",
            [
                ("Horizon Ring North Vista (-18deg)", "art001_north.png"),
                ("Horizon Ring South Gorge Vista (-18deg)", "art001_south.png"),
                ("Horizon Ring Aerial 3-Band Parallax (-42deg)", "art001_aerial.png"),
                ("SM_RidgeCloudBank_01 Curved Ribbon (-28deg)", "art001_cloud_35.png"),
            ],
            2,
        ),
        "ART-002": (
            "ART-002-water-profile.png",
            "ART-002 WATER & SHALLOW COBBLE SHELF FIT — SM_StreamRibbon_01 + SM_NaturalPool_01 on 2521x2521 H16 (0 Pokes)",
            [
                ("Valley Stream-to-Pool Overview (-35deg)", "art002_overview.png"),
                ("Natural Pool & East Meadow (-35deg)", "art002_pool.png"),
                ("Mid-Stream Channel Closeup (-45deg)", "art002_stream.png"),
                ("Upper Stream & NE Escarpment (-30deg)", "art002_upper.png"),
            ],
            2,
        ),
        "ART-003": (
            "ART-003-deciduous.png",
            "ART-003 DECIDUOUS TREES (v0.1.1) — Side Ortho | -35 deg | -55 deg + Bare Winter Twigs (DEC-055 Option A)",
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
            "ART-004 MOUNTAIN PINES (v0.1.1) — Gnarled Chinese Ridge Pines (16.5 m & 13.0 m, T_Leaf_Pine_D bound)",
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
            "ART-005 BAMBOO GROVES (v0.1.1) — Tall Graceful Arching Culms (13.5 m & 11.0 m, T_Bamboo_CulmLeaf_D)",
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
            "ART-006 GROUNDCOVER (5 Variants) — Tall Grass (0.65m), Clearing Turf (0.24m), Wildflowers (0.48m), Reeds (1.5m), Shrub (1.2m)",
            [
                ("Grass_01 Side", "art006_g01_side.png"),
                ("Grass_01 -35deg", "art006_g01_35.png"),
                ("Grass_01 -55deg", "art006_g01_55.png"),
                ("ClearingTurf_01 Side", "art006_ct01_side.png"),
                ("ClearingTurf_01 -35deg", "art006_ct01_35.png"),
                ("ClearingTurf_01 -55deg", "art006_ct01_55.png"),
                ("Wildflower_01 Side", "art006_wf01_side.png"),
                ("Wildflower_01 -35deg", "art006_wf01_35.png"),
                ("Wildflower_01 -55deg", "art006_wf01_55.png"),
                ("Reed_01 Side", "art006_r01_side.png"),
                ("Reed_01 -35deg", "art006_r01_35.png"),
                ("Reed_01 -55deg", "art006_r01_55.png"),
                ("Shrub_01 Side", "art006_s01_side.png"),
                ("Shrub_01 -35deg", "art006_s01_35.png"),
                ("Shrub_01 -55deg", "art006_s01_55.png"),
            ],
            3,
        ),
        "ART-007": (
            "ART-007-rocks-scree.png",
            "ART-007 JIANGNAN LIMESTONE CLIFFS, BOULDERS & SCREE (6 Variants — T_Rock_Mountain_D bound)",
            [
                ("Cliff_01 Side (20m)", "art007_c01_side.png"),
                ("Cliff_01 -35deg", "art007_c01_35.png"),
                ("Cliff_01 -55deg", "art007_c01_55.png"),
                ("Cliff_02 Side (14m)", "art007_c02_side.png"),
                ("Cliff_02 -35deg", "art007_c02_35.png"),
                ("Cliff_02 -55deg", "art007_c02_55.png"),
                ("Boulder_01 Side (3.2m)", "art007_b01_side.png"),
                ("Boulder_01 -35deg", "art007_b01_35.png"),
                ("Boulder_01 -55deg", "art007_b01_55.png"),
                ("Boulder_02 Side (1.9m)", "art007_b02_side.png"),
                ("Boulder_02 -35deg", "art007_b02_35.png"),
                ("Boulder_02 -55deg", "art007_b02_55.png"),
                ("Scree_01 Side (3.5m)", "art007_sc01_side.png"),
                ("Scree_01 -35deg", "art007_sc01_35.png"),
                ("Scree_01 -55deg", "art007_sc01_55.png"),
                ("Scree_02 Side (2.2m)", "art007_sc02_side.png"),
                ("Scree_02 -35deg", "art007_sc02_35.png"),
                ("Scree_02 -55deg", "art007_sc02_55.png"),
            ],
            3,
        ),
        "ART-016": (
            "ART-016-willows.png",
            "ART-016 RIVERSIDE WEEPING WILLOWS — Full Draping Leaf Curtains + Bare Winter Hanging Branches (T_Leaf_Willow_D)",
            [
                ("Willow_01 Side (12.5m)", "art016_w01_side.png"),
                ("Willow_01 -35deg", "art016_w01_35.png"),
                ("Willow_01 -55deg", "art016_w01_55.png"),
                ("Willow_01 Bare Winter", "art016_w01_winter.png"),
                ("Willow_02 Side (10.0m)", "art016_w02_side.png"),
                ("Willow_02 -35deg", "art016_w02_35.png"),
                ("Willow_02 -55deg", "art016_w02_55.png"),
                ("Willow_02 Bare Winter", "art016_w02_winter.png"),
            ],
            4,
        ),
        "ART-017": (
            "ART-017-debris-cobbles.png",
            "ART-017 WOODLAND DEBRIS & SHORELINE COBBLES (4 Variants — T_Woodland_Debris_D 2x2 Atlas)",
            [
                ("Fern_01 Side", "art017_f01_side.png"),
                ("Fern_01 -35deg", "art017_f01_35.png"),
                ("Fern_01 -55deg", "art017_f01_55.png"),
                ("FallenLog_01 Side", "art017_l01_side.png"),
                ("FallenLog_01 -35deg", "art017_l01_35.png"),
                ("FallenLog_01 -55deg", "art017_l01_55.png"),
                ("GroundStone_01 Side", "art017_gs01_side.png"),
                ("GroundStone_01 -35deg", "art017_gs01_35.png"),
                ("GroundStone_01 -55deg", "art017_gs01_55.png"),
                ("CobbleScatter_01 Side", "art017_cs01_side.png"),
                ("CobbleScatter_01 -35deg", "art017_cs01_35.png"),
                ("CobbleScatter_01 -55deg", "art017_cs01_55.png"),
            ],
            3,
        ),
        "ART-018": (
            "ART-018-aquatic.png",
            "ART-018 CALM-POOL AQUATIC FLORA — Floating Water-Lily Cluster (Z=0) & Submerged Rush (-0.36m..+0.40m)",
            [
                ("WaterLily_01 Side", "art018_wl01_side.png"),
                ("WaterLily_01 -35deg", "art018_wl01_35.png"),
                ("WaterLily_01 -55deg", "art018_wl01_55.png"),
                ("SubmergedRush_01 Side (Z=0 water)", "art018_sr01_side.png"),
                ("SubmergedRush_01 -35deg", "art018_sr01_35.png"),
                ("SubmergedRush_01 -55deg", "art018_sr01_55.png"),
            ],
            3,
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

    def reset_render_scene(res_x: int = 380, res_y: int = 380, samples: int = 12, water_ground: bool = False) -> None:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = samples
        scene.cycles.use_denoising = False
        scene.cycles.max_bounces = 6
        scene.cycles.diffuse_bounces = 2
        scene.cycles.transparent_max_bounces = 128
        scene.render.resolution_x = res_x
        scene.render.resolution_y = res_y
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"

        world = bpy.data.worlds.new("LookDevWorld")
        scene.world = world
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Color"].default_value = (0.52, 0.66, 0.82, 1.0)
            bg.inputs["Strength"].default_value = 0.78

        sun_data = bpy.data.lights.new("SunKey", type="SUN")
        sun_data.energy = 3.8
        sun_data.color = (1.0, 0.96, 0.88)
        sun_obj = bpy.data.objects.new("SunKey", sun_data)
        sun_obj.rotation_euler = (math.radians(48.0), math.radians(12.0), math.radians(-38.0))
        bpy.context.collection.objects.link(sun_obj)

        bpy.ops.mesh.primitive_circle_add(vertices=48, radius=30.0, fill_type="NGON", location=(0, 0, 0))
        gnd = bpy.context.active_object
        gnd.name = "PreviewGround"
        gmat = bpy.data.materials.new("PreviewGroundMat")
        gmat.use_nodes = True
        bsdf = gmat.node_tree.nodes.get("Principled BSDF")
        if water_ground:
            bsdf.inputs["Base Color"].default_value = (0.09, 0.34, 0.38, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.14
            bsdf.inputs["Alpha"].default_value = 0.65
        else:
            bsdf.inputs["Base Color"].default_value = (0.24, 0.30, 0.18, 1.0)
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
        bsdf.inputs["Roughness"].default_value = 0.66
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
            ao_ramp = nt.nodes.new("ShaderNodeMapRange")
            ao_ramp.inputs["To Min"].default_value = 0.50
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

    def build_solid_material(name: str, tex_path: Path, roughness: float = 0.84) -> bpy.types.Material:
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        bsdf.inputs["Roughness"].default_value = roughness
        img = nt.nodes.new("ShaderNodeTexImage")
        img.image = bpy.data.images.load(str(tex_path), check_existing=True)
        nt.links.new(img.outputs["Color"], bsdf.inputs["Base Color"])
        return mat

    def strip_leaf_cards_for_winter(obj: bpy.types.Object) -> None:
        mesh = obj.data
        cattr = mesh.color_attributes.get("WindWeights")
        if cattr is None:
            return
        leaf_poly_indices = {
            p.index
            for p in mesh.polygons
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

    def render_views(
        obj: bpy.types.Object,
        view_specs: List[Tuple[str, float, float, bool]],
        ground_z: float = 0.0,
    ) -> None:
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
            gnd.scale = (max(radius * 0.16, 0.2), max(radius * 0.16, 0.2), 1.0)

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
                cam_data.clip_end = 18000.0
            else:
                cam_data.type = "PERSP"
                cam_data.lens = 45.0
                cam_data.clip_end = 18000.0
            bpy.context.scene.render.filepath = str(tiles_dir / fname)
            bpy.ops.render.render(write_still=True)
            print(f"[TILE] {fname}")

        bpy.data.objects.remove(cam_obj, do_unlink=True)

    # 1. ART-001 & ART-008 Horizon Ridge Ring (with seated 2521x2521 Landscape rim at UE5 yaw=26, z_scale=0.78) & Ridge Cloud Bank
    if not only_set or "ART-001" in only_set:
        reset_render_scene(580, 380, samples=10)
        gnd = bpy.data.objects.get("PreviewGround")
        if gnd:
            bpy.data.objects.remove(gnd, do_unlink=True)

        # Seat the 2521x2521 Landscape inside the horizon ring to visually verify zero rim gap seam!
        vars_cfg_h = json.loads((repo / "ArtSource/Terrain/HomeValley.vars.json").read_text(encoding="utf-8"))
        sys.path.insert(0, str(repo / "tools/dcc"))
        from build_water_meshes import load_h16_meters

        res_h1, h_vals1 = load_h16_meters(repo / "Staging/Terrain/T_HomeValley_H16.png", vars_cfg_h)
        step_h = 8
        bm_th = bmesh.new()
        n_gh = (res_h1 - 1) // step_h + 1
        vg_h = []
        for ry in range(n_gh):
            row_idx = min(res_h1 - 1, ry * step_h)
            wy = -1260.0 + row_idx
            vrow = []
            for rx in range(n_gh):
                col_idx = min(res_h1 - 1, rx * step_h)
                wx = -1260.0 + col_idx
                wz = h_vals1[row_idx * res_h1 + col_idx]
                vrow.append(bm_th.verts.new(Vector((wx, wy, wz))))
            vg_h.append(vrow)
        for ry in range(n_gh - 1):
            for rx in range(n_gh - 1):
                bm_th.faces.new((vg_h[ry][rx], vg_h[ry][rx + 1], vg_h[ry + 1][rx + 1], vg_h[ry + 1][rx]))
        th_mesh = bpy.data.meshes.new("LandscapeRimPreview")
        bm_th.to_mesh(th_mesh)
        bm_th.free()
        th_mesh.polygons.foreach_set("use_smooth", [True] * len(th_mesh.polygons))
        th_obj = bpy.data.objects.new("LandscapeRimPreview", th_mesh)
        bpy.context.collection.objects.link(th_obj)
        th_mat = bpy.data.materials.new("LandscapeRimMat")
        th_mat.use_nodes = True
        th_mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.32, 0.42, 0.24, 1.0)
        th_mat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.90
        th_obj.data.materials.append(th_mat)

        ring_obj = import_render_mesh(repo / "Staging/Meshes/Terrain/SM_HorizonRidgeRing.fbx")
        ring_obj.rotation_euler = (0.0, 0.0, math.radians(26.0))
        ring_obj.scale = (0.01, 0.01, 0.01 * 0.78)
        ring_obj.location = (0.0, 0.0, 0.0)
        r_mat = bpy.data.materials.new("HorizonRidgeMat")
        r_mat.use_nodes = True
        r_bsdf = r_mat.node_tree.nodes["Principled BSDF"]
        r_bsdf.inputs["Base Color"].default_value = (0.36, 0.43, 0.52, 1.0)
        r_bsdf.inputs["Roughness"].default_value = 0.88
        ring_obj.data.materials.clear()
        ring_obj.data.materials.append(r_mat)

        cam_data = bpy.data.cameras.new("HorizCam")
        cam_data.clip_end = 20000.0
        cam_data.lens = 34.0
        cam_obj = bpy.data.objects.new("HorizCam", cam_data)
        bpy.context.collection.objects.link(cam_obj)
        bpy.context.scene.camera = cam_obj

        for fname, loc, target in (
            ("art001_north.png", (-450.0, -180.0, 260.0), (2600.0, 420.0, 260.0)),
            ("art001_south.png", (380.0, 120.0, 260.0), (-2900.0, -120.0, 220.0)),
            ("art001_aerial.png", (-2400.0, -2400.0, 2400.0), (400.0, 400.0, 220.0)),
        ):
            cam_obj.location = Vector(loc)
            cam_obj.rotation_euler = (Vector(target) - Vector(loc)).normalized().to_track_quat("-Z", "Y").to_euler()
            bpy.context.scene.render.filepath = str(tiles_dir / fname)
            bpy.ops.render.render(write_still=True)
            print(f"[TILE] {fname}")

        # Standalone curved SM_RidgeCloudBank_01 check against rich alpine sky so curved veil reads unmistakably
        reset_render_scene(580, 380, samples=12)
        bg = bpy.context.scene.world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Color"].default_value = (0.16, 0.26, 0.42, 1.0)
            bg.inputs["Strength"].default_value = 0.90
        gnd = bpy.data.objects.get("PreviewGround")
        if gnd:
            bpy.data.objects.remove(gnd, do_unlink=True)
        cloud_obj = import_render_mesh(repo / "Staging/Meshes/Terrain/SM_RidgeCloudBank_01.fbx")
        cloud_obj.rotation_euler = (0.0, 0.0, 0.0)
        cloud_obj.scale = (0.01, 0.01, 0.01)
        cloud_obj.location = (0.0, 0.0, 0.0)
        bpy.context.view_layer.update()
        c_mat = bpy.data.materials.new("CloudMat")
        c_mat.use_nodes = True
        c_bsdf = c_mat.node_tree.nodes["Principled BSDF"]
        c_bsdf.inputs["Base Color"].default_value = (0.96, 0.98, 1.00, 1.0)
        c_bsdf.inputs["Roughness"].default_value = 0.88
        c_bsdf.inputs["Alpha"].default_value = 0.85
        cloud_obj.data.materials.clear()
        cloud_obj.data.materials.append(c_mat)
        render_views(cloud_obj, [("art001_cloud_35.png", 26, -55, False)], ground_z=0.0)

    # 2. ART-002 Water & Deepened Terrain + Cobble Shelf Profile
    if not only_set or "ART-002" in only_set:
        reset_render_scene(580, 380, samples=10)
        gnd = bpy.data.objects.get("PreviewGround")
        if gnd:
            bpy.data.objects.remove(gnd, do_unlink=True)

        vars_cfg = json.loads((repo / "ArtSource/Terrain/HomeValley.vars.json").read_text(encoding="utf-8"))
        sys.path.insert(0, str(repo / "tools/dcc"))
        from build_water_meshes import load_h16_meters, catmull_rom_samples

        res_h, h_vals = load_h16_meters(repo / "Staging/Terrain/T_HomeValley_H16.png", vars_cfg)
        step = 4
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
        t_mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.30, 0.40, 0.22, 1.0)
        t_mat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.90
        t_obj.data.materials.append(t_mat)

        full_dense = catmull_rom_samples(vars_cfg["streamWaypointsMeters"], samples_per_seg=18)
        dense = [p for p in full_dense if -955.0 <= p[0] <= 565.0]
        cx_s = 0.5 * (min(p[0] for p in dense) + max(p[0] for p in dense))
        cy_s = 0.5 * (min(p[1] for p in dense) + max(p[1] for p in dense))
        zmin_s = min(p[2] for p in dense)

        w_mat = bpy.data.materials.new("WaterMat")
        w_mat.use_nodes = True
        w_bsdf = w_mat.node_tree.nodes["Principled BSDF"]
        w_bsdf.inputs["Base Color"].default_value = (0.09, 0.39, 0.42, 1.0)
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

        cam_data = bpy.data.cameras.new("WaterCam")
        cam_data.clip_end = 15000.0
        cam_data.lens = 35.0
        cam_obj = bpy.data.objects.new("WaterCam", cam_data)
        bpy.context.collection.objects.link(cam_obj)
        bpy.context.scene.camera = cam_obj

        for fname, loc, target in (
            ("art002_overview.png", (-680.0, -40.0, 320.0), (-120.0, 180.0, 12.0)),
            ("art002_pool.png", (-520.0, 100.0, 125.0), (-340.0, 220.0, 4.0)),
            ("art002_stream.png", (-120.0, -45.0, 68.0), (-15.0, 82.0, 8.0)),
            ("art002_upper.png", (140.0, 50.0, 165.0), (410.0, 330.0, 68.0)),
        ):
            cam_obj.location = Vector(loc)
            cam_obj.rotation_euler = (Vector(target) - Vector(loc)).normalized().to_track_quat("-Z", "Y").to_euler()
            bpy.context.scene.render.filepath = str(tiles_dir / fname)
            bpy.ops.render.render(write_still=True)
            print(f"[TILE] {fname}")

    # 3. ART-003 Deciduous Trees (Full Canopy + Bare Winter Twigs)
    if not only_set or "ART-003" in only_set:
        leaf_d = repo / "ArtSource/Concepts_2D/Environment/Foliage/T_Leaf_Deciduous_D.png"
        bark_d = repo / "ArtSource/Concepts_2D/Environment/Foliage/T_Bark_Deciduous_D.png"
        for tag, fbx_name, views in (
            ("d01", "SM_Tree_Deciduous_01.fbx", [("art003_d01_side.png", 6, -35, True), ("art003_d01_35.png", 35, -35, False), ("art003_d01_55.png", 55, 25, False)]),
            ("d02", "SM_Tree_Deciduous_02.fbx", [("art003_d02_35.png", 35, -35, False)]),
            ("d03", "SM_Tree_Deciduous_03.fbx", [("art003_d03_side.png", 6, -35, True), ("art003_d03_35.png", 35, -35, False), ("art003_d03_55.png", 55, 25, False)]),
        ):
            reset_render_scene(340, 340, samples=12)
            obj = import_render_mesh(repo / "Staging/Meshes/Foliage" / fbx_name)
            obj.data.materials.clear()
            obj.data.materials.append(build_foliage_material(f"Mat_{tag}", leaf_d, bark_d, winter_bare=False))
            render_views(obj, views)
            strip_leaf_cards_for_winter(obj)
            obj.data.materials.clear()
            obj.data.materials.append(build_foliage_material(f"Mat_{tag}_W", leaf_d, bark_d, winter_bare=True))
            render_views(obj, [(f"art003_{tag}_winter.png", 18, -35, False)])

    # 4. ART-004 Mountain Pines
    if not only_set or "ART-004" in only_set:
        leaf_p = repo / "ArtSource/Concepts_2D/Environment/Foliage/T_Leaf_Pine_D.png"
        bark_p = repo / "ArtSource/Concepts_2D/Environment/Foliage/T_Bark_Pine_D.png"
        for tag, fbx_name in (("p01", "SM_Tree_Pine_01.fbx"), ("p02", "SM_Tree_Pine_02.fbx")):
            reset_render_scene(380, 380, samples=12)
            obj = import_render_mesh(repo / "Staging/Meshes/Foliage" / fbx_name)
            obj.data.materials.clear()
            obj.data.materials.append(build_foliage_material(f"Mat_{tag}", leaf_p, bark_p))
            render_views(obj, [(f"art004_{tag}_side.png", 6, -45, True), (f"art004_{tag}_35.png", 35, -35, False), (f"art004_{tag}_55.png", 55, 25, False)])

    # 5. ART-005 Bamboo Groves
    if not only_set or "ART-005" in only_set:
        bam_tex = repo / "ArtSource/Concepts_2D/Environment/Foliage/T_Bamboo_CulmLeaf_D.png"
        for tag, fbx_name in (("b01", "SM_Bamboo_Grove_01.fbx"), ("b02", "SM_Bamboo_Grove_02.fbx")):
            reset_render_scene(380, 380, samples=12)
            obj = import_render_mesh(repo / "Staging/Meshes/Foliage" / fbx_name)
            obj.data.materials.clear()
            obj.data.materials.append(build_foliage_material(f"Mat_{tag}", bam_tex, None))
            render_views(obj, [(f"art005_{tag}_side.png", 6, -40, True), (f"art005_{tag}_35.png", 35, -35, False), (f"art005_{tag}_55.png", 55, 25, False)])

    # 6. ART-006 Groundcover (all 5 variants)
    if not only_set or "ART-006" in only_set:
        gc_tex = repo / "ArtSource/Concepts_2D/Environment/Foliage/T_Groundcover_Atlas_D.png"
        wf_tex = repo / "ArtSource/Concepts_2D/Environment/Foliage/T_Wildflower_Atlas_D.png"
        for tag, fbx_name, tex_p in (
            ("g01", "SM_Groundcover_Grass_01.fbx", gc_tex),
            ("ct01", "SM_Groundcover_ClearingTurf_01.fbx", gc_tex),
            ("wf01", "SM_Groundcover_Wildflower_01.fbx", wf_tex),
            ("r01", "SM_Groundcover_Reed_01.fbx", gc_tex),
            ("s01", "SM_Groundcover_Shrub_01.fbx", gc_tex),
        ):
            reset_render_scene(340, 340, samples=12)
            obj = import_render_mesh(repo / "Staging/Meshes/Foliage" / fbx_name)
            obj.data.materials.clear()
            obj.data.materials.append(build_foliage_material(f"Mat_{tag}", tex_p, None, apply_root_ao=True))
            render_views(obj, [(f"art006_{tag}_side.png", 8, -35, True), (f"art006_{tag}_35.png", 35, -35, False), (f"art006_{tag}_55.png", 55, 25, False)])

    # 7. ART-007 Stratified Limestone Cliffs, Boulders & Scree (all 6 variants)
    if not only_set or "ART-007" in only_set:
        rock_tex = repo / "ArtSource/Concepts_2D/Environment/Rocks/T_Rock_Mountain_D.png"
        for tag, fbx_name in (
            ("c01", "SM_Rock_Cliff_01.fbx"),
            ("c02", "SM_Rock_Cliff_02.fbx"),
            ("b01", "SM_Rock_Boulder_01.fbx"),
            ("b02", "SM_Rock_Boulder_02.fbx"),
            ("sc01", "SM_Rock_Scree_01.fbx"),
            ("sc02", "SM_Rock_Scree_02.fbx"),
        ):
            reset_render_scene(340, 340, samples=12)
            obj = import_render_mesh(repo / "Staging/Meshes/Rocks" / fbx_name)
            obj.data.materials.clear()
            obj.data.materials.append(build_solid_material(f"Mat_{tag}", rock_tex))
            render_views(obj, [(f"art007_{tag}_side.png", 8, -35, True), (f"art007_{tag}_35.png", 35, -35, False), (f"art007_{tag}_55.png", 55, 30, False)], ground_z=0.0)

    # 8. ART-016 Riverside Weeping Willows (Full Curtains + Bare Winter Hanging Branches)
    if not only_set or "ART-016" in only_set:
        leaf_w = repo / "ArtSource/Concepts_2D/Environment/Foliage/T_Leaf_Willow_D.png"
        bark_w = repo / "ArtSource/Concepts_2D/Environment/Foliage/T_Bark_Willow_D.png"
        for tag, fbx_name in (("w01", "SM_Tree_Willow_01.fbx"), ("w02", "SM_Tree_Willow_02.fbx")):
            reset_render_scene(360, 360, samples=12)
            obj = import_render_mesh(repo / "Staging/Meshes/Foliage" / fbx_name)
            obj.data.materials.clear()
            obj.data.materials.append(build_foliage_material(f"Mat_{tag}", leaf_w, bark_w, winter_bare=False))
            render_views(obj, [(f"art016_{tag}_side.png", 6, -40, True), (f"art016_{tag}_35.png", 35, -35, False), (f"art016_{tag}_55.png", 55, 25, False)])
            strip_leaf_cards_for_winter(obj)
            obj.data.materials.clear()
            obj.data.materials.append(build_foliage_material(f"Mat_{tag}_W", leaf_w, bark_w, winter_bare=True))
            render_views(obj, [(f"art016_{tag}_winter.png", 14, -40, False)])

    # 9. ART-017 Woodland Debris & Shoreline Cobbles (all 4 variants)
    if not only_set or "ART-017" in only_set:
        deb_tex = repo / "ArtSource/Concepts_2D/Environment/Debris/T_Woodland_Debris_D.png"
        for tag, fbx_name, is_fern in (
            ("f01", "SM_Debris_Fern_01.fbx", True),
            ("l01", "SM_Debris_FallenLog_01.fbx", False),
            ("gs01", "SM_Debris_GroundStone_01.fbx", False),
            ("cs01", "SM_Debris_CobbleScatter_01.fbx", False),
        ):
            reset_render_scene(340, 340, samples=12)
            obj = import_render_mesh(repo / "Staging/Meshes/Debris" / fbx_name)
            obj.data.materials.clear()
            if is_fern:
                obj.data.materials.append(build_foliage_material(f"Mat_{tag}", deb_tex, None, apply_root_ao=True))
            else:
                obj.data.materials.append(build_solid_material(f"Mat_{tag}", deb_tex, roughness=0.80))
            render_views(obj, [(f"art017_{tag}_side.png", 8, -35, True), (f"art017_{tag}_35.png", 35, -35, False), (f"art017_{tag}_55.png", 55, 30, False)], ground_z=0.0)

    # 10. ART-018 Calm-Pool Aquatic Flora (Water-Lily & Submerged Rush with Z=0 translucent waterline)
    if not only_set or "ART-018" in only_set:
        aq_tex = repo / "ArtSource/Concepts_2D/Environment/Aquatic/T_Aquatic_Flora_D.png"
        for tag, fbx_name in (("wl01", "SM_Aquatic_WaterLily_01.fbx"), ("sr01", "SM_Aquatic_SubmergedRush_01.fbx")):
            reset_render_scene(360, 360, samples=12, water_ground=True)
            obj = import_render_mesh(repo / "Staging/Meshes/Aquatic" / fbx_name)
            obj.data.materials.clear()
            obj.data.materials.append(build_foliage_material(f"Mat_{tag}", aq_tex, None, apply_root_ao=False))
            render_views(obj, [(f"art018_{tag}_side.png", 10, -35, True), (f"art018_{tag}_35.png", 35, -35, False), (f"art018_{tag}_55.png", 55, 25, False)], ground_z=0.0)

    return 0


if __name__ == "__main__":
    if _is_inside_blender():
        raise SystemExit(_run_blender())
    raise SystemExit(_run_wrapper())
