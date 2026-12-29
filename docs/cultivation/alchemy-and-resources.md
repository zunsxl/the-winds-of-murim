# Alchemy, Path Materials, and Ambient Qi

**Approved target baseline · [DEC-179](../decisions.md#cultivation-systems-expansion) extending [DEC-178](../decisions.md#cultivation-baseline) · 29 December 2026** · [Cultivation charter](../cultivation-baseline.md) · [Systems index](README.md) · [Implementation goals](../proposals/cultivation-implementation.md)

A settling draft from a Shuangjin apothecary steadies a novice's circulation across a rainstorm; a peerless bath steeped in brine salts and alpine root purges the dregs of a hurried climb before a Body trial; a ninth-tier elixir draws thunder over Rime Peak while onlookers watch from the ridge. Resources anchor cultivation to Yunchuan's geography and seasons—yet no pill can think a truth on the cultivator's behalf.

---

## Scope, governance, and status

This document fleshes out **CUL-02** (regional Ambient Qi surroundings), **CUL-03** (path-specific training materials), and **CUL-21** (alchemy, Body medicinal baths, purity, stagnation, diminishing returns, and apex Pill Tribulations) for P2-2 under [DEC-179](../decisions.md#cultivation-systems-expansion).

- **Locked invariants ([DEC-178](../decisions.md#cultivation-baseline) & [DEC-179](../decisions.md#cultivation-systems-expansion)).** Pills and baths support preparation, recovery, cleansing, and Peak polish—they **never** grant Dao insight or bypass Realm 4/7/9 Dao gates and trials; materials differ by path and feed honest 1×/2×/3× multi-path costs; every scarce ingredient has a renewable Yunchuan source or slower substitute of comparable effort; Soul Essence recovery remains the slowest reserve with a hard cap on restorative acceleration; player and NPC cultivators draw from the same supply; no second energy currency; original Yunchuan IP only ([ART-RULE-003](../decisions.md#art-sourcing-rules), [DEC-016](../decisions.md#vision-decisions)).
- **Trial values.** All purity multipliers, stagnation thresholds, diminishing-return steps, Ambient Qi factors, and bath durations are **on trial** and data-driven until paired P2-2 specs (`docs/specs/`) adopt them.
- **No gear tracking for alchemy ([DEC-179](../decisions.md#cultivation-systems-expansion)).** Brewing depends strictly on **recipe mastery, alchemy practice, and ingredient quality**. Cauldrons, furnaces, and acquirable flames/heat sources are explicitly out of scope.

---

## Three distinct path material families (CUL-03, CUL-21)

Body, Essence, and Soul draw on separate material families rooted in Yunchuan's biomes ([vision.md](../vision.md#the-world-of-yunchuan)). Materials are not interchangeable across paths, ensuring dual and triple cultivators must genuinely plan routes, harvests, and trade.

| Path | Material family | Representative Yunchuan sources | Primary cultivation uses |
|---|---|---|---|
| **Body** | Tempering herbs, mineral salts, dense beast parts, and high-realm sea-demon tempering essences *(strictly gated on [DEC-168](../decisions.md#the-vermillion-deep))* | Reedmere and Foxglove Wood iron-roots; Saltwind Fort brine crusts; Rime Peak alpine mineral salts; highland quarry and wild beast harvests; future Vermillion Deep sea-demon essences *(species/sites undecided under DEC-168)* | Stage conditioning poultices, **Body Medicinal Baths**, stagnation purging, Peak over-tempering, Body injury remedies |
| **Essence** | Spirit herbs, qi-rich jades and mountain minerals, refined elixirs | Peach Vale blossom shoots; Mirror Pools water-herbs; Thread Pass and Cloudstep karst mineral veins; Bellwater mineral basins; Redleaf Hall cliff herbs | Stage circulation drafts, meridian settling pills, Essence channel-unblocking remedies, apex Tier 7–9 elixirs |
| **Soul** | Calming incenses, spirit teas, night-blooming ghost-blooms, ruin and abyssal echo shards *(deep-sea sources strictly gated on [DEC-168](../decisions.md#the-vermillion-deep))* | Foxglove Wood cedar-resin; Snowmelt Abbey alpine calming herbs; Peach Vale and Redleaf spring spirit teas; marshland and Sunken Court shadow-ledge ghost-blooms; ancient ruin echo shards | Seclusion calming incenses, capped Soul restorative teas, perception/composure aids, Dao Heart settling drafts, Soul injury recovery |

### Renewable sourcing and anti-lockout economy

- **No permanent dead ends:** Every scarce ingredient has either a **seasonal renewal cycle** across Yunchuan's clock or a **slower/bulkier substitute** of comparable total effort and cost.
- **Shared world supply ([CUL-25](../proposals/cultivation-implementation.md#cul-25--autonomous-npc-cultivators-and-four-sect-seats)):** Autonomous NPC cultivators harvest and buy from the same regional stocks. If another cultivator claims the first spring harvest at Peach Vale, the player sees the depleted patch and can trade in Danyang or Shuangjin, travel to a secondary site, wait for the next season, or brew a slower substitute recipe.
- **No second energy currency:** Silver, barter, and concrete path materials carry the entire economy. Qi-rich jades and minerals are regional crafting/training materials, never a parallel currency replacing silver.

---

## Optional specialist alchemy and Body medicinal baths (CUL-21)

### Apothecary baseline vs. specialist alchemy

- **Apothecaries keep non-alchemists viable:** Working apothecaries in **Shuangjin**, **Lantern Ward**, and **Danyang** (plus town herbalists in Goldrice, Bellwater, and Peach Vale) sell dependable **`Standard`-grade** healing drafts, settling pills, cleansing infusions, and basic Body soaking blends for silver or barter. A martial artist who never brews a single pill can complete all nine realms on any path.
- **Why learn personal alchemy:** Practicing alchemy (linked to the Medicine/Alchemy craft discipline, which can become a Craft Dao once proven outside alchemy per [dao-and-domains.md](dao-and-domains.md)) grants four concrete advantages:
  1. **Higher Purity Grades (`Pure` and `Peerless`):** Dramatically lower stagnation buildup and higher efficacy than store-bought `Standard` stock.
  2. **Bespoke recipes and substitutions:** Brew uncommon formulas or substitute a missing regional herb with an attribute-matched Yunchuan alternative (with previewed stability risk).
  3. **Tailored Body Medicinal Baths:** Custom soaking blends tuned to the cultivator's exact Body stage and method style.
  4. **Apex Tier 7–9 creations:** Rare high-realm pills and grand baths that no ordinary town apothecary stocks.

### Brewing determinants (recipe, practice, and ingredients only)

Brewing outcomes depend strictly on **three inputs**:

1. **Recipe mastery:** Unfamiliar (first brews carry higher `Flawed` or batch-loss risk) → Practiced (reliable `Standard`/`Pure`) → Mastered (unlocks `Peerless` ceiling and safer ingredient substitution).
2. **Alchemy practice level:** Earned through actual brewing, diagnosis, and cleansing work; governs precision, temperature discipline, and impurity removal (higher Soul composure improves consistency on delicate high-tier brews without locking non-Soul paths out of alchemy).
3. **Ingredient quality & freshness:** Ordinary, seasonal-prime, or attribute-matched substitute ingredients.

**Explicit exclusion ([DEC-179](../decisions.md#cultivation-systems-expansion)):** There is **no** cauldron inventory, furnace upgrade ladder, or acquirable flame/heat-source tracking. Clean hearths at apothecaries, rented rooms, or sect halls serve simply as contextual work stations where brewing happens.

### Four purity grades

| Purity grade | Trial potency | Trial stagnation load | Practical consequence |
|---|---:|---:|---|
| **Flawed** | `70%` | `2.0×` baseline | Cheap or botched output; rapidly clogs channels and pushes unpurged breakthroughs toward a `Flawed` foundation |
| **Standard** | `100%` | `1.0×` baseline | Dependable apothecary baseline; safe with normal spacing between doses |
| **Pure** | `115%` | `0.35×` baseline | Specialist craft; cleanly supports `Solid` and voluntary `Flawless` Peak preparation |
| **Peerless** | `130%` | `0.10×` baseline | Master craft using prime ingredients; near-zero residue, ideal for `Flawless` over-tempering and apex trials |

### Body medicinal baths

Body medicinal baths are multi-hour soaking preparations (trial: `6–12 in-world hours` in seclusion) steeped from Body tempering herbs, mineral salts, and beast or high-realm sea-demon essences:

- **Purge stagnation:** Fastest and cleanest way to strip accumulated pill residue and Unorthodox strain from the body before a Peak review.
- **Peak over-tempering:** Supports voluntary polishing at Body Peak toward a **`Flawless` foundation** ([breakthroughs-and-immortality.md](breakthroughs-and-immortality.md)) without bypassing seclusion sessions or trials.
- **Breakthrough and injury support:** Calms tissue strain prior to Body trials and provides one of the three cure routes for Body cultivation injuries ([CUL-19](../proposals/cultivation-implementation.md#cul-19--tiered-cultivation-injuries-and-three-cure-routes)).
- **Shared purity & substitution rules:** Bath blends follow the same `Flawed / Standard / Pure / Peerless` purity ladder and renewable substitution rules as pills.

---

## Tiers 1–6 seclusion brewing vs. Tiers 7–9 Pill Tribulations

Pill and bath formulas span **Tiers 1–9**, broadly matching the nine cultivation realms.

### Deterministic seclusion brewing (Tiers 1–6)

- Resolved cleanly during seclusion (`CUL-04`) with a full pre-commit preview: elapsed world hours, exact ingredients committed, recipe mastery, expected purity distribution, and substitution failure risk.
- Supports batch preparation for journeys, duels, and Peak readiness without repetitive real-time minigames.
- Interruption or reload preserves exact material accounting ([CUL-05](../proposals/cultivation-implementation.md#cul-05--persistence)).

### Live Pill Tribulations (Tiers 7–9)

Crafting an apex **Tier 7, Tier 8, or Tier 9** elixir or grand medicinal bath concentrates enough natural law to draw a **Pill Tribulation** in the open world:

- **Public world event:** Localized storm clouds and structured amber-jade to celestial-gold arcs converge over the brewing site ([art-direction.md#9](../art-direction.md#9-three-stage-cultivation-language)), readable even with effects reduced ([DEC-167](../decisions.md#visual-production-contract)).
- **Playable stabilization:** Instead of a passive timer, the cultivator must actively defend and steady the forming creation through escalating tribulation pulses (trial: `1–2 pulses` at Tier 7, `3 pulses` at Tier 8, `4–5 pulses` at Tier 9). Every path can answer with its own arts—Body bracing and shielding, Essence deflecting and grounding currents, or Soul anchoring focus—so no second path is required.
- **Risk and consequences:** Losing concentration or letting the tribulation shatter the brew ruins the creation and consumes the committed ingredients once (never deleting character ranks, recipes, or Dao progress).
- **Witnesses, site choice, and non-lethal invariant:** Choosing an isolated ridge or sanctuary matters. Pill Tribulations register as unmistakable feats to `CUL-24` witnesses and may attract opportunistic outsiders. Triggering one inside a crowded city quarter draws heavy Yamen intervention and property fines, while **strictly preserving non-lethal harm on settled human residents** ([CUL-25](../proposals/cultivation-implementation.md#cul-25--autonomous-npc-cultivators-and-four-sect-seats)).

---

## Dual anti-spam guardrails and Soul restorative hard cap

Pills and baths reward preparation without turning cultivation into consumable farming. Before swallowing any pill or entering a bath, the player sees **exact effect, duration, current stagnation level, new stagnation delta, and diminishing-return potency**.

### 1. Stagnation and impurities

- Every pill adds a stagnation/impurity value scaled by its Purity Grade (`Flawed` = heavy, `Peerless` = minimal). Taking another pill while a prior draft is still active multiplies the added stagnation (trial: `1.5×` overlap penalty, shown beforehand).
- Unorthodox training methods ([methods-and-training.md](methods-and-training.md)) also contribute passive stagnation if pushed aggressively.
- **Thresholds (trial values on a `0–100` visible scale):**
  - `0–25` (**Clear**): No penalty.
  - `26–55` (**Clouded**): `-15%` circulation and training efficiency; warning shown before taking more pills.
  - `56–80` (**Stagnant**): `-30%` efficiency; Peak breakthrough forecast shifts toward a **`Flawed` foundation** ([breakthroughs-and-immortality.md](breakthroughs-and-immortality.md)).
  - `81–100` (**Blocked**): Cannot absorb additional cultivation pills cleanly until purged; attempting a breakthrough risks severe foundation flaw or injury (warned before commitment).
- **Purging routes:** Natural decay through elapsed world time and steady seclusion (trial: `-10/day`), cleansing herbal infusions, or a **Body Medicinal Bath** (trial: `-35` to `-60` per soak depending on purity).

### 2. Per-formula diminishing returns

- The body and meridians adapt to repeated doses of the same cultivation, tempering, or breakthrough pill formula:
  - **Trial potency curve per formula:** `1st dose = 100%` → `2nd dose = 50%` → `3rd dose = 25%` → `4th+ dose = 0%` (still adds stagnation if swallowed; previewed cleanly before confirmation).
- Moving up to a higher-tier formula opens a fresh adaptation curve. Ordinary restorative or wound-salve drafts use a short overlap-cooldown decay rather than permanent zeroing so field medicine remains usable over a long campaign.
- **Zero Dao bypass:** No pill, tea, or bath—at any tier or purity—can create a Dao memory, raise Dao comprehension, substitute for an Essence breadth comparison, or satisfy a Realm 4/7/9 breakthrough proof.

### 3. Soul Essence restorative hard cap (locked DEC-179 rule)

Soul Essence recovers slowest of all three reserves: **`25%` of maximum per full in-world day of safe seclusion** (`4 in-world days` from empty to full; zero recovery during combat, short breaks, or ordinary sleep; [CUL-02](../proposals/cultivation-implementation.md#cul-02--three-reserves-and-regional-ambient-qi), `C21`).

- **Hard cap:** Rare calming incenses and spirit teas may at most **halve** seclusion recovery time—capping accelerated Soul Essence recovery at **`50%` per full in-world day** (**minimum `2 in-world days`** from empty to full, prorated cleanly for partial seclusion blocks).
- **Strict stagnation cooldown:** Using a Soul restorative applies a dedicated Soul stagnation cooldown (trial: `4 in-world days` before another Soul restorative grants any speed bonus), preventing chain-chugging between duels.
- **No in-combat refill:** No consumable can instantaneously refill Soul Essence or restore Soul Essence during combat ([combat-arts-and-synergy.md](combat-arts-and-synergy.md)).

---

## Ambient Qi quality across Yunchuan (CUL-02, CUL-04)

Replace the provisional binary `Favorable` surroundings flag from early `CUL-02` trials with four regional **Ambient Qi Quality tiers** tied directly to Yunchuan's 21 destinations ([vision.md](../vision.md#the-world-of-yunchuan)). Ambient Qi boosts Essence circulation, seclusion efficiency for Orthodox methods, and high-realm (Realms 5–9) refinement—without adding any second currency.

| Ambient Qi tier | Trial Essence circulation | Trial Orthodox seclusion yield | Representative Yunchuan locations |
|---|---:|---:|---|
| **1 · Ordinary** | `1.00×` | `1.00×` | Urban lanes, docks, inn rooms, workshops, and farmlands (Shuangjin market island, Goldrice, Mulebell, Plum Ferry, Danyang streets) |
| **2 · Favorable** | `1.25×` | `1.10×` | Natural confluences, quiet shrines, groves, and valley springs (Shuangjin shrine headland, Foxglove Wood clearings, Mirror Pools banks, Peach Vale orchards, Bellwater basin) |
| **3 · Rich** | `1.60×` | `1.25×` | The four **Sect Seats** (**Snowmelt Abbey**, **Redleaf Hall**, **Cloudstep Hall**, **Sunken Court**) plus apex continental landmarks (**Rime Peak** ridge, **Heaven's Lock**, **Widow's Span**) |
| **4 · Celestial** | `2.00×` | `1.40×` | The **Radiant Celestial Courts** floating above Rime Peak ([DEC-166](../decisions.md#yunchuan-atlas)) |

- **Method style interaction ([methods-and-training.md](methods-and-training.md)):**
  - **Orthodox** methods receive the full Ambient Qi multiplier above.
  - **Self-Reliant** methods receive a muted ambient bonus (trial: `25%` of the bonus above `1.00×`), in exchange for resisting qi-thin or hostile suppression zones.
  - **Unorthodox** methods gain no orthodox harmony bonus from serene sites, instead drawing situational surges from harsh or desolate terrain (such as Sunken Court's lower ledges) at increased stagnation and Dao Heart risk.
- **Unaffiliated access:** Travelers outside any sect can always reach **Rich** wilderness landmarks (such as Rime Peak or Heaven's Lock) or earn temporary visiting access to Sect grounds through trade, favors, or outer trials ([world-presentation-and-npcs.md](world-presentation-and-npcs.md)).
- **High-realm relevance:** Realms 5–9 remain achievable anywhere through extra time and supplies, while Rich and Celestial sites meaningfully shorten refinement and ease Peak stabilization.

---

## Explicitly deferred

Per owner direction in [DEC-179](../decisions.md#cultivation-systems-expansion), the following are **out of scope** and excluded from P2-2:

- **Cauldron, furnace, and acquirable flame/heat-source equipment tracking.**
- **Forging and natal/bonded artifact crafting**, **formations and talismans**, and **puppet/construct refining.**
- **Acupuncture craft and meridian/acupoint charts.**
- **Constitutions, bloodlines, master-memory inheritances**, **time-dilation seclusion rooms**, and **overdrive gates.**
- **Second energy currencies** (e.g., spirit-stone monetary tiers replacing silver) and **unspecified Vermillion Deep species/territories** (gated on [DEC-168](../decisions.md#the-vermillion-deep)).

---

## Engineering split and trial values (PROC-005/006)

- **`MurimCore` (deterministic simulation):** Path material catalogs and seasonal harvest pools (shared with `CUL-25` NPCs), recipe mastery and purity roll/threshold math, stagnation and per-formula tolerance ledgers, Soul restorative hard-cap clamping (`<= 50%/day`, `>= 2 days` empty-to-full), 4-tier Ambient Qi lookup tables, and idempotent material/batch serialization (`CUL-05`).
- **`MurimGame` (world & presentation):** Biome harvest nodes across Yunchuan, apothecary vendor inventories, seclusion brewing and Body bath interactions, Tier 7–9 live Pill Tribulation encounters and Stage 2–3 VFX (`CUL-29`, readable with reduced effects under `DEC-167`), and clear pre-consumption warning UI (`CUL-28`).

| Trial parameter | Starting trial value | Governing section |
|---|---|---|
| Purity potency (`Flawed / Standard / Pure / Peerless`) | `70% / 100% / 115% / 130%` | [Four purity grades](#four-purity-grades) |
| Purity stagnation multiplier (`Flawed / Standard / Pure / Peerless`) | `2.0× / 1.0× / 0.35× / 0.10×` | [Four purity grades](#four-purity-grades) |
| Active-pill overlap stagnation penalty | `1.5×` added stagnation | [Stagnation and impurities](#1-stagnation-and-impurities) |
| Stagnation bands (`Clear / Clouded / Stagnant / Blocked`) | `0–25 / 26–55 / 56–80 / 81–100` | [Stagnation and impurities](#1-stagnation-and-impurities) |
| Natural stagnation decay / Body bath purge | `-10/day` natural; `-35` to `-60` per bath | [Stagnation and impurities](#1-stagnation-and-impurities) |
| Per-formula diminishing returns (1st / 2nd / 3rd / 4th+) | `100% / 50% / 25% / 0%` | [Diminishing returns](#2-per-formula-diminishing-returns) |
| Soul Essence restorative hard cap & cooldown | Max `50%/day` (`>= 2 days` empty-to-full); `4-day` cooldown | [Soul restorative hard cap](#3-soul-essence-restorative-hard-cap-locked-dec-179-rule) |
| Ambient Qi tiers (`Ordinary / Favorable / Rich / Celestial`) | Circulation `1.00× / 1.25× / 1.60× / 2.00×`; Orthodox seclusion `1.00× / 1.10× / 1.25× / 1.40×` | [Ambient Qi quality](#ambient-qi-quality-across-yunchuan-cul-02-cul-04) |
| Pill Tribulation pulses (`Tier 7 / Tier 8 / Tier 9`) | `1–2 / 3 / 4–5` playable stabilization pulses | [Live Pill Tribulations](#live-pill-tribulations-tiers-79) |

---

## Verification cases

Maps directly to [cultivation-baseline.md](../cultivation-baseline.md#verification) and extends it with **C35** and **C36**:

| Case | Setup and expected result |
|---|---|
| **C06 · Brewing & tribulation persistence** | Interrupt seclusion brewing or reload mid-Pill Tribulation; verify committed ingredients, elapsed time, stagnation changes, and output pills apply exactly once with zero duplication or rollback. |
| **C11 · Distinct material scarcity & NPC parity** | Confirm Body, Essence, and Soul require separate non-interchangeable material stocks and that player and NPC draw from the same regional harvest counts. |
| **C21 · Soul Essence recovery & hard cap** | Empty Soul Essence and test baseline recovery (`6.25%` in 6 h, `100%` in 4 days) versus maximum Soul restorative (`12.5%` in 6 h, `100%` in `>= 2 days`, zero in-combat refill); verify strict stagnation cooldown blocks immediate back-to-back acceleration and Soul Essence still recovers slowest. |
| **C35 · Purity, stagnation, baths & diminishing returns** *(new)* | Brew the same recipe at `Flawed`, `Standard`, `Pure`, and `Peerless` purity using only recipe mastery, practice, and ingredient quality (no cauldron/flame gear). Verify `Flawed` pills rapidly push stagnation into `Stagnant` (shifting Peak forecast toward `Flawed` foundation) and that a Body medicinal bath purges stagnation cleanly. Consume the same cultivation pill 4 times and verify `100% → 50% → 25% → 0%` potency with clear pre-use warning, and confirm no pill grants Dao insight or bypasses a Realm 4/7/9 gate. |
| **C36 · Ambient Qi tiers, harvest substitution & Pill Tribulations** *(new)* | Measure Essence circulation and Orthodox vs. Self-Reliant seclusion rates across Ordinary, Favorable, Rich, and Celestial sites (no second currency). Have an autonomous NPC claim the first harvest at a site and confirm a renewable seasonal source or slower attribute-matched substitute still completes the recipe. Trigger a Tier 7–9 Pill Tribulation with each single path alone; verify live stabilization succeeds or consumes materials once on failure, registers with witnesses, and keeps settled human residents strictly non-lethal. |
