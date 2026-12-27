# Crossing and return · controls

The [brief](../../specs/v0.2.22.md#follow-up-study--crossing-and-return) asks whether the turn back to the street reads at walking speed. The [technical register](../../specs/v0.2.22-technical-spec.md#follow-up-study--crossing-and-return) preserves the view from the bridge, the separate water opening, the unlit signal and the dry threshold. The starting city is `85dbeb27fd147bce63f117f360c6d360cd8b6ecd`. Use the two pictures in the [visual guide](../../visual-fidelity.md) to judge the relationship of shelter, light and distance. Neither picture supplies game assets.

## Capture method

Use Unreal Engine 5.8 on Windows with `L_ShuangjinCrossings`. The editor renders the running game offscreen. [DEC-171](../../decisions.md#automated-playtests-retired) retired the packaged sweeps. The inspection eye is 1.6 m above the [registered route](../../../tools/shuangjin/engine/views.py), with a 75° horizontal field of view. Render at 100% scale with Epic at 2560 × 1440 and Low at 1920 × 1080. The build, map, game module, city inputs and profile identify a take. A shared commit alone cannot identify a work in progress.

| Inspection | Hold constant | What to look for |
|---|---|---|
| [Form](../../../tools/shuangjin/engine/capture.py) | Dry noon, EV100 0, neutral response. Repeat without haze, with air and with the dark scale figure. | The hidden practice floor, two openings, return under timber, contrast across the yard and the weight of a person against the street. |
| [Air](../../../tools/shuangjin/engine/air_pass.py) | Two launches with repeated matte pairs at 6, 35, 100 and 253 m. Compare with and without local pockets. | Follow the actual tower on the return. The instrument measures the change in linear contrast and cannot identify a lost silhouette. |
| Direct light and shelter | Same exposure within each comparison. Lift the staff 0, 10 and 100 cm at dawn, noon and wet noon. Freeze the hour for lamp emission, spill and bloom trials. | Separate the contact from the cast shadow. A shaded tread, shop counter, lantern ribs and hall staves must survive the stronger source. |
| [Weather](../../../tools/shuangjin/engine/weather_pass.py) | Spring seed 52 through the unforced shower and drainage. Sample the accelerating clock separately from the forced, saturated 18:30 fixture. | Follow wet joints and runoff with the falling streaks hidden, then watch the crown dry before the low spots. Check sheltered work in both directions. |
| [Motion](../../../tools/shuangjin/engine/motion_pass.py) | One PNG and one sidecar per simulation frame at 30 Hz. Keep camera positions, doors, clock, wetness, lamp weight, exposure and wind with the frames. | Watch the sky beside the roof, the moon opening as the wall passes, the rack during the turn, moving reflections, the return to the light and the pause afterward. |

Use fixed exposure and single changes to identify causes. Restore normal adaptation and lighting for judging the result. A viewing copy is silent, at native dimensions and at the recorded rate. Use the lossless source to inspect fine or moving detail. Keep failed and interrupted runs separate. A successful metadata check cannot detect a missing mesh.

## The straight edge over the sheds

The rectangular dark area in the Epic sky also crossed the far sheds at the quay. In UE 5.8 the Lumen translucency grid indexes visibility at power-of-two intervals. The project sets Epic cells to 48 pixels. The corresponding shift advances by 32. Moving the cell size to 40 shifted the break to the left, while 32 removed the line across the same sky and roof.

| Original city, spring rain, EV100 −2.70 | Stock 48 px | Trial 40 px | Trial 32 px |
|---|---:|---:|---:|
| Quay, excess step across x1327 on the shed | 17.59 | 2.20 | 4.25 |
| Quay, excess step across x1120 on the shed | −2.11 | 9.44 | −1.20 |
| Quay, excess step across x1120 in the sky | 0.30 | 7.36 | 0.32 |
| SJ-03 centre, sky above the patch minus the patch | 10.00 | 11.00 | 1.21 |

Units are 8-bit Rec.709 display luma. At the quay use y670–754 for the shed and y0–376 for the sky. Compare 24 px bands centred 24 px either side of the tested column, subtract the mean of the adjacent changes out to 72 px and take the median over rows. At SJ-03 use x942–1109 and y232–365 for the patch and y50–144 for the sky above it. These are observations on the original assets. The values describe those frames, without defining a pass threshold.

Both lateral walks used the same 458 poses, ticks, wind times, lamp values, exposure and surface state. On the return at frame 400, the difference between the patch and the sky on its right (x1206–1309) fell from 15.79 to 2.21. The upper step fell from 13.14 to 1.21. The end of the eave was distinct from the cloud again. Check that a lighter left shed still reads separately from the right one in the finished light. The aligned grid has 80 × 45 cells per slice at the Epic resolution, up from 54 × 30. The frame-rate cost remains unmeasured.

## Turning inside the hall

At the fast turn the staves, their shadows and the thin mullions ran together. Compare the two fixed EV100 −2.70 Epic `hall` takes with the original shutter amount of 0.25. The volume allowed up to 2% of view width in blur. A 0.45% cap preserved the slow approach and left the two thin silhouettes distinguishable at the right edge of frame 462. The individual uprights and the shadow still softened. The lamp retained its ribs. Review for judder and noise during the whole turn, especially frames 435–488.

All 814 pairs matched in camera, clock, exposure, weather state, wind time, wetness, puddle weight and lamp strength. At frame 462, the 97th percentile of the absolute four-pixel horizontal difference in 8-bit grayscale rose from 11 to 21 in x2310–2557, y531–1019. The vertical difference changed from 16 to 17. On the door screen at x534–995, y494–981 the corresponding figures were 25 to 42 and 69 to 68. These patches locate the effect of the cap during the pan. They do not establish visibility of the shaded rack through the doorway.

## Low contact and the outer step

The jar in the foreground of SJ-05 stands 0.73 mm above its board. The object visible below is a separate bucket 107 mm behind the stand. All 279 bearing measurements on 57 exterior placements met the 10 mm tolerance. Local wedges above joints still matter. Check them in motion. The current dressing rules omit cast shadows on pieces smaller than half a metre, including the bucket.

Use Low at EV100 −2.70, six original poses and four separate starts. Vary the screen-space ambient occlusion radius scale between 1.2 and 0.4. At both radii compare the stock quality cap of 0 with 60. Every take retained the seven required Low settings, including one ambient occlusion level. The highest cap produced little visible change by the first jar and the bucket. Do not increase sampling cost on that evidence.

| Effect of shortening the radius on local contrast | Stock cap | Cap 60 |
|---|---:|---:|
| D2 basket | +1.79 | +1.50 |
| Street jar | 0.00 | 0.00 |
| Bucket behind the stand | +0.07 | 0.00 |
| Porch pot | +0.82 | +1.50 |
| Hall drum foot | −0.57 | −0.54 |

Each entry subtracts the median change near the foot from the median change farther along the receiver, in display luma. The fixed exposure control also disables local exposure. Only compare values within the same control family.

The outer tread of the D2 tea shop lies in shadow under the eave. All twelve sampled rays from its upper face toward the moon intercepted the house. The nearest existing lamp reaches 5.60 m and is at least 5.96 m away. Lowering the skylight occlusion exponent from 1 to 0.65 at 22:30, EV100 −1.46, brightened the tread by 2.93 codes, the riser by 2.79 and the road by 2.86. The lip was still difficult to pick out. Keep the original exponent.

### Size of a contact shadow

A separate check on DESKTOP-17M6601 used the original game at EV100 −2.70. The operator matched 60 rainy frames, 24 noon frames and two 240-frame Low walks. Three interrupted or mismatched runs were set aside. These comparisons stay within that machine. The earlier tests above changed a multiplier. This one measured the effect of giving the post-process volume a radius in centimetres.

| Low, noon | Change at the gravel | Change at the quay |
|---|---|---|
| Original | Four-neighbour high-pass mean 5.28 in the foreground patch of `SJ-05-ridge` | Front barrel median 156 |
| 60 cm in world space, intensity 0.9 | 6.33 and conspicuous dark stipple. The 95th percentile absolute luma change reached 37. | Front barrel 109.5, with very dark seams |
| 60 cm in world space, original intensity 0.5 and bias 3 | 5.30. The 95th percentile absolute change fell to 8. | Front barrel 146.6. The bright hoop still spanned all 116 sampled columns. |

Try the third setting under Low's existing sky occlusion. Check the jar and chest at a low angle and the barrel through the turn. The effect under the hall and the watch cottage was small. Keep the original reflection quality. A second reflection sample setting steadied some near highlights but lost amber in the moving reflection and added isolated peaks further up the paving.

The trial records on that device are in `Saved/LowControls/Fixed`. The operator reported SHA-256 `efffe8811628bf87b7738d24368aadd85487a19f310f6070e6711c9f1a01dde0` for `FIXED-HANDOFF.md`, `1dce3b57c51cbfdf8391b621a65b9bb411f0d472e9b17ed5bb56d10c4820c7dc` for `verification-fixed.json` and `c43b2c62b7bf04795ddda42f54c073e75ad7b4f00348dfdbef32b0a66477d827` for `SHA256SUMS.txt`.

## Looking back down Lantern Street

The [first reader of the original city](original-first.md) noticed a moving diagonal on the end of a wall during the pauses in [V007 and V008](original-key.tsv). The ghost camera stands still while this happens. In the original [court wall](../../../tools/shuangjin/infra/walls.py), the damp core and the lime return both ended at E289, S271. Both could win the depth test. The new return stands 8 mm clear of the core. Check the plaster during both holds, along with the view past the drying rail on the move. The gate has a different joint. There the core recedes so the finished surface can stay on the surveyed line.

Use the original 240-frame `ridge` walks in rain. On Low, take x451–517 and y348–760 inside the wall end. Compare a strip at x434–438 outside the core and a patch over the stone shoe at x447–514 and y881–984. For Epic multiply the half-open pixel bounds by 4/3 and round to the nearest pixel. All eye coordinates and angles are constant within each 30-frame hold. The return is within 0.001 cm of the start.

| Starting city | Frames | Wall end | Lime margin | Stone below |
|---|---:|---:|---:|---:|
| Epic | 0–29 | 14.29% | 0% | 0% |
| Epic | 210–239 | 1.74% | 0% | 0.01% |
| Low | 0–29 | 50.23% | 0.05% | 0% |
| Low | 210–239 | 27.54% | 0% | 0% |

Each cell gives the share of pixels whose 95th minus 5th percentile over the hold exceeds eight grayscale codes. Read the lossless frames directly as 8-bit grayscale. This helps distinguish a broad change in the face from isolated passing drops or a change across the whole view. The choice of eight describes the starting defect and sets no artistic target.

## Air in the original port

Repeat the matte pairs in two fresh launches per condition and preset. The card light, clock and weather are fixed. Ratios are pre-tonemap linear light-minus-dark contrast with fog divided by the same difference without it. Retain the sky. With a lower ratio the air hides more of the target.

| Preset | Condition | Local pockets | 6 m | 35 m | 100 m | 253 m |
|---|---|---|---:|---:|---:|---:|
| Epic | Clear noon | On and off | 1 | 0.9911 | 0.9649 | 0.9007 |
| Low | Clear noon | On and off | 1 | 1 | 0.9783 | 0.9144 |
| Epic | Rain 18:30 | On | 1 | 0.8600 | 0.5862 | 0.3312 |
| Epic | Rain 18:30 | Off | 1 | 0.8953 | 0.6189 | 0.3983 |
| Low | Rain 18:30 | On | 1 | 0.9396 | 0.7690 | 0.4623 |
| Low | Rain 18:30 | Off | 1 | 0.9693 | 0.8254 | 0.5651 |

The largest spread between launches was 0.000041 at 253 m on Low in clear weather. The 6 m and 35 m cards match at clear noon on Low. Inspect the actual post, wall and counter for separation at that distance. A card at one height cannot show whether more of the tower rises above a low bank of rain.

## The landing and the lamp

Freeze the spring rain at 18:30, tick 33,300, EV100 −2.91. At each of seven views remove local spill, material emission and bloom one at a time. The untouched control has half-strength emission and spill. All four images in each set must agree on the pose, wetness and hour. Wind still advances. Compare small areas on fixed surfaces. The lamp itself and the surface it lights answer different questions.

| SJ-05 street · starting city | Scheduled | Remove spill | Remove emission | Remove bloom |
|---|---:|---:|---:|---:|
| Epic · lamp | 134.8 | −26.9 | −57.0 | −2.4 |
| Low · lamp | 118.3 | −7.0 | −75.6 | −0.8 |
| Epic · landing | 103.8 | −56.0 | −1.1 | −1.8 |
| Low · landing | 97.7 | −50.8 | +0.3 | −0.3 |

The first column is median 8-bit Rec.709 display luma. The three controls give changes from that value. On Low, take x497–513 and y322–345 on the lamp, x492–538 and y606–620 on the landing. Scale the half-open bounds by 4/3 for Epic. The light on the tread does most of the work of distinguishing it from the approach. The bright paper identifies the fixture. Increasing bloom would do little for a lost step.

Repeat four poses at clear noon, tick 21,600, EV100 0. The scheduled weights for both spill and emission are zero. Forcing the lamps on increases the median on the landing by 24.7 Epic and 21.6 Low. Removing spill changes it by 0.2 and 0.8 respectively. The ordinary noon route must work without borrowing that light.

## Where the rain gives way to sky

An isolated test on a second Windows machine varied one field at a time on the original city. Each pair comes from that machine alone. Frozen-exposure controls attributed most of the extra ridge separation to the vertical falloff of the fog. Lowering the sky from 1.055 to 0.61 accounted for most of the loss of definition beneath the roof. The two changes can be judged separately. Restoring some sky light brought back the shaded landing while keeping much of the separation above the roofs.

| Metered dusk rain | Original | Trial at 0.61 | Trial at 0.765 |
|---|---:|---:|---:|
| Epic · tower against adjacent sky | 72 | 94 | 89 |
| Low · tower against adjacent sky | 57 | 77 | 74 |
| Epic · covered stone | 86 | 69 | 75 |
| Low · covered stone | 77 | 60 | 67 |
| Epic · market steps | 69 | 54 | 60 |
| Low · market steps | 57 | 42 | 46 |

The tower row gives a local difference in display luma. The other rows give patch levels. This comparison fixes the clock, wind phase, lamps, weather and camera between takes. Exclude both comparisons involving the incomplete Low ridge at dusk in the first trial or the incomplete Low crown at noon in the second. The remaining 80 matched metered pairs guide the choice of the 0.765 trial. Across the wider desktop investigation, 13 of 697 frames had visibly incomplete geometry. Those frames cannot establish improvements. Their cause remains unresolved. Keep the original field tests separate from the subsequent integrated walks.

The remote records are under `Saved/LightCompare` on DESKTOP-R78U3KH. The SHA-256 of `all-captures.tsv` is `1472d3bd7b5fb8a4f2ee6983d5f63b9d6f8bc76fea197fdf648ec44a1030d3d5`. The paired table `A3/comparison/metrics.tsv` has SHA-256 `af35a2865711d8cc991b8198b9b26453191782d25330b8744a40492d31f929cb`. The working profile in the last column has SHA-256 `f01140884286cdf31a7668126ee634bdd5f1286369348b8c1f961588fe6534fb`.

## Which step the eye is on

The established `hall` route climbs between E304.5 and E307.5. The [front steps](../../../tools/shuangjin/arch/landmarks/hall.py) start at E302. Six risers of 15 cm on a 40 cm going put the eye close to the stone before the camera starts its rise. At frame 150 of both original rainy walks the measured eye was 70 cm above the top step. At frame 190 it was 1.11 m above the threshold. Both walks had 74 frames under one metre. These measurements use the highest intersecting floor triangle at the recorded eye position in the staged shell and interior. The shell supplies a surface for a height check. A future player still needs a collision and shoulder check.

Keep the 814-frame route for all comparisons with older work. The optional `hall-steps` route follows the same approach at S259 and rises over the six treads. To allow for the turn into and out of the slope, its ramp extends 12.5 cm beyond the end risers. The camera moves at the original 160 cm/s with the same lens, doors and turn inside the hall. Offline replay over the exported stair gave 1.51 to 1.67 m of clearance, with the eye 1.6 m above the level yard and practice floor. Review this pass separately. A change of eye height cannot demonstrate a lighting improvement.

The standard 07:15 dawn view starts after the lamps have gone out. The optional `firstlight` condition starts at 05:12 on the same spring day. On the full `street` walk the clock runs through the lamp fade from 05:15 to 06:45. Use the existing 18:00 autumn `dusk` condition for the evening rise. The route begins on the approach from the island. It turns inside the gate and follows the same street back. Both transitions keep their original duration, season and weather controls.

The [second reading of the original city](original-assessment.md) identified a gap in the beacon comparison. Removing material emission leaves the point light on, and removing its spill leaves the glowing paper. The flame also follows the clock. The optional `rainbefore` condition starts the 458-frame lateral walk in spring rain at 17:48. At this hour the natural weights of all three are zero. Compare the silhouette as the first post crosses it, the cut at E285 and E282, the returning roof and the separate horizontal band of water. The 18:30 standard is a later sun position. Keep the one-hour frozen lamp trials for judging a single lighting contribution.

The following editor runs are supplemental. Allow space for the native PNGs and their sidecars.

```powershell
python tools/shuangjin/engine/motion_pass.py --routes hall-steps --condition rain --async-png --diagnostic
python tools/shuangjin/engine/motion_pass.py --routes hall,hall-steps --condition noon --async-png --diagnostic
python tools/shuangjin/engine/motion_pass.py --routes axis --condition rainbefore --async-png --diagnostic
python tools/shuangjin/engine/motion_pass.py --routes street --condition firstlight --async-png --diagnostic
python tools/shuangjin/engine/motion_pass.py --routes street --condition dusk --async-png --diagnostic
```

## When the roof starts to cast shade

The first independent reading used the first local captures of the original build. A later launch of the **same build** produced much deeper shade in three rooms. Keep the [first reading](original-first.md) as recorded. Its observations about light need the following qualification.

Compare the [visit order](startup-poses.tsv), [48 matched exposures and patch readings](startup-pairs.tsv), [launch logs](startup-groups.tsv) and [individual build events](startup-builds.tsv). Camera position, lens, preset, weather state, door positions, lamp overrides, wetness and shelter agreed. Wind time and history varied. The open exit at noon differed by two ticks. The only difference in camera coordinates was less than a billionth of a centimetre.

| View in the original game | Change on a new launch | Lighting data built on 26 December, UTC |
|---|---|---|
| Hall and open exit at Low, 18:30 rain | The two floor patches darkened 27 and 34 luma codes at the same EV100 of −2.70. | Both 23:07 frames preceded the hall shell and interior fields at 23:20:28 and 23:20:46. |
| Watch cottage on Epic | At the weapon rack the plaster darkened 97 codes at noon, 92 in rain and 44 at night. Only noon changed exposure. | All three first frames preceded the D6-08 distance field at 23:37:16 and mesh cards at 23:39:05. |
| East climb on Epic | The shop edge in rain darkened 57 codes at the same exposure. | D4-48's field and cards finished at 23:47:49 and 23:49:06, after all three hourly views and the rainy still. |
| Hall and open exit at noon | Largest median floor change was 0.15 codes or less. | The fields were already built. |

The editor can show a roof and its direct shadow before the lighting system has the data that stops skylight reaching the floor. The timestamps explain the pattern but cannot certify the precise frame on which each object reached the GPU. The shutdown message about abandoning builds also occurs when the cache is warm. Only positive completion events count here.

Set aside all six affected still batches, including their unaffected frames. Repeat the matching views in the same order and retain both launches. The same rule covers both original rainy `axis` walks and the Epic `hall` walk. Preserve the Low `hall`, both `gate` and `ridge` walks and the later controls that had no such events. Review the comparison against these warmed originals. Do not attribute the change in shade between two launches to a new grade.

### Repeating the original

The [still register](starting/source-stills.tsv) and [walk register](starting/source-motion.tsv) distinguish the first runs from the replacements. The repeats used the same editor module, city assets, weather profile and map. All 208 replacement images and all 1,730 replacement motion frames came from launches without a recorded distance field or card completion. The resulting `original` set contains 840 stills and 8,944 frames in twelve continuous walks. The [walk records](starting/route-check.tsv) include the 17:48 approach and both stair paths. The onset of a shower and the matte contrast pairs form separate controls.

Check [48 views repeated in a different order](starting/stability-original.tsv). Of 228 measured regions, 226 were within five display luma levels of the first warm view. The two larger differences were on Epic at noon. The staff region darkened by 5.72 at the same exposure. The shaded wall of the teahouse brightened by 5.79 with a change of −0.058 EV100. Use the native images for these small changes, particularly with moving foliage or a different wind phase. The large losses of shade from the first launches did not recur.

The [editor inspection hook](../../../Source/MurimGame/Private/Automation/MurimPlaytestHookSubsystem.cpp) now checks three additional queues in a running Crossings editor world. It allows 45 frames for history after waiting and checks the queues again. It records the outstanding work at timeout. The first 23 new images (`R0`) used this module and the original game assets. All 23 polls reported clean queues. The noon hall floor matched the warmed original. The open-exit floor differed by 0.22 in display luma. A clean poll cannot detect an incomplete silhouette in a rendered frame.

The starting records include the [build identities](starting/builds.tsv), [still and sidecar hashes](starting/stills.tsv), [walk manifests and rates](starting/walks.tsv), [unforced shower](starting/weather.tsv), [matte pairs](starting/air.tsv) and [explicit console controls](starting/queries.tsv). Use the take column to separate the warmed city from the isolated trials. Files under `Saved/Cinematic` are local inspection media. Paths and hashes identify the particular captures, even when a later run uses the same pose.

### Interrupted launches

Keep the failed logs and files out of the visual comparisons. The editor reported the same portable call stack hash, `E82E5408BA4BD0E8BBDB57981B700DE6C8617D22`, for two access violations. The first occurred on the original build before any of the changes to the renderer or effects. Both traces enter Unreal's Core, Renderer and RenderCore libraries. Neither report set the out-of-memory flag. The second launch coincided with heavy machine load. A common fault location does not establish why it happened.

| UTC | Excluded run | Log SHA-256 |
|---|---|---|
| 26 Dec 22:56 | Original Epic form study. Renderer worker stopped after seven images. | `dbd1f1dbcf2f2dd924e1a8c369c19aeef522ef9fb5d4882e6fb523187737b6de` |
| 27 Dec 00:25 | Epic grid study `XMD-axis-epic-02357b331483`. Nanite page upload alignment assertion before frame capture. | `d467ba116db3c1953e7c9b8c3db696952dab19c466f1c2db48b9292ffb17f477` |
| 27 Dec 04:20 | Low autumn study `leaf-low-80eac6`. Renderer worker stopped before the first image. | `3f22f6c666dc93c99f22f56248e60b3d3db01b0396de4c4878bd22867f263180` |
| 27 Dec 07:25 | Revised Low hall walk `XM-hall-low-fd2207517f0f`. Nanite hierarchy index assertion, `NaniteStreamingManager.cpp:1158`. | `a30b29082ebdb5ee5d8e225319f1697f11aacc8e40bcc701bda54bee8b634c0e` |
| 27 Dec 07:31 | Revised Epic ridge walk `XM-ridge-epic-8e9e409b4210`. The same page upload alignment assertion as at 00:25. | `880104399caa1cfd411a8ad8fabb70ce3b23d1c5b2be76c2b418a93f12416d67` |
| 27 Dec 08:10 | Closing Epic hall walk `XM-hall-epic-867e9e5d5c16`. Page upload alignment. | `70bbd5d0385a715cae324e4b4d851d53a3395f1167073f4d389ff460c5f65823` |
| 27 Dec 08:14 | Closing Low hall walk `XM-hall-low-b7b364c0db31`. Hierarchy index. | `575eb4a20ae860e0c6db50f5c4cf3a6ab2cefb9d42720422c6f7e10a27fbf83f` |
| 27 Dec 08:18 | Closing Low hall walk `XM-hall-low-1f6da8a6afdd`. Hierarchy index. | `c6e2f872708b6950d179c883f5f8f131210705ef0434a77dc229dbfae2e9a3ee` |
| 27 Dec 08:25 | Closing Epic ridge walk `XM-ridge-epic-aa1656e67815`. Page upload alignment. | `6f425d76b9a866909f56ffe84c6f3c8d470da1c6f151e4676c8766f0409a4c57` |

The seven Nanite failures share one subsystem and two assertions. Each came while the city was loading, before the first captured frame. The first happened on the original assets, so the new meshes are not a sufficient explanation. Every affected walk completed on a later launch with unchanged inputs. The queue repeats a launch only when its log ends in one of these two assertions. It allowed two repeats at first and seven after the Low hall failed twice in a row. Any other failure stops it. The cause is unresolved. A session on this machine may still crash while the city loads.

## Lamps at first light and at dusk

DESKTOP-17M6601 walked the full 5,338-frame `street` route on the original city with only the lighting profile of the second round applied. It ran spring dawn from 05:12 and autumn dusk from 18:00 on both presets. The lamps fade out at dawn and come up at dusk with no visible jump in light, exposure or geometry at the change on either preset. The operator judged ordered frames, not real-time playback. The third round changed the profile in evening rain only, so its clear hours use the same light.

| Take | Epic | Low |
|---|---|---|
| Dusk | Passes the walk verifier | Passes the walk verifier |
| Dawn | Rejected, frames 4166–5337 | Rejected, same cause |

The dawn rejection is a leftover lamp spill of 0.00017487 against a limit of 0.0001 after the schedule has reached zero. The unchanged city does the same. It is not visible. The limit was kept, so dawn stays unverified. Two other faults were seen. On Epic a plaster wall flickers for a single frame at 2783 and at 2794, with the original profile too. Large leaves near the eye vanish at dusk frames 1769 and 4704.

The index on that device is `evidence-index.json` in `Saved/Cinematic/atmosphere/street`, SHA-256 `f6e6318ce6686ae83d6fd59bd6d96bbafd9322978d3fc3ce148aacffd44eb861`.

## The tea seller’s lantern

In the [24 held views](startup-paperClose.tsv), the paper of the D4-24 lamp at 50 cm loses its fibres beside the bamboo blind. All four layers share spring rain at tick 33,300, EV100 −2.91 and the same scheduled lamp weight of 0.5. The table gives the percentage of paper pixels at or above 250 in display luma.

| Setting | Normal | Emission off | Spill off | Bloom off |
|---|---:|---:|---:|---:|
| Epic | 70.8 | 70.6 | 0.0 | 70.4 |
| Low | 70.5 | 70.2 | 0.0 | 70.2 |

The light source is 6.1 cm from a roll of bamboo. With spill off the paper hoops and fibres return and the blind drops from 253 to 17 on Epic and from 251 to 25 on Low. The tea caddies also drop from 110 to 31 and 103 to 34. Preserve the paper material and the warm counter. The source position warrants a separate comparison on this one light.

## The opening above the court

DESKTOP-R78U3KH tested the same lighting profile in both arms. The only change was the cloud field. C1 adds one sample of the existing sky noise and uses the existing rain intensity. Thinner, brighter patches remain near the sun while a deeper bank moves past them. The folds drift with the simulation. The aiming direction of the camera is irrelevant.

The operator matched 94 of 96 still pairs. Fixed-exposure frames with a missing shop detail at dry noon and a silhouette mismatch at rainy noon are excluded. Both `axis` walks supplied 458 matching pairs each, including wind phase, lamp weight, exposure, clock and pose. All twelve paired launch logs had zero recorded field or card completions. These are local comparisons within the trial, separate from the final city.

| 18:30 in rain, normal metering | Epic | Low |
|---|---:|---:|
| 5th–95th percentile spread in the sky above the court | 91 → 112 | 81 → 101 |
| Contrast of signal against the opening | 89 → 88 | 75 → 73 |
| Change above the crown | −19 | −19 |
| Change above the quay | −14 | −13 |
| Mean absolute foreground change in the lateral walk | 1.04 | 1.04 |

The dusk contrast above the court improved. The quay darkened without gaining much visible cloud structure and the rainy noon change was small. The sharp Epic band persisted in both arms. Check the court and quay again with the aligned grid. The live shader read back with its eight inputs and both outputs wired after a fresh editor launch. During the intermediate graph edit 25 missing-input warnings occurred. None recurred on reload. The original had five stored custom expressions at this point, including disconnected copies. A clean rebuild must remove the old nodes before assigning the new field.

The field SHA-256 was `1780d84c5d7fc6a4fe364cb5b95f0ae028b1ed16ef27ca89a1ccc013c6d30831`. In `Saved/Cinematic/C1` on that device the operator verified the report (`050a60bbf7c45f6d6644277c93401f800eace2964be76652438cea8c8bd78708`), controls (`c6a9d4e7bf115fbc642111413bfcbb0ffc6073c9c2a7e877fc7efb213af64deb`) and 4,473-file manifest (`d01dcf77c33e0f013d37692e6d8f8f8d1f0016d0ef9cbb9bdc0dad5eed80d2ed`).

## A sliver of shore under the gallery

The rectangle beside the bench is easy to read as a hole to the sky. In fact the sightline ends on water and land. The narrow dark line across its middle is the distant shore. A useful improvement should let the edge of the water survive the turn without clearing away the mist behind the beacon. The [two openings](geometry.md#looking-through-the-openings) must stay distinct.

DESKTOP-R78U3KH compared four versions against the same revised cloud field. The A3 trial inherited a secondary fog density of 0.023 when it rained at dusk. A5 lowers that coefficient to 0.012, A6 to 0.005. A7 instead lowers the main density from 0.0305 to 0.0255. Each change was isolated to one weather and lighting combination.

| SJ-03 centre · shore relative to its neighbours | A3 | A5 | A5 second start |
|---|---:|---:|---:|
| Epic, 17:48 | −3.10 | −4.24 | −3.69 |
| Low, 17:48 | −4.60 | −5.70 | −5.99 |
| Epic, 18:30 | −8.20 | −9.66 | −9.80 |
| Low, 18:30 | −5.63 | −7.06 | −6.45 |

These differences in display levels locate the shore inside the small opening. The one to one-and-a-half levels of extra separation in A5 help a little. At 17:48 the A6 advantage over A5 on Epic was smaller than the variation between A5 launches. It also reduced separation at the shaded bench. A7 affected the wider skyline. Keep A5 for the integrated comparison. Check whether an unaided viewer can name the water, even when the shape is present in the image.

The operator verified 1,120 files from 13 runs. Of 260 images, 229 matched the wind phase. Another 28 support repeat checks only, including the Low second start at 17:48 with a 6.623 s wind offset. Three lost geometry and were excluded. In two frames the rectangular opening in a Low A3 repeat folded into a wedge and most of the bench disappeared. All 13 logs were free of late field or card builds and Nanite or fixup errors. The cause remains open.

The A5 profile SHA-256 is `dda690290d986ee52cdb58cf57479de7aa42fd0fa81ac825485259ee628f1ba9`. The remote records are under `Saved/Cinematic/Inlet`. The report SHA-256 is `a450bdaf993faf58cfcf19e09a316e0a47ac4e652b150b7a09e84ae9beddcbfb`. The inventory SHA-256 is `f7b7e8a55fb9cf5a38bd2bc790b93937c8b9dfea3f0e2a7c3e5f9e944d3e43a1`.

## Moving the spill below the tea seller’s shade

On DESKTOP-17M6601 the lighting study isolated `Threshold_D4-24_30` at revision `85dbeb27f`. It compared the original point at (12844.2, −4250.9, 1840.5) cm with the tip at (12862, −4220.7, 1804) and the same point 22 cm lower. The emitter, colour, intensity, clock and 36 recorded light properties stayed fixed. These are remote results on the original scene. Read them within that device and session.

| Low, spring rain, EV100 −2.91 | Original | Tassel tip | Lower |
|---|---:|---:|---:|
| Paper at or above 250 at 50 cm | 71.73% | 0.95% | 0.45% |
| Separation across a rib in display luma | 2.7 | 49.7 | 36.3 |
| Tassel at or above 250 at 100 cm | 54.11% | 92.46% | 25.56% |
| Timber cap, median luma | 36 | 190 | 246 |

Both trials restore the ribs. At the tip, twelve radial streaks and a nearly white tassel take their place. Lowering the light makes the timber look lit from within. The cap stays at 246 without emission or bloom and falls to 14 with spill off. With normal adaptation it reads 237, 239 and 239 at one, two and three metres. The surrounding paper is 142, 137 and 140. The inversion persists at night. Reject both offsets. The lower trial stopped at Low. Keep the original map and carry the close lantern failure forward.

The remote study retained the native images on that machine under `Saved/Cinematic/atmosphere/d4-point`. See frame 411 for paper and frames 644 and 918 for the lower test. The remote `verification.json` has SHA-256 `ebfe526ec8f92186d7d60e2eae961462f51dee2056084b21af8f1734e3044de5`. Comparisons with different timing or overlapping jobs were secondary. The original map, city inputs and local configuration were restored. A new inspection found zero scene differences.
