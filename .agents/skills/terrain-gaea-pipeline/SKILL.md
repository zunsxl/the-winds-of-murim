---
name: terrain-gaea-pipeline
description: >-
  Guides deterministic terrain generation using Gaea 2 Swarm (GAEA_SWARM) with
  parameterized .terrain templates and Python 16-bit grayscale (_H16) heightmap
  and hydraulic/thermal erosion scripts under tools/terrain/. Use when authoring
  or rebuilding landscape heightmaps, splat/weight masks, or WorldPartition
  terrain inputs in ArtSource/Terrain/ and Staging/. Don't use for static mesh
  generation (use blender-headless-bpy) or PBR _ORM packing (use
  pbr-art-pipeline).
---

# Terrain & Gaea 2 Headless Pipeline

Terrain assets for *The Winds of Murim* follow `docs/project-profile.md` (Section 2 & 3) and `docs/art-direction.md` (Section 5: broad fertile mountain valley, wooded slopes, waterways, cultivated terraces, and open slopes for formal sect courts).

## 1. Directory & Artifact Layout

- **`ArtSource/Terrain/`**: Parameterized Gaea 2 `.terrain` templates, vars JSON files (`schemaVersion` integer + deterministic seeds), and Python terrain generator specifications.
- **`tools/terrain/`**: Deterministic Python 16-bit heightmap (`_H16`), hydraulic/thermal erosion, terrace flattening, and biome weightmap generators.
- **`Staging/`**: Deterministic pre-import outputs:
  - `T_<Region>_H16.png` — 16-bit single-channel grayscale PNG heightmap (`bit_depth = 16`, linear / sRGB off).
  - Biome / slope / flow / terrace mask PNGs (`T_<Region>_Mask_*.png`, linear / sRGB off).

## 2. Gaea 2 Headless Execution (`GAEA_SWARM`)

Load `GAEA_SWARM` from `.env.local` (never hardcode user paths — `SP-2`):

```bash
"${GAEA_SWARM}" \
  --Filename "ArtSource/Terrain/<region>.terrain" \
  --vars "ArtSource/Terrain/<region>.vars.json" \
  --resolution 2017 \
  --output "Staging/Terrain/<region>"
```

Check exit status strictly and verify every expected `_H16` and mask file exists with non-zero size after execution (`SP-7`).

## 3. UE5 WorldPartition Landscape Sizing & Height Invariants

Use valid Unreal Engine Landscape resolutions so WorldPartition streaming grids align without seam stretching:
- Recommended component grid resolutions: `505×505`, `1009×1009`, `2017×2017`, `2521×2521` (`20×20` WorldPartition components), `4033×4033`, or `8129×8129` (must stay `<= 8192` per `project-profile.md` texture max size).
- **16-Bit Precision & No Periodic Striping:** Export strictly 16-bit unsigned integer grayscale (`0..65535`, PNG color type 0, bit depth 16). Never quantize heightmaps through 8-bit buffers (causes stair-stepping) and never add periodic sine-wave elevation stepping (`sin(height_m / period)`) onto slopes (creates artificial horizontal washboard/zebra striping).
- **Streambed Carve Depth:** Carve water troughs deep enough (`>= 100–160 cm` below water surface) so water `DepthFade` renders genuine translucent depth/reflection and terrain triangles never poke diagonally through shorelines.
- **Z-Scale Documentation:** Record exact UE5 Landscape Z-scale (`cm`) and XY vertex spacing in the terrain vars JSON and spec contract so Gameplay (`MurimCore` / `MurimGame`) and Technical Art share identical elevation bounds.

## 4. Python Erosion & Heightmap Scripts (`tools/terrain/`)

- Accept `--seed`, `--config`, and `--output` CLI arguments; produce bit-identical `_H16` outputs for identical inputs.
- Avoid hidden global RNG or timestamp-dependent filenames.
- Keep `ArtSource/Terrain/*.terrain` tracked via Git LFS (`.gitattributes`).
- **Shaded-Relief Preview Checkpoint (`Tier 2`):** Render a non-committed hillshade / slope / biome-mask preview PNG to `Saved/Previews/` and visually inspect it against the locked valley composition outline (`docs/references/vX.Y.Z/`) to confirm zero zebra striping, clean streambed/pool troughs, and exact landmark placement before committing.
- Verify heightmap dimensions, 16-bit depth, and channel count with `art-quality`:

```bash
.venv/bin/python quality-gates/run_gates.py art-quality \
  --spec docs/specs/vX.Y.Z-technical-spec.md --art-dir Staging
```
