---
name: blender-headless-bpy
description: >-
  Guides headless Blender 5.2 (bpy) 3D asset generation, UV unwrapping, auto-LOD
  generation, UCX_/UBX_/UCP_/USP_ collision hull creation, vertex-color wind
  encoding, and binary FBX 7.4+ export into Staging/ under tools/dcc/. Use when
  writing or debugging Blender Python scripts for environment meshes, foliage
  cards, or modular kits. Don't use for 3D skeletal characters or rigging (use
  character-rigging-bpy), UE5 Editor import (use ue5-python-import), or Gaea
  terrain generation (use terrain-gaea-pipeline).
---

# Headless Blender 5.2 (`bpy`) Asset Pipeline

All 3D procedural/cleanup assets in *The Winds of Murim* run deterministically via headless Blender scripts committed under `tools/dcc/`, exporting from `ArtSource/Raw3D/` or procedural specs into `Staging/`.

## 1. Headless Execution Command

Load `BLENDER_BIN` from `.env.local` (never hardcode user paths — `SP-2`):

```bash
"${BLENDER_BIN}" --background --factory-startup \
  --python "tools/dcc/<script>.py" -- --output "Staging/<subpath>/SM_<Asset>.fbx"
```

Always separate script arguments after `--` and parse `sys.argv[sys.argv.index("--") + 1:]` with `argparse`.

## 2. Mandatory FBX & Geometry Invariants (`docs/project-profile.md` & `art-quality`)

Every exported static or skeletal mesh must satisfy:
- **Coordinate System & Units:** **Z-up**, **X-forward**, **centimeters** (`scene.unit_settings.system = 'METRIC'`, `scale_length = 0.01`, `UnitScaleFactor = 1.0` in FBX).
- **FBX Format:** **Binary FBX 7.4+** (`bpy.ops.export_scene.fbx` defaults to binary; ASCII FBX fails `art-quality`).
- **Topology & Normals:** Triangulated (`use_mesh_modifiers = True`, explicit `Triangulate` modifier or `bmesh.ops.triangulate`), clean normals, zero non-manifold/degenerate zero-area faces. **Foliage Card Normal Invariant (`AQ-5`):** Leaf/needle/bamboo cards must orient outward and upward (`mean normal.z > 0.0`, never downward `-Z` cross-products that face away from sunlight and shade dark blue under `SkyLight`); `art-quality` `AQ-5` rejects foliage FBX meshes with `mean_normal_up < -0.15`.
- **Pivot:** Bottom-center at world origin `(0, 0, 0)` unless the spec's Part 1 contract specifies otherwise. Apply all transforms (`location`, `rotation`, `scale`) before export.
- **UV Channels:**
  - `UVMap` (UV0): Strictly within `[0, 1]` bounds (checked by `art-quality` `uv0_in_0_1`) matching the spec's texel density target.
  - `LightmapUV` (UV1): Non-overlapping lightmap unwrap when required by contract.
- **Vertex Colors / Custom Attributes:** Encode foliage/cloth attributes per Part 2 contract (typically R = wind weight, G = phase variation, B = branch/tip stiffness) using Blender 5.x `mesh.color_attributes` (avoid deprecated `vertex_colors` API).
- **Scene Cleanliness:** For static meshes (`SM_*`), export zero cameras, lights, armatures, or animations (`object_types={'MESH'}`, `bake_anim=False`). For skeletal meshes (`SK_*`), include only the contracted armature + mesh (`object_types={'ARMATURE', 'MESH'}`).

## 3. Collision Hulls (`UCX_` / `UBX_` / `UCP_` / `USP_`)

Bundle UE5 collision hulls in the same FBX alongside the render mesh `SM_<Name>`:
- Convex hull: `UCX_SM_<Name>_01`, `UCX_SM_<Name>_02`, ... (strictly convex, closed, low-poly).
- Box / Capsule / Sphere primitives: `UBX_SM_<Name>_01`, `UCP_SM_<Name>_01`, `USP_SM_<Name>_01`.
- Note: `quality-gates/gates/art_quality_gate.py` automatically excludes `UCX_`/`UBX_`/`UCP_`/`USP_` collision hulls from render-mesh counts while validating the primary `SM_*` render mesh.

## 4. Blender 5.2 API Practices

- Reset scenes cleanly (`--factory-startup` or purge orphan data-blocks) so outputs are 100% deterministic across runs.
- Use `bmesh` for procedural geometry, trim-sheet UV projection, and foliage card cutting rather than viewport-dependent `bpy.ops` calls where possible.
- Use `mesh.color_attributes.new(name="WindWeights", type='BYTE_COLOR', domain='CORNER')` instead of legacy `vertex_colors`.
- Seed any procedural variation explicitly from a CLI `--seed` integer (never wall-clock randomness).
- Exit with non-zero status on any assertion failure (`sys.exit(1)`).
- **Hybrid 3D Sourcing (`PROC-003`):** For hero `Tier 2: Production` organic/sculptural environment assets (gnarled pines, bamboo, fractured cliffs, statues/props), either iterate with rendered visual inspection until silhouettes match `docs/references/vX.Y.Z/` OR clean/process approved commercially licensed / CC0 base meshes under `ArtSource/Raw3D/` (`ART-RULE-003`) deterministically via `bpy` (UV/trim mapping, `WindWeights`, LODs, `UCX_`). Never ship blind one-shot procedural math (e.g., displaced icosphere boulders or sparse stick-figure pines). For 3D skeletal characters and rigging, use `character-rigging-bpy`.

## 5. Mandatory Render Checkpoint & Verification (`Tier 2: Production`)

Before exporting final FBXs or marking a DCC ticket complete:
1. **Headless Blender Contact-Sheet Render (`Saved/Previews/`):** Render non-committed `1024×1024` OIDN-denoised Cycles previews of every mesh with its real albedo/alpha texture. Include human-scale eye-level (`1.6–2.0 m` camera height), 3/4, side-elevation and silhouette views, plus rooftop/elevated views where relevant (`DEC-093`). Inspect them side-by-side against locked `docs/references/vX.Y.Z/` Look-Dev boards. Confirm joinery, furnished interior proportions, silhouette massing, card density, rock fracture, UV projection (no polar pinching), and outward/upward normal shading before committing.
2. **Staging Gate:** Validate exported FBX files in `Staging/` against the spec's Art Delivery Contract before UE5 import:

```bash
.venv/bin/python quality-gates/run_gates.py art-quality \
  --spec docs/specs/vX.Y.Z-technical-spec.md --art-dir Staging
```
