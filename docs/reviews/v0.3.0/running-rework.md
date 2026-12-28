# Hua Yan's run · rework of 28 December 2026

**Continued the same evening by the [reference match](reference-match.md), which watched the lead reference, changed the arms, hair and corners and closed the seventh code reading below** · The last art verdict of this record is Reject · Built from the [running study](../../proposals/hua-yan-running.md) · Editor build, not a package · The owner has not judged her movement yet

## Comparison chosen before the review

The study names the everyday run of Yue Qingshu in *Sword and Fairy: Together Forever* as the lead reference. Its question is the test: can we tell it's Hua Yan from behind in two strides, even in silhouette? The five other clips in the study answer single questions about elbows, turns and heels. This pass worked from the study's written observations. The videos themselves were not watched again, so nothing here claims a match with a reference frame.

The [movement baseline](../../movement-baseline.md#current-baseline) stays the comparison for speed, rhythm, starts, stops and reversals. The build before the rework is version A. It was filmed on the same routes with the same keys.

[DEC-173](../../decisions.md#playable-hero) holds: no change to the mesh, skeleton, weights, costume, sandals, jewellery, hair pieces or materials.

## What changed

| Beat | What she does now | How |
|---|---|---|
| Jog | Upright and easy. Hands pass beside the waist with room behind each elbow. The right elbow opens a little more on the way back to clear the armlet and the left hand comes through nearer the ribs | New arm and trunk score over the same take. Trunk 7° forward instead of 13° |
| Accelerate | The rear elbow drives back on the first push and the trailing heel folds up. No wind-up | New JogStart and SprintStart |
| Sprint | A longer stride from higher hips, 15° forward instead of 21°. Fingers stay loose | Same take, less crouch, more drive to the rear |
| Turn | Head and chest go first and end where the turn ends. She leans in, the outside arm opens, the hair comes last | Runtime lead and lean, new pivots |
| Stop | The last foot lands ahead of her hips and brakes. Ankle, knee and hip give, the other foot closes up. The hands settle about 0.2 s after the hips. No extra step | New stops for either foot |
| Jump | She leaps in stride off the foot that is down and runs on out of the landing. From a stand she bends to 60° at the knee and pushes, the left hand up and the right arm low | JumpRunL and JumpRunR replace JumpRise. New JumpRiseStand |
| Wall | She sees a wall coming, makes her ordinary stop in front of it and stands there while the key is held. Met at a slant, she turns and runs along it, and round a post that stands out from it. A shut door counts as a wall | New rule in the movement model |
| Tap on a key | A short tap tips her trunk only as far as she has gained speed | Runtime |

There are 32 clips. Idle, Walk and the two walking stair clips are unchanged. In play the pose also keeps hands off thighs and chest, and holds a foot back when it would swing into a wall.

## Measured in the game

A local rig played her with key input in `L_ShuangjinCrossings`: 191 routes over paving, slopes, doors, stairs, corners from 45° to 135°, reversals, stops, restarts, jumps, posts, walls, stools and 36 random runs. All ran at 60 fps and 47 of them again at 30 and at 120 fps, 285 takes together. 255 of them can be compared with the old build. Each take records the finished pose with movement component, collision and camera at work. The rig is not in the repository. The final run played the build on top of `09072857c`.

| Kept from the baseline | Before | Now |
|---|---:|---:|
| Steps per second, walk, jog and sprint | 1.9, 3.0, 3.75 | 1.9, 3.0, 3.75 |
| Seconds to full speed | 0.20, 0.25, 0.383 | 0.20, 0.25, 0.383 |
| Seconds to rest | 0.183, 0.20, 0.25 | 0.183, 0.20, 0.25 |
| Reversal at a jog and at a sprint, seconds | 0.467, 0.65 | 0.467, 0.65 |

| Changed on purpose | Before | Now |
|---|---:|---:|
| Trunk forward, jog and sprint | 12.6°, 21.5° | 7.0°, 14.9° |
| Lean into a steady curve, jog and sprint | none | about 2°, 4° |
| Left elbow over a jogging stride | 97–109° | 88–110° |
| Right elbow over a jogging stride | 94–106° | 85–107° |
| Daylight between arm and waist from behind at a jog, left and right | 10, 25 cm² | 27, 42 cm² |
| The same at a sprint | 11, 21 cm² | 21, 30 cm² |
| Share of the hand seen from behind at a jog, left and right | 36%, 49% | 57%, 61% |

| Faults counted over the shared takes | Before | Now |
|---|---:|---:|
| A foot slides more than 3 cm while it should stand | 48 | 1 |
| A sole more than 1.5 cm in the floor | 1 | 0 |
| An arm more than 1 cm in the body | 178 | 11 |
| Sudden jumps in the legs | 2,115 | 782 |
| Sudden jumps in the arms | 1,125 | 424 |
| Sudden jumps in the head | 363 | 156 |
| Sudden jumps in the hair | 2,770 | 2 |

The one slide left is 4.3 cm during quick taps, by a foot still 1 cm in the air. A restart at a walk that has no counterpart in version A shows 8.7 cm at 30 fps. Of that 7 cm is the last frame before the foot lands.

Before the rework she ran against a wall and her toes went 27, 43 and 47 cm into it at a walk, jog and sprint. Now she stops by herself 4 to 30 cm short of it, in the game mostly 5 to 10, and no part of her reaches it. When she leaps at a wall, a sole passes it by 0.7 cm at most. She stays there while the camera swings by up to 25°. At a greater slant she runs along the wall at full speed, facing the way she goes. Tests check this for walls at every third degree, posts, inside corners and shut doors.

The clips pass their own check: 32 clips, no fault, both after the build and read back from the exported files. The [clip guide](../../../ArtSource/Animation/HuaYan/README.md) gives the limits.

## Reviews

Every reviewer was a separate Claude Opus 5.6 worker at high effort. The Designer and the Art Reviewer did not see each other's notes. Each first saw both versions side by side without labels.

| Round | Designer | Art Reviewer |
|---|---|---|
| 1 | Accept with notes | Accept with notes |
| 2 | Reject on Epic and Low, for the new behaviour at walls alone | Reject on Epic and Low, for the same reason |

In round 2 both wrote that her movement in the open would have been accepted with notes. A third round was prepared and then left out at the owner's word, so the word "fixed" in the next table is the maker's claim for everything found in round 2. It rests on tests, on the numbers above and on films the maker looked at.

The blind comparison of round 1 set the rework against version A. The Art Reviewer chose the rework in all 12 pairs. The Designer was less sure. In 14 looks the rework seemed more composed 11 times and version A twice. Version A seemed readier to turn 10 times and the rework twice. As for which looked more like one particular person, version A had four, the rework two and eight showed no difference.

In round 2 the pairs set the repaired version against the one of round 1. Both preferred the newer one in the sprint reversal and at a wall post. Both preferred the older one for how the braking foot lands at the end of a sprint, which was changed again after that.

Six separate code readings went over the pose, steering and clip tools. The last one asked for two repairs, at posts that stand out from a wall and at a 25° limit that really ended at 23°. Both are done and tested. A [seventh reading](#seventh-code-reading) has since covered them and the last two fixes in the table below. It asks for changes that are still open.

## Seventh code reading

Done on 28 December 2026 by a separate Claude Opus 5.6 worker at high effort, on this branch merged with `main` at `8a083140a`. It read the code and ran nothing in the engine. The figures for the first two findings come from a small script that repeats the wall and stop rules at one flat wall. **Verdict: changes needed.** All seven were repaired the same evening, see the [reference match](reference-match.md#faults-closed).

| Finding | Where | Suggested repair |
|---|---|---|
| **High.** She runs along a wall and the camera turns into it, to within 23° of square. The room is measured towards the wall although she still travels beside it, so the stop is cut short. With 4 cm to the wall the script stops her in 0.03 s from a jog and in one frame from a sprint, where the baseline has 0.20 and 0.25 s | `MurimHeroLocomotionModel.cpp`, `BeginStop`; `MurimHeroMovementComponent.cpp`, `WallAheadCm` | Measure the room along her velocity too and use that for the length of the stop. Extend `T-ENG-41`, whose camera swing only starts from standing |
| **Medium.** The 23° limit has no margin while she runs. A mouse that trembles by 0.3° at the limit made the script switch 16 times in 2 s between stopping and going | `IsSquareOn` | Ask for about 18° before a wall counts as square while she already runs along one |
| **Medium.** `main` has replaced both Crossings maps and many meshes since the game run, among them the house at the gutter. The gutter test uses fixed coordinates and never checks that a gutter is there | `T-ENG-39` | Run the hero tests on the merged city. Check the 8 cm drop first |
| **Low.** `ResetMotion` leaves `bStandsAtWall`, `AlongKept` and `AlongKeptSec` set | `MurimHeroMovementComponent.cpp` | Clear all three. Do it before the 18° margin above, which relies on them |
| **Low.** The gutter is tested at 60 fps and in one direction only | `T-ENG-39` | Add 30 and 120 fps and the way back |
| **Low.** Without a landing place, `CatchHer` tests the raw aim at her own level. At a rim that could shorten a step. Not reproduced | `MurimHeroFeet.cpp` | Use the ground that was found there |
| **Low.** The city test ignores a failed load of the detail level | `MurimHeroMovementRuntimeTests.cpp` | Fail the test there |

It found the gutter rule sound against the source of Unreal 5.8, and no unsafe sharing between the game thread and the animation worker.

## What the notes led to

| Note of rounds 1 and 2 | Outcome |
|---|---|
| Head overshoots in a sprint reversal | Fixed. The lead now ends where the turn ends |
| Along a wall she faces it and one leg splays out sideways. The reason for both rejections | Fixed. She turns along the wall or stops in front of it |
| After jogging or sprinting into a wall she hangs with a foot in the air, then takes another step | Fixed by the same rule |
| Right hand flicks out or reaches twice in a sprint stop | Fixed in two passes. The after-swing is gone |
| The braking foot lands almost under her at the end of a sprint, a step back from version A | Fixed. The foot reaches further and her hips come after it |
| The arms shoot forward together in a standing jump | Fixed. They move unevenly and stay lower |
| Standing jump looks like a hop | Fixed. Knees bend to 60°, hips dip 9 cm |
| Hands read as fists at 2 m | Fingers opened, the wrist follows late |
| Foot swings into a pillar or post | Fixed |
| The chest hardly leads a sprint corner | Fixed. It leads by about 17° after 0.1 s |
| High knee on a sprint restart, late elbow on the first push, small foot adjustment after a stop | Fixed |
| Taps and quick changes of direction snap into a crouch | Softened again. A tap leans about 40% less at a jog and 70% less at a sprint than a full start. Keys changed every 0.1 to 0.2 s still look abrupt |
| A jog reversal hangs for a moment | Left. About three slow frames as the arms turn round, inside the 0.47 s of the baseline |
| The pose in the air at a sprint hardly changes, also at a wall | Left |
| After a stop, a turn and a quick release both feet hung in the air for 0.2 s | Fixed. The lower foot now comes down within 0.1 s |
| An 8 cm gutter by the silk shop stopped her for good, before the rework too | Fixed. She steps over it at every gait |
| Taps cross the feet on one line | Left, as before the rework |
| Low: limbs dark in the shade | Left. It belongs to the light |
| In pure silhouette the hair tells who she is, not the run | Left for the owner. The asymmetry the study asks for is small on purpose |

## Limits

- Round 1 judged its Epic and Low views at 1280 × 720, because an old settings file overrode the size. Round 2 used 2560 × 1440 and 1920 × 1080.
- The final build was played and measured on every route but not filmed to the end. The last films anyone looked at show the build before it. It has no Epic and Low views of the repairs.
- On slopes and stairs the movement component raises and lowers her in small steps. Some show in the hips, most at a sprint down stairs and at 30 fps.
- On a 15° climb at a sprint a fingertip brushes the raised thigh for one frame, 2.7 cm deep.
- At a sprint up a 45° bank a sole grazes the ground by about 7 cm. The city has no slope that steep.
- Running straight at the middle of a house post stops her as a wall does. A little to one side she goes round it, as she does with street posts and furniture.
- A door opened at the last moment, while she already runs at it on a slant, is missed: she has turned along the leaf. From 70 cm away she always gets through.
- 242 of 243 automated tests pass. `T-ENG-38` fails with and without the rework and waits for the owner in the [debt list](../../tech-debt.md).
- After the run, `main` at `8a083140a` was merged in. The merged editor target compiles. The tests, the game run and the films were not repeated on it, and the city has changed since.
- No package was built. This record does not replace the [current baseline](../../movement-baseline.md#current-baseline). That is for the owner to decide.
