# Following one person through the day

Second pass on [PR #131](https://github.com/zunsxl/the-winds-of-murim/pull/131), starting at `0ff1f38ff` and including both stair reservation fixes. See [where to stand and how to set the clock](README.md) and [the rules for this lane](../../specs/v0.4.0-technical-spec.md#11-one-live-lane).

## What to watch

Start before dawn on the east terrace. Pick one person and leave the clock running. A new time chosen under the fade puts each person at the matching stop. Ordinary play must cover the ground in between. The trial uses two residents and three recoloured copies. It keeps the standing cast, the imported clips, the other streets and the response to the hero unchanged.

* **Bai Shuying** judges a persimmon, sets her basket aside for meals and dozes upright at the bed edge under her straw hat.
* **Meng Shunfa** works on a pot. Watch his hands and gaze, then follow him down the lower steps. If both approaches to a stop are blocked he waits until one clears. When supper replaces a visit, he finishes any committed crossing and heads home.
* **Jin Baorong** counts on a frame and sweeps the silk shop. Her wide sleeve needs room beside the broom and above her robe as she braces a hand to get up.
* **Duan Wanshun** bends to take up the crate, reaches from the front rope to the knot, then steps back from the opening door. The return trip reverses the handover.
* **Qiu Xiue** raises a thread to check it and follows it with her eyes. Watch the switch from carrying the spool to leaving it on the floor.

## Continuity

The comparison follows all five on spring day 3, seed `20260101`, from 04:50 through 06:10 the next day. The simulation covers 45,600 clock ticks, including the next breakfast. Fixed-rate measurements used a temporary editor test that sampled the world after each tick. It recorded the actor, current move and clip, gear, foot targets and evaluated bone transforms. The revised traces include the later door and thread motion. The measured build `813f9df7f` also lifts cloth over the flax seam in the material and moves the same thread calculation to a helper. Neither changes these sampled joints or foot targets. The later glance on the last step towards a closed door changes head and eye motion. It is covered separately below. The committed live-day test also checks the resulting pose on a snowy day, changing the frame rate every 15 seconds. Calendar tests cover the routes and appointments independently of pose sampling.

For the gait check, group consecutive walking frames including bare, loaded, frail and snow variants. Count breaks shorter than a quarter second between walks and walking bursts shorter than 0.15 seconds. For a one-frame dip, the speed computed from consecutive horizontal positions must fall more than 20 cm/s below **both** neighbouring speeds during a walk. Joint travel uses world positions. Wrist rotation uses the shorter arc between consecutive world rotations. All peaks include the entry into the named clip.

| Observation across all five | Starting PR at 60 Hz | Revised at 60 Hz | Revised at 120 Hz |
| --- | ---: | ---: | ---: |
| Frames per person | 136,801 | 136,801 | 273,601 |
| Walks broken by less than 0.25 s | 197 | 0 | 0 |
| Walking bursts shorter than 0.15 s | 153 | 0 | 0 |
| One-frame speed dips | 287 | 0 | 0 |
| Work batches cut short | 11 | 0 | 0 |
| Largest wrist turn while eating | 168.31° | 11.79° | 5.90° |
| Largest elbow step while sweeping | 24.58 cm | 6.82 cm | 3.44 cm |
| Largest wrist step when pushing a door | 7.56 cm | 5.31 cm | 2.73 cm |
| Largest elbow turn when pulling a door | 35.53° | 14.70° | 7.69° |
| Largest knee step | 14.13 cm | 7.82 cm | 4.37 cm |
| Largest ankle step | 10.19 cm | 8.03 cm | 3.69 cm |
| Fastest vertical hip motion while walking | 249.32 cm/s | 134.00 cm/s | 131.89 cm/s |

Each step above lasts one frame at the stated rate. The two revised runs each contained 147 continuous stretches of walking. No walker entered the blocked state in either run. The longest pause on a trip lasted 2.83 s at 60 Hz and 2.84 s at 120 Hz, including waits to turn and handle doors. A pause counts consecutive frames in the walking or waiting state with less than 0.001 cm of horizontal travel per frame. The largest single horizontal step was 1.59 cm at 60 Hz and 0.79 cm at 120 Hz. All five ate four times and rose twice. The [measurement record](motion-evidence.json) gives per-person counts and the frame, tick and joint at each peak.

| Person | Spring travel at 60 Hz | Door pushes and pulls | Work batches | Longest stop on a winter walk |
| --- | ---: | ---: | ---: | ---: |
| Bai | 130.92 m | 4 | 37 | 2.40 s |
| Meng | 271.12 m | 4 | 32 | 2.46 s |
| Jin | 250.41 m | 8 | 34 | 2.95 s |
| Duan | 199.93 m | 4 | 31 | 2.50 s |
| Qiu | 229.23 m | 8 | 27 | 2.95 s |

**Walking stance.** The supporting leg now straightens on level ground and bends to take a lower step. The table gives the median bend of the knee, with 0° for a straight leg. Use the angle between thigh and shin when that foot is planted at full weight, the gait speed exceeds 60 cm/s and the two footprints and actor origin differ in height by less than 3 cm. Sample Bai and Duan with a load and the other three in the regular walk. In both revised runs at least one foot supported every walking frame. A full-weight planted target never moved between consecutive walking frames. A foot can still roll from heel to toe about that target.

| Supporting knee | Starting PR at 60 Hz | Revised at 60 Hz | Revised at 120 Hz |
| --- | ---: | ---: | ---: |
| Bai | 48.20° | 34.69° | 34.63° |
| Meng | 34.98° | 25.83° | 25.86° |
| Jin | 41.97° | 33.56° | 33.65° |
| Duan | 47.15° | 32.60° | 32.54° |
| Qiu | 40.85° | 32.67° | 32.70° |

**Repetition.** A batch must finish one to three strokes to within one 20 Hz tick of the expected time. The cycle lengths in cast order are 5.8, 5.2, 6, 5 and 5.5 seconds. Across 161 complete spring batches there were 310 strokes. Compare both wrists at equal elapsed times in neighbouring strokes within a batch. Exclude the initial 0.32 s for the entry blend and take the maximum distance per pair. At 60 Hz the median went from 0.001 cm to 5.91 cm. This measures variation in timing and movement. Breathing, walking and repeated work still use the original cycles. They vary within the time available for the job.

**Blocked approaches.** In addition to the earlier [camera and door cases](README.md#watching-from-the-silk-shop-landing), keep a body at `(16220, -11776.15, 2447)` as Meng leaves D5-23 on day 3. Both approaches to his next landing become impassable while the landing itself stays clear. He used to pace between them. The test now requires him to wait, resume on foot when the way clears, or respond to a new appointment. A second test pauses mid-stride for the menu and resumes with the same load at 20 and 120 Hz.

For the late visit, leave the obstruction in place for 2,800 frames at 20 Hz and then clear it. Meng starts out but has only reached `(16157.61, -11842.39, 2439.51)` when supper replaces the visit. He has the lower steps to himself. The first check failed because the new goal and his feet were both on the home side of the landing. The return walk no longer claimed the steps. With `5c0ff27ed` the test verifies he holds the passage on departure and on the turn back, then releases it at home. A blocked or completed trip does not transfer the reservation. With the dining approach occupied, he now holds the lower steps while he retries. A separate case finishes the trip on his home porch just as the appointment changes. The ensuing local walk must leave the steps free.

**Hands and feet.** The winter run changes between 20, 40, 60, 80, 100 and 120 Hz. It checked 4,589 foot plants. The largest measured slide was 0.0038 cm. Every walking frame had support. During bed turns a finger must hold position by the pad for at least 0.45 s with both feet raised. Bai’s seated doze is excluded. During work the two fine tasks require a downward gaze towards the hands, with the thread tipping between them. The test also checks every transfer between the loose and worn gear.

A closer 60 Hz check used the deformed high-detail meshes in bed coordinates. Jin’s hand stayed over one point for 95 frames while lying down and 69 while rising. The gap to the linen was 1.5–2.1 mm during the hold. Neither turn showed her right fingers cutting through the front folds at the waist. In the resting pose her two heels came within 3.2 mm of the pad. Duan braced for 126 and 93 frames respectively, with a clearance of 0.8–2.6 mm. His fingers roll onto the side of his hand as the shoulder descends. He turns his head to one side, leaving about 2 cm to the headboard. The headcloth compresses into the soft bolster by up to 8 mm during breathing. These are surface checks on the sampled poses. They do not establish contact for every fold of the clothing.

At the orchard door the carrier starts turning as he steps round the stool. The remaining pivot went from about 165° to 83°. An intermediate version still turned him too far towards the table on his approach. From tick 13,342 to the pull, compare his facing with the direction he faces 0.58 s into the pull. At 60 Hz the largest difference went from 165.07° to 98.69°. He reaches for the wood, shifts his weight back and lets the moving leaf clear him. The focused check covers 20, 30, 60, 90 and 120 Hz. Across the five rates the closest hand was within 1.97 cm at the last closed and first moving samples, the trunk stayed at least 25.6 cm away, and no tested body vertex entered a moving leaf. The harness check matched 3,719 of 3,721 loose points in both directions. The largest step at the switch was 3.42 cm in both that check and the winter run. The latter measured 550 front-rope grips within 0.87 cm and 617 samples during the slide to the knot within 3.81 cm of the strand.

Bai's basket showed a larger change than Duan’s pack. In the winter day the largest displacement of a matched vertex across the 18 switches between her loose and worn meshes was 5.53 cm. The loose straps are rigid and the worn straps bend. The test allows under 6 cm on these loads. This limit can still admit a visible shift at the strap. Separately, the largest motion from the floor to the first frame of any of her nine lifts was 1.18 cm. The two measurements compare different stages of the pickup.

For the five handheld pieces the test scales motion to 1/60 s and requires less than 3.5 cm over that interval. The largest single change was 7.69 cm for the tool in Meng’s right hand over a 20 Hz frame, equivalent to 2.56 cm per 1/60 s. The test allows that larger step when fewer poses are drawn.

## What the camera showed

Reviewers saw up to 15 frames at a time without captions. The ordered samples help judge purpose and contact. They can miss a movement between two pictures. For example, at the first breakfast Bai’s bowl seemed to appear in her hand and Duan’s forearms appeared to cross. In the continuous spring trace both utensils kept their tabletop transforms at pickup. The closest spacing between the two elbow-to-wrist segments during the first 1.5 seconds was 22.6 cm for Bai and 25.7 cm for Duan. Sampling every five frames still gave the impression of a missed grip. The bowl centre advanced by at most 1.70 cm in one frame over the first 1.5 s, the chopsticks by at most 2.51 cm. The forearm centre lines and prop positions do not measure the edges of the sleeves or how tightly the fingers close. The parked counting frame also appeared to be in the way of the broom. The closest sampled distance between their triangles was 5.61 cm at 60 Hz and 5.47 cm at 120 Hz.

The door review on `813f9df7f` flagged a late turn, a sliding left shoe, a sudden step back and an open hand above the ring. Those pictures are a quarter second apart. In the 60 Hz spring trace, Duan turned at most 3.34° in one frame between ticks 13,372 and 13,392. From 13,397 through 13,414 the left foot lifted twice, with the other foot supporting him. Neither toe moved horizontally in consecutive planted frames during that retreat. His pelvis did move back about 56 cm in under a second. The fast retreat and the way the head followed the shoulders looked abrupt. The grip is against the wood above the ring.

On `25585706e` Duan looks towards the leaf on the final side step. The same gaze model that follows work in the hands brings the eyes round first. At all five rates on the last moving frame the head was already 26.8–27.2° to the right of its usual stance before the pivot. After crossing, the door no longer held his gaze. The timing and locations of the retreat and hand contact are unchanged.

A fresh blind review of that approach, six frames apart, saw the head lead the shoulders and the front foot hold at the door. The wide stance beside the stool, the turn and a step towards the leaf still looked abrupt. The reader saw an apparent slide of the supporting sandal and a loose grip at the chest. To check the timing against the spring trace, look at ticks 13,366–13,378. The right footprint stayed fixed during the plant. The toe joint ranged over 0.15 cm and 1.36 cm on the two horizontal axes as the foot rolled. At ticks 13,386–13,388 the left toe travelled as much as 22.3 cm in six frames during the swing while the right toe held still. The camera samples omit most of that swing. They stop before the latch moves.

Jin’s loose left cuff caught on the edge of the pad as she sat down and rose. Lifting it ahead of the turn reduced the largest step of a sleeve point during that part of the movement from over 17 cm to 1.56 cm or less at 60 Hz. This comparison includes the material’s pad correction. The earlier outer robe also let the right knee show through. With the folds lifted, no right trouser triangle crossed the outer robe in the tested section of either turn, from 43% to 65% of the lying-down motion. That check includes the trouser inset and excludes the view-dependent depth adjustment.

The right hand releases as Jin settles onto the edge of the bed. In a 60 Hz check the two shoes came within 2 cm of the floor 15 frames apart. Samples almost half a second apart made the heels look as if they dropped together. The folds also appeared to merge into the linen. The highest point on the pad measured 1.67 mm above the nominal surface. Allowing 1.8 mm for the seam in the material left at least 1.40 mm between the pad and the sampled skirt vertices in four seated poses, before the view-dependent adjustment. The last blind review still saw the pad edge through the skirt. A vertex test at the top can miss the strip connecting two vertices across the edge. The material still lifts cloth abruptly when a hanging point crosses the edge of the support, particularly at the rear hem and right cuff. A narrow band of cloth can change shape there even with a smooth underlying pose.

Qiu carried her hands as high on the stairs as when she was working. The strand now rocks with her stride. Measure the regular walk above 60 cm/s and 99% layer weight. At 60 Hz her wrist midpoint fell by 4 cm relative to her chest. The middle 90% of left-minus-right wrist heights covers 0.11–4.82 cm, up from 2.45–2.52 cm. Median wrist spacing stayed at 30.93 cm. A fresh reading confirmed the lower carry and stable foot placement, but the grip can look open and the elbows stiff.

**Remaining issues.** The [rigid loops](README.md#picking-up-the-load) on Duan’s pack can still pass through a sleeve as he puts it on. The crate itself remains continuous. The jacket can expose the top of the trousers when he folds his legs. Jin’s hand and cuff meet briefly early in the crouch. Hands can appear to cross as both diners reach, and the grip on the chopsticks and drill can look loose. A high elbow can hide a hand under Bai’s hat. Qiu’s pleats can flare out as each knee clears a stair, and Qiu’s strand is hard to distinguish against the plaster. The grower can still look crouched under the basket, with her toes pointing outwards through a tight bend. The porter’s rest can look stiff. A porch post hides part of Jin’s counting frame in the late afternoon. Some silhouettes leave a temporal trail in the door light. The blind reviews flagged these close-ups. They did not give visual approval. These are editor observations. The measured continuity of a hand or a tool does not establish clearance for every vertex or visual approval of the cast.

## Frame time

These paired runs compare `0ff1f38ff` to `6208da40a`, which ran the gameplay module built for `813f9df7f`. Both use the same city and resident assets. The offscreen Unreal Editor game used UE 5.8.4, D3D12, a Ryzen 7 7800X3D and GeForce RTX 3080 10 GB. Both presets used TSR at 100% with VSync off. Epic ran at 2560 × 1440 and Low at 1920 × 1080. Each process settled for six simulated seconds after resetting the clock. The door view had another 7.25 seconds to let Duan approach. Timing covered 720 uncapped wall intervals at 60 fixed simulation steps per second. Each process took its screenshot after timing.

The control keeps the original 24 people standing with `-MurimNoLane`. The live view runs two of those people plus three copies, 27 people in all. For each view and preset the starting revision used two pairs of fresh processes and the new revision used three. Each successive pair reversed the launch order. The [record](motion-evidence.json) keeps the view, tick, build and asset hashes, raw run summaries and telemetry digests. The first terrace pair on the starting revision shared editor startup time with two still captures. The game logs put the capture windows outside the timed intervals. The capture tool changed at `6208da40a` to start the separate crossing stills 0.25 s later. The timing code, windows and launch settings are identical.

For each run, divide 720 by elapsed wall seconds. The arrow gives the two mean frame rates. "Added" is live mean frame time less standing mean frame time, paired on the same build. The range spans the three observed differences. "Change" subtracts the original added time from the revised added time. These are local editor measurements under the two camera positions.

| View | Preset | Revised standing → live FPS | Added | Range (ms) | Original added | Change |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Terrace | Epic | 93.9 → 86.0 | +0.975 ms | +0.966 to +0.981 | +0.928 ms | +0.047 ms |
| Terrace | Low | 158.0 → 145.0 | +0.569 ms | +0.566 to +0.572 | +0.560 ms | +0.009 ms |
| Orchard door | Epic | 104.5 → 93.5 | +1.131 ms | +1.120 to +1.147 | +1.150 ms | -0.019 ms |
| Orchard door | Low | 179.7 → 154.9 | +0.892 ms | +0.887 to +0.900 | +0.887 ms | +0.005 ms |

On the terrace the mean added time rose by about 0.05 ms at Epic and 0.01 ms at Low. At the orchard door the change at Epic was smaller than the spread between revised pairs. Small differences between builds can reflect run order or load. No frame over 33 ms was recorded in the 24 revised windows. The live cost includes rendering three more people, their equipment and the five routines. The game thread alone took an additional 0.145 ms at the terrace and 0.321 ms at the door on Epic. Game, render and GPU times can overlap.

After the glance change on `25585706e` the orchard door had one further pair per preset. Epic went from 105.8 to 94.1 FPS (+1.174 ms). Low went from 180.1 to 155.0 FPS (+0.901 ms). A separate blind review was running at the time. These single pairs are separate from the averages above and cannot isolate the cost of changing the gaze.

## Recheck

On the gameplay revision `97b6fd8b0`, 482 Unreal automation tests passed with NullRHI. The two renderer-only checks passed separately. The 14 focused tests passed on `d83135fbe` and again on `813f9df7f`. They covered all 24 days and 68 further winter schedules, including 12 with simultaneous departures on shared stairs. The 12 focused tests on `73b185bb2` repeated the gait, turn, footing, lane session, live winter day and orchard door checks after the stance change. All 14 ran again in two groups on `25585706e` after the gaze change. The frame measurements predate the repair to the stair reservation. All 14 passed again in two groups on `5c0ff27ed`. The tests for residents, population and navigation passed all 264 Python cases. The population, look coverage and furniture checks passed. See the [first pass](README.md) for the full-suite commands.

The 15-stop tour passed on Epic and Low. The first revised crossing capture ended when the leaf was still 9% open. Starting 0.25 s later kept both ends of the swing in frame. On each preset the 15 samples spanned ticks 13,381 to 13,483, 22 rendered frames apart, with the door shut, fully open and shut again. The tool still requires a complete crossing. All 11 capture tests passed after the change.

The repeatable checks are the [world and calendar tests](../../../Source/MurimGameTests/Private/Tests/Runtime/MurimResidentLaneTests.cpp), [pause and obstruction cases](../../../Source/MurimGameTests/Private/Tests/Runtime/MurimResidentLaneJumpTests.cpp), the [step model](../../../Source/MurimCore/Private/Tests/MurimResidentMoveTests.cpp) and the [cycle test](../../../Source/MurimCore/Private/Tests/MurimResidentLaneTests.cpp). The spring traces at 60 and 120 Hz are supplementary observations. The large frame dumps and temporary sampling code stay out of the build.

```powershell
python -B tools/shuangjin/engine/build_cpp.py
python -B tools/shuangjin/engine/tests.py 'T_CORE_50+T_CORE_53+T_CORE_54+T_ENG_90+T_ENG_91+T_ENG_92+T_ENG_93+T_ENG_94+T_ENG_95+T_ENG_96' --log lane-focused.log
python -B -m tools.shuangjin.residents.lane_cost --pairs 3
python -B -m tools.shuangjin.residents.lane_cost --gate --pairs 3
python -B -m tools.shuangjin.residents.lane_cost --gate --pairs 1
python -B -m tools.shuangjin.residents.lane_cost --tour
python -B -m tools.shuangjin.residents.lane_cost --crossing
```

Use the [additional camera commands](README.md) to examine the transfer, opening and crossing. A clock cut is useful for a close-up. Start before dawn to see the timing produced by the actual trips.
