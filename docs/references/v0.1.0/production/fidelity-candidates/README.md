# Naturalistic fidelity revision

Owner target: “game assets should be higher fidelity and take inspiration from games like ‘Where Winds Meet’.” This reinforces the approved direction. No game assets were copied. The owner answered **“Yes”** to Python texture sizing, transparency cleanup, seasonal alignment and normal-map preparation. That processing authorization is resolved; it is not final art approval.

**Status: reviewed and promoted into production-source paths.** The 47 revised textures and 19 meshes pass their source checks. Independent Designer review found no remaining blocking source defect; all 66 replacements are now in `ArtSource/v0.1.0`. The full 122-file source gate passes with zero findings. Unreal integration and owner PT-27 acceptance remain open. Source publication is authorized on PR #3; the [WWM review ledger](../wwm-review/README.md) separately records the blocked in-engine comparison.

## Authored and sourced work

- Seven original image-generated inputs: four summer bark/foliage atlases, cherry blossoms, meadow wildflowers and reeds. Originals remain intact; [generated-sources.json](generated-sources.json) records hashes and origin.
- CC0 photographic botanical/mineral materials and three rock scans from Poly Haven: [library-sources.json](library-sources.json).
- Dense meadow turf and its matched DirectX normal from ambientCG Grass 004, under CC0: [dense-turf-sources.json](dense-turf-sources.json). The 1.4 m patch repeats three times within the contracted four-metre tile.
- Nineteen revised FBXs in `ArtSource/v0.1.0/` (local duplicate candidates in `source-preview/`): irregular trees with attached branches, bent ground cover, a rooted shrub scaffold, scanned rocks and irregular mountain massifs. All retain the approved dimensions and budgets.

## Prepared textures

| Family | Files | Preparation |
|---|---:|---|
| Trees | 17 | 2048 RGBA seasonal atlases, opaque left-half bark, cleaned/padded right-half foliage; four RGB normals |
| Ground | 10 | Registered seasonal turf/forest-floor colour and matched photographic DirectX normals, 1024 RGB seamless |
| Undergrowth | 14 | 1024 RGBA plant cards; registered seasonal colours and RGB edge dilation |
| Rocks | 6 | Matched colour/normal pairs for complete closed scans; original UV layout retained |

Each tree's bark is byte-identical between seasons. Gold/Red leaf alpha is registered through spring/summer/autumn. Blossom flowers are composited onto the same summer branch structure. Winter deciduous foliage is entirely transparent; pine remains evergreen. Bark normals are restrained diffuse-derived approximations; shared foliage normals are neutral so seasonal blossoms do not create false relief. Resizing the original 1254-pixel atlas to its 2048-pixel delivery size does not create new detail.

The grass/shrub library sheets contain packed UV islands. Individual plants/leaves are extracted before card composition. Undergrowth UVs fit occupied alpha bounds, fixing the initial grass mismatch that showed a roughly 0.4 m plant on a 0.9 m card. The shrub has a rooted scaffold and attached sprays within its 400-triangle budget.

The final rock candidates use complete closed scans: Poly Haven Boulder 01 for cliff masses, Rock 09 for outcrops and Rock 07 for loose boulders. They retain the original paired surface maps and UV layout. Only the highest-detail LOD is retained before budget reduction; overlapping LOD meshes are discarded. Moderate form scaling distinguishes the cliff silhouette and A/B variants. Earlier partial cliff scans and synthetic backs were rejected because their exposed sides remained visibly extruded. They are retained only as source/review history, not promoted.

## Evidence

- [Tree atlases](prepared-previews/tree-atlases.png), [undergrowth atlases](prepared-previews/undergrowth-atlases.png), [ground seasons](prepared-previews/ground-seasons.png), [contrasting backgrounds and mips](prepared-previews/alpha-mips.png).
- Prepared FBX renders: [spring](prepared-previews/trees-spring.png), [summer](prepared-previews/trees-summer.png), [autumn](prepared-previews/trees-autumn.png), [winter](prepared-previews/trees-winter.png), [overhead crowns](prepared-previews/trees-top.png).
- [Cliff orbit](prepared-previews/cliffface-orbit.png), [outcrop orbit](prepared-previews/outcrop-orbit.png), [boulder orbit](prepared-previews/boulder-orbit.png), and seasonal `prepared-previews/undergrowth-*.png` files. The reviewer confirmed the final closed scans and corrected outcrop framing.
- [Range geometry](previews/ranges-fidelity-ring.png), [skyline 0°](previews/ranges-fidelity-skyline-0.png), [skyline 180°](previews/ranges-fidelity-skyline-180.png). The independent reviewer confirmed repeated mathematical peaks are resolved, with no further concrete geometry blocker in that focused review.

Prepared combined proofs are written to `prepared-previews/combined-*.png`. They sample the delivered terrain at four metres, use prescribed tree spacing/species mix in representative patches, and follow authored channel centre lines. These are diagnostic foliage/ground Blender views, not Unreal captures. Final rock replacements were reviewed separately after these scenes were loaded; these frames do not establish final rock placement. Runtime water, foliage fade/sway, snow and weather are not reproduced. Render noise limits fine material judgment; standalone proofs support it. Earlier botanical/rock/combined images under `previews/` show superseded stages.

[prepared-checks.json](prepared-checks.json) checks 47 textures: dimensions/modes, normal-vector length, periodic borders, winter alpha, registered bark and mip coverage. [model-checks.json](model-checks.json) checks 19 FBXs. [visible-foliage-checks.json](visible-foliage-checks.json) samples actual alpha-masked triangles for visible plant height and ground contact. [prepared-textures.json](prepared-textures.json) records exact input/output hashes and processing. None establishes runtime acceptance.

The [final re-import report](../mesh-roundtrip.json) verifies all 19 promoted FBXs and their exact hashes, including manifold closure of all six rocks. Superseded intermediate re-import reports are retained under `history/`.

## Reproduction and handoff

All scripts below live in the parent production directory. Acquire raw sources with `source_fidelity_assets.py` and `source_dense_turf.py`. Retained generated images are required; do not silently regenerate them. Run `prepare_fidelity_textures.py`, then Blender with `build_fidelity_meshes.py -- --candidate-only`, then texture/model/visible-foliage checks. `render_prepared_assets.py` produces standalone proofs; `render_fidelity_scene.py -- --prepared` produces ordinary/close proofs. `--only` selects a texture or mesh family for an isolated correction.

After source review, `promote_fidelity_sources.py` copies 47 textures and 19 meshes into contract paths and records provenance. Refresh the complete source manifest/credits and run the full art-quality gate afterward. Only accepted production derivatives belong in `ArtSource`; raw inputs and proofs remain here. Central credits, Unreal import/materials/scene assembly, ART-009 tuning and owner PT-27 review remain separate dependencies.

## Published evidence and local caches

The PR retains the seven generated inputs, metadata, authoring scripts, current prepared proofs and range proofs. Downloadable `library/`, duplicate `prepared/` and `source-preview/`, superseded fidelity previews and diagnostic renders are local caches and are excluded from publication. Their hashes and source URLs remain in the provenance records. Use the acquisition/preparation scripts to reconstruct them before rerunning candidate checks. Original baseline evidence in the parent production directory remains clearly historical.
