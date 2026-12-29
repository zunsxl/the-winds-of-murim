# Hua Yan · Stride and turn follow-up

28 December 2026 · [Previous hand-off](handoff.md) · [Running study](../../proposals/hua-yan-running.md) · [Movement baseline](../../movement-baseline.md)

## Scope

The owner’s quay recording shows a pause in the backswing and a stiff transfer of weight. The second recording shows the legs winding across each other on repeated changes of direction, particularly near 7.5 and 10 seconds. The comparison build was `714b5ce28`. Both recordings, study footage and working captures stay out of the repository.

Under [DEC-173](../../decisions.md#playable-hero) and [AC-001 to AC-005](../../specs/v0.3.0.md), keep the approved figure at rest, her skeleton, outfit, textures, speed and response times. The owner allowed two trials, a 3.3 step/s flat jog conditional on contact and turn checks, and a local hip and upper-thigh weight repair. The [running study](../../proposals/hua-yan-running.md) still calls for a small delay before the hands settle. No package, release or change of the owner’s current baseline is part of this pass.

## What changed

- The arms come through the back of the swing sooner. A small lead from the collarbone, a delayed turn of the palm and a looser grip keep the arm moving even as the elbow opens. The right arm still clears the armlet. The advancing hip leads the strike and takes the load as the opposite side drops.
- The right foot lands on frame 10 of the jog start. Frame 22 meets the left strike of the loop. Each foot has 35% of a stride on the ground. The 36-frame source cycle at 60 Hz covers 228 cm. Distance drives it at 3.3 steps/s in play. The stair jog stays at 3.0, the sprint at 3.75. Twenty of the 32 clips changed, including the starts, stops, pivots, running leaps and stairs that share the arm motion.
- The hips and chest now choose the next direction from the current facing. A reversal sheds the previous angular speed. The free leg tracks the turning body, leaves room for the planted heel and lowers into the next contact. Height prediction includes the distance still to brake. At a slant, both collision sweeps contribute to the estimate of stopping room.
- [Hip weights](../../../tools/dcc/hero/character/hip_weights.py) redistribute the local budget among the pelvis, the two thighs and their first twists. The [proof](../../../tools/dcc/hero/character/proof_rules.py) pins the repaired rows independently. Restoring those five columns must recover the entire previous playable skin.

## How to reproduce the checks

Follow the [rig rebuild](../../../tools/dcc/hero/character/README.md) and [clip rebuild](../../../ArtSource/Animation/HuaYan/README.md#rebuild-the-clips) in that order. The [FBX measurements](../../../Staging/Characters/HuaYan/Animations/report.json), [reopened clips](../../../Staging/Characters/HuaYan/Animations/unreal.json), [costume proof](../../../ArtSource/Characters/HuaYanHero/costume_proof.json) and [saved mesh verification](../../../Staging/Characters/HuaYan/unreal.json) travel with the branch.

Run `python tools/shuangjin/engine/build_cpp.py`, then `python tools/shuangjin/engine/tests.py "MurimCore.Hero+Murim.Runtime.Hero"`. For the reported cases, watch `HeroLegs.RunningStride`, `HeroLegs.RepeatedCuts`, `HeroLegs.TurnsBackOnTheRightFoot`, `Hero.T_ENG_41_CameraTurnsIntoTheWall` and `HeroAnim.ImportedAssets`. Keep the clearance, joint motion, sole drift, start and stop limits in force.

## What the run looks like in the measurements

The [41 readings](reference-match.md#the-41-quantities) from Yue Qingshu are the comparison, with the original margins. The film has one run at about the speed of Hua Yan’s jog. It provides no sprint or repeated reversal to score. The earlier local replay rig and its copy of the reference were unavailable here. A new editor fixture drove the loaded pose solver, and a second one drove the actual character, its movement and its camera on the Crossings map. The two fixtures cannot certify a percentage of visual identity. The previous 30/41 tally belongs to the previous run.

In this fixture 36 of the 41 quantities fall inside the published ranges without having to choose a favourable interpretation of the other five. The five to check visually are the instant of push-off, hair angle, foot spacing at rest, when the hands settle and the line used to judge arm height in a leap. For example, 74.97° from shoulder to wrist is just outside the 75° minimum, while the upper arm clears it. These are individual measurements. They carry different visual weight.

| Measure | Lead reading | This pass at 60 Hz |
|---|---:|---:|
| Steps per second on level ground | 3.3 ± 0.1 | 3.3 |
| Share of a stride in contact / in flight per step, in the clip | 0.37 / 0.13 ± 0.03 | 0.35 / 0.15 |
| First new contact / time to the next one | 0.10–0.18 / 0.20 s, ± 0.03 s | 0.183 / 0.217 s |
| Mean elbow bend in the first 0.25 s | under 30° | 25° left, 27° right |
| Push-off knee bend in the clip | 15–20° ± 7° | 17° at the end of left contact |
| Furthest hip-to-ankle extension behind vertical | 38° ± 5° at push-off | 39° peak, after the hold releases. At the last locked sample it is only 23–25° |
| Maximum swing knee bend / thigh lift | 95° ± 12° / 45° ± 7° | 104° / 44° |
| Mean lateral distance between foot centres | 4 ± 4 cm | 7.1 cm |
| Trunk lean / head travel vertically and sideways | 14° ± 6° / 8 ± 2.4 and 6–7 ± 2 cm | 11° / 6.4 and 6.2 cm |
| Elbow bend at low point / front / back | 20–30 / 75–80 / 40–55° | 30 / 75 / 45° |
| Upper arm back / forward | 50–60 / 5–15° ± 12° | 65 / 8° |
| Wrist height at low point / range ahead and behind shoulder | 0 ± 5 / 24 ± 7 and 28 ± 8 cm | −1.6 / 21.8 and 26.5 cm |
| Left hand travel | 50 ± 11 cm | 48.4 cm |
| Width at low point / front / rear elbow | 23–32 / 12–18 / 25–30 cm | 23.5 / 14.7 / 23.6 cm |
| Hair swing across the back | 20 ± 7 cm | 14.7 cm at the last joint |
| Hair angle from vertical and time to peak in a corner | 80–90° ± 10° at 0.20–0.25 s | 69.8° across joints 01 to 06, 12 frames after the first turn sample. The previous run in this fixture reached 62.1° |
| Time to 81° of a 90° turn / speed retained | 0.10–0.17 s / all | 0.15 s / 380 cm/s |
| Spread of head, chest and pelvis halfway through the turn | 0.02–0.03 s ± 0.02 s | 0.017 s |
| Peak lean forward / sideways in the turn | 18–28° ± 5° / at most 8° | 17° / 3.6° |
| Last two contacts in a stop / backward lean | 0.20–0.27 s / under 8° | 0.20 s / 4.8° |
| Resting stance fore and aft / across | 0–5 / 0–8 cm | 2.8 / 7.8 cm at the ankles. The turned-out foot centres are about 10.4 cm apart |
| Hands / hair settle after the last contact | 0–0.17 / 0.2–0.3 s | Left hand within 1 cm of rest after 0.15 s relative to the pelvis. In world space the hands take 0.23 and 0.25 s, the last hair joint 0.32 s |
| Running leap, both arms averaged | 90° ± 15° | 82.58° at the upper arms and 74.97° on a line to the wrists at the apex |

The extension and hair measurements are sensitive to the frame and points chosen. For example, the previous jog in this fixture peaks at 43° but reaches just 24–25° at the end of the hold. Avoid treating these peaks as precise film matches.

For the single run, measure the left side in the facing frame over 2.2 seconds at speed. For the corner, request a right angle after 0.42 seconds at speed. For the stop, release the key 1.75 seconds after starting. The flight and contact shares are authored, while a runtime contact counts when the solver actually sets the foot down. Raw clip playback at 60 Hz would give 3.333 steps/s.

In matching 60 Hz straight takes, the left and right wrists previously travelled 41.7 and 41.2 cm relative to their shoulders. They stayed in the last centimetre of the backswing for 23% and 28% of the run. With this change they travelled 48.4 and 48.0 cm and spent 7% and 10% there. At a sprint, travel increased from 46.8 and 47.4 cm to 49.9 and 50.5 cm. The wrists spent 11% and 12% at the rear of the swing, down from 20% and 23%.

The four-stride regression test samples a different interval. At 60 Hz it measured 9% and 10% at a jog, 13% and 11% at a sprint. The pelvis turned through 16° at a jog and 19° at a sprint, opposing the ribs in 94% and 93% of the samples.

## Repeated changes of direction

`RepeatedCuts` starts at 16 points in a stride, at a jog and a sprint, at 30, 60 and 120 Hz. It alternates three pairs of headings, holds the second heading of each pair for an extra 25 ms, then goes straight for 0.6 s. The listed angles are the headings on either side of straight. The 90° row therefore asks for complete reversals.

| Headings | First hold | Takes | Closest ankles in 3D | Least sideways separation of knees | Worst sole drift | Worst float |
|---|---|---:|---:|---:|---:|---:|
| ±45° | 0.20 or 0.28 s | 192 | 16.7 cm | 8.0 cm | 2.2 cm | 1.2 cm |
| ±90° | 0.21 s | 96 | 8.2 cm | 4.9 cm | 1.8 cm | 1.2 cm |
| ±135° | 0.17 s | 96 | 10.6 cm | 4.0 cm | 1.8 cm | 2.2 cm |

On the diagonal changes both gaits kept full speed. The feet stayed on their own sides with at least 1.7 cm to spare. In the separate six-pair replay with 0.20 / 0.233 s holds, the old jog and sprint crossed by 30.6 and 27.4 cm sideways. The new minima were 2.2 and 5.7 cm apart. At a full reversal the facing can turn through the line of two planted feet. Projecting onto the new sideways axis alone can show a crossover even with the ankles apart in space. The sharpest pivot also takes a hand about 0.5 cm inside the thigh proxy, within the existing 1 cm allowance.

The wider `T-ENG-41` sweep exposed the old prediction error at 63 and 64 cm. For the 63 cm gap with the key −16° off square, the jog advanced 31.3, 49.6 and 58.4 cm at 30, 60 and 120 Hz. Using the slant measured by the two sweeps gave 49.0, 49.6 and 58.4 cm. Each rate entered the stop and reached rest in 0.20 s.

## Skin and import checks

The editable rig and the staged FBX change 6,406 vertices. The saved Unreal mesh counts 6,405 above the comparison tolerance after quantisation. Maximum rest-position difference from the approved Blender surface was 0.000286 mm. The proof found no changed UV faces, material slots or weight changes outside the allowed regions. The original loose-hair and sandal adjustments are still part of the playable skin.

The rear hip edge between study vertices 27771 and 27773 is 5.58 mm long at rest. Replaying the same 32,900 original poses with the original and reopened weights isolates the skin change. The old peak was 54.85 mm. The repaired edge stayed between 5.02 and 6.82 mm. Across the 20,263 edges touching the region, the average number longer than twice their resting length fell from 50.54 to 0.24 per pose. The worst remaining stretch was 2.53 times rest length on a different edge. This check measures stretching. Folds and collisions need separate review.

Both running loops close at zero translation and rotation error. Maximum foot drift read back from the FBX was 0.381 cm at a jog and 0.56 cm at a sprint, under the 1.5 cm source limit. The two running leaps meet the opposite jog strike at zero measured joint gap. The roll test sums absolute forearm twist over every five-frame window on both arms. Sampling 89 joints at nine keys in each of the 32 reopened clips, the raw tracks differed by at most 0.0058 cm and 0.0125°. Compressed tracks differed by at most 0.0111 cm and 0.2338°.

## Crossings checks

A temporary editor fixture stepped the character on `L_ShuangjinCrossings`. Each step recorded both sole contacts, the camera and 129 joint transforms. The fixture and captures stay local. The 60 Hz comparison draws the recorded poses on the old and new skins from the same view. A separate editor replay uses the recorded camera, field of view and poses at noon with motion blur off and no HUD. The shoulder framing sometimes clips the rear sandal. Check the full figure in the comparison. To check the bridge case, start near (−8448, −11900, 792) cm facing −89°. Stand for 0.35 s, sprint for 1.25 s, alternate +45° for 0.20 s and −45° for 0.23 s five times, run straight for 0.75 s and release. Round each interval to a whole number of frames.

| Test group | Takes | Largest displacement of a held sole |
|---|---:|---:|
| Pier, six patterns at both speeds and three frame rates | 36 | 1.99 cm |
| Twelve street and bridge starts at 60 Hz | 78 | 1.87 cm |
| Shop approach repeated at both speeds and three frame rates | 6 | 1.86 cm |
| Temporary walls on either side of the pier approach, seven gaps, two turn timings, both speeds and three frame rates | 168 | 1.84 cm |

For each uninterrupted hold, measure the distance in world space from its first sole position. On the same 74,658 city poses, applying the original weights took the 5.58 mm edge to 58.49 mm. Applying the reopened repair kept it between 5.10 and 6.98 mm. The mean number of edges over twice their resting length fell from 32.40 to 0.15 per pose. The worst remaining ratio was 2.48 on a different edge.

**Where the feet can still cross.** At (−18000, −4110, 200) cm, facing −12°, jog into the shop obstruction for 3.05 s. At 60 Hz the old 27.2 cm projected crossover has fallen to 3.0 cm for one frame. The knees stayed apart. Turning beside a panel and a pillar together can still give a brief crossover of about 21 cm in projection. A separate 120 Hz swerve into pier furniture brought the ankle joints within 3.9 cm in space. The [wall follow-up](../../tech-debt.md) stays open.

## Follow-up on the review of `08713b0c0`

Measuring held soles missed a free foot jumping ahead when obstacle avoidance requested a pivot for a single frame. The new city test failed on that revision at both 60 and 120 Hz. A pivot cancelled during braking now resumes the incoming stride. Each new pivot publishes its own elapsed time and the point when its hips begin to turn. A step beside a post can only use the outward room swept on the game thread. The spacing spring relaxes at a rim or a wall and follows speed through a stop.

| Largest step of either ankle relative to the pelvis | Before at 60 Hz | After at 30 / 60 / 120 Hz |
|---|---:|---:|
| Jog into the shop obstruction | 38.14 cm | 23.42 / 17.42 / 7.96 cm |
| Jog beside the pier wall, 63 cm gap, turn after 1.6 s | 55.54 cm | 20.29 / 12.97 / 7.17 cm |

The previous result in world space on the pier was 61 cm. The test uses the pelvis as the origin so forward travel cannot mask a jump. The full Crossings sweep includes all 168 panel cases and the shop at all three rates. The revised shop run also removed the abrupt sideways corrections at rest.

On open ground the shoes could also intersect as the support changed, despite the ankle joints being apart. The arriving foot keeps the checked landing site while the support lifts, with space for the heel when an interrupted turn leaves the other foot across the hips. `SandalsDuringTransfer` checks two oriented segments from heel to toe and measures drift. A separate check skinned the reopened Unreal mesh, selected the triangles below 15 cm at rest and looked for edges of one shoe crossing the other shoe’s faces. There were no crossings in either reported sequence at 30, 60 or 120 Hz. The sequences are the ±90° jog at stride offset 14 of 16 and a 1.455 s jog followed by 0.16 s release, 0.20 s reversal and release again. The same mesh check found no crossings in a wider set of 102 takes, 48 repeated reversals and 54 interrupted restarts across the three frame rates. It checks the foot mesh in those specific takes. The proxy test cannot prove clearance for every input sequence.

`ReversesBesideAWall` checks toe penetration, drift and changes in joint rotation at 16 offsets at each rate. `PivotAgain` checks a second reversal during the drive out of the previous pivot. The exported running leaps now also have a five-interval forearm twist limit. The largest sum in the FBX readback was 8.897° against 10°.

## Leaving the supporting foot

All 262 headless tests passed on `b65dff757` after the first fixes. The next mesh sweep found intersections in 24 of 48 sprint reversals and 11 of 48 restarts after a 0.30 s pause. These were additional cases beyond the 102 above. In a turn, the final pose now compares oriented segments through the soles as a heel starts to lift. It adjusts only a free foot, inside the body’s collision radius. `SandalsLeavingSupport` covers both reported inputs at 30, 60 and 120 Hz. The largest drift in those six tests was 1.76 cm. The initial ten checks passed on the measurement build. **Final review outcome** — the subsequent clean run passed 12 of 13. `SlidesAlongWalls` failed at a 25° wall approach in a sprint at 60 Hz. The leg jolt reached 50°, up from 36° before this change and over the 45° limit. Repeating that test alone confirmed the failure. All three council seats requested changes. The [deferred findings](../../tech-debt.md#unresolved-blockers) record the remaining work after the two permitted fix rounds. Repeating the mesh check found no crossings across all 198 takes. This result is limited to those inputs and sampled frames.

The 60 Hz shop approach still shows one sideways flick of the raised foot as she hits the obstruction. In the sprint test alongside a wall, the hand proxy reached 3.6, 3.1 and 3.2 cm inside it at 30, 60 and 120 Hz. This exceeds the 3 cm straight-wall allowance. The new reversal test checks toes, drift and joint motion. The [remaining wall work](../../tech-debt.md) includes both observations.

## Beside a slanted wall, 29 December 2026

The jolt came from the clearance guard itself. It moved a free sandal up to 6 cm aside in one frame and dropped the move as suddenly at the 31 cm boundary or when a wall held the foot back. The poser now keeps that move from frame to frame, changes it by at most 140 cm/s and shortens it at the boundary. A planted sole still takes none of it.

| Speed of the move | Sprint at a wall 25° aside, 60 Hz | Takes in which the shoes cross, of 198 |
|---|---:|---|
| No guard | not measured | 37: 24 sprint reversals, 11 restarts after 0.30 s, 2 interrupted restarts |
| At once, as before | 50° | 2 interrupted restarts |
| 100 cm/s | 41° | 11 |
| 120 cm/s | not measured | 4 |
| **140 cm/s** | **43°**, limit 45° | 2 interrupted restarts |

The earlier mesh fixture was not kept, so it was written again: 48 jog reversals, 54 interrupted restarts, 48 sprint reversals and 48 restarts after a 0.30 s pause, at 30, 60 and 120 Hz, with the edges of each shoe tested against the faces of the other on the loaded mesh. Without the guard it finds the 24 and 11 cases reported above. The two interrupted restarts cross for one frame each at 30 Hz, with the old guard as well. All 263 headless tests pass with the change, `SlidesAlongWalls` among them. No visual review was repeated.

## Visual review

The Designer and independent Art Reviewer first read an unlabelled A/B comparison of recorded poses, then checked it against the character study, approved board and both target views under [PROC-004](../../decisions.md#standing-rules). They read sampled and consecutive 60 Hz frames independently. The Designer slightly preferred the candidate. The independent Art Reviewer slightly preferred the previous run. Both liked the quicker jog and both objected to the new chest turning almost front-on, then immediately unwinding during the jog switchback.

At `3387cae4f` the interrupted corner takes the shorter path and the jog turns more slowly while braking. In the first interruption the chest reached 94° from straight ahead, down from 179° in the first candidate. In the second the peak facing dropped from 122° to 96°. The test `T_CORE_23_CutAcrossACorner` covers the first interruption on both feet and in both directions. The revised comparison uses the same inputs and camera as before.

| Reviewer | Second reading of the revised movement and rig |
|---|---|
| Designer | Pass. The first turn redirects cleanly, the free sandal clears the supporting foot in the second turn and the wrist follows through in the run. The final stance is narrow and slightly turned out. |
| Independent Art Reviewer | Pass. The support takes the change of direction, the hip contour holds, and the second turn recovers after a short overlap in projection. No late ankle adjustment at rest. |

Each reviewer checked 80 revised offscreen stills and 40 controls, covering both shoulders, profile and three distances at Epic 2560 × 1440 and Low 1920 × 1080. Some views at 2 m crop the trailing shoe. A separate check of vertex spacing between the two sandals found a minimum of about 3 cm in the jog switchback and 1.5 cm in the jog stop. Vertex spacing alone cannot rule out all triangle intersections.

These are working editor checks. They do not establish real-time playback quality, live HUD readability under AC-011, owner acceptance or promotion to a current baseline.

## Verification on the branch

- The editor rebuilt after removing the temporary measurement fixtures. `python tools/shuangjin/engine/tests.py Murim` passed all 258 headless tests on the initial implementation. The first full run caught excessive movement at a ledge in `StepsAtRest`. Clearing sideways adjustment at the rim and retaining support there brought the test back inside its 1.5 cm limit.
- The four Python suites passed 99 tests after the first review, including source contact, forearm twist, wrong skin, wrong rig and importer checks. Unreal reopened 129 joints, seven slots, 14 textures and all 32 clips. All 128 limb girth comparisons passed. The largest change was 0.7% in the right thigh on `PivotL`.
- `git lfs fsck --objects origin/main..HEAD` passed. The PR preset passed all nine quality gates against `836e02cbb` on the implementation.
