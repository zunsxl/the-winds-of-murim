# The Winds of Murim — Project Profile

Technical facts every agent needs before touching the project. Owned by the Software Architect; updated when an approved technical spec changes a fact here. Where this file and an approved technical spec disagree, the spec for the version being built wins and the mismatch is reported.

**Established by:** [v0.1.0 technical spec](specs/v0.1.0-technical.md); updated by [v0.1.1 technical spec](specs/v0.1.1-technical.md) and the [v0.1.2 technical spec](specs/v0.1.2-technical.md).

## Engine and platform

| Fact | Value |
|---|---|
| Engine | Unreal Engine 5.8; `EngineAssociation` `"5.8"` in `TheWindsOfMurim.uproject` |
| Platform | Windows 64-bit, DirectX 12 (`PCD3D_SM6` only; SM5/DX11 disabled); keyboard and mouse |
| Version | `ProjectVersion` in `Config/DefaultGame.ini` under `[/Script/EngineSettings.GeneralProjectSettings]` |
| Engine plugins | `EnhancedInput`, `Niagara`, `PCG`, `Volumetrics`; `Gauntlet` (non-Shipping only via `"TargetConfigurationDenyList": ["Shipping"]`). No third-party plugins. |
| Packaging | `DirectoriesToAlwaysCook`: `/Game/UI`, `/Game/Input`, `/Game/World`; `DirectoriesToAlwaysStageAsNonUFS`: `Data`; `DirectoriesToNeverCook`: `/Game/Maps/Tests`; Shipping built with `-nodebuginfo` (`IncludeDebugFiles=False`) |
| Large files | Git LFS for `.uasset`, `.umap`, `.png`, `.fbx`, `.ttf`, `.otf`, `.bmp` |

## Layout

| Path | Contents |
|---|---|
| `Source/MurimCore/` | Game rules and state. Pure C++, depends on `Core` only, integer simulation arithmetic, no transcendental functions, seeded `FRandomStream` only. |
| `Source/MurimGame/` | Subsystems, config loading, camera, input, sky, UMG. Subfolders under `Public/` and `Private/`: `World`, `Camera`, `Player`, `Sky`, `UI`, `Shell`, `Playtest` (`#if !UE_BUILD_SHIPPING` Gauntlet controller & test hooks). |
| `Source/MurimCore/Private/Tests/` | Core Automation tests, names `Murim.Core.*` |
| `Source/MurimGame/Private/Tests/<Area>/` | Engine Automation tests, names `Murim.Game.<Area>.*` |
| `Source/MurimGame/Private/Tests/Playtest/` | Automated playtests `PT-N`, names `Murim.Playtest.*`, run by Gauntlet on packaged `Development` (or `Test` on source builds) |
| `Content/Data/*.json` | Tunables, staged loose; integer `schemaVersion`; at most 64 KiB each; whole-file fallback to built-in defaults |
| `Content/Maps/` | `Boot` (default map), `HomeValley`, `Tests/` |
| `Content/World/MPC_World` | The one Material Parameter Collection for time, season, weather, and sight line |
| `ArtSource/vX.Y.Z/` | Source art by version; credits and licences in `ArtSource/ART_README.md` |
| `tests/playtest/` | Per-version automated playtest report (`vX.Y.Z.md`), the Designer's visual review (`vX.Y.Z-visual-review.md`), and approved capture baselines (`baselines/vX.Y.Z/`) |
| `tools/` | `verify-all.sh` and helpers; documented in `tools/README.md` |

`MurimEditor` does not exist yet; create it only when a spec needs editor-only code.

## Standing technical rules

- The engine is never paused and time dilation is never changed. Simulation time is the tick counter in `MurimCore`; ambient motion uses the ambient clock; materials read time from `MPC_World`, never the engine `Time` node.
- Custom collision channels are named only in `Source/MurimGame/Public/MurimCollisionChannels.h`.
- Developer controls are inside `#if !UE_BUILD_SHIPPING`. Shipping targets never enable the console, cheats, logging, or checks.
- `LogMurim` records versions, seeds, counts, timings, file names, and field names. Never paths, user names, machine names, or device identifiers.
- Nothing read from a data file is used as a path, a command, or an asset reference.
- `HomeValleyLandscape` is a native edit-layer landscape (one `Base` layer); UE 5.8 converts landscapes without edit layers on load (v0.1.2 `DEC-098`).
- Terrain and grass appearance is verified on the packaged build, not only in the Editor: rendered colour targets per ground surface and grass coverage at the Home view (v0.1.2 §3.1.3, §3.2).
- A third-party art file is committed only if its licence permits redistribution at the repository's current visibility.
- The owner runs no playtests (`DEC-063`). Release checks, art acceptance, pacing, and performance are verified by the `playtest` suite: asserts, measurements against stated thresholds, and captures compared with approved baselines or reviewed by the Designer. Automation hooks live with the developer controls inside `#if !UE_BUILD_SHIPPING`, so non-Shipping builds (`Development` / `Test`) have them and `Shipping` does not.

## Verification

`bash tools/verify-all.sh --suite <name> [--filter <expr>]` runs one suite and writes SHA-stamped evidence under `Saved/Verify/`. Without `--suite` it runs every suite (`core`, `engine`, `art`, `build`, `playtest`; `T-BLD-03` requires all five suites to execute non-skipped and `PASS`). The script takes the editor and engine locations from the `UE_EDITOR_CMD` and `UE_ROOT` environment variables and contains no machine-specific path.

| Suite | Runs | Needs |
|---|---|---|
| `core` | Automation tests `Murim.Core`, headless (`-nullrhi`) | Editor build |
| `engine` | Automation tests `Murim.Game`, off-screen rendering | Editor build, GPU |
| `art` | `python quality-gates/run_gates.py art-quality --spec docs/specs/<ver>-technical.md --require-imported` for each committed `ArtSource/<ver>/` directory, plus `ArtSource/ART_README.md` completeness (`T-ART-02`) | Python 3 |
| `build` | Packages Win64 Shipping (`-nodebuginfo`), inspects the package (`T-BLD-01`, `T-BLD-02`), and runs the packaged Windows launch smoke check (`T-BLD-04`) | Engine build tools, Windows GPU/display for smoke check |
| `playtest` | Packages Win64 `${MURIM_PLAYTEST_CONFIG:-Development}` (overrideable to `Test` on source builds), runs `Murim.Playtest.*` via Gauntlet (`RunUAT RunUnreal -test=DefaultTest -args="-gauntlet=MurimPlaytestController ..."`) with scripted input and `-NoVSync`; writes asserts, metrics CSVs, and captures under `Saved/Verify/<sha>-playtest/`; compares captures with `tests/playtest/baselines/` | Engine build tools, GPU; reference hardware for `Measure` playtests |

`v0.1.1` activates the `playtest` suite (`PT-1`–`PT-30`) in `tools/verify-all.sh` and `T-BLD-04` per [v0.1.1 technical spec](specs/v0.1.1-technical.md); `v0.1.0` was specified before `DEC-063`.

From `v0.1.2` ([technical spec](specs/v0.1.2-technical.md)):

- **Performance reference:** 2560 × 1440 on an RTX 3060-class GPU, TSR, with render resolution set by the display (about 1551 × 873 at 1440p, pinned in `Config/DefaultEngine.ini`); Pass 3 needs a physical 1440p display. Budgets are in v0.1.2 §3.3.2.
- **Playtest passes:**
  - Pass 1 runs at 1920 × 1080 and holds the asserts and captures, including PT-59 to PT-61, which read ground colour and grass from the final frame.
  - Pass 2 is PT-25's seed isolation.
  - Pass 3 runs at 2560 × 1440 and holds the Measure playtests PT-28 to PT-30 and PT-62.
- **Baselines:** `--require-all` implies `--require-baselines`; `--allow-missing-baselines` permits only the one run before the Designer's review. Approved captures live in `tests/playtest/baselines/v0.1.2/`.
- **Shipping:** `T-BLD-04` also checks the colour of the Shipping build's launch view.
- **Build suite:** `T-BLD-06` fails it on landscape or material fix-up warnings in the cook log.
- **Ground probes:** six fixed ground probe points and a 20 m Turf mask in `Source/MurimGame/Public/World/MurimGroundReference.h`, generated by `tools/gen_ground_reference.py` from ART-001 and shared by `Murim.DumpLandscape` (non-Shipping) and the terrain checks.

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
