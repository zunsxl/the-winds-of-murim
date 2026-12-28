# Hua Yan against her lead reference · 28 December 2026

**Ready for the owner to play. A council of three models approved it two to one in its last review** · Continues the [running rework](running-rework.md) · Built from the [running study](../../proposals/hua-yan-running.md) · Editor build, not a package · The owner has not judged her movement yet

## What was asked and what can be claimed

The owner asked that her movement "function 99% identical to the lead reference", Yue Qingshu crossing the village in *Sword and Fairy: Together Forever*. The rework before this one never watched that film. This pass did, frame by frame at 60 frames a second.

**It does not claim 99%.** The film gives 41 quantities that can be read and measured. The build before met 15 of them and this one meets 30, each counted inside the reading's own margin of error. The [full list](#the-41-quantities) is below. Steps per second is one of the misses, because the study's own checks fix it. The readings are by eye from a camera behind and above her. Angles are good to about 10°, times to about two frames.

The film was studied for timing, rhythm and proportion under [ART-RULE-003](../../decisions.md#art-sourcing-rules). Nothing was traced and no pose was taken from it. The clips are still built from the ACCAD takes and our own scores. No frame of the film is in the repository.

## What the film showed

- **Both arms hang low and long.** Her sword floats at her back and her hands are empty. The elbow is nearly straight as the hand passes the thigh and folds only in front. Hua Yan ran with both elbows near a right angle.
- **She has one run**, 3.3 steps a second at roughly 3.9 m/s. That is Hua Yan's jog. The film shows no sprint, so the sprint carries the same style further and is our own judgement.
- **A right-angle corner takes 0.10 to 0.17 s**, without a braking foot. She throws her trunk into the new way and her hair flies out almost level.
- **A stop is one foot planted and the other closed beside it** in 0.20 to 0.27 s. No skid and no crouch.
- **In a jump both arms open to the side** to shoulder height within 0.15 s.

## What changed

| Beat | Before | Now | Where |
|---|---|---|---|
| Arms | Bent 85 to 120° all the time | Long and low, bent about 25° at the thigh, 75° in front, 45° behind. The right one still opens wider for the armlet | `arms.py`, `recipes.py` |
| Jog | Trunk 7° forward, feet 10 cm apart | Trunk 10° forward, feet 7 cm apart, the shin folds less in the swing | `recipes.py` |
| Corner | 480 and 300° a second, chest up to 35° ahead | 580 and 400° a second, chest up to 24° ahead, more lean in the strides after it | `HeroMovement.json`, `MurimHeroAnimLean` |
| Start with a turn | Fell back to the walk's turn rate on the way | Keeps the run's rate. 90° in about 0.13 s, before 0.22 s | `MurimHeroLocomotionModel` |
| Hair | Hung down her back at every speed | Streams, waves with the stride and flies out of a corner | `MurimHeroHair` |
| Stop | Feet up to 13 cm out of line, sprint leaning back by 19° | Feet within 3 cm of level, trunk nearly upright | `moves.py` |
| Jump | Arms by her ribs | Both arms open to the side, 77° from hanging on average from a stand and 58° in a running leap | `moves.py` |
| Hands near the body | Moved away once they touched | Looks 45 ms ahead and moves away before | `MurimHeroArmGuard`, `MurimHeroGiveWay` |

Kept as they were, because the study's own checks ask for it: speed, steps per second, the time of every start, stop and reversal, and the drift limits for a standing foot. [DEC-173](../../decisions.md#playable-hero) holds: no change to mesh, skeleton, weights, costume, sandals, jewellery, hair pieces or materials.

## Measured in the game

A local rig played both builds with key input in `L_ShuangjinCrossings`. It is not in the repository. 226 routes over paving, slopes, doors, stairs, corners, reversals, stops, jumps, walls and posts gave 320 takes at 30, 60 and 120 fps, 287 of them with the old build as well. For the old build its speed, rhythm, lean and elbows agree with the [running rework](running-rework.md#measured-in-the-game). Sudden jumps are counted against new limits here and do not compare with that record.

| Against the reference | Reference, read by eye | Before | Now |
|---|---|---:|---:|
| Elbow bend at the thigh, in front, behind, jog | 20–30°, 75–80°, 40–55° | 94°, 100°, 91° | 29°, 73°, 46° |
| Lowest point of the wrist over the hip joint, jog | about 0 cm | 14 cm | -1 cm |
| Travel of the hand, front to back, jog | about 50 cm | 26 cm | 42 cm |
| Trunk forward, jog | 14° ± 6° | 7° | 10° |
| Most knee bend in the swing, jog | 95° ± 12° | 113° | 107° |
| Between the foot centres, jog | 4 cm ± 4 | 10 cm | 7 cm |
| A 90° corner, from the key to 90% of the turn, jog, sprint | 0.10–0.17 s for the whole turn | 0.17, 0.27 s | 0.13, 0.20 s |
| Most trunk lean after that corner, jog, sprint | 18–28° ± 5° | 8°, 17° | 16°, 19° |
| Hair at its highest in that corner, jog, sprint | 80–90° after 0.20–0.25 s | 22°, 25° | 57° after 0.20 s, 57° after 0.30 s |
| Between the last two landings of a stop | 0.20–0.27 s | 0.20 s | 0.20 s |
| Trunk leans back in a stop, jog, sprint | none seen, under 8° | 5°, 19° | 4°, 7° |
| One foot ahead of the other at rest, jog, sprint | side by side | 8, 13 cm | 3, 3 cm |

**What a player would notice first:** she stands with her feet 16 cm apart after a stop where Yue closes them, her hair rises less in a corner and bends less, and the first foot of a jog start comes down after 0.32 s, not 0.10 to 0.18 s. A longer contact, 0.34 of a stride, was tried. It made her crouch as she turned back and jerked her hips in curves, so it went back to 0.32.

Where the film and the study disagree, the film was followed: the jog leans 10° although the study asks for an upright one, and the chest leads a turn by at most 24° although the study warns against turning in one piece. Yue leans more and turns almost in one piece. The rear elbow still drives back on the first push, as the study asks.

| Kept and guarded | Before | Now |
|---|---:|---:|
| Steps per second, jog and sprint | 3.0, 3.75 | 3.0, 3.75 |
| Seconds to full speed, jog and sprint | 0.25, 0.383 | 0.25, 0.383 |
| Seconds to rest | 0.20, 0.25 | 0.20, 0.25 |
| The same after a sharp turn to a wall 4 cm beside her | 0.03, 0.03 | 0.18, 0.23 |
| Reversal, seconds | 0.467, 0.65 | 0.467, 0.65 |
| A standing foot slides more than 3 cm, takes | 2 | 1 |
| An arm more than 1 cm in the body, takes | 11 | 0 |
| Hand seen from behind, jog, left and right | 57%, 61% | 77%, 80% |
| Hand seen from behind, sprint | 52%, 55% | 72%, 78% |
| Sudden jumps: legs, arms, hips, hair | 1340, 445, 368, 260 | 1356, 475, 320, 146 |

The slide that is left is the one the running rework already lists: a restart at a walk at 30 fps, 8.7 cm in both builds, most of it in the last frame before the foot lands. So the 3 cm check holds in 286 of 287 takes, not in all.

### The 41 quantities

Jog and jogging corner, stop, start and leap at 60 fps, the arms on the left side. ✓ lies inside the reading and its margin. Rows marked *clip* are measured in the clip, because the game counts a foot as down only while its sole lies still. The most knee bend passes by a tenth of a degree. The film has no sprint, so the sprint is not counted. At a sprint she leans 11° to the side in a corner, more than Yue's 8°.

| Quantity | Reference | Before: 15 | Now: 30 |
|---|---|---:|---:|
| Steps per second | 3.3 ± 0.1 | 3 | 3 |
| Share of a stride on the ground, clip | 0.37 ± 0.03 | 0.32 | 0.32 |
| Share of a stride in the air per step, clip | 0.13 ± 0.03 | 0.18 | 0.18 |
| Push-off, line from hip to ankle | 38 ± 5° | 43.5° | 42° ✓ |
| Push-off, knee bend, clip | 15 to 20 ± 7° | 13° ✓ | 14° ✓ |
| Most knee bend in the swing | 95 ± 12° | 112.5° | 106.9° ✓ |
| Knee lift | 45 ± 7° | 48.7° ✓ | 47.1° ✓ |
| Between the foot centres | 4 ± 4 cm | 10.2 cm | 7.2 cm ✓ |
| Trunk forward | 14 ± 6° | 7° | 10.1° ✓ |
| Head up and down | 8 ± 2.4 cm | 6.2 cm ✓ | 6.1 cm ✓ |
| Head from side to side | 6 to 7 ± 2 cm | 4.3 cm ✓ | 4.3 cm ✓ |
| Elbow bend as the hand passes the hip | 20 to 30 ± 10° | 93.7° | 28.8° ✓ |
| Elbow bend in front | 75 to 80 ± 12° | 100.2° | 73.2° ✓ |
| Elbow bend behind | 40 to 55 ± 12° | 91.3° | 45.7° ✓ |
| Upper arm back | 50 to 60 ± 12° | 52.2° ✓ | 56.4° ✓ |
| Upper arm forward | 5 to 15 ± 12° | 2° ✓ | 5.2° ✓ |
| Lowest wrist over the hip joint | 0 ± 5 cm | 13.7 cm | -0.8 cm ✓ |
| Wrist ahead of the shoulder | 24 ± 7 cm | 18 cm ✓ | 19.9 cm ✓ |
| Wrist behind the shoulder | 28 ± 8 cm | 8.3 cm | 21.8 cm ✓ |
| Travel of the wrist | 50 ± 11 cm | 26.3 cm | 41.7 cm ✓ |
| Hand from the middle at the hip | 23 to 32 ± 5 cm | 22.4 cm ✓ | 26.1 cm ✓ |
| Hand from the middle in front | 12 to 18 cm, a guess | 11.9 cm | 15.6 cm ✓ |
| Elbow from the middle behind | 25 to 30 ± 6 cm | 14.7 cm | 22.4 cm ✓ |
| Hair ends from side to side | 20 ± 7 cm | 5.1 cm | 11.7 cm |
| Hair at its highest in a corner | 80 to 90 ± 10° | 21.5° | 56.6° |
| Time of that | 0.20 to 0.25 ± 0.07 s | 0.17 s ✓ | 0.20 s ✓ |
| Hair at rest after the feet meet | 0.2 to 0.3 ± 0.07 s | 0.12 s | 0.22 s ✓ |
| A 90° corner, from the key to 90% of the turn | 0.10 to 0.17 ± 0.03 s | 0.17 s ✓ | 0.13 s ✓ |
| Head, chest and hips apart in it | 0.02 to 0.03 ± 0.02 s | 0.03 s ✓ | 0.02 s ✓ |
| Most trunk lean after it | 18 to 28 ± 5° | 8.3° | 15.9° ✓ |
| Lean to the side in it | at most 8° | 3.6° ✓ | 3.6° ✓ |
| Speed kept in it | all | 100% ✓ | 100% ✓ |
| Last two landings of a stop apart | 0.20 to 0.27 ± 0.03 s | 0.20 s ✓ | 0.20 s ✓ |
| One foot ahead at rest | side by side, 0 to 5 cm | 7.5 cm | 3 cm ✓ |
| Feet apart sideways at rest | side by side, 0 to 8 cm | 18.8 cm | 16.3 cm |
| Trunk leans back in a stop | none seen, under 8° | 4.8° ✓ | 4.3° ✓ |
| Hands at rest after the feet meet | at about the same time, 0 to 0.17 s | 0.24 s | 0.26 s |
| First foot down in a start | 0.10 to 0.18 ± 0.03 s | 0.32 s | 0.32 s |
| The next foot after that | 0.20 ± 0.03 s | 0.35 s | 0.35 s |
| Elbows over the first quarter second | nearly straight, under 30° | 66.9° | 40.2° |
| Arms to the side in a leap, mean of both | 90 ± 15° | 20° | 58.1° |

## Faults closed

All seven findings of the [seventh code reading](running-rework.md#seventh-code-reading) are repaired. Each has a test that fails on the old code, except where the table says otherwise.

| Finding | Repair | Test |
|---|---|---|
| High: the stop is cut short when the camera turns into a wall she runs along | The length of a stop follows the free way along her movement | `T-ENG-41`, `T-CORE-26` |
| Medium: a trembling mouse makes her stop and go | 18° to begin a stop while she runs along a wall, 23° otherwise | `T-ENG-41` |
| Medium: the gutter test trusts fixed coordinates | It measures the gutter first and fails if it is gone | `T-ENG-39`. It checks the map and not the code |
| Low: `ResetMotion` leaves wall state set | Cleared | `T-ENG-41` |
| Low: the gutter is crossed one way at one rate | Both ways at 30, 60 and 120 fps. This found a slab edge she ground along on the way back, repaired too | `T-ENG-39` |
| Low: `CatchHer` tests the raw aim | Uses the ground that was found | None. Never reproduced |
| Low: the city test ignores a failed load | Fails | Checked once by forcing it |

`T-ENG-38`, on the [debt list](../../tech-debt.md) since PR #113, passes with its limit unchanged, because she now turns faster as she sets off.

The whole `Murim` suite ran on the final code and clips, merged with `main` at `7c2d89ce4`: 252 of 253 passed. The other one, `CaptureSidecarTelemetry` from PR #119, failed on a camera setting saved on the test machine and passes with the default.

**Limits that moved**, each with its reason in the code: hair may stand 38° off its place in a run and 57° in a reversal (was 30 and 35), and trail 22 cm behind its comb (was 9). At 30 fps a foot may swing 43.5 cm wide in a jogging corner (was 42) and 41.5 cm in a sprinting one (was 37). Limits for clearance, slides, smoothness and equality between frame rates are unchanged. One new check lets frame rates differ by up to 24 cm and 25° at a jog, 27 cm and 17° at a sprint, in how she comes to a wall beside her at just the distance where braking gives way to turning in. The most measured is 22.8 and 26.1 cm. She can only begin to brake on a step.

## Reviews

A council of three models reviewed the branch: GPT-6.3-Astra, Gemini 4 Neon and Claude Opus 5.6, each on high effort. They worked separately on the code, the tests, this record and stills of both builds beside the reference. They saw stills and not moving film, and they do not replace the Designer and Art Reviewer of [PROC-004](../../decisions.md#standing-rules), who have not seen this build. No current baseline is promoted.

| Round | Verdicts | What it led to |
|---|---|---|
| 1 | Three times changes needed | A stop beside a wall 20 to 70 cm away was cut short at some frame rates. Hair set down after a teleport started from the last turn. A hair test had been moved to admit its result. The tally hid its list. The arms stayed low in a jump. All repaired, the arms only for the jump from a stand |
| 2 | Three times changes needed | The higher jump arms put a hand 6.4 cm into a wall she leaps at. One frame of travel was still in the wall rule. The wall rule was repaired. The arms were redrawn twice, and the last version rolled her forearms by up to 26° in one frame, so the two running leaps went back to the clips of round 1. The code that draws a hand back still turns a raised arm the wrong way. A repair of it put hands 7 cm into slanted walls and was taken out. The open faults went to the debt list |
| 3 | Gemini: approve. Claude: approve once the restored clips are committed and the whole suite passes on them, which is done. GPT: changes needed | A slanted turn to a wall about 63 cm away can still depend on the frame rate, by calculation. Two tests should prove more. No fix round follows a third review, so these three went to the [debt list](../../tech-debt.md) |

In a blind comparison of eight pairs from round 1 Gemini preferred this build in all eight.

## Still open

- **Crossed ankles at a wall.** A sprint turned sharply to a wall 4 to 30 cm away ends with her ankles crossed for 0.13 to 0.18 s, at 50 cm for 0.05 s. At 4 cm her hips also jump 5 cm. The old build stopped dead within one to five frames there. One cure was tried in the game: she came round too slowly, so it was taken out.
- **The first step of a jog start** comes after 0.32 s, as before. An earlier one needs one more step in the clip and another phase in the movement model.
- **Hair keeps its shape at a sprint.** It streams and swings but its lower third hardly bends. That needs different bending in the solver.
- **A slanted turn to a wall** about 63 cm beside her can still depend on the frame rate. This comes from a calculation and was not seen in the game.
- **A hair tip can still flick** by about 16 to 19° when an elbow sweeps back into it.
- **A small kink of 3° in the left upper arm** comes 0.3 s into a jump from a stand.
- **Feet at rest** stand 16 cm apart because Idle does. Idle was not part of this pass.
- **Low arms at 30 fps.** On stairs at a sprint the elbow folds by up to 28° in one frame (8° before).
- The start with a turn from standing is tested but was not filmed. The last build was played and measured on every route but not filmed. The films of its parts come from runs a little earlier. No package was built. This record does not replace the [current baseline](../../movement-baseline.md#current-baseline). That is for the owner to decide.
