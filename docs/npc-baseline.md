# NPC baseline

**Target baseline** · How the people of Yunchuan live, notice and remember · 28 December 2026 · Proposed, awaiting owner approval · [Target and current baselines](decisions.md#target-and-current-baselines) · [Current baseline](#current-baseline) · [Owner's answers](#what-the-owner-chose) · [People](#the-people) · [Their day](#their-day) · [Reactions](#how-people-treat-the-hero) · [Memory](#memory-and-word) · [Harm and law](#harm-and-the-law) · [Versions](#what-arrives-when) · [Starting values](#starting-values) · [Checks](#checks) · [Decisions needed](#decisions-for-the-owner) · [Evidence](#evidence-and-limits)

Use this file as the **target baseline** for how human characters other than the hero behave: routines and reactions in v0.4.0, answers to roof-running, mounts and boats in v0.5.0, fear and fighting in v0.6.0, law and reputation in v0.7.0. The rules hold for all of Yunchuan. The counts are for Shuangjin.

**Everyone has somewhere to be.** A resident has a name, a home, a job and people they care about. You can follow them home, find them again tomorrow and be remembered for how you behaved. Nobody exists only to fill a street.

**Respect with one eye on your hands.** Ordinary people make way for a martial artist and watch what she does next. That wariness is what makes this city part of the murim.

**What binds.** The [first residents spec](specs/v0.4.0.md#what-this-slice-settles) adopts the checks it names for attention, the daily model, walking, everyday movements, permanent looks and one live lane. The rest remains proposed. The owner gave the answers below on 28 December 2026 and asked for them to be written up as a proposal. These already apply and win over this file: the [vision](vision.md), [Dark wuxia](decisions.md#character-direction) for every human character ([DEC-169](decisions.md#character-direction)), the [art guide on people](art-direction.md#8-people-characters-and-faction-identity), the [character model minimum](character-model-standard.md) and the [city life contract](city-life-contract.md). Numbers are trials, as under [DEC-167](decisions.md#visual-production-contract). They become requirements only when a [paired version spec](decisions.md#standing-rules) adopts them. The order of v0.4.0 and v0.5.0 is settled separately in [DEC-175](decisions.md#roadmap-order).

**Out of scope.** Story characters and rivals, which the owner is not adding, animals, the [sea demons](decisions.md#the-vermillion-deep) and the hero. Under [DEC-179](decisions.md#cultivation-systems-expansion) (extending [DEC-178](decisions.md#cultivation-baseline)), P2-2 autonomous cultivation is **confirmed** for a small named circle of Shuangjin residents progressing on identical rules, alongside active rank sensing and rank concealment (which leaves identity visible, distinct from undecided identity disguises; see [cultivation world and NPCs](cultivation/world-presentation-and-npcs.md) and the [cultivation charter](cultivation-baseline.md#domains-duels-witnesses-and-npc-cultivators)). Implementing that behavior remains a P2-2 extension once paired P2-2 specs adopt it; dedicated rivals, identity disguises and NPC-to-NPC rumors about other NPCs remain outside both guides.

## Current baseline

**Working state in v0.4.0.** Editor-verified, unpacked. There is no locked behaviour baseline yet. The [24 second-pass residents](specs/v0.4.0.md#where-they-stand) stand, breathe, blink and look in the game. On request they can [walk through the six districts](specs/v0.4.0-technical-spec.md#8-walking-to-a-destination), use stairs and doors and cross cart lanes. They have their [everyday movements](specs/v0.4.0-technical-spec.md#9-everyday-movements): loaded, frail and snow walks, sitting, eating, sleeping, work, doors, giving way, stumbling, gestures and a salute for each kind of person. These are built and tested in the editor and are the working baseline for how the 24 move. The owner has not yet approved their look. Known faults are in the [tech debt](tech-debt.md). On the [east terrace](specs/v0.4.0.md#one-live-lane), two originals and three permanent copies now follow daily stops on foot. The [lane record](reviews/v0.4.0-lane/README.md) covers the checks and frame cost. Other lanes keep the standing cast. The city uses its own measured routes with engine navigation generation still off.

- **The city.** `L_ShuangjinCrossings` has 205 standing buildings and 8 open sheds, 302 doors, 9 public squares and 79 different building uses. The game data holds 343 storeys, and the [district census](specs/v0.2.21.md#district-census) counts 1,067 rooms and spaces in them. A first [data set](../tools/shuangjin/population/README.md) says who lives and works where and how each of the 250 spends the day. `MurimCore` can tell from it [where everybody is](specs/v0.4.0-technical-spec.md#7-where-everybody-is) at any time. The five workers on the east terrace use this schedule for their own leaving times and local errands.
- **The clock and weather.** `MurimCore` runs both the same way every time from a seed. A day is 36 real minutes and a season is six days.
- **The cast.** The 24 pinned [Shuangjin residents](../ArtSource/Characters/Shuangjin/README.md) are adults with a full body rig and no face rig, so they cannot blink or look. A [second pass](../ArtSource/Characters/ShuangjinR2/README.md) of the same 24 is built, with separate eyes, closing lids, teeth, a tongue and 51 face shapes each. All 24 have walked in a separate [Unreal lab](../ArtSource/Characters/ShuangjinR2/HANDOFF.md#unreal) with fixed lighting, and twelve (`03`, `05`, `06`, `08`, `13`, `15`, `18`, `19`, `20`, `21`, `22` and `24`) received further refinements with matched UE 5.8.4 lab captures and three-reader independent readings ([REFINEMENT.md](../ArtSource/Characters/ShuangjinR2/REFINEMENT.md); see also the [28 December facial detail review](reviews/shuangjin-faces/README.md)). The owner approved the standing cast at `44bfa58c8` under [DEC-180](decisions.md#character-direction). The [city review](reviews/v0.4.0-residents/README.md) records the exceptions and limits of that approval. The [walking tests](specs/v0.4.0-technical-spec.md#test-plan) exercise the in-game actors.
- **Work and place.** The [micro-life study](atlas/micro-life/README.md) gives every district a job, a trace and a rhythm. [City relationships](atlas/cities/shuangjin/data/city-life.json) name eight exchanges between districts.

**There is no save system.** Until one exists, everyone forgets the hero when the game closes.

## What the owner chose

| Question | Answer |
|---|---|
| Who fills the city? | Fixed residents, plus visitors who come and go by boat or road |
| What drives a person? | A daily routine that can be interrupted and picked up again |
| How do they see a martial artist? | With wary respect |
| What do they remember? | What they saw. Word then spreads from person to person |
| Can they be harmed? | "I'm thinking that residents can be hurt, never killed. While visitors who are one-off can be killed." For fighters the owner then chose one rule for everyone: whoever lives in Yunchuan is beaten and not killed, constables and students included. Bandits, bounty hunters and hired blades arrive as visitors, so they can die |
| Are there children? | Adults only for now |
| How do they speak? | By gesture and bearing. Short written lines arrive in v0.7.0 |
| Which games set the bar? | *Kingdom Come: Deliverance II* for daily life and witnesses, *Red Dead Redemption 2* for noticing and reacting |
| How many people? | About 250 residents and 60 visitors, all of them present when v0.4.0 ships, across the whole city |
| How alike may two be? | The 24 people we have are reused in other colours and with other small changes, so no new faces are needed. This replaces an earlier answer, no two alike in one district |
| How does a short day work? | People live near their work and follow parts of the day |
| What happens at night? | The city mostly sleeps, with pockets awake |
| What if you enter a home? | They ask you to leave, fetch a neighbour if you stay, and remember it. Constables act on it only from v0.7.0 |
| Who gives way? | They do, unless loaded, official or frail. Sprinting into someone makes them stumble, and they remember it |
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
| Who | A named adult with a settled life here: a home, a job and people they know | A one-off stranger passing through: pilgrim, carter, buyer, boat hand, bandit, bounty hunter, hired blade |
| Stays | For good | From a few hours to three days, sleeping at an inn, lodge, hostel or on board |
| Comes and goes | Leaves home and returns to it | By boat or by a road that leaves the map. Never out of thin air |
| Memory | Keeps it | Carries it away on leaving |
| Harm | Hurt, never killed | Can be killed |

What decides is **whether someone is settled or passing through once**, never whether we have built their town yet. Yunchuan is the whole [human continent](vision.md#the-world-of-yunchuan), so most strangers live somewhere in it too. Where exactly to draw the line is [decision 2](#decisions-for-the-owner).

**A resident's record** holds a name, a home and bed, a household, a workplace and post, a kind from the [table below](#how-people-treat-the-hero), one to three ties, a daily routine, one of the 24 models with its own colours, build and walk, whether they are frail, and what they know about the hero. Frailty has to show in a stick, a bent back or a slow step, so the player knows who will not step aside. A person without a bed, a job or a reason to be outdoors is not finished.

**Ties do work.** They decide who eats together, who covers for someone hurt and, later, who hears news first. They do not form or break by themselves.

**Time leaves them alone.** Nobody ages, is born or dies of old age.

**Faces.** The city is filled from the **24 people we already have**, in varied colours, and no new faces are made ([DEC-176](decisions.md#character-direction)). The [look catalogue](specs/v0.4.0-technical-spec.md#10-permanent-looks) gives the 250 residents and 60 visitor slots fixed appearances. The three striking models each occur four times, the others 14 or 15 times. The [east terrace trial](reviews/v0.4.0-lane/README.md) adds three permanent copies to the original 24. The [look review](reviews/v0.4.0-looks/README.md) remains open.

| What varies | How |
|---|---|
| Cloth | Other dyes for each garment, matte and dark, with one large colour and one or two small accents, as [Dark wuxia](decisions.md#character-direction) asks |
| Hair and skin | Black, brown or greying hair, and skin a little more or less weathered |
| Wear | Cleaner, dustier, more faded or more mended |
| What they carry | Other tools and loads, or none |
| Body and manner | Slightly taller or shorter, with another walk, stance and habit |

**Colour does not change a face or an outline,** so it matters just as much where people stand. We propose four rules:

1. **Copies never belong together.** No household, work shift or group has two people from the same model. Constables and watchmen have only one uniformed model each, so each post sends them out one at a time.
2. **Copies keep their distance,** at least 20 m where the hero can see both. In D3, the fullest district, each model appears two or three times. Once more than 24 people are in view, somebody has to repeat.
3. **Striking people repeat least.** Everyone remembers the pilot's reed cape, the shrine attendant's gold crown and the watchman's scaled armour. Use each about four times, which leaves about 14 for each of the others.
4. **A person never changes their look.** Colours, place and habit stay the same, so the player can tell the packer by the canal from the one on the terraces.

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
5. **Few people cross the city.** Porters, messengers, shrine visitors and the people in the eight exchanges do, such as the dock shift that walks down from D5 to the wharves in D1. For everyone else a long walk would eat the day.
6. **Days differ a little.** People vary when they leave, where they eat and whom they meet. The habit stays recognisable. Once a season there is a market day at the shrine.
7. **Weather moves the work.** In rain, tasks shift under the eaves or indoors and loads are covered. Snow slows walking and brings people to the fire. The [city life contract](city-life-contract.md#show-time-passing) already asks every place to respond to rain and snow. These responses are our proposal.
8. **They use the city as it is.** They open and close doors, take stairs, keep out of cart lanes, and shut a door the hero left open.

**One person, as an example.** A packer at the Canal Warehouse sleeps above a shop in the next lane. At dawn she sweeps the bench. In the morning she splits tea into small packets and saves the long bindings. At midday she eats on the water stair with a porter who owes her money. In the rain she moves one bench deeper and keeps the stair clear. At dusk she shuts the screen and goes home. On some evenings she climbs to Lantern Street instead.

### When something interrupts

The higher line wins. Afterwards the person returns to what they were doing, or joins the day where it now stands.

1. **Danger**, from v0.6.0: a drawn blade, a fight, a fall, fire
2. **The hero**: close by, in the way, greeting, trespassing
3. **Weather**
4. **Company**: a friend, a customer, a quarrel
5. **The routine**

## How people treat the hero

| Step | Starts | What the player sees |
|---|---|---|
| **Notice** | About 8 m | The eyes move first, then the head |
| **Weigh up** | About 5 m | Talk drops, hands go still, a glance at her hands |
| **Give way or answer** | About 2.5 m | A step aside. A salute returned in the person's own manner |
| **Object** | She trespasses, blocks their work or barges into them, at any distance | A raised hand, a gesture towards the door, a neighbour fetched |
| **Flee or stand** | Danger, from v0.6.0 | It depends on the person |

**At most three people look at her at once.** A street that turns as one looks like a stage. The nearest three with a clear view and no load are the ones who notice and weigh her up. The rest carry on, and a person who has just looked does not look again straight away. Giving way, answering and objecting are for everyone.

**When she runs, it all comes sooner.** People need about a second to get clear. Someone standing still steps aside at 3.8 m from a jog and 5.9 m from a sprint, and sooner if they are walking towards her. A sprint is noticed at 15 m. **Whenever giving way comes first, weighing her up falls away.** That happens at every sprint, and at a jog when the other person is walking towards her at normal walking speed, because the gap then closes at 5.2 m a second (in snow a 1.1 m/s walker closes at 4.9 m a second, so weighing up still comes first).

The kind of person decides the manner. All 24 finished residents fit one of these.

| Kind | Finished residents | Towards the hero | Answer to a salute | In a fight, from v0.6.0 |
|---|---|---|---|---|
| **Labourers** | Porter, lighter pilot, shipwright, fish seller, dyer, pot mender, water carrier | Step aside with empty hands, hold their line under a load | A short nod | Drop the load and get clear |
| **Shopkeepers and hosts** | Tea factor, dumpling cook, guild broker, teahouse host, lantern maker, florist | Polite across the counter, slower to come out from behind it | A shallow bow | Close the shutters |
| **Officials** | Scales inspector, customs scribe, constable | Do not move aside. The constable turns square to her | A measured nod | Send for the watch. The constable parts the fighters and arrests nobody before v0.7.0 |
| **Fighters** | Martial instructor, caravan escort | Size her up and leave their hands free | The full salute, exactly matched | Stand by their own school or client |
| **Householders** | Orchard grower, weaver | Watch from the doorway and draw back in | A bow from the threshold | Go inside and bar the door until it is over |
| **Shrine and watch** | Shrine attendant, signal keeper, watchman | Calm. She is one more pilgrim until she misbehaves | A bow with joined palms, or a raised hand | The watch comes, the shrine shelters |
| **People of the den** | Den runner | Look for the exit and avoid her eyes | None, or a crooked grin | Disappear |
| **Visitors** | Variants of the 24, by trade | Curious or careful, by trade | By trade | Run for the boat or the road. Hired blades fight |

Within a kind, people still differ. Give each resident one habit of their own.

**Wariness is the starting point, not the end.** Each person's manner shifts with what they know. Someone she has greeted on three days greets her first. Someone she knocked down keeps a wall at their back.

**Greeting.** One key gives the fist-and-palm salute. It costs nothing, and everyone answers in their own way, even by turning away. E already opens doors, so the spec has to settle the key and which prompt wins.

**Giving way.** People step aside in time. Loaded carriers, officials and the frail keep their line, so the hero goes round. Sprinting into someone makes them stumble but never fall, and they remember it. No one may trap her in a doorway, on a stair or in a corner.

**Homes and closed shops.** Doors still open, as the [vision](vision.md#1-seamless-settlements) promises. The one exception is a door barred during a fight, from v0.6.0.

1. The person rises or wakes, faces the hero and gestures her out.
2. If she stays, they fetch a neighbour. At night they wake one. If nobody is near, they stand by the open door and keep gesturing.
3. They remember it. Constables act on it only from v0.7.0.

**An empty home stays silent.** Nobody knows she was there unless someone sees her go in, finds her inside or sees her leave.

**Where she is welcome:** open shops, inns, shrines and the public side of offices. Upper floors above a shop are private, and a shop is private once it has shut.

## Memory and word

| Weight | Examples | How long it lasts |
|---|---|---|
| **Courtesy** | A greeting, waiting for a loaded carrier, leaving when asked | Fades after a season |
| **Small** | Barging, trespass, blocking someone's work | Fades a season after the last time |
| **Grave** | Hurting a resident, killing a visitor | Stays until the hero makes amends |

**Seen and heard are two different things.**

- **Seen.** A witness needs a clear line of sight, enough light and to be near enough to know her. People know her by sight, and nothing is planned that would hide her. Until v0.7.0 this is the only way to know anything about her.
- **Heard, from v0.7.0.** Word spreads along ties: the household the same evening, the workplace the next morning, the district within a day, the city within three. A person keeps who told them and is less sure than a witness. The story weakens as it goes.
- **Visitors take the story home, from v0.7.0.** That is how a stranger on a distant road can already have heard of her.

## Harm and the law

**Fighting back, from v0.6.0.** A formal duel draws a ring of onlookers at a safe distance. An ambush, or a blade drawn in a market, scatters them. Fellow students step in for their own, and someone runs for a constable.

**Residents are hurt, never killed.** This covers constables, students and everyone else with a settled life here. A beaten resident goes down, is helped away and stays off work for about two game days. Someone from the household or workshop covers, or the shop stays shut. The grudge outlasts the injury. No weapon, fall, fire or stray blow may kill a resident.

**Visitors can die.** Bandits, bounty hunters and hired blades arrive as visitors. The body stays until someone finds it, and then it is carried away. From v0.7.0 constables ask questions, news reaches the visitor's home, and a relative or fellow disciple may arrive some days later looking for the hero.

**The law knows only what it is told or finds, from v0.7.0.** A constable or a sect acts on what its own people saw, what a witness reported, or a body or an injured person. A witness has to get there on foot, so the hero can catch up first. With no witness and no trace, nobody blames her. Until then constables watch, may part a fight in v0.6.0, and arrest nobody.

## What arrives when

| Version | What people gain | Depends on |
|---|---|---|
| **v0.4.0** | All 250 residents and 60 visitors, routines, ties, weather, the first four steps of reaction, greeting, trespass, memory of what each person saw while the game runs | Colour variants of the 24 models for 310 people, moving eyes and lids, both tested under the city's lighting and independently reviewed, walking and working animation, navigation data |
| **v0.5.0** | Heads turn up to a roof-runner, people clear a path for a horse, visitors arrive on moving boats | *Qinggong*, mounts, boats |
| **v0.6.0** | Fear, bystanders, fighting back, injury, death of visitors | Combat |
| **v0.7.0** | Word that spreads, constables and factions that act on it, written lines, avengers | Reputation and law |
| **Not placed** | Children, voices, companions, disguise, saving | Their own decisions |

The systems can be built and tested on the 24 as they are while the variants are made. That is a step towards v0.4.0 and not its release.

**Until boats move in v0.5.0,** visitors by water step ashore from the covered cabin of a hull already moored at the quay.

## Starting values

**Owner** marks a number the owner chose, still proposed. **Accepted** marks one we suggested and the owner confirmed, or saw and did not object to. **Murim** marks a number we picked to try.

| Item | Try first | Basis |
|---|---|---|
| Residents · visitors at once | 250 · 60 | Owner |
| People per model | About 13. About 4 for the three most striking and 14 for the others | Murim |
| Distance between copies in view | At least 20 m | Murim |
| Change in height | Up to 3% either way | Murim |
| Home to work | At most 100 m on foot for nine residents in ten | Accepted. The share is Murim |
| Walking pace | 1.4 m/s, 1.0 m/s under a load | Murim. The first is the hero's walk |
| Change from day to day | Leave up to 20 game minutes early or late. One stop in four differs | Murim |
| Notice · weigh up · give way | 8 m · 5 m · 2.5 m | Accepted |
| The same at a sprint | 15 m · skipped · 5.9 m | Murim, from the hero's speed |
| Give way at a jog | 3.8 m | Murim, from the hero's speed |
| Give way when both are moving | 1 s before contact at their closing speed, and at least 2.5 m. At a jog towards a walker at normal walking speed that is 5.2 m (4.9 m in snow) | Murim |
| People looking at once | 3 | Accepted |
| Back to the task | Within 10 s of her leaving, or 60 s of the rain ending | Murim |
| Greets her first | After greetings on 3 days, until they fade | Murim |
| Home: ask to leave · fetch a neighbour | Within 2 s, or 5 s if asleep · after 15 s | Murim |
| Work blocked | Wait 5 s, then gesture, then go round | Murim |
| Move out of the rain | Within 60 s of its start | Murim |
| Walking in snow | 1.1 m/s, 0.8 m/s under a load | Murim |
| A visitor's stay | 3 game hours to 3 days | Murim |
| Seeing a deed well enough to know her | 25 m by day, 10 m at night away from a lamp | Murim |
| News | District in 1 day (36 min), city in 3 days (1.8 h) | Owner |
| Small matters fade | 6 days (3.6 h) after the last one | Owner |
| Injury | 2 days (72 min) | Accepted |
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

**Where Murim differs.** We leave out the insult until fighting exists to answer it. News travels person to person in place of one town-wide score. Our city holds about a quarter as many people as theirs, visitors included, so each one can have a name, a home and a habit of their own, even where faces repeat.

## Checks

Verify with automated unit and integration tests under [PROC-002](decisions.md#standing-rules), and give each a test ID in the version spec. [DEC-171](decisions.md#automated-playtests-retired) still applies: no packaged playtest is a release gate.

### For v0.4.0

| Check | Pass when |
|---|---|
| A complete life | Every resident has a name, bed, household, workplace, kind, one to three ties and a walkable way between all of them |
| Same place either way | With the same seed and no interruption, each resident is in the same place at a given time whether the hours were played or skipped |
| No popping | On recorded walks through every district, no one appears, vanishes or jumps while visible |
| Follow anyone | Two residents per district, followed from dawn to dawn, never loop on the spot, get stuck, lose a load or walk through a wall |
| Visitors come and go | Every visitor arrives and leaves by a hull or a road, has somewhere to sleep, stays within the set limits and takes their memory along |
| Near home | Nine residents in ten live within 100 m of work along a walkable route |
| Days differ | Over one season no resident lives two identical days, about three stops in four stay the same, and there is exactly one market day |
| Copies apart | No two people share both model and colours. No household, work shift or group has two people from one model. Sampled over a whole season, copies are never within 20 m of each other while 24 or fewer people are in view. Everyone keeps the same look all season |
| Reaction steps | Noticing and weighing up (measured for the people chosen to look, never more than three at once) and giving way (measured for everyone who should) start within 10% of the [set distances](#starting-values), against people standing still and people walking towards her, at a walk, a jog and a sprint. Weighing up is skipped whenever giving way comes first |
| Free passage | The hero crosses every square and the narrowest lanes at each gait at the busiest time. Everyone who should give way does so in time. Only loaded, official or frail people slow her, and nobody can trap her |
| Greeting | Each kind returns its own answer. After greetings on three days a person greets her first |
| Bumping | Sprinting into any kind of person makes them stumble and never fall, and they remember it |
| Memory | Only people with a clear view, within the set distance and light, remember a deed. Courtesy and small matters are gone six days after the last one. Nobody else's manner changes |
| What wins | When two interruptions meet, the higher one wins. Afterwards the person is back in their day within the set time |
| Weather | One minute after rain starts, nobody without a wet-weather task stands in it. In snow people walk slower and outdoor pauses move to a fire or indoors |
| Doors and lanes | People close the doors they open and any the hero left open. They enter a cart lane only to cross it |
| Night | After midnight only the roles and places listed under [Night](#their-day) are awake, unless something woke someone |
| Homes | In an occupied home and a home above a shop, by day and night, and in a shop after closing, the three steps follow in order. With no neighbour near, the person keeps gesturing at the open door. An empty home gives no reaction. Open shops, inns, shrines and public offices never object |
| Under strain | Reducing load changes distant detail first and visitors next. The number of residents never changes |
| Moving bodies | Feet do not slide, lids close fully, and both eyes meet at one point while people walk, turn, work and look |

**What tests cannot judge.** Every model and every kind of colour variant must pass the [character model minimum](character-model-standard.md), including the [raised floor](character-model-standard.md#raised-floor), and an independent review under [PROC-004](decisions.md#standing-rules). Show a busy street to someone who does not know about the reuse and ask who appears twice. People also change streets that were reviewed empty. Judge each district with its people in it against the [city life contract](city-life-contract.md) and [DEC-167](decisions.md#visual-production-contract), at both [presets](decisions.md#performance-requirements), and keep the protected routes at least as good as they were.

### For later versions

Mark these **DEFERRED** in earlier specs and name what they wait for.

| Check | Pass when | From | Waits for |
|---|---|---|---|
| Heads and paths | People look up at a roof-runner and clear a path for a horse. Visitors arrive on hulls that move | v0.5.0 | *Qinggong*, mounts, boats |
| Danger comes first | A fight or a drawn blade overrides everything else a person is doing | v0.6.0 | Combat |
| Bystanders | A formal duel gathers a ring, an ambush scatters the street, and each kind acts as its table row says | v0.6.0 | Combat |
| Residents survive | Across thousands of random fights, falls and hazards, no resident dies | v0.6.0 | Combat |
| Hurt and healing | A beaten resident is away from work for two days, someone covers or the shop stays shut, and the grudge remains afterwards | v0.6.0 | Combat |
| A body is found | A dead visitor stays until someone finds the body and is then carried away | v0.6.0 | Combat |
| Grave matters last | A resident still remembers a grave deed after several seasons, played or skipped. From v0.7.0 only making amends ends it | v0.6.0 | Combat, then [decision 5](#decisions-for-the-owner) |
| Word travels | News passes only between people who meet, crosses a district in a day and the city in three, and leaves the hearer less sure than the witness | v0.7.0 | Reputation |
| No mind reading | Across thousands of random deeds, no constable or faction acts without a witness or a trace | v0.7.0 | Law |

## For the technical spec

The product rules above leave these to the Software Architect.

- **Where the rules live.** [PROC-005/006](decisions.md#standing-rules) puts deterministic simulation in `MurimCore` and gameplay in `MurimGame`. Working out who should be where fits the first. Walking, looking and doors fit the second.
- **Navigation.** The editor measures the city's floors and clearances for the [resident footpaths](specs/v0.4.0-technical-spec.md#8-walking-to-a-destination). The game uses these paths in all six districts. Unreal's automatic navigation generation stays off.
- **Levels of detail for behaviour,** in the order the owner set, without breaking the no-popping rule.
- **City data.** Homes, beds, posts and work points need records checked against the survey. The [activity schema](city-life-contract.md#one-connected-activity-per-zone) already holds working and waiting points for a zone.
- **Beds for everyone.** Checked in the [resident data](../tools/shuangjin/population/README.md#beds). The furnished rooms hold 373 beds for 310 people, and nine residents in ten live within 100 m of work. The wharves have one bed for 20 workers, so most dock hands walk further.
- **Colour variants.** [ART-050](specs/v0.4.0.md#art-050) adds separate weights for painted and woven garments. A lighter load removes only a tested assembly. Keep the hats, the contents of the fish seller's creel and anything gripped in a hand. See the [review](reviews/v0.4.0-looks/README.md) for the city readings and their limits.
- **Visitor looks.** Decide how long a model in one set of colours rests before it returns as a new stranger.
- **Saving.** Keep each person's memory in a form a later save system can store.

## Decisions for the owner

1. **Approve this framework as a standing decision?** Until then nothing here binds.
2. **Who exactly cannot be killed?** Two of your answers pull apart. You said one-off visitors can be killed. You also chose a rule that protects anyone who lives in Yunchuan, and Yunchuan is the whole human continent. Taken literally, nearly every visitor would be safe, and fewer deaths could bring a relative looking for the hero. Recommended: protect everyone with a resident's record, and give a record to any visitor who is meant to come back. A one-off stranger can be killed, even with family somewhere in Yunchuan. The alternative protects every traveller known to live in Yunchuan, so that only bandits, bounty hunters and hired blades can die.
3. **Which set of the 24 carries v0.4.0?** The pinned set cannot blink and is harder to recolour. Recommended: the second pass, after a test in the game under the city's own lighting, an independent review and your decision on its [open exceptions](../ArtSource/Characters/ShuangjinR2/README.md#not-approved-yet).
4. **Does the acting-clip rule cover passers-by?** The [character standard](character-model-standard.md#matched-views) asks for a full acting clip from anyone who speaks, fights in close-up or is framed nearer than 2 m. In a small room the camera can come that close to anybody. You asked for full expressions only on those who speak. Recommended: keep the rule for speakers and for deliberate close-ups, fights included, and ask everyone else only to blink and look. Jaw, teeth and tongue stay required on every model by the raised floor.
5. **What counts as making amends?** Recommended: decide in the v0.7.0 spec, with a deed for the person wronged and not only a payment.
6. **Can good deeds become known too?** Recommended: yes, in the same way and at the same speed.
7. **When does saving arrive?** Memory means little without it. Recommended: before v0.7.0 at the latest.
8. **Children, voices, companions and disguise.** Open on purpose. Children would never be harmed if they are ever added. No version plans a disguise.

## Evidence and limits

**The owner's answers** come from four rounds of questions on 28 December 2026. At the end the owner also confirmed a summary with the reaction distances, the order of interruptions, about 100 m between home and work and no ageing. Two days off work after an injury was a default the owner saw and did not object to. We described disguise once as ruled out and once as open, so it stays open here. Later that day the owner replaced the rule of no two alike in one district, which needed at least 61 resident faces, with reuse of the 24. On two points the owner went against our suggestion. We proposed goods that really move, and the owner chose acted work. We proposed starting with the market island and about 100 people, and the owner chose the whole city and all 250.

**City figures** come from `Content/Data/Crossings/` and `Content/Data/ClockConfig.json`. The split of residents by district follows building footprints alone. D1 has one standing building, eight sheds and the busiest quay, so many of its workers will have to live next door in D2 or up in D5. Walking times assume 1.4 m/s in a straight line, and real routes are longer.

**Other games.** We read public pages on 28 December 2026. For the GDC talk we could read only the summary. The *Kingdom Come* routine quotes reached us through Wccftech, because the original interview would not load. We found no readable official source on how *Red Dead Redemption 2* handles routines or memory. Its witness rules rest on one fan wiki.

**Not known.** What 310 people cost in frame time, whether the second-pass eyes and lids hold up under the city's lighting, and how soon players notice that 24 faces fill the city. Repeated faces already draw some complaints in *Phantom Blade Zero*.

**First trial.** [Follow five residents](reviews/v0.4.0-lane/README.md) in one lane from dawn to dawn. This tests work, loads, meals, doors and sleep before the rest of the city depends on them. New hero reactions and visitors remain outside the trial.

Follow [ART-RULE-003](decisions.md#art-sourcing-rules). Study behaviour and intent. Never copy another game's characters, writing, animation or code.

[gdc]: https://gdcvault.com/play/1035718/Supporting-Thousands-of-NPCs-in
[kcdr]: https://wccftech.com/kingdom-come-deliverance-2-dev-talks-about-dynamic-npc-routines-and-emergent-storytelling-for-side-quests/
[esc]: https://www.escapistmagazine.com/how-crime-and-punishment-work-in-kingdom-come-deliverance-2/
[rdw]: https://www.rdr2.org/wiki/wanted-system/
[rdi]: https://wccftech.com/rockstar-explains-npc-interaction-rdr2/
[kot]: https://kotaku.com/being-naughty-and-nice-in-red-dead-redemption-2-1830044669
