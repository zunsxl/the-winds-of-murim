# Shuangjin · Working surfaces

[Handoff and open work](handoff.md) · [Brief](../../specs/v0.2.22.md#follow-up-study--working-surfaces) · [Controls](../../specs/v0.2.22-technical-spec.md#follow-up-study--working-surfaces) · [Independent readings](readings.md) · [Rendering causes](rendering-causes.md) · [Earlier findings](../shuangjin-crossing-return/closing.md)

**The new art is in the game's Unreal packages. It has no visual sign-off.** Both independent reviewers failed Stages A and B on Epic and Low for the first revised build, `5eb1a654f`. A second round of art fixes followed and has **not** been reviewed. The study was closed at the owner's request before the final captures and the second blind review. Stage C is deferred and there is no new approved baseline.

## Builds

| Build | Commit | What exists |
|---|---|---|
| Original city | `ad3ab72d210300b47487f7c20780c22117908208` | 1,348 registered stills, 24 walks, two sealed reviews |
| First revision | `5eb1a654f` | The same stills and walks, two sealed reviews, gate walks repeated 25 times |
| Shipped revision | `0241b7269` | Gameplay checks and 44 spot stills. The full capture was stopped. No independent review |

Later commits on the branch change no city content, game source or configuration. Captures use the Unreal editor at Epic 2560 × 1440 and Low 1920 × 1080, 100% scale and 30 Hz. They are local files and are not in the repository.

## What changed

- The [mesh inventory](meshes.tsv) lists 225 changed models: joinery, doors, stair risers, the practice wall, the tea ledge at D4-10, work tools, quay grit, lanterns, plants, the D6 bank joint and the distant ridges.
- The [texture inventory](textures.tsv) lists 114 maps. Material work covers wear, damp lime, moss, broken pools, lamp paper, leaf motion, window water and visible rain.
- The [group totals](groups.tsv) show 201,188 more triangles across unique models and about 28.7 million more across all placed copies. Grass accounts for most of that. **Frame time was not measured.**
- All 2,820 simple collision hulls on the changed models kept their vertex sets. The study changed no level, placement, gameplay, lighting profile or configuration file. The two maps differ from the original only through `main`.

## Checks on the shipped revision

| Check | Result |
|---|---|
| Saved map inspection after reload | Pass |
| Walking routes | 32 of 32 pass |
| Loaded cargo routes | 37 of 39 pass. `D5-05_R2` already failed in the original city. `gallery-to-well-branch` also fails on `main` without this art |
| Foot contact, 21,503 samples | Simple collision unchanged since `00eea73a0`. One visible stair edge at D2-12 moved by 3.9 cm |
| Shoulder views | Captured on both presets in six conditions, with the figure grounded |
| Spot stills at noon and in rain | Checked by the coordinator. This is not an independent review |

## What the first review found

Both reviewers confirmed that the hall front no longer goes missing at the Low gate turn. They also saw gains in joinery, the practice wall, the D6 bank joint, pools and grass.

| Failure on `5eb1a654f` | After the second fix round |
|---|---|
| Coarse eaves on the reverse turn, smooth strips on the Low roof in `SJ-03-centre` | **Open.** Caused by the smaller Nanite pool on `main`, with or without this art. See [Rendering causes](rendering-causes.md) |
| Coarse mountain in the moon opening on the reverse turn | **Open.** Also in the original. The pool is not the cause |
| Grey hall floor on Epic at night | **Open.** Cause unproven. By day the floor is grey because of a smaller distance-field atlas on `main`, and this art adds to it |
| Falling rain, pools, water beside the signal | Reworked, unreviewed |
| Plaster and stone at hand height, D4-10 tea ledge, lamp paper | Reworked, unreviewed. Paper still nears white from about 6 m |
| Grass, distant ridges, D6 bank joint, snow on plants | Reworked, unreviewed. Bamboo canes stay rigid |
| Warehouse stairs almost black in Epic rain | **Open.** Needs light, which the study may not add |
| Scale figure lost against the hall door jamb | **Open** |
| Lantern Street seems to end at a wall at noon | **Open** |
| Epic dawn haze hides the coast | **Open** |

The reviewers also asked for evidence that was never captured: plant movement in wind, repeated night starts in the hall, and walks at dawn, at night and in snow.
