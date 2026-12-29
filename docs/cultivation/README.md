# Cultivation Systems Design Index

**Approved modular target design · [DEC-179](../decisions.md#cultivation-systems-expansion) (extending [DEC-178](../decisions.md#cultivation-baseline)) · 29 December 2026**

[Cultivation charter (`DEC-178`)](../cultivation-baseline.md) · [Implementation goals (`CUL-01..30`)](../proposals/cultivation-implementation.md) · [Standing decisions (`DEC-179`)](../decisions.md#cultivation-systems-expansion) · [Vision](../vision.md#2-travel-and-cultivation) · [Roadmap](../scope.md)

This folder fleshes out the individual cultivation systems approved for roadmap slot **P2-2** (with regional tie-ins in `P2-3`–`P2-5`). **[`docs/cultivation-baseline.md`](../cultivation-baseline.md)** remains the canonical `DEC-178` cross-system charter; the six guides below define each subsystem's concrete mechanics, trial values, `MurimCore`/`MurimGame` boundaries ([PROC-005/006](../decisions.md#standing-rules)), and acceptance cases (`C01`–`C38`).

> **Delivery gate (`DEC-179`):** Draft PR #129 (`DEC-177`) builds the core deterministic three-path ladder and reserve foundation ahead of slot (with no UI). **All further cultivation implementation code is paused after PR #129 until Phase 1 (`v0.4.0`–`v0.7.0`) ships.** Phase 1 release order ([DEC-175](../decisions.md#roadmap-order)) is unchanged.

## The Six Modular System Guides

| Guide | Goals covered | Core systems defined | Verification cases |
|---|---|---|---|
| **[1. Methods and Training](methods-and-training.md)** | `CUL-03`, `CUL-04`, `CUL-20` *(evolving methods only)* | Four Method Grades (`Common → Sect → Grand → Supreme`), three Method Styles (`Orthodox`, `Self-Reliant`, `Unorthodox`), evolution-first progression, lossless switching with re-attunement, purposeful drills & world-clock seclusion, Hua Yan's ordinary/Untrained starting state | `C01`, `C03`, `C04`, `C06`, `C11`, `C26` |
| **[2. Dao and Domains](dao-and-domains.md)** | `CUL-06`, `CUL-07`, `CUL-08`, `CUL-09`, `CUL-10`, `CUL-23` | Canonical 15-Dao starter catalog (5 Elements, 4 Martial, 3 Abstract, 3 Craft) with Orthodox & Unorthodox readings, five comprehension depths, Essence breadth comparison rules, tactile battlefield Dao Domains & Unity Polarity Flips, Peaceful Dao Synthesis vs. Volatile Mid-Combat Skill Fusion | `C02`, `C03`, `C04`, `C05`, `C08`, `C22`, `C27`, `C28` |
| **[3. Combat Arts and Synergy](combat-arts-and-synergy.md)** | `CUL-11`, `CUL-12`, `CUL-13`, `CUL-14`, `CUL-15`, `CUL-16`, `CUL-22` | Soft-capped street Body speed & explosive athletics, 4 Body Transformation families (max 1 active combat form + 1 utility layer), escalating Essence realm milestones, 3-stage capped Soul Erosion (`Rattled → Fractured Focus → Vulnerable Mind`), Phantom Arts, Dark Soul Arts (`Coercive Soul-Searching` non-lethal on residents; `Echo Vessels`), 5–9 form martial lineages & 3-phase mastery, organic cross-path synergy & explicit hybrids | `C08`, `C12`–`C20`, `C23`–`C25`, `C29`, `C30`, `C31` |
| **[4. Breakthroughs and Immortality](breakthroughs-and-immortality.md)** | `CUL-05` *(mid-trial)*, `CUL-17`, `CUL-18`, `CUL-19`, `CUL-27` | Foundation Quality Grades (`Flawed` [repairable] / `Solid` / `Flawless`) & Peak over-tempering, Dao Heart stability & Heart Demon waves, playable ordinary trials (1/2/3/5/6/8) & escalating 3/6/9-wave Heavenly Tribulations (4/7/9), opt-in Tribulation Tempering, Intruder Escalation, Minor/Severe injuries & 3 cure routes, immortality anchors/seals, Realms 6–9 non-cultivating Tactical Projections | `C01`, `C02`, `C06`, `C09`, `C32`, `C33`, `C34` |
| **[5. Alchemy and Resources](alchemy-and-resources.md)** | `CUL-02` *(surroundings)*, `CUL-03` *(materials)*, `CUL-21` | Three path-distinct material families (with renewable sources/substitutes), optional personal alchemy (recipe + practice + ingredients only), 4 Purity Grades (`Flawed` / `Standard` / `Pure` / `Peerless`), Body medicinal baths, Tiers 1–6 seclusion brewing vs. apex Tiers 7–9 live Pill Tribulations, dual stagnation + diminishing returns, Regional Ambient Qi Quality tiers, 50% Soul restorative hard cap | `C06`, `C11`, `C21`, `C35`, `C36` |
| **[6. World, Presentation and NPCs](world-presentation-and-npcs.md)** | `CUL-05`, `CUL-24`, `CUL-25`, `CUL-26`, `CUL-28`, `CUL-29`, `CUL-30` | Four Sect Seats (`Snowmelt Abbey`, `Redleaf Hall`, `Cloudstep Hall`, `Sunken Court`) & unaffiliated parity, active Rank Sensing vs. Concealment, P2-2 autonomous Shuangjin NPC cultivators, Realm 4 Wind Riding & Realm 7 Sword Flight on blade-stored charge, early Realms 3–4+ visible xuanhuan spectacle & readability invariants, `DEC-168` Vermillion Deep hooks, UI, persistence & verification | `C07`, `C09`, `C10`, `C11`, `C17`, `C25`, `C37`, `C38` |

## Governance: Locked vs. On Trial vs. Explicitly Deferred

| Status | What belongs here | Change authority |
|---|---|---|
| **Locked (`DEC-178` & `DEC-179`)** | **Core (`DEC-178`):** 3 independent 9-realm/36-stage paths (Body, Essence, Soul) & 27 owner realm names; single-path immortality at Early Realm 9 (Peak 9 hard cap, no forced aging, no permadeath); independent reserves (no cross-funding, not health); linear 2×/3× multi-path costs with lossless pausing; shared Dao across 5 depths with path-specific proofs & Essence breadth comparisons; Dao gates + tribulations strictly at Realms 4/7/9; non-stacking Body fatigue ending at 60%; Phantom Arts physical clues even at Unity & untouched player inputs/clock; innate-strength-only backlash; slowest Soul recovery; unaffiliated Realm 9 parity; silver-free injury rehab; solo immortal seal escape; activation-order-independent Domains; NPC rule parity; `ART-RULE-003` original Yunchuan IP; `DEC-173` Hua Yan costume lock.<br>**Expansions (`DEC-179`):** 4 Method Grades & 3 Method Styles + upward evolution & re-attunement on switch; Hua Yan starts ordinary & Untrained; 15-Dao catalog with Orthodox/Unorthodox readings, Unity Polarity Flips, Peaceful Synthesis & Volatile Combat Skill Fusion; soft-capped street Body speed, max 1 active combat form + 1 utility layer, 3-stage capped Soul Erosion, Dark Soul Arts (`Coercive Soul-Searching` non-lethal on residents, `Echo Vessels` from ruins/battlefields/Deep only), 5–9 form lineages & 3-phase mastery, organic cross-path synergy; repairable `Flawed`/`Solid`/`Flawless` Foundations, Dao Heart & Heart Demons, 3/6/9-wave Tribulations + opt-in Tribulation Tempering + Intruder Escalation, Minor/Severe injuries + 3 cure routes, non-cultivating Realms 6–9 Tactical Projections; 3 path material families, optional alchemy (recipe+practice only, 4 Purity Grades), Body medicinal baths, Tiers 7–9 Pill Tribulations, dual stagnation + diminishing returns, Regional Ambient Qi tiers, 50% Soul restorative hard cap; 4 Sect Seat traditions, active Sensing vs. Concealment, P2-2 autonomous Shuangjin NPC cultivators (residents non-lethal), Realm 4/7 flight on blade-stored charge, early Realms 3–4+ visible xuanhuan spectacle with readability checks, `DEC-168`-gated Deep hooks; code paused after PR #129 until Phase 1 ships. | Explicit owner decision required to amend or waive. |
| **On Trial** | Every numeric constant, curve, percentage, recovery hour, erosion threshold, stagnation rate, wave intensity, sensing distance, Ambient Qi multiplier, flight value, and `Content/Data/Cultivation.json` field (including PR #129 trial numbers: flat 10 sessions/stage, flat 100 Blood/Soul capacities, 2× Essence/realm, 1.35× strength/durability/soul, 1.04× speed, 48 h rehab). | Tunable in data and settled when paired P2-2 specs adopt them ([PROC-001](../decisions.md#standing-rules)). |
| **Explicitly Deferred / Out of Scope** | **Do not design or implement without a new owner decision:** Constitutions, bloodlines, and master-memory inheritances (`CUL-20` covers evolving methods only); meridian/acupoint charts & acupuncture; Overdrive / vessel-burning gates; forging, weapon/artifact grading, natal/blood-bonded treasures, weapon spirits, cauldron/furnace/flame gear tracking; formations, arrays, restrictions, talismans, puppets; time-dilation seclusion rooms; Mortal Walks / self-sealing; Domain Shattering / True Essence sacrifice; Deviant Foundations / forced Severing lockouts; permanent parallel-cultivating Split Vessels/Avatars; concrete meditation-board UX (`CUL-08`) & breadth-comparison drill UX (`CUL-09`) (deferred to paired P2-2 specs); identity disguises, dedicated rivals & NPC rumor networks about other NPCs; full sect joining/ranks/strongholds (`v0.7.0`/`P2-4`/deferred); Vermillion Deep species/societies/underwater traversal (`DEC-168`); Spirit Mounts; save menu/auto-save UI timing; sword-flight `Q` keybind clash; all cultivation C++ code beyond PR #129 until Phase 1 completes. | Excluded until explicit future owner direction or paired spec milestone. |

## Implementation Goals Cross-Reference (`CUL-01`–`CUL-30`)

See [`../proposals/cultivation-implementation.md`](../proposals/cultivation-implementation.md) for full goal descriptions, dependency waves, and Phase 1 prerequisites.

| Goal | Title | Build wave | PR #129 status | Modular design guide | DEC-179 notes |
|---|---|---:|---|---|---|
| **CUL-01** | Three cultivation paths | 1 | Done in PR #129 | [Charter](../cultivation-baseline.md) · [Index](README.md) | Locked ladder (9 realms × 4 stages × 3 paths) |
| **CUL-02** | Three reserves | 1 | Done in PR #129 + `cul-02` | [Alchemy & Resources](alchemy-and-resources.md) · [Charter](../cultivation-baseline.md) | Regional Ambient Qi Quality tiers replace binary surroundings |
| **CUL-03** | Methods and training costs | 1 | Sessions only in PR #129 | [Methods & Training](methods-and-training.md) · [Alchemy & Resources](alchemy-and-resources.md) | 4 grades, 3 styles, switching re-attunement; 3 material families |
| **CUL-04** | Meditation and seclusion | 1 | Pending | [Methods & Training](methods-and-training.md) | World-clock seclusion only; no time-dilation rooms |
| **CUL-05** | Persistence | 1 | Core paths in PR #129 | [World, Presentation & NPCs](world-presentation-and-npcs.md) | Versioned CRC-32 save extends per goal; save menu unslotted |
| **CUL-06** | Dao framework | 2 | Pending | [Dao & Domains](dao-and-domains.md) | 15 starter Daos across 4 categories with Orthodox/Unorthodox readings |
| **CUL-07** | Dao discovery | 2 | Pending | [Dao & Domains](dao-and-domains.md) | Normal play sources only; Mortal Walks skipped |
| **CUL-08** | Enlightenment | 2 | Pending | [Dao & Domains](dao-and-domains.md) | Rules preserved; concrete meditation-board UX deferred to paired specs |
| **CUL-09** | The cost of breadth | 2 | Pending | [Dao & Domains](dao-and-domains.md) | Per-other-Dao rules preserved; comparison-drill UX deferred to paired specs |
| **CUL-10** | Dao synthesis | 2 | Pending | [Dao & Domains](dao-and-domains.md) | Peaceful Dao Synthesis + Volatile Mid-Combat Skill Fusion |
| **CUL-11** | Essence and Dao skills | 3 | Pending | [Combat Arts & Synergy](combat-arts-and-synergy.md) | Tiered skills + visible Realms 3–4+ & 7–9 milestones |
| **CUL-12** | Body cultivation | 3 | Stat curves in PR #129 | [Combat Arts & Synergy](combat-arts-and-synergy.md) | Soft-capped street sprint speed + explosive athletics |
| **CUL-13** | Refinement techniques and fatigue | 3 | Fatigue marks in PR #129 | [Combat Arts & Synergy](combat-arts-and-synergy.md) | 4 transformation families; max 1 combat form + 1 utility layer |
| **CUL-14** | Soul cultivation and soul attacks | 3 | Soul strength in PR #129 | [Combat Arts & Synergy](combat-arts-and-synergy.md) | 3-stage capped Erosion + approved Dark Soul Arts |
| **CUL-15** | Phantom Arts | 3 | Pending | [Combat Arts & Synergy](combat-arts-and-synergy.md) | Physical clues preserved even at Unity; charged protective wards |
| **CUL-16** | Technique learning and mastery | 2 | Pending | [Combat Arts & Synergy](combat-arts-and-synergy.md) | 5–9 form martial lineages + 3-phase mastery + explicit hybrids |
| **CUL-17** | Stage advancement and breakthroughs | 4 | Gates/preview in PR #129 | [Breakthroughs & Immortality](breakthroughs-and-immortality.md) | Repairable `Flawed`/`Solid`/`Flawless` Foundations + Dao Heart |
| **CUL-18** | Trials and heavenly tribulations | 4 | Pending | [Breakthroughs & Immortality](breakthroughs-and-immortality.md) | 3/6/9-wave Tribulations, Heart Demons, Tempering & Intruder Escalation |
| **CUL-19** | Injury and recovery | 4 | 48 h timer in PR #129 | [Breakthroughs & Immortality](breakthroughs-and-immortality.md) | Minor Strain vs. Severe Injury (combat impact) + 3 cure routes |
| **CUL-20** | Evolving cultivation methods | 4 | Pending | [Methods & Training](methods-and-training.md) | **Refocused (`DEC-179`):** evolving methods only; constitutions/bloodlines/inheritances deferred; Hua Yan starts ordinary/Untrained |
| **CUL-21** | Resources and alchemy | 4 | Pending | [Alchemy & Resources](alchemy-and-resources.md) | Optional specialist alchemy (4 purity grades, no cauldrons/flames), Body baths, Tiers 7–9 Pill Tribulations, dual stagnation + diminishing returns, 50% Soul restorative cap |
| **CUL-22** | Combat scaling and path matchups | 5 | Pending | [Combat Arts & Synergy](combat-arts-and-synergy.md) | Organic cross-path synergy alongside path-in-use matchups |
| **CUL-23** | Dao Domains | 5 | Pending | [Dao & Domains](dao-and-domains.md) | Tactile battlefield Domains + Unity Polarity Flips |
| **CUL-24** | Perception and concealment | 5 | Pending | [World, Presentation & NPCs](world-presentation-and-npcs.md) | Active Soul/Perception sensing vs. rank Concealment (no disguise) |
| **CUL-25** | NPC cultivators | 5 | Pending | [World, Presentation & NPCs](world-presentation-and-npcs.md) | **Confirmed for P2-2:** Shuangjin named circle first, non-lethal residents |
| **CUL-26** | Cultivation and flight | 5 | Pending | [World, Presentation & NPCs](world-presentation-and-npcs.md) | **Locked:** Realm 4 Wind Riding & Realm 7 Sword Flight on blade charge; `Q` key clash open |
| **CUL-27** | Immortality | 4 | Flag in PR #129 | [Breakthroughs & Immortality](breakthroughs-and-immortality.md) | Anchors, solo seal escape, Realms 6–9 non-cultivating Tactical Projections |
| **CUL-28** | Interface | 6 | Pending | [World, Presentation & NPCs](world-presentation-and-npcs.md) | Side-by-side seclusion ledger, quiet combat HUD, estimate labels |
| **CUL-29** | Visual effects | 6 | Pending | [World, Presentation & NPCs](world-presentation-and-npcs.md) | Earlier Realms 3–4+ visible xuanhuan spectacle + readability checks |
| **CUL-30** | Verification and balance | 6 | Pending | [World, Presentation & NPCs](world-presentation-and-npcs.md) | Shuangjin Ferry 3-path study + full `C01`–`C38` verification |

## Acceptance Cases Cross-Reference (`C01`–`C38`)

Cases **`C01`–`C25`** come from [cultivation-baseline.md §Verification](../cultivation-baseline.md#verification). Cases **`C26`–`C38`** cover the new DEC-179 system expansions.

| Case | Name / focus | Primary modular guide(s) | Related goals |
|---|---|---|---|
| **C01** | Independent ascent (36 stages solo, Realm 9 immortality, no 10th realm) | [Methods & Training](methods-and-training.md), [Breakthroughs & Immortality](breakthroughs-and-immortality.md) | `CUL-01`, `17`, `27` |
| **C02** | Thresholds (Dao gates strictly at 4/7/9 on advancing path) | [Dao & Domains](dao-and-domains.md), [Breakthroughs & Immortality](breakthroughs-and-immortality.md) | `CUL-06`, `17`, `18` |
| **C03** | Transfer (craft Dao proven outside craft; separate path demonstrations) | [Methods & Training](methods-and-training.md), [Dao & Domains](dao-and-domains.md) | `CUL-03`, `06`, `09`, `17` |
| **C04** | Revision (two readings of same memories, lossless failure & revision) | [Methods & Training](methods-and-training.md), [Dao & Domains](dao-and-domains.md) | `CUL-04`, `07`, `08` |
| **C05** | Depth and synthesis (insight vs. power separation; synthesis preserves parents) | [Dao & Domains](dao-and-domains.md) | `CUL-06`, `10` |
| **C06** | Failure and persistence (seclusion/trial save-reload, silver-free rehab & retry) | [Methods & Training](methods-and-training.md), [Breakthroughs & Immortality](breakthroughs-and-immortality.md), [Alchemy & Resources](alchemy-and-resources.md) | `CUL-04`, `05`, `18`, `19`, `21` |
| **C07** | NPC progression & witnesses (autonomous ferryman; distinct estimates until shared feat) | [World, Presentation & NPCs](world-presentation-and-npcs.md) | `CUL-24`, `25` |
| **C08** | Domain overlap & realm disparity (activation-order independence, exhaustion survival) | [Dao & Domains](dao-and-domains.md), [Combat Arts & Synergy](combat-arts-and-synergy.md) | `CUL-22`, `23` |
| **C09** | Travel and return (single-path flight, empty blade charge cruise, solo seal escape) | [Breakthroughs & Immortality](breakthroughs-and-immortality.md), [World, Presentation & NPCs](world-presentation-and-npcs.md) | `CUL-26`, `27` |
| **C10** | Readability (ferry before/after breakthrough, HUD & Domain cues, reduced effects) | [World, Presentation & NPCs](world-presentation-and-npcs.md) | `CUL-28`, `29` |
| **C11** | Scarcity (player/NPC parity, 2×/3× multi-path costs, paused path zero tax) | [Methods & Training](methods-and-training.md), [Alchemy & Resources](alchemy-and-resources.md), [World, Presentation & NPCs](world-presentation-and-npcs.md) | `CUL-03`, `21`, `25` |
| **C12** | Essence curve (36 capacities, fixed skill costs, unaffordable refusal) | [Combat Arts & Synergy](combat-arts-and-synergy.md) | `CUL-02`, `11` |
| **C13** | Body progression (per-stage physical gains independent of gear/forms) | [Combat Arts & Synergy](combat-arts-and-synergy.md) | `CUL-12` |
| **C14** | Soul strikes (armor vs. ward vs. broken contact; cross-path Water reuse) | [Combat Arts & Synergy](combat-arts-and-synergy.md) | `CUL-14` |
| **C15** | Dao skills & hybrids (learning vs. affording separated; explicit hybrid billing) | [Combat Arts & Synergy](combat-arts-and-synergy.md) | `CUL-11`, `16` |
| **C16** | Body refinements (unarmed mantle, no Essence required, no equipment slot) | [Combat Arts & Synergy](combat-arts-and-synergy.md) | `CUL-13` |
| **C17** | Phantom Arts (ferry chase, Stolen Beat reduced effects/sound off, zero-reserve end) | [Combat Arts & Synergy](combat-arts-and-synergy.md), [World, Presentation & NPCs](world-presentation-and-npcs.md) | `CUL-15`, `29` |
| **C18** | Fireball I–V tiers (depth/practice/capacity/reserve checks, NPC parity) | [Combat Arts & Synergy](combat-arts-and-synergy.md) | `CUL-11` |
| **C19** | Blood Essence & held forms (drain, voluntary release, forced stop at zero) | [Combat Arts & Synergy](combat-arts-and-synergy.md) | `CUL-02`, `13` |
| **C20** | Resistance, wards and erosion (charged/spent pendant, strong soul at zero, erosion cure) | [Combat Arts & Synergy](combat-arts-and-synergy.md) | `CUL-14`, `15` |
| **C21** | Soul Essence recovery (slowest recovery order, 25%/day seclusion, 50% restorative hard cap, save-safe) | [Alchemy & Resources](alchemy-and-resources.md) | `CUL-02`, `04`, `05`, `21` |
| **C22** | Dao breadth (0 vs. 2 comparisons/step, 8 total for Fire Unity regardless of start order) | [Dao & Domains](dao-and-domains.md) | `CUL-09`, `10` |
| **C23** | Body fatigue (50%/25%/10%/0% thresholds both directions, non-stacking, untrained exempt) | [Combat Arts & Synergy](combat-arts-and-synergy.md) | `CUL-13` |
| **C24** | Spiritual backlash (innate soul repel triggers backlash; ward repel does not) | [Combat Arts & Synergy](combat-arts-and-synergy.md) | `CUL-14` |
| **C25** | Path matchups (situational counters, no hidden bonuses, independent triple costs) | [Combat Arts & Synergy](combat-arts-and-synergy.md), [World, Presentation & NPCs](world-presentation-and-npcs.md) | `CUL-22`, `30` |
| **C26** | Method grades, styles, evolution & lossless switching *(DEC-179)* | [Methods & Training](methods-and-training.md) | `CUL-03`, `20` |
| **C27** | Unity Polarity Flip & Orthodox/Unorthodox readings *(DEC-179)* | [Dao & Domains](dao-and-domains.md) | `CUL-06`, `23` |
| **C28** | Volatile Mid-Combat Skill Fusion (zero new Dao/breadth change, interruption backlash & synergy) *(DEC-179)* | [Dao & Domains](dao-and-domains.md) | `CUL-10`, `22` |
| **C29** | Soft-capped Body speed & non-stacking forms *(DEC-179)* | [Combat Arts & Synergy](combat-arts-and-synergy.md) | `CUL-12`, `13` |
| **C30** | 3-stage Soul Erosion cap & Dark Soul Arts (non-lethal resident bound, Echo Vessels) *(DEC-179)* | [Combat Arts & Synergy](combat-arts-and-synergy.md) | `CUL-14`, `15` |
| **C31** | Multi-form lineages, 3-phase mastery & synergy *(DEC-179)* | [Combat Arts & Synergy](combat-arts-and-synergy.md) | `CUL-16`, `22` |
| **C32** | Foundation quality & repairability (Flawed repair, Solid baseline, Flawless over-tempering) *(DEC-179)* | [Breakthroughs & Immortality](breakthroughs-and-immortality.md) | `CUL-17` |
| **C33** | Dao Heart, Heart Demons & tribulation escalation (3/6/9 waves, opt-in tempering, intruder escalation) *(DEC-179)* | [Breakthroughs & Immortality](breakthroughs-and-immortality.md) | `CUL-17`, `18`, `25` |
| **C34** | Tiered injuries & non-cultivating projections (Minor/Severe combat impact, 3 cures, Realm 6+ projections) *(DEC-179)* | [Breakthroughs & Immortality](breakthroughs-and-immortality.md) | `CUL-19`, `27` |
| **C35** | Purity, stagnation, baths & diminishing returns (4 Purity Grades, Body medicinal baths) *(DEC-179)* | [Alchemy & Resources](alchemy-and-resources.md) | `CUL-21` |
| **C36** | Ambient Qi tiers, harvest substitution & Pill Tribulations (Tiers 7–9 live tribulation, non-lethal residents) *(DEC-179)* | [Alchemy & Resources](alchemy-and-resources.md) | `CUL-02`, `21` |
| **C37** | Active sensing, concealment & sect parity *(DEC-179)* | [World, Presentation & NPCs](world-presentation-and-npcs.md) | `CUL-24` |
| **C38** | Early xuanhuan readability & non-lethal Shuangjin NPCs *(DEC-179)* | [World, Presentation & NPCs](world-presentation-and-npcs.md) | `CUL-25`, `29`, `30` |

## Shared Rules for Every Paired P2-2 Spec

1. **Paired specs first ([PROC-001](../decisions.md#standing-rules)):** Pair every implementation slice with a product spec (`docs/specs/p2-2-*.md`) and technical spec (`docs/specs/p2-2-*-technical-spec.md`). Where a modular guide and `docs/cultivation-baseline.md` conflict on a core invariant, `DEC-178` / `DEC-179` win.
2. **Deterministic simulation split ([PROC-005/006](../decisions.md#standing-rules)):** Keep all cultivation state, curves, Dao proofs, Domain overlap math, NPC progression, and save validation in `MurimCore` (data-driven JSON, no processor-dependent `pow()`); keep Unreal actors, VFX, UI, and input in `MurimGame`.
3. **Original IP & visual discipline ([ART-RULE-003](../decisions.md#art-sourcing-rules), [DEC-167](../decisions.md#visual-production-contract), [DEC-173](../decisions.md#playable-hero)):** Use 100% original Yunchuan terminology, respect Hua Yan's locked `v0.3.0` costume, and verify all presentation changes with automated tests ([PROC-002](../decisions.md#standing-rules)) and independent blind art review ([PROC-004](../decisions.md#standing-rules)).
