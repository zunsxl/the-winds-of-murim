# v0.1.0 production art sources

Work for [PR #3](https://github.com/zunsxl/the-winds-of-murim/pull/3) on `v0.1.0-spec`, based on `f9ab0821b0820685a6d9d0e0979361825a4288d7`. The owner authorized production art, completion of the art contract, a same-profile Designer reviewer, and Python image preparation. The reiterated fidelity target is the approved naturalistic world inspired by Where Winds Meet.

**The revised production sources are ready for integration.** `ArtSource/v0.1.0/` contains all **122 contracted source files: 101 PNGs, 19 binary FBXs and two static fonts**, plus three licence sidecars. The fidelity pass replaced **47 textures and all 19 meshes**. The full source art-quality gate passes with no findings. Independent Designer review found no remaining blocking source defect.

**The complete art contract is not closed.** This is source readiness, not final landscape quality, Unreal import, packaged-build testing or owner PT-27 acceptance. There is no Unreal project in this checkout. No game code, gameplay data or Unreal project metadata was produced. The contracted sources and curated evidence use scoped Git LFS tracking. The owner approved the presented artwork and instructed publication with “Approved. Push it to the PR.” ([DEC-062](../../../decisions.md)). Browse the [10-page portfolio](portfolio/The-Winds-of-Murim-Art-Portfolio.pdf) or [portfolio overview](portfolio/portfolio-overview.jpg). The initial publication attempt received HTTP 403; GitHub write access was subsequently confirmed for the authorized retry. See [publication history](publication-status.json). See the [WWM iteration record](wwm-review/README.md) for the new in-engine review requirement and its verified blockers.

## What was made

The pack combines original procedural terrain, water/sky/FX/interface art and geometry with original image-generated botanical artwork, CC0 photographic materials/scans, and OFL fonts. Seven generated botanical source images were retained: four bark/foliage atlases, cherry blossoms, wildflowers and reeds. Their prepared derivatives have the contract dimensions and modes; the raw images do not ship.

The fidelity revision adds irregular attached tree growth, coherent seasonal atlases, clean cutout edges and mip padding, matched photographic ground relief, botanical undergrowth with corrected visible heights, naturally closed rock scans, and irregular mountain massifs. See the [fidelity record and current proofs](fidelity-candidates/README.md).

Approved authority remains [art-direction.md](../../../art-direction.md), the [product inventory](../../../specs/v0.1.0.md), and [technical spec §4](../../../specs/v0.1.0-technical.md#4-art-delivery-contracts). None was changed by this pass.

| Contract | Delivered sources | Remaining integration/acceptance |
|---|---|---|
| ART-001 | 7 height/layer/water rasters; [terrain evidence](../terrain-production/README.md) | Landscape import, water splines, working-camera review |
| ART-002 | 18 ground albedo/normal textures | Material blending, four-metre scale, wet/snow response |
| ART-003 | 6 rock meshes, 6 matched textures | Nanite, collision, placement, material response |
| ART-004 | 8 tree meshes, 17 atlases/normals | Nanite Preserve Area, two-sided foliage, seasonal/snow/fade/sway states, placement |
| ART-005 | 4 undergrowth meshes, 14 cutout textures | Non-Nanite foliage, seasonal/snow/sway states and culling |
| ART-006 | 3 water inputs, including a 16-frame ripple flipbook | Flow, cascade foam, reflections and runtime water material |
| ART-007 | 1 range mesh, 4 seasonal textures | Placement, atmosphere and all-facing skyline/border checks |
| ART-008 | 5 sky textures | Atmosphere, sky dome, clouds and visibility rules |
| ART-009 | No standalone source image required | Tune `Content/Data/look.json` in the Development build using `Murim.ReloadLook`; initial spec values are not accepted tuning |
| ART-010 | Rain and snow particle textures | Niagara, fog/mist, pause and weather behaviour |
| ART-011 | Autumn-leaf particle atlas | Emitter and ambient motion |
| ART-012 | 13 clock-panel textures | Widget assembly, bindings, state/input behaviour |
| ART-013 | 6 key-reference textures | Reference panel at both target resolutions |
| ART-014 | 4 menu textures | Menu/widget behaviour |
| ART-015 | Static EB Garamond 400/700 and licence sidecars | Composite font and widget review |
| ART-016 | Loading ink-mark texture | Loading widget/rotation and startup behaviour |
| ART-017 | Reuses outer terrain, ground, trees and ranges | Outer-land scene assembly; no additional source file contracted |

## Validation and inspection

- [art-quality.json](art-quality.json): **PASS**, all 122 files present, 101 PNGs/19 FBXs/two fonts checked, zero findings. Run without `--require-imported`; this is not Unreal evidence. AQ-8 silently skips a missing central README, so its PASS does not establish credit completion.
- [source-manifest.json](source-manifest.json): current hashes, ART IDs, provenance and import-setting handoff for every source. The approved spec remains authoritative for settings omitted by its generic parser.
- [semantic-checks.json](semantic-checks.json): winter-bare atlas split, individual rain-frame seams and loop step, static font weights and required glyphs.
- [prepared texture checks](fidelity-candidates/prepared-checks.json), [19 model checks](fidelity-candidates/model-checks.json), and [visible foliage checks](fidelity-candidates/visible-foliage-checks.json). The latter samples actual alpha-masked triangles rather than empty card bounds.
- [Independent review record](review.md). The reviewer used the same `agents/designer.md` profile at the owner's explicit request and changed no files.

Current environment proofs live under `fidelity-candidates/prepared-previews/`: [tree seasons](fidelity-candidates/prepared-previews/tree-atlases.png), [summer trees](fidelity-candidates/prepared-previews/trees-summer.png), [undergrowth](fidelity-candidates/prepared-previews/undergrowth-summer.png), [ground seasons](fidelity-candidates/prepared-previews/ground-seasons.png), [cliff](fidelity-candidates/prepared-previews/cliffface-orbit.png), [outcrop](fidelity-candidates/prepared-previews/outcrop-orbit.png), and [boulder](fidelity-candidates/prepared-previews/boulder-orbit.png). Rock proof heights are normalized for shape inspection; exported heights remain 30 m, 8 m and 2 m. Outcrop views use wider spacing to show its full footprint.

Unchanged-art proofs: [water](previews/water-textures.png), [sky](previews/sky-textures.png), [FX](previews/fx-textures.png), [clock composition](previews/ui-clock-proof.png), [controls](previews/ui-controls-proof.png), [font glyphs](previews/font-proof.png), [UI textures](previews/ui-textures.png).

The [ordinary](fidelity-candidates/prepared-previews/combined-ordinary-candidate.png) and [close](fidelity-candidates/prepared-previews/combined-close-candidate.png) Blender proofs sample the delivered terrain and demonstrate foliage/ground together. They are diagnostic compositions, not the game. Final rock replacements were reviewed separately after these scenes were loaded; the combined proofs do not validate final rock placement. Runtime water, lighting, weather, fade, sway and snow require Unreal. Earlier botanical/ground/rock images under `previews/` and records under `baseline-evidence/` describe superseded source stages.

## Provenance and documentation handoff

[fidelity-sources.json](fidelity-sources.json) records all 66 promoted replacements and their exact inputs/processing. [licensed-sources.json](licensed-sources.json) preserves original acquisitions; fidelity records supersede its six original rock-texture outputs. Seven original generated inputs and source URLs/authors/licences/hashes are published under the fidelity references. Downloadable CC0 libraries and duplicate prepared candidates remain local caches; reproduce them with the recorded acquisition scripts. Poly Haven and ambientCG inputs use CC0 1.0, including commercial use and redistribution; fonts retain OFL 1.1 sidecars. No extracted game asset or restrictive stock image is included.

[credits-handoff.md](credits-handoff.md) includes every source and licence file, with the new scan/material credits, ready for the documentation owner. The central `ArtSource/ART_README.md` remains absent. The [Designer profile](../../../../agents/designer.md#scope-boundaries) places “Update non-art general project documentation (... `ArtSource/ART_README.md`, or tool guides)” under “You do not.” That is why the complete handoff is here instead of editing that file.

## Remaining contract closeout

1. The documentation owner incorporates the credit handoff into `ArtSource/ART_README.md` and performs T-ART-02.
2. The required binary/LFS tracking accompanies source publication; ARCH-001 still needs to establish the Unreal project. ARCH-005/006/007 import sources with §4 settings and build the materials, scene, effects and widgets.
3. Run the art gate with `--require-imported` and engine checks. Review derived wet, snow, seasonal, fade and motion appearances.
4. Perform PT-27 for ART-001–017 at all three camera distances. Tune actual ART-009 `look.json`, record owner visual acceptance, then perform packaged-build/performance checks under ARCH-008.

No source-file omission is being substituted for these integration dependencies.

## Reproduction

Use Python with NumPy, SciPy, Pillow and fontTools, plus Blender 4.3.2. Baseline generators remain reproducible but overwrite revised source paths; finish with the fidelity pipeline before refreshing the final manifest. The terrain generator is documented separately.

For the current revision, retain the seven generated input images, acquire CC0 inputs using `source_fidelity_assets.py` and `source_dense_turf.py`, run `prepare_fidelity_textures.py`, then Blender with `build_fidelity_meshes.py -- --candidate-only`. Run the prepared texture/model checks and review proofs. `promote_fidelity_sources.py` copies the reviewed set into `ArtSource` and writes its provenance. Then run:

```bash
PYTHONDONTWRITEBYTECODE=1 python docs/references/v0.1.0/production/closeout_sources.py
PYTHONDONTWRITEBYTECODE=1 python quality-gates/run_gates.py art-quality --spec docs/specs/v0.1.0-technical.md --format json
```

Authoring and proof scripts are art-source tooling, not game code or Unreal project settings.
