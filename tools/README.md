# Tooling — The Winds of Murim

Verification runner and developer helpers for Unreal Engine 5.8.

## Environment Variables

All variables are read from the environment; no machine-specific paths are stored in repository files.

- `UE_ROOT`: Root directory of the Unreal Engine 5.8 installation (used to locate `RunUAT.bat`/`RunUAT.sh` and `UnrealPak.exe`, and as a fallback to locate `UnrealEditor-Cmd`).
- `UE_EDITOR_CMD`: Full path to `UnrealEditor-Cmd` (`UnrealEditor-Cmd.exe` on Windows). Required for the `core` and `engine` suites when `UE_ROOT` is not set.
- `MURIM_PLAYTEST_CONFIG`: Client build configuration for `--suite playtest` (`Development` or `Test`). Defaults to `Development` (installed Epic Launcher UE 5.8 does not ship `Win64 Test` target libraries; set `MURIM_PLAYTEST_CONFIG=Test` on source-built UE 5.8).

## `tools/verify-all.sh`

Runs focused verification suites or the full 5-suite verification sequence and writes SHA-stamped logs and artifacts under `Saved/Verify/`.

```bash
bash tools/verify-all.sh [--suite <core|engine|art|build|playtest>] [--filter <expr>] [--require-all] [--skip-launch-smoke] [--require-baselines]
```

### Options

- `--suite <name>`: Run a single verification suite (`core`, `engine`, `art`, `build`, or `playtest`). If omitted, runs all five suites in order (`T-BLD-03`).
- `--filter <expr>`: Optional Automation test prefix (`core`/`engine`), `ART-ID` list (`art`), or comma-separated playtest IDs/names (`playtest`, e.g. `PT-1,PT-20` or `PT-25`).
- `--require-all`: Fail instead of skipping when tests or `ArtSource/v*` directories are absent; rejects `--skip-launch-smoke`.
- `--skip-launch-smoke`: Skip the `T-BLD-04` packaged Shipping launch smoke check (local headless iteration only; rejected when `--require-all` is set).
- `--require-baselines`: Fail `--suite playtest` if any capture in `Saved/Verify/<sha>-playtest/captures/` lacks an approved baseline PNG in `tests/playtest/baselines/v<version>/`. Without this flag, missing baselines record `NEEDS_VISUAL_REVIEW` in `tests/playtest/v<version>.md` per `DEC-068`.

### Suites

| Suite | What it runs | Notes |
|---|---|---|
| `core` | `UnrealEditor-Cmd` Automation tests matching `Murim.Core` (`T-CORE-01`–`T-CORE-12`) with `-nullrhi`. | Skips with exit 0 if 0 tests are registered and no test files exist, unless `--require-all` is passed. |
| `engine` | `UnrealEditor-Cmd` Automation tests matching `Murim.Game` (`T-ENG-01`–`T-ENG-20`) with `-RenderOffscreen`. | Skips with exit 0 if 0 tests are registered and no test files exist, unless `--require-all` is passed. |
| `art` | `T-ART-01` (`quality-gates/run_gates.py art-quality --spec docs/specs/<ver>-technical.md --require-imported` for every `ArtSource/v*` directory) and `T-ART-02` (`ArtSource/ART_README.md` completeness and font licence sidecar check). | Skips with exit 0 if `ArtSource/v*` does not exist, unless `--require-all` is passed. `--filter` passes `--art-id <expr>`. |
| `build` | Packages Win64 `Shipping` (`-nodebuginfo`) via `RunUAT BuildCookRun`, inspects binaries/IoStore manifests (`T-BLD-01`, `T-BLD-02`), and runs the direct Win64 Shipping launch smoke test (`T-BLD-04`: `HWND` within `25 s`, `5 s` steady run, `WM_CLOSE` clean exit `0`, zero crash folders). | Requires `UE_ROOT`. Pass `--skip-launch-smoke` only for non-Windows/headless local iteration. |
| `playtest` | Packages Win64 `MURIM_PLAYTEST_CONFIG` (`Development` default, `Test` override), runs Pass 1 (`PT-1`–`PT-21`, `PT-23`–`PT-24`, `PT-26`–`PT-30`, finishing with `PT-22` Quit) and Pass 2 (`PT-25` 4-launch seed isolation) via `RunUAT RunUnreal -test=DefaultTest -args="-gauntlet=MurimPlaytestController ..."`, validates §3.3.4 CSV/JSON telemetry, compares PNG captures via stdlib SSIM (`>= 0.96`) and RGB MAE (`<= 6/255`) against `tests/playtest/baselines/v<version>/`, and writes `tests/playtest/v<version>.md`. | Requires `UE_ROOT` and GPU/display (`1920x1080`). Candidate captures are saved under `Saved/Verify/<sha>-playtest/captures/`. |

Running without `--suite` executes `core`, `engine`, `art`, `build`, and `playtest` in sequence. Pass `--require-all` for release integration (`T-BLD-03`) to forbid skips and require `T-BLD-04`.
