# Cultivation Methods, Training, and Seclusion

**Approved target baseline · [DEC-179](../decisions.md#cultivation-systems-expansion) extending [DEC-178](../decisions.md#cultivation-baseline) · 29 December 2026** · [Cultivation charter](../cultivation-baseline.md) · [Systems index](README.md) · [Implementation goals](../proposals/cultivation-implementation.md)

A dockhand's breath routine at Shuangjin and an alpine manual at Snowmelt Abbey begin worlds apart, yet neither locks the student out of immortality. One cultivator deepens a humble method across storms and mountain passes until it rivals a grand lineage; another studies under a hall, then shifts to an austere inner furnace when the road turns barren. The method shapes *how* the work feels and what costs it demands—never whether the cultivator can climb.

---

## Scope, governance, and status

This document fleshes out **CUL-03** (methods and training costs), **CUL-04** (meditation and seclusion), and **CUL-20** (evolving cultivation methods) for P2-2 under [DEC-179](../decisions.md#cultivation-systems-expansion).

- **Locked invariants ([DEC-178](../decisions.md#cultivation-baseline) & [DEC-179](../decisions.md#cultivation-systems-expansion)).** Three independent 9-realm/36-stage paths (Body, Essence, Soul); 27 owner-selected realm names; single-path immortality at Early Realm 9; Dao gates and heavenly tribulations strictly at Realms 4, 7, and 9; honest 1×/2×/3× training and material costs across paths with no upkeep tax or rank decay when pausing; lossless method switching; unaffiliated Realm 9 parity; ordinary world-clock seclusion with no forced mortal aging; identical rules for player and NPC cultivators; original Yunchuan terminology only ([ART-RULE-003](../decisions.md#art-sourcing-rules), [DEC-016](../decisions.md#vision-decisions)).
- **Trial values.** All session counts, efficiency multipliers, re-attunement durations, and material ratios in this document are **on trial** and kept data-driven until paired P2-2 specs (`docs/specs/`) adopt them. The [methods spec](../specs/p2-2-cultivation-methods.md) has adopted grades, styles, evolution and switching as trials and lists what this guide left open ([DEC-180](../decisions.md#cultivation-methods)).
- **CUL-20 refocus.** By owner decision in [DEC-179](../decisions.md#cultivation-systems-expansion), **CUL-20** covers **evolving cultivation methods** only. Constitutions, bloodlines, and master-memory inheritances are explicitly deferred (see [Explicitly deferred](#explicitly-deferred)).
- **Hua Yan's starting state.** Hua Yan begins as an **ordinary martial artist, Untrained in Body, Essence, and Soul**. She carries no hidden bloodline, innate constitution, or starter cultivation method, and earns every method, stage, Dao proof, and evolution through play in Yunchuan.

---

## Methods vs. techniques

A **cultivation method** governs how a cultivator draws, circulates, stores, and tempers power along one path. A **technique** governs a concrete action in play—a Dao skill cast, a Body refinement form, or a Phantom Art ([combat-arts-and-synergy.md](combat-arts-and-synergy.md)).

- Learning or switching a method never removes learned techniques, Dao memories, Dao depths, or path proofs.
- A cultivator may hold **one active method per trained path** (up to three active methods for a triple cultivator). Leaving a path dormant pauses its method with zero upkeep tax, zero rank loss, and zero extra failure risk on active paths.
- **Unaffiliated parity.** Public practice courts, guild yards, wandering masters, craft trades, and bought or discovered manuals offer valid entry methods for Body, Essence, and Soul. Sect membership (tentative for v0.7.0+/P2-4; see [world-presentation-and-npcs.md](world-presentation-and-npcs.md)) is never required to begin, evolve, or finish any path through Realm 9.

---

## Four method grades

Every cultivation method carries one of four grades: **Common → Sect → Grand → Supreme**. Higher grades improve training efficiency, sharpen reserve refinement quality, and unlock signature stylistic traits. Crucially, **no grade imposes a hard realm cap**: lower-grade methods can evolve upward through discovery, environments, and breakthroughs so a player is never permanently stuck with a dead-end manual.

| Grade | Typical Yunchuan source | Trial session efficiency | Reserve & foundation quality | Signature traits |
|---|---|---:|---|---|
| **Common** | Public practice courts, dock/artisan breath primers, traveling manuals | `1.00×` | Baseline reserve curve; standard foundation polish | None (clean neutral base ready to branch) |
| **Sect** | Structured school lineages (e.g., Snowmelt Abbey, Redleaf Hall, Cloudstep Hall, Sunken Court outer halls) or first evolution | `1.15×` | Clean refinement (+3% trial reserve stability/efficiency); steady `Solid` Peak progress | 1 stylistic trait |
| **Grand** | Inner-hall master manuals, veteran Jianghu lineages, or second evolution | `1.30×` | High purity (+6% trial reserve stability/efficiency); lowers voluntary `Flawless` over-tempering effort | 2 stylistic traits |
| **Supreme** | Apex continental lineages or fully evolved personal methods | `1.50×` | Peak refinement (+10% trial reserve stability/efficiency); highest resistance to interference during Peak trials | 3 stylistic traits |

**Rules**
- Efficiency reduces the **effective effort needed per stage** (fewer seclusion hours or higher progress per seclusion session) while keeping the base path structure transparent before committing.
- Higher grades **never** grant free Dao depth, **never** bypass Realm 4/7/9 Dao gates or tribulations, and **never** discount the 2×/3× multi-path commitment rule for equal progress across paths.
- Efficiency gains apply equally to NPC cultivators using a method of that grade ([world-presentation-and-npcs.md](world-presentation-and-npcs.md)).

---

## Three method styles

Every method belongs to one of three philosophical and practical styles: **Orthodox**, **Self-Reliant**, or **Unorthodox**. Style determines how the method interacts with Yunchuan's Ambient Qi ([alchemy-and-resources.md](alchemy-and-resources.md)), material consumption, tribulation fierceness ([breakthroughs-and-immortality.md](breakthroughs-and-immortality.md)), Dao Heart stability, and Jianghu society.

| Style | Core discipline | Mechanical advantages | Mechanical costs & risks |
|---|---|---|---|
| **Orthodox** | Harmonizes with local ambient flow and disciplined seasonal rhythm | Full benefit from high-tier Ambient Qi sites (Favorable/Rich/Celestial); lowest passive stagnation; steadier Peak foundations; socially respected by Yamen and orthodox sects | Slower circulation in qi-thin or hostile/barren ground; standard steady climb with fewer early bursts |
| **Self-Reliant** | Forges an independent internal furnace rather than leaning on external surroundings | Strongly resists qi-thin zones, hostile suppression fields, and environmental disruption; consistent output anywhere on the continent | Higher path material appetite (trial: `+25%` material measures per stage, previewed beforehand); noticeably harsher Heavenly Tribulations at Realms 4, 7, and 9; muted bonus from Rich Ambient Qi sites |
| **Unorthodox** | Forces rapid or sharp gains through extreme, corrosive, or shadow practices | Faster short-term stage progress (trial: `+25%` session speed); sharper immediate offensive or disruptive traits | Builds passive **stagnation** ([alchemy-and-resources.md](alchemy-and-resources.md)) and **Dao Heart strain** ([breakthroughs-and-immortality.md](breakthroughs-and-immortality.md)), raising `Flawed` foundation risk and escalating Heart Demon tribulation waves; draws **Yamen law heat, orthodox sect hostility, and karma consequences** when witnessed |

### Non-lethal resident invariant for Unorthodox methods

Unorthodox methods may use bitter toxins, deep-chasm pressure, cold-shadow meditation, or harsh qi-stripping seclusion, and may carry serious legal and Dao Heart fallout. They **never** kill settled human residents (harm on settled townspeople remains non-lethal and recoverable per [CUL-25](../proposals/cultivation-implementation.md#cul-25--autonomous-npc-cultivators-and-four-sect-seats) and [world-presentation-and-npcs.md](world-presentation-and-npcs.md)).

### Illustrative Yunchuan method families

- **Body:** *River-Pole Load Breath* (Orthodox, Common → evolving through river/waterfall conditioning); *Bellows-Iron Inner Furnace* (Self-Reliant, Common → evolving through forge-vent and alpine endurance); *Salt-Scour Bone Pressure* (Unorthodox, Sect — harsh brine/chasm soaking that tempers rapidly while accumulating residue).
- **Essence:** *Lantern-Steadying Current* (Orthodox, Common → evolving through delta tides and alpine currents); *Sealed-Hearth Circulation* (Self-Reliant, Sect — compresses internal essence tightly against crosswinds); *Undertow Siphon Verse* (Unorthodox, Sect — draws jagged bursts from harsh terrain at the cost of channel turbulence).
- **Soul:** *Bell-Through-Market Listening* (Orthodox, Common → evolving through quiet reflection and alpine stillness); *Stone-Anchor Mind* (Self-Reliant, Sect — relies on austere inward focus immune to crowd noise); *Sunken-Chasm Echo Watch* (Unorthodox, Sect — sharpens perceptual edge amid lingering ruins while straining the Dao Heart).

---

## Evolution-first progression and lossless switching (CUL-20)

Players are encouraged to **commit to one main method per path and evolve it** alongside their journey rather than cycling through disposable manuals at every realm.

### How a method evolves upward

Advancing a method's grade (`Common → Sect → Grand → Supreme`) requires three concrete ingredients—never a hidden random roll and never a single missable location:

1. **Path readiness:** Reaching a qualifying realm milestone on that path (trial windows: **Realms 2–3** for `Common → Sect`, **Realms 4–6** for `Sect → Grand`, **Realms 7–9** for `Grand → Supreme`).
2. **Environmental or experiential catalyst:** Observing and testing a contrasting physical condition in Yunchuan. Every evolution step offers **at least two reachable catalysts** (for example, tempering a furnace method at a mountain geothermal vent *or* constructing a disciplined bellows cycle with a master smith—producing distinct stylistic traits such as short-burst output vs. steady sustained output, both equally capable of reaching Realm 9).
3. **Evolution rehearsal:** Completing a previewed seclusion rehearsal (trial: 1–2 in-world days plus path-appropriate materials) to fold the discovery into the method's routine.

| Evolution step | Typical realm window | Example Body catalyst | Example Essence catalyst | Example Soul catalyst |
|---|---|---|---|---|
| **Common → Sect** | Realms 2–3 | Sustain shifting loads across a Redleaf waterfall stair or Saltwind gale pier | Stabilize circulation across Shuangjin's tidal currents or a Peach Vale thermal spring | Hold a single remembered cadence across Lantern Ward's dusk market or Foxglove Wood's mist |
| **Sect → Grand** | Realms 4–6 | Endure Rime Peak's alpine freeze-thaw or Sunken Court's heavy chasm footing after Realm 4 | Route dual currents across Mirror Pools' reflections or Cloudstep Hall's karst wind shear | Separate living intent from lingering echoes at Snowmelt Abbey or Sunken Court's quiet vaults |
| **Grand → Supreme** | Realms 7–9 | Coordinate structural balance across multiple load points after Realm 7 | Harmonize internal essence with Rime Peak's upper storms or the Radiant Celestial Courts' currents | Maintain unbroken clarity across a citywide perceptual field or post-Realm-7 tribulation calm |

- Evolution can also **branch stylistic traits** without forcing a style change, or—when paired with a deliberate transition exercise—pivot an Orthodox method toward Self-Reliant independence (or vice versa).
- A method's evolution history is recorded in the player's cultivation log alongside the locations and proofs that shaped it.

### Lossless method switching and re-attunement

Switching to a different method on a path is always permitted and **strictly lossless on progression** ([DEC-178](../decisions.md#cultivation-baseline)):

- **What is preserved:** Current realm and stage, completed stage sessions already locked in, all Dao memories, all Dao depths, all path-specific Dao proofs, and all learned techniques. Switching never causes rank drop or cultivation injury.
- **Step 1 · Safe transition seclusion:** Before activating the new method, complete a safe transition block in seclusion (trial: `1 day` at Realms 1–3, `2 days` at Realms 4–6, `3 days` at Realms 7–9), previewed in full beforehand.
- **Step 2 · Re-attunement period:** Upon activating the new method, it enters a temporary **re-attunement** state (trial: `4 seclusion sessions` for an unfamiliar method; `1 session` when returning to a method previously attuned to 100%):
  - Efficiency starts at `70%` of the new method's grade baseline (minimum `0.85×` effective floor so switching never feels punishingly broken) and rises linearly to `100%` as re-attunement sessions finish.
  - Signature stylistic traits activate once re-attunement reaches `100%`.
  - Transitioning *out* of an Unorthodox method preserves any existing stagnation or Dao Heart strain until purged through ordinary cleansing or reflection—switching does not erase unpaid costs.

---

## Seclusion-based stage cultivation and multi-path costs (CUL-03)

Advancing within a realm (`Early → Mid → Late → Peak`) is deliberately a **quiet, solitary, repetitive seclusion affair**—there are no "purposeful stage drills" or mandatory world mini-chores to fill a stage bar. A cultivator goes into seclusion, selects which path(s) and activity they want to cultivate (Body, Essence, or Soul), commits elapsed world hours and path-specific supplies, and steadily accumulates stage sessions while Yunchuan's clock moves on.

| Path | What quiet seclusion trains | Primary inputs |
|---|---|---|
| **Body** | Breath control, sinew/bone conditioning, and internal load tolerance | Seclusion time + Body supplies (tempering herbs, mineral salts, medicinal baths) |
| **Essence** | Steady meridian circulation and dantian refinement | Seclusion time + site Ambient Qi + Essence supplies (spirit herbs, qi jades, elixirs) |
| **Soul** | Silent inward focus, awareness consolidation, and spiritual stability | Seclusion time + Soul supplies (calming incenses, spirit teas, echo shards) |

- **No stage-drill busywork:** Stage progression never requires chasing scripted practice-yard drills or specific field chores. World exploration, combat, crafting, and trials belong to **Dao discovery** (`CUL-06`–`10`), **method evolution catalysts** (`CUL-20`), **technique mastery** (`CUL-16`), and **breakthrough trials / tribulations** (`CUL-17`–`18`).
- **Seclusion never grants free Dao insight:** Sitting in seclusion advances stage sessions, re-attunes a switched method, polishes Peak foundations, recovers reserves, or purges stagnation—it **never** creates new Dao memories or bypasses a Realm 4/7/9 Dao proof.

### Honest multi-path accounting

Using the baseline trial benchmark (`10 sessions` and `6 material measures` per stage on a standard Orthodox method; path material families defined in [alchemy-and-resources.md](alchemy-and-resources.md)):

| Active paths advancing equally | Total sessions | Total material measures | Rule check |
|---|---:|---:|---|
| **1 path (Specialist)** | `10` | `6` (1 family) | Supported by ordinary regional income and local harvests |
| **2 paths (Dual)** | `20` | `12` (2 distinct families) | Double the work and supplies; earns full options of both paths |
| **3 paths (Triple)** | `30` | `18` (3 distinct families) | Triple the work, supplies, and 9 total tribulations; rarer than immortality |

- For uneven ranks, sum only the stages actually pursued.
- Adding a second or third path never raises the per-stage cost of any individual path, adds no upkeep tax, and introduces no extra failure roll.
- Before committing supplies, the UI always displays **per-path cost** beside the **combined total** so scarce harvests force clear strategic choices.

---

## Meditation, seclusion, and world-clock discipline (CUL-04)

Seclusion is an intentional commitment of world time, not a real-time timer and not a pocket pause button.

### Seclusion activities

When entering seclusion at an inn room, rented courtyard, shrine shelter, camp, or sect chamber, the player selects one primary activity:

1. **Stage cultivation:** Select which path(s) to cultivate (`Body`, `Essence`, or `Soul`), choose the duration and supplies to commit, accumulate stage sessions (`Early → Mid → Late → Peak`), or spend extra Peak seclusion polishing toward a `Solid`/`Flawless` foundation ([breakthroughs-and-immortality.md](breakthroughs-and-immortality.md)).
2. **Reserve recovery:** Restore Soul Essence at `25%` of maximum per full in-world day (up to `50%/day` capped with a rare restorative per [alchemy-and-resources.md](alchemy-and-resources.md)), or accelerate Essence/Blood Essence recovery after heavy exertion.
3. **Method transition or evolution rehearsal:** Execute a safe method switch or fold a discovered catalyst into an evolving method.
4. **Dao reflection:** Place remembered moments side by side to form interpretations ([dao-and-domains.md](dao-and-domains.md); concrete board UI deferred to paired specs).
5. **Cleansing or rehabilitation:** Clear stagnation, settle Dao Heart strain, soak in a Body medicinal bath, or complete silver-free supervised injury recovery ([breakthroughs-and-immortality.md](breakthroughs-and-immortality.md)).

### Pre-commit preview and safe interruption

Before time advances, the seclusion screen previews:
- **Duration:** Chosen in-world hours/days (advancing immediately with no real-time waiting).
- **Site Ambient Qi tier:** Ordinary, Favorable, Rich, or Celestial ([alchemy-and-resources.md](alchemy-and-resources.md)).
- **Supplies committed:** Exact path materials, pills, or baths to be consumed.
- **Projected outcome:** Stage progress, reserve recovery, stagnation/Dao Heart change, and foundation forecast.
- **World-clock consequences:** Expiring escort jobs, scheduled town gatherings, seasonal harvest windows, and active risks (untreated injury or stagnation warnings).

**Rules**
- **World clock keeps running:** Seasons, weather, town routines, and autonomous NPC cultivators ([world-presentation-and-npcs.md](world-presentation-and-npcs.md)) advance normally while the player is in seclusion. **There are no time-dilation rooms.**
- **No forced mortal aging:** Time pressure comes from world events, harvests, and other cultivators moving on—never from a mortal lifespan countdown.
- **Safe interruption:** Players may stop at any safe checkpoint interval (trial: every `6 in-world hours` or at each completed session boundary). Interruption applies **only** completed work, elapsed hours, and materials actually spent; it never rolls back finished progress or double-charges committed supplies ([CUL-05](../proposals/cultivation-implementation.md#cul-05--persistence)).
- **Peak holds freely:** Reaching Peak on any realm never forces a breakthrough trial. The player may remain at Peak indefinitely to evolve methods, polish foundation quality, or study another Dao.

---

## Explicitly deferred

Per owner direction in [DEC-179](../decisions.md#cultivation-systems-expansion), the following systems are **out of scope** and must not be added to P2-2 paired specs without a separate owner decision:

- **Purposeful stage-training drills / mandatory field chores** (excluded by owner direction—stage cultivation is quiet, player-selected seclusion).
- **Constitutions, bloodlines, and master-memory inheritances** (deferred from `CUL-20`; `CUL-20` now covers evolving cultivation methods only).
- **Time-dilation seclusion rooms** (violates world-clock opportunity cost).
- **Meridian and acupoint anatomy charts** and **acupuncture craft**.
- **Cauldrons, furnaces, and acquirable flame/heat-source equipment tracking.**
- **Forging/artifact crafting**, **formations/talismans**, **overdrive/vessel-burning gates**, and **puppet/construct refining**.

---

## Engineering split and trial values (PROC-005/006)

- **`MurimCore` (deterministic simulation):** Method catalog schemas (grade, style, evolution rules, stylistic trait flags), per-path active method & re-attunement state, seclusion session ledger, 1×/2×/3× material accounting, seclusion tick/checkpoint/interruption math, world-clock deltas, and versioned save/load serialization (`CUL-05`) guaranteeing idempotent resource deduction.
- **`MurimGame` (world & presentation):** Seclusion chamber/shelter entry hooks, method evolution catalyst triggers at Yunchuan landmarks, HUD/seclusion selector & previews (`CUL-28`), ambient audio, and Stage 1–3 visual feedback (`CUL-29`).

| Trial parameter | Starting trial value | Governing section |
|---|---|---|
| Base sessions / materials per stage (Orthodox, Common) | `10 sessions` / `6 measures` | [Multi-path costs](#honest-multi-path-accounting) |
| Method grade efficiency (`Common / Sect / Grand / Supreme`) | `1.00× / 1.15× / 1.30× / 1.50×` | [Four method grades](#four-method-grades) |
| Method grade reserve stability bonus | `0% / +3% / +6% / +10%` | [Four method grades](#four-method-grades) |
| Self-Reliant material modifier | `+25%` material measures per stage | [Three method styles](#three-method-styles) |
| Unorthodox session speed modifier | `+25%` session speed (with stagnation & Dao Heart strain) | [Three method styles](#three-method-styles) |
| Transition seclusion duration (Realms 1–3 / 4–6 / 7–9) | `1 / 2 / 3 in-world days` | [Lossless switching](#lossless-method-switching-and-re-attunement) |
| Re-attunement sessions (new / previously mastered method) | `4 / 1 seclusion sessions` (`70% → 100%` ramp) | [Lossless switching](#lossless-method-switching-and-re-attunement) |
| Safe seclusion interruption interval | `6 in-world hours` or completed session boundary | [Seclusion](#pre-commit-preview-and-safe-interruption) |

---

## Verification cases

Maps directly to [cultivation-baseline.md](../cultivation-baseline.md#verification) and extends it with **C26**:

| Case | Setup and expected result |
|---|---|
| **C01 · Independent ascent** | Advance Hua Yan from Untrained on any single path through all 36 stages using only unaffiliated methods (starting Common and evolving upward); other two paths stay Untrained; no 10th realm exists. |
| **C03 · Seclusion separation & proof preservation** | Verify that player-selected seclusion advances stages cleanly without granting Dao depth, and switching or evolving a method preserves every prior path proof and Dao record. |
| **C04 · Seclusion reflection parity** | Enter Dao reflection during seclusion without losing memories or forcing breakthroughs at Peak; world clock advances normally without time dilation. |
| **C06 · Interruption & persistence** | Interrupt seclusion mid-block (including mid-transition or mid-evolution rehearsal), save, and reload repeatedly; verify elapsed hours, completed sessions, and consumed materials apply exactly once with zero rollback or double billing. |
| **C11 · Honest 1×/2×/3× scarcity** | Give Hua Yan and an NPC identical 10 sessions and 6 measures; verify equal stage progress on 1, 2, and 3 paths costs exactly 10/6, 20/12, and 30/18 respectively, and pausing one path adds zero upkeep or cost inflation. |
| **C26 · Method grades, styles, evolution & lossless switching** *(new)* | Verify Hua Yan starts Untrained in all 3 paths. Evolve a `Common` method through `Sect → Grand → Supreme` using two different valid catalysts and confirm distinct stylistic traits without a realm cap. Switch to a different method mid-realm and verify zero lost stages/proofs/memories, required transition seclusion, and `70% → 100%` re-attunement recovery. Compare Orthodox, Self-Reliant (`+25%` materials, qi-thin resistance), and Unorthodox (faster sessions, stagnation/Dao Heart strain, law heat, non-lethal residents). |
