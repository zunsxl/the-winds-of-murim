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
| `run.py assemble` | Rebuilds the map from nothing. Missing tables or meshes are listed, not fatal |
| `run.py inspect` | Reopens the saved map and checks counts, bounds, materials, tags, fog scale and the shadow light cap |
| `run.py proof` | Axis proof. Build its mesh first with `dcc.py blender tools/shuangjin/engine/axis_mesh.py` |
| `capture.py --views … --conditions …` | HUD-free PNGs from the running game in `Saved/PlaytestCaptures/crossings/<preset>/`, plus a contact sheet. Each PNG has a JSON record with build, map, pose, EV100, sun, wetness and puddle values |
| `capture.py --conditions noon-nohaze` | One control against the plain picture: `nohaze`, `nostreaks`, `nosun`, `nolamps`, `figure` (a 1.75 m stand-in) |
| `capture.py --motion all` | Walks, pans and standing clips at 30 fps in `Saved/PlaytestCaptures/crossings/motion/`. A black clip fails |
| `capture.py --preset low …` | The same poses on the Low preset at 1920 × 1080 |
| `capture.py --write-scripts` | Regenerates `tests/playtest/crossings/*.json` from `views.py` |
| `build_cpp.py` | Compiles the editor target while no editor of this checkout is open |
| `tests.py [filter] [--log name]` | Runs the C++ automation tests and prints the failures |
| `round.py --label round3` | Everything above in order, with boards in `Saved/Previews/engine/<label>_<condition>.jpg` |
| `measure.py` | Clipping, black and spread per capture |
| `package.py build`, then `package.py shots` | Win64 Development package on the build drive, cook gaps, then the SJ views taken in the packaged game and compared |
| `collect.py` | Files the PNGs of an interrupted capture run |

Views are plan coordinates in `views.py`. A name prefix selects a family, so `--views SJ-02` runs all twelve stops. Conditions: `dawn` 07:15, when the sun clears the eastern hill, `noon`, `rain` 18:30, `rainnoon`, `mist`, `dusk`, `night` 22:30, `snow`.

## What decides the picture

- **`Content/Data/Crossings/Atmosphere.json`** holds sun, sky, fog, exposure and tone for four times of day by four kinds of weather. `UMurimTimeWeatherSubsystem` blends it and is the only writer at runtime. Edit the file and capture again, without rebuilding the map or the code. Blocks apply in the order `base`, hour, weather, `hour.weather`. An unknown key or a value out of range rejects the file and the shared lighting drivers take over, with a warning in the log.
- **`assemble.py`** places the sky, fog pockets, practical lights and effects, and sets the constant grade. Pocket scale is uniform because the renderer takes the largest axis.
- **Practical lights** follow the city clock: off from 06:45 to 18:00, half strength at 18:30. The 32 shadow lights are chosen in the order beacon, threshold, room, hearth, street, brightest first.

## Rules the import relies on

- Blender (x, y, z) metres arrive as Unreal (x, −y, z) × 100, with outward winding, matching normals and clockwise yaw. The import checks the bounds of every mesh against its manifest row.
- Vertex colour bytes arrive unchanged, so a painted 0.5 reads 0.5 in the material.
- `hulls` meshes must deliver the number of hulls in the manifest. `complex` meshes keep up to 15,000 triangles in the Nanite fallback because collision reads it.
- Distance fields use about 11 cm voxels for a house. Raising the scale above 1 costs over a minute and 14 MB per house.
