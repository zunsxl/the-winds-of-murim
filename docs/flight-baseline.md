# Flight baseline

**Target baseline** · How a martial artist leaves the ground · 26 December 2026 (updated 29 December 2026 for [DEC-179](decisions.md#cultivation-systems-expansion)) · Proposed, awaiting owner approval on six remaining decisions ([decision 4](#decisions-for-the-owner) and blade-stored flight charge adopted in [DEC-179](decisions.md#cultivation-systems-expansion); [look and feel](flight-feel.md) direction approved separately in [DEC-170](decisions.md#flight-feel)) · [Target and current baselines](decisions.md#target-and-current-baselines) · [Current baseline](#current-baseline) · [Movement baseline](movement-baseline.md) · [Camera baseline](camera-baseline.md) · [Options](#the-options) · [Starting values](#starting-values-for-murim) · [Checks](#checks) · [Decisions needed](#decisions-for-the-owner) · [Evidence](#evidence-and-limits)

Use this file as the **target baseline** for everything the hero does in the air: *qinggong* for v0.5.0, then cultivation and sword flight for P2-2 and the crossing to the [Radiant Celestial Courts](art-direction.md#garden-of-immortals) for P2-5. It compares the ways other games let a character fly, recommends a three-stage target design for Murim and gives a first set of values to try. For how it should look on screen and feel under the hand, start with [flight look and feel](flight-feel.md) and its [playable sketch](references/flight-feel/index.html). Follow [Target and current baselines](decisions.md#target-and-current-baselines) to keep proposed targets separate from what exists in the build today.

**Earn the sky in three stages.** Start with **light step**: a leap, two steps on empty air and a short glide. Cultivation adds **wind riding**, a long glide that trades height for speed. High realms add **sword flight**, which holds its height and climbs. Each stage keeps the one before it, so running out of the higher skill always leaves the lower one underfoot.

**The air step matters more than the glide.** In our survey of Shuangjin, a leap alone leaves the 213 roofs in 167 separate groups. Two air steps and a short glide join 165 of them into one route that works in both directions. A longer glide without the steps barely helps.

**What binds.** The [vision](vision.md#2-travel-and-cultivation) has the hero begin on foot, learn *qinggong*, then open higher routes with sword flight. The [roadmap](scope.md) puts them at v0.5.0 and P2-2. [Art direction](art-direction.md#9-three-stage-cultivation-language) allows wind streaks, dust and ripples at the grounded stage, and no continuous glow. The camera stays [2–6 m](art-direction.md#4-camera-and-visual-hierarchy) behind the hero. The numbers below are trials under [DEC-167](decisions.md#visual-production-contract). Each becomes a requirement only when a [paired version spec](decisions.md#standing-rules) adopts it.

## Current baseline

**No in-engine flight or *qinggong* current baseline exists yet.** `Source/` and `Content/Data/` contain no flight model, *qinggong* moves or `FlightConfig.json`. Free-hover flight in `AMurimGhostCamera` (`F9`) is a development inspection tool and is excluded as a hero flight baseline (see [the options](#the-options)).

What exists today as foundation and offline reference:

- **v0.3.0 on-foot and shoulder-camera current baseline:** `1.68 m` Hua Yan (`5.9 m/s` sprint, `0.55 m` ground jump) and the `75°` / `3.5–4.0 m` / `≤6 m` shoulder camera in `L_ShuangjinCrossings` (editor-verified, unpacked, trial status; see [movement current baseline](movement-baseline.md#current-baseline) and [camera current baseline](camera-baseline.md#current-baseline)).
- **Offline Shuangjin roof-reach survey:** [roof_reach.py](../tools/shuangjin/survey/roof_reach.py), verified by [test_roof_reach.py](../tools/shuangjin/survey/test_roof_reach.py) against staged v0.2.21 roof geometry.
- **Offline browser feel sketch:** [docs/references/flight-feel/index.html](references/flight-feel/index.html), driving a box figure over surveyed Shuangjin roofs with no playtest on record (feel prototype only, not an in-engine floor).

## The options

| Option | How it plays | Seen in | Verdict for Murim |
|---|---|---|---|
| **Air steps** | Tap jump again in the air for a short push up and forward | *Where Winds Meet*, up to three | **Adopt, v0.5.0.** Joins the roofs, reads as footwork and ends in a landing |
| **Short glide** | Hold jump to fall slowly while moving forward | *Blade & Soul* | **Adopt, v0.5.0.** Forgives a missed roof and gets the hero down from a tower |
| **Staged bursts** | One long launch, extended by pressing jump at marks on a bar | *Where Winds Meet* | **Reject.** The player watches a bar instead of the roofs |
| **Momentum glide** | Dive to gain speed, pull up to win back part of the height | *World of Warcraft* skyriding, *Spider-Man 2* web wings, *Minecraft* elytra | **Adopt, P2-2, early realms.** The best match for a game about wind. Too strong for a 500 m city at v0.5.0 |
| **Powered sword flight** | Stand on a blade, hold height, climb and stop at will | *World of Jade Dynasty* has sword flight, [details unconfirmed](#evidence-and-limits) | **Adopt, P2-2, high realm.** The promise of the genre and the only way to the Courts |
| **Free hover** | Fly anywhere at a constant speed with no cost or weight | *World of Warcraft*'s older flight, our own inspection camera | **Reject for the hero.** Keep it for inspection |
| **Wind currents** | Rising or rushing air at fixed places | *Spider-Man 2* wind tunnels and updrafts, the petals at [Rime Peak](atlas/index.html#RP) | **Adopt as places,** used by both glides. Never as the only way to fly |

Spirit mounts are also in the vision. Give them their own study once sword flight works.

### What other games teach

Labels follow the [movement baseline](movement-baseline.md#what-phantom-blade-zero-does). **Official** is a developer or publisher speaking. **Reported** is a guide, reviewer or wiki. We played none of these games for this study.

| Lesson | Evidence |
|---|---|
| Unlimited flight shrinks the world | Blizzard's Ion Hazzikostas said it made the world feel "much smaller" and let players drop in on a prisoner and skip the fight around them. Official, quoted by [PC Gamer][pcg] |
| Trading height for speed keeps the player involved | Older flight was "just a constant velocity". With momentum "you as a player will be much more engaged". Official · [Screen Rant][sr] |
| Going far and going fast can be different choices | "If you want to go really fast, you have to dive." Gliding goes far, "but it's not necessarily faster". Official · [Game Informer][ginf] |
| The glide should feed the main movement | Insomniac's goal was gliding as "an integrated part of swinging". Official · [Game Informer][ginf]. For Murim the main movement is running on roofs |
| A special fuel for flight may not last | Skyriding launched with a resource called Vigor. Patch 11.2.7 removed it in December 2025, gave most moves six shared charges and made take-off free. Reported · [Game Rant][gr], from the patch notes |
| Permits and no-fly zones need explaining | *Where Winds Meet* asks for a flight skill and a separate permit for each region, and blocks flight in some areas. Guides have to explain the error message. Reported · [guide][wwm], [allthings.how][wwmv] |
| Consequences can do the work of a wall | Flying through a crowd raises suspicion in its cities. Reported · [guide][wwm] |
| One key family can cover the whole set | *Blade & Soul* puts dash jump and glide on Space and the air, water and ground dashes on Shift. Official · [NC guidebook][bns] |
| A loose glide formula gives free height | In a preprint's model of the elytra, a rhythm of dives and climbs gains height every cycle, because its lift adds energy. Reported · [Zenodo][zen] |
| Fast flight makes some players ill | Blizzard added screen darkening, a focal circle and a switch for speed effects. Reported · [Warcraft Wiki][wwiki] |

**Phantom Blade Zero does not help here.** The review excerpts we read describe climbing and wall-running at marked spots and mention no flight or glide. Take its response and weight from the [movement baseline](movement-baseline.md).

**The genre already climbs this way.** Korean *murim* fiction commonly ranks lightness by what holds the foot: grass, then snow, then water, then empty air used as stairs. [One summary][hoo] and [another][fmk] list them in that order, though authors vary it. *Qinggong* belongs to that ladder. We place sword flight above it, as the vision does.

## What Shuangjin needs

A link counts when the hero can leave the edge of one eave at sprint speed and reach the edge of another with no taller building in the way.

| Move | Level reach | Climbs | Roofs joined both ways, of 213 | Roofs with no link out | Reached from the Signal Tower | Roofs that can jump the channel |
|---|---|---|---|---|---|---|
| Leap | 5.3 m | 1.0 m | 6 | 54 | 1 | 0 |
| Leap, glide 4:1 | 6.7 m | 1.0 m | 7 | 28 | 25 | 0 |
| Leap, glide 8:1 | 10.7 m | 1.0 m | 7 | 18 | 71 | 13 |
| One step, glide 4:1 | 15.5 m | 2.2 m | 19 | 15 | 41 | 0 |
| Two steps | 15.6 m | 3.4 m | 126 | 5 | 10 | 0 |
| **Two steps, glide 4:1** | **24.3 m** | **3.4 m** | **165** | **2** | **207** | **1** |
| **The same with the hang** | **27.5 m** | **3.4 m** | **172** | **1** | **213** | **1** |
| Two steps, glide 6:1 | 31.1 m | 3.4 m | 172 | 1 | 213 | 10 |
| Three steps, glide 4:1 | 33.1 m | 4.6 m | 179 | 0 | 213 | 1 |

- **Two steps open the city and a 4:1 glide finishes the job.** One step is not enough with any glide we tried. A third step adds only 14 roofs.
- **The hang is safe to keep.** It adds 3.2 m on the level. Seven more roofs join up, the tower reaches every roof and the channel stays closed to all but the tower. The other rows leave the hang out.
- **The channel still matters.** The narrowest gap between roofs across it is 50 m, and only the tower can glide over. Everyone else takes a bridge or a boat. A 6:1 or 8:1 glide gives that away.
- **Lantern Ward stays out of reach.** From the tower roof a 4:1 glide covers about 170 m and an 8:1 glide about 330 m. The atlas puts 1,150 m of open water between the two city plans.
- **It is sensitive.** Steps 25% shorter and lower join 106 roofs instead of 165. Steps 25% longer join 173. Tune against the real roofs.

Run `python -m tools.shuangjin.survey.roof_reach` to repeat this from the [survey tool](../tools/shuangjin/survey/roof_reach.py).

## Starting values for Murim

Values assume a hero 1.68 m tall, as in the [movement baseline](movement-baseline.md#starting-values-for-murim). All of them are Murim choices. No source gave us a trustworthy speed or distance for another game's flying hero.

### v0.5.0 · Light step

| Item | Try first |
|---|---|
| Leap | About 1 m high and 5.3 m long at sprint speed, close to the [movement baseline](movement-baseline.md#v050--qinggong) |
| Air step | Two before landing. Each carries the hero 4 m forward and 1.2 m up in 0.5 s. A step can turn the hero up to 90° |
| Hang | About 0.6 s near the top of each leap and step, at a fifth of normal gravity. See [look and feel](flight-feel.md#numbers-to-start-from). It adds about 3 m to the level reach of two steps. The [roof table](#what-shuangjin-needs) shows the effect |
| What resets them | Feet on a surface the hero can stand on, or a wall-run. Nothing else |
| Glide | 8 m/s forward and 2 m/s down, which is 4:1. Turns at up to 90°/s |
| Opening the glide | Hold Space. Opens in 0.25 s and slows any fall to 2 m/s within another 0.5 s |
| Landing | From a glide, run straight on or stop within 2 m. No lockout, and an early jump press counts |
| Cost | None. The count of steps is the limit. No bar |
| Wind | Drifts the glide by up to 1.5 m/s times wind strength. That is 0.4 m/s on a clear day and 1.3 m/s in rain |
| What the player sees | A planted push, a snapped sleeve and a ring in rain, dust or water. No trail, no glow |

A glide never gains height by itself. Rising air can lift it, at 4 m/s in a column 8–12 m wide. Put rising air only where something explains it, such as a sea cliff, a kiln or falling water, and show it in cloth, steam or petals first.

### P2-2, early realms · Wind riding

| Item | Try first |
|---|---|
| Best glide | 14 m/s forward and 1.75 m/s down, which is 8:1 |
| Dive and pull up | Steer between 45° down and 25° up. Top speed 30 m/s. A 30° dive for 3 s loses about 29 m, reaches 23 m/s and can win back about half the height |
| Too slow | Below 14 m/s the nose drops by itself and the hero falls into speed. Never a stall, a spin or a dead fall |
| Starting | Press Shift in a light step glide with at least 12 m of air below. The hero tips forward and reaches 13.5 m/s in about 2.4 s, losing about 10 m. It cannot start from flat ground |
| Turning | 60°/s at 14 m/s, a circle 27 m across. A hard turn costs speed |
| Skimming | Within 2 m of water or grain the glide stretches to 10:1 and leaves a wake |
| Cost | None. Height is the fuel |

The dive figures come from a small simulation with this slowing force, in m/s²: `9.81 / 16 × ((v/14)² + n² × (14/v)²)`, where `v` is speed and `n` is how hard the hero is turning or pulling, 1 in steady flight. It always loses energy, so a rhythm of dives cannot climb.

### P2-2, high realm · Sword flight

| Item | Try first |
|---|---|
| Summon | Blade underfoot in 0.6 s, on the ground or in the air. Needs open sky, at least 6 m clear above |
| Cruise | **18 m/s** level, three times the sprint. Free for as long as the player likes |
| Fast flight | 28 m/s. Spends blade charge |
| Climb and descend | Climb at 5 m/s, which spends blade charge. Descend at up to 10 m/s for free |
| Full blade charge | About 12 s of climbing, or 60 m. Refills in level flight and faster on the ground |
| Empty blade charge | No climb and no fast flight. The hero still cruises and never falls |
| Slow and hover | Hold still in the air, or creep at up to 6 m/s to line up a landing |
| Turning | 60°/s at 12 m/s, 45°/s at 18 m/s and 30°/s at 28 m/s |
| Stopping | From cruise in 1.2 s and 11 m |
| Landing | Below 6 m/s, step off within 1.5 m of the ground. Above that, the hero leaps off into a glide |
| Being struck | The blade is lost and the hero drops into a glide. Never a death by falling |

*Approved cultivation integration ([DEC-179](decisions.md#cultivation-systems-expansion)):* Wind riding unlocks at **Realm 4** and sword flight at **Realm 7** on **any one path** (with the learned technique), powered by a **blade-stored flight charge** (replacing raw *qi*) so Body, Essence and Soul cultivators share the same climb and fast-flight loop ([world and flight integration](cultivation/world-presentation-and-npcs.md)). Numeric speeds, charge durations and keybinds remain trials until paired specs adopt them.

| Trip | On foot, sprinting | Cruising |
|---|---|---|
| Across Shuangjin, 500 m | 1 min 25 s | 28 s |
| Rime Peak to the Courts, 480 m | Not possible | 27 s |
| Shuangjin to Lantern Ward, 1,150 m of water | By boat, or a long way round by land | 1 min 4 s |
| Longest road on the atlas, 2,950 m | 8 min 20 s | 2 min 44 s |
| Yunchuan, 8–12 km | 23–34 min | 7–11 min |

Distances outside the city are the atlas gaps between local plans. This is quick enough to feel like flight and slow enough to see the country. Raise the speed only after a full crossing has been tried.

**The crossing to the Courts.** The [atlas](atlas/index.html#journey/SJ/RC/land) draws a lane 480 m long and 32 m wide, a 32 × 26 m bowl for take-off and a landing apron 32 m wide. A full turn at 18 m/s is 46 m across and leaves the lane. At 12 m/s it is 23 m across and fits, so slow the approach to 12 m/s. A missed approach circles back to the last safe landing, as the atlas asks. Rising petals carry the climb, so a hero with no blade charge left can still arrive. The atlas gives no height for the island. Settle that before tuning the climb.

## Rules for every stage

1. **The ground stays worth walking.** Every place except the Courts can be reached on foot. The atlas already keeps all three climbs up Rime Peak walkable with no flight or vault.
2. **Rooms stay rooms.** Steps need headroom, glides need open air and the blade needs open sky. The work that matters happens inside, where nobody can fly past it.
3. **Never a silent wall.** At the edge of the map or the top of the sky, a headwind rises over the last 30 m and turns the hero back. Show it in cloth and cloud first.
4. **Never strand the hero.** Holding Space turns any fall into a safe glide, given about 11 m to spare at the fastest fall we allow. Over open water, a missed landing returns the hero to the last safe ground until swimming exists.
5. **No region permits.** Skill decides where the hero can fly. A city or sect may object, and the constables and vendettas of v0.7.0 can answer. Do not cut the flight and drop the hero.
6. **Feet first.** Leave from a planted foot and return to one. Bank the body, never the horizon.
7. **Read the wind before feeling it.** Loose snow, then a ribbon, then the hero's sleeve. The [Ribbon saddle](atlas/index.html#RP) already asks the player to do this on foot.

## Camera

The [camera baseline](camera-baseline.md) applies in the air, with these additions.

| Stage | Distance | Hero fills |
|---|---|---|
| Light step and glide | 4.0 m, as in a sprint | 49% |
| Wind riding and sword cruise | 5.0 m, plus at most 1.0 m of trailing | 39%, never under 32% |
| Lining up a landing | Ease back to 3.5 m below 6 m/s | 56% |

- **Cap trailing by distance.** Ordinary smoothing falls behind in proportion to speed. To trail by 1 m at 18 m/s it would need a delay of 0.056 s, and 0.036 s at 28 m/s.
- **Keep 75° and a level horizon.** Do not widen the lens, tilt the view or shake it for speed. Show speed with cloth, passing roofs, spray and torn cloud.
- **Follow height more slowly than distance** through steps, so three hops do not bounce the view.
- **Show the landing.** On a descent, raise the lens by up to 0.5 m so the ground shows past the hero. Do not tilt the view for the player.
- **Comfort settings.** Add speed effects on or off, darkened edges and a centre mark to the [comfort list](camera-baseline.md#comfort). Leave the last two off by default. The lens does not widen with speed, by [DEC-170](decisions.md#flight-feel).

## Controls

| Action | Light step | Wind riding | Sword flight |
|---|---|---|---|
| Space | Tap to jump and step. Hold to glide | Tap to ease back into the light step glide | Climb |
| C | Drop out of the glide | Drop out | Descend. Hold near the ground to step off |
| W, S | Forward, slow down | No use. Dive and pull up if the player turns off mouse diving | Forward, brake |
| A, D | Turn | Lean harder into a turn | Drift sideways |
| Mouse | Look, and set the heading | Fly where you look, up and down included | Fly where you look, up and down included |
| Shift | Sprint before the leap. In a glide, start wind riding once learned | No use | Fast flight |
| Alt, held | No use | Look around without turning | Look around without turning |
| Q | No use | No use | Summon or leave the blade |

One press of Space needs no delay to tell a tap from a hold. It fires the step at once, and the glide opens if the key is still down when the step ends. With both steps spent, holding Space opens the glide straight away. Offer a toggle for players who cannot hold a key. The reasons for steering with the mouse are in [look and feel](flight-feel.md#controls).

Sword flight matches the inspection camera on WASD, Space, C and Shift, so the team already knows it. In v0.3.0, `IMC_Hero` now binds **Q** to swap shoulder, so sword-flight summon (`P2-2`) will need a key resolution when scoped. Alt toggles walking on the ground and has no other job in the air. PBZ-style guard on the right mouse button stays free for combat.

## Building it

| Topic | What to know |
|---|---|
| Component | Unreal's Character Movement with our own flight modes. The Mover plugin is still marked experimental in the installed 5.8.4 |
| Frame rate | The engine's stock flying mode moves once per frame with no smaller steps, so the path changes with the frame rate. In our simulation, 30 and 120 fps ended 0.3 m apart in height after 12 s. Step the model at a fixed 1/120 s |
| Structure | Follow the ghost camera. A pure `FMurimFlightModel` in `MurimCore` proposes a move, `MurimGame` sweeps the body and returns the result |
| Data | One validated `FlightConfig.json` holding every value above. No numbers in animation graphs |
| Wind | The weather model already gives a level wind direction, strength and gust. It has no rising air. Add that as placed volumes in city data. The prevailing wind in Shuangjin blows inland from the harbour |
| Sky limit | Shuangjin stops at 160 m today. The highest ridge is 45 m, so light step never meets the limit. The other limits belong to each region's spec |
| The view from above | Flight shows roofs, back yards, terrain edges and distant cards that were judged from the street. Add views at 20, 60 and 150 m to art review before sword flight reaches a region |
| Loading | At 28 m/s the hero crosses 1 km in 36 s. How far ahead the world must load is **unknown** until P2-1 joins two regions |
| Animation | Light step needs a leap, a step off each foot, glide start, hold, turn and end, a running landing and a heavy landing. The blade needs summon, stand, lean both ways, brake, climb and step off. None exist yet |
| Cloth | Test the hero's robe and hair at 8, 18 and 28 m/s. They must never cover the feet or the landing |

## Checks

Verify each check with automated unit and integration tests under [PROC-002](decisions.md#standing-rules) once implemented, and give each a test ID in the version spec; [DEC-171](decisions.md#automated-playtests-retired) retired automated packaged playtests as PR and release gates, while [nightly verification](decisions.md#nightly-verification) runs live-game checks on its own schedule. Log position, velocity, stage, steps left, blade charge, wind and input on every frame. Test at fixed steps of 1/30, 1/60 and 1/120 s.

| Check | Pass when |
|---|---|
| Same at any frame rate | After 12 s of the same input, the three paths end within 5 cm of each other |
| Reach | On flat ground the leap, each step and the glide match the spec within 3% |
| No free height | In still air, height plus speed energy never rises while gliding. Test 60 s of the best dive rhythm we can find |
| Step count | Never more than two steps between landings, including off walls, doors, boats and moving props |
| Late save | Holding Space at least 15 m above the ground, at any fall speed up to 20 m/s, always gives a safe landing |
| Roof routes | A scripted hero runs the longest two-way route from the survey in both directions. Record every roof that fails and why |
| Channel | No roof except the tower reaches the island by light step |
| Landing | Land on a ridge, an eave, a stair, a boat and a 3 m lane, each from 0°, 45° and 90°. No slide, no bounce, no snag |
| Indoors | In every kind of room, holding or tapping Space never pushes the head through a ceiling or opens a glide |
| Edges | Fly into each map edge and the sky limit for 30 s at top speed. The hero turns back, stays in control and never stops dead |
| Struck in the air | At any height and speed the hero ends in a glide |
| Courts crossing | Arrive, miss the approach, fail the lift and return. Each ends on solid ground with the way back in view |
| Camera | Lens to hero never exceeds 6 m, trailing included. The horizon never tilts. The lens stays at 75° |
| Readability | The [action row](visual-fidelity.md#required-visual-checks) with a step, a glide turn and a landing, in pale and dark cloth, effects reduced and restored |

Mark wind riding, sword flight, the Courts crossing and being struck as **DEFERRED** at v0.5.0. Name cultivation, P2-5 and combat as the dependencies.

## Decisions for the owner

1. **Adopt the three stages?** Light step at v0.5.0, wind riding and sword flight at P2-2. Everything else here follows from this.
2. **Put the glide back into v0.5.0?** [DEC-091](decisions.md#open-world-pivot-decisions-v020) and the [v0.2.0 spec](specs/v0.2.0.md#out-of-scope) listed it. The current roadmap line does not. Recommended: yes.
3. **Two air steps from the start?** With one step, 19 roofs connect instead of 165. The genre treats steps on empty air as a high skill. Recommended: teach the first step early in v0.5.0 and the second by its end.
4. **Which realm opens the blade?** **Settled in [DEC-179](decisions.md#cultivation-systems-expansion):** Wind riding unlocks at **Realm 4** and sword flight at **Realm 7** on **any one path** (with the learned technique), using a **blade-stored flight charge** in place of raw *qi* ([world and flight integration](cultivation/world-presentation-and-npcs.md)). The nine realms and their names are set in [DEC-178](decisions.md#cultivation-baseline). The other six decisions above remain open.
5. **May the hero fly the blade over cities?** Recommended: yes, with constables and sects reacting from v0.7.0 on, and no invisible barrier.
6. **Is 18 m/s right for a continent 8–12 km across?** That size comes from [DEC-087](decisions.md#open-world-pivot-decisions-v020). Recommended: hold it until the first two regions join.
7. **Fight in the air?** Recommended: at v0.6.0 allow steps and an evade in the air, nothing more. Decide on aerial attacks once ground combat works.

## Evidence and limits

**Other games.** We read public pages on 26 December 2026. Developer statements come through interviews and one publisher guide. The *Where Winds Meet* material is fan guides, which disagree on unlock points and give no speeds. One of them puts fast travel ahead of flight for anything past a few hundred metres. For *World of Jade Dynasty* we found only a [promotional page][wjd]. It describes speed from steep dives and rival sects cutting off flight in their airspace, and we could not confirm either.

**Not found.** Speed, glide ratio, height limit and turn rate for any flying hero in a comparable game. The elytra is well measured, at about 10:1 and 30 m/s level, but it is a different kind of game. Do not fill these gaps with a guess.

**Roof reach.** The survey tool uses the staged meshes for ridge heights and works out eaves from the drawn pitch. It takes the hang's extra distance from the playable sketch. It assumes the widest eaves allowed, straight flight, full sprint speed at every edge and a landing at the eave. It ignores trees, ropes, chimneys and tile grip. Real results will be lower. Repeat it against cooked collision.

**Trial flight.** The dive figures come from a throwaway simulation of the formula above. The [playable sketch](references/flight-feel/index.html) uses the same formula with a box figure. No playtest is on record yet, and it cannot stand in for the real hero.

**Engine.** Read from the installed Unreal 5.8.4: `Mover.uplugin` and `UCharacterMovementComponent::PhysFlying`.

**Best next step.** Build light step alone in a grey box of three real blocks beside the Signal Tower, using the values above. It needs no final animation and answers the question everything else depends on: whether crossing the roofs is fun.

Follow [ART-RULE-003](decisions.md#art-sourcing-rules). Study timing and intent. Never copy or extract another game's animation, data or code.

[pcg]: https://www.pcgamer.com/blizzard-confirms-mounted-flight-wont-be-added-to-warlords-of-draenor/
[sr]: https://screenrant.com/world-warcraft-dragonflight-interview-jeremy-feasel-may-flores-garcia/
[ginf]: https://gameinformer.com/preview/2023/09/15/weaving-a-stronger-web
[gr]: https://gamerant.com/world-of-warcraft-update-11-2-7-patch-notes/
[wwm]: https://www.wherewindsmeetgame.org/guides/where-winds-meet-lightness-skill
[wwmv]: https://allthings.how/thousand-mile-flight-in-where-winds-meet-explained/
[bns]: https://lounge.plaync.com/feed/22637?country=US&locale=en-US
[zen]: https://zenodo.org/records/24284548
[wwiki]: https://warcraft.wiki.gg/wiki/Motion_Sickness
[hoo]: https://hoonary.com/%EB%AC%B4%ED%98%91-%EC%86%8C%EC%84%A4-%EA%B2%BD%EA%B3%B5-%EC%A2%85%EB%A5%98-%EC%84%A4%EB%AA%85%EA%B3%BC-%EB%AC%B4%ED%98%91-%EC%86%8C%EC%84%A4-%EC%B6%94%EC%B2%9C/
[fmk]: https://www.fmkorea.com/5326731379
[wjd]: https://mmochronicles.com/en/games/world-of-jade-dynasty
