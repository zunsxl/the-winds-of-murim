# Hand-off · The first residents in Shuangjin

29 December 2026 · [Draft PR #131](https://github.com/zunsxl/the-winds-of-murim/pull/131) · [Review record](README.md) · [Product spec](../../specs/v0.4.0.md) · [Technical spec](../../specs/v0.4.0-technical-spec.md)

**10 of 24 residents passed both independent city reviews at `5a34cd326`. AC-009 remains open.** The owner requested a further pass on the whole cast. The [latest record](seven/README.md) names the game revision, the two independent readers and the frames they judged. Keep this hand-off, the review records, debt list, aliases, known points, controls and all earlier verdicts away from new readers until their unaided notes are saved.

## The 14 open city decisions

The [Designer](seven/D-final.md) and [Art Reviewer](seven/R-final.md) each judged all 24 on `5a34cd326`. The [merge check](seven/README.md#integration-with-main) repeats the player views after integrating main. It carries no new votes. The [fifth reading](five/README.md) passed 15 twice. The latest readers both passed 01 and 14, but seven of the earlier joint passes did not repeat. Read the [changes of judgement](seven/README.md#from-the-fifth-reading-to-the-seventh) alongside the numerical checks. The [matched player views](seven/changed.webp) show the same angles across builds. Do not carry forward a pass from a different reading.

### Both returned these eight

| Resident | Player-visible issue | Next check |
|---|---|---|
| 04 · Den runner | Yellow cuts at a dark notch on the back of the cape | Character Art should inspect the folded faces 63755 and 63685 and the lining through the idle. [Native comparison](seven/temple-and-cape.webp). Check winding before adding any fill |
| 08 · Dumpling cook | Two bands still cross the wrist under the lamp | Compare wrist normals and the hand finish through the fold in [both lights](seven/README.md#light-and-skin). The turn relieved the deepest shadow. Check the steamer rings separately as scenery |
| 09 · Scales inspector | Triangular steps interrupt the raised cuff | Inspect the rolled lining at +30° noon with and without the cloth detail. Confirm it stays closed against the wrist at night |
| 10 · Customs scribe | Dotted lock beside the cheek at −30° night | Measure coverage on that exact oblique projection, then check several consecutive frames. The [frontal correction](seven/README.md#hair) and [forehead fix](six/10-plus.webp) do not settle the side view |
| 12 · Guild broker | Skin-coloured fringe below the earring at night | Trace the remaining neck edge through +30° and straight ahead. Check the [two separate corrections](seven/README.md#cloth) against the narrow edge below the overlap |
| 18 · Weaver | Two black cuts below the lit armhole | Separate self-shadow from a folded or open edge at +30° noon. Inspect the inner lapel from both sides |
| 20 · Water carrier | Grain ends sharply across a lit collarbone | Match roughness, pore detail and colour over the boundary at both ±30° views. The shoulder leather no longer blows out |
| 22 · Temple attendant | Shorter moustache hook on Low and a brighter face crossing 8 m | Inspect the silhouette at −12° and −20° on each level. Separate the [fixed-camera hair sample](seven/switches.webp) from the exposure history of the approach. Also recheck the [dark rain diagnostic](seven/22-rain.webp) |

### The Designer returned six more

| Resident | Next check |
|---|---|
| 06 · Fish seller | Check the gap between the knot and basket loop from behind. The earlier throat line is faint |
| 07 · Skein dyer | Trace the second notch on the inner lapel at −30° night. Check the crossing with light from both sides |
| 11 · Yamen constable | Inspect the thumb web by day and the blue wedge at night. Keep the improved quilt separate from the hand finding |
| 15 · Martial instructor | The dotted border on the low front patch disappears between 7.98 and 8.02 m. Check thread coverage in the fixed pair and automatic approach |
| 21 · Offering florist | Inspect the remaining break in the inner binding at the bottom of the V, especially −30° night |
| 23 · Signal keeper | Trace the irregular dark patch from jaw to collar at night and +30°. Preserve the improvement to eye glare |

Character Art owns geometry, bindings, hair coverage and grip. Technical Art owns the skin, filtering and shadow response. Runtime and Technical Art should check switches together. The delivery is pinned. A repair to the artist’s source needs an owner decision and a new verified delivery. Retest the affected and neighbouring views before two fresh whole-cast readings.

## Owner decisions

**Leave the PR in draft.** Marking it ready starts release processing. The owner decides readiness and the [remaining questions](../../specs/v0.4.0.md#open-questions), particularly [model exceptions](README.md#exceptions-in-the-models), helper joints, custom hair shading, face maps, late detail switches and standing places. No source artwork was repainted. No model exception was accepted. This slice keeps `VERSION` at 0.3.0.

## If the cast or the city changes

[ART-045 and ART-046](../../specs/v0.4.0.md#art-requirements) preserve the delivery and use one lab and game material recipe. Change a standing place in `tools/shuangjin/residents/places.json`, or tune the game’s values in `tools/ue_import/import_residents.py`. The weather, scale and lamps belong to the city. The [earlier hand-off](https://github.com/zunsxl/the-winds-of-murim/blob/f0839f65a9075de8c5fc8d91e35a63bf9897cf7f/docs/reviews/v0.4.0-residents/handoff.md) records the original leads and discarded attempts. Do not use it as current status.

1. Run the importer with `python -B tools/ue_import/import_residents.py prepare import verify --ids 20` for a single changed person. Add `--masters Body` when rebuilding that graph. Use the parent names actually changed. Inspect the saved bindings and the diff. A trial needs a normal reimport of its people. Run `python -B tools/ue_import/import_residents.py verify` for the whole cast in fresh sessions before capture.
2. After any placement change run `python -B -m tools.shuangjin.residents.build_data` and `python -B -m tools.shuangjin.residents.survey`. All 24 now pass with exit code 0. The figures compare lamps before the city multiplier of 0.24.
3. Check the sole fits with `python -B -m tools.shuangjin.residents.soles --check`. Run `python -B tools/shuangjin/engine/build_cpp.py` when C++ changes, then `python -B tools/shuangjin/engine/tests.py Residents+Hero+Camera+Hook` and `python -B -m unittest tools.shuangjin.residents.test_residents tools.ue_import.test_import_residents tools.shuangjin.residents.test_soles`.
4. Use the shared DCC queue. Keep the revision and all inputs fixed while `python -B -m tools.shuangjin.residents.capture` runs. The tool checks the evaluated face, rendered level and garment material level. Read the actual shots for sight lines and exposure. Use `--presets epic --conditions rainnoon --views portrait,figure` separately for the rain check. Capture both sides of a detail transition in one uninterrupted session. The [frame table](seven/frames.tsv) lists the verified images.
5. Under [PROC-004](../../decisions.md#standing-rules), run `python -B -m tools.shuangjin.residents.packets <fresh-name>`. Assign the entire D folder to a new Designer and the entire R folder to an independent read-only Art Reviewer. Both inspect all the native PNGs. Freeze the unaided records first. Then disclose the identity map, guides, approved controls, prior findings and relevant live evidence separately. Keep the readers’ verdicts apart. Record both on the implementation branch, preserving the disagreements. One player-visible city fault returns that resident for work and a fresh reading. The standard for AC-009 remains both readers passing all 24.

## Things to recheck

- A wrist property applied to the entire body texture can also change the temples. Compare the [scribe under the lamp](six/10-plus.webp) at +30° and check the escort’s brow. The hand mask assumes the current six bind poses.
- The floor shading is local to the six workrooms. The footprints come from the delivered soles in the work pose. Recheck them in the running game before anyone walks, changes stance or moves. Verify the engine cube is present in a packaged build.
- Cloth clearance is specific to the crossing lapels on 07, the shoulder under the silk facing on 12 and the rolled cuff on 24. Inspect their side views and the Low mesh when the pose, rig or clothes change. These are surface adjustments. The underlying intersections stay on the model list.
- The survey’s lamp values do not account for occlusion. A wall can shade a single arm. A camera just inside a doorway can also brighten the whole scene. Check both ends of a distance pair for exposure, occlusion and actual level.
- The [fourth reading](four/README.md) is an earlier independent check. The [fifth reading](five/README.md) preceded the changes to the cook, the lantern maker and several materials. The [sixth](six/README.md) was interrupted after the first readings. Its comparison data remains useful, and carries no final votes. Follow [the latest decisions](seven/README.md) first. The previous assessment of model exceptions and any extra findings from the readers stay with the owner.

## Local evidence

Preserve the local evidence before removing a worktree. In `t3-1990ae64-a681a7a68952f822`, under `Saved/Residents`, retain `controls-f0839f65a`, `round-four`, `trial-c`, `trial-d`, `round-five`, `packets`, `reading`, `verdicts`, `controls`, `repeat-five`, `ordered-five`, `edges-five`, `arc-five`, `compare-walk-five`, `temple-five`, `continuous-five` and `work`. The [fifth ledger](five/capture.json) refers to those frames. Also retain `round-seven`, `arc-seven`, `edges-seven`, `ordered-seven`, `after-merge`, `trial-pair-g` and `maker-east` in the same worktree, including all full-resolution PNGs and their sidecars. In the seven folder and signed records, `captures` is the name used during the reading. The full set was archived as `round-seven` before integrating main. The merge repeat is in `after-merge`. Keep the original target references local.

The temporary checkout for `d5210a113` was no longer available during the sixth source comparison. The [sixth archive](six/README.md) distinguishes the recovered records and the exhibits copied earlier from the missing raw frames. Keep the working evidence for further readings in a durable archive before any temporary checkout is retired. Store external comparison images outside version control.

The original hand-off locates the first three image sets, briefs, keys, notes and `ARCH-003/mutate.py` in `t3-5835e4d9-f074340ef3163193` on the linked PC. Retain those materials there. The 28 further deliberate faults remain unrun. The [debt list](../../tech-debt.md) keeps the other findings.

## Limits

These are offscreen editor captures and a sampled encounter. They establish no packaged, Shipping, performance or release sign-off. No snow, fog-only, dawn or dusk reading was made. The independent city packets cover clear noon and night. Rain, reset comparisons and exploratory angles are supplementary. A change to the city’s light, shadows, shaders or geometry can invalidate the reading even when no resident has changed.
