# Tooling — The Winds of Murim

Verification runner and developer helpers for Unreal Engine 5.8.

## Environment Variables

Both variables are read from the environment; no machine-specific paths are stored in repository files.

- `UE_ROOT`: Root directory of the Unreal Engine 5.8 installation (used to locate `RunUAT.bat`/`RunUAT.sh` and `UnrealPak.exe`, and as a fallback to locate `UnrealEditor-Cmd`).
- `UE_EDITOR_CMD`: Full path to `UnrealEditor-Cmd` (`UnrealEditor-Cmd.exe` on Windows). Required for the `core` and `engine` suites when `UE_ROOT` is not set.

## `tools/verify-all.sh`

Runs focused verification suites or the full verification sequence and writes SHA-stamped logs under `Saved/Verify/<sha>-<suite>.log`.

```bash
bash tools/verify-all.sh [--suite <core|engine|art|build>] [--filter <expr>] [--require-all]
```

### Suites

| Suite | What it runs | Notes |
|---|---|---|
| `core` | `UnrealEditor-Cmd` Automation tests matching `Murim.Core` (or `--filter`) with `-nullrhi`. | Skips with exit 0 if 0 tests are registered and no test files exist, unless `--require-all` is passed. |
| `engine` | `UnrealEditor-Cmd` Automation tests matching `Murim.Game` (or `--filter`) with `-RenderOffscreen`. | Skips with exit 0 if 0 tests are registered and no test files exist, unless `--require-all` is passed. |
| `art` | `python quality-gates/run_gates.py art-quality --spec docs/specs/<version>-technical.md --require-imported`. | Skips with exit 0 if `ArtSource/<version>/` does not exist, unless `--require-all` is passed. `--filter` passes `--art-id <expr>`. |
| `build` | Packages Win64 `Shipping` via `RunUAT BuildCookRun` and verifies `T-BLD-01` (no developer strings in Shipping binaries) and `T-BLD-02` (`ProjectVersion`, `EngineAssociation`, staged `Content/Data/*.json`, no sound assets, no `/Game/Maps/Tests`, `#F4EDDB` `Splash.bmp`). | Requires `UE_ROOT`. |

Running without `--suite` executes `core`, `engine`, `art`, and `build` in sequence. Pass `--require-all` for release integration (`ARCH-008` / `T-BLD-03`) to forbid bootstrap skips.
