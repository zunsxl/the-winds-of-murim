# The Winds of Murim — Project Profile

Technical facts every agent needs before touching the project. Owned by the Software Architect; updated when an approved technical spec changes a fact here. Where this file and an approved technical spec disagree, the spec for the version being built wins and the mismatch is reported.

**Established by:** [v0.1.0 technical spec](specs/v0.1.0-technical.md). The project does not exist in the repository until ARCH-001 of that spec lands; until then this file describes the target, not the current tree.

## Engine and platform

| Fact | Value |
|---|---|
| Engine | Unreal Engine 5.8; `EngineAssociation` `"5.8"` in `TheWindsOfMurim.uproject` |
| Platform | Windows 64-bit, DirectX 12; keyboard and mouse |
| Version | `ProjectVersion` in `Config/DefaultGame.ini` under `[/Script/EngineSettings.GeneralProjectSettings]` |
| Engine plugins | `EnhancedInput`, `Niagara`, `PCG`, `Volumetrics`. No third-party plugins. |
| Large files | Git LFS for `.uasset`, `.umap`, `.png`, `.fbx`, `.ttf`, `.otf`, `.bmp` |

## Layout

| Path | Contents |
|---|---|
| `Source/MurimCore/` | Game rules and state. Pure C++, depends on `Core` only, integer simulation arithmetic, no transcendental functions, seeded `FRandomStream` only. |
| `Source/MurimGame/` | Subsystems, config loading, camera, input, sky, UMG. Subfolders under `Public/` and `Private/`: `World`, `Camera`, `Player`, `Sky`, `UI`, `Shell`. |
| `Source/MurimCore/Private/Tests/` | Core Automation tests, names `Murim.Core.*` |
| `Source/MurimGame/Private/Tests/<Area>/` | Engine Automation tests, names `Murim.Game.<Area>.*` |
| `Content/Data/*.json` | Tunables, staged loose; integer `schemaVersion`; at most 64 KiB each; whole-file fallback to built-in defaults |
| `Content/Maps/` | `Boot` (default map), `HomeValley`, `Tests/` |
| `Content/World/MPC_World` | The one Material Parameter Collection for time, season, weather, and sight line |
| `ArtSource/vX.Y.Z/` | Source art by version; credits and licences in `ArtSource/ART_README.md` |
| `tests/playtest/` | Owner playtest scripts, one per version |
| `tools/` | `verify-all.sh` and helpers; documented in `tools/README.md` |

`MurimEditor` does not exist yet; create it only when a spec needs editor-only code.

## Standing technical rules

- The engine is never paused and time dilation is never changed. Simulation time is the tick counter in `MurimCore`; ambient motion uses the ambient clock; materials read time from `MPC_World`, never the engine `Time` node.
- Custom collision channels are named only in `Source/MurimGame/Public/MurimCollisionChannels.h`.
- Developer controls are inside `#if !UE_BUILD_SHIPPING`. Shipping targets never enable the console, cheats, logging, or checks.
- `LogMurim` records versions, seeds, counts, timings, file names, and field names. Never paths, user names, machine names, or device identifiers.
- Nothing read from a data file is used as a path, a command, or an asset reference.
- A third-party art file is committed only if its licence permits redistribution at the repository's current visibility.

## Verification

`bash tools/verify-all.sh --suite <name> [--filter <expr>]` runs one suite and writes SHA-stamped evidence under `Saved/Verify/`. Without `--suite` it runs every suite (while bootstrap tickets run before tests or `ArtSource/<version>/` exist, `core`/`engine` with 0 registered tests and `art` with an absent `ArtSource/<version>/` directory exit 0 as recorded skips; `ARCH-008` / `T-BLD-03` requires all four suites to execute non-skipped and `PASS`). The script takes the editor and engine locations from the `UE_EDITOR_CMD` and `UE_ROOT` environment variables and contains no machine-specific path.

| Suite | Runs | Needs |
|---|---|---|
| `core` | Automation tests `Murim.Core`, headless (`-nullrhi`) | Editor build |
| `engine` | Automation tests `Murim.Game`, off-screen rendering | Editor build, GPU |
| `art` | `python quality-gates/run_gates.py art-quality --spec docs/specs/<version>-technical.md --require-imported` | Python 3 |
| `build` | Packages Win64 Shipping and inspects the package | Engine build tools |

Path-to-suite map:

| Changed path | Suites |
|---|---|
| `Source/MurimCore/**` | `core` |
| `Source/MurimGame/**` | `engine` |
| `Content/Data/**` | `core`, `engine` |
| `Content/**` other than `Content/Data/**` | `engine` |
| `ArtSource/**` | `art` |
| `*.uproject`, `Source/*.Target.cs`, `**/*.Build.cs`, `Config/**`, `tools/**`, `Build/**` | all (full run) |
| `docs/**`, `agents/**`, `quality-gates/**`, `tests/playtest/**` | none |
