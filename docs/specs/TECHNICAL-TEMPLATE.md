# The Winds of Murim vX.Y.Z · Technical spec: <Short Title>

| | |
|---|---|
| Product spec | [vX.Y.Z](vX.Y.Z.md) (Approved; owner decisions in [decisions](../decisions.md)) |
| Implementation baseline | `<7-to-40-char-git-sha>` |
| Dependencies | None |
| Project profile | [docs/project-profile.md](../project-profile.md) |

## 1. Overview

<Short paragraph explaining the architectural approach, compatibility impact, external surfaces, log privacy rules,
and developer controls.>

## 2. Conventions and shared contracts

- **Units and coordinates:** <Unreal units (1 uu = 1 cm), Z-up, X-forward; any game-grid units and their conversion>
- **Determinism rules:** <`MurimCore` uses only explicitly seeded RNG and deterministic math; no clocks, threads, or global `FMath::Rand`>
- **Configuration loading:** <JSON files under `Content/Data/` (staged as a non-asset directory), max `64 KiB`,
  integer `schemaVersion`, fallback to defaults with warning on malformed/oversized/mismatched files>
- **Developer controls:** <Compiled out of Shipping builds (`#if !UE_BUILD_SHIPPING`); no console or cheats in Shipping>

## 3. Feature design

### 3.1 <Feature name> (F-01)

<Exact rules, tunables, module ownership (`MurimCore` rules vs `MurimGame` actors/components/UI), contracts, and boundary handling.>

## 4. Art delivery contracts

### 4.1 ART-001 <Asset name> (integration ARCH-001)

- **Destination path:** `ArtSource/...` (source file)
- **Unreal path:** `/Game/...` (imported asset folder; defaults to the mirrored `Content/` folder)
- **Format & dimensions:** <Exact format, resolution (power of two for mipmapped textures), transparency, mesh
  height/triangle budget, Z-up FBX>
- **Import:** <compression, sRGB on/off, mipmaps or `no mipmaps`, texture group, address mode, max size, Nanite
  on/off; mark any setting delegated to the Technical Artist as `Technical Artist`>
- **Engine side (Technical Artist):** <outcome in measurable terms; budgets (frame-time share, instances, shader
  instructions and samplers, memory); approved look (`docs/art-direction.md`, the item's Direction); check IDs; or
  `Unchanged`>

## 5. Implementation tickets

| ID | Title | Owner | Scope and contract | Owns | Shared edits | Depends on | ACs | Checks |
|---|---|---|---|---|---|---|---|---|
| ARCH-001 | <Deliverable title> | Implementer | §3.1, §4.1 | `Source/MurimCore/<Area>/`, `Source/MurimCore/Private/Tests/<Area>/` | None | None | F-01, CE-1, EC-1, RC-1 | T-CORE-01, T-ENG-01 |
| ARCH-002 | <Engine-side art deliverable> | Technical Artist | §4.1 engine side: <outcome, budgets> | `Content/<Area>/M_<Name>.uasset` | None | ARCH-001 | ART-001 | PT-2, PT-3 |

**Execution plan.**

Each ticket gets its own worktree and branch `vX.Y.Z-impl-ARCH-NNN`, cut from `vX.Y.Z-impl` at its group's base.

| Group | Tickets | Parallel | Base (merged into `vX.Y.Z-impl` first) | Integration order | Exclusive verification |
|---|---|---|---|---|---|
| 1 | ARCH-001 | — | Implementation baseline | ARCH-001 | — |
| 2 | ARCH-002, ARCH-003 | Yes | ARCH-001 | ARCH-002, ARCH-003 | `playtest --filter PT-1` (reference GPU) |

## 6. Test plan

### 6.1 Acceptance-criterion coverage

| Product AC | Spec | Ticket | Checks |
|---|---|---|---|
| F-01, CE-1, EC-1 | §3.1 | ARCH-001 | T-CORE-01, T-ENG-01 |
| RC-1 | §3.1 | ARCH-001 | PT-1 |

### 6.2 Core tests (`core` suite, Automation tests in `Source/MurimCore/Private/Tests/`)

| ID | Setup and actions | Expected |
|---|---|---|
| T-CORE-01 | <Deterministic setup and inputs> | <Exact expected output> |

### 6.3 Engine tests (`engine` suite, Automation/functional tests in `Source/MurimGame/Private/Tests/`)

| ID | Ticket | Setup and actions | Expected |
|---|---|---|---|
| T-ENG-01 | 001 | <Engine test setup> | <Exact expected output> |

### 6.4 Automated playtests (`playtest` suite, `Source/MurimGame/Private/Tests/Playtest/`)

Run by Gauntlet against the packaged Win64 `Test` build with scripted input; no owner involvement. Kind is
**Assert** (game state or UI checked in code), **Measure** (a number against a threshold), or **Capture** (fixed
camera, time, season, and weather screenshots: compared with approved baselines in
`tests/playtest/baselines/` when they exist, otherwise reviewed by the Designer against the art direction and the
product spec's visual requirements). Evidence is written to `Saved/Verify/<sha>-playtest/`; the run's report is
committed as `tests/playtest/vX.Y.Z.md`.

| ID | Release check | Kind | Scenario (setup, scripted input, dev controls) | Pass | Evidence |
|---|---|---|---|---|---|
| PT-1 | RC-1 | Assert | <Launch state and scripted inputs> | <Exact asserted outcome> | Log |
| PT-2 | ART-001 | Capture | <Camera view, time, season, weather> | <Visual requirements reviewed or baseline tolerance> | Screenshots |
| PT-3 | Pacing | Measure | <Run length and conditions> | <Metric and threshold, e.g. average frame time <= 16.7 ms over 60 s> | Metrics CSV |

### 6.5 Verification per ticket

| Ticket | Focused suites while working | Notes |
|---|---|---|
| ARCH-001 | `core`, `engine` | — |

## 7. Version

`Config/DefaultGame.ini` `[/Script/EngineSettings.GeneralProjectSettings]` `ProjectVersion=X.Y.Z`

## 8. Risks and technical decisions

| Topic | Decision and reason |
|---|---|
| Logs and privacy | Game logs record seeds, timings, file names, and field names only; no local paths, user, or machine names. |
