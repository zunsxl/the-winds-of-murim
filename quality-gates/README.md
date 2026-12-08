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
| `ArtSource/` / `Staging/` | Source art (PNG, FBX, TTF/OTF) and `ART_README.md` credits under `ArtSource/`, deterministic pre-import outputs (`.fbx`, `_ORM`, 16-bit `_H16`) under `Staging/`, imported into `Content/` as `.uasset` |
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
| `product-spec` | `python quality-gates/run_gates.py product-spec --spec docs/specs/vX.Y.Z.md` | Required structure/Status/Goal, no unresolved placeholders, unique IDs, no untestable vague quantifiers, no product-section code/implementation leakage (supports split `vX.Y.Z.md` and legacy unified specs), valid local links/anchors, art inventory cross-references, decision-log presence, and release/art acceptance verifiable by automated playtests (`PROC-002`) |
| `art-inventory` | `python quality-gates/run_gates.py art-inventory --spec docs/specs/vX.Y.Z.md` | Inventory table presence, unique `ART-NNN` IDs, exact numeric counts (no `etc.`/`as needed`), valid `New`/`Reuse`/`Modify` (plus `Greybox Proxy` in Tier 1 Greybox specs) dispositions + existing asset paths, resolved directions (non-blocking advisory for pre-look-lock `Designer, within docs/art-direction.md`), valid `F-XX` linkage + acceptance criteria, no-art justifications, and no reference/watermarked shipping sources |
| `art-quality` | `python quality-gates/run_gates.py art-quality --spec docs/specs/vX.Y.Z-technical-spec.md` | Compares supplied `ArtSource/` / `Staging/` PNG textures (including 16-bit `_H16` heightmaps), seamless tiles and sprites, binary FBX static/skeletal meshes (excluding bundled `UCX_`/`UBX_`/`UCP_`/`USP_` collision hulls from render-mesh counts), and TTF/OTF fonts against the technical spec's Art delivery contracts and Unreal import readiness (`--base`/`--head` diff scoping and `--require-imported` `.uasset` checks) |
| `requirements-architecture` | `python quality-gates/run_gates.py requirements-architecture --spec docs/specs/vX.Y.Z-technical-spec.md` | Required header & sections for `docs/specs/vX.Y.Z-technical-spec.md` (auto-detects sibling `docs/specs/vX.Y.Z.md`; also supports `--product-spec`, legacy `vX.Y.Z-technical.md`, and legacy unified `vX.Y.Z.md`), baseline git commit existence, full product AC-to-section/ticket/check traceability, acyclic `ARCH-NNN` ticket DAG, dependency-ordered execution plan with disjoint parallel ownership, test-plan check ID integrity (`T-*`, `LINT-ART-*`, `PT-*`), `ART-NNN` delivery contract coverage, `ProjectVersion` match, link/placeholder hygiene, and automated playtests only (`PROC-002`) |
| `security-privacy` | `python quality-gates/run_gates.py security-privacy --spec docs/specs/vX.Y.Z-technical-spec.md` or `--base <sha> --head <sha>` | Secret scanning (redacted output), hardcoded local user paths and user/device identifier APIs (`FPlatformProcess::UserName`, `FPlatformMisc::GetDeviceId`, ...), unsafe sinks (`system`/`popen`, shell via `FPlatformProcess`, non-literal console commands, `strcpy`/`sprintf`, object-loading proxy archives), Shipping target debug re-enables (`bUseLoggingInShipping`, `ALLOW_CONSOLE_IN_SHIPPING`, ...), `Content/Data` JSON size/schema bounds, pinned `EngineAssociation`/plugins/vcpkg/pip versions, and `tools/` script failure propagation (`set -euo pipefail`, `$ErrorActionPreference = 'Stop'`) |
| `code-quality` | `python quality-gates/run_gates.py code-quality --base <sha> --head <sha>` (or `--paths ...`) | `MurimCore` include and `.Build.cs` dependency boundary, editor modules/headers guarded in `MurimGame`, no allocations/object creation/world searches in `Tick` functions, function length/nesting/parameter/complexity thresholds, normalized duplicate-block detection, Core logging leftovers, `bWarningsAsErrors = true`, and optional `clang-format --dry-run --Werror` (`--run-tools`, needs `.clang-format`) |
| `correctness-maintainability` | `python quality-gates/run_gates.py correctness-maintainability --base <sha> --head <sha> --spec docs/specs/vX.Y.Z-technical-spec.md` | Core determinism (no `FMath::Rand`, clocks, threads, pointer hashes, or CPU-dependent trig), named collision channels instead of raw `ECC_GameTraceChannelN`/profile-name literals, validated `LexTryParseString` parsing instead of `Atof`/`atof`, no empty `catch` blocks, `Content/Data/*.json` validation, delegate unbinding in `EndPlay`/`NativeDestruct`, no disabled/`xIt` tests, test-plan check ID traceability, and optional focused tests (`--run-tests`) |

`--run-tests` runs `tools/verify-all.sh --suite <name>` when given `--suite`; otherwise it runs UE Automation tests through
`UnrealEditor-Cmd` when the `UE_EDITOR_CMD` environment variable points to it and a `*.uproject` is at the repo root
(`--filter` sets the Automation test prefix, default `Murim`).

## Examples

```bash
# List gates
python quality-gates/run_gates.py --list

# Validate a product spec and its art inventory together
python quality-gates/run_gates.py product-spec art-inventory --spec docs/specs/v0.1.0.md

# Validate a technical spec and security (auto-detects sibling docs/specs/v0.1.0.md)
python quality-gates/run_gates.py requirements-architecture security-privacy \
  --spec docs/specs/v0.1.0-technical-spec.md

# Validate product + technical specs together in one command
python quality-gates/run_gates.py product-spec art-inventory requirements-architecture security-privacy \
  --spec docs/specs/v0.1.0-technical-spec.md \
  --product-spec docs/specs/v0.1.0.md

# Validate supplied source/staging art against Art delivery contracts (optionally diff-scoped)
python quality-gates/run_gates.py art-quality \
  --spec docs/specs/v0.1.0-technical-spec.md \
  --base origin/v0.1.0-spec --head HEAD \
  --require-imported

# Validate an implementation diff (and emit JSON for CI)
python quality-gates/run_gates.py code-quality correctness-maintainability \
  --base origin/v0.1.0-spec --head HEAD \
  --spec docs/specs/v0.1.0-technical-spec.md \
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
