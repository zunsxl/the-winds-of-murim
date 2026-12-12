---
name: ue5-python-import
description: >-
  Guides headless Unreal Engine 5.8 Python asset import, Material Instance
  wiring, PCG/WorldPartition Data Layer automation, and UnrealEditor-Cmd
  commandlet execution under tools/ue_import/. Use when importing staged FBX,
  PNG, _ORM, _H16, or font assets from Staging/ into Content/, or wiring Part 2
  Code-to-Tech-Art material parameters. Don't use for 3D skeletal character /
  animation / IK Retargeting pipelines (use ue5-skeletal-anim-pipeline), Blender
  mesh authoring (use blender-headless-bpy), or C++ gameplay code (use
  ue5-cpp-architecture).
---

# UE5.8 Headless Python Asset Import & Wiring

All `Content/` `.uasset` and `.umap` deliverables for *The Winds of Murim* must be produced via deterministic headless scripts under `tools/ue_import/` rather than manual editor clicks (`PROC-003`).

## 1. Headless Execution Command

Load tool paths from `.env.local` (never hardcode machine paths in committed scripts — `SP-2`):

```bash
"${UE_EDITOR_CMD}" TheWindsOfMurim.uproject \
  -ExecutePythonScript="tools/ue_import/<script>.py" \
  -unattended -nop4 -nosplash -nosound -nullrhi -stdout -FullStdOutLogOutput
```

Required UE5 plugins: `PythonScriptPlugin`, `EditorScriptingUtilities`, `PCG`, `WorldPartition`.

## 2. Asset Naming Prefixes & Texture Import Settings

Enforce `docs/project-profile.md` Section 3 and `art-quality` gate contracts:

| Prefix / Suffix | Asset Type | Required UE5 Import Invariants |
| :--- | :--- | :--- |
| `T_*_D` | Albedo / Diffuse texture | `sRGB = True`, `TC_Default`, World/Effects mipmaps enabled |
| `T_*_N` | Tangent-space Normal map | `sRGB = False`, `TC_Normalmap` |
| `T_*_ORM` | Packed AO (R) / Roughness (G) / Metallic (B) | `sRGB = False`, `TC_Masks` |
| `T_*_H16` | 16-bit grayscale heightmap | `sRGB = False`, 16-bit grayscale, no lossy compression |
| `T_*` (UI / sprites) | UI icons & 2D sprites | `sRGB = True`, `TEXTUREGROUP_UI`, `MipGenSettings = TMGS_NoMipmaps` (non-POT permitted when no-mip) |
| `SM_*` | Static Mesh (from binary FBX 7.4+) | `import_mesh = True`, `combine_meshes = True`, preserve bundled `UCX_`/`UBX_`/`UCP_`/`USP_` collision (`auto_generate_collision = False` when custom hulls exist) |
| `SK_*` | Skeletal Mesh | `import_as_skeletal = True`, canonical skeleton/physics asset per spec contract (see `ue5-skeletal-anim-pipeline`) |
| `M_*` / `MI_*` / `MF_*` | Master Material / Instance / Function | Reuse existing `Content/Core/M_*` Master Materials before creating new ones |
| `NS_*` | Niagara System | Stored under `Content/VFX/` |

## 3. Content Layout & Level Isolation

- `Content/Core/` — Master Materials (`M_`), Material Functions (`MF_`), Material Parameter Collections.
- `Content/Environment/` — Landscapes, Biomes, Modular Kits, Foliage, PCG Graphs.
- `Content/Entities/` — Characters, Props, Interactables.
- `Content/VFX/` — Niagara Systems (`NS_`).
- `Content/UI/` — Widgets, Icons, Fonts.
- `Content/Maps/` — Persistent levels + isolated Data Layers / Sublevels per `ARCH-NNN` ticket (Binary & LFS Lock Rule). For WorldPartition OFPA levels, the owning ticket must also own `Content/__ExternalActors__/Maps/<Level>/` and `Content/__ExternalObjects__/Maps/<Level>/`. Never silently rip out a contracted `ALandscape` and substitute a coarse `StaticMesh` to work around an `Owns` omission—escalate to the Orchestrator / Software Architect immediately.

## 4. Script Implementation Checklist

1. **Pre-Import Gate:** Validate `Staging/` inputs with `LINT-ART-*` / `art-quality` before launching `UnrealEditor-Cmd`.
2. **Idempotent Batch Import:** Use `unreal.AssetImportTask` + `unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(...)` with `automated = True`, `replace_existing = True`, and `save = True`.
3. **Explicit Settings & Post-Import Bounds Verification:** Apply `srgb`, `compression_settings`, `lod_group`, `mip_gen_settings`, and `filter` explicitly after import, set `convert_scene_unit = False` when FBX assets are already authored in centimeters (`UnitScaleFactor = 1.0`), verify imported `SM_*` `get_bounding_box()` Z-extents match contracted `height_m ± 10%` (catch `100×` import scale bugs immediately—never mask them with downstream `0.01×` placement hacks), and call `unreal.EditorAssetLibrary.save_loaded_asset(asset)`.
4. **Material & Niagara Fidelity (`Part 2` Contract):** Bind `MaterialEditingLibrary.set_material_instance_texture_parameter_value` / scalar / vector parameters using the exact parameter names and Custom Primitive Data indices defined in `docs/specs/vX.Y.Z-technical-spec.md`. Keep foliage/terrain seasonal grading luminance-preserving (never wash out painted albedos/blossoms with `lum * 4 + offset`), use world-aligned triplanar projection on rocks to avoid UV seams/pinching, and author real Niagara emitter behaviors (never clone unrelated templates like `FountainLightweight` as WPO stubs—escalate missing templates instead).
5. **Non-Zero Exit on Error:** Raise/exit non-zero if any import task produces empty `imported_object_paths` or missing target assets (`SP-7`).

## 5. Look-Dev Swatch Checkpoint & Verification

1. **Intermediate Look-Dev Swatches (`Tier 2: Production`):** Before handing off `Content/Core/` materials or `Content/VFX/` to level assembly, render non-committed preview swatches (`Saved/Previews/`) covering lighting/season/weather states (Spring/Summer/Autumn/Winter foliage & snow, water depth/reflections, Niagara precipitation) and inspect them side-by-side against locked `docs/references/vX.Y.Z/` boards.
2. **Import Gate:** After headless import, verify every contracted source file has its imported `.uasset` under `Content/`:

```bash
.venv/bin/python quality-gates/run_gates.py art-quality \
  --spec docs/specs/vX.Y.Z-technical-spec.md --require-imported
```
