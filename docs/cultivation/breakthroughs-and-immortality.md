# Breakthroughs, Tribulations, Injuries and Immortality

**Approved target expansion · [DEC-179](../decisions.md#cultivation-systems-expansion) (extending [DEC-178](../decisions.md#cultivation-baseline)) · 29 December 2026** · [Cultivation systems index](README.md) · [Cultivation baseline](../cultivation-baseline.md) · [Implementation goals](../proposals/cultivation-implementation.md) · [Standing rules](../decisions.md#standing-rules)

This document defines the detailed mechanics for crossing cultivation realms, surviving Heavenly Tribulations, managing Dao Heart stability, recovering from breakthrough injuries, ascending to immortality, and projecting high-realm presence in Yunchuan. It expands **`CUL-17`**, **`CUL-18`**, **`CUL-19`**, and **`CUL-27`**, along with the mid-trial persistence guarantees of **`CUL-05`**.

---

## Scope, status and governance

The current build (`v0.3.0`) has no playable breakthrough, tribulation, or immortality system. Preliminary `MurimCore` gate and injury data structures exist only in PR #129 (`DEC-177`), together with the style, stagnation and Dao Heart inputs that a trial needs ([DEC-180](../decisions.md#cultivation-methods)). This document is a target design specification for **P2-2**; every numeric threshold, wave count, modifier, and recovery duration below is a **trial value** held in data until paired P2-2 product and technical specs ([PROC-001](../decisions.md#standing-rules)) adopt them.

### Locked invariants (`DEC-178` & `DEC-179`)

| Invariant | Binding rule |
|---|---|
| Voluntary crossing | Reaching **Peak** never auto-triggers a breakthrough. A cultivator may stay at Peak indefinitely with no forced aging, upkeep tax, or penalty. |
| Destination-realm testing | Every crossing tests the **destination realm** through a playable path-native trial — never a single hidden roll. |
| Strict gate placement | **Dao gates and Heavenly Tribulations occur strictly when entering Realms 4 (Understanding), 7 (Embodiment), and 9 (Domain)** using a relevant Dao proven on the **advancing path**. Realms 1, 2, 3, 5, 6, and 8 carry **zero hidden Dao gates** and no heavenly tribulation. |
| Independent path ascent | Any single path reaches immortality on entering **Early Realm 9**. Peak Realm 9 is the ladder cap (**no 10th realm**). No trial assumes another path is trained. |
| Non-destructive failure | Failed attempts retain prior Peak rank, all Dao memories and proofs, and all learned techniques. Defeat and failure never delete the character. |
| Always-reachable cure | Injured and penniless cultivators always have a silver-free rehabilitation route paying only in world-clock time. |
| Solo immortal escape | Hostile seals always permit a solo path-native escape (with a time-cost fallback if every external anchor is unreachable). Additional immortal paths add alternate anchor types, **never** extra automatic lives. |
| Non-cultivating projections | Realms 6–9 Tactical Projections **never** cultivate, meditate, earn training sessions, gather Dao proofs, or train another path in parallel. |
| Non-lethal residents & NPC parity | Autonomous NPC cultivators (`CUL-25`) obey identical rules. Settled human residents struck by a tribulation are strictly incapacitated/injured and **never killed**. |
| Original Yunchuan IP | Follows [ART-RULE-003](../decisions.md#art-sourcing-rules) and `DEC-016`: 100% original Yunchuan terminology, settings, and mechanics. |

### Explicitly deferred / out of scope

The following mechanics are **excluded** by owner decision under `DEC-179` and must not be added to breakthrough, injury, or immortality specs:

- **Deviant Foundations / forced Severing lockouts** (no irreversible bricked foundations or mandatory rank-severing resets).
- **Overdrive / Vessel-Burning gates** (skipped from combat and breakthroughs).
- **Meridian / Acupoint anatomy charts** (injuries and foundations stay at path/realm granularity).
- **Permanent parallel-cultivating Split Vessels / Avatars** (replaced strictly by non-cultivating Tactical Projections below).
- **Constitutions, Bloodlines, and Master-Memory Inheritances** (deferred; see [Methods and training](methods-and-training.md)).
- **Forging / Natal Artifacts, Formations / Talismans, Cauldrons / Flame gear, and Puppets** (deferred).

---

## 1. Stage advancement, foundation quality and Peak over-tempering (`CUL-17`)

Within each realm, purposeful training advances a path through **Early -> Mid -> Late -> Peak** ([Methods and training](methods-and-training.md)):

- **Early** unlocks the realm's new practical world capability (see the 27-realm ladder in [Cultivation baseline](../cultivation-baseline.md#what-each-breakthrough-changes)).
- **Mid** improves execution efficiency and consistency.
- **Late** sustains that capability under physical, environmental, or spiritual interference.
- **Peak** proves stable control under the path's hardest current conditions and opens the review for crossing into the next realm.

### Crossing prerequisites by destination realm

| Entering realm | Foundation & sessions | Path trial | Minimum Dao depth (on advancing path) | Heavenly Tribulation |
|---:|---|---|---|---|
| 1, 2, 3, 5, 6, 8 | Stable (no active path injury) + completed Peak sessions | Playable path-native trial | None | None |
| **4** | Stable + completed Peak sessions | Playable trial + storm | **Understanding** (+ Essence breadth comparisons if Essence) | **Yes · 3 waves** (Prediction) |
| **7** | Stable + completed Peak sessions | Playable trial + storm | **Embodiment** (+ Essence breadth comparisons if Essence) | **Yes · 6 waves** (Adaptation) |
| **9** | Stable + completed Peak sessions | Playable trial + ascension storm | **Domain** (+ Essence breadth comparisons if Essence) | **Yes · 9 waves** (Coordination) |

- Any one relevant Dao at or above the required depth qualifies, and a cultivator may use different Daos at Realms 4, 7, and 9 ([Dao and Domains](dao-and-domains.md)).
- Earlier proofs remain valid when they meet the path and depth requirement. Several Glimpses never substitute for Understanding.
- Every gate supports multiple valid Dao proofs (e.g., at Realm 9: Body via Forging or Water; Essence via Fire or Water; Soul via Life & Death or Stillness).

### Foundation quality grades (recorded per realm crossing)

Every completed realm crossing records a **Foundation Quality** grade for that specific path and realm. Preparation quality shapes how cleanly the new realm's power settles — without ever permanently bricking a character.

| Grade | How it is earned at Peak | Trial gameplay effect (for that realm's slice) | Repair / upgrade path |
|---|---|---|---|
| **Flawed** | Crossing Peak with uncleared pill stagnation/impurities ([Alchemy and resources](alchemy-and-resources.md)), heavy reliance on Flawed-purity pills, minimal Peak stabilization, or rushing past a Strained Dao Heart. | Mild deficit on that realm's gain (**trial:** `-10%` to that realm's reserve/attribute increment; slightly tighter control margin during the next crossing). | **Always repairable later.** Purge stagnation and run cleansing medicinal baths, Pure/Peerless cleansing remedies, or dedicated re-tempering seclusion drills to elevate the recorded realm from Flawed -> Solid (and then optionally polish toward Flawless). |
| **Solid** | Clean Peak preparation: zero untreated injury, cleared pill stagnation, completed purposeful drills, standard preparation supplies. | Exact `DEC-178` baseline trial curves (`100%` of expected realm gains). | Optional later polish through arduous Peak-grade re-tempering or mastering the next crossing cleanly. |
| **Flawless** | Voluntary **Peak Over-Tempering** before crossing — completing extra mastery drills at Peak, preparing with Pure/Peerless remedies or a tailored Body medicinal bath, entering with a **Clear** Dao Heart, **and/or** cleanly executing **Opt-In Tribulation Tempering** during a Realm 4/7/9 storm. | Lasting polish bonus on that realm's gain (**trial:** `+8%` to that realm's reserve/efficiency increment and steadier resistance against trial/combat disruption; never breaks realm-gap rules in [Combat arts and synergy](combat-arts-and-synergy.md)). | Already at peak quality for that realm; preserved across lossless method switching. |

**Why Flawed is never a dead end:** Rushing a breakthrough to survive an urgent crisis or beat a rival to a harvest is a real tactical choice. Recording **Flawed** makes that haste felt immediately, while keeping full repair reachable through world play so no player is pushed to restart a save.

### Pre-commitment Peak foundation review

Choosing to inspect a breakthrough opens the **Peak Foundation Review** before any cost is spent. Retreat is free until the player explicitly confirms commitment:

1. **Path and destination:** Advancing path, target realm, and preview of the new world capability and reserve/attribute gains.
2. **Foundation quality forecast:** Projected **Flawed**, **Solid**, or **Flawless** outcome with concrete causes (e.g., `"2 stacks of pill stagnation active — soak in a cleansing bath or wait 18 hours to reach Solid"` or `"Peak over-tempering drills complete — eligible for Flawless"`).
3. **Gate proof & bottleneck leads:** For Realms 4, 7, and 9, shows qualifying Dao proofs on this path (and any missing Essence breadth comparisons under `CUL-09`). Every missing requirement displays a plain explanation and **at least one reachable world lead** (never an opaque full bar).
4. **Dao Heart forecast:** Current stability tier (**Clear / Unsettled / Strained**) and whether Heart Demon waves will join the crossing.
5. **Blockers:** Active breakthrough injury on the advancing path blocks commitment outright and costs nothing, linking directly to available treatment routes.
6. **Site, supplies and hazard preview:** Committed materials (consumed once on commitment), elapsed world time, expiring jobs/commitments, nearby ambient qi tier, **exposed bystanders / Yamen law-heat warning** for tribulation sites, and the nearest recovery infirmary or shelter.

---

## 2. Dao Heart stability and Heart Demons (`CUL-17`, `CUL-18`)

A cultivator's **Dao Heart** records the coherence between who they claim to be, the principles they cultivate, and how they act in Yunchuan. It is personal (shared across all three paths) and surfaces concretely at breakthroughs — especially Realms 4, 7, and 9.

### What steadies or strains the Dao Heart

| Direction | Concrete gameplay drivers |
|---|---|
| **Steadies Dao Heart** | Keeping sworn oaths and escort/patronage promises; acting in accord with comprehended Daos; settling unresolved vendettas or debts; disciplined Orthodox or Self-Reliant practice ([Methods and training](methods-and-training.md)); quiet settling reflection in seclusion; calming Soul incenses/teas ([Alchemy and resources](alchemy-and-resources.md)). |
| **Strains Dao Heart** | Breaking sworn oaths or betraying allies; heavy reliance on **Unorthodox** cultivation methods ([Methods and training](methods-and-training.md)); coercive or dark Soul arts such as **Coercive Soul-Searching** and reckless **Echo Vessels** ([Combat arts and synergy](combat-arts-and-synergy.md)); repeated backlash from volatile mid-combat Skill Fusions ([Dao and Domains](dao-and-domains.md)); endangering bystanders with reckless tribulations; carrying unresolved vendettas/karmic debts. |

### Dao Heart tiers and Heart Demon escalation (trial values)

| Tier | Trial range | Pre-breakthrough preview | Effect during Realm 4 / 7 / 9 breakthroughs |
|---|---:|---|---|
| **Clear** | `70–100` | Steady reflection; zero inner interference. | Clean external storm only; eligible for **Flawless** Peak preparation. |
| **Unsettled** | `35–69` | Warns of lingering unrest and lists exact causes (e.g., broken oath, unorthodox residue). | Injects **minor Heart Demon interference** into select storm waves (fleeting perceptual feints, deceptive tell timing, higher composure pressure). |
| **Strained** | `0–34` | Urgent warning recommending settling before commitment (still allows bold attempt). | Summons **full Heart Demon waves** woven into the tribulation — vivid inner echoes of the cultivator's own memories, broken oaths, or rivals demanding resolve alongside the storm. |

### Path-native Heart Demon counterplay

Heart Demon waves obey the same fairness invariants as Phantom Arts (`CUL-15`): they **never hijack player inputs, alter real hit timing, or tamper with the simulation clock**, and they always remain readable with sound off and effects reduced.

- **Body:** Projects phantom balance shifts and feint shock-cues designed to bait premature defensive hardening or waste Blood Essence on the wrong guard angle; defeated by reading real ground weight and committing guard only to physical impact.
- **Essence:** Generates distorted current echoes and false circuit cues attempting to lure the caster into dumping Essence into a dead channel; defeated by tracking the true ambient line and holding disciplined cast timing.
- **Soul:** Weaves counterfeit memories and accusing echoes tied to the cultivator's actual history in Yunchuan; defeated by anchoring to genuine remembered moments and dispersing false voices without losing concentration.

**Calming before commitment:** A player with an Unsettled or Strained Dao Heart can always delay Peak crossing to settle it — via quiet reflection in seclusion (world-time cost), fulfilling or making amends for a broken oath, resolving an active vendetta, or using calming Soul preparations ([Alchemy and resources](alchemy-and-resources.md)).

---

## 3. Ordinary path trials and multi-wave Heavenly Tribulations (`CUL-18`)

### Ordinary path crossings (Realms 1, 2, 3, 5, 6, 8)

Crossings without a heavenly tribulation are focused, playable path-native trials held at a practice court, shrine, wilderness spot, or quiet room:

- **Body trial:** Sustain posture and redirect a sequence of shifting physical loads and kinetic strikes (e.g., bracing timber/stone weight, countering momentum bursts) without collapsing form or exhausting Blood Essence into forced release.
- **Essence trial:** Route and stabilize an expanding essence circuit across shifting environmental interference (crosswinds, damp chill, surging currents) without starving or rupturing circulation.
- **Soul trial:** Preserve a single coherent memory, sound, or intention through overlapping false echoes and sensory distractions without breaking focus.

Completion advances only the tested path to **Early** of the destination realm, unlocks its new world capability, and records the resulting Foundation Quality grade.

### Multi-wave Heavenly Tribulations (Realms 4, 7, 9)

Entering Realms 4, 7, and 9 triggers a live **Heavenly Tribulation** in the world at the cultivator's chosen ground. Skies darken, wind reverses, and witnesses see the event unfold across the skyline.

| Destination realm | Gate Dao depth | Core test | Wave count (trial) | Escalation structure |
|---:|---|---|---:|---|
| **Realm 4** | Understanding | **Prediction** | **3 waves** | Wave 1: telegraph reading & opening impact -> Wave 2: shifting storm front & directional split -> Wave 3: heavy capstone strike (Opt-In Tempering window). |
| **Realm 7** | Embodiment | **Adaptation** | **6 waves** | Combines lightning, gale/pressure shifts, mid-fall trajectory bends, dual-hazard sweeps, Heart Demon interference (if Unsettled/Strained), and two heavy Opt-In Tempering windows. |
| **Realm 9** | Domain | **Coordination** | **9 waves** | Cultivator establishes multiple path-native anchors and coordinates protection across successive compounding waves, elemental/echo surges, Heart Demon trials (if any), and an ascension capstone wave. |

#### Path-native answers (zero cross-path dependency)

Each specialist answers the exact same 3-, 6-, or 9-wave storm strictly through their advancing path:

| Path | How it predicts (Realm 4) | How it adapts (Realm 7) | How it coordinates (Realm 9) |
|---|---|---|---|
| **Body** | Reads strike ground-telegraph, plants footing, and times local hardening or yielding frames via Blood Essence. | Releases/switches defensive and kinetic forms between shifting storm impacts to avoid fatigue collapse. | Distributes storm load across braced physical anchors, holding frame integrity through successive waves. |
| **Essence** | Reads ambient pressure buildup and counters or grounds incoming surges with practiced Dao skills. | Pivots elemental routing mid-fall, choosing affordable lower tiers to preserve Essence for peak waves. | Links and balances multiple formation/ambient anchors across the site without emptying the reservoir. |
| **Soul** | Reads gathering sky-pressure and holds steady concentration while dispersing blinding perceptual echoes. | Shifts mental focus across simultaneous false-omen and true-strike cues without triggering backlash. | Keeps multiple contested perceptual/memory anchors coherent across sustained waves until ascension settles. |

#### Method style modifiers (`methods-and-training.md`)

A cultivator's active method style directly shapes the character of their Heavenly Tribulation:

| Method style | Trial storm modifier | Gameplay trade-off |
|---|---|---|
| **Orthodox** | Standard (`1.00×` baseline trial intensity, standard wave pacing). | Cleanest, most predictable storm; relies on local ambient harmony. |
| **Self-Reliant** | Fiercer storm (**trial:** `+20%` strike force/pressure, shorter respite between waves). | Heaven pushes back harder against an independent inner furnace; rewards the style's resistance to external suppression and grants a wider **Flawless** polish reward on clean Opt-In Tempering. |
| **Unorthodox** | Hostile, volatile storm (**trial:** `+25%` intensity + guaranteed added Heart Demon / destabilizing pulse). | Mirrors accumulated karmic/Dao Heart friction; surviving cleanly proves brutal mastery, while sloppy preparation risks Severe Injury. |

### Opt-In Tribulation Tempering

During designated heavy strikes in a Realm 4, 7, or 9 tribulation, the sky telegraph highlights a readable **Tempering Window** (Stage 2 amber-jade alignment at Realm 4; ordered celestial gold geometry at Realms 7–9 — always legible with reduced effects):

- **Safe response (deflect / evade / ground):** Protects stability and finishes on the prepared Solid (or Flawed) trajectory.
- **Opt-In Tempering (deliberate brace & absorb):** The player intentionally channels the incoming strike through their advancing path:
  - *Body:* Locks sinew and marrow into the strike to forge physical density.
  - *Essence:* Draws raw storm force through active meridians to scour impurities and deepen circulation control.
  - *Soul:* Holds clear awareness open at the eye of the pressure wave to burn away residual doubt.
- **Risk/reward outcome:** Clean execution upgrades the crossing's Foundation Quality one step toward **Flawless** (e.g., Solid -> Flawless, or offsets minor imperfections) and reinforces peak control. Botching the timing immediately inflicts heavy reserve shock, threatens trial failure, and escalates any resulting failure to a **Severe Injury** (`CUL-19`). Opt-In Tempering is never required to pass.

### Intruder escalation and tribulation baiting

Every live Heavenly Tribulation projects a clearly marked **Tribulation Zone** (trial radii: **~25 m** at Realm 4, **~50 m** at Realm 7, **~90 m** at Realm 9) with ground-level boundary cues readable at the 2–6 m shoulder camera.

- **Escalation on intrusion:** If any outsider — rival martial artist, bounty hunter, constable, wild beast, or curious bystander — enters the active Tribulation Zone, the storm recognizes interference and **escalates in intensity** (**trial:** `+15%` storm force per active intruder, capped at `+60%`, plus secondary arcing strikes that actively target intruders as well as the cultivator).
- **Tactical baiting (sandbox double-edged sword):** Triggering a breakthrough when cornered by hostile pursuers or luring aggressive monsters/raiders into your zone is a valid, dangerous tactic: the storm batters your enemies while raising your own survival bar and injury risk.
- **Non-lethal resident invariant & civic consequences (`CUL-25`, `vision.md`):**
  - Settled human residents (townsfolk, dockworkers, merchants, city constables, ordinary NPCs) struck by tribulation arcs are **strictly incapacitated/injured and never killed**.
  - Starting a tribulation inside a populated street, market, or quay (e.g., Shuangjin or Danyang) damages stalls/roofs, immediately triggers **Yamen constable pursuit / Wanted Heat**, harms local faction reputation, and inflicts **Dao Heart strain** if innocents are caught in the radius.
  - Choosing secluded ledges, mountain shrines, empty sandbars, or Sect Seat trial grounds avoids civic fallout — making site selection an active pre-breakthrough decision previewed before commitment.

### Visual presentation and readability (`CUL-29`, `DEC-167`)

Following [World, presentation and NPCs](world-presentation-and-npcs.md) and [Art direction §9](../art-direction.md#9-three-stage-cultivation-language):

- **Realm 4 tribulations** introduce clear Stage 2–3 crossover spectacle (darkened cloud front, reversing wind/cloth, crackling amber-jade and lightning ground vectors, visible defensive mantles/shrouds).
- **Realms 7 and 9 tribulations** escalate to ordered celestial gold geometry and sky-splitting storm architecture harmonizing with the Garden of Immortals ([DEC-166](../decisions.md#yunchuan-atlas)).
- Across all three scales, ground impact telegraphs, Tribulation Zone perimeters, Opt-In Tempering windows, anchor status, and safe exit lines must remain legible on **Epic (2560 × 1440)** and **Low (1920 × 1080)**, with **normal and reduced effects**, and when viewed across bright openings or dark doorways ([Visual fidelity](../visual-fidelity.md)).

---

## 4. Tiered breakthrough injuries and three cure routes (`CUL-19`)

Failing an ordinary trial or Heavenly Tribulation never erases progress, but overstraining the vessel leaves a real condition to treat before attempting that path's crossing again.

- **What causes NO cultivation injury:** Mistaken Dao theories (`CUL-08`), empty combat reserves (`CUL-02`), ordinary Body fatigue (`CUL-13`), or choosing to retreat before committing at Peak.
- **Separate from combat Soul Erosion (`CUL-14`):** The 3-stage combat erosion ladder (*Rattled -> Fractured Focus -> Vulnerable Mind* in [Combat arts and synergy](combat-arts-and-synergy.md)) is tracked and healed independently of breakthrough injuries.

### Two injury severity tiers

| Severity | Typical triggers | Breakthrough effect | Combat effect on injured path (trial) | Unaffected systems |
|---|---|---|---|---|
| **Minor Strain** | Failing an ordinary crossing lightly; aborting early under mild strain; harsh recoil from a volatile mid-combat Skill Fusion ([Dao and Domains](dao-and-domains.md)). | Blocks further breakthrough attempts on the strained path until cleared. | Mild penalty on that path only: `-15%` effective reserve ceiling and brief circulation/stance hiccups under heavy load. | Other two paths, Dao proofs, learned techniques, movement. |
| **Severe Injury** | Failing a Heavenly Tribulation wave heavily; forcing a crossing under a Strained Dao Heart; botching **Opt-In Tribulation Tempering**. | Blocks further breakthrough attempts on the injured path until fully cured. | Active path-specific combat impairment (below) until treated. | Other two paths remain fully playable and advanceable; Peak rank and all proofs stay intact. |

#### Path-specific Severe Injuries

| Injured path | Severe Injury name | Concrete combat and world impairment (trial values) |
|---|---|---|
| **Body** | **Fractured Foundation** | Maximum Blood Essence ceiling reduced by **`30%`**; sustained forms hit fatigue thresholds sooner; slightly weaker poise/stagger resistance against heavy impacts. |
| **Essence** | **Blocked Channel** | Maximum usable Essence ceiling reduced by **`30%`**; slower ambient circulation; sustained or high-tier casts suffer periodic circulation cutouts that widen interrupt windows. |
| **Soul** | **Persistent False Echo** | Unreliable passive rank/presence sensing; lower innate resistance margin against hostile Soul pressure; occasional minor perceptual static (never hides mandatory physical clues or hijacks inputs). |

### Three cure routes (guaranteeing silver-free recovery)

Every breakthrough injury displays its exact effect, estimated recovery time, and all reachable treatment options:

| Cure route | Cost & requirement | Trial recovery duration | Notes |
|---|---|---|---|
| **1. Paid Infirmary / Apothecary Care** | Silver at a Shuangjin/town infirmary, apothecary, or sect clinic. | **Minor Strain:** ~6 in-world hours · **Severe Injury:** ~12–18 in-world hours. | Fastest civic option; also lets the healer diagnose active pill stagnation. |
| **2. Gathered / Brewed Remedy or Medicinal Bath** | Path-matched ingredients + personal alchemy/bath or commissioned brew ([Alchemy and resources](alchemy-and-resources.md)). | **Minor Strain:** ~4–6 in-world hours · **Severe Injury:** ~8–16 in-world hours (faster with Pure/Peerless grade). | Body medicinal baths, Essence clearing elixirs, and Soul calming teas simultaneously purge pill stagnation alongside curing the injury. |
| **3. Free Supervised Rehabilitation (Always Available)** | **Zero silver, zero rare items** — world-clock time only at any public clinic, practice court, or sanctuary. | **Minor Strain:** ~18–24 in-world hours · **Severe Injury:** **48 in-world hours** (aligned with PR #129 trial baseline). | Always reachable while injured and penniless (`DEC-178` invariant). Supports safe interruption, keeping prorated recovery already completed. |

Full treatment restores **100%** of the impaired function and immediately re-opens the Peak Foundation Review for a clean retry.

---

## 5. Immortality, hostile seals and Realms 6–9 tactical projections (`CUL-27`)

### Entering immortality (Early Realm 9)

Completing the 9-wave Realm 9 Heavenly Tribulation on **any one path** grants full immortality:

- **Body:** **Immortal Body**
- **Essence:** **True Immortal**
- **Soul:** **Immortal Consciousness**

There is **no 10th realm** and no forced aging before or after ascension. Advancing through **Mid, Late, and Peak Realm 9** deepens the immortal condition: faster reconstruction speed, higher resistance against hostile sealing, wider anchor reach, and peak expression of Unity-depth Daos, teaching disciples, founding synthesized Daos, and exploring the **Radiant Celestial Courts** (`P2-5`, [DEC-166](../decisions.md#yunchuan-atlas) — a destination, never a prerequisite for immortality).

### Path-native anchors and reconstruction

Mortal defeat never deletes the hero (it resolves through infirmary rescue, arrest/escape, or lost supplies per [Vision](../vision.md#3-martial-combat)). For an immortal, physical destruction triggers **immortal reconstruction** at a surviving path-native anchor instead of mortal defeat:

| Immortal path | Anchor nature | Example Yunchuan anchor placements |
|---|---|---|
| **Immortal Body** | Surviving **imprint in physical matter** | A tempered practice anvil, carved bronze quay pillar, mountain cliff mark, or inscribed stone threshold. |
| **True Immortal** | Persistent **environmental current carrying the cultivator's signature** | A river confluence eddy, alpine wind pass, shrine lamp flame, or rich ambient qi node ([Alchemy and resources](alchemy-and-resources.md)). |
| **Immortal Consciousness** | Coherent **memory of self** anchored to place or keepsake | A deeply remembered courtyard, quiet harbor shrine, personal heirloom, or witnessed landmark. |

- **Anchor count (trial):** Early Realm 9 sustains **1** active anchor -> Mid **2** -> Late **3** -> Peak **4** (placed deliberately in the world during safe seclusion).
- **Multi-path immortals:** Reaching Realm 9 on a second or third path adds **alternate anchor families** (giving backup return routes if one anchor type is disrupted or sealed), **never** extra automatic lives or stacked revival charges.

### Hostile seals and solo escape guarantee

Because an immortal cannot simply be killed, high-realm foes, rival elders, or ancient hazards deploy **hostile seals** to delay reconstruction or pin an immortal's surviving imprint, current, or memory.

- **Active Escape (Playable Path Challenge):** Trapped inside a seal, the player engages an interactive escape test built strictly around their immortal path:
  - *Body:* Reads structural load seams in the seal's enclosure and applies rhythmic shock/leverage to fracture it.
  - *Essence:* Traces the containment circuit and redirects its pressure back against a binding node.
  - *Soul:* Cuts through layered false memories inside the seal to isolate and shatter the keeper's anchor point.
- **Guaranteed Solo Fallback (Zero Soft-Lock):** Even when every external anchor is destroyed or sealed and no companion or second path exists, the immortal can always commit to a **self-directed solo escape** through their own path at a meaningful **in-world time cost** (**trial:** `3–7` in-world days depending on seal strength, reduced by Mid/Late/Peak Realm 9 mastery). Time advances normally on Yunchuan's clock while the world moves on, and the immortal returns intact at a safe threshold.

### Tactical Projections (Realms 6–9)

From **Early Realm 6** onward, each path unlocks a **Tactical Projection** — a temporary field extension funded by that path's own reserve for scouting, combat deception, remote interaction, or anchor placement:

| Path | Unlock realm | Projection form | Tactical uses & vulnerability |
|---|---|---|---|
| **Body** | Realm 6 (**Golden Body**) | **Pressure Echo** | Projects a condensed kinetic silhouette/shock-echo over short-to-medium distance to bait guards, trigger physical traps/plates, or stamp a distant Body anchor. Drains Blood Essence; fades instantly at zero or on heavy disruption. |
| **Essence** | Realm 6 (**Void Refinement**) | **Condensed Current Projection** | Shapes local ambient currents into a visible field projection to inspect distant terrain, link scattered formation lamps (`cultivation-baseline.md`), seed an Essence current anchor, or distract foes. Drains Essence continuously. |
| **Soul** | Realm 6 (**Spiritual World**) | **Astral Consciousness Scout** | Projects clear awareness beyond closed gates, walls, or valleys while the **real body remains stationary and exposed**. Supports scouting, tracking presence, or seeding a Soul memory anchor; drains Soul Essence and snaps back immediately if the exposed body is disturbed. |

**Scaling across Realms 6–9 (trial):** Realm 6 supports short-range, brief projection; Realm 7 widens range and steadies control under weather/interference; Realm 8 sustains clearer remote interaction; Realm 9 supports long-range anchor inspection and rapid dismissal/recall.

**Hard anti-bypass invariant (non-negotiable):**
- Tactical Projections **NEVER** meditate, cultivate, enter seclusion, complete training drills/sessions, gather materials, brew pills, earn Dao proofs, or advance a second or third path in parallel.
- Only one active projection may exist per path at a time, and its upkeep draws strictly from its own path's reserve (no cross-funding).
- This preserves `DEC-178`'s honest 2×/3× multi-path cost and `CUL-04`'s world-time seclusion stakes.

---

## 6. Architecture, persistence (`CUL-05`) and trial data (`PROC-005/006`)

### Deterministic `MurimCore` vs. Unreal `MurimGame` split

| Layer | Owned responsibilities |
|---|---|
| **`MurimCore` (deterministic simulation)** | Per-path/per-realm Foundation Quality records (`Flawed/Solid/Flawless`) and repair state; Peak over-tempering counters; Dao Heart numeric score, tier (`Clear/Unsettled/Strained`), and strain history; gate & prerequisite validator (strictly Realms 4/7/9 + Essence breadth check); transactional breakthrough/tribulation state machine (`AttemptId`, wave index, method-style modifier, Opt-In Tempering flags, intruder counter); tiered injury state (`MinorStrain` / `SevereInjury`), combat impairment modifiers, and prorated rehab timer; immortal anchor registry, hostile seal escape timers; Tactical Projection upkeep/range validation and hard non-cultivation guard; autonomous NPC breakthrough/injury resolution (`CUL-25`). |
| **`MurimGame` (Unreal world, VFX & UI)** | Peak Foundation Review modal & bottleneck lead markers; playable ordinary trial & 3/6/9-wave tribulation encounter directors; ground telegraphs, Tribulation Zone boundaries, Opt-In Tempering prompts, Heart Demon audiovisual cues (readable with sound off & effects reduced); intruder detection, non-lethal resident incapacitation, and Yamen law-heat hooks; infirmary/bath world interactions; immortal reconstruction & seal-escape scenes; Tactical Projection actor/camera presentation. |

### Mid-trial save/reload idempotency (`CUL-05`, `C06`)

Saving, quitting, or crashing during seclusion, an active trial, a live Heavenly Tribulation, or injury rehabilitation must never duplicate costs, duplicate rewards, or erase resolved failures:

1. **Single transactional commitment:** Confirming a breakthrough creates a unique versioned `AttemptId`, immediately deducts committed supplies **once**, records the site and start timestamp, and writes `AttemptState = Active`.
2. **Checkpoint fidelity:** Mid-trial saves persist exact `AttemptId`, current wave index, remaining reserves (unrounded), active Opt-In Tempering results, intruder count, Dao Heart tier, and elapsed world time.
3. **Idempotent resolution:** Transitioning `Active -> Succeeded` or `Active -> Failed` marks `AttemptId` finalized atomically before granting realm advancement or applying injury/elapsed time. Reloading a finalized attempt never re-runs rewards or re-charges supplies; reloading an active attempt resumes cleanly from the saved wave/phase.
4. **Rehab & seal timers:** Interrupted rehabilitation or hostile seal escape saves exact fractional world-time progress already earned, never granting double credit on reload.

### Consolidated trial values (data-driven, editable without code changes)

All numeric parameters below are **trials** for paired P2-2 specs and `CUL-30` balance tuning:

| Parameter | Trial value | Scope |
|---|---|---|
| Flawed foundation realm-slice modifier | `-10%` on that realm's gain | `CUL-17` |
| Flawless foundation realm-slice modifier | `+8%` on that realm's gain | `CUL-17` |
| Dao Heart tier bands | Clear `70–100` · Unsettled `35–69` · Strained `0–34` | `CUL-17`, `CUL-18` |
| Heavenly Tribulation waves | Realm 4: `3` · Realm 7: `6` · Realm 9: `9` | `CUL-18` |
| Tribulation Zone radii | Realm 4: `25 m` · Realm 7: `50 m` · Realm 9: `90 m` | `CUL-18` |
| Method style tribulation modifiers | Orthodox `1.00×` · Self-Reliant `1.20×` · Unorthodox `1.25×` + Heart Demon pulse | `CUL-18` |
| Intruder storm escalation | `+15%` intensity per active intruder (cap `+60%`) | `CUL-18` |
| Minor Strain penalty / free rehab time | `-15%` effective path reserve ceiling · `18–24 h` free rehab (`~6 h` paid/brewed) | `CUL-19` |
| Severe Injury penalty / free rehab time | `-30%` effective path ceiling (Body/Essence) or echo impairment (Soul) · `48 h` free rehab (`~8–18 h` paid/brewed) | `CUL-19` |
| Immortal anchor slots (Realm 9) | Early `1` · Mid `2` · Late `3` · Peak `4` | `CUL-27` |
| Solo hostile seal fallback escape time | `3–7` in-world days (reduced by Mid/Late/Peak Realm 9) | `CUL-27` |

---

## 7. Verification cases

Automated unit/integration tests cover `MurimCore` rules and state transitions (`PROC-002`); editor and independent visual checks cover presentation and reduced-effects readability (`PROC-004`, `DEC-167`). Existing baseline cases `C01`, `C02`, `C06`, and `C09` remain binding, extended by **`C32`**, **`C33`**, and **`C34`**:

| Case | Setup and expected result |
|---|---|
| **C01 · Independent ascent** | Run Body, Essence, and Soul individually from Untrained through all 36 stages while the other two remain Untrained. Verify immortality begins on entering Early Realm 9 and Peak Realm 9 permits no 10th realm. |
| **C02 · Thresholds & strict gates** | For each path test entering Realms 4, 7, and 9 one Dao depth short, at threshold, and above (with Essence breadth comparisons checked for Essence). Missing proof blocks commitment with zero cost and shows a world lead; matching proof on the advancing path opens the tribulation. Confirm Realms 1, 2, 3, 5, 6, and 8 impose zero Dao gates or tribulations. |
| **C06 · Failure, persistence & silver-free recovery** | Commit a breakthrough, save mid-trial, reload, fail, save mid-rehab, reload, and finish silver-free rehabilitation with zero silver. Verify supplies and elapsed time are deducted exactly once, Peak stage and Dao proofs survive, injury blocks retry until cured, and retry succeeds cleanly after treatment. |
| **C09 · Immortality & solo seal escape** | Ascend each path alone to Realm 9. Trigger destruction with an active anchor and verify path-native reconstruction. Seal or sever every external anchor with no companion or second path and verify both active path-native escape and guaranteed time-cost solo fallback escape. Confirm a second immortal path adds an alternate anchor type and never grants an extra automatic life. |
| **C32 · Foundation quality & repairability** | Advance across Peak with uncleared pill stagnation and confirm **Flawed** quality with its mild trial deficit; cleanse via medicinal bath/remedy/re-tempering and verify upgrade to **Solid** (confirming zero permanent lockout). On a separate Peak crossing, complete Peak over-tempering or clean **Opt-In Tribulation Tempering** and verify **Flawless** quality and its bounded trial bonus. |
| **C33 · Dao Heart, Heart Demons & tribulation escalation** | Run Realm 4 (3-wave), Realm 7 (6-wave), and Realm 9 (9-wave) tribulations under **Clear** vs. **Strained** Dao Heart and across **Orthodox**, **Self-Reliant**, and **Unorthodox** methods; confirm Heart Demon wave injection, storm intensity scaling, and Opt-In Tempering success (Flawless upgrade) vs. failure (Severe Injury). Send a hostile NPC and a settled resident into an active Tribulation Zone; verify storm escalation, intruder strikes, strict non-lethal incapacitation of the resident, and city Yamen heat + Dao Heart strain when triggered in a settlement. |
| **C34 · Tiered injuries & non-cultivating projections** | Trigger **Minor Strain** and **Severe Injury** on each path; confirm active combat impairment and breakthrough block on the injured path while other paths remain unimpaired, verify all three cure routes (paid, remedy/bath, free time rehab), and confirm complete separation from `CUL-14` combat Soul Erosion. Activate a Realm 6+ **Tactical Projection** on Body, Essence, and Soul; verify single-path reserve drain, safe release at zero, and strict rejection of any attempt to meditate, run training sessions, earn Dao proofs, or train another path through the projection. |

---

## Cross-references

- [Cultivation systems index](README.md) · [Cultivation baseline](../cultivation-baseline.md) · [Implementation goals](../proposals/cultivation-implementation.md)
- [Methods and training](methods-and-training.md) *(Method grades, Orthodox/Self-Reliant/Unorthodox styles, purposeful training, seclusion)*
- [Dao and Domains](dao-and-domains.md) *(Dao proofs, Essence breadth comparisons, volatile Skill Fusion recoil)*
- [Combat arts and synergy](combat-arts-and-synergy.md) *(Independent reserves, Body fatigue, 3-stage Soul Erosion, Dark Soul arts)*
- [Alchemy and resources](alchemy-and-resources.md) *(Purity grades, pill stagnation, cleansing remedies, Body medicinal baths, ambient qi)*
- [World, presentation and NPCs](world-presentation-and-npcs.md) *(Witnessed tribulations, autonomous NPC parity, non-lethal residents, earlier visual spectacle, flight)*
