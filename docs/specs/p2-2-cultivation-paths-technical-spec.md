# The Winds of Murim · P2-2 Technical Specification: Three cultivation paths

**Status:** Draft 1 · in implementation

**Product spec:** [Three cultivation paths](p2-2-cultivation-paths.md)

**Release Tier:** Tier 2: Production

**Implementation baseline:** `16453b1e57df4ea6d868bcd6b5b0985d6a8681f7`

**Authority:** [DEC-177](../decisions.md#cultivation-paths) · [DEC-178](../decisions.md#cultivation-baseline) · [DEC-179](../decisions.md#cultivation-systems-expansion) · [Cultivation and the Dao](../cultivation-baseline.md) · [Standing rules](../decisions.md#standing-rules)

---

## Overview

A pure model in `MurimCore` holds the rules and the state of all three paths. `MurimGame` gives it time, numbers from a file, a place to save, console commands and a readout on the hero HUD.

### 1. Modules

| Part | Where | Does |
|---|---|---|
| Shared types | `MurimCore/Public/MurimCultivationTypes.h` | Paths, stages, ranks, activities, config, saved state and the owner's realm names |
| Model | `MurimCore/MurimCultivationModel` | Every rule in the product spec: training, trials, gates, injuries, reserves, attributes, and the check of a saved state |
| Config ranges | `MurimCore/MurimConfigValidator` | `ValidateCultivationConfig` checks the ranges under [Data](#data) |
| Subsystem | `MurimGame/Cultivation/MurimCultivationSubsystem` | Owns the player's model, counts world time for it, starts a session, saves and loads |
| Save | `MurimGame/Cultivation/MurimCultivationSaveGame` | Plain values and a checksum on disk. It judges nothing beyond the checksum and the number of paths |
| Commands | `MurimGame/Cultivation` | The [development commands](#development-commands) |
| Loader | `MurimGame/Core/MurimConfigFileLoader` | `LoadCultivationConfig` reads the data file the way the other data files are read |
| Session | `AMurimGameMode::StartNewSession` | Resets cultivation state and hero session HP after the world clock resets |
| Hero HUD | `MurimGame/UI/MurimLotusGuard`, `MurimHudBarWidget`, `MurimCompassWidget`, `MurimHeroCharacter` | Session HP (`0–100`, independent of Blood Essence) and Slate Lotus Guard drawing in hero view; preserves exploration badge and compass in inspection view |

The model keeps three separate path states. Each call that changes progress names one path and touches no other. Only `IsImmortal` and saving look at all three. The model knows nothing about cultivation methods, Daos, techniques or how a trial is staged. The caller records what was demonstrated and reports how a trial ended.

### 2. Time

The subsystem does not tick. It remembers the clock's total ticks at its last count. It counts again whenever a caller reads or changes the model or the activity, and whenever `UMurimTimeWeatherSubsystem` reports a change, which includes Pass Time and every reset of the clock. Each count passes on the ticks since the last one, at 1,800 to an in-world hour, under the activity that applied to them. Time in play and Pass Time both move that total, so both count, and a menu that pauses the clock adds nothing. In play an in-world day is 36 real minutes.

A total lower than the remembered one means that the clock was set back. The count then starts from the new total and credits nothing. Because a reset is reported at once, while the clock stands at zero, later ticks cannot hide it. A new session resets the model to untrained, the activity to a lull and the count to the present.

Recovery is linear in time and stops at the full reserve. Adding up thousands of ticks still leaves a rounding crumb, so the model treats amounts within a billionth of a full reserve as equal when it fills, spends and judges fatigue. That makes the result independent of how often anyone asks.

**Held arts.** The model keeps a list of the arts that are held, each with its number, path and drain per in-world hour. `AdvanceTime` treats each path by itself. While an art is held the path only drains. If the reserve empties within the stretch, all arts on the path end there and the hours that remain recover it. Each count works that moment out as a time, to a ten-millionth of an hour, however slow or fast the drain. A tick is over 5,000 times as long. `TrySpend` ends the arts too when it takes the last of the reserve. The list is not part of the saved state. Numbers go on counting through a reset and a load, so an old number never names a new art.

A drain is written per second of play, as the guide does. `UMurimCultivationSubsystem::BeginSustainedArtPerSecond` converts it with the clock's own settings, 0.05 seconds to a tick and 1,800 ticks to an hour, which makes an in-world hour 90 seconds. Pass Time therefore drains a held art as well. A caller asks the model whether its art is still held before it resolves the next action. Reading the model counts the time first, so the answer is never late.

**Prices.** A caller that only wants to know whether a price can be paid asks `CanSpend`. Comparing the price with `GetReserve` can refuse what `TrySpend` accepts, because recovery leaves rounding crumbs.

**Surroundings.** The world tells the subsystem when the surroundings change. They stay as they are through a load, because the place does not change, and a new session begins in ordinary ones.

### 3. Trials

Beginning a trial raises that path's count of trials begun and marks the trial as under way. The count is the trial's number. Ending it needs that number while the trial is under way. A second call, an old number and a wrong one all return false and change nothing.

The count and the mark are part of the saved state. A trial that is resumed therefore has the same number and can end only once.

### 4. Saving

`SaveToSlot` counts the time up to now and writes the state of the three paths. `LoadFromSlot` replaces the present state whole or not at all, continues in a lull and starts the count from the present, so the time between saving and loading does not count. The activity is not saved. Nothing saves or loads by itself.

**Trust boundary.** The local save file and `Cultivation.json` are the only untrusted input. Each save ends in a CRC-32 of everything before it. A file that was cut short or damaged fails that check before the engine reads it, because the engine can crash on a save with a cut header. A missing save, another kind of save and a wrong number of paths are refused too, all before the model sees them. `RestoreState` then refuses everything in rule 21 of the product spec, leaves the present state alone and lowers amounts above the present config as in rule 22. The data file must pass the loader's 64 KiB limit, the schema check and every range. There is no networking. Log lines hold no local paths and no personal data.

### Lotus Guard

`AMurimHeroCharacter` starts each session at 100 HP, including when a new session reuses the pawn. Unreal damage lowers HP to a minimum of zero. HP stays separate from the cultivation save, injuries and Blood Essence. Death and combat responses remain outside this change.

`UMurimHudBarWidget` reads health, reserve amounts and current capacities while the hero is active. A missing capacity omits the track. A zero balance preserves it. Show Body fatigue from Labored onward, otherwise the first available trial in path order. The guard stays visible through travel and stops at any health level. F10 and the existing modal rules still apply. Inspection mode retains the badge and compass.

Slate draws the [original vectors](../../Content/Data/LotusGuard/) staged by the existing `Data` rule in `DefaultGame.ini`. Clip the weave at each fill level so the vector atlas can reuse a single size. To inspect six petals in a development session use `Murim.Hero.Health 75`. The first reserve appears at Early 1.

## Data

`Content/Data/Cultivation.json` holds every trial number under the camelCase name of its field in `FMurimCultivationConfig`. All keys are required and `schemaVersion` is 1. Every value is a plain number, so `true`, text and numbers in quotes are faults. The version and the sessions are whole numbers, and any fraction is a fault. Any fault falls back whole to the compiled defaults, which equal the shipped file.

| Fields | Allowed, ends included |
|---|---|
| `sessionsPerStage` | 1 to 1000 |
| `bloodEssenceCapacity`, `essenceCapacity`, `soulEssenceCapacity` | 1 to 10,000 |
| `bloodEssenceGrowthPerRealm`, `soulEssenceGrowthPerRealm` | 1 to 4 |
| `essenceGrowthPerRealm` | 1.01 to 4 |
| `strengthGrowthPerRealm`, `durabilityGrowthPerRealm`, `soulStrengthGrowthPerRealm` | 1.01 to 3 |
| `speedGrowthPerRealm` | 1.001 to 1.15 |
| `bloodEssenceRestHours` | 0.01 to half of `bloodEssenceLullHours` |
| `bloodEssenceLullHours` | 0.02 to half of `essenceFavorableHours` |
| `essenceFavorableHours` | 0.04 to `essenceHours` |
| `essenceHours` | 0.04 to half of `soulEssenceHours` |
| `soulEssenceHours` | 0.08 to 2400 |
| `rehabilitationHours` | 1 to 720 |
| `injuredBloodEssenceShare` | 0.1 to 0.95 |

Blood Essence takes at most half as long as the fastest circulation, and the slowest circulation at most half as long as Soul Essence. That keeps the guide's rule that Blood Essence returns first and Soul Essence last in any surroundings.

## Development commands

Outside Shipping builds only. Paths are `body`, `essence` and `soul`, in any letter case. A missing, extra or unreadable argument prints the usage and changes nothing.

| Command | Does |
|---|---|
| `Murim.Cultivation.Show` | Prints rank, next step, gate, reserve, drain and injury of each path |
| `Murim.Cultivation.Train <path> <sessions>` | Offers training and prints what was used |
| `Murim.Cultivation.Prove <path> <depth>` | Records a demonstration: `glimpse`, `understanding`, `embodiment`, `domain` or `unity` |
| `Murim.Cultivation.Begin <path>` | Begins the trial, or prints what is missing |
| `Murim.Cultivation.Resolve <path> <outcome>` | Ends the trial under way: `success`, `failure` or `overstrain` |
| `Murim.Cultivation.Activity <activity> [path]` | `combat`, `lull`, `rest`, `circulation`, `seclusion` or `rehabilitation`, the last with the treated path |
| `Murim.Cultivation.Surroundings <surroundings>` | `ordinary` or `favorable` |
| `Murim.Cultivation.Spend <path> <amount>` | Spends once from the reserve, or prints that it cannot |
| `Murim.Cultivation.Sustain <path> <drain per second>` | Begins a held art and prints its number, or prints that it cannot |
| `Murim.Cultivation.Release <number>` | Releases a held art, or prints that none has that number |
| `Murim.Cultivation.Save [slot]` and `Murim.Cultivation.Load [slot]` | Use the slot `Cultivation` unless another is named |
| `Murim.Hero.Health <0..100>` | Sets the active hero's session HP for Lotus Guard HUD inspection |

## Art delivery contracts

Sources must allow commercial use and public redistribution under [ART-RULE-003](../decisions.md#art-sourcing-rules). The [art ledger](../../ArtSource/ART_README.md) records provenance.

| Item | Delivered as | Contract | Ticket |
|---|---|---|---|
| **ART-045** · Lotus Guard HUD vectors | `Content/Data/LotusGuard/{Disc,Petal,Blood,Essence,Soul,Silk,Notice}.svg` | 7 original Slate SVG vectors staged directly by the existing `Content/Data` packaging rule in `Config/DefaultGame.ini`. Drawn by `UMurimHudBarWidget::NativePaint` via fixed-size vector brushes with clipped weave fill so the vector atlas reuses a single size. Verified at 1920 × 1080 and 2560 × 1440 by `T-ENG-65`. | ARCH-008 |

## Implementation tickets

| ID | Owner | Scope | Depends on | Acceptance | Checks |
|---|---|---|---|---|---|
| ARCH-001 | Lead | Specs, shared types and interfaces (§1), data file | None | F-02, F-03, F-07, F-08 | T-CORE-40, T-ENG-57 |
| ARCH-002 | Core | Model and config ranges (§1, §3, Data) | ARCH-001 | F-01 to F-10, EC-1 to EC-4, EC-6, AC-001 to AC-008 | T-CORE-32 to T-CORE-40 |
| ARCH-003 | Game | Loader, subsystem, session hook, save and commands (§1, §2, §4, Development commands) | ARCH-001 | F-07, F-10, EC-2, EC-5 to EC-7, AC-008 to AC-010 | T-ENG-57 to T-ENG-60 |
| ARCH-004 | Tests | Core and engine tests in the test plan | ARCH-001 | EC-1 to EC-7, AC-001 to AC-010 | T-CORE-32 to T-CORE-40, T-ENG-57 to T-ENG-60 |
| ARCH-005 | Lead | Integration, documents and verification | ARCH-002, ARCH-003, ARCH-004 | AC-001 to AC-010 | T-CORE-32 to T-CORE-40, T-ENG-57 to T-ENG-60 |
| ARCH-006 | Lead | Held arts, surroundings, their data key, subsystem calls and commands (§1, §2, Data, Development commands) | ARCH-005 | F-07, F-11, EC-8 to EC-10, AC-011, AC-012 | T-CORE-37, T-CORE-41, T-CORE-42, T-ENG-60, T-ENG-61 |
| ARCH-007 | Tests | Core and engine tests for ARCH-006 | ARCH-005 | EC-8 to EC-10, AC-011, AC-012 | T-CORE-37, T-CORE-40 to T-CORE-42, T-ENG-57, T-ENG-60, T-ENG-61 |
| ARCH-008 | Game | Lotus Guard (`ART-045`), session HP and HUD tests | ARCH-006 | F-12, AC-013 | T-ENG-65 |

ARCH-006 and ARCH-007 were added on 29 December 2026 for goal CUL-02 of the cultivation implementation goals. They complete F-07 with held arts and surroundings and change nothing else.

### Execution plan

| Group | Tickets | Parallel | Notes |
|---|---|---|---|
| 1 | ARCH-001 | No | ARCH-001 owns `Source/MurimCore/Public/`, `Source/MurimGame/Public/`, `Content/Data/Cultivation.json`, `docs/specs/` |
| 2 | ARCH-002, ARCH-003, ARCH-004 | Yes | ARCH-002 owns `Source/MurimCore/Private/MurimCultivation*.cpp`, `Source/MurimCore/Private/MurimConfigValidator.cpp`; ARCH-003 owns `Source/MurimGame/Private/Cultivation/`, `Source/MurimGame/Private/Core/`; ARCH-004 owns `Source/MurimCore/Private/Tests/`, `Source/MurimGameTests/` |
| 3 | ARCH-005 | No | ARCH-005 owns `docs/` |
| 4 | ARCH-006, ARCH-007 | Yes | ARCH-006 owns `Source/MurimCore/Public/`, `Source/MurimCore/Private/MurimCultivation*.cpp`, `Source/MurimCore/Private/MurimConfigValidator.cpp`, `Source/MurimGame/`, `Content/Data/Cultivation.json`, `docs/`; ARCH-007 owns `Source/MurimCore/Private/Tests/`, `Source/MurimGameTests/` |
| 5 | ARCH-008 | No | `Source/MurimGame/`, `Source/MurimGameTests/`, `Content/Data/LotusGuard/`, art inventory and HUD documentation |

## Test plan

| ID | Proves |
|---|---|
| T-CORE-32 | The ladder of 36 stages, each path climbed alone, immortality on entering realm 9, no step past Peak 9, realm and stage names |
| T-CORE-33 | Training in any order and portions, one step per offer, unused amounts returned, and the cost of one, two and three paths |
| T-CORE-34 | Beginning and ending trials: refusals that change nothing, success, failure, old and wrong numbers |
| T-CORE-35 | The gates at 4, 7 and 9 on every path, one depth short, exact and deeper, and no gate anywhere else |
| T-CORE-36 | Overstrain: rank, insight and sessions kept, the path barred until treated, the other paths free, the lowered Blood Essence and the retry |
| T-CORE-37 | All 36 Essence capacities, spending all or nothing, the question whether a price can be paid, and recovery by activity however the time is divided |
| T-CORE-38 | Body attributes and soul strength at every stage, and the fatigue marks in both directions |
| T-CORE-39 | Saved states: an exact round trip at any point, every impossible state refused without a change, and amounts lowered to a changed config |
| T-CORE-40 | Every config range at and beyond both ends, non-finite values, and the fallback to the compiled numbers |
| T-CORE-41 | Held arts: the guide's mantle, several arts at once, release, the end at zero by drain and by spending, no recovery under a held art, every refusal, numbers that never return, and the same result however the time is divided |
| T-CORE-42 | Circulation in ordinary and favorable surroundings, no effect on the other reserves, and the order in which the three are full |
| T-ENG-57 | The shipped data file equals the compiled numbers. A missing, damaged, oversized or out-of-range file falls back whole |
| T-ENG-58 | Time in play and Pass Time count under the present activity, a paused clock and a clock set back add nothing, and a new session starts untrained |
| T-ENG-59 | Saving and loading through a slot, a trial under way included. A missing, damaged or impossible save changes nothing |
| T-ENG-60 | Development commands do what they say, and a bad argument changes nothing |
| T-ENG-61 | A drain per second of play against the running clock and through Pass Time, a change of surroundings part of the way, and held arts and surroundings through a save, a load, a refused load and a new session |
| T-ENG-65 | `MurimGame.UI.LotusGuard.LiveSession` covers damage, path visibility, warnings, F10, mode changes and reset. `MurimGame.UI.LotusGuard.Render` checks colors and the HP rim at 1920×1080 and 2560×1440, then checks visibility during movement, a stop and renewed movement at full HP and the fatigue mark at 1920×1080. Use a graphics device for the render test. |

### Acceptance-criterion coverage

| Product AC | Spec | Ticket | Checks |
|---|---|---|---|
| **F-01** | §1 | ARCH-002, ARCH-004 | T-CORE-32, T-CORE-33, T-CORE-34, T-CORE-36, T-CORE-37 |
| **F-02** | §1 | ARCH-001, ARCH-002, ARCH-004 | T-CORE-32 |
| **F-03** | §1, Data | ARCH-001, ARCH-002, ARCH-004 | T-CORE-33 |
| **F-04** | §3 | ARCH-002, ARCH-004 | T-CORE-34, T-CORE-35 |
| **F-05** | §1 | ARCH-002, ARCH-004 | T-CORE-35 |
| **F-06** | §3 | ARCH-002, ARCH-004 | T-CORE-34, T-CORE-36 |
| **F-07** | §1, §2, Data | ARCH-002, ARCH-003, ARCH-004, ARCH-006, ARCH-007 | T-CORE-37, T-CORE-42, T-ENG-58, T-ENG-61 |
| **F-08** | §1, Data | ARCH-002, ARCH-004 | T-CORE-38 |
| **F-09** | §1 | ARCH-002, ARCH-004 | T-CORE-32 |
| **F-10** | §3, §4 | ARCH-002, ARCH-003, ARCH-004 | T-CORE-39, T-ENG-59 |
| **F-11** | §1, §2 | ARCH-006, ARCH-007 | T-CORE-41, T-ENG-61 |
| **F-12** | Lotus Guard | ARCH-008 | T-ENG-65 |
| **EC-1** | §3 | ARCH-002, ARCH-004 | T-CORE-34 |
| **EC-2** | §3, §4 | ARCH-002, ARCH-003, ARCH-004 | T-CORE-39, T-ENG-59 |
| **EC-3** | §1 | ARCH-002, ARCH-004 | T-CORE-33 |
| **EC-4** | §1 | ARCH-002, ARCH-004 | T-CORE-36 |
| **EC-5** | §2 | ARCH-003, ARCH-004 | T-ENG-58 |
| **EC-6** | §4, Data | ARCH-002, ARCH-003, ARCH-004 | T-CORE-40, T-ENG-57 |
| **EC-7** | §4 | ARCH-003, ARCH-004 | T-ENG-59 |
| **EC-8** | §2 | ARCH-006, ARCH-007 | T-CORE-41 |
| **EC-9** | §2 | ARCH-006, ARCH-007 | T-CORE-41 |
| **EC-10** | §2, §4 | ARCH-006, ARCH-007 | T-CORE-41, T-ENG-61 |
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
| **AC-011** | §2 | ARCH-006, ARCH-007 | T-CORE-41, T-ENG-61 |
| **AC-012** | §2, Data | ARCH-006, ARCH-007 | T-CORE-42, T-ENG-61 |
| **AC-013** | Lotus Guard | ARCH-008 | T-ENG-65 |

The development commands have no product criterion. T-ENG-60 covers them under ARCH-003 and ARCH-006.

## Evidence

Taken on 28 and 29 December 2026 from the editor build, without a renderer. No package was built.

- **Tests written blind.** Two authors wrote T-CORE-32 to T-CORE-40 and T-ENG-57 to T-ENG-60 from the guide, these specs and the public headers, without seeing the implementation. All 71 pass. Their first run found that the data loader took `true` and quoted numbers for amounts, and that a save with a damaged class name was accepted. Both are fixed. The loader fix applies to `Cultivation.json` only, and other data files are read as before.
- **Line coverage.** 601 of the 603 changed production lines (99.67%) run under these 71 tests, measured with OpenCppCoverage on unoptimised modules. The other two print that a command needs a running game.
- **Mutation.** Someone who had written neither the code nor the tests ran 404 faulty variants of the code. The tests caught 371 and 14 cannot be told apart from the original under the rules. The rest showed where assertions were missing. They also exposed that a save cut short at certain lengths crashed the engine. The checksum fixes that, and the missing assertions were added afterwards, except the second one below. The variants were not run again, and the run came before materials were taken out.
- **Whole suite.** Everything else in the `Murim` suite passes except `HeroLegs.SlidesAlongWalls`, which already failed before this work and is in the [technical debt](../tech-debt.md). The Shipping target compiles.

### Held arts and surroundings

Taken on 29 December 2026 for ARCH-006 and ARCH-007, in the same way. The line coverage and the mutation run above came before this part and were not repeated.

- **Tests written blind.** Two other authors wrote T-CORE-41, T-CORE-42, T-ENG-61 and the additions to T-CORE-37, T-CORE-40, T-ENG-57 and T-ENG-60 from the guide, these specs and the public headers. Their first run found that a very slow drain never emptied a full reserve, because each tick was rounded back up to full. That is fixed.
- **Review.** The council's first review found that the time left after a reserve empties was wrong for very slow and for enormous drains. It is now worked out from the moment the reserve empties, and `T_CORE_41_AnyPaceEndsOnTime` holds the cases. The second review added three with extreme numbers. The lead wrote that test after the fixes.
- **Results.** On the final code all 101 cultivation tests pass, and the whole `Murim` suite passes 363 of 364. The one failure is `HeroLegs.SlidesAlongWalls`, as before. The Shipping target compiles.

**Known limits.** No test writes to the slot `Cultivation`, because that could cost a developer their save, so none proves that the commands use it when no slot is named. No test can show that the game reads its numbers from the data file and not from the compiled defaults, because both are equal and the subsystem takes no other file. T-ENG-57 proves the loader and the file separately.

### Lotus Guard verification

On 29 December 2026 at `53dc2b2b1`, the [widget renders](../references/hud/README.md#unreal-renders) were captured from the D3D12 `MurimGame.UI.LotusGuard.Render` test at 1920 × 1080 and 2560 × 1440. The travel regression check reproduced the five-second fade on `6f55140e7` (where at full HP, the rim and Blood Essence disappeared at 200 and 590 cm/s and returned at rest); after removing the fade timer in `d76788dce`, both stayed visible across all three six-second Slate ticks and both reference renders remained byte-identical.

After removing cultivation methods on owner direction (`d605292d5`), all **101/101** cultivation tests (`MurimCore.Cultivation.*` and `Murim.Runtime.Cultivation.*`, covering three paths, held arts and favorable surroundings) pass headless, both D3D12 Lotus Guard tests (`MurimGame.UI.LotusGuard.LiveSession` and `MurimGame.UI.LotusGuard.Render`) pass, Win64 Editor (`Development`) and Win64 `Shipping` compile cleanly, and all deterministic quality gates pass with zero findings. Packaged play and visual acceptance remain open.

## Version

None is assigned. `VERSION` stays at 0.3.0 and `Config/DefaultGame.ini` keeps `ProjectVersion=0.3.0`. Both specs carry the name of the roadmap slot instead of a version for that reason. `Content/Data` is already staged as a whole, so the packaging settings do not change.

## Risks and technical decisions

- **Her movement does not read the Body speed yet.** The v0.3.0 speeds, strides and clips are tied to each other, and the range for `HeroMovement.json` stops a sprint at 670 cm/s. Her 590 cm/s sprint would pass that at Body 4 Early with the trial growth of 1.04 a realm. `GetEffectiveBody` gives the multiples to whoever adopts them, together with clips that fit.
- **Nothing loads by itself.** The title offers a new session and no Continue. Saving and loading are there for callers, and today only the development commands call them.
- **Growth without powers.** `MurimCore` bans `pow` and other functions whose results depend on the processor. Growth over a quarter of a realm is the square root of the square root of the growth per realm, and the rest is multiplication.
- **The demonstrated depth is the seam for the Dao system.** The model stores only the deepest demonstration on each path. Which Dao it was, whether it was relevant and the comparisons that breadth costs are for that later system to decide before it calls `RecordDemonstration`.
- **Save files can be edited.** The checks keep an impossible state out of the game. The checksum finds damage, not intent, so a possible state that nobody earned can be forged. The game is single-player, so nothing depends on it.
- **The numbers are trials.** A saved game stores progress and amounts, never prices or capacities. New numbers therefore apply to old saves without costing a rank.
