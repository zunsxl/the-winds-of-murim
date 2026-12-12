# The Winds of Murim — Vision

> **Status:** Approved ([DEC-084](decisions.md#open-world-pivot-decisions-v020)–[DEC-095](decisions.md#open-world-pivot-decisions-v020); supersedes pre-pivot [DEC-018](decisions.md#vision-decisions))
> **Title:** *The Winds of Murim* ([DEC-009](decisions.md#vision-decisions))
> **Target platform:** PC (Windows), mouse-and-keyboard ([DEC-009](decisions.md#vision-decisions), [DEC-095](decisions.md#open-world-pivot-decisions-v020))
> **World Atlas:** [Yunchuan — The River That Climbs](references/Yunchuan-Map.png) ([DEC-087](decisions.md#open-world-pivot-decisions-v020))
> **Decision log:** [docs/decisions.md](decisions.md)

## Pitch

*The Winds of Murim* is a single-player, third-person open-world exploratory sandbox set in an original *murim* / *wuxia* / *xuanhuan* world. It pairs the grounded historical-China martial-world atmosphere of *Where Winds Meet* and the original *Radiant Celestial Courts* visual arc with the living, systemic open-world freedom of *Grand Theft Auto 6* and *Cyberpunk 2077*. You inhabit a single martial artist in third person—exploring dense cities where every building can be entered, riding riverboats and rooftops, building a name through martial combat and *Jianghu* factions, and cultivating from mortal streets up into radiant celestial realms ([DEC-084](decisions.md#open-world-pivot-decisions-v020), [DEC-085](decisions.md#open-world-pivot-decisions-v020), [DEC-086](decisions.md#open-world-pivot-decisions-v020), [ART-RULE-001](decisions.md#art-sourcing-rules), [DEC-029](decisions.md#art-direction-decisions)).

## Core Identity

- **Systemic living-world sandbox first.** Emergent *Jianghu* life—bustling cities, competing factions, law and bounty escalation, dynamic street encounters, hustles, and open-ended exploration—drives play, supported by a lean overarching thread rather than a heavily scripted linear campaign ([DEC-084](decisions.md#open-world-pivot-decisions-v020)).
- **Single third-person protagonist with selectable origins.** You directly control one martial artist from a third-person over-the-shoulder perspective. The long-term protagonist design is a customizable character with selectable *Murim* origins/lifepaths (starting from a locked hero archetype in early milestones and expanding to full customization later) ([DEC-085](decisions.md#open-world-pivot-decisions-v020)).
- **From grounded streets to radiant heavens.** Early play lives in weathered river ports, canal markets, timber teahouses, and mortal steel. As you cultivate across classical realms, your power and the places you can reach ascend into overt *xuanhuan* spectacle and suspended pale-stone *Radiant Celestial Courts* ([DEC-001](decisions.md#vision-decisions), [DEC-010](decisions.md#vision-decisions), [DEC-086](decisions.md#open-world-pivot-decisions-v020), [DEC-029](decisions.md#art-direction-decisions)).

## Setting

- **An original, fictional martial world.** The *Murim* is our own invention. It draws on the look and atmosphere of the historical-China martial world seen in *Where Winds Meet*, with zero real dynasties, historical figures, real-world places, or external game IP ([DEC-016](decisions.md#vision-decisions), [ART-RULE-001](decisions.md#art-sourcing-rules)).
- **High cultivation is woven into the world.** Spiritual veins, spirit stones, alchemy, talismans, classical multi-stage cultivation realms, breakthroughs, and heavenly tribulations sit naturally alongside grounded martial society ([DEC-001](decisions.md#vision-decisions), [DEC-086](decisions.md#open-world-pivot-decisions-v020)).
- **Classical *xianxia* / *xuanhuan* climb.** You progress through **7–9 cultivation realms**, each with **four sub-stages: Early, Mid, Late, and Peak**. Along the way, you pursue closed-door breakthroughs, face tribulations, and discover and master martial manuals across cities, sects, and hidden landmarks ([DEC-086](decisions.md#open-world-pivot-decisions-v020)).

## The World of Yunchuan

The game takes place across **Yunchuan ("The River That Climbs")**—a single seamless continent of **21 named locations** spanning coastal deltas, river valleys, terraced paddies, bamboo foothills, arid mesas, karst spires, and alpine peaks ([docs/references/Yunchuan-Map.png](references/Yunchuan-Map.png), [DEC-087](decisions.md#open-world-pivot-decisions-v020)):

- **Cities (3):** **Shuangjin** (eastern twin-ford river port city—the first region built in full), **Lantern Ward** (harbor/estuary city directly across the delta mouth from Shuangjin), and **Danyang** (grand walled inland capital).
- **Sect Seats (4):** **Snowmelt Abbey** (northern alpine peaks), **Redleaf Hall** (northeastern autumn waterfall cliffs), **Cloudstep Hall** (western karst spires and sky-bridges), and **Sunken Court** (southwestern sunken chasm).
- **Towns (7):** **Saltwind Fort**, **Mulebell**, **Bellwater**, **Peach Vale**, **Plum Ferry**, **Goldrice**, and **Reedmere**.
- **Landmarks (6):** **Rime Peak**, **Heaven's Lock**, **Foxglove Wood**, **Thread Pass**, **Mirror Pools**, and **Widow's Span**.
- **Home Valley (1):** The unsettled eastern-foothill basin between Danyang and Reedmere established in `v0.1.0`–`v0.1.6`, integrated directly into the wider Yunchuan world ([DEC-087](decisions.md#open-world-pivot-decisions-v020)).
- **Radiant Celestial Courts:** Suspended pale-stone pavilion courts ascending above the mortal lands of Yunchuan for high-realm cultivators ([DEC-010](decisions.md#vision-decisions), [DEC-029](decisions.md#art-direction-decisions), [DEC-086](decisions.md#open-world-pivot-decisions-v020)).

## Art Target

- **Very similar to *Where Winds Meet* at third-person eye level.** Grounded environments, architecture, furnished interiors, clothing, lighting, and atmosphere target a visual quality very similar to *Where Winds Meet*, judged from the active third-person over-the-shoulder camera (`2–6 m` framing), inside seamless walk-in interiors, and across sweeping vistas ([ART-RULE-001](decisions.md#art-sourcing-rules), [ART-RULE-002](decisions.md#art-sourcing-rules), [DEC-093](decisions.md#open-world-pivot-decisions-v020)).
- **Original assets and designs only.** Every shipping asset is made for this project or properly licensed for commercial use. Nothing is extracted, copied, or traced from *Where Winds Meet* or any other game; reference boards and maps stay reference ([ART-RULE-001](decisions.md#art-sourcing-rules), [ART-RULE-003](decisions.md#art-sourcing-rules)).
- **Original celestial direction (*Radiant Celestial Courts*).** High-realm *xuanhuan* / celestial architecture, formations, and sky phenomena follow our original *Radiant Celestial Courts* direction defined in [docs/art-direction.md](art-direction.md) ([ART-RULE-004](decisions.md#art-sourcing-rules), [DEC-029](decisions.md#art-direction-decisions)).
- **Scalable presentation.** Quality settings scale cleanly across hardware tiers—keeping a low-end preset playable on mid-range PCs while letting high-end and flagship PCs push maximum atmospheric, lighting, interior, and crowd density ([DEC-094](decisions.md#open-world-pivot-decisions-v020)).

## Gameplay Pillars

### 1. Seamless Living World & 100% Enterable Architecture

Cities and towns are built to be inhabited at street, interior, and rooftop level ([DEC-088](decisions.md#open-world-pivot-decisions-v020), [DEC-089](decisions.md#open-world-pivot-decisions-v020)):

- **Zero-loading walk-in interiors everywhere.** Every standing building—from grand guildhalls, multi-story teahouses, and harbor shrines to canal-side merchant shophouses and courtyard residences—can be entered seamlessly with working doors, stairs, balconies, and lived-in furnishings.
- **Vertical city craft.** Connected rooftops, eaves, bridges, docks, and generous interior clearances support seamless exploration, *qinggong* parkour, and indoor combat alike.

### 2. Kinetic *Murim* Traversal & Mobility

Moving through Yunchuan escalates alongside your martial stature ([DEC-091](decisions.md#open-world-pivot-decisions-v020)):

- **Grounded *qinggong*:** Fluid rooftop leaps, wall-runs, vaulting, swimming, and gliding across canals and terraced alleys.
- **Mounts & waterways:** Horses (and later spirit beasts) on roads and mountain passes, plus drivable riverboats and sampans navigating Shuangjin's harbors and *The River That Climbs*.
- **High-realm flight:** Sword flight and celestial traversal opening the high cliffs and suspended *Radiant Celestial Courts*.

### 3. Precision *Wuxia* → *Xuanhuan* Combat *(Tentative — Tunable)*

- **Grounded martial foundation:** Responsive mouse-and-keyboard third-person combat centered on light/heavy chains, timed deflection/parry and dodge, posture/qi-break finishers, and distinct weapon styles (such as sword, saber, spear, twin blades, and unarmed palm) ([DEC-091](decisions.md#open-world-pivot-decisions-v020)).
- **Escalating cultivation arts:** Slotted martial and *xuanhuan* techniques grow from grounded qi strikes into flying-sword arrays, spirit relics, and radiant realm skills as you advance along the classical 7–9 cultivation realm ladder ([DEC-086](decisions.md#open-world-pivot-decisions-v020), [DEC-091](decisions.md#open-world-pivot-decisions-v020)).
- **Non-permadeath open-world stakes:** Defeat in combat leads to infirmary/apothecary recovery (losing silver/consumables or incurring recoverable internal injury), while surrender or defeat to city constables leads to lockup, bail, or jailbreak ([DEC-086](decisions.md#open-world-pivot-decisions-v020)).

### 4. Living *Jianghu* Sandbox: Dual Heat, Factions, Hustles & Sect Ranks

- **Dual law & vendetta pressure:** Imperial *Yamen* constables enforce order inside cities like Shuangjin, Lantern Ward, and Danyang, while rival sects and *Jianghu* bounty hunters pursue you across the wilds when you build infamy or cross factions ([DEC-091](decisions.md#open-world-pivot-decisions-v020)).
- **Factions, hustles & dynamic encounters:** Dynamic standing with the four Sect Seats, port syndicates, merchant guilds, and Imperial authorities; bounty boards, river smuggling and escort jobs, street duels, teahouse rumors, martial tournaments, secret-manual hunts, and ambient civilian activities ([DEC-091](decisions.md#open-world-pivot-decisions-v020)).
- **Sect & syndicate ranks *(tentative — revisit later)*:** Join and climb existing sects or port syndicates, earning rank privileges and managing a local branch office through faction progression. Broader custom-business ownership or personal stronghold construction in Home Valley is intentionally parked to revisit later ([DEC-091](decisions.md#open-world-pivot-decisions-v020)).

### 5. Living World Rhythm & Seasons

- **Real-time open-world day and night:** Time flows continuously at a natural open-world pace (roughly 24–48 real minutes per day) with dynamic Dawn, Day, Dusk, and Night lighting and NPC daily schedules ([DEC-092](decisions.md#open-world-pivot-decisions-v020)).
- **Dynamic weather & four seasons:** Clear skies, mist, rain, and snow shift across four seasons with regional climate bias (such as snowy northern peaks and arid northwestern mesas). Rest, meditation, and closed-door cultivation breakthroughs let you skip hours, days, or seasons cleanly—without forced mortal aging or strategy speed controls ([DEC-092](decisions.md#open-world-pivot-decisions-v020)).

## Out of Scope / Deferred

Adding or re-opening any of these requires an explicit owner decision recorded in [docs/decisions.md](decisions.md):

- **Top-down overseer / RTS / city-builder management mode:** Retired from core gameplay in favor of single-character third-person play ([DEC-084](decisions.md#open-world-pivot-decisions-v020)).
- **Multiplayer and online features (for now):** The game is single-player through open-world foundation development; co-op or multiplayer remains a very far-future option only, with zero networking scope today ([DEC-095](decisions.md#open-world-pivot-decisions-v020)).
- **Controller support and non-Windows platforms (for now):** Mouse-and-keyboard on Windows PC remains the target ([DEC-009](decisions.md#vision-decisions), [DEC-095](decisions.md#open-world-pivot-decisions-v020)).
- **Heavily voiced linear story campaign:** Emergent sandbox life and modular faction/world threads take priority over a linear cinematic campaign ([DEC-084](decisions.md#open-world-pivot-decisions-v020)).
- **Audio & dialogue delivery model:** Intentionally deferred (`TBD`) until those systems enter active scoping ([DEC-091](decisions.md#open-world-pivot-decisions-v020)).
- **Owned custom enterprises & Home Valley custom sect-building:** Explicitly parked to revisit after core Shuangjin gameplay loops are proven ([DEC-091](decisions.md#open-world-pivot-decisions-v020)).

## Open Questions

- **Audio & dialogue delivery (`TBD`):** Deferred per [DEC-091](decisions.md#open-world-pivot-decisions-v020).
- **Exact classical 7–9 cultivation realm names & sub-stage tuning:** Deferred until the Cultivation milestone enters spec ([DEC-086](decisions.md#open-world-pivot-decisions-v020)).
- **Combat feel iteration & broader organization/business management revisit:** Combat style ([DEC-091](decisions.md#open-world-pivot-decisions-v020)) and existing-faction branch management ([DEC-091](decisions.md#open-world-pivot-decisions-v020)) are approved as tentative starting directions and may be refined once playable in Shuangjin.
