---
name: ue5-python-import
description: >-
  Guides headless Unreal Engine 5.8 Python asset import, Material Instance
  wiring, PCG/WorldPartition Data Layer automation, and UnrealEditor-Cmd
  commandlet execution under tools/ue_import/. Use when importing staged FBX,
  PNG, _ORM, _H16, or font assets from Staging/ into Content/, or wiring Part 2
  Code-to-Tech-Art material parameters. Don't use for Blender mesh authoring
  (use blender-headless-bpy) or C++ gameplay code (use ue5-cpp-architecture).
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
| `SK_*` | Skeletal Mesh | `import_as_skeletal = True`, skeleton/physics asset per spec contract |
| `M_*` / `MI_*` / `MF_*` | Master Material / Instance / Function | Reuse existing `Content/Core/M_*` Master Materials before creating new ones |
| `NS_*` | Niagara System | Stored under `Content/VFX/` |

## 3. Content Layout & Level Isolation

- `Content/Core/` — Master Materials (`M_`), Material Functions (`MF_`), Material Parameter Collections.
- `Content/Environment/` — Landscapes, Biomes, Modular Kits, Foliage, PCG Graphs.
- `Content/Entities/` — Characters, Props, Interactables.
- `Content/VFX/` — Niagara Systems (`NS_`).
- `Content/UI/` — Widgets, Icons, Fonts.
- `Content/Maps/` — Persistent levels + isolated Data Layers / Sublevels per `ARCH-NNN` ticket (Binary & LFS Lock Rule).

## 4. Script Implementation Checklist

1. **Pre-Import Gate:** Validate `Staging/` inputs with `LINT-ART-*` / `art-quality` before launching `UnrealEditor-Cmd`.
2. **Idempotent Batch Import:** Use `unreal.AssetImportTask` + `unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(...)` with `automated = True`, `replace_existing = True`, and `save = True`.
3. **Explicit Settings:** Apply `srgb`, `compression_settings`, `lod_group`, `mip_gen_settings`, and `filter` explicitly after import, then call `unreal.EditorAssetLibrary.save_loaded_asset(asset)`.
4. **Material Instance Wiring (`Part 2` Contract):** Bind `MaterialEditingLibrary.set_material_instance_texture_parameter_value` / scalar / vector parameters using the exact parameter names and Custom Primitive Data indices defined in `docs/specs/vX.Y.Z-technical-spec.md`.
5. **Non-Zero Exit on Error:** Raise/exit non-zero if any import task produces empty `imported_object_paths` or missing target assets (`SP-7`).

## 5. Verification

After headless import, verify every contracted source file has its imported `.uasset` under `Content/`:

```bash
.venv/bin/python quality-gates/run_gates.py art-quality \
  --spec docs/specs/vX.Y.Z-technical-spec.md --require-imported
```
