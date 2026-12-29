# Shuangjin character handoff

[PR #105](https://github.com/zunsxl/the-winds-of-murim/pull/105) · Record of 28 December 2026

For work after `714b5ce28`, start with the [new comparisons and unresolved problems](REFINEMENT.md) and the [current delivery table](README.md#state-of-every-person). The readings, measurements and priority list below belong to the 28 December builds.

**All 24 residents are rebuilt or confirmed, and no rebuild is open.** Of the 24, 22 passed a full build and two independent blind readings in the rounds of 28 December. 01 and 12 keep their accepted delivery of 27 December. Hua Yan (25) is unchanged. All are still separate from the game, and production approval stays open.

[What changed](#what-changed) · [Questions for the owner](#questions-for-the-owner) · [What to improve first](#what-to-improve-first) · [Unreal](#unreal) · [How to resume](#how-to-resume) · [Before a delivery](#before-a-delivery)

## What changed

Every row has a [packed rig](rig/), [exported models, textures and clips](../../../Staging/Characters/ShuangjinR2/), a [check report](checks/) and a row in [the clothing measurements](seen.json). The [delivery table](README.md#state-of-every-person) lists what is still visible on each model.

| Resident | Delivered repair |
|---|---|
| 02 · Lighter pilot | The rope spike hangs from the sash. The hat strap ends cleanly at the jaw, and the red sash no longer meets the tunic. |
| 03 · Shipwright | The hide apron bends in one broad fold instead of a slit. The tool roll hangs in two whole loops, both sash tails lie on the hide, and the hole under the strap knot is closed. |
| 04 · Den runner | The right hand holds the dispatch inside the coat. Side lock, hood lining, mantle, hip fringe and belt are repaired. |
| 05 · Tea factor | The tin hangs from a wooden loop round the sash instead of from nothing. The torn silk at the right armpit is closed and the split earlobe is whole. |
| 06 · Fish seller | The mouth lining is covered. The cords run whole round both sleeves, an old hole in the crook of the left sleeve is closed, and the jacket skirt stays behind the sash end. |
| 08 · Dumpling cook | The layered skin at the mouth corner is gone, and the sash ends lie on the apron. |
| 09 · Scales inspector | The coat slits stay closed in the walk. The belt tail lies whole on the coat, and the moustache is joined as in the approved portrait. |
| 11 · Yamen constable | Both eyes open equally. The front cord and its tassels lie on the coat in every step. |
| 15 · Martial instructor | The sash end follows the coat instead of sinking into it. The white ear stud of the approved design stays. |
| 16 · Caravan escort | The slit in the under-skirt is closed, so its exception is gone. The front panels no longer pass through each other in the walk. The cheek pinch and the scarf joins are repaired. |
| 17 · Orchard grower | The chest tie runs from the knot to both shoulder straps, the right cuff is whole, and both lids close without pale strips. |
| 18 · Weaver | The right cuff is a closed ring. The apron patch lies on the cloth, and the sewing kit hooks over the sash. |
| 19 · Pot mender | The whisker roots, the mouth lining and the strap colour on the toes are repaired. |
| 20 · Water carrier | Skin replaces the dark cloth colour that was painted beside the right collar, and the hair at the knot has strands instead of a flat patch. |
| 21 · Offering florist | The braid roots meet the limit. The basket rests on the hip and is carried by the arm. |
| 22 · Temple attendant | Both calves stay behind the under-skirt, the rear slit is clean, and the sleeves clear the arm bands. The bell cord ends in a full tassel. |
| 23 · Signal keeper | The cord no longer cuts the rolled collar. The left sleeve stays under the cape, and the left hand keeps the horn. |
| 24 · Headland watchman | The front slit is covered, so its exception is gone. The rear shoulder strap is whole, the red cord lies on the plates, and the thigh plates keep their outlines. |

07, 10, 13 and 14 were delivered earlier on 28 December, as the [face review](FACES.md#reviewed-files) records. **01 and 12** borrow clothing steps from 16 and 22. Those steps and their own are the same as when both were packed, so neither needed a rebuild.

The largest visible leg in the stance or the walk is now 230 mm² (06), against a limit of 300, and **no slit exception is left**. Every packed resident keeps the hair roots under 1 mm in both directions.

### How the readings went

Two reviewers who were new to the resident read each build. They saw the candidate pictures first, wrote down their reading, and only then opened the earlier model, the pinned cast and the numbers. One FAIL sent a build back, and 12 builds of nine residents went back this way: 24 four times, and 05, 06, 09, 11, 18, 21, 22 and 23 once each. In all, 53 reviewers took part. Some limits of these readings:

- One of the two readers of 02 had looked at every candidate picture first but had not written the unaided reading down before opening the controls.
- The final build of 15 had one new reader. The two before had passed the same outline, and only the ear stud changed afterwards.
- One reader of 18 saw general team scores for several residents through a search. The reader did not know which resident the packet showed.
- No reader saw movement between the six steps, long strides, raised arms or an open mouth.

## Questions for the owner

1. **Which rule decides on small faults?** The "Close look" row of the [character model minimum](../../../docs/character-model-standard.md#raised-floor) fails a model for one visible fault. This round followed the decision of 27 December, under which faults pass when both readers call them close-up only. Two readers noticed the conflict. We recommend writing the decision into the standard.
2. **Were these ornaments meant to go?** Readers missed them against the pinned first pass. All were gone before this round, and the [design briefs](../../../tools/dcc/shuangjin_r2/cast/briefs.md) do not mention them.

| Resident | Missing against the pinned first pass |
|---|---|
| 03 | Brass chest buttons, strap buckle, shoulder loop, sleeve patches, knife and case at the left hip, chips on the apron |
| 05 | White inner collar, woven skirt pattern, dark tassel and ribbon, grey in the hair |
| 09 | Bronze strap buckle, metal clasps and side vent, bright collar toggle, knotted waist tie, wristbands. The brief still asks for a side vent and a woven cloud border |
| 18 | Patterned hem border and two embroidered bands on the skirt |
| 20 | Lacing on the vest shoulders, laced opening and toggles at the shirt front, flap at the back of the shirt, third sash tail |
| 24 | Belt buckle and studs, hip pouch and flat case, round chest button, second chest strap, wide sash, rivets along the armour hem |

3. The items under [Not approved yet](README.md#not-approved-yet) stay open.

## What to improve first

- **15:** the staff sinks 4 to 5 cm into the floor in the walk.
- **24:** the crouch stretches 0.188 % of the surface, against a limit of 0.2. **03:** raised arms stretch 0.381 %, against 0.4.
- **21:** a small angular step in the outline of the left jaw is new.
- **05:** from the side, the cord of the tin leans about 30°.
- **Long strides** have no limit, but 18 (5,634 mm²), 06 (4,426), 22 (3,170), 24 (2,972) and 05 (2,563) show much trouser there. No game clip uses these poses yet.
- **Shared code:** `hair.py` (`settle`) can drag skin that lies beside a clay lock. `costume_shell.py` (`_outline`) lets the neck plane cut a raised sleeve; 18 works around it. Helper bones at hanging ends swing them into the cloth in the walk unless `no_aux` names them in `rig.json`.

## Unreal

All 24 residents went through the isolated [Unreal lab](../../../tools/dcc/shuangjin_r2/engine/README.md) with their final full and reduced meshes and their delivered clips.

![All 24 residents walking in the shade light of the Unreal lab](previews/lab-walk.webp)

| Check | Result for all 24 |
|---|---|
| Joints against Blender, bind pose, stance and the middle of every clip | At most 0.044 mm (limit 1) |
| Level switches while walking up from 9.5 to 3.5 m, at 7.9 and 4.9 m | Each changes the picture less than the largest ordinary step does |
| Walk and raised arms, looked at in stills | Layers keep their order and loads stay carried |

The run also found a fault in the lab itself: `export.py` kept the last pose of one clip when it sampled the next. It now returns to the stance first. The delivered acting clip of 24 was right.

In the raised-arm test, which no game scene uses, props turn stiffly with the hand. The bell of 22 swings outward, and the ledger of 10 covers the face.

The lab uses fixed study lighting. Still open: the look under the lights of the city, facial acting beyond the clip of 24, and motion judged by eye. Hair grouping, cloth under load and finger definition remain behind the [Phantom Blade Zero target frames](../../../docs/character-baseline.md#target-frames).

The older question about dark spots at Hua Yan's inner eye corners is also open. She did not take part in this round.

## How to resume

1. Fetch the Git LFS assets for both Shuangjin passes. Read the [delivery table](README.md#state-of-every-person), [face findings](FACES.md) and [tool instructions](../../../tools/dcc/shuangjin_r2/README.md#rebuild-a-refined-resident). The refined residents start with a pinned set of packed second-pass sources.
2. Work in [the resident's source folder](../../../tools/dcc/shuangjin_r2/cast/). Check shared hooks before editing them. 01, 07 and 14 use steps from 16, 02 as well. 10 uses 22, 12 uses 16 and 22, 13 uses 21 and 22, 18 uses 22, 20 uses 07 and 16, 21 uses 07, 13 and 22, and 22 uses 13, 16 and 21.
3. **Start from the delivered textures.** They are the maps the builds used. `keep_packed.py <NN> --copy` puts them in place, and only new paint needs a bake. The [tool instructions](../../../tools/dcc/shuangjin_r2/README.md) name the steps after a bake.
4. Use Blender 5.2.5 for residents and route Blender and Unreal through `slot.py`. Keep each trial in its own working folder.
5. Reopen the packed rig. Inspect the full walk from three sides **at native size**: a reduced contact sheet hid a cut strap and a bitten belt tail in this round. Measure every hanging end against the cloth under it in the stance and all six steps.
6. Give **two new independent reviewers** the same candidate views first. Record unaided readings before revealing identifiers, controls and measurements. Keep known faults and earlier verdicts out of the blind packets. A fault visible at 2 m sends the build back. Both reviewers must agree that any remaining small defect is close-only.

## Before a delivery

[ART-RULE-005 and the raised floor](../../../docs/character-model-standard.md#raised-floor) govern this work. Keep the [pinned cast](../Shuangjin/README.md) at revision `98285c04b` read-only. The owner has granted no new waivers.

- Run the full export check, including rig, GLB, FBX, both reduced levels and every clip. Run the hair, head, visibility and Khronos checks on that same build. Keep the pose file used for visibility. A missing or stale report needs a rerun.
- Require hair roots strictly under 1 mm in either direction and at most 300 mm² of visible leg or skin in the worst stance or walk view. Count annotated slits in full. Report long strides and overhead poses separately. Inspect cloth against cloth even when leg exposure is zero.
- Rebuild with the final tools and compare vertices and poses with the reviewed version. Cloth can settle differently across machines. Record the Blender version and hashes. Check any new helper joints against the 89-joint shared skeleton.
- Run `assemble.py BUILD --dry` before copying approved files. Check packed assets for private paths, verify hashes after copying, update the delivery table and run the [PR quality gates](../../../quality-gates/README.md).
- Keep [production review](../../../docs/character-model-standard.md#production-review) separate. It requires the applicable independent readings, in-game lighting, motion, and packaged play evidence before integration or promotion.

### Evidence available locally

Git ignores `Saved/ShuangjinR2/`. On the machine used for this round, `team/accepted/` holds every accepted build with its settings and checks, `blind/` the packets the reviewers saw, `team/LEDGER.md` every verdict, and `engine/` the Unreal captures and records. A fresh checkout has the packed deliveries, [comparison images](FACES.md), source settings and committed reports.
