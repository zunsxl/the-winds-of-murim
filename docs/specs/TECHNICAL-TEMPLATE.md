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
- **Import:** <compression, sRGB on/off, mipmaps or `no mipmaps`, texture group, address mode, max size, Nanite on/off>

## 5. Implementation tickets

| ID | Title | Scope and contract | Depends on | ACs | Checks |
|---|---|---|---|---|---|
| ARCH-001 | <Deliverable title> | §3.1, §4.1 | None | F-01, CE-1, EC-1, RC-1 | T-CORE-01, T-ENG-01 |

**Execution plan.**

| Group | Tickets | Parallel | Notes |
|---|---|---|---|
| 1 | ARCH-001 | — | Owns `Source/MurimCore/...` and `Source/MurimGame/...`. |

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

### 6.4 Owner playtests (`tests/playtest/vX.Y.Z.md`)

| ID | Release check | Pass |
|---|---|---|
| PT-1 | RC-1 | <Observable playtest pass condition> |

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
