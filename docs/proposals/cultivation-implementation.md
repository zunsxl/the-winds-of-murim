# Cultivation implementation goals

**Working breakdown · 29 December 2026** · [Cultivation baseline](../cultivation-baseline.md), approved in [DEC-178](../decisions.md#cultivation-baseline) · [Roadmap](../scope.md) · [Standing rules](../decisions.md#standing-rules)

Thirty goals that together build the cultivation baseline. Each can go to one agent. The **Goal** line is the assignment. The description beneath it says what the player should experience, which rules hold and how to tell the work is finished.

## Using a goal

- **Give the agent the goal, its description and the baseline.** Where this file and the baseline disagree, the baseline wins.
- **Write the paired specs first.** [PROC-001](../decisions.md#standing-rules) asks for a product spec and a technical spec before implementation. These descriptions feed the product spec. Engine design belongs in the technical one.
- **Keep the simulation separate.** Progression, reserves and time belong in `MurimCore`. World interaction, effects and interface belong in `MurimGame` (PROC-005/006).
- **Ship tests with each goal.** Case numbers such as C12 refer to the [baseline's verification table](../cultivation-baseline.md#verification).
- **Treat every number as a trial value.** Keep it in data so it can be tuned without a code change.

### Already under way

[PR #129](https://github.com/zunsxl/the-winds-of-murim/pull/129) (draft, 29 December 2026) implements the rules of the three paths under its own decision, DEC-177. Read it before assigning any goal below, and extend it instead of starting again.

| Goal | In the PR | Still to do |
|---|---|---|
| CUL-01 | All of it | Nothing |
| CUL-02 | All of it, with trial values for the numbers the baseline leaves out | Nothing |
| CUL-03 | Ten sessions per stage, with double and triple cost | Methods, manuals, session content and materials, which the owner left for later |
| CUL-05 | Exact save and restore of all three paths, including a trial under way | Records from later goals, a save menu and automatic saving |
| CUL-12 | Strength, speed and durability per stage | Applying them to Hua Yan and in combat |
| CUL-13 | Fatigue levels | Every refinement technique |
| CUL-17 | Gates at 4, 7 and 9, the preview and trial results | Bottleneck leads, and foundations beyond injury |
| CUL-19 | Injury, 48 hours of treatment and retry | How each injury plays, and recovery in the world |

It has no screen, so none of this is visible to a player yet.

### Build order

The IDs follow subject, not sequence. Build in this order. Goals in the same row can run in parallel unless one lists another under **Needs**.

| Wave | Goals | Why here |
|---|---|---|
| 1 | CUL-01, then 02, 03, 04, 05 | Everything reads path, stage, reserve and time. |
| 2 | CUL-06, then 07, 08, 09, 10 and 16 | Arts need Dao depth and technique practice before they can check either. |
| 3 | CUL-11, 12 → 13, 14 → 15 | Each path becomes playable by itself. |
| 4 | CUL-19 → 17 → 18, and 20, 21 | A breakthrough needs somewhere to put its failure, so injuries come first. |
| 5 | CUL-22, 23, 24 → 25, 26, 27 | These combine finished paths with the world. |
| 6 | CUL-28, 29, 30 | Unify the temporary readouts, finish the effects and verify the whole. |

### Outside dependencies

Cultivation is [P2-2](../scope.md#phase-2--regional-expansion-and-ascent), which follows Phase 1. Several goals need systems that are not built yet.

| Needed system | Roadmap slot | Goals that wait for it |
|---|---|---|
| Residents and routines | v0.4.0 | CUL-24, 25 |
| *Qinggong* | v0.5.0 | CUL-26 |
| Grounded combat | v0.6.0 | Combat use in CUL-11, 13, 14, 15, 22, 23 |
| Save menu and automatic saving | No slot yet | The player-facing half of CUL-05 |

CUL-06 needs none of these. Once the draft PR lands, it is the next goal to assign.

## Phase 1 · Foundations

### CUL-01 · Three cultivation paths

**Goal.** Implement the three independent cultivation paths, each with nine realms and four stages per realm.

A character can train Body, Essence and Soul separately. Each path has its own rank, so Hua Yan might be a sixth-realm Body cultivator, a second-realm Essence cultivator and a complete beginner in Soul. Nothing averages those into one level. When the player asks “how strong am I?”, the answer depends on which path they are using.

Each path climbs nine realms. Every realm runs Early → Mid → Late → Peak, for 36 stages per path and 108 across all three. Early opens a new ability, Mid makes it efficient, Late sustains it under interference and Peak proves control. A character who has never trained a path is Untrained, which sits outside the ladder.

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
- Advancing one path never advances, slows or unlocks another.
- One complete path is enough for immortality. Peak 9 is the end of the ladder.
- Leaving a path dormant costs nothing. It resumes at the same stage.
- Realm names never imply Dao depth. Soul 5 (Soul Domain) does not grant Domain comprehension.
- The player and every NPC use the same ladder.

**Done when** each path runs alone from Untrained through all 36 stages while the other two stay untouched, and no tenth realm can be reached (progression part of C01).

**Needs** nothing. **Leaves** the conditions for advancing to CUL-17.

### CUL-02 · Three reserves

**Goal.** Implement Essence, Blood Essence and Soul Essence reserves with independent capacities, consumption and recovery.

Each path runs on its own fuel, and the three recover at different speeds. A Body cultivator catches their breath between exchanges. An Essence cultivator refills by circulating energy in suitable surroundings. A Soul cultivator who empties their reserve needs days of safe seclusion. That difference shapes how each specialist approaches a day with more than one fight in it.

| Reserve | Pays for | Comes back |
|---|---|---|
| Blood Essence | Refinement techniques | In lulls after a form is released, and faster at rest |
| Essence | Dao skills | Through circulation, aided by surroundings |
| Soul Essence | Soul strikes, Phantom Arts, wards | Only in safe seclusion, at 25% of maximum per in-world day |

Maximum Essence doubles every major realm, spread evenly by ratio over the four stages: *starting capacity × 2^(s/4)*, where *s* runs from 0 at Early 1 to 35 at Peak 9. From 100 at Early 1 it reaches 200 at Early 2, 6,400 at Early 7 and about 43,054 at Peak 9.

**Rules**
- No reserve can pay for another. None of them is health.
- An unaffordable action spends nothing. An affordable one is charged exactly once.
- A sustained art drains over time and ends safely at zero.
- Spending a reserve never lowers a rank or a Dao depth.
- Combat, short breaks and a night's sleep restore no Soul Essence. Interrupted seclusion keeps the share already earned.
- Keep full precision internally and round only for display.

**Done when** all 36 Essence capacities match the curve, Soul Essence restores 6.25% in six hours and 100% in four days, and Soul Essence always finishes last (C12, C21 and the spending checks in C19).

**Needs** CUL-01. **Trial values** for the numbers the baseline leaves out are in [PR #129](https://github.com/zunsxl/the-winds-of-murim/pull/129).

### CUL-03 · Methods and training costs

**Goal.** Implement cultivation methods, manuals, training sessions and resource requirements, including dual and triple cultivation costs.

The player finds a way in: a teacher, a public practice court or a manual. That method describes how to cultivate one path. From there, progress comes from purposeful sessions. Each shows its next condition, such as “keep circulation stable while moving”, and a drill, a craft or a real encounter can all satisfy it. Carrying shifting cargo over a gangplank trains the Body. Keeping a lamp steady in a crosswind trains Essence. Following one bell through market noise trains the Soul.

Training more than one path is allowed and honestly priced. If a stage takes ten sessions and six measures of materials, advancing one path costs 10 and 6, two paths cost 20 and 12, and three cost 30 and 18. The player sees the per-path cost and the combined total before committing anything. Ordinary income supports roughly one active path, so a second or third means longer journeys, patronage or patience.

**Rules**
- Adding a path never raises the cost of an individual stage on another.
- There is no upkeep tax, rank loss or extra failure chance for knowing several paths.
- Materials differ by path, and scarce ones force a real choice.
- An unaffiliated traveler can begin and finish any path. No sect membership is required.
- A method is separate from a technique. Learning one leaves the other unchanged.
- Repeating a solved drill can restore consistency but teaches nothing new.

**Done when** a player and an NPC given the same ten sessions and six measures can each finish one stage, and equal advances on two and three paths cost exactly double and triple (C11).

**Needs** CUL-01. **Leaves** gathering and brewing to CUL-21, and evolving methods to CUL-20.

### CUL-04 · Meditation and seclusion

**Goal.** Implement meditation, seclusion, time advancement and interrupted training.

The player closes the door and lets the world move on. Before entering seclusion they choose what to work on and how long to stay. A preview shows the elapsed world time, supplies used, likely progress, unresolved risks and any commitments that will expire. They confirm, time advances, and they come out to a city that has carried on without them. No real-time waiting is involved.

Seclusion should feel like a decision. Four days recovering Soul Essence are also four days in which a harvest is taken, a job lapses or another student advances. Mortals are not forced to age, so the pressure comes from opportunity and never from a countdown to death.

**Rules**
- The player can stop at any safe interval.
- An interruption applies only the work completed, the time elapsed and the supplies used. It never rolls back progress or charges for the rest.
- The world keeps to its ordinary clock, seasons and routines throughout.
- Meditation is also where the player reflects on memories. Seclusion provides the place and time, and CUL-08 provides the reflection.
- Reaching Peak never forces a breakthrough. The player can stay there as long as they like.

**Done when** the player can preview, enter, interrupt and resume a session, and every hour and measure is counted once (seclusion part of C06, and C21).

**Needs** CUL-01, 02, 03. **Leaves** NPC schedules during the skipped time to CUL-25.

### CUL-05 · Persistence

**Goal.** Implement cultivation progression persistence, saving and loading.

Cultivation is the player's longest investment, so nothing earned may vanish or be counted twice. Loading a save returns the same cultivator: the same stage on each path, the same half-empty reserves, the same untreated injury and the same half-finished theory about Water.

The most delicate moment is a trial. A player might quit in the middle of a tribulation, and the game must resume or resolve that attempt without charging the materials again, granting the realm twice or letting a reload erase a failure.

**Rules**
- Save each path separately: stage, preparation, injuries and reserve.
- Preserve memories, interpretations, Dao evidence by path and depth, completed comparisons, technique practice, witnesses, active trials and elapsed time.
- Costs and rewards are applied once, however often the game is saved, closed or reloaded.
- Preserve exact values, so a reserve does not drift through rounding.
- Give the saved form a version so later goals can add fields without breaking old saves.

**Done when** a save and reload at any point, including mid-seclusion and mid-trial, reproduces the same state, and repeated reloads cannot duplicate a cost or a reward (C06, and the save step in C21).

**Needs** CUL-01, 02. Every later goal extends it. **Open:** the game has no save menu or automatic saving yet.

## Phase 2 · Dao system

### CUL-06 · Dao framework

**Goal.** Implement the Dao framework, individual Dao definitions and five comprehension levels.

A Dao is a principle the cultivator recognizes across changing circumstances. Water and Fire reveal natural forces. Sword and Palm explore martial action. Stillness, or Life and Death, explore abstract relationships. Forging, Medicine and Calligraphy become Daos once a practitioner proves a truth from the craft outside that craft.

Understanding deepens through five levels, each tied to something the player can demonstrably do:

| Depth | Evidence | With Water |
|---|---|---|
| Glimpse | Recognize a pattern | Notice reeds bending and springing back |
| Understanding | Predict and reproduce it | Slacken a line before the wake arrives |
| Embodiment | Apply it instinctively as things change | Redirect a surprise thrust on bad footing |
| Domain | Coordinate it across several targets | Guide linked floats around a piling |
| Unity | Reconcile opposed expressions | Yield to a wave, then use its pressure to drive the boat |

Insight belongs to the person, so it is shared by all three paths. Using it through a particular path still has to be demonstrated on that path.

**Rules**
- Comprehension has no realm ceiling. A mortal boatman can reach Domain.
- A breakthrough never grants a Dao level.
- Several Glimpses never add up to Understanding.
- There is no cap on how many Daos one person may pursue.
- Record personal depth separately from the depth demonstrated through each path.
- Two students may read the same Dao differently and both be right.

**Done when** a novice with deep insight and a stronger cultivator with little keep their separate strengths, and a craft principle becomes a Dao only after proof outside the craft (C03 and the depth half of C05).

**Needs** CUL-01.

### CUL-07 · Dao discovery

**Goal.** Implement Dao discovery through exploration, combat, crafting and relationships.

Insight starts in ordinary life. Reeds survive a flood that snaps a fence. A rigid guard collapses under a blow that a loose one would have shed. Iron cools too fast and cracks. A friend describes finally letting go of a quarrel. The game quietly marks these as remembered moments, with where they happened and what caused them.

The player should feel observant, never like a collector sweeping a map for icons. A moment arises from something they actually did or saw, and its value appears later in reflection.

**Rules**
- A memory keeps its context and cause.
- Repeating an identical event adds no new evidence.
- All four sources matter: exploration, combat, crafting and relationships.
- Every required idea has at least two reachable ways to be learned.
- If a place is lost or closed, equivalent conditions elsewhere must work.
- No single location, relic, faction or one-time encounter holds the only key.
- Begin with authored moments. Do not generate them procedurally in this goal.

**Done when** one Dao can be started from at least two different kinds of source, repeats add nothing, and a player barred from one location can still make progress.

**Needs** CUL-06. **Leaves** interpreting the memories to CUL-08.

### CUL-08 · Enlightenment

**Goal.** Implement meditation-based enlightenment, memory connections, interpretation and practical demonstrations.

This is the heart of the Dao system. In meditation the player lays memories side by side and chooses what they have in common. Reeds and a broken guard might suggest yielding, or timing, or flexible support. The player picks a reading, receives a hint such as “Find a force you can guide without stopping it”, then goes out to test it.

If the test fails, the game says what happened in concrete terms: “You gave ground, but the point stayed on line.” The player revises and tries again. If it succeeds, the insight is theirs, with the memories that led to it. Enlightenment should feel worked out, never handed over by a timer or a lucky roll.

**The loop:** Notice → Reflect → Test → Revise → Apply.

**Rules**
- Offer more than one valid reading of the same memories.
- Provide at least two ways to prove a required idea.
- Tests accept equivalent situations wherever they occur.
- A wrong theory costs nothing beyond time. It causes no injury and deletes no memory.
- Other interpretations stay available after one is chosen.
- The current hint stays visible outside meditation.
- Solving the same test again gives no duplicate discovery.

**Done when** the same two memories support two valid interpretations, one failed test leads to a success elsewhere, and no memory is lost along the way (C04).

**Needs** CUL-04, 06, 07.

### CUL-09 · The cost of breadth

**Goal.** Implement increasing Dao comprehension difficulty for Essence cultivators and cross-path insight requirements.

An Essence cultivator can learn many Daos, but each one makes the next step in any of them harder. Someone who knows only Fire simply deepens Fire. Someone who also knows Water and Sword must work out what makes Fire distinct: how enclosing a flame differs from enclosing water, then how a flame loses its cutting edge where a blade would not.

Each step after Glimpse asks for **one fresh comparison per other known Dao**. With Fire, Water and Sword known, taking Fire through the four steps from Glimpse to Unity needs eight comparisons. A Fire purist needs none. Breadth buys versatility and focus buys speed, so both stay sound choices.

**Rules**
- This applies only to using a Dao through Essence. Body and Soul progress is unaffected, and so is the base cost of a stage.
- Count distinct Daos at Glimpse or deeper. Several readings of Water count once.
- Starting Essence training late gives no discount. The same three Daos owe the same eight comparisons.
- Pausing Essence training does not clear what is owed.
- Discovering a new Dao counts toward unfinished steps, including one in progress. It never undoes a finished one.
- Show missing comparisons before each advance.
- Using a Dao through any path needs a demonstration on that path. Insight carries over, proof does not.

**Done when** Fire alone needs zero comparisons, Fire with two others needs two per step, the total is eight whether Essence training starts early or late, and Body proofs stay valid (C22, and the separate demonstrations in C03).

**Needs** CUL-06, 08.

### CUL-10 · Dao synthesis

**Goal.** Implement Dao synthesis, combined principles and the discovery of new Daos.

A swordswoman who understands Water notices her cut can keep moving as resistance turns it. That first result is a shared insight belonging to both Sword and Water. It becomes something new only if she keeps testing and finds a principle that neither parent explains. If she can preserve one continuous action across changing hands, tools and people, she may have found Continuity.

Founding a Dao should be rare and personal, the kind of discovery a player tells other people about.

**Rules**
- A combination is recorded under both parents first and adds no new Dao.
- A new Dao needs fresh evidence that the parents cannot explain.
- It begins at the depth actually demonstrated.
- Both parents keep their depth, history and proofs.
- Renaming a combination creates nothing.
- Once recognized, a new Dao counts toward the breadth cost in CUL-09. Tell the player beforehand.
- Start with a small authored set of possible syntheses.

**Done when** a combined cut leaves both parent Daos intact, further proof is required before a third emerges, and the third then raises the comparison count (C05, C22).

**Needs** CUL-06, 08, 09.

## Phase 3 · Path-specific abilities

### CUL-11 · Essence and Dao skills

**Goal.** Implement Essence cultivation, exponential reserve growth and tiered Dao skills, using Fireball I–V as the reference.

The Essence cultivator commands natural law at range. They are the most versatile of the three and the slowest to mature, because great power alone cannot buy a deep skill. Three separate things decide whether a Fireball leaves the hand: understanding Fire deeply enough, practicing that tier and holding enough essence.

| Tier | Fire mastery | What it does | Cost | First affordable at |
|---|---|---|---:|---|
| I | Glimpse | Flies straight | 25 | Early 1 |
| II | Understanding | Bursts at a set distance | 100 | Early 1 |
| III | Embodiment | Steers in flight | 400 | Early 3 |
| IV | Domain | Splits around obstacles | 1,600 | Early 5 |
| V | Unity | Draws scattered flame into one burst | 6,400 | Early 7 |

A prodigy with Fire Unity in realm 6 knows exactly how Fireball V works and cannot yet afford it. A realm 9 immortal with Domain-level Fire stops at IV.

**Rules**
- Each failure names its real cause: depth, practice, maximum capacity or current reserve.
- A failed check spends nothing and never quietly casts a lower tier.
- Learned lower tiers stay selectable.
- Mastery of one Dao never unlocks another's skills.
- High tiers keep visible preparation and can be interrupted, even at Unity.
- Costs stay fixed, so familiar skills become cheap as the reserve grows.
- Add the Water line (Draw Dew, Cutting Jet, Returning Current, Divided River, Tide Reversal) to prove that one Dao can hold different skills.

**Done when** V is refused at 6,399 essence and spends 6,400 exactly once, IV stays selectable when V is unaffordable, and NPCs follow the same checks (C12, C15, C18).

**Needs** CUL-02, 06, 09, 16.

### CUL-12 · Body cultivation

**Goal.** Implement Body cultivation and permanent physical attribute progression.

The Body cultivator becomes stronger, all the time, with nothing switched on. Every stage raises strength, movement speed and durability. They hit harder unarmed, carry heavier loads, cross an opening sooner and shrug off what used to stagger them. A player returning to a cart they could not budge should simply lift it.

New realms change what the body can do in the world. Body 1 keeps its footing on a pitching deck. Body 3 braces a failing beam while others escape. Body 7 anchors a collapsing span long enough for an evacuation.

**Rules**
- Gains apply to the base body and are independent of equipment, active forms and mystic essence.
- Improvement shows at every stage, not only at a new realm.
- Higher speed must stay controllable. Attack cues remain readable for both sides.
- Losing Blood Essence reduces the effective stats temporarily and never the trained values.
- The gains help whatever the character does, including casting another path's arts.

**Done when** the same unarmed strike, sprint and incoming blow, measured before and after one stage with identical equipment, show higher force, faster movement and less damage taken (C13).

**Needs** CUL-01. **Open:** [PR #129](https://github.com/zunsxl/the-winds-of-murim/pull/129) has a trial curve and leaves Hua Yan's movement speed alone for now. Check it against the [movement baseline](../movement-baseline.md) before connecting the two.

### CUL-13 · Refinement techniques and fatigue

**Goal.** Implement Body refinement techniques, transformations, Blood Essence consumption and exhaustion penalties.

The Body path's signature is transformation. With the Bell Bronze Mantle, bronze ridges rise along the forearms and then across the torso. For a few seconds the cultivator strikes twice as hard and takes half the physical damage. The question is always when to use it, because running dry leaves them weaker than when they started.

As a trial, the full mantle needs Body 4 Early. With 100 Blood Essence and a drain of 5 per second it lasts 20 seconds. Released after 6, it leaves 70, which is another 14 seconds.

| Blood Essence left | Physical stats | What others see |
|---|---:|---|
| Above 50% | 100% | Fresh |
| Above 25% through 50% | 100% | Visible fatigue |
| Above 10% through 25% | 90% | Labored breathing |
| Above 0% through 10% | 75% | Severe fatigue |
| Empty | 60% | Every sustained form is forced off |

**Rules**
- A technique needs the refinement rank, the learned form and enough Blood Essence.
- Show rank, reserve and estimated duration before activation. Allow release at any time.
- Apply one fatigue level at a time, then the technique bonus. Neither ever stacks.
- Nothing regenerates while a form is held.
- The mantle uses no equipment slot and cannot be disarmed.
- Every form has a weakness to exploit. The full mantle turns slowly and can be feinted.
- Exhaustion alone causes no injury. An Untrained character has no such reserve and no penalty.
- Include Bowstring Sinews and Hollow Reed Frame as contrasting forms.

**Done when** the mantle's timing and fatigue thresholds hold in both directions, and a full mystic reserve stays untouched throughout (C16, C19, C23).

**Needs** CUL-02, 12, 16.

### CUL-14 · Soul cultivation and soul attacks

**Goal.** Implement Soul cultivation, spiritual attacks, soul erosion, resistance and backlash.

The Soul cultivator ignores armor and attacks the self. A strong swordsman with a weak soul has little protection against them, which makes them frightening. They are also physically fragile, and every strike spends a reserve that takes days to refill. A Soul cultivator picks their moments.

An attack begins with a visible gathering of spiritual pressure, so the target can break contact or interrupt. On contact, the attacker's pressure meets the target's innate soul strength and any active protection. If it lands, it erodes spiritual stability. Later strikes can break concentration, and later deceptions become harder to resist.

**Rules**
- Armor, durability and a large mystic reserve give no inherent protection.
- Innate soul strength still resists when Soul Essence is empty.
- A resisted attack still costs the attacker.
- **Backlash:** when a committed heavy strike is repelled by superior *innate* strength, the caster loses concentration and suffers one recoverable instance of erosion. A block by an artifact, a feint or an ordinary illusion never causes it.
- Warn of backlash risk when the difference in strength is perceptible.
- Cap erosion so the victim can always retreat, read physical clues and seek help.
- Erosion never removes memories, Dao depth or rank. Rest or a healer restores it, even for someone with no Soul training.

**Done when** armor, a ward and broken contact each produce a different result, attack costs always apply, and only the innately stronger soul causes backlash (C14, C20, C24).

**Needs** CUL-02, 16. **Open:** the baseline sets no numbers for erosion or its cap. [PR #129](https://github.com/zunsxl/the-winds-of-murim/pull/129) has a trial curve for soul strength.

### CUL-15 · Phantom Arts

**Goal.** Implement Phantom Arts, sensory deception, physical counterplay and protective artifacts.

A pursuer sees Hua Yan run down both gangplanks. Only one plank bends under her weight. That moment is what Phantom Arts are for: fooling an opponent's senses, timing or judgment of danger, while always leaving a clue in the physical world.

| Art | The lie | The clue |
|---|---|---|
| Borrowed Footsteps | A second runner takes a side lane | Only the real one disturbs puddles and dust |
| Stolen Beat | The backswing seems to hang an extra beat | The planted foot presses the cloth on time |
| Empty Threat | A spear seems to thrust from the flank | Its shaft passes through a reed screen without bending it |

When the *player* is the target, the art must deceive them fairly. The trick may alter what they perceive. It never touches their inputs, the real hit timing or the game clock.

**Rules**
- A phantom cannot bear weight, deal damage or trigger a trap. An unaffected witness sees the truth.
- At least one visible clue always remains, with time to act on it, even against Unity.
- Clues must work with sound off and effects reduced.
- Spotting one trick does not end the art or protect the soul.
- Breaking concentration or emptying the caster's reserve ends the illusion for everyone at once.
- An illusion alone causes no erosion.
- Growth goes from one cue for one observer to several senses and several observers, at rising cost.
- A Clear Bell Pendant rings and spends a charge to repel an attack within its strength. It shows remaining charges and signals when it fails.

**Done when** the ferry chase works with player and NPC in either role, an untrained defender can act on the clue while still bewitched, and the pendant protects only while charged (C17, and the pendant and illusion checks in C20).

**Needs** CUL-14, 16.

### CUL-16 · Technique learning and mastery

**Goal.** Implement technique acquisition, practice, mastery and hybrid techniques.

Understanding a principle and performing a move are different achievements. A sword master who grasps Water completely still has to learn how to redirect force with an empty hand. This goal supplies the shared learning system behind Dao skills, refinement forms and Phantom Arts.

A technique comes from a teacher, a manual or the cultivator's own work. The player then practices it through three recognizable phases: deliberate execution, reliable execution under pressure, and adaptation to unfamiliar conditions. The difference should show in the performance, as fewer mistakes and a steadier result, and not only as a larger number.

Hybrid techniques reward dual cultivators. A strike that carries a physical blow and a Water current draws on two disciplines, and it says so.

**Rules**
- Check requirements separately: path rank or Dao depth, learned technique, available reserve.
- Practice improves accuracy and reliability. It never deepens a Dao.
- A player may study a pattern long before they can afford to perform it.
- A hybrid states what each path contributes and shows every cost. It never charges the same action twice in secret.
- A hybrid never lets a path borrow another's rank or reserve.
- Give a clear next step for each missing requirement.

**Done when** two cultivators with equal reserves but different comprehension can learn different skills, equal comprehension with different reserves separates learning from affording, and a hybrid charges each stated cost once (C15).

**Needs** CUL-02, 06. Build this before CUL-11, 13, 14 and 15.

## Phase 4 · Advancement

### CUL-17 · Stage advancement and breakthroughs

**Goal.** Implement stage advancement, realm breakthroughs, bottlenecks and Dao requirements at realms 4, 7 and 9.

Stages within a realm come from completed training. Crossing into a new realm is an event. At Peak the player reviews their foundation, sees exactly what is ready and what is missing, and decides when to try. A bottleneck should read as a specific unanswered question with a lead to follow, never as a full bar that refuses to move.

Three crossings also ask what the cultivator understands:

| Entering | Minimum depth, shown on this path | Heavenly tribulation |
|---|---|---|
| Realm 4 | Understanding | Yes |
| Realm 7 | Embodiment | Yes |
| Realm 9 | Domain | Yes |
| All others | None | No, only the path's own trial |

**Rules**
- Check the destination realm. Every crossing needs a stable foundation, completed training and the path's trial.
- Any one relevant Dao at the required depth will do, and different gates may use different Daos.
- The proof must be on the advancing path. A smith who entered Body 4 through Forging still needs an Essence demonstration for Essence 4.
- Earlier evidence stays valid when it meets the requirement.
- Every gate has alternatives. None assumes that another path is trained.
- Missing prerequisites block the attempt and cost nothing. Each gap comes with a practical lead.
- Success advances only that path, to Early, and consumes the committed materials once.
- Nothing triggers a trial automatically.

**Done when** each path refuses entry to 4, 7 and 9 one depth short and permits it at or above the threshold, and the other crossings have no hidden Dao gate (C01, C02, C03).

**Needs** CUL-03, 06, 09, 19. **Leaves** the trials themselves to CUL-18.

### CUL-18 · Trials and heavenly tribulations

**Goal.** Implement path-specific heavenly tribulations and breakthrough trials.

A trial shows that the cultivator can live at the next realm. Every crossing has one. Body manages a changing load, Essence completes a circuit under interference and Soul holds a true memory among false echoes. At realms 4, 7 and 9 heaven answers as well.

Each tribulation tests what its gate is about. At realm 4 the player **predicts**, reading the storm front before it breaks. At realm 7 they **adapt**, redirecting a strike that changes as it falls. At realm 9 they **coordinate**, protecting several anchors through successive waves. The three paths meet the same storm with different bodies of skill.

These are the largest moments in a cultivator's life, and other people can see them. Where the player chooses to stand matters.

**Rules**
- Before commitment, preview the site, hazards, exposed bystanders, supplies at risk, recovery route and warning signs. Retreat is free until then.
- Preparation helps, but execution decides. A prepared cultivator can still fail.
- Each path can answer with its own reserve and arts. None needs another path.
- Tribulations are played, not watched, and never settled by a single hidden roll.
- Record the time and the witnesses.
- One path means three tribulations. All three paths mean nine.
- Danger stays readable with effects reduced.

**Done when** all three paths can pass and fail each of the three tribulations by play, with a preview beforehand and one recorded result (C02, C06).

**Needs** CUL-17, 19 and the path being tested (CUL-11, 12–13 or 14–15).

### CUL-19 · Injury and recovery

**Goal.** Implement cultivation injuries, damaged foundations, failed breakthroughs and recovery.

Failing a breakthrough should hurt and should never end the story. The cultivator keeps their Peak, their Dao evidence and their techniques. They lose the time, the supplies used and, if they overstrained, some of their health in that path.

| Path | Example injury | What the player notices |
|---|---|---|
| Body | Fractured foundation | Less Blood Essence to draw on |
| Essence | Blocked channel | Circulation that cuts out |
| Soul | Persistent false echo | Senses that cannot be fully trusted |

Recovery is a small journey of its own: an infirmary, an apothecary or a trip to find what repairs the damage. A penniless cultivator can always recover through supervised rehabilitation, paying in time.

**Rules**
- An injury blocks further breakthroughs on that path until treated. The other paths continue.
- State its effect plainly and show the way to treat it.
- At least one treatment is always reachable while injured and without silver.
- Treatment fully restores the impaired function.
- No failure deletes the character, a rank, a memory or a discovery.
- Mistaken theories, an empty reserve and ordinary training fatigue cause no cultivation injury.
- Soul erosion from combat (CUL-14) is a separate condition.

**Done when** a player with no silver fails a trial, treats the injury, retries and succeeds, with time and supplies counted once and nothing earned lost (C06).

**Needs** CUL-01, 02, 04. Build this before CUL-17, using a stand-in failure until CUL-18 supplies real trials.

### CUL-20 · Constitutions, bloodlines and inheritances

**Goal.** Implement constitutions, bloodlines, inheritances and evolving cultivation methods.

What a person is born with or given should change *how* they cultivate and never *whether* they can. Someone sensitive to heat finds a hidden vent early and has more trouble with a sudden flare. Someone without that gift learns a sensing technique from a teacher and arrives at the same place by another road.

Inheritances offer a master's experience to relive. The recipient walks through it, then must interpret and prove it for themselves.

Methods can evolve through discovery. A furnace manual changes after its owner learns to alternate heat and rest at a rare vent, and favors short bursts. A smith with no vent develops a slower bellows cycle with a teacher, and favors steady output. Both reach the same realm.

**Rules**
- Every trait pairs an affinity with a complication or an alternate exercise.
- No birth trait, relic, sect membership or one-time meeting is the only key to advancement.
- An inheritance grants a memory, never finished comprehension.
- Evolved methods differ in character, not in how high they can lead.
- Changing methods needs a safe transition exercise and keeps every stage, memory and proof.
- NPCs can carry the same traits.

**Done when** characters with and without a given trait reach the same realm by different routes, an inheritance still demands proof, and switching methods loses nothing.

**Needs** CUL-03, 06, 08. **Open:** which traits Hua Yan has is an owner decision. The baseline names none.

### CUL-21 · Resources and alchemy

**Goal.** Implement cultivation resources, medicinal ingredients, alchemy and pill consumption.

Cultivation sends the player out into the world for materials, and the world does not wait. Someone else may reach the harvest first. The player then decides whether to trade, travel, wait for the next season or accept a slower substitute.

Alchemy turns ingredients, a recipe and practiced control into something useful for preparation or recovery. A settling pill can steady circulation through a storm. Taking a second before the first clears risks stagnation, and the player sees that warning before swallowing it. Pills support a cultivator. They never do the understanding for them.

**Rules**
- Pills can help preparation or recovery. They never grant Dao insight or replace a proof or trial.
- Show effect, duration and stagnation risk before use.
- Every scarce ingredient has a renewable source or a slower alternative of comparable effort.
- Losing a harvest changes the route and never ends it.
- A restorative may shorten Soul Essence recovery but must leave a meaningful time cost.
- Materials differ by path and feed the costs in CUL-03.
- NPCs draw on the same supply.

**Done when** the player can gather, brew and use a pill with its risk shown first, a harvest taken by someone else leaves a workable alternative, and no pill bypasses a Dao gate.

**Needs** CUL-03, 04. **Leaves** crafting beyond cultivation supplies to its own goal.

## Phase 5 · World and combat

### CUL-22 · Combat scaling and path matchups

**Goal.** Implement cultivation combat scaling, realm disparity and situational path counters.

Fights should reward understanding who you face. Compare the paths actually in use: a Body 6 fighter punching a Soul 2 cultivator meets that person's defenses against a punch, whatever titles either holds. A gap of one realm means preparing, reading the opponent and executing well. A gap of two usually takes a specific weakness, helpful terrain or something extraordinary, such as luring a powerful anchor onto a loose gangplank before they brace.

| Favored | How the edge is won | How it is turned around |
|---|---|---|
| Essence over Body | Distance and terrain wear down Blood Essence | Use cover, save the form, interrupt up close |
| Body over Soul | Close fast and break spiritual contact | Catch the charge with a phantom, strike the weak soul |
| Soul over Essence | Blur the target, break concentration | Break contact, bait with a ward, cast something quick |

**Rules**
- There is no hidden path-against-path damage bonus. The advantage comes from actions.
- There is no summed power score, guaranteed immunity or automatic win by rank.
- Retreat stays possible.
- A triple cultivator keeps every earned art and every separate cost. Switching paths never clears fatigue, backlash or an empty reserve.
- The player and NPCs use the same rules.

**Done when** equal-rank pairings flip when the counter is used, and encounters at zero, one and two realms apart feel clearly different while remaining winnable with the right preparation (C25, and the realm-gap comparison in C08).

**Needs** CUL-11 to 16.

### CUL-23 · Dao Domains

**Goal.** Implement Dao Domains, overlapping Domains and competing natural principles.

A Domain makes one principle govern a place. On a bridge, a Water Domain turns every force along the grain of the planks. A spear slides away, and so does the cart a friendly porter was pushing. Because it affects everyone inside, the caster included, a Domain is as much a hazard as a weapon and rewards anyone who works out its rule.

When two Domains overlap, first ask what each one governs. A Mountain Domain holds the boards still while Water still turns a spear above them. Both work. Only when they claim the same motion do they contest it. Deeper comprehension then sets the direction, within the force its user can sustain. Greater power supports more load, area and time.

**Rules**
- A Domain needs Domain-depth comprehension and a reserve able to sustain it. A mortal with the insight can apply it only at a small, practical scale.
- Any path can express one. Body needs contact through a medium, Essence moves the element and Soul shapes perception.
- Show the boundary, the direction and the threatened area before the effect resolves.
- Always leave an answer: leave, interrupt the source or exploit the rule.
- Equal opposing control leaves the contested motion unchanged while both pay.
- Results never depend on who activated first.
- When one reserve empties, only that Domain ends.
- Soul 5 (Soul Domain) is a realm name and grants no Domain by itself.

**Done when** the bridge scene gives identical results in either activation order for cart, spear, ally, caster and boards, and one Domain survives the other's exhaustion (C08).

**Needs** CUL-06, 09, 11, 13, 14, 15, 22. Include a Soul illusion Domain as a third example.

### CUL-24 · Perception and concealment

**Goal.** Implement cultivation perception, rank estimation and concealment.

Nobody wears their rank over their head. People judge a cultivator by what they have seen. Someone known for holding a bridge is called a sixth-realm Body cultivator. A stranger who has only seen her light a lamp takes her for a beginner. Underestimating someone, or being underestimated, becomes part of play.

The player sees their own progress exactly. For everyone else they see an estimate and why they hold it: a deed witnessed, a sensed presence or something they were told. Hiding one's rank can mislead even a skilled observer, until a public feat gives it away.

**Rules**
- Keep observed deeds, perception, hearsay and certainty apart from the true rank.
- Estimate each path separately. A feat on one path says nothing about the others.
- Two witnesses may honestly disagree until both see the same feat.
- Concealment hides rank and leaves identity visible. Disguise is not part of this goal.
- NPCs know only what they saw or were told. No one reads minds.
- Never present an estimate as fact.

**Done when** two witnesses recognize Hua Yan, estimate different ranks and then agree after both see her act, with her other paths still unknown to them (second half of C07).

**Needs** CUL-01, 12, 14 and the v0.4.0 residents. **Leaves** gossip spreading between NPCs outside this goal.

### CUL-25 · NPC cultivators

**Goal.** Implement autonomous NPC cultivation using the same progression and resource rules as the player.

The player is one cultivator among many. A ferryman who has watched the river for thirty years may quietly understand Water better than any sect elder, and he may reach immortality first. He gets there the way the player would: finding time, spending materials, gathering evidence, facing trials and sometimes failing them.

The world feels alive because others are pursuing the same things for their own reasons. A harvest may already be gone. An old acquaintance may have advanced a realm since the player went into seclusion.

**Rules**
- NPCs follow the same costs, Dao gates, injuries, reserves and recovery. No shortcuts and no cheating.
- Never scale them to the player, in either direction.
- They keep progressing while the player is away or in seclusion.
- Most people do not cultivate. Most who do follow one path. Triple cultivators are rarer than immortals.
- Their progress must fit the lives and routines in the [NPC baseline](../npc-baseline.md).
- No dedicated rivals, no story nemesis and no NPC rumor network.
- The harm rules still apply. Residents may be hurt and are never killed, including by a tribulation.

**Done when** an ordinary ferryman advances on his own with every hour, material and proof accounted for, and an NPC and a player with the same inputs get the same result (C07, C11).

**Needs** CUL-01 to 09, 17 to 19, and the v0.4.0 residents. **Open:** the NPC baseline does not include this. P2-2 specs must extend it, and that needs the owner's approval.

### CUL-26 · Cultivation and flight

**Goal.** Integrate cultivation with movement, wind riding and sword flight.

Cultivation opens the sky in steps. Every hero starts with grounded *qinggong*. At realm 4 they can learn to ride the wind, trading height for speed in a long glide. At realm 7 they can stand on a blade, hold their height and climb. Any one path is enough, so a Body specialist flies as freely as an Essence master.

Flight draws on a charge stored in the sword, never on a path's reserve. It refills in level flight and faster on the ground. When it runs out, the hero loses fast flight and climbing but keeps cruising and can always come down safely.

**Rules**
- Realm 4 and realm 7 are trial gates. Each also needs its technique to be learned.
- Every earlier way of moving stays available.
- An empty charge never causes a fall.
- The crossing to the Courts remains possible with no charge, on its rising petals.
- Handling, speeds and camera follow the [flight baseline](../flight-baseline.md) and the approved [flight feel](../flight-feel.md). This goal connects them to cultivation and does not redesign them.
- Body speed gains from CUL-12 must not break ground or air control.

**Done when** each path alone reaches the high route, and an empty charge leaves cruise and safe descent working (first half of C09).

**Needs** CUL-01, 12, 16 and v0.5.0 *qinggong*. **Open:** the flight study says flight spends *qi*. Adopting the sword's own charge is a change to that study and needs the owner's approval.

### CUL-27 · Immortality

**Goal.** Implement immortality, reconstruction, sealing and post-ascension progression.

Entering realm 9 on any path ends natural mortality. The player notices it the first time their body is destroyed and they come back by their own means. A Body immortal rebuilds from an imprint left in matter. An Essence immortal gathers around a current that carries their signature. A Soul immortal restores the body from a coherent memory of self.

Enemies cannot simply kill an immortal, so they seal one. A hostile seal delays return and gives the player a problem to solve from inside. There is always a way out through the immortal's own path, though it may cost time.

Reaching immortality leaves plenty to do. Mid, Late and Peak of realm 9 improve reconstruction, resist interference and sustain the path's highest expression. Unity, teaching a student, founding a Dao and protecting familiar places all remain ahead. So do the [Radiant Celestial Courts](../art-direction.md#garden-of-immortals).

**Rules**
- One path is enough. No companion or second path is needed to return.
- Further immortal paths add ways back and never extra automatic lives.
- A seal is always escapable alone, even with every external anchor out of reach.
- Mortals never age toward a deadline, and mortal defeat never deletes the character.
- Peak 9 is the last stage. Later growth comes from Dao, craft and people.
- The Courts are a destination and never a requirement for immortality.

**Done when** an immortal of each path returns alone after losing their only known anchor, and mortal defeat and immortal reconstruction both preserve the character (second half of C09, and C01).

**Needs** CUL-05, 17, 18. **Leaves** building the Courts to P2-5.

## Phase 6 · Presentation and verification

### CUL-28 · Interface

**Goal.** Implement cultivation interfaces, progression displays, Dao records and resource indicators.

The player should always be able to answer three questions: where am I, what comes next, and what will it cost? In seclusion they see the three paths side by side, each with its stage, reserve, injury, next condition and qualifying proofs. A preview shows the next gain in terms that suit the path: strength, speed and durability for Body, capacity and affordable casts for Essence, resistance and recovery time for Soul.

The Dao record reads as a personal history. It holds remembered moments, the interpretations drawn from them, what was tested and what was proven on each path. It also shows open hints and missing comparisons.

Out in the world the interface stays quiet. Only the cost of the art in use and urgent warnings sit beside the existing combat display.

**Rules**
- Keep the three paths visually separate. Never show a combined power level.
- Every blocked action names the unmet condition and a next step.
- Show time and materials per path, beside the combined total.
- Label an estimate of someone else's rank as an estimate.
- Never rely on color or sound alone.
- Replace the temporary readouts left by earlier goals.

**Done when** a new player can name their next condition, its cost and a way to meet it without outside help, and can identify the active cost during a fight (interface part of C10).

**Needs** CUL-01 to 21. Each earlier goal ships a plain working readout, and this one unifies them.

### CUL-29 · Visual effects

**Goal.** Implement cultivation visual effects, transformations, breakthrough spectacles and tribulation effects.

Power should look like the world responding. At first it is disturbed dust, moving cloth and rippling water. Then localized lines of amber and jade appear on a person, weapon or ritual object. Ordered gold geometry is saved for celestial events. A player should sense the difference between a skilled novice and an immortal before reading anything.

Each path has its own look. Body changes the flesh: bronze ridges, tightening sinew, labored breath. Essence shapes elements at a distance. Soul is quiet, seen in gathered pressure and in things that fail to disturb the ground. Tribulations are the great spectacle, and their danger must still be readable at a glance.

**Rules**
- Follow the [three visual stages](../art-direction.md#9-three-stage-cultivation-language). They describe scale and setting and do not map directly to realm numbers.
- Early effects use no continuous glowing aura.
- Never hide exits, attack timing, a Domain's boundary or a phantom's physical clue.
- Everything stays legible with effects reduced.
- Fatigue stages are visible on the body.
- Check a bright manifestation crossing a dark doorway against the [visual fidelity](../visual-fidelity.md) guide.
- The Technical Artist owns the effects. The Character Artist owns transformations on the body (PROC-003).
- Independent art review applies before any baseline promotion (PROC-004).

**Done when** the ferry interaction before and after a breakthrough shows a clear difference in action, cost and boundary with normal and reduced effects (C10, and the reduced-effects check in C17).

**Needs** CUL-11 to 18, 23.

### CUL-30 · Verification and balance

**Goal.** Verify all 25 baseline acceptance scenarios and balance progression, resource consumption and combat interactions.

This goal asks whether the whole is good to play. Start with the first playable study: a ferry, a practice court, a smith and a ferryman in Shuangjin. A Body 3 Peak cultivator reaches Body 4 through Water or Forging, fails once, recovers and returns to steady a load that used to defeat them. Then repeat the encounter with an Essence and a Soul specialist. If each solves it differently and the breakthrough feels earned, the design works.

After that, run C01 to C25 and tune. The three paths should each pose a different challenge: comprehension for Essence, exhaustion for Body and recovery for Soul.

**Balance questions to answer**
- Does a specialist reach the next realm first, while a dual cultivator gains real options?
- Is triple cultivation possible, extraordinary and worth it?
- Do slow Soul Essence recovery and backlash limit a Soul cultivator who wins one duel and retreats?
- Does breadth remain a cost for a late-game Essence cultivator?
- Does Body exhaustion create decisions instead of waiting?

**Rules**
- Change numbers in data, record why and rerun the affected cases.
- Changing a rule needs the owner's decision and an update to the baseline.
- Use automated unit and integration tests, with editor review for presentation (PROC-002).
- Report each case as passed, failed or not run. Never mark a missing dependency as a pass.

**Done when** all 25 cases have a recorded result, every failure has an owner, and the first study has been played with all three paths.

**Needs** CUL-01 to 29. Each earlier goal should already have run its own cases.

## Decisions to settle

The baseline leaves these open. The agents need an answer, or permission to propose a trial value in the spec.

| Decision | Blocks | Recommendation |
|---|---|---|
| Start more goals now or after Phase 1 | All not yet under way | Finish the draft PR, then start CUL-06. Hold the rest until combat exists. |
| Materials beside training sessions | CUL-03, 21 | Add them with CUL-21, when there is something to gather. |
| Erosion amount and cap | CUL-14 | Let the agent propose these in the spec for the owner to approve. |
| When the save menu arrives | CUL-05 | Before v0.7.0, as the NPC baseline already suggests. |
| NPC cultivation in scope for P2-2 | CUL-25 | Yes, starting with one ferryman. |
| Flight on a sword charge instead of *qi* | CUL-26 | Yes. It keeps all three paths equal in the air. |
