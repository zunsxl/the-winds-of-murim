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
| `run.py weather,inspect` | Refresh the Crossings cloud and precipitation assets in place, then verify the saved map against them. |
| `traversal.py --loaded` | Carries a 1.2 × 0.5 × 2.4 m load along 37 freight, market, crossing, D6 and stair routes, out and back, turning on the spot at each corner. Results in `Saved/Crossings/loaded.json`. `--plan` prints the routes and the streets left out with the reason. No project document gives a loaded width, so the size comes from the D4-01 door study. |
| `run.py traversal` | Checks support, headroom and capsule clearance along the saved routes in a separate editor session. Open the results in `Saved/Crossings/traversal.json`. |
| `run.py proof` | Axis proof. Build its mesh first with `dcc.py blender tools/shuangjin/engine/axis_mesh.py` |
| `capture.py --views … --conditions …` | HUD-free PNGs from the running game in `Saved/PlaytestCaptures/crossings/<preset>/`, plus a contact sheet. Each PNG has a JSON record with build, map, pose, EV100, sun, wetness and puddle values |
| `capture.py --conditions noon,noon-nohaze` | Pair an ordinary view with one control. Use `nohaze`, `nostreaks`, `nosun`, `figure` (a 1.75 m stand-in), or the lamp controls below. |
| `capture.py --motion all` | Walks, pans and standing clips at 30 fps in `Saved/PlaytestCaptures/crossings/motion/`. A black clip fails |
| `capture.py --preset low …` | The same poses on the Low preset at 1920 × 1080 |
| `capture.py --views returns,shops` | Studies outside the walk. `returns` holds 40 reverse and near views, `shops` the street and inside view of all 23 D2 and 17 D3 shops with their own doors opened. Add a district, as in `returns-D6` or `shops-D2`. A set that exceeds the script limit splits by itself. |
| `capture.py --views craft` | Eleven surfaces in all six districts, each from 3, 2, 1 and 0.5 m on one line of sight |
| `capture.py --port-sheet [--preset low]` | Boards the v0.2.0 port baselines beside the views that answer them, listed as `PORT_PAIRS` in `views.py`. Take them with `round.py --only port` |
| `capture.py --resume --preset both --views … --conditions …` | Takes only the frames this build still lacks, 45 views a launch. Repeat the same command after an interruption. A new commit or changed asset makes every earlier frame count as missing |
| `motion_pass.py --routes water --condition rain` | Port and Home Valley water, each with a standing and a travelling camera for 12 s |
| `motion_pass.py --stage-a --async-png` | Native walks with up to four PNGs compressed on worker threads. Needs an editor built with `MurimMotionPngQueue.h`. Without the switch the recording is unchanged |
| `motion_pass.py --packaged --preset both --routes hall,axis --condition rain --async-png` | Record the return through the hall and the lateral walk facing the signal tower in the verified Win64 game. Use `--dry-run` to estimate space on the archive and checkout drives. |
| `capture.py --write-scripts` | Regenerates `tests/playtest/crossings/*.json` from `views.py` |
| `presets.py` | PT-35 checks the five presets and the return to Low within 2 of 255. Every visit starts a new session, which restores clock, wind time and weather, and switches the preset after that, so clouds match and nothing hides what a preset leaves behind. A settled Low set comes first. An unsettled start or a different sky is reported as such, not as a preset fault. The report in `Saved/PlaytestCaptures/crossings/presets/` records occlusion and sky per frame. A failed run saves its measurements in `Saved/Crossings/presets-failure-<run>.json`. |
| `presets.py --low-control` | The same schedule entirely on Low. Run it after PT-35, passed or failed. It idles for the frames PT-35 spent on shaders and fails if the two spans differ by more than 5 %. Compare `lowDrift` in `presets-low-control/XC-low-control-drift.json` |
| `build_cpp.py` | Compiles the editor target while no editor of this checkout is open. A clean build writes the receipt `Saved/Crossings/editor_build.json` with the hashes of the source, the project file and the modules. `tests.py`, `package.py build` and every step that starts the game refuse to run when one of them has changed since (`compiled.py`). `audit_evidence.py` without `--build-manifest`, `capture.py --resume` and `tools/verify-all.sh --suite engine` refuse too. If the source changed and the modules did not, there is no receipt, because the build tool may have skipped a file with an old time. `--fresh` then recompiles everything. Run it on each machine after a checkout |
| `tests.py [filter] [--log name]` | Runs the C++ automation tests. A pass needs editor exit 0, a finished queue, a success for every test found and every matching test declared in `Source`. Tests that need a renderer are named as not covered |
| `round.py --only stills` | The full set of 90 cameras, four conditions and two presets with its audit, resumable. `returns`, `shops`, `craft`, `port`, `water` and `loaded` also run only when named |
| `round.py --label round3` | The default round in order, with boards in `Saved/Previews/engine/<label>_<condition>.jpg` |
| `measure.py` | Clipping, black and spread per capture |
| `package.py build`, `package.py verify`, then `package.py shots` | Cook and verify the Win64 Development package, then compare the SJ views taken in the packaged game. Use `build --skip-zen-store` when Zen is unavailable. `--skip-build` is refused unless the source and executable are those of the last full build. |
| `recover.py --preset epic` or `collect.py` | Audit an interrupted full still batch. Use `--source DIR` for an archive or `--output NEW_DIR` to copy intact PNGs, sidecars and an index without changing originals. Earlier camera sets and runs missing a build snapshot or run ID remain diagnostic only. |

The `weather` step and full assembly share the same recipes. Rebuild the editor first if the Niagara builder has changed. For the bank outlets, both steps use the placement table's source order, 180 m cells and 64-site limit. Only the group of five drains entirely on the bank gets a separate trajectory. The two bank outlets grouped with the quay keep the common effect. The saved level still references the shared system. The Crossings clock binds the city version only if the component's ordered positions and bounds match the recipe. Update the recipe version in `particles.bank_runoff` after changing the emitter code.

Views are plan coordinates in `views.py`. A name prefix selects a family, so `--views SJ-02` runs all twelve stops. `all` means the 90 cameras of the walk. Studies and study sets need their name.

Use one row at a time with `capture.py --conditions` to compare skies at the same hour. The four columns keep their usual seasons and day 3. Season, sun angle and foliage can differ across a row. Compare the same column between builds to judge a change.

| Local time | Clear, spring | Mist, autumn | Rain, spring | Snow, winter |
|---|---|---|---|---|
| 07:15 | `dawn` | `mistdawn` | `raindawn` | `snowdawn` |
| 12:00 | `noon` | `mistnoon` | `rainnoon` | `snow` |
| 18:30 | `evening` | `mistevening` | `rain` | `snowevening` |
| 22:30 | `night` | `mistnight` | `rainnight` | `snownight` |

Keep the autumn `mist` study at 09:00. For continuous editor diagnostics run `motion_pass.py --preset both --diagnostic --async-png` with each of these selections.

* `--routes axis --condition rainbefore` starts at 17:48 and comes back before the first lamp lights. Compare with `rain` to judge how the tower reads by silhouette. The sunlight also changes between the two.
* `--routes hall,hall-steps --condition rain` records the original approach and a second approach that climbs at the six risers, keeping the eye near 1.6 m. Keep their results separate.
* `--routes hall-descent --condition rain` looks down 43.5° all the way from inside the hall to the court. The other two walks can lose the top step before the camera pitches down. Check all six nosings here, then repeat at noon. This is a separate view of the footing, with a second of rest at each end.
* `--routes street --condition firstlight` follows the spring lamps from 05:12 through their fade. Repeat with `--condition dusk` for their return from 18:00 in autumn. The default five routes stay unchanged.

The build creates the staging parent if needed and publishes `archive-v0.2.22-atmosphere-dev` beside the directory set by `TWOM_UE_DDC_DIR` in `.env.local`. Sibling cache directories share the same archive. Give isolated builds distinct parent directories. Setting `UE-LocalDataCachePath` changes only the cooker's cache.

`motion_pass.py --packaged` verifies the archive before and after each walk. It checks that the game opens in the city, then collects native frames, sidecars and traces under `Saved/PlaytestCaptures/crossings/motion/packaged/`. Each session records the cook receipt. Every frame must report the packaged offscreen viewport and pass the same camera, timing, weather and image checks as an editor walk. These inspection walks cannot establish Stage C. The package supports the city water routes `port-still,port-moving`. Use the editor for Home Valley.

On first start the engine writes `Windows/Engine/Saved/Config/Windows/Manifest.ini` into the package. `package.py verify` accepts that path with its exact 25 bytes and nothing else beside it. A build or transfer that contains the file fails. `package.py shots` compares its frames with editor frames of the same map, so run `capture.py` with the same preset, views and conditions first. It names any that are missing before the game starts.

The game clock runs while a view loads. The `wait_ready` step checks shaders and pipeline precaching. In a Crossings editor game it also waits for static meshes, mesh distance fields and Lumen mesh cards. A visible roof can leak skylight until that work finishes. After a wait the renderer gets another 45 frames of lighting history before a second readiness check. Look for `Crossings ready` in the launch log. A zero count means no reported pending builds at that poll. Check the image for missing geometry and repeat the launch to assess convergence.

The wait limit is 400 polls of 15 frames. Including the polls themselves, that can advance the clock almost 2.4 game hours. Every still and clip therefore restores the requested time after readiness, settles light and exposure for 75 frames at that hour, and restores it again 12 frames before the picture. The audit rejects a still whose clock is more than 12 ticks, 24 game seconds, past the requested time.

Forced weather holds for 7,200 ticks from the start of a session, one tick a frame. `capture.py` therefore starts a new session inside a script before 4,000 planned ticks, and the audit rejects any frame whose current or coming weather is not the one asked for. After an interruption the next command removes the Android token block that a killed editor leaves in `Config/DefaultEngine.ini`.

### Cameras and collision

`python -m tools.shuangjin.engine.solids` checks every registered camera and every frame of the recorded city walks against the exported collision, in about 20 seconds without Unreal. Its test runs with the others. Run it after moving a camera or furniture beside one. Door leaves, moored boats and Home Valley are not in it.

### Uncommitted builds

A frame taken with uncommitted changes reads `DIAGNOSTIC` in the still audit, never `READY`, and the audit exits 2. For trials add `--diagnostic` to `audit_evidence.py` or `round.py`. The report then says so and exits 0. `presets.py`, `motion_pass.py`, `weather_pass.py` and `air_pass.py` do not start on such a tree without `--diagnostic`. With it their reports read `DIAGNOSTIC` and carry `"evidence": "diagnostic"`. Commit first, then take release frames.

### Sharing editor captures between machines

Every machine compiles its own game modules, so `gameModuleSha256` differs even at the same commit and one audit never accepts editor frames from two machines. Give each machine whole sets: all frames that share an audit or are compared with each other come from one machine, one commit and one build. Audit the set on the machine that took it, then copy the frames and the report together.

### Packaged frames from another machine

1. On that machine run `package.py shots` as usual. Copy its `Saved/PlaytestCaptures/crossings/packaged-<preset>/` with every PNG and JSON, and its `Saved/Crossings/package.json`, into a new folder here, for example `Saved/Crossings/packaged/<machine>-<commit>/`. Keep the folder name `packaged-<preset>` and never mix machines or builds in one folder.
2. Audit it against its own receipt, not against this checkout:
   `python tools/shuangjin/engine/audit_evidence.py --source Saved/Crossings/packaged/<machine>-<commit> --build-manifest Saved/Crossings/packaged/<machine>-<commit>/package.json --method packaged-offscreen --preset low --views all --output Saved/Crossings/<machine>-<commit>.json`
   Use `packaged-viewport` for a `packaged-viewport-<preset>` folder.
3. The audit compares each sidecar with the receipt: commit, map, atmosphere, city inputs, executable and package hash. Two machines count as one build only if those six agree.
4. A set taken before a change to the cameras or the sidecar fails here even if it was sound. Audit it with the tools of its own commit, from a separate checkout, and label it with that commit. The 360 Low frames from the laptop and the 42 from the desktop belong to `f87072ab7`. They have no door record and predate the camera changes, so this checkout blocks them. They remain evidence for that build only.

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

### Interior lighting

For the [ART-042 follow-up](../../../docs/specs/v0.2.22-technical-spec.md#follow-up-study--interior-lighting), keep the starting frames and sidecars separately before relighting. From the repository root, use the staged rooms, occupied lots, fixtures and ordinary light tables. The dressing build also runs `interior_lights` after `lights`.

```powershell
python -m tools.shuangjin.dressing.interior_lights
python -m unittest tools.shuangjin.dressing.test_window_light tools.shuangjin.dressing.test_warehouse_lamps tools.shuangjin.dressing.test_passage_lamps tools.shuangjin.dressing.test_interior_lights
python tools/shuangjin/engine/tables.py
python tools/shuangjin/engine/build_cpp.py
python tools/shuangjin/engine/run.py relight,inspect
python tools/shuangjin/engine/tests.py Crossings
```

`relight` replaces the saved map’s `Lights/` actors, including the brackets and bedside lamps from `rooms_lanterns.json`. Full assembly uses the same placements and `lights_interiors.json`. The new placements live in Detail. Check for an incidental re-save of the persistent map and inspect the final pair again after reload. On reload check the fixture placement, window cone direction and reach, practical shadows and Low fills.

```powershell
python tools/shuangjin/engine/capture.py --resume --preset both --views interiors,passages,warehouse-climb,warehouse-return --conditions noon,rainnoon,rain,night
python tools/shuangjin/engine/round.py --only lamps --diagnostic
python tools/shuangjin/engine/motion_pass.py --preset both --routes hall --condition rain --diagnostic
```

`interiors` and `passages` are study sets outside `all`. Check the guest room at `interior-D4-01_Inn1`, the brazier at `interior-D4-13_R3` and the tower room at `interior-D6-02_Store`. Follow the warehouse stair in both directions. Check for spill through walls or floors and loss of detail as the eye turns back outside. The [lamp controls](#lamp-comparisons) leave window light in place even at noon with lamps off. Keep these editor diagnostics separate from packaged play under [DEC-171](../../../docs/decisions.md#automated-playtests-retired).

## What decides the picture

- **`Content/Data/Crossings/Atmosphere.json`** holds sun, sky, fog, exposure and tone for four times of day by four kinds of weather. `UMurimTimeWeatherSubsystem` blends it and is the only writer at runtime. Edit the file and capture again, without rebuilding the map or the code. Blocks apply in the order `base`, hour, weather, `hour.weather`. An unknown key or a value out of range rejects the file and the shared lighting drivers take over, with a warning in the log.
- **`assemble.py`** places the sky, fog pockets, practical lights and effects, and sets the constant grade. Pocket scale is uniform because the renderer takes the largest axis.
- **Practical lights** follow the city clock: off from 06:45 to 18:00, half strength at 18:30. Up to 32 shadow lights are chosen in the order beacon, threshold, room, hearth, street, brightest first.

## Rules the import relies on

- Blender (x, y, z) metres arrive as Unreal (x, −y, z) × 100, with outward winding, matching normals and clockwise yaw. The import checks the bounds of every mesh against its manifest row.
- Vertex colour bytes arrive unchanged, so a painted 0.5 reads 0.5 in the material.
- `hulls` meshes must deliver the number of hulls in the manifest. `complex` meshes keep up to 12,000 triangles in the Nanite fallback for walkable streets, stairs, bridges and terrain (with lower caps of 6,000 for quays, 3,000 for cliffs and 1,500 for seabed tiles in [`import_assets.py`](import_assets.py)) because collision reads it.
- Distance fields use about 11 cm voxels for a house. Raising the scale above 1 costs over a minute and 14 MB per house.
