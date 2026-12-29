# The Winds of Murim · P2-2 Technical Specification: Three cultivation paths

**Status:** Draft 1 · in implementation

**Product spec:** [Three cultivation paths](p2-2-cultivation-paths.md)

**Release Tier:** Tier 2: Production

**Implementation baseline:** `16453b1e57df4ea6d868bcd6b5b0985d6a8681f7`

**Authority:** [DEC-177](../decisions.md#cultivation-paths) · [Cultivation and the Dao](../cultivation-baseline.md) · [Standing rules](../decisions.md#standing-rules)

---

## Overview

A pure model in `MurimCore` holds the rules and the state of all three paths. `MurimGame` gives it time, numbers from a file, a place to save and console commands. No map, asset, input, screen or existing model changes.

### 1. Modules

| Part | Where | Does |
|---|---|---|
| Shared types | `MurimCore/Public/MurimCultivationTypes.h` | Paths, stages, ranks, costs, activities, config, saved state and the owner's realm names |
| Model | `MurimCore/MurimCultivationModel` | Every rule in the product spec: training, trials, gates, injuries, reserves, attributes, and the check of a saved state |
| Config ranges | `MurimCore/MurimConfigValidator` | `ValidateCultivationConfig` checks the ranges under [Data](#data) |
| Subsystem | `MurimGame/Cultivation/MurimCultivationSubsystem` | Owns the player's model, counts world time for it, starts a session, saves and loads |
| Save | `MurimGame/Cultivation/MurimCultivationSaveGame` | Plain values and a checksum on disk. It judges nothing beyond the checksum and the number of paths |
| Commands | `MurimGame/Cultivation` | The [development commands](#development-commands) |
| Loader | `MurimGame/Core/MurimConfigFileLoader` | `LoadCultivationConfig` reads the data file the way the other data files are read |
| Session | `AMurimGameMode::StartNewSession` | One added call, after the world clock has been reset |

The model keeps three separate path states. Each call that changes progress names one path and touches no other. Only `IsImmortal` and saving look at all three. The model knows nothing about Daos, techniques or how a trial is staged. The caller records what was demonstrated and reports how a trial ended.

### 2. Time

The subsystem does not tick. It remembers the clock's total ticks at its last count. It counts again whenever a caller reads or changes the model or the activity, and whenever `UMurimTimeWeatherSubsystem` reports a change, which includes Pass Time and every reset of the clock. Each count passes on the ticks since the last one, at 1,800 to an in-world hour, under the activity that applied to them. Time in play and Pass Time both move that total, so both count, and a menu that pauses the clock adds nothing. In play an in-world day is 36 real minutes.

A total lower than the remembered one means that the clock was set back. The count then starts from the new total and credits nothing. Because a reset is reported at once, while the clock stands at zero, later ticks cannot hide it. A new session resets the model to untrained, the activity to a lull and the count to the present.

Recovery is linear in time and stops at the full reserve. Adding up thousands of ticks still leaves a rounding crumb, so the model treats amounts within a billionth of a full reserve as equal when it fills, spends and judges fatigue. That makes the result independent of how often anyone asks.

### 3. Trials

Beginning a trial takes the materials, raises that path's count of trials begun and marks the trial as under way. The count is the trial's number. Ending it needs that number while the trial is under way. A second call, an old number and a wrong one all return false and change nothing.

The count and the mark are part of the saved state, and the materials are already gone from it. A trial that is resumed therefore has the same number, cannot charge again and can end only once.

### 4. Saving

`SaveToSlot` counts the time up to now and writes the state of the three paths. `LoadFromSlot` replaces the present state whole or not at all, continues in a lull and starts the count from the present, so the time between saving and loading does not count. The activity is not saved. Nothing saves or loads by itself.

**Trust boundary.** The local save file and `Cultivation.json` are the only untrusted input. Each save ends in a CRC-32 of everything before it. A file that was cut short or damaged fails that check before the engine reads it, because the engine can crash on a save with a cut header. A missing save, another kind of save and a wrong number of paths are refused too, all before the model sees them. `RestoreState` then refuses everything in rule 21 of the product spec, leaves the present state alone and lowers amounts above the present config as in rule 22. The data file must pass the loader's 64 KiB limit, the schema check and every range. There is no networking. Log lines hold no local paths and no personal data.

## Data

`Content/Data/Cultivation.json` holds every trial number under the camelCase name of its field in `FMurimCultivationConfig`. All keys are required and `schemaVersion` is 1. Every value is a plain number, so `true`, text and numbers in quotes are faults. The version and the two counts are whole numbers, and any fraction is a fault. Any fault falls back whole to the compiled defaults, which equal the shipped file.

| Fields | Allowed, ends included |
|---|---|
| `sessionsPerStage`, `materialsPerStage` | 1 to 1000 |
| `bloodEssenceCapacity`, `essenceCapacity`, `soulEssenceCapacity` | 1 to 10,000 |
| `bloodEssenceGrowthPerRealm`, `soulEssenceGrowthPerRealm` | 1 to 4 |
| `essenceGrowthPerRealm` | 1.01 to 4 |
| `strengthGrowthPerRealm`, `durabilityGrowthPerRealm`, `soulStrengthGrowthPerRealm` | 1.01 to 3 |
| `speedGrowthPerRealm` | 1.001 to 1.15 |
| `bloodEssenceRestHours` | 0.01 to half of `bloodEssenceLullHours` |
| `bloodEssenceLullHours` | 0.02 to half of `essenceHours` |
| `essenceHours` | 0.04 to half of `soulEssenceHours` |
| `soulEssenceHours` | 0.08 to 2400 |
| `rehabilitationHours` | 1 to 720 |
| `injuredBloodEssenceShare` | 0.1 to 0.95 |

Each recovery time is at most half of the next. That keeps the guide's rule that Blood Essence returns first and Soul Essence last.

## Development commands

Outside Shipping builds only. Paths are `body`, `essence` and `soul`, in any letter case. A missing, extra or unreadable argument prints the usage and changes nothing.

| Command | Does |
|---|---|
| `Murim.Cultivation.Show` | Prints rank, next step, gate, reserve and injury of each path |
| `Murim.Cultivation.Train <path> <sessions> <materials>` | Offers training and prints what was used |
| `Murim.Cultivation.Prove <path> <depth>` | Records a demonstration: `glimpse`, `understanding`, `embodiment`, `domain` or `unity` |
| `Murim.Cultivation.Begin <path>` | Begins the trial, or prints what is missing |
| `Murim.Cultivation.Resolve <path> <outcome>` | Ends the trial under way: `success`, `failure` or `overstrain` |
| `Murim.Cultivation.Activity <activity> [path]` | `combat`, `lull`, `rest`, `circulation`, `seclusion` or `rehabilitation`, the last with the treated path |
| `Murim.Cultivation.Save [slot]` and `Murim.Cultivation.Load [slot]` | Use the slot `Cultivation` unless another is named |

## Implementation tickets

| ID | Owner | Scope | Depends on | Acceptance | Checks |
|---|---|---|---|---|---|
| ARCH-001 | Lead | Specs, shared types and interfaces (§1), data file | None | F-02, F-03, F-07, F-08 | T-CORE-40, T-ENG-57 |
| ARCH-002 | Core | Model and config ranges (§1, §3, Data) | ARCH-001 | F-01 to F-10, EC-1 to EC-4, EC-6, AC-001 to AC-008 | T-CORE-32 to T-CORE-40 |
| ARCH-003 | Game | Loader, subsystem, session hook, save and commands (§1, §2, §4, Development commands) | ARCH-001 | F-07, F-10, EC-2, EC-5 to EC-7, AC-008 to AC-010 | T-ENG-57 to T-ENG-60 |
| ARCH-004 | Tests | Core and engine tests in the test plan | ARCH-001 | EC-1 to EC-7, AC-001 to AC-010 | T-CORE-32 to T-CORE-40, T-ENG-57 to T-ENG-60 |
| ARCH-005 | Lead | Integration, documents and verification | ARCH-002, ARCH-003, ARCH-004 | AC-001 to AC-010 | T-CORE-32 to T-CORE-40, T-ENG-57 to T-ENG-60 |

### Execution plan

| Group | Tickets | Parallel | Notes |
|---|---|---|---|
| 1 | ARCH-001 | No | ARCH-001 owns `Source/MurimCore/Public/`, `Source/MurimGame/Public/`, `Content/Data/Cultivation.json`, `docs/specs/` |
| 2 | ARCH-002, ARCH-003, ARCH-004 | Yes | ARCH-002 owns `Source/MurimCore/Private/MurimCultivation*.cpp`, `Source/MurimCore/Private/MurimConfigValidator.cpp`; ARCH-003 owns `Source/MurimGame/Private/Cultivation/`, `Source/MurimGame/Private/Core/`; ARCH-004 owns `Source/MurimCore/Private/Tests/`, `Source/MurimGameTests/` |
| 3 | ARCH-005 | No | ARCH-005 owns `docs/` |

## Test plan

| ID | Proves |
|---|---|
| T-CORE-32 | The ladder of 36 stages, each path climbed alone, immortality on entering realm 9, no step past Peak 9, realm and stage names |
| T-CORE-33 | Training in any order and portions, one step per offer, unused amounts returned, and the cost of one, two and three paths |
| T-CORE-34 | Beginning and ending trials: refusals that cost nothing, materials spent once, success, failure, old and wrong numbers |
| T-CORE-35 | The gates at 4, 7 and 9 on every path, one depth short, exact and deeper, and no gate anywhere else |
| T-CORE-36 | Overstrain: rank, insight and sessions kept, the path barred until treated, the other paths free, the lowered Blood Essence and the retry |
| T-CORE-37 | All 36 Essence capacities, spending all or nothing, and recovery by activity however the time is divided |
| T-CORE-38 | Body attributes and soul strength at every stage, and the fatigue marks in both directions |
| T-CORE-39 | Saved states: an exact round trip at any point, every impossible state refused without a change, and amounts lowered to a changed config |
| T-CORE-40 | Every config range at and beyond both ends, non-finite values, and the fallback to the compiled numbers |
| T-ENG-57 | The shipped data file equals the compiled numbers. A missing, damaged, oversized or out-of-range file falls back whole |
| T-ENG-58 | Time in play and Pass Time count under the present activity, a paused clock and a clock set back add nothing, and a new session starts untrained |
| T-ENG-59 | Saving and loading through a slot, a trial under way included. A missing, damaged or impossible save changes nothing |
| T-ENG-60 | Development commands do what they say, and a bad argument changes nothing |

### Acceptance-criterion coverage

| Product AC | Spec | Ticket | Checks |
|---|---|---|---|
| **F-01** | §1 | ARCH-002, ARCH-004 | T-CORE-32, T-CORE-33, T-CORE-34, T-CORE-36, T-CORE-37 |
| **F-02** | §1 | ARCH-001, ARCH-002, ARCH-004 | T-CORE-32 |
| **F-03** | §1, Data | ARCH-001, ARCH-002, ARCH-004 | T-CORE-33 |
| **F-04** | §3 | ARCH-002, ARCH-004 | T-CORE-34, T-CORE-35 |
| **F-05** | §1 | ARCH-002, ARCH-004 | T-CORE-35 |
| **F-06** | §3 | ARCH-002, ARCH-004 | T-CORE-34, T-CORE-36 |
| **F-07** | §1, §2, Data | ARCH-002, ARCH-003, ARCH-004 | T-CORE-37, T-ENG-58 |
| **F-08** | §1, Data | ARCH-002, ARCH-004 | T-CORE-38 |
| **F-09** | §1 | ARCH-002, ARCH-004 | T-CORE-32 |
| **F-10** | §3, §4 | ARCH-002, ARCH-003, ARCH-004 | T-CORE-39, T-ENG-59 |
| **EC-1** | §3 | ARCH-002, ARCH-004 | T-CORE-34 |
| **EC-2** | §3, §4 | ARCH-002, ARCH-003, ARCH-004 | T-CORE-39, T-ENG-59 |
| **EC-3** | §1 | ARCH-002, ARCH-004 | T-CORE-33 |
| **EC-4** | §1 | ARCH-002, ARCH-004 | T-CORE-36 |
| **EC-5** | §2 | ARCH-003, ARCH-004 | T-ENG-58 |
| **EC-6** | §4, Data | ARCH-002, ARCH-003, ARCH-004 | T-CORE-40, T-ENG-57 |
| **EC-7** | §4 | ARCH-003, ARCH-004 | T-ENG-59 |
| **AC-001** | §1 | ARCH-002, ARCH-004 | T-CORE-32 |
| **AC-002** | §1 | ARCH-002, ARCH-004 | T-CORE-35 |
| **AC-003** | §1 | ARCH-002, ARCH-004 | T-CORE-33 |
| **AC-004** | §3 | ARCH-002, ARCH-004 | T-CORE-34, T-CORE-36 |
| **AC-005** | §1, Data | ARCH-002, ARCH-004 | T-CORE-37 |
| **AC-006** | §1 | ARCH-002, ARCH-004 | T-CORE-38 |
| **AC-007** | §1, §2 | ARCH-002, ARCH-004 | T-CORE-37 |
| **AC-008** | §3, §4 | ARCH-002, ARCH-003, ARCH-004 | T-CORE-39, T-ENG-59 |
| **AC-009** | §2 | ARCH-003, ARCH-004 | T-ENG-58 |
| **AC-010** | Data | ARCH-001, ARCH-003, ARCH-004 | T-ENG-57 |

The development commands have no product criterion. T-ENG-60 covers them under ARCH-003.

## Evidence

Taken on 28 and 29 December 2026 from the editor build, without a renderer. No package was built.

- **Tests written blind.** Two authors wrote T-CORE-32 to T-CORE-40 and T-ENG-57 to T-ENG-60 from the guide, these specs and the public headers, without seeing the implementation. All 70 pass. Their first run found that the data loader took `true` and quoted numbers for amounts, and that a save with a damaged class name was accepted. Both are fixed. The loader fix applies to `Cultivation.json` only, and other data files are read as before.
- **Line coverage.** 626 of the 628 changed production lines (99.68%) run under these 70 tests, measured with OpenCppCoverage on unoptimised modules. The other two print that a command needs a running game.
- **Mutation.** Someone who had written neither the code nor the tests ran 404 faulty variants of the code. The tests caught 371 and 14 cannot be told apart from the original under the rules. The rest showed where assertions were missing. They also exposed that a save cut short at certain lengths crashed the engine. The checksum fixes that, and the missing assertions were added afterwards, except the second one below. The variants were not run again.
- **Whole suite.** Everything else in the `Murim` suite passes except `HeroLegs.SlidesAlongWalls`, which already failed before this work and is in the [technical debt](../tech-debt.md). The Shipping target compiles.

**Known limits.** No test writes to the slot `Cultivation`, because that could cost a developer their save, so none proves that the commands use it when no slot is named. No test can show that the game reads its numbers from the data file and not from the compiled defaults, because both are equal and the subsystem takes no other file. T-ENG-57 proves the loader and the file separately.

## Version

None is assigned. `VERSION` stays at 0.3.0 and `Config/DefaultGame.ini` keeps `ProjectVersion=0.3.0`. Both specs carry the name of the roadmap slot instead of a version for that reason. `Content/Data` is already staged as a whole, so the packaging settings do not change.

## Risks and technical decisions

- **Her movement does not read the Body speed yet.** The v0.3.0 speeds, strides and clips are tied to each other, and the range for `HeroMovement.json` stops a sprint at 670 cm/s. Her 590 cm/s sprint would pass that at Body 4 Early with the trial growth of 1.04 a realm. `GetEffectiveBody` gives the multiples to whoever adopts them, together with clips that fit.
- **Nothing loads by itself.** The title offers a new session and no Continue. Saving and loading are there for callers, and today only the development commands call them.
- **Growth without powers.** `MurimCore` bans `pow` and other functions whose results depend on the processor. Growth over a quarter of a realm is the square root of the square root of the growth per realm, and the rest is multiplication.
- **The demonstrated depth is the seam for the Dao system.** The model stores only the deepest demonstration on each path. Which Dao it was, whether it was relevant and the comparisons that breadth costs are for that later system to decide before it calls `RecordDemonstration`.
- **Save files can be edited.** The checks keep an impossible state out of the game. The checksum finds damage, not intent, so a possible state that nobody earned can be forged. The game is single-player, so nothing depends on it.
- **The numbers are trials.** A saved game stores progress and amounts, never prices or capacities. New numbers therefore apply to old saves without costing a rank.
