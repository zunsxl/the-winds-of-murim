# Flight look and feel

**Approved target look-and-feel baseline** · A weightless leap · 26 December 2026 · Direction approved in [DEC-170](decisions.md#flight-feel); numbers remain [DEC-167](decisions.md#visual-production-contract) trials and two decisions remain open · [Target and current baselines](decisions.md#target-and-current-baselines) · [Current baseline](#current-baseline) · [**Play the sketch**](references/flight-feel/index.html) · [Flight baseline](flight-baseline.md) · [Movement baseline](movement-baseline.md) · [Camera baseline](camera-baseline.md) · [Decisions](#decisions-for-the-owner) · [Evidence](#evidence-and-limits)

Use this file as the **approved target look-and-feel baseline** for how flying should look on screen and feel under the hand. [DEC-170](decisions.md#flight-feel) approved the weightless-leap direction; the numbers below remain [DEC-167](decisions.md#visual-production-contract) trials until a paired version spec adopts them, and two [owner decisions](#decisions-for-the-owner) stay open. Stages, costs, ranges and unlocks are in the [flight baseline](flight-baseline.md) and are left out here. Follow [Target and current baselines](decisions.md#target-and-current-baselines) to keep approved targets separate from verified floors.

**Quick in the hand, slow in the air, firm on the ground.** The hero answers a key at once, then seems to forget gravity for a moment at the top, then lands with real weight. The filmmakers of *Crouching Tiger, Hidden Dragon* put it best in their commentary: ["It's not flying, it's weightless leap"][cthd]. They add that the body is "more like on the moon".

**Floating belongs at the top of the leap and nowhere else.** One reviewer of *Where Winds Meet* calls every movement in it ["floaty and weightless"][xda], from walking to fighting, and lists it as a fault. The same review says its double and triple jumps "do feel great to use". Another enjoys the ["floaty feel, though in a good way"][keen]. The air can float. The feet and the controls cannot.

## Current baseline

**No in-engine flight current baseline exists yet.** Both v0.4.0 (*qinggong*) and P2-2 flight are unimplemented (see [flight baseline](flight-baseline.md#current-baseline)).

Two related artifacts exist in the repository today:

- **Offline browser feel sketch:** [docs/references/flight-feel/index.html](references/flight-feel/index.html) runs a box figure over v0.2.21 surveyed Shuangjin roofs at 120 Hz, with no playtest on record. It is a feel prototype only, not an in-engine non-regression floor.
- **v0.3.0 on-foot jump forgiveness and landing:** Ground jumps in v0.3.0 already implement the `0.15 s` jump buffer, `0.10 s` coyote window and `0.16 s` non-locking landing (`Content/Data/HeroMovement.json`, editor-verified and unpacked; see [movement current baseline](movement-baseline.md#current-baseline)).

## Feel it first

Open [the sketch](references/flight-feel/index.html) in a browser with a mouse and keyboard. It puts a box figure on Shuangjin's surveyed roofs, starting on the Signal Tower. Keys 1, 2 and 3 change the feel while you fly. The moves stay the same.

| Style | What it is | Key to feet leaving the ground | Time near the top of a leap | Sprint to almost still | Turning to follow a 60° look, riding the wind |
|---|---|---|---|---|---|
| **1 · Weightless leap** (chosen) | Instant start, a hang at the top, a firm landing | 67 ms | 0.61 s | 0.18 s | 0.76 s |
| **2 · Tight** | Everything starts and stops with the key | 8 ms | 0.12 s | 0.06 s | 0.73 s |
| **3 · Floaty** | Late start, low gravity throughout, slow stop | 175 ms | 0.31 s | 0.97 s | 2.09 s |

Try three things. Cross five roofs without stopping. Drop off the tower, ride the wind and turn back under the eaves. Then switch between **Dive with mouse** and **W and S keys** and do it again.

The sketch judges timing, weight, steering and camera. It says nothing about the final hero, animation, cloth or light.

## What the footage shows

We read these frame by frame from official Steam trailers. They are directed shots. They show how a studio wants flying to look, and cannot show how a key press feels.

| What happens | Timing | Seen in |
|---|---|---|
| Two quick footfalls on water before the launch | 0.27 s apart | *Where Winds Meet*, lotus pond |
| The body launches folded forward, then opens upright | Open about 0.6 s after the last footfall | Same |
| At the top it almost stops. One knee is up, the arms are uneven, the head is level | Rises only 0.13 of a body height over the last 0.53 s, about a fifth of normal gravity. The shot cuts before the fall | Same |
| From treetop to treetop the hero opens from a fold, spreads the arms and comes down toe first | 1.2 s between touches. The fold opens in about 0.15 s | *Where Winds Meet*, bamboo hill, with on-screen prompts visible |
| The body sinks on landing and springs again | About 0.2 s, though a blended frame may hide a cut | Same |
| The head leads a turn, the body banks after it and the ribbons draw the path | About 0.8 s to settle into the turn | *Sky: Children of the Light* |
| The horizon stays level through the turn | Within about 1° | Same |

**The wuxia pose is upright.** A superhero stretches out along the flight path. This hero stands in the air. Keep the forward dive for riding the wind, where speed is the point.

## How each stage should look and feel

| | Light step | Riding the wind | Sword flight |
|---|---|---|---|
| **In one line** | A stone skipped across roofs | A hawk on a slope | A calm rider on a fast river |
| **In the hand** | Press and go. Each step is a fresh push that can change direction | Look and lean. The hero falls into speed and has to be drawn out of it | Steady and exact. Stops where you mean it to |
| **Body** | Fold, open, hang, reach down with one foot | Low and stretched, head first, arms back. Rises onto the chest to slow | Side-on, knees soft, one hand behind the back. The hips steer |
| **Cloth** | Snaps on the push, catches up at the top, drops a beat after the landing | Pulled flat, trembling at the edges | Streams behind. Settles forward when the blade stops |
| **Eye** | The view holds still while the body moves inside it | The ground runs past. Roofs and grass close by carry the speed | Wide and level. The land moves, the hero does not |
| **Ear** | A push, a short silence at the top, a footfall | Wind that rises with speed | A low hum and thin wind |
| **Never** | A swim, a flap or a second of nothing after the key | A dead stall, a spin or a tilted horizon | A hoverboard trick, a jet trail or a glow that hides the feet |

The silence at the top matters. It tells the ear the hero is weightless before the eye has worked it out.

### One step, moment by moment

| Time from the key | Hand | Body | World |
|---|---|---|---|
| 0–0.07 s | The key is answered | Knees fold, the back foot presses | |
| 0.07–0.2 s | A new direction takes hold | Tucked and leaning into it | A ring of dust, rain or water. The sleeve snaps |
| 0.2–0.35 s | | Opens upright, one knee up | Cloth catches up |
| 0.35–0.95 s | The next step or the glide is ready | Hangs. Forward drift falls to about half | Wind drops away |
| After that | Hold for a glide, or let go | One foot reaches for the roof | Wind returns |
| Landing, 0.16 s | Running and jumping already work | Knees take the weight, the head stays level | A footfall and a little dust |

The landing sinks the body. It never takes the controls away.

## Controls

**Fly where you look.** The mouse steers up, down, left and right. The hero turns to follow, banks by itself and levels out when the mouse rests.

This reverses the first version of our plan, which gave the dive to W and S and left the mouse only turning. *Hogwarts Legacy* also put climbing and diving on keys, and mouse players pushed back. One asked ["why isn't the y-axis used for flying?"][hog2] Another described "constantly chasing the right angle with my mouse". At least [two][mod1] [mods][mod2] move the dive onto the mouse. One guide to mouse flight states the better rule: ["If you want to fly towards something, you simply put the mouse cursor over it."][mouse]

1. **The view turns now, the body follows.** Look input is never delayed. The lag you feel is the hero's weight, not the camera's.
2. **Keys add, they never fight.** A and D lean harder into a turn. They never pull against the mouse.
3. **One key, one meaning.** Space always means up or lighter. C always means down. Shift always means faster.
4. **No surprise changes.** A mode changes only when a key asks. *Sky* players complain that the game ["auto switched flight modes without my input"][sky].
5. **Offer inverted flight** as its own setting, apart from walking. *Sky* players ask for that too.
6. **Forgive small mistakes.** A jump pressed 0.15 s before landing or 0.10 s after an edge still counts, as in the [movement baseline](movement-baseline.md#v030--on-foot). *Celeste*'s designer describes the same habit: ["everything is fudged a tiny bit in the player's favor"][celeste].
7. **Slow flight tips forward.** When a long glide runs out of speed, the nose drops and the hero falls into speed. Our first sketch stalled instead, soon after leaving the glide, and it looked like a fault.

## Numbers to start from

| Item | Try first | Why |
|---|---|---|
| Key to first visible motion | 50 ms or less, never over 100 ms | Steve Swink's *Game Feel* puts "instant" near 50 ms, noticeable lag at 100 ms and sluggish at 200 ms |
| Gravity near the top | 0.2 of normal, for about 0.6 s | Our reading of the lotus shot. *Celeste* halves gravity at the top of a held jump, which ["gives you more time to adjust for landing"][celeste] |
| Gravity while falling | 1.15 of normal | Ends the float and gives the landing weight |
| Forward drift in the hang | About half speed | Stops the hang from turning into a longer jump |
| Fold to open | 0.15–0.25 s | Bamboo and lotus shots |
| Glide catches a fall | From 12 m/s in about 0.6 s | Soft enough to see, quick enough to trust |
| Landing | 0.16 s of knees, no lockout | Kept shorter than an evade |
| Bank in a turn | Up to about 50° riding the wind, 35° on the blade | Follows the turn within 0.1 s |
| Cloth | Starts to follow 0.05–0.1 s late and settles in about 0.5 s | Shows weight without slowing the hand |

A hang adds distance. In the sketch, two steps reach about 20 m on the level instead of 17 m. The [roof survey](flight-baseline.md#what-shuangjin-needs) can take it: 172 roofs join up instead of 165, and the Signal Tower is still the only one that clears the channel. The push does not need shortening.

## Camera

Keep the [camera baseline](camera-baseline.md): 75° lens, level horizon, no shake, 2–6 m from the hero.

- **Let the body move inside the frame.** On a step the view follows height more slowly than distance. The hero rises in the picture and the horizon stays put.
- **Trail by centimetres.** The chosen style follows about 0.09 s behind and never by more than 1 m. The floaty style trails up to 3 m. Compare them on the blade.
- **Speed comes from near things.** Pass eaves, poles and grass. Open sky always looks slow.
- **The lens does not widen with speed.** *Spider-Man* [widens the lens and pulls back][dolly] as the hero speeds up. In a [student playtest][eagle], added effects raised the speed testers guessed from 127 to 173 km/h, though they knew which version had the effects. It can also make people ill, and our camera check forbids it. The sketch keeps a button for comparison, off by default.

## Judging it

Ask people who have not read this file. Give each the three styles in a random order, unnamed, for five minutes each on the same roofs.

| Question | We want to hear | Warning signs |
|---|---|---|
| Describe the hero in three words | Light, quick, calm | Slippery, drunk, robotic |
| Did it do what you meant? | Yes, without thinking about it | "I got used to it" |
| Where did you feel the weight? | In the landings | Nowhere, or everywhere |
| What would you do next? | Another run across the roofs | Walk |
| Any discomfort? | None | Any. Note the style and the lens setting |

Then film the chosen style from behind, from the side and at 6 m, with the sound off. In a black silhouette, a viewer should be able to name the push, the hang and the landing.

Test again with the real hero, animation and cloth. A feel that works on boxes can still die under a slow animation.

## Decisions for the owner

Settled on 26 December 2026 in [DEC-170](decisions.md#flight-feel):

| Question | Answer |
|---|---|
| Which style? | Weightless leap |
| How long a hang? | Start from about 0.6 s. Longer looks more like the films and makes roof running slower |
| What steers the dive? | The mouse |
| Does the lens widen with speed? | No |

Still open:

1. **Start on sound early?** Audio is [deferred](scope.md#deferred-work). Much of the hang and the wind is heard. Recommended: allow placeholder wind and footfalls while tuning.
2. **Offer the dive on W and S as a setting?** Recommended: yes, off by default.

## Evidence and limits

**Footage.** Read on 26 December 2026 from two official Steam trailers: [*Where Winds Meet*][wwm], Jiangnan expansion, at 2.6–5.1 s and 25.3–27.2 s, and [*Sky: Children of the Light*][skyv], gameplay trailer, at 16.2–20.7 s and 40.6–43.5 s. Times are within about 0.05 s for the first and 0.1 s for the second. The gravity figure comes from one shot after removing the camera's own movement, using distant trees. Treat it as a hint. We also looked through official trailers for *Spider-Man 2*, *Crimson Desert*, *Hogwarts Legacy*, *Sword and Fairy 7*, *Sword of Justice* and *Blade & Soul NEO*. None held a flying shot long enough to measure.

**Players and reviewers.** Reviews date from launch. The *Hogwarts Legacy* threads are from 2023 and the *Sky* thread is of similar age. Forum posts show what annoys people, not how many. We read about the two mods in search results only.

**Reported second hand.** The *Spider-Man* camera notes come from a blog about the studio's talk. We read Swink's thresholds in search excerpts and did not check them against the book. The *Crouching Tiger* transcript does not say who is speaking.

**The sketch.** Its roofs and ground come from the v0.2.21 survey, and its times come from running its own model at 120 steps a second. The page adds a frame or two of delay, and so does the screen. We drove it with scripted keys and checked the result in screenshots. The owner has chosen the direction. No playtest is on record yet.

Follow [ART-RULE-003](decisions.md#art-sourcing-rules). Study timing and intent. No trailer frame, animation or code is in this repository.

[cthd]: https://secondtrack.org/commentary/crouching-tiger-hidden-dragon-2000
[xda]: https://www.xda-developers.com/where-winds-meet-pc-review/
[keen]: https://www.keengamer.com/articles/reviews/pc-reviews/where-winds-meet-review-beauty-in-a-massive-open-world-pc/
[hog2]: https://steamcommunity.com/app/990080/discussions/0/3773490215223290007
[mod1]: https://www.nexusmods.com/hogwartslegacy/mods/61
[mod2]: https://www.hogwartslegacymod.com/better-broom-controls/
[mouse]: https://github.com/brihernandez/MouseFlight
[sky]: https://steamcommunity.com/app/2325290/discussions/0/3941272762721691443/?ctp=16
[celeste]: https://www.maddymakesgames.com/articles/celeste_and_forgiveness/index.html
[dolly]: https://jbsiraudin.github.io/blog/spiderman-dolly/
[eagle]: https://summit-2324-sem1.game-lab.nl/2023/10/02/immersive-flying-player-movement/
[wwm]: https://store.steampowered.com/app/3564740/Where_Winds_Meet/
[skyv]: https://store.steampowered.com/app/2325290/Sky_Children_of_the_Light/
