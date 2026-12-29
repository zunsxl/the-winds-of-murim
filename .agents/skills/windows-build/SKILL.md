---
name: windows-build
description: >-
  Builds, verifies, and atomically deploys a Win64 Unreal Engine package of
  The Winds of Murim to the current Windows device's Desktop. Activate for
  `$windows-build`, `/windows-build`, or requests to build a Windows package
  of The Winds of Murim and place it on the current device's Desktop.
---

# Windows Desktop Build (`$windows-build`)

Build, verify, and atomically deploy a playable Win64 package of **The Winds of Murim** to the Desktop of **whichever Windows device invokes this skill**. Runs locally through `.agents/skills/windows-build/scripts/windows_build.py` without hardcoded machine paths, tracked repository edits, or GitHub Releases.

Complete `docs/decisions.md#repository-review` in the active checkout before running a build, checking the current revision, working changes, and version parity.

## Supported Invocation Patterns

| Invocation | Behavior |
| --- | --- |
| `$windows-build` or `/windows-build` | Run `plan` then `build` (`Shipping`) on this device and deploy to `<desktop>/TheWindsOfMurim-v<VERSION>-win64`. |
| `$windows-build plan` | Read-only preflight (`plan`): report detected host, Desktop path, UE install, mirror/DDC/stage dirs, version parity, commit SHA, game-path dirty status, incremental reuse plan, and missing prerequisites. |
| `$windows-build dev` | Run `plan` then `build --config Development` and deploy to `<desktop>/TheWindsOfMurim-v<VERSION>-win64-dev`. |
| `$windows-build verify` | Run `verify` against an existing packaged Desktop build folder without rebuilding (add `--target <path>` or `--config Development` as needed). |
| `$windows-build [flags]` | Pass supported `plan` / `build` modifiers (e.g., `--config Development`, `--clean-cook`, `--force-build`, `--no-mirror`, `--zip`, `--desktop <path>`, `--folder-name <name>`). |

## Execution Runbook (Any Windows Device)

Run all commands from the repository root in Windows PowerShell 5.1 and check `$LASTEXITCODE` after each step.

### 1. Preflight (`plan`) on the current device

```powershell
python -B .agents/skills/windows-build/scripts/windows_build.py plan
if ($LASTEXITCODE -ne 0) { throw 'Windows build preflight failed' }
```

Pass through any user-requested `plan` flags (for example `--config Development`, `--desktop <path>`, `--folder-name <name>`, `--no-mirror`, `--force-build`, `--clean-cook`, `--ue-root <path>`, `--uat <path>`, or `--format text`).

Confirm from the JSON output:

- `hostname` and `isWindowsHost` (`true` on this device)
- `desktopDir` (resolved dynamically, including OneDrive redirection), `folderName`, `targetDir`, and `launcherExe`
- `engineAssociation`, `ueRoot`, `uatPath`, `unrealPakPath`, and `ueSource`
- `mirrorDir`, `ddcDir`, `stageDir`, and `lockPath`
- `version`, `defaultGameIniVersion` (`versionParityOk`), `commitSha`, and `gamePathsDirty` / `dirtyGamePaths`
- `incrementalPlan` (`skipBuild`, `noCompileEditor`, `skipCook`, `fastNonUfsRefresh`, `fastBinaryStageRefresh`, `hasWarmMirror`, `hasWarmReceipt`)
- `ready` and `missingPrerequisites`

If the user asked for `plan` only, present the preflight summary and stop. If `ready` is `false`, report `missingPrerequisites` clearly and stop until resolved or explicitly overridden (such as `--ue-root` or `--uat`).

### 2. Build, verify, and deploy (`build`) directly on this device

```powershell
python -B .agents/skills/windows-build/scripts/windows_build.py build
if ($LASTEXITCODE -ne 0) { throw 'Windows build failed' }
```

Append any requested modifiers (`--config Development`, `--clean-cook`, `--force-build`, `--no-mirror`, `--zip`, `--desktop <path>`, `--folder-name <name>`, `--ue-root <path>`, `--uat <path>`, `--mirror-dir <path>`, `--ddc-dir <path>`, `--stage-dir <path>`, `--skip-lfs-pull`, `--skip-verify`, `--log-file <path>`, `--format text`).

- **Long-running builds:** Let UAT builds finish asynchronously via background execution and reactive completion notification. Never use shell `sleep` or manual polling loops. UAT output streams to the persistent log file (`logPath`, default `<stageDir.parent>/logs/windows-build-<UTC-timestamp>.log`).
- **What `build` performs automatically:**
  1. Validates Windows host (`os.name == "nt"`), `VERSION` == `Config/DefaultGame.ini` `ProjectVersion`, and `--folder-name` safety.
  2. Acquires the shared build lock (`releasePipeline.release.buildLockFile`, default `~/.t3/murim-win64-release-build.lock`).
  3. Scans game paths (`Content/**,Build/**,Source/**,Config/**`) via fast `os.scandir` header checks and pulls unmaterialized Git LFS pointers only when found (unless `--skip-lfs-pull`).
  4. Syncs the checkout to the local NTFS warm mirror using content-aware manifest sync that preserves warm mirror mtimes across worktrees (unless `--no-mirror`), while pre-starting ZenServer and verifying cached stage artifacts concurrently.
  5. Plans incremental reuse with fail-closed C++ cook-skip and NonUFS dirty scoping, executing the fastest safe mode (`fast_nonufs_stage_refresh`, `direct_ubt_fast_stage_refresh`, `direct_cook_and_stage`, `pipelined_build_cook_stage`, or `RunUAT.bat BuildCookRun`).
  6. Stages T-TOOL-06 third-party notices (`NOTICES.txt` and `ThirdPartyNotices/`) and runs parallel post-stage verification (binaries/paks, zero `.pdb` in `Shipping`, notice tokens, `Content/Data/Crossings/*.json` SHA-256 parity, and `UnrealPak -ListContainer`) overlapped with cache hashing and speculative Desktop staging (unless `--skip-verify`).
  7. Persists clean game-path cache receipts (preserving verified binary/stage metadata across dirty runs), reuses unchanged Desktop files via same-volume NTFS hardlinks into a hidden sibling staging folder, checks file count / bytes / zero Shipping `.pdb` files, and atomically swaps it into `<desktop>/<folder-name>` (rolling back and preserving any existing Desktop build if a running process locks the folder).
  8. If `--zip` is set, also writes `<desktop>/<folder-name>.zip` and `<desktop>/<folder-name>.zip.sha256`.

### 3. Report the verified Desktop build

Summarize the returned JSON clearly for the user:

- **Device & output:** `hostname`, `targetDir`, `launcherExe`, and `gameBinary`
- **Build identity:** `version`, `commitSha`, `clientConfig`, `buildMode` (and `incrementalPlan`), and `gamePathsDirty` / `dirtyGamePaths`
- **Timings & log:** `syncDurationSec`, `buildDurationSec`, `deployDurationSec`, and `logPath`
- **Verification:** `verification.passed` (or `skipped`), `fileCount`, `totalBytes`, `pdbCount`, `noticesPassed`, `crossingsJsonCount`, and `containerCheck` status
- **Optional archive:** `zipPath`, `zipSha256Path`, and `zipSha256` when `--zip` was used

### Standalone verification (`verify`)

To re-verify an existing packaged Windows build folder without rebuilding:

```powershell
python -B .agents/skills/windows-build/scripts/windows_build.py verify
if ($LASTEXITCODE -ne 0) { throw 'Windows build verification failed' }
```

Defaults to `<desktop>/<default-folder-name>` for `--config` (`Shipping`). Pass `--target <path>`, `--config Development`, `--ue-root <path>`, `--uat <path>`, `--repo <path>`, or `--format text` as needed. Exits `0` when `passed` is `true`, otherwise `1`.

## CLI Subcommands & Flags Reference

All flags match `python -B .agents/skills/windows-build/scripts/windows_build.py <subcommand> --help`:

| Flag | Subcommands | Default / Behavior |
| --- | --- | --- |
| `--repo <path>` | `plan`, `build`, `verify` | Repository checkout path (default: `.`). |
| `--config {Shipping,Development}` | `plan`, `build`, `verify` | Client build configuration (default: `Shipping`). Default folder name is `TheWindsOfMurim-v<VERSION>-win64` (`Shipping`) or `TheWindsOfMurim-v<VERSION>-win64-dev` (`Development`). |
| `--desktop <path>` | `plan`, `build` | Explicit Desktop output directory override (overrides `TWOM_DESKTOP_DIR` and Win32 Known Folder / Registry detection). |
| `--folder-name <name>` | `plan`, `build` | Override target folder name on Desktop. Rejects empty values, `..`, path separators, illegal Windows characters, trailing dots/spaces, and Windows reserved device names (`CON`, `NUL`, etc.). |
| `--ue-root <path>` | `plan`, `build`, `verify` | Explicit Unreal Engine installation root directory. |
| `--uat <path>` | `plan`, `build`, `verify` | Explicit path to `RunUAT.bat`. |
| `--mirror-dir <path>` | `plan`, `build` | Override local NTFS warm mirror directory. |
| `--ddc-dir <path>` | `plan`, `build` | Override shared Unreal Local Derived Data Cache directory. |
| `--stage-dir <path>` | `plan`, `build` | Override UAT staging directory. |
| `--no-mirror` | `plan`, `build` | Build directly from the repo checkout without syncing a warm mirror. |
| `--force-build` | `plan`, `build` | Ignore cached C++ binary digests and force UAT `-build`. |
| `--clean-cook` | `plan`, `build` | Disable `-skipcook` / `-iterate` and run a full clean cook. |
| `--zip` | `build` | Also create `<desktop>/<folder-name>.zip` and `<desktop>/<folder-name>.zip.sha256` after verified deployment. |
| `--skip-lfs-pull` | `build` | Skip the Git LFS pointer check/pull preflight. |
| `--skip-verify` | `build` | Skip post-stage verification before deploying to Desktop. |
| `--log-file <path>` | `build` | Override the persistent UAT build log file path. |
| `--target <path>` | `verify` | Path to the packaged Windows build folder to verify (default: current device Desktop build). |
| `--format {json,text}` | `plan`, `build`, `verify` | Output format (default: `json`). |

## Dynamic Device-Local Path Resolution

No user- or machine-specific paths are hardcoded; every path resolves dynamically for the active Windows device (see [docs/windows-build.md](../../../docs/windows-build.md) for environment variable details):

- **Desktop:** `--desktop` -> `TWOM_DESKTOP_DIR` -> Win32 `SHGetKnownFolderPath(FOLDERID_Desktop)` (handles OneDrive-redirected Desktops) -> Registry `HKCU\...\User Shell Folders\Desktop` -> `~/Desktop`.
- **Unreal Engine (`EngineAssociation` from `TheWindsOfMurim.uproject`):** `--uat` / `--ue-root` -> `UE_UAT` / `UE_ROOT` env -> `.env.local` chain (current repo -> main git worktree -> sorted sibling worktrees) -> `%ProgramData%\Epic\UnrealEngineLauncher\LauncherInstalled.dat` -> Windows Registry -> local fixed-drive standard probes.
- **Mirror / DDC / Stage:**
  - *Mirror:* `--no-mirror` disables; else `--mirror-dir` -> `TWOM_WIN_MIRROR_DIR` (env / `.env.local` chain) -> warm `~/.t3/murim-win64-build/mirror` (has `Saved/Crossings/release_build_receipt.json` or `TheWindsOfMurim.uproject`) -> warm `<drive>:\twom-build\mirror` on local fixed drives (preferring a build receipt, then `.uproject` / `Intermediate/` / `Saved/Cooked/`) -> fallback `~/.t3/murim-win64-build/mirror`.
  - *DDC:* `--ddc-dir` -> `UE-LocalDataCachePath` env -> `TWOM_UE_DDC_DIR` (env / `.env.local` chain) -> warm sibling `<mirrorDir.parent>/DDC` (has `Zen/`, `Buckets/`, or `UbaCache/`) -> warm `orchestrator.json` `verificationPipeline.cache.ddcDir` -> warm `<drive>:\twom-build\DDC` on local fixed drives -> fallback `orchestrator.json` `ddcDir` or `~/.t3/murim-ue-ddc`.
  - *Stage:* `--stage-dir` -> `<mirrorDir.parent>/stage-v<VERSION>-<config>` (or under `~/.t3/murim-win64-build/` with `--no-mirror`).

## Guardrails

- **Run on the current device:** Always build and deploy on the Windows device where the skill was invoked. Never hardcode another machine's paths or reroute to another linked device unless the owner explicitly asks. On non-Windows hosts, report the requirement and stop.
- **Keep the repo clean:** Never modify tracked repository files (`VERSION`, `Config/DefaultGame.ini`, etc.), never commit `.env.local`, and never write temporary build logs or caches inside the repository checkout.
- **Local Desktop only — no GitHub Releases:** Never create tags, bump versions, or publish a GitHub Release from this skill. Use `release-pipeline` (`release_pipeline_release.py`) when the owner asks for a GitHub Release (see [DEC-172](../../../docs/decisions.md#pull-request-validation)).
- **No automated playtests:** Do not run automated packaged playtests (retired under [DEC-171](../../../docs/decisions.md#automated-playtests-retired)).
- **Skill mirror parity:** Keep `.claude/skills/windows-build/SKILL.md` byte-for-byte identical to `.agents/skills/windows-build/SKILL.md` (UTF-8 without BOM, LF line endings).
