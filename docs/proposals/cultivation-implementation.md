# Cultivation implementation goals

**Working breakdown · 29 December 2026** · [Cultivation charter](../cultivation-baseline.md) (`DEC-178`) · [Modular system guides](../cultivation/README.md) (`DEC-179`) · [Standing decisions](../decisions.md#cultivation-systems-expansion) · [Roadmap](../scope.md) · [Standing rules](../decisions.md#standing-rules)

Thirty goals (`CUL-01`–`CUL-30`) that together build the approved P2-2 cultivation systems. Each goal can go to one agent once P2-2 opens. The **Goal** line is the assignment. The description beneath it states the player experience, locked rules, owning modular design guide under `docs/cultivation/`, and acceptance cases (`C01`–`C38`).

## Using a goal

- **Give the agent the goal, its owning modular guide, and the charter.** Every goal below links its owning guide in [`docs/cultivation/`](../cultivation/README.md). Where this working breakdown conflicts with [`docs/cultivation-baseline.md`](../cultivation-baseline.md) or the modular guides under [`docs/cultivation/`](../cultivation/README.md), [DEC-178](../decisions.md#cultivation-baseline) and [DEC-179](../decisions.md#cultivation-systems-expansion) win.
- **Write the paired specs first.** [PROC-001](../decisions.md#standing-rules) requires a product spec (`docs/specs/p2-2-*.md`) and a technical spec (`docs/specs/p2-2-*-technical-spec.md`) before implementation. These goals and modular guides feed the product spec; Unreal and C++ design belong in the technical spec.
- **Keep the simulation separate.** Deterministic progression, reserves, Dao proofs, Domain math, NPC progression, and time belong in `MurimCore`. World interaction, visual effects, input, and interface belong in `MurimGame` ([PROC-005/006](../decisions.md#standing-rules)).
- **Ship tests with each goal.** Case numbers (`C01`–`C38`) map to the master acceptance table in [`docs/cultivation/README.md`](../cultivation/README.md#acceptance-cases-cross-reference-c01c38) and [`docs/cultivation-baseline.md`](../cultivation-baseline.md#verification). Automated unit/integration tests and editor checks apply ([PROC-002](../decisions.md#standing-rules), [DEC-171](../decisions.md#automated-playtests-retired)).
- **Treat every number as a trial value.** Keep curves, thresholds, durations, and multipliers in data (`Content/Data/Cultivation.json`) so balance changes need no C++ rewrite.
- **Keep Yunchuan original ([ART-RULE-003](../decisions.md#art-sourcing-rules), [DEC-016](../decisions.md#vision-decisions)).** Use 100% original Yunchuan terminology across every spec, asset, and string.

### Already under way and Phase 1 code pause (DEC-179)

> **Locked schedule gate ([DEC-179](../decisions.md#cultivation-systems-expansion)):** Finish and reconcile [PR #129](https://github.com/zunsxl/the-winds-of-murim/pull/129) (`DEC-177` → `DEC-178`/`DEC-179`), then **pause all new cultivation implementation code until Phase 1 (`v0.4.0`–`v0.7.0`) ships.** Phase 1 release order ([DEC-175](../decisions.md#roadmap-order)) is unchanged. Until Phase 1 completes, this document and [`docs/cultivation/`](../cultivation/README.md) serve strictly as the approved P2-2 design blueprint.

Draft [PR #129](https://github.com/zunsxl/the-winds-of-murim/pull/129) (29 December 2026, implementing the core deterministic three-path foundation under its provisional decision `DEC-177`, alongside the `t3/cul-02-essence-reserves` held-art/surroundings trial) is reconciled with `DEC-178` and `DEC-179`. At the owner's request it also carries cultivation methods ([DEC-180](../decisions.md#cultivation-methods), [spec](../specs/p2-2-cultivation-methods.md)). Extend it when P2-2 resumes instead of starting over.

| Goal | In draft PR #129 | Still to do in P2-2 (after Phase 1 ships) |
|---|---|---|
| `CUL-01` | Complete 3-path, 9-realm, 4-stage ladder | Nothing |
| `CUL-02` | All three reserves with trial curves (`cul-02` adds held arts & binary surroundings) | Replace binary favorable flag with 4-tier Yunchuan Ambient Qi Quality; enforce 50% Soul restorative cap |
| `CUL-03` | 10 ordinary sessions per stage with 2× and 3× cost, 4 method grades, 3 styles, quoted materials, Hua Yan Untrained start | Seclusion-based stage cultivation, 3 path material families (`CUL-21`), the world side of learning a method |
| `CUL-05` | Exact versioned save/restore of core paths, active trial, methods, re-attunement, stagnation and Dao Heart | Add Foundation quality, pill tolerance, Echo Vessels, Pill Tribulation state; save menu |
| `CUL-12` | Per-stage Strength, Speed, and Durability curves | Apply to Hua Yan & combat with soft-capped street sprint speed + explosive athletics (`HeroMovement.json` alignment) |
| `CUL-13` | 5-tier Blood Essence fatigue marks | 4 Body transformation families, selective hardening, non-stacking form lock |
| `CUL-17` | Realm 4/7/9 gates, preview, and basic trial results | Foundation Quality grades (`Flawed`/`Solid`/`Flawless`), Peak over-tempering, Dao Heart state, concrete bottleneck leads |
| `CUL-19` | Basic injury state, 48 h treatment timer, retry | Minor Strain vs. Severe Injury combat impairment and 3 world cure routes |
| `CUL-20` | Two evolution routes for each of the 9 steps, lossless switching, re-attunement | The world side of catalysts and rehearsals, optional change of style during an evolution, traits in combat |
| `CUL-27` | Realm 9 immortality flag | Path-native reconstruction anchors, hostile seal solo escape, Realms 6–9 non-cultivating Tactical Projections |

PR #129 shows health, trained reserves, fatigue and trial readiness in the [Lotus Guard HUD](../references/hud/README.md). Cultivation menus remain future work.

### Build order (when P2-2 opens)

IDs follow subject, not build sequence. Once Phase 1 (`v0.4.0`–`v0.7.0`) ships and P2-2 begins, implement in this wave order. Goals in the same row may run in parallel unless one lists another under **Needs**.

| Wave | Goals | Why here |
|---|---|---|
| 1 | `CUL-01`, then `02`, `03`, `04`, `05` | Everything reads path, stage, reserve, Ambient Qi, world clock, and persistence. |
| 2 | `CUL-06`, then `07`, `08`, `09`, `10`, and `16` | Path arts require Dao depth, readings, and multi-form/3-phase practice before checking them. |
| 3 | `CUL-11`, `12 → 13`, `14 → 15` | Each of the three paths becomes playable in combat on its own. |
| 4 | `CUL-19 → 17 → 18`, plus `20`, `21`, `27` | Breakthroughs need tiered injuries and Foundation/Dao Heart state first; alchemy, evolving methods, and immortality build alongside. |
| 5 | `CUL-22`, `23`, `24 → 25`, `26` | Combines finished paths with combat synergy, Domains, Shuangjin NPC cultivators, sensing/concealment, and blade-charge flight. |
| 6 | `CUL-28`, `29`, `30` | Unifies interfaces, delivers Realms 1–9 three-stage visual spectacle, and verifies all 38 acceptance cases (`C01`–`C38`). |

### Outside dependencies (Phase 1 prerequisites)

Cultivation belongs to [P2-2](../scope.md#phase-2--regional-expansion-and-ascent), which opens after Phase 1 completes.

| Needed system | Roadmap slot | Goals that depend on it |
|---|---|---|
| Residents and daily routines (`npc-baseline.md`) | `v0.4.0` | `CUL-24`, `CUL-25` |
| *Qinggong*, mounts, and boats (`flight-baseline.md`) | `v0.5.0` | `CUL-26` |
| Grounded martial combat | `v0.6.0` | Combat execution in `CUL-10` (Skill Fusion), `11`, `13`, `14`, `15`, `16`, `18`, `19`, `22`, `23` |
| Jobs, law enforcement, reputation, and trial sect ranks | `v0.7.0` | Unorthodox/Dark Soul/town-tribulation law heat (`CUL-03`, `14`, `18`, `21`), Sect Seat favor (`CUL-25`), expiring commitments (`CUL-04`) |
| Save menu and automatic saving | No slot yet (recommended before `v0.7.0`) | Player-facing half of `CUL-05` |

---

## Phase 1 · Foundations

### CUL-01 · Three cultivation paths

**Owning guides:** [Cultivation charter](../cultivation-baseline.md#three-questions-about-a-cultivator) · [Systems index](../cultivation/README.md)

**Goal.** Implement the three independent cultivation paths, each with nine realms and four stages per realm.

A character can train Body, Essence, and Soul separately. Each path holds its own rank, so Hua Yan may be a sixth-realm Body cultivator, a second-realm Essence cultivator, and Untrained in Soul. Nothing averages those into a single level. When the player asks "how strong am I?", the answer depends strictly on which path they bring to bear.

Each path climbs nine realms. Every realm runs Early → Mid → Late → Peak, giving 36 stages per path and 108 across all three. Early opens the realm's new capability, Mid improves efficiency, Late sustains it under interference, and Peak proves control. Untrained sits outside the ladder.

| Realm | Essence | Body | Soul |
|---|---|---|---|
| 1 | Essence Gathering | Body Tempering | Consciousness Awakening |
| 2 | Foundation Establishment | Tendon Transformation | Spiritual Perception |
| 3 | Core Formation | Bone Forging | Sea of Consciousness |
| 4 | Nascent Spirit | Marrow Cleansing | Soul Palace |
| 5 | Spirit Transformation | Blood Refinement | Soul Domain |
| 6 | Void Refinement | Golden Body | Spiritual World |
| 7 | Dao Integration | Divine Physique | Divine Consciousness |
| 8 | Heavenly Ascension | Indestructible Body | Boundless Consciousness |
| 9 | True Immortal | Immortal Body | Immortal Consciousness |

**Rules**
- Advancing one path never advances, slows, or unlocks another.
- One complete path suffices for immortality at Early Realm 9. Peak 9 is the hard cap; no tenth realm exists.
- Leaving a path dormant costs nothing (zero upkeep tax, zero decay) and resumes at the exact same stage.
- Realm names never imply Dao depth. Soul 5 (Soul Domain) grants no Domain comprehension.
- The player and every NPC use the exact same ladder.

**Done when** each path runs alone from Untrained through all 36 stages while the other two stay Untrained, immortality begins at Early 9, and no tenth realm can be reached (`C01`).

**Needs** nothing. **Leaves** breakthrough checks to `CUL-17`.

### CUL-02 · Three reserves and regional Ambient Qi

**Owning guides:** [Alchemy and resources](../cultivation/alchemy-and-resources.md#ambient-qi-quality-across-yunchuan-cul-02-cul-04) · [Cultivation charter](../cultivation-baseline.md#resources-and-execution)

**Goal.** Implement Essence, Blood Essence, and Soul Essence reserves with independent capacities, consumption, recovery, Yunchuan's four-tier Ambient Qi Quality, and the Soul restorative hard cap.

Each path runs on its own fuel, and their recovery rhythms create distinct tactical pacing. Blood Essence returns during lulls after releasing a form and faster at rest. Essence returns through circulation, scaled by **regional Ambient Qi Quality** across Yunchuan's 21 locations (**Ordinary → Favorable → Rich → Celestial**, replacing the early binary favorable flag with no second energy currency). Soul Essence recovers only in safe seclusion at **25% of maximum per full in-world day** (4 days empty to full), and rare Soul teas or incenses can at most **halve** that seclusion time (capped at 50%/day, 2 days minimum, with a strict stagnation cooldown and zero in-combat refill).

Maximum Essence doubles every major realm across the four stages: `starting_capacity × 2^(s/4)` for stage index `s` from `0` (Early 1) to `35` (Peak 9), using deterministic data-driven tables in `MurimCore`.

**Rules**
- No reserve can pay for another, and none of them is health.
- Unaffordable actions spend nothing; affordable actions charge once.
- Sustained arts drain over time and end safely at zero without causing injury.
- Spending a reserve never lowers a rank or Dao depth.
- Combat, short breaks, and ordinary sleep restore zero Soul Essence. Interrupted seclusion keeps prorated progress.
- Rare Soul restoratives never exceed 50% seclusion time reduction (minimum 2 in-world days empty to full) and never refill Soul Essence instantaneously or in combat.
- Ambient Qi tiers boost Essence circulation and Realms 5–9 refinement (full bonus for Orthodox methods, muted for Self-Reliant) without introducing a second currency.
- Keep full precision internally and round only for display.

**Done when** all 36 Essence capacities match the curve, Blood Essence drains/recovers independently, Soul Essence restores 6.25% in 6 hours and 100% in 4 days baseline (or ≥2 days under the restorative cap with cooldown), and regional Ambient Qi tiers scale circulation cleanly (`C12`, `C19`, `C21`, `C35`, `C36`).

**Needs** `CUL-01`. **Trial values** live in PR #129 and [alchemy-and-resources.md](../cultivation/alchemy-and-resources.md#engineering-split-and-trial-values-proc-005006).

### CUL-03 · Methods, styles, and training costs

**Owning guides:** [Methods and training](../cultivation/methods-and-training.md) · [Alchemy and resources](../cultivation/alchemy-and-resources.md#three-distinct-path-material-families-cul-03-cul-21)

**Goal.** Implement cultivation methods across four grades and three styles, quiet seclusion-based stage cultivation (no purposeful stage drills), Hua Yan's ordinary Untrained starting state, and honest 1×/2×/3× multi-path session and material costs.

Hua Yan begins as an **ordinary martial artist, Untrained in Body, Essence, and Soul**, earning every method and breakthrough through play. Entry methods come from public practice courts, guild yards, wandering masters, craft observation, trade, or manuals—no sect membership is required. Every method carries one of **four grades** (**Common → Sect → Grand → Supreme**) and one of **three styles**: **Orthodox** (harmonizes with Ambient Qi, steady foundation, respected), **Self-Reliant** (independent inner furnace, higher material appetite, harsher tribulations, resists suppression/qi-thin zones), or **Unorthodox** (faster short-term spikes, builds stagnation and Dao Heart strain, triggers Yamen/sect law heat while keeping settled residents strictly non-lethal).

Training multiple paths stays honestly priced: matching stage advances cost `10 sessions / 6 measures` for one path, `20 / 12` for two, and `30 / 18` for three, drawing from **three distinct path material families** (Body, Essence, Soul) with renewable Yunchuan sources or slower substitutes.

**Rules**
- One active method per trained path; pausing a path costs zero upkeep and causes zero decay.
- Adding a second or third path never raises the per-stage cost of any individual path or adds extra failure rolls.
- Show per-path session and material costs beside the combined total before committing supplies.
- Stage progression (`Early → Mid → Late → Peak`) runs through quiet, player-selected seclusion sessions (no purposeful stage drills or field chores); seclusion advances ranks and re-attunes switched methods without granting free Dao insight.
- A method stays separate from active combat techniques (`CUL-16`).
- Concrete gatherable material items arrive with `CUL-21`.

**Done when** Hua Yan starts Untrained in all three paths, grade/style rules apply to player and NPC alike, equal 1/2/3-path advances cost exactly 1×/2×/3× work and path-specific materials, and Unorthodox training preserves non-lethal resident bounds (`C03`, `C11`, `C26`, `C35`).

**Needs** `CUL-01`. **Leaves** upward evolution and switching re-attunement to `CUL-20`, and material gathering/brewing to `CUL-21`.

### CUL-04 · Meditation and world-clock seclusion

**Owning guide:** [Methods and training](../cultivation/methods-and-training.md#meditation-seclusion-and-world-clock-discipline-cul-04)

**Goal.** Implement strict world-clock meditation and seclusion, Ambient Qi site integration, pre-commit previews, and safe checkpoint interruption.

Before entering seclusion, the player selects what to cultivate (Body, Essence, or Soul stage sessions, Peak over-tempering, Soul/reserve recovery, method transition or evolution rehearsal, Dao reflection, or cleansing/rehabilitation) and views exact elapsed world time, site Ambient Qi tier, supplies used, projected progress/stagnation deltas, unresolved risks, and expiring world commitments. Confirming advances Yunchuan's clock immediately with no real-time waiting while seasons, town routines, and autonomous NPC cultivators carry on. **There are no time-dilation rooms.**

**Rules**
- World time advances on Yunchuan's normal clock throughout; no time-compression chambers and no forced mortal aging.
- Players may stop at any safe checkpoint interval; interruption credits only completed work and charges only elapsed hours and actually consumed supplies.
- Reaching Peak never forces a breakthrough trial.
- Seclusion provides the safe container for Dao reflection (`CUL-08`), cleansing baths (`CUL-21`), and injury rehabilitation (`CUL-19`).

**Done when** the player can preview, enter, interrupt, and resume every seclusion mode with Ambient Qi accounted for, world clock advancing normally, and zero rollback or double billing (`C04`, `C06`, `C21`).

**Needs** `CUL-01`, `02`, `03`. **Leaves** offscreen NPC routines during skipped time to `CUL-25`.

### CUL-05 · Persistence

**Owning guide:** [World, presentation and NPCs](../cultivation/world-presentation-and-npcs.md)

**Goal.** Implement versioned, idempotent cultivation persistence covering all three paths, Dao records, methods, resources, and active trials across save and reload.

Loading a save reproduces the exact cultivator state with full internal precision: each path's stage, reserves, active method (grade, style, evolution history, and re-attunement progress), **Foundation quality grades**, **Dao Heart stability**, **stagnation and per-formula diminishing-return ledgers**, **Echo Vessels**, Dao memories/proofs/comparisons, technique mastery, witnesses, rank estimates, and any active seclusion block, multi-wave Heavenly Tribulation, or Tier 7–9 Pill Tribulation.

**Rules**
- Save each path independently under a versioned schema with integrity validation (CRC-32 in PR #129) so later goals add fields safely.
- Costs, rewards, tribulation waves, and crafting batches apply exactly once regardless of how often the player saves, quits, or reloads mid-session or mid-trial.
- Preserve exact floating/fixed reserve values with no rounding drift.
- **Open timing:** The save menu and automatic saving remain unslotted (recommended before `v0.7.0`, matching the proposed NPC baseline).

**Done when** saving and reloading at any state—including mid-seclusion, mid-tribulation, and mid-Pill Tribulation—reproduces identical state with zero duplicated cost, progress, or reward (`C06`, `C21`).

**Needs** `CUL-01`, `02`. Extended incrementally by later goals.

---

## Phase 2 · Dao system

### CUL-06 · Dao framework and starter catalog

**Owning guide:** [Dao and domains](../cultivation/dao-and-domains.md)

**Goal.** Implement the shared Dao framework, five comprehension depths, and the canonical ~15-Dao starter catalog with Orthodox and Unorthodox readings.

A Dao is a principle recognized across changing circumstances. The starter catalog spans four categories (**5 Elements:** Water, Fire, Wind, Earth, Lightning; **4 Martial:** Sword, Saber, Spear, Palm; **3 Abstract:** Stillness, Life & Death, Karma; **3 Craft:** Forging, Medicine/Alchemy, Calligraphy). Every Dao defines both an **Orthodox reading** and an **Unorthodox reading** (for example, Water as Yielding/Guidance vs. Drowning/Undertow; Medicine as Restoration vs. Toxin/Corrosion), while still counting as **one Dao identity** for Essence breadth. Craft disciplines register as a Dao only after proving a truth once outside that craft.

Understanding deepens across five levels—**Glimpse → Understanding → Embodiment → Domain → Unity**—shared across the person but proven separately on each path that applies it.

**Rules**
- Comprehension has no realm ceiling; a breakthrough never grants a Dao level, and multiple Glimpses never sum into Understanding.
- No fixed cap on how many Daos a cultivator may pursue.
- Track personal depth separately from demonstrated depth on Body, Essence, and Soul.
- Unorthodox readings incur Dao Heart strain and Yamen/sect/karma fallout when witnessed, while keeping settled human residents strictly non-lethal (`CUL-25`).

**Done when** all ~15 Daos support Orthodox and Unorthodox readings across five depths, craft Daos require external transfer proof, and insight remains cleanly separated from path rank (`C02`, `C03`, `C05`, `C27`).

**Needs** `CUL-01`.

### CUL-07 · Dao discovery

**Owning guide:** [Dao and domains](../cultivation/dao-and-domains.md)

**Goal.** Implement normal-play Dao discovery across exploration, combat, crafting, and relationships with multi-source anti-lockout guarantees.

Remembered moments arise naturally from lived play across Yunchuan—watching reeds survive a flood, feeling a rigid guard collapse, quenching hot iron too fast, or hearing a companion speak of letting go of a debt. Discovery supports both Orthodox and Unorthodox readings across all four pillars. **Mortal Walks and voluntary self-sealing are skipped by owner decision (`DEC-179`).**

**Rules**
- Every remembered moment stores its context and cause; repeating an identical event adds zero new evidence.
- All four sources contribute: exploration, combat, crafting, and relationships.
- Every required idea has at least two reachable routes; if a site closes or changes, equivalent conditions elsewhere qualify.
- No single location, relic, faction, or one-time encounter holds the only key.
- Begin with authored moments rather than procedural generation.

**Done when** a Dao can begin from at least two distinct pillars, repeats add nothing, and losing access to one location still leaves a working route (`C04`, `C05`, `C27`).

**Needs** `CUL-06`. **Leaves** reflection and interpretation to `CUL-08`.

### CUL-08 · Enlightenment

**Owning guide:** [Dao and domains](../cultivation/dao-and-domains.md)

**Goal.** Implement the five-step enlightenment rules (`Notice → Reflect → Test → Revise → Apply`) linking remembered moments to practical demonstrations.

In meditation, the cultivator pairs memories to form an interpretation, receives a concrete world hint, and tests the idea in live action. Failed tests explain plainly what missed so the player can revise and retry elsewhere without penalty. **Deferred to paired P2-2 specs (`DEC-179`):** exact meditation-board UI layout and visual interaction mechanics stay deferred until the paired `CUL-08` product/UI spec.

**Rules**
- Preserve all `DEC-178` rules: offer multiple valid readings of the same memories, at least two ways to prove each required idea, and equivalent-condition acceptance anywhere in Yunchuan.
- A mistaken theory costs only time—zero cultivation injury and zero deleted memories.
- Unchosen readings remain available afterward; active hints remain visible outside meditation.
- Repeating an already-solved test creates no duplicate discovery.

**Done when** the same pair of memories supports two valid interpretations, one failed test revises cleanly into success elsewhere, and no memory disappears (`C04`).

**Needs** `CUL-04`, `06`, `07`.

### CUL-09 · The cost of breadth

**Owning guide:** [Dao and domains](../cultivation/dao-and-domains.md)

**Goal.** Implement Essence Dao breadth comparisons and cross-path proof accounting.

Personal comprehension is shared, but expressing a Dao through Essence grows harder as the cultivator learns more distinct Daos. Each step after Glimpse (`Understanding`, `Embodiment`, `Domain`, `Unity`) requires **one fresh comparison per other known Dao** (at Glimpse or deeper) distinguishing what makes the target principle unique. Body and Soul advancement and base stage costs stay unaffected. **Deferred to paired P2-2 specs (`DEC-179`):** concrete breadth-comparison drill UX mechanics are left to the paired `CUL-09` spec.

**Rules**
- Count distinct Daos at Glimpse or deeper; Orthodox and Unorthodox readings of the same Dao count once.
- Starting Essence late gives zero discount; pausing Essence never erases owed comparisons.
- Discovering a new Dao counts toward unfinished steps (including one in progress) and never undoes completed steps.
- Preview missing comparisons clearly before every advance.
- Using any Dao through a path still requires a demonstration on that path.

**Done when** Fire alone requires 0 comparisons, Fire alongside Water and Sword requires 2 per step (8 total for Unity regardless of start order), and Body/Soul proofs stay unaffected (`C03`, `C22`).

**Needs** `CUL-06`, `08`.

### CUL-10 · Dao synthesis and volatile combat Skill Fusion

**Owning guide:** [Dao and domains](../cultivation/dao-and-domains.md)

**Goal.** Implement both peaceful Dao Synthesis (founding rare third Daos) and Volatile Mid-Combat Skill Fusion (high-risk two-Dao combat finishers).

Combining principles works in two distinct ways:
1. **Peaceful Dao Synthesis:** A combined action (such as keeping a sword cut flowing like Water) records first as a shared insight under both parents. Founding a genuine third Dao (e.g., *Continuity*, *Crucible*, *Tempest*) requires fresh evidence neither parent explains on its own; both parents stay intact, the new Dao starts at demonstrated depth, and once recognized it raises Essence breadth comparison counts (previewed beforehand).
2. **Volatile Mid-Combat Skill Fusion:** Mid-fight, a cultivator may force two known Daos together into one high-cost, visibly telegraphed, interruptible combat finisher. Higher **Soul control** stabilizes the volatile fusion and higher **Body** steadies footing under recoil; interruption or mistiming triggers severe self-backlash (spent reserves, stagger/Soul erosion, or Minor Strain—never deleting ranks or Daos). Volatile fusion produces a combat strike, never a new Dao.

**Rules**
- Peaceful synthesis starts with a small authored set; renaming a combination never creates a Dao.
- Volatile Skill Fusion always displays clear telegraphing, reserve cost, and interrupt windows, creates zero new Daos, and adds zero breadth debt.
- Failed fusion spends the committed reserves and applies self-backlash cleanly without deleting ranks, memories, or Daos.

**Done when** peaceful synthesis preserves both parents and raises breadth count only after irreducible proof, and volatile mid-combat fusion demonstrates Soul/Body stabilization synergy and interruption backlash without adding a Dao (`C05`, `C22`, `C28`).

**Needs** `CUL-06`, `08`, `09`.

---

## Phase 3 · Path-specific abilities

### CUL-11 · Essence Dao skills and visible realm milestones

**Owning guide:** [Combat arts and synergy](../cultivation/combat-arts-and-synergy.md)

**Goal.** Implement Essence tiered Dao skills (using Fireball I–V and the Water lineage as references) paired with visible Essence realm milestones across Realms 1–9.

Three independent checks decide whether an Essence skill casts: Dao depth, learned tier practice, and Essence capacity/current reserve. Costs remain fixed per tier so lower tiers stay selectable for conservation. Alongside individual skills, Essence cultivation gains escalating **visible realm milestones**: **Realms 1–2** (internal pulses, lamp/current control, subtle weapon coating), **Realms 3–4** (visible qi shrouds/armor, shaped elemental weapon/shield constructs, clear combat manifestations), **Realms 5–6** (drawing ambient qi during sustained play, multi-target split routing), and **Realms 7–9** (localized spatial pressure, air-standing/suspension, sweeping elemental geometry—always keeping telegraphs and exits readable).

| Tier | Fire mastery | What changes | Trial cost | First affordable at |
|---|---|---|---:|---|
| Fireball I | Glimpse | Straight release | `25` | Early 1 |
| Fireball II | Understanding | Controlled burst distance | `100` | Early 1 |
| Fireball III | Embodiment | Steered in flight | `400` | Early 3 |
| Fireball IV | Domain | Split around obstacles | `1,600` | Early 5 |
| Fireball V | Unity | Convergent concentrated burst | `6,400` | Early 7 |

**Rules**
- Each failed cast check states its exact cause (depth, practice, max capacity, or current reserve), spends nothing, and never silently substitutes a lower tier.
- Mastery of one Dao never unlocks another Dao's skills.
- High-tier skills retain visible preparation and interrupt windows even at Unity.
- Include the Water lineage (*Draw Dew → Cutting Jet → Returning Current → Divided River → Tide Reversal*) to validate multi-skill Daos.

**Done when** Fireball V rejects `6,399` and charges `6,400` once, lower tiers stay selectable, NPCs share identical checks, and Essence realm milestones unlock cleanly across Realms 1–9 (`C12`, `C15`, `C18`).

**Needs** `CUL-02`, `06`, `09`, `16`.

### CUL-12 · Body cultivation and soft-capped street speed

**Owning guide:** [Combat arts and synergy](../cultivation/combat-arts-and-synergy.md)

**Goal.** Implement permanent stage-by-stage Body attribute progression pairing explosive athletic gains with a soft-capped top street sprint speed.

Every Body stage permanently improves raw strength, durability, carry load, stagger/poise resistance, leap reach, and burst acceleration with no active technique switched on. To keep Shuangjin's narrow alleys, doorways, stairs, and `2–6 m` shoulder camera controllable (`HeroMovement.json` alignment), **top street sprint speed is soft-capped** while higher Body realms remain unmistakable through explosive acceleration, vaulting reach, unyielding poise, and physical impact.

**Rules**
- Permanent gains apply to the base body independently of equipment, active forms, and mystic Essence.
- Improvement registers at every stage across all 36 stages, not only at major realms.
- Top street sprint speed stays within controllable city-navigation ceilings; attack cues stay readable on both sides.
- Blood Essence fatigue lowers effective stats temporarily without ever reducing trained base values.

**Done when** unarmed strike force, carry/poise resilience, burst movement, and damage resistance rise at each stage with identical gear, while top street sprint speed stays cleanly inside the navigation soft cap (`C13`, `C29`).

**Needs** `CUL-01`. Align trial sprint cap against [movement-baseline.md](../movement-baseline.md) and `HeroMovement.json` in the paired spec.

### CUL-13 · Body transformation families and fatigue

**Owning guide:** [Combat arts and synergy](../cultivation/combat-arts-and-synergy.md)

**Goal.** Implement the four Body transformation families, Blood Essence consumption, strict non-stacking form rules, and the five-tier fatigue curve ending at 60%.

Body combat centers on timing transformations without running dry. Implement four contrasting families: (1) **Defensive Mantles** (Bell Bronze Mantle → selective limb hardening → Realm 3–4+ hardened armor plates → Realm 7–9 immortal war-mantle), (2) **Kinetic Burst Forms** (*Bowstring Sinews* stored-spring steps/strikes), (3) **Yielding Counter Frames** (*Hollow Reed Frame* impact redirection), and (4) the high-realm **Qi Siphon Ring** utility layer (visibly drawing ambient pressure around the body). **Overdrive / vessel-burning gates are excluded (`DEC-179`).**

| Blood Essence remaining | Effective physical stats | Visual & mechanical state |
|---|---:|---|
| Above 50% | `100%` | Fresh |
| Above 25% through 50% | `100%` | Visible fatigue |
| Above 10% through 25% | `90%` | Labored breathing |
| Above 0% through 10% | `75%` | Severe fatigue |
| Empty (`0%`) | `60%` | Forced release of all sustained Body forms |

**Rules**
- Enforce **at most one active combat form at a time** (zero damage/defense stacking), plus at most one orthogonal non-stacking utility layer (Qi Siphon Ring).
- Every form checks refinement rank, learned form, and Blood Essence; preview rank, reserve, and duration before activation; allow voluntary release; pause Blood Essence recovery while held.
- Every form carries an exploitable tactical weakness, uses no equipment slot, and cannot be disarmed.
- Apply one fatigue tier first, then active form bonus once; exhaustion alone causes no cultivation injury; Untrained Body incurs no fatigue penalty.

**Done when** Bell Bronze Mantle timing, non-stacking form swaps, Qi Siphon Ring orthogonality, and all five fatigue thresholds hold in both directions while mystic Essence stays untouched (`C16`, `C19`, `C23`, `C29`).

**Needs** `CUL-02`, `12`, `16`.

### CUL-14 · Soul cultivation, capped erosion, and Dark Soul Arts

**Owning guide:** [Combat arts and synergy](../cultivation/combat-arts-and-synergy.md)

**Goal.** Implement Soul attacks, three-stage capped Soul Erosion, innate-strength backlash, and the two approved Dark Soul Arts (*Coercive Soul-Searching* and *Echo Vessels*).

Soul attacks bypass physical armor and Essence reserves to challenge spiritual stability directly, balanced by visible preparation, slow multi-day Soul Essence recovery, and backlash danger. Erosion progresses through **three capped stages**: **Stage 1 · Rattled** (mild focus strain), **Stage 2 · Fractured Focus** (demanding casts/forms interrupt more easily, shorter Phantom resistance), and **Stage 3 · Vulnerable Mind (Hard Cap)** (maximum erosion—never blocks retreat, never hides physical clues, and never erases memories, Dao depth, or ranks).

Two approved **Dark/Unorthodox Soul Arts (`DEC-179`)** expand high-risk Soul play:
- **Coercive Soul-Searching:** Attempt to extract concealed memories/information from a subdued target; carries heavy innate-strength backlash risk, Dao Heart strain, and Yamen/sect/karma consequences when witnessed or reported, and is **strictly non-lethal on settled human residents**.
- **Echo Vessels:** Bind lingering martial remnants strictly from ancient ruins, battlefields, or `DEC-168`-gated Vermillion Deep sea-demons (**never** from settled human residents) to amplify specific Soul or Phantom strikes at ongoing Soul Essence upkeep, Dao Heart strain, and orthodox sect suspicion.

**Rules**
- Physical armor, Body durability, and raw Essence reserve grant no automatic Soul defense; innate soul strength still resists even at zero Soul Essence.
- **Backlash:** Only superior *innate* soul strength repelling a committed heavy strike triggers caster interruption and recoverable erosion; wards, feints, and ordinary illusions never trigger it. Warn when perceptible.
- Resisted attacks still spend Soul Essence; erosion recovers via rest or healer even for Untrained Soul.

**Done when** armor, wards, broken contact, 3-stage erosion cap, innate-only backlash, non-lethal Coercive Soul-Searching, and ruin/Deep-only Echo Vessels all resolve cleanly (`C14`, `C20`, `C24`, `C30`).

**Needs** `CUL-02`, `16`.

### CUL-15 · Phantom Arts and protective wards

**Owning guide:** [Combat arts and synergy](../cultivation/combat-arts-and-synergy.md)

**Goal.** Implement Phantom Arts sensory deceptions, mandatory physical counterplay clues, Echo Vessel bounds, and charged protective wards.

Phantom Arts (*Borrowed Footsteps*, *Stolen Beat*, *Empty Threat*) mislead an observer's senses, timing, or threat reading while leaving the physical world truthful. Scaling expands from one cue for one target to coordinated multi-sense group deceptions at rising Soul Essence cost. Protective wards like the **Clear Bell Pendant** ring and spend a charge to repel an incoming Soul strike or Phantom Art within their rating, signaling clearly when charges run dry.

**Rules**
- Phantoms never bear weight, deal physical damage, or trigger traps; unaffected witnesses see reality.
- Preserve **at least one visible physical clue** with time to react, even at Unity, working with sound off and effects reduced.
- Never alter player inputs, actual hit timing, or the simulation clock.
- Spotting a clue does not dispel the art or protect the soul; breaking caster concentration or hitting zero Soul Essence ends the deception for all targets at once.
- An illusion alone inflicts zero Soul erosion.

**Done when** the Shuangjin ferry chase works with player and NPC in either role, an untrained defender acts on Stolen Beat's physical clue with sound off and reduced effects, and wards repel only while charged (`C17`, `C20`, `C30`).

**Needs** `CUL-14`, `16`.

### CUL-16 · Multi-form martial lineages, mastery, and hybrids

**Owning guide:** [Combat arts and synergy](../cultivation/combat-arts-and-synergy.md)

**Goal.** Implement technique acquisition, five-to-nine form martial lineages, three-phase technique mastery, and explicit multi-cost Hybrid Techniques.

Iconic martial lineages across sword, saber, spear, twin blades, palm, and path arts unfold as **5-to-9 sequential forms** unlocked progressively as realm and Dao comprehension deepen (from grounded opening strikes to qi-sheathed/mantle-backed forms to Domain/Unity capstones). Every learned form progresses through **three mastery phases**—**Deliberate → Reliable under pressure → Adaptive to unfamiliar conditions**—improving timing, stability, and opening control without passively deepening a Dao. **Hybrid Techniques** reward multi-path cultivators by declaring each path's contribution and visibly charging every stated reserve once.

**Rules**
- Check path rank/Dao depth, learned form, and reserve availability independently; allow studying a pattern before affording its full cast.
- Practice improves execution reliability and adaptation; it never grants Dao insight.
- Hybrid techniques never cross-pay reserves silently and never let one path borrow another path's rank.
- Display a concrete next step for every unmet requirement.

**Done when** multi-form lineages unlock progressively across realms/Daos, 3-phase mastery visibly improves execution without raising Dao depth, learning stays distinct from affording, and hybrids bill each path atomically (`C15`, `C31`).

**Needs** `CUL-02`, `06`. Build before `CUL-11`, `13`, `14`, and `15`.

---

## Phase 4 · Advancement

### CUL-17 · Stage advancement, Foundation quality, and Dao Heart

**Owning guide:** [Breakthroughs and immortality](../cultivation/breakthroughs-and-immortality.md)

**Goal.** Implement stage advancement, Peak foundation reviews, Realm 4/7/9 Dao gates, repairable Foundation Quality grades, and Dao Heart stability.

At Peak, the cultivator inspects their readiness before choosing to break through: qualifying Dao proofs (strictly at **Realms 4 [Understanding], 7 [Embodiment], and 9 [Domain]**, with zero hidden Dao gates on 1/2/3/5/6/8), active injuries/stagnation, **Foundation Quality** forecast, and **Dao Heart** stability.

- **Foundation Quality (`Flawed / Solid / Flawless`):** Rushing Peak with heavy low-purity pills or uncleared stagnation yields a **`Flawed`** foundation (slight realm reserve/stability deficit, **always repairable later** via baths, remedies, or dedicated re-tempering—no permanently bricked characters and **no Deviant Foundations / forced Severing**). Clean Peak work yields **`Solid`**. Voluntary Peak over-tempering or clean Opt-In Tribulation Tempering yields **`Flawless`** (lasting efficiency and stability bonuses for that realm).
- **Dao Heart Stability:** Shaped by kept/broken oaths, reckless Unorthodox or Dark Soul arts, and unresolved vendettas. A clear Dao Heart keeps trials clean; a strained Dao Heart escalates Heart Demon waves inside Realm 4, 7, and 9 trials (previewed beforehand and calmable through reflection or amends).

**Rules**
- Test the destination realm with any relevant Dao proven on the advancing path; earlier valid proofs persist; every gate provides alternatives without assuming another path.
- Missing prerequisites block commitment cleanly at zero cost with practical leads; Peak never auto-triggers a trial.
- Success consumes committed materials once and advances only the chosen path to Early.

**Done when** Realms 4/7/9 enforce Dao thresholds with zero hidden gates on other crossings, `Flawed` foundations repair cleanly, Peak over-tempering earns `Flawless`, and Dao Heart strain surfaces accurately in Peak previews (`C01`, `C02`, `C03`, `C32`, `C33`).

**Needs** `CUL-03`, `06`, `09`, `19`. **Leaves** live trial execution to `CUL-18`.

### CUL-18 · Playable trials and escalating Heavenly Tribulations

**Owning guide:** [Breakthroughs and immortality](../cultivation/breakthroughs-and-immortality.md)

**Goal.** Implement playable ordinary trials, escalating 3/6/9-wave live Heavenly Tribulations with Heart Demon waves, opt-in Tribulation Tempering, and Intruder Escalation.

Every crossing is played rather than decided by a hidden roll. Ordinary crossings (`1, 2, 3, 5, 6, 8`) test path-native discipline (Body dynamic load, Essence circuit under interference, Soul memory amid false echoes). At **Realms 4, 7, and 9**, live sky-splitting **Heavenly Tribulations** strike in the world:
- **Realm 4 (3 waves):** Prediction (reading storm fronts and opening cues).
- **Realm 7 (6 waves):** Adaptation (shifting hazards and mid-storm pivots).
- **Realm 9 (9 waves):** Coordination (protecting multiple anchors through sustained waves and a celestial capstone).
- **Style & Dao Heart modifiers:** Self-Reliant and Unorthodox methods provoke fiercer storms; strained Dao Hearts inject Heart Demon waves.
- **Opt-In Tribulation Tempering:** Cultivators may deliberately brace and absorb a storm strike via their own path's discipline to elevate their foundation toward **`Flawless`**—risking severe injury if execution fails.
- **Intruder Escalation / Tribulation Baiting:** Hostiles or bystanders entering an active storm intensify the tribulation and draw lightning strikes themselves. Baiting hostile visitors/monsters is a double-edged tactic; **settled human residents are strictly incapacitated, never killed** (`CUL-25`), and triggering a tribulation inside a town incurs heavy Yamen/sect law heat and property consequences.

**Rules**
- Preview site, hazards, exposed bystanders, Dao Heart strain, supplies at risk, and recovery route before commitment; retreat stays free until then.
- Each path answers with its own reserve and arts; record time and witnesses (`CUL-24`); dangers remain readable with effects reduced.
- One path faces 3 tribulations; triple immortality faces 9.

**Done when** all three paths pass and fail ordinary trials and 3/6/9-wave tribulations by play, opt-in tempering upgrades foundations cleanly, and intruder escalation honors non-lethal resident and civic-heat rules (`C02`, `C06`, `C33`).

**Needs** `CUL-17`, `19`, and the tested path (`CUL-11`, `12–13`, or `14–15`).

### CUL-19 · Tiered cultivation injuries and three cure routes

**Owning guide:** [Breakthroughs and immortality](../cultivation/breakthroughs-and-immortality.md)

**Goal.** Implement Minor Strain vs. Severe Injury failure outcomes with combat impairment and three distinct recovery routes including silver-free rehabilitation.

Failing a breakthrough preserves Peak rank, Dao proofs, and learned techniques while spending elapsed time and committed supplies. Overstrain applies one of two clear tiers on the failed path only (leaving other paths playable):
- **Minor Strain:** Light overreach causing temporary reserve-ceiling or circulation dips and shorter recovery.
- **Severe Injury:** Pushing past limits or botching Opt-In Tribulation Tempering inflicts path-specific injury—Body *Fractured Foundation*, Essence *Blocked Channel*, or Soul *Persistent False Echo*—which **actively impairs the injured path in combat as well as blocking further breakthroughs** until treated.

Three clear cure routes resolve every injury: (1) fast paid treatment at a city/town infirmary or apothecary, (2) gathering/brewing a targeted remedy or Body medicinal bath (`CUL-21`), or (3) **always-available free supervised rehabilitation** paying only in world-clock time.

**Rules**
- State exact combat and breakthrough penalties plainly alongside reachable cure routes.
- Penniless injured cultivators always retain a free time-based cure; full recovery restores 100% of impaired function.
- Mistaken Dao theories, empty reserves, and normal training fatigue never cause cultivation injuries; combat Soul Erosion (`CUL-14`) stays separate.

**Done when** Minor Strain and Severe Injury show clear combat and breakthrough effects, all three cure routes restore full capability, and a penniless failure recovers and retries cleanly (`C06`, `C34`).

**Needs** `CUL-01`, `02`, `04`. Build before `CUL-17`.

### CUL-20 · Evolving cultivation methods

**Owning guide:** [Methods and training](../cultivation/methods-and-training.md#evolution-first-progression-and-lossless-switching-cul-20)

> **Refocused scope (`DEC-179`):** `CUL-20` covers **evolving cultivation methods and lossless switching** only. **Constitutions, bloodlines, and master-memory inheritances are explicitly deferred by owner decision.** Hua Yan begins ordinary and Untrained in all three paths.

**Goal.** Implement evolution-first method upgrading (`Common → Sect → Grand → Supreme`), multi-route evolution catalysts across Realms 1–9, and lossless method switching with safe transition seclusion and re-attunement.

Rather than abandoning manuals every realm, players evolve one main method per path through lived Yunchuan catalysts (at least two reachable alternatives per step—such as alternating heat/rest at a mountain vent or crafting a steady bellows cycle with a master smith) and a previewed seclusion rehearsal. Evolution shapes distinct stylistic traits without gating Realm 9 behind any single relic or encounter. Switching to a different method preserves every stage, Dao memory, Dao depth, and path proof, requiring a safe transition seclusion block followed by a short re-attunement ramp (`70% → 100%` efficiency) before new signature traits come online.

**Rules**
- Every evolution step (`Common → Sect`, `Sect → Grand`, `Grand → Supreme`) offers at least two reachable Yunchuan catalysts across Body, Essence, and Soul.
- Evolved methods differ in stylistic character and efficiency, never locking Realm 9 behind a unique drop or sect.
- Switching methods never deletes stages, proofs, memories, or techniques, and never erases unpaid stagnation or Dao Heart strain.
- NPCs follow identical evolution and switching rules.

**Done when** a Common method evolves cleanly to Supreme through contrasting catalysts, lossless switching preserves all progression through transition seclusion and re-attunement, and Hua Yan starts ordinary and Untrained (`C26`).

**Needs** `CUL-03`, `04`, `06`.

### CUL-21 · Path materials, alchemy, medicinal baths, and Pill Tribulations

**Owning guide:** [Alchemy and resources](../cultivation/alchemy-and-resources.md)

**Goal.** Implement three path material families, optional specialist alchemy across four purity grades, Body medicinal baths, Tiers 7–9 live Pill Tribulations, dual stagnation/diminishing returns, and the Soul restorative hard cap.

Body, Essence, and Soul draw on distinct Yunchuan material families (including `DEC-168`-gated Vermillion Deep hooks for future high-realm sea-demon essences and abyssal echo shards), each with renewable harvests or slower substitutes shared with autonomous NPCs. Apothecaries in **Shuangjin**, **Lantern Ward**, and **Danyang** supply reliable `Standard` pills and bath blends for silver or barter so non-alchemists reach Realm 9 cleanly. Learning personal alchemy is an optional advantage unlocking **four Purity Grades** (**Flawed / Standard / Pure / Peerless**), lower stagnation, bespoke substitutions, and tailored **Body Medicinal Baths** (purging impurities, aiding `Flawless` Peak over-tempering, and supporting Body breakthroughs/injuries).

Brewing depends strictly on **recipe mastery, alchemy practice, and ingredient quality—with NO cauldron, furnace, or acquirable flame gear tracking (`DEC-179`)**. Tiers 1–6 brew deterministically in seclusion; apex **Tiers 7–9** summon a live, witnessed **Pill Tribulation** that any single path can stabilize, risking batch loss if disrupted and keeping settled residents non-lethal.

**Rules**
- Preview effect, duration, current stagnation, added stagnation, and diminishing-return potency (`100% → 50% → 25% → 0%` per cultivation formula) before consumption.
- Heavy stagnation slows circulation and shifts Peak forecasts toward a `Flawed` foundation until purged by time, cleansing drafts, or a Body medicinal bath.
- Rare Soul teas/incenses at most **halve** Soul Essence seclusion recovery (`4 days → ≥2 days` minimum) with a strict stagnation cooldown and zero in-combat refill.
- Pills and baths never grant Dao insight or bypass Realm 4/7/9 gates or trials.

**Done when** all four purity grades resolve from recipe/practice/ingredients alone, stagnation and baths interact cleanly, repeat doses hit diminishing returns, Soul restoratives obey the 2-day hard cap, NPC harvest competition leaves a renewable substitute, and Tiers 7–9 Pill Tribulations play cleanly and non-lethally (`C06`, `C11`, `C21`, `C35`, `C36`).

**Needs** `CUL-02`, `03`, `04`.

---

## Phase 5 · World and combat

### CUL-22 · Combat scaling, matchups, and organic cross-path synergy

**Owning guide:** [Combat arts and synergy](../cultivation/combat-arts-and-synergy.md)

**Goal.** Implement path-in-use combat scaling, realm disparity tuning, situational path matchups, organic cross-path synergy, and explicit Hybrid Techniques.

Direct exchanges compare the **paths actually in use** rather than any summed power score. One realm of disparity demands preparation and sharp reads; two demands terrain, counters, or extraordinary setup, while retreat stays open. Multi-path cultivators earn **organic cross-path synergy** alongside explicit **Hybrid Techniques** (`CUL-16`) without breaking reserve independence: stronger Body steadies footing and poise during demanding Essence casts and volatile Skill Fusions; sharper Soul steadies Essence aiming, multi-target routing, and Fusion control; Essence flow-reading informs Body and Soul positioning.

**Rules**
- Zero hidden rock-paper-scissors damage bonuses; advantages arise from distance, timing, terrain, and counterplay.
- Zero summed power scores, automatic rank wins, or unconditional immunities.
- Switching arts never clears Blood fatigue, Soul erosion, backlash, or empty reserves; organic synergy never cross-pays reserves.
- Player and NPCs obey identical rules.

**Done when** equal-rank matchups flip via counters, 0/1/2-realm gaps play distinctly yet stay winnable with preparation, and multi-path organic synergy plus explicit hybrids obey strict reserve separation (`C08`, `C25`, `C31`).

**Needs** `CUL-10`–`16`.

### CUL-23 · Tactile Dao Domains and Unity Polarity Flips

**Owning guide:** [Dao and domains](../cultivation/dao-and-domains.md)

**Goal.** Implement tactile battlefield Dao Domains, deterministic activation-order-independent overlap resolution, and Unity Polarity Flips.

A Domain projects one Dao principle across a readable battlefield zone—impartially affecting everyone inside, including allies and the caster. Body projects through physical contact/medium, Essence reshapes elemental currents, and Soul bends perception. Clear visible boundaries and flow indicators begin appearing as spectacle ramps up (`CUL-29`), always leaving three fair answers: leave the zone, interrupt the source, or exploit the rule. At **Unity**, a cultivator unlocks **Unity Polarity Flips**, reconciling opposed poles of a Dao (e.g., Yield ↔ Surge, Hearth ↔ Blaze) and flipping rule direction mid-fight with a readable telegraph, pulse cost, and cooldown. **Domain Shattering and True Essence sacrifice are excluded (`DEC-179`).**

**Rules**
- Domains require Domain-depth comprehension on the active path and sustainable reserve upkeep; Soul 5 (Soul Domain) grants no Domain automatically.
- Disjoint Domains act simultaneously; contested motion yields to deeper comprehension within sustainable power, with greater power holding wider area/load/time and equal control stalling contested motion while both pay.
- Overlap resolution is strictly deterministic and **independent of activation order**; exhausting one reserve ends only that Domain.

**Done when** the Shuangjin bridge overlap scenario yields identical outcomes in either activation order, exhaustion ends only the depleted Domain, and Unity Polarity Flips invert active rules with clear telegraphs (`C08`, `C27`).

**Needs** `CUL-06`, `09`, `11`, `13`, `14`, `15`, `22`.

### CUL-24 · Active rank sensing, perception, and concealment

**Owning guide:** [World, presentation and NPCs](../cultivation/world-presentation-and-npcs.md#2-perception-active-rank-sensing-and-concealment-cul-24)

**Goal.** Implement per-path rank estimation (`Observed`, `Sensed`, `Hearsay`), active Soul-driven Perception/Sensing arts, and learned rank Concealment.

No floating level plates exist in Yunchuan. Without active arts, everyone judges rank strictly from observed deeds and hearsay, tracked per path independently of true rank. Learning **Perception/Sensing** arts (sharpened by Soul strength) allows reading a nearby cultivator's active presence (clearer against weaker targets, fallible against concealment or dormant paths). Learning **Concealment** arts masks rank or projects a plausible lower stage while keeping face and identity visible—until an unmistakable public feat immediately reveals the exposed path to all witnesses. **Identity disguises remain out of scope.**

**Rules**
- Keep `Observed`, `Sensed`, `Hearsay`, and certainty distinct from true rank on each path.
- Never display an estimate as certainty; Hua Yan sees exact self-data and labeled estimates for everyone else.
- Public feats override concealment for the demonstrated path only, leaving unrelated paths hidden.
- No NPC reads minds; no NPC-to-NPC rumor network spreads estimates in P2-2.

**Done when** two witnesses hold differing estimates until sharing a feat, active sensing reads vs. fails appropriately against Concealment, and public feats expose only the used path while leaving identity unchanged (`C07`, `C37`).

**Needs** `CUL-01`, `12`, `14`, and `v0.4.0` residents.

### CUL-25 · Autonomous NPC cultivators and four Sect Seats

**Owning guide:** [World, presentation and NPCs](../cultivation/world-presentation-and-npcs.md#3-autonomous-npc-cultivators-cul-25)

**Goal.** Implement P2-2 autonomous NPC cultivation starting with a named Shuangjin resident circle on identical rules, alongside Yunchuan's four Sect Seats' cultivation traditions and unaffiliated parity.

Confirmed in scope for P2-2 under [DEC-179](../decisions.md#cultivation-systems-expansion): start with a small named circle of Shuangjin residents (e.g., wharf ferryman, Martial Hall instructor, smith/mender, shrine attendant) progressing deterministically in background world time on the exact same `MurimCore` sessions, scarce harvests, Dao gates, injuries, and recovery rules as Hua Yan (expanding across Yunchuan in `P2-3`/`P2-4`). Ground Yunchuan's **four Sect Seats** (**Snowmelt Abbey**, **Redleaf Hall**, **Cloudstep Hall**, **Sunken Court**) with distinct preferred Daos, method styles, and Rich Ambient Qi grounds accessible through earned favor, trade, or outer trials—while preserving full unaffiliated Realm 9 parity (formal faction joining remains tentative for `v0.7.0+`/`P2-4`).

**Rules**
- Zero player scaling and zero NPC cheating; NPCs advance during seclusion and share seasonal harvests (`CUL-21`).
- Most residents do not cultivate; most who do follow one path; triple cultivators stay rarer than immortals.
- **Non-lethal resident invariant:** Settled residents may be beaten, eroded, or incapacitated and are **never killed**, including by combat, Dark Soul arts, Pill Tribulations, or Heavenly Tribulations.
- Exclude dedicated story rivals, nemesis scaling, and NPC rumor networks.

**Done when** the Shuangjin named circle advances deterministically offscreen with identical costs and harvests, non-member Sect access leaves Realm 9 unaffiliated-viable, and settled residents survive every encounter non-lethally (`C07`, `C11`, `C36`, `C37`, `C38`).

**Needs** `CUL-01`–`09`, `17`–`21`, and `v0.4.0` residents.

### CUL-26 · Cultivation and blade-charge flight

**Owning guide:** [World, presentation and NPCs](../cultivation/world-presentation-and-npcs.md#4-cultivation-movement-and-sword-flight-cul-26)

**Goal.** Integrate cultivation with `v0.5.0` *qinggong*, locking Realm 4 Wind Riding and Realm 7 Sword Flight on any one path using a blade-stored flight charge.

Locked under [DEC-179](../decisions.md#cultivation-systems-expansion): **any one path** reaching **Realm 4** unlocks **Wind Riding** (with learned technique) and reaching **Realm 7** unlocks **Sword Flight** (with learned technique). Sword Flight draws on a **blade-stored flight charge** (replacing raw *qi* in [`flight-baseline.md`](../flight-baseline.md)) so Body, Essence, and Soul specialists remain equal in the air. The charge refills during level cruise and faster on solid ground; running empty disables fast flight and powered climb while preserving free level cruise, safe descent, and the Radiant Celestial Courts rising-petal crossing.

**Rules**
- Preserve [DEC-170](../decisions.md#flight-feel) flight feel (~0.6 s apex hang, mouse pitch+yaw steering, fixed 75° FOV, level horizon) and keep all earlier ground/Light Step movement available.
- Empty blade charge never causes a fall; air hits dismiss into a safe glide.
- Coordinate `CUL-12` Body athletic gains so street sprint stays soft-capped and aerial handling stays clean.
- **Open spec item:** Resolve the proposed `Q` sword-summon bind against `v0.3.0`'s `IMC_Hero` shoulder-swap bind in the paired P2-2 spec.

**Done when** every single path independently reaches high-altitude routes at Realms 4 and 7, empty blade charge preserves safe cruise/descent and the Courts crossing, and ground/air controls remain stable (`C09`).

**Needs** `CUL-01`, `12`, `16`, and `v0.5.0` *qinggong*.

### CUL-27 · Immortality, hostile seals, and Tactical Projections

**Owning guide:** [Breakthroughs and immortality](../cultivation/breakthroughs-and-immortality.md)

**Goal.** Implement Realm 9 single-path immortality, path-native reconstruction anchors, solo seal escapes, and Realms 6–9 non-cultivating Tactical Projections.

Entering Early Realm 9 on any one path ends natural mortality and unlocks path-native reconstruction (Body matter imprint, Essence signature current, Soul coherent memory). Additional immortal paths provide alternate anchor types, never extra automatic lives. Hostile seals delay return and always allow a solo path-native escape (including a time-cost fallback if all external anchors are inaccessible). From **Realms 6–9**, cultivators may also project a temporary **Tactical Projection** (scout, combat decoy, or anchor-marker funded by their path reserve)—**strictly barred from cultivating, meditating, gathering sessions, or training a second path in parallel** so 2×/3× multi-path costs stay honest.

**Rules**
- One path suffices for immortality and seal escape; no companion or second path required.
- Peak 9 is the final stage; Mid/Late/Peak refine reconstruction, seal resistance, and peak expression; the Radiant Celestial Courts remain a destination, never an immortality prerequisite.
- Mortal defeat and immortal reconstruction both preserve the character; no forced mortal aging.
- Realms 6–9 Tactical Projections perform zero parallel training or session accumulation.

**Done when** each single-path immortal reconstructs and escapes a hostile seal solo without external anchors, and Realms 6–9 Tactical Projections execute field scouting/decoy roles with zero parallel cultivation gain (`C01`, `C09`, `C34`).

**Needs** `CUL-05`, `17`, `18`. **Leaves** building the Courts to `P2-5`.

---

## Phase 6 · Presentation and verification

### CUL-28 · Interface

**Owning guide:** [World, presentation and NPCs](../cultivation/world-presentation-and-npcs.md)

**Goal.** Implement the side-by-side seclusion planner, Dao history record, and quiet combat cultivation HUD using Murim's sumi-ink and Song xuan-paper language.

In seclusion, the player views all three paths side by side—never a combined power level—with stage, reserve, active method grade/style/re-attunement, **Foundation quality forecast**, **Dao Heart stability**, **stagnation level**, injury state, remaining stage sessions and breakthrough prerequisites, qualifying proofs, and per-path plus combined time/material previews. Out in the world, the HUD stays quiet: active technique cost, Soul Erosion stage, fatigue/urgent warnings, and clearly labeled rank estimates (`Observed / Sensed / Hearsay`). Concrete `CUL-08` meditation-board and `CUL-09` breadth-drill UI layouts remain deferred to paired P2-2 specs.

**Rules**
- Never display a summed power score across paths; every blocked action names its exact unmet condition and next step.
- Never rely on color or sound alone; test legibility over pale sky, wet stone, and dark interiors.
- Replace temporary developer readouts from earlier waves.

**Done when** a player can read remaining sessions, breakthrough prerequisites, costs, stagnation/Dao Heart warnings, and rank estimates without outside help, and active combat costs stay clear without obstructing weapon exchanges (`C10`, `C38`).

**Needs** `CUL-01`–`21`.

### CUL-29 · Visual effects and earlier Xuanhuan spectacle

**Owning guide:** [World, presentation and NPCs](../cultivation/world-presentation-and-npcs.md#5-three-stage-visual-language-earlier-xuanhuan-spectacle-cul-29)

**Goal.** Implement the updated `DEC-179` three-stage cultivation visual language bringing clear *xuanhuan* combat spectacle online from Realms 3–4+ while preserving grounded readability and Hua Yan's locked costume.

Power escalates visibly across three bands aligned with [`art-direction.md#9`](../art-direction.md#9-three-stage-cultivation-language):
- **Realms 1–2 (Grounded *wuxia*):** Physical world cues only—dust, cloth motion, water ripples, breath, blade sparks, **no continuous glowing aura**.
- **Realms 3–4+ (Visible *xuanhuan* combat):** Clear supernatural combat spectacle—visible qi shrouds and shaped elemental armor/constructs, localized amber-jade markings, glowing resonance halos and Qi Siphon rings, rising bronze/hardened body mantles, and crisp Domain boundaries.
- **Realms 7–9 (Celestial *xuanhuan*):** Organized celestial gold geometry, multi-wave Heavenly Tribulations, spatial tension, and Garden of Immortals harmony (no cosmic-ink vapor or dark constellation crags per `ART-RULE-004`).

**Rules**
- Exits, attack telegraphs, weapon hands, Domain perimeters, fatigue cues, and Phantom physical clues MUST stay readable at `2–6 m` on **both Epic `2560×1440` and Low `1920×1080`**, with normal and reduced effects, and crossing dark doorways ([DEC-167](../decisions.md#visual-production-contract), [`visual-fidelity.md`](../visual-fidelity.md)).
- Hua Yan's `v0.3.0` costume stays locked unchanged ([DEC-173](../decisions.md#playable-hero)); transformations layer temporarily over the rig.
- Character Artist owns body transformations/fatigue poses; Technical Artist owns environmental, qi, Domain, and tribulation effects ([PROC-003](../decisions.md#standing-rules)); independent blind art review applies before baseline promotion ([PROC-004](../decisions.md#standing-rules)).

**Done when** the Shuangjin ferry before/after breakthrough, Realms 3–4+ combat spectacle, dark-doorway crossings, and Phantom Art clues pass normal and reduced-effects checks at Epic and Low (`C10`, `C17`, `C38`).

**Needs** `CUL-11`–`18`, `23`.

### CUL-30 · Verification and balance (`C01`–`C38`)

**Owning guide:** [World, presentation and NPCs](../cultivation/world-presentation-and-npcs.md) · [Acceptance index](../cultivation/README.md#acceptance-cases-cross-reference-c01c38)

**Goal.** Verify all 38 acceptance scenarios (`C01`–`C38`), run the Shuangjin Ferry three-path playable study, and balance progression, alchemy, combat, and NPC curves in data.

Begin with the first playable study at Shuangjin's ferry, practice court, smithy, and apothecary: advance Body, Essence, and Soul specialists independently through Realm 4 (including a failure, recovery, and return to steady a previously unmanageable load), then verify all 38 cases (`C01`–`C25` charter cases plus `C26`–`C38` `DEC-179` expansion cases).

**Balance questions to verify**
- Does a specialist reach the next realm first while dual/triple cultivators gain meaningful options and organic synergy at honest 2×/3× cost?
- Do slow Soul recovery (with the 2-day restorative cap), 3-stage erosion, and innate backlash keep Soul decisive yet restrained across consecutive fights?
- Do Foundation grades, stagnation, diminishing returns, and Body exhaustion create tactical choices rather than busywork or waiting?
- Does Essence breadth remain a genuine trade-off into late realms without punishing normal study?
- Do Realms 3–4+ visual effects deliver *xuanhuan* splendor while passing every Epic/Low reduced-effects combat check?

**Rules**
- Tune numbers strictly in data, record rationale, and rerun impacted cases; changing any rule requires an owner decision amending `DEC-178`/`DEC-179`.
- Use automated `MurimCore` unit/integration tests and editor visual reviews ([PROC-002](../decisions.md#standing-rules); scripted packaged playtests remain retired under [DEC-171](../decisions.md#automated-playtests-retired)).
- Report every case as `passed`, `failed`, or `not run`—never mark an unbuilt dependency as a pass.

**Done when** all 38 cases (`C01`–`C38`) have recorded results, every failure has an owner, and the Shuangjin Ferry study has been completed cleanly across Body, Essence, and Soul (`C01`–`C38`).

**Needs** `CUL-01`–`29`.

---

## Settled decisions (DEC-179) and remaining spec items

Five of the six open questions from the earlier working breakdown are now **settled under [DEC-179](../decisions.md#cultivation-systems-expansion)** (save-menu timing remains open/unslotted below):

| Prior open decision | Settled owner ruling (`DEC-179`, 29 Dec 2026) | Affected goals |
|---|---|---|
| Start more cultivation goals now or after Phase 1 | **Settled:** Finish/reconcile draft PR #129 (`DEC-177` → `DEC-178`/`DEC-179`), then **pause all new cultivation implementation code until Phase 1 (`v0.4.0`–`v0.7.0`) ships.** | All (`CUL-01`–`30`) |
| Path materials beside training sessions | **Settled:** Three distinct path material families (Body, Essence, Soul) with renewable Yunchuan sources/substitutes ship with `CUL-21`. | `CUL-03`, `21` |
| Soul Erosion amount and cap | **Settled:** Three capped stages (`Rattled` → `Fractured Focus` → `Vulnerable Mind`, trial cap `100`), never blocking retreat or hiding physical clues. | `CUL-14` |
| Autonomous NPC cultivation in scope for P2-2 | **Settled:** **Confirmed for P2-2**, starting with a small named circle of Shuangjin residents on identical `MurimCore` rules (strictly non-lethal). | `CUL-25` |
| Flight on blade-stored charge instead of *qi* | **Settled & locked:** Realm 4 Wind Riding and Realm 7 Sword Flight on any one path using a **blade-stored flight charge**, keeping all three paths equal in the sky. | `CUL-26` |

### Remaining items deferred to paired P2-2 specs or future owner decisions

| Item | Status | Where it is resolved |
|---|---|---|
| Save menu and automatic saving timing (`CUL-05`) | Open / unslotted (recommended before `v0.7.0`) | Roadmap/owner slot decision matching [npc-baseline.md](../npc-baseline.md) |
| Concrete `CUL-08` meditation-board UI & `CUL-09` breadth-comparison drill UX | Deferred to paired specs | `docs/specs/p2-2-*.md` for `CUL-08`, `CUL-09`, `CUL-28` |
| `CUL-26` Sword Flight `Q` keybind clash with `v0.3.0` shoulder swap (`IMC_Hero`) | Open spec item | Paired P2-2 flight integration spec (`CUL-26`) |
| All data-driven trial numbers (curves, thresholds, multipliers, bath/rehab hours) | On trial (`DEC-178`/`DEC-179`) | Tuned in `Content/Data/Cultivation.json` and adopted per paired spec |
| Vermillion Deep species, territories, and underwater traversal for high-realm hooks | Gated on [DEC-168](../decisions.md#the-vermillion-deep) | Separate owner decision before deep-sea content builds |
| **Explicitly deferred systems (`DEC-179`)** | **Out of scope** (do not build without a new owner decision) | Constitutions, bloodlines, master-memory inheritances (`CUL-20` refocused); time-dilation seclusion; Mortal Walks/self-sealing; Domain Shattering; Deviant Foundations/Severing; meridian/acupoint charts & acupuncture; cauldron/furnace/flame gear; Forging/Artifacts, Formations/Talismans, Overdrive gates, Puppets; parallel-cultivating Avatars; disguises, dedicated rivals & NPC rumor networks. See [`docs/cultivation/README.md`](../cultivation/README.md#governance-locked-vs-on-trial-vs-explicitly-deferred). |
