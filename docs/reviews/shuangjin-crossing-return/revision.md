# After the first independent readings

## A tray in the bank wall

The same tray passes close twice on the gate walk. At the start of the pilot rain walk the source projected near (1760, 857) on Epic and (1320, 643) on Low. On the way back at frame 1428 it sat near (519, 937) and (389, 703). A few strokes appeared above the stone, then shot back across it or cut off. Some were almost white against dark stone. The curtain of rain over the street was a separate effect.

The shared emitter distributed particles across a 60 cm cube for a 21 cm channel. Its velocity pointed partly into this wall. The new bank effect starts under the lip, moves outward at 33–42 cm/s, falls with 980 cm/s² acceleration and fades between 0.137 and 0.209 seconds. The five outlets share one world-space GPU emitter. At full flow it spawns 180 particles per second in total, with an estimated 38 alive at a time. Niagara reserves 80 slots. Actual cost remains unmeasured. The glints use the project's existing streak texture, lit as translucent droplets.

The Crossings binding checks the system, map, ordered source array and extents once. It replaces the effect on just the component containing five bank sites. The other 40 sites keep the original emitter. They include two bank outlets grouped with twelve quay drains that face different ways. Do not generalise the result to those two. The original system remains in the saved map. All 61 pre-existing packages under the shared VFX and Shuangjin motion paths retained their hashes.

The first Niagara bake logged 30 warnings while resetting the two array defaults in the editor. The authoring check read all five positions and bounds back on a new component. The separate reload verified both packages unchanged, including the same emitter source, material, shader inputs and arrays. All seven Crossings integration tests passed, including the placed component after rebinding, rain rate, winter shutoff and no repeated position uploads. These tests do not establish how the flow actually reads in motion.

## Hall shadows

**Retain the original local shadow sampling angle.** A separate reproduction on 17M6601 at `85dbeb27f` changed only `r.Shadow.Virtual.SMRT.MaxRayAngleFromLight` between 0.03 and 0.06 radians. Eight editor launches covered SJ-04-open-exit, SJ-04-exit, SJ-04-open-court and a one-second stationary recording on each setting at each angle. Both used the original atmosphere, running clock in spring rain at 18:30 and fixed EV100 −2.69. The angle was read back from the console. The two cases match on state and pose in six still pairs and 60 frame pairs.

The wider angle softened the hard edges and left the garden and screen panels intact. The cost in the image was obvious with time running. A moving speckle appeared along the upper arcs and the rectangles of light on the boards weakened. At SJ-04-open-exit frame 493 the floor edges widened from 5.6–6.1 to 11.8–13.4 pixels on Low and 10.1–10.8 to 21.3–25.8 on Epic. Mean absolute change between frames at the left arc went from 1.07 to 2.19 display codes on Low and 0.68 to 1.34 on Epic. The variation across the lattice shadows fell by 16–29%. Leave the broader angle out. A later intervention should preserve the uneven, much finer lines of light from the doors.

The review machine holds the native material under `Saved/Cinematic/atmosphere/d4-hall-angle` in its isolated checkout. Its `verification.json` SHA-256 is `8293575a5d6175f0bd1a516a4c6abbfeec0b53ad6d1fcc2c20da9ad547ff0a8e`. These frozen-exposure trials establish a tradeoff on that machine. The integrated pass still needs its own ordinary return on both presets.

## The repaired bay and return

Drying a load by the street should give the bank a purpose. In the recessed bay across from the tile racks, a timber plate now supports two wear-polished pegs. A three-strand line crosses them four times with three sagging loops and two bound ends. Even at its nearest point the assembly stays 31 cm behind the four-metre clear walk. Its geometry uses the existing rope and timber materials. The new strands have no wind weight. The original stone faces, collision hulls, texture coordinates and paint are intact.

At the return, a worn brick base breaks the long stretch of plaster behind the porters' rest. The six rafters sit 5.7–7.1 mm into the plate in the exported mesh. The two revised FBXs add 28,108 triangles to the pilot and retain their bounds and hulls. The [fresh editor reload](reloaded-Geom2.tsv) counted 1,970,016 triangles in the 19 affected source meshes, 166 hulls and 22 placed uses. All 19 use Nanite. The map and placement pages remain unchanged.

## Which shelter texture is in the build

Use the shelter texture generated after the first roof changes. Its SHA-256 is `285f55afb33aa842cb99b30909c698c2b0b2c052255de2183829b7efa2967557`. It includes the three shaded recesses and the porters’ rest. The later brick patch, rafter seats and hauling line fit beneath the same silhouette.

Two independent full bakes after those details produced the same unresolved problem. The [first](revision/first-bake.tsv) and [repeat](revision/repeat-bake.tsv) give 8.59 m at E254.9894 S300.7644 in the lane by recess nine. That is eight centimetres below the earlier reading, enough to trigger the uneven-ground response on the paving. The survey checks still found all 213 roofs, 96% of 480 street samples open and 3.7 and 4.4 m above the gallery floors. Those broad checks missed this discrepancy.

I intersected the exported street, terrain and wall triangles at the texel centres in a nine-by-nine neighbourhood of each of 18 open surfaces. The [calculation](revision/street-bake.tsv) repeats the two five-by-five minimum and maximum filters with the same half-float height precision. The middle point at nine gives 8.69 m. The earlier texture gives 8.67 m. Its worst departure across the 18 sites is 40 mm. The later bakes miss by up to 100 mm.

A separate [full-detail comparison](revision/wall-cover.tsv) samples the two revised meshes at all 39,643 texel centres in their padded bounds. They add and remove no covered texel and have the same top heights there within 0.1 mm before filtering. All filtered heights match. This is an isolated geometry check. It cannot account for variations in the renderer’s choice of detail. I kept the earlier verified texture and [reloaded it](revision/chosen-bake.tsv) on the final mesh set. All 52 GPU readings reproduce the first integrated pass exactly. A fresh city-wide bake can still alter untouched areas. Check all twelve bank lane readings, particularly the middle of recess nine, before replacing this texture.

## Material changes and cost

The distant ground now fades from its slot colour to a common blend of rock and moss between 260 and 520 m of altitude. Slope, coverage and the original grain steer that blend. It preserves the silhouette. The near ground retains the existing colour. On open flagstones and grit, a second shallow hollow follows the same world coordinates on both surfaces. Cut drains retain their original depth. The wet film on the curved roof tiles drops from 1 to 0.86. The ridges stay at 0.98.

An [editor readback](revision/materials.json) checked the full saved shader text and 30 material instances. Six opt into changed settings. The other 24 match their original files byte for byte. The compiled pixel instruction counts increased from 952 to 990 on Ground, 1,008 to 1,030 on Blend and 732 to 749 on Surface. Texture reads stayed at 9, 15 and 7. All three still use three samplers. These counts do not predict frame time.

## Through the gate again

At the mouth of the bank lane I can now follow water out from under the lip. Both views hold a thin, slightly unsteady arc against the dark ashlar. Low gives it a milkier core. On Epic the tail sometimes disappears against the pale block, especially as the spout by the ivy enters. The drop fades in the air before I see it hit the street. Rain against the other walls remains fine. The long wet patch on the return still has a broad, flat middle.

For the [native frame check](revision/drain.tsv) I followed the same outlet through frames 0–90 and 1380–1439. I counted connected marks in a 90 × 115 cm rectangle around the projected lip. The check uses greyscale values of at least 160, projected area of at least 4 cm² and height greater than 4 cm and 1.32 times the width. The original had such marks on 102 of 151 frames per preset. The pilot had them on 95 Epic and 103 Low frames. The revision has none. This counts conspicuous streaks in that part of the image. A disappearing stream could also score zero.

The atmosphere artist checked the [Epic](revision/drain-epic.txt) and [Low](revision/drain-low.txt) sequences separately against the pilot. Compare the centre of the positive residual at 2.5–5.5 and 13–16 cm below the outlet. The horizontal offset should reverse on the return. It has the expected sign in 310 of 315 Epic and 315 of 315 Low frames across the two passes and the next outlet. The five exceptions include pilot streaks and loss of contrast over pale stone. In the [Epic holds](revision/walk-epic.txt) and [Low holds](revision/walk-low.txt), the fine changes travel down the thread. They are stronger than the variation on the adjacent stone.

The first stretch under the hood is still bare. The glimpse of the far roof and the warm point ahead guide the last few steps into the court. A low pool breaks at several joints and crosses others. Its amber reflection leads to the centre of the hall. At the return turn, about 31–36 seconds, a post slips past the tree, the lamp and the open gap behind them. This remains the strongest succession of planes. The bank still repeats during the next stretch. The new heavy line reads as three loops drying on two pegs late in the walk. It gives that stop a purpose while leaving the seated recess near the start conspicuously empty.

The largest local discrepancies after compensating for camera movement coincided with a passing post, lit joinery or reflections entering the frame. I checked adjacent frames including Low 676–679, 1121–1124, 788–791 and 813–816. The near beam still leaves a short smear in the earlier fast turn. I found no persistent rectangular break in the open sky. All 1,686 camera poses, clock, wind, lamp and surface states matched each earlier take on each preset. Metering agreed with the pilot throughout. Original Epic differed by up to 0.471 EV.

The [two revised wall caches](revision/wall-repro.tsv) reproduced byte for byte on a separate build. The 66 wall meshes matched the manifest names and triangle counts. All [four placement tables](revision/tables.json) matched the published rows. The infrastructure checks used those regenerated meshes.

## Hall roof and far shoulder

The frontal pause now has a soft mountain behind the sharp cap. The pilot's angular patches recede. In the [Epic](revision/sky-epic.txt) and [Low](revision/sky-low.txt) samples, frames 720–750, the 95th percentile of absolute short horizontal luma differences inside the peak fell from 16.6 to 6.9 and from 19.0 to 7.3 codes respectively. The three planes still separate. Median sky, rock and ridge cap were 187, 140 and 77 on Epic and 184, 122 and 61 on Low. The silhouette still has a cut edge on Low.

The roof itself retains a mechanically regular silver pattern. Across frames 665–735 I followed a grid on the roof pitch. The fraction more than 25 grey levels above its local Gaussian average went from 4.63% in the original to 12.13% in the pilot and 10.55% in the [Epic revision](revision/roof-epic.tsv). On [Low](revision/roof-low.tsv) the same medians were 3.76%, 7.90% and 6.98%. The revised median of the 99th percentile frame change was six codes on Epic and seven on Low. This is an approximate projection over a curved pitch. It measures the pattern and temporal stability separately. The screens remain brighter and hold the eye. The repeated glints remain a weakness even after the reduction.

## Rear rack in the hall

A separate experiment on 17M6601 isolated the proposed dusk rain atmosphere at `85dbeb27f`. The single change was `skyLeak` from zero to 0.02, followed by a return to zero. All three moving Epic takes include the same 814 frames. Two sets of seven stills gave 2,456 images in total. In frame 462 the shafts gained 2.30 luma levels and the plaster gained 2.39. The average absolute difference between shafts and adjacent wall went from 0.784 to 0.801 codes. The repeat gave 0.788. Texture variation on the bare wall alone was about 0.90. The floor brightened by 7.36 codes. At frame 468, where the projected shafts cross another element, the differences were 6.90, 6.99 and 6.93. The fast turn gives very little time to recognise them.

Keep zero leakage. The lift changes the room and the other district interiors without recovering the rack. The Crossings integration test also requires zero in every state. The conditional Low trial was dropped after the Epic result. The isolated checkout was restored. The test profile had SHA-256 `d55465c631268f1dd48f913f80b5003ea79409ffcf5c90bc25ab8ab387500472`. The verification record on that host under `Saved/Cinematic/atmosphere/d4-sky-leak/verification.json` has SHA-256 `a6a34e57bbec94bc5edfb874d22efa40497d7322852a807c207dc94ac1eed203`. This was a light control on the earlier city.
