# The Winds of Murim · P2-2 Product Specification: Cultivation methods and their evolution

**Status:** Draft 1 · in implementation

**Release Tier:** Tier 2: Production

**Version:** None assigned. This is a part of roadmap slot [P2-2](../scope.md#phase-2--regional-expansion-and-ascent), built on the [three cultivation paths](p2-2-cultivation-paths.md). `VERSION` stays as it is.

**Scope:** The methods half of goal CUL-03 and goal CUL-20: grades, styles, evolution, switching and Hua Yan's start. Nothing else of P2-2.

**Authority:** [DEC-180](../decisions.md#cultivation-methods) · [DEC-179](../decisions.md#cultivation-systems-expansion) · [Methods, training and seclusion](../cultivation/methods-and-training.md) · [Standing rules](../decisions.md#standing-rules) · [Technical specification](p2-2-cultivation-methods-technical-spec.md)

**Release goal.** A cultivator trains each path through a method that was learned in the world, can raise the humblest one to the highest grade by at least two routes at every step, and can change to another without losing a stage or a proof.

## Intent and feel

The method decides how the work feels and what it costs. It never decides whether the cultivator can climb. A dockhand's breath routine and an abbey's manual both lead to immortality. The first simply has further to grow.

Hua Yan starts as an ordinary martial artist. She is untrained on all three paths and knows no method.

Every number is a *trial* in `Content/Data/Cultivation.json`. Those that the [guide](../cultivation/methods-and-training.md) gives are used as given. The [open questions](#open-questions) list the ones it leaves out and where this part departs from it.

## Features

| ID | Feature | Player-visible outcome |
|---|---|---|
| **F-20** | Learned methods | A path is trained through one practiced method. Nine methods, three for each path, can be learned. No sect is needed for any of them. |
| **F-21** | Four grades | Common, Sect, Grand and Supreme. A higher grade makes sessions worth more, makes the reserve go further and carries more traits. No grade caps the realm. |
| **F-22** | Three styles | Orthodox, Self-Reliant and Unorthodox, each with its own gains and costs. |
| **F-23** | Evolution | A practiced method rises one grade at a time through an experience in the world and a rehearsal in seclusion. Each step on each path has two routes, and each route leaves a different trait. |
| **F-24** | Lossless switching | Changing methods takes seclusion and then a few sessions to attune. Nothing that was earned is lost. |
| **F-25** | Residue | Unorthodox practice leaves stagnation in its path and strains the Dao Heart. Time and reflection clear both. |
| **F-26** | Public standing | Orthodox practice is respected. Unorthodox practice, when witnessed, draws the Yamen's heat and the sects' hostility. It never kills a settled resident. |
| **F-27** | Saving | Methods, their growth, a change under way and the residue are saved with the paths. |

## Rules

The rules of the [three paths](p2-2-cultivation-paths.md#rules) stay in force. Where a rule below says so, it refines one of them.

### Learning and practicing

1. A new cultivator is untrained on every path, knows no method, has met no catalyst and has a Dao Heart of 100.
2. A learned method stays known. Learning it again changes nothing. A method belongs to one path.
3. Each path practices at most one method. The first is taken up at once, without seclusion or re-attunement. After that the path always has one.
4. Training needs a practiced method. Without one a path takes no sessions.
5. The catalog holds these methods:

| Method | Path | Style | First grade | Lineage trait |
|---|---|---|---|---|
| River-Pole Load Breath | Body | Orthodox | Common | None |
| Bellows-Iron Inner Furnace | Body | Self-Reliant | Common | None |
| Salt-Scour Bone Pressure | Body | Unorthodox | Sect | Brine-Hard Strike (burst) |
| Lantern-Steadying Current | Essence | Orthodox | Common | None |
| Sealed-Hearth Circulation | Essence | Self-Reliant | Sect | Banked Ember (sustained) |
| Undertow Siphon Verse | Essence | Unorthodox | Sect | Jagged Undertow (burst) |
| Bell-Through-Market Listening | Soul | Orthodox | Common | None |
| Stone-Anchor Mind | Soul | Self-Reliant | Sect | Unmoved Stone (sustained) |
| Sunken-Chasm Echo Watch | Soul | Unorthodox | Sect | Chasm-Sharp Edge (burst) |

### Grades

6. An ordinary session is worth 1. The grade multiplies that by 1.00, 1.15, 1.30 or 1.50. A stage needs the worth of 10 ordinary sessions, as before.
7. A session's worth is rounded once, to a thousandth with a half counting up, after everything that bears on it has been multiplied: grade, attunement, style, ground and stagnation. What is left over when a stage inside a realm is trained counts towards the next stage. At the end of a realm nothing is left over, because work for a realm cannot begin before it is entered. *(Refines paths rules 2, 4 and 8.)*
8. Spending and held arts take less from the path's reserve with a higher grade: 0%, 3%, 6% or 10% less than listed. Capacities and recovery do not change. *(Refines paths rules 14 and 23.)*
9. A method has one trait for each grade above Common. A **sustained** trait makes held arts drain another 5% less. A **burst** trait makes one-off costs another 5% lower. The shares add up. Traits work only while the practiced method is fully attuned.
10. No grade opens a gate, replaces a demonstration, skips a trial or caps a realm. Any method of any grade can be practiced at any rank. Two paths at equal ranks with methods of the same grade and style still cost exactly twice as much as one, and three exactly three times.

### Styles

11. The three styles differ in this way:

| | Orthodox | Self-Reliant | Unorthodox |
|---|---|---|---|
| Worth of a session | × 1.00 | × 1.00 | × 1.25 |
| What the ground gives or takes | All of it | A quarter of it | Nothing from good ground, all the harm of thin ground |
| Materials for a stage | 6 measures | 7.5 measures | 6 measures |
| Tribulation at realms 4, 7 and 9 | × 1.00 | × 1.20 | × 1.25 |
| Stagnation for each session | None | None | 3 |
| Dao Heart for each session | None | None | −0.5 |
| Regard when witnessed | Respected | Tolerated | Condemned |

12. The ground is ordinary, favorable or thin. Thin ground is barren, drained or suppressed. On favorable ground a session is worth × 1.10 and on thin ground × 0.80. Circulation fills Essence in 8, 4 and 16 hours. With *r* as the ground's rate, a Self-Reliant method feels 1 + (*r* − 1) ÷ 4. For circulation *r* is 2 on favorable and ½ on thin ground, so such a method fills Essence in 6.4 hours and in about 9.1. *(Refines paths rule 15.)*
13. Materials are quoted, not taken. The quote for a path is the same at every stage. Paths add up and never raise each other's quote.
14. The tribulation's strength is part of the preview of a breakthrough. It is 1 where there is no tribulation.

### Residue

15. Stagnation belongs to a path and runs from 0 to 100. It clears by 10 a day whatever the cultivator does. Through 25 it is clear, through 55 clouded, through 80 stagnant and above that blocked. A session is worth × 0.85 when clouded and × 0.70 when stagnant or blocked. The band before the session counts.
16. The Dao Heart belongs to the person and runs from 100 down to 0. From 70 it is clear, from 35 unsettled and below that strained. Reflection restores 5 a day.
17. Neither residue bars training, a method change or a trial. The preview of a breakthrough names both, so that whoever stages the trial can use them.
18. Leaving an Unorthodox method clears nothing. What it left stays until it is cleared by rule 15 or 16.

### Evolution

19. A practiced method can rise from Common to Sect from realm 2, from Sect to Grand from realm 4 and from Grand to Supreme from realm 7 of its path. Later is always possible.
20. Each step needs one catalyst that the cultivator has met. A catalyst that was met stays met, may be met before its realm, and serves every method of its path. These are the catalysts:

| Step | Path | Sustained route | Burst route |
|---|---|---|---|
| Common to Sect | Body | Shifting loads on a Redleaf waterfall stair → Unhurried Load | Shifting loads on a Saltwind pier in a gale → Gale-Snap Footing |
| Common to Sect | Essence | Circulation across Shuangjin's tidal currents → Tide-Long Breath | Circulation in a Peach Vale thermal spring → Spring-Boil Surge |
| Common to Sect | Soul | One cadence held through Lantern Ward's dusk market → Held Cadence | One cadence found in the mist of Foxglove Wood → Mist-Parting Glance |
| Sect to Grand | Body | Freeze and thaw on Rime Peak → Frost-Slow Marrow | Heavy footing in the Sunken Court chasm → Chasm-Drop Heel |
| Sect to Grand | Essence | Dual currents across the reflections of Mirror Pools → Still-Water Return | Dual currents in the wind shear of Cloudstep Hall → Shear-Edge Turn |
| Sect to Grand | Soul | Living intent told from echoes at Snowmelt Abbey → Snow-Quiet Intent | Living intent told from echoes in the Sunken Court vaults → Vault-Breaking Call |
| Grand to Supreme | Body | Balance across every load point of Widow's Span → Span-Borne Frame | A rockfall met with every joint at Thread Pass → Rockfall Release |
| Grand to Supreme | Essence | Harmony with the confluence at Heaven's Lock → Lock-Steady Flow | Harmony with the upper storms of Rime Peak → Stormhead Release |
| Grand to Supreme | Soul | Unbroken clarity across a whole city → City-Wide Stillness | Unbroken clarity in the calm after a tribulation → After-Thunder Clarity |

21. The rehearsal takes 24, 36 and 48 hours of method seclusion for the three steps. When it is done the method has the next grade and the route's trait. Its style stays. A re-attunement under way goes on where it was.
22. A method keeps its grade and traits when it is left, and has them when it is taken up again.

### Switching

23. Turning to another known method of the path takes 24 hours of method seclusion through realm 3, 48 through realm 6 and 72 from realm 7. The realm at the start counts. Until the hours are done the old method stays and can be practiced.
24. Then the new method is practiced and has to be attuned: 4 sessions, or 1 if it was fully attuned before. In the first of them the grade's worth counts at 70%. It rises evenly to 100% after the last. A Supreme method therefore counts 1.05, 1.1625, 1.275 and 1.3875 before it reaches 1.50. While attuning, the grade's worth never counts as less than 0.85. Style, ground and stagnation apply afterwards.
25. Sessions that attune also train. Where nothing is left to train, at a full threshold or at Peak 9, sessions still attune.
26. A switch or an evolution changes no rank, training, demonstration, reserve, injury, trial count, stagnation or Dao Heart, and touches no other path.

### Changes under way

27. A path has at most one change under way. None can begin during its trial. One that is under way pauses during a trial. An injury bars neither.
28. Method seclusion carries on the change of one path. It can stop at any time and go on later. Only hours spent in it count, and each counts once. When the change is done, the rest of the time is ordinary rest. Blood Essence recovers in it as at rest, and neither other reserve does. Reflection recovers the same. *(Refines paths rule 15.)*
29. A change can be abandoned. That loses the hours spent on it and nothing else.
30. Before anything begins, a preview names the resulting method and grade, the hours, the sessions to attune, what the first session and an attuned one are worth, the materials for a stage, and everything that stands in the way. A refused start changes nothing.

### Public standing

31. A practiced method has a public standing: the regard in rule 11, the heat the Yamen adds and the hostility the orthodox sects add each time it is witnessed. Both are 10 for an Unorthodox method and 0 for the others. Practice without a witness has no such effect.
32. The worst an Unorthodox method can do to a settled resident is to incapacitate them, and they recover. The other styles do no harm. The rules hold no lethal value.

### Saving

33. A saved state also holds each path's practiced method, attunement, change under way and stagnation, every method's knowledge, attunement and absorbed catalysts, the catalysts met and the Dao Heart. Restoring it gives back exactly the same state. *(Rules 33 to 35 refine paths rules 20 to 22.)*
34. These states are refused whole as well: an unknown method or catalyst; training or a rank without a method; a method on the wrong path or never learned; a method that absorbed a catalyst of another path or step, out of order, never met or on an untrained path; an attunement longer than it began, without a second known method, or on a path where no method was ever attuned; a change without hours, hours without a change, two changes on one path, a switch to the practiced or an unknown method, an evolution from another grade; a stagnation or Dao Heart off its scale; and stagnation on a path, or a Dao Heart below 100, where no Unorthodox method was ever learned. States of the first schema are refused too.
35. Attunement and hours above what the present numbers allow are lowered to them. A method keeps its grade when the realms of rule 19 are retuned.

## Edge cases

| ID | Situation | Expected behaviour | Check |
|---|---|---|---|
| **EC-20** | Time in method seclusion goes past the end of the change | The change is done at that moment. The rest counts as rest under the new method. | T-CORE-46 |
| **EC-21** | A trial begins while a change is under way | The change waits and goes on after the trial | T-CORE-46 |
| **EC-22** | A cultivator switches at Peak 9 or with a trained threshold | Sessions attune the method and train nothing | T-CORE-46 |
| **EC-23** | A Common method is practiced at realm 9 | It can still rise through all three steps | T-CORE-45 |
| **EC-24** | A method is changed while an art is held | The art goes on. It drains by the new method from that moment. | T-CORE-46 |
| **EC-25** | A save is made in the middle of a change or of an attunement | It goes on exactly there | T-CORE-48, T-ENG-62 |
| **EC-26** | Stagnation would pass 100 or the Dao Heart 0 | It stops there and training goes on | T-CORE-47 |

## Art requirements

No art is needed. This part adds no model, effect, screen, icon or sound.

## Acceptance criteria

| ID | Criterion | Verification |
|---|---|---|
| **AC-020** | A new session starts untrained on all three paths with no known method, and training takes nothing before a method is practiced (C01, C26). | T-CORE-43, T-ENG-63 |
| **AC-021** | On each path a Common method that anyone can learn carries the cultivator alone through all 36 stages. It works unevolved, and it works evolved on the way. The other paths stay untrained, and no tenth realm opens (C01). | T-CORE-45 |
| **AC-022** | The four grades train at 1.00, 1.15, 1.30 and 1.50 and save 0%, 3%, 6% and 10% of prices and drains. No grade opens a gate (C26). | T-CORE-44 |
| **AC-023** | Every step on every path can be done by either of its two routes. The two leave different traits, and every one of the eight ways to Supreme reaches Peak 9 (C26). | T-CORE-45 |
| **AC-024** | A switch in the middle of a realm keeps every stage, session, demonstration and catalyst and takes the seclusion of its realm. The grade of the new method then counts at 70% rising to 100% over four sessions, or over one when it was attuned before, and never below 0.85 (C26). Training and attuning add no demonstration, however often they are repeated, and a demonstration on one path opens nothing on another (the part of C03 that methods touch). | T-CORE-46 |
| **AC-025** | With methods of the same grade and style, one path costs 10 sessions and 6 measures a stage, two 20 and 12, three 30 and 18. A Self-Reliant method quotes 7.5. A paused path changes nothing (C11). | T-CORE-44 |
| **AC-026** | The three styles differ on favorable, ordinary and thin ground, in materials, in the strength of tribulations and in residue as in rule 11 (C26). | T-CORE-44, T-CORE-47 |
| **AC-027** | Unorthodox practice builds stagnation and strains the Dao Heart, both slow or darken what the rules say, both clear with time or reflection, and a switch clears neither (C26). | T-CORE-47 |
| **AC-028** | A witnessed Unorthodox method reports heat and hostility. An unwitnessed one and the other styles report none. No style can report lethal harm to a resident (C26). | T-CORE-47, T-ENG-63 |
| **AC-029** | A state saved at any point of a change or attunement continues exactly like one that was never saved, and every impossible state is refused without a change (C06). | T-CORE-48, T-ENG-62 |

## Out of scope

- **Deferred by [DEC-179](../decisions.md#cultivation-systems-expansion):** constitutions, bloodlines, master-memory inheritances, and meridian or acupoint charts. Nothing here prepares for them.
- The world side: where a manual is bought, who teaches, what a catalyst looks like in play and how a rehearsal is shown. This part only records that a method was learned and a catalyst was met.
- Purposeful drills, and with them the rest of case C03: which drill, craft or fight satisfies a session. The seclusion planner and the four tiers of Ambient Qi. Here the ground has three kinds, and the later tiers replace them.
- Taking materials from anyone. Path materials, pills, baths and what they do to stagnation come with alchemy.
- Foundation quality, tempering at Peak, Heart Demons and the tribulation itself. The preview gives them the style's strength, the stagnation and the Dao Heart.
- The Yamen, wanted levels and sect relations. They come with v0.7.0 and can listen to the report of rule 31.
- Changing a method's style during an evolution, which the guide allows as an option.
- What traits do in combat beyond prices and drains.
- Any screen or key. Development builds have console commands.

## Open questions

The guide gives no number or answer for these. The trial choices are in the rules above.

1. **Residue.** 3 stagnation and 0.5 Dao Heart for each Unorthodox session, and 5 a day back in reflection. One stage at a time stays clear. Two in a row cloud the path. Steady Unorthodox training to the gate of realm 4 leaves the Dao Heart unsettled. Without any rest a whole climb with an unevolved Unorthodox method of Essence or Soul takes 354 sessions against 360 with a Common Orthodox one. With enough rest it takes 252.
2. **Whose stagnation.** The guide does not say whether it belongs to a path or the person. Rule 15 keeps it to the path, because nothing done on one path may slow another. The Dao Heart is shared, as the guide says.
3. **Clouded circulation.** The guide slows circulation too. Only training is slowed here. Circulation can follow with alchemy.
4. **Thin ground.** × 0.80 for a session and 16 hours of circulation. The guide also lets Unorthodox methods draw surges from harsh or desolate ground at a higher risk. That waits for the four tiers of Ambient Qi. Until then thin ground only harms them.
5. **Reserve quality.** The guide gives +3%, +6% and +10% "stability or efficiency". Rule 8 reads it as a saving on prices and drains, so that the approved capacity curve stays exact.
6. **Traits.** The guide asks for distinct traits and names short bursts and steady output as examples. Rule 9 gives each a saving of 5%.
7. **Rehearsals.** 24, 36 and 48 hours within the guide's one to two days. The guide also asks for materials of the path. They come with alchemy, like those of a stage.
8. **Heat and hostility.** 10 each time, on a scale that v0.7.0 will set.
9. **Catalysts.** The guide's examples are used wherever it names two places. For the Supreme step it names no place for Body, so Widow's Span and Thread Pass are new. For Essence it names the Radiant Celestial Courts, which open last of all. Heaven's Lock takes their place.
10. **When the places open.** Most catalysts lie in regions that open with P2-1 to P2-4, and both Soul routes to Grand lie at sect seats, which travelers can visit without joining. If methods become playable before those regions, the content has to stage the same experiences nearer by. The rules record the experience and not the place.
11. **Meeting a catalyst early.** Some of the guide's examples say "after Realm 4" or "after Realm 7". Rule 20 keeps an experience whenever it was met, and only the evolution waits for the realm.
12. **The floor while attuning.** The guide calls 0.85 an effective floor. Rule 24 applies it to the grade before style, ground and stagnation, so Common and Sect methods start at 0.85 and thin ground can still lower the session further.
