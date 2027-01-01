# A day on the east terrace

1 January 2027 · PR [#131](https://github.com/zunsxl/the-winds-of-murim/pull/131) at `d7c32da41` · [Scope and cast](../../specs/v0.4.0.md#one-live-lane) · [Implementation](../../specs/v0.4.0-technical-spec.md#11-one-live-lane)

**Where to follow them.** On the [Shuangjin plan](../../atlas/cities/shuangjin/plan/index.html), choose **5 · Terraces** and find **D5-21 · Family home** in the building register. The lane starts between this house and **D5-19 · Silk workshop**. At about 10 in the morning, look for Bai Shuying’s straw hat and fruit basket and Duan Wanshun’s wooden pack. Jin Baorong works inside and on the silk shop porch. Follow the steps towards D5-22 and D5-23 for Meng Shunfa with a pot and Qiu Xiue with a spool. The five people share four houses. Bai and Duan live together.

In the development build, press **F9** to switch from the hero to the inspection camera. Press **T** near the chosen home and choose **Next Dawn**. They rise at different times between 05:00 and 05:20. Leave the clock running and follow the person through the next dawn. Hold **Alt** for finer movement indoors. If a door closes between you and the walker, aim at the door and press **E**. A day takes 36 real minutes. Passing time again deliberately cuts to the new stop under the fade. For a repeatable inspection view, the camera at `18030 -15320 3077` cm, yaw `-120`, pitch `-13` degrees, faces the two outdoor workers.

## What runs

The [day plan](../../../Source/MurimCore/Private/MurimResidentLaneModel.cpp) uses the seven personal departure times and daily alternatives. This trial keeps work and visits on one street, including a shorter walk to the junction for the mender. Work is acted. Jobs do not produce inventory. The [lane](../../../Source/MurimGame/Private/Residents/MurimResidentLaneSubsystem.cpp) keeps the actors, routes, door holds and gear in the world outside the view. The other 22 residents keep their original stations. There are no visitors, new reactions to the hero or citywide routine changes.

The governing [rule](../../npc-baseline.md#their-day) is that a visible journey must account for every step and the load must stay with its carrier or where it was put down. The [saved-city tests](../../../Source/MurimGameTests/Private/Tests/Runtime/MurimResidentLaneTests.cpp) check that rule independently of the camera.

## Following the five

The walkthrough and timing use the editor game in the saved Shuangjin map. The automated walks use the same city and its real footing, stairs, furniture and doors. Each follow begins at 04:50, ten game minutes before the earliest dawn, and runs to 06:10 the next morning. That gives 45,600 clock ticks at 20 Hz, including two breakfasts. There is no clock cut inside a follow.

- **Calendar** · T-CORE-53 checks all order boundaries for three seeds. T-ENG-91 starts each of the 24 days in turn on seed `20260101`. Each run drives the clock, lane, movement, navigation and doors directly, with snow for the final six days. T-ENG-93 uses full world ticks and evaluated poses for day 21 in snow. It changes the rate every 15 seconds, cycling through 20, 40, 60, 80, 100 and 120 Hz and checking every frame.
- **Traffic** · T-ENG-96 repeats the last winter day into the next year with 68 other seeds. In 12 of these, the two people sharing a stair leave on exactly the same tick. These include each departure from dawn to evening for each pair. T-ENG-95 parks a resident on the grower’s post until after her midday meal and checks that she waits and resumes carrying the basket on foot.
- **Continuity** · Each step checks actor identity, visibility, horizontal and vertical motion, separation, trip progress, clip lengths, a single visible load and still gear on the ground. For each appointment the test checks the requested action actually started. The horizontal limit is 140 cm/s, or 7 cm per step at 20 Hz. The stationary interval on a walk includes turns and door use. It excludes waiting for the right of way before the walk starts, breaks, meals and sleep.
- **Session** · T-ENG-90 checks that a copy and its original coexist and keep independent looks and collision. T-ENG-92 pauses during door use, passes time, checks the sleeping and eating poses and the sweep in each house, then restarts the session. The five use the same pose update rule off camera as in the game.

### Calendar results

Across the 120 follows on the calendar seed, the five covered 24.01 km horizontally, including 7.98 km in the loaded gait. The counters recorded 615 door interactions, 663 starts of work, 1,170 times putting gear aside and 480 meals. The fourth meal in each follow is the next morning’s breakfast. These are totals over overlapping windows.

| Resident | Distance per follow | Door uses per follow | Longest stop on a walk |
|---|---:|---:|---:|
| Bai Shuying | 131–148 m | 4 | 2.50 s |
| Duan Wanshun | 200–222 m | 4 | 2.50 s |
| Jin Baorong | 166–251 m | 4–8 | 1.95 s |
| Meng Shunfa | 198–271 m | 3–4 | 2.60 s |
| Qiu Xiue | 227–236 m | 8 | 2.55 s |

The close departures in snow exposed missed work and meals even when the actors never stopped walking. The mender now takes a pot home for the last repair before lunch. He and the drier pack up at their posts, then put down their things on their own porches before supper. The silk buyer allows time for the shop door on the way home. Each broom stays at its own house. The orchard pair have time to share the stair.

The 68 extra winter runs recorded another 68.66 km and 1,360 meals. No scheduled activity was missed. The separate live-world day covered 1.06 km across the five over 158,400 world frames. Its longest stationary interval on an active walk was 3.27 seconds. Each run included the same elapsed 45,600 game ticks. These checks track world state and poses. They cannot certify the rendering of every frame from every angle.

### Picking up the load

The earliest test counted baskets and packs. It passed even when they jumped over a metre on pickup. A stationary actor could skip a pose update, attaching the gear to the previous hand position. The five residents now refresh their bones every frame, even behind a closed door.

T-ENG-93 follows all seven pieces of personal gear. It compares the world coordinates of every LOD0 vertex in the last frame on the floor and the first one attached to the actor. Across 62 pickups, the largest change was 0.51 cm. The basket moved at most 0.03 cm across its nine pickups and the pack at most 0.48 cm across its eight. The test also checks the bottom of each item against the height of the owner's feet where they put it down. The largest difference was 1.55 cm.

Two independent readings of the lift found that the broom vanished and the crate came up too quickly. Duan now puts the broom back first. While his feet are planted, he spends more of the same crouch guiding the box past his calf. His left hand follows one loop. T-ENG-93 compared the finger target with the rope 464 times during the loaded part of the swing. The largest gap was under 0.01 cm. The pack’s centre moved at most 7.20 cm in one sampled world frame. A small tilt brings the straps forward over the jacket as he stands. T-ENG-94 pairs 3,719 of 3,721 distinct points on the loose pack with the clothed mesh by bind position. The greatest motion of any matching point from the last loose frame to the first worn one was 3.72 cm across the five rates tested. This includes movement of the wearer. The rope loops remain rigid until the shoulders take the load.

In the seven-frame samples, one loop seemed to disappear and both shoulder straps seemed to arrive at once. Two fresh blind readings covered frames 99–113 and 113–127 of a continuous 60 Hz take. Neither found a jump of the man, pack or rope. The lower loop passed behind the forearm. The second reader saw a strand emerge through the upper sleeve between frames 116 and 117, and both hands closed before it reached them. The [stiff load straps](../../tech-debt.md) still need a separate treatment for the loose state.

### At home

Bowls and chopsticks remain on their tables between meals. Each broom leans against a wall, shelf or cabinet when idle. A sweep interrupted by the next job still ends with the broom back in place. The test follows these 15 objects through the entire day. It checks that they stay visible and still while parked, including during a return to the table. Where the test observed a change of attachment, the ends of the object's bounds moved less than 0.01 cm.

In the first meal views some knees appeared to be inside the tables. The mesh check found a separate problem. A hand could go through a tabletop or stop well short of the bowl as it rose. The five now turn, lean over their own places, lift the bowls by the rim and support them from below as they eat. T-ENG-92 samples pickup and return during lunch at 20 Hz. It compares the posed vertices with the full box of each tea table, omitting gear already put down. Minimum clearance was 0.62 cm. During transfers the closest surface near each wrist was at most 6.52 cm from the centre of the 12 cm bowl and 4.61 cm from the chopstick grip. These distances bound the reach. They cannot show that each fingertip touches its prop.

A blind reading of the uninterrupted breakfast saw Bai sit first, Duan put down the pack, and the two reach at different times. In this view Bai’s bowl looked as if it appeared in her hand. The sight line from the camera to the resting bowl and chopsticks passes through the bounds of the patched cloth on the table. A second blind reading from the other side counted two bowls and two pairs of sticks on the table before either diner arrived. It also showed the box standing by itself on the rug, where the first view suggested the rope loop crossed the low table. The authored load, laid out at Duan’s approach to the stool, clears that table’s bounds by over 30 cm. The rigid arches and Bai’s sharp bend over the cloth are visible from several angles.

The uncorrected sweep took the longest twigs up to 32.76 cm through the floor. The shaft now slides between the hands and tilts on the high return stroke. T-ENG-92 checks the actual mesh over two mornings. The lowest point in each full stroke stayed within 0.06 cm of its height at rest, across 1,197 samples at 60 Hz. The midpoints measured along the middle fingers came within 1 cm of the shaft axis.

### The door at D5-21

An early view inside the house suggested the leaf went through the carrier. Sampling the skinned mesh confirmed it. The carrier now backs off the inward swing after taking the handle. T-ENG-94 repeats the departure at 20, 30, 60, 90 and 120 Hz. The hand was within 2 cm of the leaf target as the door started to move. Minimum torso clearance was 24.54 cm. No sampled LOD0 vertex of the carrier or his pack entered the moving panels' 4 cm central band. The existing door closes after the last walker releases the passage.

The [capture tool](../../../tools/shuangjin/residents/lane_cost.py) records 15 views of this crossing in one take, 22 frames apart. It checks frame progression and clock continuity, and requires the measured door to go from shut to fully open and back to shut. Its separate 15-view tour cuts to different stops to examine posture, furniture, clothing and props. The tour on its own cannot demonstrate continuous movement.

Two blind readings of the full crossing flagged an apparent missing leaf and sudden retreat between shots 4 and 6, taken 22 frames apart. The two follow-ups sampled the opening every seven frames, from the same spot and from higher on the other side of the room. In the first view the lattice narrows to its edge behind the carrier and shows its opposite face as it turns. The second view shows both leaves moving together throughout. Both readers found continuous movement of the carrier and pack in the closer samples.

The Epic recording followed the crossing for 336 consecutive frames at 60 Hz, from tick 13,375 to 13,487. The door started opening at tick 13,403 and reached full travel at 13,419. It was shut again by 13,470. The recorded opening fraction increased to 1 and fell back to 0 without reversing partway through either swing.

The door test also checks both mesh components stay visible, the pivots match, and neither leaf turns faster than 105° in 0.55 s. Peak horizontal speed measured at the lower spine stayed below 2.32 m/s during the backward step. Only one hand starts the paired mechanism. It lets go during the swing. The carrier does not pull each leaf shut by hand. Another reading of the seven-frame intervals noted the pause before the pull and the quick change of stride as he heads out. The largest measured ankle step at 60 Hz was 9.56 cm.

### Appearance limits

The [existing models and movement clips](../../specs/v0.4.0.md#everyday-movements) are unchanged. Blind readings at both presets identified the outdoor trades, the two diners sharing a table, gear left beside the table and sleepers. They also found remaining close-up limitations.

- The rope loops on detached packs hold their shape. During the lift, parts of the straps can still cross the sleeve and disappear behind the coat. The grower sets the piece of fruit in her hand on the floor separately from her basket. Hand grips, sleeves and some wrists look stiff.
- A direct clock jump to breakfast can put the two housemates in sync as they reach for their bowls. On foot each starts after their own arrival. A second pass of T-ENG-91 with `-LogCmds="LogTemp Verbose"` measured the difference between their first `Eat` events on each of the 24 days. At normal game speed the median was 5.38 seconds, with a range of 0.10–29.65 seconds. On spring day 3, Bai started at tick 9,735 and Duan at 9,822.
- The stools leave the diners’ knees beside the solid tea tables. Their shoulders turn inward, but several diners still read side-on. In one view Duan appeared to sit slightly above the stool. The lowest shoe vertices near each ankle measured 0.8–1.6 cm above the floor in the seated pose. The silk shop can look very dark against its sunlit doorway at noon.
- The grower’s straw hat is part of her model. She sleeps seated at the edge of the bed, her face partly concealed. The other four lie down. Fixed clothing, shoes, waist pieces, hovering hands and small heel gaps remain visible in bed. The pad and bolster support the sleepers, without a simulated blanket.

These are editor observations. They confer no new art approval and do not extend [DEC-180](../../decisions.md#character-direction).

## Cost of the lane

These are wall times from the offscreen editor game on Windows 11 26H2, UE 5.8.4 (58902052), D3D12 SM6, Ryzen 7 7800X3D and GeForce RTX 3080 (10 GB, 617.14). The [per-run data](timings.json) includes the source revision `981997c463aa0ca97f3b001c82c95ea85d6809e9`, asset and module hashes, view positions, frame counts, elapsed times, median and 95th percentile intervals, and digests of the raw telemetry and viewport images. Logs and captures stay in the local Saved directory.

- The **terrace** view faces the outdoor workers at 10:00. The **doorway** view is in the shared house at D5-21 as the carrier gets his pack through the entrance. Both start from the same spring day 3, clear skies and seed `20260101`.
- The two modes use the same executable. The control uses `-MurimNoLane` and the original 24 standing residents. Switching on the lane adds the three copies, bedding and five complete routines, including animation behind walls. This measures the whole change in what the city draws and simulates. The comparison cannot separate scheduling, animation and rendering costs.
- Each row averages four matched pairs, alternating which mode runs first. Every process starts fresh, waits for the scene to load, resets the clock and settles for 360 frames. The doorway view advances another 435 frames to catch the walk. Both use native TSR at 100%, Epic at 2560 × 1440 and Low at 1920 × 1080. VSync and the frame cap are off. The simulation steps at 60 Hz so the views cover the same game time.
- Each process measures 720 wall intervals, 12 simulated seconds. Across 32 processes that gives 23,040 intervals. Screenshots follow the window. FPS for a run is 720 divided by elapsed wall seconds. Each arrow shows the mean of the four standing runs and the mean of the four live runs. The last column averages the per-run 95th percentiles. Deltas subtract the paired standing value from the live one. The range gives the smallest and largest differences in mean frame time among the four pairs.

| View | Preset | FPS | Δ FPS | Mean ms | Δ ms | Pair range in ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|
| Terrace | Epic 1440p | 94.1 → 86.2 | −7.8 | 10.63 → 11.60 | +0.97 | +0.91 to +1.00 | 11.26 → 12.23 |
| Terrace | Low 1080p | 158.1 → 145.0 | −13.1 | 6.33 → 6.90 | +0.57 | +0.56 to +0.58 | 6.78 → 7.39 |
| Doorway | Epic 1440p | 104.7 → 93.6 | −11.1 | 9.55 → 10.68 | +1.14 | +1.12 to +1.16 | 10.07 → 11.69 |
| Doorway | Low 1080p | 179.9 → 154.9 | −25.0 | 5.56 → 6.45 | +0.90 | +0.88 to +0.91 | 6.03 → 7.22 |

Terrace FPS fell by 8.3% on both presets. The doorway cost 10.6% on Epic and 13.9% on Low. The standing cast ran faster on Low, which explains why Low lost more FPS even though it added less time per frame. Every pair was slower with the lane running. The longest wall interval was 14.31 ms over all 32 runs. None crossed the hook's 33 ms hitch threshold.

| View | Preset | Δ game thread ms | Δ render thread ms | Δ GPU ms | Peak draw calls |
|---|---|---:|---:|---:|---:|
| Terrace | Epic 1440p | +0.11 | +0.10 | +0.97 | 528 → 593 |
| Terrace | Low 1080p | +0.13 | +0.15 | +0.59 | 417 → 476 |
| Doorway | Epic 1440p | +0.33 | +0.11 | +1.13 | 461 → 566 |
| Doorway | Low 1080p | +0.34 | +0.12 | +0.89 | 383 → 494 |

These are differences between the engine's four-run means. The engine samples 721 frames per run, counting the first frame which provides the starting time for the 720 wall intervals. The CPU and GPU overlap, so their times cannot be added. The change in GPU time was within 0.02 ms of the change in wall time in all four comparisons. That makes the extra drawing worth investigating first on this machine. Two short, fixed views in clear weather cannot predict a full day's frame rate or the cost of a crowded city.

## Verification

The editor build passed 479 automated tests without rendering and both additional tests that need a renderer. The Python run passed 124 population tests, 129 resident tests and 11 navigation tests. The city data check validated all 250 residents. The regenerated furniture matched the checked-in table and the look check covered the full catalogue.

A separate local recording of the editor game (`8e73483b05de`) shows breakfast, the lift, the doorway, three work stops and a bed. Each of the seven shots is continuous. There are cuts between them. The first shot starts at tick 9,690 after running from before dawn. The pack and doorway shots start at ticks 13,085 and 13,375. Each has its own frame count starting at zero. The hook supplied 2,000 frames in total at 2560 × 1440 and 60 Hz, with consecutive frame IDs within each shot. The receipts, viewport times and encoded frame count agreed. Neither the video nor the timing windows cover a whole day. The follows above do.

## Reproduce

Use the repository’s [engine tools](../../../tools/shuangjin/engine) with the editor, Win64 dependencies, Python environment and materialized game assets. From the project root, build the modules once. Keep the machine idle during the two timing commands.

```powershell
python -B tools/shuangjin/engine/build_cpp.py
python -B tools/shuangjin/engine/tests.py 'T_CORE_53+T_ENG_90+T_ENG_91+T_ENG_92+T_ENG_93+T_ENG_94+T_ENG_95+T_ENG_96' --log lane-focused.log
python -B tools/shuangjin/engine/tests.py Murim --log lane-all.log
python -B tools/shuangjin/common/dcc.py ue '-ExecCmds=Automation RunTests MurimGame.UI.LotusGuard.Render+MurimTools.RenderUiPreviewSheet; Quit' '-TestExit=Automation Test Queue Empty' -unattended -RenderOffscreen -nosound -nosplash -stdout -FullStdOutLogOutput
python -B -m tools.shuangjin.population.check
python -B -m tools.shuangjin.population.looks --check --coverage
python -B -m tools.shuangjin.population.lane_furniture --check
python -B -m unittest discover -s tools/shuangjin/population -t .
python -B -m unittest discover -s tools/shuangjin/residents -t .
python -B -m unittest tools.shuangjin.navigation.test_footpaths
python -B -m tools.shuangjin.residents.lane_cost --pickup --preset epic
python -B -m tools.shuangjin.residents.lane_cost --pickup --preset low --camera 16128 -15251 3175 -91 -9
python -B -m tools.shuangjin.residents.lane_cost --crossing
python -B -m tools.shuangjin.residents.lane_cost --opening --preset epic
python -B -m tools.shuangjin.residents.lane_cost --opening --preset low --camera 16445 -15532 3280 -36 -27
python -B -m tools.shuangjin.residents.lane_cost --tour
python -B -m tools.shuangjin.residents.lane_cost --preset epic --snapshot --hour 5 5.7 --camera 16410 -15836 3244 70 -25
python -B -m tools.shuangjin.residents.lane_cost --pairs 4
python -B -m tools.shuangjin.residents.lane_cost --gate --pairs 4
```

The capture commands print a new directory under `Saved/Residents/lane`. Each contains the scripts, images, viewport metadata and `report.json`. Each timing run also keeps its telemetry. The editor logs are in `Saved/Crossings/logs`. The comparison validates matching build and clock, the live cast, settings, view, render target size, screen percentage, elapsed time and frame count. The timing commands and the visual commands serve different purposes. Taking screenshots does not contribute frames to the timing windows.
