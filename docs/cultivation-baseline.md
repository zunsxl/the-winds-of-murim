# Cultivation and the Dao

**Proposed target baseline, awaiting standing approval except for the three paths adopted in [DEC-177](decisions.md#cultivation-paths) · 28 December 2026** · [Vision](vision.md#2-travel-and-cultivation) · [Roadmap](scope.md) · [Target and current baselines](decisions.md#target-and-current-baselines) · [Verification](#verification)

At Shuangjin’s ferry, Hua Yan watches a boatman slacken a rope just before the wake hits. Later, a spear drives her back against a wall. In seclusion she remembers both moments. What if the boatman was choosing *when* to take the strain? She returns to the practice court, gives ground half a step and draws the spear past her shoulder. Years later, on that same river, she can turn an entire wake away from a crowded landing.

That is the arc to preserve. The player recognizes the same truth at both ends of the journey. What changes is how much of the world they can move with it.

## Scope and status

The [build](../VERSION) at review (`v0.3.0`, `836e02cbb`) had no cultivation progression or Dao system. The three paths have since been implemented in code from the [P2-2 product](specs/p2-2-cultivation-paths.md) and [technical](specs/p2-2-cultivation-paths-technical-spec.md) specs, without a screen and not yet packaged. There is still no Dao system and no verified gameplay floor for either. P2-2 introduces cultivation, tribulations and sword flight. P2-5 opens the Radiant Celestial Courts. This guide proposes no change to Phase 1 or the release order.

**What binds.** The [vision](vision.md#2-travel-and-cultivation) allows seven to nine realms and leaves names and tuning open. This proposal selects nine within that range. [DEC-177](decisions.md#cultivation-paths) adopts the three independent paths, their nine realms and four stages, the realm names and the gates at 4, 7 and 9, with trial numbers in the [P2-2 spec](specs/p2-2-cultivation-paths.md). Everything else here is a proposal. The interview informs this design. New rules become binding through a recorded [owner decision or paired version specs](decisions.md#standing-rules). This document grants no release approval.

| Owner direction from the 28 December 2026 interview | Design choice |
|---|---|
| Paths | Three independent nine-realm paths, each sufficient for immortality. Equal progress on all three costs triple the work and resources and earns the full combined benefits. |
| Insight | Shared personal understanding, separate demonstrations on each path, gates at 4, 7 and 9 and increasing difficulty with Dao breadth for Essence cultivators. |
| Combat | Tiered Dao skills, Body fatigue ending at a 40% penalty, Phantom Arts, spiritual backlash, slow Soul Essence recovery and situational counters. |
| World | NPC cultivators can surpass the player under the same rules. Observers can misjudge rank. |

**Open for adoption and tuning.** Realm abilities, the comparison exercise below, resource curves, backlash triggers, encounter designs, NPC simulation scope and the first study remain proposals. Novel references illustrate possibilities.

## Three questions about a cultivator

| Question | What answers it | What can change independently |
|---|---|---|
| How much power can they bring to bear? | Realm and stage in the path they actually use | A strong body can carry a novice soul. |
| What do they understand? | A personal record of truths discovered within each Dao | A mortal may understand Water more deeply than an immortal. |
| Can they execute it here? | Practice with a particular technique, medium and circumstance | A sword master still has to learn how to redirect force with an empty hand. |

**Body, Essence and Soul each have nine realms.** Each realm runs Early → Mid → Late → Peak. That gives 36 stages per path. Untrained sits outside the ladder. One complete path suffices for immortality. A player never needs to finish all 108 stages. Training one path grants no automatic progress to the others.

### Why most cultivators specialize

In Yunchuan, most cultivators can sustain one path. Some divide their efforts between two. A few attempt all three. Teachers, time in suitable training grounds and scarce materials limit what even a gifted disciple can maintain. Apply the same constraints to players and other cultivators.

**For equal progress from the same starting point, two paths require twice the training work and twice the resources. Three require three times each.** Count the separate exercises, preparations and breakthroughs once per path. A shared insight saves rediscovery, but each path still needs its own practice and proof. Adding a path leaves the cost of an individual stage unchanged. For uneven ranks, add only the work and resources for the stages actually pursued.

For example, suppose the next stage takes ten sessions and six measures of materials of equivalent scarcity per path. A specialist needs 10 sessions and 6 measures, a dual cultivator 20 and 12, and a triple cultivator 30 and 18. The materials differ by path. A single harvest might fund one disciple’s complete preparation or leave three preparations unfinished. Show those alternatives before the player commits supplies. Another cultivator who splits their effort may acquire more options while a specialist reaches the next realm first.

Set ordinary income and replenishment around one active path. A second or third may require longer journeys, patronage or waiting for another harvest. A slower substitute still costs comparable effort and resources. A cultivator can leave a secondary path dormant and resume from the same stage. No upkeep tax, rank loss or extra failure roll applies for knowing another path.

**Mastering all three paths should be rarer than ascending to immortality.** Three times the work and materials is the direct cost. A single immortal has already survived three heavenly tribulations. A triple immortal has survived nine, found three sets of scarce resources and proven each path separately while other cultivators pursued their own ambitions. Money can buy supplies, but it cannot complete those trials. Give the rare cultivator who succeeds the full benefit of all three paths. Keep the reserves independent and enforce every technique requirement. Switching to another art cannot erase fatigue, backlash or unpaid costs.

### Signature arts of each path

Everyone can comprehend a Dao. **Essence cultivators cast Dao skills. Body cultivators develop body refinement techniques. Soul cultivators practice Phantom Arts.** Knowing a principle can improve how all three act, but only training the relevant path grants its signature arts. A dual cultivator can learn both families independently.

#### Essence · Dao skills

The depth reached in a particular Dao determines both **which skills** a cultivator can learn and **how far they can develop a single skill**. Study takes time in the world. Observe the principle, connect experiences in meditation and prove the insight in practice. Repeating a familiar cast can improve execution. Repetition alone cannot advance the Dao.

##### The cost of breadth

Every additional known Dao makes the next breakthrough in applying a Dao through Essence harder. Personal comprehension remains shared. Record which depths the cultivator has demonstrated through Essence separately. Body and Soul advancement and the base cost of a stage stay unchanged.

For this trial, count distinct Daos at Glimpse or deeper. Interpretations of Water count once. A synthesis counts separately only after recognition as a new Dao. At **each** step from Glimpse to Understanding, Embodiment, Domain and Unity, require one fresh comparison per other known Dao for the target principle at that depth. For example, someone studying Fire alongside Water and Sword must show how enclosing a flame changes it compared with enclosing water, then how a flame loses its cutting edge compared with a blade. The next step requires two new demonstrations at the deeper level. The other Daos can remain at Glimpse.

Before learning an Essence skill tier, expressing a Dao through Essence or using it as an Essence gate proof, complete the comparisons through the required depth. Glimpse needs none. A newcomer who already understands Fire at Unity with Water and Sword at Glimpse owes eight comparisons for full Essence use of Fire. Starting Essence earlier with the same three Daos requires the same eight. No need to relearn Fire. Completing comparisons establishes eligibility for that depth across skills. Technique practice and the actual gate demonstration still apply.

Show missing comparisons before each advance. Preserve earned depths and completed comparisons when another Dao is discovered. Count the new Dao for every unfinished step, including one in progress. Pausing Essence cannot erase the requirement. Learning another path alone adds no comparisons.

##### One skill across five tiers

**Fireball V requires Unity in the Dao of Fire and an Essence cultivation base large enough to fund the cast.** Fire mastery sets the highest tier available to learn. Practice teaches the cultivator to execute that tier. Maximum essence determines whether a full reserve could pay for it, and current essence determines whether they can cast it now.

| Skill tier | Minimum Fire mastery | What the cultivator learns to control | Trial essence cost |
|---|---|---|---:|
| Fireball I | Glimpse | Gather flame into a ball and release it along a straight line. | 25 |
| Fireball II | Understanding | Predict when the flame will spread and set the burst distance. | 100 |
| Fireball III | Embodiment | Keep the flame coherent while adjusting its course in flight. | 400 |
| Fireball IV | Domain | Split the flame and guide several bursts around obstacles. | 1,600 |
| Fireball V | Unity | Reconcile containment and release. Draw the scattered flames back together for a concentrated burst at a chosen point. | 6,400 |

The costs illustrate the [trial capacity curve](#resources-and-execution). At Essence 6 Peak a full reserve holds about 5,382 essence. A cultivator with Fire Unity can study Fireball V there but cannot cast it. At Essence 7 Early the reserve holds exactly 6,400. A full cast empties it. A cultivator at Essence 9 with only Fire Domain still caps out at Fireball IV, even with Unity in another Dao. The example imposes no separate realm requirement.

Show the unmet condition for the selected tier. If Fire mastery falls short, suggest a relevant experience. If the tier is unfamiliar, point to practice. If capacity falls short, show the required capacity and current maximum. If only the current reserve falls short, show how much to recover. Keep learned lower tiers selectable so the player can conserve essence. A failed check spends nothing and never silently substitutes a lower tier.

##### Different skills within one Dao

The table illustrates one Water lineage. Each row introduces a distinct skill. A different interpretation of Water can lead to a different set of skills at the same depth.

| Water mastery | Skill available to learn | What changes in play |
|---|---|---|
| Glimpse | Draw Dew | Gather scattered moisture into a small moving bead. |
| Understanding | Cutting Jet | Concentrate a stream along a chosen line. |
| Embodiment | Returning Current | Bend the stream around a moving guard during the cast. |
| Domain | Divided River | Route several currents independently through a crowded landing. |
| Unity | Tide Reversal | Absorb an incoming surge and release its pressure in the opposite direction. |

Check the specific Dao, learned skill and essence available separately. A deep understanding of Fire cannot unlock Returning Current. An Essence novice with profound Water insight may learn the pattern of Tide Reversal long before they can afford a full cast. A high-realm cultivator with only a Glimpse of Water can sustain Draw Dew repeatedly but cannot buy a deeper skill with a larger reserve. Technique practice determines accuracy and reliability.

#### Body · Refinement techniques

**Blood Essence is the Body cultivator’s stamina for refinement techniques.** It is independent of the Essence path’s mystic reserve, Soul Essence and health. A pure Body cultivator can use every Body refinement with zero mystic essence. Even a dual cultivator cannot pay for a depleted Blood Essence reserve with mystic essence.

Each technique specifies a minimum **refinement rank**, expressed as a Body realm and stage. The body must be strong enough to withstand the transformation. A teacher or manual identifies the tissues to temper, the conditioning exercise and a control test. Knowing the method cannot bypass the rank requirement. Meeting the rank still leaves the technique to be learned.

Short bursts spend Blood Essence once. Sustained transformations drain it continuously, even between attacks. Show the required rank, available Blood Essence and estimated duration before activation. Allow voluntary release to conserve stamina. At zero, the transformation ends immediately and its bonuses disappear. Depletion alone causes no injury. Blood Essence recovers during a lull after release and faster at rest. It does not regenerate while sustaining a form.

##### Blood Essence and fatigue

Use the current percentage of maximum Blood Essence before rounding. Apply the single matching penalty to the Body cultivator's trained strength, movement speed and durability. Apply active technique bonuses afterward. At zero, cancel the form before resolving the next action.

| Blood Essence remaining | Effective physical stats | Condition and effect |
|---|---|---|
| Above 50% | 100% | Fresh |
| Above 25% through 50% | 100% | Visible fatigue |
| Above 10% through 25% | 90% | Labored breathing (visual cue only) |
| Above 0% through 10% | 75% | Severe fatigue |
| Empty | 60% | Forced release of all sustained Body forms |

Recalculate from the trained values as the reserve recovers. Penalties never stack. A cultivator with 100 trained strength and the mantle's doubled striking force delivers 200 units at full reserve, 180 at 25%, 150 at 10% and 60 when the mantle collapses. These penalties affect the same body when casting another path's arts. They never reduce Dao depth, mystic capacity or soul strength. An untrained Body path has no reserve to exhaust and incurs no penalty.

##### Refinement examples

| Proposed refinement | Conditioning and advantage | Limit an opponent can exploit |
|---|---|---|
| Bell Bronze Mantle | Train the frame to distribute impact. Bronze ridges rise along the forearms, then across the torso. A master hardens only the point about to be struck. | Holding the full mantle slows turns. A feint can draw protection to the wrong side. |
| Bowstring Sinews | Train tendons to store force in a crouch and release it in a sudden step or strike. | An early release commits the user to a direction. Force them to turn before they land. |
| Hollow Reed Frame | Train the joints and spine to yield around a blow and return to alignment inside the attacker’s reach. | A sustained hold denies the space needed to recover. |

The mantle forms on the cultivator’s own body. It occupies no equipment slot and cannot be disarmed or handed to another person. At exhaustion the form recedes while ordinary armor remains equipped. Fatigue temporarily reduces the effective attributes. Dao insight can improve timing or distribution, but no Essence training is required.

##### Bell Bronze Mantle in a duel

Try **Body 4 Early (Marrow Cleansing)** as the minimum rank for the full mantle. A Body 3 Peak disciple can practice local forearm hardening but cannot sustain the full transformation. Once trained and qualified, the disciple can raise the mantle to double physical striking force and halve incoming physical damage at the cost of slower turns. Apply these temporary effects to the trained physique once. Repeated activation cannot stack them.

With 100 Blood Essence and a drain of 5 per second, the full mantle lasts 20 seconds from a full reserve. Release it after 6 seconds and 70 remain, enough for another 14 seconds before any recovery. A master can instead harden only the threatened area for a brief impact, trading full coverage for stamina. The rank, bonuses and drain are tuning examples.

#### Soul · Phantom Arts

At the ferry, a pursuer sees Hua Yan run down both gangplanks. Only one plank bows under her weight. The pursuer has a moment to choose before the boat pulls away.

Phantom Arts spend Soul Essence to distort what a target senses, when they expect an action and where they believe danger lies. A phantom cannot bear weight, deal physical damage or trigger a trap. An unaffected witness sees the actual event. A deceived opponent can still stumble into a real hazard or leave an opening for a real strike.

| Proposed art | What the target perceives | Physical clue and response |
|---|---|---|
| Borrowed Footsteps | A second set of steps and a fleeting figure lead down a side lane. | Only the real runner disturbs puddles or kicks up dust. Follow the disturbed ground. |
| Stolen Beat | A swordsman appears to hold the backswing for an extra beat. | The planted foot compresses the ground cloth on time. Read the weight shift to deflect the real cut. |
| Empty Threat | A spear seems to thrust from the flank just as the real opponent advances. | The phantom shaft passes through a hanging reed screen without bending it. Hold guard toward the real attacker. |

Start with a single false cue for one observer. Practice lets the cultivator coordinate sight and sound, then sustain a coherent deception for several observers. More senses, targets and duration demand more Soul Essence. A Domain manifested through the Soul path can spread the same false impression across a landing. Even at Unity, preserve at least one visible physical clue outside the distortion and enough time to act on it. If a scene lacks the intended clue, use a reliable fallback such as the real fighter’s footwork.

Anyone can follow the bending plank and choose the right gangway while still bewitched. Seeing through one trick does not dispel the art or protect the soul. Breaking the caster's concentration or depleting their Soul Essence ends sustained illusions for everyone. Keep player inputs, actual hit timing and the simulation clock intact. NPCs can notice the same physical clues.

##### Bewitchment and soul erosion

**Phantom Arts mislead the target. Soul attacks erode their ability to resist.** A pursuer who follows the wrong footsteps may expose themselves to a direct strike. The caster must spend Soul Essence to deliver that strike. Believing an illusion alone causes no erosion.

- **Before contact**, show the attacker gathering spiritual pressure. An opponent can break contact or interrupt the technique. Once it lands, physical armor, Body durability and a large mystic essence reserve offer no inherent protection.
- **At contact**, compare the attacker's spiritual pressure with the target's enduring soul strength and any active protection. A weaker soul without protection has little chance of resisting either bewitchment or erosion. A comparable soul can shorten a deception or blunt a strike. A sufficiently strong soul can resist outright, even with an empty reserve. A trained defender may also spend Soul Essence to reinforce their resistance.
- **Spiritual backlash** threatens a caster who forces a powerful attack against a stronger soul. As a first trial, when superior innate soul strength repels a committed heavy strike, interrupt the caster's concentration and apply one recoverable instance of erosion to the caster. Keep the original cost spent. Warn of the risk when the strength difference is perceptible. A feint, an ordinary illusion or a block from an artifact alone cannot cause this backlash.
- **Protective artifacts** give other paths a practical defense. For example, a Clear Bell Pendant rings and spends one charge to repel an incoming soul attack or Phantom Art within its strength. A stronger attack can overwhelm it. Show remaining charges and signal when protection fails. A resisted attack still costs the caster Soul Essence.
- **After a penetrating strike**, show a lingering loss of spiritual stability. Further strikes can interrupt concentration and make subsequent deceptions harder to resist. Cap erosion so the victim can still retreat, recognize physical clues and seek help. Ending an illusion leaves existing erosion in place. Quiet rehabilitation or a healer restores stability without erasing memories, Dao progress or cultivation ranks. Everyone can suffer and recover from erosion, including people with no Soul training.

##### The cost of Soul Essence

Soul Essence powers direct strikes, Phantom Arts, active wards and spiritual Domains. Charge a direct strike once and drain sustained arts over time. Stop a sustained art at zero. Spending the last of the reserve leaves the caster unable to launch another soul attack until enough has recovered. Reserve depletion alone causes no erosion.

**Soul Essence recovers slowest of all three reserves.** Blood Essence returns during lulls. Mystic essence returns through circulation. Soul Essence requires prolonged safe seclusion. Combat, ordinary breaks and a single night's sleep cannot refill it. Neither of the other reserves can substitute for it. Offer a free recovery exercise even at zero, preview its world-time cost and let the player advance time through meditation.

For an initial trial, restore 25% of maximum Soul Essence per full in-world day of dedicated recovery, prorated for completed time. Recovering from empty takes four days. Six hours restores 6.25%. Interrupted recovery keeps only the amount earned. A rare restorative may shorten recovery but should leave a meaningful time cost. Apply the same limits to other cultivators. This rate governs replenishment independently of realm advancement.

### Comparing equally advanced specialists

Compare opponents of similar realm, stage, preparation and skill. These ratings describe the usual matchup. Individual arts, equipment and surroundings can change it.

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

A limited offensive rating means access through external tools such as a charged talisman. It grants no innate off-path techniques. Essence specialists achieve moderate spiritual defense through preparation, such as a learned disruption technique or a protective artifact. Their raw reserve offers no automatic resistance. Body specialists can sustain ordinary combat for a long time but risk exhaustion by holding a transformation too long.

### Situational advantages

| Favored path | How it gains the advantage | How the opponent can reverse it |
|---|---|---|
| Essence against Body | Control distance and terrain until the opponent spends Blood Essence closing the gap. | Use cover, release the form early and interrupt a cast at close range. |
| Body against Soul | Close quickly and interrupt spiritual contact with an explosive strike. | Catch the charge with a phantom before contact and exploit weak spiritual defenses. |
| Soul against Essence | Distort the apparent target or interrupt concentration during a demanding cast. | Break contact, bait an expensive attack with a ward or use a fast, familiar skill. |

Use these interactions to design encounters. Award no automatic damage bonus for a path pairing. High-tier Essence skills retain visible preparation and a window for interruption even at Unity. A caster can deliberately choose a lower tier to reduce exposure.

### Resources and execution

**Essence cultivators manipulate natural laws through mystic arts.** Meridians carry essence from the dantian. Greater capacity lets the cultivator repeat familiar attacks or spend a large share of the reserve on a higher-tier technique. A Water practitioner might launch several cutting jets or commit the same reserve to reversing a surge. The Dao supplies the principle, the learned art gives it form and available essence pays for the cast.

Maximum essence grows exponentially. As a first tuning trial, double it every major realm and distribute growth evenly by ratio across the four stages. For stage index *s* from 0 at Early 1 to 35 at Peak 9, use *capacity = starting capacity × 2^(s/4)*. Keep full precision until display. With 100 starting essence, Early 2 holds 200 and Early 3 holds 400. Without regeneration a 25-cost jet allows 4, 8 and 16 casts respectively. A learned 300-cost surge first fits at Peak 2 (about 336 essence). Charge a fixed cost per technique tier so familiar attacks become affordable. Insufficient essence prevents casting without spending any. Regeneration, casting speed and knowledge of higher arts advance separately.

**Body cultivators improve their base physical attributes.** Each stage raises strength, movement speed and durability even with no technique active. A stronger cultivator hits harder and carries heavier loads, crosses an opening sooner and withstands greater impact. Blood Essence powers refinement techniques and physical Dao expressions. At zero, fatigue leaves the cultivator at 60% of trained physical stats until recovery begins. Preserve readable attack cues and controllable movement as speed increases.

**Soul cultivators attack and defend the spirit.** Greater soul strength improves spiritual pressure, resistance and the complexity of deceptions the cultivator can sustain. A caster facing several duels must decide whether to spend scarce Soul Essence overcoming a protected opponent or save it for the next encounter.

**One principle, three applications.** Against a charging opponent, a Body cultivator catches and redirects the impact, an Essence cultivator bends the current beneath the attacker and a Soul cultivator distorts their sense of direction. Each can express Water through a Domain. The physical expression requires contact through a medium, the mystic expression moves the current itself and the spiritual expression acts on perception. A shared Dao never grants another path’s attributes, reserve or attacks.

| Path | What the cultivator trains | What funds a Dao expression | Example of a safe practice session |
|---|---|---|---|
| Body | Breath, sinew, bone and the ability to bear and release force | Blood Essence, restored during lulls and rest | Carry shifting cargo across a gangplank without disturbing the load. |
| Essence | Meridians conduct energy. The dantian stores and refines it. | Stored essence, restored through circulation and suitable surroundings | Keep a lamp steady in a crosswind without exhausting the reservoir. |
| Soul | Awareness, memory, intention and the integrity of the self | Soul Essence, restored slowly in safe seclusion | Follow one bell through market noise and recognize a false echo. |

Spending a reserve reduces what can be done now. It never spends a realm. Each path can carry a complete Dao expression, including a Domain. Use the path trained for that application. An empty reserve ends sustained effects safely. A hybrid technique must describe what each path contributes and cannot charge the same action twice without showing both costs.

## What each breakthrough changes

Read **down one column** for a complete life. Rows compare scale across paths. Each entry gives a new way to interact with the world on entering Early. Techniques develop the combat applications. The owner selected the realm names below. The abilities are examples.

**Realm names and Dao mastery are separate.** Reaching Soul 5 (Soul Domain) does not grant Domain comprehension. Essence 7 (Dao Integration) requires Embodiment under the usual breakthrough rules. All three paths reach immortality on entering realm 9.

| Realm | Body | Essence | Soul |
|---|---|---|---|
| 1 | **Body Tempering** · Keep footing on a pitching deck. | **Essence Gathering** · Sense and draw a nearby current of essence. | **Consciousness Awakening** · Isolate a sound in a crowd. |
| 2 | **Tendon Transformation** · Return a landing’s force into the next leap. | **Foundation Establishment** · Send a pulse through a held tool to find a blockage. | **Spiritual Perception** · Recall the sequence of a witnessed movement for practice. |
| 3 | **Bone Forging** · Brace a failing beam while others escape. | **Core Formation** · Bank enough essence to sustain a lantern through a flooded passage. | **Sea of Consciousness** · Follow a familiar presence beyond a wall. |
| 4 | **Marrow Cleansing** · Redirect a load through the whole body without crushing fragile footing. | **Nascent Spirit** · Maintain a stable current outside the body to turn a jammed wheel. | **Soul Palace** · Distinguish a lingering intention from a living presence. |
| 5 | **Blood Refinement** · Feel stress travel through a bridge and find its weak joint. | **Spirit Transformation** · Shape a current around a moving boat. | **Soul Domain** · Enter a willing companion’s memory to examine a shared event. |
| 6 | **Golden Body** · Keep moving and carrying others through punishing cold. | **Void Refinement** · Link scattered formation stones across a courtyard. | **Spiritual World** · Scout beyond a closed gate while the body remains exposed. |
| 7 | **Divine Physique** · Anchor a collapsing span long enough for an evacuation. | **Dao Integration** · Lay a sustained path through a violent crosswind. | **Divine Consciousness** · Guide several separated companions through mist at once. |
| 8 | **Indestructible Body** · Divert a landslide into an empty ravine. | **Heavenly Ascension** · Turn a storm surge away from a harbor. | **Boundless Consciousness** · Trace a citywide illusion to the mind sustaining it. |
| 9 | **Immortal Body** · Rebuild from a surviving imprint in matter. | **True Immortal** · Reconstitute around a current carrying one’s signature. | **Immortal Consciousness** · Restore the body from a coherent memory of self. |

Within a realm, **Early** opens the ability, **Mid** improves efficiency, **Late** sustains it under interference and **Peak** proves control under the path’s hardest current conditions. Show the practical difference in the training record. A Peak cultivator remains there until they choose a breakthrough. Completing a stage never forces a trial during another activity.

### Training and preparation

1. **Find a method.** A teacher, public practice court or manual offers an entry method for each path. An unaffiliated traveler can begin and finish any path. A method describes how to cultivate. A technique describes an action such as a deflection. Learning either leaves the other unchanged.
2. **Practice with a purpose.** Show the next condition, such as keeping circulation stable while moving. A successful drill, craft or real encounter can satisfy the same condition. Repeating a solved drill can restore consistency but cannot create new truths. Technique practice progresses from deliberate execution to reliable execution under pressure and then adaptation to unfamiliar conditions.
3. **Choose seclusion.** Preview elapsed world time, supplies, likely progress, unresolved risks and commitments that will expire. Allow stopping at a safe interval. Apply only completed work and elapsed costs. The world continues on its [ordinary clock](vision.md#5-living-world-rhythm--seasons), without forced aging. No real-time waiting is required.
4. **Review the foundation.** At Peak, show readiness for the next path trial, any untreated injury, missing proof and a practical lead for each gap. Allow retreat before committing. The player can stay at Peak to refine their methods, explore or study a different Dao.

**Opportunity should change decisions.** A furnace manual might evolve after the player learns to alternate heat and rest at a rare vent. A smith without access to the vent can build a slower bellows cycle with a teacher. Both reach the same realm. The first method excels at short bursts, the second at maintaining an even output. Switching methods requires a safe transition exercise and preserves prior stages, memories and proofs.

Constitutions and bloodlines offer affinities, sensitivities or alternate exercises. An inherited sensitivity to heat can reveal the vent early while making a sudden flare harder to control. A teacher can teach a substitute sensing technique. No birth trait, single relic, sect membership or one-time NPC encounter holds the only key to advancement. An inheritance may let someone relive a master’s experience. The recipient must still interpret and test it.

Alchemy turns ingredients, a recipe and practiced control into preparation or recovery. A settling pill can steady circulation through a storm. Taking another before the first clears risks stagnation, visible before use. Pills cannot supply missing insight. Give each scarce ingredient a renewable source or a slower alternative so another cultivator taking the first harvest changes the journey without ending it.

## Discovering a Dao

A Dao is a principle the cultivator can recognize across changing circumstances. Water and Fire reveal natural forces. Sword and Palm explore martial action. Life and Death or Stillness explore abstract relationships. Forging, Medicine and Calligraphy can each become a Dao when a practitioner proves a truth from the craft **once outside that craft**. A calligrapher may discover the timing of a sword stroke without ever founding a Dao of Calligraphy.

There is no fixed limit on how many Daos one person can pursue. Depth requires increasingly demanding evidence. Two students of Water may begin with yielding and with relentless pressure respectively. They can teach each other through demonstrations. Both keep their own histories of discovery.

### From a moment to a truth

| Step | What the player sees or does | What persists |
|---|---|---|
| Notice | Watch reeds survive a flood, feel a rigid guard collapse or hear a friend describe letting go of a quarrel. | A remembered moment with its context and cause. A repeated identical event adds no new evidence. |
| Reflect | In meditation, place memories together and choose an interpretation. Reeds and a broken guard might suggest yielding, timing or flexible support. | The chosen idea and its supporting memories. Other interpretations remain available. |
| Test | Follow a hint such as “Find a force you can guide without stopping it.” Try a spear drill or guide a drifting boat. | The action, conditions and outcome. Tests accept equivalent situations wherever they occur. |
| Revise | If the spear still hits, show what happened. “You gave ground, but the point stayed on line.” | Keep every memory and allow an immediate revision. A mistaken theory alone causes no cultivation injury. |
| Apply | Redirect the spear successfully. Later learn to route a surge through a meridian without blocking it. | One truth about Water, with separate Body and Essence demonstrations at the depth actually shown. |

Begin with authored connections between events, interpretations and observable outcomes. Offer multiple valid readings and at least two reachable ways to prove a required idea. Keep the hint visible outside meditation. A player who cannot return to a lost location can recreate the relevant conditions elsewhere.

### Five depths of comprehension

| Depth | Evidence of understanding | Example using Water |
|---|---|---|
| Glimpse | Recognize a recurring pattern. | Notice the reeds bending and springing back. |
| Understanding | Predict the result and deliberately reproduce it. | Choose the moment to slacken a line before the wake arrives. |
| Embodiment | Apply it instinctively when circumstances change. | Redirect a surprise thrust on uncertain footing without setting up the drill. |
| Domain | Coordinate the principle across several interacting targets. | Guide several linked floats around a piling as one changes course. |
| Unity | Reconcile apparently opposed expressions and move between them as conditions demand. | Yield to a wave, then use its accumulated pressure to drive the boat clear. |

**Comprehension has no realm ceiling.** A mortal boatman can prove Domain with floats, rope and timing. Manifesting the same principle across a harbor requires a reserve capable of sustaining that reach. Unity rewards mastery beyond what immortality requires. A breakthrough never grants a Dao level by itself.

**Synthesis.** A sword practitioner who understands Water can keep a cut moving as resistance changes its direction. Record that first result as a shared insight under Sword and Water. A new Dao becomes possible only after further tests reveal an independent principle. For example, if the student can preserve a single continuous action across changing hands, tools and people, test that continuity in a relay of rescuers. If neither parent explains the handoff, recognize Continuity at the depth demonstrated. Preserve both parents and their proofs. A renamed combination alone adds no Dao.

## Breakthroughs and tribulations

At Peak, test the **destination** realm. All transitions require a stable foundation, completed training and the chosen path’s trial. The following three also require a heavenly tribulation and proof of a relevant principle.

| Entering | Minimum depth | Example of qualifying proof |
|---|---|---|
| 4 | Understanding | Apply Forging’s cycle of strain and recovery to the body under a changing load. |
| 7 | Embodiment | Recover a disrupted essence circuit by yielding to an unexpected surge. |
| 9 | Domain | Keep several conflicting memories coherent through an attack on the soul. |

Use any one relevant Dao at or above the threshold with a demonstration on **this path at that depth or higher**. A Body 3 Peak smith can enter Body 4 through Forging, then use Water for Body 7. That smith at Essence 3 Peak still needs an Essence demonstration to enter Essence 4. Earlier evidence remains valid when it meets the requirement. Several Glimpses cannot replace Understanding. Entering 1, 2, 3, 5, 6 or 8 adds no Dao requirement.

Every gate needs alternatives. At realm 9 a Body specialist might distribute impacts through several supports using Forging or guide intersecting forces using Water. An Essence specialist might coordinate formation lamps through Fire or balance their flows through Water. A Soul specialist might hold several changing identities in memory through Life and Death or distinguish several intentions through Stillness. No trial assumes another path is trained.

### The attempt and the cost of failure

- **Before commitment**, preview the site, hazards, exposed bystanders, supplies at risk, recovery route and path-specific warning signs. Missing prerequisites prevent commitment and cost nothing. A prepared cultivator can still fail through execution.
- **During ordinary trials**, ask Body to manage a changing load, Essence to complete a circuit under interference, or Soul to hold a true memory among false echoes. At realms 4, 7 and 9, add a heavenly disturbance that tests prediction, adaptation and coordination respectively. Read the storm front, redirect a changing strike, then protect several anchors through successive waves. Let each path answer with its own reserve.
- **On success**, consume committed materials once, advance only the chosen path to Early and show the new practical ability. At realm 9 also grant immortality. Record time and witnesses.
- **On failure**, retain the prior Peak, Dao evidence and learned techniques. Spend elapsed time and used supplies. Overstrain can leave a fractured foundation, blocked channel or persistent false echo. Show its effect, such as reduced Blood Essence capacity, interrupted circulation or unreliable sensing. Block another attempt on the injured path until treated. Other paths remain available.
- **Recovery** may involve an infirmary, an apothecary or a journey to repair the damage. Always offer a route achievable while injured and without silver, such as supervised rehabilitation in exchange for time. Recovery restores the impaired function. Defeat never deletes the character or their discoveries.

### Immortality and the Courts

Entering Early realm 9 on **any** path ends natural mortality. Mortal play has no forced aging or deadline. The practical difference appears when the body would be destroyed. An immortal can rebuild at a surviving imprint, current or memory. A hostile seal can delay return. Allow a self-directed escape through the immortal’s own path, with a time cost if every external anchor is inaccessible. No companion or second path is required. Additional immortal paths give alternate ways back, never extra automatic lives.

Use Mid, Late and Peak of realm 9 to improve reconstruction, resist interference and sustain the path’s highest expression. Unity, teaching another cultivator, founding a new Dao and returning to protect familiar places remain worthwhile after ascent. The Courts are a high-realm destination, not a prerequisite for reaching immortality.

## Domains, duels and witnesses

**On the bridge.** An Essence cultivator’s Water Domain turns incoming force along the bridge’s grain. It affects everyone inside, including allies and the caster. A spear glances away, but a friendly porter’s push can also send a cart sideways. Indicate the boundary, direction and threatened landing before the effect resolves. Allow leaving the area, interrupting the source or exploiting the rule.

When another cultivator anchors the bridge with a Mountain Domain, first determine what each principle acts on. The anchored planks resist movement. Water can still redirect a spear above them. Where both govern the same motion, deeper relevant comprehension controls direction within the force the user can sustain. Greater power supports more load, area and time. Equal opposed control leaves the contested motion unchanged while both pay upkeep. Resolve simultaneous effects identically regardless of who entered first. At exhaustion remove only the expired influence.

Compare the **paths actually used** in a direct exchange. A gap of one major realm should force the weaker fighter to prepare, read the opponent and execute well. Two usually calls for a specific vulnerability, terrain advantage or extraordinary circumstance. For example, draw a powerful anchor user onto a loose gangplank before they brace. Preserve the possibility of retreat. No summed power score, unconditional hit immunity or automatic victory follows from a title.

**What others know.** A Body 6, Essence 2, Soul 1 cultivator known for holding a bridge is called a sixth-realm body cultivator. A stranger who has seen only a lamp trick may suspect a novice Essence practitioner. Keep observed deeds, perception, hearsay and certainty distinct from true rank. Concealment can mislead a skilled observer. A public feat can correct an estimate without exposing unrelated paths. The player sees exact personal progress and only justified estimates for others.

**NPC cultivators follow the same rules.** A ferryman studying Water can reach immortality ahead of the player. Account for independent time, resources, evidence, trials and injuries without scaling to the player. Competition for a harvest can arise between ordinary cultivators.

**Scope boundary.** The [NPC proposal](npc-baseline.md) excludes dedicated rivals and limits resident knowledge to the hero. Disguises remain undecided. Here, concealing rank leaves identity visible. Simulating ordinary NPC cultivation and estimates of rank would require a P2-2 extension in the paired specs. Dedicated rivals, identity disguise and news about other NPCs remain outside this study and would require separate owner direction.

## Movement and presentation

Preserve the [flight study](flight-baseline.md) and [approved flight feel](flight-feel.md). Grounded *qinggong* precedes cultivation. Try wind riding at realm 4 and sword flight at realm 7 in any one path, each with a learned technique. Keep earlier movement available. To cover the flight study’s proposed qi cost, let the sword store a flight charge that refills in level flight and faster on the ground for every path. Test this integration against the flight study before adoption. Empty charge disables fast flight and powered climb while level cruise and safe descent remain. The Courts crossing must remain possible on its rising petals.

Show the three paths separately in seclusion, with current stage, reserve, injury, next condition and qualifying proofs. Preview the next gain in base physical attributes, essence capacity and affordable casts, or soul strength, resistance and Soul Essence recovery time as appropriate. Show time and materials by path alongside the combined requirement. Keep only the active cost and urgent warnings near the existing combat display. Follow the [three visual stages](art-direction.md#9-three-stage-cultivation-language) independently of realm numbering. Begin with disturbed dust, fabric and water. Introduce localized amber-jade responses, then ordered gold geometry for celestial events. Keep exits and attack timing legible with effects reduced. Check a bright manifestation crossing a dark doorway against [visual fidelity](visual-fidelity.md).

## Research notes

Reviewed 28 December 2026. Evidence was limited to accessible excerpts for *Desolate Era* 36.5, *Renegade Immortal* 253, 271 and 325, *Battle Through the Heavens* 110 and 1315, and *Nine Star Hegemon Body Art* 2450. These are selected scenes from the English translations on Wuxiaworld. The final column records original design choices for Yunchuan. The novels differ on what counts as a path, a realm or a Dao.

| Reading | What the scene establishes | What Murim takes from it |
|---|---|---|
| *Desolate Era* · [Book 1, chapter 8](https://www.wuxiaworld.com/novel/desolate-era/de-book-1-chapter-8) and [Book 36, chapter 5](https://www.wuxiaworld.com/novel/desolate-era/de-book-36-chapter-5) | Access to treasures motivates body refiners to train qi too. A later sword art demands insight into several aspects of the Sword Dao. | Let another discipline open interesting options. Give every specialist a way to reach essential destinations. Distinguish understanding a principle from executing a demanding art. |
| *Renegade Immortal* · [chapter 253](https://lite.wuxiaworld.com/novel/renegade-immortal/rge-chapter-253), [chapter 271](https://www.wuxiaworld.com/novel/renegade-immortal/rge-chapter-271) and [chapter 325](https://lite.wuxiaworld.com/novel/renegade-immortal/rge-chapter-325) | Ordinary life and carving give Wang Lin ways to contemplate mortality. His interpretation of life and death changes as he goes deeper. | Let a familiar occupation and remembered people sustain an entire line of inquiry. Return to the same principle with a harder question. |
| *Against the Gods* · [chapter 46](https://www.wuxiaworld.com/novel/against-the-gods/atg-chapter-46) | An exceptional inheritance carries a distinctive art. Different schools can change the character of the energy a cultivator uses. | Make methods change how power behaves. Keep personal understanding something the recipient must earn. |
| *Battle Through the Heavens* · [chapter 110](https://www.wuxiaworld.com/novel/battle-through-the-heavens/btth-chapter-110) and [chapter 1315](https://www.wuxiaworld.com/novel/battle-through-the-heavens/btth-chapter-1315) | A method can evolve by consuming a Heavenly Flame. Time spent improving energy cultivation competes with soul training important to alchemy. | Let discoveries change a method and let the player decide which discipline gets scarce practice time. |
| *Nine Star Hegemon Body Art* · [chapter 2](https://www.wuxiaworld.com/novel/nine-star-hegemon/nshba-chapter-2) | An unusual method uses a different internal foundation and demands substantial medicinal resources. | Design alternate exercises and resource needs that change where a cultivator travels and whom they seek out. |
| *Nine Star Hegemon Body Art* · [chapter 2450](https://lite.wuxiaworld.com/novel/nine-star-hegemon/nshba-chapter-2450) | Long Chen calls forth the Azure Dragon Battle Armor, covering himself in scales. | Give trained bodies a visible transformation they can invoke in a fight. The Bell Bronze Mantle explores selective hardening in Murim. |

## Verification

**First playable study.** Start with a ferry, a practice court, a smith and a ferryman in Shuangjin. Give the player a Body 3 Peak starting state for the study only. Let them reach Body 4 through Water or Forging, fail and recover, then return to the ferry to steady a load they previously could not handle. Run the same encounter with an Essence or Soul specialist before expanding the content. This tests whether the principle survives a change of context and whether each path offers a distinct solution.

Keep player outcomes in the product spec. In the technical spec, assign deterministic progression and time to MurimCore and world interaction, effects and interface to MurimGame under [PROC-005/006](decisions.md#standing-rules). Save each path’s stage, preparation, injuries and reserves separately. Preserve memories, interpretations, evidence by path and depth, technique practice, witnesses, active trials and elapsed time. Make saving and resuming an attempt safe against duplicate costs or rewards.

| Case | Setup and expected result |
|---|---|
| C01 · Independent ascent | Run each path alone from untrained through all 36 stages. The other two stay untrained. Immortality begins at Early 9. Peak 9 creates no tenth realm. |
| C02 · Thresholds | For each path try entering 4, 7 and 9 one depth short, at threshold and above. Missing proof blocks commitment. Matching proof permits the trial. Check adjacent transitions for accidental Dao gates. |
| C03 · Transfer | Prove Forging at the forge alone, then under a bodily load. Only the second establishes a craft Dao. Try Essence 4 before and after a separate circulation demonstration. Switching guiding Daos later preserves earlier proofs. |
| C04 · Revision | Use the same pair of memories for two valid interpretations. Fail one test, revisit the hint and succeed elsewhere. No memories disappear and no duplicate discovery comes from repeating the solved action. |
| C05 · Depth and synthesis | A novice coordinates several floats but cannot turn a storm. A stronger practitioner with less insight cannot borrow that coordination. A combined cut preserves both parent Daos and requires fresh evidence before a third emerges. |
| C06 · Failure and persistence | Interrupt seclusion, reload during a trial and recover from failure with no silver. Account for time and supplies once. Preserve Peak and all proofs. Treat the injury and retry successfully. |
| C07 · NPC progression | In the proposed P2-2 extension, advance an ordinary ferryman independently and check his evidence and resources before ascent. Two witnesses recognize Hua Yan but estimate different ranks until both observe her feat. No dedicated rival or NPC rumor system is required. |
| C08 · Domain overlap | Reverse activation order on the bridge. Check the cart, spear, ally, caster and anchored boards. Exhaust one reserve and verify the other effect persists. Compare even, one-realm and two-realm encounters with and without a prepared counter. |
| C09 · Travel and return | Reach the high route with each single path. Empty flight charge leaves safe cruise. Seal the only known anchor and verify solo recovery. Mortal defeat and immortal reconstruction both preserve the character. |
| C10 · Readability | Compare the ferry interaction before and after a breakthrough. Confirm the player can identify the new action, its cost, the Domain boundary and a safe exit with normal and reduced effects. |
| C11 · Scarcity | Give a player and NPC the same ten sessions and six measures in the example above. Either can finish one stage. Verify matching advances on two and three paths cost 20/12 and 30/18 respectively. Pause one path and confirm it neither advances nor inflates the others’ costs. |
| C12 · Essence | With regeneration disabled, check all 36 capacities against the trial curve. Test the jet counts at Early 1–3. Reject a 300-cost surge at Late 2, allow it at full Peak 2 if learned and deduct exactly 300. |
| C13 · Body | Compare the same unarmed strike, sprint and incoming blow before and after a stage with identical equipment and no active art. Verify higher force, faster movement and less damage taken. Use full Blood Essence for both measurements. After depletion and full recovery, confirm the original trained values return. |
| C14 · Soul | Compare a soul strike against armor, a spiritual ward and an interrupted line of contact. Verify distinct outcomes, Soul Essence cost and recovery. Reuse Water on each path and check that a Soul illusion leaves the physical current unchanged. |
| C15 · Dao skills | Give two Essence cultivators equal reserves and different Water comprehension. Check which skills each can learn. Then give both the same comprehension and different reserves. Verify that learning an art and affording its cast remain separate. |
| C16 · Refinement | Activate the mantle unarmed with Essence untrained. Compare a protected hit, a feint and a strike after exhaustion. Check the equipment slots and permanent Body attributes before and after. |
| C17 · Phantom Arts | Run the ferry chase with a deceived pursuer and an unaffected witness. Only the real plank bends. Swap player and NPC roles. Test Stolen Beat with reduced effects and sound off. Verify a visible cue precedes the unchanged hit window and an untrained defender can act on the clue while still bewitched. Exhaust Soul Essence during a group deception and check that all false cues disappear together. |
| C18 · Fireball tiers | Check I–V against each Fire depth. Hold mastery at Domain with ample essence and verify V stays locked. At Unity distinguish an unlearned V, insufficient capacity at Peak 6 and a depleted reserve at Early 7. With V learned, reject 6,399 without spending and accept 6,400 exactly once. Verify IV remains selectable when V is unaffordable. Repeat with an NPC. |
| C19 · Blood Essence | Reject the full mantle at Body 3 Peak without spending stamina. At Body 4 Early with the form learned and Essence untrained, release after 6 seconds and verify 70 remain. Resume immediately for 14 seconds. Check that bonuses apply once and expire at zero. Repeat with a full mystic reserve and verify it stays untouched. Confirm recovery after release. |
| C20 · Resistance and erosion | Compare the same strike against an unprotected weak soul, a charged pendant, a spent pendant and a strong soul with zero Soul Essence. Check the caster pays even on resistance. Verify an illusion alone causes no erosion and ending it cannot cure a prior strike. Recover with Soul untrained. |
| C21 · Soul Essence | Start all reserves empty. Compare times to full under ordinary recovery for each path. Soul Essence must finish last. Under the trial rate verify zero combat recovery, 6.25% after six hours of seclusion and full recovery after four days. Interrupt, save and resume without double credit. Repeat for another cultivator. |
| C22 · Dao breadth | Compare Fire alone with Fire alongside Water and Sword. Require zero versus two comparisons for Understanding, then zero versus two fresh ones for Embodiment. With all three known before either test, verify eight comparisons for Fire Unity whether Essence starts before or after Fire mastery. Body proofs remain valid. |
| C23 · Fatigue | Cross 50%, 25%, 10% and zero in both directions. Verify the mantle example, forced release and full recovery without stacking. Compare an untrained character with an exhausted dual cultivator. |
| C24 · Backlash | Use a committed heavy strike against an unwarded soul with sufficient innate strength to repel it, then a weaker soul with a charged pendant rated to repel that strike. Both attempts spend the attack cost. Only the first causes backlash. |
| C25 · Matchups | Play out each pairing with and without its counter at equal rank. Verify the advantage comes from actions and terrain. A triple cultivator retains access to all earned arts but cannot spend one reserve to clear another path's penalties. |

These are future acceptance scenarios. Assign automated unit and integration coverage when the relevant systems exist. Use editor review for presentation and record limitations under [PROC-002 and PROC-004](decisions.md#standing-rules). [DEC-171](decisions.md#automated-playtests-retired) retires scripted packaged playtests as release gates. No gameplay result is claimed here.
