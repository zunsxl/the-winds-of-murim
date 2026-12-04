# Deterministic Quality Gates

Zero-dependency Python 3 quality gates for The Winds of Murim, an Unreal Engine 5 game. Every gate is a pure
deterministic program: the same inputs always produce the exact same checks, findings, decision, and exit code.

## Project layout the gates assume

| Path | Contents |
|---|---|
| `TheWindsOfMurim.uproject` | Project file; `EngineAssociation` pinned to an exact UE5 release |
| `Source/MurimCore/` | Pure C++ game rules and state. `MurimCore.Build.cs` depends only on `Core`: no `CoreUObject`, `Engine`, UI, game, or editor modules, and no `UCLASS`/`UPROPERTY` reflection |
| `Source/MurimGame/` | Runtime game module: actors, components, input, rendering, UMG UI. Calls into `MurimCore` |
| `Source/MurimEditor/` | Editor-only module. Runtime code reaches editor APIs only inside `#if WITH_EDITOR` |
| `Source/*/Private/Tests/` | Automation tests (also any `*Test.cpp`, `*Tests.cpp`, `*Spec.cpp`). Test names or comments cite test-plan IDs such as `T-CORE-01` |
| `Content/Data/*.json` | Tunable JSON configuration, staged as a non-asset directory |
| `ArtSource/` | Source art (PNG, FBX, TTF/OTF) and `ART_README.md` credits; imported into the mirrored `Content/` folder as `.uasset` |
| `Config/DefaultGame.ini` | `ProjectVersion=X.Y.Z` under `[/Script/EngineSettings.GeneralProjectSettings]` |

Unreal-generated folders (`Binaries/`, `Intermediate/`, `Saved/`, `DerivedDataCache/`) are never scanned.

## Exit codes and decisions

| Decision | Exit code | Meaning |
|---|---|---|
| `PASS` | `0` | No unwaived `CRITICAL` or `HIGH` findings and no blocked prerequisites |
| `FAIL` | `1` | At least one unwaived `CRITICAL` or `HIGH` finding |
| `BLOCKED` | `2` | Missing required input file, invalid git revision, or unavailable required tool |

## Available gates

| Gate | Command | What it verifies |
|---|---|---|
| `product-spec` | `python quality-gates/run_gates.py product-spec --spec <path>` | Required structure/Status/Goal, no unresolved placeholders, unique IDs, no untestable vague quantifiers, no code/implementation leakage, valid local links/anchors, art inventory cross-references, decision-log presence, and release/art acceptance that an automated playtest can verify (no tester, owner, or "feels right" judgement; DEC-063) |
| `art-inventory` | `python quality-gates/run_gates.py art-inventory --spec <path>` | Inventory table presence, unique `ART-NNN` IDs, exact numeric counts (no `etc.`/`as needed`), valid `New`/`Reuse`/`Modify` dispositions + existing asset paths, resolved directions, valid `F-XX` linkage + acceptance criteria, no-art justifications, and no reference/watermarked shipping sources |
| `art-quality` | `python quality-gates/run_gates.py art-quality --spec <tech-spec>` | Compares supplied `ArtSource/` PNG textures, seamless tiles and sprites, binary FBX static/skeletal meshes, and TTF/OTF fonts against the spec's Art delivery contracts (dimensions, bit depth, RGB/RGBA, alpha/pixel rules, seamless edges, sprite canvas/pivot/margins, Z-up FBX with topology/UV0/height/radius/triangle budgets, no rig on static meshes, font static & Unicode coverage + license, sourcing hygiene, `ArtSource/ART_README.md` credits) and Unreal import readiness (`T_`/`SM_`/`SK_` prefixes, power-of-two mipmapped textures, max texture size, `_N` normal maps, and with `--require-imported` the imported `.uasset` under `Content/`). Settings stored inside `.uasset` files are not read |
| `requirements-architecture` | `python quality-gates/run_gates.py requirements-architecture --spec <tech-spec> --product-spec <product-spec>` | Required header & sections, baseline git commit existence, full product AC-to-section/ticket/check traceability, acyclic `ARCH-NNN` ticket DAG, dependency-ordered execution plan with disjoint parallel ownership, test-plan check ID integrity, `ART-NNN` delivery contract coverage, `ProjectVersion` match, link/placeholder hygiene, and automated playtests only (no owner/manual playtest section; every `PT-N` has kind `Assert`, `Measure`, or `Capture`; DEC-063) |
| `security-privacy` | `python quality-gates/run_gates.py security-privacy --spec <tech-spec>` or `--base <sha> --head <sha>` | Secret scanning (redacted output), hardcoded local user paths and user/device identifier APIs (`FPlatformProcess::UserName`, `FPlatformMisc::GetDeviceId`, ...), unsafe sinks (`system`/`popen`, shell via `FPlatformProcess`, non-literal console commands, `strcpy`/`sprintf`, object-loading proxy archives), Shipping target debug re-enables (`bUseLoggingInShipping`, `ALLOW_CONSOLE_IN_SHIPPING`, ...), `Content/Data` JSON size/schema bounds, pinned `EngineAssociation`/plugins/vcpkg/pip versions, and `tools/` script failure propagation (`set -euo pipefail`, `$ErrorActionPreference = 'Stop'`) |
| `code-quality` | `python quality-gates/run_gates.py code-quality --base <sha> --head <sha>` (or `--paths ...`) | `MurimCore` include and `.Build.cs` dependency boundary, editor modules/headers guarded in `MurimGame`, no allocations/object creation/world searches in `Tick` functions, function length/nesting/parameter/complexity thresholds, normalized duplicate-block detection, Core logging leftovers, `bWarningsAsErrors = true`, and optional `clang-format --dry-run --Werror` (`--run-tools`, needs `.clang-format`) |
| `correctness-maintainability` | `python quality-gates/run_gates.py correctness-maintainability --base <sha> --head <sha> --spec <tech-spec>` | Core determinism (no `FMath::Rand`, clocks, threads, pointer hashes, or CPU-dependent trig), named collision channels instead of raw `ECC_GameTraceChannelN`/profile-name literals, validated `LexTryParseString` parsing instead of `Atof`/`atof`, no empty `catch` blocks, `Content/Data/*.json` validation, delegate unbinding in `EndPlay`/`NativeDestruct`, no disabled/`xIt` tests, test-plan check ID traceability, and optional focused tests (`--run-tests`) |

`--run-tests` runs `tools/verify-all.sh --suite <name>` when given `--suite`; otherwise it runs UE Automation tests through
`UnrealEditor-Cmd` when the `UE_EDITOR_CMD` environment variable points to it and a `*.uproject` is at the repo root
(`--filter` sets the Automation test prefix, default `Murim`).

## Examples

```bash
# List gates
python quality-gates/run_gates.py --list

# Validate a product spec and its art inventory together
python quality-gates/run_gates.py product-spec art-inventory --spec docs/specs/v0.1.0.md

# Validate a technical spec for architecture traceability and security
python quality-gates/run_gates.py requirements-architecture security-privacy \
  --spec docs/specs/v0.1.0-technical.md \
  --product-spec docs/specs/v0.1.0.md

# Validate supplied source art against Art delivery contracts, including imported .uasset files
python quality-gates/run_gates.py art-quality \
  --spec docs/specs/v0.1.0-technical.md \
  --require-imported

# Validate an implementation diff (and emit JSON for CI)
python quality-gates/run_gates.py code-quality correctness-maintainability \
  --base origin/v0.1.0-spec --head HEAD \
  --spec docs/specs/v0.1.0-technical.md \
  --format json
```

## Explicit waivers

To waive a specific deterministic finding in `docs/decisions.md`, record `WAIVED: <FINDING-ID>` (for example,
`WAIVED: CQ-F-001`) alongside the owner's reason. The gate still lists the finding in its report marked
`(WAIVED)` and does not fail on it.

## Running the gate test suite

```bash
python -m unittest discover -s quality-gates/tests -v
```
