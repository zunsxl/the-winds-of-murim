# Hua Yan on foot · PR 106

## Comparison chosen before the review

Use the [movement target baseline](../../movement-baseline.md) for timing, stance, footfalls and weight transfer.
Use the [character targets](../../character-baseline.md#target-frames) for the model at matched head size.
All eight target stills matched the published SHA-256 values on 28 December 2026 UTC.
Read f01 and f10 for face and hands, b01 for hair and d01 and d02 for front and back layers.
Keep a07 separate as cinematic evidence. The two [lighting references](../../references/visual-fidelity/)
show silhouette and contrast only.

For a moving comparison, use 03:54.1–03:56.9 of S-GAME's
[Year of the Snake gameplay trailer](https://www.youtube.com/watch?v=Ogm8X8SSyxs) from 21 January 2025.
Watch the head relative to the shoulders, the heel behind the hips, the swing of the forearms
and the change of trunk angle into braking. This is an edited combat sprint with a HUD.
It cannot settle how an ordinary walk turns, how a foot lands on a city stair or how a retail controller feels.
Use Murim's planted stop and its own walk and jog timings.

The reference is the video track of [Steam](https://store.steampowered.com/app/4115450/) movie 257249813.
In the [H.264 manifest](https://video.akamai.steamstatic.com/store_trailers/4115450/2061584490/a70ec30e56624f05d2b4d6c30f172031c6e09121/1765775351/dash_h264.mpd?t=1765779154),
join `init-stream0.m4s` and `chunk-stream0-00079.m4s` byte for byte.
The silent excerpt runs from 234 s to just before 237 s, 180 frames at 1920 × 1080 and 60 Hz.
Its SHA-256 is `9556d8e9b7f47ac73833d49bfbedf74cde542ce08257fcb9686c54b2e307cc7e`.
The comparison uses frames 6–174 inclusive, counting from zero. Keep the reference media outside the project.

## What changed

[DEC-173](../../decisions.md#playable-hero) keeps the approved Hua Yan model and worn pieces fixed.
The [current on-foot trial](../../movement-baseline.md#current-baseline) is the comparison for regressions.
The [pinned cast and raised floor](../../character-model-standard.md#reference-cast) still govern the model.
No changes here to the mesh, skeleton asset, ornaments, costume, weights, skin or materials.

The earlier walk straightened her supporting leg and lowered the turn rate from 540 to 260 degrees per second.
The earlier slope and stop pass added left and right braking and reversal clips for the jog.
The sharpest walking corners still cost up to 40% of her pace for about half a second.
The first turn response and the slower arc matter separately. The owner still needs to judge the latter in play.

This pass keeps that timing when a new input interrupts the turn, carries the chosen pivot side into the pose
and advances the test body by the same mean velocity the movement component uses.
The contact checks follow the intended landing across a change of clip or stair detection.
A stop can finish an airborne step without authorising a second one. A real ledge still shortens the last step.
See [When a foot is meant to be down](../../specs/v0.3.0-technical-spec.md#risks-and-technical-decisions)
for how the score and the separate floor measurement work.

## Imported motion

Compared with the previous PR head `d846b3871`, the authoring pass changed 20 clips.
The Blender readback and Unreal import verification covered all 31 clips and 2,096 keys.
The largest measured source contact drift was 0.93 cm. That check covers the clip before terrain adjustment.

| Inspection | Earlier motion | Revised motion |
|---|---|---|
| Toe rotation change at strike across six stair clips | 5.97–27.45° | 0.29–1.71° |
| Smallest elbow bend on jog and sprint | 4° and 0° | 12° on both |
| Worst ankle edge stretch during swing in seven clips | 3.23 times rest length | 1.96 times |
| Swing edges above twice rest length, counting each affected key | 10,100 | 0 |

The skin test sampled 364 keys in JogStart, Sprint, SprintStart, both SprintStops and both Pivots.
Letting the foot follow the shin during a high kick kept the supporting ankle and the joins intact.
The count is limited to swings in those seven clips. Seven planted pivot edges still reach about 2.04 times
rest length. Separate stair and jump poses can also exceed twice rest length.
The edge ratio flags distortion. It cannot establish clearance.

The hair follows the head with a delay. The solver now limits the bend on the displayed locks and eases
them clear of the shoulder on a rapid restart. The fixed attachments still travel with the head.
In 540 native trials at 30, 60 and 120 Hz, the combined bend, travel and shoulder checks
went from 16 misses to zero. The repeat at 144, 165 and 240 Hz added 65,262 frames without a miss.
These checks use collision shapes around the body. They cannot resolve a single strand against skin.

## Support and timing

The [movement checks](../../movement-baseline.md) and [AC-005](../../specs/v0.3.0.md) keep the 3 cm
planted-foot limit. The native runs below used the production solver and exported clip samples.
They isolate a motion change without Unreal compression, live collision or camera motion.

- On a jogging corner the pelvis moves toward the outside ankle when necessary. In the 90° tests
  the largest drop below a straight jog fell from 5.69 to 4.39 cm. All 4,014 scheduled contact samples
  held. The largest measured drift was 1.63 cm or less.
- In 840 turns from 30° to 115° in either direction at 20 stride phases per rate, dips over 5 cm
  fell from 96 to 43. Missed holds fell from 128 to 48 out of 24,444 scheduled samples.
  Some approaches still catch sideways. At 30 Hz the largest single-frame hip displacement relative
  to the root went from 2.71 to 7.36 cm. The largest remaining vertical dip was 6.26 cm.
- A stop used to count the frame that changes clips twice. The fix added 165 scheduled contact
  samples across 3,284 stop and reversal trials, all held. Maximum drift remained 2.15 cm.
- The jump check now starts at the last supported pose. The body uses mean vertical speed over the
  frame. Across 493 moving launches per rig, the worst measured push-off slide fell from 4.47 to
  1.57 cm on exported clips and from 3.81 to 1.70 cm on generated test clips. At 30 Hz moving feet
  cleared 2 cm before the first post-press sample. That rate supplies no sub-frame slide measurement.
- When a high step folds the leg under the hip and the toe probe has no ground, the assumed floor
  follows the fold. On a 30 Hz uphill sprint the right toe went from 2.46°, 36.97°, 3.09° across
  three frames to 1.15°, 0.61°, 3.09°. Replaying 126 approaches removed 87 changes over 20°
  without introducing a new one. No measured landing moved. On the earlier city geometry six
  short toe overlaps up to 2.20 cm remained during support. The longest lasted 50 ms.

## In the editor

The test used the imported 1.68 m hero in Shuangjin on UE 5.8 at `928c9ccb5` with a local diagnostic
actor. It ran offscreen at Epic 2560 × 1440, 100% TSR, clear spring day 3 at 06:00.
The actor advanced by the movement model's mean velocity, sampled ground beneath the body and refreshed
the imported animation pose. It bypassed player input, capsule sweeps and camera collision.
All three gaits started from rest. World locations below are in cm.

| Flat pacing at 30, 60 and 120 Hz | Walk | Jog | Sprint |
|---|---:|---:|---:|
| Speed in m/s | 1.40 | 3.80 | 5.90 |
| Stride clock in steps/s | 1.90 | 3.00 | 3.75 |
| Seconds to full speed | 0.20 | 0.25–0.267 | 0.383–0.40 |
| Seconds to rest | 0.183–0.20 | 0.20 | 0.25–0.267 |
| Mean forward lean at 60 Hz | 1.0° | 12.8° | 21.5° |

The straight runs began at (−8325.4, −14966.6, 800) facing −41.73°. The walk, jog and sprint
held their target speeds and rhythms after 1.2 s. Three additional runs switched gaits on the same
paving. The largest three-dimensional displacement from the first frame of a scheduled contact
across these twelve runs was 2.40 cm.

Another 57 runs covered stops, reversals, corners and slopes at the same rates.
The straight approach to turns began at (−8212.2, −14839.7, 800) facing −41.73°.
The slopes began at (15706, 6700, 2487) facing 45° or (16620, 7620, 2797) facing −135°.
Peak scheduled drift was 2.39 cm, including 2.37 cm or less on the slopes.
At 60 Hz the sprint stop travelled 73.75 cm and the reversal reached full speed in 0.65 s.
The jog reversal took 0.483 s. A drift result within 3 cm does not mean every scheduled
sample was held. A foot can leave the ground early without moving that far.

The public flight used the live stair detector at X = −4600, starting below Y = 15600 facing 90°
or above Y = 17610 facing −90°. Approach offsets were 0 to 78 cm in 13 cm increments.
After the city collision update in `eeebf3e07`, the downhill sprint from 39 cm at 120 Hz
released the right foot two frames early. Displacement reached 3.72 cm.
The solver now checks whether the current plan already calls for lift within the next 20 ms
before it takes an early step. It keeps the previous pose's reach and time together.
On the same 21-frame contact the repeat measured 1.76 cm of drift. The solver held 20 frames,
up from 19, so the last frame is still a missed hold.

## Scope of the comparison

At 1.68 m the sprint target of 5.9 m/s works out to 3.51 body heights per second.
The cadence matches the published 3.75 steps/s. The steady sprint leans about 5.5° less than
the single 27° reference observation. Here lean is the angle from vertical between the hip and
shoulder midpoints along the facing direction. The source angle comes from a side view.
The earlier profile and rear studies let us compare stride, arm carry, head stability and hair return
with the gameplay excerpt. The reference shows a committed forward drive and clear recovery of
the trailing leg. The hero's loose hair reads in larger groups than b01, especially toward the ends.
The hands and wrist silhouettes need to remain clear of the torso as the arms reverse.
The approved costume and hair geometry limit how close layered detail can get to the reference.
The prior controls predate this clip import and changes to city collision.

The last archived foot check had 345 passes out of 348. Its three misses were right-foot support
in the walk, a change of pace on worn paving and a downhill sprint. The new diagnostics exercise those
areas separately. [DEC-171](../../decisions.md#automated-playtests-retired) retired the packaged scripts.
The historical count stands. No new package or automated playtest was run.

This is a movement study. The final Epic and Low action review at 2, 3.5 and 6 m, the three
independent target readings, and the owner's controller judgment remain open.
Keep the previous [review findings](README.md) and the working baseline in force.
