# First combined build

This is the first time the revised air, shadow response, rain, paving, tile and three-dimensional work shared a single capture. Compare the local `original` and `pilot` sets under `Saved/Cinematic`. Use [the controls](controls.md) to separate the earlier interventions. A difference between these two builds can have several causes.

The first 154 dressed pairs cover 32 rainy views and 15 each at dawn, noon and night, twice. Eye pose, lens, clock, weather, surface water, doors, lamp state and shelter matched. All Epic views and 61 Low views also matched wind time. A wait for scene readiness shifted wind time by 16.11 seconds in the other 16 Low rain images. Use them for form and light. Their streaks and leaves are independent samples. The largest differences in adaptive EV100 were 0.177 at Epic and 0.124 at Low. The moving gate and axis pairs each match every pose, clock tick, wind phase and lamp weight on both settings.

## Bank and gate

The first approach is cool and closed. The curved wall on the left hides the practice floor. The projecting eave on the right, the small cut through the wall beyond it and the warmth over the gate keep the lane from looking like a series of blind forts. This is still a long stretch of wet masonry. The first patch of shelter at Low is especially dark.

In the 56.2 second gate walk, the little glimpse of light becomes an opening at 8–12 seconds. The round window stays separate from the lit hall. The narrow interval at the gate, the dark span of roof and the two posts make the hall feel further away when it first appears, then open onto the light at 20–25 seconds. Keep the warm patch joining the hall to its steps in the rain.

At 29.6–31 seconds the round window and a side passage sweep into view. As the eye comes back from that glance, the tree and a sliver of mountain replace the blank wall. The rack of carrying poles on the right and light from the post on the left bracket the bend. At 35–36 seconds the low sill is close, but the eye still has something beyond it. At frame 1119 the former solid wall has become a tree, a timber rail and a silhouetted end wall against the storm. This is where the Epic exposure difference from the original reaches 0.471 EV. The largest step *within* each new walk is below 0.001 EV. At frame 1669 the upright stacks rest on shelves under the walk. There is a sail, a bridge and a dark edge of land behind them. Low reduces the stacks almost to silhouette.

## Water and signal

The trace stops on the plaster beside the low rectangle at E282. Use frames 229–258 of each rainy axis crossing. The fraction of the upper end of the return whose 5th to 95th percentile grayscale span exceeds eight codes falls from 25.84% to zero on Low and from 0.196% to 0.009% at Epic. The wedge no longer crawls across the end face. The rain and reflections still move.

In the rectangle, the difference between the shoreline strip and its neighbours goes from −1.97 to −9.98 codes on Epic and from −1.21 to −7.52 on Low in rain. The sail next to it is still a guess, about one code apart on each preset. At noon the sail separates by 19 and 17 codes. The gap should suggest water and distance even if the tiny sail cannot be named. Preserve the separate round opening and its tree.

## Wet tiles in motion

The hall roof draws the eye too often. Track the central pitch on the way in from frames 665 to 735 of `gate`. The sample covers E304.35–309.60 and S252.9–265.1, interpolating the roof height across the exported shell. Reproject it into each frame. This approximation follows the slope but cannot resolve every curved tile or occlusion. The centre of the lit doorway provides a separate check in the same frames.

| Median of frame statistics | Original Epic | First Epic | Original Low | First Low |
|---|---:|---:|---:|---:|
| Roof median grayscale | 99 | 100 | 94 | 103 |
| Roof 99th percentile | 145 | 183 | 140 | 164 |
| Roof over local mean by 25 codes, % | 4.63 | 12.13 | 3.76 | 7.90 |
| 99th percentile absolute step along pitch | 6 | 6 | 6 | 7 |
| Centre of paper doors | 199 | 198 | 195 | 193 |

The pattern competes with the illuminated screens, even though the temporal steps across this short stretch are small. Reduce the strength of the wet film on the barrel tiles. Keep the darker supporting members, the broken line of glints on the outer lip and the pitch of the roof.

## The lit hall

The approach to the inscription and the sweep back to the windows belong to the same 814-frame recording. On Low, watch the contact under the step noses, the upright beside the drum, a pale shaft catching light near the right post on exit and the cold yard beyond. The staves in the side room are easy to identify. On Epic, the side room holds less reflected light. The cluster appears much later. Two light pools make hard arcs across the plaster and boards, with a dark break between them. They are conspicuous on both settings. Rays from inside the two bracket shades meet their lower hoop at about 29°. At a height of 2.274 m that predicts a radius near 1.27 m on the boards. The shape has a physical explanation but the pair still looks staged.

At frame 462 on Epic the 97th percentile of the four-pixel horizontal difference rose from 13 to 24 on the far right and from 25 to 39 across the door screen. See [the turn control](controls.md#turning-inside-the-hall) for the regions and the earlier fixed-exposure test. The large residual around frames 467–470 is in the high window. In the native images the narrow bars stay in place relative to their frame as the pan reverses. Their edges briefly dither and sharpen around the stop. The largest one-frame exposure changes are 0.0182 EV on Epic and 0.0188 on Low. A sharp doorway does not prove the whole side room is readable.

The old walk is useful for registration. Its eye still falls to 0.70 m above the upper steps. Judge the steps separately with the [surveyed walk](controls.md#which-step-the-eye-is-on).

## A sidestep on Lantern Street

On both settings the near hood and the jar leave the frame as the wet step and a leaning shaft enter on the right. The slit of warm light between the houses disappears behind the storefront and comes back at the end. The reflection follows that movement. The little table needs its two rails. The middle plank would otherwise have no bearing. The bucket behind it remains a separate object.

At D4 row 1008 farther along the kerb, the bucket and flowerpot can briefly look like a single planter. The outside staves overhang the stone. Their triangular gaps reach ten pixels at Epic and seven at Low, particularly at frames 65–80 and 165. The projected base keeps contact across at least thirteen and eleven columns respectively. In the native views the ground shows through a notch. There is no sustained air gap under the whole piece. Keep the location.

The new end of the plaster wall stays still as the eye pauses. Use the core from (451, 348) to (518, 761) in a 1920 by 1080 image and scale to Epic. Measure the same 5th to 95th percentile span as in the court. Compare corresponding poses at frames 0–29 and 210–239.

| Share of the patch spanning more than eight codes | Original opening | New opening | Original return | New return |
|---|---:|---:|---:|---:|
| Epic | 14.289% | 0% | 1.742% | 0.016% |
| Low | 50.226% | 0% | 27.541% | 0.007% |

Beyond it, the split ridge holds up as an outline. Its faces look cut from paper. At Epic frame 105, large blocks of pale stone stop along steep diagonals. The corresponding still has a mean adjacent grayscale change of 7.92 across moss and rock and 0.86 between faces with the same material. Low gives 7.03 and 0.93. Project the original source faces into the native image, move five pixels in from the outer contour, exclude depth jumps of 60 m or more, and compare neighbours horizontally and vertically. These changes point to the material boundary. Preserve the outline and blend the high rock into its vegetation.

## What the return proves

In spring rain at 17:48 the signal at the centre of the court reads as a small building against the sky, disappears behind the gallery at the west end and comes back. Both 458-frame runs stay below tick 32,400. On every frame the lamps, spill and paper emission have weight zero and the stone remains wet. The water in the small rectangular opening is less certain. The [Designer](designer1-assessment.md) and [Art Reviewer](art1-assessment.md) differ on how strongly the moving glint identifies it. The other, round opening cannot answer that question.

The additional hall walk follows the real six risers with the eye 1.510–1.668 m above the surface. Both doors remain fully open. On the way in, the view rises toward the beam. On the way out, the bottom edge of the picture loses the landing around frame 590. At the moment the view drops, the wet yard is already ahead. Both independent readings caught this. Keep the continuous entrance and return as evidence of this miss. Add a separate fixed downward inspection of the same grade in the next build.

The staff rack at the far turn offers a different problem. At frame 462 the second rack occupies the dark room to the right of the shaded post. Its projected bounds on Epic are x1873–2140, y672–952. The middle tones there are about 21 display codes on Epic and 63 on Low at an exposure difference under 0.01 EV. The upper shafts almost merge into the backing on Epic. All the direct lamp volumes stop short of the rack. The nearest bracket also has a wall in the way. Increasing the radius or softening the paired shadows cannot by itself recover those shafts.

At the kerb the bucket base measures 258 mm across on a 140 mm stone. The bright notch on Low is mainly the adjacent paving, visible under an overhanging stave. The physical bearing and the visual impression must be judged separately. The neutral figure at SJ-02-4-out overlaps a timber support by about 21 pixels across a 46-pixel head on Low. This also occurs in the starting build. Moving the post would change both the bearing and collision. Leave the support and the registered figure in place and keep the readability finding open.

## Decision after the first independent readings

Retain the return, the unlit silhouette, cooler distance and reduced blur. Revise the faces of the high peaks, roof reflections, waterline and drain motion. Give the work bay a hauling line and the shaded resting place a less uniform base. Retain the concealed training floor and the four-metre public walk. Repeat the blind and keyed readings on new captures. Neither assessment clears Stage A or B. Stage C awaits the playable camera, character and combat.

## Evidence after the supplements

Across 30 launches, the [editor logs](integrated/launches.tsv) contain all 326 requested readiness checks. No mesh card or distance field finished late. The [306 still pairs](integrated/pairs.tsv) include the form and unlit supplements. The [state comparison](integrated/contexts.tsv) shows 153 Epic and 118 Low stills with matching wind. The 16 offset rainy Low images above and another 19 neutral Low images with wind time 58.71 seconds earlier support comparisons of form and lighting only.

All [twelve walks](integrated/walks.tsv) have [matching pose and simulation state](integrated/walk-correspondence.tsv) on 8,944 frames, including wind and surface water. Autoexposure was active. The largest difference between the original and the new exposure on the Epic gate walk was 0.471 EV. The [time and light record](integrated/light-on-route.tsv) distinguishes a difference between builds from a jump within one continuous take. I checked ordered samples over the full duration and revisited short sequences of neighbouring frames at native size. This provides no timing result for normal play.

The [contrast cards](integrated/air.tsv) compare the linear difference between two matte patches with the air enabled and disabled. Each reading below is the mean of two fresh starts. A reading of 1 means the air took away none of that contrast.

| Condition | 6 m | 35 m | 100 m | 253 m |
|---|---:|---:|---:|---:|
| Epic noon | 1.000 | 0.991 | 0.965 | 0.901 |
| Low noon | 1.000 | 1.000 | 0.978 | 0.914 |
| Epic rain | 1.000 | 0.881 | 0.648 | 0.401 |
| Low rain | 1.000 | 0.946 | 0.801 | 0.520 |
| Epic rain without local pockets | 1.000 | 0.917 | 0.685 | 0.483 |
| Low rain without local pockets | 1.000 | 0.976 | 0.859 | 0.637 |

The close surface survives on both presets. Rain softens successive layers. Low retains more contrast at distance. The local pockets make a visible contribution at the far card. These are air measurements. The tower, shore and approach still need to work as images.
