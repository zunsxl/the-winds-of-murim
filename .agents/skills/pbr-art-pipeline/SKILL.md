---
name: pbr-art-pipeline
description: >-
  Guides the ArtSource -> Staging -> Content art pipeline, Designer vs Technical
  Artist role split (PROC-003), PBR normal derivation, _ORM channel packing,
  LINT-ART-* staging validation, ArtSource/ART_README.md license tracking, and
  Radiant Celestial Courts art-direction compliance. Use when creating 2D source
  textures, packing PBR maps, writing tools/art/ scripts, or running
  art-inventory/art-quality gates. Don't use for C++ simulation code (use
  ue5-cpp-architecture).
---

# PBR Texture Packing, Art Staging & Linting (`PROC-003`)

Follow `docs/project-profile.md` (Section 3), `docs/decisions.md` (`PROC-003`, `ART-RULE-001`–`004`), and `docs/art-direction.md` (*Radiant Celestial Courts*).

## 1. Pipeline Flow & Role Split (`PROC-003`)

`ArtSource/` (Designer 2D source art, raw inputs, terrain specs, approved character base rigs) → `Staging/` (Technical Artist & Character Artist deterministic `.fbx`, packed `_ORM`/`_MSK`, 16-bit `_H16`, validated via `LINT-ART-*`) → `Content/` (headless `UnrealEditor-Cmd` batch import into `.uasset`/`.umap`).

- **Designer owns:** `docs/references/` look-dev mockups (NEVER shipped, including character turnarounds & livery palettes), 2D production source art under `ArtSource/Concepts_2D/` (UI, icons, trim sheets, cloth patterns, foliage cards, base textures, static fonts + `-LICENSE.txt`), `Direction` cells, and side-by-side `PT-N` visual capture review (`Mode D`; locking `Tier 2` baselines only after cold `Art Reviewer` `PASS` per `PROC-004`).
- **Technical Artist owns:** World/environment `tools/art/` PBR normal derivation, `_ORM` channel packing, `LINT-ART-*` validators, `tools/dcc/` Blender scripts (with contact-sheet render checkpoints and hybrid `ArtSource/Raw3D/` sourcing per `PROC-003`), `tools/terrain/` generators, `tools/ue_import/` world imports (with bounds & look-dev swatch checks), world Master Materials (`M_`), shared `MF_MurimWeatherSurface`, PCG, VFX (`NS_`), lighting, and post-process.
- **Character Artist owns:** End-to-end 3D characters (`tools/characters/`, `Staging/Characters/`, `Content/Entities/Characters/`): modular `SK_*` meshes, canonical `SKEL_*`, weight transfer & skeletal LOD bone reduction, `PHAT_*` & robe/cloth dynamics, character shaders/`_MSK` livery masks, UE5 IK Retargeting & `AS_*`/`AM_*`/`BS_*`/`ABP_*` animations, skeletal `LINT-ART-*`, and posed deformation + eye-level render checkpoints at close (`2–6 m`), mid-street and far crowd distances.
- **Art Reviewer (`PROC-004`, mandatory cold gate for `Tier 2`):** Read-only cold visual likeness, capture framing, and provenance review comparing **every** `PT-N` capture side-by-side against locked `docs/references/vX.Y.Z/` Look-Dev boards before `tests/playtest/baselines/` are locked.

## 2. Texture Naming, Packing & Size Invariants

| Suffix | Channels | Color Space | UE5 Compression | Rules |
| :--- | :--- | :--- | :--- | :--- |
| `T_*_D.png` | RGB or RGBA (8-bit) | sRGB | `TC_Default` | Power-of-two for mipmapped World/Effects textures; max `<= 8192` |
| `T_*_N.png` | RGB (8-bit, tangent-space, UE5 DirectX `-Y` green channel) | Linear (sRGB off) | `TC_Normalmap` | Power-of-two; never store roughness/AO in normal map |
| `T_*_ORM.png` | **R** = Ambient Occlusion, **G** = Roughness, **B** = Metallic (8-bit RGB) | Linear (sRGB off) | `TC_Masks` | Deterministic packing via `tools/art/`; power-of-two |
| `T_*_MSK.png` | Character livery / wear / aging channel mask (8-bit RGB/RGBA) | Linear (sRGB off) | `TC_Masks` | Power-of-two; drives modular cloth dye & aging without duplicating albedo sets |
| `T_*_H16.png` | Grayscale (16-bit) | Linear (sRGB off) | 16-bit heightmap | Terrain elevation; max `<= 8192` |
| UI / No-Mip Sprites | RGBA (8-bit) | sRGB | `TEXTUREGROUP_UI` | Non-POT permitted when `NoMipmaps`; obey sprite pivot/margin/alpha contract |

## 3. Provenance & Art Sourcing Rules (`ART-RULE-001`–`004`)

- **Original or Commercial-Licensed Only (`ART-RULE-003`):** Record every asset family, author/generator, and commercial license in `ArtSource/ART_README.md`. Static fonts (`.ttf`/`.otf`) must ship with a companion `<FontName>-LICENSE.txt`.
- **Zero Watermarks / Zero External IP Extraction:** Never ship `docs/references/` files or copied/traced assets from *Where Winds Meet* or any other game.
- **Third-Person Eye-Level Readability (`ART-RULE-002`, `DEC-093`):** Inspect hero cloth, hair and surface detail at `2–6 m` over-the-shoulder and material transitions in seamless walk-in furnished interiors. Check silhouette, value separation and broad material readability across streets, rooftops and open-world vistas. Preserve opaque botanical cluster fill inside foliage card UV quadrants and outward/upward card normals (`mean normal.z > 0`).
- **Stage 3 Celestial Direction (`ART-RULE-004`):** Pale-stone floating courts, familiar pavilion roofs, selective gold ornament, and controlled amber-jade/gold radiant geometry — not dark cosmic-ink crags.

## 4. Validation & Quality Gates

For `v0.2.0+`, respect per-tier texture budgets. Packaged verification pairs `Epic` 1440p60 flagship performance and cold visual sign-off with a `Low` 1080p60 automated floor regression check (`DEC-094`). Staging gates do not replace either check.

Run deterministic art gates before requesting UE5 import or Designer capture review:

```bash
# Validate spec art inventory
.venv/bin/python quality-gates/run_gates.py art-inventory --spec docs/specs/vX.Y.Z.md

# Validate ArtSource/ and Staging/ deliverables against Art Delivery Contracts
.venv/bin/python quality-gates/run_gates.py art-quality --spec docs/specs/vX.Y.Z-technical-spec.md

# After headless UE5 import, verify .uasset presence under Content/
.venv/bin/python quality-gates/run_gates.py art-quality --spec docs/specs/vX.Y.Z-technical-spec.md --require-imported
```
