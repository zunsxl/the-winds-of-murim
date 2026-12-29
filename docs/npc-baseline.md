# NPC baseline

**Target baseline** · How the people of Yunchuan live, notice and remember · 28 December 2026 · Proposed, awaiting owner approval · [Target and current baselines](decisions.md#target-and-current-baselines) · [Current baseline](#current-baseline) · [Owner's answers](#what-the-owner-chose) · [People](#the-people) · [Their day](#their-day) · [Reactions](#how-people-treat-the-hero) · [Memory](#memory-and-word) · [Harm and law](#harm-and-the-law) · [Versions](#what-arrives-when) · [Starting values](#starting-values) · [Checks](#checks) · [Decisions needed](#decisions-for-the-owner) · [Evidence](#evidence-and-limits)

Use this file as the **target baseline** for how human characters other than the hero behave: routines and reactions in v0.4.0, answers to roof-running, mounts and boats in v0.5.0, fear and fighting in v0.6.0, law and reputation in v0.7.0. The rules hold for all of Yunchuan. The counts are for Shuangjin.

**Everyone has somewhere to be.** A resident has a name, a home, a job and people they care about. You can follow them home, find them again tomorrow and be remembered for how you behaved. Nobody exists only to fill a street.

**Respect with one eye on your hands.** Ordinary people make way for a martial artist and watch what she does next. That wariness is what makes this city part of the murim.

**What binds.** Nothing here yet. The owner gave the answers below on 28 December 2026 and asked for them to be written up as a proposal. The [vision](vision.md), [character rules](character-model-standard.md) and [city life contract](city-life-contract.md) already apply and win over this file. Numbers are trials, as under [DEC-167](decisions.md#visual-production-contract). They become requirements only when a [paired version spec](decisions.md#standing-rules) adopts them. The order of v0.4.0 and v0.5.0 is settled separately in [DEC-175](decisions.md#roadmap-order).

**Out of scope.** Animals, the [sea demons](decisions.md#the-vermillion-deep) and the hero.

## Current baseline

**No NPC exists in the game yet.** `Source/` has no NPC code, and `Config/DefaultEngine.ini` turns navigation data off. What later work can build on:

- **The city.** `L_ShuangjinCrossings` has 205 standing buildings and 8 open sheds, 343 surveyed rooms, 302 doors, 9 public squares and 79 different building uses. The data does not yet say who lives or works where.
- **The clock and weather.** `MurimCore` runs both the same way every time from a seed. A day is 36 real minutes and a season is six days.
- **The cast.** The 24 pinned [Shuangjin residents](../ArtSource/Characters/Shuangjin/README.md) are adults with a full body rig and no face rig. The [second pass](../ArtSource/Characters/ShuangjinR2/README.md) adds separate eyes and closing lids. Neither set has walked through the game.
- **Work and place.** The [micro-life study](atlas/micro-life/README.md) gives every district a job, a trace and a rhythm. [City relationships](atlas/cities/shuangjin/data/city-life.json) name eight exchanges between districts.

**There is no save system.** Until one exists, everyone forgets the hero when the game closes.

## What the owner chose

| Question | Answer |
|---|---|
| Who fills the city? | Fixed residents, plus visitors who come and go by boat or road |
| What drives a person? | A daily routine that can be interrupted and picked up again |
| How do they see a martial artist? | With wary respect |
| What do they remember? | What they saw. Word then spreads from person to person |
| Can they be harmed? | Residents can be hurt, never killed. One-off visitors can be killed. The same rule covers constables and other local fighters. Story rivals follow their story |
| Are there children? | Adults only for now |
| How do they speak? | By gesture and bearing. Short written lines arrive in v0.7.0 |
| Which games set the bar? | *Kingdom Come: Deliverance II* for daily life and witnesses, *Red Dead Redemption 2* for noticing and reacting |
| How many people? | About 250 residents and 60 visitors, all of them present when v0.4.0 ships, across the whole city |
| How alike may two be? | No two alike in one district |
| How does a short day work? | People live near their work and follow parts of the day |
| What happens at night? | The city mostly sleeps, with pockets awake |
| What if you enter a home? | They ask you to leave and remember it |
| Who gives way? | They do, unless loaded, official or frail |
| How far does news travel? | The district in a day, the city in three. Small matters fade after a season. Grave ones stay until the hero makes amends |
| Is their work real? | It is acted. Nothing depends on it |
| What ties them together? | Household, workplace and one to three friends, debts or quarrels |
| What can the hero do in v0.4.0? | Greet, follow, bump and trespass |
| What do bystanders do in a fight? | It depends on the fight and the person |
| What follows a visitor's death? | Witnesses, a body, and later someone may come |
| What gives way when the frame rate drops? | Distant detail, then the number of visitors. Never a resident |
| How alive are faces? | Everyone blinks and looks. Only those who speak get full expressions |
| How does the law learn of a crime? | Only through a witness or a trace |
| How much do days differ? | Same habits, small changes, one market day a season |

## The people

| | Resident | Visitor |
|---|---|---|
| Who | A named adult with a home in a built part of Yunchuan | A stranger with no home in any built place: boat crew, pilgrim, carter, buyer, hired blade |
| Stays | Always | From a few hours to three days, sleeping at an inn, lodge, hostel or on board |
| Comes and goes | Leaves home and returns to it | By boat or by a road that leaves the map. Never out of thin air |
| Memory | Keeps it | Carries it away on leaving |
| Harm | Hurt, never killed | Can be killed |

**A resident's record** holds a name, a home and bed, a household, a workplace and post, a kind from the [table below](#how-people-treat-the-hero), one to three ties, a daily routine, a face, build and walk, and what they know about the hero. A person without a bed, a job or a reason to be outdoors is not finished.

**Ties do work.** They decide who eats together, who covers for someone hurt and, later, who hears news first. They do not form or break by themselves.

**Time leaves them alone.** Nobody ages, is born or dies of old age.

**Faces.** The [casting check](character-model-standard.md#matched-views) rejects a repeated face in a different dye. This proposal adds that a face may return in **another district** only with a different build, hair, outfit and walk, and never in the same view.

- Split by building footprints, 250 residents come to about 11, 28, 61, 59, 52 and 40 in D1 to D6. The fullest district sets the number of faces, so residents need about 61. We have 24. A more even split would need fewer.
- Visitors walk through every district, so they need up to 20 faces of their own.
- Each resident is still a separately built and dressed figure, about 250 in all. **This is the largest piece of work in v0.4.0**, and the version waits for it.

## Their day

A day is too short for clock times. One game hour lasts 90 seconds, and walking the length of the city takes over six minutes. So routines follow **seven parts of the day**, and most people live within about 100 m of their work, a walk of about 70 seconds.

| Part | Game time | Real time | What most people do | Seen in Shuangjin |
|---|---|---|---|---|
| Dawn | 05–07 | 3 min | Rise, wash, open shutters, eat | A weaver unties breakfast bowls on the quay |
| Morning | 07–11 | 6 min | Work, first deliveries | Chests go up on the sling and over the north bridge |
| Midday | 11–13 | 3 min | Eat, sit in the shade, talk | Released carts thin out at customs |
| Afternoon | 13–18 | 7.5 min | Work, errands, a second trade | A packer cuts bindings and counts bundles |
| Dusk | 18–20 | 3 min | Pack up, sweep, light lamps, go home | A runner carries clean cups back up to the teahouse |
| Evening | 20–24 | 6 min | Eat, visit, drink. Lantern Street is at its liveliest | The packing screen is shut, and one side door stays lit |
| Night | 00–05 | 7.5 min | Sleep | Only the watch, constables, signal keeper, inns and Black-Market Den |

**Rules**

1. **Life goes on out of sight.** Where a person should be follows from the clock, the seed and what has happened to them. After six skipped hours, everyone is where their day puts them.
2. **Nobody appears, vanishes or jumps in view.** Someone the player follows walks every step.
3. **Everyone has a reason.** No walking in circles. Some lanes stay quiet, as the [micro-life study](atlas/micro-life/README.md) asks.
4. **Work is acted, and the act holds up.** If the porter is hurt, the market still has tea. But a carrier picks a load up somewhere and sets it down somewhere, and never vanishes with it.
5. **Few people cross the city.** Porters, messengers, shrine visitors and the traders in the eight exchanges do. For everyone else a long walk would eat the day.
6. **Days differ a little.** People vary when they leave, where they eat and whom they meet. The habit stays recognisable. Once a season there is a market day at the shrine.
7. **Weather moves the work.** In rain, tasks shift under the eaves or indoors and loads are covered. Snow slows walking and brings people to the fire. The [city life contract](city-life-contract.md#show-time-passing) already asks for these changes.
8. **They use the city as it is.** They open and close doors, take stairs, keep out of cart lanes, and shut a door the hero left open.

**One person, as an example.** A packer at the Canal Warehouse sleeps above a shop in the next lane. At dawn she sweeps the bench. In the morning she splits tea into small packets and saves the long bindings. At midday she eats on the water stair with a porter who owes her money. In the rain she moves one bench deeper and keeps the stair clear. At dusk she shuts the screen and goes home. On some evenings she climbs to Lantern Street instead.

### When something interrupts

The higher line wins. Afterwards the person returns to what they were doing, or joins the day where it now stands.

1. **Danger**: a drawn blade, a fight, a fall, fire
2. **The hero**: close by, in the way, greeting, trespassing
3. **Weather**
4. **Company**: a friend, a customer, a quarrel
5. **The routine**

## How people treat the hero

| Step | Starts | What the player sees |
|---|---|---|
| **Notice** | About 8 m, or 15 m if she sprints | The eyes move first, then the head |
| **Weigh up** | About 5 m | Talk drops, hands go still, a glance at her hands |
| **Give way or answer** | One second before contact, and never later than 2.5 m | A step aside. A salute returned in the person's own manner |
| **Object** | She trespasses, blocks their work or barges into them | A raised hand, a gesture towards the door, a neighbour fetched |
| **Flee or stand** | Danger, from v0.6.0 | It depends on the person |

**At most three people look at her at once.** A street that turns as one looks like a stage. The rest carry on, and a person who has just looked does not look again straight away.

The kind of person decides the manner. All 24 finished residents fit one of these.

| Kind | Finished residents | Towards the hero | Answer to a salute | In a fight, from v0.6.0 |
|---|---|---|---|---|
| **Labourers** | Porter, lighter pilot, shipwright, fish seller, dyer, pot mender, water carrier | Step aside with empty hands, hold their line under a load | A short nod | Drop the load and get clear |
| **Shopkeepers and hosts** | Tea factor, dumpling cook, guild broker, teahouse host, lantern maker, florist | Polite across the counter, slower to come out from behind it | A shallow bow | Close the shutters |
| **Officials** | Scales inspector, customs scribe, constable | Do not move aside. The constable turns square to her | A measured nod | Send for the watch. The constable steps in |
| **Fighters** | Martial instructor, caravan escort | Size her up and leave their hands free | The full salute, exactly matched | Stand by their own school or client |
| **Householders** | Orchard grower, weaver | Watch from the doorway and draw back in | A bow from the threshold | Go inside and bar the door |
| **Shrine and watch** | Shrine attendant, signal keeper, watchman | Calm. She is one more pilgrim until she misbehaves | A bow with joined palms, or a raised hand | The watch comes, the shrine shelters |
| **People of the den** | Den runner | Look for the exit and avoid her eyes | None, or a crooked grin | Disappear |
| **Visitors** | New figures | Curious or careful, by trade | By trade | Run for the boat or the road. Hired blades fight |

Within a kind, people still differ. Give each resident one habit of their own.

**Wariness is the starting point, not the end.** Each person's manner shifts with what they know. Someone she has greeted on several days greets her first. Someone she knocked down keeps a wall at their back.

**Greeting.** One key gives the fist-and-palm salute. It costs nothing, and everyone answers in their own way, even by turning away. E already opens doors, so the spec has to settle the key and which prompt wins.

**Giving way.** People step aside in time. Loaded carriers, officials and the frail keep their line, so the hero goes round. Sprinting into someone makes them stumble but never fall, and they remember it. No one may trap her in a doorway, on a stair or in a corner.

**Homes and closed shops.** Doors still open, as the [vision](vision.md#1-seamless-settlements) promises.

1. The person rises or wakes, faces the hero and gestures her out.
2. If she stays, they fetch a neighbour.
3. They remember it. Constables act on it only from v0.7.0.

Open shops, inns, shrines and the public side of offices welcome her. Upper floors above a shop are private.

## Memory and word

| Weight | Examples | How long it lasts |
|---|---|---|
| **Courtesy** | A greeting, waiting for a loaded carrier, leaving when asked | Fades after a season |
| **Small** | Barging, trespass, blocking someone's work | Fades a season after the last time |
| **Grave** | Hurting a resident, killing a visitor | Stays until the hero makes amends |

- **To remember something, a person must have seen it,** with a clear line of sight, in enough light and near enough to know her. People know her by sight. There is no disguise.
- **From v0.7.0 word spreads along ties:** the household the same evening, the workplace the next morning, the district within a day, the city within three. It weakens as it goes. A stranger who heard a story is less sure than a witness.
- **Until v0.7.0 only the witness knows.**
- **Visitors take the story home.** That is how a rival on a distant road can already have heard of her.

## Harm and the law

**Fighting back, from v0.6.0.** A formal duel draws a ring of onlookers at a safe distance. An ambush, or a blade drawn in a market, scatters them. Fellow students step in for their own, and someone runs for a constable.

**Residents are hurt, never killed.** This covers constables, students and every other local fighter. A beaten resident goes down, is helped away and stays off work for about two game days. Someone from the household or workshop covers, or the shop stays shut. The grudge outlasts the injury. No weapon, fall, fire or stray blow may kill a resident.

**Visitors can die.** Bandits, bounty hunters and hired blades arrive as visitors. The body stays until someone finds it, and then it is carried away. From v0.7.0 constables ask questions, news reaches the visitor's home, and a relative or fellow disciple may arrive some days later looking for the hero.

**The law knows only what it is told or finds, from v0.7.0.** A constable or a sect acts on what its own people saw, what a witness reported, or a body or an injured person. A witness has to get there on foot, so the hero can catch up first. With no witness and no trace, nobody blames her. Until then constables watch and arrest nobody.

## What arrives when

| Version | What people gain | Depends on |
|---|---|---|
| **v0.4.0** | All 250 residents and 60 visitors, routines, ties, weather, the first four steps of reaction, greeting, trespass, memory of what each person saw while the game runs | About 37 more resident faces, up to 20 for visitors, about 250 dressed figures, moving eyes and lids, walking and working animation, navigation data |
| **v0.5.0** | Heads turn up to a roof-runner, people clear a path for a horse, visitors arrive on moving boats | *Qinggong*, mounts, boats |
| **v0.6.0** | Fear, bystanders, fighting back, injury, death of visitors | Combat |
| **v0.7.0** | Word that spreads, constables and factions that act on it, written lines, avengers | Reputation and law |
| **Not placed** | Children, voices, companions, disguise, saving | Their own decisions |

The systems can be built and tested on the finished figures while the others are made. That is a step towards v0.4.0 and not its release.

**Until boats move in v0.5.0,** visitors by water step ashore from the covered cabin of a hull already moored at the quay.

## Starting values

**Owner** marks a number the owner chose, still proposed. **Murim** marks a number we picked to try.

| Item | Try first | Basis |
|---|---|---|
| Residents · visitors at once | 250 · 60 | Owner |
| Home to work | At most 100 m on foot for nine residents in ten | Owner, share by Murim |
| Walking pace | 1.4 m/s, 1.0 m/s under a load | Murim. The first is the hero's walk |
| Change from day to day | Leave up to 20 game minutes early or late. One stop in four differs | Murim |
| Notice · weigh up | 8 m · 5 m. Notice at 15 m when she sprints | Murim |
| Step aside | 1 s before contact and at least 2.5 m away: 2.5 m at a walk, 3.8 m at a jog, 5.9 m at a sprint | Murim, from the hero's speeds |
| People looking at once | 3 | Murim |
| Back to the task | Within 10 s of her leaving | Murim |
| Home: ask to leave · fetch a neighbour | Within 2 s · after 15 s | Murim |
| Work blocked | Wait 5 s, then gesture, then go round | Murim |
| Move out of the rain | Within 60 s of its start | Murim |
| Seeing a deed well enough to know her | 25 m by day, 10 m at night away from a lamp | Murim |
| News | District in 1 day (36 min), city in 3 days (1.8 h) | Owner |
| Small matters fade | 6 days (3.6 h) after the last one | Owner |
| Injury | 2 days (72 min) | Owner accepted our suggestion |
| Avenger arrives | 3 to 6 days after the news leaves | Murim |

## What other games teach

Labels follow the [movement baseline](movement-baseline.md#what-phantom-blade-zero-does). **Official** is a developer speaking or writing, even when another site quotes them. **Reported** is a journalist, guide or fan wiki. We played neither game for this study.

| Lesson | Evidence |
|---|---|
| A large cast can keep its routines out of sight | *Kingdom Come: Deliverance II* has "nearly 2400" people, about half in one city, doing "their daily routines and reacting to player actions even when the player is long gone". It needed new levels of detail for the simulation. Official · [GDC Vault summary][gdc] |
| Meals, errands and evenings make a routine, not just work | They "eat their breakfast with others, leave for their particular work, perhaps shop a bit, chill down in the evening in a pub or on a walk". Official, quoted by [Wccftech][kcdr] |
| Interruptions give a routine meaning | People "interrupt their agenda when they unexpectedly see a street brawl" and change it after violence or theft nearby. Official, quoted by [Wccftech][kcdr] |
| Witnesses make crime a story | Civilians can report the hero and start an investigation. Each town and faction keeps its own opinion. Reported · [The Escapist][esc] |
| A witness on the way to report is a chance to act | In *Red Dead Redemption 2* a marker shows whether a witness knows who you are, and you can stop them before they report. Reported · [fan wiki][rdw] |
| One simple greeting goes far | Approaching someone usually offers "greet or antagonize", and a greeting often brings "a friendly hello". Reported · [Kotaku][kot] |
| Options without a weapon matter | "You can interact with them in a variety of ways without ever drawing a gun." Official, quoted by [Wccftech][rdi] |
| Fixed stares and repeated faces are noticed | Some *Phantom Blade Zero* players report both among townspeople. Reported, uncommon · [character baseline](character-baseline.md) |

**Where Murim differs.** We leave out the insult until fighting exists to answer it. News travels person to person in place of one town-wide score. Our city is far smaller and holds a fifth of the people, so each one can have a proper face.

## Checks

Verify with automated unit and integration tests under [PROC-002](decisions.md#standing-rules), and give each a test ID in the version spec. [DEC-171](decisions.md#automated-playtests-retired) still applies: no packaged playtest is a release gate.

| Check | Pass when | From |
|---|---|---|
| A complete life | Every resident has a name, bed, household, workplace, kind, one to three ties and a walkable way between all of them | v0.4.0 |
| Same place either way | With the same seed and no interruption, each resident is in the same place at a given time whether the hours were played or skipped | v0.4.0 |
| No popping | On recorded walks through every district, no one appears, vanishes or jumps while visible | v0.4.0 |
| Follow anyone | Two residents per district, followed from dawn to dawn, never loop on the spot, get stuck, lose a load or walk through a wall | v0.4.0 |
| Near home | Nine residents in ten live within 100 m of work along a walkable route | v0.4.0 |
| No lookalikes | In no part of any day do two people with the same face share a district. Neighbours differ in two large features | v0.4.0 |
| Reaction steps | Each step starts within 10% of its distance at a walk, jog and sprint. Never more than three people look at once | v0.4.0 |
| Free passage | The hero crosses every square and the narrowest lanes at each gait at the busiest time. Only loaded, official or frail people slow her, and nobody can trap her | v0.4.0 |
| Interrupt and resume | After each kind of interruption the person is back in their day within the set time | v0.4.0 |
| Weather | One minute after rain starts, nobody without a wet-weather task stands in it | v0.4.0 |
| Night | After midnight only the listed kinds are awake, unless something woke them | v0.4.0 |
| Homes | In one room of each type, by day and night, the three steps follow in order. Open shops never object | v0.4.0 |
| Under strain | Reducing load changes distant detail first and visitors next. The number of residents never changes | v0.4.0 |
| Bodies and faces | Each figure passes the [character standard](character-model-standard.md) while walking, turning, working and looking, without foot slide | v0.4.0 |
| Residents survive | Across thousands of random fights, falls and hazards, no resident dies | v0.6.0 |
| No mind reading | Across thousands of random deeds, no constable or faction acts without a witness or a trace | v0.7.0 |

Mark the last two **DEFERRED** until their version and name combat and law as the dependencies.

## For the technical spec

The product rules above leave these to the Software Architect.

- **Where the rules live.** [PROC-005/006](decisions.md#standing-rules) puts deterministic simulation in `MurimCore` and gameplay in `MurimGame`. Working out who should be where fits the first. Walking, looking and doors fit the second.
- **Navigation.** It is switched off today. It has to cover rooms, stairs, bridges and doors in all six districts.
- **Levels of detail for behaviour,** in the order the owner set, without breaking the no-popping rule.
- **City data.** Homes, beds, posts and work points need records checked against the survey. The [activity schema](city-life-contract.md#one-connected-activity-per-zone) already holds working and waiting points for a zone.
- **Beds for everyone.** Check that the rooms hold 250 residents near their work and 60 visitors in inns and lodges. If not, the counts or the 100 m rule go back to the owner.
- **Saving.** Keep each person's memory in a form a later save system can store.

## Decisions for the owner

1. **Approve this framework as a standing decision?** Until then nothing here binds.
2. **When does a visitor become a resident?** Someone from Lantern Ward is a one-off stranger today. Once that town is built, they have a home there. Recommended: from then on they are residents and can no longer be killed.
3. **Does the close-up face rule cover passers-by?** The [character standard](character-model-standard.md#matched-views) asks for a full acting clip from anyone framed nearer than 2 m. In a small room the camera can come that close to anybody. You asked for full expressions only on those who speak. Recommended: apply the rule to deliberate close-ups and give everyone else blinking and looking.
4. **What counts as making amends?** Recommended: decide in the v0.7.0 spec, with a deed for the person wronged and not only a payment.
5. **Can good deeds become known too?** Recommended: yes, in the same way and at the same speed.
6. **When does saving arrive?** Memory means little without it. Recommended: before v0.7.0 at the latest.
7. **Children, voices, companions and disguise.** Open on purpose. Children would never be harmed if they are ever added.

## Evidence and limits

**The owner's answers** come from four rounds of questions on 28 December 2026. On two points the owner went against our suggestion. We proposed goods that really move, and the owner chose acted work. We proposed starting with the market island and about 100 people, and the owner chose the whole city and all 250.

**City figures** come from `Content/Data/Crossings/` and `Content/Data/ClockConfig.json`. The split of residents by district follows building footprints alone. D1 has nine footprints and the busiest quay, so the spec should move people to where the work is. Walking times assume 1.4 m/s in a straight line, and real routes are longer.

**Other games.** We read public pages on 28 December 2026. For the GDC talk we could read only the summary. The *Kingdom Come* routine quotes reached us through Wccftech, because the original interview would not load. We found no readable official source on how *Red Dead Redemption 2* handles routines or memory. Its witness rules rest on one fan wiki.

**Not known.** What 310 people cost in frame time, whether the second-pass eyes and lids work in Unreal, and whether 100 m between home and work is possible in every district.

**Best next step.** Put the finished residents of one lane through a full day with neutral animation, and follow one of them home. That tests whether routines, doors and reactions feel like a life before 250 figures depend on it.

Follow [ART-RULE-003](decisions.md#art-sourcing-rules). Study behaviour and intent. Never copy another game's characters, writing, animation or code.

[gdc]: https://gdcvault.com/play/1035718/Supporting-Thousands-of-NPCs-in
[kcdr]: https://wccftech.com/kingdom-come-deliverance-2-dev-talks-about-dynamic-npc-routines-and-emergent-storytelling-for-side-quests/
[esc]: https://www.escapistmagazine.com/how-crime-and-punishment-work-in-kingdom-come-deliverance-2/
[rdw]: https://www.rdr2.org/wiki/wanted-system/
[rdi]: https://wccftech.com/rockstar-explains-npc-interaction-rdr2/
[kot]: https://kotaku.com/being-naughty-and-nice-in-red-dead-redemption-2-1830044669
