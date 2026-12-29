# Hua Yan · Sharp turns and arm swing

29 December 2026 · [Previous movement review](stride-and-cuts.md) · [Running study](../../proposals/hua-yan-running.md) · [T-ENG-48](../../specs/v0.3.0-technical-spec.md)

## What the player sees

On the first diagonal after a sprint start, the leading foot could keep aiming down the old street. Her hips dropped to meet it. In the next few turns a nearly straight leg trailed well behind the hip after push-off. The bones kept their lengths. The apparent stretch came from the pose.

While steering on level ground the foot can now retry a landing it rejected early in the stride. A committed approach stays fixed for the last 60 ms. On the way out of a pivot, a foot at the end of its push can leave before the knee runs out of reach. Once the foot and its clip have both let go, the heel comes forward and up. The change fades through the first step out of the turn. A planted foot, a jump, a stair and a ledge retain their own placement rules.

The elbow swings slightly out as it goes behind the ribs. The wrist is still travelling back as the elbow starts forward. As the arm passes the hip the hand trails the forearm, then keeps rising briefly when the forearm changes direction. The outside elbow folds more in a turn. The hand and thigh check runs on the result.

[DEC-173](../../decisions.md#playable-hero) keeps the figure and outfit locked. This pass leaves the mesh, skin weights, skeleton, 32 clips, movement settings and camera unchanged. [AC-005](../../specs/v0.3.0.md) allows at most 3 cm of drift while a foot carries weight.

## Reproduce the turn

On the Crossings bridge, start near (−8448, −11900, 792) cm facing −89°. At 60 Hz, wait 0.35 s, sprint straight for 0.28 s, steer 45° right for 0.38 s, then alternate 45° left and right for about half a second each. Keep the camera heading fixed. The timings are estimates from the owner’s recording. No original input trace was available.

During the first turn (frames 38–60, counting from zero) the largest sideways distance from hip to ankle fell from **55.7 to 6.5 cm**. The lowest pelvis height above the root rose from 69.4 to 75.5 cm. The root path and camera match. The left sandal holds for frames 47–54. Across frames 45–53 the largest frame-to-frame movement of that ankle relative to the pelvis fell from 24.7 to 8.9 cm.

For a repeatable comparison on open ground, start at 16 offsets through the stride at 30, 60 and 120 Hz. Hold +45° for 0.50 s and −45° for 0.525 s three times, then run straight. For the reversal use ±90° for 0.21 and 0.235 s. The table gives the largest horizontal distance from hip to ankle while the ankle trails, the foot is free and the hip-to-ankle distance is at least 96% of the two leg segments together. The before column uses `a901ca0fd`.

| Motion | Before | Revised |
|---|---:|---:|
| Jog, alternating diagonals | 59.4 cm | 48.1 cm |
| Sprint, alternating diagonals | 55.5 cm | 47.6 cm |
| Sprint, repeated reversals | 62.5 cm | 51.9 cm |
| Sprint start into a diagonal, including the low push-off | 60.9 cm | 56.0 cm |
| Same starts after the toes clear | 58.0 cm | 49.7 cm |

For the last two rows, begin steering 10 to 24 frames into a sprint at 60 Hz. Hold ±45° for 0.65 s. Replay the same 15 timings in both directions at 15, 30, 60 and 120 Hz. Some of these 120 requests round to the same frame. Including the low push-off, the peak is 56.0 cm at 2.6 cm of lift. Once the clip has released the foot and lift reaches 7 cm, the peak is 49.7 cm. `TurnsDuringSprintStart` checks this later part against 51 cm. At 15 and 30 Hz the revised samples after clearance contain no leg extended to 96%, so the test reports zero qualifying reach.

`HeroLegs.RepeatedCuts` also tests shorter holds and ±135°. On pivots it checks the passing foot after the clip releases it and the toes clear the ground. It checks support, joint motion and drift through the whole turn. `TurnsDuringSprintStart` also checks lateral reach and the first left contact for a turn at 0.28 s in both directions at 30, 60 and 120 Hz.

### Surface stretch

The original thigh and calf measure 38.74 and 36.85 cm. Both stay that length through the replay. To check the surface separately, apply the imported skin weights to each recorded pose. Measure edges at least 1 mm long at rest, with both ends 15–90 cm above the floor at rest and at least one end weighted to the thigh, calf or their twist joints. That gives 22,969 edges on this mesh.

On the opening sprint turn, the largest ratio of posed to resting edge length fell from 2.41 to 2.08. Over the full 492-frame bridge sprint the peak fell from 2.41 to 2.17. The [previously repaired hip edge](stride-and-cuts.md#skin-and-import-checks) stayed between 5.39 and 6.34 mm. Local stretching remains where the thigh folds against the pelvis. The peak over the bridge jog stayed at 2.11.

## How the arms move

`RunningStride` measures four strides in the finished pose. It fits the elbow’s backswing reversal between three samples, then measures how fast the wrist is still travelling back relative to the shoulder. A separate comparison used the same calculation over 2.5 s of steady running at 60 Hz.

| As the elbow starts forward | Before | Revised | Revised wrist travel |
|---|---:|---:|---:|
| Jog | 12 cm/s | 29–31 cm/s | 47–48 cm |
| Sprint | 6–7 cm/s | 26–27 cm/s | 49–50 cm |

The front-to-back arc changed by less than 1 cm on each side. In the steady stretch of the bridge profile, the head, shoulders, pelvis and feet follow the same paths. The wrist paths differ by up to 2.9 cm.

At the front of each swing, `RunningStride` also checks the angle of the line from wrist to last middle-finger joint. It must still be turning forward at the instant the forearm starts back. At 60 Hz the left and right hands turned forward at 52 and 41°/s at a jog and 75 and 52°/s at a sprint. The palm follows the forearm’s motion relative to the collarbone. This lag component is bounded at 6° and clears on a pose reset. Turn compensation adds a separate rotation, so the combined wrist change can exceed 6°.

`ArmsFollowThrough` replays the same inputs with the added elbow and palm fold turned off. At 60 Hz the extra fold peaks at 6.0–6.2° for the jog and 8.7° for the sprint. A separate right corner and a left corner check that each outside palm trails and then overtakes the elbow within a single turn. Both corrections settle below 0.05° within two straight strides.

A sprint past an obstruction on the docks exposed a one-frame reversal at the elbow. The shoulder can move back quickly to make room. The forearm now unbends more gradually. Across 288 city runs the largest change in forearm rotation per frame fell from 6.1° on the base revision to 5.6° on this pass. Measure each frame’s rotation vector relative to the upper arm and take the difference between consecutive increments. The comparison scales the 30 Hz second differences by ¼ and uses the measured values at 60 and 120 Hz. The added follow-through gives the wrist more motion. Its peak on the same measure rose from 1.6° to 3.3°, on a jog past the pier furniture.

## Contact and clearance

A swinging sandal passes the other sole and ankle. Only the free foot moves aside. The solver limits sideways correction to the body’s clear footprint and eases a straight knee into its share when both feet can move. Newly available room beside a post opens at the normal passing speed.

The first visual reading caught the heel sinking into a plank in frames 46–49. In that landing the board under the heel is about 2.4 cm above the one under the ball. The foot now samples under the heel after the landing position and yaw are final. It reuses the height until the heel moves or the foot lifts. Tracing through the skinned sole against the bridge showed the deepest heel overlap fell from 2.20 cm in the first revision to 0.46 cm after the correction. Across frames 45–55 the deepest point anywhere on that sandal was 1.04 cm under the surface near toe-off. `LandsAcrossASeam` reproduces the step on a raised board and checks clearance, load and drift. At 30, 60 and 120 Hz it recorded 3, 8 and 16 loaded frames across the joint respectively. A separate reset beside a 90 cm drop checks that the initial ledge placement still controls the heel when a raised board lies underneath.

- `SlidesAlongWalls` at a 25° sprint approach now measures a 36° leg jolt, down from 50° against the 45° limit. The [earlier clean run](stride-and-cuts.md#leaving-the-supporting-foot) failed here. On a straight sprint past a post 8 cm to one side, `GoesPastAThinPost` measures 32°.
- `ReversesBesideAWall` checks the hand as well as the toes. The sprint hand proxy reached 2.6, 2.2 and 2.2 cm into the wall at 30, 60 and 120 Hz, inside the 3 cm allowance.
- `T_ENG_48_InterruptedStride` now checks the change in lateral speed from one frame to the next. At the shop at 60 Hz the peak fell from 1,522 to 838 cm/s.

The temporary editor fixture recorded 129 joints per frame. A separate check used the skin weights from the reopened Unreal mesh. It tested both shoes’ edges against the opposite faces below 15 cm in the rest pose, covering 7,025 vertices and 13,986 triangles. The broad phase kept frames with the ankle joints less than 40 cm apart. The check detects strict intersections at sampled instants.

| Set | Takes | Frames | Frames with intersections |
|---|---:|---:|---:|
| Previously reported reversals and interrupted restarts | 198 | 21,252 | 0 |
| Crossings streets, pier, shop, temporary panels and the recorded turn pattern | 302 | 80,060 | 0 |
| Additional starts and diagonals, including 15, 20 and 24 Hz samples | 924 | 140,514 | 0 |
| Additional ±135° turns | 96 | 11,328 | 0 |

There were 20 intersecting frames in the first three sets on the previous revision. The largest displacement from the start of a continuous held contact was 1.99 cm. This uses the finished pose’s hold rule. The foot must be planted, fully held and in reach. An out-of-reach sample ends that contact. Separately, the peak across requested contacts within 1.5 cm of the surface was 2.19 cm. Movement samples matched across all 1,438 paired takes, including 14 straight controls. Camera samples matched on all 302 city runs.

Counting the planner’s requests through out-of-reach frames gives 2.77 cm in the turn sweep and 10.75 cm in a separate 15 Hz straight-sprint control. Both peaks are unchanged from the base revision. At the latter peak the sole is already 7.28 cm above the ground. These figures describe a departing foot after support has ended.

The [blocked turns](../../tech-debt.md) still deserve attention. At a panel beside a pillar the ankles can cross by 21 cm when projected onto the character’s sideways axis even when the shoes clear in space. Six routes around the pier from (−17700, −3400, 200) cm facing −26° gave a minimum ankle distance of 8.3 cm at 120 Hz. These runs did not reproduce the earlier 3.9 cm minimum. During the road reversal in the review (frames 208–224) the ankles come within 13.4 cm in space and support resumes on frame 213.

## Visual reading

The Designer and independent Art Reviewer received the same pair labelled A and B under [PROC-004](../../decisions.md#standing-rules). The editor replays included running and turning at 60 Hz, with the recorded camera and a separate profile view. Epic and Low stills covered both shoulders and the side, at 2, 3.5 and 6 m. The recordings, measurement fixtures and owner video stay outside the repository.

Both readers recorded their first impressions separately before consulting the guides. Neither received the label key or the other reader’s verdict. Each compared 80 matched studio pairs and samples of consecutive frames. Neither claimed uninterrupted live playback. Both rejected the old opening step.

| Reader | Revised motion |
|---|---|
| Designer | Pass with notes. The lead sandal takes the weight under the body. The trailing knee bends sooner. The arm change is subtle at playing distance. Check the heel at the plank seam and the overlapping ankles in the road reversal. |
| Independent Art Reviewer | Pass with notes. The transfer and recovery look more credible. The hand separates more clearly from the hip in the mirrored sprint. In other views the wrist briefly merges with the silhouette, especially on Low. Check the quick exchange around frames 49–51. |

The first follow-up added 40 matched pairs looking down 32° at [2 m](../../camera-baseline.md) and a closer sprint profile. Both readers passed the revised motion with notes and rejected the old turn. The Designer no longer saw the heel sink conspicuously into the plank. The Art Reviewer found the quick exchange continuous. Both could see the feet in the downward views. Both still saw moments of stiffness at the wrist, particularly at the bottom or front of the swing. This led to the separate palm adjustment. The game camera is unchanged.

For the last check the readers received a fresh, blind pair of changed arm views. It included 172 matched Epic frames from the sprint profile and both bridge turns. Both gave each version **Pass with notes** and narrowly preferred the new palm motion. The Designer saw the hand trail the forearm in profile frames 99–106 and 129–138. The Art Reviewer saw a softer return in frames 102–116 and 134–148. Neither saw a snap. At shoulder distance the difference was small. The hand can still overlap the hip in projection, and the fingers look compact at maximum reach. Both sampled chronological frames and normal- and quarter-speed video sections. Neither assessed uninterrupted real-time playback.

The subsequent heel-probe correction refreshed the bridge and road replays. The visual readings above describe the poses reviewed before that small contact correction.

The [previous hair and hand notes](../../tech-debt.md) still apply. In the bridge sprint the line from back hair joint 01 to 06 reached 69.8° from vertical. At the peak the lower segment bent 8.1° relative to the upper segment. In the 60 Hz straight jog the wrists stayed within 1 cm of their final positions relative to the pelvis after 0.13 and 0.10 s from the last contact. At a sprint this took 0.25 and 0.20 s. Both exceed the [study’s 0.17 s reference](reference-match.md).

These are working editor checks. Live HUD readability, packaged play and owner acceptance remain open. The [current baseline](../../movement-baseline.md#current-baseline) has not been promoted.

## Verification

The editor build passed **266 of 266 headless tests** on `cc432866e` and again on `2e2c6ab4e` after the heel and test changes. Both runs excluded temporary measurement fixtures and log statements. This includes `SlidesAlongWalls`, which failed in the previous movement review. The headless runner excludes `MurimTools.RenderUiPreviewSheet`, which needs a renderer.

To repeat the run, build with `python tools/shuangjin/engine/build_cpp.py`, then run `python tools/shuangjin/engine/tests.py Murim`.

The existing [clip report](../../../Staging/Characters/HuaYan/Animations/report.json) records all 32 FBX clips without faults. Its largest sole drift is 0.901 cm against the 1.5 cm source limit. The clips were unchanged and were not re-exported. The animation, character and import suites passed 99 Python tests.
