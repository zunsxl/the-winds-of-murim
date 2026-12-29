# The Winds of Murim · P2-2 Product Specification: Three cultivation paths

**Status:** Draft 1 · in implementation

**Release Tier:** Tier 2: Production

**Version:** None assigned. This is the first part of roadmap slot [P2-2](../scope.md#phase-2--regional-expansion-and-ascent). `VERSION` stays as it is.

**Scope:** The Body, Essence and Soul paths (nine realms each, four stages per realm), held arts and favorable surroundings (`CUL-02`), and the Lotus Guard hero HUD (`ART-045`). Cultivation methods, Daos, techniques, materials, combat, flight, NPC cultivation and cultivation menus stay out of scope.

**Authority:** [DEC-177](../decisions.md#cultivation-paths) · [DEC-178](../decisions.md#cultivation-baseline) · [DEC-179](../decisions.md#cultivation-systems-expansion) · [Cultivation and the Dao](../cultivation-baseline.md) · [Vision](../vision.md#2-travel-and-cultivation) · [Standing rules](../decisions.md#standing-rules) · [Technical specification](p2-2-cultivation-paths-technical-spec.md)

**Release goal.** A cultivator can climb any one of three separate paths from untrained to immortal, or divide the same effort between them, and every step, failure, recovery and saved game treats the three paths as three.

## Intent and feel

One path is a whole life. A second or third is a second or third life's work, never a discount and never a tax. The player always knows what the next step lacks, commits to a trial on purpose, and never loses a rank, an insight or finished training when it fails.

Numbers marked *trial* are starting points in `Content/Data/Cultivation.json` and can change after play. They were chosen before the [detailed guides](../cultivation/README.md) were approved. The [open questions](#open-questions) list the ones the [cultivation guide](../cultivation-baseline.md) leaves out and the two that differ from the detailed guides.

## Features

| ID | Feature | Player-visible outcome |
|---|---|---|
| **F-01** | Three paths | Body, Essence and Soul each have their own rank, training, reserve, injury and trial. Nothing done on one changes another. |
| **F-02** | Nine realms, four stages | Early, Mid, Late and Peak in each realm, 36 stages per path, with the owner's [realm names](../cultivation-baseline.md#what-each-breakthrough-changes). Untrained sits outside the ladder. |
| **F-03** | Training | Each step takes 10 training sessions (*trial*), the same at every stage and on every path. |
| **F-04** | Breakthroughs | Entering any realm, the first included, takes a trial that the player begins. Entering realms 4, 7 and 9 is a heavenly tribulation. |
| **F-05** | Gates | Realms 4, 7 and 9 ask for Understanding, Embodiment and Domain, shown on that very path. |
| **F-06** | Failure and recovery | A failed trial costs no progress and can be tried again. An overstrain injures that path until it is treated. |
| **F-07** | Reserves | Blood Essence, Essence and Soul Essence, each spent and recovered on its own. |
| **F-08** | Attributes | Body stages raise strength, speed and durability. Soul stages raise soul strength. Fatigue lowers the body for a while. |
| **F-09** | Immortality | Realm 9 on any one path. |
| **F-10** | Saving | The state of all three paths, a trial under way included, can be saved and resumed without paying or gaining twice. |
| **F-11** | Sustained arts | An art that is held drains its own reserve until it is released or the reserve is empty. |
| **F-12** | Lotus Guard HUD | Hero view displays session health (0–100, separate from cultivation) in the lower-left lotus, independent reserve tracks for trained paths starting at Early 1, and fatigue or ready-trial notices. |

## Rules

### Ladder and training

1. A path starts untrained. Its steps are Early 1, Mid 1, Late 1, Peak 1, Early 2 and so on to Peak 9, which is the last.
2. Every step needs all its sessions. They can come in any portions. More sessions than the step needs are used only in part, and one call never trains two steps.
3. Mid, Late and Peak are entered the moment the step is trained. Early of any realm is not. There the trained step waits for the player to begin a trial.
4. From untrained to Peak 9 one path costs 360 sessions. Equal ranks on two paths cost exactly twice that and on three exactly three times.

### Breakthroughs

5. A trial can begin when the path is untrained or at Peak below realm 9, its step is fully trained, the path is not injured, no trial is under way on it, and the gate of the destination is met. Otherwise it is refused and costs nothing. A path can begin at most one million trials. The preview names each thing that is missing. In realm 9 there is nothing further to preview.
6. Entering 4, 7 or 9 needs a demonstration on this path at Understanding, Embodiment or Domain, or deeper. Other realms need none. A demonstration keeps its value. A deeper one replaces a shallower one, never the reverse.
7. Beginning a trial gives it a number and costs nothing. While it runs, the path takes no training.
8. Success enters Early of the next realm with nothing done towards the step after it. The other paths do not move.
9. Failure keeps the rank, the insight and the sessions. A new attempt can begin at once and needs no new sessions.
10. An overstrain is a failure that also injures the path. No trial can begin on it until it has had 48 hours of rehabilitation (*trial*). The other paths are free. Treatment costs time only, no silver, and may be interrupted and resumed.
11. A trial ends once. Its number cannot be used again, and neither can a wrong one.

### Reserves

12. A full reserve at stage index *s*, from 0 at Early 1 to 35 at Peak 9, holds *start × growth^(s/4)*. Essence starts at 100 and doubles every realm, so it holds 200 at Early 2, about 336 at Peak 2 and 6,400 at Early 7. Blood Essence and Soul Essence hold 100 at every stage (*trial*).
13. Entering Early 1 fills the new reserve. Later steps raise what it can hold and leave the amount in it. An untrained path has no reserve.
14. Spending takes the whole amount or nothing. No reserve pays for another, and none of them is health. Spending never lowers a rank or an insight.
15. Recovery is a share of the full reserve per hour and depends on what the cultivator does:

| Activity | Blood Essence | Essence | Soul Essence | Injury |
|---|---|---|---|---|
| Combat | None | None | None | None |
| Lull | Full in 1 h (*trial*) | None | None | None |
| Rest | Full in 15 min (*trial*) | None | None | None |
| Circulation | As at rest | Full in 8 h, or in 4 h in favorable surroundings (*trial*) | None | None |
| Seclusion | As at rest | None | A quarter per day, full in 96 h | None |
| Rehabilitation | As at rest | None | None | Heals the treated path |

16. Dividing the same time into smaller parts gives the same result. For that reason amounts within a billionth of an uninjured full reserve count as equal: when a reserve is full or empty, when something is spent and at the fatigue marks. Up to a ten-millionth of an hour counts as no time when a held art empties a reserve. A billionth of a treatment counts as no time when an injury heals.
17. While Body is injured its reserve holds half as much (*trial*), and anything above that is lost at once. It still fills in the same time. While Essence is injured, circulation restores no Essence. A Soul injury has no effect here beyond barring the next trial, because the sensing it disturbs is not built yet.

Seclusion means safe seclusion. When it is disturbed it ends, and what it has restored stays. Rules 23 to 27 cover arts that are held.

### Attributes

18. Strength, speed and durability are multiples of an untrained body. After *n* steps on the Body path each is *growth^(n/4)*, with growth per realm of 1.35, 1.04 and 1.35 (*trial*). Soul strength is the same with 1.35 on the Soul path, and does not depend on the reserve.
19. Fatigue follows the share of Blood Essence left, before rounding. The share is taken of what an uninjured Body would hold, so an injury never lifts fatigue. It multiplies the trained strength, speed and durability once: 100% above a quarter, 90% from a quarter down to above a tenth, 75% from a tenth down to above zero, 60% at zero. Recovery lifts it at the same marks. Someone without Body training has no fatigue.

### Saving

20. A saved state holds rank, sessions, deepest demonstration, reserve, injury, trial count and any trial under way for each path. Restoring it gives back exactly the same state.
21. A state that could not have come from play is refused whole and the present one stays. That covers an unknown schema or depth, a rank off the ladder, a negative or non-finite amount, a trial count above one million or too small for the realm and the trials behind it, a realm entered without its demonstration, a trial begun away from a threshold, together with an injury, a trial or an injury without a single session behind it, an injury away from a threshold, and any reserve or sessions where the path cannot have them.
22. Amounts above what the present numbers allow are lowered to them, so that retuning never costs a rank. A step inside a realm that this leaves fully trained is entered.

### Sustained arts

23. An art that is held drains the reserve of its own path evenly while time passes, and no other reserve. Several arts on one path drain it together. A path that is untrained or has an empty reserve can hold none.
24. A reserve recovers nothing while an art drains it, whatever the cultivator does. The other reserves recover as usual. After the last art on the path ends it recovers again by rule 15.
25. When the reserve is empty, every art on that path ends at that moment, whether the last of it was drained or spent. Nothing goes below zero and nothing else is lost. The time left after that moment counts as recovery. A slow art still uses up the last billionth, which rule 16 already counts as empty, before it ends.
26. An art can be released at any time and keeps what it has not used. Each art has a number that is never used again. An art that has ended cannot be released again.
27. Held arts and the present activity are not saved. Loading a state or starting a new session ends every held art and begins a lull. A new trial, a stage gained and an injury do not.

## Edge cases

| ID | Situation | Expected behaviour | Check |
|---|---|---|---|
| **EC-1** | A trial is ended twice, or with an old number | The second call is refused and nothing changes | T-CORE-34 |
| **EC-2** | A save is made during a trial and loaded | The same trial is still under way and it ends once | T-CORE-39, T-ENG-59 |
| **EC-3** | More is offered than the step needs | Only the need is used and the rest stays with the player | T-CORE-33 |
| **EC-4** | Body is injured with a full reserve | The reserve drops to the lowered limit. It is not refilled when the injury heals. | T-CORE-36 |
| **EC-5** | The world clock is set back by a new session or the title screen | No time is credited for the jump | T-ENG-58 |
| **EC-6** | The data file is missing, damaged or out of range | The compiled numbers are used whole | T-CORE-40, T-ENG-57 |
| **EC-7** | A save is missing, cut short, damaged or impossible | Loading is refused and the present progress stays | T-ENG-59 |
| **EC-8** | One stretch of time goes past the moment the reserve is empty | The arts end at that moment and the rest of the time recovers the reserve, as if the stretch had been two | T-CORE-41 |
| **EC-9** | An art is released after it has ended, or with a wrong number | The call is refused and nothing changes | T-CORE-41 |
| **EC-10** | A save is loaded, or refused, while an art is held | A loaded save ends the art. After a refused one the art is still held. | T-CORE-41, T-ENG-61 |

## Art requirements

Features `F-01` through `F-11` are simulation, persistence and development-command systems and need no art assets. Only `F-12` (Lotus Guard HUD) introduces shipping art, authored as original project vectors under [ART-RULE-003](../decisions.md#art-sourcing-rules) and logged in the [art ledger](../../ArtSource/ART_README.md).

| ID | Item | Purpose / Features | Variants (count) | Disposition | Direction |
|---|---|---|---|---|---|
| **ART-045** | Lotus Guard HUD vectors | F-12 | 7 SVG vectors (disc, petal, Blood Essence track, Essence track, Soul Essence track, silk fill weave, notice plaque) | New | Selected Lotus Guard direction within the approved dark lacquer-ink and Song xuan-paper HUD language ([DEC-042](../decisions.md#v010-decisions), [DEC-064](../decisions.md#v014-decisions), [DEC-093](../decisions.md#open-world-pivot-decisions-v020)). |

### ART-045

- **Visual requirements:** Lotus Guard sits at the lower left in hero view. Eight ivory petals show health against dark bronze. Each carries one eighth of the total, with partial light between steps. The outer rim reads continuously clockwise from the top. The heart stays visible at zero. Show trained reserves beside the lotus in order from top to bottom: Blood Essence has a red drop, Essence a blue spark and Soul Essence a purple eye. Close gaps left by untrained paths and leave an empty track when a trained reserve runs out. A fatigue warning takes precedence over a ready trial. Keep the center clear and omit the minimap and compass.
- **Acceptance:** Verified by **AC-013** at 1920 × 1080 and 2560 × 1440 (75 HP lights six petals and three quarters of the rim; independent red, blue and purple tracks read cleanly; full-health guard stays visible across movement, stops and resumed movement; fatigue notice renders above the lotus; `F10` hides the HUD and inspection mode restores the exploration badge and compass).

### Areas that need no art

| Area | Reason |
|---|---|
| Cultivation progression, trials, reserves, attributes, held arts and saves (`F-01`–`F-11`) | Deterministic simulation, data config, save persistence and non-Shipping console commands with no dedicated world VFX, models or menus in this slice. |
| Inspection-mode HUD and compass | Reuses the existing exploration badge and compass ribbon unchanged. |
| Hero model and locomotion | Reuses the existing `v0.3.0` Hua Yan model and movement clips unchanged; session HP and Body speed add no mesh or animation changes. |

## Acceptance criteria

| ID | Criterion | Verification |
|---|---|---|
| **AC-001** | Each path climbs alone from untrained through all 36 stages while the other two stay untrained. Immortality begins on entering realm 9 on that path. Peak 9 opens no tenth realm (guide case C01). | T-CORE-32 |
| **AC-002** | On every path, realms 4, 7 and 9 refuse a demonstration one depth short and accept the exact depth and deeper ones. No other realm asks for one, and a demonstration on one path opens no gate on another (C02, C03). | T-CORE-35 |
| **AC-003** | Ten sessions advance one path by one step. The same step costs 20 on two paths and 30 on three. A paused path neither advances nor changes the price of the others (C11). | T-CORE-33 |
| **AC-004** | After a failure or an overstrain the rank, insight and sessions are unchanged, the other paths are untouched, and after treatment without silver a new attempt can succeed (C06). | T-CORE-34, T-CORE-36 |
| **AC-005** | With no regeneration all 36 Essence capacities match the curve within one part in a billion. 25 fits 4, 8 and 16 times at Early 1, 2 and 3. 300 is refused at Late 2 and accepted at a full Peak 2. 6,400 is accepted at a full Early 7 and 6,399 refuses 6,400 (C12, C18). | T-CORE-37 |
| **AC-006** | Every Body stage raises strength, speed and durability, and every Soul stage raises soul strength. The fatigue marks at 50%, 25%, 10% and zero give the stated penalty in both directions, and full recovery gives back the trained values (C13, C23). | T-CORE-38 |
| **AC-007** | From empty, Blood Essence is full first and Soul Essence last. Soul Essence gains nothing in combat, a lull or rest, 6.25% in six hours of seclusion and everything in four days (C21). | T-CORE-37 |
| **AC-008** | A state saved at any point and restored continues exactly like one that was never saved, except that held arts end and the present activity becomes a lull (rule 27). Every kind of impossible state is refused without a change (C06). | T-CORE-39, T-ENG-59 |
| **AC-009** | In the game, time in play and through Pass Time recovers and heals by the present activity. Menus that pause the clock restore nothing. A new session starts untrained. | T-ENG-58 |
| **AC-010** | The data file in the build holds the numbers in these rules, and the game uses them. | T-ENG-57 |
| **AC-011** | With 100 Blood Essence and a drain of 5 a second an art lasts 20 seconds. Released after 6 seconds it leaves 70, which lasts another 14. It ends at zero without going below, and a full Essence reserve stays full throughout. Blood Essence recovers only after the art has ended (C19). | T-CORE-41, T-ENG-61 |
| **AC-012** | From empty, circulation fills Essence in 8 hours in ordinary surroundings and 4 in favorable ones. Surroundings change neither other reserve. With either, Blood Essence is full first and Soul Essence last (C21). | T-CORE-42, T-ENG-61 |
| **AC-013** | With 75 of 100 HP, six petals and three quarters of the rim are lit. Damage leaves Blood Essence unchanged. Each trained track shows its own fraction of capacity. At full health, the lotus and trained tracks stay visible through a long run, a stop and another run. F10 hides the guard and inspection restores the old badge and compass. | T-ENG-65 |

## Out of scope

- Cultivation methods, evolution, styles, grades and switching.
- Daos themselves: discovery, synthesis, comparisons and the cost of breadth. This part only stores the deepest demonstration on each path.
- Dao skills, refinement techniques, Phantom Arts, Domains, soul erosion, backlash and combat. This part charges and drains the reserves. Which art may be used, what it costs and what it does belong to those systems.
- What a training session, a trial or a healer looks like in the world.
- Materials. The guide asks for them beside the sessions. The owner left them for later on 29 December 2026.
- Cultivation menus and new key bindings. Development builds have console commands.
- Applying the body attributes to Hua Yan's movement. Her [v0.3.0](v0.3.0.md) speeds, strides and clips stay as they are.
- Cultivating NPCs, flight, and return from death.
- A save menu, a Continue choice and automatic saving. The game has none yet.

## Open questions

The guide gives no number for these. The trial values are in the rules above.

1. **Growth of the body and soul.** 1.35 a realm for strength, durability and soul strength, 1.04 for speed.
2. **Blood Essence and Soul Essence at higher realms.** Both stay at 100, the only value in the guide's examples.
3. **Recovery of Blood Essence and Essence.** One hour in a lull, 15 minutes at rest, and 8 hours of circulation or 4 in favorable surroundings. Which places are favorable is left to the content that builds them. Recovery is a share of the full reserve, so the amount that comes back in an hour grows with it. The charter gives a share for Soul Essence only.
4. **Treatment.** 48 hours, and half the Blood Essence for a fractured foundation.
5. **The first realm.** Entering realm 1 takes the same preparation and an ordinary trial, like every other realm.
6. **World time of a session.** Left to the content that stages sessions.
7. **Recovery under a held art.** The guide says that Blood Essence does not regenerate while a form is held. Rule 24 treats Essence and Soul Essence the same way.
8. **Two numbers that differ from the detailed guides.** Favorable ground doubles circulation here, while the [guide to Ambient Qi](../cultivation/alchemy-and-resources.md#ambient-qi-quality-across-yunchuan-cul-02-cul-04) gives × 1.25 for its Favorable tier. Its four tiers will replace the single one. A fractured foundation halves Blood Essence here, while the [guide to injuries](../cultivation/breakthroughs-and-immortality.md#path-specific-severe-injuries) takes 30%. That can be settled with tiered injuries.
9. **Fatigue of an injured body.** The guide measures fatigue against the maximum. Rule 19 measures it against what an uninjured Body would hold, so that an injury never lifts fatigue.
