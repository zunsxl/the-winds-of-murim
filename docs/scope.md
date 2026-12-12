# The Winds of Murim — Roadmap

> **Status:** Approved ([DEC-089](decisions.md#open-world-pivot-decisions-v020), [DEC-090](decisions.md#open-world-pivot-decisions-v020); supersedes pre-pivot [DEC-028](decisions.md#roadmap-decisions))
> **Title:** *The Winds of Murim* ([DEC-009](decisions.md#vision-decisions))
> **Target platform:** PC (Windows), mouse-and-keyboard ([DEC-009](decisions.md#vision-decisions), [DEC-095](decisions.md#open-world-pivot-decisions-v020))
> **Vision:** [docs/vision.md](vision.md)
> **Art Direction:** [docs/art-direction.md](art-direction.md)
> **World Atlas:** [docs/references/Yunchuan-Map.png](references/Yunchuan-Map.png)
> **Decision log:** [docs/decisions.md](decisions.md)

## How This Roadmap Works

- **Open-ended Shuangjin-blueprint development (no forced `v1.0.0` cutoff).** Rather than racing toward an artificial `v1.0.0` shipping box, development proceeds continuously in two phases: **Phase 1** builds a single port city—**Shuangjin**—completely and layers every core open-world gameplay system onto it until Shuangjin is a proven, repeatable living-city blueprint. **Phase 2** uses Shuangjin's architectural kits, interior templates, streaming patterns, and sandbox loops to expand seamlessly across the rest of the 21-location **Yunchuan** continent ([DEC-087](decisions.md#open-world-pivot-decisions-v020), [DEC-090](decisions.md#open-world-pivot-decisions-v020)).
- **`v0.1.6` preserved as completed foundation.** `v0.1.0`–`v0.1.6` remain shipped history establishing the natural environment (`Home Valley`), continuous day/night/weather/4-season lighting, UI aesthetic, and automated verification pipeline. The open-world pivot starts cleanly at **`v0.2.0`** ([DEC-089](decisions.md#open-world-pivot-decisions-v020)).
- **Visually observable, bounded milestones.** Every `v0.X.0` update delivers visible, inspectable behavior in the running build so its product spec (`docs/specs/vX.Y.Z.md`) and `ART-XXX` inventory stay concrete and player-facing, with `v0.X.Y` patches reserved for fixes, polish, and art remediation ([DEC-000](decisions.md#standing-rules), [DEC-090](decisions.md#open-world-pivot-decisions-v020)).
- **Tentative, freely reorderable sequence after `v0.2.0`.** `v0.2.0` (**Shuangjin Port City & Third-Person Foundation**) is locked as the immediate next milestone. Every subsequent milestone below represents the current tentative plan and may be reordered, split, or adjusted by the owner as development progresses ([DEC-089](decisions.md#open-world-pivot-decisions-v020), [DEC-090](decisions.md#open-world-pivot-decisions-v020)).
- **Specs hold the detail.** Each row defines player-facing goal, scope, and prerequisites. Exact mechanics, controls, edge cases, acceptance criteria, and `ART-XXX` inventories belong in `docs/specs/vX.Y.Z.md`, paired with technical contracts in `docs/specs/vX.Y.Z-technical-spec.md` ([DEC-000](decisions.md#standing-rules), [PROC-001](decisions.md#standing-rules)).
- **Default protagonist until customization milestone.** Early milestones run with a single default hero archetype; full protagonist customization and selectable *Murim* origins land in a later dedicated update ([DEC-085](decisions.md#open-world-pivot-decisions-v020)).

---

## Completed Foundation (`v0.1.x` — Shipped)

| Version | Title | Delivered Scope | Status |
|---|---|---|---|
| **`v0.1.0`–`v0.1.6`** | **World Atmosphere, Seasons & Pipeline Foundation (`Home Valley`)** | Grounded Jiangnan natural valley (`Home Valley`, `2.52 × 2.52 km`), meandering river and karst springhead, continuous Dawn/Day/Dusk/Night lighting, dynamic weather and 4 seasons, ink-and-paper UI shell, and autonomous art/verification pipelines. Preserved intact; `Home Valley` embeds into Yunchuan's eastern foothills ([DEC-087](decisions.md#open-world-pivot-decisions-v020), [DEC-089](decisions.md#open-world-pivot-decisions-v020)). | **Shipped (`v0.1.6`)** |

---

## Phase 1: Shuangjin Living-City Blueprint

Build **Shuangjin** in full first, then layer open-world mechanics onto it one milestone at a time until it serves as the proven blueprint for every future city and region in Yunchuan ([DEC-089](decisions.md#open-world-pivot-decisions-v020), [DEC-090](decisions.md#open-world-pivot-decisions-v020)). *Ordering after `v0.2.0` is tentative and reorderable.*

| Version | Title | One-Sentence Goal | Scope & Vision Mapping | Prerequisites | Status |
|---|---|---|---|---|---|
| **`v0.2.0`** | **Shuangjin Port City & Third-Person Foundation** | Walk through a fully built, 100% enterable and furnished **Shuangjin** river-port city from a third-person over-the-shoulder perspective across day, night, weather, and seasons. | Complete **Shuangjin Proper** (~`450 m × 550 m`, 6 grounded Song/Jiangnan districts: *Twin-Ford Wharves & Timber Docks*, *Canal Market & Arch Bridges*, *Guild & Maritime Customs Quarter*, *Lantern & Grand Teahouse Street*, *Terraced Residential Lanes*, and *Harbor Shrine & Signal Tower* with subtle celestial stonework); **Lantern Ward** across the delta channel as distant skyline vista; **100% seamless zero-loading walk-in interiors** (bespoke landmarks + varied modular furnished room archetypes) with *qinggong*-ready roofs and generous interior clearances; foundational **third-person over-the-shoulder walker/camera controller** (walk, run, jump, stairs, open doors—replacing top-down camera as default); real-time day/night clock with wait/rest skip; updated eye-level art bar and scalable quality tiers ([DEC-088](decisions.md#open-world-pivot-decisions-v020), [DEC-089](decisions.md#open-world-pivot-decisions-v020), [DEC-092](decisions.md#open-world-pivot-decisions-v020)–[DEC-094](decisions.md#open-world-pivot-decisions-v020)). | `v0.1.6` + Open-World Pivot Docs | **Next (Locked)** |
| **`v0.3.0`** *(Tentative)* | ***Qinggong* Traversal, Riverboats & Mounts** | Vault across Shuangjin's rooftops, skim its canals, steer sampans through the harbor, and ride mounts along the port roads with a third-person action HUD. | Grounded *qinggong* parkour (rooftop leaps, wall-run, ledge climbing, gliding, swimming); drivable riverboats/sampans in Shuangjin's harbor and canals; rideable mounts; redesigned sumi-ink third-person HUD with ink-wash minimap, compass, interaction prompts, and `F10` photo toggle ([DEC-091](decisions.md#open-world-pivot-decisions-v020), [DEC-093](decisions.md#open-world-pivot-decisions-v020)). | `v0.2.0` | Planned *(Tentative)* |
| **`v0.4.0`** *(Tentative)* | **Living Shuangjin: Crowds, Schedules & Daily Life** | Experience Shuangjin as a bustling inhabited port where merchants, dockhands, patrons, and wanderers live out day-and-night routines across streets, docks, and enterable interiors. | Ambient city crowds and daily NPC schedules across streets, wharves, shops, teahouses, and residences; basic NPC interaction and shop/rumor prompts; living indoor/outdoor lighting and day-night rhythm. *(Audio & dialogue delivery model intentionally deferred until scoped per [DEC-091](decisions.md#open-world-pivot-decisions-v020).)* | `v0.3.0` | Planned *(Tentative)* |
| **`v0.5.0`** *(Tentative)* | **Grounded *Wuxia* Combat & Martial Arts** | Fight street duels and martial encounters across alleys, docks, and interiors using deflection, weapon stances, posture breaks, and grounded *qi* techniques. | Precision *wuxia* third-person combat (mouse-driven light/heavy chains, timed parry/deflection, dodge, posture breaks, core grounded weapon styles, slotted martial techniques); enemy martial AI; non-permadeath infirmary defeat recovery ([DEC-086](decisions.md#open-world-pivot-decisions-v020), [DEC-091](decisions.md#open-world-pivot-decisions-v020)). *(Combat feel remains tunable as tested.)* | `v0.4.0` | Planned *(Tentative)* |
| **`v0.6.0`** *(Tentative)* | ***Jianghu* Sandbox: Dual Heat, Factions, Hustles & Sect Ranks** | Operate freely inside a reactive port sandbox with *Yamen* constables, *Jianghu* bounty hunters, faction reputation, street hustles, and sect/syndicate branch ranks. | Dual heat/law escalation (Imperial *Yamen* constables in city + *Jianghu* vendettas/bounty hunters + arrest/bail-or-jailbreak); faction standing with local port syndicates, guilds, and Imperial authorities; bounty boards, river smuggling/escort runs, teahouse rumors, and dynamic street encounters; joining existing factions and advancing branch ranks/perks ([DEC-086](decisions.md#open-world-pivot-decisions-v020), [DEC-091](decisions.md#open-world-pivot-decisions-v020)). **Completes Shuangjin as the repeatable living-city blueprint.** | `v0.5.0` | Planned *(Tentative)* |

---

## Phase 2: Yunchuan Regional Expansion & *Xuanhuan* Ascent *(Tentative / Open-Ended)*

Once Shuangjin proves the city architecture, interior craft, traversal, crowds, combat, and sandbox systems, apply that blueprint iteratively across the wider 21-location **Yunchuan** continent and high-realm *xuanhuan* systems ([DEC-087](decisions.md#open-world-pivot-decisions-v020), [DEC-090](decisions.md#open-world-pivot-decisions-v020)). *Slots below are tentative, reorderable, and may be subdivided into multiple regional milestones.*

| Tentative Slot | Title | One-Sentence Goal | Scope & Vision Mapping | Prerequisites | Status |
|---|---|---|---|---|---|
| **`P2-1`** | **Eastern Delta, Lantern Ward & Home Valley Link** | Sail or ride seamlessly from Shuangjin across the estuary to **Lantern Ward**, through Delta towns, and inland into **Home Valley**. | Fully enterable **Lantern Ward** across the channel; seamless overland and waterway expansion covering **Goldrice**, **Reedmere**, **Plum Ferry**, **Widow's Span**, and integrating existing **Home Valley** into the live Yunchuan world ([DEC-087](decisions.md#open-world-pivot-decisions-v020), [DEC-088](decisions.md#open-world-pivot-decisions-v020)). | Phase 1 Blueprint (`v0.6.0`) | Planned *(Tentative)* |
| **`P2-2`** | **Classical Cultivation Realms, Tribulations & Sword Flight** | Cultivate along a classical 7–9 sub-stage *xianxia*/*xuanhuan* ladder, survive breakthroughs and tribulations, and unlock overt *xuanhuan* arts and sword flight. | Classical 7–9 realm progression (Early/Mid/Late/Peak sub-stages, closed-door meditation time-skips, breakthroughs, heavenly tribulations); martial manual discovery, alchemy/pills, spirit relics, flying-sword combat arts, and sword flight ([DEC-001](decisions.md#vision-decisions), [DEC-086](decisions.md#open-world-pivot-decisions-v020), [DEC-091](decisions.md#open-world-pivot-decisions-v020), [DEC-092](decisions.md#open-world-pivot-decisions-v020)). | Phase 1 Blueprint (`v0.6.0`) | Planned *(Tentative)* |
| **`P2-3`** | **Heartland & Danyang Capital** | Explore Yunchuan's grand walled inland capital **Danyang** and the surrounding central river basin. | Enterable multi-district capital **Danyang** plus **Peach Vale**, **Bellwater**, **Mulebell**, **Foxglove Wood**, and **Heaven's Lock** dam/canal landmark; Imperial authority hubs and heartland faction politics ([DEC-087](decisions.md#open-world-pivot-decisions-v020), [DEC-088](decisions.md#open-world-pivot-decisions-v020)). | `P2-1` | Planned *(Tentative)* |
| **`P2-4`** | **Outer Biomes & The Four Sect Seats** | Journey to Yunchuan's alpine peaks, autumn waterfalls, arid mesas, and karst chasms to visit, join, or challenge the four great Sect Seats. | **Snowmelt Abbey** + **Rime Peak**, **Redleaf Hall**, **Cloudstep Hall** + **Thread Pass**, **Sunken Court** + **Mirror Pools**, and **Saltwind Fort**; regional climate bias across snow, autumn, desert, and karst biomes; sect-specific manuals and rank arcs ([DEC-087](decisions.md#open-world-pivot-decisions-v020), [DEC-091](decisions.md#open-world-pivot-decisions-v020), [DEC-092](decisions.md#open-world-pivot-decisions-v020)). *(May split into per-region updates.)* | `P2-1` / `P2-3` | Planned *(Tentative)* |
| **`P2-5`** | **Radiant Celestial Courts & High-Realm Ascent** | Ascend above mortal Yunchuan to explore and contest the suspended pale-stone *Radiant Celestial Courts*. | Suspended pale-stone pavilion courts, radiant gold/amber-jade formations, sky-splitting phenomena, and peak *xuanhuan* encounters ([DEC-010](decisions.md#vision-decisions), [DEC-029](decisions.md#art-direction-decisions), [ART-RULE-004](decisions.md#art-sourcing-rules), [DEC-086](decisions.md#open-world-pivot-decisions-v020)). | `P2-2` | Planned *(Tentative)* |
| **`P2-6`** | **Character Creator & Selectable *Murim* Origins** | Create a custom martial artist and begin with a chosen *Murim* origin/lifepath shaping starting gear, reputation hooks, and opening beats. | Full protagonist appearance/gender customization and selectable *Murim* origins/lifepaths replacing the early default hero archetype ([DEC-085](decisions.md#open-world-pivot-decisions-v020)). | Phase 1 Blueprint (`v0.6.0`) | Planned *(Tentative)* |

---

## Parked / Future Revisit Tracks

Items acknowledged by the owner for possible future milestones without committing them to the active sequence:

- **Audio & dialogue production track:** Deferred until scoped ([DEC-091](decisions.md#open-world-pivot-decisions-v020)).
- **Expanded organization/business management:** Owned city enterprises and custom stronghold development in **Home Valley**—parked to revisit after Shuangjin's faction-rank loop is tested ([DEC-091](decisions.md#open-world-pivot-decisions-v020)).
- **Optional co-op / multiplayer:** Very far-future post-foundation possibility only; zero networking scope in Phases 1–2 ([DEC-095](decisions.md#open-world-pivot-decisions-v020)).

---

## Out of Scope

Excluded per [docs/vision.md — Out of Scope / Deferred](vision.md#out-of-scope--deferred): top-down overseer/RTS management mode, multiplayer/networking during Phases 1–2, controller support and non-Windows platforms, and a heavily voiced linear cinematic campaign ([DEC-009](decisions.md#vision-decisions), [DEC-084](decisions.md#open-world-pivot-decisions-v020), [DEC-095](decisions.md#open-world-pivot-decisions-v020)).
