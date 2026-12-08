# The Winds of Murim — Roadmap

> **Status:** Approved ([DEC-028](decisions.md#roadmap-decisions))
> **Title:** *The Winds of Murim* ([DEC-009](decisions.md#vision-decisions))
> **Target platform:** PC (Windows), mouse-and-keyboard ([DEC-009](decisions.md#vision-decisions))
> **Vision:** [docs/vision.md](vision.md)
> **Art Direction:** [docs/art-direction.md](art-direction.md)
> **Decision log:** [docs/decisions.md](decisions.md)

## How This Roadmap Works

- **Layered updates, not playable loops every version.** Updates build the game layer by layer rather than forcing an end-to-end playable game loop into every release. Each `v0.X.0` milestone still delivers visible, inspectable behavior in the running build so its spec (`docs/specs/vX.Y.Z.md`) and `ART-XXX` art inventory stay concrete and player-facing—with no invisible code-only version numbers ([DEC-019](decisions.md#roadmap-decisions)).
- **Twelve focused milestones to `v1.0.0`.** The path to `v1.0.0` comprises twelve focused updates—six in Phase 1 (`v0.1.0`–`v0.6.0`), five in Phase 2 (`P2-1`–`P2-5`, assigned to `v0.7.0`–`v0.11.0` once ordered), and `v1.0.0` in Phase 3—each adding one bounded layer or system so individual specs and `ART-XXX` inventories stay manageable ([DEC-020](decisions.md#roadmap-decisions), [DEC-027](decisions.md#roadmap-decisions)). Feature updates use `v0.1.0`, `v0.2.0`, ... leading to `v1.0.0` (`PATCH` numbers `v0.X.Y` are reserved for fixes and adjustments) ([DEC-026](decisions.md#roadmap-decisions)).
- **Full art direction before `v0.1.0`.** Full art direction in [docs/art-direction.md](art-direction.md)—covering both the grounded *Where Winds Meet*-target look and the high-realm celestial *xianxia* look ([ART-RULE-001](decisions.md#art-sourcing-rules)–[ART-RULE-004](decisions.md#art-sourcing-rules)) within our original fictional *Murim* world ([DEC-016](decisions.md#vision-decisions))—is approved prior to `v0.1.0` ([DEC-024](decisions.md#roadmap-decisions), [DEC-029](decisions.md#art-direction-decisions)).
- **Default setup and baseline difficulty during core builds.** `v0.1.0` through `v0.11.0` run on a single default sandbox setup and a single baseline difficulty and raid setting; custom sect creation, philosophies, martial focuses, starting scenarios, seasonal/stability difficulty tuning, and peaceful/low-raid options are scoped to `v1.0.0` ([DEC-023](decisions.md#roadmap-decisions), [DEC-027](decisions.md#roadmap-decisions)).
- **Mid-roadmap order kept open by design.** Phase 1 (`v0.1.0`–`v0.6.0`) and Phase 3 (`v1.0.0`) have a fixed order, while ordering among the five Phase 2 pillar updates (`P2-1`–`P2-5`) stays open until Phase 1 updates are in motion ([DEC-021](decisions.md#roadmap-decisions), [DEC-027](decisions.md#roadmap-decisions)).
- **Specs hold the detail.** Each entry below sets the milestone's player-facing goal, scope, and prerequisites. Exact controls, rules, edge cases, acceptance criteria, and `ART-XXX` inventories belong in `docs/specs/vX.Y.Z.md` ([DEC-000](decisions.md#standing-rules), [DEC-026](decisions.md#roadmap-decisions)). No first-person features or eye-level-only art are built ([DEC-008](decisions.md#vision-decisions), [ART-RULE-002](decisions.md#art-sourcing-rules)).
- **Living roadmap under owner direction.** This roadmap is the working plan to follow, while the owner may adjust milestone order, scope, or course at any point; changes are approved and recorded in [docs/decisions.md](decisions.md) and here ([DEC-000](decisions.md#standing-rules), [DEC-028](decisions.md#roadmap-decisions)).

---

## Pre-Spec Prerequisite

| Gate | Owner | Scope | Status |
|---|---|---|---|
| **Full Art Direction (`docs/art-direction.md`)** | Designer + Owner | Grounded *Where Winds Meet*-target visual rules ([ART-RULE-001](decisions.md#art-sourcing-rules)–[ART-RULE-003](decisions.md#art-sourcing-rules)) **and** high-realm celestial *xianxia* visual direction ([ART-RULE-004](decisions.md#art-sourcing-rules), [DEC-010](decisions.md#vision-decisions)) for our original fictional *Murim* setting ([DEC-016](decisions.md#vision-decisions)), approved before `v0.1.0` spec work starts ([DEC-024](decisions.md#roadmap-decisions), [DEC-029](decisions.md#art-direction-decisions)). | Approved |

---

## Phase 1: Foundation Layers

Six sequential updates build the home-valley foundation layer by layer ([DEC-019](decisions.md#roadmap-decisions), [DEC-027](decisions.md#roadmap-decisions)).

| Version | Title | One-Sentence Goal | Scope & Vision Mapping | Prerequisites | Status |
|---|---|---|---|---|---|
| **`v0.1.0`** | **World, Camera, and Clock** | Move an angled top-down camera with mouse and keyboard across a grounded mountain-and-valley home region while controlling a continuous day-and-season clock. | Home region landscape (foot-of-mountain valley and mountain slopes) in our original *Murim* setting and grounded *Where Winds Meet* look ([DEC-016](decisions.md#vision-decisions), [ART-RULE-001](decisions.md#art-sourcing-rules)–[ART-RULE-003](decisions.md#art-sourcing-rules)); angled top-down camera ([DEC-008](decisions.md#vision-decisions), [DEC-009](decisions.md#vision-decisions)); continuous clock with pause and speed controls, daily light cycle, weather, and visible seasonal shifts ([DEC-014](decisions.md#vision-decisions)). | Approved `docs/art-direction.md` ([DEC-024](decisions.md#roadmap-decisions)) | Planned |
| **`v0.2.0`** | **Domain Construction** | Lay out roads and place both Foot-of-Mountain Village structures and grounded Sect Compound halls on the home landscape. | Building and road placement across both halves of the dual-fabric domain ([DEC-004](decisions.md#vision-decisions), [DEC-013](decisions.md#vision-decisions)); grounded village and outer-sect architecture ([DEC-010](decisions.md#vision-decisions)). Uses the single default starting setup ([DEC-023](decisions.md#roadmap-decisions)). | `v0.1.0` | Planned |
| **`v0.3.0`** | **Village Households and Livelihood** | Direct commoner households living in the Foot-of-Mountain Village as they farm, haul, craft, and run market life. | Layfolk and support households managed as groups ([DEC-002](decisions.md#vision-decisions)); village farming, hauling, crafts, and market life ([DEC-004](decisions.md#vision-decisions), [DEC-013](decisions.md#vision-decisions)). | `v0.2.0` | Planned |
| **`v0.4.0`** | **Sect Hierarchy and Founding Roster** | Populate the Sect Compound with sect leadership, founding practitioners, and village recruits across rank-and-file disciple groups and a personal roster of named Disciples and Elders, sustained by the village below. | Default founding sect practitioners and sect leadership ([DEC-003](decisions.md#vision-decisions), [DEC-006](decisions.md#vision-decisions), [DEC-023](decisions.md#roadmap-decisions)) plus inducting promising recruits from the village and drawing village material support while the sect watches over the settlement ([DEC-004](decisions.md#vision-decisions)); rank-and-file disciple groups/cohorts ([DEC-015](decisions.md#vision-decisions)); personal roster of named Disciples and Elders with individual traits and needs in our original setting ([DEC-002](decisions.md#vision-decisions), [DEC-016](decisions.md#vision-decisions)); steering the sect as an unseen guiding spirit rather than playing a single mortal character ([DEC-003](decisions.md#vision-decisions)). | `v0.3.0` | Planned |
| **`v0.5.0`** | **Grounded *Wuxia* Martial Training** | Direct sect members through grounded martial training and techniques so both disciple groups and named practitioners grow in martial skill. | Grounded *wuxia* martial training, martial techniques ([DEC-007](decisions.md#vision-decisions)), daily sect routines, and martial growth for rank-and-file disciple groups ([DEC-015](decisions.md#vision-decisions)) and named Disciples and Elders ([DEC-002](decisions.md#vision-decisions), [DEC-010](decisions.md#vision-decisions), [DEC-013](decisions.md#vision-decisions), [DEC-022](decisions.md#roadmap-decisions)). | `v0.4.0` | Planned |
| **`v0.6.0`** | **Seasonal Stakes and Domain Stability** | Keep the village and sect supplied, content, and stable through seasonal pressures where mismanagement can lead to desertion, famine, unrest, or collapse. | Seasonal pressure on food, fuel, villager and sect-member approval, and sect stability at a single baseline difficulty, with desertion, famine, unrest, and collapse outcomes and institutional survival when leaders are lost ([DEC-003](decisions.md#vision-decisions), [DEC-011](decisions.md#vision-decisions), [DEC-014](decisions.md#vision-decisions), [DEC-023](decisions.md#roadmap-decisions)). | `v0.5.0` | Planned |

> **Ordering ([DEC-021](decisions.md#roadmap-decisions)):** Once Phase 1 updates are further developed, the owner assigns `v0.7.0`–`v0.11.0` across the five Phase 2 updates below—either all at once or incrementally as each next version is chosen.

---

## Phase 2: Mid-Roadmap Pillar Updates

Five focused updates (`P2-1`–`P2-5`) occupy `v0.7.0`–`v0.11.0` once ordered ([DEC-021](decisions.md#roadmap-decisions), [DEC-027](decisions.md#roadmap-decisions)). Only the cultivation progression order (`v0.5.0` → `P2-1` → `P2-3`, [DEC-022](decisions.md#roadmap-decisions)) is fixed in advance; all other ordering among `P2-1`–`P2-5` remains open under [DEC-021](decisions.md#roadmap-decisions). Where two Phase 2 updates interact, whichever update lands second connects the two systems.

| Slot | Title | One-Sentence Goal | Scope & Vision Mapping | Prerequisites | Status |
|---|---|---|---|---|---|
| **`P2-1`** | **Grounded Mystical Cultivation** | Tap spiritual veins, gather spirit stones, practice alchemy and talismans, and guide practitioners into mid cultivation realms. | Spiritual veins, spirit stones, alchemy and talismans, mid realms, and cultivation techniques alongside Sect Compound cultivation structures ([DEC-001](decisions.md#vision-decisions), [DEC-002](decisions.md#vision-decisions), [DEC-004](decisions.md#vision-decisions), [DEC-007](decisions.md#vision-decisions), [DEC-022](decisions.md#roadmap-decisions)). | Phase 1 (`v0.6.0`, incl. `v0.5.0` per [DEC-022](decisions.md#roadmap-decisions)) | Planned |
| **`P2-2`** | **Generational Saga and Longevity** | Guide the sect across mortal generations as disciples age, elders pass down techniques before retiring or dying, and leadership passes on. | Aging across years on the continuous clock ([DEC-007](decisions.md#vision-decisions), [DEC-014](decisions.md#vision-decisions)); passing down techniques, retirement, death, and passing on the leadership mantle ([DEC-003](decisions.md#vision-decisions), [DEC-007](decisions.md#vision-decisions)); realm-extended longevity spanning several mortal generations when cultivation realms are present ([DEC-011](decisions.md#vision-decisions)). | Phase 1 (`v0.6.0`) | Planned |
| **`P2-3`** | **Celestial *Xianxia* Upper Realms** | Raise top cultivators and upper Sect Compound halls into overt celestial *xianxia* grandeur with floating pavilions, radiant spirit formations, and sky-splitting phenomena. | Upper supernatural realm tiers, upper-realm techniques, celestial Sect Compound structures, and overt mystical/*xianxia* spectacle—floating pavilions, radiant spirit formations, and sky-splitting phenomena ([DEC-001](decisions.md#vision-decisions), [DEC-004](decisions.md#vision-decisions), [DEC-007](decisions.md#vision-decisions), [DEC-010](decisions.md#vision-decisions), [ART-RULE-004](decisions.md#art-sourcing-rules), [DEC-022](decisions.md#roadmap-decisions)). | Phase 1 (`v0.6.0`), `P2-1` ([DEC-022](decisions.md#roadmap-decisions)) | Planned |
| **`P2-4`** | **On-Map Real-Time Clashes** | Meet bandits, feuds, and rival forces in real-time tactical clashes on the map and continuous clock, with squads and named practitioners defending the grounds or marching out. | Real-time clashes on the map and continuous clock at a single baseline raid/conflict setting ([DEC-005](decisions.md#vision-decisions), [DEC-014](decisions.md#vision-decisions), [DEC-023](decisions.md#roadmap-decisions)); squads and formations of rank-and-file disciples defending the village and sect grounds or marching out ([DEC-004](decisions.md#vision-decisions), [DEC-005](decisions.md#vision-decisions)) alongside individual named Disciples and Elders who lead squads or stand apart, institutional survival if leaders fall ([DEC-003](decisions.md#vision-decisions)), higher realms visibly counting for more when present ([DEC-015](decisions.md#vision-decisions)), and cross-region marches against neighboring camps and rival sects when neighboring regions are present ([DEC-012](decisions.md#vision-decisions), [DEC-016](decisions.md#vision-decisions)). | Phase 1 (`v0.6.0`) | Planned |
| **`P2-5`** | **Multi-Region *Murim* Map** | Expand beyond the home valley into neighboring regions holding spirit veins, scarce resources, neutral towns, bandit camps, and rival sects to trade with, contest, or bring under the sect's banner. | Multi-region map surrounding the home region following the *Manor Lords* regional model ([DEC-012](decisions.md#vision-decisions), [DEC-016](decisions.md#vision-decisions)): spirit veins, scarce resources, neutral towns, bandit camps, and rival sects to trade with, contest, or bring under the sect's banner. | Phase 1 (`v0.6.0`) | Planned |

---

## Phase 3: Sandbox Customization and Full Release

One culminating milestone completes custom-sect setup, scenarios, difficulty/raid settings, and full-pillar integration as the twelfth update ([DEC-023](decisions.md#roadmap-decisions), [DEC-025](decisions.md#roadmap-decisions), [DEC-027](decisions.md#roadmap-decisions)).

| Version | Title | One-Sentence Goal | Scope & Vision Mapping | Prerequisites | Status |
|---|---|---|---|---|---|
| **`v1.0.0`** | **Custom-Sect Setup, Scenarios, and Full Release** | Found a custom-named sect with its own philosophy, martial focus, starting scenario, and difficulty or raid settings, and play a complete multi-generation run across all five Vision pillars. | Replaces the single default setup and baseline difficulty/raid setting ([DEC-023](decisions.md#roadmap-decisions)): custom sect naming, philosophies (such as righteous, pragmatic or unorthodox, scholarly, reclusive), martial focus, and starting scenarios for peaceful growth, survival, and rival competition ([DEC-006](decisions.md#vision-decisions), [DEC-016](decisions.md#vision-decisions)); seasonal and stability difficulty tuning ([DEC-011](decisions.md#vision-decisions)) and peaceful and low-raid options ([DEC-005](decisions.md#vision-decisions)); completes all five Vision pillars and the full *wuxia*-to-*xianxia* climb end-to-end ([DEC-025](decisions.md#roadmap-decisions), [DEC-027](decisions.md#roadmap-decisions)). | Phase 1 (`v0.1.0`–`v0.6.0`) & Phase 2 (`v0.7.0`–`v0.11.0`) complete | Planned |

---

## Out of Scope

Excluded from this roadmap per [docs/vision.md — Out of Scope](vision.md#out-of-scope): first-person character inhabitation and eye-level-only visual detail, multiplayer and online features, an authored story campaign, and controller support or platforms other than Windows PC ([DEC-008](decisions.md#vision-decisions), [DEC-009](decisions.md#vision-decisions), [DEC-017](decisions.md#vision-decisions), [ART-RULE-002](decisions.md#art-sourcing-rules)).

---

## Open Questions

None. Ordering among `P2-1`–`P2-5` (`v0.7.0`–`v0.11.0`) stays open by design until Phase 1 updates are further developed ([DEC-021](decisions.md#roadmap-decisions)).