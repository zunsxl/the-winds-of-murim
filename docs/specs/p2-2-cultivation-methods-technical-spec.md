# The Winds of Murim · P2-2 Technical Specification: Cultivation methods and their evolution

**Status:** Draft 1 · in implementation

**Product spec:** [Cultivation methods and their evolution](p2-2-cultivation-methods.md)

**Release Tier:** Tier 2: Production

**Implementation baseline:** `dea5c9fa03f30c2b21ee85358ed2c4fb73ef9bbd`

**Authority:** [DEC-180](../decisions.md#cultivation-methods) · [Methods, training and seclusion](../cultivation/methods-and-training.md) · [Three cultivation paths](p2-2-cultivation-paths-technical-spec.md) · [Standing rules](../decisions.md#standing-rules)

---

## Overview

The model of the [three paths](p2-2-cultivation-paths-technical-spec.md) learns what a method is. It stays the only owner of a cultivator's progress, so a player and an NPC follow the same rules. `MurimGame` adds the new fields to the data file, the save, the subsystem and the console commands. No map, asset, input or screen changes.

### 1. Modules

| Part | Where | Does |
|---|---|---|
| Shared types | `MurimCore/Public/MurimCultivationTypes.h` | Grades, styles, method and catalyst numbers, bands, the preview of a change, public standing, `FMurimCultivationMethodConfig` and the second schema of the saved state |
| Catalog | `MurimCore/MurimCultivationMethods` | The nine methods and eighteen catalysts of the product spec, with names, styles, first grades and traits |
| Model | `MurimCore/MurimCultivationModel` | Ladder, trials, reserves and time as before. `MurimCultivationModelMethods.cpp` holds training, methods and residue |
| State rules | `MurimCore/Private/MurimCultivationStateRules` | Decides whether a saved state could have come from play |
| Config ranges | `MurimCore/MurimConfigValidator` | `ValidateCultivationConfig` checks the ranges under [Data](#data) as well |
| Subsystem | `MurimGame/Cultivation/MurimCultivationSubsystem` | `Train` on the ground where the player stands, and `ReportWitnessedPractice` with its event |
| Save | `MurimGame/Cultivation/MurimCultivationSaveGame` | The new fields as plain values |
| Commands | `MurimGame/Cultivation` | The [development commands](#development-commands) |

Names, kinds and numbers of methods and catalysts are code, like the names of the realms, because saves and tests refer to them. Everything that can be tuned is data.

### 2. Training

Progress towards a stage is a whole number of thousandths of an ordinary session, called effort. A stage needs `sessionsPerStage` × 1000. A session's effort is one product, rounded once to a whole number:

*grade × attunement, not below the floor while attuning* × *Unorthodox rate* × *ground* × *stagnation band*.

A half counts up. Whole numbers keep sums exact, so how sessions are divided into calls never matters. `Practice` does one session on a path state: effort, stage, attunement, stagnation. `Train` runs it on the real state. `GetRemainingSessions`, `GetSessionsTo` and the breakthrough preview run it on a copy and count, so a forecast can never differ from what happens when the sessions follow one another at once. The breakthrough preview takes the ground as well. Time between Unorthodox sessions clears stagnation and can only make the real number smaller.

`Train` stops when a stage has been entered or a threshold's step is trained. At a threshold effort stops at the full stage. Without anything to train it goes on only while the method attunes.

### 3. Grade and traits

A known method stores the catalyst it absorbed at each step. The grade is the first grade of the catalog plus the number absorbed, and the traits follow from the same list. Neither is stored, so they cannot contradict each other.

`GetPrice` turns a listed one-off cost into what is paid. `CanSpend` and `TrySpend` use it. `GetDrainPerHour` applies the same to held arts. Both take one minus the sum of the grade's saving and the savings of the active traits of that nature. Listed prices, capacities and recovery stay as they are.

### 4. Changes and time

A switch or an evolution under way is one target and the hours it still lacks. `AdvanceTime` treats it like the healing of an injury: it splits the stretch at the moment the change is done. The first part runs under the old method and the rest under the new one, and a crumb of a billionth of the whole change counts as none. The result does not depend on how time is divided. The realm that sets the hours of a switch is read when it begins.

Stagnation falls and reflection rises evenly with time and stop at the ends of their scales. They are compared with their bands within a billionth of the scale. Neither band changes a rate of time, so they need no split.

### 5. Public standing

`GetPublicStanding` is a plain question about the practiced method. `UMurimCultivationSubsystem::ReportWitnessedPractice` is for whoever knows that someone saw it. It returns the standing and, if the method is condemned, broadcasts `OnPracticeWitnessed` with the path and the standing. Nothing listens yet. The law and sect systems of v0.7.0 own wanted levels and relations, so no heat is stored here. `EMurimResidentHarm` has no lethal value, which makes lethal harm to a settled resident impossible to express.

### 6. Saving

The saved state has schema 2. Schema 1 existed only on this unmerged branch and only through development commands, so it is refused and not converted. The [checksum and trust boundary](p2-2-cultivation-paths-technical-spec.md#4-saving) are unchanged. `RestoreState` checks rules 33 to 35 of the product spec. Only Unorthodox practice can leave residue today. When pills add stagnation, that check has to be widened. It does not compare absorbed catalysts with the realms of rule 19, because those can be retuned.

## Data

These keys join `Content/Data/Cultivation.json`. All are required and flat. `FMurimCultivationMethodConfig` holds all but the first. `schemaVersion` stays 1, because file and code always ship together.

| Fields | Shipped | Allowed, ends included |
|---|---|---|
| `essenceThinHours` | 16 | `essenceHours` to half of `soulEssenceHours` |
| `sectTrainingRate`, `grandTrainingRate`, `supremeTrainingRate` | 1.15, 1.30, 1.50 | From 1, each at least the one before, to 3 |
| `sectReserveSaving`, `grandReserveSaving`, `supremeReserveSaving` | 0.03, 0.06, 0.10 | From 0, each at least the one before, to 0.25 |
| `traitReserveSaving` | 0.05 | 0 to 0.1 |
| `materialsPerStage` | 6 | 1 to 1000 |
| `selfReliantMaterialRate` | 1.25 | 1 to 3 |
| `selfReliantGroundShare` | 0.25 | 0 to 1 |
| `selfReliantTribulationIntensity`, `unorthodoxTribulationIntensity` | 1.20, 1.25 | 1 to 3 |
| `unorthodoxTrainingRate` | 1.25 | 1 to 3 |
| `unorthodoxStagnationPerSession`, `unorthodoxHeartStrainPerSession` | 3, 0.5 | 0 to 100 |
| `unorthodoxYamenHeat`, `unorthodoxSectHostility` | 10, 10 | 0 to 100 |
| `favorableTrainingRate` | 1.10 | 1 to 3 |
| `thinTrainingRate` | 0.80 | 0.1 to 1 |
| `cloudedTrainingRate` | 0.85 | `stagnantTrainingRate` to 1 |
| `stagnantTrainingRate` | 0.70 | 0.1 to 1 |
| `stagnationClearedPerDay`, `daoHeartSettledPerDay` | 10, 5 | 0.1 to 100 |
| `sectEvolutionRealm`, `grandEvolutionRealm`, `supremeEvolutionRealm` | 2, 4, 7 | From 1, each at least the one before, to 9. Whole |
| `sectEvolutionHours`, `grandEvolutionHours`, `supremeEvolutionHours` | 24, 36, 48 | 1 to 720 |
| `lowRealmSwitchHours`, `middleRealmSwitchHours`, `highRealmSwitchHours` | 24, 48, 72 | 1 to 720 |
| `reattunementSessions` | 4 | 1 to 100. Whole |
| `familiarReattunementSessions` | 1 | 1 to `reattunementSessions`. Whole |
| `reattunementStart` | 0.70 | 0.1 to 1 |
| `reattunementFloor` | 0.85 | 0.1 to 1 |

## Development commands

They follow the [conventions of the others](p2-2-cultivation-paths-technical-spec.md#development-commands). Methods are `riverpole`, `bellowsiron`, `saltscour`, `lantern`, `sealedhearth`, `undertow`, `bell`, `stoneanchor` and `sunkenchasm`. Catalysts are `waterfallstair`, `galepier`, `freezethaw`, `chasmfooting`, `loadpoints`, `rockfall`, `tidalcurrents`, `thermalspring`, `reflections`, `windshear`, `confluence`, `upperstorms`, `duskmarket`, `woodmist`, `abbeyechoes`, `quietvaults`, `cityperception` and `tribulationcalm`, in the order of the enumeration.

| Command | Does |
|---|---|
| `Murim.Cultivation.Methods` | Prints every known method with its grade, style and traits, the catalysts met, and the Dao Heart |
| `Murim.Cultivation.Learn <method>` | Learns a method |
| `Murim.Cultivation.Switch <method>` | Prints the preview and begins the switch, or prints what is missing |
| `Murim.Cultivation.Meet <catalyst>` | Records a catalyst |
| `Murim.Cultivation.Evolve <catalyst>` | Prints the preview and begins the evolution, or prints what is missing |
| `Murim.Cultivation.Abandon <path>` | Abandons the change under way, or prints that there is none |
| `Murim.Cultivation.Witness <path>` | Reports the practice as witnessed and prints the standing |
| `Murim.Cultivation.Activity` | Also takes `method <path>` for method seclusion, and `reflection` |
| `Murim.Cultivation.Surroundings` | Also takes `thin` |
| `Murim.Cultivation.Train <path> <sessions>` | Trains on the present ground |
| `Murim.Cultivation.Show` | Also prints the practiced method, sessions to attune, the change under way and stagnation |

## Implementation tickets

| ID | Owner | Scope | Depends on | Acceptance | Checks |
|---|---|---|---|---|---|
| ARCH-020 | Lead | Specs, shared types, catalog and interfaces (§1) | None | F-20 to F-27 | T-CORE-43 |
| ARCH-021 | Core | Model, state rules and config ranges (§2 to §6, Data) | ARCH-020 | F-20 to F-27, EC-20 to EC-26, AC-020 to AC-029 | T-CORE-40, T-CORE-43 to T-CORE-48 |
| ARCH-022 | Game | Loader, save, subsystem and commands (§1, §5, §6, Data, Development commands) | ARCH-020 | F-26, F-27, EC-25, AC-020, AC-028, AC-029 | T-ENG-57, T-ENG-62 to T-ENG-64 |
| ARCH-023 | Core tests | New core tests, written without sight of the model | ARCH-020 | EC-20 to EC-26, AC-020 to AC-029 | T-CORE-43 to T-CORE-48 |
| ARCH-024 | Tests | The existing core tests under a practiced Common method, and the new config ranges | ARCH-020 | AC-025, AC-029 | T-CORE-32 to T-CORE-42 |
| ARCH-025 | Engine tests | Existing and new engine tests, written without sight of the implementation | ARCH-020 | EC-25, AC-020, AC-028, AC-029 | T-ENG-57 to T-ENG-64 |
| ARCH-026 | Lead | Integration, documents and verification | ARCH-021, ARCH-022, ARCH-023, ARCH-024, ARCH-025 | AC-020 to AC-029 | T-CORE-32 to T-CORE-48, T-ENG-57 to T-ENG-64 |

### Execution plan

| Group | Tickets | Parallel | Notes |
|---|---|---|---|
| 1 | ARCH-020 | No | ARCH-020 owns `Source/MurimCore/Public/`, `Source/MurimGame/Public/`, `docs/specs/` |
| 2 | ARCH-021, ARCH-022, ARCH-023, ARCH-024, ARCH-025 | Yes | ARCH-021 owns `Source/MurimCore/Private/MurimCultivation*.cpp`, `Source/MurimCore/Private/MurimConfigValidator.cpp`; ARCH-022 owns `Source/MurimGame/Private/`, `Content/Data/Cultivation.json`; ARCH-023 owns `Source/MurimCore/Private/Tests/MurimCultivationMethodTests.cpp`, `Source/MurimCore/Private/Tests/MurimCultivationGrowthTests.cpp`; ARCH-024 owns `Source/MurimCore/Private/Tests/MurimCultivationPathTests.cpp`, `Source/MurimCore/Private/Tests/MurimCultivationStateTests.cpp`, `Source/MurimCore/Private/Tests/MurimCultivationReserveTests.cpp`, `Source/MurimCore/Private/Tests/MurimCultivationArtTests.cpp`; ARCH-025 owns `Source/MurimGameTests/` |
| 3 | ARCH-026 | No | ARCH-026 owns `docs/` |

## Test plan

The first four rows stand for tests of the [three paths](p2-2-cultivation-paths-technical-spec.md#test-plan), which run under Common Orthodox methods and keep every expected number.

| ID | Proves |
|---|---|
| T-CORE-32 | The ladder is climbed as before |
| T-CORE-40 | Every config range, the new ones included, and the fallback to the compiled numbers |
| T-CORE-42 | Circulation on ordinary, favorable and thin ground |
| T-ENG-57 | The shipped data file equals the compiled numbers, the new keys included |
| T-CORE-43 | An empty start, the catalog, learning, the first method, and no training without one |
| T-CORE-44 | The worth of a session by grade, style and ground, what is left over, prices and drains, material quotes, and the cost of one, two and three paths |
| T-CORE-45 | Every step by both routes, every refusal, all eight ways to Supreme, and a whole ascent on each path, evolved and unevolved |
| T-CORE-46 | Switches at every realm, attunement, changes across any division of time, trials, abandoning, and nothing lost |
| T-CORE-47 | Stagnation and the Dao Heart up, down and at their marks, and public standing without lethal harm |
| T-CORE-48 | Saved states: an exact round trip at any point, every impossible state refused, and amounts lowered to a changed config |
| T-ENG-62 | The new fields through a slot in the middle of a change and of an attunement |
| T-ENG-63 | A new session without methods, method seclusion and reflection on the running clock, training on the present ground, and the event for witnessed practice |
| T-ENG-64 | The new and extended development commands, and bad arguments that change nothing |

### Acceptance-criterion coverage

| Product AC | Spec | Ticket | Checks |
|---|---|---|---|
| **F-20** | §1, §2 | ARCH-021, ARCH-023 | T-CORE-43 |
| **F-21** | §2, §3 | ARCH-021, ARCH-023 | T-CORE-44, T-CORE-45 |
| **F-22** | §2, §5 | ARCH-021, ARCH-023 | T-CORE-44, T-CORE-47 |
| **F-23** | §3, §4 | ARCH-021, ARCH-023 | T-CORE-45 |
| **F-24** | §4 | ARCH-021, ARCH-023 | T-CORE-46 |
| **F-25** | §4 | ARCH-021, ARCH-023 | T-CORE-47 |
| **F-26** | §5 | ARCH-021, ARCH-022, ARCH-025 | T-CORE-47, T-ENG-63 |
| **F-27** | §6 | ARCH-021, ARCH-022, ARCH-025 | T-CORE-48, T-ENG-62 |
| **EC-20** | §4 | ARCH-021, ARCH-023 | T-CORE-46 |
| **EC-21** | §4 | ARCH-021, ARCH-023 | T-CORE-46 |
| **EC-22** | §2 | ARCH-021, ARCH-023 | T-CORE-46 |
| **EC-23** | §3 | ARCH-021, ARCH-023 | T-CORE-45 |
| **EC-24** | §3, §4 | ARCH-021, ARCH-023 | T-CORE-46 |
| **EC-25** | §6 | ARCH-021, ARCH-022, ARCH-025 | T-CORE-48, T-ENG-62 |
| **EC-26** | §2, §4 | ARCH-021, ARCH-023 | T-CORE-47 |
| **AC-020** | §2 | ARCH-021, ARCH-022, ARCH-025 | T-CORE-43, T-ENG-63 |
| **AC-021** | §2, §3 | ARCH-021, ARCH-023 | T-CORE-45 |
| **AC-022** | §2, §3 | ARCH-021, ARCH-023 | T-CORE-44 |
| **AC-023** | §3 | ARCH-021, ARCH-023 | T-CORE-45 |
| **AC-024** | §4 | ARCH-021, ARCH-023 | T-CORE-46 |
| **AC-025** | §2 | ARCH-021, ARCH-023, ARCH-024 | T-CORE-44 |
| **AC-026** | §2, §5 | ARCH-021, ARCH-023 | T-CORE-44, T-CORE-47 |
| **AC-027** | §4 | ARCH-021, ARCH-023 | T-CORE-47 |
| **AC-028** | §5 | ARCH-021, ARCH-022, ARCH-025 | T-CORE-47, T-ENG-63 |
| **AC-029** | §6 | ARCH-021, ARCH-022, ARCH-024, ARCH-025 | T-CORE-48, T-ENG-62 |

T-ENG-64 covers the development commands, which have no product criterion.

## Evidence

Taken on 29 December 2026 from the editor build, without a renderer. No package was built. Line coverage and a mutation run were not taken for this part.

- **Tests written blind.** Two authors wrote T-CORE-43 to T-CORE-48 and T-ENG-62 to T-ENG-64 from the guide, these specs and the public headers, without opening the implementation. A third moved the tests of the three paths to Common Orthodox methods. Apart from the schema number, only two limits changed: those for the hours of circulation and of Soul Essence, which now depend on thin ground.
- **What they found.** Three faults, all fixed. A save was refused if an Unorthodox method had been left before it was attuned, and also if the cultivator was on the way back to the first method before the second was attuned. A saved trial asked for more sessions after the stages had been made longer.
- **Audit and review.** An auditor compared the specs, the guide and the model before the tests ran, and an independent reviewer judged the finished code. The reviewer ported the model to a simulation and compared saves, forecasts and divided time over more than a million states and pairs. With the shipped numbers it found no fault. With unusual ones it found that a save could shorten a switch begun in an earlier realm. That is fixed and `T_CORE_48_LoweredToTheConfig` holds it. The simulation was not repeated after that fix.
- **Results.** On the final code all 153 cultivation tests pass, and the whole suite passes 423 of 423. The Shipping target compiles.

## Version

None is assigned. `VERSION` stays at 0.3.0 and `Config/DefaultGame.ini` keeps `ProjectVersion=0.3.0`, as for the [three paths](p2-2-cultivation-paths-technical-spec.md#version).

## Risks and technical decisions

- **Built ahead of its slot.** [DEC-179](../decisions.md#cultivation-systems-expansion) holds new cultivation code until Phase 1 has shipped. The owner asked for this part in PR #129 on 29 December 2026, which [DEC-180](../decisions.md#cultivation-methods) records. Nothing in Phase 1 depends on it, and no player sees it.
- **Seams instead of stubs.** The strength of a tribulation, material quotes, stagnation, the Dao Heart and public standing are answered by the model, but trials, alchemy and the law do not exist yet. Those systems read the answers. None of them is imitated here.
- **The ground has three kinds for now.** The four tiers of Ambient Qi will replace `Favorable`. The share that a style lets through is separate from the tiers and stays.
