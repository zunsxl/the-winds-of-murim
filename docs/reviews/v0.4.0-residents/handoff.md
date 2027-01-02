# Hand-off · The first residents in Shuangjin

29 December 2026 · [Draft PR #131](https://github.com/zunsxl/the-winds-of-murim/pull/131) · [Review record](README.md) · [Product spec](../../specs/v0.4.0.md) · [Technical spec](../../specs/v0.4.0-technical-spec.md)

**The owner approved all 24 residents as they stand at `44bfa58c8` ([DEC-180](../../decisions.md#character-direction)).** In the last complete independent reading, the [ninth](nine/README.md), 20 of 24 passed both readers. The [tenth](ten/README.md) was stopped after its unaided part. Before any new reading keep this hand-off, all review records, the debt list, aliases, known points and earlier verdicts away from the readers until their unaided notes are saved. Since 29 December 2026 the `AGENTS.md` on `main` names the reviewer model for blind visual reviews. The readings recorded here used Claude Opus 5.6.

## Points left open

Accepted by the owner with the approval. They are the first places to look at if somebody works on the cast again.

| Resident | What a strict reader named last |
|---|---|
| 02 · Lighter pilot | A paler, torn-edged wedge of skin in front of the right ear, from one side |
| 03 · Shipwright | Blue-black smears on the lit left cheek at night |
| 05 · Tea factor | By day the face is pale in a dim room while the hands stay brown |
| 09 · Scales inspector | Sooty, ragged patches on the lit left shoulder at night |
| 21 · Offering florist | A pale line with a dark smudge on the right cheek at night |
| 22 · Temple attendant | At night his shadow on the wall has no crown and pin. A repair of the tenth build caused it |

04 has a violet mark on her left cheek. The approved first cast shows the same mark, and no document names it. Several readers asked whether it is meant.

## Owner decisions

The owner accepted the [model exceptions](README.md#exceptions-in-the-models) for these 24. **PR #131 is still a draft.** Marking it ready starts release processing and stays with the owner, as do the remaining [open questions](../../specs/v0.4.0.md#open-questions). No source artwork was repainted. This slice keeps `VERSION` at 0.3.0.

### Repairs that go beyond finish

Each stands in one file of `tools/ue_import/resident_fits` and can be taken out alone.

| Resident | Change |
|---|---|
| 01, 06, 09, 11, 17, 19, 22, 24 | Broad light painted into the face maps is evened out on both skin charts. 01 also has one smooth normal field over the right cheek |
| 02 | The woven backing under the straw cape takes the straw’s colour, the damp patch on the skirt is paler, the chin strap is redrawn as one band |
| 09 | All his hair is a little darker, so that goatee and moustache match. Red blots on the chin are covered |
| 11 | The right sleeve fills out by up to 1.2 cm under the arm plates, and the plates lean in |
| 14 | The brow pads are 5 mm flatter and their loose hair cards are gone |
| 17 | The hat’s brim reaches 4.5 cm further on the sunny side and its rim is even |
| 18 | The dark patches on the cheekbones are lighter |
| 20 | The web of ridges on the vest’s left shoulder lies flat. A notch in the shirt’s edge is filled |
| 22 | In the shadow pass alone his body stands 50 cm further from the door lamp |
| 23 | The side locks taper towards the bottom, so a little more of each ear shows |

## If the cast or the city changes

[ART-045 and ART-046](../../specs/v0.4.0.md#art-requirements) preserve the delivery and use one lab and game material recipe. Change a standing place in `tools/shuangjin/residents/places.json`, or tune the game’s values in `tools/ue_import/import_residents.py`. The weather, scale and lamps belong to the city. The [earlier hand-off](https://github.com/zunsxl/the-winds-of-murim/blob/f0839f65a9075de8c5fc8d91e35a63bf9897cf7f/docs/reviews/v0.4.0-residents/handoff.md) records the original leads and discarded attempts. Do not use it as current status.

1. Run the importer with `python -B tools/ue_import/import_residents.py prepare import verify --ids 20` for a single changed person. Add `--masters Body` when rebuilding that graph. Use the parent names actually changed. Inspect the saved bindings and the diff. A trial needs a normal reimport of its people. Run `python -B tools/ue_import/import_residents.py verify` for the whole cast in fresh sessions before capture.
2. After any placement change run `python -B -m tools.shuangjin.residents.build_data` and `python -B -m tools.shuangjin.residents.survey`. All 24 now pass with exit code 0. The figures compare lamps before the city multiplier of 0.24.
3. Check the sole fits with `python -B -m tools.shuangjin.residents.soles --check`. Run `python -B tools/shuangjin/engine/build_cpp.py` when C++ changes, then `python -B tools/shuangjin/engine/tests.py Residents+Hero+Camera+Hook` and `python -B -m unittest tools.shuangjin.residents.test_residents tools.ue_import.test_import_residents tools.shuangjin.residents.test_soles`.
4. Use the shared DCC queue. Keep the revision and all inputs fixed while `python -B -m tools.shuangjin.residents.capture` runs. The tool checks the evaluated face, rendered level and garment material level. Read the actual shots for sight lines and exposure. Use `--presets epic --conditions rainnoon --views portrait,figure` separately for the rain check. Capture both sides of a detail transition in one uninterrupted session. The [frame table](seven/frames.tsv) lists the verified images.
5. For a fault at one place write a repair in `tools/ue_import/resident_fits` ([guide](../../../tools/ue_import/resident_fits/README.md)). Check it with `python -B tools/ue_import/check_fits.py`, then import that person with the changed surfaces, for example `--masters Body Lock`. Before a commit import and verify all 24.
6. Under [PROC-004](../../decisions.md#standing-rules), run `python -B -m tools.shuangjin.residents.packets <fresh-name>`. Assign the entire D folder to a new Designer and the entire R folder to an independent read-only Art Reviewer. Both inspect all the native PNGs. Freeze the unaided records first. Then disclose the identity map, guides, approved controls, prior findings and relevant live evidence separately. Keep the readers’ verdicts apart. Record both on the implementation branch, preserving the disagreements. One player-visible city fault returns that resident for work and a fresh reading. The standard for AC-009 remains both readers passing all 24.

## Things to recheck

- A wrist property applied to the entire body texture can also change the temples. Compare the [scribe under the lamp](six/10-plus.webp) at +30° and check the escort’s brow. The hand mask assumes the current six bind poses.
- The floor shading is local to the six workrooms. The footprints come from the delivered soles in the work pose. Recheck them in the running game before anyone walks, changes stance or moves. Verify the engine cube is present in a packaged build.
- Cloth clearance is specific to the crossing lapels on 07, the shoulder under the silk facing on 12 and the rolled cuff on 24. Inspect their side views and the Low mesh when the pose, rig or clothes change. These are surface adjustments. The underlying intersections stay on the model list.
- The survey’s lamp values do not account for occlusion. A wall can shade a single arm. A camera just inside a doorway can also brighten the whole scene. Check both ends of a distance pair for exposure, occlusion and actual level.
- The [fourth reading](four/README.md) is an earlier independent check. The [fifth reading](five/README.md) preceded the changes to the cook, the lantern maker and several materials. The [sixth](six/README.md) was interrupted after the first readings. Its comparison data remains useful, and carries no final votes. Follow [the latest decisions](seven/README.md) first. The previous assessment of model exceptions and any extra findings from the readers stay with the owner.

## Local evidence

Preserve the local evidence before removing a worktree. In `t3-ecfe428b-ba7f1fa0db1fab0a`, under `Saved/Residents`, retain `round-eight`, `round-nine` and `round-ten` (the full frames with their records), `before` (the seventh build at the same cameras), `packets`, `keys` (alias keys and the frozen originals), `reading`, `train` (every trial with its repairs and pictures) and `diag`. `diag/probe.py` tells which triangle, slot and bind position lies under a pixel of a captured frame. `diag/round-five-unused` holds unfinished repairs for the five spots above.

The records of rounds four to seven name folders in `t3-1990ae64-a681a7a68952f822`. That worktree is not on the PC where rounds eight to ten were made. The first three sets are in `t3-5835e4d9-f074340ef3163193`. Keep external comparison images outside version control.

## Limits

These are offscreen editor captures and a sampled encounter. They establish no packaged, Shipping, performance or release sign-off. No snow, fog-only, dawn or dusk reading was made. The independent city packets cover clear noon and night. Rain, reset comparisons and exploratory angles are supplementary. A change to the city’s light, shadows, shaders or geometry can invalidate the reading even when no resident has changed.
