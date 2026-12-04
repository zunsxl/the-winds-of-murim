# The Winds of Murim — Project Profile

Technical facts every agent needs before touching the project. Owned by the Software Architect; updated when an approved technical spec changes a fact here. Where this file and an approved technical spec disagree, the spec for the version being built wins and the mismatch is reported.

**Established by:** [v0.1.0 technical spec](specs/v0.1.0-technical.md); extended by the [v0.2.0 technical spec](specs/v0.2.0-technical.md) (the entries marked v0.2.0 hold once its tickets land). The project does not exist in the repository until ARCH-001 of that spec lands; until then this file describes the target, not the current tree.

## Engine and platform

| Fact | Value |
|---|---|
| Engine | Unreal Engine 5.8; `EngineAssociation` `"5.8"` in `TheWindsOfMurim.uproject` |
| Platform | Windows 64-bit, DirectX 12; keyboard and mouse |
| Version | `ProjectVersion` in `Config/DefaultGame.ini` under `[/Script/EngineSettings.GeneralProjectSettings]` |
| Engine plugins | `EnhancedInput`, `Niagara`, `PCG`, `Volumetrics`; from v0.2.0 also `ProceduralMeshComponent`. No third-party plugins. |
| Large files | Git LFS for `.uasset`, `.umap`, `.png`, `.fbx`, `.ttf`, `.otf`, `.bmp` |

## Layout

| Path | Contents |
|---|---|
| `Source/MurimCore/` | Game rules and state. Pure C++, depends on `Core` only, integer simulation arithmetic, no transcendental functions, seeded `FRandomStream` only. |
| `Source/MurimGame/` | Subsystems, config loading, camera, input, sky, UMG. Subfolders under `Public/` and `Private/`: `World`, `Camera`, `Player`, `Sky`, `UI`, `Shell`. |
| `Source/MurimCore/Private/Tests/` | Core Automation tests, names `Murim.Core.*` |
| `Source/MurimGame/Private/Tests/<Area>/` | Engine Automation tests, names `Murim.Game.<Area>.*` |
| `Source/MurimGame/Private/Tests/Playtest/` | Automated playtests `PT-N`, names `Murim.Playtest.*`, run by Gauntlet on the packaged `Test` build |
| `Content/Data/*.json` | Tunables, staged loose; integer `schemaVersion`; at most 64 KiB each; whole-file fallback to built-in defaults |
| `Content/Maps/` | `Boot` (default map), `HomeValley`, `Tests/` |
| `Content/World/MPC_World` | The one Material Parameter Collection for time, season, weather, and sight line |
| `ArtSource/vX.Y.Z/` | Source art by version; credits and licences in `ArtSource/ART_README.md` |
| `tests/playtest/` | Per-version automated playtest report (`vX.Y.Z.md`), the Designer's visual review (`vX.Y.Z-visual-review.md`), and approved capture baselines (`baselines/vX.Y.Z/`) |
| `tools/` | `verify-all.sh` and helpers; documented in `tools/README.md` |

From v0.2.0:

| Path | Contents |
|---|---|
| `Source/MurimCore/Public/Domain/`, `Private/Domain/` | Domain rules: valley grid, building catalogue, placement, construction, roads, clearing, and the kept-valley format |
| `Source/MurimGame/` subfolders `Domain`, `Build`, `Built`, `Playtest` | Domain subsystem and keep store; build tool, road curve, selection; the view that draws built things; the playtest driver (non-Shipping) |
| `Source/MurimEditor/` | Editor-only module. Holds the `MurimBakeValleyGrid` commandlet, which must be re-run (and `/Game/World/DA_ValleyGrid` committed) whenever the Landscape, the water mask, or rock instances change |
| `Content/World/DA_ValleyGrid`, `Content/World/RT_ValleyMask` | The baked rule grid; the run-time mask for ground overlays and cleared ground |
| `Content/Built/` | Buildings, stages, terraces, roads, bridges, ghosts, and their materials |
| `<project saved directory>/SaveGames/KeptValley.sav` | The one kept valley: a versioned binary file, written by the game and treated as untrusted input when read |

## Standing technical rules

- The engine is never paused and time dilation is never changed. Simulation time is the tick counter in `MurimCore`; ambient motion uses the ambient clock; materials read time from `MPC_World`, never the engine `Time` node.
- Custom collision channels are named only in `Source/MurimGame/Public/MurimCollisionChannels.h`.
- Developer controls are inside `#if !UE_BUILD_SHIPPING`. Shipping targets never enable the console, cheats, logging, or checks.
- `LogMurim` records versions, seeds, counts, timings, file names, and field names. Never paths, user names, machine names, or device identifiers.
- Nothing read from a data file is used as a path, a command, or an asset reference.
- The kept-valley file is parsed only by `Murim::FKeptValley` in `MurimCore`: size-capped, checksummed, every count and reference bounded, rejected whole on any fault. Its path is a compile-time name under the project saved directory. A change to its contents raises its `FormatVersion`.
- The Landscape is never changed at run time. Rules read the baked valley grid, not the live land.
- Building art obeys the height limit in its contract: height plus allowed ground variation stays under 22 m, which is what keeps the camera above rooftops.
- A third-party art file is committed only if its licence permits redistribution at the repository's current visibility.
- The owner runs no playtests (`DEC-063`). Release checks, art acceptance, pacing, and performance are verified by the `playtest` suite: asserts, measurements against stated thresholds, and captures compared with approved baselines or reviewed by the Designer. Automation hooks live with the developer controls inside `#if !UE_BUILD_SHIPPING`, so the `Test` configuration has them and Shipping does not.

## Verification

`bash tools/verify-all.sh --suite <name> [--filter <expr>]` runs one suite and writes SHA-stamped evidence under `Saved/Verify/`. Without `--suite` it runs every suite (while bootstrap tickets run before tests or `ArtSource/<version>/` exist, `core`/`engine` with 0 registered tests and `art` with an absent `ArtSource/<version>/` directory exit 0 as recorded skips; `ARCH-008` / `T-BLD-03` requires all four suites to execute non-skipped and `PASS`). The script takes the editor and engine locations from the `UE_EDITOR_CMD` and `UE_ROOT` environment variables and contains no machine-specific path.

| Suite | Runs | Needs |
|---|---|---|
| `core` | Automation tests `Murim.Core`, headless (`-nullrhi`) | Editor build |
| `engine` | Automation tests `Murim.Game`, off-screen rendering | Editor build, GPU |
| `art` | `python quality-gates/run_gates.py art-quality --spec docs/specs/<version>-technical.md --require-imported` | Python 3 |
| `build` | Packages Win64 Shipping and inspects the package | Engine build tools |
| `playtest` | Packages Win64 `Test`, runs `Murim.Playtest.*` through Gauntlet (`RunUAT RunUnreal`) with scripted input; writes asserts, metrics CSVs, and captures under `Saved/Verify/<sha>-playtest/`; compares captures with `tests/playtest/baselines/` | Engine build tools, GPU; reference hardware for `Measure` playtests |

`tools/verify-all.sh` gains the `playtest` suite with ARCH-009 of the v0.2.0 technical spec, which also redefines v0.1.0's playtests as automated ones; from then a full run is five suites. The game target compiles Automation tests into the `Test` configuration only (`bForceCompileDevelopmentAutomationTests`). v0.1.0 was specified before `DEC-063` and still lists owner playtests until its technical spec is revised.

Path-to-suite map:

| Changed path | Suites |
|---|---|
| `Source/MurimCore/**` | `core` |
| `Source/MurimGame/**` | `engine`, `playtest` |
| `Content/Data/**` | `core`, `engine` |
| `Content/**` other than `Content/Data/**` | `engine`, `playtest` |
| `ArtSource/**` | `art`, `playtest` |
| `tests/playtest/baselines/**` | `playtest` |
| `*.uproject`, `Source/*.Target.cs`, `**/*.Build.cs`, `Config/**`, `tools/**`, `Build/**` | all (full run) |
| `docs/**`, `agents/**`, `quality-gates/**`, `tests/playtest/*.md` | none |
