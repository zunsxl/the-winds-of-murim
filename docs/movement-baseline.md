# Movement baseline

**Target baseline** · Drawn from *Phantom Blade Zero* · 26 December 2026 · Standing feel adoption and remaining decisions proposed, awaiting owner approval; v0.3.0 on-foot trials implemented under [DEC-173](decisions.md#playable-hero) · [Target and current baselines](decisions.md#target-and-current-baselines) · [Current baseline](#current-baseline) · [Flight baseline](flight-baseline.md) · [Camera baseline](camera-baseline.md) · [Starting values](#starting-values-for-murim) · [Checks](#checks) · [Decisions needed](#decisions-for-the-owner) · [Evidence](#evidence-and-limits)

Use this file as the **target baseline** for hero movement in v0.3.0 (on foot), v0.5.0 (*qinggong*) and v0.6.0 (combat). It records what *Phantom Blade Zero* (PBZ) does, what Murim should keep, and a first set of values to try, alongside the verified [current baseline](#current-baseline) built so far. Follow [Target and current baselines](decisions.md#target-and-current-baselines) to keep aspirational goals separate from the non-regression floor.

**Take the response and the weight. Leave the traversal.** Reviewers praise how quickly PBZ moves from an attack into a guard or dodge. In the one sprint we could measure, the feet stay planted and the stop finishes with the body. Reviewers also describe an acrobat halted by small rocks, invisible walls and marked climbing spots. Murim promises roofs, courts and rooms that all work, so its movement has to follow general rules.

**What binds.** Current rules win over everything here. [Art direction](art-direction.md#10-combat-traversal-and-motion) already requires a visible weight shift, a planted foot, a clear recovery and control through the exchange. The [character standard](character-model-standard.md#production-review) rejects foot slide. The numbers below are trials, in the same way that [DEC-167](decisions.md#visual-production-contract) treats proposed visual targets. Each becomes a requirement only when a [paired version spec](decisions.md#standing-rules) adopts it. Under [DEC-173](decisions.md#playable-hero), the [v0.3.0 spec](specs/v0.3.0.md) adopts the v0.3.0 on-foot numbers as trials for its own checks while leaving standing PBZ-feel adoption and the remaining [owner decisions](#decisions-for-the-owner) open.

## Current baseline

**v0.3.0 · On foot (current editor-verified non-regression floor; trial status, unpacked).** Implemented under [DEC-173](decisions.md#playable-hero) and specified in the [v0.3.0 product spec](specs/v0.3.0.md) and [technical spec](specs/v0.3.0-technical-spec.md), using `Content/Data/HeroMovement.json` and `Content/Data/HeroAnimation.json` (32 clips at HEAD; originally 27 at the 27 December Round 2–3 review).

- **Verified working state:** At the 27 December Round 2–3 editor-reviewed floor: 1.68 m Hua Yan (`34 cm` capsule radius, `90 cm` half-height); walk, jog and sprint at `1.4`, `3.8` and `5.9 m/s` (`1.9`, `3.0` and `3.75 steps/s`); `540`, `480` and `300°/s` turns with `0.1 s` / `35°` torso lead; `27` clips; starts in `0.20`, `0.25` and `0.38 s`; planted stops without a braking skid in `0.18`, `0.20` and `0.25 s`; `0.3 s` gait change; `0.65 s` sprint reversal pivot (`≥120°`; `0.47 s` for jog reversal); `0.45 m` step-up (`48°` walkable slope); `1`, `2` and `3`-tread stairs (`2.0`, `3.0` and `3.75 steps/s`); `0.55 m` / `0.67 s` jump (`0.15 s` buffer, `0.10 s` coyote, `0.16 s` non-locking landing); `3.5 m` hero-traced doors with waiting leaves (`EC-3`); furniture steering (`EC-2`); ledge step-back (`EC-7`); water rescue to last safe ground (`EC-4`); separate `IMC_Hero` keybinds (`Q` swaps shoulder, `Home` returns to start; keys fixed). On `main` at HEAD, live `HeroMovement.json`, `HeroAnimation.json` and hero code already carry the unaccepted 28 December trial updates summarized under *Under review* below (`32` clips, `3.3 steps/s` level-ground jog trial with stair jog kept at `3.0`, `260`/`580`/`400°/s` turns with walk corner slowdown, `0.077 s` / `24°` torso lead, wall auto-stop / slant-slide / post steering, cancelled-pivot and interrupted-corner handling, and local hip/upper-thigh weight repair under the 28 December [DEC-173](decisions.md#playable-hero) clarification).
- **Verification:** On the 27 December Round 2–3 baseline, all 155/155 headless automated `Murim` tests passed (including `T-CORE-21`–`T-CORE-26`, `T-ENG-36`–`T-ENG-41` and `T-ENG-47`–`T-ENG-55`), and Round 2–3 [PROC-004 editor captures](reviews/v0.3.0/README.md) (Round 3 on changed views only) received "Accept with notes" from both the Designer and the independent Art Reviewer on Epic and Low. At HEAD, the headless `Murim` suite has grown to 263 declared tests (`80` in `MurimCore` and `183` in `MurimGameTests`, plus `1` renderer-dependent `NonNullRHI` test `MurimTools.RenderUiPreviewSheet`): `262/262` passed at `b65dff757` before `a64a7fd64` added `HeroLegs.SandalsLeavingSupport` and regressed `HeroLegs.SlidesAlongWalls` (`12/13` in the targeted rerun; open High blocker in [technical debt](tech-debt.md#unresolved-blockers); no full 263-test run yet). The 28 December [stride and turn follow-up](reviews/v0.3.0/stride-and-cuts.md#visual-review) also passed a working editor `PROC-004` offscreen still check by the Designer and independent Art Reviewer; real-time playback, live HUD readability, packaged play and owner acceptance remain open.
- **Known limits:** **No packaged Win64 build exists yet**, no current visual baseline is locked, and every number stays a [DEC-167](decisions.md#visual-production-contract) trial. In Round 2 the Designer provisionally marked movement as a whole behind the target (no PBZ movement clip is listed in the character standard yet). An occasional 1–2 frame early foot lift appears when sprinting up stairs; keys cannot be rebound yet. (The earlier `3.2 cm` jog-jump push-off slip was reduced to `≤1.70 cm` in the [PR 106 movement study](reviews/v0.3.0/movement-106.md).) Open PR #120/#124 movement findings tracked in [technical debt](tech-debt.md) include the `HeroLegs.SlidesAlongWalls` 50° leg jolt beside a 25° wall, wall-reversal crossed ankles and hand penetration, a 60 Hz shop-approach foot flick, and hair-end bending.
- **Under review:** Four merged passes await owner sign-off: (1) the 27 December [PR 106 movement study](reviews/v0.3.0/movement-106.md) lowered `walkTurnDegPerSec` from `540` to `260°/s` with sharp-corner walk slowdown, added jog stop/pivot clips (`31` clips) and reduced jump push-off slide; (2) the 28 December [running rework](reviews/v0.3.0/running-rework.md) expanded to `32` clips (replacing `JumpRise` with `JumpRunL`/`JumpRunR`), updated pose and added wall auto-stop (`4–30 cm` short of walls, shut doors and corners), slant-sliding and post steering; (3) the 28 December [reference match](reviews/v0.3.0/reference-match.md) increased corner turn rates (`580` vs `480°/s` at a jog, `400` vs `300°/s` at a sprint), shortened torso lead (`0.077 s` / `24°`), lowered arms and added streaming hair; (4) the 28 December [stride and turn follow-up](reviews/v0.3.0/stride-and-cuts.md) trials `3.3 steps/s` on level ground at `3.8 m/s` (keeping stair jog at `3.0`), applies the local hip/upper-thigh weight repair under [DEC-173](decisions.md#playable-hero) and refines planted-leg loading, cancelled pivots, interrupted corners and departing-heel clearance. The owner has yet to accept a new current baseline.

**v0.5.0 (*qinggong*) and v0.6.0 (combat).** **No in-engine current baseline exists yet.** The sections below for those milestones remain target baseline proposals and trial values.

## What Phantom Blade Zero does

Each row carries a label. The [evidence section](#evidence-and-limits) explains how far to trust each one.

- **Official**: S-GAME patch notes or interviews.
- **Reported**: a named reviewer, a mod author stating the game's default value, or a copy of the in-game Help text that we could not check in the game.
- **Measured**: read by us, frame by frame, from official trailers. Almost all come from one January 2025 build.
- **Unknown**: no usable evidence. Do not fill the gap with a guess and call it PBZ.

**H** is one standing body height, hat included for PBZ. It lets a speed or distance carry over to a hero of another size.

### On foot

| Behaviour | Value | Label |
|---|---|---|
| Gaits | Walk, jog and sprint, plus crouch. Jog is the default on keyboard | Reported · [allthings.how][ath] |
| Keyboard walk | Left Alt switches between walk and jog. Attacks, blocks and dodges cancel it | Reported · [allthings.how][ath], [mod 1632][n1632], [mod 56][n56] |
| Sprint | Hold Left Shift while moving. A tap of the same key dodges | Reported · Help text copied by [Wikily][help] |
| Sprint cost | None. There is no stamina bar | Reported · [Game Informer][gi] |
| Second sprint tier | Starts after 2 s of sprinting, once bought as a skill | Reported · [mod 602][n602] |
| Sprint speed and rhythm | 3.5 H/s at 3.75 steps/s, torso about 27° forward | Measured · one run |
| Full sprint from a low crouch | 380 ms from the first driving step | Measured · once |
| Sprint to zero | 250 ms, with one braking skid of about 0.25 H | Measured · once |
| Facing | The torso turns first, then the legs drive | Measured · twice |
| Slowing between gaits | Speed drops "all at once". The body slides sideways through turns | Reported · [mod 602][n602] |
| Sprint into a locked retreat | 380 ms from full sprint to backing away at full pace | Measured · once |
| Speeds in m/s in the retail game, acceleration curve, turn rate, 180° sprint turns | | **Unknown** |

### Obstacles, jumps and height

| Behaviour | Value | Label |
|---|---|---|
| Low rocks and steps | Snagged the hero at launch. The 28 November patch "improved movement over small rocks, low steps, and gentle slopes". No retest found | Reported · [IGN][ign]. Official · [1.0304629][patch] |
| Automatic vault | Obstacles 0.75–1.55 m high, "and not even all of those" | Reported · [mod 793][n793] |
| Free jump | Available anywhere, very low | Reported · [Worthplaying][wp] |
| Jump timing | A press just before or after landing is lost. Jumping is blocked for about 0.25 s after each landing | Reported · [mod 455][n455] |
| Climb and wall-run | Prompted, at marked surfaces | Reported · [allthings.how][climb] |
| Lethal fall | 20 m. Some short drops also kill at once | Reported · [mod 56][n56], [mod 895][n895] |
| Jump height, air time, fall damage below 20 m, swimming | | **Unknown** |

### In combat

| Behaviour | Value | Label |
|---|---|---|
| Evade | A directional step, or a backstep with no direction held. Up to three in a row, at no cost | Reported · [mod 455][n455], [Push Square][push], [Wikily][help] |
| Evade travel | Median 250 ms over 1.4 H. A low upright glide in all seven samples, never a roll | Measured · 7 timed, 3 for distance |
| Evade protection | 0.25 s from the start of the dodge. The perfect-dodge window is 0.15 s | Reported · [mod 1853][n1853], [mod 294][n294] |
| Perfect deflect window | 333, 267, 267 and 200 ms from easiest to hardest difficulty | Reported · [mod 1853][n1853], [mod 28][n28] |
| Mashing guard | A second press within 0.4 s shrinks the window. A third closes it | Reported · [mod 96][n96] |
| Contact hold | About 150 ms on a perfect deflect, 50 ms on a light one. The fighters slow and the world keeps moving | Measured · 4 each |
| *Ghoststep* | A correct answer to a marked attack puts the hero behind the attacker | Reported · [Wikily][help] |
| Facing a locked opponent | Backs away at 2.1 H/s and 2.9 steps/s, near upright | Measured · 3 runs |
| Attack rhythm | 2.1–4.3 strikes per second within a string | Measured · 4 strings |
| Leaving an attack | Reviewers say attacks cancel into guard at once ([Worthplaying][wp], [Gamefa][gamefa]). One mod author says guard waits for the swing to end while dodge mostly works at once ([KintaroModding][cancel]). Another says a dodge has to wait too ([mod 105][n105]) | Reported, **disputed** |
| Lunge | One thrust covered at least 1.3 H in about 170 ms | Measured · once |
| Pushback | Defenders are driven back step by step, and bosses can pin the player at the edge of an arena | Reported · [3DM review][tdm] |
| Typical lunge range, pushback and *Ghoststep* distances, cancel points, input delay | | **Unknown** |

S-GAME credits the smoothness to [cutting recovery short and recording several versions of many moves][a9vg] so they join (2024, our translation). That is a claim about animation coverage as much as speed.

## Starting values for Murim

Values assume a hero 1.68 m tall, the height of [Hua Yan](../ArtSource/ART_README.md), who is now the playable v0.3.0 hero under [DEC-173](decisions.md#playable-hero). Scale speeds and distances by height for another hero. **PBZ** means the value follows evidence above. **Murim** means we chose it to fit this world and PBZ says nothing useful.

### v0.3.0 · On foot

| Item | Try first | Basis |
|---|---|---|
| Walk | 1.4 m/s. Alt toggles it, and it survives doors, stairs and actions | Murim, correcting PBZ |
| Jog, the default | 3.8 m/s at about 3 steps/s | Murim. Sits between the measured retreat and sprint |
| Sprint | **5.9 m/s** at 3.75 steps/s. Test 5.0–6.7 | PBZ, 3.5 H/s |
| Start | Full sprint 0.38 s after the first drive, in about 1.1 m. Full jog in 0.25 s | PBZ for sprint, Murim for jog |
| Stop | 0.25 s from sprint, in about 0.75 m. 0.20 s from a jog. Every step planted. PBZ's braking skid needs [approval](#decisions-for-the-owner) | PBZ for sprint, Murim for jog |
| Turn | Torso leads. Sprint to full sprint the other way in about 0.65 s, which is the stop plus the start, through a plant and pivot. No sideways glide | Murim |
| Gait change | Ease between speeds over 0.2–0.4 s | Murim, correcting PBZ |
| Low obstacles | Walk over sills, kerbs, steps and rubble up to **0.45 m** with no input and no halt. Steer past stools, chests and low tables instead of climbing them | Murim, correcting PBZ |
| Body | No wider than 0.8 m and about 1.8 m tall, the size the city's routes were checked with | Murim geometry |
| Sprint cost | None outside combat | PBZ |
| Jump, if in scope | About 0.55 m high and 0.67 s in the air. Accept a press up to 0.15 s before landing and 0.10 s after leaving an edge. No landing lockout | Murim, correcting PBZ |

**Stairs need their own rule.** Shuangjin's public flights have a median tread depth of 29.5 cm and rises of up to 17.9 cm. Jogging at 3.8 m/s and touching every tread would take 13 steps a second. Change the stride instead, then place the feet:

| Gait | Treads per step | Steps/s | Horizontal speed |
|---|---|---|---|
| Walk | 1 | 2.0 | 0.6 m/s |
| Jog | 2 | 3.0 | 1.8 m/s |
| Sprint | 3 | 3.75 | 3.3 m/s |

House porches and indoor timber flights use one sloping collision surface under the treads. Place the feet on the steps the player can see.

### v0.5.0 · *Qinggong*

| Item | Try first | Basis |
|---|---|---|
| Vault | Any sound edge from **0.45 to 1.55 m**, with no gap above the step-over height. Covers the city's 0.9–1.2 m rails and posts | PBZ upper limit, Murim lower limit |
| Climb and wall-run | Any wall that meets a stated height and surface rule. No paint, scratches or prompt | Murim, against PBZ |
| First reach goal | The wall top of an ordinary one-storey house, 3.85–4.2 m above its floor. Add the step up from the street, and the eave that juts out in the way | Murim geometry |
| Roof leap | The 37 surveyed roof links need no more than 1.95 m. Clearing 5.4 m would reach the nearest neighbour of about 90% of buildings. At sprint speed that takes 0.92 s in the air and a rise of about 1 m | Murim geometry |
| Falls | One rule based on height that the player can learn. No hidden kill volume on a short drop | Murim, against PBZ |

The [vision](vision.md#2-travel-and-cultivation) introduces vaulting with *qinggong*. Until then the hero needs a readable way round anything too tall to step or jump over. Swimming, mounts and boats also arrive in later work and are outside this file.

### v0.6.0 · Combat

| Item | Try first | Basis |
|---|---|---|
| Evade | A step of 2.35 m over 0.25 s, up to three in a row. Test 1.9–2.7 m. Keep the feet under the body | PBZ, 1.4 H |
| Evade protection | 0.25 s, with a 0.15 s perfect window inside it | PBZ |
| Deflect | 0.27 s perfect window, opening on the press. Shrink it for a second press within 0.4 s | PBZ, second difficulty |
| Contact hold | 0.05 s light, 0.15 s perfect, on the two fighters only | PBZ |
| Retreat while locked | 3.5 m/s | PBZ, 2.1 H/s |
| Assisted lunge | At most 2.2 m. End on a planted foot. Stop at walls, ledges and doorways | Murim limit. The one PBZ lunge we measured went at least this far |
| Leaving a move | State when guard, evade, the next attack and a stop become available for **every** move | Murim. PBZ evidence conflicts |
| Reward for a correct answer | A visible pivot or passing step to the flank | Murim, in place of the teleport |
| Attackers at once | One in melee, then tune upward | PBZ, one author · [mod 1547][n1547] |

Store timings in seconds. PBZ's deflect values are counted in thirtieths of a second, and some guides have already misread them as sixtieths.

Rooms limit all of this. An ordinary room is about 4 m on its short side, so one full evade from the middle reaches the wall. Shorten the travel before contact and keep the protection. Give a cornered player a way out.

## Where Murim should differ

1. **General rules over marked spots.** If one ledge at a given height can be climbed, they all can.
2. **No snagging.** Test every sill, bridge step, quay edge and market crate on the walk, in both directions.
3. **Never discard an intention.** Hold an early jump press. Keep the walk toggle. Carry a sprint through an open door or a vault.
4. **Keep aim, body turn, lunge and lock as four separate settings.** PBZ's clearest retail complaint is a target that changes without being asked. See the [camera baseline](camera-baseline.md#lock-on-v060).
5. **Feet before speed.** If the animation cannot hold a contact at the trial speed, lower the speed.
6. **No locked sprint.** PBZ sells its fastest run as a skill. In a world this large, give everyone the full speed from the start.

## Controls

Murim uses [mouse and keyboard only](vision.md#out-of-scope--deferred) for now. PBZ's layout is a useful reference because action players will already know it. In v0.3.0, the hero uses a separate input context (`IMC_Hero`) alongside the inspection camera (`IMC_LiveCity`), with F9 switching between them in development builds.

| Action | PBZ default | v0.3.0 (`IMC_Hero`) | Inspection (`IMC_LiveCity`) | Target / notes |
|---|---|---|---|---|
| Move, look | WASD, mouse | WASD, mouse | WASD, mouse (flight) | Keep |
| Sprint | Hold Left Shift | Shift (hold or toggle setting) | Shift (multiplies flight speed) | Keep |
| Evade | Tap Left Shift | None | None | Decide at v0.6.0. Sharing the key means either a delay to tell tap from hold, or a step before every sprint |
| Walk | Left Alt toggle | Alt toggle (survives doors, stairs, jumps) | Alt (slows flight) | Keep |
| Jump, *qinggong* | Space | Space (ground jump) | Space (fly up) | Extend to *qinggong* at v0.5.0 |
| Crouch | C | None | C (fly down) | C, if stealth is in scope |
| Interact | E | E (hero-traced doors) | E (doors) | Keep |
| Swap shoulder | None | Q | None | Implemented in v0.3.0 |
| Return to start | None | Home | Home | Implemented in v0.3.0 |
| Light, heavy, guard | Left mouse, F, right mouse | None | None | Free to use at v0.6.0 |
| Lock on | Middle mouse | None | None | Middle mouse at v0.6.0 |

PBZ lets players rebind most keys but locks WASD. Murim's keys remain fixed in v0.3.0. See [decision 6](#decisions-for-the-owner).

## Checks

Verify each check with deterministic automated tests under [PROC-002](decisions.md#standing-rules) and give it a test ID in the version spec; [DEC-171](decisions.md#automated-playtests-retired) retired automated packaged playtests as PR and release gates. For v0.3.0 on-foot movement, `T-CORE-21`–`T-CORE-26`, `T-ENG-36`–`T-ENG-41` and `T-ENG-47`–`T-ENG-55` enforce the current floor ([technical spec](specs/v0.3.0-technical-spec.md#test-plan)). Record the build, preset, time step, hero height and start pose. Test at fixed steps of 1/30, 1/60 and 1/120 s.

| Check | Pass when |
|---|---|
| Speed and rhythm | On flat ground each gait holds its set speed within 3% and its step rate within 5%, at all three time steps |
| Start, stop, reverse | Times are within 50 ms of the spec, for jog and sprint |
| Foot contact | No planted foot drifts more than 3 cm on flat ground, a ramp and stairs, through 90° and 180° turns and every gait change |
| Snagging | On every registered route, and across a list of sills, bridge steps, quay edges, kerbs and crates, speed never falls below 80% of the set speed for more than 0.1 s. Cross each at 0°, 30° and 60°, and 0.6 m either side of centre. The existing routes avoid clutter, so they are not enough alone |
| Furniture | Pushing into a stool, chest or low table for 2 s never lifts the hero onto it |
| Doors and stairs | At each gait, through an open 1.6 m door, then up **and down** a public flight, a house porch and an indoor flight. The hero is never stuck, never leaves the ground and keeps the set stair speed within 10% |
| Walk toggle | Still walking after a door, a flight of stairs and a jump |
| Jump | Height and air time are within 5% of the spec. Every press inside the early and late windows produces a jump |
| Input delay | Record the time from key press to first visible motion at v0.3.0. Later builds may add no more than one frame at 60 fps |
| Evade near a wall | From 0.5 m, in eight directions, there is no clipping and the full protection time remains |
| Readability | The [action row](visual-fidelity.md#required-visual-checks) passes with pale and dark cloth, effects reduced and restored |

Mark evade and deflect as **DEFERRED** at v0.3.0 and name combat as the dependency.

## Decisions for the owner

1. **Does PBZ guide how Murim feels, or only how it looks?** Current rules adopt it for composition, light, material and silhouette. The older combat decision named other games. This file assumes feel as well, and needs your approval as a standing decision. *(Open. [DEC-173](decisions.md#playable-hero) used these trial numbers to start v0.3.0 without adopting PBZ feel as a standing rule.)*
2. **Which moves ship in v0.3.0?** The roadmap says "on foot". The retired roadmap listed walk, run, jump, stairs, doors, safe landings and rest spots. Recommended: walk, jog, sprint, stairs, doors and a small jump. Leave crouch until something uses stealth. *(Open. The recommended set minus crouch is implemented as a trial in v0.3.0.)*
3. **Who is the v0.3.0 hero, and where do the animations come from?** *(Hero identity settled for v0.3.0 by [DEC-173](decisions.md#playable-hero): Hua Yan is the playable hero, with her game rig and 32 locomotion clips imported under `/Game/Characters/HuaYan`. Finished animation and visual approval remain open.)*
4. **What happens at an edge?** v0.3.0 already has quays, terraces, open water and a map boundary. Recommended: the hero can fall, always lands or surfaces alive, and returns to the last safe ground from water. *(Open. Implemented as a trial in v0.3.0 with ledge step-back, `EC-7`, and water rescue, `EC-4`.)*
5. **How do doors work for a running hero?** They start shut and take 0.45–0.75 s to open with E. Recommended: E while running opens the door in time to pass without stopping. *(Open. Implemented as a trial in v0.3.0 with `3.5 m` hero-traced reach and waiting leaves, `EC-3`.)*
6. **Should players be able to rebind keys?** v0.2.0 fixed them. Recommended: yes, all of them, with hold and toggle for sprint. *(Open; key rebinding is not built in v0.3.0, while sprint hold/toggle is.)*
7. **May a sprint stop use one short skid?** PBZ's lasts about 0.25 H, or 0.4 m for our hero. The character standard rejects foot slide without exception. Recommended: allow it for the braking foot only. *(Open; built without a braking skid in v0.3.0 pending decision.)*
8. **Can an ordinary hero climb a waist-high wall before learning *qinggong*?** Recommended: yes, slowly and with hands. *Qinggong* then makes it fast. *(Open; not built in v0.3.0.)*

## Evidence and limits

**PBZ was released on 28–29 October 2026.** Patch 1.0304629, live 28 November, is the latest we found. Reviews and most mod values were written before it and have not been rechecked since.

**Mod pages.** We found no official value for any timing. Mod authors state the defaults their tools restore. We read their public descriptions on 26 December and downloaded no mod, game file or data. The dodge and deflect windows have at least two authors in agreement. The vault range, lethal fall, landing lockout and attacker limit rest on one each. All describe the Steam version.

**Measurements.** We read 60 fps frames from official Steam trailers. Nearly every number comes from the [Year of the Snake gameplay trailer][steam], a January 2025 build that predates retail by 21 months. No retail trailer shows the hero moving on solid ground with the HUD on. Reading error is about ±2 frames per event, ±12% on speed and ±20% on evade distance. Our sprint works out at about 6.5 m/s for a 1.85 m hero. One mod sorts anything from 7 m/s up as a sprint, so the retail speed may be higher. These describe what is seen. They cannot reveal input timing or cancel points.

| Sample | Times in the trailer |
|---|---|
| Sprint, start and stop | 3:54.1–3:56.9 |
| Retreat while locked | 3:57.2, 4:20.7, 4:45.9 |
| Evades | 1:28.1, 2:36.7, 3:53.5, 4:09.7, 4:14.1, 4:21.7, 4:44.0 |
| Perfect deflect holds | 3:41.8, 4:02.2, 4:29.7, 4:48.5 |
| Light deflect holds | 3:58.9, 4:00.1, 4:39.9, 4:41.0 |
| Strike strings | 1:19.1, 2:20.6, 3:45.0, 4:31.7 |
| Lunge | 1:19.0 |

**Best next step.** Capture retail PBZ on flat paving at 60 fps with the HUD on: walk, jog, sprint, standing starts, stops, 90° and 180° turns, free jump, and evades in four directions. Five repeats of each would replace every single-sample row above.

**City figures** come from the v0.2.21 survey and staged placement data for Shuangjin. Eave gaps use the largest permitted overhang, so real gaps are equal or wider. Repeat them against cooked collision before relying on them.

Follow [ART-RULE-003](decisions.md#art-sourcing-rules). Study timing and intent. Never copy, trace or extract PBZ animation, data or code.

[ath]: https://allthings.how/phantom-blade-zero-controls/
[climb]: https://allthings.how/phantom-blade-zero-how-to-climb-walls/
[help]: https://wikily.gg/phantom-blade-zero/help
[gi]: https://gameinformer.com/tips-tricks/2026/10/27/phantom-blade-tips-and-tricks-for-new-players-we-wish-we-knew-before
[ign]: https://www.ign.com/articles/phantom-blade-zero-review
[wp]: https://worthplaying.com/article/2026/11/5/reviews/151360-pc-review-phantom-blade-zero/
[gamefa]: https://en.gamefa.com/3408/phantom-blade-zero-review/
[tdm]: https://www.163.com/dy/article/LA5GJ08P0526D8LR.html
[cancel]: https://openmods.nexus/mods/kintaromodding/phantombladezero_animationcancel
[push]: https://www.pushsquare.com/reviews/ps5/phantom-blade-zero
[patch]: https://pbz.s-game.com/en-US/news/patch-notes-1-0304629/
[a9vg]: https://www.a9vg.com/article/223860
[steam]: https://store.steampowered.com/app/4115450/Phantom_Blade_Zero/
[n28]: https://www.nexusmods.com/phantombladezero/mods/28
[n56]: https://www.nexusmods.com/phantombladezero/mods/56
[n96]: https://www.nexusmods.com/phantombladezero/mods/96
[n105]: https://www.nexusmods.com/phantombladezero/mods/105
[n294]: https://www.nexusmods.com/phantombladezero/mods/294
[n455]: https://www.nexusmods.com/phantombladezero/mods/455
[n602]: https://www.nexusmods.com/phantombladezero/mods/602
[n793]: https://www.nexusmods.com/phantombladezero/mods/793
[n895]: https://www.nexusmods.com/phantombladezero/mods/895
[n1547]: https://www.nexusmods.com/phantombladezero/mods/1547
[n1632]: https://www.nexusmods.com/phantombladezero/mods/1632
[n1853]: https://www.nexusmods.com/phantombladezero/mods/1853
