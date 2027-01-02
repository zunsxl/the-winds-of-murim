# Shuangjin · ordinary looks

[Product scope and acceptance](../../specs/v0.4.0.md#art-050) · [Implementation](../../specs/v0.4.0-technical-spec.md#10-permanent-looks) · [Source ledger](../../../ArtSource/ART_README.md#shuangjin-residents--29-december-2026--v040-first-slice)

## Decision

**Self-review for draft PR #131.** The owner chose an implementer self-review for this push. The [matched comparisons](self-check/README.md) led to a final adjustment on courier 65. See the [integrated result](self-check/integrated/README.md) and [all 310 looks](self-check/cast/README.md). This records no new Designer or Art Reviewer verdict and promotes no baseline.

The [seventh](seventh/README.md) and [eighth](eighth/README.md) studies both cleared the [21 original objections](sixth/pairs.tsv), including 2/231 and 213/219. The eighth study cleared all 43 later objections from the seventh and raised 37 further pairs. The next revision changed at least one garment in each of those 37 pairs. It also revised the constable’s quilted coat, wear, hair and brows. The results below apply to their recorded builds.

| Captured version | Full role decisions passed | Pair comparisons passed |
|---|---:|---:|
| [First · `ef7b93ca4`](first/README.md) | 3 of 48 | 26 of 32 |
| [Second · `21c71e89a`](second/README.md) | 22 of 48 | 57 of 96 |
| [Third · `bf901aa02`](third/README.md) | 23 of 48 | 110 of 144 |
| [Fourth · `ea2a849e5`](fourth/README.md) | 12 of 48 | 119 of 144 |
| [Fifth · `32e0793b7`](fifth/README.md) | Full roles not repeated | 198 of 240 |
| [Sixth · `e3a9269da`](sixth/README.md) | 0 of 18 sample decisions | 63 of 84 |
| [Seventh · `691add990`](seventh/README.md) | 15 of 48 | 304 of 347 |
| [Eighth · `c136feef3`](eighth/README.md) | 19 of 48 | 507 of 544 |

Each study challenged the nearest pairs and the preceding failures. The samples differ. Their pass fractions cannot be compared as estimates for all 47,895 pairs.

## Integration

The look work began from `441bf5aa6`. Commit `7a2e4c8b9` incorporates movement from `b236b4213`. It reserves slots 0–11 for weather, eyes, detail and movement, then writes the fourteen look values into slots 12–25. Detached equipment inherits the same appearance. Unreal rebuilt the eight parent materials, checked 96 bindings and reopened all 24 residents in two fresh verification runs. The masks and optional cuts do not change with the slot numbers. The first five studies use the old slot layout.

The pilot, shrine attendant and headland watchman appear four times each including their originals. Of 286 alternate looks, 80 omit a complete optional item. The other 206 retain their loads. Hair counts are 115 black, 91 chestnut and 80 greying. Stature ranges from 97% to 103%. The [authoring guide](../../../tools/shuangjin/population/README.md) covers the population assignment, separation checks and palette.

The sixth study changed cloth dyes on 36 looks. Each of the 42 failed pairs includes at least one of those changes. The last column below identifies the differences from the contact sheets. The combined study below rechecks every changed recipe.

### Combined build at `e3a9269da`

Browse [all 310 looks at noon and night](sixth/epic/cast/README.md) on Epic. The supplemental views cover the full cast. The following counts refer only to the independent sample.

The [sixth study](sixth/README.md) compares 84 pairs across all 24 models. It covers [110 looks](sixth/cast/README.md) including all 36 changes, with 440 dry player views and 52 additional detail views. Both readers distinguished 63 of 84 pairs, including 36 of the 42 previous objections and 16 of 18 rare model comparisons. The [individual decisions](sixth/pairs.tsv) record disagreements as well as agreements. Only 0 of 18 overall sample decisions passed. Neither a pair score nor an earlier appearance signs off a kind of change.

On the combined movement and wardrobe code at `7a2e4c8b9`, 261 Unreal tests passed across Residents, Hero, Camera and Hook. After the last dye changes, all three focused Unreal tests for T-ENG-87 and T-ENG-88 passed again, along with the population and resident Python suites. These checks establish behaviour and catalogue constraints. That sample left visual acceptance open.

## What changes

The first 24 IDs select the standing appearances. IDs 25–250 dress the remaining residents on the models assigned in their district files. IDs 251–310 reserve visitor outfits. The city continues to summon the same 24 people. Use `murim.Residents.Look 25` in a development city to see the first variant on the tea factor. Use `murim.Residents.Look reset` to restore the cast.

The rule for [ordinary residents and visitors](../../decisions.md#character-direction) allows a recurring face. It leaves the rest of the character standard in place. [DEC-180](../v0.4.0-residents/README.md) covers the standing cast at `44bfa58c8` only. The question here is whether the changes keep those people recognisable and distinct within the [Dark wuxia direction](https://github.com/zunsxl/the-winds-of-murim/blob/3b73d89705aaa33d9f0a34950485f44aa6dd7b6f/docs/character-art.md).

The shipwright keeps the stained hide apron, the pilot the reed backing, the attendant the gilt crown and the watchman the rows of scales. Cloth can change colour and show wear beneath the equipment. A tea host can carry a cleared tray. The grower keeps the fruit, the florist keeps the peonies and the fish stay in the creel. Emptying the baskets would expose a flat surface or a missing lining. The [13 optional loads](loads.md) leave hand poses, hats and anything needed to support a grip in place.

The constable’s six long panels match the padded jacket at the belt and ease into the hem dye below. The collar and linen stay in their original colours. The instructor's four lower panels meet the jacket behind the sash. The pale end of the left sleeve takes the jacket dye while the wrist wraps stay separate. The inspector's facing follows the robe, the long linen panels take the second dye and the sash keeps its original oxblood beside the leather. On the older shipwright, lantern maker and mender, some of the original grey stays in both dark hair tones.

## Historical results by model

Each name links to its fifth-build sheet. The two role columns refer to the fourth build. The letters link to the first impressions and the decisions link to the comparisons. The pair column reports the fifth study.

| Model | Looks | Fourth Designer | Fourth Art Reviewer | Fifth pairs passed | Changed since fifth |
|---|---:|---|---|---:|---|
| [01 Freight porter](fifth/cast/01.webp) | 15 | [D03](fourth/D-blind.md#d03--model-01) → [PASS](fourth/D-final.md#d03--model-01) | [R16](fourth/R-blind.md#r16--model-01) → [FAIL](fourth/R-final.md#r16--model-01) | 6 of 7 | 44 |
| [02 Lighter pilot](fifth/cast/02.webp) | 4 | [D24](fourth/D-blind.md#d24--model-02) → [PASS](fourth/D-final.md#d24--model-02) | [R04](fourth/R-blind.md#r04--model-02) → [PASS](fourth/R-final.md#r04--model-02) | 6 of 6 | — |
| [03 Shipwright](fifth/cast/03.webp) | 14 | [D05](fourth/D-blind.md#d05--model-03) → [FAIL](fourth/D-final.md#d05--model-03) | [R19](fourth/R-blind.md#r19--model-03) → [FAIL](fourth/R-final.md#r19--model-03) | 14 of 17 | 165, 257 |
| [04 Den runner](fifth/cast/04.webp) | 14 | [D23](fourth/D-blind.md#d23--model-04) → [FAIL](fourth/D-final.md#d23--model-04) | [R22](fourth/R-blind.md#r22--model-04) → [FAIL](fourth/R-final.md#r22--model-04) | 8 of 11 | 34, 65, 262 |
| [05 Tea factor](fifth/cast/05.webp) | 15 | [D13](fourth/D-blind.md#d13--model-05) → [FAIL](fourth/D-final.md#d13--model-05) | [R02](fourth/R-blind.md#r02--model-05) → [FAIL](fourth/R-final.md#r02--model-05) | 5 of 6 | 62 |
| [06 Fish seller](fifth/cast/06.webp) | 14 | [D17](fourth/D-blind.md#d17--model-06) → [FAIL](fourth/D-final.md#d17--model-06) | [R05](fourth/R-blind.md#r05--model-06) → [FAIL](fourth/R-final.md#r05--model-06) | 4 of 5 | 269 |
| [07 Skein dyer](fifth/cast/07.webp) | 14 | [D11](fourth/D-blind.md#d11--model-07) → [FAIL](fourth/D-final.md#d11--model-07) | [R07](fourth/R-blind.md#r07--model-07) → [FAIL](fourth/R-final.md#r07--model-07) | 6 of 7 | 227 |
| [08 Dumpling cook](fifth/cast/08.webp) | 14 | [D12](fourth/D-blind.md#d12--model-08) → [PASS](fourth/D-final.md#d12--model-08) | [R09](fourth/R-blind.md#r09--model-08) → [PASS](fourth/R-final.md#r09--model-08) | 5 of 6 | 99 |
| [09 Scales inspector](fifth/cast/09.webp) | 14 | [D10](fourth/D-blind.md#d10--model-09) → [FAIL](fourth/D-final.md#d10--model-09) | [R14](fourth/R-blind.md#r14--model-09) → [FAIL](fourth/R-final.md#r14--model-09) | 12 of 19 | 48, 100, 129, 148, 275 |
| [10 Scribe](fifth/cast/10.webp) | 14 | [D02](fourth/D-blind.md#d02--model-10) → [FAIL](fourth/D-final.md#d02--model-10) | [R15](fourth/R-blind.md#r15--model-10) → [PASS](fourth/R-final.md#r15--model-10) | 8 of 10 | 281, 282 |
| [11 Constable](fifth/cast/11.webp) | 14 | [D21](fourth/D-blind.md#d21--model-11) → [FAIL](fourth/D-final.md#d21--model-11) | [R03](fourth/R-blind.md#r03--model-11) → [FAIL](fourth/R-final.md#r03--model-11) | 9 of 12 | 76, 143 |
| [12 Broker](fifth/cast/12.webp) | 15 | [D04](fourth/D-blind.md#d04--model-12) → [FAIL](fourth/D-final.md#d04--model-12) | [R17](fourth/R-blind.md#r17--model-12) → [FAIL](fourth/R-final.md#r17--model-12) | 7 of 11 | 58, 60, 124, 287 |
| [13 Tea host](fifth/cast/13.webp) | 14 | [D22](fourth/D-blind.md#d22--model-13) → [FAIL](fourth/D-final.md#d22--model-13) | [R18](fourth/R-blind.md#r18--model-13) → [FAIL](fourth/R-final.md#r18--model-13) | 6 of 8 | 36, 136 |
| [14 Lantern maker](fifth/cast/14.webp) | 14 | [D01](fourth/D-blind.md#d01--model-14) → [FAIL](fourth/D-final.md#d01--model-14) | [R12](fourth/R-blind.md#r12--model-14) → [FAIL](fourth/R-final.md#r12--model-14) | 12 of 12 | — |
| [15 Instructor](fifth/cast/15.webp) | 14 | [D16](fourth/D-blind.md#d16--model-15) → [PASS](fourth/D-final.md#d16--model-15) | [R23](fourth/R-blind.md#r23--model-15) → [FAIL](fourth/R-final.md#r23--model-15) | 19 of 22 | 70, 293 |
| [16 Escort](fifth/cast/16.webp) | 15 | [D08](fourth/D-blind.md#d08--model-16) → [FAIL](fourth/D-final.md#d08--model-16) | [R21](fourth/R-blind.md#r21--model-16) → [FAIL](fourth/R-final.md#r21--model-16) | 11 of 13 | 90, 228 |
| [17 Orchard grower](fifth/cast/17.webp) | 14 | [D06](fourth/D-blind.md#d06--model-17) → [FAIL](fourth/D-final.md#d06--model-17) | [R01](fourth/R-blind.md#r01--model-17) → [FAIL](fourth/R-final.md#r01--model-17) | 6 of 6 | — |
| [18 Weaver](fifth/cast/18.webp) | 14 | [D15](fourth/D-blind.md#d15--model-18) → [FAIL](fourth/D-final.md#d15--model-18) | [R20](fourth/R-blind.md#r20--model-18) → [FAIL](fourth/R-final.md#r20--model-18) | 6 of 6 | — |
| [19 Pot mender](fifth/cast/19.webp) | 14 | [D09](fourth/D-blind.md#d09--model-19) → [FAIL](fourth/D-final.md#d09--model-19) | [R08](fourth/R-blind.md#r08--model-19) → [PASS](fourth/R-final.md#r08--model-19) | 21 of 25 | 109, 118, 177 |
| [20 Water carrier](fifth/cast/20.webp) | 14 | [D19](fourth/D-blind.md#d19--model-20) → [PASS](fourth/D-final.md#d19--model-20) | [R11](fourth/R-blind.md#r11--model-20) → [FAIL](fourth/R-final.md#r11--model-20) | 6 of 8 | 195, 249 |
| [21 Offering florist](fifth/cast/21.webp) | 14 | [D20](fourth/D-blind.md#d20--model-21) → [FAIL](fourth/D-final.md#d20--model-21) | [R13](fourth/R-blind.md#r13--model-21) → [FAIL](fourth/R-final.md#r13--model-21) | 4 of 5 | 238 |
| [22 Temple attendant](fifth/cast/22.webp) | 4 | [D07](fourth/D-blind.md#d07--model-22) → [FAIL](fourth/D-final.md#d07--model-22) | [R06](fourth/R-blind.md#r06--model-22) → [PASS](fourth/R-final.md#r06--model-22) | 6 of 6 | — |
| [23 Signal keeper](fifth/cast/23.webp) | 14 | [D18](fourth/D-blind.md#d18--model-23) → [FAIL](fourth/D-final.md#d18--model-23) | [R10](fourth/R-blind.md#r10--model-23) → [FAIL](fourth/R-final.md#r10--model-23) | 6 of 6 | — |
| [24 Headland watchman](fifth/cast/24.webp) | 4 | [D14](fourth/D-blind.md#d14--model-24) → [PASS](fourth/D-final.md#d14--model-24) | [R24](fourth/R-blind.md#r24--model-24) → [PASS](fourth/R-final.md#r24--model-24) | 5 of 6 | 213 |

## Reproduction

Use the project’s Windows editor build and the staged LFS files. If rebuilding the materials, first refresh the joint data with `python -B tools/shuangjin/common/dcc.py blender tools/dcc/resident_moves/dump.py`. The [source records](../../../Staging/Characters/Residents/game.json) distinguish delivered files from the new masks and charts. For the checked-in assets, skip the import command. Rebuild surfaces only after a change to the shader, masks, panel chart or item cuts.

```powershell
python -B -m tools.shuangjin.population.looks --check --coverage
python -B -m tools.shuangjin.population.looks --night-review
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

Use `--write` in place of `--check` on the catalogue, mask and chart commands to regenerate those files. The mask check reconstructs the painter's labels and checks exclusions on the delivered mesh. The chart check reads the named garment pieces from all 24 pinned Blender scenes. Fresh editor sessions inspect actual saved graph connections, material values and map stamps.

The audit lists the closest pair on each model in one setting. The last command measures all 1,985 pairs on the same model across all four settings and writes `Saved/Residents/wardrobe/pairs.tsv`. Review the closest neighbours and every earlier dispute regardless of its score. The packet key retains both IDs even where more than two comparisons share one look.

## How to read the evidence

The first four full reviews used the art from `441bf5aa6` with the capture harness in development. In those four studies the candidate and the controls have different module hashes. They use the same models and camera poses. The original materials were still in place for all 216 comparison frames. Each control sheet uses seven of those frames, 168 in all.

The seventh and eighth comparisons used original controls from `684373f6e`. For the first self-review, we captured 216 originals at `fb812bdd3` and compared them with `c8510c54f`. In each of those three comparisons the game module hashes match within the pair. The [integration check](self-check/integrated/README.md) uses a new build after another movement update and the final change to 65.

For a new comparison, follow [look_packets.py](../../../tools/shuangjin/residents/look_packets.py) on the build being protected **before** updating the surfaces. After capturing the candidate, run `python -B -m tools.shuangjin.residents.look_packets --round new-candidate`. Output stays under `Saved/Residents/wardrobe`. A new reading gets a new name.

| Sheet | Reading order, left to right |
|---|---|
| Numbered sheets | One look per row. Epic noon and night, then Low noon and night. Player lens at 75° from 4.5 m, facing the actor or taking the nearest clear angle |
| a | Three 24° diagnostic portraits at 2 m. The same three at the shoulder lens below |
| b | Two rear views, then all three detail levels from one fixed camera. Where a piece can come off, compare the fully loaded and lighter versions |
| c | Portrait and shoulder views at night. From the eighth study, the lower row pairs the original and variant in rain on Epic, then on Low |
| d or second row of 08 | For models with removable items, a closer angle on the load, first full and then light |
| d, additional views | From the eighth study, close views of wear on 148, 66, 114, 222, 132 and 296. The self-review adds the hips on 45, 231, 77, 261 and 213, and the hem on 95 |
| 08, second row on 01 and 16 | The self-review adds night portraits of 1 and 44 for comparison with 173, and a view of wear on 297 |
| Control | The original figure on both presets in both lights. Below, the original rear and both portraits on Epic |

The independent reviewers received crops at native resolution. The self-review records the source rectangles and reductions with its evidence. Portraits on a and c include the top of the frame for tall hats. The extra shoulder crops on d include the bottom edge for wear at the hips. Other crops are centred. Epic is 2560 × 1440, Low 1920 × 1080, both at 100% resolution. The hero, map, lamps and weather settings stay as in the standing study. Check Low for completeness. Use the 75° views to decide player visibility and the narrower lens and forced levels to diagnose. The actor, mesh parameters, scale, camera, time, weather, detail level and PNG bytes are checked for every requested look.

## Independent readings

These steps describe the archived independent readings. The owner chose a self-review for the latest draft.

1. Give the Designer and the independent Art Reviewer separate aliases. Start a fresh read-only session for each role and model. Supply only the paths of the anonymous images. Keep the identity, brief, controls, guides, key and other readings out. Have each reader record specific observations, any apparent repeats, uncertainty, missing evidence and a provisional decision.
2. Freeze both records before revealing the IDs or controls for that model. Give each reader the same comparisons in their own session. These are the original sheet, the [approved lineup](https://github.com/zunsxl/the-winds-of-murim/blob/3b73d89705aaa33d9f0a34950485f44aa6dd7b6f/docs/references/characters/shuangjin-dark.png), the [field](../../references/visual-fidelity/field.webp) and the [street](../../references/visual-fidelity/street.webp). This keeps each reading to at most 11 anonymous sheets and four comparisons.
3. Complete the [repository review](../../decisions.md#repository-review) and judge the variations under [ART-050](../../specs/v0.4.0.md#art-050). Record separate decisions for dyes and masks, hair, skin, wear, loads and stature. Check for repeated looks and the Dark wuxia direction. Distinguish an inherited concern visible on the control from a defect the variation introduces or exposes. Cite a row and sheet for a failure. Missing evidence blocks a decision.
4. Retain each verdict independently. Follow [PROC-004](../../decisions.md#standing-rules) for repairs and repeat the affected comparisons.

The evidence concerns ordinary appearance changes in the editor. Spacing a moving crowd over a season, visitor arrivals, new performances, packaged play and promotion of a current baseline remain separate work.
