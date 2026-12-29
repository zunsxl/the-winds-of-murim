# Combat Arts, Transformations, and Cross-Path Synergy

**Target baseline expansion · [DEC-179](../decisions.md#cultivation-systems-expansion) extending [DEC-178](../decisions.md#cultivation-baseline) · 29 December 2026** · [Cultivation index](README.md) · [Baseline charter](../cultivation-baseline.md) · [Implementation goals](../proposals/cultivation-implementation.md)

**Related guides:** [Methods and training](methods-and-training.md) · [Dao and Domains](dao-and-domains.md) · [Breakthroughs and immortality](breakthroughs-and-immortality.md) · [Alchemy and resources](alchemy-and-resources.md) · [World, presentation, and NPCs](world-presentation-and-npcs.md) · [Movement baseline](../movement-baseline.md) · [Art direction](../art-direction.md#9-three-stage-cultivation-language)

**Goals covered:** `CUL-11` (Essence and Dao skills) · `CUL-12` (Body cultivation) · `CUL-13` (Refinement techniques and fatigue) · `CUL-14` (Soul cultivation and soul attacks) · `CUL-15` (Phantom Arts) · `CUL-16` (Technique learning and mastery) · `CUL-22` (Combat scaling and path matchups)

## Scope and governing invariants

This document specifies how Body, Essence, and Soul fight, scale, and interact in combat across Yunchuan. All combat rules remain **target-baseline design** for P2-2; no cultivation combat code is implemented on `v0.3.0`, and new cultivation code beyond draft PR #129 waits until Phase 1 (`v0.4.0–v0.7.0`) ships.

### Locked invariants (`DEC-178` & `DEC-179`)

Changing any rule below requires explicit owner approval:

- **Three sealed reserves.** Blood Essence (Body), Essence (Essence), and Soul Essence (Soul) are independent pools. No reserve can pay for another, and none of them is health.
- **Body fatigue floor.** Blood Essence fatigue uses a single non-stacking tier ending at **60% effective physical stats (40% penalty)** and forces release of all sustained Body forms at zero. Exhaustion alone causes no cultivation injury. Untrained Body has no reserve and incurs no penalty.
- **Essence discipline.** Maximum Essence follows an exponential curve (`starting capacity × 2^(s/4)`). Every cast checks Dao depth, learned tier/practice, maximum capacity, and current reserve separately. Tier costs are fixed, learned lower tiers stay selectable, a failed check spends nothing and never silently substitutes a lower tier, and demanding tiers remain interruptible even at Unity.
- **Soul fairness and backlash.** Phantom Arts never bear weight, deal physical damage, or trigger traps; they always preserve **at least one visible physical clue even at Unity** (legible with sound off and effects reduced), and never alter player inputs, real hit timing, or the simulation clock. Spiritual backlash triggers **only** when superior **innate soul strength** repels a committed heavy soul strike—never from a ward, feint, or ordinary illusion.
- **Action-driven matchups.** Combat compares the specific paths actually in play. There is no summed power score, no automatic rock-paper-scissors path damage bonus, no unconditional immunity, and no automatic victory by rank. Retreat remains possible. NPCs obey the same rules.
- **Readability and costume bounds.** Earlier visible *xuanhuan* spectacle from Realms 3–4+ (`DEC-179`) must keep attack telegraphs, exits, Domain boundaries, and Phantom clues legible at the 2–6 m shoulder camera with normal and reduced effects (`DEC-167`, [Visual fidelity](../visual-fidelity.md)). Body transformations form on the cultivator's own frame, occupy no equipment slot, cannot be disarmed, and preserve Hua Yan's locked attire under [DEC-173](../decisions.md#playable-hero).

### Explicitly deferred (`DEC-179`)

The following systems are **out of scope** and must not be invented inside paired specs for these goals:

- **Overdrive / vessel-burning gate systems** (temporary multi-realm burst gates trading vessel damage for multipliers).
- **Forging and natal / soul-bonded artifacts** (weapon/relic crafting and soul-bound gear progression).
- **Formations, arrays, and talismans** (craftable runes, banners, or off-path talisman systems).
- **Acupuncture and meridian / acupoint anatomy charts.**
- **Puppets and refined autonomous constructs.**
- **Constitutions, bloodlines, and master-memory inheritances** (`CUL-20` covers evolving methods only; see [Methods and training](methods-and-training.md)).

---

## 1. Body cultivation and transformation families (`CUL-12`, `CUL-13`)

A Body cultivator's baseline threat is always present before any technique activates. Refinement forms then trade Blood Essence for concentrated defensive, kinetic, yielding, or pressure advantages—each with a physical tell and a counter an opponent can exploit.

### Permanent physical progression and soft-capped street speed (`CUL-12`)

Every stage entered across the 36 Body stages (`Body Tempering` Early through `Immortal Body` Peak) permanently increases the character's base physical capabilities independent of equipment, active forms, or mystic Essence.

| Physical attribute | Scaling behaviour across 36 stages | Playable effect in Yunchuan |
|---|---|---|
| **Strength** | Scales continuously across all 36 stages *(PR #129 trial: `1.35^(n/4)`, ~14.89× at stage 36)* | Higher unarmed and weapon strike force, heavier guard pressure, ability to brace beams, shift carts, or wield massive weapons cleanly. |
| **Durability** | Scales continuously across all 36 stages *(PR #129 trial: `1.35^(n/4)`, ~14.89× at stage 36)* | Lower physical damage taken, deeper environmental endurance (cold, impact shock), and stronger base posture retention. |
| **Carry load & stagger resistance** | Scales alongside Strength and Durability *(trial)* | Resists knockback, footing disruption on pitching decks or rain-slick stone, and recoil from heavy clashes or cross-path casts. |
| **Explosive athletics** | Scales cleanly across realms *(trial: faster start/stop/pivot response, wider vault/leap reach, snappier combat evade & lunge commitment within `v0.5.0`/`v0.6.0` bounds)* | Reaches higher eaves and wider roof gaps earlier, enters and leaves sprints crisply, and closes openings explosively in combat without foot slide. |
| **Top street sprint speed** | **Soft-capped** *(trial ceiling: `650–670 cm/s` above `HeroMovement.json`'s `590 cm/s` baseline)* | Keeps Shuangjin's `1.6 m` doorways, `2.0 m` corridors, `29.5 cm` stair treads, `4 m` furnished interiors, and 2–6 m shoulder camera controllable at every realm. |

**Why street speed is soft-capped.** Draft PR #129 trialled an uncapped `1.04^(n/4)` speed multiplier (`~1.42×`, or `838 cm/s` at Peak 9), which exceeds the [movement baseline](../movement-baseline.md)'s `670 cm/s` sprint band by Body 4 Early and would break planted-foot checks, indoor turning, and stair strides. Under `DEC-179`, top cruising sprint speed eases asymptotically into the controllable ceiling (`650–670 cm/s` trial) while **explosive athletics**—burst acceleration, planted-stop deceleration, pivot recovery, vertical/horizontal leap reach, and combat lunge snap—deliver the unmistakable physical leap from mortal martial artist to Immortal Body. Attack wind-ups and recovery frames must always remain readable at playing speed ([Art direction](../art-direction.md#10-combat-traversal-and-motion)).

**World-scale physical milestones.** Base Body gains connect directly to the realm ladder in [Cultivation and the Dao](../cultivation-baseline.md#what-each-breakthrough-changes): keeping footing on a pitching deck (Realm 1), converting landing force into a rebound leap (Realm 2), bracing a failing timber beam (Realm 3), routing heavy loads through fragile planks without shattering them (Realm 4), sensing structural stress in bridges (Realm 5), marching through punishing cold carrying others (Realm 6), anchoring collapsing spans (Realm 7), diverting landslides (Realm 8), and rebuilding from a surviving imprint in matter (Realm 9).

### Four transformation families (`CUL-13`)

Body refinement techniques draw on **Blood Essence**. Short bursts spend a flat cost once; sustained forms drain Blood Essence continuously (including between swings) and pause Blood Essence recovery until voluntarily released or forced off at zero.

**Exclusivity rule (zero stacking).** A cultivator may hold **at most one active combat transformation form** at a time (Defensive Mantle, Kinetic Burst Form, or Yielding Counter Frame). Activating a different combat form cleanly replaces the prior one; physical attack and defense multipliers **never stack**. At higher realms, a cultivator may layer **at most one orthogonal non-stacking utility layer**—the **Qi Siphon Ring**—whose drain adds to Blood Essence consumption without stacking strike or damage-reduction multipliers.

| Family | Signature progression & arts | Mechanical advantage | Exploitable weakness | Visual stage (`DEC-179`) |
|---|---|---|---|---|
| **1. Defensive Mantles** | *Local Forearm Hardening* (Body 3 Peak practice) → **Bell Bronze Mantle** (Body 4 Early trial) → *Selective Point Hardening* (Adaptive mastery) → *Tempered Mineral/Bronze Plate Shroud* (Realms 3–6) → *Celestial-Gold War-Mantle* (Realms 7–9) | Raises physical striking force and sharply cuts incoming physical damage (Bell Bronze trial: `2×` strike force, `0.5×` physical damage taken). Selective hardening trades full-body coverage for brief, low-cost parries. | Holding a full mantle slows turn rate and telegraphs weight; a feint draws protection to the wrong flank and burns Blood Essence while pivoting. | Stage 1 taut sinew/breath (Realms 1–2); visible bronze ridges and localized hardened plate sheen (Realms 3–6); ordered gold lattice lines over the frame (Realms 7–9). Preserves locked hero clothing (`DEC-173`). |
| **2. Kinetic Burst Forms** | **Bowstring Sinews** (early/mid) → *Coiled-River Spring* (mid/high) → *Earth-Splitting Step* (Realms 7–9) | Stores kinetic tension during a crouch, guard, or brace and releases it into an explosive gap-closer, leaping strike, or posture-shattering blow. | Early or misread release commits the user along one vector; forcing a sudden direction change before landing leaves a wide recovery opening. | Coiled stance, compressed dust/water ring under planted feet, crisp wind shear on release (Realms 1–2); amber-jade tendon lines along calves/arms (Realms 3–6); gold shock rings (Realms 7–9). |
| **3. Yielding Counter Frames** | **Hollow Reed Frame** (early/mid) → *Sluice-Gate Alignment* (mid/high) → *Unbroken Current Frame* (Realms 7–9) | Aligns joints and spine to fold around incoming force, redirect momentum past the torso, and return to balance inside the attacker's reach. | Sustained pinning, grappling holds, or synchronized multi-angle pressure denies the clearance needed to unwind and recover alignment. | Subtle cloth/shoulder yield and clean step-through (Realms 1–2); faint amber-jade redirect arcs tracing contact points (Realms 3–6); luminous circular deflection traces (Realms 7–9). |
| **4. High-Realm Utility Layer** | **Qi Siphon Ring** (trial minimum: Body 5–6+ *Blood Refinement* / *Golden Body*; orthogonal utility layer) | Draws ambient air and local spiritual currents inward around the cultivator—steadying footing against knockback, slightly disrupting hostile ambient Essence draw inside its radius, and asserting physical presence without stacking damage/defense multipliers. | Continuous additive Blood Essence drain accelerates fatigue; visibly **broadcasts the cultivator's exact location and high rank** to every observer ([World and NPCs](world-presentation-and-npcs.md)), negating ambush or rank concealment. | Revolving localized wind-and-dust ring with ordered amber-jade geometry behind the shoulders (Realms 5–6), maturing into restrained celestial-gold rings (Realms 7–9). Never obscures combat telegraphs. |

**Preview and release.** Before activating any refinement form, the interface previews required Body rank, available Blood Essence, and estimated sustain duration (for example, `100` Blood Essence at `5/s` = `20 s`; releasing after `6 s` retains `70`, enough for another `14 s` before recovery). Attempting a form above the character's rank or without enough Blood Essence fails cleanly and spends nothing.

### Blood Essence fatigue and exhaustion (`CUL-13`)

Evaluate fatigue from the exact unrounded percentage of **maximum trained Blood Essence**. Apply only the single matching tier to trained Strength, movement speed, and Durability, then apply active form bonuses afterward. Fatigue recalculates dynamically as Blood Essence returns and **never stacks**.

| Blood Essence remaining | Effective trained physical stats | Condition and visible cue |
|---|---:|---|
| Above 50% | 100% | **Fresh** — clean posture and steady breath. |
| Above 25% through 50% | 100% | **Visible fatigue** — heavier shoulders, sweat, deepened breathing. |
| Above 10% through 25% | 90% | **Labored breathing** — audible/visible heave, slight hitch in recovery. |
| Above 0% through 10% | 75% | **Severe fatigue** — strained stance, visibly slower follow-through. |
| Empty (0%) | 60% | **Exhausted** — forced immediate release of all sustained Body forms and Qi Siphon Ring before resolving the next action. |

**Worked calculation (Bell Bronze Mantle).** A cultivator with `100` trained Strength holding the mantle (`2×` strike force) delivers `200` at full reserve, `180` at `25%`, `150` at `10%`, and `60` the moment the reserve empties and the mantle collapses. That `60%` physical state affects the same body if the cultivator pivots into Essence casting or Soul positioning, without reducing Dao depth, Essence capacity, or Soul strength. Blood Essence recovers during lulls after release (`1.0 h` empty-to-full trial) and faster at rest (`0.25 h` empty-to-full trial).

---

## 2. Essence Dao skills and visible realm milestones (`CUL-11`)

Essence cultivators shape natural principles at range through stored mystic energy. Power alone cannot substitute for insight, and insight alone cannot fund a cast beyond the reservoir.

### Exponential capacity and four-factor casting checks

Maximum Essence doubles every major realm, distributed evenly by ratio across Early, Mid, Late, and Peak:

- **Formula (trial):** `capacity = starting_capacity × 2^(s / 4)` for stage index `s` from `0` (Essence 1 Early) to `35` (Essence 9 Peak). Store full precision internally and round only for display.
- **Reference checkpoints (starting capacity `100`):** Early 1 = `100` · Early 2 = `200` · Peak 2 ≈ `336` · Early 3 = `400` · Early 5 = `1,600` · Peak 6 ≈ `5,382` · Early 7 = `6,400` · Peak 9 ≈ `43,054`.

Before any Essence skill resolves or deducts reserve, `MurimCore` evaluates four independent conditions in order:

1. **Dao depth & Essence breadth eligibility:** The cultivator holds the required depth in the skill's specific Dao and has completed all required Essence breadth comparisons through that depth ([Dao and Domains](dao-and-domains.md)). Mastery of one Dao never unlocks another Dao's skills.
2. **Learned skill or tier:** The player has acquired the pattern from a teacher, manual, or personal work (practice governs accuracy, reliability, and adaptation, not cast permission once learned).
3. **Maximum Essence capacity:** A full reservoir at the cultivator's current Essence stage can hold the skill's fixed cost (e.g., Peak 6 at `~5,382` can study a `6,400`-cost skill but cannot cast it until Early 7).
4. **Current Essence reserve:** Enough stored Essence is currently available to pay the fixed cost once.

**Failure handling.** If any check fails, the cast spends **zero Essence**, **never** silently substitutes a lower tier, and names the exact unmet condition with a practical next step (relevant experience for missing Dao depth, practice for an unlearned tier, required vs. current max capacity, or needed recovery amount). Learned lower tiers stay freely selectable so casters can conserve reserve or favor faster cast windows. Even at Unity, high-tier Essence casts retain visible preparation and a clear interruption window.

### Two canonical skill structures

#### Tiered progression within one skill: Fireball I–V

| Skill tier | Minimum Fire mastery | Control learned | Trial Essence cost | First castable (full reserve) |
|---|---|---|---:|---|
| **Fireball I** | Glimpse | Gather flame into a sphere and release it along a straight line. | 25 | Essence 1 Early (`100`) |
| **Fireball II** | Understanding | Predict spread and set the burst distance ahead of impact. | 100 | Essence 1 Early (`100`) |
| **Fireball III** | Embodiment | Keep the flame coherent while steering its course in flight. | 400 | Essence 3 Early (`400`) |
| **Fireball IV** | Domain | Split the flame and guide multiple bursts independently around obstacles. | 1,600 | Essence 5 Early (`1,600`) |
| **Fireball V** | Unity | Reconcile containment and release; draw scattered flames back into one concentrated detonation at a chosen point. | 6,400 | Essence 7 Early (`6,400`) |

Fixed costs make familiar early tiers cheap as reserves scale (`25`-cost Fireball I fires 4 times at Early 1, 8 at Early 2, 16 at Early 3 without regeneration), while apex Unity casts remain decisive strategic commitments.

#### Distinct skills within one Dao lineage: Water

| Water mastery | Orthodox Water skill | Mechanical change in play |
|---|---|---|
| **Glimpse** | *Draw Dew* | Gather scattered moisture into a small moving bead or distraction stream. |
| **Understanding** | *Cutting Jet* | Concentrate a pressurized stream along a chosen line (`25` trial cost). |
| **Embodiment** | *Returning Current* | Bend the stream around a moving guard or pillar mid-cast. |
| **Domain** | *Divided River* | Route several independent currents simultaneously through a crowded crossing or courtyard. |
| **Unity** | *Tide Reversal* | Absorb an incoming surge and release its accumulated pressure back in the opposite direction. |

Different readings of the same Dao (such as Orthodox vs. Unorthodox Water in [Dao and Domains](dao-and-domains.md)) unlock distinct skill lineages at the same depth thresholds without violating the 4-factor check.

### Escalating Essence realm milestones (`DEC-179`)

Complementing individual Dao skills, advancing through Essence realms qualitatively changes how stored energy manifests in play—introducing clear visible *xuanhuan* spectacle starting at **Realms 3–4** while keeping grounded spaces readable:

| Essence realm band | Internal & combat manifestation | Practical gameplay milestone | Visual restraint & readability |
|---|---|---|---|
| **Realms 1–2** *(Essence Gathering, Foundation Establishment)* | Ambient sensing, steady internal circulation, structural pulses sent through held tools, thin transient weapon-edge coating. | Sense nearby currents, steady a lamp in crosswind, diagnose a blocked joint/tool, cast Tier I–II skills cleanly. | Strictly Stage 1 grounded cues—ripples, drafts, spark/heat haze; **no continuous glowing aura**. |
| **Realms 3–4** *(Core Formation, Nascent Spirit)* | **Visible qi shrouds and condensed defensive veils/armor**; **shaped elemental weapon and shield constructs** (condensed water bucklers, blade extensions, stone/ember lances); sustained external currents. | Maintain a lantern through flooded passages (Realm 3), turn a jammed mechanism remotely (Realm 4), form tangible elemental barriers and extended weapon arcs in duels. | **DEC-179 early spectacle:** clear translucent elemental shrouds and localized amber-jade lines; stone, timber, and cloth remain visible underneath. |
| **Realms 5–6** *(Spirit Transformation, Void Refinement)* | **Ambient qi draw** during sustained play (supplementing circulation from regional Ambient Qi Quality in [Alchemy and resources](alchemy-and-resources.md)); multi-node coordination and **multi-target split routing**. | Shape currents around moving riverboats (Realm 5), link distant courtyard anchors (Realm 6), guide split Tier IV skills around cover without dropping concentration. | Controlled converging wind/stream cues and amber-jade geometric routing lines; never washes out doorways or silhouettes. |
| **Realms 7–9** *(Dao Integration, Heavenly Ascension, True Immortal)* | **Localized spatial pressure** (briefly slowing or constraining an opponent's movement lane with clear escape/break counterplay); **air-standing / hovering suspension** in combat; sweeping environmental control. | Lay calm lanes through violent crosswinds (Realm 7), turn harbor storm surges (Realm 8), reconstitute around a signature current (Realm 9). *(Note: combat hovering is distinct from Realm 7 travel sword flight using blade charge in [World and NPCs](world-presentation-and-npcs.md).)* | Ordered celestial-gold geometry paired with clean environmental motion; attack telegraphs, Domain edges, and safe exits remain crisp with effects reduced. |

---

## 3. Soul combat, 3-stage erosion, Phantom Arts, and Dark Soul Arts (`CUL-14`, `CUL-15`)

Soul cultivators bypass steel and flesh to strike awareness, timing, and spiritual integrity. They are physically fragile and operate on the slowest-recovering reserve in Yunchuan—forcing deliberate target selection and retreat discipline.

### Spiritual pressure, contact resolution, and reserve pace (`CUL-14`)

- **Telegraphed contact.** Every direct soul strike begins with a visible gathering of spiritual pressure (still air, faint distortion around the caster's gaze/hand, hushed sound cue plus clear non-audio visual cue). An alert opponent can break line-of-contact, take hard cover, or interrupt with a fast close-range strike before contact resolves.
- **Armor bypass.** Once contact lands, physical armor, Body durability, and large mystic Essence reserves grant **no inherent protection**.
- **Enduring innate defense.** Resolution compares the attacker's **spiritual pressure** (Soul strength + art tier + mastery reliability) against the target's **enduring innate Soul strength** (PR #129 trial curve `1.35^(n/4)`, always active even at `0` Soul Essence) plus any active Soul Essence reinforcement or charged protective ward.
  - A weaker unwarded soul has little chance to resist bewitchment or erosion.
  - A comparable soul shortens deceptions and blunts incoming erosion.
  - A sufficiently strong innate soul resists outright even with an empty reserve.
- **Slowest recovery.** Soul Essence pays for direct strikes (flat cost), sustained Phantom Arts, active wards, Echo Vessels, and spiritual Domains (continuous drain, ending safely at zero). Combat, short lulls, and an ordinary night's sleep restore **zero** Soul Essence. Safe seclusion restores `25%` per in-world day (`96 h` empty-to-full trial; `6.25%` per `6 h`; interrupted seclusion keeps earned progress). Rare Soul restoratives can at most halve seclusion time to `48 h` minimum ([Alchemy and resources](alchemy-and-resources.md)). Emptying Soul Essence alone never causes erosion.

### 3-stage capped Soul Erosion (`CUL-14`)

Penetrating direct soul strikes inflict **Soul Erosion**—a lingering loss of spiritual stability tracked independently from health, reserves, and breakthrough injuries. Ordinary illusions (Phantom Arts) alone cause **zero** erosion.

| Erosion stage | Trial meter range | Gameplay effect on victim | Hard invariants |
|---|---:|---|---|
| **Stage 0 · Clear** | `0` | Normal spiritual stability and resistance. | — |
| **Stage 1 · Rattled** | `1–33` | Mild focus strain; subtle edge-of-frame visual/audio static; minor widening of interrupt windows during long casts. | Never obscures clues, exits, or UI. |
| **Stage 2 · Fractured Focus** | `34–66` | Demanding Essence casts and sustained Body/Soul arts interrupt more easily on contact; reduced resistance duration against subsequent Phantom Arts and soul pressure. | Inputs, hit timing, and simulation clock remain untouched. |
| **Stage 3 · Vulnerable Mind *(Hard Cap)*** | `67–100` *(capped at `100`)* | Maximum erosion. Further penetrating strikes interrupt active focus and refresh stability pressure, but **cannot deepen erosion past Stage 3**. | **Never prevents retreat**, **never hides Phantom physical clues**, and **never deletes memories, Dao depth, or cultivation ranks**. |

**Recovery for everyone.** Quiet rest, supervised rehabilitation, or an apothecary/healer clears erosion progressively for **any** character—including people Untrained in Soul (trial: ~`1` stage cleared per `12 h` quiet rest, faster with a calming brew or healer; exact rates remain trial values). Soul Erosion is distinct from a Soul breakthrough injury (*Persistent False Echo* in [Breakthroughs and immortality](breakthroughs-and-immortality.md)), which blocks breakthroughs until treated.

### Innate backlash and protective wards (`CUL-14`, `CUL-15`)

- **Innate backlash rule (locked).** When a caster forces a **committed heavy soul strike** against an unwarded target whose **innate Soul strength** is decisively superior (trial threshold: defender innate Soul strength `≥ 1.35×` attacker effective strike rating—roughly one full Soul realm stronger—shown as a perceptible risk warning before commit when readable), the strike rebounds:
  1. The caster's concentration breaks immediately.
  2. The caster suffers **one recoverable instance of Soul Erosion** (trial: `+34` points / +1 stage, subject to the Stage 3 cap).
  3. The caster's spent Soul Essence cost remains deducted.
- **No false backlash triggers.** A light probe/feint, an ordinary Phantom Art/illusion, or a block performed by a protective artifact **alone** never triggers spiritual backlash.
- **Protective wards (Clear Bell Pendant reference).** Charged protective items give Body and Essence specialists reliable preparation against Soul attacks without training Soul:
  - A **Clear Bell Pendant** carries finite charges (trial: `3` charges) rated up to a stated Soul-pressure tier.
  - When an incoming soul strike or Phantom Art within its rating hits, the bell rings (audible + crisp amber-jade ripple cue), spends `1` charge, and repels the art cleanly. The attacker still pays full Soul Essence and suffers no backlash.
  - An attack exceeding the ward's rating overwhelms it with a clear visual/audio break cue, spending the charge and delivering reduced or full effect according to the excess margin.
  - Remaining charges are always inspectable; spent wards require recharging or replacement through trade/artisans.

### Phantom Arts and physical-clue parity (`CUL-15`)

Phantom Arts spend Soul Essence to mislead **what a target perceives**, **when an action appears to land**, or **where danger seems to originate**, creating real openings for physical follow-ups or escapes.

| Canonical Phantom Art | False impression created | Mandatory physical clue & fair counter |
|---|---|---|
| **Borrowed Footsteps** | A phantom runner and second set of footsteps veer down a side lane or parallel gangplank. | Only the real runner bows planks, splashes puddles, or kicks up street dust. Follow the disturbed ground. |
| **Stolen Beat** | An attacker appears to hang on the backswing for an extra beat while the real cut arrives on time. | The real fighter's planted foot compresses dust, cloth, or floorboards on actual timing. Read the weight shift to deflect cleanly. |
| **Empty Threat** | A spear or blade appears to thrust from the flank just as the real opponent steps in. | The phantom weapon passes through hanging reed screens, laundry, rain sheets, or foliage without bending or parting them. Hold guard on the real body. |

**Scaling and parity rules:**
- **Complexity curve:** Novice Soul casters project one false cue for one observer. Practice and higher Soul rank expand to synchronized sight-and-sound deceptions, multi-observer illusions, and finally Soul Domains spreading one coherent distortion across an entire dock or courtyard ([Dao and Domains](dao-and-domains.md)), at escalating Soul Essence drain.
- **Strict physical limits:** A phantom cannot bear weight, deal physical damage, or trigger pressure plates/traps. Unaffected witnesses see actual reality.
- **Guaranteed clue even at Unity:** Every Phantom Art preserves **at least one visible physical clue** with enough lead time to act, legible with **sound off and effects reduced**. If a scene lacks an environmental prop (e.g., dry bare flagstone with no reeds or puddles), fall back automatically to the real fighter's **planted footwork and torso weight shift**.
- **Fairness when targeting the player:** Phantom Arts alter perception only—never player inputs, actual hitbox/deflect timing, or the simulation clock. Anyone (even Untrained in Soul) can follow the physical clue and parry or pursue correctly while still bewitched; spotting a trick does not dispel the art or shield against a subsequent direct strike.
- **Simultaneous collapse:** Breaking the caster's concentration or depleting their Soul Essence ends sustained illusions for every observer at once. NPCs evaluate the same physical clues under identical rules.

### Approved Dark / Unorthodox Soul Arts (`DEC-179`)

Two high-consequence unorthodox Soul practices are approved under `DEC-179`. Both follow Murim's strict non-lethal settled-resident rule (`CUL-25`) and carry real spiritual and social costs rather than free power.

#### Coercive Soul-Searching

- **Purpose:** Forcefully probe an **incapacitated, subdued, or non-resisting** opponent's mind to extract concealed information (hidden stashes, conspiracy evidence, manual locations, or suppressed witness facts).
- **Execution:** Requires uninterrupted close-range channel and a heavy flat Soul Essence cost (trial: `35–50%` of base reserve). Compares caster Soul strength against the target's enduring innate Soul strength and any active ward.
- **Backlash and failure:** If the target's innate Soul strength resists or surpasses the caster's probe, the attempt triggers **severe innate backlash** (immediate channel break, `+1` to `+2` stages of caster Soul Erosion, or Minor Soul Strain on extreme mismatch) and scrambles the target memory so no clean intel is gained.
- **Dao Heart & Jianghu consequences:** Every execution inflicts **Dao Heart strain** ([Breakthroughs and immortality](breakthroughs-and-immortality.md)). If witnessed or later reported, it provokes severe **Imperial Yamen law heat**, Orthodox sect hostility, and personal vendettas ([World and NPCs](world-presentation-and-npcs.md)).
- **Non-lethal resident invariant:** When used on settled human residents of Yunchuan, Coercive Soul-Searching **never kills or permanently deletes the NPC**; it leaves recoverable Stage 3 erosion and temporary disorientation that heals through rest or an infirmary.

#### Echo Vessels

- **Purpose:** Bind lingering martial remnants—imprints left behind at ancient battlefields, sealed ruins, shrines, or (`DEC-168`-gated) Vermillion Deep sea-demon echo sites—into a portable Soul-sustained focus (such as a carved mourning chime, jade-inlaid lantern, or bronze seal).
- **Strict sourcing rule:** Echo Vessels **never** harvest living or settled human residents. Only impersonal remnant echoes from ruins, old battlegrounds, wild anomalies, or future `DEC-168`-approved Deep sites may be bound.
- **Combat role:** While deployed, an Echo Vessel sustains a continuous **Soul Essence upkeep drain** (pausing recovery) to reinforce one narrow specialty—such as extending a Phantom Art to additional observers or layering a resonant echo pulse onto a committed Soul strike. Every reinforced Phantom still obeys physical-clue parity, and every reinforced strike still obeys ward blocking and innate-strength backlash.
- **Costs & scrutiny:** Prolonged deployment accumulates **Dao Heart strain** ([Breakthroughs and immortality](breakthroughs-and-immortality.md)) and emits unmistakable eerie visual/auditory tells that draw **Orthodox sect suspicion and Yamen inquiry** if manifested openly inside towns or cities.

---

## 4. Multi-form martial lineages and 3-phase mastery (`CUL-16`)

Understanding a principle and executing a martial form under steel are separate achievements. A master of Water who has only ever held a sword still has to practice redirecting force empty-handed.

### 5-to-9 form martial lineages

Weapon arts across Murim's five core martial classes—**sword, saber, spear, twin blades, and palm** ([Vision](../vision.md#3-martial-combat))—and signature path lineages develop as coherent **5-to-9 form sequences** rather than unrelated isolated buttons. Early forms anchor grounded *wuxia* footwork and posture breaks (`v0.6.0`); mid forms integrate Realm 3–6 qi shrouds, mantles, or Phantom timing; capstone forms express Domain coordination and Unity polarity flips ([Dao and Domains](dao-and-domains.md)).

| Form band | Typical requirement | Combat expression | Example: *River-Reed Sword* (agile/Water) | Example: *Millstone Heavy Blade* (weight/Body) |
|---|---|---|---|---|
| **Forms 1–2** *(Grounded)* | Martial basics or Realm 1–2; Glimpse optional | Crisp footwork, posture pressure, clean deflections, readable steel arcs. | *1. Parting Stalk* (angled deflect-step) · *2. Dewdrop Draw* (fast recovery poke) | *1. Settled Weight* (heavy overhead posture crush) · *2. Grinding Turn* (momentum sweep through block) |
| **Forms 3–4** *(Threshold)* | Realm 3–4; Understanding (for Dao-backed forms) | Integrates visible qi sheaths, elemental weapon extensions, Bell Bronze/Bowstring backing, or Stolen Beat timing. | *3. Returning Eddy* (curved qi-sheathed counter-cut) · *4. Split-Bank Thrust* (blade + cutting jet feint) | *3. Ridge-Breaker* (bronze-backed guard shatter transmitting shock through parry) · *4. Falling Lock* (coiled lunge cleave) |
| **Forms 5–6** *(Mastery)* | Realm 5–6; Embodiment | Adapts across elevation, crowds, and multi-angle exchanges; links cleanly into chained transitions. | *5. Flowing Shoal* (multi-target redirect step) · *6. Undertow Turn* (mid-combo arc reversal) | *5. Sluice-Stone Press* (sustained heavy momentum chain) · *6. Anchor Smash* (ground-shaking footing break) |
| **Forms 7–9** *(Apex)* | Realms 7–9; Domain / Unity *(for 7–9 form lineages)* | Couples weapon craft with battlefield Domains, Unity polarity flips, aerial pressure, or high-realm projections. | *7. Twin-Current Array* · *8. Harbor-Turning Arc* · *9. Unbroken Tide* (yield-into-surge Unity capstone) | *7. Shifting Ridge* · *8. Mountain-Weight Drop* · *9. Still-Earth Cleave* (immovable impact capstone) |

**Weapon-class contrast.** Heavy styles (heavy saber/blade, polearm sweeps, iron-palm blows) leverage Body Strength and momentum to drive heavy posture damage *through* standard blocks at the cost of slower wind-up and turning recovery; agile styles (straight sword, twin blades, yielding palm) leverage faster cancel windows, deflections, and lateral pivots. Studying a higher form's pattern is permitted before the cultivator can afford its full reserve cost, keeping learning separate from execution (`CUL-16`).

### 3-phase mastery per individual form (`CUL-16`)

Each individual form, Dao skill tier, Body refinement, or Phantom Art progresses independently through three qualitative mastery phases. Mastery improves **execution control, timing reliability, and situational adaptation**—never flat passive Dao growth.

| Mastery phase | How it is earned | Observable mechanical improvement in play |
|---|---|---|
| **Phase 1 · Deliberate** | Initial learning from teacher, manual, or personal study + calm practice drills. | Form executes reliably in clean spacing; wider wind-up/recovery frames, modest aim/timing variance when jostled, and full cost even if aborted late. |
| **Phase 2 · Reliable Under Pressure** | Using the form cleanly during live sparring, real combat exchanges, or hazardous terrain/weather. | Tighter cancel windows into deflect or evade ([Movement baseline](../movement-baseline.md)), steadier tracking under posture pressure or rain/slopes, and cleaner chaining into adjacent lineage forms. |
| **Phase 3 · Adaptive** | Executing the form successfully under unfamiliar or adverse constraints (cramped `4 m` interiors, injured footing, feints, multi-opponent shifts, or competing Domains). | Unlocks situational finesse: e.g., selective point-of-impact hardening on *Bell Bronze Mantle*, wall-safe shortened swing arcs indoors, faster recovery when switching forms mid-exchange, and reduced wasted energy on interrupted startup (while keeping fixed cast costs intact). |

**Anti-grind rule.** Repeating a solved calm drill restores rusty consistency after long downtime, but cannot advance a form from Phase 1 → Phase 2 → Phase 3 without live pressure or unfamiliar conditions, and **never** advances Dao comprehension.

---

## 5. Combat scaling, cross-path synergy, and hybrid techniques (`CUL-22`)

### Path-in-use comparison and realm disparity

Direct exchanges always evaluate the **specific path each combatant is actively using**. A Body 6 martial artist striking a Soul 6 scholar who never trained Body tests Body 6 offense against untrained physical defenses—and the scholar's counterattack tests Soul 6 spiritual pressure against the fighter's untrained innate Soul strength (unless the fighter prepared a Clear Bell Pendant or interrupted contact).

- **Same realm (0-realm gap):** Decided by footwork, deflection timing, reserve pacing, terrain, and situational counters.
- **One-realm gap:** Forces the weaker fighter to prepare (wards, remedies, positioning), select affordable lower-tier skills, read attack patterns, and execute cleanly.
- **Two-realm gap:** Demands a concrete tactical equalizer—terrain exploitation (drawing an anchored Body master onto loose planks), prepared counter-items, breaking line-of-contact, or a high-risk volatile Skill Fusion ([Dao and Domains](dao-and-domains.md)). Retreat must always remain viable.

### Situational matchup triangle (zero hidden bonuses)

No path receives an invisible damage multiplier against another. Matchup edges emerge strictly from spacing, reserve pacing, and interruption windows:

| Favored pairing | How the advantage is earned in play | How the opponent reverses it |
|---|---|---|
| **Essence over Body** | Control distance, elevation, and obstacles so the Body fighter burns Blood Essence closing gaps into fatigue. | Use alleys, pillars, and interiors for cover; release mantles early to preserve stamina; interrupt high-tier cast prep up close. |
| **Body over Soul** | Close explosively with Bowstring/footwork to shatter concentration before spiritual contact lands, exploiting fragile physical defense. | Intercept the charge with *Empty Threat* or *Borrowed Footsteps* before contact; punish weak unwarded innate Soul strength. |
| **Soul over Essence** | Distort target position (*Borrowed Footsteps*) or cast timing (*Stolen Beat*), breaking concentration on expensive high-tier spells. | Break line-of-contact behind walls; bait costly soul strikes into a charged Clear Bell Pendant; pressure with fast, cheap lower-tier skills. |

### Organic cross-path synergy (rewarding dual and triple paths)

Training two or three paths costs `2×` or `3×` the sessions and materials ([Methods and training](methods-and-training.md)). Rather than merging reserves or handing out free combined levels, multi-path investment pays off through **organic mechanical synergy** while preserving every path's separate costs and weaknesses:

- **Body supporting Essence & volatile Fusions:** High permanent Body durability, carry load, and stagger resistance keep the caster planted through chip hits during demanding Tier IV–V Essence casts and absorb the physical recoil of mid-combat **volatile Skill Fusions** ([Dao and Domains](dao-and-domains.md)). Body strength also allows wielding heavier weapons while channeling Essence forms.
- **Soul supporting Essence & volatile Fusions:** High enduring Soul strength and focus sharpen Essence multi-target steering (e.g., *Fireball IV*, *Divided River*), reduce aim/control drift under pressure, and widen the stability window when forcing two opposing Daos together in a volatile Skill Fusion.
- **Essence supporting Body & Soul:** Fine sensitivity to ambient currents helps Body and Soul practitioners read wind shifts, terrain flow, and an enemy's gathering qi earlier—aiding timed deflections, spacing, and Phantom Art setup.

**Non-bypass invariant.** Switching to another path's arts mid-duel **never** clears Body fatigue (a `60%` exhausted body still moves and pivots at `60%` while casting), never clears Soul Erosion or innate backlash, and never draws from another path's reserve.

### Explicit hybrid techniques (`CUL-16`, `CUL-22`)

Dual and triple cultivators may also learn dedicated **hybrid techniques** that weave two paths into one deliberate move. Every hybrid technique must satisfy four strict rules:

1. **Explicit contribution:** States plainly what each path supplies (no vague merged bonus).
2. **Independent prerequisite checks:** Validates each participating path's rank/Dao depth, learned technique, and current reserve separately; failure names the exact missing path requirement and spends nothing.
3. **Atomic multi-reserve deduction:** Displays every path's cost up front and deducts each reserve **exactly once** on activation (never silently cross-paying or double-charging).
4. **Independent penalty preservation:** Retains each path's normal failure/exhaustion/backlash rules.

| Example hybrid technique | Paths & roles | Declared costs (trial) | Counterplay |
|---|---|---|---|
| **Tide-Breaker Cleave** | **Body** (heavy coiled slash + posture shock) + **Essence** (Water *Cutting Jet* extending reach along the blade arc) | `20` Blood Essence + `100` Essence | Sidestep the linear commitment; breaking stance before release aborts the Water extension. |
| **Veil-Step Thrust** | **Body** (*Hollow Reed* passing step) + **Soul** (*Stolen Beat* timing distortion on the thrust) | `15` Blood Essence + `15` Soul Essence | Read the real planted foot's ground compression; a Clear Bell Pendant repels the timing distortion while leaving only the ordinary physical thrust. |
| **Ember-Shadow Barrage** | **Essence** (*Fireball III* steered flame) + **Soul** (*Empty Threat* false flank flare) | `400` Essence + `20` Soul Essence | Phantom flare casts no real heat shimmer or smoke bend on nearby cloth/reeds; interrupt the visible prep window. |

*(Distinct from **volatile mid-combat Skill Fusions** in [Dao and Domains](dao-and-domains.md), which force two known Daos together on the fly for high-risk burst at severe backlash risk rather than executing a practiced cross-path martial move.)*

---

## 6. Architecture split, trial values, and verification

### `MurimCore` vs. `MurimGame` responsibilities (`PROC-005/006`)

| Layer | Owns | Must NOT own |
|---|---|---|
| **`MurimCore`** *(pure deterministic simulation)* | 36-stage Body Strength/Durability/Speed-cap math; Blood Essence fatigue tiers & forced release; exclusivity state (1 combat form + ≤1 utility layer); Essence `2^(s/4)` capacity & 4-factor cast eligibility; Soul Erosion `0..100` / 3-stage cap & recovery; innate-strength backlash comparator; ward charge accounting; Coercive Soul-Searching & Echo Vessel state/upkeep/Dao Heart deltas; 5–9 form lineage unlocks & 3-phase mastery progression; atomic hybrid multi-cost validation; save/load serialization (`CUL-05`). | Unreal actors, meshes, Niagara VFX, camera framing, animation montages, or audio assets. |
| **`MurimGame`** *(Unreal gameplay & presentation)* | Binding soft-capped Body locomotion & explosive athletics to `HeroMovement.json` (`v0.3.0`/`v0.5.0`/`v0.6.0`); combat hitboxes, deflection/evade windows, and posture checks (`v0.6.0`); observer-split Phantom Art rendering & physical-clue verification (sound-off & reduced-effects modes); Stage 1–3 visual overlays (`CUL-29`, `DEC-167`, `DEC-173`); AI clue reading & NPC combat parity (`CUL-25`); compact combat HUD costs & erosion warnings (`CUL-28`). | Independent copies of progression, fatigue, capacity, erosion, or cost rules. |

### Trial values summary (data-driven until paired specs adopt them)

Every numeric value below lives in data (extending `Content/Data/Cultivation.json` and aligning with `Content/Data/HeroMovement.json`) and remains on trial until adopted by paired P2-2 specs (`PROC-001`):

| Parameter | Trial starting value | Alignment note |
|---|---|---|
| Essence capacity curve | `100 × 2^(s/4)` (`s = 0..35`) | Matches `cultivation-baseline.md` & PR #129. |
| Blood Essence & Soul Essence starting pools | `100` (`1.0×/realm` in PR #129; scaling open for P2-2 tuning) | Must preserve Blood fastest (`0.25 h` rest / `1.0 h` lull), Soul slowest (`96 h` seclusion). |
| Body Strength, Body Durability, Soul Strength | `1.35^(n/4)` (`n = 0..36`, ~`14.89×` at Peak 9) | Matches PR #129; Body carry/poise scales proportionally. |
| Body top street sprint soft cap | `650–670 cm/s` asymptotic cap over `590 cm/s` base | Replaces PR #129's uncapped `1.04^(n/4)` for street locomotion; respects `HeroMovement.json`. |
| Bell Bronze Mantle (Body 4 Early) | `2×` strike, `0.5×` physical damage taken, `5/s` drain (`20 s` from `100`) | Matches `cultivation-baseline.md`. |
| Qi Siphon Ring (Body 5–6+ utility) | `3–4/s` additive Blood Essence drain; zero damage/defense stacking | Orthogonal utility layer; broadcasts presence. |
| Soul Erosion stages & hard cap | `0` Clear · `1–33` Rattled · `34–66` Fractured Focus · `67–100` Vulnerable Mind (hard cap `100`) | Resolves open erosion-cap question in `cultivation-implementation.md`. |
| Innate Soul backlash margin & penalty | Trigger when unwarded defender innate Soul strength `≥ 1.35×` committed heavy strike rating → interrupt + `+34` caster erosion (+1 stage) | Never triggers from wards, feints, or illusions. |
| Clear Bell Pendant (reference ward) | `3` charges; repels soul strikes / Phantom Arts up to rated tier | Visible charge counter; audible + visual break cue. |
| Coercive Soul-Searching cost & backlash | `35–50%` Soul Essence; resistance triggers `+1` to `+2` erosion stages + Dao Heart strain + non-lethal resident cap | Subject to Yamen/sect witness law heat. |

### Verification cases (`C08`, `C12–C20`, `C23–C25`, `C29–C31`)

All scenarios run as deterministic automated `MurimCore` / non-playtest `MurimGame` checks (`PROC-002`, `DEC-171`), paired with blind `PROC-004` editor visual checks for transformation overlays and Phantom clues.

| Case | Focus & pass criterion |
|---|---|
| **`C08` · Realm disparity & Domain overlap** | Compare 0-, 1-, and 2-realm combat gaps with and without prepared counters, terrain advantage, or tactical equalizers while preserving retreat (`CUL-22`); verify Shuangjin bridge Domain overlap stays activation-order-independent and survives one reserve emptying ([Dao and Domains](dao-and-domains.md)). |
| **`C12` · Essence curve** | All 36 Essence capacities match `100 × 2^(s/4)` without regeneration; `25`-cost jet fires 4/8/16 times at Early 1–3; `300`-cost surge rejects Late 2 and deducts `300` exactly once at Peak 2. |
| **`C13` · Body baseline** | Unarmed strike, explosive sprint/burst, and incoming blow before vs. after one Body stage (same gear, full Blood Essence, no active form) show higher force, athletics, and durability; post-depletion recovery restores exact trained values. |
| **`C14` · Soul contact** | Same soul strike against armor, charged ward, and broken contact yields distinct outcomes, consistent Soul Essence charge, and slow recovery; Soul Water illusion leaves physical water unchanged. |
| **`C15` · Dao skill separation** | Equal reserves with different Water depth unlock different skills; equal depth with different reserves separates learning from casting; hybrid techniques charge every stated reserve once. |
| **`C16` · Body refinement** | Activate Bell Bronze Mantle unarmed with Essence untrained; compare protected hit, feint, and post-exhaustion hit; equipment slots and permanent trained Body stats stay unchanged. |
| **`C17` · Phantom Arts parity** | Ferry chase works with player and NPC in either role; only real plank bends; *Stolen Beat* passes with sound off and effects reduced while preserving real hit timing; Untrained defender can act on the clue while bewitched; emptying reserve ends all false cues simultaneously. |
| **`C18` · Fireball I–V** | Verify I–V against Fire depths; Domain caps at IV regardless of reserve; Unity distinguishes unlearned V, Peak 6 insufficient max capacity, and Early 7 depleted reserve; reject `6,399` with `0` spent, accept `6,400` once, keep IV selectable; repeat for NPC. |
| **`C19` · Blood Essence sustain** | Reject full mantle at Body 3 Peak spending `0`; at Body 4 Early release after `6 s` leaving `70`, resume for `14 s`; bonuses apply once and drop at `0`; full mystic Essence stays untouched; recovery resumes only after release. |
| **`C20` · Erosion & wards** | Compare same soul strike against unprotected weak soul, charged pendant, spent pendant, and strong soul at `0` Soul Essence; caster pays even on resistance; illusion alone adds `0` erosion and ending it never cures prior erosion; Untrained Soul recovers erosion cleanly. |
| **`C23` · Fatigue thresholds** | Cross `50%`, `25%`, `10%`, and `0%` Blood Essence in both directions; confirm Bell Bronze Mantle example (`200 / 180 / 150 / 60`), forced release at `0`, zero stacking, and full recovery; compare Untrained character vs. exhausted dual cultivator. |
| **`C24` · Innate backlash** | Committed heavy soul strike against unwarded innately stronger soul vs. weaker soul with a charged pendant rated to repel it: both spend attack cost, **only** the innately stronger soul triggers caster backlash. |
| **`C25` · Matchups & triple costs** | Run each path pairing with and without its action/terrain counter at equal rank; confirm reversal via actions and terrain alone; triple cultivator retains all arts but cannot spend one reserve to clear another path's fatigue, erosion, or cost. |
| **`C29` · Soft-capped Body speed & non-stacking forms** | Across Body stages `1..36`, Strength, Durability, carry load, and burst athletics climb monotonically while top street sprint stays within the soft cap (clearing Shuangjin door, stair, and turn checks); activating a second combat transformation replaces rather than stacks bonuses; layering the Qi Siphon Ring adds drain and visibility without stacking strike/defense multipliers. |
| **`C30` · 3-stage Soul Erosion cap & Dark Soul Arts** | Penetrating soul strikes step cleanly through Stage 1 (*Rattled*) → Stage 2 (*Fractured Focus*) → Stage 3 (*Vulnerable Mind*, hard cap) without blocking retreat, hiding Phantom clues, or erasing memories/Dao/ranks; Coercive Soul-Searching enforces innate backlash, Dao Heart strain, witness law heat, and strictly non-lethal recoverable trauma on settled residents; Echo Vessels accept only non-resident remnants/ruins/Deep echoes, drain Soul Essence upkeep, and preserve Phantom clues. |
| **`C31` · Multi-form lineages, 3-phase mastery & synergy** | A 5–9 form weapon/path lineage unlocks forms strictly through separate rank and Dao checks; advancing a form through Deliberate → Reliable → Adaptive improves execution/cancel/situational control without adding Dao depth; high Body stabilizes cast/fusion recoil and high Soul steadies multi-target/fusion control without reserve cross-payment; explicit hybrid techniques validate and deduct every declared reserve atomically once. |
