# World, Presentation, and NPC Cultivators

**Approved target expansion · [DEC-179](../decisions.md#cultivation-systems-expansion) (extending [DEC-178](../decisions.md#cultivation-baseline)) · 29 December 2026** · [Cultivation index](README.md) · [Cultivation baseline](../cultivation-baseline.md) · [Implementation goals](../proposals/cultivation-implementation.md) · [Vision](../vision.md) · [Roadmap](../scope.md) · [Art direction](../art-direction.md#9-three-stage-cultivation-language) · [NPC baseline](../npc-baseline.md) · [Flight baseline](../flight-baseline.md)

A cultivator does not climb in an empty room. Shuangjin's ferryman studies the wake each morning; Snowmelt Abbey's bearers carry injured pilgrims along alpine trails; a traveler concealing their realm slips past a customs guard until a rising bronze mantle gives their Body rank away. This document governs how cultivation meets Yunchuan's world, people, skies, interface, and visual language (`CUL-05`, `CUL-24`, `CUL-25`, `CUL-26`, `CUL-28`, `CUL-29`, `CUL-30`), alongside the four Sect Seats and future Vermillion Deep hooks.

**What binds.** Rules marked as locked follow [DEC-178](../decisions.md#cultivation-baseline), [DEC-179](../decisions.md#cultivation-systems-expansion), and standing world/art decisions ([DEC-164/167](../decisions.md#visual-production-contract), [DEC-166](../decisions.md#yunchuan-atlas), [DEC-168](../decisions.md#the-vermillion-deep), [DEC-169](../decisions.md#character-direction), [DEC-170](../decisions.md#flight-feel), [DEC-173](../decisions.md#playable-hero), [DEC-175](../decisions.md#roadmap-order), [ART-RULE-003](../decisions.md#art-sourcing-rules)). All numeric tables and thresholds are **trials** until adopted in paired P2-2 specs ([PROC-001](../decisions.md#standing-rules)). Under DEC-179, **new cultivation implementation code is paused after draft PR #129 until Phase 1 (`v0.4.0`–`v0.7.0`) ships.**

## 1. Yunchuan's Four Sect Seats and Unaffiliated Parity

[Vision](../vision.md#the-world-of-yunchuan) and [DEC-166](../decisions.md#yunchuan-atlas) establish four named Sect Seats across Yunchuan (`P2-4`), distinct from the three trading cities and the floating **Radiant Celestial Courts** above Rime Peak. Each Seat anchors a living cultivation tradition rooted in its terrain, daily craft, and architecture—without ever becoming a mandatory gate to immortality.

| Sect Seat | Region & signature sites | Method style(s) | Favored paths | Preferred Daos (from [Dao catalog](dao-and-domains.md)) | Ambient Qi & practical specialty |
|---|---|---|---|---|---|
| **Snowmelt Abbey** | Northern alpine peaks · *Hall of the First Thaw*, *Relief Court*, *Rescue Infirmary*, *Quiet Cells* | **Orthodox** | Soul, Body (disciplined rescue craft), Essence | Stillness, Water, Medicine/Alchemy | Rich alpine meltwater sanctuary; calm seclusion cells, herbal rehabilitation, and Dao Heart steadying before the Rime Peak ascent |
| **Redleaf Hall** | Northeastern autumn waterfall cliffs · *Falling Leaf Court*, *Folded Leaf Tower*, *Diagram Vault*, *Paper Ledge* | **Orthodox / Self-Reliant** | Body, Essence (martial application) | Fire, Saber, Calligraphy, Forging | Rich cliff-fall tempering grounds; sharp sparring discipline, liniment and bath preparations, and copied form lineages |
| **Cloudstep Hall** | Western karst spires & sky-bridges · *Hall of the Still Bowl*, *Listening Tooth*, *Rain Mirror*, *Echo Ledge* | **Orthodox** | Essence, Body (balance & lightness) | Wind, Sword, Water | Rich cloud-break karst nodes; ambient flow circulation, aerial poise, and premier Wind Riding / Sword Flight instruction |
| **Sunken Court** | Southwestern open limestone sinkhole · *Court of the Last Echo*, *Listening School*, *Water Clock*, *Lower Bath*, *West Infirmary* | **Unorthodox / Self-Reliant** | Soul, Body (acoustic & pressure conditioning) | Karma, Life & Death, Spear, Stillness (unorthodox readings) | Deep resonant chasm & hot-stone baths; echo-based perception training, unorthodox Soul disciplines, and quiet ties to buried southern waters |

### Unaffiliated parity and access rules

- **No exclusive path to Realm 9 (locked, DEC-178):** An unaffiliated traveler can begin, evolve methods through, and finish any of the three paths—including immortality and Unity—without ever joining a sect. Public practice courts (such as Shuangjin's Martial Hall), wandering teachers, trade guilds, apothecaries, and wild natural nodes provide reachable equivalents for every tier.
- **Non-member access to the Seats:** Even without formal membership, a traveler can earn access to a Seat's outer courts, infirmary, archive rubbings, bathing terraces, rich Ambient Qi nodes ([Alchemy and Resources](alchemy-and-resources.md)), or outer trials through **earned favor, escorts/errands, trade, or patronage**.
- **Scope boundary for faction joining:** Formal sect membership, internal ranks, and branch management remain tentative and belong to `v0.7.0` (trial sect ranks) and `P2-4` ([Vision](../vision.md#4-life-in-the-jianghu), [Roadmap](../scope.md)). P2-2 treats the Seats as cultivation traditions and world hubs without requiring a faction-management layer.

## 2. Perception, Active Rank Sensing, and Concealment (`CUL-24`)

Nobody wears a floating level badge in Yunchuan. Everyone—player and NPC alike—maintains a separation between a cultivator's **true rank** on each path and what observers **believe**.

### Three sources of rank estimates

| Evidence source | How it forms | Reliability & presentation |
|---|---|---|
| **Observed deeds** | Witnessing an unmistakable act on a specific path (bracing a failing beam, casting Fireball IV, projecting a Domain, facing a tribulation) | High certainty for **that path only**; leaves the other two paths unknown. |
| **Active Sensing** | Reading a nearby cultivator's active presence using Soul strength and a learned Perception/Sensing art | Medium to high certainty within range, **path-specific**, and **fallible** against concealment or dormant paths. |
| **Hearsay** | Word carried from another witness (from `v0.7.0` reputation rules, never an NPC-to-NPC gossip network about other NPCs in P2-2) | Low certainty; explicitly labeled as hearsay and weakens with distance. |

### Active sensing vs. concealment rules

1. **Without active arts, deeds alone speak.** An observer without a Sensing art judges others strictly from visible bearing, witnessed deeds, and hearsay. Two witnesses in Shuangjin may honestly hold different estimates of Hua Yan until both watch her perform the same feat (`C07`).
2. **Active Perception / Sensing arts.** Soul strength naturally sharpens awareness; learning a Perception/Sensing art lets a cultivator actively read a nearby target's **active presence** on Body (posture, breath, tensile density), Essence (meridian circulation and ambient draw), or Soul (spiritual pressure). Sensing is clearer against weaker targets and harder against equal or stronger ones. A dormant path with no active circulation or recent feat yields little signal.
3. **Learned Concealment arts.** A cultivator may learn a Concealment art to either **mask their active presence** (reading as Untrained/ordinary) or **project a plausible lower stage** (such as hiding Body 6 behind Body 2).
   - Concealment hides **rank only**; the person's face, voice, and identity remain visible.
   - Sustaining active concealment draws a light reserve upkeep on the path used to maintain it (or breaks immediately when the cultivator unleashes an art exceeding the masked stage).
   - **Public feats override concealment immediately** for every witness with line of sight—revealing *only* the path used in that feat.
4. **Never present an estimate as fact.** The player sees exact personal numbers for Hua Yan. For every other cultivator, the interface displays only the player's justified estimate and its basis (`Observed`, `Sensed`, `Hearsay`, or `Unknown`). No NPC reads minds.

### Trial sensing and concealment parameters *(trial)*

| Parameter | Trial starting value | Notes |
|---|---|---|
| Passive deed recognition range | `25 m` daylight / `10 m` unlit night | Matches [NPC baseline](../npc-baseline.md#starting-values) witness distance |
| Active Sensing scan range | `12 m` base, scaling up to `35 m` with Soul realm | Requires clear line of sight or unblocked presence |
| Clean sensing read threshold | Observer Soul Strength `>= 1.25×` target's concealment resistance | Within `0.85×–1.25×` yields a blurred band (±1 realm); below `0.85×` reads as `Unclear` or accepts the projected stage |
| Concealment break trigger | Executing any technique, mantle, or Domain above the projected stage | Updates all witnesses' estimates for that path at once |

## 3. Autonomous NPC Cultivators (`CUL-25`)

**Confirmed for P2-2 (DEC-179).** This resolves the open scope decision in [implementation goals](../proposals/cultivation-implementation.md#settled-decisions-dec-179-and-remaining-spec-items): autonomous NPC cultivation is in scope for P2-2, extending the proposed [NPC baseline](../npc-baseline.md) when the paired P2-2 specs are adopted.

### Phased rollout across Yunchuan

- **P2-2 starting circle (Shuangjin):** Begin with a small, named circle of Shuangjin residents drawn from the city's working life—such as a **wharf ferryman / lighter pilot** (`D1`, studying Water), the **Martial Hall instructor** (`D4`, refining Body), a **craft smith / mender** (Forging & Body), and a **Harbor Shrine attendant** (`D6`, practicing Soul & Stillness). Most of Shuangjin's ~250 residents remain non-cultivators; among those who cultivate, almost all pursue a single path, and triple cultivators remain rarer than immortals.
- **P2-3 / P2-4 expansion:** Extend the same deterministic background records to named cultivators in Lantern Ward, Danyang, regional towns, and the four Sect Seats.

### Strict parity and world invariants

1. **Identical rules, zero cheating (`C07`, `C11`).** Every cultivating NPC runs on the exact same `MurimCore` model as Hua Yan: identical 10-session stages, 1×/2×/3× multi-path costs, material needs, Dao depth evidence, Realm 4/7/9 Dao gates and tribulations, foundation grades, injuries, rehabilitation times, and Soul Essence seclusion rates.
2. **Zero player scaling.** NPCs never rubber-band up to match the player and never stall waiting for the player. A Shuangjin ferryman who studies the river for years can reach Realm 4 or even immortality ahead of Hua Yan while she spends weeks in seclusion or travels inland.
3. **Shared scarce harvests.** NPC cultivators draw from the same seasonal harvests and apothecary stocks ([Alchemy and Resources](alchemy-and-resources.md)). If an acquaintance harvests a rare herb first, the player pivots to trade, travel, waiting a season, or a slower substitute.
4. **Routine & offscreen determinism.** NPC cultivation steps slot into the seven-part day and offscreen clock simulation of [NPC baseline](../npc-baseline.md#their-day). Skipping six hours or four days of seclusion advances each cultivating NPC's sessions, recovery, injuries, and scheduled trials deterministically from the world clock and seed—never teleporting an NPC inside the player's view.
5. **Non-lethal resident invariant (locked across combat & tribulations).** Settled Yunchuan residents—including cultivating residents, constables, and sect elders—may be beaten, injured, eroded, or incapacitated, and are **never killed** (including by a nearby Heavenly Tribulation, Intruder Escalation, Pill Tribulation, or Dark Soul art). Only one-off hostile visitors (bandits, bounty hunters, hired blades) and non-resident monsters can die.
6. **Hard scope exclusions preserved:** No dedicated story rivals, no nemesis scaling, no NPC-to-NPC rumor network spreading news about other NPCs, and no identity disguises.

## 4. Cultivation, Movement, and Sword Flight (`CUL-26`)

Cultivation opens the sky in stages while preserving grounded footwork, [flight feel](../flight-feel.md) ([DEC-170](../decisions.md#flight-feel)), and [flight baseline](../flight-baseline.md) rules.

| Mobility stage | Milestone / gate | Path requirement | Energy source | Failure / empty behavior |
|---|---|---|---|---|
| **On foot** | `v0.3.0` | None | None | Grounded walk/jog/sprint (`1.4 / 3.8 / 5.9 m/s`) |
| **Light Step (*qinggong*)** | `v0.5.0` | None (learned martial lightness) | Step count (2 air steps + 4:1 glide) | Resets on solid ground or wall-run |
| **Wind Riding** | `P2-2` · **Realm 4** *(locked gate)* | **Any one path** at Realm 4 + learned technique | Height & momentum (8:1 glide, 10:1 water/grain skim, dive up to 30 m/s) | Nose tips gently into speed below 14 m/s; never stalls or drops dead |
| **Sword Flight** | `P2-2` · **Realm 7** *(locked gate)* | **Any one path** at Realm 7 + learned technique | **Blade-stored flight charge** *(DEC-179, replaces raw qi)* | Empty charge disables fast flight (28 m/s) and climb (5 m/s); **free level cruise (18 m/s), safe descent, and Courts rising-petal crossing remain available** |

### Locked flight-integration rules (DEC-179)

- **Blade-stored flight charge equalizes all three paths (`C09`).** Storing the flight charge inside the blade rather than draining Essence ensures Body, Essence, and Soul specialists share identical aerial reach without creating a cross-path fuel exception. The charge refills steadily during level cruise and faster on solid ground.
- **Keep every earlier stage underfoot.** Learning Wind Riding or Sword Flight never replaces Light Step or grounded running. Being struck in the air dismisses the blade and transitions cleanly into a glide—never lethal falling.
- **Weightless-leap feel & camera preserved (`DEC-170`).** ~0.6 s apex hang on leaps/steps, mouse pitch+yaw steering, level horizon, fixed `75°` FOV (no lens widening with speed), `2–6 m` camera envelope, no invisible region permits (restricted airspace draws Yamen/sect responses from `v0.7.0`, never an arbitrary drop).
- **Radiant Celestial Courts crossing (`P2-5`).** The 480 m rising-petal lane above Rime Peak remains crossable even on an empty blade charge; every other continental site stays reachable on foot.
- **Body speed alignment (`CUL-12`).** Permanent Body gains raise explosive burst acceleration, leap reach, and carry stability while **soft-capping top street sprint speed** ([Combat Arts and Synergy](combat-arts-and-synergy.md)) so Shuangjin's lanes, stairs, doors, and `HeroMovement.json` ceilings (`670 cm/s` max sprint) stay controllable and never break ground or air control.
- **Open items for paired P2-2 specs:**
  - **Keybind resolution:** [Flight baseline](../flight-baseline.md#controls) proposes `Q` to summon/leave the sword, which conflicts with `v0.3.0`'s `IMC_Hero` binding of `Q` to shoulder swap. The paired P2-2 spec must assign a conflict-free summon bind (or rebinding support).
  - **Spirit Mounts:** Retained in [Vision](../vision.md#2-travel-and-cultivation) and deferred to a dedicated study after Sword Flight ships.

## 5. Three-Stage Visual Language: Earlier Xuanhuan Spectacle (`CUL-29`)

**DEC-179 updates [art-direction.md §9](../art-direction.md#9-three-stage-cultivation-language)** so players experience unmistakable *xuanhuan* martial splendor by the mid-early realms rather than waiting until immortality—while preserving Yunchuan's grounded world identity and combat legibility.

| Visual tier | Realm band *(DEC-179)* | Visual vocabulary | Path signatures | Explicitly excluded |
|---|---|---|---|---|
| **Tier 1 · Grounded *Wuxia*** | **Realms 1–2** | Physical world response only: kicked dust, snapping sleeves, wind streaks, rippling puddles, blade sparks, taut posture, visible labored breath | Body: grounded power & breath; Essence: flickering lamps, drawn dew, subtle air current; Soul: eerie stillness, undisturbed puddles/cloth | **No continuous glowing aura**, no floating runes, no neon outlines |
| **Tier 2 · Visible *Xuanhuan* Combat** | **Realms 3–4+** | Clear supernatural spectacle enters live combat & rituals: localized **amber-jade** inscriptions on stone/bronze, visible **qi shrouds and shaped elemental armor/constructs**, **glowing resonance halos / Qi Siphon rings**, hardened metallic body mantles, crisp **Domain perimeters** | Body: rising bronze forearm/torso ridges & hardened war-mantle; Essence: visible qi shroud, steered fire/water forms & swirling ambient draw; Soul: pressure distortion ripples, phantom silhouettes that fail to bend reeds or wet stone | Opaque full-screen particle noise that hides weapon hands, footsteps, or exits |
| **Tier 3 · Celestial *Xuanhuan*** | **Realms 7–9** | **Organized celestial gold geometry** with amber-jade continuity: sky-splitting 6- and 9-wave Heavenly Tribulations, localized spatial tension, air-standing rings, and **Garden of Immortals** harmony (warm ivory stone, sage roof tile, dusty pink peach blossom, aged gold trim) | Body: indestructible radiant war-mantle & shockwave anchoring; Essence: sweeping storm-scale elemental geometry; Soul: crystalline mind-palace resonance & multi-anchor harmony | **Cosmic-ink vapor, constellation-covered dark crags** ([ART-RULE-004](../decisions.md#art-sourcing-rules)), constant blinding bloom/glitter |

### Mandatory readability and ownership invariants (`C10`, `C17`, `C38`)

1. **Readability before spectacle (`DEC-167`, [visual fidelity](../visual-fidelity.md)).** Across Realms 1–9, on **both Epic `2560×1440` and Low `1920×1080`** ([DEC-161](../decisions.md#performance-requirements)), at the `2–6 m` shoulder camera, with **normal and reduced effects**, sound off, and both pale and dark cloth:
   - Doorways, stairs, and escape exits remain immediately readable.
   - Attack windups, weapon hands, leading feet, and parry/evade windows remain clear.
   - Every **Dao Domain** marks its boundary, flow direction, and threatened zone before resolving.
   - Every **Phantom Art** preserves at least one physical clue (undisturbed puddle, bending plank, unbent reed screen, planted foot) even at Unity.
   - Fatigue tiers (`Visible`, `Labored`, `Severe`, `Exhausted`) read physically on the body posture and breath.
2. **Dark-doorway exposure check.** Any bright Realm 3–9 manifestation crossing a shaded threshold or dark interior doorway must pass `visual-fidelity.md` shelter and adaptation checks—no blown-out exposure pumping, no crushed silhouettes, no lingering trails hiding the next attack.
3. **Hua Yan costume lock (`DEC-173`) & art ownership (`PROC-003/004`).** Hua Yan's `v0.3.0` outfit, jewelry, hair ornaments, sandals, and base textures remain **locked unchanged**. Body mantles and refinement visuals layer temporarily over the rig without permanently replacing her costume. The **Character Artist** owns body transformations and fatigue poses; the **Technical Artist** owns environmental, qi, Domain, and tribulation effects (`PROC-003`). Independent blind art review (`PROC-004`) is required before locking any current visual baseline.

## 6. Vermillion Deep Hooks (`DEC-168`)

Far south of Lantern Ward lies [the Vermillion Deep](../atlas/south/README.md)—the fully submerged civilization of **non-humanoid sea demons** under the approved **Hollow Sun** visual direction ([DEC-168](../decisions.md#the-vermillion-deep)). Its proposed geography sketches five submerged regions (*The High Straits*, *The Red Gardens*, *The Nine Forges*, *The Sea of Echoes*, *The Wandering Courts*) around *Mingdu*.

Cultivation design reserves **three strictly non-binding future hooks** for high-realm (`Realms 5–9`) cross-regional content:

- **Body tempering essences (`The Nine Forges` hook):** Abyssal thermal minerals and sea-demon tempering essences harvested or traded via Lantern Ward as rare high-grade additives for Body medicinal baths and Realm 6–9 hardening ([Alchemy and Resources](alchemy-and-resources.md)).
- **Abyssal Echoes & Echo Vessels (`The Sea of Echoes` hook):** Deep acoustic silt patterns and lingering sea-demon battle remnants usable for Soul study and **Echo Vessels** ([Combat Arts and Synergy](combat-arts-and-synergy.md))—resonating thematically with Sunken Court's chasm acoustics without violating settled-resident protections.
- **Deep pressure condensates:** Extreme-depth Essence materials offering rare high-tier catalyst options for late-realm brewing or method evolution.

**Hard DEC-168 & DEC-178 Gates:**
- All sea-demon **species, anatomy beyond non-humanoid, territories, social roles, and underwater traversal/combat rules remain UNDECIDED** and gated on separate owner approval under [DEC-168](../decisions.md#the-vermillion-deep). Do not invent or lock sea-demon species or societies in cultivation specs.
- Under [DEC-178](../decisions.md#cultivation-baseline), **no human cultivation path or Realm 9 ascent may require Vermillion Deep materials**; continental Yunchuan always provides complete renewable routes.

## 7. Interface, Persistence, and Verification (`CUL-05`, `CUL-28`, `CUL-30`)

### Interface design (`CUL-28`)

Follow the approved **sumi-ink lacquer (`#1E1C1A`) and Song xuan-paper** HUD/modal aesthetic (`Kaisei Tokumin` display + `Source Sans 3` body, restrained cinnabar accents, non-color/non-sound accessibility cues; [art-direction.md §11](../art-direction.md#11-interface-appearance)).

| Surface | Context | Required disclosures | Forbidden elements |
|---|---|---|---|
| **Seclusion & Cultivation Ledger** | Safe seclusion / review modal | **Three paths side-by-side**: rank/stage, active method (grade, style, evolution milestone, re-attunement status), reserve & recovery rate, **Foundation Quality forecast** (`Flawed`/`Solid`/`Flawless`), **Dao Heart stability**, **stagnation & diminishing returns**, injuries (`Minor Strain`/`Severe Injury`), remaining stage sessions & breakthrough prerequisites, Dao gate proofs, elapsed world time, expiring commitments, and **per-path beside combined session/material totals** | Never show a summed power level or composite character rank; never hide stagnation, backlash, or expiring-commitment warnings |
| **Dao Record** | Seclusion & portable journal | Remembered world moments (with place/cause), chosen **Orthodox / Unorthodox** readings, practical proofs recorded **per path & depth**, Unity polarity pairs, open test hints (kept visible outside meditation), and missing Essence breadth comparisons | Never erase a memory on failed revision; never require color alone to read depth |
| **Live World / Combat HUD** | Minimal strip fading during calm travel | Active art cost & sustained drain rate, Blood fatigue tier, 3-stage **Soul Erosion** tier (`Rattled` / `Fractured Focus` / `Vulnerable Mind`), blade flight charge when airborne, and urgent warnings (backlash risk, Domain boundary rule, incoming tribulation wave) | Never obscure the weapon hand, leading foot, opponent telegraph, or doorway; never auto-substitute a lower skill tier silently |
| **Target Inspection** | Observing another cultivator | Per-path rank **estimate** paired with source tag (`Observed`, `Sensed`, `Hearsay`, `Unknown`) | Never display true rank as ground truth for another character |

*Explicit UI deferral (`DEC-179`):* The exact interactive screen layout and minigame/board mechanics for **meditation memory-linking (`CUL-08`)** and **Essence breadth comparison drills (`CUL-09`)** are intentionally deferred to the paired P2-2 product and UI specs.

### Persistence boundaries (`CUL-05`)

Draft PR #129 already ships versioned, CRC-32-checksummed deterministic save/restore (`UMurimCultivationSaveGame` + `FMurimCultivationState`) covering ranks, sessions, deepest demonstration, reserves, injuries, active trials, and [methods with their residue](../specs/p2-2-cultivation-methods.md). Future P2-2 paired specs extend this versioned schema additively to preserve:

- Active method ID, grade, style, evolution milestones, and re-attunement progress per path;
- Per-realm Foundation Quality grades (`Flawed`/`Solid`/`Flawless`), Dao Heart stability, stagnation/impurity levels, pill diminishing-return counters, and combat Soul Erosion;
- Remembered Dao moments, Orthodox/Unorthodox interpretations, per-path demonstrated depths, completed Essence breadth comparisons, and synthesized Daos;
- Learned techniques, 3-phase mastery progress, active Echo Vessels, witnesses, per-NPC rank estimates, and autonomous Shuangjin/Yunchuan NPC cultivator states;
- Active seclusion plans, live Pill Tribulations, active breakthrough/Heavenly Tribulation wave progress, and immortal reconstruction/seal anchors.

**Invariant (`C06`):** Saving, quitting, or reloading mid-seclusion or mid-tribulation never double-charges materials/time, never grants a realm twice, and never erases a failure or overstrain. **Open:** the player-facing save menu, Continue flow, and automatic saving remain unslotted (recommended before `v0.7.0`).

### Engineering split (`PROC-005/006`)

| Module | Responsibilities (`CUL-05`, `CUL-24..30`) |
|---|---|
| **`MurimCore`** (pure deterministic simulation) | Per-path NPC cultivation instances (`FMurimCultivationModel`), deterministic offscreen catch-up, rank-estimate & witness records, sensing-vs-concealment resolution, blade flight-charge model, save schema validation & version migration, acceptance test harness (`C01..C38`). |
| **`MurimGame`** (Unreal runtime, world & UI) | Seclusion/Dao/HUD widgets (`UMurimUISubsystem`), active sensing/concealment world prompts, Shuangjin NPC routine hooks (`v0.4.0+`), Wind Riding & Sword Flight movement modes (`v0.5.0+` / `P2-2`), 3-tier VFX & Body transformation overlays, sound/reduced-effects toggles, editor & `PROC-004` visual review captures. |

### Verification, First Playable Study, and Balance (`CUL-30`)

1. **First Playable Study (Shuangjin Ferry).** Before expanding across Yunchuan, prove the loop in one Shuangjin slice: a ferry, a practice court, a smith, and the Shuangjin ferryman circle. *(Use a `Body 3 Peak` test fixture strictly inside this isolated study—canonical gameplay starts Hua Yan **Untrained** in all three paths per [Methods and Training](methods-and-training.md).)* Reach Realm 4 via Water or Forging, fail once, recover without silver, return to solve a previously impossible river load, then repeat the encounter as an Essence specialist and a Soul specialist.
2. **Core balance questions (`CUL-30`):** Does a specialist reach each realm first while a dual cultivator earns meaningful synergy and options? Is triple mastery genuinely rarer than immortality and worth the 3× cost? Do slow Soul recovery (even with the 50% restorative cap) and innate backlash restrain Soul hit-and-run loops? Does Essence breadth stay a real choice late-game? Do Body fatigue and soft-capped street speed keep close-quarters play sharp and controllable?
3. **Applicable verification cases** (every case reported strictly as `PASS`, `FAIL`, or `NOT RUN` under `PROC-002`; automated packaged playtests remain retired as PR gates under `DEC-171`):

| Case | Scope & pass condition |
|---|---|
| **C07 · NPC progression & witnesses** | Advance the Shuangjin ferryman autonomously with every hour, session, material, and Dao proof accounted for on identical rules; verify two witnesses hold distinct estimates of Hua Yan until both see her feat, with her other paths still unknown. |
| **C09 · Travel and return** | Reach the Radiant Celestial Courts crossing with each single path alone; verify empty blade flight charge still allows level cruise, safe descent, and the rising-petal crossing; verify solo escape from an immortal seal. |
| **C10 · Readability** | Compare the ferry interaction before and after breakthrough; confirm a new player names the remaining sessions or breakthrough readiness, cost, Domain boundary, and safe exit with normal and reduced effects on Epic and Low. |
| **C11 · Scarcity** | Verify identical session/material costs for player and NPC, 2×/3× multi-path scaling, and no inflation when a path pauses. |
| **C17 · Phantom Arts readability** | Verify Phantom Arts physical clues remain readable with effects reduced and sound off, with player and NPC in either role. |
| **C25 · Matchups** | Verify equal-rank path pairings flip via actions and terrain with no hidden rock-paper-scissors bonus, and switching paths never clears another path's penalties. |
| **C37 · Active sensing, concealment & sect parity** *(DEC-179)* | Test Perception/Sensing against Concealment (masked vs. projected lower rank) across Soul-strength deltas; confirm an unmistakable public feat exposes *only* the demonstrated path while identity stays visible; confirm an unaffiliated traveler reaches Realm 9 on any path without joining any of the four Sect Seats while outer favor/trade access works. |
| **C38 · Early xuanhuan readability & non-lethal Shuangjin NPCs** *(DEC-179)* | Verify Realms 1–2 show zero continuous aura, Realms 3–4+ show clear visible combat spectacle (qi shrouds, resonance rings, bronze mantles, Domain perimeters), and Realms 7–9 show celestial gold geometry while keeping exits, telegraphs, clues, and dark-doorway crossings legible at 2–6 m on Epic and Low (normal & reduced effects). Verify Shuangjin's named cultivating residents advance deterministically offscreen, compete for harvests without player scaling, and are never killed (including by tribulations). |

## Explicitly Deferred

- **New cultivation implementation code after PR #129:** Paused until Phase 1 (`v0.4.0`–`v0.7.0`) ships (`DEC-179`).
- **Meditation board UX (`CUL-08`) and breadth-comparison drill UX (`CUL-09`):** Deferred to paired P2-2 product/UI specs.
- **Identity disguises, dedicated story rivals, and NPC-to-NPC rumor networks about other NPCs:** Out of scope / undecided (`npc-baseline.md`, `DEC-178`).
- **Full sect joining, internal sect ranks, and owned strongholds/branches:** Tentative for `v0.7.0` / `P2-4` / deferred work (`vision.md`, `scope.md`).
- **Vermillion Deep species, territories, societies, and underwater traversal/combat:** Gated on owner decision under `DEC-168`.
- **Spirit Mounts:** Deferred to a separate study after Sword Flight (`flight-baseline.md`).
- **Save menu, Continue flow, and automatic saving:** Unslotted (recommended before `v0.7.0`).
- **Sword-flight summon keybind (`Q` vs. v0.3.0 shoulder swap):** Open for paired P2-2 spec resolution.
