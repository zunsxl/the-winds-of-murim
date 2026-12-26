# Shuangjin crossings · Engine integration

[Build contract](../../../docs/specs/v0.2.21-claude-build-contract.md) · [Runtime data](../survey/RUNTIME_DATA.md) · [Lighting research](../../../docs/references/visual-fidelity/research.md)

Staged art becomes `/Game/Shuangjin` assets, the map `/Game/Maps/L_ShuangjinCrossings` and review captures. Every Unreal and Blender start goes through `common/dcc.py`, so commands may wait in the shared queue. Run from the repository root.

## Daily loop

```bash
python tools/shuangjin/engine/tables.py                              # placement faults, no Unreal needed
python -m tools.shuangjin.survey.runtime_data                        # door pages from Placements/doors_*.json
python tools/shuangjin/engine/run.py import,assemble,inspect         # changed meshes, whole map, verification
python tools/shuangjin/surface/run.py shelter                        # what stands under a roof, for dry floors and bare snow
python tools/shuangjin/engine/capture.py --views SJ-01,SJ-03 --conditions rain,noon
```

| Command | Result |
|---|---|
| `run.py import [--groups Houses,Doors] [--names SM_x] [--force]` | Imports changed FBX files only. Slots without `MI_<Slot>` get a flat stand-in and rebind on a later run |
| `run.py assemble` | Rebuilds the map from the placement tables. Input faults and missing referenced meshes stop the build |
| `run.py inspect` | Reopens the saved map and checks counts, bounds, materials, tags, fog scale and the shadow light cap |
| `run.py traversal` | Checks support, headroom and capsule clearance along the saved routes in a separate editor session. Open the results in `Saved/Crossings/traversal.json`. |
| `run.py proof` | Axis proof. Build its mesh first with `dcc.py blender tools/shuangjin/engine/axis_mesh.py` |
| `capture.py --views … --conditions …` | HUD-free PNGs from the running game in `Saved/PlaytestCaptures/crossings/<preset>/`, plus a contact sheet. Each PNG has a JSON record with build, map, pose, EV100, sun, wetness and puddle values |
| `capture.py --conditions noon,noon-nohaze` | Pair an ordinary view with one control. Use `nohaze`, `nostreaks`, `nosun`, `figure` (a 1.75 m stand-in), or the lamp controls below. |
| `capture.py --motion all` | Walks, pans and standing clips at 30 fps in `Saved/PlaytestCaptures/crossings/motion/`. A black clip fails |
| `capture.py --preset low …` | The same poses on the Low preset at 1920 × 1080 |
| `capture.py --write-scripts` | Regenerates `tests/playtest/crossings/*.json` from `views.py` |
| `presets.py` | PT-35 checks the five presets and the return to Low. The report in `Saved/PlaytestCaptures/crossings/presets/` records all four occlusion settings per frame and first-to-last Low drift per view. A failed run saves its measurements in `Saved/Crossings/presets-failure-<run>.json`. |
| `presets.py --low-control` | Repeats the 18-shot schedule entirely on Low to measure ordinary drift. Compare `lowDrift` in `presets-low-control/XC-low-control-drift.json` beside the PT-35 folder. The control leaves PT-35 results and the 2/255 limit unchanged. |
| `build_cpp.py` | Compiles the editor target while no editor of this checkout is open |
| `tests.py [filter] [--log name]` | Runs the C++ automation tests and prints the failures |
| `round.py --label round3` | Everything above in order, with boards in `Saved/Previews/engine/<label>_<condition>.jpg` |
| `measure.py` | Clipping, black and spread per capture |
| `package.py build`, `package.py verify`, then `package.py shots` | Cook and verify the Win64 Development package, then compare the SJ views taken in the packaged game. Use `build --skip-zen-store` when Zen is unavailable. |
| `recover.py --preset epic` or `collect.py` | Audit an interrupted full still batch. Use `--source DIR` for an archive or `--output NEW_DIR` to copy intact PNGs, sidecars and an index without changing originals. Earlier camera sets and runs missing a build snapshot or run ID remain diagnostic only. |

Views are plan coordinates in `views.py`. A name prefix selects a family, so `--views SJ-02` runs all twelve stops. Conditions: `dawn` 07:15, when the sun clears the eastern hill, `noon`, `rain` 18:30, `rainnoon`, `mist`, `dusk`, `night` 22:30, `snow`.

The build creates the staging parent if needed and publishes `archive-v0.2.21-claude-dev` beside the directory set by `TWOM_UE_DDC_DIR` in `.env.local`. Sibling cache directories share the same archive. Give isolated builds distinct parent directories. Setting `UE-LocalDataCachePath` changes only the cooker's cache.

## Repeatable lighting controls

Use the [visual checks](../../../docs/visual-fidelity.md#required-visual-checks) and [district dossier](../../../docs/specs/v0.2.21-shuangjin-all-dossier.md) for the review. Rebuild the editor after changing the playtest hook. Run `round.py --only tests,form,shadows` first. Check the form and air results before the dressed walk. The following steps use both Epic at 2560 × 1440 and Low at 1920 × 1080.

| Step | Evidence |
|---|---|
| `traversal` | Check support, step centres and the clearance of a 40 cm radius capsule on the saved editor map. Record any blocking surface and its position before changing the route. |
| `form` | Fog off, fog on and scale figure at the locked noon camera and EV100 0. The lighting-only view can retain translucent or emissive surfaces. |
| `air` | Record the linear contrast of matched light and dark faces at 6, 35, 100 and 253 m in clear noon and rainy dusk. Repeat with local fog volumes disabled and after a fresh launch. Check the card depths before interpreting contrast. |
| `return` | Record the court axis and bank gateway in both directions at noon with neutral materials, EV100 0 and the air off and on. Use `motion_pass.py --stage-a --dry-run` to estimate storage first. |
| `shadows` | The Martial Hall staff on the same court paving at 0, 10 and 100 cm lift. Follow its contact edge at dawn, noon and rainy noon. |
| `lamps` | Isolate lamp emission, local spill and bloom at rainy dusk. Compare the same five views at noon with the practical lights on and off. |
| `landings` | The bottom and top of the teahouse stair and the southern wall of the Martial Hall. |
| `stairs` | Look up the warehouse and customs stairs at the trimmed beams, then back down from the landing. |
| `shelter` | Compare open and sheltered stone at the customs canopy, gallery and hall sill at noon and in rain. Hide only the rain sprites in the third view. |
| `weather` | Seed 52, natural shower and clearing at SJ-05. The simulation advances between samples. These are stills, separate from normal-speed motion. |
| `epic`, `low` | Normal adaptation at 83 walk stops and seven details for dawn, noon, rain and night. |
| `motion` | Native frames, pose traces and sidecars. Use `motion_pass.py --dry-run --routes all` to check space first. |

Launch controls with `capture.py --fixed-ev 0` and optionally `--neutral`. The requested flags are stored in each sidecar. Controlled runs are filed separately under `Saved/PlaytestCaptures/crossings/diagnostics/<settings hash>/<preset>`. Confirm the actual frame, exposure and control flags. A normal run cannot reuse these images. Use `audit_evidence.py --views all --output Saved/Crossings/stills.json` with an unused report name to check the complete standard still set. A clean audit establishes evidence integrity only. Offscreen or inspection-camera results cannot pass the packaged shoulder-camera and action review.

### Lamp comparisons

Run `python tools/shuangjin/engine/round.py --only lamps` after the editor build and map inspection. The step captures 70 stills and audits the two sets on both presets. Each set holds the same clock tick, sky and exposure within a view. The hook releases the clock between shots so the next view can settle.

| Conditions for `capture.py --conditions` | Exposure | What to look for |
|---|---|---|
| `rain,rain-noemission,rain-nolamps,rain-nobloom` | `--fixed-ev -2.91` | At 18:30, the lamps are at half strength. Compare each control to `rain`. Check the occupied threshold in grayscale, then the paper, the lit surface and the halo separately. |
| `noon,noon-lampson,noon-nolamps` | `--fixed-ev 0` | At clear noon, the ordinary schedule is off. `lampson` forces both emission and spill to full strength. The last frame checks that the daylight view returns. |

`noemission` turns off emission from paper lanterns and occupied windows. `nolamps` removes only the practical lights’ spill, preserving the glowing paper and Low fill lights. `nobloom` disables bloom alone. These playtest controls leave the recorded day and night schedule intact.

Use `--views SJ-03-centre,SJ-04-south,SJ-04-away,SJ-05-street,SJ-05-ridge` to reproduce the set. In the Martial Hall, `SJ-04-away` turns from the same eye as `SJ-04-south` until the paper shade leaves the frame. Check that the striking post stays lit on the near side and shadowed on the far side. Each sidecar records emission, spill, and the actual visibility and intensity of the D4-02 room lamp at (8940, −980, 1300) cm. Expect 31.2 lm at rainy dusk and 62.4 lm when forced on.

The contact sheets sit beside the preset folders under `diagnostics/<settings hash>/sheet-lamps-<time>-<preset>.jpg`. Columns follow the views above and rows follow the listed conditions. Inspect the original PNGs for the visual decision. The two `Saved/Crossings/lamps-<run>-<time>.json` reports check the measurements and matched reference frames. To repeat an audit, pass the same views, conditions and exposure to `audit_evidence.py`.

## What decides the picture

- **`Content/Data/Crossings/Atmosphere.json`** holds sun, sky, fog, exposure and tone for four times of day by four kinds of weather. `UMurimTimeWeatherSubsystem` blends it and is the only writer at runtime. Edit the file and capture again, without rebuilding the map or the code. Blocks apply in the order `base`, hour, weather, `hour.weather`. An unknown key or a value out of range rejects the file and the shared lighting drivers take over, with a warning in the log.
- **`assemble.py`** places the sky, fog pockets, practical lights and effects, and sets the constant grade. Pocket scale is uniform because the renderer takes the largest axis.
- **Practical lights** follow the city clock: off from 06:45 to 18:00, half strength at 18:30. Up to 32 shadow lights are chosen in the order beacon, threshold, room, hearth, street, brightest first.

## Rules the import relies on

- Blender (x, y, z) metres arrive as Unreal (x, −y, z) × 100, with outward winding, matching normals and clockwise yaw. The import checks the bounds of every mesh against its manifest row.
- Vertex colour bytes arrive unchanged, so a painted 0.5 reads 0.5 in the material.
- `hulls` meshes must deliver the number of hulls in the manifest. `complex` meshes keep up to 15,000 triangles in the Nanite fallback because collision reads it.
- Distance fields use about 11 cm voxels for a house. Raising the scale above 1 costs over a minute and 14 MB per house.
