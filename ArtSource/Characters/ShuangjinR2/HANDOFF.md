# Shuangjin character handoff

[PR #105](https://github.com/zunsxl/the-winds-of-murim/pull/105) · Draft · 28 December 2026 · Model revision [`78326ead4`](https://github.com/zunsxl/the-winds-of-murim/commit/78326ead4c0a48294b27805783e76b73ae43c6ff)

**Start with 16 and 17.** Both trial builds passed 311 automated checks. Reviewers still saw a pinched cheek and split scarf on 16 and a missing section of the chest tie on 17. Rebuild from the committed settings, then inspect those areas in motion before sending either model for another review.

Of the **15 residents** in the [incoming handoff](https://github.com/zunsxl/the-winds-of-murim/blob/3c5ae5b418cbb4562c0fac1fa5c22258056ba91a/ArtSource/Characters/ShuangjinR2/HANDOFF.md), **seven have passed interim review and eight remain open**. The earlier round accepted 01, 12 and 20. This round delivered 07, 10, 13 and 14. All are still separate from the game. Production approval remains open.

[What changed](#what-changed) · [Eight open residents](#eight-open-residents) · [Rest of the cast](#rest-of-the-cast) · [How to resume](#how-to-resume) · [Before a delivery](#before-a-delivery)

## What changed

Each of the four revisions below has a [packed rig](rig/), [exported models, textures and clips](../../../Staging/Characters/ShuangjinR2/), a [check report](checks/) and a row in [the clothing measurements](seen.json). Two independent reviewers passed each packed model in Blender at ordinary viewing distance.

| Resident | Delivered repair | Watch in future reviews |
|---|---|---|
| 07 · Skein dyer | Rounded the four yarn loops, separated the paddles and checked both grips. | The binding cords pinch up close. The thumbs compress the yarn by 1.43 and 1.81 mm. |
| 10 · Customs scribe | Cleared the calf through all six walk steps and revised the coat and sash. | The shoulder and pleats move stiffly. The ledger obscures his face during part of the raised-arm test. |
| 13 · Teahouse host | Reduced head roll from 3° to 0.35°, fitted the eyelids, balanced the shading and repaired the collar, hem and tray grip. | The left cuff puckers and the temple locks look too uniform up close. Preserve the smile and dimple. |
| 14 · Lantern maker | Restored brow coverage and refitted the shoulder, rolled cuff and tool pouch. | Check the wrist crease, bun and little finger on the handle. The long right stride exposes trousers. |

The [face review](FACES.md) covers **all 25 incoming models**. Compare the posed and level views before changing anatomy. On 13, the eye line dropped roughly 22 pixels in the original work pose and four at rest. Other faces showed different causes, including exposed mouth lining after fitting beards and old eye highlights painted onto closing lids.

The tools now check supporting hands, bind clothing measurements to their posed geometry, flag missing evidence and enforce the root limit in both directions. The reduced-level exporter repairs invalid corner normals. The four delivered sets passed 315, 315, 315 and 319 checks respectively. All 32 rig, mesh and clip hashes matched. The checkpoint also passed 53 focused Python tests and all nine local PR gates.

### Unreal and the target

The isolated [Unreal lab](../../../tools/dcc/shuangjin_r2/engine/README.md) captured 191 host frames and 101 scribe frames, including pinned controls. Both Epic and Low selected LOD0 throughout. The captures predate the LOD1 and LOD2 normal repair. Full detail was unchanged. Narrow bands of painted cloth remain inside both left collar profiles, and both outfits lose contrast in shade at 6 m.

Next, reimport the final reduced meshes and verify actual LOD transitions. Check the remaining models in motion under city lighting. Record facial acting separately because the host and scribe clips exercise body motion only. Hair grouping, cloth response under load and finger definition remain behind the [Phantom Blade Zero target frames](../../../docs/character-baseline.md#target-frames). Use those frames for comparison only.

## Eight open residents

**The repository still contains the earlier exports for every row below.** Settings and trial findings describe work in progress. A successful trial or local geometry probe does not establish that the packed model contains a repair.

| Priority | Resident | Work remaining and how to verify it |
|---|---|---|
| 1 | 16 · Caravan escort | The trial cleared the legs but sharpened a cheek pinch. Rebuild the cheek and lid edits. Check the right cheek at 330° and in three-quarter view, then blink. Repair the jagged scarf joins at the nape and inspect 150° and 180°. Recheck the small gap at step 1 from 160°. The scarf prototype remained local. |
| 2 | 17 · Orchard grower | Rebuild the new chest tie and cuff. Trace the rope from the knot to both shoulder straps at 0°, 330° and all six front walk views. Verify the right cuff covers the skin fleck and that both closed lids lose the pale strips. Keep the asymmetric smile. |
| 3 | 02 · Lighter pilot | Inspect the repaired jaw beside the hat strap for a colour seam. Check both temples for exposed smooth patches, the shoulder coil for a kink and the red sash for tunic overlap on steps 2 and 6. |
| 4 | 22 · Temple attendant | The trial cleared the calves and reseated moustache roots. Review the mouth at both oblique angles, the neck locks against the collar and the sleeves against the arm bands. |
| 5 | 19 · Pot mender | Recheck the whisker roots and mouth lining. Follow the case against the apron through the walk and inspect both toes for stray strap colour. |
| 6 | 04 · Den runner | Confirm the right hand visibly holds the dispatch inside the coat. Check the side lock by the ear, hood lining, mantle, hip fringe and belt. |
| 7 | 21 · Offering florist | Verify the braid roots on the exported body. Check the neck edge, right sleeve and temple seams from front and side. |
| 8 | 23 · Signal keeper | Check the cape collar and cord, waist layers, left ear edge and under-eye paint. Preserve the squint and freckles. |

## Rest of the cast

- **01 and 12** retain their earlier accepted deliveries. Recheck shared clothing operations when rebuilding them. The earlier twist and long-stride findings remain in the [per-person record](README.md#state-of-every-person).
- **20** retains its earlier accepted delivery. The new shoulder paint and hair coverage at the knot still need a matched rebuild and Unreal comparison.
- **03, 05, 06, 08, 09, 11, 15, 18 and 24** established the raised floor in the earlier round. Their new settings still need rebuilt exports and independent readings. Prioritize the short eyelids on 11 and 24, the lips on 06, 08 and 09, and the coat openings on 09 and 24.
- **25 · Hua Yan** remains unchanged. The face audit found no isolated droop. The older Unreal eye-corner issue is unresolved. Of 567 separate hair cards, 347 have roots at least 1 mm deep, reaching 5.843 mm. The local repair trial lacked lock and export proof. Preserve the approved costume, jewellery, hair ornaments, sandals and locked textures.

## How to resume

1. Check out `t3/refine-unfinished-character-models` and fetch the Git LFS assets for both Shuangjin passes. Read the [delivery table](README.md#state-of-every-person), [face findings](FACES.md) and [tool instructions](../../../tools/dcc/shuangjin_r2/README.md#run-it). The old 27 December task list is historical.
2. Work in [the resident's source folder](../../../tools/dcc/shuangjin_r2/cast/). Check shared hooks before editing them. Residents 01 and 12 use operations from 16, 12 also uses 22, and 20 uses 16 and 07.
3. Use Blender 5.2.5 for residents and route Blender and Unreal through `slot.py` in the background. Keep each trial in its own working folder. Rebuild maps, hair and cloth from source if the local caches are missing. Follow the [post-bake paint order](../../../tools/dcc/shuangjin_r2/README.md) before exporting.
4. Reopen the packed rig. Inspect the full walk from three sides, compare the silhouette against both previous and pinned versions, then inspect face, hair, hands, closures and hems. Use [the face commands](../../../tools/dcc/shuangjin_r2/README.md#check-the-face-on-the-exported-model) for matching views and full blinks.
5. Give **two new independent reviewers** the same candidate views first. Record unaided readings before revealing identifiers, controls and measurements. Keep known faults and earlier verdicts out of the blind packets. A fault visible at 2 m sends the build back. Both reviewers must agree that any remaining small defect is close-only.

## Before a delivery

[ART-RULE-005 and the raised floor](../../../docs/character-model-standard.md#raised-floor) govern this work. Keep the [pinned cast](../Shuangjin/README.md) at revision `98285c04b` read-only. The owner has granted no new waivers.

- Run the full export check, including rig, GLB, FBX, both reduced levels and every clip. Run the hair, head, visibility and Khronos checks on that same build. Keep the pose file used for visibility. A missing or stale report needs a rerun.
- Require hair roots strictly under 1 mm in either direction and at most 300 mm² of visible leg or skin in the worst stance or walk view. Count annotated slits in full. Report long strides and overhead poses separately. Inspect cloth against cloth even when leg exposure is zero.
- Rebuild with the final tools and compare vertices and poses with the reviewed version. Cloth can settle differently across machines. Record the Blender version and hashes. Check any new helper joints against the 89-joint shared skeleton.
- Run `assemble.py BUILD --dry` before copying approved files. Check packed assets for private paths, verify hashes after copying, update the delivery table and run the [PR quality gates](../../../quality-gates/README.md).
- Keep [production review](../../../docs/character-model-standard.md#production-review) separate. It requires the applicable independent readings, in-game lighting, motion, and packaged play evidence before integration or promotion.

### Evidence available locally

Git ignores `Saved/ShuangjinR2/`. On the machine used for this round, `pr105/builds/` contains trial outputs, `pr105/views/` and `pr105/packets/` contain review images, and `engine/after/` contains Unreal captures and records. Some jobs stopped before completion. Match hashes and check report status before reusing anything. A fresh checkout has the packed deliveries, [comparison images](FACES.md), source settings and committed reports.
