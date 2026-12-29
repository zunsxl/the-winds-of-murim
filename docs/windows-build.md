# Windows Build and Packaging Guide

This guide documents the Windows (Win64) Unreal Engine 5.8 build, cook, staging, Desktop deployment, and release packaging knobs and tradeoffs used across `Source/*.Target.cs`, `Config/*.ini`, `tools/sync_win_mirror.sh`, `tools/shuangjin/engine/package.py`, `.agents/skills/windows-build/scripts/windows_build.py`, and `.agents/skills/release-pipeline/scripts/release_pipeline_release.py`.

## Preserved Quality and Security Invariants

Build-time optimizations do not change player-facing visuals, shader quality, compression quality, or Shipping security:

- **Rendering & shaders**: DX12 SM6 (`PCD3D_SM6`) only; legacy D3D11 SM5 is disabled (`-D3D11TargetedShaderFormats=PCD3D_SM5`). `Build/Windows/FileOpenOrder/GameOpenOrder.log` ordering remains enabled. Runtime PSO precaching replaces replay of the bundled stable PSO cache: `r.ShaderPipelineCache.Enabled=0`, stable shader keys are no longer cooked, and the `.spc` in `Build/Windows/PipelineCaches/` stays as an inactive fallback.
- **Compression**: Oodle Texture RDO (`bFinalUsesRDO=true`, `FinalRDOLambda=20`, `FinalEffortLevel=Normal`, `CookUsesSpeed=Final`) and Shipping IoStore compression Level 4 (`PackageCompressionLevel_TestShipping=4`) remain unchanged. IoStore containers use Oodle Selkie with 256 KB blocks (`PackageCompressionMethod=Selkie`, `PackageAdditionalCompressionOptions=-compressionblocksize=256KB`) for faster loading; the codec is lossless. `PackageCompressionLevel_DebugDevelopment=1` applies only to Debug/Development builds; `bPackageCompressionEnableDDC=True` caches compressed chunks losslessly.
- **Shipping safety**: `bWarningsAsErrors = true`, `bUseLoggingInShipping = false`, `bUseChecksInShipping = false`, zero `.pdb` files in Shipping release ZIPs, and T-TOOL-06 third-party notices (`Build/Notices/`) remain enforced.

## Environment Variables

| Variable | Default | Effect |
| --- | --- | --- |
| `TWOM_SHIPPING_DEBUG_INFO` | unset (`0`) | Set to `1` to re-enable Win64 Shipping local debug info / PDB generation in `Binaries/Win64/` and restore default linker COMDAT folding (`/OPT:ICF`). UAT `-nodebuginfo` remains active on Shipping release runs so generated `.pdb` files stay local and never enter staged release ZIPs. By default, Win64 Shipping builds set `bDeterministic = false`, `DebugInfo = DebugInfoMode.None`, `bNoLinkerDebugInfo = true`, and `/OPT:NOICF` (keeping `/OPT:REF`). |
| `TWOM_EDITOR_DEBUG_INFO` | unset (`0`) | Set to `1` to generate Editor `/Z7` debug info and PDBs (with incremental linking on MSVC) for interactive debugging and symbolized crash stacks. Always enabled automatically when `bCodeCoverage` is active. Note: UBT caches makefiles across environment-variable-only changes (`TargetMakefile.cs`), so toggling `TWOM_EDITOR_DEBUG_INFO` on an already-warm tree requires removing `Intermediate/Build/.../Makefile.ubt` (or touching `TheWindsOfMurimEditor.Target.cs`) before rebuilding. |
| `TWOM_DISABLE_UBA_CACHE` | unset (`0`) | Set to `1` to disable the local loopback `UbaCacheService.exe` (`127.0.0.1:1347`, or a deterministic per-DDC alternate port in `1348..1399` when another DDC owns `1347`, stored under `<ddc_dir>/UbaCache`). |
| `TWOM_UBA_CACHE_PORT` | `1347` | Preferred loopback port used by local `UbaCacheService.exe`. |
| `TWOM_DISABLE_ZEN_PRESTART` | unset (`0`) | Set to `1` to disable automatic `zenserver.exe` pre-start and `-NoZenAutoLaunch=127.0.0.1:<port>` handoff (falls back to UE's built-in Zen AutoLaunch). |
| `TWOM_DESKTOP_DIR` | unset (Win32 Known Folder) | Explicit Desktop output directory override for `$windows-build` (`windows_build.py`). When unset, Windows resolves `FOLDERID_Desktop` via `SHGetKnownFolderPath` (handling OneDrive redirection), falling back to Registry `User Shell Folders` and `~/Desktop`. |
| `UE_ROOT` / `UE_UAT` | unset (auto-discovered) | Optional Unreal Engine root directory or direct `RunUAT.bat` override (environment variable or `.env.local`). When unset, `windows_build.py` discovers the version matching `EngineAssociation` in `TheWindsOfMurim.uproject` via `.env.local` worktrees, Epic Games Launcher `LauncherInstalled.dat`, Windows Registry, and standard fixed-drive paths. |
| `TWOM_WIN_MIRROR_DIR` | `.env.local` / auto-discovered warm mirror / `~/.t3/murim-win64-build/mirror` | Persistent NTFS warm build mirror path (`Binaries/`, `Intermediate/`, `Saved/`, and `DerivedDataCache/` stay warm on local NTFS). When unset in env and `.env.local`, `windows_build.py` checks warm `~/.t3/murim-win64-build/mirror` and local fixed-drive `<drive>:\twom-build\mirror` before falling back to `~/.t3/murim-win64-build/mirror`. |
| `TWOM_UE_DDC_DIR` | `.env.local` / auto-discovered warm DDC / `~/.t3/murim-ue-ddc` | Shared Unreal Local DerivedDataCache / ZenServer / AssetRegistry / UBA cache root (`UE-LocalDataCachePath` takes precedence when set). When unset in env and `.env.local`, `windows_build.py` prefers warm sibling `<mirrorDir.parent>/DDC`, warm `orchestrator.json` `ddcDir`, or warm `<drive>:\twom-build\DDC` before falling back to `orchestrator.json` `ddcDir` / `~/.t3/murim-ue-ddc`. |

### Debug Symbols and Determinism Tradeoff

By default, Win64 Shipping builds omit PDBs and set `bDeterministic = false` (`Source/TheWindsOfMurim.Target.cs`), so crash minidumps from default Shipping builds cannot be post-mortem symbolicated unless built with `TWOM_SHIPPING_DEBUG_INFO=1`. Likewise, local Win64 Editor builds omit PDBs by default unless `TWOM_EDITOR_DEBUG_INFO=1` is set (or code coverage is enabled). Toggling either variable automatically invalidates the incremental release build receipt.

## Local Desktop Builds (`$windows-build` Skill)

The `$windows-build` (or `/windows-build`) skill (`.agents/skills/windows-build/SKILL.md`, mirrored byte-for-byte at `.claude/skills/windows-build/SKILL.md`) wraps `.agents/skills/windows-build/scripts/windows_build.py` to build, verify, and atomically deploy a playable Win64 package directly to **the active Windows device's Desktop** without mutating tracked repository files or publishing a GitHub Release.

```powershell
# 1. Read-only preflight (resolves host, Desktop, UE 5.8, mirror/DDC/stage, version parity, cache state)
python -B .agents/skills/windows-build/scripts/windows_build.py plan

# 2. Build, verify, and atomically deploy Shipping build to <desktop>/TheWindsOfMurim-v<VERSION>-win64
python -B .agents/skills/windows-build/scripts/windows_build.py build

# 3. Verify an existing packaged Desktop build folder without rebuilding
python -B .agents/skills/windows-build/scripts/windows_build.py verify
```

### Key Behaviors

- **Dynamic per-device resolution (no hardcoded user paths):**
  - *Desktop:* `--desktop` -> `TWOM_DESKTOP_DIR` -> Win32 `SHGetKnownFolderPath(FOLDERID_Desktop)` (handles standard and OneDrive-redirected Desktops) -> Registry `HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders` (`Desktop`) -> `~/Desktop`.
  - *Unreal Engine:* reads `EngineAssociation` from `TheWindsOfMurim.uproject` (default `5.8`), then resolves `--uat` / `--ue-root` -> `UE_UAT` / `UE_ROOT` -> `.env.local` chain (current repo -> main git worktree -> sorted sibling worktrees) -> `%ProgramData%\Epic\UnrealEngineLauncher\LauncherInstalled.dat` -> Windows Registry (`HKLM` and `HKCU\...\Builds`) -> standard local fixed-drive probes.
  - *Mirror, DDC, stage, and lock:*
    - Mirror: `--no-mirror` disables; else `--mirror-dir` -> `TWOM_WIN_MIRROR_DIR` (env / `.env.local` chain) -> warm `~/.t3/murim-win64-build/mirror` (`Saved/Crossings/release_build_receipt.json` or `TheWindsOfMurim.uproject`) -> warm `<drive>:\twom-build\mirror` on local fixed drives (preferring a build receipt, then `.uproject` / `Intermediate/` / `Saved/Cooked/`) -> fallback `~/.t3/murim-win64-build/mirror`.
    - DDC: `--ddc-dir` -> `UE-LocalDataCachePath` env -> `TWOM_UE_DDC_DIR` (env / `.env.local` chain) -> warm sibling `<mirrorDir.parent>/DDC` (`Zen/`, `Buckets/`, or `UbaCache/`) -> warm `orchestrator.json` `verificationPipeline.cache.ddcDir` -> warm `<drive>:\twom-build\DDC` on local fixed drives -> fallback `orchestrator.json` `ddcDir` or `~/.t3/murim-ue-ddc`.
    - Stage & lock: `--stage-dir` -> `<mirrorDir.parent>/stage-v<VERSION>-<config>` (or `~/.t3/murim-win64-build/stage-v<VERSION>-<config>` with `--no-mirror`); lock from `releasePipeline.release.buildLockFile` (default `~/.t3/murim-win64-release-build.lock`).
- **Content-aware warm mirror sync:** Initial cold mirrors populate via `robocopy /MIR /XJ /MT:32` and write `Saved/Crossings/mirror_sync_manifest.json`. Subsequent syncs (including across different git worktrees with fresh checkout timestamps) compare git blob SHAs / dirty file contents against the manifest, skip byte-identical files while **preserving warm mirror mtimes** (preventing unnecessary UBT makefile/TU rebuilds), bump mtimes on changed files even across older-branch checkouts, and remove deleted files without touching `Binaries/`, `Intermediate/`, `Saved/`, or `DerivedDataCache/`.
- **Game-path-scoped incremental reuse, fail-closed C++ cook-skip & pipelined builds:**
  - Dirty-tree checks are scoped strictly to `Content`, `Build`, `Config`, `Source`, and `TheWindsOfMurim.uproject`. Uncommitted edits in docs, skills, quality gates, tests, or NonUFS-only paths (`Content/Data/**`, `Build/Notices/**`) keep `skipBuild`/`skipCook`/`fastNonUfsRefresh` warm without overwriting the clean receipt.
  - `shippingSourceDigest` and `editorSourceDigest` (`editor_cook` scope) exclude `Source/MurimGameTests/**` and `Source/*/Private/Tests/**` (and `shippingSourceDigest` also excludes `Source/MurimEditor/**`), so test-only edits skip Editor compile, Shipping compile, and Cook (`fast_nonufs_stage_refresh`). A fail-closed C++ cook-skip classifier excludes only `Source/MurimGameTests/**`, `Source/*/Private/Tests/**`, `Source/MurimCore/Private/*.cpp`, and pure runtime `Source/MurimGame/Private/*.cpp` (failing closed on any header, `.Build.cs`/`.Target.cs`, `Source/MurimEditor/**`, map actor `.cpp`, `UObject`/`AActor` CDO constructor, or reflection/CDO/editor/serialization token).
  - Pure cook-safe Shipping C++ edits (clean or dirty) invoke UE's bundled `dotnet` + `UnrealBuildTool.dll` directly for the client target only while stage-cache verification completes in the background, then refresh the staged package via hardlinks (`direct_ubt_fast_stage_refresh`, falling back to UAT Stage-only without recompiling if the cache fails verification). Full C++ + Cook builds pipeline `CookEditor UBT (TheWindsOfMurimCookEditor, omitting MurimGameTests) -> (Direct Cook || capped Target UBT) -> Direct Parallel Stage` (`pipelined_build_cook_stage`, decoupling Editor and Client compilation), and cook-only builds (`--clean-cook` or content edits with warm binaries) run `Direct Cook -> Direct Parallel Stage` (`direct_cook_and_stage`). Direct Parallel Stage (Shipping-only) overlaps `UnrealPak` (`CreateMultiplePaks`, applying UE `IniKeyDenylist`/`IniSectionDenylist` sanitization) || `UnrealPak` (`CreateIoStoreContainers`, Shipping `-compresslevel=4`) || NonUFS staging (copying mutable game/bootstrapper binaries without hardlink aliasing), failing closed to `RunUAT.bat` Stage-only on Development builds or whenever cached staging templates, build rules, UBT target receipts, bootstrapper, `.upluginmanifest`, cooked loose files, `DefaultGame.ini` packaging/compression settings, Zen oplog metadata, or engine/config digests change.
  - Dirty builds selectively invalidate only affected receipt fields (`invalidate_receipt_fields`) while preserving verified binary and reference-container metadata for subsequent runs, and never persist dirty artifacts as clean receipts. Speculative stage-cache writes stage into a sibling temp directory and swap into `last_staged_windows` only after verification passes.
  - Pre-starts `zenserver.exe` concurrently (`-NoZenAutoLaunch=127.0.0.1:<port>` + `-ini:Engine:[Zen]:AutoLaunch=false`) without terminating unrelated ZenServer instances (isolating mismatched DDCs on verified alternate ports `8559..8599`), isolates `UbaCacheService` per DDC root without attaching to unverified listeners, passes `-UBADisableWaitOnMem` to UBT when `GlobalMemoryStatusEx` reports `>= 16 GiB` free physical RAM (override with `TWOM_KEEP_UBA_MEM_WATCHDOG=1`), sets `UE_SKIP_UBT_SDK_SETUP=1`, passes `-SkipCookingEditorContent` and binary-verified UE 5.8 fast Cook/Pak flags (`-FastExit -LoadOnlyHostAndTargetPlatformModules -notraceserver -traceautostart=0 -notracethreading -buildmachine` on Cook; `-ddc=(ZenLocal) -notraceserver -traceautostart=0 -notracethreading` on `UnrealPak`), and keeps single-process Cook (`CookProcessCount=1`) by default to avoid UE 5.8 MPCook heartbeat stalls.
- **Direct UAT invocation & persistent logs:** `windows_build.py` (and `release_pipeline_release.py`) invokes `RunUAT.bat` directly via argument list rather than `cmd.exe /c`, avoiding quote stripping when both the UE install path and `-ubtargs=...` contain spaces. UAT output streams to `<stageDir.parent>/logs/windows-build-<UTC-timestamp>.log` (or `--log-file`).
- **Fast LFS preflight & parallel post-stage verification (`verify_packaged_build`):** Fast `os.scandir` pointer header scan invokes `git lfs pull` only when unmaterialized pointers exist under game paths and fails closed if `git lfs` is unavailable or pointers remain after pull. Post-stage verification runs tree stats (`os.scandir`), required non-empty launcher/game binaries and IoStore/Pak checks, zero `.pdb` files in `Shipping`, T-TOOL-06 third-party notice tokens, `Content/Data/Crossings/*.json` SHA-256 parity, and `UnrealPak.exe -ListContainer` asset checks in parallel (overlapped with stage cache hashing and speculative Desktop staging).
- **Atomic Desktop swap with cryptographically verified NTFS hardlink reuse:** Reuses unchanged files (such as the 2.55 GB `.ucas` container) from the existing Desktop folder into a hidden sibling temp directory (`<desktop>/.<folder-name>.staging-<hex>`) via same-volume `os.link` only after parallel chunked SHA-256 verification proves byte-for-byte identity against staged outputs (tracked via external deploy manifests under `<stageDir.parent>/deploy-manifests/`), copying only changed files (falling back to `robocopy /MIR /XJ /MT:32` / `shutil.copytree` on cold deploys), verifies file count, total bytes, and zero Shipping `.pdb` files, then swaps any existing target folder to `.old-<hex>` before renaming staging into place and deleting `.old-<hex>`. If verification or rename fails (for example, a running `TheWindsOfMurim` process locks the folder), the script rolls back cleanly and leaves the existing Desktop build intact.
- **Optional NTFS USN Journal tip:** Enabling the NTFS USN Journal once on the build volume (`fsutil usn createJournal <drive>: m=0x40000000` in an elevated shell) allows UE 5.8 `PlatformFileJournal` to accelerate `AssetDataGather` during Cook.
- **Local-only boundary:** Use `$windows-build` for local Desktop builds on the invoking Windows host. Version bumps and GitHub Releases remain owned by `release-pipeline` (`release_pipeline_release.py`).

## CLI Flags

- **Local Desktop builder (`.agents/skills/windows-build/scripts/windows_build.py <plan|build|verify>`):**
  - *Shared (`plan`, `build`, `verify`):*
    - `--repo <path>`: Repository checkout path (default: `.`).
    - `--config {Shipping,Development}`: Client build configuration (default: `Shipping`; default Desktop folder is `TheWindsOfMurim-v<VERSION>-win64` for `Shipping` and `TheWindsOfMurim-v<VERSION>-win64-dev` for `Development`).
    - `--ue-root <path>` / `--uat <path>`: Explicit Unreal Engine root directory or `RunUAT.bat` path.
    - `--format {json,text}`: Output format (default: `json`).
  - *Preflight & build (`plan`, `build`):*
    - `--desktop <path>`: Explicit Desktop output directory override.
    - `--folder-name <name>`: Override Desktop folder name (rejects empty values, `..`, path separators, illegal Windows characters, trailing dots/spaces, and reserved Windows device names).
    - `--mirror-dir <path>` / `--ddc-dir <path>` / `--stage-dir <path>`: Override local mirror, DDC, or staging directories.
    - `--no-mirror`: Build directly from the repository checkout without syncing a warm mirror.
    - `--force-build`: Ignore cached C++ binary digests and force UAT `-build`.
    - `--clean-cook`: Disable `-skipcook` / `-iterate` and run a full clean cook.
  - *Build-only (`build`):*
    - `--zip`: Also write `<desktop>/<folder-name>.zip` and `<desktop>/<folder-name>.zip.sha256` after verified deployment.
    - `--skip-lfs-pull`: Skip Git LFS pointer check/pull preflight on `Content/**,Build/**,Source/**,Config/**`.
    - `--skip-verify`: Skip post-stage verification before deploying to Desktop.
    - `--log-file <path>`: Override the persistent UAT build log file path.
  - *Verify-only (`verify`):*
    - `--target <path>`: Packaged Windows build folder to verify (default: current device Desktop build for `--config`).
- **Release builder (`release_pipeline_release.py build-and-release`)**:
  - `--force-build`: Ignore cached `Source/` and binary digests and always invoke UAT `-build`.
  - `--clean-cook`: Disable `-skipcook`, `-iterate`, and `-ReferenceContainerGlobalFileName` and perform a full clean cook.
- **Development packager (`tools/shuangjin/engine/package.py build`)**:
  - Automatically reuses the compiled Win64 executable (`-skipbuild`) when `Source/`, `.uproject`, binary, engine `Build.version`, and build environment match `Saved/Crossings/compiled.json`.
  - `--skip-build`: Strictly require binary reuse (fail if inputs changed).
  - `--force-build`: Always compile (`-build`), ignoring `compiled.json`.
  - `--clean-cook`: Force a clean cook without `-iterate` or reference containers.
- **Mirror sync (`tools/sync_win_mirror.sh push --profile <full|test|build>`)**:
  - `full`: Syncs everything except generated build artifacts and non-project folders (`docs/`, `output/`, `tests/`, `quality-gates/`, `.agents/`, `.claude/`, `.github/`).
  - `test` (used by `tools/verify-all.sh --use-mirror`): Excludes `ArtSource/` and `tools/` while keeping `Staging/` synced so automation tests (`T-ENG-16`) validate all staged FBX fixtures.
  - `build`: Excludes `ArtSource/`, `Staging/`, and `tools/` for pure compile/cook mirrors that do not run FBX parity tests.
