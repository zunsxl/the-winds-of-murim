# Shuangjin · ordinary looks

[Product scope and acceptance](../../specs/v0.4.0.md#art-048) · [Implementation](../../specs/v0.4.0-technical-spec.md#9-permanent-looks) · [Source ledger](../../../ArtSource/ART_README.md#shuangjin-residents--29-december-2026--v040-first-slice)

## What changes

The first 24 IDs select the standing appearances. IDs 25–250 dress the remaining residents on the models assigned in their district files. IDs 251–310 reserve visitor outfits. The city continues to summon the same 24 people. Use `murim.Residents.Look 25` in a development city to see the first variant on the tea factor. Use `murim.Residents.Look reset` to restore the cast.

The rule for [ordinary residents and visitors](../../decisions.md#character-direction) allows a recurring face. It leaves the rest of the character standard in place. [DEC-180](../v0.4.0-residents/README.md) covers the standing cast at `44bfa58c8` only. The question here is whether the changes keep those people recognisable and distinct within the [Dark wuxia direction](https://github.com/zunsxl/the-winds-of-murim/blob/3b73d89705aaa33d9f0a34950485f44aa6dd7b6f/docs/character-art.md).

The shipwright keeps the stained hide apron, the pilot the reed backing, the attendant the gilt crown and the watchman the rows of scales. Only the colour of cloth changes beneath them. A tea host can carry a cleared tray. An orchard worker can bring back an empty hamper and still hold a piece of fruit. The fish stay in the creel because the middle mesh loses most of its lining. The [15 optional loads](loads.md) leave supplies in a hand, hats, tools that support a grip, and the hand pose itself in place.

The constable's six long panels take the second dye where they join the padded jacket under the belt. The collar and linen stay in their original colours. On the older shipwright, lantern maker and mender, some of the original grey stays in both dark hair tones.

## Reproduction

Use the project's Windows editor build and the staged LFS files. The [source records](../../../Staging/Characters/Residents/game.json) distinguish delivered files from the new masks and charts. For the checked-in assets, skip the import command. Rebuild surfaces only after a change to the shader, masks, panel chart or item cuts.

```powershell
python -B -m tools.shuangjin.population.looks --check --coverage
python -B -m tools.shuangjin.residents.garment_masks --check
python -B tools/shuangjin/common/dcc.py blender tools/shuangjin/residents/garment_charts.py --check
python -B tools/shuangjin/engine/build_cpp.py
python -B tools/ue_import/import_residents.py prepare wardrobe verify
python -B tools/shuangjin/engine/tests.py Residents+Hero+Camera+Hook
python -B -m tools.shuangjin.residents.capture_looks
python -B -m tools.shuangjin.residents.capture_looks --details
python -B -m tools.shuangjin.residents.capture_looks --check
python -B -m tools.shuangjin.residents.capture_looks --details --check
python -B -m tools.shuangjin.residents.look_audit --preset epic --condition noon
python -B -m tools.shuangjin.residents.look_audit --matrix
```

Use `--write` on the first three commands to regenerate the derived files. The mask check reconstructs the painter's labels and checks exclusions on the delivered mesh. The chart check reads the named garment pieces from all 24 pinned Blender scenes. Fresh editor sessions inspect actual saved graph connections, material values and map stamps.

The audit lists the closest pair on each model in one setting. The last command measures all 1,985 pairs on the same model across all four settings and writes `Saved/Residents/wardrobe/pairs.tsv`. Use small scores to select pairs for side-by-side inspection.

## How to read the evidence

The comparison uses the art from `441bf5aa6` with the capture harness in development. Its game module and the candidate's have different hashes. The two runs use the same models and camera poses. The original materials were still in place for all 216 comparison frames. Each control sheet uses seven of those frames, 168 in all.

For a new comparison, follow [look_packets.py](../../../tools/shuangjin/residents/look_packets.py) on the build being protected **before** updating the surfaces. After capturing the candidate, run `python -B -m tools.shuangjin.residents.look_packets --round first`. Output stays under `Saved/Residents/wardrobe`. A new reading gets a new name.

| Sheet | Reading order, left to right |
|---|---|
| Numbered sheets | One look per row. Epic noon and night, then Low noon and night. Player lens at 75° from 4.5 m, facing the actor or taking the nearest clear angle |
| a | Three 24° diagnostic portraits at 2 m. The same three at the shoulder lens below |
| b | Two rear views, then all three detail levels from one fixed camera. Where a piece can come off, compare the fully loaded and lighter versions |
| c | A portrait and shoulder view at night, then a rain check at noon on Epic and Low |
| d or second row of 08 | For models with removable items, a closer angle on the load, first full and then light |
| Control | The original figure on both presets in both lights. Below, the original rear and both portraits on Epic |

All panels use native pixels. The crops are centred except for the new close portraits, which retain the top of the frame for tall hats. Epic is 2560 × 1440, Low 1920 × 1080, both at 100% resolution. The hero, map, lamps and weather settings stay as in the standing study. Check Low for completeness. Use the 75° views to decide player visibility and the narrower lens and forced levels to diagnose. The actor, mesh parameters, scale, camera, time, weather, detail level and PNG bytes are checked for every requested look.

## Independent readings

1. Give the Designer and the independent Art Reviewer separate aliases. Start a fresh read-only session for each role and model. Supply only the paths of the anonymous images. Keep the identity, brief, controls, guides, key and other readings out. Have each reader record specific observations, any apparent repeats, uncertainty, missing evidence and a provisional decision.
2. Freeze both records before revealing the IDs or controls for that model. Give each reader the same comparisons in their own session. These are the original sheet, the [approved lineup](https://github.com/zunsxl/the-winds-of-murim/blob/3b73d89705aaa33d9f0a34950485f44aa6dd7b6f/docs/references/characters/shuangjin-dark.png), the [field](../../references/visual-fidelity/field.webp) and the [street](../../references/visual-fidelity/street.webp). This keeps each reading to at most 11 anonymous sheets and four comparisons.
3. Complete the [repository review](../../decisions.md#repository-review) and judge the variations under [ART-048](../../specs/v0.4.0.md#art-048). Record separate decisions for dyes and masks, hair, skin, wear, loads and stature. Check for repeated looks and the Dark wuxia direction. Distinguish an inherited concern visible on the control from a defect the variation introduces or exposes. Cite a row and sheet for a failure. Missing evidence blocks a decision.
4. Retain each verdict independently. Follow [PROC-004](../../decisions.md#standing-rules) for repairs and repeat the affected comparisons.

The evidence concerns ordinary appearance changes in the editor. Spacing a moving crowd over a season, visitor arrivals, new performances, packaged play and promotion of a current baseline remain separate work.
