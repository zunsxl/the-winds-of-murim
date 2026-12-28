# Windows Build and Packaging Guide

This guide documents the Windows (Win64) Unreal Engine 5.8 build, cook, staging, and release packaging knobs and tradeoffs used across `Source/*.Target.cs`, `Config/*.ini`, `tools/sync_win_mirror.sh`, `tools/shuangjin/engine/package.py`, and `.agents/skills/release-pipeline/scripts/release_pipeline_release.py`.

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
| `TWOM_DISABLE_UBA_CACHE` | unset (`0`) | Set to `1` to disable the local loopback `UbaCacheService.exe` (`127.0.0.1:1347`, stored under `<ddc_dir>/UbaCache`). |
| `TWOM_UBA_CACHE_PORT` | `1347` | Loopback port used by local `UbaCacheService.exe`. |
| `TWOM_WIN_MIRROR_DIR` | `.env.local` | Persistent NTFS warm build mirror path (`Binaries/`, `Intermediate/`, `Saved/`, and `DerivedDataCache/` stay warm on local NTFS). |
| `TWOM_UE_DDC_DIR` | `.env.local` | Shared Unreal Local DerivedDataCache / ZenServer / AssetRegistry / UBA cache root. |

### Debug Symbols and Determinism Tradeoff

By default, Win64 Shipping builds omit PDBs and set `bDeterministic = false` (`Source/TheWindsOfMurim.Target.cs`), so crash minidumps from default Shipping builds cannot be post-mortem symbolicated unless built with `TWOM_SHIPPING_DEBUG_INFO=1`. Likewise, local Win64 Editor builds omit PDBs by default unless `TWOM_EDITOR_DEBUG_INFO=1` is set (or code coverage is enabled). Toggling either variable automatically invalidates the incremental release build receipt.

## CLI Flags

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
