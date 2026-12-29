# Camera behaviour baseline

**Target baseline** · Drawn from *Phantom Blade Zero* · 26 December 2026 · Standing camera reference and Decisions 1–5 proposed, awaiting owner approval; v0.3.0 shoulder camera implemented as trials under [DEC-173](decisions.md#playable-hero) · [Target and current baselines](decisions.md#target-and-current-baselines) · [Current baseline](#current-baseline) · [Movement baseline](movement-baseline.md) · [Flight baseline](flight-baseline.md) · [Starting values](#starting-values-for-murim) · [Behaviour](#behaviour) · [Checks](#checks) · [Decisions needed](#decisions-for-the-owner) · [Evidence](#evidence-and-limits)

Use this file as the **target baseline** for camera behaviour across the v0.3.0 shoulder camera, v0.5.0 roof and boat travel, and v0.6.0 lock-on. It records what *Phantom Blade Zero* (PBZ) does, what Murim should keep, and a first set of values to try, alongside the verified [current baseline](#current-baseline) built so far. Follow [Target and current baselines](decisions.md#target-and-current-baselines) to keep aspirational targets separate from the non-regression floor.

**Take the framing. Leave the automation.** PBZ uses a 75° lens for normal play, sets the hero left of centre and lets a target drift inside a loose zone. Those choices suit Murim's streets. Its most common camera complaints concern turns the player did not ask for, targets that swap in a crowd, corners that hide the fight and nausea while running.

**What binds.** [Art direction](art-direction.md#4-camera-and-visual-hierarchy) sets an over-the-shoulder view 2–6 m behind the hero, or 1.5–5 m indoors, and leaves the lens and arm to each version spec. [Combat](art-direction.md#10-combat-traversal-and-motion) must keep the player in control. The [75° lens](city-life-contract.md#proof-and-independent-acceptance) is fixed for registered study cameras only. The numbers below are trials under [DEC-167](decisions.md#visual-production-contract) until a paired spec adopts them; under [DEC-173](decisions.md#playable-hero), the [v0.3.0 spec](specs/v0.3.0.md) adopts the v0.3.0 shoulder-camera numbers as trials for its own checks while leaving standing PBZ camera adoption and [Decisions 1–5](#decisions-for-the-owner) open. Where a value here meets a current requirement, the requirement stands until the owner changes it.

## Current baseline

**v0.3.0 · Shoulder camera (current editor-verified non-regression floor; trial status, unpacked).** Implemented under [DEC-173](decisions.md#playable-hero) and specified in the [v0.3.0 product spec](specs/v0.3.0.md) and [technical spec](specs/v0.3.0-technical-spec.md), driven by `Content/Data/HeroCamera.json`, `FMurimHeroCameraModel` and `UMurimHeroCameraComponent` (subclassing `UCameraComponent` directly with 120 Hz fixed world-probe steps and 240 Hz pure model substeps, not `USpringArmComponent`).

- **Verified working state:** Steady `75°` horizontal FOV at 16:9 (`65–95°` setting, vertical angle held across aspect ratios); `-70°` to `+50°` pitch; explore `3.5 m` distance / `0.75 m` offset, sprint `4.0 m` / `0.75 m` (`≤1.0 m` trail, `6.0 m` cap, `0.85–1.25` distance scale), room `2.5 m` / `0.35 m`; follow point at `1.4 m` (`-3°` rest tilt); `0.7 s` distance change and `0.5 s` reversal wait; `18 cm` probe radius (`8 cm` near clip); instant pull-in with `0.2 s` clear wait and `0.4 s` return; below `1.5 m` raises follow point to `1.58 m` and centres offset; hero fade from `100 cm` to `45 cm`; `1.5 s` wait / `45°/s` recentring off by default; `Q` shoulder swap (`0.45 s`); v0.3.0 `F-10` clutter rules (`40 cm` max rest nudge, large solid furniture blocks, small clutter passes without fading); implemented comfort settings (FOV, distance scale, recentring, shoulder side, motion blur and sprint hold/toggle, alongside shared mouse sensitivity and invert Y).
- **Verification:** The 35 dedicated hero-camera automated tests (`T-CORE-27`–`T-CORE-31`, 14 tests in `MurimCore`; `T-ENG-42`–`T-ENG-46`, 21 tests in `MurimGame`) passed in the 27 December 155/155 headless `Murim` suite, and all 36 (`15` in `MurimCore` after PR #111 added `T_CORE_31_ContractsAndEdges` + `21` in `MurimGameTests` after PR #123 split the test module) passed through PR #124's 262/262 run (`b65dff757`). The [later movement run](reviews/v0.3.0/turn-recovery.md#verification) passed 266/266 headless tests, including `HeroLegs.SlidesAlongWalls`. The saved `bHeroLeftShoulder` sensitivity in `CaptureSidecarTelemetry` remains in [technical debt](tech-debt.md). `Content/Data/HeroCamera.json` is unchanged since the v0.3.0 review. Round 2–3 [PROC-004 editor captures](reviews/v0.3.0/README.md) (`T-ART-03`; Round 3 on changed views only) received "Accept with notes" from both the Designer and the independent Art Reviewer on Epic and Low.
- **Known limits:** **No packaged Win64 build exists yet**, no current visual baseline is locked, and every number stays a [DEC-167](decisions.md#visual-production-contract) trial. Normal play reaches about `5 m` at most (`4 m` sprint at `1.25` scale), so the `6 m` check uses a marked test distance. Looking `45–60°` aside on narrow stairs can pull the lens in `1–1.8 m` in one frame when the side wall interposes. Small clutter passes without fading; fade start (`1 m`) and the `2 m` check remain open in [v0.3.0 open questions](specs/v0.3.0.md#open-questions).

**v0.5.0 (roofs, falls, boats, mounts), v0.6.0 (combat, lock-on, shake) and cinematics.** **No in-engine current baseline exists yet.** `AMurimGhostCamera` is a development inspection camera (`F9`), not a hero camera baseline.

## What Phantom Blade Zero does

Labels follow the [movement baseline](movement-baseline.md#what-phantom-blade-zero-does): **Official**, **Reported**, **Measured** and **Unknown**. Distances assume a hero 1.80 m tall and a 75° lens.

### Lens and framing

| Behaviour | Value | Label |
|---|---|---|
| Field of view | 75 in normal play | Reported · [mod 511][n511], [mod 367][n367], [mod 107][n107] |
| Lens in a sprint | Stays at 75 | Reported · [mod 511][n511] |
| Which axis | Horizontal at 16:9, about 47° vertical. Of 18 shots we reconstructed, 10 fit 75° horizontal best, one of them tied with 65°. The other 8 fit another angle or were unreliable. The clearest three point to 72–79° | Measured |
| Wider screens | The vertical view stays the same and the sides extend. Shown for 21:9 | Measured · one [ComputerBase][cb] pair |
| Holding a deflect | Tightens to 60 | Reported · [KintaroModding][openmods] |
| Follow distance | 350, easing to 400 in a sprint. Units are assumed to be centimetres | Reported · [mod 367][n367], [KintaroModding][openmods] |
| Trailing behind the hero | Up to 300 more | Reported · [mod 367][n367] |
| Standing still | Hero about 59% of frame height, centred 36% from the left | Measured · one retail frame from [ComputerBase][cb], with a prompt on screen |
| In combat | Hero 41.5% of frame height, centred 41% from the left, at about 5.0 m. The middle half of samples runs 4.7–5.5 m | Measured · 64 frames, 45 for height |
| Lens height and tilt | Median 2.1 m up and 5.5° down. Range 1.5–2.2 m, and 9° down to 1° up | Measured · 11 frames from 7 shots |
| Side | Hero left of centre in 62 of 64 combat frames. No lasting swap to the right | Measured |
| Giant opponent | About 10.7 m from the hero, in one trailer shot without a HUD | Measured · once |

**One fixed sideways offset could explain both framings.** A camera about 0.75 m to the hero's right puts the hero 36% across at 3.5 m and 40% across at 5 m. Separately, [mod 511][n511] says a shift of about 80 cm centres the hero. Our footage is weaker support. Combat frames have a median of 0.66 m, but single frames run from about −0.5 to 1.5 m as the hero moves, and a run, a cave and a giant opponent do not fit. Treat 0.75 m as a good first trial, not a known PBZ setting.

The [earlier proposal](proposals/phantom-blade-zero.md#13--frame-the-traveller-in-motion) placed the traveller near the left third at three-fifths to two-thirds of frame height. That matches the two reference stills and a standing hero. It does not describe PBZ combat, which is wider.

### Motion and automation

| Behaviour | Value | Label |
|---|---|---|
| Sideways sprint, locked on | Hero slides 16% of the frame in about 0.5 s. On stopping, he swings back past his starting point within 0.7 s | Measured · once |
| Evade, locked on | Hero slides 17% in 0.3 s, returns in about 0.45 s, overshoots to the middle and settles about 2.4 s after the evade | Measured · once |
| Turning behind the hero | Starts about 0.7 s into a sprint. A delayed version also runs while walking | Reported · [mod 367][n367], [mod 161][n161] |
| Unlocked combat | Turns toward nearby enemies | Reported · [mod 161][n161] |
| Assist setting | Since 28 November, strong turning can be limited to moments when the player is attacking. Small adjustments remain | Official · [1.0304629][patch] |
| Lock-on | The target may drift across the middle, about 45–65% of frame width, before the view turns. Turning reaches roughly 36–59° per second when the target strays left and only 8–10° on the right. These figures include the hero's own movement and any stick input | Measured · one fight |
| Changing target | Mouse movement can switch targets. A setting of 0 turns that off | Official · [1.0304629][patch] |
| Walls and slopes | The camera jumps closer | Reported · [mod 107][n107] |
| Cinematic into play | One continuous move of 1.6–2.8 s, with the HUD last | Measured · twice |
| Play into cinematic | A hard cut twice. One execution had no cut | Measured |
| Shake | Short bursts of 0.1–0.5 s, moving the picture 0.5–1.5% of its width. Low confidence | Measured |
| Options | Sensitivity, inversion, shake from 0 to 100, motion blur, three lock-on toggles | Reported · [ComputerBase][cb] menu captures, allthings.how on [controls][ath] and [display][athpc] |
| Missing options | No field of view or distance slider | Reported · [TechPowerUp][tpu] for field of view, [mod 44][n44] for both |
| Tilt limits, lock range, turn speed, wall recovery, hero fading, stealth and aiming views | | **Unknown** |

### What reviewers dislike

| Complaint | Source |
|---|---|
| Pushed into a corner, "you can't see what's going on" | [GamesCreed][gc] |
| The view "frequently struggles to keep up" | [Gamefa][gamefa] |
| Unlocked attacks drag the view toward a target the player did not pick | [A9VG forum][a9bbs], one player |
| Motion sickness while exploring. The mod steadies the hero and stops the automatic turn | [Mod 367][n367], its author |

These reviews predate the November patch. We found no assessment of the camera since.

## Starting values for Murim

Values assume a 16:9 view and a hero 1.68 m tall, the height of [Hua Yan](../ArtSource/ART_README.md). Always quote the lens with its aspect ratio: 75° horizontal at 16:9 is **46.7° vertical**. Hold the vertical angle on other screens, as Unreal 5.8 does by default.

**Distance** runs level from the lens to the hero's upright axis, along the view. The camera orbits a **follow point** on that axis, 1.4 m up, or 1.5 m in combat. Heights and tilts below describe the view at rest. After that the mouse decides, between 70° down and 50° up.

| Situation | Distance | Sideways offset | Lens height and tilt | Hero fills | Hero centred at |
|---|---|---|---|---|---|
| Standing, walking, jogging | **3.5 m** | 0.75 m | 1.6 m, 3° down | 56% | 36% |
| Sprinting | **4.0 m**, plus at most 1.0 m of trailing | 0.75 m | 1.6 m, 3° down | 49%, never under 39% | 38–40% |
| Combat, v0.6.0 | **4.7 m** | 0.75 m | 1.95 m, 5.5° down | 41% | 40% |
| Rooms | **2.5 m**, or what fits | 0.35 m or less | 1.5 m, 3° down | 78% of the frame's height, feet cut off | 41% |

- **Lens.** Hold 75° in every gait, as PBZ is reported to do. Offer a setting from 65° to 95°.
- **Trailing.** PBZ's reported 3 m on top of a 4 m sprint distance would pass our 6 m limit. Cap it at 1 m.
- **Combat distance** gives a 1.68 m hero the same share of the frame as PBZ's.
- **Changing distance.** Take 0.6–0.8 s, and wait 0.5 s before reversing, so stop-start movement does not pump the view. These are Murim choices.

### How close is too close

At 75° the picture is only 1.73 m tall at a distance of 2 m.

| Distance | 1.5 m | 2 m | 3 m | 4 m | 5 m | 6 m |
|---|---|---|---|---|---|---|
| 1.68 m hero fills | 130% | 97% | 65% | 49% | 39% | 32% |

The [action check](visual-fidelity.md#required-visual-checks) asks for the leading foot at 2 m. At rest it is cut off. The whole figure just fits if the lens stays 1.55 m up and tilts 14° down. An orbiting camera has to look about 32° down to show the feet at 2 m, 9° at 3 m, and shows them level at 3.5 m. See [decision 3](#decisions-for-the-owner).

## Behaviour

### Control

1. **The mouse always wins.** Any look input stops an automatic turn at once.
2. **No turn without a request.** Recentring behind the hero is off by default with a mouse. When switched on, wait 1.5 s after the last look input and turn gently.
3. **Apply look input directly.** Smooth the follow point only. Smoothing the lens or its rotation swings the hero across the frame on every turn. PBZ smooths rotation, and a mod exists to remove that.
4. **Keep cuts out of play.** Return from a cinematic in one continuous move of about 1.6–2.5 s. Hand over control when the hero is framed, then bring in the HUD.

### Walls, rooms and doors

Shuangjin decides this more than PBZ does. Ordinary rooms have a median short side of 4.0 m. With the hero in the middle, a camera facing across gets about **1.8 m**. Nearly a third of rooms cannot give the 1.5 m that [art direction](art-direction.md#4-camera-and-visual-hierarchy) sets as the indoor minimum, and with porches and galleries it is almost half. For v0.3.0, the [v0.3.0 spec](specs/v0.3.0.md#features) (`F-10`, `EC-5`) sets the trial rules for rooms, corners and clutter, while clutter fading and the 1 m fade start remain open in [v0.3.0 open questions](specs/v0.3.0.md#open-questions).

1. **Pull in at once, ease back out.** Move in on the frame the view is blocked. Wait 0.2 s after it clears, then return over about 0.4 s. Unreal's standard spring arm jumps both ways. PBZ is reported to jump in, and how it returns is unknown.
2. **Shrink the offset with the space beside the hero.** At 0.75 m plus a 20 cm probe the camera needs 0.95 m. A 2 m corridor leaves 1.0 m from its centre, and a 1.6 m doorway leaves only 0.8 m, so the doorway already forces it inward.
3. **Look before the wall arrives.** Probe to both sides and behind, and start sliding early.
4. **Below 1.5 m,** raise the follow point toward the head and bring the offset to zero. Fade the hero as the lens comes within 1.0 m. Never show the inside of the head.
5. **Use a probe of 17–20 cm radius.** The inspection camera's 28 cm wastes room. Unreal's usual 12 cm is too small here: the corner of the picture sits 13 cm from the lens at 75° and 16 cm at 95°, so a wall could cut into view. Lower the near clip plane first if you need a smaller probe.
6. **Ignore small clutter.** More than half the city's dressing is solid to the camera today. Let posts and stools fade or pass, and let walls, floors and roofs block. Hanging cloth has no collision, so the sweep will never find it. Give it a separate fade test.
7. **Offer a shoulder swap.** A blind left turn needs the hero on the other side. PBZ shows no such option.

Descending stairs also block the view, because the treads rise behind the hero. At the resting tilt, a 20 cm probe meets the median flight about 2.3 m back, so the normal 3.5 m view closes in on every descent. Raise the follow point and shorten the distance smoothly. Do not tilt the view for the player unless they switch that on.

### Lock-on, v0.6.0

1. Hold the hero near 40% across. Let the target move freely between 45% and 65%.
2. Turn only when the target leaves that zone. Start at 35° per second and reach 60° when it nears the edge.
3. Keep both fighters' feet and weapon hands in frame. Pull back toward 6 m before raising the tilt.
4. **Change target only on request:** wheel, a deliberate flick or a key. When a target falls, choosing the next one is an option.
5. Store aim assist, body turn, lunge and camera lock as separate settings.
6. Hold the 75° lens through guard. PBZ's tighter 60° view enlarges the duel by a third and hides a second attacker.

### Roofs, falls and boats, v0.5.0

PBZ gives no usable evidence here, because its traversal shots are heavily cut. Start from these Murim rules. Keep the landing in view during a leap. Follow vertical movement more slowly than horizontal, so a small jump does not bounce the horizon. Show the drop before an edge. Test looking up from the street to a roof at 50° and down from a ridge at 70°. Mounts are also due in v0.5.0. We collected no evidence on them, so their camera needs its own study.

### Comfort

Murim has no standing motion comfort rule yet (see [decision 5](#decisions-for-the-owner)). [Xbox guideline 117][xag] asks for an adjustable field of view and a way to turn off automatic camera movement, shake and blur. Alongside shared mouse sensitivity and vertical inversion, v0.3.0 implements field of view (`65–95°`), distance scale (`0.85–1.25`), motion blur, recentring, shoulder side and sprint hold/toggle. Target settings still unimplemented (deferred to v0.6.0 combat) are shake from 0 to 100, combat turning and mouse target switching. PBZ lacks field of view and distance settings, and players have filled the gap with mods.

Keep running free of shake. Limit impact shake to 0.3 s and 1% of the picture width.

## Building it

| Topic | What to know |
|---|---|
| Component | Implemented in v0.3.0 as `UMurimHeroCameraComponent` directly on `UCameraComponent` (without `USpringArmComponent`) over `FMurimHeroCameraModel`. The Gameplay Cameras plugin remains [marked Experimental][gcam] in 5.8 |
| Structure | Implemented in v0.3.0 following the ghost camera pattern: pure `FMurimHeroCameraModel` in `MurimCore` proposes a pose, `MurimGame` sweeps it and returns the resolved distance |
| Smoothing | Implemented in v0.3.0 with 120 Hz fixed world-probe steps (`UMurimHeroCameraComponent::StepCamera`) and 240 Hz pure model substeps (`FMurimHeroCameraModel::Step`) so the path matches across 30, 60 and 120 fps without `RationalDampAlpha` drift |
| Doors | Implemented in v0.3.0: `350 cm` reach traced from the hero, and closing door leaves wait for the hero (`EC-3`) as well as the ghost camera |
| Weather and shelter | Implemented in v0.3.0 via `AMurimGameMode::GetViewPose`: exposure, fog, precipitation, room lamp fill, shadow refresh and boat detail follow the lens, while district follows the hero body (hero wetness and later shelter work remain for future milestones) |
| Interface and tests | Implemented in v0.3.0: the compass reads `GetViewPose`, the idle reticle hides for the hero while the door prompt stays, and hero camera tests cover framing and sweeps. Future v0.5.0/v0.6.0 camera modes still need their own types and hooks |
| Keys | Implemented in v0.3.0: the hero uses a separate input context (`IMC_Hero`), leaving `IMC_LiveCity` (wheel speed, `Space` and `C` flight) on the inspection camera |

## Checks

Verify each check with deterministic automated tests under [PROC-002](decisions.md#standing-rules) and give it a test ID in the version spec; [DEC-171](decisions.md#automated-playtests-retired) retired automated packaged playtests as PR and release gates. For v0.3.0, `T-CORE-27`–`T-CORE-31`, `T-ENG-42`–`T-ENG-46` and `T-ART-03` enforce the shoulder camera floor ([technical spec](specs/v0.3.0-technical-spec.md#test-plan)). Log the lens, distance, offset, tilt, hero position on screen and look input on every frame. Test at fixed steps of 1/30, 1/60 and 1/120 s.

| Check | Pass when |
|---|---|
| Resting frame | Distance is within 5 cm of the spec. The hero's height and position are within 2% of the value worked out for that screen. At 3.5 m the hero is centred at 36% on 16:9 and 39.4% on 21:9. In rooms judge the head only |
| Steady lens | The field of view does not change through walk, jog, sprint, stop and guard |
| Limit | Lens to hero never exceeds 6 m in ordinary play, trailing included |
| Hands off | With assists off, the view never turns without look input, for a full city route with stairs both ways |
| Mouse wins | Look input stops an automatic turn on the next frame |
| Same at any frame rate | The path of the camera matches within 2 cm at all three time steps |
| Threshold | Street to room and back, both ways, with the hero and lens on opposite sides of the sill. No flash of the inside of a wall, no rain indoors |
| Corner | Back into every corner of a 4 m room and of a 3 m room, then turn fully at 90° per second at 60 fps. The head or its fade stays visible. The lens never moves more than 15 cm in a frame except when pulling in |
| Pumping | Stop and start ten times in the open, then in a small room. The distance reverses no more than once per stop |
| Lock | Confirm the lock is on. Below the flick threshold, mouse movement, a crossing enemy and a passing post never change the target. A flick above it does. With switching at 0, no mouse movement does |
| Readability | The [action row](visual-fidelity.md#required-visual-checks) at **2 m and 6 m**, as required today, plus the resting 3.5 m. Epic 2560 × 1440 and Low 1920 × 1080, HUD on |

Mark lock-on and combat checks as **DEFERRED** at v0.3.0 and name combat as the dependency.

## Decisions for the owner

1. **Approve PBZ as the camera reference?** Current rules use it for composition and leave the camera to each spec.
2. **Recentring off by default?** Recommended for a mouse. PBZ has it on, and it draws complaints.
3. **What should the 2 m check prove?** Recommended: use 2 m to judge the head, hands and cloth, and judge feet from 3.5 m out. This would change the action check and Stage C in [visual fidelity](visual-fidelity.md#required-visual-checks), and Stage C of the [character standard](character-model-standard.md#production-review) and the [city contract](city-life-contract.md#proof-and-independent-acceptance). Until you approve it, 2 m applies in full.
4. **May the camera pass 6 m for a very large opponent?** One PBZ trailer shot appears to. Recommended: decide with the first such encounter.
5. **Adopt the comfort settings above as a standing rule?** Recommended.

## Evidence and limits

**Retail.** Field of view, distance, trailing and recentring come from mod authors who state the game's defaults. We read their public descriptions and downloaded no mod, game file or data. At least three authors agree on 75. Two give the 350 distance. The sprint distance, trailing and 0.7 s delay rest on one. All but [mod 107][n107] predate the 28 November patch, which changed the camera assist.

**Measurements.** Combat framing comes mostly from the [Year of the Snake gameplay trailer][steam], a January 2025 build. Later trailers are edited and rarely show a HUD. Reading error is about 1–3% of the frame. Changing the assumed lens to 60° or 90° would turn the 5.0 m combat distance into 6.7 m or 3.9 m. Trailers cannot show defaults, player settings or anything across a cut.

| Sample | Where |
|---|---|
| Combat framing and lock-on | Year of the Snake trailer, 0:39–2:43 and 3:16–5:01 |
| Sideways sprint | Same, 3:54.5–3:57.2 |
| Evade | Same, 4:09.6–4:13.0 |
| Cinematic into play | Same, 0:38.4–0:40.0 and 3:13.8–3:16.6 |
| Play into cinematic | Same, 2:43.1 and 5:01.3 |
| Best lens reconstructions | [Release date trailer][steam], 1:28.9, 2:20 and 3:00 |
| Giant opponent | [Pre-order trailer][steam], 8:33–8:36 |

**Not settled.** How far the retail camera trails at a jog, whether combat distance differs from exploration in the retail build, and whether the November patch cured the complaints. A retail capture with the HUD on would answer all three: stand, jog, sprint, stop and turn in the open, then back into a corner and repeat with a locked target.

**City figures** come from the v0.2.21 survey and staged data for Shuangjin. Repeat them against cooked collision.

Follow [ART-RULE-003](decisions.md#art-sourcing-rules). Study framing and timing. Never copy or extract PBZ data or code.

[n44]: https://www.nexusmods.com/phantombladezero/mods/44
[n107]: https://www.nexusmods.com/phantombladezero/mods/107
[n161]: https://www.nexusmods.com/phantombladezero/mods/161
[n367]: https://www.nexusmods.com/phantombladezero/mods/367
[n511]: https://www.nexusmods.com/phantombladezero/mods/511
[openmods]: https://openmods.nexus/mods/kintaromodding/phantombladezero_cameraandimagetweaks
[cb]: https://www.computerbase.de/artikel/gaming/phantom-blade-zero-benchmark-test.100022/
[ath]: https://allthings.how/phantom-blade-zero-controls/
[athpc]: https://allthings.how/phantom-blade-zero-best-pc-settings/
[tpu]: https://www.techpowerup.com/review/phantom-blade-zero-performance-benchmark/3.html
[patch]: https://pbz.s-game.com/en-US/news/patch-notes-1-0304629/
[gc]: https://www.gamescreed.com/reviews/phantom-blade-zero-review
[gamefa]: https://en.gamefa.com/3408/phantom-blade-zero-review/
[a9bbs]: https://bbs.a9vg.com/thread-9075214-1-1.html
[xag]: https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-117-visual-distractions-motion
[gcam]: https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-camera-system-overview?application_version=5.8
[steam]: https://store.steampowered.com/app/4115450/Phantom_Blade_Zero/
