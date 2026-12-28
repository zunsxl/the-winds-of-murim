# Shuangjin environment handoff

28 December 2026 · [Draft PR #112](https://github.com/zunsxl/the-winds-of-murim/pull/112) · Art source commit `535319a53`

**Preserve the original captures before importing the new art.** The branch contains the revised generators, 185 FBXs and 113 texture maps. The Unreal packages still show the original city. Only that version has Epic and Low captures and independent readings. Stages A and B remain open, Stage C is deferred and no baseline has been approved.

The review coordinator should withhold this document, the keys and earlier findings from the next two readers until both have recorded and hashed their first impressions.

## What changed

| Area | Source work completed | What to inspect after import |
|---|---|---|
| Architecture and masonry | Revised joinery, shutters, hinges, plaster repairs, practice-wall scars and the D6 retaining joint. Closed 42 gaps below warehouse and Customs risers without moving the treads. | Check the stair noses in rain, the bank from both directions and the wall at hand height. |
| Materials and weather | Revised stone crowns, damp joints, recessed moss, timber wear, paper transmission, water normals and the city rain material. | Follow water from exposed paving into shelter. Check that raised edges break reflections, rain reads against the street and lanterns retain paper detail. |
| Tools and trade | Revised 48 work props, including trestles, baskets, the loom and the tea seller’s balance. | At D4-10 check that the balance sits firmly, stays dry and makes the work legible at night. Check door swings and the queue. |
| Vegetation and distance | Revised 65 plant meshes, foliage maps, wind response and three distant ridges. | Watch stems and tips together. Check grass edges in shadow, winter routes and the separation of shore, water and ridge. |

The [mesh](meshes.tsv) and [texture](textures.tsv) inventories pair each export with its destination package and record source hashes before and after. All 2,786 authored collision hulls retained their vertex sets. The [group totals](groups.tsv) show 141,854 more triangles across unique meshes. Runtime cost remains unmeasured.

## Evidence to keep

- **Control build** — `ad3ab72d210300b47487f7c20780c22117908208`, `/Game/Maps/L_ShuangjinCrossings` and `L_ShuangjinCrossings_Detail`. The art pass left levels, placements, gameplay, Hua Yan, lighting profiles and configuration unchanged.
- **Local media** — `Saved/Patina/before/` holds the build record and 1,348 registered stills. Its `index/` points to 24 walks with 18,632 frames under `Saved/PlaytestCaptures/crossings/`. The file `against-before.json` compares the control with itself to check the inventory. These files are local and absent from a fresh clone. Preserve them separately from revised captures. If missing, recapture the pinned control before comparing builds.
- **Tracked reviews** — Each [independent reader](readings.md) received 80 stills and eight complete walks. The [sealed records](readings.tsv) cover that subset. The remaining weather and air controls and the broader dressing test run stopped at wrap-up.
- **Source checks** — The texture checker passed for 48 slots, two extras and six shared maps. The [first CI run](https://github.com/zunsxl/the-winds-of-murim/actions/runs/52227826035/job/161508455323) caught a byte order mark in a new test. After its removal in `e15d24835`, all nine prop tests and both affected gates passed locally. The Python gate still reported 38 medium findings on function size, nesting and complexity.

## Resume in this order

1. **Protect the control.** Follow [DEC-165](../../decisions.md#world-art-direction-and-shuangjin-redesign) and the [protected routes](../../specs/v0.2.21-technical-spec.md#protected-routes-and-controls). Record level and placement hashes. Keep the published placement tables. A trial regeneration changed outdoor dressing and added two lights. Do not reassemble or relight the city.
2. **Import and save.** Verify Git LFS exports against the inventories’ `after` hashes. Run Unreal offscreen through the [DCC queue](../../../tools/shuangjin/common/dcc.py). Give [engine import](../../../tools/shuangjin/engine/run.py) the mesh inventory’s comma-separated `name` values via `--names`. Run [surface import](../../../tools/shuangjin/surface/run.py) and compare changed packages with the texture inventory. Rebuild `materials --only Surface,Ground,Blend,Plaster,Lantern,Leaf,Water` and the city-local [weather material](../../../tools/shuangjin/engine/particles.py) via `weather_material()`. Let shaders finish. Inspect the saved map, bake `shelter`, reload and inspect again.
3. **Verify gameplay and support.** Recheck level and placement hashes, material bindings, collision, prop contact, dry areas, traversal, loaded cargo and shoulder clearances. Preserve the 4 m bank walk, concealed 18 × 24 m court and 8 m signal corridor. Track the original `D5-05_R2` cargo lift of 18.3 cm against the 18 cm limit, the warehouse pinch and the existing leaf placement warning separately from new regressions.
4. **Repeat the [registered controls](../../specs/v0.2.22-technical-spec.md#follow-up-study--working-surfaces).** Use the same 1.6 m eye, 75° horizontal lens, 100% scale, Epic 2560 × 1440 and Low 1920 × 1080. Save native frames, sidecars, traces and hashes for both directions at 30 Hz. Complete neutral noon at EV100 0 with haze off, haze on and the scale figure. Include exposure resets, natural rain through clearing, hidden drops, snow and night. Follow [DEC-171](../../decisions.md#automated-playtests-retired) and use editor diagnostics.
5. **Prioritize the Low gate reveal.** In `index/B-gate-rain-low.json` the indexed walk shows a missing hall front at frames 575–590. It appears at 591. Repeat frames 570–620 and the reverse turn against Epic rain and Low neutral without haze. The cause is unknown. Also compare the separate water and signal views, sheltered work, rain visibility and dark stair edges.
6. **Repeat both independent reviews.** Apply [PROC-004](../../decisions.md#standing-rules) and [DEC-167](../../decisions.md#visual-production-contract). Give the Designer and Art Reviewer separately randomized anonymous media. After both first readings are sealed, release the keys, [approved references](../../visual-fidelity.md#what-the-artist-should-build), boards, controls and [earlier findings](../shuangjin-crossing-return/closing.md). Record each verdict by preset, return failures to the relevant owner and repeat on revised evidence. District acceptance and baseline promotion remain separate decisions.
