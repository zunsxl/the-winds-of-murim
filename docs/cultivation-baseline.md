# Cultivation and the Dao

**Approved target baseline charter · [DEC-178](decisions.md#cultivation-baseline) & [DEC-179](decisions.md#cultivation-systems-expansion) · 29 December 2026** · [Modular Systems Index](cultivation/README.md) · [Implementation Goals](proposals/cultivation-implementation.md) · [Vision](vision.md#2-travel-and-cultivation) · [Roadmap](scope.md) · [Target and current baselines](decisions.md#target-and-current-baselines) · [Verification](#verification)

At Shuangjin’s ferry, Hua Yan watches a boatman slacken a rope just before the wake hits. Later, a spear drives her back against a wall. In seclusion she remembers both moments. What if the boatman was choosing *when* to take the strain? She returns to the practice court, gives ground half a step and draws the spear past her shoulder. Years later, on that same river, she can turn an entire wake away from a crowded landing.

That is the arc to preserve. The player recognizes the same truth at both ends of the journey. What changes is how much of the world they can move with it.

## Scope and status

The [current build](../VERSION) at review (`v0.3.0`) has no playable cultivation progression, Dao system or verified gameplay floor for either. PR #129 builds the deterministic [three-path ladder and reserves](specs/p2-2-cultivation-paths.md) ([DEC-177](decisions.md#cultivation-paths)) in `MurimCore` and displays health and trained reserves in the [Lotus Guard HUD](references/hud/README.md) (no cultivation methods or menus). Under [DEC-179](decisions.md#cultivation-systems-expansion), **all further cultivation implementation code is paused after PR #129 until Phase 1 (`v0.4.0–v0.7.0`) ships.** P2-2 introduces cultivation, tribulations and sword flight; P2-5 opens the Radiant Celestial Courts. This charter makes no change to Phase 1 or the [release order](decisions.md#roadmap-order).

**What binds.** The [vision](vision.md#2-travel-and-cultivation) sets three independent paths of nine named realms and leaves tuning open. This charter locks nine realms per path under [DEC-178](decisions.md#cultivation-baseline) and expands the individual cultivation systems under [DEC-179](decisions.md#cultivation-systems-expansion) through six modular guides under [`docs/cultivation/`](cultivation/README.md). Where any detail conflicts with a child guide, the locked `DEC-178`/`DEC-179` invariants here govern. All numeric curves, costs, timers and rates remain **on trial** in data until paired P2-2 specs ([PROC-001](decisions.md#standing-rules)) adopt them. This document grants no release approval.

### Modular system guides (`DEC-179`)

Use [`docs/cultivation/README.md`](cultivation/README.md) as the master cross-reference for all 30 implementation goals (`CUL-01..30`) and 38 acceptance cases (`C01..38`). Each subsystem guide owns the detailed rules, trial values and `MurimCore`/`MurimGame` boundaries for its slice:

| System guide | Goals owned | Core systems fleshed out | Acceptance cases |
|---|---|---|---|
| **[Cultivation Systems Index](cultivation/README.md)** | `CUL-01..30` | Governance matrix (Locked vs. On Trial vs. Deferred), `CUL` and `C` cross-references | `C01–C38` |
| **[1. Methods and Training](cultivation/methods-and-training.md)** | `CUL-03`, `CUL-04`, `CUL-20` *(evolving methods only)* | 4 Method Grades, 3 Method Styles, evolution-first progression, lossless switching + re-attunement, quiet seclusion-based stage cultivation, world-clock discipline, Hua Yan Untrained start | `C01`, `C03`, `C04`, `C06`, `C11`, `C26` |
| **[2. Dao and Domains](cultivation/dao-and-domains.md)** | `CUL-06`, `CUL-07`, `CUL-08`, `CUL-09`, `CUL-10`, `CUL-23` | 15-Dao starter catalog with Orthodox & Unorthodox readings, 5 depths, Essence breadth cost, tactile Domains, Unity Polarity Flips, Peaceful Synthesis & Volatile Combat Skill Fusion | `C02`, `C03`, `C04`, `C05`, `C08`, `C22`, `C27`, `C28` |
| **[3. Combat Arts and Synergy](cultivation/combat-arts-and-synergy.md)** | `CUL-11..16`, `CUL-22` | Soft-capped street Body speed & explosive athletics, 4 Body Transformation families (no bonus stacking), Essence realm milestones, 3-stage capped Soul Erosion, Phantom Arts & Dark Soul Arts, 5–9 form lineages, organic synergy & Hybrids | `C08`, `C12–C20`, `C23–C25`, `C29`, `C30`, `C31` |
| **[4. Breakthroughs and Immortality](cultivation/breakthroughs-and-immortality.md)** | `CUL-17`, `CUL-18`, `CUL-19`, `CUL-27`, `CUL-05` *(mid-trial)* | Repairable `Flawed`/`Solid`/`Flawless` Foundations, Dao Heart & Heart Demons, 3/6/9-wave live Tribulations, opt-in Tempering, Intruder Escalation, Minor/Severe injuries + 3 cures, immortality & non-cultivating Tactical Projections | `C01`, `C02`, `C06`, `C09`, `C32`, `C33`, `C34` |
| **[5. Alchemy and Resources](cultivation/alchemy-and-resources.md)** | `CUL-02` *(ambient qi)*, `CUL-03` *(materials)*, `CUL-21` | 3 path material families, optional personal alchemy (4 Purity Grades, recipe + practice only), Body medicinal baths, Tiers 7–9 Pill Tribulations, stagnation + diminishing returns, Regional Ambient Qi tiers, 50% Soul restorative cap | `C06`, `C11`, `C21`, `C35`, `C36` |
| **[6. World, Presentation and NPCs](cultivation/world-presentation-and-npcs.md)** | `CUL-05`, `CUL-24..26`, `CUL-28..30` | 4 Sect Seats & unaffiliated parity, active Sensing vs. Concealment, confirmed P2-2 autonomous Shuangjin NPCs, blade-stored flight charge, early Realms 3–4+ visible xuanhuan spectacle, `DEC-168` Vermillion Deep hooks, UI & verification | `C07`, `C09`, `C10`, `C11`, `C17`, `C25`, `C37`, `C38` |

### Owner direction — core pillars (`DEC-178`, 28 December 2026)

| Area | Locked design choice |
|---|---|
| **Paths** | Three independent nine-realm paths (Body, Essence, Soul), each sufficient for immortality. Equal progress on all three costs triple the work and resources and earns the full combined benefits. |
| **Insight** | Shared personal understanding across five depths, separate demonstrations on each path, Dao gates strictly at Realms 4, 7 and 9, and increasing comparison difficulty with Dao breadth for Essence cultivators. |
| **Combat** | Tiered Dao skills, Body fatigue ending at a 40% penalty (`60%` effective stats), Phantom Arts with visible physical clues, innate-strength spiritual backlash, slow Soul Essence recovery and action-driven situational counters. |
| **World** | NPC cultivators can surpass the player under the exact same rules. Observers estimate rank per path and can misjudge rank. |

### Owner direction — system expansions (`DEC-179`, 29 December 2026)

| Area | Approved expansion |
|---|---|
| **Methods & Training** | 4 Method Grades (`Common → Sect → Grand → Supreme`, no realm cap), 3 Method Styles (`Orthodox`, `Self-Reliant`, `Unorthodox`), evolution-first `CUL-20`, lossless switching with transition seclusion + re-attunement, **quiet player-selected seclusion for stage advancement (no purposeful stage drills)** on the ordinary world clock, and **Hua Yan starts ordinary and Untrained in all 3 paths**. |
| **Dao & Domains** | 15 canonical starter Daos (5 Elements, 4 Martial, 3 Abstract, 3 Craft) each with Orthodox and Unorthodox readings; tactile battlefield Domains with **Unity Polarity Flips**; **Peaceful Dao Synthesis** (new Dao) alongside **Volatile Mid-Combat Skill Fusion** (high-risk combat finisher). |
| **Combat & Dark Soul Arts** | Soft-capped street Body sprint speed paired with explosive athletics; 4 Body Transformation families (max 1 active combat form + ≤1 orthogonal utility layer, zero bonus stacking); Essence visible realm milestones; **3-stage capped Soul Erosion** (`Rattled → Fractured Focus → Vulnerable Mind`); approved Dark Soul Arts (**Coercive Soul-Searching** non-lethal on settled residents; **Echo Vessels** from ancient ruins/battlefields/`DEC-168` sea-demons only); 5–9 form martial lineages + 3-phase mastery; organic cross-path synergy + explicit Hybrids. |
| **Breakthroughs & Immortality** | Per-realm Foundation Quality grades (**Flawed** [always repairable], **Solid**, **Flawless** via Peak over-tempering); **Dao Heart** stability & Heart Demon waves at Realms 4/7/9; escalating **3 / 6 / 9-wave** live Heavenly Tribulations with style modifiers, **opt-in Tribulation Tempering**, and **Intruder Escalation** (non-lethal settled residents, civic heat in towns); **Minor Strain vs. Severe Injury** with 3 cure routes; Realms 6–9 **non-cultivating Tactical Projections**. |
| **Alchemy & Resources** | 3 path-distinct material families; optional personal alchemy (**Flawed / Standard / Pure / Peerless** purity, recipe + practice + ingredients only); **Body Medicinal Baths**; Tiers 1–6 seclusion brewing vs. **Tiers 7–9 live Pill Tribulations**; dual stagnation + diminishing returns; 4-tier **Regional Ambient Qi Quality** (no second energy currency); **50% Soul restorative hard cap** (`4 days → ≥2 days` min). |
| **World, Flight & Spectacle** | 4 Sect Seat traditions (`Snowmelt Abbey`, `Redleaf Hall`, `Cloudstep Hall`, `Sunken Court`) with unaffiliated Realm 9 parity; active Sensing vs. Concealment; **P2-2 autonomous cultivation confirmed** for a small named Shuangjin circle; **Realm 4 Wind Riding & Realm 7 Sword Flight locked to a blade-stored flight charge** on any path; **earlier visible xuanhuan spectacle from Realms 3–4+** with `DEC-167` readability checks; `DEC-168` Vermillion Deep hooks; **cultivation code paused after PR #129 until Phase 1 ships**. |

### Explicitly deferred / out of scope (`DEC-179`)

Do not design or implement any of the following without a new owner decision:
- **Purposeful stage-training drills** (stage cultivation is quiet, player-selected seclusion).
- **Constitutions, bloodlines, and master-memory inheritances** (`CUL-20` covers evolving cultivation methods only).
- **Time-dilation seclusion rooms** and **Mortal Walks / voluntary self-sealing**.
- **Exact meditation-board UX (`CUL-08`)** and **exact breadth-comparison drill UX (`CUL-09`)** (underlying rules are locked; UI interaction design is deferred to paired P2-2 product/UI specs).
- **Domain Shattering / True Essence sacrifice** and **Deviant Foundations / forced Severing lockouts**.
- **Cauldron, furnace, and acquirable flame/heat-source gear tracking**, **meridian/acupoint charts & acupuncture**, and **permanent parallel-cultivating Split Vessels/Avatars**.
- **Separate side-systems:** Forging/Natal Artifacts, Formations/Restrictions/Talismans, Overdrive/Vessel-Burning gates, and Puppets/Constructs.
- **World/scope boundaries:** Identity disguises, dedicated story rivals, NPC-to-NPC rumor networks, full sect joining/strongholds (`v0.7.0`/`P2-4`/deferred), Spirit Mounts, unspecified Vermillion Deep species/territories (`DEC-168`), save-menu timing, and the sword-flight `Q` keybind clash (open for paired P2-2 specs).

---

## Three questions about a cultivator

| Question | What answers it | What can change independently |
|---|---|---|
| How much power can they bring to bear? | Realm and stage in the path they actually use | A strong body can carry a novice soul. |
| What do they understand? | A personal record of truths discovered within each Dao | A mortal may understand Water more deeply than an immortal. |
| Can they execute it here? | Practice with a particular technique, medium and circumstance | A sword master still has to learn how to redirect force with an empty hand. |

**Body, Essence and Soul each have nine realms.** Each realm runs Early → Mid → Late → Peak, giving 36 stages per path (108 across all three). Untrained sits outside the ladder, and **Hua Yan begins ordinary and Untrained in all three paths**. One complete path suffices for immortality; no player ever needs all 108 stages. Training one path grants no automatic progress to the others.

### Why most cultivators specialize

Most Yunchuan cultivators sustain one path; some divide effort across two; very few attempt all three. **For equal progress from the same starting point, two paths require twice the training work and twice the resources, and three require three times each** (e.g., `10 sessions / 6 measures` for one path, `20 / 12` for two, `30 / 18` for three — trial values; see [Methods and Training](cultivation/methods-and-training.md)). Materials differ by path ([Alchemy and Resources](cultivation/alchemy-and-resources.md)).

Ordinary income supports roughly one active path. Adding a path leaves individual stage costs unchanged, and a cultivator can pause any secondary path with **zero upkeep tax, zero rank loss and zero extra failure risk**. **Mastering all three paths should remain rarer than ascending to immortality:** a triple immortal survives nine heavenly tribulations, gathers three distinct supply lines and proves each path separately while other cultivators pursue their own ambitions. The rare cultivator who succeeds earns the full combined benefit of all three paths—while keeping all reserves independent and every penalty honest.

---

## Signature arts of each path

Everyone can comprehend a Dao. **Essence cultivators cast Dao skills. Body cultivators develop body refinement techniques. Soul cultivators practice Phantom Arts and spiritual strikes.** Full combat rules, 5–9 form martial lineages, 3-phase technique mastery (`Deliberate → Reliable → Adaptive`), organic cross-path synergy and explicit Hybrid Techniques live in [Combat Arts and Synergy](cultivation/combat-arts-and-synergy.md).

### Essence · Dao skills

Dao depth governs **which skills** and **which tiers** an Essence cultivator can learn; technique practice governs reliability; maximum capacity determines whether a full reserve can pay; current reserve determines whether they can cast now. Every check runs separately: a failed check spends **zero Essence**, names the unmet requirement and never silently substitutes a lower tier. Learned lower tiers stay selectable, and demanding casts keep visible, interruptible preparation even at Unity.

**The cost of breadth (`CUL-09`).** Every distinct known Dao at Glimpse or deeper makes advancing Essence mastery harder—requiring **1 fresh comparison per other known Dao** at each step after Glimpse (`Understanding`, `Embodiment`, `Domain`, `Unity`). Multiple readings of Water count once; Body and Soul advancement and base stage costs stay unaffected. For example, Fire alongside Water and Sword owes `2` comparisons per step (`8` total for Fire Unity), regardless of whether Essence training began early or late. Missing comparisons are always shown upfront; exact drill UI is deferred to paired P2-2 specs ([Dao and Domains](cultivation/dao-and-domains.md)).

| Skill tier | Minimum Fire mastery | Control learned | Trial Essence cost | First castable (full reserve) |
|---|---|---|---:|---|
| **Fireball I** | Glimpse | Gather flame into a ball and release along a straight line. | 25 | Essence 1 Early (`100`) |
| **Fireball II** | Understanding | Predict spread and set burst distance. | 100 | Essence 1 Early (`100`) |
| **Fireball III** | Embodiment | Keep flame coherent while steering in flight. | 400 | Essence 3 Early (`400`) |
| **Fireball IV** | Domain | Split flame and guide several bursts around obstacles. | 1,600 | Essence 5 Early (`1,600`) |
| **Fireball V** | Unity | Reconcile containment and release; draw scattered flames into one burst. | 6,400 | Essence 7 Early (`6,400`) |

Different skills within one Dao follow the same separate checks (illustrative Water lineage):

| Water mastery | Skill available to learn | What changes in play |
|---|---|---|
| **Glimpse** | Draw Dew | Gather scattered moisture into a small moving bead. |
| **Understanding** | Cutting Jet | Concentrate a stream along a chosen line. |
| **Embodiment** | Returning Current | Bend the stream around a moving guard during the cast. |
| **Domain** | Divided River | Route several currents independently through a crowded landing. |
| **Unity** | Tide Reversal | Absorb an incoming surge and release its pressure in the opposite direction. |

Under `DEC-179`, Essence progression also unlocks visible realm milestones: internal pulses and subtle coating (Realms 1–2), **visible qi shrouds/armor and elemental weapon/shield constructs (Realms 3–4)**, mid-fight ambient draw and split routing (Realms 5–6), and localized spatial pressure and air-standing (Realms 7–9) ([Combat Arts and Synergy](cultivation/combat-arts-and-synergy.md)).

### Body · Refinement techniques

**Blood Essence** powers Body refinement techniques independently of mystic Essence, Soul Essence and health. Permanent Body stages raise Strength, Durability, carry load, stagger resistance and **explosive athletics** across all 36 stages while **soft-capping top street sprint speed** (`650–670 cm/s` trial) so Shuangjin's lanes, stairs, doorways and shoulder camera stay controllable ([Combat Arts and Synergy](cultivation/combat-arts-and-synergy.md)).

Refinements organize into four families: **Defensive Mantles** (such as *Bell Bronze Mantle*, trial Body 4 Early: `2×` strike force, `0.5×` physical damage taken, `5/s` Blood Essence drain, slower turns), **Kinetic Burst Forms** (*Bowstring Sinews*), **Yielding Counter Frames** (*Hollow Reed Frame*), and the high-realm **Qi Siphon Ring** utility layer (broadcasts presence without stacking attack/defense). A cultivator may hold **at most one active combat form** at a time (zero damage/defense stacking), plus at most one orthogonal utility layer. Forms occupy no equipment slot, cannot be disarmed, preserve Hua Yan's locked costume (`DEC-173`) and allow voluntary release.

| Blood Essence remaining | Effective trained physical stats | Condition and effect |
|---|---:|---|
| Above 50% | 100% | Fresh |
| Above 25% through 50% | 100% | Visible fatigue |
| Above 10% through 25% | 90% | Labored breathing |
| Above 0% through 10% | 75% | Severe fatigue |
| Empty (0%) | 60% | Forced release of all sustained Body forms before next action |

Apply only the single matching tier to trained values, then active form bonuses once (e.g., `100` trained Strength with Bell Bronze Mantle yields `200` fresh, `180` at `25%`, `150` at `10%`, and `60` on collapse). Exhaustion causes no injury; Untrained Body has no reserve and incurs no penalty.

### Soul · Phantom Arts, erosion and dark arts

At the ferry, a pursuer sees Hua Yan run down both gangplanks—only one plank bows under her weight. **Phantom Arts** (`Borrowed Footsteps`, `Stolen Beat`, `Empty Threat`) spend **Soul Essence** to distort perception, timing or perceived danger while **never bearing weight, dealing physical damage or triggering traps**. Even at Unity, every Phantom Art preserves **at least one visible physical clue** legible with sound off and effects reduced, and never alters player inputs, hit timing or the simulation clock.

| Proposed Phantom Art | What the target perceives | Physical clue and response |
|---|---|---|
| **Borrowed Footsteps** | A second runner takes a side lane. | Only the real runner disturbs puddles or dust. |
| **Stolen Beat** | A backswing seems to hang an extra beat. | The planted foot compresses the ground cloth on time. |
| **Empty Threat** | A phantom spear thrusts from the flank. | The phantom shaft passes through a reed screen without bending it. |

- **3-stage capped Soul Erosion (`CUL-14`):** Direct soul strikes ignore physical armor and mystic reserves, meeting innate soul strength and active wards (such as a charged *Clear Bell Pendant*). Penetrating strikes step through **Rattled → Fractured Focus → Vulnerable Mind (Hard Cap)**—never preventing retreat, hiding clues or erasing memories/Dao/ranks, and recoverable via rest or healer even with Soul Untrained.
- **Innate-strength backlash:** Triggers **only** when superior *innate* soul strength repels a committed heavy strike (interrupting concentration and applying recoverable caster erosion while keeping the cost spent)—never from a ward, feint or illusion.
- **Slowest reserve recovery (`CUL-02`, `CUL-21`):** Soul Essence recovers **only in safe seclusion** (trial: `25%/day`, `6.25%` per 6 h, 4 days empty-to-full; zero combat recovery). Rare Soul restoratives can at most **halve** seclusion recovery time (`≥2 days` minimum) with a strict stagnation cooldown ([Alchemy and Resources](cultivation/alchemy-and-resources.md)).
- **Approved Dark Soul Arts (`DEC-179`):** **Coercive Soul-Searching** extracts concealed memories from subdued targets at steep backlash, Dao Heart strain and Yamen/sect law risk (**strictly non-lethal** on settled residents). **Echo Vessels** bind lingering martial remnants strictly from ancient ruins, battlefields or `DEC-168`-gated Vermillion Deep sea-demons—**never** settled human residents ([Combat Arts and Synergy](cultivation/combat-arts-and-synergy.md)).

---

### Comparing equally advanced specialists

| Attribute | Essence | Body | Soul |
|---|---|---|---|
| Physical offense | Low | Exceptional | Low |
| Mystic offense | Exceptional | Limited | Limited |
| Spiritual offense | Limited | Limited | Exceptional |
| Physical defense | Moderate | Exceptional | Low |
| Spiritual defense | Moderate | Low | Exceptional |
| Versatility | Exceptional | Moderate | High |
| Resource recovery | Moderate | Fast | Very slow |
| Sustained combat | High | High | Low |
| Learning difficulty | Very high | Moderate | High |
| Primary weakness | Dao comprehension | Exhaustion | Resource depletion |

### Situational advantages

No automatic path rock-paper-scissors damage bonus or summed power score exists; advantages come from tactics, spacing and terrain:

| Favored path | How it gains the advantage | How the opponent can reverse it |
|---|---|---|
| **Essence against Body** | Control distance and terrain until the opponent drains Blood Essence closing the gap. | Use cover, release the form early and interrupt a cast at close range. |
| **Body against Soul** | Close quickly and break spiritual contact with an explosive strike. | Catch the charge with a phantom before contact and exploit weak spiritual defense. |
| **Soul against Essence** | Distort the apparent target or snap concentration during a demanding cast. | Break contact, bait an expensive strike with a ward or answer with a fast, familiar tier. |

### Resources and execution

Maximum Essence doubles every major realm across stages `s = 0..35` (*trial:* `starting capacity × 2^(s/4)` — `100` at Early 1, `200` at Early 2, `~336` at Peak 2, `400` at Early 3, `~5,382` at Peak 6, `6,400` at Early 7, `~43,054` at Peak 9; keep full internal precision). Regional **Ambient Qi Quality** (`Ordinary → Favorable → Rich → Celestial`, no second energy currency) shapes circulation and Orthodox seclusion speed ([Alchemy and Resources](cultivation/alchemy-and-resources.md)).

**One principle, three applications.** Against a charging opponent, Body redirects impact through contact, Essence bends currents at range and Soul distorts perceived footing. Reserves never cross-pay, and explicit Hybrid Techniques declare every path contribution and deduct each stated reserve once.

| Path | What the cultivator trains | Reserve & recovery | Quiet seclusion focus |
|---|---|---|---|
| **Body** | Breath, sinew, bone and bearing/releasing force | Blood Essence (lulls & rest; fastest) | Steady breath, sinew, and bone conditioning with tempering supplies or baths. |
| **Essence** | Meridians and dantian energy storage/refinement | Essence (circulation + Ambient Qi surroundings) | Unbroken dantian circulation drawing on local Ambient Qi and spirit herbs/jades. |
| **Soul** | Awareness, memory, intention and integrity of self | Soul Essence (safe seclusion only; slowest, ≥2 d floor) | Silent inward focus and awareness consolidation with calming incenses or teas. |

---

## What each breakthrough changes

Read **down one column** for a complete life; rows compare scale across paths. Each entry grants a new world capability on entering Early (Mid improves efficiency, Late sustains under interference, Peak proves control). **Realm names and Dao depths are separate:** `Soul 5 (Soul Domain)` grants no Domain comprehension, and `Essence 7 (Dao Integration)` still requires Embodiment proof. All three paths reach immortality on entering **Early Realm 9** (Peak 9 is the cap; no 10th realm).

| Realm | Body | Essence | Soul |
|---:|---|---|---|
| 1 | **Body Tempering** · Keep footing on a pitching deck. | **Essence Gathering** · Sense and draw a nearby current of essence. | **Consciousness Awakening** · Isolate a sound in a crowd. |
| 2 | **Tendon Transformation** · Return a landing’s force into the next leap. | **Foundation Establishment** · Send a pulse through a held tool to find a blockage. | **Spiritual Perception** · Recall the sequence of a witnessed movement for practice. |
| 3 | **Bone Forging** · Brace a failing beam while others escape. | **Core Formation** · Bank enough essence to sustain a lantern through a flooded passage. | **Sea of Consciousness** · Follow a familiar presence beyond a wall. |
| 4 | **Marrow Cleansing** · Redirect a load through the whole body without crushing fragile footing. | **Nascent Spirit** · Maintain a stable current outside the body to turn a jammed wheel. | **Soul Palace** · Distinguish a lingering intention from a living presence. |
| 5 | **Blood Refinement** · Feel stress travel through a bridge and find its weak joint. | **Spirit Transformation** · Shape a current around a moving boat. | **Soul Domain** · Enter a willing companion’s memory to examine a shared event. |
| 6 | **Golden Body** · Keep moving and carrying others through punishing cold. | **Void Refinement** · Link scattered formation stones across a courtyard. | **Spiritual World** · Scout beyond a closed gate while the body remains exposed. |
| 7 | **Divine Physique** · Anchor a collapsing span long enough for an evacuation. | **Dao Integration** · Lay a sustained path through a violent crosswind. | **Divine Consciousness** · Guide several separated companions through mist at once. |
| 8 | **Indestructible Body** · Divert a landslide into an empty ravine. | **Heavenly Ascension** · Turn a storm surge away from a harbor. | **Boundless Consciousness** · Trace a citywide illusion to the mind sustaining it. |
| 9 | **Immortal Body** · Rebuild from a surviving imprint in matter. | **True Immortal** · Reconstitute around a current carrying one’s signature. | **Immortal Consciousness** · Restore the body from a coherent memory of self. |

### Training, methods, seclusion and alchemy

Full mechanics live in [Methods and Training](cultivation/methods-and-training.md) and [Alchemy and Resources](cultivation/alchemy-and-resources.md):

1. **Methods (4 grades, 3 styles, evolution-first `CUL-20`).** Unaffiliated travelers can start and finish any path. Methods span **Common → Sect → Grand → Supreme** grades (no realm cap—lower methods evolve upward via world catalysts and breakthroughs) across **Orthodox** (ambient harmony, civic standing), **Self-Reliant** (inner furnace, higher material appetite, harsher tribulations, suppression resistance) and **Unorthodox** (faster bursts, stagnation & Dao Heart strain, law/karma heat, strictly non-lethal on settled residents). Switching methods is lossless on all ranks and Dao proofs, requiring a previewed transition seclusion and a short **re-attunement** ramp. **Constitutions, bloodlines and master-memory inheritances are deferred (`DEC-179`).**
2. **Seclusion-based stage cultivation (`CUL-03`, `CUL-04`).** Advancing stages (`Early → Mid → Late → Peak`) is deliberately a quiet, solitary seclusion affair—there are no purposeful stage drills or field chores. The player enters seclusion, selects which path(s) to cultivate and how long to sit, commits path supplies, and lets Yunchuan's clock advance. Seclusion previews elapsed world hours, supplies, likely progress, risks and expiring commitments, supports safe checkpoint interruption, and runs on the ordinary clock with **no time-dilation rooms** and **no forced mortal aging**.
3. **Materials, optional alchemy & Body baths (`CUL-21`).** Body, Essence and Soul use distinct, non-interchangeable material families with renewable Yunchuan sources or slower substitutes (shared with NPCs). Town apothecaries sell reliable `Standard` drafts so non-alchemists reach Realm 9 cleanly. Optional personal alchemy depends strictly on **recipe mastery, alchemy practice and ingredient quality** (no cauldron or flame equipment tracking), unlocking **Flawed / Standard / Pure / Peerless** purity grades, tailored **Body Medicinal Baths** (purging stagnation and polishing Peak foundations), and live **Tier 7–9 Pill Tribulations** (Tiers 1–6 resolve in seclusion). Dual **stagnation** and **per-formula diminishing returns** stop pill spamming, and **no pill ever grants Dao insight or bypasses a gate**.

---

## Discovering a Dao

Full catalog and rules live in [Dao and Domains](cultivation/dao-and-domains.md). Yunchuan's P2-2 starter catalog defines **15 canonical Daos**—**5 Elements** (`Water`, `Fire`, `Wind`, `Earth`, `Lightning`), **4 Martial** (`Sword`, `Saber`, `Spear`, `Palm`), **3 Abstract** (`Stillness`, `Life & Death`, `Karma`) and **3 Craft** (`Forging`, `Medicine / Alchemy`, `Calligraphy`, each requiring one proof **outside its craft** to register). Every Dao offers both an **Orthodox** and an **Unorthodox** reading (counting as one Dao identity; Unorthodox readings honor non-lethal residents and incur Dao Heart/law fallout). All discovery comes from normal exploration, combat, crafting and relationships (**Mortal Walks / voluntary self-sealing are skipped**).

### From a moment to a truth

| Step | What the player sees or does | What persists |
|---|---|---|
| **Notice** | Witness a pattern in exploration, combat, crafting or relationships (at least two reachable sources per required idea). | A remembered moment with context and cause; identical repeats add no new evidence. |
| **Reflect** | In meditation, place memories side by side and choose an interpretation *(exact meditation-board UX deferred to paired P2-2 specs)*. | Chosen reading and supporting memories; unused interpretations remain available. |
| **Test** | Carry a visible hint into Yunchuan and test it in any equivalent situation. | Action, conditions and outcome; closed locations never block progress. |
| **Revise** | Failed tests report concrete feedback (*"You gave ground, but the point stayed on line"*). | All memories persist; wrong theories cause zero cultivation injury. |
| **Apply** | Passing establishes personal comprehension and a demonstration on the specific path used. | Shared personal depth plus separate per-path proof; solved repeats add no duplicates. |

### Five depths of comprehension

| Depth | Evidence of understanding | Example using Water |
|---|---|---|
| **Glimpse** | Recognize a recurring pattern. | Notice reeds bending and springing back. |
| **Understanding** | Predict the result and deliberately reproduce it. *(Realm 4 gate.)* | Choose the moment to slacken a line before the wake arrives. |
| **Embodiment** | Apply it instinctively when circumstances change. *(Realm 7 gate.)* | Redirect a surprise thrust on uncertain footing without setting up a drill. |
| **Domain** | Coordinate the principle across several interacting targets. *(Realm 9 gate.)* | Guide several linked floats around a piling as one changes course. |
| **Unity** | Reconcile opposed expressions and flip polarity on demand. | Yield to a wave, then flip to Surge and drive the boat clear. |

**Peaceful Synthesis vs. Volatile Mid-Combat Skill Fusion (`CUL-10`).** Combining two Daos peacefully records under both parents first (zero breadth cost) and only founds a rare third Dao (e.g., `Sword + Water → Continuity`, `Fire + Earth → Crucible`, `Wind + Lightning → Tempest`) after irreducible proof—preserving both parents and previewing the `+1` Essence breadth cost beforehand. Separately, **Volatile Mid-Combat Skill Fusion** lets a cultivator force two known Daos together mid-fight into one high-cost, visibly telegraphed, interruptible finisher (zero new Dao created; Soul steadies timing, Body holds recoil; interruption triggers spent-reserve + recoil/erosion/Minor Strain backlash without deleting ranks or Daos). **Domain Shattering / Essence sacrifice is skipped.**

---

## Breakthroughs, tribulations and immortality

Full rules live in [Breakthroughs and Immortality](cultivation/breakthroughs-and-immortality.md). Reaching Peak never auto-triggers a trial. Every crossing tests the **destination realm** via a playable path-native trial after a full **Peak Foundation Review** (free retreat until committed). **Dao gates and live Heavenly Tribulations occur strictly when entering Realms 4, 7 and 9**—zero hidden Dao gates on Realms 1, 2, 3, 5, 6 and 8:

| Entering | Minimum depth *(on advancing path)* | Live Heavenly Tribulation | Example qualifying proof |
|---:|---|---|---|
| **4** | Understanding | **3 waves** · Prediction | Apply Forging’s cycle of strain and recovery to the body under a changing load. |
| **7** | Embodiment | **6 waves** · Adaptation | Recover a disrupted essence circuit by yielding to an unexpected surge. |
| **9** | Domain | **9 waves** · Coordination | Keep conflicting memories coherent through an attack on the soul. |

- **Foundation Quality (`CUL-17`):** Every crossing records **Flawed** (rushed with stagnation/Flawed pills; mild deficit, **always repairable later** via cleansing baths/remedies/re-tempering), **Solid** (clean baseline), or **Flawless** (voluntary Peak over-tempering or clean **Opt-In Tribulation Tempering**).
- **Dao Heart & Heart Demons (`CUL-17`, `CUL-18`):** Shared **Clear / Unsettled / Strained** stability tracks oaths, unorthodox arts, dark Soul arts and vendettas; strained Dao Hearts inject path-native Heart Demon waves into Realm 4/7/9 trials.
- **Live Tribulations, Tempering & Intruder Escalation (`CUL-18`):** Self-Reliant and Unorthodox methods face fiercer storms. Cultivators may opt into **Tribulation Tempering** (bracing a strike cleanly for Flawless polish, risking Severe Injury on failure). Intruders entering an active Tribulation Zone escalate storm intensity and are struck too—while **settled human residents are strictly incapacitated, never killed**, and city tribulations trigger heavy Yamen/sect law heat.
- **Tiered Injuries & Three Cures (`CUL-19`):** Failures preserve Peak, Dao proofs and techniques while applying **Minor Strain** or **Severe Injury** (*Fractured Foundation*, *Blocked Channel*, *Persistent False Echo* — impairing combat and blocking breakthroughs on the injured path only). Three cure routes always exist: paid infirmary/apothecary, crafted remedy/bath, or **always-available silver-free supervised time rehabilitation**.
- **Immortality & Non-Cultivating Projections (`CUL-27`):** Early Realm 9 grants immortality on any single path (Body matter imprint, Essence signature current, Soul coherent memory); additional immortal paths add alternate anchors, never extra automatic lives. Hostile seals always permit solo path-native escape (plus a time-cost fallback). Realms 6–9 allow single-path **Tactical Projections** (scout/decoy/anchor) strictly barred from meditating, training or cultivating in parallel.

---

## Domains, duels, witnesses and NPC cultivators

Full details live in [Dao and Domains](cultivation/dao-and-domains.md) and [World, Presentation and NPCs](cultivation/world-presentation-and-npcs.md).

- **Tactile Domains (`CUL-23`):** A Domain governs everyone inside—including allies and the caster—previews its boundary and direction before resolving, preserves three counterplay answers (leave, interrupt source, exploit rule), and at **Unity** supports telegraphed **Polarity Flips** (`Yield ↔ Surge`, `Hearth ↔ Blaze`, etc.). Overlapping Domains resolve deterministically regardless of activation order (`C08`): disjoint scopes coexist; on contested channels, deeper relevant comprehension sets direction within sustainable power while equal opposed control stalemates as both pay; exhausting one reserve removes only that Domain.
- **Path-in-use duels (`CUL-22`):** Compare only the paths actually used. A one-realm gap demands preparation and execution; two realms usually requires a specific weakness or terrain trap. Retreat remains possible.
- **Four Sect Seats & unaffiliated parity:** **Snowmelt Abbey** (Orthodox Stillness/Water/Soul), **Redleaf Hall** (Orthodox/Self-Reliant Fire/Saber/Body), **Cloudstep Hall** (Orthodox Wind/Sword/Essence) and **Sunken Court** (Unorthodox/Self-Reliant Karma/Life & Death/Soul) anchor regional traditions and Rich Ambient Qi grounds accessible via favor, trade or outer trials without ever locking unaffiliated travelers out of Realm 9. Future **Vermillion Deep** hooks (sea-demon tempering essences, abyssal echoes) remain gated on [DEC-168](decisions.md#the-vermillion-deep).
- **Active Sensing vs. Concealment (`CUL-24`):** Observed deeds, active Soul-driven Sensing and hearsay stay distinct per path from true rank. Learned Concealment hides rank (leaving identity visible; disguises remain out of scope) until a public feat exposes the used path.
- **Autonomous NPC cultivators (`CUL-25`, confirmed for P2-2):** Starting with a small named circle of Shuangjin residents (ferryman, martial instructor, smith, shrine attendant), cultivating NPCs advance deterministically offscreen on identical costs, harvests, Dao gates, injuries and non-lethal resident harm rules—with zero player scaling, no dedicated rivals and no NPC rumor network.

---

## Movement, flight and visual presentation

Preserve [flight feel](flight-feel.md) ([DEC-170](decisions.md#flight-feel)) and grounded *qinggong* (`v0.5.0`). Under `DEC-179`, **Realm 4 Wind Riding** and **Realm 7 Sword Flight** are locked on **any one path** with a learned technique, powered by a **blade-stored flight charge** (replacing raw *qi* in [flight baseline](flight-baseline.md) so Body, Essence and Soul stay equal in the sky; refills in level cruise and faster on ground; empty charge preserves free cruise, safe descent and the Courts rising-petal crossing; open `Q` key clash resolved in paired P2-2 specs).

**Earlier visible *xuanhuan* spectacle (`CUL-29`, updating [art direction §9](art-direction.md#9-three-stage-cultivation-language)):**
- **Realms 1–2 (Grounded *wuxia*):** Physical response only—disturbed dust, cloth, water ripples, breath and taut posture (**no continuous glowing aura**).
- **Realms 3–4+ (Visible *xuanhuan* combat):** Localized amber-jade markings, visible qi shrouds/armor, glowing resonance halos/rings, hardened bronze body mantles and crisp Domain perimeters enter combat.
- **Realms 7–9 (Celestial *xuanhuan*):** Ordered celestial gold geometry, multi-wave sky tribulations and **Garden of Immortals** harmony (`ART-RULE-004`).

Across all realms, exits, attack telegraphs, Domain boundaries, Phantom clues and dark-doorway crossings must remain readable at the `2–6 m` shoulder camera on **Epic and Low** presets with **normal and reduced effects** ([DEC-167](decisions.md#visual-production-contract), [visual fidelity](visual-fidelity.md)), while preserving Hua Yan's locked costume (`DEC-173`). Seclusion shows all three paths side by side (stage, reserve, foundation forecast, Dao Heart, stagnation/injuries, per-path & combined materials—never a combined power level); combat HUD stays quiet.

---

## Research notes

*Per [ART-RULE-003](decisions.md#art-sourcing-rules) and [DEC-016](decisions.md#vision-decisions), this section is the sole place external web-novel references are cited. Every mechanic adopted in Yunchuan is translated into 100% original terminology and design; no novel names, sects, relics or IP ship in Murim.*

Reviewed 28–29 December 2026 across five comparative xianxia/xuanhuan studies:

| Source studied | Mechanical patterns observed | Yunchuan original translation (`DEC-178` / `DEC-179`) & what Murim declined |
|---|---|---|
| ***Desolate Era*** *(Book 1 ch. 8, Book 36 ch. 5)* | Multi-discipline synergy motivates body refiners to study qi/treasures; apex sword arts demand deep multi-faceted Sword Dao insight separate from raw energy. | **Adopted:** Separate personal Dao comprehension vs. technique execution vs. path rank; organic cross-path synergy while keeping every single path independently viable to Realm 9. |
| ***Renegade Immortal*** *(ch. 253, 271, 325 & full mechanics study)* | Ordinary craft/life catalyzes evolving Life & Death, Karma and Stillness Domains; qualitative internal state shifts across realms; Dao Heart & Heart Demons; dark soul arts & remnant vessels; dual-body splits; spatial restrictions & natal treasures. | **Adopted:** 15-Dao catalog with Orthodox/Unorthodox lenses (`Life & Death`, `Karma`, `Stillness`, Craft Daos); Dao Heart & Heart Demon waves; bounded Dark Soul Arts (`Coercive Soul-Searching` non-lethal on residents; ruin/Deep `Echo Vessels`); non-cultivating Realms 6–9 Tactical Projections. **Declined/Deferred:** Mortal Walks/self-sealing, Domain Shattering, Deviant Foundations/Severing, parallel-cultivating Avatars, Formations/Restrictions, Natal Artifacts, second celestial energy currency. |
| ***Against the Gods*** *(ch. 46 & full mechanics study)* | Distinctive inheritances reshape energy character; escalating risk/reward vessel overdrive gates; meridian/acupoint blocking; poison/corrosive contrast; contested secret realms & dual-use qi crystals; time-compression sanctuaries. | **Adopted:** Distinct Method Styles (`Orthodox`/`Self-Reliant`/`Unorthodox`) & Medicine/Toxin Unorthodox lens (non-lethal on residents); organic Body/Soul cross-path combat synergy; explicit multi-cost Hybrid Techniques; shared world scarcity with NPCs. **Declined/Deferred:** Overdrive/vessel-burning gates, 54-point meridian/acupoint charts & acupuncture, absolute elemental/poison immunities, time-dilation seclusion rooms, birth-locked constitutions/relics. |
| ***Battle Through The Heavens*** *(ch. 110, 1315 & full mechanics study)* | Visible realm-by-realm qi manifestations (qi shroud/armor, constructs, ambient draw, air-standing); 4-tier method grading + evolving methods; volatile mid-combat elemental fusion; Tier 1–9 alchemy with Pill Tribulations, toxicity & cauldrons/flames; Soul precision for alchemy; puppet refining. | **Adopted:** 4 Method Grades (`Common → Supreme`) with evolution-first `CUL-20`; earlier Realm 3–4+ visible qi shroud/armor & Realm 7–9 milestones; **Volatile Mid-Combat Skill Fusion** (interruptible, recoil/erosion backlash, zero new Dao); optional alchemy with **Tiers 7–9 live Pill Tribulations**, stagnation + diminishing returns. **Declined/Deferred:** Cauldron/furnace/flame gear tracking, Puppet/construct refining, mandatory alchemy affinities, pocket realms. |
| ***Nine Star Hegemon Body Arts*** *(ch. 2, 2450 & full mechanics study)* | Visible body-scale/mantle transformations & non-stacking ambient resonance halos; Body Medicinal Baths purging impurities; pill purity grades (Low → Peerless); 5–9 form escalating martial lineages; multi-wave Heavenly Tribulations with opt-in Tribulation Tempering and Intruder Escalation; Heaven-favored vs. Self-Reliant philosophies. | **Adopted:** 4 Body Transformation families (hardened mantles + orthogonal `Qi Siphon Ring`, zero bonus stacking); **Body Medicinal Baths** & 4 Purity Grades (`Flawed → Peerless`); **5–9 form martial lineages**; **3/6/9-wave Tribulations** with **Opt-In Tribulation Tempering** & **Intruder Escalation** (non-lethal residents); open **Orthodox vs. Self-Reliant** method styles. **Declined/Deferred:** Distributed acupoint/star charts, innate Spirit Root/Blood/Bone birth gates, accelerated pocket herb farms, blood-bonded weapon spirits. |

---

## Verification

**First playable study (`CUL-30`).** Start with a ferry, a practice court, a smith and the Shuangjin ferryman circle. *(Use a `Body 3 Peak` test fixture strictly inside this isolated study—canonical gameplay starts Hua Yan **Untrained** in all three paths.)* Reach Realm 4 via Water or Forging, fail once, recover without silver, return to steady a load that previously defeated her, then repeat the encounter as an Essence specialist and a Soul specialist.

**Engineering & persistence (`PROC-005/006`, `CUL-05`).** Assign deterministic progression, reserves, Dao proofs, Domain overlap math, NPC progression and versioned save/load to `MurimCore`, and world interactions, VFX, UI and combat runtime to `MurimGame`. Saving and reloading mid-seclusion or mid-trial must apply costs and rewards exactly once. Automated unit/integration tests (`PROC-002`) and blind editor art review (`PROC-004`) verify acceptance; scripted packaged playtests remain retired as PR gates (`DEC-171`).

### Master acceptance cases (`C01–C38`)

| Case | Setup and expected result | Primary guide |
|---|---|---|
| **C01 · Independent ascent** | Run each path alone from Untrained through all 36 stages while the other two stay Untrained. Immortality begins at Early 9; Peak 9 permits no 10th realm. | [Methods](cultivation/methods-and-training.md), [Breakthroughs](cultivation/breakthroughs-and-immortality.md) |
| **C02 · Thresholds** | Test entering Realms 4, 7 and 9 one depth short, at threshold and above on each path. Missing proof blocks cleanly with a world lead; matching proof opens the tribulation; Realms 1, 2, 3, 5, 6 and 8 enforce zero hidden Dao gates. | [Dao](cultivation/dao-and-domains.md), [Breakthroughs](cultivation/breakthroughs-and-immortality.md) |
| **C03 · Transfer** | Prove Forging inside the forge alone (no Craft Dao registered), then under a bodily load outside the forge (registers Forging). Check Essence 4 demands a separate Essence proof; switching guiding Daos preserves earlier proofs. | [Methods](cultivation/methods-and-training.md), [Dao](cultivation/dao-and-domains.md) |
| **C04 · Revision** | Derive two valid readings from one pair of memories, fail one test with diagnostic feedback, succeed in an equivalent location elsewhere, and confirm zero memory loss and zero duplicate discovery on repeat. | [Methods](cultivation/methods-and-training.md), [Dao](cultivation/dao-and-domains.md) |
| **C05 · Depth & synthesis** | Mortal Domain insight works at small scale without a large reserve; high reserve cannot buy missing depth; a combined cut records under both parent Daos with `0` breadth increase, and founding a third Dao (`Continuity`) preserves both parents and previews `+1` Essence breadth cost. | [Dao](cultivation/dao-and-domains.md) |
| **C06 · Failure & persistence** | Interrupt seclusion, reload mid-trial and mid-rehab, and recover from failure with zero silver. Account for time and supplies once; preserve Peak and proofs; retry succeeds after treatment. | [Methods](cultivation/methods-and-training.md), [Breakthroughs](cultivation/breakthroughs-and-immortality.md), [Alchemy](cultivation/alchemy-and-resources.md) |
| **C07 · NPC progression & witnesses** | Advance the Shuangjin ferryman autonomously on identical rules with every hour, session, material and proof accounted for. Two witnesses recognize Hua Yan and hold distinct estimates until both witness her feat, leaving other paths unknown. | [World & NPCs](cultivation/world-presentation-and-npcs.md) |
| **C08 · Domain overlap** | Activate Shuangjin bridge Domains (`Water` + `Earth`) in both orders (`A→B`, `B→A`). Verify identical results for cart, spear, ally, caster and boards; stalemate on equal control while both pay; exhausting one leaves the other active; test 0-, 1- and 2-realm combat gaps. | [Dao](cultivation/dao-and-domains.md), [Combat](cultivation/combat-arts-and-synergy.md) |
| **C09 · Travel & return** | Reach the Radiant Celestial Courts crossing with each single path alone; empty blade flight charge leaves safe cruise, descent and rising-petal crossing working; solo escape works when every external immortal anchor is sealed. | [Breakthroughs](cultivation/breakthroughs-and-immortality.md), [World & NPCs](cultivation/world-presentation-and-npcs.md) |
| **C10 · Readability** | Compare ferry play before and after breakthrough; confirm remaining sessions/breakthrough readiness, cost, Domain boundary and safe exit read clearly on Epic and Low with normal and reduced effects. | [World & NPCs](cultivation/world-presentation-and-npcs.md) |
| **C11 · Scarcity** | Give player and NPC identical 10 sessions and 6 measures; verify equal progress on 1, 2 and 3 paths costs 10/6, 20/12 and 30/18 respectively, and pausing one path adds zero tax or inflation. | [Methods](cultivation/methods-and-training.md), [Alchemy](cultivation/alchemy-and-resources.md), [World & NPCs](cultivation/world-presentation-and-npcs.md) |
| **C12 · Essence curve** | With regeneration off, verify all 36 capacities match `100 × 2^(s/4)`; `25`-cost jet fires 4/8/16 times at Early 1–3; `300`-cost surge rejects Late 2 and deducts `300` once at Peak 2. | [Combat](cultivation/combat-arts-and-synergy.md) |
| **C13 · Body progression** | Same unarmed strike, sprint/burst and incoming blow before vs. after one Body stage (same gear, full Blood Essence, no active form) show higher force, athletics and durability; recovery restores exact trained stats. | [Combat](cultivation/combat-arts-and-synergy.md) |
| **C14 · Soul strikes** | Compare one soul strike against armor, charged ward and broken contact; verify distinct outcomes, Soul Essence deduction and slow recovery; Soul Water illusion leaves real water unchanged. | [Combat](cultivation/combat-arts-and-synergy.md) |
| **C15 · Dao skills & hybrids** | Equal reserves with different Water depths unlock different skills; equal depth with different reserves separates learning from casting; explicit Hybrid Techniques validate and deduct each declared reserve once. | [Combat](cultivation/combat-arts-and-synergy.md) |
| **C16 · Body refinements** | Activate Bell Bronze Mantle unarmed with Essence Untrained; verify protected hit, feint and post-exhaustion hit; equipment slots and permanent Body attributes stay untouched. | [Combat](cultivation/combat-arts-and-synergy.md) |
| **C17 · Phantom Arts** | Run ferry chase with player and NPC in either role; only the real plank bends; *Stolen Beat* passes with sound off and effects reduced while keeping hit timing intact; Untrained defender acts on clue while bewitched; empty reserve ends all phantoms together. | [Combat](cultivation/combat-arts-and-synergy.md), [World & NPCs](cultivation/world-presentation-and-npcs.md) |
| **C18 · Fireball I–V** | Verify I–V against Fire depths; Domain caps at IV; Unity separates unlearned V, Peak 6 capacity shortfall and Early 7 reserve shortfall; reject `6,399` with `0` spent, accept `6,400` once, keep IV selectable; repeat with NPC. | [Combat](cultivation/combat-arts-and-synergy.md) |
| **C19 · Blood Essence** | Reject full mantle at Body 3 Peak spending `0`; at Body 4 Early release after `6 s` leaving `70`, resume for `14 s`; bonuses apply once and drop at `0`; mystic Essence stays untouched; recovery starts only after release. | [Combat](cultivation/combat-arts-and-synergy.md) |
| **C20 · Resistance, wards & erosion** | Compare same soul strike against weak unprotected soul, charged pendant, spent pendant and strong soul at `0` Soul Essence; caster pays even on resistance; illusion adds `0` erosion and never cures prior erosion; Untrained Soul heals erosion cleanly. | [Combat](cultivation/combat-arts-and-synergy.md) |
| **C21 · Soul Essence recovery** | Start all reserves empty; confirm Soul finishes last, zero combat recovery, `6.25%` per 6 h and `100%` in 4 days baseline, and at most `50%/day` (`≥2 days` min + cooldown) with rare restoratives; save/reload adds no double credit. | [Alchemy](cultivation/alchemy-and-resources.md) |
| **C22 · Dao breadth** | Fire alone owes `0` comparisons; Fire with Water and Sword owes `2` per step (`8` total to Unity) regardless of start order; pausing clears nothing; Body/Soul proofs stay unaffected. | [Dao](cultivation/dao-and-domains.md) |
| **C23 · Body fatigue** | Cross `50%`, `25%`, `10%` and `0%` in both directions; verify mantle values (`200/180/150/60`), forced release, non-stacking recovery and Untrained exemption. | [Combat](cultivation/combat-arts-and-synergy.md) |
| **C24 · Spiritual backlash** | Committed heavy soul strike against unwarded innately stronger soul vs. weaker soul with rated charged pendant: both spend cost; **only** the innately stronger soul triggers caster backlash. | [Combat](cultivation/combat-arts-and-synergy.md) |
| **C25 · Path matchups** | Play each path pairing with and without its action/terrain counter at equal rank; confirm reversal via actions alone; triple cultivator keeps all arts but cannot cross-pay reserves or erase another path's penalties. | [Combat](cultivation/combat-arts-and-synergy.md), [World & NPCs](cultivation/world-presentation-and-npcs.md) |
| **C26 · Method grades, styles, evolution & switching** *(DEC-179)* | Confirm Hua Yan starts Untrained; evolve a `Common` method through `Sect → Grand → Supreme` via two distinct catalysts without a realm cap; switch methods mid-realm with zero lost stages/proofs, transition seclusion and `70%→100%` re-attunement; verify Orthodox, Self-Reliant and Unorthodox (non-lethal residents) modifiers. | [Methods](cultivation/methods-and-training.md) |
| **C27 · Unity Polarity Flip & readings** *(DEC-179)* | Hold both Orthodox and Unorthodox readings of Water and confirm breadth counts `1` Dao; verify Unorthodox resident non-lethality and Dao Heart/law logging; trigger a Unity Polarity Flip (`Yield ↔ Surge`) with readable telegraph, pulse cost, cooldown, order-independent overlap and counterplay with effects reduced. | [Dao](cultivation/dao-and-domains.md) |
| **C28 · Volatile Mid-Combat Skill Fusion** *(DEC-179)* | Reject unaffordable/under-depth fusion spending `0` with no single-skill fallback; execute cleanly spending declared cost once with `0` new Daos and `0` breadth change; interrupt mid-prep and verify spent reserves + recoil/erosion/Minor Strain backlash with zero rank/Dao loss; confirm solo viability alongside Body/Soul organic synergy. | [Dao](cultivation/dao-and-domains.md) |
| **C29 · Soft-capped Body speed & non-stacking forms** *(DEC-179)* | Across Body stages `1..36`, Strength, Durability, carry load and burst athletics climb while top street sprint stays within the controllable soft cap; activating a second combat form replaces rather than stacks bonuses; Qi Siphon Ring adds drain and broadcasts presence without stacking multipliers. | [Combat](cultivation/combat-arts-and-synergy.md) |
| **C30 · 3-stage Soul Erosion cap & Dark Soul Arts** *(DEC-179)* | Step through `Rattled → Fractured Focus → Vulnerable Mind` (hard cap) without blocking retreat, hiding clues or erasing progress; verify Coercive Soul-Searching backlash, law heat and strictly non-lethal resident recovery; verify Echo Vessels bind only ruins/battlefields/Deep echoes (never settled residents) with upkeep and preserved clues. | [Combat](cultivation/combat-arts-and-synergy.md) |
| **C31 · Multi-form lineages, 3-phase mastery & synergy** *(DEC-179)* | Unlock a 5–9 form lineage via separate rank and Dao checks; advance `Deliberate → Reliable → Adaptive` mastery without adding Dao depth; verify Body poise and Soul control synergy without reserve cross-payment, and atomic Hybrid billing. | [Combat](cultivation/combat-arts-and-synergy.md) |
| **C32 · Foundation quality & repairability** *(DEC-179)* | Cross Peak with stagnation to earn `Flawed` (mild trial deficit), cleanse via bath/remedy/re-tempering to repair cleanly to `Solid`, and verify Peak over-tempering or clean Opt-In Tribulation Tempering earns `Flawless`. | [Breakthroughs](cultivation/breakthroughs-and-immortality.md) |
| **C33 · Dao Heart, Heart Demons & tribulation escalation** *(DEC-179)* | Run 3-, 6- and 9-wave tribulations under Clear vs. Strained Dao Heart and across all 3 method styles; verify Heart Demon waves, Opt-In Tempering payoff/risk, Intruder Escalation, strictly non-lethal resident incapacitation and town Yamen heat. | [Breakthroughs](cultivation/breakthroughs-and-immortality.md) |
| **C34 · Tiered injuries & non-cultivating projections** *(DEC-179)* | Verify Minor Strain and Severe Injury combat impairment + breakthrough block on the injured path only, all 3 cure routes, and separation from `CUL-14` erosion; confirm Realms 6–9 Tactical Projections spend single-path reserve and reject any meditation, training, Dao proof or parallel cultivation. | [Breakthroughs](cultivation/breakthroughs-and-immortality.md) |
| **C35 · Purity, stagnation, baths & diminishing returns** *(DEC-179)* | Brew all 4 Purity Grades using recipe mastery, practice and ingredient quality only (no cauldron/flame gear); verify Flawed stagnation buildup, Body bath cleansing, `100%→50%→25%→0%` formula diminishing returns and zero Dao-gate bypass. | [Alchemy](cultivation/alchemy-and-resources.md) |
| **C36 · Ambient Qi tiers, harvest substitution & Pill Tribulations** *(DEC-179)* | Verify 4 Ambient Qi tiers across Ordinary/Favorable/Rich/Celestial sites (no second currency), renewable/substitute parity after an NPC takes first harvest, and solo-path live Tiers 7–9 Pill Tribulations keeping settled residents non-lethal. | [Alchemy](cultivation/alchemy-and-resources.md) |
| **C37 · Active sensing, concealment & sect parity** *(DEC-179)* | Verify Perception/Sensing vs. Concealment across Soul deltas, public feat exposure of *only* the used path while identity stays visible, and unaffiliated Realm 9 ascent alongside outer favor/trade access at the 4 Sect Seats. | [World & NPCs](cultivation/world-presentation-and-npcs.md) |
| **C38 · Early xuanhuan readability & non-lethal Shuangjin NPCs** *(DEC-179)* | Confirm Realms 1–2 show zero continuous aura, Realms 3–4+ show clear combat spectacle and Realms 7–9 show celestial gold while preserving Epic/Low reduced-effects and dark-doorway legibility; verify named Shuangjin cultivating NPCs advance offscreen without scaling and are never killed. | [World & NPCs](cultivation/world-presentation-and-npcs.md) |
