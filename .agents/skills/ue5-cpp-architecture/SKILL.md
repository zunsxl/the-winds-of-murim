---
name: ue5-cpp-architecture
description: >-
  Guides Unreal Engine 5.8 C++20 implementation, module boundaries (MurimCore,
  MurimGame, MurimEditor), deterministic simulation rules, Content/Data JSON
  tunables, Shipping build gating, and UE Automation / Functional testing for
  The Winds of Murim. Use when authoring C++ code, Build.cs/Target.cs rules,
  collision channels, gameplay data schemas, or T-CORE-*/T-ENG-*/PT-* tests.
  Don't use for Blender bpy scripts (use blender-headless-bpy) or UE5 Python
  asset import scripts (use ue5-python-import).
---

# UE5.8 C++20 Architecture & Testing

Follow `docs/project-profile.md` and `quality-gates/` (`code-quality`, `correctness-maintainability`, `security-privacy`) for every C++ and Unreal build-rules change.

## 1. Module Boundaries (`CQ-1`)

| Module | Path | Allowed Dependencies | Forbidden |
| :--- | :--- | :--- | :--- |
| **`MurimCore`** | `Source/MurimCore/` | `Core` **only** | `CoreUObject`, `Engine`, `UMG`, `Slate`, `AudioMixer`, `UnrealEd`, `MurimGame`, `MurimEditor`, `UCLASS`/`USTRUCT`/`UENUM`/`UPROPERTY`/`UFUNCTION`/`GENERATED_BODY` |
| **`MurimGame`** | `Source/MurimGame/` | `Core`, `CoreUObject`, `Engine`, `MurimCore`, runtime UE5 modules (`PCG`, `WorldPartition`, `EnhancedInput`, `UMG`, `Niagara`) | Unguarded editor headers or editor modules (must be inside `#if WITH_EDITOR` and `if (Target.bBuildEditor)`) |
| **`MurimEditor`** | `Source/MurimEditor/` | Editor-only C++ utilities | Never linked into `Test` or `Shipping` targets |

Required UE5 plugins in `TheWindsOfMurim.uproject` (with pinned `EngineAssociation`, e.g. `"5.8"` — `SP-6`):
- `PythonScriptPlugin`
- `EditorScriptingUtilities`
- `PCG`
- `WorldPartition`
- `AutomationDriver` / `FunctionalTestingEditor`

## 2. Core Determinism Invariants (`RC-1`, `CQ-8`)

Inside `Source/MurimCore/` (non-test files):
- **PRNG:** Pass an explicitly seeded `FRandomStream` (or project deterministic hash RNG). Never call `FMath::Rand*`, `rand`/`srand`, `std::random_device`, `GenerateNewSeed()`, or `std::*_distribution`.
- **Time & Identity:** Use simulation ticks only. Never call `FDateTime::Now`, `std::chrono`, `FPlatformTime::*`, `FGuid::NewGuid`, or pointer-address hashes (`PointerHash`, `UPTRINT`).
- **Concurrency & Math:** No threads/tasks (`AsyncTask`, `ParallelFor`, `UE::Tasks::Launch`, `std::thread`) and no CPU-dependent transcendentals (`FMath::Sin/Cos/Pow/Log*`, `std::sin/cos/pow/log*`).
- **No Debug Output:** Never call `UE_LOG`, `printf`, `std::cout`, or `DrawDebug*` in `MurimCore`; return structured warnings/results for `MurimGame` to log.

## 3. Runtime Safety & Performance (`CQ-2..9`, `RC-2..6`, `SP-2..5`)

- **Tick Paths (`CQ-2`):** Inside `Tick`, `TickComponent`, `NativeTick`, and `TickActor`, perform zero heap allocations (`new`, `NewObject`, `MakeShared`, `SpawnActor`, `FString::Printf`, local heap `TArray`/`TMap` without `TInlineAllocator`) and zero world/component searches (`UGameplayStatics::GetAllActors*`, `TActorIterator`, `FindComponentByClass`). Cache references in `BeginPlay` and reuse pre-allocated members.
- **Collision Channels (`RC-2`):** Define named `constexpr ECollisionChannel` and profile-name constants once in a `*CollisionChannels.h` header. Never scatter raw `ECC_GameTraceChannelN` or string profile literals across gameplay code.
- **Validated Parsing (`RC-3`):** Use `LexTryParseString(OutValue, *Text)` and handle `false` explicitly. Never use `FCString::Atof`/`Atoi`, `std::stof`/`stoi`, `atof`, or `sscanf`.
- **Delegate Teardown (`RC-6`):** Every delegate bound in `BeginPlay` / `NativeConstruct` / `Initialize` must be unbound in `EndPlay` / `NativeDestruct` / `Deinitialize`.
- **Complexity Thresholds (`CQ-3..7`):** Keep functions `<= 60` lines, nesting `<= 4`, parameters `<= 5`, cyclomatic complexity `<= 15`, and avoid duplicated blocks (`>= 10` lines).
- **Warnings as Errors (`CQ-9`):** Set `bWarningsAsErrors = true;` in `Source/MurimCore/MurimCore.Build.cs` and game `*.Target.cs`. Format C++ with `.clang-format`.
- **External Data (`RC-5`, `SP-5`):** Store tunables in `Content/Data/*.json`. Require valid JSON, integer `schemaVersion` and finite numbers in every file. Warn and fall back to safe defaults on missing, malformed or oversized input.
  - Keep ordinary configs `<= 64 KiB` per file. Split larger open-world city/interior datasets into partitions of `<= 64 KiB` each with current tooling.
  - `DEC-095` permits expanded files only for these datasets. Before using one, verify dataset-specific bounds in the loader, `SP-5` and `RC-5`. Test that all three still reject oversized ordinary configs.
- **Security & Privacy (`SP-2..4`):** Never log or collect usernames, machine names, or device IDs (`FPlatformProcess::UserName`, `FPlatformMisc::GetDeviceId`). Never launch shell interpreters via `FPlatformProcess::CreateProc` or pass non-literal strings to `ConsoleCommand`.

## 4. Build Targets & Dev Hooks (`SP-4`, `PROC-002`)

- **`DevelopmentEditor`:** Local iteration and headless Python import commandlets.
- **`Test` (or `Development` when Epic Launcher binary UE omits `Test`):** Packaged Win64 build used exclusively by automated `PT-N` playtests (`Assert`, `Measure`, `Capture`). Enables seed forcing, deterministic camera placement, time/weather overrides, telemetry dumps, and input injection.
- **`Shipping`:** Production build. Wrap all dev/automation hooks, cheats, and verbose debug logs in `#if !UE_BUILD_SHIPPING`. Never set `bUseLoggingInShipping = true`, `bUseChecksInShipping = true`, or `ALLOW_CONSOLE_IN_SHIPPING=1` in game `*.Target.cs`.

## 5. Automated Testing & Playtests (`RC-7..9`)

- Place tests under `Source/*/Private/Tests/` (or `*Test.cpp` / `*Tests.cpp` / `*Spec.cpp`) and reference every spec check ID (`T-CORE-01`, `T-ENG-01`, `PT-01`) directly in the test name or comment.
- **UI Render Checkpoint (`Tier 2`):** Never rely solely on headless widget-tree tests (`T-ENG-*`) for UMG UI tickets. Capture and inspect a rendered UI state sheet (`Saved/Previews/`) verifying single-layered 9-slice state textures (no double-stacked border clipping), corner fretwork/edge clearance at `1280×720`, crisp divider proportions, zero duplicated labels, and all contracted control states + custom cursors.
- **`PT-*` Capture Coverage & Bookmark Calibration:** Verify every `PT-N` script covers 100% of contracted states, landmarks, lighting phases, sky/horizon views, control states, and cursors; recalibrate camera bookmarks once the level exists so captures frame contracted landmarks and horizon instead of staring steeply into valley walls.
- Never disable or weaken tests (`EAutomationTestFlags::Disabled`, `xIt`, `xDescribe`, blanket `AddExpectedError`).
- Run focused checks via:
  ```bash
  bash tools/verify-all.sh --suite core
  bash tools/verify-all.sh --suite engine --filter Murim
  bash tools/verify-all.sh --suite playtest
  ```
- Verify C++ diffs with:
  ```bash
  .venv/bin/python quality-gates/run_gates.py code-quality correctness-maintainability security-privacy \
    --base <base-sha> --head HEAD --spec docs/specs/vX.Y.Z-technical-spec.md
  ```
